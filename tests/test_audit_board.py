"""The dashboard's audit numbers equal the report's own tables, and the paper rules show before their first bet."""
import re
import shutil

import polars as pl

from nflbet.audit import board
from nflbet.config import ROOT


def pct(x):
    return f"{100 * x:+.1f}%"


def test_every_model_and_group_reads_as_in_the_report():
    text, p = (ROOT / "docs/edge_audit/report_tables.md").read_text(), board.backtests()["props"]
    part = text.split("## Every model on every prop, both conditions")[1].split("\n## ")[0]
    rows = {c[0]: c for c in ([x.strip() for x in re.split(r"(?<!\\)\|", ln)[1:-1]] for ln in part.splitlines() if ln.startswith("| ") and "Model |" not in ln)}
    assert len(p["models"]) > 60 and {m["name"] for m in p["models"]} <= set(rows)
    for m in p["models"]:
        c = rows[m["name"]]
        for x, (n, roi) in ((m["y2024_25"], c[1:3]), (m["y2026"], c[5:7])):
            assert (x is None and n == "") or (f"{x['bets']:,}" == n and (x["bets"] == 0 or pct(x["roi"]) == roi)), m["name"]
    both = p["needs"][0]
    assert f"| 2026: All props | BOTH | average of every model | {both['y2026']['bets']} | {pct(both['y2026']['roi'])} |" in text


def test_touchdowns_and_games_have_2026():
    b = board.backtests()
    avg = next(m for m in b["tds"]["models"] if m["name"] == "average of every model")
    assert avg["bets"]["y2026"]["label"] == "Can't tell" and avg["bets"]["y2024_25"]["label"] == "Not shown"
    assert any(m["name"] == "average of all models" for m in b["games"]["spreads"]) and b["games"]["totals"]


def test_prop_types_add_up_to_all_props():
    b = board.backtests()
    models = {m["name"]: m for m in b["props"]["models"]}
    for k in ("y2026", "y2024_25"):
        for name, m in models.items():
            parts = [x[k] for t in b["types"] for x in t["models"] if x["name"] == name and x[k]]
            assert sum(x["bets"] for x in parts) == ((m[k] or {}).get("bets") or 0), (name, k)
            if parts:
                assert abs(sum(x["bets"] * x["roi"] for x in parts) / m[k]["bets"] - m[k]["roi"]) < 1e-5


def test_moneylines_and_games_read_as_in_their_tables():
    b, page = board.backtests(), (ROOT / "docs/edge_audit/moneyline_results.md").read_text().split("## 2014-2026")[1]
    assert len(b["moneylines"]["models"]) == 106
    for m in b["moneylines"]["models"]:
        if m["all"]:
            assert f"| {m['name']} | {m['all']['bets']} | " in page and pct(m["all"]["roi"]) in page
    e = next(m for m in b["games"]["spreads"] if m["name"] == "elo_market_start")
    assert (e["y2026"]["bets"], pct(e["y2026"]["roi"]), e["y2014_24"]["bets"], pct(e["y2014_24"]["roi"])) == (15, "-5.6%", 212, "+17.3%")


def test_the_four_rules_show_before_and_after_their_first_bet(tmp_path):
    for d in ("edge_forward", "td_forward"):
        shutil.copytree(ROOT / "data/live" / d, tmp_path / "data/live" / d, ignore=shutil.ignore_patterns("bets_*"))
    r = board.records(tmp_path)
    assert [x["id"] for x in r] == ["F1", "F2", "F4", "TD"] and all(x["tally"]["bets"] == 0 and x["forecasts"] for x in r)
    b = {"season": 2026, "week": 16, "game_id": "g", "player_id": "p", "profit": [1.0, None], "result": ["win", None], "be": 0.4, "p": 0.5}
    pl.DataFrame({**b, "rule": "F1", "clv": [0.1, None]}).write_csv(tmp_path / "data/live/edge_forward/bets_2026.csv")
    pl.DataFrame(b).write_csv(tmp_path / "data/live/td_forward/bets_2026.csv")
    r = {x["id"]: x["tally"] for x in board.records(tmp_path)}
    assert (r["F1"]["bets"], r["F1"]["wins"], r["F1"]["open"]) == (2, 1, 1) and r["F2"]["bets"] == 0 and (r["TD"]["scored"], r["TD"]["open"]) == (1, 1)
