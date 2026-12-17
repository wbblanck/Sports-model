"""Known-answer checks for src/nflbet/quant/nfelo_history.py (pre-registration: join map and first-appearance rule)."""
import os
import subprocess
from datetime import datetime, timezone

import pytest

from nflbet.quant import nfelo_history as H


def test_code_map_all_32_join():
    ours = {"ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX", "KC",
            "LA", "LAC", "LV", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"}
    assert {H.map_code(c) for c in ours | {"OAK", "LAR"}} == ours
    assert H.map_game_id("2022_05_LAR_OAK") == "2022_05_LA_LV"
    assert H.map_game_id("2025_08_MIN_LAC") == "2025_08_MIN_LAC"


def test_kickoff_dst():
    # 13:00 Eastern in September (EDT, UTC-4) and December (EST, UTC-5)
    assert H.kickoff_utc("2024-09-08", "13:00") == datetime(2024, 9, 8, 17, 0, tzinfo=timezone.utc)
    assert H.kickoff_utc("2024-12-08", "13:00") == datetime(2024, 12, 8, 18, 0, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        H.kickoff_utc("2024-09-08", None)


def _commit(repo, when, rows):
    path = repo / H.LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("game_id,home_line_pre_regression\n" + "".join(f"{g},{v}\n" for g, v in rows))
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when,
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "c"], check=True, env=env)


def test_first_appearance_rule(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _commit(repo, "2024-09-03T10:00:00+00:00", [("2024_02_LAR_SEA", "-3.0")])
    # later commit edits the first row and adds a game that is added after its kickoff
    _commit(repo, "2024-09-10T10:00:00+00:00", [("2024_02_LAR_SEA", "-6.0"), ("2024_03_OAK_KC", "2.5")])
    first = H.first_appearance(str(repo))
    assert first["2024_02_LA_SEA"]["row"]["home_line_pre_regression"] == "-3.0"  # later edit ignored
    ko_early = datetime(2024, 9, 8, 17, tzinfo=timezone.utc)
    assert H.classify(first, "2024_02_LA_SEA", ko_early) == "before"
    assert H.classify(first, "2024_03_LV_KC", datetime(2024, 9, 9, 17, tzinfo=timezone.utc)) == "after"
    assert H.classify(first, "2024_04_LV_KC", ko_early) == "absent"


def test_rewritten_history_not_testable(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _commit(repo, "2025-01-30T10:00:00+00:00", [(f"2024_{w:02d}_A_B", "1") for w in range(2, 6)])  # one squashed commit
    first = H.first_appearance(str(repo))
    classes = [H.classify(first, g, datetime(2024, 9, 8, 17, tzinfo=timezone.utc)) for g in first]
    with pytest.raises(H.NotTestable):
        H.require_testable(classes, min_n=1)
    with pytest.raises(H.NotTestable):
        H.first_appearance(str(tmp_path))  # not a repo / no ledger
