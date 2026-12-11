"""T-props-2 inputs (docs/props_tabpfn_b12_preregistration.md): TabPFN reads Engine B-1.2's matrix, with the list share built on the
whole team-game before any row is dropped, on the B-1.2 sample (eligible, played, listed) from week 2 on."""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.engine import baselines as BL
from nflbet.engine.challenger import design as D, model as M

FIRST_WEEK = 2


def sample_mask(frame: pl.DataFrame, market: str) -> np.ndarray:
    """B-1.2's sample (`model.sample`: eligible, played, on the list) and week >= 2 (week 1 is skipped everywhere)."""
    return M.sample(frame, market, True) & (frame["week"].to_numpy() >= FIRST_WEEK)


def prep(frame: pl.DataFrame, market: str):
    """(rows, X, y) of the market's T-props-2 sample: B-1.2's `design.matrix` (route share off, list share on)."""
    ycol = BL.MARKETS[market][0]
    rows = frame.filter(pl.Series(sample_mask(frame, market)))
    X, _ = D.matrix(rows, M.VOLUME[market], False, True)
    return rows, X, rows[ycol].to_numpy().astype(float)


def share_from_list_only(frame: pl.DataFrame) -> pl.DataFrame:
    """Independent rebuild of list_share_<volume> per row from list membership, eligibility and earlier-games volume only:
    the `played` column is never read. Used by the leak check; must equal `design.list_share`."""
    out = {}
    for vol, market in D.LIST_MARKET.items():
        elig = BL.eligible(frame, market).to_numpy()
        listed = frame["listed"].to_numpy().astype(bool)
        own = np.where(listed & elig, frame[f"p_{vol}_w8"].to_numpy().astype(float), 0.0)
        key = (frame["game_id"] + "|" + frame["team"]).to_list()
        tot: dict = {}
        for k, v in zip(key, own):
            tot[k] = tot.get(k, 0.0) + v
        team = frame[f"o_{D.TEAM[vol]}_w8"].to_numpy().astype(float) / np.maximum(frame["o_n_w8"].to_numpy(), 1) * 8
        t = np.array([tot[k] for k in key])
        out[vol] = np.where(team > 0, t / np.maximum(team, 1e-9), np.nan)
    return pl.DataFrame({f"list_share_{v}": a for v, a in out.items()})
