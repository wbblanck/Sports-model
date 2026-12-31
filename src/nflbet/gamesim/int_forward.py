"""Paper record of the simulators' interception calls (docs/int_forward_rules.md). Paper only: no stakes, no orders.

A run saves two things: each starting quarterback's chance of an interception from the two simulators that name a player on every play, and every
price read for him at the same time. The calls, their best price and their results are worked out from those two files, so they can be redone."""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.engine import contracts as K, quotes as Q, registry
from nflbet.gamesim import engine as E, mix_live as ML, mix_v2 as M, next_version as NV, package as PK, personnel as PE, players as PL
from nflbet.gamesim import qb_own as QO, replays as RP, run as R, starters as ST
from nflbet.quant.odds import implied
from nflbet.sources import venues as V
from nflbet.sources.ids import TEAM_FIX, TEAMS, game_key, norm_name

BT = config.ROOT / "data" / "backtests"
FIRST, LAST = (2026, 17), (2028, 18)                     # first week recorded; the last one before the judgement
SIMS, LEVEL = 10_000, 0.60
VERSIONS = ("old_named", "next_named")                  # the two that are judged
OWN = {"old_own": "old_named", "next_own": "next_named"}   # each with the starter's own numbers (qb_own.py): recorded, never judged
MARKETS = ("player_interceptions_thrown", "player_interceptions", "player_passing_interceptions", "prophetx_player_interceptions_thrown")
BOOKS = ("draftkings", "fanduel", "betmgm", "betrivers", "caesars", "hardrock", "prophetx")      # ParlayAPI's names
EXCHANGE = "novig"                                       # read from Novig's own saved books, with its fee
YOURS = ("hardrock", "novig")                            # Will's venues among these (docs/your_venues_rules.md)
NOVIG_SIZE = 1_000                                       # $10 of payout
MIN_CALLS, REPS, ALPHA = 100, 10_000, 0.05

CHANCE_COLS = {"run_utc": pl.Utf8, "code": pl.Utf8, "season": pl.Int64, "week": pl.Int64, "version": pl.Utf8, "game_id": pl.Utf8,
               "kickoff_utc": pl.Utf8, "team": pl.Utf8, "qb_id": pl.Utf8, "qb": pl.Utf8, "p1": pl.Float64, "p2": pl.Float64, "p3": pl.Float64}
QUOTE_COLS = {"run_utc": pl.Utf8, "game_id": pl.Utf8, "qb_id": pl.Utf8, "venue": pl.Utf8, "line": pl.Float64, "over_cost": pl.Float64,
              "under_cost": pl.Float64, "over_american": pl.Float64, "under_american": pl.Float64}


def stamp(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


# ------------------------------------------------------------------------------------------- the two simulators

def slate(data: dict, season: int, week: int, now: dt.datetime):
    """(schedule, injury report, week's games, games not started at `now`, kickoffs, starters by team). Quarterbacks and Out list are ESPN's."""
    sched, report, picks = ST.current(data, season, week, now)
    kick = ST.kickoffs(sched, season, week)
    games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == week).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "gameday", "gametime",
        "home_qb_id", "away_qb_id").sort("game_id")
    todo = games.filter(pl.col("game_id").is_in([g for g, k in kick.items() if k > now]))
    starting = {r["team"]: r["qb_id"] for r in picks.iter_rows(named=True) if r["source"] == "espn"}
    return sched, report, games, todo, kick, starting


def lineups(data: dict, season: int, week: int, report: pl.DataFrame, todo: pl.DataFrame, starting: dict) -> dict:
    return RP.lineups(season, week, {**data, "inj": report}, todo, starting=starting)


