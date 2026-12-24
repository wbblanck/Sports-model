"""The saved simulated games behind the retro game: recording changes nothing, and a saved game adds up to its final score."""
import numpy as np

from nflbet.gamesim import engine as E, fix as FX, package as PK, replays as RP, rules as RU


def _sim(plays=None, n=300):
    tb = E.Tables(PK._json("gamesim_league_2025_26_full.json"))
    ext = RU.Ext(PK._json("gamesim_rules_2025_26_fix.json"), fix=FX.Fix(PK._json("gamesim_fix_2025_26.json"), far=True, pshift=False, fumble=False))
    zero = {f: np.zeros((n, 2)) for f in E.FACTORS}
    return E.simulate(tb, zero, zero, ([np.array([70.0, 75.0, 80.0])], np.zeros(n, int)), np.full(n, 0.94), np.full(n, 2026), 0.02, seed=5, ext=ext, plays=plays)


def _read(s: str) -> list[dict]:
    """What retro.js reads back from a saved game."""
    out = []
    for i in range(0, len(s), 8):
        n = [RP.ABC.index(c) for c in s[i:i + 8]]
        one, yl = divmod(n[2] * RP.B + n[3], 100)
        gain, pt = divmod(n[6] * RP.B + n[7], 18)
        out.append(dict(sec=n[0] * RP.B + n[1], qtr=one // 10 + 1, side=one // 5 % 2, down=one % 5 + 1, yl=yl, togo=n[4], kind=n[5] // 4 - 3, flag=n[5] % 4, gain=gain - 40,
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


def test_the_saved_week_is_whole():
    d = RP.latest()
    assert d and d["games"]
    for g in d["games"]:
        assert len(g["runs"]) == len(g["final"]) == RP.KEEP and 0.98 < sum(g["win"]) <= 1.0001
        for run, (a, h) in zip(g["runs"], g["final"]):
            p = _read(run)
            assert (sum(x["away"] for x in p), sum(x["home"] for x in p)) == (a, h)


def test_the_newest_week_is_shown(tmp_path):
    assert RP.latest(tmp_path) is None
    for wk in (9, 16):
        RP.save({"season": 2026, "week": wk, "games": []}, tmp_path)
    assert RP.latest(tmp_path)["week"] == 16
