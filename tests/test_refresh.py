import datetime as dt
import sys

from nflbet.execution import refresh as R

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 10, 18, 0, tzinfo=UTC)


def ctx(tmp_path, **kw):
    return R.Ctx(root=tmp_path, now=NOW, env={"PINN_API": "x", "PARLAY_API_KEY": "y"}, **kw)


def fake(key, code="print('ok')", **kw):
    return R.Feed(key, key, "Tab", [[sys.executable, "-c", code]], **kw)


def test_scrub_hides_usage_and_email():
    assert R.scrub("ParlayAPI: 10 props; requests left 812") == "[usage line hidden]"
    assert R.scrub("x-requests-remaining: 5") == "[usage line hidden]"
    assert R.scrub("owner a.b+c@example.com ok") == "owner [email hidden] ok"
    assert R.scrub("Pinnacle: 40 props for 3 game(s)") == "Pinnacle: 40 props for 3 game(s)"


def test_ledger_gap_guard_and_force(tmp_path):
    c = ctx(tmp_path)
    f = fake("wind")
    assert R.skip_reason(f, c) is None
    R.write_ledger(c, [R.Result("wind", "ran")])
    assert "ran 0 min ago" in R.skip_reason(f, c)
    assert R.skip_reason(f, ctx(tmp_path, force=True)) is None
    later = R.Ctx(root=tmp_path, now=NOW + dt.timedelta(minutes=16), env={})
    assert R.skip_reason(f, later) is None


def test_failed_free_feed_can_retry_but_quota_feed_cannot(tmp_path):
    c = ctx(tmp_path)
    R.write_ledger(c, [R.Result("free", "failed"), R.Result("paid", "failed")])
    assert R.skip_reason(fake("free"), c) is None                    # free: only an OK run starts the gap
    assert "ran 0 min ago" in R.skip_reason(fake("paid", quota=True), c)   # quota: the failed attempt already spent calls


def test_skips_and_plans_are_not_written_to_the_ledger(tmp_path):
    c = ctx(tmp_path)
    R.write_ledger(c, [R.Result("a", "skipped"), R.Result("b", "planned")])
    assert not c.ledger_path.exists()


def test_parlay_snapshot_counts_for_the_gap(tmp_path):
    c = ctx(tmp_path)
    d = tmp_path / "data" / "live" / "parlay"
    d.mkdir(parents=True)
    (d / "20261210T1750Z_w14.json.gz").write_bytes(b"")
    assert R.newest_parlay(c) == dt.datetime(2026, 12, 10, 17, 50, tzinfo=UTC)
    assert "ran 10 min ago" in R.skip_reason(fake("s1", parlay=True, quota=True), c)
    (d / "20261210T1700Z_w14.json.gz").write_bytes(b"")
    old = tmp_path / "data" / "live" / "parlay" / "20261210T1750Z_w14.json.gz"
    old.unlink()
    assert R.skip_reason(fake("s1", parlay=True, quota=True), c) is None


def test_pinn_daily_budget_counts_all_three_files(tmp_path):
    c = ctx(tmp_path)
    live = tmp_path / "data" / "live"
    (live / "outliers").mkdir(parents=True)
    (live / "close").mkdir(parents=True)
    (live / "outliers" / "pinn_calls.csv").write_text("utc\n" + "".join(f"2026-12-10T0{i}:00:00Z\n" for i in range(5)) + "2026-12-09T23:00:00Z\n")
    (live / "close" / "pinnacle_runs_2026.csv").write_text("snap_utc,x\n2026-12-10T10:00:00Z,1\n2026-12-10T10:00:00Z,2\n2026-12-10T11:00:00Z,3\n")
    (live / "close" / "pinnacle_2026.csv").write_text("snap_utc,x\n2026-12-10T12:00:00Z,1\n")
    assert R.pinn_calls_today(c) == 5 + 2 + 1                         # rows of one board run count once; yesterday not at all
    monkey = R.PINN_DAILY_SOFT
    try:
        R.PINN_DAILY_SOFT = 8
        assert "daily budget" in R.skip_reason(fake("b", pinn=True), c)
        assert "daily budget" in R.skip_reason(fake("b", pinn=True), ctx(tmp_path, force=True))   # force never lifts the cap
    finally:
        R.PINN_DAILY_SOFT = monkey


