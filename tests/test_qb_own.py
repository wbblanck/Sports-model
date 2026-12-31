"""The QB's-own-numbers additions: the page rows keep the saved names, and nothing here touches what is judged."""
import sys

import polars as pl

from nflbet import config
from nflbet.gamesim import int_forward as I

sys.path.insert(0, str(config.ROOT / "scripts"))
import qb_own_week as W  # noqa: E402


def test_page_rows_are_only_saved_players_under_their_saved_names():
    lines = pl.DataFrame([{"market": "pass_cmp", "game_id": "g", "player_id": p, "model": "m", "line": x, "p": c}
                          for p in ("a", "b") for x, c in ((19.5, 0.7), (20.5, 0.3))])
    saved = pl.DataFrame([{"market": "pass_cmp", "game_id": "g", "player_id": "a", "model": "other", "value": 18.0, "where": "",
                           "player_name": "Saved Name", "team": "AAA"}], schema_overrides={"value": pl.Float32})
    out, lost = W.beside(lines, saved)
    assert out.columns == saved.columns and lost == ["b"]
    assert out.to_dicts() == [{"market": "pass_cmp", "game_id": "g", "player_id": "a", "model": "m", "value": 20.0, "where": "",
                               "player_name": "Saved Name", "team": "AAA"}]


def test_the_extra_versions_are_never_judged():
    assert set(I.OWN.values()) == set(I.VERSIONS) and not set(I.OWN) & set(I.VERSIONS)
    r = pl.DataFrame([{"version": v, "result": "win", "ret": 1.0, "cost": 0.5, "season": 2027, "week": w} for v in (*I.VERSIONS, *I.OWN) for w in range(1, 4)])
    assert set(I.judge(r)) == set(I.VERSIONS)


def test_judged_rows_do_not_wait_for_the_extra_versions(monkeypatch, capsys):
    import numpy as np

    now = I.parse_stamp("2026-12-31T12:00:00Z")
    todo = pl.DataFrame({"game_id": ["g"], "home_team": ["CIN"], "away_team": ["BAL"]})
    monkeypatch.setattr(I, "slate", lambda *a: (None, None, todo, todo, {"g": I.parse_stamp("2027-01-01T01:15:00Z")}, {}))
    monkeypatch.setattr(I, "lineups", lambda *a: {t: {"roster": {"qb": t + "qb"}, "names": [["A B"]]} for t in ("CIN", "BAL")})
    shifts = []
    for name in ("old_named", "next_named"):
        monkeypatch.setattr(I, name, lambda *a, shift=None: {"g": {"int": np.array([[0, 1], [2, 0]]), "cmp": np.zeros((2, 2))}})
    monkeypatch.setattr(I.QO, "shift", lambda *a: shifts.append(1) or (_ for _ in ()).throw(ValueError("no charting")))
    data = {"players": pl.DataFrame({"gsis_id": ["CINqb"], "display_name": ["Joe Burrow"]})}
    rows, qbs, own = I.chances(data, 2026, 17, now)
    assert sorted({r["version"] for r in rows}) == sorted(I.VERSIONS) and len(rows) == 4 and len(qbs) == 2 and not shifts
    assert own() == [] and "not finished (ValueError: no charting)" in capsys.readouterr().out
    monkeypatch.setattr(I.QO, "shift", lambda *a: {})
    assert sorted({r["version"] for r in own()}) == sorted(I.OWN)
