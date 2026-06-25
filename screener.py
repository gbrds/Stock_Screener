"""
Phase 5 — Screener logic.

Reads latest financials for every scanned ticker, applies flagging criteria,
and writes results to the flags table.

Flags:
  BUY_CANDIDATE — passes all criteria
  WATCHLIST     — PEG in range, one or more secondary criteria fail
  PASS          — PEG out of range or missing
  ERROR         — set by scanner, not touched here

Usage:
    python screener.py
"""

import logging
import sys

import config
from db import DatabaseService
from db import schema

log = logging.getLogger(__name__)


def compute_trap(row) -> tuple[bool, str | None]:
    """
    Value-trap veto. Inspects the *recent* earnings trend that the multi-year CAGR
    (which drives PEG) smooths over, so names whose earnings are actively rolling
    over don't slip through as BUY candidates. Reads only fields already on `row`.

    Fires if ANY of:
      (a) eps_growth_yoy < 0                  — latest year's earnings already falling
      (b) peg_ratio_forward <= 0              — forward earnings expected to turn negative
      (c) peg_ratio_forward > peg_ratio * 1.5 — forward materially worse than trailing

    Missing forward data is treated as *unknown*, not a trap: (b) and (c) fire only
    on a present, real value — yfinance forward fields are frequently None and we
    won't demote a name for a data gap. Returns (trapped, reason) where reason is a
    comma-joined list of the codes that fired, or None.
    """
    reasons = []

    yoy = row["eps_growth_yoy"]
    if yoy is not None and yoy < 0:
        reasons.append("eps_yoy<0")

    fwd = row["peg_ratio_forward"]
    peg = row["peg_ratio"]
    if fwd is not None and fwd <= 0:
        reasons.append("fwd_peg<=0")
    elif fwd is not None and peg is not None and fwd > peg * 1.5:
        reasons.append("fwd_decel")

    return (bool(reasons), ", ".join(reasons) if reasons else None)


def evaluate(row) -> tuple[str, str]:
    """
    Apply flagging criteria to a joined ticker+financials row.
    Returns (flag, notes_string).

    PEG and the EPS-growth check are both driven by multi-year CAGR (the smooth
    growth trend). Single-year YoY is still computed and is surfaced as a caveat
    in the notes when it diverges in sign from the CAGR — a "decelerating /
    recovering" yellow flag, not a disqualifier.

    A name that clears every v1 criterion is then run through the trap veto
    (compute_trap). Clean → BUY_CANDIDATE; trapped → TRAP_DEMOTED. Demoted names
    are kept (not dropped) so the two cohorts can be compared in a forward-return
    backtest.
    """
    peg = row["peg_ratio"]
    peg_in_range = peg is not None and config.PEG_MIN <= peg <= config.PEG_MAX

    failures = []

    rev = row["revenue_growth_yoy"]
    if rev is None or rev <= config.REVENUE_GROWTH_MIN:
        failures.append(f"rev_growth={f'{rev:.0%}' if rev is not None else 'N/A'}")

    eps_cagr = row["eps_growth_cagr"]
    if eps_cagr is None or eps_cagr <= 0:
        failures.append(f"eps_cagr={f'{eps_cagr:.0%}' if eps_cagr is not None else 'N/A'}")

    mcap = row["market_cap"]
    if mcap is None or mcap < config.MARKET_CAP_MIN:
        failures.append(f"mcap={f'{mcap:.2e}' if mcap is not None else 'N/A'}")

    vol = row["avg_volume"]
    if vol is None or vol < config.AVG_VOLUME_MIN:
        failures.append(f"volume={vol if vol is not None else 'N/A'}")

    de = row["debt_equity"]
    if de is not None and de >= config.DEBT_EQUITY_MAX:
        failures.append(f"D/E={de:.2f}")

    # Yellow flag: latest year's growth disagrees in sign with the multi-year trend.
    eps_yoy = row["eps_growth_yoy"]
    caveat = ""
    if eps_yoy is not None and eps_cagr is not None and (eps_yoy < 0) != (eps_cagr < 0):
        direction = "decelerating" if eps_yoy < 0 else "recovering"
        caveat = f"  [⚠ {direction}: YoY={eps_yoy:+.0%} vs CAGR={eps_cagr:+.0%}]"

    if not peg_in_range:
        peg_str = f"{peg:.2f}" if peg is not None else "N/A"
        return schema.FLAG_PASS, f"PEG={peg_str} (range {config.PEG_MIN}–{config.PEG_MAX})"

    if not failures:
        trapped, trap_reason = compute_trap(row)
        if trapped:
            return schema.FLAG_TRAP_DEMOTED, f"Trap veto ({trap_reason}); else would be BUY" + caveat
        return schema.FLAG_BUY_CANDIDATE, "Passed all criteria" + caveat

    return schema.FLAG_WATCHLIST, f"PEG={peg:.2f}; failed: {', '.join(failures)}" + caveat


def run_screener(db: DatabaseService) -> dict:
    rows = db.get_tickers_with_latest_financials()
    log.info("Evaluating %d tickers...", len(rows))

    counts = {
        schema.FLAG_BUY_CANDIDATE: 0,
        schema.FLAG_TRAP_DEMOTED:  0,
        schema.FLAG_WATCHLIST:     0,
        schema.FLAG_PASS:          0,
    }

    for row in rows:
        flag, notes = evaluate(row)
        db.upsert_flag(row["ticker_id"], flag, notes=notes)
        counts[flag] += 1

        if flag == schema.FLAG_BUY_CANDIDATE:
            log.info(
                "  BUY  %-10s  peg=%.2f  eps_yoy=%+.0f%%  rev=%+.0f%%  mcap=%.2e  D/E=%s",
                row["ticker"],
                row["peg_ratio"],
                (row["eps_growth_yoy"] or 0) * 100,
                (row["revenue_growth_yoy"] or 0) * 100,
                row["market_cap"] or 0,
                f"{row['debt_equity']:.2f}" if row["debt_equity"] is not None else "N/A",
            )

    log.info(
        "Done — BUY_CANDIDATE=%d  TRAP_DEMOTED=%d  WATCHLIST=%d  PASS=%d",
        counts[schema.FLAG_BUY_CANDIDATE],
        counts[schema.FLAG_TRAP_DEMOTED],
        counts[schema.FLAG_WATCHLIST],
        counts[schema.FLAG_PASS],
    )
    return counts


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
    )
    db = DatabaseService(config.DB_PATH)
    db.initialize()
    counts = run_screener(db)
    print(
        f"\nBUY_CANDIDATE={counts[schema.FLAG_BUY_CANDIDATE]}  "
        f"WATCHLIST={counts[schema.FLAG_WATCHLIST]}  "
        f"PASS={counts[schema.FLAG_PASS]}"
    )
