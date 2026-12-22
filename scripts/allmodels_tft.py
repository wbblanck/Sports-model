"""tft_v1 of docs/props_all_models_preregistration.md: Market Hawk's small Temporal Fusion Transformer over a player's last
16 games. GRN, VSN and the encoder follow market-hawk scripts/experiments/tweaks/tft.py (branch claude/project-thread-v7u3gy,
d548fcd) with the same settings (hidden 16, dropout 0.3, AdamW 2e-3 with weight decay 0.01, batches of 128, epochs chosen on
season S-1 with patience 5 and at most 40, then refit on all seasons before S; 5 seeds). Changes for a player: one past
sequence instead of the two teams', and a Poisson output for count markets instead of the median.

    PYTHONPATH=src:scripts python scripts/allmodels_tft.py <game inputs.parquet>     one file per market, season and seed
"""
from __future__ import annotations

import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import polars as pl
import torch
from torch import nn

SEQ, QS, H, DROP, SEEDS = 16, (0.1, 0.5, 0.9), 16, 0.3, 5
USAGE = ("attempts", "completions", "passing_yards", "carries", "rushing_yards", "targets", "receptions", "receiving_yards",
         "offense_pct")
PAST = ("stat", *USAGE, "tds", "home", "weeks_ago", "same_season")
TDS = ("rushing_tds", "receiving_tds", "special_teams_tds", "fumble_recovery_tds")


