"""The data behind This week, Player props and Spreads: every recorded side with its price over time, and the season's graded picks play by play. The figures are the
ones the trackers and the other tabs use; the script only draws them."""
from __future__ import annotations

import gzip
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import polars as pl

from nflbet import dashboard as D
from nflbet.props import bestprice as Bp
from nflbet.props import live as Lv
from nflbet.site import field as F
from nflbet.site import market as M
from nflbet.sources.ids import TEAMS, game_key, norm_name

NICK = dict(ARI="Cardinals", ATL="Falcons", BAL="Ravens", BUF="Bills", CAR="Panthers", CHI="Bears", CIN="Bengals", CLE="Browns", DAL="Cowboys", DEN="Broncos", DET="Lions", GB="Packers",
            HOU="Texans", IND="Colts", JAX="Jaguars", KC="Chiefs", LA="Rams", LAC="Chargers", LV="Raiders", MIA="Dolphins", MIN="Vikings", NE="Patriots", NO="Saints", NYG="Giants", NYJ="Jets",
            PHI="Eagles", PIT="Steelers", SEA="Seahawks", SF="49ers", TB="Buccaneers", TEN="Titans", WAS="Commanders")
PHOTOS = Path(__file__).parent / "assets" / "photos"
HEADSHOT = "https://a.espncdn.com/combiner/i?img=/i/headshots/nfl/players/full/{}.png&w=440&h=320"
STATUS = ["Out", "Injured Reserve", "Doubtful", "Questionable"]
SHOWN = ("Bet Now", "Wait", "Monitor")

fx = lambda t: F.FIX.get(t, t)
american = lambda cost: round(Bp.american(cost))
unix = lambda ts: int(Lv.parse_ts(ts).timestamp())
minus = lambda s: str(s).replace("-", "−")


def num(v) -> float | None:
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def word(side: str, line: float, market: str) -> str:
    from nflbet.site.tabs import LOWER
    return f"{side} {float(line):g} {LOWER.get(market, market)}".replace("yds", "yards")


class Prices:
    """A side's saved prices by sportsbook up to the run its pick comes from, and Novig's open orders."""

    def __init__(self, c, end: int, first: int):
        self.end, self.hist, self.book, self.runs = end, {}, {}, {}
        if c.board:
            self.hist, self.book = M.snapshots(c.live, c.week, first - 6 * 86400)
        mb = c.d.get("mix_best")
        if mb is not None and mb.height:
            for r in mb.filter(pl.col("week").cast(pl.Int64) == c.week).iter_rows(named=True):
                self.runs.setdefault((r["player_id"], r["market"], r["side"], float(r["line"])), {})[unix(r["run_utc"])] = D.venue_quotes(r)

    def of(self, r: dict, px: list) -> tuple[dict, list, int]:
        k = (norm_name(r["player"]), game_key(fx(r["home"]), fx(r["away"])), r["market"], float(r["line"]))
        i, h = 1 if r["side"] == "over" else 2, {}
        for v, pts in self.hist.get(k, {}).items():
            for q in pts:
                if q[i] and q[0] <= self.end:
                    h.setdefault(v, {})[q[0]] = q[i]
        for t, qs in self.runs.get((r["player_id"], r["market"], r["side"], float(r["line"])), {}).items():
            for v, cost, _, ok in qs:
                if ok and t <= self.end:                       # the run's own reading replaces the snapshot it was made from
                    h[v] = {z: p for z, p in h.get(v, {}).items() if abs(z - t) >= 5400} | {t: cost}
        for v, o in px:                                        # a line always ends at the price its row shows
            if v in h and abs(american(h[v][max(h[v])]) - o) > 1:
                h[v][self.end] = D.break_even(o)
        b = self.book.get(k)
        return ({v: [[t, round(p, 5)] for t, p in sorted(q.items())] for v, q in h.items()}, [[p, z] for p, z in b[r["side"]] if p < 0.93 and z >= 1][:7] if b else [], b["t"] if b else 0)


