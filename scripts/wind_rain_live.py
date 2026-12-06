"""Live wind-and/or-rain unders tracker C1 (docs/wind_rain_rules.md). Runs in GitHub Actions (the sandbox cannot reach
Open-Meteo or nflverse). Started by hand (.github/workflows/wind-rain-live.yml), no schedule.

  python scripts/wind_rain_live.py record   # before kickoff: forecast wind + rain + DraftKings total, eligible games
  python scripts/wind_rain_live.py grade    # after games: grade official rows, write docs/wind_rain_live.md
"""
from __future__ import annotations

import csv
import datetime as dt
import sys
import time
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import wind_live as WL  # noqa: E402  (schedule, stadium coordinates, ESPN odds, grading helpers)
from nflbet.execution import wind as W  # noqa: E402
from nflbet.execution import windrain as C  # noqa: E402
from nflbet.sources.http import RESEARCH_UA, get_json  # noqa: E402
from nflbet.sources.weather import kickoff_utc  # noqa: E402

SEASON = WL.SEASON
HORIZON_H = WL.HORIZON_H
FORECAST = WL.FORECAST
OUT = ROOT / "data" / "live" / "windrain"
RECORDS = OUT / f"records_{SEASON}.csv"
REPORT = ROOT / "docs" / "wind_rain_live.md"
FIELDS = ["run_utc", "game_id", "week", "kickoff_utc", "away_team", "home_team", "stadium_id", "roof", "wind_mph",
          "precip_mm", "trigger", "pick", "book", "dk_total", "over_price", "under_price", "nflverse_total", "note"]


def forecast_hourly(lat: float, lon: float, day: dt.date) -> dict[str, tuple[float | None, float | None]]:
    q = urllib.parse.urlencode({"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}",
                                "hourly": "wind_speed_10m,precipitation", "wind_speed_unit": "mph",
                                "precipitation_unit": "mm", "timezone": "UTC", "start_date": day.isoformat(),
                                "end_date": (day + dt.timedelta(days=1)).isoformat()})
    for attempt in range(4):       # the first live run (2026-12-06) hit an HTTP error while Wind live ran beside it
        try:
            h = get_json(f"{FORECAST}?{q}", {"User-Agent": RESEARCH_UA}, timeout=60, pace=0.5, retries_429=4,
                         backoff=15)["hourly"]
            break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(30 * (attempt + 1))
    return {t: (w, p) for t, w, p in zip(h["time"], h["wind_speed_10m"], h["precipitation"])}


