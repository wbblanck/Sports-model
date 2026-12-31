"""Known answers for the coverage-group layer (docs/gamesim_shells_preregistration.md, Amendment 1)."""
import json
import math

import numpy as np
import polars as pl
import pytest

from nflbet import config
from nflbet.gamesim import engine as E, shells as SH

C1, C3 = SH.TYPES.index("COVER_1"), SH.TYPES.index("COVER_3")
MZ = SH.grouping("man_zone")
POS = dict.fromkeys(("A", "B", "A2", "B2"), "WR")


def plays(weeks=20, a_man=0.5, a_zone=0.5, comp_man=0.65, comp_zone=0.65, sit_man=False, seed=0, n=40, change_after=None):
    """O meets D (80% man) in even weeks and F (20% man) in odd weeks. Receivers A and B. sit_man: man is played only on third and
    long, and A is targeted more on third and long whatever the coverage."""
    rng = np.random.default_rng(seed)
    out = []
    for w in range(1, weeks + 1):
        for off, dfn, pm in (("O", "D" if w % 2 == 0 else "F", 0.8 if w % 2 == 0 else 0.2), ("P", "F" if w % 2 == 0 else "D", 0.2 if w % 2 == 0 else 0.8)):
            sit = rng.choice([1, 4], n)
            man = (sit == 4) & (rng.random(n) < 0.9) if sit_man else rng.random(n) < pm
            pa = np.where(sit == 4, 0.7, 0.3) if sit_man else (np.where(man, a_man, a_zone) if off == "O" else np.full(n, 0.5))
            cp = rng.random(n) < (np.where(man, comp_man, comp_zone) if off == "O" else 0.65)
            if change_after and w > change_after:
                cp[:] = True
            for i in range(n):
                out.append({"season": 2022, "week": w, "game_id": f"{off}{w}", "posteam": off, "defteam": dfn,
                            "receiver_player_id": ("A" if rng.random() < pa[i] else "B") + ("" if off == "O" else "2"), "sit": int(sit[i]), "cov": C1 if man[i] else C3,
                            "sk": False, "it": False, "cp": bool(cp[i]), "att": True, "natt": True, "cy": 10.0 * cp[i]})
    return pl.DataFrame(out)


def state(d, week=30):
    return SH.states(SH.ledger(d, POS), [(2022, week)])[(2022, week)]


def test_planted_receiver_split_comes_back():
    st = state(plays(60, a_man=0.7, a_zone=0.3).filter(pl.col("posteam") == "O"), 99)
    r = SH.receiver_ratios(st, "A", MZ, 1e-6, use_pos=False)["t"]
    assert r[0] / r[1] == pytest.approx(0.7 / 0.3, rel=0.35) and r[0] > 1.2 > 0.8 > r[1]
    m, lg = SH.mixes(st, MZ)
    assert m["D"][0] > lg[0] > m["F"][0]
    assert SH.multipliers(m["D"], lg, SH.receiver_ratios(st, "A", MZ, 25))[0] > 1.05
    assert SH.multipliers(m["D"], lg, SH.receiver_ratios(st, "B", MZ, 25))[0] < 0.95


def test_no_split_gives_about_one():
    r = SH.receiver_ratios(state(plays(60), 99), "A", MZ, 25)
    assert np.allclose(r["t"], 1, atol=0.08) and np.allclose(r["c"], 1, atol=0.08)


def test_a_situation_effect_is_not_mistaken_for_a_coverage_effect():
    """A gets the ball on third and long, when this league plays man. The position rate cannot explain a single player's habit, so the
    check is on the defense: a team that faces more third and long is not called a man team."""
    d = plays(40, sit_man=True)
    more = pl.concat([d, d.filter(pl.col("defteam") == "D", pl.col("sit") == 4)])
    m, lg = SH.mixes(state(more, 99), MZ)
    raw = more.group_by("defteam").agg((pl.col("cov") == C1).mean().alias("man")).sort("defteam")["man"].to_list()
    assert raw[0] - raw[1] > 0.1 and abs(m["D"][0] - m["F"][0]) < 0.03


def test_team_shift_sign_and_zero_for_an_average_defense():
    st = state(plays(60, comp_man=0.8, comp_zone=0.5), 99)
    m, lg = SH.mixes(st, MZ)
    assert SH.team_shift(st, "O", m["D"], lg, MZ, 50)["comp"] > 0.05 > -0.05 > SH.team_shift(st, "O", m["F"], lg, MZ, 50)["comp"]
    assert all(v == 0 for v in SH.team_shift(st, "O", lg, lg, MZ, 50).values())
    assert SH.multipliers(lg, lg, SH.receiver_ratios(st, "A", MZ, 10)) == (1, 1, 1)


def test_only_earlier_games_count():
    a = SH.states(SH.ledger(plays(20), POS), [(2022, 10)])[(2022, 10)]
    b = SH.states(SH.ledger(plays(20, change_after=9), POS), [(2022, 10)])[(2022, 10)]
    c = SH.states(SH.ledger(plays(20, change_after=5), POS), [(2022, 10)])[(2022, 10)]
    f = lambda s: SH.receiver_ratios(s, "A", MZ, 10)["c"].tolist() + list(s["off"]["O"]["comp"][0])  # noqa: E731
    assert f(a) == f(b) != f(c)


def test_position_only_and_unknown_player():
    st = state(plays(40, a_man=0.7, a_zone=0.3), 99)
    assert SH.receiver_ratios(st, "A", MZ, math.inf)["t"].tolist() == SH.receiver_ratios(st, "new", MZ, 25, pos="WR")["t"].tolist()


def test_roster_keeps_team_totals():
    r = {"rec_ids": ["A", "B"], "ts": np.array([0.4, 0.6]), "cshift": np.array([0.3, -0.2]), "yscale": np.array([1.2, 0.87])}
    same = SH.move_roster(r, {}, True, True)
    assert all(np.allclose(same[k], r[k]) for k in ("ts", "cshift", "yscale"))
    x = SH.move_roster(r, {"A": (1.3, 1.1, 1.1)}, True, True)
    assert x["ts"][0] > 0.4 and x["ts"].sum() == pytest.approx(1) and (x["ts"] * x["cshift"]).sum() == pytest.approx(0)
    assert r["ts"][0] == 0.4


def test_groupings_cover_every_type_once_and_wills_table():
    t = pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv")
    for name in SH.GROUPS:
        G = SH.grouping(name)
        assert (G.sum(1) == 1).all() and (G.sum(0) > 0).all()
        m, lg = SH.table_mix(t.filter(pl.col("window") == "w1-8"), G)
        assert len(m) == 32 and all(v.sum() == pytest.approx(1) for v in m.values()) and lg.sum() == pytest.approx(1)


def test_positive_completion_shift_raises_the_completion_rate():
    bt = config.ROOT / "data" / "backtests"
    tb = E.Tables(json.loads((bt / "gamesim_league.json").read_text()))
    n, rate = 3000, []
    for up in (0.0, 0.3):
        zero = {f: np.zeros((n, 2)) for f in E.FACTORS}
        off = {f: np.zeros((n, 2)) + (up if f == "comp" else 0) for f in E.FACTORS}
        st = {}
        E.simulate(tb, off, zero, ([np.array([75.0])], np.zeros(n, int)), np.full(n, 0.94), np.full(n, 2025), 0.0, seed=1, stats=st)
        rate.append(st["comp"] / (st["comp"] + st["inc"]))
    assert rate[1] > rate[0] + 0.04
