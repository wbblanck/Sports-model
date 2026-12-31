"""For each prop type, the pairs of models whose shared sides returned most in past games: the "Best model pairs by prop type" chart on the Agreement page.

    PYTHONPATH=src:scripts python scripts/model_pairs.py AUDIT_DIR TABFM_DIR TD_DIR

The three folders are the ones scripts/grid_bets.py reads; AUDIT_DIR also needs quotes.parquet. They hold collected prices and are not in the repo. The output holds none.

The bets are the good prices of the live agreement record (docs/crowd_forward_rules.md): chosen without looking at any model, one side a player, stat and game. Prices for
2024 and 2025 carry no times, so each prop there has one set of prices. Anytime touchdown uses the touchdown test's good price (scripts/edge_td_test.py) with two or more
other books. A pair counts a bet when both models give the side a better chance than its price needs. This is a search of past games over every pair, so the best rows are
partly luck: nothing here is a test or a pick. Writes data/backtests/model_pairs.json.
"""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import edge_td_test as TD
import grid_bets as GB
import grid_week as GW
from nflbet.audit import core as C
from nflbet.audit import crowd as K
from nflbet.audit import forward as FW
from nflbet.gamesim import mix_live as ML

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/backtests/model_pairs.json"
ON = ["market", "game_id", "player_id", "line"]
ENOUGH, RETURN, TOP = 25, 0.05, 5                                     # Will, 2026-12-31: above 5% on more than 25 picks
KNOWN = {"most": 500, "half": 75, "few": 453}                        # docs/crowd_forward_rules.md: the record's rule on 2026 weeks 5 to 15
PERIODS = {"2026": ("2026", [2026]), "2024_25": ("old", [2023, 2024, 2025])}


def chances(u: str, audit: Path, tabfm: Path) -> pl.DataFrame:
    """model, ON, chance of the over: every model with past forecasts, without the two averages and with the props mix (DraftKings' chance and the simulator's, frozen on 2024)."""
    files = (audit / f"chances_{u}.parquet", audit / f"chances_{u}_part2.parquet", tabfm / f"chances_{u}_part2.parquet")
    ch = pl.concat([pl.read_parquet(f).select("model", *ON, pl.col("p").cast(pl.Float64).alias("chance")) for f in files])
    ch = ch.filter(~pl.col("model").is_in(GW.QUICK), pl.col("chance").is_not_null() & pl.col("chance").is_not_nan())
    assert ch.unique(["model", *ON]).height == ch.height
    dk = pl.read_parquet(audit / f"offers_{u}.parquet").select(*ON, "season", "nv_dk").filter(pl.col("nv_dk").is_not_null() & pl.col("nv_dk").is_not_nan()).unique(ON)
    s = dk.join(ch.filter(pl.col("model") == "game_sim_props"), on=ON).filter(pl.col("market").is_in(list(ML.GROUPS)), pl.col("season") >= 2025)
    mix = ML.mix(s["market"].to_numpy(), s["nv_dk"].to_numpy().astype(float), s["chance"].to_numpy(), ML.coefs())
    return pl.concat([ch, s.select(pl.lit("props mix").alias("model"), *ON, pl.Series("chance", mix))])


def good_prices(u: str, audit: Path, ch: pl.DataFrame) -> pl.DataFrame:
    """The live record's good prices, by its own code and its own models."""
    models = json.loads(sorted((ROOT / "data/live/crowd_forward").glob("2026_w17/manifest_*.json"))[-1].read_text())["models"]
    if u == "2026":
        q = pl.read_parquet(audit / "quotes.parquet").filter(pl.col("season") == 2026, pl.col("week").is_between(5, 15), pl.col("market").is_in(GW.FR.MARKETS), pl.col("t").is_not_null())
        o = FW.offers(FW.moments(q))
    else:
        o = pl.read_parquet(audit / f"offers_{u}.parquet").filter(pl.col("season").is_in([2024, 2025])).with_columns(pl.lit(dt.datetime(2001, 1, 1, tzinfo=dt.timezone.utc)).alias("moment"))
    packed = K.pack(ch.filter(pl.col("model").is_in(models)).rename({"chance": "p"}))
    b = K.bets(K.with_counts(o, [(dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc), packed)])).filter(pl.col("rule") == "good")
    if u == "2026":
        assert dict(b.group_by("band").len().iter_rows()) == KNOWN, "not the good prices docs/crowd_forward_rules.md counted"
    return b.drop("p")                                               # its p is the share of models that agree, not a model's chance