def sides(c, end: int) -> list[dict]:
    """The open sides the tabs recorded, one entry per side. The mix entry carries the best price, so it leads when S1 has the same side."""
    first = min((unix(b["start"]) for b in c.board), default=end)
    prices, out = Prices(c, end, first), {}
    quotes = lambda b: [[n, american(k)] for n, k, _, ok in D.venue_quotes(b or {}) if ok]
    for b in sorted(c.board, key=lambda b: b["src"] != "Mix"):
        r, src = b["r"], b["src"]
        if src == "ATS":
            continue
        base = {"key": b["open"], "g": f'{fx(b["away"])}-{fx(b["home"])}', "at": Lv.parse_ts(b["start"]).strftime("%Y-%m-%dT%H:%M:%SZ"), "f": []}
        if src == "Outliers":
            a, h = (TEAMS.get(x, x) for x in (b["away"], b["home"]))
            out[b["key"]] = {**base, "g": f"{fx(a)}-{fx(h)}", "k": b["open"], "t": "", "n": b["name"], "d": str(r["kind"]), "o": american(num(r["best_cost"])), "v": r["venue"], "be": num(r["best_cost"]), "p": num(r["fair_power"]), "m": "Pinnacle",
                             "last": [], "px": [], "src": {"outliers": b["open"]}, "h": {}, "b": [], "bt": 0}
            continue
        if b["key"] in out:
            out[b["key"]]["src"] = {"props": b["open"], **out[b["key"]]["src"]}
            out[b["key"]]["f"] += b["news"]
            continue
        be, _, p = b["p"]
        q = {**base, "k": "|".join(map(str, b["key"])), "id": r["player_id"], "t": fx(b["team"]), "n": r["player"], "d": word(r["side"], r["line"], r["market"]), "o": round(r["_odds"] if src == "Mix" else float(r["odds"])), "v": b["ven"],
             "be": be, "p": p, "l": float(r["line"]), "s": r["side"], "last": [[w, fx(o), v] for w, o, v in c.last5(r["player_id"], r["market"], r["week"])], "px": quotes(r if src == "Mix" else r.get("_best")),
             "src": {"mix" if src == "Mix" else "props": b["open"]}, "f": list(b["news"]), "both": int(bool(b.get("both")))}
        q["h"], q["b"], q["bt"] = prices.of(r, q["px"])
        q["hi"] = int(src == "Mix" and p <= be)                # recorded, but priced above the model's own chance
        out[b["key"]] = q
    for q in out.values():
        q["hi"] = int(bool(q.get("hi")) and "props" not in q["src"])
    return list(out.values())


def spreads(c) -> list[dict]:
    """This week's spread for every game still to come, at the best number the owner can get."""
    runs, seen, out = c.d["ats_runs"], {}, []
    for r in runs.filter(pl.col("week").cast(pl.Int64) == c.week).sort("run_utc").iter_rows(named=True) if runs.height else ():
        seen.setdefault(r["game_id"], []).append((unix(r["run_utc"]), r.get("consensus")))
    for r in c.spreads:
        if c.started(r["start_time"]) or int(r["week"]) != c.week:
            continue
        h, best, fair, side = r["_h"], r["_best"], r["_fair"], fx(r["side"])
        view = lambda v: num(D.side_view(v, h))
        px = []
        if r.get("_yv") == "priced":
            try:
                px = [[n, minus(D.fmt_line(D.side_view(hl, h))), american(float(co))] for n, (hl, co, _) in json.loads(r["_venues"]).items()]
            except (ValueError, TypeError):
                px = []
        od = num(r.get("best_odds"))
        out.append({"key": f'ats-{r["game_id"]}', "k": r["game_id"], "g": f'{fx(r["away"])}-{fx(r["home"])}', "at": Lv.parse_ts(r["start_time"]).strftime("%Y-%m-%dT%H:%M:%SZ"), "t": side,
                    "n": NICK.get(side, side) + (f" {minus(D.fmt_line(best))}" if best is not None else ""), "lab": r["label"], "o": round(od) if best is not None and od is not None else None, "v": (r.get("best_book") or "") if best is not None else "",
                    "fair": round(fair, 1), "best": best, "gap": num(r.get("gap")) if best is not None else None, "qb": r.get("qb_note") or "", "px": px, "src": {"ats": f'ats-{r["game_id"]}'}, "f": ["QB news"] if r.get("qb_note") else [], "hi": 0,
                    "h": {"Market": [[t, round(view(v), 2)] for t, v in seen.get(r["game_id"], []) if view(v) is not None]}, "b": [], "bt": 0})
    return out


