"""Known answers for the edge audit's arithmetic."""
import datetime as dt

import numpy as np
import polars as pl
import pytest

from nflbet.audit import core as C
from nflbet.engine.data import player_week as PW
from nflbet.quant import odds as O


@pytest.fixture(autouse=True)
def positions_put_back(monkeypatch):
    """edge_frame.stats (locked with the audit) widens this shared list; without this, tests that run later see fullbacks in it."""
    monkeypatch.setattr(PW, "POSITIONS", PW.POSITIONS)

KEY = {"season": 2025, "week": 3, "game_id": "g", "player_id": "p", "market": "rec"}


def quotes(rows, **k):
    return pl.DataFrame([{**KEY, **k, "line": ln, "venue": v, "over": o, "under": u} for ln, v, o, u in rows])


def test_fair_matches_shared_code():
    rng = np.random.default_rng(1)
    a, hold = rng.uniform(0.3, 0.7, 200), rng.uniform(-0.01, 0.09, 200)
    b = 1 + hold - a
    F = C.fair_first(a, b)
    for i, m in enumerate(C.METHODS):
        assert np.allclose(F[i], [O.devig_over(x, y, m) for x, y in zip(a, b)], atol=1e-7), m


def test_offer_never_uses_its_own_price():
    q = quotes([(4.5, "A", 2.10, 1.80), (4.5, "B", 1.90, 1.90), (4.5, "C", 2.00, 1.80), (5.5, "D", 2.0, 1.8)])
    o = C.offers(q)
    a = o.filter(pl.col("venue") == "A", pl.col("side") == "over").row(0, named=True)
    fb, fc = 0.5, (1 / 2.0) / (1 / 2.0 + 1 / 1.8)
    assert a["n_ind"] == 2 and a["fair_proportional"] == pytest.approx((fb + fc) / 2)
    assert a["edge"] == pytest.approx(min(a[f"fair_{m}"] for m in C.METHODS) - 1 / 2.10)
    moved = C.offers(q.with_columns(pl.when(pl.col("venue") == "A").then(2.6).otherwise(pl.col("over")).alias("over")))
    m = moved.filter(pl.col("venue") == "A", pl.col("side") == "over").row(0, named=True)
    assert all(m[f"fair_{k}"] == a[f"fair_{k}"] for k in C.METHODS)
    lone = o.filter(pl.col("venue") == "D")
    assert (lone["n_ind"] == 0).all() and lone["edge"].null_count() == 2
    assert a["next_gap"] == pytest.approx(2.10 / 2.00 - 1)


def test_groups_nest_and_take_one_bet_per_prop():
    q = pl.concat([quotes([(4.5, "A", 2.2, 1.75), (4.5, "B", 1.9, 1.9), (5.5, "A", 2.4, 1.6), (5.5, "B", 2.3, 1.62)], player_id=f"p{i}") for i in range(6)])
    o = C.offers(q).with_columns(pl.when(pl.col("player_id").is_in(["p0", "p1", "p2"])).then(0.6).otherwise(0.3).alias("p"))      # p3-p5: no side liked
    got = {g: C.pick(o, g) for g in C.GROUPS}
    for d in got.values():
        assert d.unique(C.PROP).height == d.height
    assert got["PRICE ONLY"].height == 6 and set(got["BOTH"]["player_id"]) == {"p0", "p1", "p2"}
    assert (got["BOTH"]["edge"] > 0).all() and (got["BOTH"]["m_edge"] > 0).all()
    assert got["NEITHER"].height == 6
    assert C.pick(o.with_columns(pl.lit(None, dtype=pl.Float64).alias("p")), "BOTH").height == 0


