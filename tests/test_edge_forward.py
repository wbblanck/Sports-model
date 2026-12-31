"""The paper record of F1, F2 and F4 (docs/edge_forward_rules.md) on hand-worked cases."""
import datetime as dt

import numpy as np
import polars as pl
import pytest

from nflbet.audit import core as C, forward as FW

UTC = dt.timezone.utc
T0, KICK = dt.datetime(2026, 12, 24, 12, 0, tzinfo=UTC), dt.datetime(2026, 12, 25, 1, 15, tzinfo=UTC)
MOVE = lambda m, l0, p0, l1: p0 - 0.05 * (l1 - l0)  # noqa: E731


def quote(venue, over, under, minute=0, line=4.5, t=None, player="p1", market="rec"):
    return {"season": 2026, "week": 16, "game_id": "g", "player_id": player, "market": market, "venue": venue, "line": line, "over": over, "under": under,
            "t": t or T0 + dt.timedelta(minutes=minute)}


def table(*rows):
    return pl.DataFrame(list(rows), schema_overrides={"t": pl.Datetime("us", "UTC"), "over": pl.Float64, "under": pl.Float64})


def chances(p_average, p_tprops1=None, at=None, line=4.5):
    return at or T0 - dt.timedelta(hours=1), pl.DataFrame({"game_id": ["g"], "player_id": ["p1"], "market": ["rec"], "line": [line], "p_average": [p_average], "p_tprops1": [p_tprops1]},
                                                          schema_overrides={"p_tprops1": pl.Float64})


def made(q, *saved):
    return FW.bets(FW.with_chances(FW.offers(FW.moments(q)), list(saved)))


EVEN = (1.9091, 1.9091)                                # -110 both sides: fair 50%, break-even 52.4%


def test_both_edges_are_needed_and_f1_needs_two_other_books():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))      # over at 2.10 breaks even at 47.6%, fair 50%
    b = made(q, chances(0.55))
    assert b.select("rule", "side", "venue", "line").rows() == [("F1", "over", "Novig", 4.5)]
    assert b["be"][0] == pytest.approx(1 / 2.10) and b["edge"][0] == pytest.approx(0.5 - 1 / 2.10, abs=1e-6)
    assert made(q, chances(0.45)).height == 0                                # the model does not like the over at 47.6%; the unders are not cheap
    assert made(q.filter(pl.col("venue") != "FanDuel"), chances(0.55)).height == 0          # one other book: not F1, and an over is not F2


def test_f2_takes_unders_with_one_other_book():
    q = table(quote("DraftKings", *EVEN), quote("Novig", 1.80, 2.10, 2))
    assert made(q, chances(0.45)).select("rule", "side", "venue").rows() == [("F2", "under", "Novig")]
    assert made(q, chances(0.55)).height == 0


def test_f4_needs_the_outlier_price_and_tabpfn():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))      # 2.10 pays 10% more than 1.909; 5% over fair
    assert "F4" in made(q, chances(0.40, 0.55))["rule"].to_list()
    assert made(q, chances(0.40, 0.485)).height == 0                          # 0.485 / 0.476 is under 3%
    close = table(quote("DraftKings", 2.05, 1.80), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))      # next best is 2.05: a gap of 2.4%
    assert "F4" not in made(close, chances(0.40, 0.60))["rule"].to_list()


def test_first_moment_wins_and_old_prices_do_not_mix():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2), quote("Novig", 2.20, 1.72, 5))
    b = made(q, chances(0.55))
    assert (b["moment"][0], b["be"][0]) == (T0 + dt.timedelta(minutes=2), pytest.approx(1 / 2.10))       # the better price came later
    far = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 17))
    assert made(far, chances(0.55)).height == 0


def test_only_a_forecast_saved_before_the_moment_counts_and_the_newest_one():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))
    assert made(q, chances(0.55, at=T0 + dt.timedelta(minutes=3))).height == 0
    assert made(q, chances(0.55, at=T0 - dt.timedelta(hours=3)), chances(0.45)).height == 0             # the newer forecast does not like it
    again = pl.concat([q, q.with_columns(pl.col("t") + dt.timedelta(hours=2))])
    b = made(again, chances(0.45), chances(0.55, at=T0 + dt.timedelta(hours=1)))
    assert b["moment"].to_list() == [T0 + dt.timedelta(minutes=122)]
    one_line_only = made(q, chances(0.55, line=5.5))
    assert one_line_only.height == 0                                          # no chance at the posted line: no bet


def test_no_bet_at_pinnacle_or_bettoredge():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Pinnacle", 2.10, 1.80, 2))
    assert made(q, chances(0.55)).height == 0


