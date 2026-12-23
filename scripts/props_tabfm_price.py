"""TabFM against real prop lines: the edge audit's own code run on TabFM (docs/props_tabfm_price_preregistration.md).

    python scripts/props_tabfm_price.py inputs      copies the audit's saved prices and chances, checked against the audit's locks
    python scripts/props_tabfm_price.py rows        the 2026 model inputs
    python scripts/props_tabfm_price.py run         TabFM's 2026 forecasts, frozen version per market (resumes; --budget seconds)
    python scripts/props_tabfm_price.py chances     TabFM's chance of going over every saved line, 2023-2026
    python scripts/props_tabfm_price.py sanity      inputs against the audit's build, chances against the market; no result is read
    python scripts/props_tabfm_price.py known       the same harness on TabPFN T-props-2 must give the audit's recorded rows
    python scripts/props_tabfm_price.py lock        bet counts and fingerprints, before any TabFM return
    python scripts/props_tabfm_price.py test        the run, once
    python scripts/props_tabfm_price.py report      docs/props_tabfm_price.md

Saved prices and bets stay out of the public repo; only totals are committed."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import edge_frame as EF  # noqa: E402
import edge_run as E  # noqa: E402
import props_tabfm as PT  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

CACHE = ROOT / "data" / "cache" / "tabfm_price"
CHECK = CACHE / "known"
SAVED = Path(os.environ.get("EDGE_SAVED", "/mnt/project-files/edge_audit_2026-12-23"))
OUT = ROOT / "data" / "backtests" / "props_tabfm_price"
AUDIT = ROOT / "data" / "backtests" / "edge_audit"
LOCK, REPORT = ROOT / "docs" / "props_tabfm_price_lock.json", ROOT / "docs" / "props_tabfm_price.md"
PREREG = ROOT / "docs" / "props_tabfm_price_preregistration.md"
PT.ERAS["2026"] = (2026,)
MARKETS = EF.MARKETS
MODEL, VERSION = "TabFM", "tabfmp2"                   # the "p2" ending tells edge_run to ask about the added models only
UNIVERSES = ("old", "old+x", "2026", "2026+x", "2026_early")
INPUTS = ("offers_old.parquet", "offers_2026.parquet", "offers_2026_early.parquet", "lines.parquet", "chances_old.parquet", "chances_2026.parquet")
PLAIN = {"All props": "All props", "T1: the model sees 3%+": "All props",                        # each rule without its model
         "TO: outlier price and the model sees 3%+": "O1: outlier price (5%+ over the next book, 3%+ over fair)"}
RULES = {"All props": "All props", "T1: the model sees 3%+": "T1 (TabFM 3%+)", "TO: outlier price and the model sees 3%+": "TO (outlier price, TabFM 3%+)"}
PRIMARY_U = {"old": "2024-2025", "2026": "2026"}


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def audit_fingerprints() -> dict:
    out = {}
    for v in ("v3", "v3bp2"):
        out.update({Path(k).name: s for k, s in json.loads((ROOT / "docs/edge_audit" / f"lock_{v}.json").read_text())["sha256"].items()})
    return out


def results_hash() -> str:
    """The audit's own fingerprint of the player results (edge_run.fingerprint)."""
    y = EF.stats([2023, 2024, 2025, 2026]).select("player_id", "game_id", *sorted({c for v in EF.COLS.values() for c in v})).sort("game_id", "player_id")
    return hashlib.sha256(y.write_csv().encode()).hexdigest()


# ------------------------------------------------------------------------------------------ inputs, forecasts, chances

