"""Weather terms on the simulator's Part A loss (docs/gamesim_weather_preregistration.md, with Amendments 1 and 2). Modes:
  sourcecheck <cache dir>   Open-Meteo vs nflverse wind and temperature, 2017-2021 (non-outcome); writes data/backtests/gamesim_weather_source.json
  explore <cache dir>       seasons 2017-2021: fit and freeze coefficients for every arm, minimum detectable change, planted-effect check;
                            writes data/backtests/gamesim_weather_explore.json
  confirm <cache dir>       2022-2025 weeks 2-18, once, with the frozen coefficients, plus 2026 weeks 2-12 (descriptive); refuses to run if its
                            output exists; writes ..._confirm.json
Usage: PYTHONPATH=src python scripts/gamesim_weather.py sourcecheck|explore|confirm <cache dir>
Needs data/weather/game_temp.csv (scripts/fetch/game_temp.py, run in Actions)."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import teams as TM, weather_test as WT

BT = config.ROOT / "data" / "backtests"
EXPLORE, CONFIRM = [2017, 2018, 2019, 2020, 2021], [2022, 2023, 2024, 2025]
TAIL1 = 0.05 / 2 / 2          # first Holm step in the family of 2 primary verdicts, two-sided
REPS = 4000
FORMS = {"B1": "none", "W1": "F1", "W2": "F2", "W1w": "F1w", "W1t": "F1t", "W1i": "F1i"}


def schedule(d):
    return pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG").select(
        "game_id", "season", "week", "roof", "location", "temp", "wind")


def om_obs():
    return pl.read_csv(config.ROOT / "data" / "weather" / "game_temp.csv").select("game_id", "temp_f", "wind_kn")


def nfl_obs(sched):
    return sched.filter(pl.col("temp").is_not_null(), pl.col("wind").is_not_null()).select(
        "game_id", pl.col("temp").cast(pl.Float64).alias("temp_f"), (pl.col("wind") / WT.KN_TO_MPH).alias("wind_kn"))


def load_stats(d, last):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    T = json.loads((BT / "gamesim_league.json").read_text())
    k = json.loads((BT / "gamesim_constants.json").read_text())
    gs = TM.game_stats(pbp, T)
    return gs.filter((pl.col("season") < 2026) | (pl.col("week") <= 12)), k["league"]


def mask_of(T, seasons, weeks=(2, 18)):
    return (T["season"].is_in(list(seasons)) & (T["week"] >= weeks[0]) & (T["week"] <= weeks[1])).to_numpy()


def sourcecheck(d):
    sched = schedule(d).filter(pl.col("season").is_in(EXPLORE), pl.col("roof").is_in(list(WT.OUTDOOR)))
    j = sched.join(om_obs().rename({"temp_f": "om_t", "wind_kn": "om_w"}), on="game_id").join(
        nfl_obs(sched).rename({"temp_f": "nf_t", "wind_kn": "nf_w"}), on="game_id")
    out = {"n": j.height}
    for name, a, b in (("wind_kn", "om_w", "nf_w"), ("temp_f", "om_t", "nf_t")):
        x, y = j[b].to_numpy(), j[a].to_numpy()
        slope = float(np.polyfit(x, y, 1)[0])
        out[name] = {"correlation": float(np.corrcoef(x, y)[0, 1]), "mean_diff_openmeteo_minus_nflverse": float((y - x).mean()), "slope_of_openmeteo_on_nflverse": slope}
    (BT / "gamesim_weather_source.json").write_text(json.dumps(out, indent=1))
    print(out)


def build(gs, lg, W, fac=None):
    fac = TM.factors(gs, lg, 8.0, 8.0, 0.7) if fac is None else fac
    return WT.attach_weather(WT.base_table(gs, fac, lg), W)


def excluded_counts(d, W, seasons):
    s = schedule(d).filter(pl.col("season").is_in(seasons))
    return {"games": s.height, "in_sample": s.join(W, on="game_id").height}


def explore(d):
    out_f = BT / "gamesim_weather_explore.json"
    gs, lg = load_stats(d, 2021)
    sched = schedule(d)
    W = WT.weather_table(sched, om_obs())
    Wn = WT.weather_table(sched, nfl_obs(sched))
    res = {"coefs": {}}
    fac_std = TM.factors(gs, lg, 8.0, 8.0, 0.7)
    T = build(gs, lg, W, fac_std)
    m = mask_of(T, EXPLORE)
    res["coefs"]["std"] = {a: WT.fit_arm(T, f, m) for a, f in FORMS.items()}
    # S-nflverse: same arms on the games where nflverse has both values
    Tn = WT.attach_weather(WT.base_table(gs, fac_std, lg), Wn)
    mn = mask_of(Tn, EXPLORE)
    res["coefs"]["nflverse"] = {a: WT.fit_arm(Tn, FORMS[a], mn) for a in ("B1", "W1", "W2")}
    # Part A settings as the base
    fac_a4 = TM.factors_by_target(gs, lg, TM.part_a_settings())
    Ta = WT.attach_weather(WT.base_table(gs, fac_a4, lg), W)
    ma = mask_of(Ta, EXPLORE)
    res["coefs"]["A4"] = {a: WT.fit_arm(Ta, FORMS[a], ma) for a in ("B1", "W1", "W2")}
    # W1h: history adjusted with the W1 coefficients, factors rebuilt, refit (Amendment 1 item 3 and Amendment 2)
    gs_adj = WT.adjust_history(gs, W, res["coefs"]["std"]["W1"], "F1")
    fac_adj = TM.factors(gs_adj, lg, 8.0, 8.0, 0.7)
    Th = WT.attach_weather(WT.base_table(gs, fac_adj, lg), W)
    res["coefs"]["adj"] = {"W1h": WT.fit_arm(Th, "F1", mask_of(Th, EXPLORE)), "B1": WT.fit_arm(Th, "none", mask_of(Th, EXPLORE))}
    # in-sample descriptive intervals and power
    base = WT.arm_losses(T, "none", res["coefs"]["std"]["B1"])
    desc = {}
    for a in ("W1", "W2"):
        L = WT.arm_losses(T, FORMS[a], res["coefs"]["std"][a])
        desc[a] = WT.cluster_boot(L, base, EXPLORE, TAIL1, reps=REPS)
    res["explore_in_sample_vs_B1"] = desc
    n_ex = desc["W1"]["n_clusters"]
    n_cf = len(CONFIRM) * 17
    mde = {}
    for a, r in desc.items():
        from statistics import NormalDist
        se = (r["interval"][1] - r["interval"][0]) / (2 * NormalDist().inv_cdf(1 - TAIL1))
        mde[a] = {"se_explore": se, "min_detectable_pct_change_80pct": WT.min_detectable(se, n_ex, n_cf, TAIL1)}
    res["power"] = {"explore_clusters": n_ex, "confirm_clusters": n_cf, "mde": mde, "planted": planted_power(T)}
    res["sample"] = {"explore": excluded_counts(d, W, EXPLORE), "explore_nflverse": excluded_counts(d, Wn, EXPLORE)}
    if (BT / "gamesim_weather_confirm.json").exists():
        sys.exit("the confirm run is spent; the explore file is frozen")
    out_f.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("explore_in_sample_vs_B1", "power", "sample")}, indent=1)[:6000])


def planted_power(T, sizes=(0.01, 0.02, 0.05), reps=200, seed=11):
    """Outcomes simulated from the baseline with a planted effect per 10 kn wind and per 10 F below 60 F on all four targets; fit on the first
    half of the explore seasons, score on the second half; share of repetitions that pass P1 (p <= 0.025 and mean < 0)."""
    rng = np.random.default_rng(seed)
    T = T.filter(pl.Series(mask_of(T, EXPLORE)))
    out_ = T["indoor"].to_numpy() == 0
    x = np.where(out_, T["wind_kn"].to_numpy() / 10.0 + np.maximum(0.0, 60.0 - T["temp_f"].to_numpy()) / 10.0, 0.0)
    fit_rows = T["season"].is_in([2017, 2018, 2019]).to_numpy()
    sig2 = {t: float(np.nansum(T["n_" + t].to_numpy() * (T["y_" + t].to_numpy() - T["b_" + t].to_numpy()) ** 2) / T["n_" + t].to_numpy().sum())
            for t in WT.MOD if not WT.is_rate(t)}
    res = {}
    for dlt in sizes:
        passes = 0
        for _ in range(reps):
            cols = {c: T[c] for c in ("season", "week", "game_id", "team", "indoor", "wind_kn", "temp_f")}
            for t in WT.MOD:
                n, b = T["n_" + t].to_numpy(), T["b_" + t].to_numpy()
                eta = dlt * x * (-1.0)
                if WT.is_rate(t):
                    y = rng.binomial(n.astype(int), 1 / (1 + np.exp(-(b + eta)))).astype(float)
                else:
                    y = b + eta + rng.normal(0, 1, len(n)) * np.sqrt(sig2[t] / np.maximum(n, 1))
                cols.update({"n_" + t: n, "y_" + t: y, "b_" + t: b})
            S = pl.DataFrame(cols)
            c0 = WT.fit_arm(S, "none", fit_rows)
            c1 = WT.fit_arm(S, "F1", fit_rows)
            te = S.filter(pl.Series(~fit_rows))
            r = WT.cluster_boot(WT.arm_losses(te, "F1", c1), WT.arm_losses(te, "none", c0), [2020, 2021], 0.0125, reps=1000, seed=7)
            passes += (r["p"] <= 0.025) and r["mean"] < 0
        res[str(dlt)] = passes / reps
        print("planted", dlt, passes / reps, flush=True)
    return res


def confirm(d):
    out_f = BT / "gamesim_weather_confirm.json"
    if out_f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_weather_preregistration.md)")
    C = json.loads((BT / "gamesim_weather_explore.json").read_text())["coefs"]
    gs, lg = load_stats(d, 2026)
    sched = schedule(d)
    W = WT.weather_table(sched, om_obs())
    Wn = WT.weather_table(sched, nfl_obs(sched))
    fac_std = TM.factors(gs, lg, 8.0, 8.0, 0.7)
    T = build(gs, lg, W, fac_std)
    Tn = WT.attach_weather(WT.base_table(gs, fac_std, lg), Wn)
    Ta = build(gs, lg, W, TM.factors_by_target(gs, lg, TM.part_a_settings()))
    # history-adjusted factors use the frozen W1 coefficients only for the adjustment (refit coefficients are in C["adj"])
    gs_adj = WT.adjust_history(gs, W, C["std"]["W1"], "F1")
    Th = build(gs, lg, W, TM.factors(gs_adj, lg, 8.0, 8.0, 0.7))

    def cmp(Tx, coefs, arm, ref="B1", seasons=CONFIRM, weeks=(2, 18), ref_T=None, ref_coefs=None):
        a = WT.arm_losses(Tx, FORMS.get(arm, "F1"), coefs[arm])
        rT = Tx if ref_T is None else ref_T
        rc = coefs if ref_coefs is None else ref_coefs
        b = WT.arm_losses(rT, None, None) if ref == "B0" else WT.arm_losses(rT, "none", rc["B1"])
        return WT.cluster_boot(a, b, seasons, TAIL1, weeks=weeks, reps=REPS)

    res = {"primary": {"P1_W1_vs_B1": cmp(T, C["std"], "W1"), "P2_W2_vs_B1": cmp(T, C["std"], "W2")}}
    res["holm"] = WT.holm_verdicts({"P1": res["primary"]["P1_W1_vs_B1"], "P2": res["primary"]["P2_W2_vs_B1"]})
    D = {}
    D["W1_vs_B0"], D["W2_vs_B0"] = cmp(T, C["std"], "W1", "B0"), cmp(T, C["std"], "W2", "B0")
    D["B1_vs_B0"] = cmp(T, C["std"], "B1", "B0")
    for a in ("W1w", "W1t", "W1i"):
        D[a + "_vs_B1"] = cmp(T, C["std"], a)
    for s in CONFIRM:
        D[f"W1_vs_B1_{s}"] = cmp(T, C["std"], "W1", seasons=[s])
        D[f"W2_vs_B1_{s}"] = cmp(T, C["std"], "W2", seasons=[s])
    for a in ("W1", "W2"):
        D[f"A4base_{a}_vs_B1"] = cmp(Ta, C["A4"], a)
        D[f"nflverse_{a}_vs_B1"] = cmp(Tn, C["nflverse"], a)
    D["W1h_vs_B1(unadjusted)"] = WT.cluster_boot(WT.arm_losses(Th, "F1", C["adj"]["W1h"]), WT.arm_losses(T, "none", C["std"]["B1"]), CONFIRM, TAIL1, reps=REPS)
    D["desc2026_wk2_12_W1_vs_B1"] = cmp(T, C["std"], "W1", seasons=[2026], weeks=(2, 12))
    D["desc2026_wk2_12_W2_vs_B1"] = cmp(T, C["std"], "W2", seasons=[2026], weeks=(2, 12))
    res["descriptive"] = D
    res["sample"] = {"confirm": excluded_counts(d, W, CONFIRM), "confirm_nflverse": excluded_counts(d, Wn, CONFIRM)}
    out_f.write_text(json.dumps({"coefs": C, **res, "holm_tail_first_step": TAIL1}, indent=1))
    print(json.dumps({"primary": {k: (v["mean"], v["interval"], v["p"]) for k, v in res["primary"].items()}, "holm": res["holm"]}, indent=1))


if __name__ == "__main__":
    {"sourcecheck": sourcecheck, "explore": explore, "confirm": confirm}[sys.argv[1]](sys.argv[2])
