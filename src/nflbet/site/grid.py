"""grid.js: how every model did on every prop type, for the Prop types page. Read only when that page opens.

Nothing is run, scored or chosen here. Every figure is read from a result file already committed:
  * weeks played since that audit: scripts/grid_week.py's file for each (its own view; every square is faded and none marked, a few weeks give no range);
  * the season so far: the audit's weeks (data/backtests/model_bets/2026_totals.parquet) and the weeks since, added up, with the audit's own range;
  * returns: the edge audit's per-prop breakdown (v3 and, for the slow models, v3bp2), TabFM's run of the same rules, and the audit's anytime touchdown test;
  * accuracy: each model's score against the simple baseline on 2024-2025, from the all-models test, Test S, Test N and the TabFM, TabPFN and TabICL confirm runs.

bets-<view>.js, read when a square is tapped: the bets behind it (scripts/grid_bets.py for the audit's weeks, scripts/grid_week.py for later ones).

A return cell is [return %, bets, won, lost, mark, low %, high %]; an accuracy cell is [% smaller error than the baseline, players, mark].
mark: 1 the whole range is above zero (or the model passed its test), -1 below (or worse), 0 neither, 2 too few bets or weeks to read."""
from __future__ import annotations

import base64
import json
import math
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import t as student

from nflbet.ui import proptypes as Pt

BT = Path(__file__).resolve().parents[3] / "data" / "backtests"

RETURN_COLS = ["all", "rec", "rec_yds", "rush_att", "rush_yds", "pass_att", "pass_cmp", "pass_yds", "rush_rec_yds", "pass_rush_yds", "tds", "pass_td", "pass_int"]
ACC_COLS = RETURN_COLS[1:] + ["long_rec", "long_rush", "long_cmp"]
PT_KEY = {"tds": "td", "pass_int": "int"}                     # result files' names -> the Prop types page's
MIXED = " + market, weighted on earlier seasons"
GROUPS = {"both": "BOTH", "model": "MODEL ONLY"}
YEARS = {"2026": ("2026", "2026"), "2025": ("old", "2024-2025")}          # view -> (audit universe, touchdown file's key)

# several models that must agree, or an average of models: listed apart
TOGETHER = ("average of every model", "average of the 42 models", "two thirds of the models", "A-1.0 and B-1.1 both", "A-1.0, B-1.1 and T-props-2 all",
            "A-1.0, B-1.1 and props mix all", "projection and player simulator both")
RENAME = {"B-1.1 (as run live)": "B-1.1", "props mix": "Props mix", "B-G": "B-1.1 + game forecasts", "prop simulator": "player_sim",
          "game simulator (team volume)": "game_sim_props", "game simulator (player by player)": "Game simulator, play by play"}
# inputs counted who went on to play, which a forecast cannot know (docs/engine_b12_preregistration.md, docs/props_all_models_test.md)
KNEW = ("B-1.0", "B-1.1", "B-1.1 + game forecasts", "R-props-1", "CatBoost", "Game simulator, play by play", "T-props-1", "TabICLv2")


def _json(name: str) -> dict:
    return json.loads((BT / name).read_text())


def _csv(name: str) -> pl.DataFrame:
    return pl.read_csv(BT / name, infer_schema_length=None)


def name_of(model: str) -> str:
    return RENAME.get(model, model)


def money(x: dict, weeks: int) -> list:
    """One return cell. A range is kept only when there is enough to read it."""
    n = int(x["bets"])
    thin = n < Pt.MIN_BETS or weeks < Pt.MIN_GAMES or x.get("lo") is None or x.get("hi") is None
    won = int(x["wins"])
    lost = int(x["losses"]) if x.get("losses") is not None else n - won                     # a touchdown bet cannot push
    mark = 2 if thin else 1 if x["lo"] > 0 else -1 if x["hi"] < 0 else 0
    return [round(100 * x["roi"], 1), n, won, lost, mark] + ([] if thin else [round(100 * x["lo"]), round(100 * x["hi"])])


