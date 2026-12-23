"""The edge audit: every strategy, every model, four groups, on player props and on spreads and totals (docs/edge_audit/methodology_v1.md).

    python scripts/edge_run.py count <universe>      how many bets each strategy and model has; no result is read
    python scripts/edge_run.py rehearse <universe>   the whole run on made-up outcomes, to /tmp
    python scripts/edge_run.py lock v1               writes docs/edge_audit/lock_v1.json: version, time, counts, fingerprints of the rules, code and inputs
    python scripts/edge_run.py run v1 <universe>     refuses unless every fingerprint matches the lock; writes data/backtests/edge_audit/
    python scripts/edge_run.py headline v1           the rows chosen beforehand to speak for each strategy, corrected as a family of their own
    count p2, rehearse p2, lock v1p2, run v1p2, headline v1p2     the same for the slow models (part 2); corrections are worked out over both parts together

Universes: old, 2026, 2026_early, old_wide, 2026_wide (props); games; and old+x, 2026+x, games+x: the same with the better-number fair price.
The bets themselves go to data/cache/edge_audit/bets/ (they hold prices, never committed)."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.quant import line_test as LT  # noqa: E402

CACHE, OUT, DOC = ROOT / "data/cache/edge_audit", ROOT / "data/backtests/edge_audit", ROOT / "docs/edge_audit"
over, under = pl.col("side") == "over", pl.col("side") == "under"
differ = pl.col("hi") > pl.col("lo")
at_hi, at_lo = pl.col("line") == pl.col("hi"), pl.col("line") == pl.col("lo")
gap = (pl.col("line") - pl.col("proj")) / pl.col("line").abs().clip(lower_bound=1)
dear = lambda o: pl.col("be") > o / (o + 100)  # noqa: E731                       the side is priced below -o
american_120 = dear(120)
fair = (pl.col("fair_proportional") + pl.col("fair_additive") + pl.col("fair_power") + pl.col("fair_shin")) / 4
market_ev, model_ev = fair / pl.col("be") - 1, pl.col("p") / pl.col("be") - 1
sign = lambda e: pl.when(over).then(e).otherwise(-e)  # noqa: E731                 a lean toward over, read for the row's side

# S1's four votes for the row's side (docs/s1_live_rules.md): books differ, projection, player simulator, DraftKings' own price
v_books = (under & differ & at_hi) | (over & differ & at_lo)
v_proj = sign(-gap) >= 0.10
v_sim = (pl.col("p_sim") - pl.col("nv_dk")) >= 0.05
v_price = pl.when(under).then(pl.col("dk_under") < -120).otherwise(pl.col("dk_over") < -120)
at_dk = pl.col("line") == pl.col("dk_line")
no = lambda e: ~e.fill_null(False)  # noqa: E731
votes = sum((x.fill_null(False).cast(pl.Int8) for x in (v_books, v_proj, v_sim, v_price)), pl.lit(0, pl.Int8))
fd_differs = (under & (pl.col("line") > pl.col("fd_line"))) | (over & (pl.col("line") < pl.col("fd_line")))
against = (((under & differ & at_lo) | (over & differ & at_hi)).fill_null(False) | (sign(-gap) <= -0.10).fill_null(False)
           | ((pl.col("p_sim") - pl.col("nv_dk")) <= -0.05).fill_null(False)
           | pl.when(under).then(pl.col("dk_over") < -120).otherwise(pl.col("dk_under") < -120).fill_null(False))
# each old rule keeps the stats, the books and the largest allowed gap between lines it was written with
nine, seven = ~pl.col("market").is_in(["pass_td", "pass_int"]), pl.col("market").is_in(["rec", "rec_yds", "rush_yds", "rush_att", "pass_yds", "pass_att", "pass_cmp"])
rel = (pl.col("hi") - pl.col("lo")) / pl.col("lo").abs().clip(lower_bound=1)
two_rel = (pl.col("dk_line") - pl.col("fd_line")).abs() / pl.min_horizontal("dk_line", "fd_line").abs().clip(lower_bound=1) <= 0.30
on_dk = pl.col("venue") == "DraftKings"
s1 = on_dk & at_dk & nine
RULE_BOOKS = ["DraftKings", "FanDuel", "BetRivers", "BetMGM", "bet365"]
high_under = under & differ & at_hi & nine & pl.col("venue").is_in(RULE_BOOKS)
p1 = under & differ & at_hi & at_dk & nine & (rel <= 0.30) & (gap >= 0.10)
d1 = under & at_dk & seven & two_rel & (pl.col("dk_line") > pl.col("fd_line")) & (gap >= 0.10)
two_others = pl.col("n_ind") >= 2
# the signal screener (docs/screener_explore.txt): DraftKings props ranked each week by signals for the side minus signals against, then by the simulator's edge
n_against = sum((x.fill_null(False).cast(pl.Int8) for x in ((under & differ & at_lo) | (over & differ & at_hi), sign(-gap) <= -0.10, (pl.col("p_sim") - pl.col("nv_dk")) <= -0.05,
                 pl.when(under).then(pl.col("dk_over") < -120).otherwise(pl.col("dk_under") < -120))), pl.lit(0, pl.Int8))
strength = votes - n_against
week_rank = pl.when(s1 & (strength > 0)).then(strength + (pl.col("p_sim") - pl.col("nv_dk")).abs().fill_null(0)).rank("ordinal", descending=True).over("season", "week")
dk_side = pl.when(under).then(pl.col("dk_under")).otherwise(pl.col("dk_over"))

STRATEGIES = {                                                  # name: which offers the old rule allowed; the four groups are then taken inside it
    "All props": pl.lit(True),
    "Unders only (2024 exploration)": under,
    "Overs only": over,
    "H1: under at the highest line when books differ": high_under & (rel <= 0.15),
    "R1: H1 with 3+ books": high_under & (rel <= 0.30) & (pl.col("books") >= 3),
    "R2: H1 priced below -120": high_under & (rel <= 0.30) & american_120,
    "R3: H1, high line at BetRivers or BetMGM": high_under & (rel <= 0.30) & pl.col("venue").is_in(["BetRivers", "BetMGM"]),
    "D2: under at the higher of DraftKings and FanDuel, below -120": under & american_120 & seven & two_rel & pl.col("venue").is_in(["DraftKings", "FanDuel"]) & (pl.col("dk_line") != pl.col("fd_line")) & (pl.col("line") == pl.max_horizontal("dk_line", "fd_line")),
    "P1: DraftKings has the highest line, 10%+ above the projection": p1 & on_dk,
    "D1: DraftKings' line above FanDuel's, 10%+ above the projection": d1 & on_dk,
    "Projection 5%+ from the line": sign(-gap) >= 0.05,
    "Projection 10%+ from the line": sign(-gap) >= 0.10,
    "Projection 20%+ from the line": sign(-gap) >= 0.20,
    "Projection 30%+ from the line": sign(-gap) >= 0.30,
    "Player simulator 5+ points from DraftKings": v_sim,
    "S1 (V1): all four votes": s1 & (votes == 4),
    "S1 V2: three votes, none against": s1 & (votes >= 3) & ~against,
    "S1 V3: books, projection, simulator agree, price neutral": s1 & v_books & v_proj & v_sim & no(v_price) & ~against,
    "S1 V4: projection, simulator, price agree, books level": s1 & v_proj & v_sim & v_price & no(differ),
    "S1 V5: projection 15%": s1 & v_books & (sign(-gap) >= 0.15) & v_sim & v_price,
    "S1 V6: simulator 8 points": s1 & v_books & v_proj & ((pl.col("p_sim") - pl.col("nv_dk")) >= 0.08) & v_price,
    "S1 V7: price below -110": s1 & v_books & v_proj & v_sim & (dk_side < -110),
    "S1 V8: price below -130": s1 & v_books & v_proj & v_sim & (dk_side < -130),
    "S1 V9: DraftKings against FanDuel only": s1 & fd_differs & v_proj & v_sim & v_price,
    "S1 V10: unders only": s1 & (votes == 4) & under,
    "S1 V11: V2, unders only": s1 & (votes >= 3) & ~against & under,
    "S1 V12: price no worse than -120": s1 & v_books & v_proj & v_sim & (dk_side >= -120),
    "S1 V13: any price": s1 & v_books & v_proj & v_sim,
    "P1 at any venue posting DraftKings' line": p1,
    "D1 at any venue posting DraftKings' line": d1,
    "S1 (V1) at any venue posting DraftKings' line": at_dk & nine & (votes == 4),
    "E1: Kalshi 3+ points above DraftKings": (pl.col("venue") == "DraftKings") & (pl.col("nv_kalshi") - pl.col("nv_dk") >= 0.03),
    "E2: BettorEdge 3+ points above DraftKings": (pl.col("venue") == "DraftKings") & (pl.col("nv_bettoredge") - pl.col("nv_dk") >= 0.03),
    "ProphetX 3+ points above DraftKings": (pl.col("venue") == "DraftKings") & (pl.col("nv_prophetx") - pl.col("nv_dk") >= 0.03),
    "N1 as a bet: Novig 3+ points above DraftKings": (pl.col("venue") == "DraftKings") & (pl.col("nv_novig") - pl.col("nv_dk") >= 0.03),
    "Market EV M2: 3%+ better than the other books' fair price": two_others & (market_ev >= 0.03),
    "O1: outlier price (5%+ over the next book, 3%+ over fair)": two_others & (pl.col("next_gap") >= 0.05) & (market_ev >= 0.03),
    "Outliers tracker: 5%+ over the next book, 3%+ over Pinnacle": (pl.col("next_gap") >= 0.05) & (pl.min_horizontal("nv_pinnacle", "nvpow_pinnacle") / pl.col("be") - 1 >= 0.03) & (pl.col("venue") != "Pinnacle"),
    "T1: the model sees 3%+": model_ev >= 0.03,
    "TO: outlier price and the model sees 3%+": two_others & (pl.col("next_gap") >= 0.05) & (market_ev >= 0.03) & (model_ev >= 0.03),
    "Engine paper rule: model 3+ points above the cost": pl.col("p") - pl.col("be") >= 0.03,
    "Engine paper rule at Novig only": (pl.col("p") - pl.col("be") >= 0.03) & (pl.col("venue") == "Novig"),
    "Engine paper rule on passing TDs, interceptions and combined yards": (pl.col("p") - pl.col("be") >= 0.03) & pl.col("market").is_in(["pass_td", "pass_int", "pass_rush_yds", "rush_rec_yds"]),
    "Model at 55%+ (props mix rule)": pl.col("p") >= 0.55,
    "K: model at 55%+ and the price beats fair": (pl.col("p") >= 0.55) & (market_ev > 0),
    "Mo: model at 55%+ and above the price": (pl.col("p") >= 0.55) & (model_ev > 0),
    "Market EV M1: any better price, two or more other books": two_others,
    "Screener: one or more signals, none against": s1 & (votes >= 1) & ~against,
    "Screener: two or more signals, none against": s1 & (votes >= 2) & ~against,
    **{f"Screener: the {k} strongest each week": week_rank <= k for k in (3, 5, 10, 20)},
    "Fair-price flags: Novig 3%+ better than two or more books": (pl.col("venue") == "Novig") & (pl.col("n_ind") >= 2) & (market_ev >= 0.03),
    "Teammate out: overs for the players left": over & (pl.col("q") >= 0.10) & pl.col("market").is_in(["rec", "rec_yds", "rush_rec_yds", "rush_att", "rush_yds"]),
}
USES_MODEL = {k for k in STRATEGIES if k.startswith(("T1", "TO", "Engine paper", "Model at", "K:", "Mo:"))}
GRID = [(p, m) for p in (0.0, 0.01, 0.02, 0.03) for m in (0.0, 0.02, 0.03, 0.05)]


UNIVERSES = ("old", "2026", "2026_early", "old_wide", "2026_wide", "games", "old+x", "2026+x", "games+x")
BLEND_RULES = ("All props", "All spreads", "All totals")
BLEND = " + market, weighted on earlier seasons"
PRICE_BANDS, MODEL_BANDS = (0.01, 0.02, 0.03), (0.0, 0.02, 0.05, 0.10)
KEY = ["game_id", "player_id", "market"]
JUDGED = {"old": (2024, 2025), "old_wide": (2024, 2025), "games": (2022, 2026)}     # seasons the models were not built on; the label and the main numbers use these, `all_` columns use every season
NOT_INDEPENDENT = {"props mix": "contains DraftKings' own price", "A-1.0, B-1.1 and props mix all": "one part contains DraftKings' own price", "P1 projection": "uses the game's closing spread and total",
                   "player_sim": "uses the game's closing spread and total", "player_sim_recalibrated": "uses the game's closing spread and total", "projection and player simulator both": "uses the game's closing spread and total",
                   "average of every model": "a few of its parts use the game's closing spread and total"}


class Universe:
    """The offers of one universe and every model's chance for the row's side. `view(name)` is the table a strategy reads."""

    def __init__(self, name: str, part2: bool = False):
        self.part2 = part2
        self.name, self.edge = name, "edge_x" if name.endswith("+x") else "edge"
        base = name.removesuffix("+x")
        self.games = base == "games"
        need = pl.col("n_ind" if self.edge == "edge" else "nx") >= 1
        if self.games:
            import edge_games as EG
            self.EG, self.strategies, self.uses_model = EG, EG.STRATEGIES, EG.USES_MODEL
            self.o = pl.read_parquet(CACHE / "offers_games.parquet").filter("bettable", need)
            c, slow = pl.read_parquet(CACHE / "chances_games.parquet"), set()
            if part2:
                c2 = pl.read_parquet(CACHE / "chances_games_part2.parquet")
                slow, c = set(c2["model"]), pl.concat([c, c2], how="diagonal")
            self.chance = {n[0]: d for n, d in c.group_by(["model"], maintain_order=True)}
            self.names, self.p = sorted(self.chance), {}
            for n in self.names:
                d = self.o.select("game_id", "market", "line", "side").join(self.chance[n].select("game_id", "market", "line", "p"), on=["game_id", "market", "line"], how="left", maintain_order="left")
                self.p[n] = d.select(pl.when(under).then(1 - pl.col("p")).otherwise(pl.col("p")))[:, 0].to_numpy().astype(float)
        else:
            self.strategies, self.uses_model = STRATEGIES, USES_MODEL
            self.props(base, need)
        self.together()
        if part2:
            self.names = [n for n in self.names if n in (slow if self.games else self.slow) or n == "A-1.0, B-1.1 and T-props-2 all"]
        assert self.o.filter(pl.col("n_ind") > 0).select(pl.col("edge").is_null().any()).item() is False

    def props(self, base: str, need) -> None:
        era, _, kind = base.partition("_")
        o = pl.read_parquet(CACHE / f"offers_{base}.parquet")
        dk = o.filter(pl.col("venue") == "DraftKings").with_columns((100 * (1 / pl.col("be") - 1)).alias("_w")).with_columns(
            pl.when(pl.col("_w") >= 100).then(pl.col("_w")).otherwise(-10_000 / pl.col("_w")).alias("_am"))
        dk = dk.pivot(on="side", index=[*C.PROP, "line"], values="_am").rename({"over": "dk_over", "under": "dk_under"})
        o = o.join(dk, on=[*C.PROP, "line"], how="left", maintain_order="left").filter("bettable", need)
        ch, self.slow = pl.read_parquet(CACHE / f"chances_{era}.parquet"), set()
        if self.part2:
            c2 = pl.read_parquet(CACHE / f"chances_{era}_part2.parquet")
            self.slow, ch = set(c2["model"]), pl.concat([ch, c2.select(ch.columns)])
        self.names = sorted(ch["model"].unique())
        w = ch.pivot(on="model", index=["market", "game_id", "player_id", "line"], values="p")
        w = o.select("market", "game_id", "player_id", "line", "side", "nv_dk").join(w, on=["market", "game_id", "player_id", "line"], how="left", maintain_order="left")
        flip = (w["side"] == "under").to_numpy()
        self.p = {n: np.where(flip, 1 - w[n].cast(pl.Float64).to_numpy(), w[n].cast(pl.Float64).to_numpy()) for n in self.names}
        # the props mix: the game simulator's chance and DraftKings' own no-vig chance at DraftKings' line, frozen 2024 weights
        from nflbet.gamesim import mix_live as ML
        groups, cf = ML.GROUPS, ML.coefs()
        sim, d = np.where(flip, 1 - self.p["game_sim_props"], self.p["game_sim_props"]), w["nv_dk"].cast(pl.Float64).to_numpy()
        d = np.where(flip, 1 - d, d)
        ok = np.isfinite(sim) & np.isfinite(d) & w["market"].is_in(list(groups)).to_numpy() & (o["season"] >= 2025).to_numpy()      # its weights were fitted on 2024
        m = np.full(o.height, np.nan)
        m[ok] = ML.mix(w["market"].to_numpy()[ok], d[ok], sim[ok], cf)
        self.p["props mix"] = np.where(flip, 1 - m, m)
        self.names.append("props mix")
        self.o = o.with_columns(pl.Series("p_sim", self.p["player_sim"]).fill_nan(None))

    def together(self) -> None:
        """Pairs and crowds that must all like a side: the chance is the smallest of theirs, so the edge is above zero only when every one of them is."""
        P = self.p
        if self.games:
            sets = {"Elo and ridge_v3 both": ("elo", "mh ridge_v3"), "Elo, XGBoost margin and simulator G3 all": ("elo", "xgb_margin", "sim G3")}
        else:
            sets = {"A-1.0 and B-1.1 both": ("A-1.0", "B-1.1 (as run live)"), "A-1.0, B-1.1 and T-props-2 all": ("A-1.0", "B-1.1 (as run live)", "T-props-2"),
                    "A-1.0, B-1.1 and props mix all": ("A-1.0", "B-1.1 (as run live)", "props mix"), "projection and player simulator both": ("P1 projection", "player_sim")}
        single = [n for n in self.names if not n.startswith("average") and n != "props mix"]
        x = np.column_stack([P[n] for n in single])
        have = np.isfinite(x).sum(1)
        cut = np.sort(np.where(np.isfinite(x), x, np.inf), axis=1)
        if not self.part2:                                               # stays as built from the models of part 1
            P["two thirds of the models"] = np.where(have >= 10, cut[np.arange(len(x)), np.minimum(have // 3, x.shape[1] - 1)], np.nan)
            self.names.append("two thirds of the models")
        for n, parts in sets.items():
            if all(q in P for q in parts):
                P[n] = np.min(np.column_stack([P[q] for q in parts]), axis=1)
                self.names.append(n)

    def view(self, n: str) -> pl.DataFrame:
        d = self.o.with_columns(pl.Series("p", self.p[n]).fill_nan(None))
        if self.games:
            base = n if n in self.chance else None
            f = self.chance[base].select("game_id", "market", "line", "p", "forecast") if base else next(iter(self.chance.values())).select("game_id", "market", "line", "p", pl.lit(None, pl.Float64).alias("forecast"))
            d = self.EG.with_model(d.drop("p"), f).with_columns(pl.Series("p", self.p[n]).fill_nan(None))
        return d

    def results(self) -> pl.DataFrame:
        """Reads what happened. Only `run` calls this."""
        if self.games:
            return self.EG.results(pl.read_parquet("/tmp/gm/schedules.parquet"))
        import edge_frame as EF
        pw = EF.stats(sorted(self.o["season"].unique()))
        return pl.concat([EF.value(pw, m).with_columns(pl.lit(m).alias("market")) for m in EF.MARKETS])


def bets(u: Universe, only: tuple = ()):
    """(strategy, model, group, unsettled bets). PRICE ONLY and NEITHER do not depend on the model unless the old rule did."""
    blank = u.view(u.names[0]).with_columns(pl.lit(None, dtype=pl.Float64).alias("p")).with_row_index("row")
    if u.games:
        blank = blank.with_columns(pl.lit(None, dtype=pl.Float64).alias("forecast"), pl.lit(None, dtype=pl.Boolean).alias("key"))
    for s, rule in u.strategies.items():
        if s not in u.uses_model and (not only or s in only):
            d = blank.filter(rule)
            for g in ("PRICE ONLY", "NEITHER"):
                yield s, "-", g, C.pick(d, g, edge=u.edge)
    for n in u.names:
        d = u.view(n).with_row_index("row").filter(pl.col("p").is_not_null())
        for s, rule in u.strategies.items():
            if only and s not in only:
                continue
            x = d.filter(rule)
            for g in C.GROUPS if s in u.uses_model else ("BOTH", "MODEL ONLY"):
                yield s, n, g, C.pick(x, g, edge=u.edge)


# ------------------------------------------------------------------------------------------------ calibration, and the line-plus-model version

def logit(p):
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    return np.log(p / (1 - p))


def logistic(X: np.ndarray, y: np.ndarray, off: np.ndarray, ridge: float = 1e-6) -> tuple[np.ndarray, np.ndarray]:
    """Maximum likelihood by Newton's method: coefficients and their covariance."""
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(off + X @ b)))
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p) - ridge * b)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    return b, np.linalg.inv(H)


