"""The saved simulated games behind the retro game: recording changes nothing, and a saved game adds up to its final score."""
import numpy as np

from nflbet.gamesim import engine as E, fix as FX, package as PK, players as PL, replays as RP, rules as RU


def _sim(plays=None, n=300, roster=None):
    tb = E.Tables(PK._json("gamesim_league_2025_26_full.json"))
    ext = RU.Ext(PK._json("gamesim_rules_2025_26_fix.json"), fix=FX.Fix(PK._json("gamesim_fix_2025_26.json"), far=True, pshift=False, fumble=False))
    zero = {f: np.zeros((n, 2)) for f in E.FACTORS}
    return E.simulate(tb, zero, zero, ([np.array([70.0, 75.0, 80.0])], np.zeros(n, int)), np.full(n, 0.94), np.full(n, 2026), 0.02, seed=5, ext=ext, plays=plays, roster=roster)


def _read(s: str) -> list[dict]:
    """What retro.js reads back from a saved game."""
    out = []
    for i in range(0, len(s), 9):
        n = [RP.ABC.index(c) for c in s[i:i + 9]]
        one, yl = divmod(n[2] * RP.B + n[3], 100)
        gain, pt = divmod(n[6] * RP.B + n[7], 18)
        out.append(dict(sec=n[0] * RP.B + n[1], qtr=one // 10 + 1, side=one // 5 % 2, down=one % 5 + 1, yl=yl, togo=n[4], kind=n[5] // 4 - 3, flag=n[5] % 4, who=n[8], gain=gain - 40,
                        home=pt - 9 if pt > 8 else 0, away=0 if pt > 8 else pt))
    return out


def test_recording_plays_changes_no_game():
    kept: list = []
    a, b = _sim(), _sim(kept)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]) and len(kept) > 100


def test_a_saved_game_adds_up_to_its_final_score():
    kept: list = []
    home, away = _sim(kept)
    rows = np.concatenate(kept)
    for i in range(0, 300, 7):
        mine = rows[rows[:, 0] == i]
        p = _read(RP.pack(mine))
        assert len(p) == len(mine) and sum(x["home"] for x in p) == home[i] and sum(x["away"] for x in p) == away[i]
        assert [x["kind"] for x in p] == mine[:, 7].tolist() and [x["yl"] for x in p] == mine[:, 4].tolist() and [x["gain"] for x in p] == mine[:, 8].tolist()
        for x, y in zip(p, p[1:]):                       # a plain gain moves the ball by that much
            if x["kind"] in (3, 4, 5, 6) and not x["flag"] and x["side"] == y["side"] and x["qtr"] == y["qtr"] and x["down"] < 4 and not (x["home"] or x["away"]):
                assert y["yl"] == x["yl"] - x["gain"]


def _row(pid, pos, tgt=0.0, car=0.0, att=0.0):
    return {"player_id": pid, "pos": pos, "tgt_share": tgt, "car_share": car, "att_share": att, "catch": 0.65, "ypr": 11.0, "ypc": 4.2}


SQUAD = {k: {"name": k, "pos": k[:2]} for k in ("QB1", "QB2", "RB1", "WR1", "WR2")}
ROWS = [_row("QB1", "QB", car=0.1, att=0.9), _row("QB2", "QB", car=0.3, att=0.4), _row("RB1", "RB", 0.2, 0.7), _row("WR1", "WR", 0.5, 0.05), _row("WR2", "WR", 0.3)]
SPARE = {"car_share": 0.08, "ypc": 4.0}


def test_the_named_starter_plays_and_nobody_off_the_squad_does():
    a = RP.lineup(ROWS, SQUAD, "QB2", 0.05, SPARE)
    assert a["names"][0] == ["QB2", "QB"] and ["QB1", "QB"] not in a["names"] and len(a["names"]) == 4
    assert RP.lineup(ROWS, SQUAD, "hurt", 0.05, SPARE)["names"][0][0] == "QB1"                    # the starter is out: the one who throws most
    new = {**SQUAD, "QB3": {"name": "QB3", "pos": "QB"}}
    assert RP.lineup(ROWS, new, "QB3", 0.05, SPARE)["names"][0][0] == "QB3"                       # too new to have running numbers of his own


def test_the_players_lines_add_up_to_the_simulators_own_totals():
    """The box score is counted from the saved plays. The engine keeps its own count of every player; both must agree."""
    n, side = 300, RP.lineup(ROWS, SQUAD, "QB1", 0.05, SPARE)
    kept, ros = [], PL.draw([(side["roster"], side["roster"])], n, RP.CONC, np.random.default_rng(1))
    home, _ = _sim(kept, n, ros)
    plain, _ = _sim(None, n, PL.draw([(side["roster"], side["roster"])], n, RP.CONC, np.random.default_rng(1)))
    assert np.array_equal(home, plain)                                                       # saving the plays changes no game
    rows, out = np.concatenate(kept), ros["out"]
    for i in range(0, n, 11):
        p = _read(RP.pack(rows[rows[:, 0] == i], (side, side)))
        for s in (0, 1):
            mine = [x for x in p if x["side"] == s]
            score = lambda x: x["flag"] == 1 and x["away" if s else "home"] > 0  # noqa: E731
            for slot, who in enumerate(side["catch"]):
                q = [x for x in mine if x["who"] == who and x["kind"] in (6, 7, 8)]
                got = [x for x in q if x["kind"] == 6]
                assert [len(q), len(got), sum(x["gain"] for x in got), sum(map(score, got))] == [out[k][i, s, slot] for k in ("tgt", "rec", "ryd", "rtd")]
            for slot, who in enumerate(side["run"]):
                q = [x for x in mine if x["who"] == who and x["kind"] == 3 or who == 0 and x["kind"] == 4]
                kneels = sum(x["kind"] == -2 for x in mine) if who == 0 else 0
                assert [len(q) + kneels, sum(x["gain"] for x in q) - kneels, sum(map(score, q))] == [out[k][i, s, slot] for k in ("car", "uyd", "utd")]


def test_the_saved_week_is_whole():
    d = RP.latest()
    assert d and d["games"]
    for g in d["games"]:
        assert len(g["runs"]) == len(g["final"]) == RP.KEEP and 0.98 < sum(g["win"]) <= 1.0001
        for run, (a, h) in zip(g["runs"], g["final"]):
            p = _read(run)
            assert (sum(x["away"] for x in p), sum(x["home"] for x in p)) == (a, h)
            assert all(x["who"] < len(g["players"][1 - x["side"]]) for x in p)
        assert all(men[0][1] == "QB" and len({tuple(m) for m in men}) == len(men) for men in g["players"]) and all(g["kickers"])


def test_the_newest_week_is_shown(tmp_path):
    assert RP.latest(tmp_path) is None
    for wk in (9, 16):
        RP.save({"season": 2026, "week": wk, "games": []}, tmp_path)
    assert RP.latest(tmp_path)["week"] == 16