def sequences(history: pl.DataFrame, rows: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(rows, 16, len(PAST)) of each row's player's games strictly before that week, oldest first, right-aligned, and the
    mask of real games. history: player_id, season, week, stat, home and the usage columns, one row per game played."""
    h = history.with_columns(t=pl.col("season") * 20 + pl.col("week")).sort("player_id", "t")
    values = h.select("stat", *USAGE, "tds", "home").to_numpy().astype(np.float32)
    t, season = h["t"].to_numpy(), h["season"].to_numpy()
    where = {}
    for i, p in enumerate(h["player_id"].to_list()):
        where.setdefault(p, [i, i])[1] = i + 1
    seq = np.zeros((rows.height, SEQ, len(PAST)), np.float32)
    mask = np.zeros((rows.height, SEQ), bool)
    base = values.shape[1]
    for r, (p, s, w) in enumerate(rows.select("player_id", "season", "week").iter_rows()):
        if p not in where:
            continue
        a, b = where[p]
        now = s * 20 + w
        k = a + int(np.searchsorted(t[a:b], now, side="left"))
        j = max(a, k - SEQ)
        n = k - j
        if n == 0:
            continue
        assert t[k - 1] < now
        seq[r, SEQ - n:, :base] = values[j:k]
        seq[r, SEQ - n:, base] = now - t[j:k]
        seq[r, SEQ - n:, base + 1] = season[j:k] == s
        mask[r, SEQ - n:] = True
    return seq, mask


class GRN(nn.Module):
    def __init__(s, i, h, o=None, drop=0.1, ctx=0):
        super().__init__()
        o = o or h
        s.a, s.c, s.b = nn.Linear(i, h), (nn.Linear(ctx, h, bias=False) if ctx else None), nn.Linear(h, h)
        s.d, s.g, s.n = nn.Dropout(drop), nn.Linear(h, 2 * o), nn.LayerNorm(o)
        s.skip = nn.Linear(i, o) if i != o else nn.Identity()

    def forward(s, x, c=None):
        z = s.a(x) + (s.c(c) if c is not None else 0)
        return s.n(s.skip(x) + nn.functional.glu(s.g(s.d(s.b(nn.functional.elu(z))))))


class VSN(nn.Module):
    """Variable selection: per-variable embedding, softmax weights from a GRN."""
    def __init__(s, k, h, drop, ctx=0):
        super().__init__()
        s.w, s.b = nn.Parameter(torch.randn(k, h) * .1), nn.Parameter(torch.zeros(k, h))
        s.sel, s.out = GRN(k * h, h, k, drop, ctx), GRN(h, h, h, drop)

    def forward(s, x, c=None):
        e = x.unsqueeze(-1) * s.w + s.b
        return (s.out(e) * torch.softmax(s.sel(e.flatten(-2), c), -1).unsqueeze(-1)).sum(-2)


class TFT(nn.Module):
    def __init__(s, n_static, n_past, outputs, h=H, drop=DROP):
        super().__init__()
        s.stat = VSN(n_static, h, drop)
        s.cs, s.ch, s.cc, s.ce = (GRN(h, h, h, drop) for _ in range(4))
        s.past = VSN(n_past, h, drop, h)
        s.lstm = nn.LSTM(h, h, batch_first=True)
        s.g1, s.n1 = nn.Linear(h, 2 * h), nn.LayerNorm(h)
        s.enr = GRN(h, h, h, drop, h)
        s.att = nn.MultiheadAttention(h, 2, drop, batch_first=True)
        s.g2, s.n2, s.ff = nn.Linear(h, 2 * h), nn.LayerNorm(h), GRN(h, h, h, drop)
        s.head = nn.Sequential(GRN(2 * h, h, h, drop), nn.Linear(h, outputs))

    def forward(s, static, x, m):
        c = s.stat(static)
        length = x.shape[1]
        e = s.past(x, s.cs(c).unsqueeze(1).expand(-1, length, -1))
        o, _ = s.lstm(e, (s.ch(c)[None], s.cc(c)[None]))
        o = s.n1(e + nn.functional.glu(s.g1(o)))
        z = s.enr(o, s.ce(c).unsqueeze(1).expand(-1, length, -1))
        pad = ~m
        pad = pad & ~pad.all(1, keepdim=True)
        a, _ = s.att(z[:, -1:], z, z, key_padding_mask=pad)
        past = s.ff(s.n2(z[:, -1] + nn.functional.glu(s.g2(a[:, 0]))))
        return s.head(torch.cat([c, past], -1))


def _scale(z: np.ndarray, ref: np.ndarray) -> torch.Tensor:
    with np.errstate(invalid="ignore"):
        mu, sd = np.nanmean(ref, 0), np.nanstd(ref, 0) + 1e-6
    return torch.tensor(np.clip(np.nan_to_num((z - np.nan_to_num(mu)) / np.nan_to_num(sd, nan=1.0)), -6, 6).astype(np.float32))


def fit_predict(static, seq, mask, y, season, target: int, seed: int, count: bool, max_epochs: int = 40) -> tuple[np.ndarray, int]:
    """Forecasts for the rows of season `target` from the rows of earlier seasons; returns them and the epochs used."""
    last = int(season[season < target].max())

    def train(tr, epochs, va=None):
        torch.manual_seed(seed)
        rng = np.random.default_rng(seed)
        A, Q = _scale(static, static[tr]), _scale(seq, seq[tr].reshape(-1, seq.shape[-1]))
        M = torch.tensor(mask)
        mu, sd = (float(y[tr].mean()), float(y[tr].std()) + 1e-6)
        yt = torch.tensor((y if count else (y - mu) / sd).astype(np.float32))
        net = TFT(static.shape[1], seq.shape[-1], 1 if count else len(QS))
        if count:
            with torch.no_grad():
                net.head[-1].bias.fill_(float(np.log(mu + 1e-6)))

        def loss(ix):
            out = net(A[ix], Q[ix], M[ix])
            if count:
                f = out[:, 0].clamp(-10, 6)
                return (torch.exp(f) - yt[ix] * f).mean()
            e = yt[ix].unsqueeze(-1) - out
            q = torch.tensor(QS)
            return torch.maximum(q * e, (q - 1) * e).mean()

        opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-2)
        best, bad = (9e9, 0), 0
        for ep in range(1, epochs + 1):
            net.train()
            for b in np.array_split(rng.permutation(tr), max(1, len(tr) // 128)):
                opt.zero_grad()
                loss(b).backward()
                nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                opt.step()
            if va is not None:
                net.eval()
                with torch.no_grad():
                    v = float(loss(va))
                if v < best[0] - 1e-5:
                    best, bad = (v, ep), 0
                else:
                    bad += 1
                    if bad >= 5:
                        break
        return best[1], net, A, Q, M, mu, sd

    epochs = max(1, train(np.flatnonzero(season < last), max_epochs, np.flatnonzero(season == last))[0])
    _, net, A, Q, M, mu, sd = train(np.flatnonzero(season < target), epochs)
    te = np.flatnonzero(season == target)
    net.eval()
    with torch.no_grad():
        out = net(A[te], Q[te], M[te])
    pred = torch.exp(out[:, 0].clamp(-10, 6)).numpy() if count else out[:, 1].numpy() * sd + mu
    return pred, epochs


# --- the run over every market ---------------------------------------------------------------------------------------

def history(df_seasons) -> pl.DataFrame:
    """One row per player-game played: the usage columns, touchdowns, home, and the longest plays."""
    import engine_test_new as TN
    seasons = list(df_seasons)
    pw, _ = TN.PW.build(TN.N.read("player_stats", seasons), TN.N.read("snap_counts", seasons), TN.N.read("players"))
    pw = pw.join(TN.OC.longest(TN.N.read("pbp", seasons)), on=["player_id", "game_id"], how="left")
    pw = pw.with_columns([pl.col(c).fill_null(0) for c in dict.fromkeys((*USAGE, *TN.STATS, *TN.OC.LONGEST)) if c in pw.columns])
    return pw.with_columns(tds=sum(pl.col(c) for c in TDS), home=(pl.col("game_id").str.split("_").list.last() == pl.col("team")).cast(pl.Float32))


def stat_column(market: str) -> pl.Expr:
    import allmodels_explore as E1
    import engine_test_new as TN
    if market in E1.ORIGINAL:
        return pl.col(E1.ORIGINAL[market])
    if market in TN.OC.SUMS:
        return sum(pl.col(c) for c in TN.OC.SUMS[market])
    return pl.col(market)


DATA: dict = {}


def init():
    torch.set_num_threads(1)


def job(a):
    market, target, seed, path, count = a
    z = np.load(path)
    t0 = time.time()
    pred, epochs = fit_predict(z["static"], z["seq"], z["mask"], z["y"], z["season"], target, seed, count)
    return a, pred, epochs, time.time() - t0


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    import allmodels_explore as E1
    import allmodels_lib as AM
    import engine_test_new as TN
    out = E1.ROOT / "data" / "cache" / "allmodels" / "tft"
    out.mkdir(parents=True, exist_ok=True)
    games = pl.read_parquet(sys.argv[1])
    assert int(games["season"].max()) <= max(E1.SEASONS), "explore inputs must stop at 2023"
    df, hist = E1.add_counts(TN.frame(E1.SEASONS)), history(range(E1.SEASONS[0] - 2, max(E1.SEASONS) + 1))
    jobs = []
    for m in E1.ORDER:
        todo = [(s, k) for s in E1.FORECAST for k in range(SEEDS) if not (out / f"{m}_{s}_{k}.npy").exists()]
        if not todo:
            continue
        path = out / f"{m}.npz"
        if not path.exists():
            d, y = E1.rows_of(df, m)
            static = E1.blocks(d, m, games)["all"].astype(np.float32)
            seq, mask = sequences(hist.with_columns(stat=stat_column(m)), d)
            np.savez(path, static=static, seq=seq, mask=mask, y=y.astype(np.float32), season=d["season"].to_numpy())
        count = m not in AM.YARDS
        jobs += [(m, s, k, str(path), count) for s, k in todo]
    print(f"{len(jobs)} fits to run", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn"), initializer=init) as ex:
        for (m, s, k, *_), pred, epochs, secs in ex.map(job, jobs):
            np.save(out / f"{m}_{s}_{k}.npy", pred)
            print(f"{m} {s} seed {k}: {epochs} epochs, {secs:.0f} s (total {time.time() - t0:.0f} s)", flush=True)
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