def one_line(o: pl.DataFrame) -> pl.DataFrame:
    """One row per player, stat and game: the over side at the line most venues post (first line, then venue)."""
    return o.with_row_index("row").filter(pl.col("side") == "over", pl.col("n_ind") >= 1).sort([*C.PROP, "n_ind", "line", "venue"], descending=[False] * 5 + [True, False, False]).unique(C.PROP, keep="first", maintain_order=True)


FAIR4 = ["fair_proportional", "fair_additive", "fair_power", "fair_shin"]


def calibration(u: Universe, y: pl.DataFrame, before: pl.DataFrame | None = None) -> tuple[list, dict]:
    """Per model: how its chances compare with what happened (all lines, one per prop), and the weight earlier seasons give it beside the market's fair chance.
    before: the same one-line table with results of another universe's earlier seasons (2026 uses 2023-2025)."""
    d = C.settle(one_line(u.o), y).filter(pl.col("result").is_in(["win", "loss"]))
    won, week, season = (d["result"] == "win").to_numpy().astype(float), (d["season"] * 100 + d["week"]).to_numpy(), d["season"].to_numpy()
    fair = d.select(pl.mean_horizontal(FAIR4))[:, 0].to_numpy()
    rows, weights, table = [], {}, {}
    ll = lambda p: -(won * np.log(p) + (1 - won) * np.log(1 - p))  # noqa: E731
    for n in u.names:
        p = u.p[n][d["row"].to_numpy()]
        ok = np.isfinite(p)
        if ok.sum() < 100:
            continue
        c = np.clip(p[ok], 0.01, 0.99)
        b, V = logistic(np.column_stack([np.ones(ok.sum()), logit(c)]), won[ok], np.zeros(ok.sum()))
        gap = ll(np.clip(p, 0.01, 0.99))[ok] - ll(np.clip(fair, 0.01, 0.99))[ok]
        t = C.cluster_t(gap, week[ok])
        r = {"model": n, "props": int(ok.sum()), "mean_chance": float(c.mean()), "hit_rate": float(won[ok].mean()), "slope": float(b[1]), "slope_se": float(V[1, 1] ** 0.5), "intercept": float(b[0]),
             "log_loss": float(ll(np.clip(p, 0.01, 0.99))[ok].mean()), "log_loss_market": float(ll(np.clip(fair, 0.01, 0.99))[ok].mean()), "gap": t["roi"], "gap_lo": t["lo"], "gap_hi": t["hi"]}
        for a, z in ((0.0, 0.4), (0.4, 0.45), (0.45, 0.5), (0.5, 0.55), (0.55, 0.6), (0.6, 1.01)):
            k = ok & (p >= a) & (p < z)
            r[f"n {a:.2f}-{min(z, 1):.2f}"], r[f"hit {a:.2f}-{min(z, 1):.2f}"] = int(k.sum()), float(won[k].mean()) if k.any() else None
        rows.append(r)
        X = np.column_stack([np.ones(ok.sum()), logit(p[ok]) - logit(fair[ok])])
        table[n] = (season[ok], X, won[ok], logit(fair[ok]))
        old = before[n] if before and n in before else (np.zeros(0, int), np.zeros((0, 2)), np.zeros(0), np.zeros(0))
        S, XX, Y, O = (np.concatenate([a, b_]) for a, b_ in zip(old, table[n]))
        for s in np.unique(season):
            e = S < s
            if e.sum() >= 500:
                weights[(n, int(s))] = logistic(XX[e], Y[e], O[e])[0]
    return rows, {"weights": weights, "table": table}


