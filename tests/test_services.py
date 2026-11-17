import pytest

from core import services
from core.services import NotFoundError, ValidationError


# ── symbol ────────────────────────────────────────────────────────────────────

def test_symbol_is_uppercased_and_must_exist(seeded_db):
    assert services.stock_detail(" aaaa ")["sym"] == "AAAA"
    assert services.watchlist_add("bbbb")["symbol"] == "BBBB"


@pytest.mark.parametrize("bad", ["", "   ", None, 5, "A B", "AAAA;DROP", "TOOLONGSYMBOL1", "AA/AA", "É"])
def test_symbol_rejects_malformed(seeded_db, bad):
    with pytest.raises(ValidationError):
        services.watchlist_add(bad)
    with pytest.raises(ValidationError):
        services.stock_detail(bad)


def test_symbol_must_exist_in_tickers(seeded_db):
    with pytest.raises(NotFoundError, match="Unknown symbol 'ZZZZ'"):
        services.watchlist_add("ZZZZ")
    with pytest.raises(NotFoundError):
        services.stock_detail("ZZZZ")
    with pytest.raises(NotFoundError):
        services.holding_add("ZZZZ", 1, 1)


def test_watchlist_remove_stays_lenient_for_legacy_entries(seeded_db):
    seeded_db.add_to_watchlist("brk b legacy", None)
    assert any(w["sym"] == "BRK B LEGACY" for w in services.watchlist())
    services.watchlist_remove("brk b legacy")
    assert not any(w["sym"] == "BRK B LEGACY" for w in services.watchlist())
    with pytest.raises(ValidationError):
        services.watchlist_remove("")
    with pytest.raises(ValidationError):
        services.watchlist_remove("x" * 65)


# ── watchlist note ────────────────────────────────────────────────────────────

def test_note_is_stripped_and_blank_becomes_none(seeded_db):
    services.watchlist_add("BBBB", "  hello  ")
    services.watchlist_add("PASA", "   ")
    by_sym = {w["sym"]: w for w in services.watchlist()}
    assert by_sym["BBBB"]["note"] == "hello"
    assert by_sym["PASA"]["note"] is None


def test_note_length_limit(seeded_db):
    services.watchlist_add("BBBB", "x" * 200)
    with pytest.raises(ValidationError):
        services.watchlist_add("PASA", "x" * 201)
    with pytest.raises(ValidationError):
        services.watchlist_add("PASA", 123)


# ── shares / cost ─────────────────────────────────────────────────────────────

def test_holding_numbers_accept_positive_finite(seeded_db):
    assert services.holding_add("BBBB", "2.5", 10)["ok"]
    assert services.holding_add("BBBB", 1, 0.01)["ok"]


@pytest.mark.parametrize("bad", [0, -1, -0.5, float("nan"), float("inf"), "nan", "inf", "abc", None, True, [1]])
def test_holding_numbers_reject_bad_values(seeded_db, bad):
    with pytest.raises(ValidationError):
        services.holding_add("BBBB", bad, 10)
    with pytest.raises(ValidationError):
        services.holding_add("BBBB", 10, bad)


# ── limit / offset ────────────────────────────────────────────────────────────

def test_limit_is_clamped_and_defaults(seeded_db):
    assert len(services.browse(limit=1)["rows"]) == 1
    assert len(services.browse(limit=0)["rows"]) == 1          # clamped up to 1
    assert len(services.browse(limit=-5)["rows"]) == 1
    assert len(services.browse(limit="3")["rows"]) == 3        # web passes strings
    assert len(services.browse(limit=100000)["rows"]) == 10    # clamped to 200; only 10 scanned
    assert len(services.browse()["rows"]) == 10


@pytest.mark.parametrize("bad", ["abc", "1.5x", [], True])
def test_limit_rejects_non_integers(seeded_db, bad):
    with pytest.raises(ValidationError):
        services.browse(limit=bad)