def old_named(data, season, week, sched, report, games, todo, ros, shift=None) -> dict:
    """{game_id: {"int", "cmp": (games simulated, home/away)}} from the older game simulator with a named player on every play.
    `shift` replaces its own injury and new-starter shift."""
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    pbp = data["pbp"]
    kicks, xps = R.kick_pools(pbp)
    fac = ML._with_upcoming_factors(pbp, T, k, sched, season, week)
    qg = PE.qb_games(pbp)
    qbd = PE.qb_delta(sched, qg, PE.QBRater(qg, k["personnel"]["replacement"]))
    inj = PE.injury_loss(report, data["snaps"], data["players"], sched)
    inp = PE.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
    c = float(json.loads((BT / "gamesim_players_c.json").read_text())["chosen"])
    g, res, _, _, _ = PL.simulate(todo.select("season", "week", "game_id", "home_team", "away_team", "neutral"), fac, E.Tables(T), kicks, xps,
                                  k["hfa"], ros, SIMS, c, seed=505 + week,
                                  shift=PE.shifts(inp, k["personnel"]["coefs"]) if shift is None else shift)
    return {gid: {m: x[m].copy() for m in ("int", "cmp")} for gid, x in zip(g["game_id"].to_list(), res)}


def next_named(data, season, week, sched, report, games, todo, ros, shift=None) -> dict:
    """The same from the next version, run as its backtest was: the player is chosen inside each play."""
    pbp = data["pbp"]
    inp = PK.build(pbp, season - 1, data["zv"], upcoming=games)
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= NV.BASE[0]), data["ftn"], upcoming=games)
    qb = NV.qb_injury_shift(pbp, sched, report, data["snaps"], data["players"]) if shift is None else shift
    c = float(json.loads((BT / "gamesim_players_c.json").read_text())["chosen"])
    out = {}
    for i, gid in enumerate(games["game_id"].to_list()):
        g = todo.filter(pl.col("game_id") == gid)
        if not g.height:
            continue
        r = g.row(0, named=True)
        roster = PL.draw([(ros[(season, week, r["home_team"])], ros[(season, week, r["away_team"])])], SIMS, c, np.random.default_rng(303 + i))
        NV.simulate(g, inp, pa, qb, sims=SIMS, seed=303 + i, roster=roster)
        out[gid] = {m: roster["out"][m].copy() for m in ("int", "cmp")}
    return out


def chances(data: dict, season: int, week: int, now: dt.datetime) -> tuple:
    """(one row per judged version and starting quarterback in each game not yet started, without run_utc and code; {qb_id: (game_id,
    names)}; a function giving the same rows of the OWN versions). The caller saves the judged rows before it calls that function, so
    the extra versions can never cost the judged record a run."""
    sched, report, games, todo, kick, starting = slate(data, season, week, now)
    if not todo.height:
        return [], {}, lambda: []
    lu = lineups(data, season, week, report, todo, starting)
    ros = {(season, week, t): v["roster"] for t, v in lu.items()}
    display = dict(data["players"].select("gsis_id", "display_name").drop_nulls().iter_rows())
    runs = {"old_named": old_named, "next_named": next_named}
    args = (data, season, week, sched, report, games, todo, ros)
    qbs: dict = {}

    def rows(version: str, res: dict) -> list[dict]:
        out = []
        for r in todo.iter_rows(named=True):
            gid = r["game_id"]
            if gid not in res:
                continue
            for side, team in enumerate((r["home_team"], r["away_team"])):
                qb = ros[(season, week, team)]["qb"]
                name = display.get(qb) or lu[team]["names"][0][0]
                qbs[qb] = (gid, {norm_name(name), norm_name(lu[team]["names"][0][0])}, game_key(TEAM_FIX.get(r["away_team"], r["away_team"]),
                                                                                                  TEAM_FIX.get(r["home_team"], r["home_team"])), team)
                x = res[gid]["int"][:, side]
                out.append({"season": season, "week": week, "version": version, "game_id": gid, "kickoff_utc": stamp(kick[gid]), "team": team,
                            "qb_id": qb, "qb": name, **{f"p{n}": round(float((x >= n).mean()), 4) for n in (1, 2, 3)}})
        return out

    def own() -> list[dict]:
        out: list = []
        try:
            shift = QO.shift(data, season, week, sched, report, games)
            for version, base in OWN.items():
                out += rows(version, runs[base](*args, shift=shift))
        except Exception as e:  # noqa: BLE001  an extra: said, never raised
            print(f"::warning::interception record: the versions with the starter's own numbers were not finished ({type(e).__name__}: {e})")
        return out

    return [x for v in VERSIONS for x in rows(v, runs[v](*args))], qbs, own


