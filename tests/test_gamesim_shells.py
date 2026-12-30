"""Known answers for the seven-coverage-type layer (docs/gamesim_shells_preregistration.md)."""
import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, shells as SH

C3 = SH.TYPES.index("COVER_3")


def synth(n_games=30, comp_c3=1.0, comp_other=0.0, shuffle=False, seed=0, d_c3=0.8, o_c3=0.1):
    """Offense O against defense D (heavy in Cover 3) and, alternating, team P against E (light in Cover 3)."""
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_games):
        for off, dfn, p3 in (("O", "D", d_c3), ("P", "E", o_c3)):
            cov = np.where(rng.random(40) < p3, C3, C3 - 3)
            cp = np.where(cov == C3, rng.random(40) < comp_c3, rng.random(40) < comp_other) if off == "O" else rng.random(40) < 0.65
            if shuffle:
                cov = rng.permutation(cov)
            r = {"season": 2022, "week": g + 1, "game_id": f"{off}{g}", "posteam": off, "defteam": dfn}
            for c, v in (("cp", cp), ("natt", np.ones(40)), ("it", np.zeros(40)), ("att", np.ones(40)), ("sk", np.zeros(40)),
                         ("db", np.ones(40)), ("cy", cp * 10.0)):
                for i in range(SH.T):
                    r[f"{c}_{i}"] = float(np.asarray(v, float)[cov == i].sum())
            rows.append(r)
    return pl.DataFrame(rows)


def _shift(tg, dfn):
    out = SH.pregame(tg, [200], upcoming=[(2022, 40, "x", "O", dfn)])
    return out["shift"][200][("x", "O")], out


def test_planted_split_has_the_right_sign_and_size():
    heavy, out = _shift(synth(), "D")
    light, _ = _shift(synth(), "E")
    assert heavy["comp"] > 0.2 and light["comp"] < -0.2
    m, league = out["mix"][("x", "O")]
    h = SH._arr(synth().filter(pl.col("posteam") == "O").to_dicts())
    d = SH.splits(h, 2022, 200, SH._per_db(synth().to_dicts())[1])      # 30 earlier weeks = all of synth
    assert heavy["comp"] == float(((m - league) * d["comp"]).sum())
    assert abs(m.sum() - 1) < 1e-9 and abs(league.sum() - 1) < 1e-9 and m[C3] > league[C3]


def test_shuffled_labels_give_about_zero():
    s, _ = _shift(synth(shuffle=True), "D")
    assert abs(s["comp"]) < 0.05


def test_league_average_defense_gives_zero():
    d = {f: np.arange(SH.T, dtype=float) for f in SH.RATES}
    m = np.full(SH.T, 1 / SH.T)
    assert all(abs(v) < 1e-12 for v in SH.shift_of(m, m, d).values())
    assert SH.multiplier(m, m, np.arange(1, SH.T + 1, dtype=float)) == 1


def test_only_earlier_games_count():
    a = SH.pregame(synth(30), [200])["shift"][200]
    changed = synth(30).with_columns(*[pl.when(pl.col("week") > 10).then(pl.col(f"cp_{i}") * 0).otherwise(pl.col(f"cp_{i}")).alias(f"cp_{i}")
                                       for i in range(SH.T)])
    b = SH.pregame(changed, [200])["shift"][200]
    assert all(a[(f"O{g}", "O")] == b[(f"O{g}", "O")] for g in range(11))
    assert a[("O20", "O")] != b[("O20", "O")]


def test_wills_table_scaled_to_one_and_every_team_once():
    t = pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv")
    for window in ("w1-8", "w9-16"):
        m, league = SH.table_mix(t.filter(pl.col("window") == window))
        assert len(m) == 32 and all(abs(v.sum() - 1) < 1e-9 for v in m.values()) and abs(league.sum() - 1) < 1e-9


def _receiver_rows():
    """A takes 60% of Cover 3 targets and 30% of the others; B the rest."""
    rows = []
    for g in range(10):
        for pid, c3, other in (("A", 12, 6), ("B", 8, 14)):
            r = {"season": 2022, "week": g + 1, "game_id": f"g{g}", "posteam": "O", "player_id": pid}
            for p in ("t", "tt", "c", "y"):
                for i in range(SH.T):
                    r[f"{p}_{i}"] = 0
            for i, n in ((C3, c3), (C3 - 3, other)):
                r[f"t_{i}"], r[f"tt_{i}"], r[f"c_{i}"], r[f"y_{i}"] = n, 20, n, n * 10
            rows.append(r)
    return pl.DataFrame(rows)


def test_planted_favorite_against_one_type():
    rr = SH.receiver_ratios(_receiver_rows(), [20], weeks=[(2022, 30)])[20][(2022, 30)]
    heavy, light = np.zeros(SH.T), np.zeros(SH.T)
    heavy[C3], heavy[C3 - 3], light[C3], light[C3 - 3] = 0.8, 0.2, 0.2, 0.8
    league = (heavy + light) / 2
    assert SH.multiplier(heavy, league, rr["A"][2]) > 1.1 > 1 > SH.multiplier(light, league, rr["A"][2])
    roster = {"rec_ids": ["A", "B"], "ts": np.array([0.45, 0.55]), "cshift": np.zeros(2), "yscale": np.ones(2)}
    out = SH.rosters({(2022, 30, "O"): roster}, {(2022, 30): rr}, {("x", "O"): (heavy, league)}, {(2022, 30, "O"): "x"})
    new = out[(2022, 30, "O")]
    assert new["ts"][0] > 0.45 and abs(new["ts"].sum() - 1) < 1e-9
    assert abs((new["ts"] * new["yscale"]).sum() - 1) < 1e-9 and roster["ts"][0] == 0.45


def test_positive_completion_shift_raises_the_completion_rate():
    bt = config.ROOT / "data" / "backtests"
    tb = E.Tables(json.loads((bt / "gamesim_league.json").read_text()))
    n = 3000
    rate = []
    for up in (0.0, 0.3):
        zero = {f: np.zeros((n, 2)) for f in E.FACTORS}
        off = {f: np.zeros((n, 2)) for f in E.FACTORS}
        off["comp"] = off["comp"] + up
        st = {}
        E.simulate(tb, off, zero, ([np.array([75.0])], np.zeros(n, int)), np.full(n, 0.94), np.full(n, 2025), 0.0, seed=1, stats=st)
        rate.append(st["comp"] / (st["comp"] + st["inc"]))
    assert rate[1] > rate[0] + 0.04
