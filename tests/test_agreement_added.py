"""Rule S1, D1 and D2 beside the Agreement tracker's five flags (docs/agreement_rules.md, amendment 2026-12-24)."""
import datetime as dt

import polars as pl
import pytest

from nflbet.props import agreement as AG
from nflbet.props import agreement_added as AD

NOW, KICK = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc), "2026-12-20T18:00:00Z"
POOL = [{"player_id": "1", "name": "Garrett Wilson", "team": "NYJ"}, {"player_id": "2", "name": "Khalil Shakir", "team": "BUF"}, {"player_id": "3", "name": "Mike Wilson", "team": "NYJ"}]


def side(src, pid="1", line=4.5, s="Under", cost=0.5, name="Garrett Wilson"):
    return {"src": src, "week": 15, "game": "BUF|NYJ", "kickoff": KICK, "player_id": pid, "player": name, "market": "rec", "line": line, "side": s, "cost": cost, "venue": "Novig", "entry_utc": "2026-12-20T15:00:00Z"}


def test_s1_takes_the_official_picks_from_week_11_at_the_draftkings_price():
    r = {"start_time": KICK.replace("Z", ".000Z"), "player_id": "1", "home": "NYJ", "away": "BUF", "player": "Garrett Wilson", "market": "rec", "line": "4.5", "side": "under", "odds": "-150.0", "run_utc": "2026-12-20T15:00:00Z"}
    x = AD.s1_sides(pl.DataFrame([r, {**r, "start_time": "2026-10-04T17:00:00.000Z"}]))
    assert x.select("src", "week", "game", "side", "line", "cost", "venue").rows() == [("S1", 15, "BUF|NYJ", "Under", 4.5, 0.6, "DraftKings")]


def test_d1_and_d2_name_the_book_and_never_guess_a_player():
    b = {"week": 15, "game": "BUF|NYJ", "nkey": "garrett wilson", "market": "rec", "dk_line": 4.5, "fd_line": 5.5, "line": 5.5, "odds": -150.0, "side": "under", "run": dt.datetime(2026, 12, 20, 15, tzinfo=dt.timezone.utc)}
    x, miss = AD.dkfd_sides("D2", pl.DataFrame([b, {**b, "nkey": "someone else"}, {**b, "week": 16}]), {(15, "BUF|NYJ"): KICK}, lambda w: POOL)
    assert x.select("player_id", "line", "venue", "cost", "side").rows() == [("1", 5.5, "FanDuel", 0.6, "Under")]
    assert [m["why"] for m in miss] == ["not on either roster", "no kickoff"]
    y, _ = AD.dkfd_sides("D1", pl.DataFrame([{**b, "dk_line": 5.5, "fd_line": 4.5}]), {(15, "BUF|NYJ"): KICK}, lambda w: POOL)
    assert y["venue"].to_list() == ["DraftKings"]


def extra(*rows, catches=3.0):
    pw = pl.DataFrame({"player_id": ["1", "2"], "week": [15, 15], "team": ["NYJ", "BUF"], "receptions": [catches, 6.0]})
    return AD.graded(AG.frame(list(rows)), pl.DataFrame(), pw, NOW), pw


def test_the_locked_ledger_is_only_read_and_the_added_flags_join_the_exact_side():
    led = AG.enrich(AG.build_ledger([AG.frame([side("A"), side("M"), side("A", "2", 5.5, "Over", name="Khalil Shakir")])]), pl.DataFrame(), None, NOW)
    keep = led.clone()
    x, _ = extra(side("D1", cost=0.55), side("S1", cost=0.55), side("D2", line=5.5), side("D2", "2", 5.5, "Under", name="Khalil Shakir"))
    c = AD.combined(led, x)
    assert led.equals(keep)
    got = {(r["player_id"], r["line"], r["side"]): (r["srcs"], r["n_src"], r["phase"], r["opp"]) for r in c.iter_rows(named=True)}
    assert got == {("1", 4.5, "Under"): ("M+A+S1+D1", 4, "sample", ""), ("1", 5.5, "Under"): ("D2", 1, "added", ""),
                   ("2", 5.5, "Over"): ("A", 1, "sample", "D2"), ("2", 5.5, "Under"): ("D2", 1, "added", "A")}
    five = c.filter(pl.col("phase") != "added")
    assert AG.one_look(led)["comparisons"].keys() == AG.one_look(keep)["comparisons"].keys() and five.height == led.height
    assert AD.combined(led, None) is led


def test_results_and_profit_are_the_ledgers_own():
    x, pw = extra(side("D1", cost=0.6), side("S1", s="Over", cost=0.5))
    assert {r["src"]: (r["result"], r["profit"]) for r in x.iter_rows(named=True)} == {"D1": ("win", pytest.approx(0.4 / 0.6)), "S1": ("loss", -1.0)}
    open_ = AD.graded(AG.frame([side("D1", cost=0.6)]), pl.DataFrame(), None, NOW)
    assert open_["result"].to_list() == ["pending"]
    assert AD.regrade(open_, pw, NOW).select("result", "profit").rows() == [("win", pytest.approx(0.4 / 0.6))]
    assert AD.regrade(x, pw.with_columns(receptions=pl.lit(9.0)), NOW).equals(x)          # a graded side is kept as saved


def test_the_page_stands_without_the_added_file_and_reads_an_ungraded_side_as_open(tmp_path):
    from nflbet.site import more
    led = AG.enrich(AG.build_ledger([AG.frame([side("A")])]), pl.DataFrame(), None, NOW)
    (tmp_path / "agreement").mkdir()
    (tmp_path / "agreement/extra_2026.csv").touch()
    assert AD.load(tmp_path) is None and more.company(AD.combined(led, None)) == []
    x, pw = extra(side("D1", cost=0.6))
    led = AG.enrich(AG.build_ledger([AG.frame([side("A")])]), pl.DataFrame(), pw, NOW)
    assert more.company(AD.combined(led, x))[0]["v"] == pytest.approx(0.4 / 0.6)
    stale = AD.combined(led, x.with_columns(profit=pl.lit(None, dtype=pl.Float64)))
    assert more.company(stale) == []
