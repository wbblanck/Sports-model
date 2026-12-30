"""Each model's own touchdown chance is saved only when it is what the saved forecast was made from."""
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_the_chances_must_give_back_the_saved_forecast():
    import td_week as T
    rows = [{"model": f"m{i}", "market": "tds", "game_id": "g", "player_id": p, "line": 0.5, "p": 0.1 + 0.01 * i + (0.2 if p == "b" else 0)} for i in range(31) for p in "ab"]
    d = pl.DataFrame(rows + [{"model": "T-props-1", "market": "tds", "game_id": "g", "player_id": "a", "line": 0.5, "p": 0.3}])
    old = T.average(d).join(d.filter(pl.col("model") == "T-props-1").select(*T.KEY, pl.col("p").alias("p_tprops1")), on=T.KEY, how="left").with_columns(pl.col("p_average", "p_tprops1").cast(pl.Float32))
    assert old.height == 2 and T.proves(d, old)
    one = pl.when((pl.col("model") == "m3") & (pl.col("player_id") == "a")).then(pl.col("p") + 0.01).otherwise(pl.col("p")).alias("p")
    assert not T.proves(d.with_columns(one), old)
    assert not T.proves(d.filter(pl.col("model") != "T-props-1"), old)
