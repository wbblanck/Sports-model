"""Way 2 of docs/props_coverage_preregistration.md: the models that can take new inputs, fitted again with the coverage columns. No price is read.

  python scripts/props_coverage_refit.py <mh|h35|b11|b12|bg|rp|cb> <without|with|shuffled> [market ...]

mh needs xgboost 3.4.1 (PYTHONPATH=/tmp/xgb341:src:scripts), h35 needs 3.5.0; run the engines with OMP_NUM_THREADS=1.
Each model's chances at the edge audit's 2024-2025 lines go to data/cache/coverage_refit/<arm>__<model>__<market>.parquet."""
from __future__ import annotations

import os
import pickle
import subprocess
import sys

STAGE, ARM = sys.argv[1], sys.argv[2]
FIT_ONLY = "--fit" in sys.argv
os.environ["ENGINE_B_VERSION"] = "B-1.1" if FIT_ONLY else "B-1.2"          # before the engine is imported

import numpy as np  # noqa: E402
import polars as pl  # noqa: E402

import coverage_inputs as CI  # noqa: E402
import props_coverage as PC  # noqa: E402

MARKETS = [a for a in sys.argv[3:] if a != "--fit"] or list(PC.MARKETS)
PARAMS = PC.REFIT / f"b11_{ARM}.pkl"


def keep(model: str, market: str, d: pl.DataFrame) -> None:
    d = d.filter(pl.col("game_id").str.slice(0, 4).is_in(["2024", "2025"])).select(*PC.K, "line", "p").sort(*PC.K, "line")
    assert d.height and d["p"].is_between(0, 1).all()
    d.write_parquet(PC.REFIT / f"{ARM}__{model}__{market}.parquet")
    print(ARM, model, market, d.height, flush=True)


def save(name, parts) -> None:
    d = pl.concat(parts)
    for (model, market), g in d.group_by(["model", "market"], maintain_order=True):
        if market in MARKETS:
            keep(model, market, g)


def steady_scaler() -> None:
    """A column that never changes in the training seasons gets scale 1, as scikit-learn intends. Its own check depends on how the table lies in
    memory: with ten more columns one such column got a scale of 1e-16 and the 2023 ridge forecasts of receptions came out in the billions."""
    import sklearn.preprocessing as SP

    class Steady(SP.StandardScaler):
        def partial_fit(self, *a, **k):
            super().partial_fit(*a, **k)
            self.scale_ = np.where(self.scale_ < 1e-9, 1.0, self.scale_)
            return self

    SP.StandardScaler = Steady


def market_hawk() -> None:
    steady_scaler()
    import edge_chances as EC
    A, L, E1, AM = EC.setup("old")
    import props_newinputs_fast as PF
    import xgboost
    assert xgboost.__version__ == ("3.4.1" if STAGE == "mh" else "3.5.0"), xgboost.__version__
    frame = pl.read_parquet(EC.HERE / "frame.parquet").filter(pl.col("season") <= 2025)
    A.frame, PF.KEEP = (lambda: frame), {}
    for m in MARKETS:
        (PF.mh if STAGE == "mh" else PF.h35)(m, ARM)
        keys, preds = PF.KEEP[m]
        d, y = E1.rows_of(frame, m)
        assert d.select(PC.K).equals(keys.select(PC.K))
        season = d["season"].to_numpy()
        for n, v in preds.items():
            if n in ("elo_v1", "kalman_gs_v1"):
                continue
            parts = []
            for s in (2024, 2025):
                past, now = (season >= 2019) & (season < s), season == s
                k = d.filter(pl.Series(now))
                parts.append(A.scored(n, m, k, AM.score(m, AM.fit_wrapper(m, v[past], y[past]), v[now], A.truth(m, k))))
            keep(n, m, pl.concat(parts))


def engines() -> None:
    import engine_b_tune as T
    from nflbet.engine.challenger import model as M
    if FIT_ONLY:                                                       # B-1.1 is fitted on its own table and asked on the live list
        PARAMS.write_bytes(pickle.dumps(M.fit_tails(M.fit(T.load(T.FIT)), T.load((2022, 2023)))))
        return
    import edge_chances as EC
    import engine_b_events_explore as EV
    A, L, E1, AM = EC.setup("old")
    A.TEST = L.SEASONS = (2024, 2025)
    A.save = save
    if STAGE in ("rp", "cb"):
        L.MARKETS = tuple(MARKETS)
        L.stage_arms("R-props-1" if STAGE == "rp" else "CatBoost")
        return
    if STAGE == "b11":
        subprocess.run([sys.executable, "-W", "ignore", *sys.argv, "--fit"], check=True)
        P = {**pickle.loads(PARAMS.read_bytes()), "list_share": True}
        save("b11", L.joint_runs(P, EV.load_params("B-1.1")["rho"], T.load(A.TEST), "Engine B-1.1", None))
        return
    fit, tune, test, name = T.load(T.FIT), T.load((2022, 2023)), T.load(A.TEST), "Engine B-1.2"
    if STAGE == "bg":
        import engine_bg_events_explore as BG
        fc = pl.read_csv(EC.HERE / "game_ridge_v2_forecasts_2018_2026.csv")
        BG.with_game_columns()
        fit, tune, test, name = *(BG.attach(f, fc) for f in (fit, tune, test)), "Engine B-1.2 + game forecasts"
    P = M.fit_tails(M.fit(fit), tune)
    save(STAGE, L.joint_runs(P, EV.load_params("B-1.2")["rho"], test, name, None))


if __name__ == "__main__":
    PC.REFIT.mkdir(parents=True, exist_ok=True)
    if ARM != "without":
        x = PC.inputs()
        CI.patch(x if ARM == "with" else CI.shuffled(x, 0))
    market_hawk() if STAGE in ("mh", "h35") else engines()
    print("DONE", flush=True)
