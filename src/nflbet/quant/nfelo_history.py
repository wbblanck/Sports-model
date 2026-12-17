"""Point-in-time reader for the public nfelo ledger (docs/nfelo_benchmark_preregistration.md).

Reads `output_data/historic_projected_spreads.csv` from a local clone of its git history. Nothing from nfelo is executed
and nothing is written. A game counts only when the first commit that contains its game_id is earlier than kickoff;
the row used is the row as first committed (last in file order when a game_id repeats inside that commit)."""
from __future__ import annotations

import csv
import io
import subprocess
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

LEDGER = "output_data/historic_projected_spreads.csv"
# nfelo files use OAK / LAR / STL / SD; nflverse and our repo use LV / LA / LAC. Both directions are mapped to ours.
CODE_MAP = {"OAK": "LV", "LAR": "LA", "STL": "LA", "SD": "LAC"}


class NotTestable(Exception):
    """The history cannot establish first-appearance times (missing file, or too few games before kickoff)."""


def map_code(code: str) -> str:
    return CODE_MAP.get(code, code)


def map_game_id(game_id: str) -> str:
    """'2025_08_MIN_LAC' style ids: map the two team codes, keep season and week."""
    parts = game_id.split("_")
    if len(parts) != 4:
        raise ValueError(f"unexpected game_id {game_id!r}")
    return "_".join([parts[0], parts[1], map_code(parts[2]), map_code(parts[3])])


def kickoff_utc(gameday: str, gametime: str | None) -> datetime:
    """nflverse gameday + gametime are Eastern. A missing gametime is not guessed: the caller drops the game."""
    if not gametime:
        raise ValueError("no gametime")
    local = datetime.strptime(f"{gameday} {gametime}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("America/New_York"))
    return local.astimezone(timezone.utc)


def _git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def iter_commits(repo: str, path: str = LEDGER):
    """Yield (commit time UTC, sha, {game_id (our codes): row}) for every commit that holds the ledger, oldest first.
    A game_id repeated inside one commit keeps its last row in file order."""
    try:
        log = _git(repo, "log", "--follow", "--reverse", "--pretty=format:%H %ct", "--", path).split("\n")
    except subprocess.CalledProcessError as e:
        raise NotTestable(f"git history unreadable: {e.stderr.strip()[:120]}") from e
    log = [x for x in log if x.strip()]
    if not log:
        raise NotTestable(f"no commits touch {path}")
    for line in log:
        sha, ts = line.split()
        try:
            txt = _git(repo, "show", f"{sha}:{path}")
        except subprocess.CalledProcessError:
            continue  # file absent in this commit (rename or deletion)
        latest: dict = {}
        for r in csv.DictReader(io.StringIO(txt)):
            if r.get("game_id"):
                latest[map_game_id(r["game_id"])] = r
        yield datetime.fromtimestamp(int(ts), timezone.utc), sha, latest


def first_appearance(repo: str, path: str = LEDGER) -> dict:
    """{game_id (our codes): {'t': commit time (UTC datetime), 'commit': sha, 'row': {column: text}}} from full history."""
    out: dict = {}
    for t, sha, rows in iter_commits(repo, path):
        for gid, r in rows.items():
            if gid not in out:
                out[gid] = {"t": t, "commit": sha, "row": r}
    return out


def latest_before_kickoff(repo: str, kickoffs: dict, path: str = LEDGER) -> dict:
    """{game_id: row} using the last commit earlier than that game's kickoff (sensitivity only)."""
    out: dict = {}
    for t, _sha, rows in iter_commits(repo, path):
        for gid, r in rows.items():
            ko = kickoffs.get(gid)
            if ko is not None and t < ko:
                out[gid] = r
    return out


def classify(first: dict, game_id: str, kickoff: datetime) -> str:
    rec = first.get(game_id)
    if rec is None:
        return "absent"
    return "before" if rec["t"] < kickoff else "after"


def require_testable(classes: list[str], min_n: int = 100) -> int:
    n = sum(c == "before" for c in classes)
    if n < min_n:
        raise NotTestable(f"only {n} games have a ledger row first committed before kickoff (minimum {min_n})")
    return n
