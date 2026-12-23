"""The table results are graded on keeps the stats of a player the stats file lists at another position (Travis Hunter, cornerback). Hand cases, no network."""
import polars as pl

from nflbet.engine.data import player_week as PW


def tables():
    def stat(pid, pos, week=11, **k):
        return {"player_id": pid, "season": 2026, "week": week, "season_type": "REG", "game_id": f"g{week}", "team": "JAX", "opponent_team": "NYG", "position": pos, **{c: 0 for c in PW.STATS}, **k}

    def snap(pfr, pos, off, week=11):
        return {"pfr_player_id": pfr, "season": 2026, "week": week, "game_type": "REG", "game_id": f"g{week}", "team": "JAX", "opponent": "NYG", "position": pos, "offense_snaps": off, "offense_pct": 0.5}
    stats = pl.DataFrame([stat("hunter", "CB", receptions=1, targets=1, receiving_yards=3), stat("hunter", "CB", week=12, receptions=2, targets=2, receiving_yards=29),
                          stat("wideout", "WR", receptions=5, targets=8, receiving_yards=70), stat("corner", "CB"), stat("fullback", "FB", carries=2, rushing_yards=7), stat("punter", "P", passing_yards=20)])
    snaps = pl.DataFrame([snap("HuntTr00", "WR", 30), snap("HuntTr00", "CB", 0, week=12), snap("WideWi00", "WR", 60), snap("CornCo00", "CB", 1), snap("PuntPu00", "P", 1), snap("NoneNo00", "TE", 4), snap("FullFu00", "FB", 20), snap("IdleId00", "FB", 9)])
    players = pl.DataFrame([{"pfr_id": a, "gsis_id": b} for a, b in (("HuntTr00", "hunter"), ("WideWi00", "wideout"), ("CornCo00", "corner"), ("PuntPu00", "punter"), ("NoneNo00", "blocker"), ("FullFu00", "fullback"), ("IdleId00", "idle"))])
    return stats, snaps, players


def row(t, pid, week=11):
    d = t.filter(pl.col("player_id") == pid, pl.col("week") == week)
    return d.row(0, named=True) if d.height else None


def test_graded_keeps_a_receivers_catches_when_the_stats_call_him_a_cornerback():
    t, _ = PW.graded(*tables())
    r = row(t, "hunter")
    assert (r["position"], r["receptions"], r["receiving_yards"], r["stat_row"]) == ("WR", 1, 3, True)


def test_build_is_unchanged_because_the_engines_are_frozen_on_it():
    r = row(PW.build(*tables())[0], "hunter")
    assert (r["position"], r["receptions"], r["stat_row"]) == ("WR", 0, False)


def test_only_offensive_snaps_at_an_offensive_position_count():
    t, _ = PW.graded(*tables())
    assert row(t, "hunter", 12) is None and row(t, "corner") is None and row(t, "punter") is None      # no such snaps: no row, so no grade
    assert row(t, "wideout")["receptions"] == 5 and row(t, "blocker")["stat_row"] is False              # everyone else as before


def test_a_fullback_who_played_is_graded_not_void():
    old, new = PW.build(*tables())[0], PW.graded(*tables())[0]
    assert row(old, "fullback") is None and row(old, "idle") is None
    assert (row(new, "fullback")["rushing_yards"], row(new, "fullback")["position"], row(new, "idle")["receptions"]) == (7, "RB", 0)