def test_offset_accepts_zero_and_positive_rejects_negative_and_garbage(seeded_db):
    assert services.browse(limit=3, offset=0)["total"] == 10
    assert len(services.browse(limit=3, offset="9")["rows"]) == 1
    for bad in (-1, "-1", "abc", True):
        with pytest.raises(ValidationError):
            services.browse(offset=bad)


# ── flag ──────────────────────────────────────────────────────────────────────

def test_flag_filter(seeded_db):
    assert services.browse(flag="BUY_CANDIDATE")["total"] == 2
    assert services.browse(flag="buy_candidate")["total"] == 2
    assert services.browse(flag="ALL")["total"] == 10
    assert services.browse(flag=None)["total"] == 10
    assert services.browse(flag="")["total"] == 10
    assert services.browse(flag="PASS")["total"] == 3


@pytest.mark.parametrize("bad", ["BUY", "x' OR '1'='1", 5])
def test_flag_rejects_unknown(seeded_db, bad):
    with pytest.raises(ValidationError):
        services.browse(flag=bad)


# ── sort ──────────────────────────────────────────────────────────────────────

def test_sort_whitelist_orders_rows(seeded_db):
    peg = [r["peg"] for r in services.browse(sort="peg", limit=200)["rows"]]
    non_null = [p for p in peg if p is not None]
    assert non_null == sorted(non_null) and peg[-1] is None          # NULLs last
    mcap = [r["mcap"] for r in services.browse(sort="mcap", limit=200)["rows"]]
    assert mcap == sorted(mcap, reverse=True)
    for key in ("pe", "eps_cagr", "rev_yoy", "from_high"):
        assert services.browse(sort=key)["total"] == 10


@pytest.mark.parametrize("bad", ["peg_ratio", "peg; DROP TABLE flags", "f.peg_ratio", "PEG", 5])
def test_sort_rejects_anything_not_whitelisted(seeded_db, bad):
    with pytest.raises(ValidationError):
        services.browse(sort=bad)


# ── q ─────────────────────────────────────────────────────────────────────────

def test_q_matches_ticker_name_or_sector_and_is_bound(seeded_db):
    assert [r["sym"] for r in services.browse(q="alpha analytics")["rows"]] == ["AAAA"]
    assert services.browse(q="Utilities")["total"] == 1
    assert services.browse(q="  AAAA  ")["total"] == 1


def test_q_wildcards_and_quotes_are_literal(seeded_db):
    assert services.browse(q="%")["total"] == 0
    assert services.browse(q="_")["total"] == 0
    assert services.browse(q="' OR 1=1 --")["total"] == 0


def test_q_length_limit_and_type(seeded_db):
    services.browse(q="x" * 50)
    with pytest.raises(ValidationError):
        services.browse(q="x" * 51)
    with pytest.raises(ValidationError):
        services.browse(q=5)


# ── misc ──────────────────────────────────────────────────────────────────────

def test_holding_delete_requires_an_integer_id(seeded_db):
    hid = services.holdings()[0]["id"]
    with pytest.raises(ValidationError):
        services.holding_delete("abc")
    services.holding_delete(hid)
    assert services.holdings() == []


def test_criteria_reads_config():
    import config
    c = services.criteria()
    assert c["peg_min"] == config.PEG_MIN and c["market_cap_min"] == config.MARKET_CAP_MIN


def test_scan_overview_shape(seeded_db):
    o = services.scan_overview()
    assert [r["sym"] for r in o["buy"]] == ["AAAA", "BBBB"]       # PEG ascending
    assert len(o["trap"]) == 2 and len(o["watch"]) == 3
    assert o["stats"]["buy"] == 2 and "last_scan" in o["stats"]


def test_export_rows_headers(seeded_db):
    rows = services.export_rows()
    assert len(rows) == 7 and list(rows[0]) == services.EXPORT_HEADERS