def blend(u: Universe, weights: dict) -> list[str]:
    """Adds each model blended with the market: log-odds of the fair chance + a + w x (model minus fair), a and w from earlier seasons only."""
    fair, season, new = u.o.select(pl.mean_horizontal(FAIR4))[:, 0].cast(pl.Float64).to_numpy(), u.o["season"].to_numpy(), []
    up = (u.o["side"] == "over").to_numpy()
    for n in list(u.names):
        q = np.full(len(fair), np.nan)
        for s in np.unique(season):
            if (n, int(s)) in weights:
                a, w = weights[(n, int(s))]
                k = season == s
                q[k] = 1 / (1 + np.exp(-(logit(fair[k]) + np.where(up[k], a, -a) + w * (logit(u.p[n][k]) - logit(fair[k])))))
        q[~np.isfinite(fair) | ~np.isfinite(u.p[n])] = np.nan
        if np.isfinite(q).any():
            u.p[n + BLEND] = q
            new.append(n + BLEND)
            if u.games and n in u.chance:
                u.chance[n + BLEND] = u.chance[n]
    return new


# ------------------------------------------------------------------------------------------------ tables

def band(x: float | None, cuts: tuple, unit: str = "") -> str:
    if x is None:
        return "none"
    k = sum(x > c for c in cuts)
    lo = "below" if k == 0 else f"{100 * cuts[k - 1]:g}"
    return f"{k}: below {100 * cuts[0]:g} points" if k == 0 else f"{k}: {lo} to {100 * cuts[k]:g} points" if k < len(cuts) else f"{k}: {lo}+ points"