def test_missing_secret_and_dependency_and_optional(tmp_path):
    c = R.Ctx(root=tmp_path, now=NOW, env={})
    assert "PINN_API is not set" in R.skip_reason(fake("a", secrets=("PINN_API",)), c)
    assert "waiting on s1" in R.skip_reason(fake("m", needs=("s1",)), c)
    c.results["s1"] = R.Result("s1", "ran")
    assert R.skip_reason(fake("m", needs=("s1",)), c) is None
    assert "not requested" in R.skip_reason(fake("r", optional_flag="recap"), c)
    c.recap = True
    assert R.skip_reason(fake("r", optional_flag="recap"), c) is None


def test_run_group_keeps_going_after_a_failure_and_reports(tmp_path, capsys):
    c = ctx(tmp_path)
    feeds = [fake("one", "import sys; print('boom'); sys.exit(3)"), fake("two", "print('fine')"),
             fake("three", "print('x')", needs=("one",))]
    res = R.run_group(feeds, c)
    assert [r.status for r in res] == ["failed", "ran", "skipped"]
    assert "exit 3: boom" in res[0].note
    md = R.summary_md("main", feeds, res, c)
    assert "| one | Tab | FAILED |" in md and "waiting on one" in md
    rows = R.read_ledger(c)
    assert [(r["feed"], r["status"]) for r in rows] == [("one", "fail"), ("two", "ok")]


def test_alert_file_and_fail_text_turn_a_clean_exit_into_a_failure(tmp_path):
    c = ctx(tmp_path)
    (tmp_path / "data" / "live" / "tmp").mkdir(parents=True)
    alarm = "import pathlib; pathlib.Path('data/live/tmp/ALERT').write_text('week 14: line source failed\\n')"
    r = R.run_feed(fake("s1", alarm, alert_file="data/live/tmp/ALERT"), c)
    assert r.status == "failed" and "line source failed" in r.note
    stale = tmp_path / "data/live/tmp/ALERT"
    stale.write_text("old\n")
    assert R.run_feed(fake("s1b", "print('fine')", alert_file="data/live/tmp/ALERT"), c).status == "ran"   # stale alert cleared first
    assert R.run_feed(fake("p", "print('Pinnacle board unavailable: X')", fail_on=("board unavailable",)), c).status == "failed"
    assert R.run_feed(fake("q", "print('::error::bad')"), c).status == "failed"


def test_own_guard_marker_is_a_skip_and_not_a_run(tmp_path):
    c = ctx(tmp_path)
    r = R.run_feed(fake("pc", "print('18:00 UTC: no game kicks off within 60 minutes')", skip_marker="no game kicks off within"), c)
    assert r.status == "skipped"
    R.write_ledger(c, [r])
    assert not c.ledger_path.exists()                                  # a click in the window right after is not blocked


def test_usage_lines_never_reach_the_log(tmp_path, capsys):
    script = tmp_path / "noisy.py"
    script.write_text("print('ParlayAPI: 5 props; requests left 77')\nprint('contact me@x.org')\n")
    R.run_feed(R.Feed("pa", "pa", "Tab", [[sys.executable, str(script)]]), ctx(tmp_path))
    out = capsys.readouterr().out
    assert "77" not in out and "me@x.org" not in out and "[usage line hidden]" in out


def test_plan_mode_runs_nothing_and_writes_nothing(tmp_path):
    c = ctx(tmp_path, plan=True)
    marker = tmp_path / "ran.txt"
    f = fake("a", f"open({str(marker)!r}, 'w').write('x')")
    res = R.run_group([f, fake("b", needs=("a",))], c)
    assert [r.status for r in res] == ["planned", "planned"]
    assert not marker.exists() and not c.ledger_path.exists()


def test_feed_lists_are_ordered_and_consistent():
    keys = [f.key for f in R.main_feeds()]
    assert keys.index("s1_run") < keys.index("mix_run") and "dashboard_file" not in keys
    assert keys.index("s1_grade") > keys.index("s1_run")
    assert "agreement" not in keys and [f.key for f in R.agreement_feeds()] == ["agreement", "model_pairs", "edge_forward", "td_forward", "crowd_forward"]   # runs after the engine stage
    assert [f.key for f in R.engine_feeds("6")] == ["injuries", "novig", "dk_after_novig", "td_prices", "engine_preview"]
    for f in R.main_feeds() + R.engine_feeds("6") + R.agreement_feeds():
        for need in f.needs:
            assert need in keys or need == "novig"
        for cmd in f.cmds:
            assert (R.ROOT / cmd[1]).exists(), cmd


