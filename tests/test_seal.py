"""scripts/seal_records.py: edit, delete and reorder of a sealed row must each break the seal; appends and grading must not."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import seal_records as SR  # noqa: E402

RUNS = "run_utc,game_id,side\n2026-11-01T10:00Z,g1,over\n2026-11-01T11:00Z,g2,under\n2026-11-01T12:00Z,g3,over\n"
REC = "run_utc,player,side,line,actual,result,units\n2026-11-01T10:00Z,A,over,50.5,,,\n2026-11-01T10:00Z,B,under,2.5,,,\n"


@pytest.fixture
def live(tmp_path, monkeypatch):
    d = tmp_path / "live"
    d.mkdir()
    monkeypatch.setattr(SR, "LIVE", d)
    monkeypatch.setattr(SR, "LEDGER", tmp_path / "seals" / "seals.jsonl")
    (d / "s1_runs_2026.csv").write_text(RUNS)
    (d / "s1_record_2026.csv").write_text(REC)
    (d / "notes.csv").write_text("x\n1\n")                       # not a tracker file: ignored
    return d


def run(cmd, *extra):
    return SR.main([cmd, *extra])


def test_unsealed_then_sealed_then_verified(live, capsys):
    assert [p.name for p in SR.files()] == ["s1_record_2026.csv", "s1_runs_2026.csv"]
    assert run("seal") == 0 and run("verify") == 0
    assert "last hash" in capsys.readouterr().out


def test_append_and_grading_do_not_break(live):
    run("seal")
    (live / "s1_runs_2026.csv").write_text(RUNS + "2026-11-01T13:00Z,g4,over\n")
    rows = REC.splitlines()
    graded = [rows[0], rows[2] + "47,lost,-1", rows[1] + "61,won,0.9"]      # graded and re-sorted
    (live / "s1_record_2026.csv").write_text("\n".join(graded) + "\n")
    assert run("verify") == 0


def test_edit_delete_reorder_of_a_sealed_run_each_break(live):
    run("seal")
    path = live / "s1_runs_2026.csv"
    for bad in (RUNS.replace("over", "under", 1),                                   # edit
                "\n".join(RUNS.splitlines()[:2]) + "\n",                             # delete the last row
                "\n".join([RUNS.splitlines()[0], *RUNS.splitlines()[2:3], RUNS.splitlines()[1]]) + "\n"):   # reorder
        path.write_text(bad)
        assert run("verify") == 1
    path.write_text(RUNS)
    assert run("verify") == 0


def test_edit_or_removal_of_a_graded_pick_breaks(live):
    run("seal")
    path = live / "s1_record_2026.csv"
    path.write_text(REC.replace("50.5", "49.5"))                                   # moved the line after the fact
    assert run("verify") == 1
    path.write_text("\n".join(REC.splitlines()[:2]) + "\n")                        # dropped a losing pick
    assert run("verify") == 1


def test_new_column_added_later_does_not_break(live):
    run("seal")
    (live / "s1_runs_2026.csv").write_text(RUNS.replace("side\n", "side,extra\n").replace("over\n", "over,1\n").replace("under\n", "under,2\n"))
    assert run("verify") == 0


def test_seal_refuses_while_broken_and_reseal_needs_a_reason(live):
    run("seal")
    (live / "s1_runs_2026.csv").write_text(RUNS.replace("g1", "gX"))
    with pytest.raises(SystemExit):
        run("seal")
    with pytest.raises(SystemExit):
        run("seal", "--reseal", "s1_runs_2026.csv")
    assert run("seal", "--reseal", "s1_runs_2026.csv", "--reason", "fixed a bad game id, see PR") == 0
    assert run("verify") == 0


def test_tampering_with_the_ledger_itself_is_caught(live):
    run("seal")
    text = SR.LEDGER.read_text().replace('"rows": 3', '"rows": 2')
    SR.LEDGER.write_text(text)
    with pytest.raises(ValueError):
        run("verify")


def test_missing_sealed_file_is_a_break(live):
    run("seal")
    (live / "s1_runs_2026.csv").unlink()
    assert run("verify") == 1


def test_enrichment_columns_and_number_formats_may_change_after_the_pick(live):
    (live / "s1_record_2026.csv").write_text("run_utc,player,side,line,odds,team,inj_self\n2026-11-01T10:00Z,A,over,50.5,-110,,\n")
    run("seal")
    (live / "s1_record_2026.csv").write_text("run_utc,player,side,line,odds,team,inj_self\n2026-11-01T10:00Z,A,over,50.5,-110,KC,Out\n")
    assert run("verify") == 0
    (live / "s1_record_2026.csv").write_text("run_utc,player,side,line,odds,team,inj_self\n2026-11-01T10:00Z,A,over,50.5,-105,KC,Out\n")
    assert run("verify") == 1                                                    # the recorded price is a pick column


def test_dropping_a_sealed_column_breaks(live):
    run("seal")
    (live / "s1_runs_2026.csv").write_text("run_utc,game_id\n2026-11-01T10:00Z,g1\n2026-11-01T11:00Z,g2\n2026-11-01T12:00Z,g3\n")
    assert run("verify") == 1


def test_cut_off_ledger_tail_is_caught_with_the_saved_hash(live, capsys):
    run("seal")
    n, last = SR.ledger.verify(SR.LEDGER)
    assert run("verify", "--expect-hash", last, "--expect-n", str(n)) == 0
    (live / "s1_runs_2026.csv").write_text(RUNS + "2026-11-01T13:00Z,g4,over\n")
    run("seal")                                                                  # a second seal for the grown file
    lines = SR.LEDGER.read_text().splitlines()
    SR.LEDGER.write_text("\n".join(lines[:-1]) + "\n")                          # cut the newest seal off
    assert run("verify") == 0                                                    # the chain alone cannot see it
    assert run("verify", "--expect-hash", last, "--expect-n", str(n + 1)) == 1


def test_retiring_a_deleted_file(live):
    run("seal")
    (live / "s1_runs_2026.csv").unlink()
    assert run("verify") == 1
    assert run("seal", "--reseal", "s1_runs_2026.csv", "--reason", "tracker renamed") == 0
    assert run("verify") == 0
