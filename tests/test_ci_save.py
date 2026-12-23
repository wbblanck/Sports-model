"""The save step of the live jobs (scripts/ci_commit_push.sh) and its alarms (2026-12-21 audit): a run whose data was not
saved must turn red, a same-minute snapshot must not lose the run, and an empty feed or a skipped game must say so."""
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from nflbet.execution import refresh as R  # noqa: E402
from nflbet.props import clv as C  # noqa: E402

SH = ROOT / "scripts" / "ci_commit_push.sh"
LIVE = ["live-s1", "wind-live", "wind-rain-live", "novig-books", "engine-preview", "engine-test-m", "outliers-live", "agreement-live",
        "props-close", "starter-prob-log", "injury-snapshot", "fetch-props", "sharp-coverage", "espn-snapshot", "refresh-all"]
UTC = dt.timezone.utc


def git(d, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    """An upstream, this job's clone and another job's clone, all at the same commit."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "up.git")
    for name in ("mine", "other"):
        git(tmp_path, "clone", "-q", "up.git", name)
        if name == "mine":
            d = tmp_path / "mine"
            (d / "rec.csv").write_text("a\n1\n")
            git(d, "add", "."); git(d, "commit", "-qm", "base"); git(d, "push", "-q", "origin", "HEAD:main")
    for name in ("mine", "other"):
        git(tmp_path / name, "config", "user.name", "t"); git(tmp_path / name, "config", "user.email", "t@t")
    return tmp_path


def put(d, files, push=False):
    for f, body in files.items():
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_bytes(body)
    git(d, "add", "."); git(d, "commit", "-qm", "x")
    if push:
        git(d, "push", "-q", "origin", "HEAD:main")


def save(repo, *args):
    bin_ = repo / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "sleep").write_text("#!/bin/sh\n"); (bin_ / "sleep").chmod(0o755)          # no real waiting between tries
    return subprocess.run(["bash", str(SH), "main", *args], cwd=repo / "mine", capture_output=True, text=True,
                          env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"})


def upstream(repo, f):
    return subprocess.run(["git", "show", f"main:{f}"], cwd=repo / "up.git", capture_output=True).stdout


@pytest.mark.parametrize("args", [(), ("ours",)])
def test_same_minute_injury_file_does_not_lose_the_books(repo, args):
    snap = "data/live/injuries/20261218T0046Z_w15.json.gz"
    put(repo / "other", {snap: b"\x1f\x8b\x00other"}, push=True)
    put(repo / "mine", {snap: b"\x1f\x8b\x00mine", "data/live/novig_books/A/book.json.gz": b"\x1f\x8b\x00book"})
    r = save(repo, *args)
    assert r.returncode == 0, r.stdout + r.stderr
    assert upstream(repo, snap) == b"\x1f\x8b\x00other" and upstream(repo, "data/live/novig_books/A/book.json.gz") == b"\x1f\x8b\x00book"


def test_a_records_conflict_fails_loudly_unless_the_job_asked_for_ours(repo):
    put(repo / "other", {"rec.csv": b"a\n2\n"}, push=True)
    put(repo / "mine", {"rec.csv": b"a\n3\n", "new.txt": b"kept"})
    r = save(repo)
    assert r.returncode == 1 and "::error::" in r.stdout and "NOT saved" in r.stdout
    r = save(repo, "ours")
    assert upstream(repo, "rec.csv") == b"a\n2\n" and upstream(repo, "new.txt") == b"kept"        # the rest is saved
    assert r.returncode == 1 and "::error::rec.csv: 1 rows from this run were NOT saved" in r.stdout   # and the lost row is loud


def test_ours_is_green_when_no_row_was_lost(repo):
    put(repo / "other", {"rec.csv": b"a\n1\n2\n", "page.md": b"built 1\n"}, push=True)
    put(repo / "mine", {"rec.csv": b"a\n1\n2\n", "page.md": b"built 2\n", "new.txt": b"kept"})
    r = save(repo, "ours")
    assert r.returncode == 0 and "::error::" not in r.stdout and upstream(repo, "new.txt") == b"kept"


def test_a_push_that_never_works_is_red(repo):
    put(repo / "mine", {"new.txt": b"x"})
    git(repo / "mine", "remote", "set-url", "origin", str(repo / "gone.git"))
    assert save(repo).returncode == 1


@pytest.mark.parametrize("name", LIVE)
def test_every_live_job_saves_with_the_shared_script(name):
    y = (ROOT / ".github" / "workflows" / f"{name}.yml").read_text()
    assert "bash scripts/ci_commit_push.sh" in y and not re.search(r"git push", y)


def ev(**k):
    return {"league_name": "NFL", "starts": "2026-12-20T18:00:00Z", **k}


def test_an_empty_pinnacle_board_says_why():
    now = dt.datetime(2026, 12, 20, 2, 0, tzinfo=UTC)
    game = ev(event_id=1, home="Green Bay Packers", away="Miami Dolphins")
    prop = ev(event_id=2, parent_id=1, special_category="Player Props", special_units="Passing Yards")
    other = ev(event_id=3, parent_id=1, special_category="Game Props", special_units="Points")
    s = C.board_shape({"events": [game, other]}, now)
    assert (s["entries"], s["games"], s["games_24h"], s["player_props"]) == (2, 1, 1, 0)
    assert "sent no player props" in C.empty_note(s, 0)
    s = C.board_shape({"events": [game, prop]}, now)
    assert "1 player-prop entries but none could be read" in C.empty_note(s, 0)
    assert C.empty_note(s, 1) is None
    early = C.board_shape({"events": [game]}, now - dt.timedelta(days=4))            # midweek: no props yet is normal
    assert C.empty_note(early, 0) is None


def test_refresh_reports_an_empty_feed_without_calling_it_ok_or_failed(tmp_path):
    ctx = R.Ctx(root=tmp_path, now=dt.datetime(2026, 12, 20, tzinfo=UTC), env={})
    f = R.Feed("pinn_board", "Pinnacle", "Mix", [[sys.executable, "-c", f"print('::warning::{C.EMPTY}: 0 usable props')"]],
               empty_on=("PINNACLE PROPS EMPTY",))
    r = R.run_group([f], ctx)[0]
    assert r.status == "empty" and r.note.startswith(C.EMPTY)
    assert R.read_ledger(ctx)[0]["status"] == "empty" and "EMPTY" in R.summary_md("main", [f], [r], ctx)
    assert any(C.EMPTY in m for x in R.main_feeds() if x.key == "pinn_board" for m in x.empty_on)


def test_preview_names_each_game_it_leaves_out(tmp_path, monkeypatch, capsys):
    import engine_paper as EP
    import engine_preview as EV
    monkeypatch.setattr(EP, "INJ", tmp_path)
    for n in ("20261218T1759Z_w15.json.gz", "20261220T1756Z_w15.json.gz"):
        (tmp_path / n).write_bytes(b"")
    now = dt.datetime(2026, 12, 20, 21, 41, tzinfo=UTC)
    games = {"2026_15_NE_KC": ("KC|NE", "2026-12-21 20:15"), "2026_15_DET_MIN": ("DET|MIN", "2026-12-20 20:20"),
             "2026_15_AAA_BBB": ("AAA|BBB", "2026-12-21 20:15"), "2026_15_ATL_WAS": ("ATL|WAS", "2026-12-20 13:00")}
    books = pl.DataFrame({"game_id": ["2026_15_NE_KC", "2026_15_DET_MIN"],
                          "book_fetched_utc": ["2026-12-18T18:20:00Z", "2026-12-20T21:36:00Z"]})
    new = pl.DataFrame({"game_id": ["2026_15_DET_MIN"]})
    miss = {m["game_id"]: m["why"] for m in EV.missing_games(games, books, new, now)}
    assert set(miss) == {"2026_15_NE_KC", "2026_15_AAA_BBB"}                          # started and priced games are not listed
    assert "79 h before kickoff" in miss["2026_15_NE_KC"] and "no Novig order book" in miss["2026_15_AAA_BBB"]
    EV.report_run(tmp_path, "t", 15, new, books, EV.missing_games(games, books, new, now))
    out = capsys.readouterr().out
    assert "1 provisional sides from 1 games; 2 games" in out and "::warning::no sides for 2026_15_NE_KC" in out