def stage_inputs() -> None:
    import edge_chances as EC
    CACHE.mkdir(parents=True, exist_ok=True)
    want = audit_fingerprints()
    for n in (*(x for x in INPUTS if x != "lines.parquet"), "quotes.parquet", "chances_old_part2.parquet", "chances_2026_part2.parquet"):
        assert sha(SAVED / n) == want[n], f"{n} is not the file the audit locked"
    for n in (*INPUTS, "quotes.parquet"):
        shutil.copyfile(SAVED / n, CACHE / n)
    # the audit's locks do not cover lines.parquet: rebuild it from the locked quotes. It keeps 24 lines a prop and breaks ties
    # in no fixed order, so only props at that cap may differ; the saved file (the one the other models were asked about) is used
    (CACHE / "rebuilt").mkdir(exist_ok=True)
    shutil.copyfile(SAVED / "quotes.parquet", CACHE / "rebuilt" / "quotes.parquet")
    EC.HERE = CACHE / "rebuilt"
    EC.make_lines()
    k = ["season", "week", "game_id", "player_id", "market", "line"]
    mine, saved = pl.read_parquet(CACHE / "rebuilt" / "lines.parquet"), pl.read_parquet(CACHE / "lines.parquet")
    odd = saved.join(mine, on=k, how="anti")
    at_cap = saved.group_by(k[:-1]).len().filter(pl.col("len") == EC.K)
    assert mine.height == saved.height and odd.join(at_cap, on=k[:-1], how="anti").height == 0, "lines.parquet differs beyond ties at the cap"
    print(f"lines: {odd.height} of {saved.height:,} differ from a rebuild, all in props with {EC.K} lines")
    print("saved inputs match the audit's locks;", "player results", "match" if results_hash() == want["player results, 2023-2026"] else "DIFFER from", "the audit's lock")


def stage_rows() -> None:
    """The 2026 inputs by the confirm's builder. It joins two tables over an unbroken run of seasons, so 2024-2026 are built and
    2026 kept; the 2024-2025 part is set beside the confirm's own rows."""
    PT.ERAS["span"] = (2024, 2025, 2026)
    PT.stage_rows("span")
    for m in PT.MARKETS:
        r = PT.rows("span", m)
        new = r["week"] // 100 == 2026
        PT.save(PT.rows_path("2026", m), **{k: (v[new] if k in ("Xt", "yt", "player", "game", "week") else v) for k, v in r.items()})
        c = PT.rows("confirm", m)
        k = pl.DataFrame({"player": r["player"][~new], "game": r["game"][~new]}).with_row_index("_i")
        j = pl.DataFrame({"player": c["player"], "game": c["game"]}).with_row_index("_j").join(k, on=["player", "game"], how="inner")
        gap = np.abs(r["Xt"][~new][j["_i"].to_numpy()] - c["Xt"][j["_j"].to_numpy()])
        print(f"2026 {m}: {int(new.sum()):,} rows; 2024-2025: confirm {len(c['yt']):,}, rebuilt {int((~new).sum()):,}, in both {j.height:,}, "
              f"rows with any different input {int((gap > 1e-3).any(axis=1).sum()):,}", flush=True)


