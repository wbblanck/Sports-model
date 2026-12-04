"""The season role table matches the pre-registrations it restates, and the guard refuses wrong-role and repeat reads."""
import re
from pathlib import Path

import pytest

from nflbet.quant import seasons as S

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_roles_cover_without_overlap():
    for fam in {r.family for r in S.ROLES}:
        rs = sorted((r for r in S.ROLES if r.family == fam), key=lambda r: r.first)
        for a, b in zip(rs, rs[1:]):
            assert a.last < b.first, (fam, a, b)


def test_table_restates_the_engine_preregistration():
    text = (DOCS / "engine_preregistration.md").read_text()
    for years, name in (("2018-2021", "fit"), ("2022-2023", "tune"), ("2024-2025", "test_s")):
        assert years in text
        a, b = map(int, years.split("-"))
        assert (S.role_of("engine", a).name, S.role_of("engine", b).name) == (name, name)
    assert S.role_of("engine", 2024).rule == S.ONCE and S.role_of("engine", 2026).rule == S.PROSPECTIVE
    assert re.search(r"2024-2025\s*\|\s*test S, once per frozen engine version", text)


def test_table_restates_the_ats_declaration():
    text = (DOCS / "ats_declaration.md").read_text()
    assert "2016-2021" in text and "2022-2025" in text
    assert S.role_of("ats", 2016).name == "explore" == S.role_of("ats", 2021).name
    assert S.role_of("ats", 2022).name == "confirm" == S.role_of("ats", 2025).name


def test_wrong_role_and_unknown_season_refused(tmp_path):
    log = tmp_path / "reads.jsonl"
    with pytest.raises(S.SeasonRefused):
        S.read_season("engine", 2024, "fit", "A-1.0", log)          # 2024 is a test season, not a fit season
    with pytest.raises(S.SeasonRefused):
        S.read_season("engine", 2030, "fit", "A-1.0", log)
    with pytest.raises(S.SeasonRefused):
        S.read_season("engine", 2026, "test_me", "A-1.0", log)      # prospective: no retrospective read
    assert S.read_season("engine", 2019, "fit", "A-1.0", log).name == "fit"
    assert S.read_season("engine", 2019, "fit", "A-1.0", log).name == "fit"   # free role: repeat is fine


def test_test_once_second_read_refused_per_version(tmp_path):
    log = tmp_path / "reads.jsonl"
    S.read_season("engine", 2024, "test_s", "A-1.0", log)
    with pytest.raises(S.SeasonRefused, match="already read"):
        S.read_season("engine", 2024, "test_s", "A-1.0", log)
    S.read_season("engine", 2025, "test_s", "A-1.0", log)           # other season, still once
    S.read_season("engine", 2024, "test_s", "B-1.1", log)           # a new frozen version gets its own read
    lines = [__import__("json").loads(x) for x in log.read_text().splitlines()]
    assert [x["allowed"] for x in lines] == [True, False, True, True]


def test_refused_read_does_not_use_up_the_read(tmp_path):
    log = tmp_path / "reads.jsonl"
    with pytest.raises(S.SeasonRefused):
        S.read_season("ats", 2022, "explore", "v1", log)
    S.read_season("ats", 2022, "confirm", "v1", log)                # the real confirm is still available once
    with pytest.raises(S.SeasonRefused):
        S.read_season("ats", 2022, "confirm", "v1", log)


def test_torn_last_log_line_does_not_lock_out_reads(tmp_path):
    log = tmp_path / "reads.jsonl"
    S.read_season("engine", 2024, "test_s", "A-1.0", log)
    log.write_text(log.read_text() + '{"family": "eng')               # a write cut off by a crash
    S.read_season("engine", 2025, "test_s", "A-1.0", log)             # still works
    with pytest.raises(S.SeasonRefused):
        S.read_season("engine", 2024, "test_s", " A-1.0 ", log)       # stray spaces do not make a new version
