"""The backup-game fix of the week (scripts/backup_fix_week.py): it moves the quarterbacks it names and nobody else's draws."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backup_fix_week as B  # noqa: E402


def test_only_the_named_quarterback_moves():
    rows = [{"player_id": p, "week": 17, "share": s} for p, s in (("a", 0.2), ("b", 0.4), ("c", 0.6))]
    draw = lambda r, g: None if r["player_id"] == "x" else {"pass_att": g.binomial(40, r["share"], 500).astype(float)}
    plain, none = B.play(rows, {}, draw, np.random.default_rng(1))
    assert none == {}
    old, fixed = B.play(rows, {("b", 17): rows[1] | {"share": 0.9}}, draw, np.random.default_rng(1))
    assert set(fixed) == {("b", 17)} and fixed["b", 17]["pass_att"].mean() > old["b", 17]["pass_att"].mean() + 10
    assert all((old[k]["pass_att"] == plain[k]["pass_att"]).all() for k in plain)
    same = B.play(rows, {("b", 17): dict(rows[1])}, draw, np.random.default_rng(1))[1]          # the same numbers in give the same forecast out
    assert (same["b", 17]["pass_att"] == plain["b", 17]["pass_att"]).all()


def test_the_correction_is_the_one_edge_sims_uses():
    assert B.recalibrated(0.5, 0.0, 1.0) == 0.5 and B.recalibrated(0.0, 0.0, 1.0) == B.recalibrated(0.01, 0.0, 1.0)
    out = B.table({("a", 17): {"pass_att": np.array([20.0, 30.0]), "rush_att": np.array([1.0, 2.0])}}, lambda s, ln: float(np.mean(s > ln)),
                  {("a", 17): [("pass_att", 25.5, "g"), ("rush_att", 1.5, "g"), ("rec", 0.5, "g")]}, "player_sim", {"pass_att": [0.0, 1.0]})
    assert [r[:5] for r in out] == [("player_sim", "pass_att", "g", "a", 25.5), ("player_sim_recalibrated", "pass_att", "g", "a", 25.5), ("player_sim", "rush_att", "g", "a", 1.5)]