def later() -> list[dict]:
    """The weeks scored after the audit, oldest first."""
    return [json.loads(f.read_text()) for f in sorted((BT.parent / "live" / "model_grid").glob("2026_w*.json"))]


def later_label(files: list[dict]) -> str:
    w = [f["week"] for f in files]
    if len(w) > 1 and w == list(range(w[0], w[-1] + 1)):
        return f"2026, weeks {w[0]} to {w[-1]}"
    return f"2026, week{'s' * (len(w) > 1)} {', '.join(map(str, w))}"


def summed(files: list[dict], view: str) -> dict:
    """{model: {prop: cell}} over those weeks. Under 5 weeks, like every view's thin squares: all faded, none marked."""
    total: dict = {}
    for f in files:
        for model, by in f["views"].get(view, {}).items():
            for prop, c in by.items():
                t = total.setdefault(name_of(model), {}).setdefault(prop, [0, 0, 0, 0.0])
                for i, v in enumerate(c):
                    t[i] += v
    return {m: {p: [round(100 * u / n, 1), n, w, lost, 2] for p, (n, w, lost, u) in by.items()} for m, by in total.items()}


def season_label(files: list[dict]) -> str:
    w = [f["week"] for f in files]
    return "2026 so far, weeks 5 to " + (str(w[-1]) if w == list(range(16, w[-1] + 1)) else ", ".join(map(str, [15, *w])))


def season(files: list[dict]) -> dict:
    """{"both|own": {model: {prop: cell}}} for 2026 so far: the audit's weeks and those since. The range is the audit's (nflbet.audit.core.cluster_t: whole weeks), from sums over weeks."""
    sums: dict = {}
    for group, version, model, prop, *c in pl.read_parquet(BT / "model_bets" / "2026_totals.parquet").iter_rows():
        sums[(f"{group}|{version}", name_of(model), prop)] = c
    for f in files:
        for view, models in f["views"].items():
            for model, by in models.items():
                for prop, (n, won, lost, u) in by.items():
                    key = (view, name_of(model), prop)
                    sums[key] = [a + b for a, b in zip(sums.get(key, [0] * 8), (1, n, won, lost, u, n * n, n * u, u * u))]
    out: dict = {}
    for (view, model, prop), (k, n, won, lost, units, nn, nu, uu) in sums.items():
        roi, lo, hi = units / n, None, None
        spread = uu - 2 * roi * nu + roi * roi * nn                                   # sum over weeks of (units - return x bets) squared
        if k > 1 and spread > 1e-9:
            q = float(student.ppf(0.975, k - 1)) * math.sqrt(k / (k - 1) * spread) / n
            lo, hi = roi - q, roi + q
        out.setdefault(view, {}).setdefault(model, {})[prop] = money({"bets": n, "wins": won, "losses": lost, "roi": roi, "lo": lo, "hi": hi}, k)
    return out


def returns() -> dict:
    """{"both|2026": {"own": {model: {prop: cell}}, "mixed": {...}}, ...}"""
    out = {f"{g}|{y}": {"own": {}, "mixed": {}} for g in GROUPS for y in YEARS}
    td = _json("edge_audit/anytime_td.json")["models"]
    for year, (universe, td_key) in YEARS.items():
        files = [(f"edge_audit/{v}_{universe}_{{}}", ".csv.gz") for v in ("v3", "v3bp2")] + [(f"props_tabfm_price/tabfmp2_{universe}_{{}}", ".csv")]
        for stem, packed in files:
            for kind, frame in (("results", _csv(stem.format("results") + ".csv")), ("breakdown", _csv(stem.format("breakdown") + packed))):
                frame = frame.filter(pl.col("strategy") == "All props", pl.col("group").is_in(list(GROUPS.values())))
                if kind == "breakdown":
                    frame = frame.filter(pl.col("split") == "market")
                for x in frame.iter_rows(named=True):
                    if not x["bets"] or x["roi"] is None:
                        continue
                    group = next(g for g, v in GROUPS.items() if v == x["group"])
                    version, model = ("mixed", x["model"].removesuffix(MIXED)) if x["model"].endswith(MIXED) else ("own", x["model"])
                    prop = "all" if kind == "results" else x["value"]
                    out[f"{group}|{year}"][version].setdefault(name_of(model), {})[prop] = money(x, int(x["weeks"]))
        for key, v in td.items():
            model, period = key.split("|")
            if period != td_key:
                continue
            for group, x in (("both", v["All"]), ("model", v["All"].get("model alone"))):
                if x and x.get("bets"):
                    out[f"{group}|{year}"]["own"].setdefault(name_of(model), {})["tds"] = money(x, int(x["weeks"]))
    files = later()
    for g in GROUPS if files else ():
        out[f"{g}|later"] = {v: summed(files, f"{g}|{v}") for v in ("own", "mixed")}
    whole = season(files) if files else {}
    for g in GROUPS if files else ():
        out[f"{g}|season"] = {v: whole[f"{g}|{v}"] for v in ("own", "mixed")}
    return out