def test_closing_value():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))
    b = made(q, chances(0.55))
    late = KICK - dt.timedelta(minutes=20)
    end = pl.concat([q, table(quote("DraftKings", 1.80, 2.00, t=late), quote("Novig", 1.70, 2.20, t=late), quote("FanDuel", *EVEN, line=5.5, t=late))])
    c = FW.closing(b, end, {"g": KICK}, MOVE)
    a, u = 1 / 1.80, 1 / 2.00
    dk = [a / (a + u), a - (a + u - 1) / 2]                                   # proportional and additive, by hand; FanDuel's 5.5 moves to 4.5: 50% + 5
    assert c["close_proportional"][0] == pytest.approx((dk[0] + 0.55) / 2) and c["close_additive"][0] == pytest.approx((dk[1] + 0.55) / 2)
    assert c["close_books"][0] == 2                                           # the bet's own venue is left out
    assert c["clv"][0] == pytest.approx(np.mean([c[f"close_{m}"][0] for m in C.METHODS]) * 2.10 - 1)
    early = pl.concat([q, table(quote("DraftKings", 1.80, 2.00, t=KICK - dt.timedelta(minutes=61)))])
    assert FW.closing(b, early, {"g": KICK}, MOVE)["clv"][0] is None          # too long before kickoff for a close
    soon = {"g": T0 + dt.timedelta(minutes=40)}
    assert FW.closing(b, pl.concat([q, table(quote("DraftKings", 1.80, 2.00, 31))]), soon, MOVE)["clv"][0] is None      # 29 minutes after the bet


def test_verdict_uses_holm_and_needs_money_and_enough_bets():
    t = lambda p, roi, n=150, w=12: {"with_close": n, "close_weeks": w, "clv": {"p": p}, "roi": {"mean": roi}}  # noqa: E731
    v = FW.verdict({"F1": t(0.01, 0.02), "F2": t(0.03, 0.05), "F4": t(0.001, 0.2, n=60)})
    assert {k: x["verdict"] for k, x in v.items()} == {"F1": "PASS", "F2": "FAIL", "F4": "CAN'T TELL"}       # 0.01 x 3 = 0.03; 0.03 x 2 = 0.06
    assert FW.verdict({"F1": t(0.01, -0.02), "F2": t(0.5, 0), "F4": t(0.5, 0)})["F1"]["verdict"] == "FAIL"


def test_saved_line_mover_is_the_audits():
    from nflbet.audit import shape as S
    rng = np.random.default_rng(0)
    mean = rng.uniform(1, 9, 3000)
    s = S.fit({"rec": (mean, rng.poisson(mean).astype(float))})["rec"]
    lines = np.arange(0, 18) + 0.5

    class Z(dict):
        files = ["rec|grid", "rec|lines", "rec|over"]
    m = FW.Moves(Z({"rec|grid": s.grid, "rec|lines": lines, "rec|over": np.stack([s.over(float(x)) for x in lines])}))
    for l0, p0, l1 in ((4.5, 0.55, 5.5), (3.5, 0.4, 3.5), (6.5, 0.62, 4.5)):
        assert m("rec", l0, p0, l1) == pytest.approx(s.move(l0, p0, l1), abs=1e-9)


def test_planted_signal_is_found_and_noise_is_not():
    rng, found = np.random.default_rng(3), {0.0: 0, 0.03: 0}
    for edge in found:
        for _ in range(200):
            n = 400
            d = pl.DataFrame({"season": [2027] * n, "week": rng.integers(1, 19, n), "clv": rng.normal(edge, 0.06, n), "profit": rng.choice([-1.0, 1.0], n), "result": ["win"] * n})
            found[edge] += FW.tally(d)["clv"]["p"] < 0.05 / 3
    assert found[0.03] > 190 and found[0.0] < 12


def test_other_closes_are_reported_apart():
    q = table(quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))
    late = KICK - dt.timedelta(minutes=20)
    end = pl.concat([q, table(quote("DraftKings", 1.80, 2.00, t=late), quote("Novig", 2.00, 2.00, t=late), quote("Pinnacle", 1.60, 2.40, t=late))])
    c = FW.closing(made(q, chances(0.55)), end, {"g": KICK}, MOVE)
    assert c["close_books"][0] == 2                                           # DraftKings and Pinnacle
    assert c["clv_pinnacle"][0] == pytest.approx(np.mean(C.fair_first([1 / 1.6], [1 / 2.4])) * 2.10 - 1)
    assert c["clv_all"][0] < c["clv"][0]                                      # Novig's own 50% pulls the average down


def recorder():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import edge_forward
    return edge_forward