# ------------------------------------------------------------------------------------------- prices

def book_quotes(rows: list, qbs: dict, now: dt.datetime) -> list[dict]:
    """ParlayAPI's raw answer -> one row per book, starting quarterback and line with both prices, passing the repo's screen (de-vigged P(over)
    0.35-0.65, hold under 10%). The book's name for the player must be his full name (ids.norm_name), never a last-name guess. A row of a game the
    feed says has started by `now` is dropped, and each quote keeps the feed's start time (`starts`)."""
    who = {(key, n): qb for qb, (_, names, key, _) in qbs.items() for n in names}
    best: dict = {}
    for r in rows:
        h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
        if r.get("bookmaker") not in BOOKS or r.get("market_key") not in MARKETS or (r.get("period") or "FULL") != "FULL" or not (h and a) \
                or r.get("line") is None or r.get("over_price") is None or r.get("under_price") is None:
            continue
        qb = who.get((game_key(h, a), norm_name(r.get("player"))))
        line = float(r["line"])
        starts = parse_stamp(r["commence_time"]) if r.get("commence_time") else None
        if qb is None or line % 1 != 0.5 or (starts is not None and starts <= now):
            continue
        o, u = float(r["over_price"]), float(r["under_price"])
        io, iu = implied(o), implied(u)
        if not (0.35 <= io / (io + iu) <= 0.65) or not io + iu - 1 < 0.10:
            continue
        key, when = (r["bookmaker"], qb, line), r.get("last_update") or ""
        if key not in best or when > best[key][0]:
            fee = V.px_fee if r["bookmaker"] == "prophetx" else (lambda p: 0.0)
            best[key] = (when, {"game_id": qbs[qb][0], "qb_id": qb, "venue": r["bookmaker"], "line": line, "over_cost": round(io + fee(io), 5),
                                "under_cost": round(iu + fee(iu), 5), "over_american": o, "under_american": u, "starts": starts})
    return [v for _, v in best.values()]


def novig_who(m: dict, events: dict, qbs: dict) -> tuple:
    """(contract, qb_id) if this Novig market is one of these quarterbacks' interceptions under his full name, else (None, None)."""
    who = {(key, n): qb for qb, (_, names, key, _) in qbs.items() for n in names}
    c, _ = K.match_novig(m, events.get(m.get("eventId")), registry.by_novig_type())
    qb = who.get((c.game, c.player_key)) if c is not None and c.market == "pass_int" else None
    return (c, qb) if qb else (None, None)


def novig_quotes(snap: dict, qbs: dict) -> list[dict]:
    """The all-in cost of 1,000 contracts of each side in one Novig snapshot (engine.quotes.load's shape): books read before the start."""
    events = {e["eventId"]: e for e in snap["events"]}
    out: dict = {}
    for m in snap["markets"]:
        c, qb = novig_who(m, events, qbs)
        book = snap["books"].get(m["marketId"])
        if qb is None or not Q.fresh(book, m, snap["summary"]["catalog_fetched_utc"])[0]:
            continue
        row = {"game_id": qbs[qb][0], "qb_id": qb, "venue": EXCHANGE, "line": float(c.line), "over_cost": None, "under_cost": None,
               "over_american": None, "under_american": None, "starts": dt.datetime.fromtimestamp(m["startsTs"] / 1000, dt.timezone.utc)}
        for side in ("Over", "Under"):
            s = Q.side_quote(book, m, c, side, NOVIG_SIZE)
            if not s["unfilled"] and s["all_in"] is not None:
                row[f"{side.lower()}_cost"] = round(s["all_in"], 5)
        if row["over_cost"] is not None or row["under_cost"] is not None:
            out[(qb, row["line"])] = row
    return list(out.values())


