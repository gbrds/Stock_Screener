import json
import logging
import math
from dataclasses import dataclass
from datetime import date

import yfinance as yf

import config
from db import DatabaseService
from db import schema
from screener import compute_trap, evaluate

log = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def _safe_div(a, b) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def _extract_eps_history(fin_df) -> list[float | None]:
    """Annual Diluted EPS values, newest first (yfinance column order). A missing year
    stays as None so list positions keep meaning years."""
    if fin_df is None or fin_df.empty or 'Diluted EPS' not in fin_df.index:
        return []
    return [_safe_float(v) for v in fin_df.loc['Diluted EPS'].values]


def _extract_fcf(cashflow_df) -> float | None:
    """Most recent annual Free Cash Flow from the cashflow statement."""
    if cashflow_df is None or cashflow_df.empty or 'Free Cash Flow' not in cashflow_df.index:
        return None
    series = cashflow_df.loc['Free Cash Flow'].dropna()
    return _safe_float(series.iloc[0]) if not series.empty else None


def _calc_eps_growth(h: list[float | None]) -> tuple:
    """
    h: annual EPS, newest first, None for a missing year (positions are years — a loss
    year is NOT dropped, so growth is never computed across a gap as if it were adjacent).
    Returns (yoy, cagr, avg); any metric that can't be calculated is None.

      yoy  — (h0 - h1) / h1 when h1 > 0. A negative h0 gives a large negative yoy, which
             is correct and feeds the trap veto.
      cagr — needs h0 > 0. Uses the oldest positive year h[j] (j >= 1) and the real span
             j:  (h0 / h[j]) ** (1/j) - 1.
      avg  — mean adjacent-year growth over pairs whose base year is > 0.
    """
    def positive(i):
        return i < len(h) and h[i] is not None and h[i] > 0

    yoy = None
    if positive(1) and h[0] is not None:
        yoy = (h[0] - h[1]) / h[1]

    cagr = None
    if positive(0):
        j = max((i for i in range(1, len(h)) if positive(i)), default=None)
        if j is not None:
            cagr = (h[0] / h[j]) ** (1 / j) - 1

    rates = [
        (h[i] - h[i + 1]) / h[i + 1]
        for i in range(len(h) - 1)
        if h[i] is not None and positive(i + 1)
    ]
    avg = sum(rates) / len(rates) if rates else None

    return yoy, cagr, avg


def _calc_peg(pe: float | None, eps_growth: float | None) -> float | None:
    """PEG = P/E ÷ (EPS growth as %). Returns None if growth ≤ 0."""
    if pe is None or eps_growth is None or eps_growth <= 0:
        return None
    return pe / (eps_growth * 100)


# ── Core pull ─────────────────────────────────────────────────────────────────

PULL_OK       = "OK"
PULL_UNUSABLE = "UNUSABLE"   # permanent for this scan: not an equity, no market cap, too little EPS history
PULL_FAILED   = "FAILED"     # possibly transient: exception, rate limit, empty/degraded response


@dataclass
class PullResult:
    outcome: str
    data: dict | None = None
    sector: str | None = None
    industry: str | None = None
    reason: str | None = None


