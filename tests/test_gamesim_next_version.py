"""Known answers for docs/gamesim_next_version.md. Synthetic data only."""
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import next_version as NV, package as PK, teams as TM, tempo as TP, wintotal as WT
from test_gamesim_package import LG, league, world  # noqa: F401  (league is a fixture)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def inputs(gs, zv, kicks, xps, punt, pace):
    coefs = {k: {"coef": [0.5, 0.0, 0.05]} for k in WT.KEYS}
    return {"factors": {(o, w): PK.team_factors(gs, LG, zv, o, w, coefs) for o in (False, True) for w in (False, True)},
            "pace": pace, "punt": punt, "kicks": kicks, "xps": xps}


def test_it_is_the_package_plus_the_shift(league):  # noqa: F811
    gs, zv, _ = league
    games, kicks, xps, punt, pace = world(gs)
    inp = inputs(gs, zv, kicks, xps, punt, pace)
    _, package = PK.simulate(games, inp, on=NV.PIECES, sims=200)
    _, none = NV.simulate(games, inp, {}, {}, sims=200)
    assert np.array_equal(package, none)
    home = games["home_team"][0]
    shift = {(games["game_id"][0], home): {"ypc": 0.5}}                  # a large planted boost for one home team
    _, boosted = NV.simulate(games, inp, {}, shift, sims=200)
    assert boosted[0].mean() > none[0].mean() + 1                        # the games share one random stream, so only the mean is compared


def test_needs_win_totals():
    with pytest.raises(ValueError, match="win totals"):
        NV.simulate(pl.DataFrame(), {"factors": {(False, False): None}}, {}, {})


def test_shifts_are_summed_rate_by_rate():
    g = ("g", "A")
    assert NV.add({g: {"ypc": 0.5}}, {g: {"ypc": 0.25, "comp": -1.0}, ("g", "B"): {"int": 2.0}}) == {
        g: {"ypc": 0.75, "comp": -1.0}, ("g", "B"): {"int": 2.0}}


def plays(rate):
    """rate[(season, week)] = (share of A's dropbacks that are play action, same for B), 40 dropbacks each."""
    pbp, ftn = [], []
    for (season, week), (a, b) in rate.items():
        game = f"{season}_{week:02d}_A_B"
        for k, (team, other, r) in enumerate((("A", "B", a), ("B", "A", b))):
            for i in range(40):
                pid = 100 * k + i + 1
                pbp.append(dict(season=season, week=week, season_type="REG", game_id=game, play_id=pid, posteam=team, defteam=other,
                                play_type="pass", qb_dropback=1, qb_spike=0, qb_kneel=0, sack=0, qb_scramble=0, penalty=0,
                                penalty_type=None, pass_attempt=1, rush_attempt=0, down=1, two_point_attempt=0, yardline_100=60))
                ftn.append(dict(season=season, week=week, nflverse_game_id=game, nflverse_play_id=pid, n_blitzers=0,
                                is_play_action=i < round(40 * r), is_throw_away=False, is_catchable_ball=True))
    return pl.DataFrame(pbp, infer_schema_length=None), pl.DataFrame(ftn)


def test_play_action_uses_earlier_games_only():
    rate = {(2022, 1): (0.5, 0.0), (2022, 2): (0.5, 0.0), (2022, 3): (0.5, 0.0)}
    shift = NV.play_action_shift(*plays(rate))
    a3, b3 = shift[("2022_03_A_B", "A")]["ypc"], shift[("2022_03_A_B", "B")]["ypc"]
    assert a3 > 0 > b3                                                    # more play action than the league rate = a boost
    changed = dict(rate) | {(2022, 3): (0.0, 1.0)}                        # rewriting week 3 moves nothing at week 3
    again = NV.play_action_shift(*plays(changed))
    assert again[("2022_03_A_B", "A")]["ypc"] == pytest.approx(a3)


def test_comparison_scoring_on_planted_answers():
    from gamesim_next_vs_older import report
    r = np.random.default_rng(3)
    n = 400
    x = pl.DataFrame({"season": np.repeat([2022, 2023], n // 2), "week": np.tile(np.arange(1, 21), n // 20),
                      "result": r.integers(-20, 21, n), "total": r.integers(20, 71, n), "fair": r.normal(0, 7, n), "sim_total": r.normal(44, 4, n)})
    x = x.with_columns(pl.col("result").cast(pl.Float64).alias("fair_new"), (pl.col("sim_total") + 5).alias("sim_total_new"))
    out = report(x)["next_minus_older"]
    assert out["margin"]["diff"] < 0 and out["margin"]["chance_helps"] == 1.0        # the planted perfect margin is found
    assert out["total_level_removed"]["diff"] == pytest.approx(0, abs=1e-9)          # a constant shift is not an improvement


def test_an_unplayed_week_gets_the_same_pregame_numbers(league):  # noqa: F811
    """Hide the last week's counts and add it back as upcoming games: every pre-game number must equal the full-data one."""
    gs, zv, _ = league
    last = (pl.col("season") == 2017) & (pl.col("week") == gs.filter(pl.col("season") == 2017)["week"].max())
    games = gs.filter(last).sort("game_id", "team").group_by("season", "week", "game_id", maintain_order=True).agg(
        pl.col("team").first().alias("home_team"), pl.col("team").last().alias("away_team"))
    cut = TM.with_upcoming(gs.filter(~last), games)
    assert cut.height == gs.height
    coefs = {k: {"coef": [0.5, 0.0, 0.05]} for k in WT.KEYS}
    num = ["o" + f for f in TM.FACT] + ["d" + f for f in TM.FACT]
    rows = lambda f: f.filter(pl.col("game_id").is_in(games["game_id"].implode())).sort("game_id", "team")  # noqa: E731
    for opponent in (False, True):
        for win_total in (False, True):
            a, b = (rows(PK.team_factors(x, LG, zv, opponent, win_total, coefs)) for x in (gs, cut))
            assert a.height == b.height == 2 * games.height
            for c in num:
                np.testing.assert_array_equal(a[c].to_numpy(), b[c].to_numpy(), err_msg=f"{opponent} {win_total} {c}")
    tg = gs.select("season", "week", "game_id", "team", "opp", (pl.col("db") * 30.0).alias("obs"), (pl.col("run") * 31.0).alias("exp"),
                   pl.col("db").alias("n"))
    a, b = (rows(TP.tempo_factors(x, *PK.PACE_HKR)) for x in (tg, TM.with_upcoming(tg.filter(~last), games)))
    np.testing.assert_array_equal(a.select("otempo", "dtempo").to_numpy(), b.select("otempo", "dtempo").to_numpy())


def test_upcoming_games_already_played_are_not_added_twice(league):  # noqa: F811
    gs, _, _ = league
    games = gs.head(1).select("season", "week", "game_id", pl.col("team").alias("home_team"), pl.col("opp").alias("away_team"))
    assert TM.with_upcoming(gs, games).height == gs.height
    assert TM.with_upcoming(gs, None).height == gs.height