def record() -> None:
    now = dt.datetime.now(dt.timezone.utc)
    coords = WL.stadiums()
    rows = []
    for g in WL.schedule():
        if g.get("week") is None or not g.get("gameday") or not g.get("gametime"):
            continue
        ko = kickoff_utc(g["gameday"], g["gametime"])
        if not W.eligible(g, now, ko, HORIZON_H) or not C.counts(WL.iso(ko)):
            continue
        row = {k: "" for k in FIELDS}
        row.update(run_utc=WL.iso(now), game_id=g["game_id"], week=g["week"], kickoff_utc=WL.iso(ko),
                   away_team=g["away_team"], home_team=g["home_team"], stadium_id=g.get("stadium_id") or "",
                   roof=g.get("roof") or "", nflverse_total=g.get("total_line") if g.get("total_line") is not None else "")
        notes = []
        if row["stadium_id"] in coords:
            try:
                lat, lon = coords[row["stadium_id"]]
                wr = C.window(forecast_hourly(lat, lon, ko.date()), ko)
                if wr is None:
                    notes.append("forecast incomplete")
                else:
                    t = C.trigger(*wr)
                    row.update(wind_mph=round(wr[0], 2), precip_mm=round(wr[1], 2), trigger=t, pick="under" if t else "")
            except Exception as e:  # noqa: BLE001 - a failed fetch is recorded, never guessed
                notes.append(f"forecast error: {type(e).__name__} {getattr(e, 'code', '')}".strip())
        else:
            notes.append("no stadium coordinates")
        if g.get("espn"):
            try:
                book, tot, op, up = WL.dk_total(str(g["espn"]))
                row.update(book=book, dk_total="" if tot is None else tot, over_price="" if op is None else op,
                           under_price="" if up is None else up)
            except Exception as e:  # noqa: BLE001
                notes.append(f"odds error: {type(e).__name__}")
        else:
            notes.append("no ESPN id")
        row["note"] = "; ".join(notes)
        rows.append(row)
        print(row)
    OUT.mkdir(parents=True, exist_ok=True)
    new = not RECORDS.exists()
    with open(RECORDS, "a", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            wr.writeheader()
        wr.writerows(rows)
    print(f"recorded {len(rows)} games, {sum(r['pick'] == 'under' for r in rows)} flagged")


def read_records() -> list[dict]:
    if not RECORDS.exists():
        return []
    with open(RECORDS) as f:
        return list(csv.DictReader(f))


def wind_tracker_picks() -> set[str]:
    """Games the frozen 8-15 knot wind tracker holds an official under pick for (overlap is reported, not merged)."""
    p = ROOT / "data" / "live" / "wind" / f"records_{SEASON}.csv"
    if not p.exists():
        return set()
    with open(p) as f:
        return {r["game_id"] for r in W.official(list(csv.DictReader(f))) if r["pick"] == "under"}


def grade_rows(off: list[dict], games: dict[str, dict]) -> list[dict]:
    out = []
    for r in off:
        g, r = games.get(r["game_id"], {}), dict(r)
        line, price = WL.fnum(r["dk_total"]), WL.fnum(r["under_price"])
        if line is None:
            line, price, r["line_src"] = WL.fnum(r["nflverse_total"]), None, "nflverse at -110"
        else:
            r["line_src"] = r["book"] or "book"
        hs, as_ = g.get("home_score"), g.get("away_score")
        if hs is None or as_ is None:
            r["result"], r["units"] = "", ""
        elif (g.get("roof") or "") not in W.ROOFS:
            r["result"], r["units"] = "void (roof)", 0.0
        elif line is None or r["wind_mph"] == "":
            r["result"], r["units"] = "void (no line or forecast)", 0.0
        else:
            r["points"] = hs + as_
            r["result"], r["units"] = W.grade(hs + as_, line, price)
        r["line"] = line
        out.append(r)
    return out


def grade() -> None:
    games = {g["game_id"]: g for g in WL.schedule()}
    graded = grade_rows(W.official(read_records(), key="wind_mph"), games)
    both = wind_tracker_picks()
    picks = [r for r in graded if r["pick"] == "under"]
    done = [r for r in picks if r["result"] in ("W", "L", "P")]
    w, l_, p, u = WL.summary(done)
    n = w + l_
    lines = ["# Live wind-and/or-rain unders C1 (unvalidated)", "",
             "Rules: docs/wind_rain_rules.md. **Not validated.** The rule comes from market-hawk's own look at 2018-2024, "
             "which is exploratory. This page records it on games after the rules were committed and grades final scores.",
             f"Updated {WL.iso(dt.datetime.now(dt.timezone.utc))}.", "",
             "## Record (official picks: forecast wind >= 15 mph or rain/snow >= 1.0 mm)", ""]
    if n:
        lines += [f"**{w}-{l_}-{p}**, under rate {w / n:.3f} (break-even {W.BREAK_EVEN:.4f}), units {u:+.2f}, "
                  f"ROI {u / (n + p):+.1%}. Interim one-sided binomial p = {W.binom_p_greater(w, n):.3f} "
                  "(descriptive; the verdict is after the 2027 regular season)."]
    else:
        lines += ["No graded picks yet."]
    lines += ["", "## By trigger (descriptive)", "", "| trigger | W | L | P | units |", "|---|---|---|---|---|"]
    for t in ("wind", "rain", "both"):
        a = WL.summary([r for r in done if r["trigger"] == t])
        lines.append(f"| {t} | {a[0]} | {a[1]} | {a[2]} | {a[3]:+.2f} |")
    lines += ["", "## By week", "", "| week | W | L | P | units |", "|---|---|---|---|---|"]
    for wk in sorted({int(r["week"]) for r in done}):
        a = WL.summary([r for r in done if int(r["week"]) == wk])
        lines.append(f"| {wk} | {a[0]} | {a[1]} | {a[2]} | {a[3]:+.2f} |")
    lines += ["", "## Every official pick", "",
              "| week | game | kickoff (UTC) | wind mph | rain mm | trigger | also in 8-15 kn wind tracker | line | under price | points | result | units |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in picks:
        lines.append(f"| {r['week']} | {r['away_team']} @ {r['home_team']} | {r['kickoff_utc']} | {r['wind_mph']} | "
                     f"{r['precip_mm']} | {r['trigger']} | {'yes' if r['game_id'] in both else 'no'} | "
                     f"{r['line'] if r['line'] is not None else ''} | {r['under_price']} | {r.get('points', '')} | "
                     f"{r['result'] or 'pending'} | {r['units']} |")
    lines += ["", "## Descriptive: every recorded outdoor game, flagged or not (not picks)", "",
              "| group | graded | unders | pushes |", "|---|---|---|---|"]
    for name, rs in (("flagged", [r for r in graded if r["pick"] == "under"]), ("not flagged", [r for r in graded if r["pick"] != "under" and r["wind_mph"] != ""])):
        rs = [r for r in rs if r["result"] in ("W", "L", "P")]
        lines.append(f"| {name} | {len(rs)} | {sum(r['result'] == 'W' for r in rs)} | {sum(r['result'] == 'P' for r in rs)} |")
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    {"record": record, "grade": grade}[sys.argv[1]]()
