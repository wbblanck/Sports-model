"""The slow models' weekly step keeps apart from the paper records' folders and hands the audit's program numbers for the week's rows only."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_only_the_week_gets_a_number():
    import slow_week as S
    season, week = np.array([2025, 2026, 2026, 2026]), np.array([17, 16, 17, 17])
    out = S.whole_season(season, 2026, (season == 2026) & (week == 17), np.array([1.5, 2.5]))
    assert np.isnan(out[0]) and out[1:].tolist() == [1.5, 2.5]


def test_its_folders_are_not_the_ones_the_average_reads():
    import slow_week as S
    ours = {S.work(2026, 17, p).name for p in S.PARTS}
    assert ours == {"2026_w17_slow", "2026_w17_tds_slow"}
    assert not ours & {S.BASE(2026, 17).name, S.BASE(2026, 17).name + "_tds"}


def test_every_model_is_named_once():
    import edge_slow as SL
    import slow_week as S
    assert sorted(S.MODELS) == sorted(["T-props-2", "TabICLv2", "tabpfn_v2", "tft_v1", *SL.BLENDS])