def liked(b: pl.DataFrame, ch: pl.DataFrame, on: list[str], names: list[str]) -> np.ndarray:
    """One row a bet, one column a model: does it give the side a better chance than the price needs? In thousandths, as the live record saves them."""
    j = b.with_row_index("k").join(ch.select("model", *on, "chance"), on=on)
    p = (j["chance"].to_numpy() * 1000).round()
    yes = np.where(j["side"].to_numpy() == "over", p, 1000 - p) > j["be"].to_numpy() * 1000
    out = np.zeros((b.height, len(names)), bool)
    out[j["k"].to_numpy(), [names.index(m) for m in j["model"]]] = yes
    return out


def cell(d: pl.DataFrame) -> dict | None:
    if not d.height:
        return None
    x = C.cluster_t(d["profit"].to_numpy(), (d["season"] * 100 + d["week"]).to_numpy())
    end = lambda v: round(float(v), 4) if np.isfinite(v) else None  # noqa: E731
    return {"n": d.height, "W": int((d["result"] == "win").sum()), "L": int((d["result"] == "loss").sum()), "games": d["game_id"].n_unique(), "roi": round(float(d["profit"].mean()), 4), "lo": end(x["lo"]), "hi": end(x["hi"])}


def best(sides: dict[str, tuple[pl.DataFrame, np.ndarray]], names: list[str]) -> dict:
    """One prop type. sides: period -> (its settled bets, liked). A pair passes a period with more than ENOUGH bets and a return above RETURN. Pairs that pass both come
    first, then the highest return in 2026, or in 2024-25 where no pair passed 2026."""
    first, num = np.triu(np.ones((len(names),) * 2, bool), 1), {}
    for k, (d, L) in sides.items():
        n = L.T.astype(float) @ L
        with np.errstate(invalid="ignore", divide="ignore"):
            r = (L.T @ (L * d["profit"].to_numpy()[:, None])) / n
        num[k] = (n, r, first & (n > ENOUGH) & (np.nan_to_num(r, nan=-1) > RETURN))
    by = "2026" if num["2026"][2].any() else "2024_25"
    n, r, ok = num[by]
    both = num["2026"][2] & num["2024_25"][2]
    top = sorted(zip(*np.nonzero(ok)), key=lambda q: (not both[q], -round(r[q], 6), -n[q], names[q[0]], names[q[1]]))[:TOP]
    return {"by": by, "passed": {k: int(v[2].sum()) for k, v in num.items()}, "passed_both": int(both.sum()), "every": {k: cell(d) for k, (d, _) in sides.items()},
            "pairs": [{"models": [names[i], names[j]], **{k: cell(d.filter(pl.Series(L[:, i] & L[:, j]))) for k, (d, L) in sides.items()}} for i, j in top]}


def main(audit: Path, tabfm: Path, td: Path) -> None:
    props, tds = {}, {}
    TD.HERE = td
    td_ch = pl.concat([d.select(pl.lit(m).alias("model"), "game_id", "player_id", pl.col("p").cast(pl.Float64).alias("chance")) for m, d in TD.chances().items() if m not in GW.QUICK])
    offers = pl.read_parquet(td / "offers.parquet").filter(pl.col("n_ind") >= 2)
    ch = {k: chances(u, audit, tabfm) for k, (u, _) in PERIODS.items()}
    names, td_names = (sorted(set().union(*(set(c["model"]) for c in cs))) for cs in (ch.values(), [td_ch]))
    for k, (u, seasons) in PERIODS.items():
        y = GB.results(seasons)
        b = C.settle(good_prices(u, audit, ch[k]), y).filter(pl.col("result") != "void")
        props[k] = (b, liked(b, ch[k], ON, names))
        g = TD.pick(offers.filter(pl.col("season").is_in(TD.PERIODS["2026" if k == "2026" else "2024-2025"])).with_columns(pl.lit(None, pl.Float64).alias("p")), "All", "PRICE ONLY").drop("p")
        g = C.settle(g.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit("over").alias("side")), y).filter(pl.col("result") != "void")
        tds[k] = (g, liked(g, td_ch, ["game_id", "player_id"], td_names))
    out = {}
    for m in sorted(set().union(*(set(b["market"]) for b, _ in props.values()))):
        at = {k: b["market"].to_numpy() == m for k, (b, _) in props.items()}
        out[m] = best({k: (b.filter(pl.Series(at[k])), L[at[k]]) for k, (b, L) in props.items()}, names)
    out["tds"] = best(tds, td_names)
    OUT.write_text(json.dumps({"enough": ENOUGH, "return": RETURN, "models": len(names), "models_tds": len(td_names), "props": out}, indent=1) + "\n")
    for m, x in out.items():
        print(m, x["passed"], "both", x["passed_both"], [(" + ".join(p["models"]), *[(p[k]["n"], p[k]["roi"]) if p[k] else None for k in PERIODS]) for p in x["pairs"]])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