def test_settle_and_money():
    d = pl.DataFrame([{**KEY, "player_id": p, "line": ln, "side": s, "be": 0.5, "venue": "A"} for p, ln, s in
                      (("w", 4.5, "over"), ("l", 4.5, "under"), ("push", 5.0, "over"), ("v", 4.5, "over"))])
    y = pl.DataFrame({"game_id": ["g"] * 3, "player_id": ["w", "l", "push"], "market": ["rec"] * 3, "y": [5.0, 5.0, 5.0]})
    s = C.settle(d.with_columns(pl.when(pl.col("player_id") == "w").then(100 / 250).otherwise(110 / 210).alias("be")), y)
    assert s["result"].to_list() == ["win", "loss", "push", "void"] and s["profit"].to_list() == pytest.approx([1.5, -1, 0, 0])
    r = C.summary(s.with_columns(pl.lit(1).alias("n_ind"), pl.lit(0.01).alias("edge"), *[pl.lit(0.5).alias(f"fair_{m}") for m in C.METHODS]), boot=False)
    assert (r["bets"], r["wins"], r["losses"], r["pushes"], r["voids"]) == (3, 1, 1, 1, 1)
    assert r["wagered_usd"] == 15 and r["net_usd"] == pytest.approx(2.5) and r["returned_usd"] == pytest.approx(17.5) and r["roi"] == pytest.approx(0.5 / 3)
    assert C.american(110 / 210) == pytest.approx(-110) and C.american(100 / 250) == pytest.approx(150)


def test_one_moment_uses_quotes_close_in_time():
    t0 = dt.datetime(2026, 11, 1, 12, tzinfo=dt.timezone.utc)
    rows = [("A", 0), ("B", 5), ("C", 10), ("A", 120), ("B", 125), ("A", 300)]
    q = pl.DataFrame([{**KEY, "line": 4.5, "venue": v, "over": 2.0 + m / 1000, "under": 1.8, "t": t0 + dt.timedelta(minutes=m)} for v, m in rows])
    d = C.one_moment(q)
    assert sorted(d["venue"]) == ["A", "B", "C"] and d["t"].max() == t0 + dt.timedelta(minutes=10)
    d = C.one_moment(q.filter(pl.col("venue") != "C"))
    assert sorted(zip(d["venue"], d["over"])) == [("A", 2.12), ("B", 2.125)]
    assert C.one_moment(q.filter(pl.col("venue") == "A")).height == 0


def make(rng, n, edge, weeks=36):
    be = rng.uniform(0.45, 0.55, n)
    win = rng.random(n) < be * (1 + edge)
    return np.where(win, 1 / be - 1, -1.0), rng.integers(0, weeks, n)


def test_planted_gain_is_found_and_noise_is_not():
    rng = np.random.default_rng(0)
    assert np.mean([C.cluster_t(*make(rng, 1500, 0.12))["p"] < 0.025 for _ in range(200)]) > 0.9
    noise = np.mean([C.cluster_t(*make(rng, 300, 0.0))["p"] < 0.05 for _ in range(4000)])
    assert 0.03 < noise < 0.07
    cover = np.mean([c["lo"] < 0 < c["hi"] for c in (C.cluster_t(*make(rng, 300, 0.0)) for _ in range(2000))])
    assert 0.93 < cover < 0.97


def test_contrast():
    rng = np.random.default_rng(3)
    hits = 0
    for _ in range(300):
        p, w = make(rng, 800, 0.0)
        hits += C.contrast(p, rng.random(800) < 0.5, w)["p"] < 0.05
    assert 0.02 < hits / 300 < 0.09
    p, w = make(rng, 4000, 0.0)
    liked = rng.random(4000) < 0.5
    r = C.contrast(p + 0.3 * liked, liked, w)
    assert r["diff"] == pytest.approx(0.3, abs=0.1) and r["p"] < 0.001


def test_corrections():
    p = {"a": 0.01, "b": 0.02, "c": 0.04, "d": 0.5}
    assert C.holm(p) == pytest.approx({"a": 0.04, "b": 0.06, "c": 0.08, "d": 0.5})
    assert C.bh(p) == pytest.approx({"a": 0.04, "b": 0.04, "c": 0.16 / 3, "d": 0.5})