def stamped(chance: list[dict], quotes: list[dict], now: dt.datetime, code: str) -> tuple[list[dict], list[dict]]:
    """A run's rows as saved: stamped `now` (prices in hand). A game's kickoff is the earliest start time nflverse, a sportsbook or Novig gives;
    a game that has started by `now` is left out."""
    kick = {r["game_id"]: parse_stamp(r["kickoff_utc"]) for r in chance}
    for q in quotes:
        if q["starts"] is not None and q["game_id"] in kick:
            kick[q["game_id"]] = min(kick[q["game_id"]], q["starts"])
    run = stamp(now)
    ch = [{**r, "run_utc": run, "code": code, "kickoff_utc": stamp(kick[r["game_id"]])} for r in chance if kick[r["game_id"]] > now]
    open_games = {r["game_id"] for r in ch}
    return ch, [{"run_utc": run, **{k: v for k, v in q.items() if k != "starts"}} for q in quotes if q["game_id"] in open_games]


# ------------------------------------------------------------------------------------------- calls, results, judgement

def record_run(chance: pl.DataFrame, quotes: pl.DataFrame) -> pl.DataFrame:
    """The rows of the run that counts: per version, game and quarterback, the latest run before kickoff that read a sportsbook price for him.
    A run that read none (the download failed, or only Novig answered) replaces nothing."""
    priced = quotes.filter(pl.col("venue") != EXCHANGE).select("run_utc", "game_id", "qb_id").unique()
    d = chance.join(priced, on=["run_utc", "game_id", "qb_id"], how="semi").filter(pl.col("run_utc") < pl.col("kickoff_utc"))
    return d.filter(pl.col("run_utc") == pl.col("run_utc").max().over("version", "game_id", "qb_id"))


def main_line(q: list[dict]) -> float | None:
    """DraftKings' line if it posts one, else the line most books post (the lower on a tie). Novig alone sets no line."""
    books = [r for r in q if r["venue"] != EXCHANGE]
    dk = [r["line"] for r in books if r["venue"] == "draftkings"]
    if dk:
        return min(dk)
    lines = [r["line"] for r in books]
    return min(lines, key=lambda x: (-lines.count(x), x)) if lines else None


def calls(chance: pl.DataFrame, quotes: pl.DataFrame) -> pl.DataFrame:
    """One row per call: a side the version gives LEVEL or more, at the main line, with the cheapest cost among the books, at DraftKings and at
    Will's venues."""
    q: dict = {}
    for r in quotes.iter_rows(named=True):
        q.setdefault((r["run_utc"], r["game_id"], r["qb_id"]), []).append(r)
    out = []
    for r in record_run(chance, quotes).iter_rows(named=True):
        mine = q[r["run_utc"], r["game_id"], r["qb_id"]]
        line = main_line(mine)
        p_over = r[f"p{int(line + 0.5)}"] if line < 3 else None
        if p_over is None:
            continue
        side = "over" if p_over >= LEVEL else "under" if 1 - p_over >= LEVEL else None
        if side is None:
            continue
        offers = {x["venue"]: x[f"{side}_cost"] for x in mine if x["line"] == line and x[f"{side}_cost"] is not None}
        if not offers:                                          # cannot happen: the line came from a sportsbook's two-sided quote
            continue
        best = min(offers, key=lambda v: (offers[v], v))
        yours = [offers[v] for v in YOURS if v in offers]
        out.append({**{k: r[k] for k in ("run_utc", "season", "week", "version", "game_id", "kickoff_utc", "team", "qb_id", "qb")},
                    "line": line, "side": side, "chance": round(p_over if side == "over" else 1 - p_over, 4),
                    "venue": best, "cost": offers[best], "dk_cost": offers.get("draftkings"), "yours_cost": min(yours) if yours else None,
                    "books": len(offers)})
    schema = {"run_utc": pl.Utf8, "season": pl.Int64, "week": pl.Int64, "version": pl.Utf8, "game_id": pl.Utf8, "kickoff_utc": pl.Utf8,
              "team": pl.Utf8, "qb_id": pl.Utf8, "qb": pl.Utf8, "line": pl.Float64, "side": pl.Utf8, "chance": pl.Float64, "venue": pl.Utf8,
              "cost": pl.Float64, "dk_cost": pl.Float64, "yours_cost": pl.Float64, "books": pl.Int64}
    return pl.DataFrame(out, schema=schema).sort("kickoff_utc", "game_id", "qb_id", "version")


