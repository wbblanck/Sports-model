"""Props mix v2 tracker (docs/mix_v2_rules.md). Unvalidated; tracker records, not recommendations.

  python scripts/mix_v2.py run     # one run of the new simulator: its forecast record and games to watch (docs/sim_record.md), then
                                   # both simulators on this week's DraftKings props from the newest saved ParlayAPI snapshot
  python scripts/mix_v2.py grade   # settle official v2 picks, write data/live/mix_v2_record_2026.csv and docs/mix_v2_live.md, and
                                   # grade the simulator's forecast record
"""
from __future__ import annotations

import sys

import polars as pl

from nflbet import config
from nflbet.gamesim import forecast as F, mix_live as ML, mix_v2 as M
from nflbet.props import live as Lv


def props(week: int, when, data: dict, ran: tuple) -> None:
    """Score this week's DraftKings props with the volumes of the run already made."""
    snap = ML.latest_snapshot()
    if snap is None or not snap.name.endswith(f"_w{week}.json.gz"):
        print(f"props mix v2, week {week}: no ParlayAPI snapshot for this week yet ({snap.name if snap else 'none'}); nothing to score")
        return
    tmp = Lv.LIVE / "tmp" / "mix_v2_dk_lines.csv"
    if not ML.lines_file(snap, M.SEASON, week, tmp):
        print(f"props mix v2, week {week}: snapshot {snap.name} has no DraftKings rows for this week's games"); return
    scored, log, games = M.score(M.SEASON, tmp, when, snap.name, data, ran=ran)
    Lv.append(scored, M.PROPS)
    Lv.append(log, M.RUNS)
    Lv.append(games, M.GAMES)
    pk = ML.picks_from(scored)
    print(f"props mix v2, week {week}: {log.height} games not yet started, {scored.height} props scored, {pk.height} picks "
          f"(snapshot {snap.name})")


def do_run() -> None:
    week = Lv.current_week(M.SEASON)
    if week is None:
        print("season over"); return
    when = Lv.now_utc()
    data = {**M.load_inputs(), "now": when}
    ran, run = F.run(M.SEASON, week, data)
    props(week, when, data, ran)                      # the tracker first: a fault in what follows cannot lose it
    n, _ = F.save(run, M.SEASON, week, data, when)
    print(f"simulator, week {week}: forecasts saved for {n} games not yet started, with {F.RP.KEEP} games to watch of each")


def do_grade() -> None:
    grade_props()
    import nflreadpy as nfl

    print(f"simulator record: {F.grade(nfl.load_schedules(seasons=[M.SEASON]))} finished games graded")


def grade_props() -> None:
    if not M.PROPS.exists() or not M.PROPS.stat().st_size:
        print("props mix v2: no runs yet"); return
    props = pl.read_csv(M.PROPS, infer_schema_length=0)
    runs = pl.read_csv(M.RUNS, infer_schema_length=0)
    g = ML.grade(props, runs, M.SEASON)
    g.write_csv(M.RECORD)
    if M.GAMES.exists() and M.GAMES.stat().st_size:
        import nflreadpy as nfl

        M.results(pl.read_csv(M.GAMES, infer_schema_length=0), nfl.load_schedules(seasons=[M.SEASON])).write_csv(M.RESULTS)
    t = Lv.record(g)
    j = M.judge(props, runs)
    ll = lambda k: f"{j.get(k, float('nan')):.4f}"  # noqa: E731
    print(f"props mix v2: {t['W']}-{t['L']}-{t['P']}, {t['units']:+.2f} units (pending {t['pending']}, void {t['void']}); "
          f"log loss on {j.get('n', 0)} official props: v2 {ll('ll_v2')}, v1 {ll('ll_v1')}, DK {ll('ll_dk')}")
    lines = [f"# Props mix v2 live tracker, {M.SEASON}", "",
             "Rules: docs/mix_v2_rules.md. **Unvalidated.** A pick is a side the v2 blend gives 55% or more, at DraftKings' price.",
             f"Updated {Lv.now_utc().strftime('%Y-%m-%d %H:%M')} UTC.", "",
             f"**Picks: {t['W']}-{t['L']}" + (f"-{t['P']}" if t["P"] else "") +
             (f", {t['units']:+.2f} units, ROI {t['roi']:+.1%}" if t["win_pct"] is not None else "") +
             f"** ({t['pending']} pending, {t['void']} void).", "",
             f"Log loss on {j.get('n', 0)} official props from final games: v2 {ll('ll_v2')}, v1 {ll('ll_v1')}, DraftKings "
             f"{ll('ll_dk')} (lower is better; judged once after the 2027 regular season).", ""]
    (config.ROOT / "docs" / "mix_v2_live.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    {"run": do_run, "grade": do_grade}[sys.argv[1]]()