def frame(profits, seasons=(2024, 2025), weeks=10):
    n = len(profits)
    return pl.DataFrame({"season": [seasons[i % len(seasons)] for i in range(n)], "week": [i // 2 % weeks + 1 for i in range(n)],
                         "market": [("rec", "rec_yds", "rush_yds")[i % 3] for i in range(n)], "result": ["win" if x > 0 else "loss" for x in profits], "profit": profits})


def test_labels():
    assert C.label(frame([0.9, -1.0] * 30)) == C.CANT
    assert C.label(frame([-1.0, -1.0, 0.9, -1.0, -1.0] * 60)) == "Negative evidence"
    assert C.label(frame(list(np.random.default_rng(5).permutation([0.9, 0.9, -1.0, 0.9, -1.0] * 60)))) == "Promising"
    rng = np.random.default_rng(2)
    assert C.label(frame(list(np.where(rng.random(400) < 0.5, 1.0, -1.0)))) in ("Inconclusive", "Negative evidence", "Promising")
    assert C.label(frame([200.0] + [-1.0] * 150)) == "Inconclusive"             # one lucky long shot


def test_shape_moves_a_chance_to_another_line():
    from scipy.stats import gamma, nbinom

    from nflbet.audit.shape import Shape
    rng = np.random.default_rng(1)
    m = rng.uniform(2, 8, 20000)
    s = Shape("rec", m, rng.negative_binomial(6, 6 / (6 + m)).astype(float))
    assert s.size[80] == pytest.approx(6, rel=0.2)
    p = [float(nbinom.sf(k, 6, 6 / (6 + 5.0))) for k in (4, 5, 3)]
    assert s.move(4.5, p[0], 5.5) == pytest.approx(p[1], abs=0.01) and s.move(4.5, p[0], 3.5) == pytest.approx(p[2], abs=0.01)
    assert s.move(4.5, p[0], 4.5) == pytest.approx(p[0], abs=1e-6)
    m = rng.uniform(20, 90, 20000)
    y = Shape("rec_yds", m, rng.gamma(2.0, m / 2.0))
    q = lambda L: float(gamma.sf(L, 2.0, scale=25.0))  # noqa: E731
    assert y.move(45.5, q(45.5), 50.5) == pytest.approx(q(50.5), abs=0.015) and y.move(45.5, q(45.5), 38.5) == pytest.approx(q(38.5), abs=0.015)


# ------------------------------------------------------------------------------------------------ spreads and totals

def _games():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
    import edge_games as G
    return G


def test_game_chances_by_hand():
    G = _games()
    pm = np.array([[0.2, 0.3, 0.5]])
    assert abs(G.beats(pm, np.array([2, 3, 7]), np.array([3.0]))[0] - 0.5 / 0.7) < 1e-12          # the push at 3 is left out
    t = G.total_dist(np.array([44.0]), np.array([13.0]))
    assert abs(G.beats(t, G.TOT, np.array([44.0]))[0] - 0.5) < 1e-3 and G.beats(t, G.TOT, np.array([40.5]))[0] > 0.6


def test_mover_moves_across_three_more_than_across_a_dead_number():
    G = _games()
    w = np.ones(G.B5.KMAX + 1)
    w[3], w[7] = 3.0, 2.0
    mv = G.Mover({"sigma": 13.4, "w": w}, 13.6)
    assert abs(mv("spread", 3.5, 0.5, 3.5) - 0.5) < 1e-6
    across_3, dead = mv("spread", 3.5, 0.5, 2.5) - 0.5, mv("spread", 12.5, 0.5, 11.5) - 0.5
    assert across_3 > 2 * dead > 0                                                                 # home giving fewer points is more likely to cover
    assert mv("total", 44.5, 0.5, 45.5) < 0.5


def test_game_strategy_sides():
    G = _games()
    o = pl.DataFrame({"market": ["spread"] * 4, "side": ["over", "under", "over", "under"], "line": [3.0, 3.0, -3.0, -3.0], "forecast": [5.0, 5.0, 5.0, 5.0], "open": [1.0] * 4})
    d = o.with_columns(G.favorite.alias("fav"), G.dog.alias("dog"), G.lean.alias("lean"), G.moved.alias("moved"))
    assert d["fav"].to_list() == [True, False, False, True] and d["dog"].to_list() == [False, True, True, False]   # line = points the home side must win by
    assert d["lean"].to_list() == [2.0, -2.0, 8.0, -8.0]
    assert d["moved"].to_list() == [2.0, -2.0, -4.0, 4.0]                                                          # home favored by more than at the open = toward home


def test_many_run_labels_match_the_label():
    rng = np.random.default_rng(3)
    n, runs = 400, 60
    week, market, season = rng.integers(1, 18, n), rng.choice(["rec", "rush_yds", "rec_yds"], n), rng.choice([2023, 2024, 2025], n)
    win = rng.random((runs, n)) < 0.57
    profit = np.where(win, 0.9, -1.0)
    got = C.promising_many(profit, season * 100 + week, market, season)
    base = pl.DataFrame({"season": season, "week": week, "market": market, "result": ["win"] * n})
    want = [C.label(base.with_columns(pl.Series("profit", x))) == "Promising" for x in profit]
    assert got.tolist() == want and 0 < sum(want) < runs


def test_closing_move_by_hand():
    import datetime as dt
    G = _games()  # noqa: F841  (puts scripts on the path)
    import edge_frame as EF
    k = {"season": [2026], "week": [10], "game_id": ["g"], "player_id": ["p"], "market": ["rec"]}
    t = dt.datetime(2026, 11, 1, tzinfo=dt.UTC)
    early = pl.DataFrame({**k, "line": [4.5], "side": ["under"], "be": [0.5]})
    q1 = pl.DataFrame({**k, "venue": ["A"], "line": [4.5], "over": [2.0], "under": [2.0], "t": [t]})
    q2 = q1.with_columns(pl.lit(2.5).alias("over"), pl.lit(5 / 3).alias("under"), pl.lit(t + dt.timedelta(hours=1)).alias("t"))
    d = EF.closing(early, q1, q2, None)
    assert abs(d["close_fair"][0] - 0.6) < 1e-9 and abs(d["clv"][0] - 0.2) < 1e-9
    assert EF.closing(early, q1, q2.with_columns(pl.lit(t).alias("t")), None)["clv"][0] is None


def _planted(seed=0, n=3000):
    """Props with a true chance; three venues price near a public guess that misses part of it. One model knows the truth, one knows nothing."""
    _games()
    import edge_run as ER
    rng = np.random.default_rng(seed)
    public = rng.uniform(0.42, 0.58, n)
    truth = np.clip(public + rng.normal(0, 0.06, n), 0.05, 0.95)
    wk, sea = rng.integers(1, 19, n), rng.choice([2024, 2025], n)
    rows, y = [], []
    for i in range(n):
        k = (int(sea[i]), int(wk[i]), f"g{sea[i]}_{wk[i]}_{i % 16}", f"p{i}", ["rec", "rush_yds", "rec_yds"][i % 3])
        for v in "ABC":
            p = np.clip(public[i] + rng.normal(0, 0.012), 0.36, 0.64)
            rows.append((*k, v, 4.5, 1 / (p + 0.022), 1 / (1 - p + 0.022)))
        y.append((k[2], k[3], k[4], 9.0 if rng.random() < truth[i] else 0.0))
    q = pl.DataFrame(rows, schema=[*C.PROP, "venue", "line", "over", "under"], orient="row")
    u = object.__new__(ER.Universe)
    u.name, u.edge, u.games, u.uses_model = "made up", "edge", False, set()
    u.strategies = {"All props": pl.lit(True)}
    u.o = C.offers(q).with_columns(pl.lit(True).alias("bettable"))
    know = dict(zip((f"p{i}" for i in range(n)), truth))
    noise = dict(zip((f"p{i}" for i in range(n)), np.clip(public + rng.normal(0, 0.06, n), 0.05, 0.95)))
    up = (u.o["side"] == "over").to_numpy()
    u.p = {name: np.where(up, 1, 0) * np.array([d[x] for x in u.o["player_id"]]) + np.where(up, 0, 1) * (1 - np.array([d[x] for x in u.o["player_id"]])) for name, d in (("truth", know), ("noise", noise))}
    u.names = ["truth", "noise"]
    return ER, u, pl.DataFrame(y, schema=["game_id", "player_id", "market", "y"], orient="row")


def test_planted_model_is_found_and_noise_is_not():
    ER, u, y = _planted()
    out = {(n, g): C.summary(ER.finish(u, b, y)) for _, n, g, b in ER.bets(u)}
    assert out[("truth", "BOTH")]["roi"] > 0.05 and out[("truth", "BOTH")]["p"] < 0.001
    assert out[("truth", "BOTH")]["bets"] < out[("-", "PRICE ONLY")]["bets"] < out[("-", "NEITHER")]["bets"] == 3000
    assert out[("noise", "MODEL ONLY")]["roi"] < 0.02 < out[("truth", "MODEL ONLY")]["roi"]
    cal, extra = ER.calibration(u, y)
    cal = {r["model"]: r for r in cal}
    assert abs(cal["truth"]["slope"] - 1) < 0.3 and cal["truth"]["gap_hi"] < 0 < cal["noise"]["gap"]
    w = extra["weights"]
    assert w[("truth", 2025)][1] > 0.7 and abs(w[("noise", 2025)][1]) < 0.35 and ("truth", 2024) not in w          # weights only from an earlier season
    assert ER.blend(u, w) == ["truth" + ER.BLEND, "noise" + ER.BLEND]


def test_luck_check_has_no_edge():
    ER, u, y = _planted(1, 1500)
    b = C.pick(u.view("noise").filter(pl.col("p").is_not_null()), "BOTH")
    rng = np.random.default_rng(0)
    u01 = {k: rng.random(400) for k in set(zip(u.o["game_id"], u.o["player_id"], u.o["market"]))}
    assert abs(ER.simulate(b, 400, u01).mean()) < 0.01


def test_logistic_recovers_known_weights():
    ER = _planted(2, 50)[0]
    rng = np.random.default_rng(1)
    X = np.column_stack([np.ones(20000), rng.normal(size=20000)])
    off = rng.normal(size=20000)
    yy = (rng.random(20000) < 1 / (1 + np.exp(-(off + X @ [0.2, 0.7])))).astype(float)
    b, V = ER.logistic(X, yy, off)
    assert np.abs(b - [0.2, 0.7]).max() < 0.06 and abs(V[1, 1] ** 0.5 - 0.02) < 0.01


def test_two_parts_are_corrected_as_one_family(tmp_path, monkeypatch):
    import edge_run as ER
    (tmp_path / "bets").mkdir()
    monkeypatch.setattr(ER, "CACHE", tmp_path)
    rng, weeks = np.random.default_rng(3), np.arange(20)
    row = lambda m, p: {"strategy": "s", "model": m, "p": p}  # noqa: E731
    one = ER.corrections([row("a", 0.01), row("b", 0.4)], {0: rng.normal(1, 1, 20), 1: rng.normal(0, 1, 20)}, weeks, "", "v1", "old")
    assert one[0]["p_holm"] == pytest.approx(0.02)
    both = ER.corrections([row("c", 0.02), row("d", 0.9)], {0: rng.normal(1, 1, 20), 1: rng.normal(0, 1, 20)}, weeks, "", "v1p2", "old")
    got = {x["model"]: x["p_holm"] for x in both}
    assert set(got) == set("abcd") and got["a"] == pytest.approx(0.04) and got["c"] == pytest.approx(0.06)


def test_quarterback_out_drops_the_team_game(monkeypatch):
    import edge_frame as EF
    x = pl.DataFrame({"season_type": "REG", "team": "AAA", "season": 2024, "week": [1, 1, 2, 3], "player_id": ["q", "b", "q", "b"], "attempts": [30, 2, 30, 30], "sacks_suffered": [2, 0, 1, 1]})
    monkeypatch.setattr(EF.N, "read", lambda *a, **k: x)
    inj = pl.DataFrame({"player_id": ["q", "b", "q"], "season": 2024, "week": [2, 3, 4], "report_status": ["Out", "Out", "Questionable"]})
    assert EF.qb_out([2024], inj).rows() == [("AAA", 2024, 2)]           # week 3: only the backup is out; week 4: the starter is only Questionable


def test_old_rules_keep_their_limits():
    import edge_run as ER
    d = pl.DataFrame({"side": "under", "venue": ["DraftKings", "ESPN BET", "DraftKings", "DraftKings"], "market": ["rec_yds", "rec_yds", "pass_td", "rec_yds"], "line": [55.5, 55.5, 2.5, 80.5], "hi": [55.5, 55.5, 2.5, 80.5],
                      "lo": [52.5, 52.5, 1.5, 50.5], "dk_line": [55.5, 55.5, 2.5, 80.5], "fd_line": [52.5, 52.5, 1.5, 50.5], "proj": [40.0, 40.0, 1.0, 40.0], "be": 0.52, "books": 2})
    at = lambda s: d.with_row_index("i").filter(ER.STRATEGIES[s])["i"].to_list()  # noqa: E731
    assert at("H1: under at the highest line when books differ") == [0]
    assert at("D1: DraftKings' line above FanDuel's, 10%+ above the projection") == [0]
    assert at("D1 at any venue posting DraftKings' line") == [0, 1]
    assert at("P1: DraftKings has the highest line, 10%+ above the projection") == [0]


def test_contrast_without_spread_does_not_crash():
    c = C.contrast(np.array([-1.0, -1.0, -1.0, -1.0]), np.array([True, True, False, False]), np.array([1, 2, 3, 4]))
    assert c["diff"] == 0 and np.isnan(c["p"])


def test_a_two_way_player_keeps_his_stats(monkeypatch):
    """Travis Hunter: a cornerback in the stats file, a receiver in the snap counts. A cornerback without offensive snaps stays out."""
    import edge_frame as EF
    from nflbet.engine.data import nflverse as N, player_week as PW
    base = {"season": 2025, "week": 7, "season_type": "REG", "game_id": "g", "team": "JAX", "opponent_team": "LA"}
    st = pl.DataFrame([{**base, "player_id": i, "position": p, **{c: 0 for c in PW.STATS}, "receptions": r, "receiving_yards": y} for i, p, r, y in (("H", "CB", 8, 101), ("C", "CB", 1, 5), ("W", "WR", 3, 30))])
    sn = pl.DataFrame([{"season": 2025, "week": 7, "game_type": "REG", "game_id": "g", "team": "JAX", "opponent": "LA", "pfr_player_id": i, "position": "WR", "offense_snaps": 40, "offense_pct": 0.7} for i in ("pH", "pW")])
    ids = pl.DataFrame({"pfr_id": ["pH", "pC", "pW"], "gsis_id": ["H", "C", "W"]})
    monkeypatch.setattr(N, "read", lambda name, seasons=None: {"player_stats": st, "snap_counts": sn, "players": ids}[name])
    got = dict(EF.value(EF.stats([2025]), "rec_yds").select("player_id", "y").iter_rows())
    assert got == {"H": 101.0, "W": 30.0}


def test_screener_takes_the_strongest_each_week():
    import edge_run as ER
    n = 4                                                               # four props: under signals 3, 2, 1, and none
    d = pl.DataFrame({"season": [2025] * n, "week": [1] * n, "market": ["rec_yds"] * n, "venue": ["DraftKings"] * n, "side": ["under"] * n, "line": [50.5] * n, "dk_line": [50.5] * n,
                      "hi": [50.5] * n, "lo": [48.5, 50.5, 50.5, 50.5], "proj": [40.0, 40.0, 50.0, 50.0], "p_sim": [0.6, 0.6, 0.6, 0.5], "nv_dk": [0.5] * n, "dk_under": [-110.0] * n, "dk_over": [-110.0] * n}).with_row_index("i")
    s = ER.STRATEGIES
    assert d.filter(s["Screener: one or more signals, none against"])["i"].to_list() == [0, 1, 2]
    assert d.filter(s["Screener: two or more signals, none against"])["i"].to_list() == [0, 1]
    assert d.filter(ER.week_rank <= 2)["i"].to_list() == [0, 1]
    assert d.filter(s["Screener: the 3 strongest each week"])["i"].to_list() == [0, 1, 2]
