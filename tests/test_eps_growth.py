import json

import pytest

from scanner import _calc_eps_growth, _calc_peg

# History (newest first), expected yoy, expected cagr — the required vectors from PLAN.md.
VECTORS = [
    ([1.21, 1.10, 1.00],   0.10,  0.10),
    ([2.0, -1.0, 1.0, 0.5], None, 0.5874),     # 3-year span, loss year in the middle
    ([-1.0, 2.0, 1.0],     -1.5,  None),
    ([2.0, 1.0, -3.0],     1.0,   1.0),        # 1-year span
    ([2.0, None, 1.0],     None,  0.4142),     # 2-year span across a missing year
    ([1.0],                None,  None),
]


@pytest.mark.parametrize("history, yoy, cagr", VECTORS)
def test_required_vectors(history, yoy, cagr):
    got_yoy, got_cagr, _ = _calc_eps_growth(history)
    assert got_yoy == (pytest.approx(yoy, abs=1e-4) if yoy is not None else None)
    assert got_cagr == (pytest.approx(cagr, abs=1e-4) if cagr is not None else None)


def test_loss_year_no_longer_overstates_growth_b5():
    """Old code dropped the -1.0 year and treated [2.0, 1.0, 0.5] as consecutive (CAGR 100%)."""
    _, cagr, _ = _calc_eps_growth([2.0, -1.0, 1.0, 0.5])
    assert cagr == pytest.approx(0.5874, abs=1e-4)
    assert cagr < 1.0
    peg = _calc_peg(20.0, cagr)
    assert peg == pytest.approx(20.0 / 58.74, abs=1e-3)       # old code would give 0.2


def test_avg_uses_only_pairs_with_a_positive_base():
    # pairs: (2.0 vs -1.0) base<0 skipped; (-1.0 vs 1.0) -> -2.0; (1.0 vs 0.5) -> +1.0
    _, _, avg = _calc_eps_growth([2.0, -1.0, 1.0, 0.5])
    assert avg == pytest.approx((-2.0 + 1.0) / 2)
    assert _calc_eps_growth([1.0, -1.0])[2] is None            # no usable pair
    assert _calc_eps_growth([1.21, 1.10, 1.00])[2] == pytest.approx(0.10)


@pytest.mark.parametrize("history", [[], [None], [None, None, None], [0.0, 0.0], [-1.0, -2.0]])
def test_degenerate_histories_give_none(history):
    assert _calc_eps_growth(history) == (None, None, None)


def test_flat_or_declining_earnings_have_non_positive_cagr_and_no_peg():
    _, cagr, _ = _calc_eps_growth([1.0, 1.0, 1.0])
    assert cagr == 0.0 and _calc_peg(10.0, cagr) is None
    _, cagr, _ = _calc_eps_growth([0.8, 1.0])
    assert cagr < 0 and _calc_peg(10.0, cagr) is None


def test_scan_stores_growth_from_the_history_with_gaps(monkeypatch, seeded_db):
    from tests.test_scanner import install_fake
    import scanner
    tid = seeded_db.get_ticker_by_symbol("NEWA")["id"]
    install_fake(monkeypatch, eps=(2.0, -1.0, 1.0, 0.5))
    assert scanner.scan_ticker("NEWA", tid, seeded_db) == "OK"
    fin = seeded_db.get_latest_financials(tid)
    assert json.loads(fin["eps_history"]) == [2.0, -1.0, 1.0, 0.5]
    assert fin["eps_growth_yoy"] is None
    assert fin["eps_growth_cagr"] == pytest.approx(0.5874, abs=1e-4)