def splits(b: pl.DataFrame) -> dict:
    m_edge = b["p"].cast(pl.Float64) - b["be"]
    return {"season": b["season"].cast(pl.Utf8), "market": b["market"], "side": b["side"], "venue": b["venue"], "price edge": pl.Series([band(x, PRICE_BANDS) for x in b["edge_used"]]),
            "model edge": pl.Series([band(x, MODEL_BANDS) for x in m_edge]), "other books": pl.Series([str(min(x, 4)) + ("+" if x >= 4 else "") for x in b["books_used"]]),
            **({"time to kickoff": pl.Series(["up to 90 minutes" if x <= 90 else "90 minutes to a day" if x <= 1440 else "over a day" for x in b["minutes_ahead"]])}
               if "minutes_ahead" in b.columns and b.height and b["minutes_ahead"].null_count() == 0 else {})}


def simulate(d: pl.DataFrame, runs: int, u01: dict) -> np.ndarray:
    """Profits if every price were exactly fair (a bet wins with its own break-even chance), with one draw per player and game (per bet
    type for spreads and totals) shared by every stat, strategy and model, so their overlap is kept. No real result is used."""
    be, up = d["be"].to_numpy(), (d["side"] == "over").to_numpy()
    U = np.stack([u01[k] for k in zip(d["game_id"], d["player_id"], d["market"])], 1)[:runs]
    win = np.where(up, U < be, U > 1 - be)
    return np.where(win, 1 / be - 1, -1.0)