def pull_ticker_data(symbol: str) -> PullResult:
    """
    Pull and process yfinance data for one symbol. Never raises.
    OK       — data/sector/industry filled in
    UNUSABLE — the ticker will never produce a screenable row (reason says why)
    FAILED   — we could not tell; the caller must not overwrite what it already knows
    """
    try:
        t    = yf.Ticker(symbol)
        info = t.info

        if not info:
            return PullResult(PULL_FAILED, reason="empty info")

        quote_type = info.get('quoteType')
        if quote_type is not None and quote_type != 'EQUITY':
            return PullResult(PULL_UNUSABLE, reason=f"Not an equity (quoteType={quote_type})")
        if info.get('marketCap') is None:
            if quote_type is None:
                # Neither field present: looks like a degraded response, not a real "no market cap".
                return PullResult(PULL_FAILED, reason="info has neither quoteType nor marketCap")
            return PullResult(PULL_UNUSABLE, reason="No market cap")

        eps_history = _extract_eps_history(t.financials)   # an exception here is a FAILED pull

        usable_years = len([e for e in eps_history if e and e > 0])
        if usable_years < config.MIN_FISCAL_YEARS:
            return PullResult(
                PULL_UNUSABLE,
                reason=f"Insufficient EPS history ({usable_years} positive year(s), need {config.MIN_FISCAL_YEARS})",
            )

        try:
            fcf = _extract_fcf(t.cashflow)
        except Exception:
            fcf = None

        eps_yoy, eps_cagr, eps_avg = _calc_eps_growth(eps_history)
        pe         = _safe_float(info.get('trailingPE'))
        forward_pe = _safe_float(info.get('forwardPE'))

        # ── Stage-1 earnings-quality / trend confirmers (all cheap info reads) ──
        net_income = _safe_float(info.get('netIncomeToCommon'))
        total_debt = _safe_float(info.get('totalDebt'))
        total_cash = _safe_float(info.get('totalCash'))
        net_debt   = (total_debt - total_cash) if (total_debt is not None and total_cash is not None) else None
        price      = _safe_float(info.get('currentPrice'))
        high_52w   = _safe_float(info.get('fiftyTwoWeekHigh'))

        data = {
            'scan_date':          date.today().isoformat(),
            'pe_ratio':           pe,
            'eps_ttm':            _safe_float(info.get('trailingEps')),
            'eps_growth_yoy':     eps_yoy,
            'eps_growth_cagr':    eps_cagr,
            'eps_growth_avg':     eps_avg,
            'peg_ratio':          _calc_peg(pe, eps_cagr),
            'peg_ratio_forward':  _calc_peg(forward_pe, eps_cagr),
            'revenue_ttm':        _safe_float(info.get('totalRevenue')),
            'revenue_growth_yoy': _safe_float(info.get('revenueGrowth')),
            'debt_equity':        _safe_div(_safe_float(info.get('debtToEquity')), 100),
            'free_cash_flow':     fcf,
            'market_cap':         _safe_float(info.get('marketCap')),
            'avg_volume':         info.get('averageVolume'),
            'gross_margins':      _safe_float(info.get('grossMargins')),
            'operating_margins':  _safe_float(info.get('operatingMargins')),
            'return_on_equity':   _safe_float(info.get('returnOnEquity')),
            'fcf_conversion':     _safe_div(fcf, net_income),                       # <0.7 → paper profits
            'net_debt_ebitda':    _safe_div(net_debt, _safe_float(info.get('ebitda'))),  # >3 → fragile
            'return_on_assets':   _safe_float(info.get('returnOnAssets')),          # ROE−ROA gap → leverage
            'pct_from_52w_high':  (price / high_52w - 1) if (price is not None and high_52w) else None,
            'eps_history':        json.dumps(eps_history),
        }

        # Trap veto, computed from fields just assembled — stored as columns so the
        # BUY_CANDIDATE vs TRAP_DEMOTED cohorts stay comparable in a later backtest.
        trapped, trap_reason = compute_trap(data)
        data['trap_flag']   = 1 if trapped else 0
        data['trap_reason'] = trap_reason

        return PullResult(PULL_OK, data=data, sector=info.get('sector'), industry=info.get('industry'))

    except Exception as e:
        log.warning("%s: pull failed — %s", symbol, e)
        return PullResult(PULL_FAILED, reason=str(e))


# ── Single ticker scan ────────────────────────────────────────────────────────

def scan_ticker(symbol: str, ticker_id: int, db: DatabaseService) -> str:
    """
    Scan one ticker: pull data, store financials, update ticker metadata.
    Returns 'OK', 'SKIP', 'FAIL' or 'ERROR'.
      OK    — financials stored and ticker flagged
      SKIP  — unusable ticker (flag ERROR with the reason); permanent for this scan
      FAIL  — the fetch failed, possibly transiently. An existing flag is left alone
              (only a ticker with no flag at all gets ERROR 'fetch failed'); the caller
              may retry.
      ERROR — unexpected exception in DB operations

    Flagging happens here, per ticker, the moment its financials land — so flags
    stay correct even if the scan is paused, stopped, or crashes partway. The
    standalone screener.py remains as a "re-flag everything" pass.
    """
    try:
        result = pull_ticker_data(symbol)

        if result.outcome == PULL_UNUSABLE:
            db.upsert_flag(ticker_id, schema.FLAG_ERROR, notes=result.reason)
            return 'SKIP'

        if result.outcome == PULL_FAILED:
            log.warning("%s: fetch failed — %s", symbol, result.reason)
            if db.get_flag(ticker_id) is None:
                db.upsert_flag(ticker_id, schema.FLAG_ERROR, notes="fetch failed")
            return 'FAIL'

        data = result.data
        db.update_ticker_metadata(ticker_id, result.sector, result.industry)
        db.insert_financials(ticker_id, data)

        flag, notes = evaluate(data)
        db.upsert_flag(ticker_id, flag, notes=notes)

        return 'OK'

    except Exception as e:
        log.error("%s: DB error — %s", symbol, e)
        return 'ERROR'


# ── Test run ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%H:%M:%S",
    )

    db = DatabaseService(config.DB_PATH)
    db.initialize()

    all_tickers = db.get_all_tickers()
    sample      = all_tickers[:30]

    log.info("Testing scanner on %d tickers...\n", len(sample))
    counts = {'OK': 0, 'SKIP': 0, 'FAIL': 0, 'ERROR': 0}

    for row in sample:
        status = scan_ticker(row['ticker'], row['id'], db)
        counts[status] += 1
        fin = db.get_latest_financials(row['id'])
        if fin:
            log.info(
                "  %-10s OK    pe=%-7s peg=%-6s eps_yoy=%-7s mcap=%s",
                row['ticker'],
                f"{fin['pe_ratio']:.1f}" if fin['pe_ratio'] else "N/A",
                f"{fin['peg_ratio']:.2f}" if fin['peg_ratio'] else "N/A",
                f"{fin['eps_growth_yoy']:.0%}" if fin['eps_growth_yoy'] else "N/A",
                f"{fin['market_cap']:.2e}" if fin['market_cap'] else "N/A",
            )
        else:
            log.info("  %-10s %s", row['ticker'], status)

    print(
        f"\nResults — {len(sample)} tickers:  "
        f"OK={counts['OK']}  SKIP={counts['SKIP']}  FAIL={counts['FAIL']}  ERROR={counts['ERROR']}"
    )