def test_nothing_in_the_feed_lists_is_scheduled_or_unfrozen():
    # every command is an existing script run once: no loops (`watch`), no pinger
    for f in R.main_feeds() + R.engine_feeds("6") + R.agreement_feeds():
        for cmd in f.cmds:
            assert "watch" not in cmd and "--hours" not in cmd[2:3] or f.key == "novig"


def test_workflow_is_manual_only():
    import yaml

    wf = yaml.safe_load((R.ROOT / ".github" / "workflows" / "refresh-all.yml").read_text())
    assert list(wf[True]) == ["workflow_dispatch"]                      # no schedule, no push, no workflow_run
    text = (R.ROOT / ".github" / "workflows" / "refresh-all.yml").read_text()
    assert "schedule:" not in text.replace("# ", "#").split("on:")[1].split("jobs:")[0]
    jobs = wf["jobs"]
    assert set(jobs) == {"gate", "main", "engine", "tabpfn", "agreement", "pages", "late", "finish"}
    assert jobs["main"]["needs"] == "gate" and jobs["tabpfn"]["needs"] == "gate" and jobs["engine"]["needs"] == ["gate", "main"]
    assert jobs["agreement"]["needs"] == ["gate", "main", "engine"]     # the slow jobs never hold up the dashboard
    assert jobs["pages"]["needs"] == ["gate", "main", "engine", "agreement"]
    assert jobs["late"]["needs"] == ["gate", "main", "engine"]
    assert jobs["finish"]["needs"] == ["gate", "tabpfn", "pages", "late"]
    for name in ("tabpfn", "late"):                                     # they install third-party packages: no deploy rights
        assert jobs[name]["permissions"] == {"contents": "write"}
    for name, job in jobs.items():                                      # nothing runs unless the gate says so
        if name != "gate":
            assert "needs.gate.outputs.go == 'true'" in job["if"]
    for name in ("tabpfn", "late", "finish"):
        assert "!inputs.plan_only" in jobs[name]["if"]
    assert wf[True]["workflow_dispatch"]["inputs"]["manual"]["default"] is False   # left out = timer run, with limits


def test_novig_books_step_gets_more_than_the_default_time_limit():
    feeds = {f.key: f for f in R.engine_feeds("120")}
    assert feeds["novig"].timeout == R.NOVIG_TIMEOUT >= 50 * 60       # 5,000 books at ~0.6 s each; 25 min cut a 120 h run off at 2,418
    assert feeds["novig"].timeout < 60 * 60                           # books older than 60 min after the catalog read are rejected
    assert feeds["injuries"].timeout == 1500


def test_second_draftkings_download_only_follows_a_novig_read_and_is_kept_apart(tmp_path):
    feeds = {f.key: f for f in R.engine_feeds("6")}
    f, c = feeds["dk_after_novig"], ctx(tmp_path)
    assert "waiting on novig" in R.skip_reason(f, c)
    c.results["novig"] = R.Result("novig", "skipped")
    assert "waiting on novig" in R.skip_reason(f, c)                   # no new Novig prices, no call spent
    c.results["novig"] = R.Result("novig", "ran")
    assert R.skip_reason(f, c) is None
    c.env.pop("PARLAY_API_KEY")
    assert "PARLAY_API_KEY is not set" in R.skip_reason(f, c)
    # the page's engine view does not depend on it, and its files never count as the S1 run's own download
    assert feeds["engine_preview"].needs == ("novig",)
    d = tmp_path / "data" / "live" / "parlay_after_novig"
    d.mkdir(parents=True)
    (d / "20261210T1759Z_w14.json.gz").write_bytes(b"")
    assert R.newest_parlay(c) is None
    import yaml
    engine = yaml.safe_load((R.ROOT / ".github" / "workflows" / "refresh-all.yml").read_text())["jobs"]["engine"]["steps"]
    assert "PARLAY_API_KEY" in next(s for s in engine if s.get("name") == "Refresh feeds")["env"]
    assert "[ -d data/live/parlay_after_novig ] && git add data/live/parlay_after_novig" in next(s for s in engine if s.get("name") == "Commit")["run"]