def graded(c: pl.DataFrame, stats: pl.DataFrame, snaps: pl.DataFrame) -> pl.DataFrame:
    """c with `actual` interceptions, `result` (win / loss / void, empty until nflverse has the team's week) and the return of 1 unit at the
    best price. stats: nflverse player stats; snaps: snap counts. A quarterback with no offensive snap is void."""
    have = {(r["season"], r["week"], TEAM_FIX.get(r["team"], r["team"])) for r in snaps.select("season", "week", "team").unique().iter_rows(named=True)}
    have &= {(r["season"], r["week"], TEAM_FIX.get(r["team"], r["team"])) for r in stats.select("season", "week", "team").unique().iter_rows(named=True)}
    played = {(r["season"], r["week"], TEAM_FIX.get(r["team"], r["team"]), norm_name(r["player"]))
              for r in snaps.filter(pl.col("offense_snaps") > 0).iter_rows(named=True)}
    line = {(r["season"], r["week"], r["player_id"]): r for r in stats.iter_rows(named=True)}
    actual, result, ret, dk_ret, yours_ret = [], [], [], [], []
    for r in c.iter_rows(named=True):
        key = (r["season"], r["week"], TEAM_FIX.get(r["team"], r["team"]))
        x = line.get((r["season"], r["week"], r["qb_id"]))
        y = res = None
        if key in have:
            if (*key, norm_name(r["qb"])) in played or (x is not None and (x["attempts"] or 0) > 0):
                y = int((x or {}).get("passing_interceptions") or 0)
            res = "void" if y is None else "win" if (y > r["line"]) == (r["side"] == "over") else "loss"
        actual.append(y)
        result.append(res)
        for store, cost in ((ret, r["cost"]), (dk_ret, r["dk_cost"]), (yours_ret, r["yours_cost"])):
            store.append(None if res is None or cost is None else 0.0 if res == "void" else 1 / cost - 1 if res == "win" else -1.0)
    return c.with_columns(pl.Series("actual", actual, dtype=pl.Int64), pl.Series("result", result, dtype=pl.Utf8),
                          pl.Series("ret", ret, dtype=pl.Float64), pl.Series("dk_ret", dk_ret, dtype=pl.Float64),
                          pl.Series("yours_ret", yours_ret, dtype=pl.Float64))


def judge(results: pl.DataFrame) -> dict:
    """{judged version: numbers and pass/fail}. Return per unit at the best price over calls that were not void; one-sided p from resampling whole weeks;
    Holm over the two versions."""
    out = {}
    for v in VERSIONS:
        d = results.filter(pl.col("version") == v, pl.col("result").is_in(["win", "loss"]))
        n = d.height
        row = {"calls": n, "hit": None, "break_even": None, "return": None, "p": 1.0}
        if n:
            r = d["ret"].to_numpy()
            _, ix = np.unique((d["season"] * 100 + d["week"]).to_numpy(), return_inverse=True)
            s, k = np.bincount(ix, r), np.bincount(ix)
            i = np.random.default_rng(7).integers(0, len(s), (REPS, len(s)))
            row.update(hit=float((d["result"] == "win").mean()), break_even=float(d["cost"].mean()), **{"return": float(r.mean())},
                       p=float((1 + (s[i].sum(1) / k[i].sum(1) <= 0).sum()) / (1 + REPS)))
        out[v] = row
    alive = True
    for i, v in enumerate(sorted(out, key=lambda x: out[x]["p"])):
        alive = alive and out[v]["p"] <= ALPHA / (len(out) - i)
        out[v]["passed"] = bool(alive and out[v]["calls"] >= MIN_CALLS and out[v]["return"] > 0)
    return out