def accuracy() -> dict:
    """{model: {prop: [% smaller error than the baseline, players, mark]}}"""
    out: dict[str, dict] = {}

    def put(model: str, prop: str, score: float, base: float, rows: int, mark: int) -> None:
        cells = out.setdefault(name_of(model), {})
        assert prop not in cells, f"{model} {prop} is scored twice"
        cells[prop] = [round(100 * (base - score) / base, 1), int(rows), mark]

    word = {"PASS": 1, "WORSE": -1}
    for t in _json("props_all_models_test.json")["tests"].values():
        if t["against"] == "baseline":
            put(t["model"].removesuffix(" new heads"), t["market"], t["score"], t["other"], t["rows"], word.get(t["verdict"], 0))
    for version in ("A-1.0", "B-1.0", "B-1.1", "B-1.2"):                                       # the engines' six first markets (Test S)
        for prop, x in _json(f"engine_test_s_{version}.json")["markets"].items():
            put(version, prop, x["engine_crps"], x["baseline_crps"], x["n"], word.get(x["verdict"], 0))
    for key, x in _json("engine_test_new.json")["tests"].items():                              # Test N: Engine A-1.0 and B-1.1
        engine, prop = key.split("|")
        put("A-1.0" if engine == "A" else "B-1.1", prop, x["engine_score"], x["baseline_score"], x["n"], word.get(x["verdict"], 0))
    for key, x in _json("engine_test_new2.json")["tests"].items():                             # the two combined markets, the other models
        model, prop = key.split("|")
        put(model, prop, x["model_score"], x["baseline_score"], x["rows"], word.get(x["verdict"], 0))
    tabfm = _json("props_tabfm_confirm.json")
    for prop, x in tabfm["markets"].items():
        put("TabFM", prop, x["tabfm"], x["scores"]["baseline"], x["rows"], word.get(tabfm["tests"][f"{prop}|baseline"]["verdict"], 0))
    for version in ("T-props-1", "T-props-2"):
        d = _json(f"props_tabpfn_{version}_confirm.json")
        for prop, x in d["markets"].items():
            t = d["tests"]["baseline"][prop]
            put(version, prop, x["crps"]["T"], x["crps"]["baseline"], x["n"], (1 if t["mean"] < 0 else -1) if t["reject"] else 0)
    d = _json("props_tabicl_I-props-1_confirm.json")
    t = d["tests"]["baseline"]
    put("TabICLv2", d["market"], d["result"]["crps"]["I"], d["result"]["crps"]["baseline"], d["result"]["n"], 1 if t["reject"] and t["mean"] < 0 else 0)
    return out


SIDES, RESULTS = ["over", "under", "yes"], {"win": 1, "loss": 0, "push": 2}


def bet_stems() -> dict:
    """{the chart's view: the saved bet lists for it}, newest week first."""
    past = {y: [BT / "model_bets" / y] for y in YEARS if (BT / "model_bets" / f"{y}_bets.parquet").exists()}
    weeks = [BT.parent / "live" / "model_grid" / "bets" / f"{f['season']}_w{f['week']:02d}" for f in reversed(later())]
    since = [w for w in weeks if w.with_name(w.name + "_bets.parquet").exists()]
    return past | ({"later": since, "season": since + past["2026"]} if weeks else {})


