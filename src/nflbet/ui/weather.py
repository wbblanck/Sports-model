"""Weather totals tab: the two forecast-wind trackers' official unders and their records (presentation only).

Reads data/live/wind/ and data/live/windrain/ and grades with the trackers' own scripts (scripts/wind_live.py,
scripts/wind_rain_live.py) against nflverse final scores, so the tab and docs/wind_live.md, docs/wind_rain_live.md agree.
Nothing is written. If nflverse cannot be read, the picks are listed without results and the tab says so.
"""
from __future__ import annotations

import datetime as dt
import html
from zoneinfo import ZoneInfo

from nflbet.execution import wind as W
from nflbet.ui import settle as Sl

ET = ZoneInfo("America/New_York")
REPO = "https://github.com/wbblanck/Sports-model/blob/main/"
TRACKERS = (
    ("wind_live", "forecast_kn", "Wind unders, 8 to 15 knots", "docs/wind_live_rules.md",
     "The under on outdoor games whose forecast wind is 8 to under 15 knots. The rule failed its 2000-2014 test. Judged once, after the 2027 season."),
    ("wind_rain_live", "wind_mph", "Wind and/or rain unders (C1)", "docs/wind_rain_rules.md",
     "The under on outdoor games whose forecast wind is 15 mph or more, or rain or snow 1.0 mm or more, from Dec 8 on. The rule comes from "
     "Market Hawk's exploratory look, with no confirming test. Judged once, after the 2027 regular season."),
)


def _esc(x) -> str:
    return html.escape(str(x), quote=True)


def _when(ts: str) -> str:
    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(ET)
    return f"{t:%a %b} {t.day}, {t.hour % 12 or 12}:{t:%M} {'AM' if t.hour < 12 else 'PM'}"


def picks(mod, key: str, games: dict[str, dict]) -> list[dict]:
    """The tracker's official under picks, newest kickoff first, graded where a final score exists."""
    rows = mod.grade_rows(W.official(mod.read_records(), key=key), games)
    return sorted((r for r in rows if r["pick"] == "under"), key=lambda r: r["kickoff_utc"], reverse=True)


def tracker(mod, key: str, title: str, rules: str, about: str, games: dict[str, dict], now: dt.datetime) -> str:
    rows = picks(mod, key, games)
    done = [r for r in rows if r["result"] in ("W", "L", "P")]
    w, l_, p = (sum(r["result"] == k for r in done) for k in ("W", "L", "P"))
    units = sum(float(r["units"]) for r in done)
    n = len(done)
    out = (f'<section class="block"><div class="sechead"><div><p class="eyebrow">Record only · unvalidated</p><h2>{_esc(title)}</h2></div></div>'
           f'<p class="lede">{_esc(about)} <a href="{REPO}{rules}">Rules</a>.</p>'
           '<div class="otiles">'
           f'<div class="otile"><span class="k">Record</span><span class="v">{w}-{l_}{f"-{p}" if p else ""}</span><span class="s">{n} graded</span></div>'
           f'<div class="otile"><span class="k">Units</span><span class="v">{units:+.2f}</span><span class="s">1 unit per pick at the recorded under price</span></div>'
           f'<div class="otile"><span class="k">ROI</span><span class="v">{f"{units / n:+.1%}" if n else "–"}</span><span class="s">descriptive, no verdict yet</span></div></div>')
    if not rows:
        return out + '<p class="waiting">No picks recorded yet.</p></section>'
    body = ""
    for r in rows:
        started = dt.datetime.fromisoformat(r["kickoff_utc"].replace("Z", "+00:00")) <= now
        res = r["result"] or ("Awaiting score" if started else "Upcoming")
        kind = {"W": "win", "L": "loss"}.get(r["result"], "idle")
        fc = f'{float(r["forecast_kn"]):.1f} kn' if key == "forecast_kn" else f'{float(r["wind_mph"]):.1f} mph, {float(r["precip_mm"] or 0):.1f} mm'
        price = f'{float(r["under_price"]):+.0f}' if r["under_price"] not in (None, "") else "–"
        line = "–" if r["line"] is None else f'{r["line"]:g}'
        body += (f'<tr><td>Week {_esc(r["week"])}</td><td>{_esc(r["away_team"])} at {_esc(r["home_team"])}</td><td>{_esc(_when(r["kickoff_utc"]))}</td>'
                 f'<td>{_esc(fc)}</td><td>Under {line}</td><td>{price}</td><td>{_esc(r.get("points", "–"))}</td>'
                 f'<td><span class="chip {kind}">{_esc({"W": "✓ W", "L": "✗ L", "P": "– P"}.get(res, res))}</span></td></tr>')
    return (out + '<div class="tablewrap"><table class="num"><thead><tr>'
            + "".join(f'<th scope="col">{h}</th>' for h in ("Week", "Game", "Kickoff (ET)", "Forecast", "Pick", "Price", "Points", "Result"))
            + f'</tr></thead><tbody>{body}</tbody></table></div></section>')


def section(now: dt.datetime) -> str:
    note, out = "", ""
    try:
        games = {g["game_id"]: g for g in Sl.script("wind_live").schedule()}
    except Exception as e:  # noqa: BLE001 - the picks still show, without results
        games = {}
        note = f'<p class="note"><b>Results not shown:</b> nflverse could not be read when this page was built ({_esc(type(e).__name__)}).</p>'
    for name, key, title, rules, about in TRACKERS:
        try:
            out += tracker(Sl.script(name), key, title, rules, about, games, now)
        except Exception as e:  # noqa: BLE001 - the rest of the page must still build
            out += f'<section class="block"><h2>{_esc(title)}</h2><p class="empty">This tracker could not be read ({_esc(type(e).__name__)}).</p></section>'
    return note + out