def finish(u: Universe, b: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    return C.settle(b, y).with_columns(pl.col(u.edge).alias("edge_used"), pl.col("n_ind" if u.edge == "edge" else "nx").alias("books_used"))


def made_up(u: Universe) -> pl.DataFrame:
    """Random outcomes around each line, to rehearse the run without reading a real one."""
    d = u.o.group_by(KEY).agg(pl.col("line").median()).sort(KEY)
    noise = np.random.default_rng(5).normal(0, 1, d.height) * (13 if u.games else np.maximum(d["line"].to_numpy() * 0.4, 1))
    return d.select(*KEY, (pl.col("line") + pl.Series(noise)).round().alias("y"))


def corrections(rows: list[dict], series: dict, weeks: np.ndarray, kind: str, version: str, name: str) -> list[dict]:
    """Holm, false discovery rate and Romano-Wolf over every BOTH row with enough bets: one family per universe, part 1's rows included when part 2 runs."""
    fam = [{"strategy": rows[i]["strategy"], "model": rows[i]["model"], "p": rows[i][kind + "p"], "weekly": v} for i, v in series.items()]
    first = CACHE / "bets" / f"{version.removesuffix('p2')}_{name}_{kind or 'judged_'}series.npz"
    if version.endswith("p2"):
        z = np.load(first, allow_pickle=False)
        assert (z["weeks"] == weeks).all()
        fam += [{"strategy": a, "model": b, "p": float(p), "weekly": v} for a, b, p, v in zip(z["strategy"], z["model"], z["p"], z["weekly"])]
    if not fam:
        return []
    np.savez(CACHE / "bets" / f"{version}_{name}_{kind or 'judged_'}series.npz", weeks=weeks, strategy=np.array([f["strategy"] for f in fam]), model=np.array([f["model"] for f in fam]),
             p=np.array([f["p"] for f in fam], float), weekly=np.stack([f["weekly"] for f in fam]))
    p = {k: f["p"] for k, f in enumerate(fam)}
    h, q, rw = C.holm(p), C.bh(p), LT.stepdown(np.stack([f["weekly"] for f in fam])[:, None, :], draws=20_000)
    return [{"strategy": f["strategy"], "model": f["model"], "seasons": "all" if kind else "judged", "p": f["p"], "p_holm": h[k], "p_fdr": q[k], "p_romano_wolf": float(rw[k])} for k, f in enumerate(fam)]


def run(version: str, name: str, rehearsal: bool = False) -> None:
    global OUT
    lock = "rehearsal" if rehearsal else check(version)
    if rehearsal:
        OUT = Path("/tmp/edge_rehearsal")
        Universe.results = made_up
    if not rehearsal and (OUT / f"{version}_{name}_summary.json").exists():
        raise SystemExit("REFUSED: this universe was already run under this lock")
    u = Universe(name, version.endswith("p2"))
    y, runs = u.results(), 200
    before = None
    if name.startswith("2026"):
        prior = Universe("old" + name.removeprefix("2026").replace("_early", ""), u.part2)
        before = calibration(prior, prior.results())[1]["table"]
        del prior
    cal, extra = calibration(u, y, before)
    rng = np.random.default_rng(20261223)
    draw = {k: rng.random(runs) for k in sorted({(g, p, m if u.games else "") for g, p, m in zip(u.o["game_id"], u.o["player_id"], u.o["market"])})}
    u01 = {(g, p, m): draw[(g, p, m if u.games else "")] for g, p, m in set(zip(u.o["game_id"], u.o["player_id"], u.o["market"]))}
    rows, breaks, liked, keep = [], [], [], []
    series, lucky = {"": {}, "all_": {}}, {"": [], "all_": []}
    weeks = np.unique((u.o["season"] * 100 + u.o["week"]).to_numpy())
    a, z = JUDGED.get(name.removesuffix("+x"), (2000, 2100))
    judged = pl.col("season").is_between(a, z)
    report = lambda x, **k: C.summary(x.with_columns(pl.col("edge_used").alias("edge"), pl.col("books_used").alias("n_ind")), **k)  # noqa: E731

    def book(s, n, g, picked):
        full = finish(u, picked, y)
        b = full.filter(judged)
        r = {"strategy": s, "model": n, "group": g, "model_note": NOT_INDEPENDENT.get(n.removesuffix(BLEND), "") + ("; blended with the market price" if n.endswith(BLEND) else ""), **report(b), "label": C.label(b)}
        r.update({"all_" + k: v for k, v in report(full).items() if k in ("bets", "wins", "losses", "pushes", "units", "roi", "lo", "hi", "p", "weeks")}, all_label=C.label(full))
        live = b.filter(pl.col("result") != "void")
        if live.height:
            prof, wk = live["profit"].to_numpy(), (live["season"] * 100 + live["week"]).to_numpy()
            r["roi_without_5_best"] = float(np.sort(prof)[:-5].sum() / max(len(prof) - 5, 1)) if len(prof) > 5 else None
            by = live.group_by("market").agg(pl.col("profit").sum().alias("u"), pl.len()).sort("u")
            r["best_market"], r["units_without_best_market"] = by["market"][-1], float(prof.sum() - by["u"][-1])
            by = live.group_by("season").agg(pl.col("profit").sum().alias("u"), pl.len()).sort("u")
            r["best_season"], r["units_without_best_season"], r["seasons_up"], r["seasons"] = int(by["season"][-1]), float(prof.sum() - by["u"][-1]), int((by["u"] > 0).sum()), by.height
            by = live.group_by("player_id" if not u.games else "game_id").agg(pl.col("profit").sum().alias("u")).sort("u")
            r["units_without_best_player"] = float(prof.sum() - by["u"][-1])
            if "clv" in live.columns:
                c = live.drop_nulls("clv")
                r["clv_bets"] = c.height
                if c.height:
                    t = C.cluster_t(c["clv"].to_numpy(), (c["season"] * 100 + c["week"]).to_numpy())
                    r.update({"clv": t["roi"], "clv_lo": t["lo"], "clv_hi": t["hi"]})
        rows.append(r)
        if g == "BOTH":
            every = full.filter(pl.col("result") != "void")
            for kind, x in (("", live), ("all_", every)):
                if r.get(kind + "bets", 0) >= C.MIN_BETS and r[kind + "weeks"] >= C.MIN_WEEKS:
                    w = (x["season"] * 100 + x["week"]).to_numpy()
                    series[kind][len(rows) - 1] = np.bincount(np.searchsorted(weeks, w), weights=x["profit"].to_numpy(), minlength=len(weeks))
                    lucky[kind].append(C.promising_many(simulate(x, runs, u01), w, x["market"].to_numpy(), x["season"].to_numpy()))
        if s in BLEND_RULES or (s, n) in HEAD:
            for what, key in splits(full).items():
                f = full if what == "season" else b
                key = key if what == "season" else key.filter(full.select(judged)[:, 0])
                for v in sorted(key.unique()):
                    x = f.filter(key == v)
                    breaks.append({"strategy": s, "model": n, "group": g, "split": what, "value": v, **report(x, boot=False), "label": C.label(x)})
            keep.append(full.select(pl.lit(s).alias("strategy"), pl.lit(n).alias("model"), pl.lit(g).alias("group"), *C.PROP, "line", "venue", "side", "be", *FAIR4, "edge", "edge_used", "books_used",
                                    pl.col("p").cast(pl.Float64), "y", "result", "profit"))
        if g == "PRICE ONLY" and n == "-" and live.height:
            for m in u.names:
                p = u.p[m][live["row"].to_numpy()]
                ok = np.isfinite(p)
                if ok.any():
                    liked.append({"strategy": s, "model": m, **C.contrast(prof[ok], (p > live["be"].to_numpy())[ok], wk[ok])})
    HEAD = {(x["strategy"], x["model"]) for x in headlines() if x["universe"] == name}
    for s, n, g, b in bets(u):
        book(s, n, g, b)
    main = len(rows)
    single, new = u.names, blend(u, extra["weights"])
    u.names = new
    for s, n, g, b in bets(u, BLEND_RULES):
        if n != "-":
            book(s, n, g, b)
    # the headline rows again, on a stricter footing
    strict, books = [], pl.col("n_ind" if u.edge == "edge" else "nx")
    tests = [("two or more other books", books >= 2), ("three or more other books", books >= 3)]
    if "minutes_ahead" in u.o.columns and u.o["minutes_ahead"].is_not_null().any():
        tests.append(("priced in the last 90 minutes", pl.col("minutes_ahead") <= 90))
    for s, n in sorted(HEAD):
        if n in single + new:
            d = u.view(n).with_row_index("row").filter(u.strategies[s], pl.col("p").is_not_null())
            for what, cond in tests:
                for g in ("BOTH", "PRICE ONLY"):
                    x = finish(u, C.pick(d.filter(cond), g, edge=u.edge), y).filter(judged)
                    strict.append({"strategy": s, "model": n, "group": g, "only": what, **report(x), "label": C.label(x)})
    u.names = single
    fixed = [x for kind in ("", "all_") for x in corrections(rows, series[kind], weeks, kind, version, name)]
    at = {(x["strategy"], x["model"], x["seasons"]): x for x in fixed}
    for i, r in enumerate(rows):
        for kind, tag in (("", "judged"), ("all_", "all")):
            if i in series[kind]:
                r.update({kind + k: at[(r["strategy"], r["model"], tag)][k] for k in ("p_holm", "p_fdr", "p_romano_wolf")})
    luck = {}
    for kind, tag in (("", ""), ("all_", "all_seasons_")):
        ids, many = list(series[kind]), np.sum(lucky[kind], 0) if lucky[kind] else np.zeros(runs)
        seen = sum(rows[i][kind + "label"] == "Promising" for i in ids)
        luck.update({tag + "tested_both_rows": len(ids), tag + "promising": seen, tag + "promising_by_luck_mean": float(many.mean()), tag + "promising_by_luck_95": float(np.quantile(many, 0.95)),
                     tag + "share_of_lucky_runs_with_as_many": float((many >= seen).mean())})
    grid = []
    for s in [r for r in BLEND_RULES if r in u.strategies]:
        for n in u.names:
            d = u.view(n).filter(u.strategies[s], pl.col("p").is_not_null(), judged)
            for a, z in GRID:
                b2 = finish(u, C.pick(d, "BOTH", a, z, u.edge), y)
                grid.append({"strategy": s, "model": n, "price_above": a, "model_above": z, **report(b2, boot=False), "label": C.label(b2)})
            b2 = finish(u, C.pick(d.filter(books >= 2), "BOTH", edge=u.edge), y)
            grid.append({"strategy": s + ", two or more other books", "model": n, "price_above": 0.0, "model_above": 0.0, **report(b2, boot=False), "label": C.label(b2)})
    OUT.mkdir(parents=True, exist_ok=True)
    w = lambda r, x: pl.DataFrame(r, infer_schema_length=None).write_csv(OUT / f"{version}_{name}_{x}.csv", float_precision=6)  # noqa: E731
    w(rows, "results"), w(breaks, "breakdown"), w(grid, "grid"), w(liked, "contrast"), w(cal, "calibration"), w(strict, "strict"), w(fixed, "corrections")
    w([{"model": k[0], "season": k[1], "level": float(v[0]), "weight": float(v[1])} for k, v in extra["weights"].items()], "weights")
    pl.concat(keep, how="vertical_relaxed").write_parquet((OUT if rehearsal else CACHE / "bets") / f"{version}_{name}.parquet")
    info = {"version": version, "universe": name, "lock_sha256": lock, "rows": len(rows), "rows_before_blends": main, "judged_seasons": [a0 for a0 in sorted(u.o.filter(judged)["season"].unique())], **luck, "runs": runs,
            "finished": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
    (OUT / f"{version}_{name}_summary.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info))


# ------------------------------------------------------------------------------------------------ counting and locking

def headlines() -> list[dict]:
    """The one row that speaks for each strategy of the inventory, chosen before any result (docs/edge_audit/headline_rows.psv)."""
    f = DOC / "headline_rows.psv"
    if not f.exists():
        return []
    a, *r = [x.split("|") for x in f.read_text().splitlines()]
    return [dict(zip(a, x, strict=True)) for x in r]


def headline(version: str) -> None:
    """One table of the headline rows with their labels, and Holm over those with enough bets: the second, smaller family of tests."""
    out = []
    for h in headlines():
        for v in ([version.removesuffix("p2")] + ([version] if version.endswith("p2") else [])):
            f = OUT / f"{v}_{h['universe']}_results.csv"
            if f.exists():
                d = pl.read_csv(f, infer_schema_length=None).filter(pl.col("strategy") == h["strategy"], pl.col("group") == "BOTH", pl.col("model") == h["model"])
                out += [{"id": h["id"], "rank": int(h["rank"]), "universe": h["universe"], **r} for r in d.iter_rows(named=True)]
    p = {i: r["p"] for i, r in enumerate(out) if r["label"] != C.CANT}
    for i, v in C.holm(p).items():
        out[i]["p_holm_headline"] = v
    pl.DataFrame(out, infer_schema_length=None).write_csv(OUT / f"{version}_headline.csv", float_precision=6)
    print(len(out), "headline rows;", len(p), "with enough bets")


def count(name: str, part2: bool = False) -> None:
    u = Universe(name, part2)
    rows = []
    for s, n, g, b in bets(u):
        j = b.filter(pl.col("season").is_between(*JUDGED.get(name.removesuffix("+x"), (2000, 2100))))
        rows.append({"strategy": s, "model": n, "group": g, "bets": j.height, "weeks": j.select(pl.struct("season", "week").n_unique()).item(), "all_bets": b.height, "all_weeks": b.select(pl.struct("season", "week").n_unique()).item(),
                     "price_edge": b[u.edge].mean(), "break_even": b["be"].mean()})
    d = pl.DataFrame(rows, infer_schema_length=None)
    OUT.mkdir(parents=True, exist_ok=True)
    d.write_csv(OUT / f"counts_{'p2_' if part2 else ''}{name}.csv", float_precision=5)
    e = d.filter(pl.col("group") == "BOTH")
    print(name, "| models", len(u.names), "| strategies", len(u.strategies), "| rows", d.height, "| BOTH rows with enough bets", e.filter(pl.col("bets") >= C.MIN_BETS, pl.col("weeks") >= C.MIN_WEEKS).height, "or, all seasons,", e.filter(pl.col("all_bets") >= C.MIN_BETS, pl.col("all_weeks") >= C.MIN_WEEKS).height, "of", e.height)
    if not part2:
        have = set(zip(d["strategy"], d["model"]))
        print("  headline rows not here yet:", [(h["id"], h["model"]) for h in headlines() if h["universe"] == name and (h["strategy"], h["model"]) not in have])


PART1_CODE = ("run", "game_ridge", "games", "frame", "quotes", "game_quotes", "game_frame", "chances", "sims", "maker")


def fingerprint(part2: bool = False) -> dict:
    """SHA-256 of the rules, the code and every input. Part 2 has its own list: the slow models' code and chances; part 1's list must still match too."""
    if part2:
        files = [ROOT / "scripts" / f"edge_{x}.py" for x in ("slow", "game_models")] + sorted(CACHE.glob("chances_*_part2.parquet"))
        return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    files = [DOC / x for x in ("methodology_v1.md", "headline_rows.psv", "strategy_inventory.psv", "model_inventory.psv")]
    files += [ROOT / "src/nflbet" / x for x in ("audit/core.py", "audit/shape.py", "quant/line_test.py", "gamesim/mix_live.py", "ats/batch5.py")] + [ROOT / "scripts" / f"edge_{x}.py" for x in PART1_CODE]
    files += [f for f in sorted(CACHE.glob("*.parquet")) if not f.stem.endswith("_part2") and f.stem.startswith(("offers_", "chances_", "quotes", "game_quotes", "game_models", "game_ratings"))]
    files += [Path("/tmp/gm/schedules.parquet")]
    out = {str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    import edge_frame as EF
    y = EF.stats([2023, 2024, 2025, 2026]).select("player_id", "game_id", *sorted({c for v in EF.COLS.values() for c in v})).sort("game_id", "player_id")
    out["player results, 2023-2026"] = hashlib.sha256(y.write_csv().encode()).hexdigest()
    return out


def write_lock(version: str) -> None:
    f, p2 = DOC / f"lock_{version}.json", version.endswith("p2")
    if f.exists():
        raise SystemExit(f"{f} exists: a correction needs a new version")
    if p2:
        check(version.removesuffix("p2"))
    tag = "counts_p2_" if p2 else "counts_"
    counts = {n: pl.read_csv(OUT / f"{tag}{n}.csv") for n in UNIVERSES if (OUT / f"{tag}{n}.csv").exists()}
    info = {"version": version, "locked_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "universes": {n: {"models": d.filter(pl.col("model") != "-")["model"].n_unique(), "strategies": d["strategy"].n_unique(), "rows": d.height, "both_rows": d.filter(pl.col("group") == "BOTH").height} for n, d in counts.items()},
            "thresholds": {"price_edge_above": 0.0, "model_edge_above": 0.0, "grid": GRID, "min_bets": C.MIN_BETS, "min_weeks": C.MIN_WEEKS, "judged_seasons": JUDGED}, "sha256": fingerprint(p2)}
    f.write_text(json.dumps(info, indent=1) + "\n")
    print(f, hashlib.sha256(f.read_bytes()).hexdigest())


def check(version: str) -> str:
    f, p2 = DOC / f"lock_{version}.json", version.endswith("p2")
    if p2:
        check(version.removesuffix("p2"))
    want, now = json.loads(f.read_text())["sha256"], fingerprint(p2)
    bad = sorted(k for k in {*want, *now} if want.get(k) != now.get(k))
    if bad:
        raise SystemExit(f"REFUSED: changed since the lock: {bad}")
    return hashlib.sha256(f.read_bytes()).hexdigest()


if __name__ == "__main__":
    a = sys.argv[1:]
    {"count": lambda: count(a[-1], a[1] == "p2"), "rehearse": lambda: run("rehearsal" + "p2" * (a[1] == "p2"), a[-1], True), "lock": lambda: write_lock(a[1]), "run": lambda: run(a[1], a[2]), "headline": lambda: headline(a[1])}[a[0]]()
