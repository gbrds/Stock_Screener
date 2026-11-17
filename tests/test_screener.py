import pytest

from db import schema
from screener import compute_trap, evaluate


def row(**over):
    """A financials row that passes every criterion; override what a test needs."""
    base = {
        "peg_ratio": 0.8, "peg_ratio_forward": 0.8,
        "revenue_growth_yoy": 0.10, "eps_growth_cagr": 0.20, "eps_growth_yoy": 0.15,
        "market_cap": 5e9, "avg_volume": 1_000_000, "debt_equity": 0.5,
    }
    return {**base, **over}


# ── evaluate() — one hand-built row per flag ─────────────────────────────────

def test_evaluate_buy_candidate():
    flag, notes = evaluate(row())
    assert flag == schema.FLAG_BUY_CANDIDATE
    assert notes.startswith("Passed all criteria")


def test_evaluate_trap_demoted():
    flag, notes = evaluate(row(eps_growth_yoy=-0.05))
    assert flag == schema.FLAG_TRAP_DEMOTED
    assert "eps_yoy<0" in notes


def test_evaluate_watchlist_when_secondary_criterion_fails():
    flag, notes = evaluate(row(market_cap=1e8))
    assert flag == schema.FLAG_WATCHLIST
    assert "mcap" in notes


@pytest.mark.parametrize("peg", [None, 0.3, 2.5])
def test_evaluate_pass_when_peg_missing_or_out_of_range(peg):
    flag, _ = evaluate(row(peg_ratio=peg))
    assert flag == schema.FLAG_PASS


# ── compute_trap() ────────────────────────────────────────────────────────────

def test_trap_eps_yoy_negative():
    assert compute_trap(row(eps_growth_yoy=-0.01)) == (True, "eps_yoy<0")


def test_trap_forward_peg_non_positive():
    assert compute_trap(row(peg_ratio_forward=0.0)) == (True, "fwd_peg<=0")
    assert compute_trap(row(peg_ratio_forward=-1.0)) == (True, "fwd_peg<=0")


def test_trap_forward_decelerates_more_than_half_again():
    assert compute_trap(row(peg_ratio=0.8, peg_ratio_forward=1.3)) == (True, "fwd_decel")
    # exactly 1.5x is not "more than"
    assert compute_trap(row(peg_ratio=0.8, peg_ratio_forward=1.2)) == (False, None)


def test_trap_reasons_combine():
    trapped, reason = compute_trap(row(eps_growth_yoy=-0.2, peg_ratio_forward=-0.5))
    assert trapped and reason == "eps_yoy<0, fwd_peg<=0"


def test_trap_missing_forward_data_is_not_a_trap():
    assert compute_trap(row(peg_ratio_forward=None)) == (False, None)
    assert compute_trap(row(peg_ratio_forward=None, eps_growth_yoy=None)) == (False, None)
    # forward present but trailing PEG missing: decel check can't run
    assert compute_trap(row(peg_ratio=None, peg_ratio_forward=5.0)) == (False, None)


# ── seeded data covers every flag ─────────────────────────────────────────────

def test_seeded_db_covers_every_flag(seeded_db):
    stats = seeded_db.get_scan_stats()
    assert stats["buy"] == 2 and stats["trap"] == 2 and stats["watch"] == 3
    assert stats["error"] == 1
    assert seeded_db.browse_ticker_count(flag=schema.FLAG_PASS) == 3
    assert len(seeded_db.get_all_holdings()) == 1
    assert len(seeded_db.get_watchlist_with_financials()) == 1
