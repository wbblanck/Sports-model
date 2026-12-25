"""The paper record of the anytime touchdown rule (docs/td_forward_rules.md) on hand-worked cases."""
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import polars as pl
import pytest

from nflbet.audit import td_forward as TF

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from edge_td_test import pick, price_edges  # noqa: E402

UTC = dt.timezone.utc
T0, KICK = dt.datetime(2026, 12, 25, 0, 40, tzinfo=UTC), dt.datetime(2026, 12, 25, 1, 15, tzinfo=UTC)
GAMES = {("PHI", "HOU"): [(KICK, 2026, 16, "2026_16_HOU_PHI")]}


def row(book, american, player="A. One", update=T0 - dt.timedelta(minutes=5), **more):
    return {"market_key": "player_anytime_td", "bookmaker": book, "period": "FULL", "line": 0.5, "over_price": american, "player": player, "home_team": "Philadelphia Eagles", "away_team": "Houston Texans",
            "commence_time": "2026-12-25T01:15:00.000Z", "last_update": update.strftime("%Y-%m-%dT%H:%M:%SZ")} | more


def quotes(*rows, at=T0):
    q, why = TF.parse(list(rows), at, GAMES)
    return q.rename({"player": "player_id"}), why


def chance(p, at=T0 - dt.timedelta(hours=9), player="A. One"):
    return at, pl.DataFrame({"game_id": ["2026_16_HOU_PHI"], "player_id": [player], "p_average": [p]})


def made(q, *saved, rule="All"):
    return TF.bets(TF.with_chances(TF.offers(q, price_edges), list(saved), "p_average"), pick, rule)


def test_costs_carry_the_exchange_fees():
    assert TF.cost(150, "DraftKings") == pytest.approx(0.4)
    assert TF.cost(-150, "FanDuel") == pytest.approx(0.6)
    assert TF.cost(150, "Novig") == pytest.approx(0.4 + 0.03 * 0.4 * 0.6)
    assert TF.cost(150, "ProphetX") > 0.4


def test_parse_keeps_only_fresh_full_game_yes_prices_before_kickoff():
    q, why = quotes(row("draftkings", 150), row("fanduel", 170, period="1H"), row("betmgm", 160, line=1.5), row("betrivers", 160, update=T0 - dt.timedelta(hours=2)), row("bovada", 140, last_update=None),
                    row("novig", 165, market_key="player_pass_yds"), row("hardrock", 180), row("hardrock", 190))
    assert q["venue"].to_list() == ["DraftKings"]                              # Hard Rock has two different prices for one player
    assert why["no time or old"] == 2 and why["book with two prices for a player"] == 2
    assert quotes(row("draftkings", 150), at=KICK)[0].height == 0
    assert quotes(row("draftkings", 150, home_team="Dallas Cowboys"))[1]["no game"] == 1


def test_a_bet_needs_the_better_price_and_the_model():
    q, _ = quotes(row("draftkings", 150), row("fanduel", 200))               # break-evens 40% and 33.3%
    b = made(q, chance(0.35))
    assert b.select("venue", "side").rows() == [("FanDuel", "over")] and b["be"][0] == pytest.approx(1 / 3) and b["edge"][0] == pytest.approx(0.4 - 1 / 3)
    assert made(q, chance(0.33)).height == 0                                  # the model is below the break-even
    assert made(q, chance(0.45)).height == 1                                  # one bet, although the model would also like DraftKings' worse price
    assert made(quotes(row("fanduel", 200))[0], chance(0.60)).height == 0     # nothing to compare the price with
    assert made(q, chance(0.35, at=T0 + dt.timedelta(minutes=1))).height == 0            # the forecast came after the price


def test_first_download_wins_and_downloads_never_mix():
    early = T0 - dt.timedelta(hours=5)
    a, _ = quotes(row("draftkings", 150, update=early), at=early)
    b, _ = quotes(row("fanduel", 200))
    assert made(pl.concat([a, b]), chance(0.5)).height == 0                    # five hours apart: not one moment
    c, _ = quotes(row("draftkings", 150, update=early), row("fanduel", 200, update=early), at=early)
    d, _ = quotes(row("draftkings", 150), row("fanduel", 300))
    x = made(pl.concat([c, d]), chance(0.5))
    assert x.height == 1 and x["moment"][0] == early and x["be"][0] == pytest.approx(1 / 3)
    x = TF.later(x, pl.concat([c, d]), {"2026_16_HOU_PHI": KICK})
    assert x["close_utc"][0] == T0 and x["close_value"][0] == pytest.approx(0.4 * 3 - 1)


def test_the_newest_forecast_before_the_price_counts():
    q, _ = quotes(row("draftkings", 150), row("fanduel", 200))
    old, new = chance(0.60, at=T0 - dt.timedelta(hours=20)), chance(0.20, at=T0 - dt.timedelta(hours=2))
    assert made(q, old, new).height == 0 and made(q, old).height == 1


def test_verdict_needs_enough_bets_accuracy_and_return():
    def ledger(n, weeks, rate, be=0.3):
        won = [i % 100 < 100 * rate for i in range(n)]
        return pl.DataFrame({"season": 2027, "week": [i * weeks // n + 1 for i in range(n)], "be": be, "p": 0.35, "result": ["win" if w else "loss" for w in won], "profit": [1 / be - 1 if w else -1.0 for w in won]})
    assert TF.verdict(TF.tally(ledger(1800, 18, 0.45))) == "PASS"
    assert TF.verdict(TF.tally(ledger(1800, 18, 0.25))) == "FAIL"
    assert TF.verdict(TF.tally(ledger(90, 9, 0.9))) == "CAN'T TELL"
    t = TF.tally(ledger(1800, 18, 0.45))
    assert t["scored_rate"] == pytest.approx(0.45) and t["net_usd"] == pytest.approx(5 * (810 * (1 / 0.3 - 1) - 990), abs=0.01)


def test_every_team_of_a_real_download_is_known():
    """The feed's team names meet nflverse's codes (a real file of the S1 download)."""
    rows = json.load(gzip.open(sorted((ROOT / "data/live/parlay").glob("*.json.gz"))[-1], "rt"))
    codes = {"ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX", "KC", "LA", "LAC", "LV", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"}
    assert {TF.TEAMS.get(r[k]) for r in rows for k in ("home_team", "away_team")} <= codes


def test_no_download_before_the_start_counts_and_a_lost_record_stops(tmp_path, monkeypatch):
    import nflreadpy as nr
    import td_forward as SF
    early = tmp_path / "20261224T045900Z.json.gz"
    early.write_bytes(gzip.compress(b"[]"))
    monkeypatch.setattr(SF, "PRICES", tmp_path)
    monkeypatch.setattr(SF, "HOME", tmp_path)
    sched = pl.DataFrame({"game_id": ["2026_16_HOU_PHI"], "season": [2026], "week": [16], "game_type": ["REG"], "home_team": ["PHI"], "away_team": ["HOU"], "gameday": ["2026-12-24"], "gametime": ["20:15"]})
    assert SF.downloads(2026, sched, None, [])[1]["downloads"] == 0
    early.rename(tmp_path / "20261224T050000Z.json.gz")
    assert SF.downloads(2026, sched, None, [])[1]["downloads"] == 1
    monkeypatch.setattr(nr, "load_schedules", lambda *_: sched)
    monkeypatch.setattr(nr, "load_players", lambda: None)
    assert SF.record(2026) == 0                                          # no bets yet
    (tmp_path / "bets_2026.csv").write_text("x\n")
    with pytest.raises(AssertionError, match="on record"):
        SF.record(2026)
