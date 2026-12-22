"""Known-answer checks for the tracking grader (docs/props_tracking_rules.md)."""
import datetime as dt
import sys

import numpy as np
import polars as pl

from nflbet.config import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import props_track_grade as G  # noqa: E402
import engine_b_tune as T  # noqa: E402
from nflbet.engine import forecast as FO, scoring as S  # noqa: E402


def test_hist_cdf_hand_case():
    f = G.hist_cdf(np.array([0, 1, 2]), np.array([1, 1, 2]), 3)
    assert np.allclose(f, [0.25, 0.5, 1.0, 1.0])
    f = G.hist_cdf(np.array([1, 9]), np.array([3, 1]), 3)                       # one run above the grid stays beyond F(K)
    assert np.allclose(f, [0, 0.75, 0.75, 0.75])


def _setup(market="pass_att"):
    kmax = T.KMAX[market]
    col = FO.MARKETS[market]
    keys = {"game_id": ["2026_14_BUF_NE"] * 3, "player_id": ["a", "b", "c"]}
    # every run of the engine says 30; the tracked model is a point mass at 28 (cdf 0 below, 1 from 28); baseline mean 25
    eng = pl.DataFrame({"game_id": keys["game_id"], "player_id": keys["player_id"], "value": [30] * 3, "count": [4000] * 3})
    cdf = [[0.0] * 28 + [1.0] * (kmax + 1 - 28)] * 3
    fc = pl.DataFrame({**keys, "cdf": cdf})
    bl = pl.DataFrame({**keys, "size": [10.0] * 3, "base_mean": [25.0] * 3})
    pw = pl.DataFrame({"game_id": keys["game_id"][:2], "player_id": ["a", "b"], col: [28, 40]})            # c did not play: void
    return market, fc, bl, eng, pw


def test_score_market_known_values_and_void():
    market, fc, bl, eng, pw = _setup()
    res, drops = G.score_market(market, fc, bl, eng, pw)
    assert res.height == 2 and drops["void (did not play)"] == 1
    r = res.sort("player_id")
    assert r["model"][0] == 0.0                                  # the point mass is exactly right for player a
    assert abs(r["b11"][0] - 2.0) < 1e-9                          # a point mass at 30 against an outcome of 28: two steps wrong
    assert abs(r["model"][1] - 12.0) < 1e-9 and abs(r["b11"][1] - 10.0) < 1e-9
    assert (r["week"] == 14).all()


def test_rec_compares_b11_with_itself_only_against_baseline():
    market, fc, bl, eng, pw = _setup("rec")
    res, _ = G.score_market(market, fc, bl, eng, pw)
    assert (res["model"] == res["b11"]).all()
    out = G.compare({"rec": res})
    assert "rec" not in out["b11"] and "rec" in out["base"]