def bets(stems: list) -> dict:
    """{p: players, k: props, b: [season, week, player, prop, line, side, result], m: {"both|own|model": which of b it made, one bit each, base64}}."""
    players, markets, rows, made = {}, {}, [], {}
    for stem in stems:
        first = len(rows)
        for season, week, player, market, line, side, result in pl.read_parquet(stem.with_name(stem.name + "_bets.parquet")).iter_rows():
            rows.append([season, week, players.setdefault(player, len(players)), markets.setdefault(market, len(markets)), line, SIDES.index(side), RESULTS[result]])
        for group, version, model, bits in pl.read_parquet(stem.with_name(stem.name + "_models.parquet")).iter_rows():
            key = f"{group}|{version}|{name_of(model)}"
            on = np.unpackbits(np.frombuffer(bits, dtype=np.uint8), bitorder="little")[: len(rows) - first]
            made.setdefault(key, []).extend((first + np.flatnonzero(on)).tolist())
    packed = {}
    for key, at in made.items():
        bit = np.zeros(len(rows), dtype=np.uint8)
        bit[at] = 1
        packed[key] = base64.b64encode(np.packbits(bit, bitorder="little").tobytes()).decode()
    return {"p": list(players), "k": list(markets), "b": rows, "m": packed}


def bet_files() -> dict:
    """{file name: script} read when a square is tapped. A view whose lists cannot be read is left out, and its squares say there is no list."""
    out = {}
    for view, stems in bet_stems().items():
        try:
            body = json.dumps(bets(stems), separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
            out[f"bets-{view}.js"] = f'(window.BETS=window.BETS||{{}})["{view}"]={body};'
        except Exception as e:  # noqa: BLE001
            print(f"bet lists for {view} skipped: {type(e).__name__}: {e}")
    return out


def _weeks_of(files: list[dict], models) -> dict:
    """{model's name on the page: the weeks in which models(week's file) has it}."""
    out: dict = {}
    for f in files:
        for m in models(f):
            out.setdefault(name_of(m), []).append(f["week"])
    return out


def data(what: dict | None = None, this_week: list | None = None) -> dict:
    """what: each model in one line, by its name on All models. this_week: the models All models shows now, so a name can lead there."""
    money_, acc, files = returns(), accuracy(), later()
    priced = {m for k, v in money_.items() if k.split("|")[1] in YEARS for m in v["own"]}
    since = None if not files else {"label": later_label(files), "no_td": [f["week"] for f in files if not f.get("td_from")], "missing": sorted(priced - set(money_["both|later"]["own"]), key=str.lower),
                                  "rebuilt": _weeks_of(files, lambda f: f.get("rebuilt", [])),
                                  "short": {m: w for m, w in _weeks_of(files, lambda f: {x for v in f["views"].values() for x in v}).items() if len(w) < len(files)}}
    together = [name_of(m) for m in TOGETHER]
    by_name = lambda names: sorted(names, key=str.lower)
    return {"cols": {k: "All props" if k == "all" else Pt.LABEL[PT_KEY.get(k, k)] for k in ["all", *ACC_COLS]},
            "money": RETURN_COLS, "acc": ACC_COLS, "together": together, "knew": list(KNEW),
            "what": {name_of(m): d for m, d in (what or {}).items()}, "now": {name_of(m): m for m in this_week or []},
            "views": money_, "later": since, "accuracy": acc, "untested": by_name(priced - set(acc) - set(together)), "unpriced": by_name(set(acc) - priced)}


def file(what: dict | None = None, page_data: dict | None = None) -> str:
    """grid.js. If a result file cannot be read the page says so; the rest of the dashboard still builds."""
    try:
        man = ((page_data or {}).get("all_models") or (None, None))[1]
        return "window.GRID=" + json.dumps(data(what, (man or {}).get("models")), separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("</", "<\\/") + ";"
    except Exception as e:  # noqa: BLE001
        print(f"every model by prop skipped: {type(e).__name__}: {e}")
        return "window.GRID=null;"