def test_a_rebuild_may_not_change_or_add_to_a_graded_game():
    EF = recorder()
    row = {"rule": "F1", "season": 2026, "week": 16, "game_id": "g", "player_id": "p1", "market": "rec", "line": 4.5, "side": "over", "venue": "Novig", "moment": "a", "forecast_utc": "b", "be": 0.47, "p": 0.5,
           "result": "win", "clv": 0.01, "player": "A"}
    old = pl.DataFrame([row])
    EF.unchanged(old, old, {"g"})
    EF.unchanged(pl.DataFrame([row, row | {"game_id": "later"}]), old, {"g"})      # a new game may come in
    EF.unchanged(pl.DataFrame([row | {"result": "loss"}]), old, {"g"})             # a corrected stat is printed, not refused
    for new in ([row | {"line": 5.5}], [row, row | {"player_id": "p2"}]):
        with pytest.raises(AssertionError):
            EF.unchanged(pl.DataFrame(new), old, {"g"})


def test_unknown_weather_is_dry_and_other_gaps_stop_the_run():
    recorder()
    import edge_week as EW
    g = pl.DataFrame({"season": [2025] * 200 + [2026] * 3, "game_week": [1] * 200 + [15, 16, 16], "wx_outdoor": [1] * 202 + [0], "wx_precip": [None] + [0.0] * 199 + [None, None, 0.0], "elo": [1.0] * 203})
    out = EW.dry_until_known(g, 2026, 16)
    assert out["wx_precip"][201] == 0 and out["wx_precip"][200] is None and out["wx_precip"][0] is None      # only the coming week is filled
    with pytest.raises(AssertionError, match="elo"):
        EW.dry_until_known(g.with_columns(pl.when(pl.col("game_week") == 16).then(None).otherwise(pl.col("elo")).alias("elo")), 2026, 16)


def test_the_report_works_before_any_game_is_graded(tmp_path, monkeypatch):
    EF = recorder()
    b = pl.DataFrame({"rule": ["F4"], "season": [2026], "week": [16], "game_id": ["g"], "market": ["rec"]}).with_columns(
        [pl.lit(None, dtype=t).alias(c) for c, t in (("result", pl.Utf8), ("profit", pl.Float64), ("y", pl.Float64), ("clv", pl.Float64), ("clv_all", pl.Float64), ("clv_pinnacle", pl.Float64), ("close_utc", pl.Utf8))])
    b.write_csv(tmp_path / "bets_2026.csv")
    monkeypatch.setattr(EF, "HOME", tmp_path)
    monkeypatch.setattr(EF, "DOC", tmp_path / "r.md")
    monkeypatch.setattr(EF, "without_forecast", lambda now: [])
    EF.report()
    assert "| F4: outlier price and TabPFN | 1 | 0-0 | 0 | 1 | +$0.00 | none yet | none yet | 0 |" in (tmp_path / "r.md").read_text()


def test_prices_come_in_one_order_so_a_tied_close_never_flips(monkeypatch):
    """One venue, one minute, two lines equally near the bet's: which one is the close must not depend on the order the files' rows come in."""
    import sys

    EF = recorder()
    import edge_quotes as EQ
    monkeypatch.setitem(sys.modules, "engine_test_m", type(sys)("engine_test_m"))
    rows = [{"season": 2026, "week": 16, "game_id": "g", "nkey": "al smith", "player": "Al Smith", "market": "rec", "line": line, "venue": v, "over": o, "under": u, "t": T0 + dt.timedelta(minutes=m), "src": "x"}
            for v, line, o, u, m in (("Kalshi", 4.5, 2.05, 1.9, 0), ("DraftKings", 3.5, *EVEN, 700), ("DraftKings", 5.5, 2.0, 1.8, 700), ("FanDuel", 4.5, *EVEN, 0), ("FanDuel", 4.5, 1.95, 1.87, 0))]
    sys.modules["engine_test_m"].match = lambda who, pool, players: (pl.DataFrame({"game_id": ["g"], "nkey": ["al smith"], "player_id": ["p1"]}), {})
    monkeypatch.setattr(EF, "recent", lambda *a: None)
    sched, players = pl.DataFrame({"week": [16], "gameday": ["2026-12-24"]}), pl.DataFrame({"gsis_id": ["p1"], "display_name": ["Al Smith"]})
    out = []
    for order in (rows, rows[::-1], rows[2:] + rows[:2]):
        monkeypatch.setattr(EQ, "live", lambda s, r=order: (pl.DataFrame(r, schema=EQ.SCHEMA), {}))
        q = EF.prices(2026, sched, players, [])
        bet = pl.DataFrame({"game_id": ["g"], "player_id": ["p1"], "market": ["rec"], "line": [4.5], "side": ["over"], "venue": ["Kalshi"], "moment": [T0], "be": [0.49]})
        out.append((q.rows(), FW.closing(bet, q, {"g": T0 + dt.timedelta(minutes=720)}, MOVE)["clv"][0]))
    assert out[0] == out[1] == out[2]
    assert out[0][1] == pytest.approx((np.mean(C.fair_first(np.array([1 / 2.0]), np.array([1 / 1.8]))) + 0.05) / 0.49 - 1)      # the higher line, moved to the bet's
