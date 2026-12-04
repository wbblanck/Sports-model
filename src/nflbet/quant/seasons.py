"""Season roles in code, and a guard that refuses a read a role does not allow and a second "test once" read.

This file restates roles that are already decided; it makes no new decision about which season is held out. Sources:
  engine  docs/engine_preregistration.md ("Season roles for the engine")
  ats     docs/ats_declaration.md (constants chosen on 2016-2021; confirm once on 2022-2025)
  props   CLAUDE.md and README (2024 and 2025 explored; 2026 is the live test season)
If a role changes, change the pre-registration first (a dated amendment), then this table.

The guard is advisory: no test script calls it yet, the log is a plain file (seal it with scripts/seal_records.py's
approach or commit it with the run), and `version` is free text, so use the frozen version's name exactly. A read is
logged before any data loads, so a run that crashes still uses up its "once" read; correct that with a committed,
dated amendment note, not by editing the log.

A role has a name and a rule: "once" roles may be read one time per (family, version, season); the second read is
refused. Every allowed or refused read is appended to a JSONL log so the history is visible. Nothing else is
imported from nflbet, so the engine packages may use it (quant is not a research layer).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ONCE = "once"            # one read per (family, version, season)
FREE = "free"            # any number of reads
PROSPECTIVE = "prospective"  # only data dated before kickoff, read as it arrives; no retrospective read


@dataclass(frozen=True)
class Role:
    family: str
    first: int
    last: int
    name: str
    rule: str
    note: str = ""


ROLES: tuple[Role, ...] = (
    Role("engine", 2010, 2017, "history", FREE, "priors and rolling features only"),
    Role("engine", 2018, 2021, "fit", FREE),
    Role("engine", 2022, 2023, "tune", FREE, "anything may be chosen here"),
    Role("engine", 2024, 2025, "test_s", ONCE, "outcomes only, no prices; once per frozen engine version"),
    Role("engine", 2026, 2027, "test_me", PROSPECTIVE, "tests M and E, from the first week after a version is frozen"),
    Role("ats", 2015, 2015, "history", FREE, "prior for 2016"),
    Role("ats", 2016, 2021, "explore", FREE, "constants chosen here; results are hypotheses"),
    Role("ats", 2022, 2025, "confirm", ONCE, "confirm once, after the constants are frozen and committed"),
    Role("props", 2024, 2025, "explored", FREE, "already looked at; a finding here is a hypothesis"),
    Role("props", 2026, 2026, "test", PROSPECTIVE, "live test season"),
)


class SeasonRefused(Exception):
    """A season read that the role table does not allow."""


def role_of(family: str, season: int) -> Role | None:
    return next((r for r in ROLES if r.family == family and r.first <= season <= r.last), None)


def _reads(log: Path) -> list[dict]:
    """The logged reads. A torn last line (a write cut off by a crash) is skipped instead of locking every later call."""
    out = []
    for x in log.read_text().splitlines() if log.exists() else []:
        try:
            out.append(json.loads(x))
        except ValueError:
            continue
    return out


def read_season(family: str, season: int, role: str, version: str, log: Path, note: str = "") -> Role:
    """Check that `season` has `role` in `family`, then record the read. Raises SeasonRefused (and records the refusal)
    if the season has another role, has no role, or the role is "once" and this (family, version, season) was
    already read. Call it once per test run, before any outcome or price for that season is loaded."""
    version = version.strip()
    r = role_of(family, season)
    problem = None
    if r is None:
        problem = f"{family} has no role for {season}"
    elif r.name != role:
        problem = f"{family} {season} is '{r.name}', not '{role}'"
    elif r.rule == PROSPECTIVE:
        problem = f"{family} {season} is prospective: read it as it arrives, not as a retrospective test"
    elif r.rule == ONCE and any(x["family"] == family and x["season"] == season and x["version"] == version
                                and x["allowed"] for x in _reads(log)):
        problem = f"{family} {season} '{role}' was already read for version {version}"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        f.write(json.dumps({"family": family, "season": season, "role": role, "version": version,
                            "allowed": problem is None, "reason": problem or "", "note": note},
                           sort_keys=True) + "\n")
    if problem:
        raise SeasonRefused(problem)
    return r