def stage_chances() -> None:
    fz = PT.frozen()["markets"]
    lines = pl.read_parquet(CACHE / "lines.parquet")
    for era, parts in {"old": (("explore", (2023,)), ("confirm", (2024, 2025))), "2026": (("2026", (2026,)),)}.items():
        out = []
        for m in MARKETS:
            arm = fz[m]["arm"]
            for src, seasons in parts:
                r = PT.rows(src, m)
                cdf = PT.arm_cdfs(src, m, (arm,))[arm]
                keys = pl.DataFrame({"game_id": r["game"], "player_id": r["player"], "season": r["week"] // 100}).with_row_index("_i").filter(pl.col("season").is_in(seasons))
                j = lines.filter(pl.col("market") == m, pl.col("season").is_in(seasons)).join(keys.drop("season"), on=["game_id", "player_id"], how="inner")
                at = np.clip(np.floor(j["line"].to_numpy()).astype(int), 0, cdf.shape[1] - 1)
                p = np.clip(1 - cdf[j["_i"].to_numpy(), at], 0.0, 1.0)
                out.append(j.select(pl.lit(MODEL).alias("model"), "market", "game_id", "player_id", "line").with_columns(pl.Series("p", p, dtype=pl.Float64)))
        d = pl.concat(out)
        assert d["p"].is_finite().all() and d.unique(["market", "game_id", "player_id", "line"]).height == d.height
        d.write_parquet(CACHE / f"chances_{era}_part2.parquet")
        print(era, f"{d.height:,} chances")


def stage_sanity() -> None:
    """Reads no result: inputs against the audit's separate build, coverage, and chances against the market's."""
    import allmodels_explore as E1
    import arms_events_explore as AE
    new = pl.read_parquet(SAVED / "engine_frame_B-1.2_B-1.2.parquet").filter(pl.col("season") == 2026)
    print("2026 inputs against the audit's build (markets with one input builder for both):")
    for m in [m for m in MARKETS if m not in PT.SIX]:
        r = PT.rows("2026", m)
        d, _ = E1.rows_of(new, m)
        X = AE.inputs(d, m, True).astype("float32")
        a = d.select("player_id", "game_id").with_row_index("_j")
        k = pl.DataFrame({"player_id": r["player"], "game_id": r["game"]}).with_row_index("_i").join(a, on=["player_id", "game_id"], how="inner")
        gap = np.abs(r["Xt"][k["_i"].to_numpy()] - X[k["_j"].to_numpy()])
        print(f"  {m}: {len(r['yt']):,} rows, {k.height:,} in both, {int((gap > 1e-3).any(axis=1).sum()):,} rows with any different input")
    print("\nlines covered, and each model's chance of the over against the market's fair chance (no result):")
    print("era season market lines TabFM T-props-2 corr_TabFM corr_T-props-2 gap_TabFM gap_T-props-2")
    for era in ("old", "2026"):
        lines = pl.read_parquet(CACHE / "lines.parquet").filter(pl.col("season").is_in((2023, 2024, 2025) if era == "old" else (2026,)))
        o = pl.read_parquet(CACHE / f"offers_{era}.parquet").filter(pl.col("side") == "over", pl.col("n_ind") >= 1)
        fair = o.group_by("market", "game_id", "player_id", "line").agg(pl.col("fair_proportional").mean().alias("fair"))
        mine = pl.read_parquet(CACHE / f"chances_{era}_part2.parquet").rename({"p": "tabfm"}).drop("model")
        pfn = pl.read_parquet(SAVED / f"chances_{era}_part2.parquet").filter(pl.col("model") == "T-props-2").rename({"p": "pfn"}).drop("model")
        k = ["market", "game_id", "player_id", "line"]
        x = lines.join(mine, on=k, how="left").join(pfn, on=k, how="left").join(fair, on=k, how="left")
        for (s,), g in x.group_by(["season"], maintain_order=False):
            both = g.drop_nulls(["tabfm", "pfn", "fair"])
            c = lambda a: float(np.corrcoef(both[a], both["fair"])[0, 1])  # noqa: E731
            print(era, s, "all", g.height, g["tabfm"].count(), g["pfn"].count(), round(c("tabfm"), 3), round(c("pfn"), 3),
                  round(float((both["tabfm"] - both["fair"]).mean()), 3), round(float((both["pfn"] - both["fair"]).mean()), 3))
            for (m,), h in both.group_by(["market"]):
                if h.height >= 30:
                    print(era, s, m, h.height, "", "", round(float(np.corrcoef(h["tabfm"], h["fair"])[0, 1]), 3), round(float(np.corrcoef(h["pfn"], h["fair"])[0, 1]), 3),
                          round(float((h["tabfm"] - h["fair"]).mean()), 3), round(float((h["pfn"] - h["fair"]).mean()), 3))


# ------------------------------------------------------------------------------------------ the audit's harness

def use(cache: Path, out: Path, lock: str) -> None:
    """Points edge_run at this test's folders and lock. Its code and rules are not changed."""
    (cache / "bets").mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    E.CACHE, E.OUT, E.check = cache, out, lambda version: lock
    original = E.corrections
    # edge_run would add its own part 1's weekly series for a "p2" run; here the family is this run's, and report() adds the audit's p-values
    E.corrections = lambda rows, series, weeks, kind, version, name: original(rows, series, weeks, kind, "tabfm", name)


def stage_known() -> None:
    CHECK.mkdir(parents=True, exist_ok=True)
    for n in INPUTS:
        shutil.copyfile(CACHE / n, CHECK / n)
    for era in ("old", "2026"):
        pl.read_parquet(SAVED / f"chances_{era}_part2.parquet").filter(pl.col("model") == "T-props-2").write_parquet(CHECK / f"chances_{era}_part2.parquet")
    out = CHECK / "out"
    shutil.rmtree(out, ignore_errors=True)
    use(CHECK, out, "known-answer check")
    cols = ["bets", "wins", "losses", "pushes", "units", "label", "all_bets", "all_units"]
    for name in ("old", "2026"):
        E.run(VERSION, name)
        key = ["strategy", "model", "group"]
        mine = pl.read_csv(out / f"{VERSION}_{name}_results.csv", infer_schema_length=None).filter(pl.col("model").is_in(["T-props-2", "-"]))
        theirs = pl.read_csv(AUDIT / f"v3bp2_{name}_results.csv", infer_schema_length=None).filter(pl.col("model").is_in(["T-props-2", "-"]))
        j = mine.join(theirs, on=key, how="inner", suffix="_audit")
        bad = {c: int((~j[c].eq_missing(j[f"{c}_audit"]) if j[c].dtype == pl.String else ~(((j[c] - j[f"{c}_audit"]).abs() < 1e-5) | (j[c].is_null() & j[f"{c}_audit"].is_null())).fill_null(False)).sum()) for c in cols}
        print(f"KNOWN ANSWER {name}: {j.height} rows compared (mine {mine.height}, audit {theirs.height}), differing by column: {bad}", flush=True)


def stage_count() -> dict:
    use(CACHE, OUT, "not locked yet")
    for name in UNIVERSES:
        E.count(name, True)
    out = {}
    for u in PRIMARY_U:
        d = pl.read_csv(OUT / f"counts_p2_{u}.csv").filter(pl.col("model") == MODEL, pl.col("group") == "BOTH")
        for s in RULES:
            x = d.filter(pl.col("strategy") == s)
            n, w = int(x["bets"][0]), int(x["weeks"][0])
            out[f"{u}|{s}"] = {"bets": n, "weeks": w, "smallest_detectable_return": round(3.236 / np.sqrt(n), 4) if n else None}
    return out


def locked_files() -> list[Path]:
    return ([PREREG, Path(__file__).resolve(), ROOT / "scripts/props_tabfm.py", ROOT / "src/nflbet/propsml/tabfm.py", PT.FREEZE, ROOT / "scripts/edge_run.py",
             ROOT / "scripts/edge_frame.py", ROOT / "src/nflbet/audit/core.py", ROOT / "src/nflbet/quant/line_test.py"]
            + [CACHE / n for n in (*INPUTS, "chances_old_part2.parquet", "chances_2026_part2.parquet")])


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    counts = stage_count()
    info = {"counts_before_any_result": counts, "player_results": results_hash(), "sha256": {str(f.relative_to(ROOT)): sha(f) for f in locked_files()}}
    LOCK.write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(counts, indent=1))


def locked(reporting: bool = False) -> str:
    """reporting: the page's wording was changed after the run (amendment 1), so this script and the rules file are not compared."""
    want = json.loads(LOCK.read_text())
    skip = (Path(__file__).resolve(), PREREG) if reporting else ()
    bad = [str(f.relative_to(ROOT)) for f in locked_files() if f not in skip and want["sha256"].get(str(f.relative_to(ROOT))) != sha(f)]
    assert not bad, f"changed since the lock: {bad}"
    assert results_hash() == want["player_results"], "player results changed since the lock"
    import subprocess
    assert subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(LOCK)], cwd=ROOT).returncode == 0 and \
        subprocess.run(["git", "ls-files", "--error-unmatch", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0, "the lock is not committed"
    return sha(LOCK)


def stage_test() -> None:
    use(CACHE, OUT, locked())
    for name in UNIVERSES:
        if not (OUT / f"{VERSION}_{name}_summary.json").exists():
            E.run(VERSION, name)


# ------------------------------------------------------------------------------------------ report

def table(name: str, version: str = VERSION, where: Path = OUT, what: str = "results") -> pl.DataFrame:
    return pl.read_csv(where / f"{version}_{name}_{what}.csv", infer_schema_length=None)


def one(d: pl.DataFrame, strategy: str, model: str, group: str = "BOTH") -> dict:
    x = d.filter(pl.col("strategy") == strategy, pl.col("model") == model, pl.col("group") == group)
    assert x.height == 1, (strategy, model, group, x.height)
    return x.row(0, named=True)


def pct(x, digits: int = 1) -> str:
    return "none" if x is None or x != x else f"{100 * x:+.{digits}f}%"


def cells(r: dict) -> str:
    if not r.get("bets"):
        return "0 | | | "
    return f"{r['bets']:,} | {r['wins']}-{r['losses']} | {pct(r['roi'])} | {'' if r['lo'] is None else pct(r['lo']) + ' to ' + pct(r['hi'])}"


def family(name: str, mine: pl.DataFrame) -> dict:
    """The audit's correction over every test that needed both, with TabFM's added: Holm over the recorded p-values of the judged seasons."""
    both = lambda d: d.filter(pl.col("group") == "BOTH", pl.col("bets") >= C.MIN_BETS, pl.col("weeks") >= C.MIN_WEEKS)  # noqa: E731
    first, slow = both(table(name, "v3", AUDIT)), both(table(name, "v3bp2", AUDIT))
    old = {(r["strategy"], r["model"]): r for r in pl.concat([first.select("strategy", "model", "p", "p_holm"), slow.select("strategy", "model", "p", "p_holm")]).iter_rows(named=True)}
    check = C.holm({k: r["p"] for k, r in old.items()})
    agree = sum(abs(check[(r["strategy"], r["model"])] - r["p_holm"]) < 1e-4 for r in slow.iter_rows(named=True))
    new = {(r["strategy"], r["model"]): r["p"] for r in both(mine).filter(pl.col("model").str.starts_with(MODEL)).iter_rows(named=True)}
    adj = C.holm({**{k: r["p"] for k, r in old.items()}, **new})
    best = min(new, key=new.get) if new else None
    return {"earlier": len(old), "tabfm": len(new), "best": best, "best_p": None if best is None else adj[best], "best_raw": None if best is None else new[best],
            "reproduced": f"{agree} of {slow.height}"}


def stage_report() -> None:
    locked(reporting=True)
    res = {u: table(u) for u in UNIVERSES}
    ps, rows = {}, {}
    for u in PRIMARY_U:
        for s in RULES:
            r = rows[(u, s)] = one(res[u], s, MODEL)
            ps[(u, s)] = r["p"] if r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS and r["p"] is not None else 1.0
    adj = C.holm(ps)

    def verdict(u, s):
        r = rows[(u, s)]
        if r["bets"] < C.MIN_BETS or r["weeks"] < C.MIN_WEEKS:
            return "CAN'T TELL"
        return "PASS" if adj[(u, s)] <= 0.05 and r["roi"] > 0 else "NOT SHOWN"

    out = {f"{u}|{s}": {**{k: rows[(u, s)][k] for k in ("bets", "wins", "losses", "weeks", "roi", "lo", "hi", "p")}, "p_holm_6": adj[(u, s)], "verdict": verdict(u, s)} for u in PRIMARY_U for s in RULES}
    (OUT / "primary.json").write_text(json.dumps(out, indent=1) + "\n")
    lock = json.loads(LOCK.read_text())["counts_before_any_result"]
    L = ["# TabFM against real prop lines", "",
         "Rules: `docs/props_tabfm_price_preregistration.md`. Written by `scripts/props_tabfm_price.py report`. Research only: TabFM's",
         "weights are licensed for non-commercial use, and nothing here is a pick. A bet needs a good price (better than the other",
         "books' fair price) AND TabFM's chance above the price's break-even. $5 flat, one bet per player, stat and game.", "",
         "**Read every number before 2026 with this:** the 2023-2025 prop prices carry no times, so two books may not have been live",
         "together. A price edge there may use a price that did not exist when the bet was offered. **It is not evidence that the bet was",
         "available.** \"2026\" means weeks 5-15.", "",
         "## The six tests", "",
         "| Games | Rule | Bets | Won-lost | Return | 95% range | p, corrected | Result | Smallest return it could detect |",
         "|---|---|---|---|---|---|---|---|---|"]
    for u, label in PRIMARY_U.items():
        for s, short in RULES.items():
            d = lock[f"{u}|{s}"]["smallest_detectable_return"]
            L.append(f"| {label} | {short} | {cells(rows[(u, s)])} | {'' if ps[(u, s)] == 1.0 else f'{adj[(u, s)]:.2f}'} | {verdict(u, s)} | {'' if d is None else f'{100 * d:.0f}%'} |")
    L += ["", "**PASS:** 100+ bets over 10+ weeks, ahead, and the result survives the correction for six tests. **NOT SHOWN:** it did not.",
          "**CAN'T TELL:** too few bets.", ""]
    f = lambda r: "0" if not r.get("bets") else f"{r['bets']:,}, {pct(r['roi'])}"  # noqa: E731
    same = {u: Same(u) for u in ("old", "2026", "2026_early")}
    L += ["## The same rules with price alone and with TabPFN", "",
          "Price alone is the rule without any model (for T1 that is every good price; for TO it is the audit's outlier-price rule O1).",
          "TabFM gives no chance for many priced props, so the fair comparison is price alone on the props TabFM covers.", "",
          "| Games | Rule | Price alone, all props | Price alone, TabFM's props | With TabFM | With TabPFN (T-props-2) |", "|---|---|---|---|---|---|"]
    for u, label in PRIMARY_U.items():
        slow = table(u, "v3bp2", AUDIT)
        for s, short in RULES.items():
            alone = one(res[u], PLAIN[s], "-", "PRICE ONLY")
            L.append(f"| {label} | {short} | {f(alone)} | {f(same[u].price_alone(PLAIN[s], alone))} | {f(rows[(u, s)])} | {f(one(slow, s, 'T-props-2'))} |")
    L += ["", "## Does TabFM's liking the side add anything? (good-priced bets only, every prop)", "",
          "| Games | TabFM likes it: bets, return | TabFM does not: bets, return | Difference | 95% range |", "|---|---|---|---|---|"]
    for u, label in PRIMARY_U.items():
        r = one_contrast(u)
        L.append(f"| {label} | {r['liked']:,}, {pct(r['roi_liked'])} | {r['not_liked']:,}, {pct(r['roi_not'])} | {pct(r['diff'])} | {pct(r['lo'])} to {pct(r['hi'])} |")
    L += ["", "Here the one best-priced bet per prop is taken first and TabFM is asked about it afterwards, so there are fewer liked bets",
          "than in the tests, where the best-priced side TabFM likes is taken."]
    L += ["", "## Other views (not tests)", "",
          "| View | Rule | Bets | Won-lost | Return | 95% range |", "|---|---|---|---|---|---|"]
    for u, label in (("old+x", "2024-2025, better-number fair price"), ("2026+x", "2026, better-number fair price"), ("2026_early", "2026, earliest price")):
        for s, short in RULES.items():
            L.append(f"| {label} | {short} | {cells(one(res[u], s, MODEL))} |")
    clv = []
    for s, short in RULES.items():
        r = one(res["2026_early"], s, MODEL)
        if r.get("clv_bets"):
            span = "too few" if r["clv_bets"] < 2 else f"{pct(r['clv_lo'], 2)} to {pct(r['clv_hi'], 2)}"
            clv.append(f"| {short} | {r['clv_bets']:,} | {pct(r['clv'], 2)} | {span} |")
    alone, liked = one(res["2026_early"], "All props", "-", "PRICE ONLY"), one_contrast("2026_early")
    covered = same["2026_early"].price_alone("All props", alone)
    L += ["", f"**Beside the earliest-price rows:** price alone returned {pct(alone['roi'])} on {alone['bets']:,} bets, and {pct(covered['roi'])} on the {covered['bets']:,} of them on TabFM's props,",
          f"so TabFM did not do better than price alone there. Price alone's closing-line value was {pct(alone['clv'], 2)}. Among good-priced bets,",
          f"those TabFM liked returned {pct(liked['roi_liked'])} ({liked['liked']:,}) and those it did not {pct(liked['roi_not'])} ({liked['not_liked']:,}).",
          "", "Closing-line value, 2026 earliest price (how much better the price taken was than the fair price near kickoff):", "",
          "| Rule | Bets with a closing price | Value | 95% range |", "|---|---|---|---|", *clv, "",
          "The closing line does not back the earliest-price returns: with TabFM the price taken was on average worse than the fair price",
          "near kickoff, and the All props and T1 return ranges both include zero.",
          "", "All seasons 2023-2025 (2023 helped choose TabFM's version):", "", "| Rule | Bets | Return |", "|---|---|---|"]
    L += [f"| {short} | {rows[('old', s)]['all_bets']:,} | {pct(rows[('old', s)]['all_roi'])} |" for s, short in RULES.items()]
    L += ["", "2023 alone (price alone against TabFM, every prop):", "", "| Price alone: bets, return | With TabFM |", "|---|---|"]
    b = table("old", what="breakdown").filter(pl.col("split") == "season", pl.col("strategy") == "All props", pl.col("value").cast(pl.String) == "2023")
    a0, a1 = (b.filter(pl.col("model") == m, pl.col("group") == g).row(0, named=True) for m, g in (("-", "PRICE ONLY"), (MODEL, "BOTH")))
    L += [f"| {a0['bets']:,}, {pct(a0['roi'])} | {a1['bets']:,}, {pct(a1['roi'])} |"]
    L += ["", "## TabFM's chances against the market's", "",
          "Log loss on one line per prop, lower is better. A coin flip scores 0.693.", "",
          "| Games | Props | TabFM | Market's fair price | TabFM's average chance of the over | How often the over hit |", "|---|---|---|---|---|---|"]
    for u, label in (("old", "2023-2025"), ("2026", "2026")):
        c = table(u, what="calibration").filter(pl.col("model") == MODEL).row(0, named=True)
        L.append(f"| {label} | {c['props']:,} | {c['log_loss']:.3f} | {c['log_loss_market']:.3f} | {100 * c['mean_chance']:.1f}% | {100 * c['hit_rate']:.1f}% |")
    L += ["", "TabFM's chances were less accurate than the price's own, so a good return in one season is weak evidence of skill."]
    L += ["", "## Coverage", "", coverage(same)]
    L += ["", "## Every audit rule with TabFM", "",
          "**Promising** (the audit's label): ahead, one-sided p 0.10 or less before any correction, and still ahead without its five biggest",
          "wins and without its best market. It is not a pass.", ""]
    for u, label in PRIMARY_U.items():
        fam = family(u, res[u])
        info = json.loads((OUT / f"{VERSION}_{u}_summary.json").read_text())
        x = res[u].filter(pl.col("group") == "BOTH", pl.col("model") == MODEL)
        n = x.filter(pl.col("bets") >= C.MIN_BETS, pl.col("weeks") >= C.MIN_WEEKS)
        L += [f"**{label}:** {x.height} rules with TabFM, {n.height} with enough bets, {n.filter(pl.col('roi') > 0).height} of those ahead, "
              f"{n.filter(pl.col('label') == 'Promising').height} labelled Promising by the audit's rule (with TabFM and TabFM blended with the market, "
              f"{info['promising']} against {info['promising_by_luck_mean']:.1f} expected by luck)."]
        if fam["best"]:
            L += [f"Corrected over all {fam['earlier'] + fam['tabfm']:,} tests that needed both ({fam['tabfm']} of them TabFM's), TabFM's closest is "
                  f"{fam['best'][0]} ({fam['best'][1]}): p {fam['best_raw']:.3f} before correction, {fam['best_p']:.2f} after. The same method reproduces {fam['reproduced']} of the audit's own corrected values.", ""]
        for r in n.filter(pl.col("label") == "Promising").sort("roi", descending=True).iter_rows(named=True):
            price = res[u].filter(pl.col("strategy") == r["strategy"], pl.col("model") == "-", pl.col("group") == "PRICE ONLY")
            beside = "" if not price.height else f" (price alone under the same rule: {price['bets'][0]:,} bets, {pct(price['roi'][0])})"
            L += [f"- Promising: {r['strategy']}: {r['bets']:,} bets, {pct(r['roi'])}{beside}"]
            if r["strategy"].startswith("Unders"):
                alone = one(res[u], r["strategy"], "-", "PRICE ONLY")
                later, later_alone = one(res["2026"], r["strategy"], MODEL), one(res["2026"], r["strategy"], "-", "PRICE ONLY")
                mine = same[u].price_alone(r["strategy"], alone)
                L += [f"  On TabFM's props, price alone returned {pct(mine['roi'])} on {mine['bets']:,}. In 2026 the same rule with TabFM returned {pct(later['roi'])} on "
                      f"{later['bets']:,} (price alone {pct(later_alone['roi'])} on {later_alone['bets']:,}). The rule was picked in an earlier exploration of 2024, one of the judged seasons."]
        L += [""]
    REPORT.write_text("\n".join(L) + "\n")
    print(json.dumps(out, indent=1))


class Same:
    """Price alone, rebuilt by the audit's own code, on only the props TabFM gives a chance."""

    def __init__(self, u: str):
        E.CACHE = CACHE
        self.u, self.U = u, E.Universe(u, True)
        self.y = self.U.results()
        era = "old" if u == "old" else "2026"
        self.covered = pl.read_parquet(CACHE / f"chances_{era}_part2.parquet").select("market", "game_id", "player_id").unique()

    def pick(self, rule: str, offers: pl.DataFrame) -> dict:
        d = C.pick(offers.filter(E.STRATEGIES[rule]), "PRICE ONLY", edge=self.U.edge)
        a, z = E.JUDGED.get(self.u, (2000, 2100))
        x = E.finish(self.U, d, self.y).filter(pl.col("season").is_between(a, z))
        return C.summary(x.with_columns(pl.col("edge_used").alias("edge"), pl.col("books_used").alias("n_ind")), boot=False)

    def price_alone(self, rule: str, recorded: dict) -> dict:
        d = self.U.view(MODEL).with_row_index("row")
        whole = self.pick(rule, d)                                    # known answer: all props must give the run's own price-alone row
        assert whole["bets"] == recorded["bets"] and abs(whole["units"] - recorded["units"]) < 1e-4, (self.u, rule, whole["bets"], recorded["bets"])
        return self.pick(rule, d.join(self.covered, on=["market", "game_id", "player_id"], how="semi"))


def coverage(same: dict) -> str:
    """Priced props (two or more venues) with no TabFM chance."""
    out = []
    for u, label in (("old", "2023-2025"), ("2026", "2026")):
        props = same[u].U.o.select("market", "game_id", "player_id").unique()
        miss = props.join(same[u].covered, on=["market", "game_id", "player_id"], how="anti").height
        out.append(f"{label}: TabFM gives no chance for {miss:,} of {props.height:,} priced props")
    return ". ".join(out) + ". It forecasts only eligible players on its pre-game list, from week 2, and players who did not play have none."


def one_contrast(u: str) -> dict:
    d = table(u, what="contrast").filter(pl.col("strategy") == "All props", pl.col("model") == MODEL)
    assert d.height == 1
    return d.row(0, named=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("inputs", "rows", "run", "chances", "sanity", "known", "lock", "test", "report"))
    ap.add_argument("--budget", type=float, default=1e9)
    a = ap.parse_args()
    done = True
    if a.stage == "rows":
        stage_rows()
    elif a.stage == "run":
        done = PT.stage_run("2026", a.budget, MARKETS, {m: v["arm"] for m, v in PT.frozen()["markets"].items()})
    else:
        {"inputs": stage_inputs, "chances": stage_chances, "sanity": stage_sanity, "known": stage_known, "lock": stage_lock, "test": stage_test, "report": stage_report}[a.stage]()
    print("DONE" if done else "MORE LEFT: run the same command again", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