def games(picks: list[dict], lines: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for s in lines:                                            # a game nobody has a side in is still a game to come
        g = out.setdefault(s["g"], {"id": s["g"], "at": s["at"], "p": []})
        if s["lab"] in SHOWN and s["best"] is not None:
            g["p"].append(s["key"])
    for p in sorted(picks, key=lambda p: -(p["p"] - p["be"])):
        out.setdefault(p["g"], {"id": p["g"], "at": p["at"], "p": []})["p"].append(p["key"])
    return sorted(out.values(), key=lambda g: (g["at"], g["id"]))


def season(c, rows: list[dict]) -> dict:
    """Player props: the record, the units after every graded pick beside what the model expected, and each week's picks play by play."""
    rec = D.with_probs(c.d["rec"])
    tot, ci, pbp = D.summarize(rec), D.week_ci(rec) if rec.height else None, c.d.get("pbp")
    done = [r for r in rows if r["result"] in ("W", "L", "P", "void")]
    weeks = []
    for w in sorted({r["week"] for r in done}, reverse=True):
        mine, picks, gid = [r for r in done if r["week"] == w], [], {}
        for g in {(fx(r["away"]), fx(r["home"])) for r in mine} if pbp is not None else ():
            hit = pbp.filter(pl.col("week") == int(w), pl.col("game_id").str.ends_with(f"_{g[0]}_{g[1]}"))["game_id"].unique().to_list()
            if len(hit) == 1:
                gid[g] = hit[0]
        for r in mine:
            cd = F.climb_data(pbp, r)
            picks.append({"key": f's1-w{r["week"]}-{r["player_id"]}-{r["market"]}', "id": r["player_id"], "t": fx(c.team(r)), "n": r["player"], "d": word(r["side"], r["line"], r["market"]), "o": round(float(r["odds"])), "l": float(r["line"]), "s": r["side"],
                          "r": "V" if r["result"] == "void" else r["result"], "a": num(r.get("actual")), "g": gid.get((fx(r["away"]), fx(r["home"]))), "at": Lv.parse_ts(r["start_time"]).strftime("%Y-%m-%dT%H:%M:%SZ"), "inc": int(not r["market"].endswith("yds")),
                          "news": int("true" in (r.get("inj_against"), r.get("depth_against"))), "q": [[e, v] for _, e, v, _ in cd["q"]] if cd else []})
        s = D.summarize(rec.filter(pl.col("week") == w))
        weeks.append({"w": int(w), "W": s["W"], "L": s["L"], "P": s["P"], "u": round(s["units"], 2), "ck": F.clocks(pbp, set(gid.values())) if gid else {}, "p": picks})
    eq, got, want, kinds = [], 0.0, 0.0, {}
    for r in rec.filter(pl.col("result").is_in(["W", "L"])).sort("start_time", "player").iter_rows(named=True) if rec.height else ():
        got += r["units"]
        want += r["p_model"] / r["be"] - 1                     # what one unit at that price returns if the model's chance were right
        eq.append([int(r["week"]), r["player"], word(r["side"], r["line"], r["market"]), round(r["units"], 2), round(got, 2), round(want, 2)])
        k = kinds.setdefault(word("", 0, r["market"]).split(" ", 2)[2], [0, 0, 0.0])
        k[r["result"] == "L"] += 1
        k[2] += r["units"]
    p100 = lambda v, d=0: None if v is None else round(v * 100, d)
    return {"W": tot["W"], "L": tot["L"], "P": tot["P"], "units": round(tot["units"], 2), "roi": p100(tot["roi"], 1), "lo": p100(ci[0]) if ci else None, "hi": p100(ci[1]) if ci else None, "need": p100(tot["be"]), "won": p100(tot["win"]),
            "weeks": weeks, "eq": eq, "kinds": sorted(([k, w, l, round(u, 2)] for k, (w, l, u) in kinds.items()), key=lambda q: -q[1] - q[2])}


def injuries(live: Path, week: int) -> tuple[dict, str]:
    """The newest saved ESPN injury list for the week: team -> [player, position, status], worst first, and when ESPN stamped it."""
    try:
        p = sorted((live / "injuries").glob(f"*_w{week}.json.gz"))[-1]
        with gzip.open(p, "rt") as f:
            body = json.load(f)
        code = {n: t for t, n in NICK.items()}
        rank = lambda i: STATUS.index(i["status"]) if i["status"] in STATUS else len(STATUS)
        out = {}
        for t in body["injuries"]:
            k = code.get(t["displayName"].split(" ")[-1])
            if k:
                out[k] = [[i["athlete"]["displayName"], (i["athlete"].get("position") or {}).get("abbreviation", ""), i["status"]] for i in sorted((i for i in t["injuries"] if i["status"] != "Active"), key=rank)]
        return out, body["timestamp"]
    except Exception as e:  # noqa: BLE001 - the page then leaves the list out
        print(f"injury list not shown: {type(e).__name__}: {e}")
        return {}, ""


def records(pbp: pl.DataFrame | None) -> dict:
    """Each team's regular-season wins, losses and ties from play-by-play. Empty without it."""
    if pbp is None or "total_home_score" not in pbp.columns:
        return {}
    out = {t: [0, 0, 0] for t in NICK}
    for home, away, h, a in (pbp.filter(pl.col("season_type") == "REG").group_by("game_id").agg(pl.col("home_team").first(), pl.col("away_team").first(), pl.col("total_home_score").max(), pl.col("total_away_score").max())
                             .select("home_team", "away_team", "total_home_score", "total_away_score").iter_rows()):
        if h is None or a is None:
            continue
        k = 0 if h > a else 1 if h < a else 2
        out[fx(home)][k] += 1
        out[fx(away)][(1, 0, 2)[k]] += 1
    return out


def photos(ids: set[str], fetch: bool) -> tuple[dict[str, str], dict[str, Path | bytes]]:
    """player id -> photo name, and the files to write beside the page. Players without a saved photo are read from ESPN when the page is built; one that
    cannot be read shows his team's mark instead."""
    try:
        known = json.loads((PHOTOS / "players.json").read_text())
    except (OSError, ValueError):
        known = {}
    name, files = {}, {}
    for i in ids & known.keys():
        e = known[i]
        name[i], files[f"{e}.webp"], files[f"s/{e}.webp"] = e, PHOTOS / f"{e}.webp", PHOTOS / "s" / f"{e}.webp"
    left = sorted(ids - known.keys())
    if left and fetch:
        try:
            from nflbet.sources import injuries as I
            espn = {p: e for e, p in I.espn_ids().iter_rows()}

            def get(i):
                try:
                    with urllib.request.urlopen(HEADSHOT.format(int(espn[i])), timeout=8) as r:
                        b = r.read()
                    return i, b if b[:4] == b"\x89PNG" else None
                except Exception:  # noqa: BLE001 - no photo for this player
                    return i, None
            with ThreadPoolExecutor(8) as ex:
                for i, b in ex.map(get, [i for i in left if i in espn][:80]):
                    if b:
                        name[i], files[f"{int(espn[i])}.png"] = f"{int(espn[i])}.png", b
        except Exception as e:  # noqa: BLE001
            print(f"new player photos unavailable: {type(e).__name__}: {e}")
    return name, files


def bowl(c, picks: list[dict]) -> list[dict]:
    """The stadium on Props mix and the season chart on This week: every week of the Props mix. Wins, losses, units at DraftKings, the wins the prices needed, and the sides still to play."""
    rec, weeks = c.d["mix_rec"], {}
    new = lambda w: weeks.setdefault(int(w), {"w": int(w), "W": 0, "L": 0, "need": 0.0, "u": 0.0, "open": 0})
    for r in rec.filter(pl.col("result").is_in(["W", "L"])).iter_rows(named=True) if rec.height else ():
        x = new(r["week"])
        x[r["result"]] += 1
        x["u"] += float(r["units"])
        x["need"] += D.break_even(float(r["odds"]))
    n = sum("mix" in p["src"] for p in picks)
    if n:
        new(c.week)["open"] = n
    return [{**weeks[w], "u": round(weeks[w]["u"], 3), "need": round(weeks[w]["need"], 1)} for w in sorted(weeks)]


def payload(c) -> dict:
    """Everything the two pages draw. Also leaves the photo files to write in c.d['photo_files']."""
    d = c.d
    runs = [unix(x["run_utc"].max()) for x in (d["mix_runs"], d["runs"]) if x.height]
    end = max(runs, default=int(c.now.timestamp()))
    picks, lines = sides(c, end), spreads(c)
    prop = season(c, c.s1)
    inj, injt = injuries(c.live, c.week)
    open_ = []
    for b in c.board:                                          # S1's own open picks, at the DraftKings price they are graded on
        if b["src"] == "S1":
            one = next(q for q in picks if b["open"] == q["src"].get("props"))
            be, _, p = b["p"]
            open_.append({**one, "key": b["open"], "o": round(float(b["r"]["odds"])), "v": "DraftKings", "be": be, "p": p, "hi": 0, "f": list(b["news"]), "src": {"props": b["open"]}} if "mix" in one["src"] else one)
    ids = {p["id"] for p in picks if p.get("id")} | {p["id"] for w in prop["weeks"] for p in w["p"]} | c.pids
    ph, d["photo_files"] = photos(ids, bool(d.get("photo_fetch")))
    prop["open"] = open_
    return {"week": c.week, "end": end, "spriced": unix(d["ats_runs"]["run_utc"].max()) if d["ats_runs"].height else 0, "picks": picks, "spreads": lines, "games": games(picks, lines), "props": prop, "mix": bowl(c, picks), "nick": NICK, "ats": c.ats, "rec": records(d.get("pbp")),
            "inj": inj, "injt": injt, "ph": ph}