def test_compare_planted_signal_found_noise_not():
    rng = np.random.default_rng(3)
    n = 400
    week = np.repeat(np.arange(14, 19), n // 5)
    b11 = rng.gamma(4, 1.0, n)
    better = pl.DataFrame({"week": week, "b11": b11, "base": b11 + 1.0, "model": b11 - 0.5 + rng.normal(0, 0.05, n)})
    noise = pl.DataFrame({"week": week, "b11": b11, "base": b11, "model": b11 + rng.normal(0, 0.5, n)})
    out = G.compare({"pass_att": better, "rush_att": noise})
    assert out["b11"]["pass_att"]["reject"] and out["base"]["pass_att"]["reject"]
    assert not out["b11"]["rush_att"]["reject"] and not out["base"]["rush_att"]["reject"]
    assert out["b11"]["pass_att"]["mde_80"] > 0


def test_a_worse_model_is_never_a_rejection_in_its_favour():
    week = np.repeat(np.arange(14, 19), 20)
    base = np.linspace(1, 3, 100)
    worse = pl.DataFrame({"week": week, "b11": base, "base": base, "model": base + 0.5})
    out = G.compare({"pass_att": worse})
    assert out["b11"]["pass_att"]["mean"] > 0 and not out["b11"]["pass_att"]["reject"]


def test_crps_of_histogram_matches_samples_estimator():
    rng = np.random.default_rng(1)
    x = rng.poisson(6, 4000)
    v, c = np.unique(x, return_counts=True)
    cdf = G.hist_cdf(v, c, 40)
    assert abs(S.crps(cdf[None, :], np.array([5.0]))[0] - S.crps_samples(x[None, :], np.array([5.0]))[0]) < 0.01


def test_four_markets_are_tracked_as_b11_and_two_as_tabpfn():
    assert set(G.B11_ONLY) == {"pass_yds", "rush_yds", "rec", "rec_yds"}
    assert G.SOURCES["pass_att"] == G.SOURCES["rush_att"] == ("tabpfn_forecasts", "T-props-1")


def _sched(rows):
    cols = ["game_id", "season", "week", "game_type", "gameday", "gametime", "home_team", "away_team"]
    return pl.DataFrame([dict(zip(cols, r)) for r in rows])


def test_week18_over_waits_a_day_after_the_last_kickoff():
    s = _sched([("2026_17_A_B", 2026, 17, "REG", "2027-01-03", "13:00", "KC", "BUF"),
                ("2026_18_A_B", 2026, 18, "REG", "2027-01-09", "16:30", "KC", "BUF"),
                ("2026_18_C_D", 2026, 18, "REG", "2027-01-10", "20:20", "NE", "MIA")])
    at = lambda t: dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
    assert not G.week18_over(s, at("2027-01-09T23:00"))          # only the first week-18 game has kicked off
    assert not G.week18_over(s, at("2027-01-12T01:00"))          # under a day after 20:20 ET (01:20 UTC on the 11th + 24 h)
    assert G.week18_over(s, at("2027-01-12T01:30"))
    assert not G.week18_over(s.filter(pl.col("week") == 17), at("2027-02-01T00:00"))      # no week-18 game listed


def test_run_once_refuses_until_complete_and_needs_no_tabpfn_week(monkeypatch, tmp_path, capsys):
    import nflreadpy as nr
    from nflbet.engine.data import nflverse as N
    ran = []
    games = [f"2026_{w}_A_B" for w in G.WEEKS]
    over = _sched([(g, 2026, w, "REG", "2020-01-05", "13:00", "KC", "BUF") for g, w in zip(games, G.WEEKS)])
    ahead = over.with_columns(pl.lit("2099-01-05").alias("gameday"))
    full, short = pl.DataFrame({"game_id": games}), pl.DataFrame({"game_id": games[:-1]})
    seen = {"sched": ahead, "stats": full, "snaps": full}
    monkeypatch.setattr(nr, "load_schedules", lambda seasons: seen["sched"])
    monkeypatch.setattr(nr, "load_player_stats", lambda seasons: seen["stats"])
    monkeypatch.setattr(nr, "load_snap_counts", lambda seasons: seen["snaps"])
    monkeypatch.setattr(N, "read", lambda table: None)
    monkeypatch.setattr(G, "run", lambda weeks, players: (ran.append(weeks) or {"markets": {}, "drops": {}, "tests": {}}, {}))
    monkeypatch.setattr(G.subprocess, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    monkeypatch.setattr(G, "LIVE", tmp_path)                      # no TabPFN forecast for any week
    monkeypatch.setattr(G, "RESULT", tmp_path / "grade.json")
    monkeypatch.setattr(G, "REPORT", tmp_path / "grade.md")
    monkeypatch.setattr(sys, "argv", ["props_track_grade.py", "--run-once"])
    for w in G.WEEKS:
        d = tmp_path / "engine_forecasts" / f"2026_w{w:02d}"
        d.mkdir(parents=True)
        (d / "forecasts.parquet").touch()

    def refused():
        return G.main() == 1 and not ran and not (tmp_path / "grade.json").exists()

    assert refused()                                              # week 18 not over
    seen["sched"] = over
    for key in ("stats", "snaps"):
        seen[key] = short
        assert refused() and "for 1 games" in capsys.readouterr().out
        seen[key] = full
    last = tmp_path / "engine_forecasts" / "2026_w18" / "forecasts.parquet"
    last.unlink()
    assert refused() and "week 18" in capsys.readouterr().out
    last.touch()
    assert G.main() == 0 and ran == [G.WEEKS] and (tmp_path / "grade.json").exists()
    assert G.main() == 1 and len(ran) == 1                        # refused the second time
