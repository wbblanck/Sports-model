"""Known-answer checks for the best-price record (src/nflbet/props/bestprice.py) and the venue pricing (src/nflbet/sources/venues.py)."""
import json

import polars as pl

from nflbet.props import bestprice as Bp
from nflbet.sources import venues as V

PICK = {"run_utc": "2026-10-18T15:50:00Z", "season": 2026, "week": 6, "an_game_id": "300001", "start_time": "2026-10-18T17:00:00.000Z",
        "home": "NO", "away": "MIN", "player": "Aaron Jones Sr.", "player_id": "00-0033293", "market": "rec", "line": 3.5,
        "side": "under", "odds": -150.0, "om_kalshi_odds": -140.0, "om_prophetx_odds": None, "om_bettoredge_odds": None}


def _an(rows):
    cols = ["an_game_id", "player", "market", "book_id", "book", "line", "over_odds", "under_odds"]
    return pl.DataFrame([dict(zip(cols, r)) for r in rows], schema={c: pl.Utf8 for c in cols})


AN = _an([("300001", "Aaron Jones", "rec", "68", "DK NJ", "3.5", "120", "-150"),
          ("300001", "Aaron Jones", "rec", "69", "FanDuel NJ", "3.5", "105", "-130"),
          ("300001", "Aaron Jones", "rec", "75", "BetMGM NJ", "2.5", "-200", "160"),       # other line: not comparable
          ("300001", "Aaron Jones", "rec", "15", "Consensus", "3.5", "110", "-140"),       # not a book
          ("300001", "Aaron Jones", "rec", "71", "BetRivers NJ", "3.5", "", "-125")])      # one-sided: dropped

NV_MARKET = {"marketId": "m1", "eventId": "e1", "marketType": "RECEPTIONS", "description": "Aaron Jones Sr. 3.5 RECEPTIONS",
             "strike": "3.5", "status": "OPEN", "fee": {"coefficient": "0.03", "charged": "WHEN_LIVE"},
             "outcomes": [{"outcomeId": "o", "name": "Over 3.5"}, {"outcomeId": "u", "name": "Under 3.5"}]}
NV_EVENTS = {"e1": {"eventId": "e1", "description": "Minnesota Vikings @ New Orleans Saints", "status": "OPEN_PREGAME"}}
NV_BOOK = {"orders": {"o": [{"price": "0.47", "qty": 20000}, {"price": "0.47", "qty": 5000}], "u": [{"price": "0.40", "qty": 900}]}}


def _rows(pmq=None, nv_events=NV_EVENTS, books=None):
    nv_idx = V.nv_index([NV_MARKET], nv_events)
    return Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, pmq or {}, nv_idx, {"m1": NV_BOOK} if books is None else books,
                        PICK["run_utc"]).row(0, named=True)


def test_novig_taker_side_and_size():
    # every Novig order buys: Under costs 1 - best Over price (0.47); 25,000 contracts at 1 cent = $250 of payout
    assert V.nv_taker(NV_BOOK, NV_MARKET) == {"under": (0.53, 250.0), "over": (0.6, 9.0)}


def test_best_is_cheapest_all_in_at_the_same_line():
    pmq = {("MIN|NO", "aaron jones", "rec", 3.5): {"over": 0.46, "under": 0.55, "fee": 0.0695}}
    r = _rows(pmq)
    v = json.loads(r["venues"])
    # DK -150 = .6; FanDuel -130 = .5652; Polymarket .55 + .0695 * .55 * .45 = .5672; Novig .53, no pregame fee
    assert set(v) == {"DraftKings", "FanDuel", "Polymarket US", "Novig"}            # BetMGM other line, Consensus, one-sided out
    assert abs(v["Polymarket US"][0] - 0.567201) < 1e-5 and abs(v["FanDuel"][0] - 0.565217) < 1e-5
    assert (r["best_venue"], r["best_cost"], r["best_size"], r["n_venues"]) == ("Novig", 0.53, 250.0, 4)
    assert r["dk_cost"] == 0.6 and r["edge_cents"] == 7.0 and r["best_odds"] == -113
    assert json.loads(r["prefee"]) == {"Kalshi": -140}                               # listed, never eligible for best


def test_novig_fee_applies_in_game():
    live = {"e1": {**NV_EVENTS["e1"], "status": "OPEN_INGAME"}}
    r = _rows(nv_events=live)
    assert abs(json.loads(r["venues"])["Novig"][0] - (0.53 + 0.03 * 0.53 * 0.47)) < 1e-5


def test_novig_pregame_fee_after_december_1(monkeypatch):
    import datetime as dt
    from nflbet.sources import venues as V
    monkeypatch.setattr(V, "now_utc", lambda: dt.datetime(2026, 12, 3, 12, tzinfo=dt.timezone.utc))
    r = _rows()
    assert abs(json.loads(r["venues"])["Novig"][0] - (0.53 + 0.03 * 0.53 * 0.47)) < 1e-5


def test_no_comparable_venue_still_records_the_pick():
    r = Bp.best_rows(pl.DataFrame([{**PICK, "line": 9.5}]), Bp.an_quotes(AN), None, {}, {}, {}, PICK["run_utc"]).row(0, named=True)
    assert r["best_venue"] is None and r["n_venues"] == 0 and r["dk_odds"] == -150.0


def test_polymarket_quotes_and_team_mapping():
    mk = [{"event": "DEN Broncos vs. LA Chargers", "question": "Will Ladd McConkey record 5+ receptions?", "feeCoefficient": 0.0695,
           "slug": "astatc-nfl-lac-den-x-rec-ladmcc-gte5",
           "marketSides": [{"description": "Yes", "quote": {"value": "0.44"}}, {"description": "No", "quote": {"value": "0.60"}}]},
          {"event": "DEN Broncos vs. LA Chargers", "question": "Will Ladd McConkey record 50+ receiving yards?",
           "marketSides": [{"description": "Yes", "quote": {"value": "0.5"}}, {"description": "No"}]}]      # unquoted side: dropped
    assert V.pm_quotes(mk) == {("DEN|LAC", "ladd mcconkey", "rec", 4.5):
                               {"over": 0.44, "under": 0.60, "fee": 0.0695, "slug": "astatc-nfl-lac-den-x-rec-ladmcc-gte5"}}


def test_dashboard_line_joins_on_the_pick_and_run():
    from nflbet import dashboard as D
    pmq = {("MIN|NO", "aaron jones", "rec", 3.5): {"over": 0.46, "under": 0.55, "fee": 0.0695}}
    best = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, pmq, V.nv_index([NV_MARKET], NV_EVENTS), {"m1": NV_BOOK}, PICK["run_utc"])
    best = best.select([pl.col(c).cast(pl.Utf8) for c in best.columns])               # as read back from the CSV
    r = D.with_best([{**PICK, "line": 3.5}], best)[0]
    html = D.best_price(r)
    assert "Best price at this line: Novig -113, $250 available (+7.0¢ per $1 vs DraftKings; 4 venues, after fees)" in html
    other_run = D.with_best([{**PICK, "run_utc": "2026-10-18T12:00:00Z"}], best)[0]
    assert D.best_price(other_run) == ""                                               # a different run's price is never shown


def test_thin_novig_price_is_listed_but_not_best():
    thin = {"orders": {"o": [{"price": "0.60", "qty": 300}], "u": [{"price": "0.40", "qty": 900}]}}     # Under 0.40, $3 behind it
    r = _rows(books={"m1": thin})
    v = json.loads(r["venues"])
    assert v["Novig"] == [0.4, 3.0] and r["best_venue"] == "FanDuel" and r["check"] == ""


def test_large_edge_is_flagged():
    big = {"orders": {"o": [{"price": "0.70", "qty": 5000}], "u": [{"price": "0.40", "qty": 900}]}}    # Under 0.30, $50: 30c better
    r = _rows(books={"m1": big})
    assert r["best_venue"] == "Novig" and r["edge_cents"] == 30.0 and r["check"].startswith("edge over 10 cents")


def test_polymarket_size_from_unsorted_book(monkeypatch):
    # Yes (over) takes the lowest offer, No (under) sells into the highest bid; equal-price levels add up
    book = {"marketData": {"bids": [{"px": {"value": "0.43"}, "qty": "10"}, {"px": {"value": "0.44"}, "qty": "25"}, {"px": {"value": "0.44"}, "qty": "5"}],
                           "offers": [{"px": {"value": "0.50"}, "qty": "7"}, {"px": {"value": "0.48"}, "qty": "120"}]}}
    monkeypatch.setattr(V, "pm_get", lambda path: book)
    assert V.pm_sizes("s") == {"over": 120.0, "under": 30.0}
    monkeypatch.setattr(V, "pm_get", lambda path: {"marketData": {"bids": [], "offers": []}})
    assert V.pm_sizes("s") == {}


def test_thin_polymarket_price_is_listed_but_not_best():
    pmq = {("MIN|NO", "aaron jones", "rec", 3.5): {"over": 0.46, "under": 0.45, "fee": 0.0695, "slug": "pm1"}}   # .45 + fee = .4637
    thin = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, pmq, V.nv_index([NV_MARKET], NV_EVENTS), {"m1": NV_BOOK},
                        PICK["run_utc"], {"pm1": {"under": 4.0}}).row(0, named=True)
    assert json.loads(thin["venues"])["Polymarket US"][1] == 4.0 and thin["best_venue"] == "Novig"
    deep = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, pmq, V.nv_index([NV_MARKET], NV_EVENTS), {"m1": NV_BOOK},
                        PICK["run_utc"], {"pm1": {"under": 500.0}}).row(0, named=True)
    assert deep["best_venue"] == "Polymarket US" and deep["best_size"] == 500.0


KS_MKT = {"ticker": "KXNFLREC-26OCT18MINNO-NOAJONES33-4", "_series": "KXNFLREC", "_fee_type": "quadratic", "_mult": 1,
          "yes_sub_title": "Aaron Jones Sr.: 4+", "yes_ask_dollars": "0.4600", "yes_ask_size_fp": "300.00",
          "yes_bid_dollars": "0.4900", "yes_bid_size_fp": "75.50"}


def test_kalshi_game_from_event_ticker():
    assert V.ks_game("KXNFLREC-26OCT18HOUJAC-HOUX1-5") == "HOU|JAX"            # JAC -> JAX
    assert V.ks_game("KXNFLREC-26OCT18ARILAR-X") == "ARI|LA"                   # LAR -> LA
    assert V.ks_game("KXNFLREC-26OCT18LACKC-X") == "KC|LAC" and V.ks_game("KXNFLREC-26OCT18NONYG-X") == "NO|NYG"
    assert V.ks_game("KXNFLREC-26OCT18XXXYYY-X") is None and V.ks_game("KXNFLREC") is None


def test_kalshi_quotes_sides_and_sizes():
    # over = YES at the ask (300 contracts); under = NO at 1 - YES bid = .51, with the YES bid's 75.5 contracts behind it
    q = V.ks_quotes([KS_MKT, {**KS_MKT, "_series": "KXNFLTD"}, {**KS_MKT, "yes_sub_title": "Aaron Jones Sr.: Yes"}])
    assert q == {("MIN|NO", "aaron jones", "rec", 3.5): {"over": (0.46, 300.0), "under": (0.51, 75.5), "mult": 1.0,
                                                          "ticker": KS_MKT["ticker"]}}
    one = V.ks_quotes([{**KS_MKT, "yes_bid_dollars": "0.0000"}])                  # no bid: no under
    assert one[("MIN|NO", "aaron jones", "rec", 3.5)]["under"] is None
    assert V.ks_quotes([{**KS_MKT, "_fee_type": "flat"}])[("MIN|NO", "aaron jones", "rec", 3.5)]["mult"] is None


def test_kalshi_all_in_cost_and_floor():
    ksq = V.ks_quotes([KS_MKT])
    r = Bp.best_rows(pl.DataFrame([{**PICK, "side": "over"}]), Bp.an_quotes(AN), None, {}, {}, {}, PICK["run_utc"], None, ksq).row(0, named=True)
    # over: .46 + .07 x .46 x .54 = .477388 with $300 behind it; FanDuel +105 = .4878, DK +120 = .4545 (pick's own price -150 aside)
    v = json.loads(r["venues"])
    assert abs(v["Kalshi"][0] - 0.477388) < 1e-5 and v["Kalshi"][1] == 300.0
    thin = V.ks_quotes([{**KS_MKT, "yes_bid_size_fp": "4.00"}])
    u = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, {}, {}, {}, PICK["run_utc"], None, thin).row(0, named=True)
    assert json.loads(u["venues"])["Kalshi"][1] == 4.0 and u["best_venue"] == "FanDuel"   # .51 + fee = .5275 but $4: not best
    deep = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, {}, {}, {}, PICK["run_utc"], None, ksq).row(0, named=True)
    assert deep["best_venue"] == "Kalshi" and abs(deep["best_cost"] - 0.52749) < 1e-5 and deep["best_size"] == 75.5
    unknown = V.ks_quotes([{**KS_MKT, "_fee_type": "flat"}])
    x = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, {}, {}, {}, PICK["run_utc"], None, unknown).row(0, named=True)
    assert "Kalshi" not in json.loads(x["venues"])                                 # fee unknown: not priced at all


def test_kalshi_markets_pages_and_series_fees(monkeypatch):
    calls = []

    def fake(path, **q):
        calls.append((path, q.get("cursor")))
        if path.startswith("/series/"):
            return {"series": {"fee_type": "quadratic", "fee_multiplier": 0.5}}
        if q["series_ticker"] == "KXNFLREC" and not q.get("cursor"):
            return {"markets": [{"ticker": "a"}], "cursor": "c2"}
        if q["series_ticker"] == "KXNFLREC":
            return {"markets": [{"ticker": "b"}], "cursor": ""}
        return {"markets": [], "cursor": ""}
    monkeypatch.setattr(V, "ks_get", fake)
    m = V.ks_markets()
    assert [x["ticker"] for x in m] == ["a", "b"] and m[0]["_mult"] == 0.5 and m[0]["_series"] == "KXNFLREC"
    assert ("/markets", "c2") in calls


def test_other_side_recorded_for_the_market_fair_price():
    pmq = {("MIN|NO", "aaron jones", "rec", 3.5): {"over": 0.46, "under": 0.55, "fee": 0.0695}}
    o = json.loads(_rows(pmq)["venues_opp"])
    # the over at each venue: DK +120 = .4545, FanDuel +105 = .4878, Polymarket .46 + fee, Novig 1 - .40 = .60 ($9)
    assert abs(o["DraftKings"][0] - 0.45455) < 1e-5 and abs(o["FanDuel"][0] - 0.4878) < 1e-4
    assert abs(o["Polymarket US"][0] - (0.46 + 0.0695 * 0.46 * 0.54)) < 1e-5 and o["Novig"] == [0.6, 9.0]
    from nflbet.props import market_ev as M
    r = _rows(pmq)
    fair, n = M.live_fair(r["venues"], r["venues_opp"], r["best_venue"])      # Novig best; its $9 over doesn't count anyway
    p = sorted([0.6 / (0.6 + 0.45455), 0.565217 / (0.565217 + 0.4878), 0.567201 / (0.567201 + 0.46 + 0.0695 * 0.46 * 0.54)])
    assert n == 3 and abs(fair - p[1]) < 1e-4


def test_prophetx_fee_is_two_percent_expected_commission():
    # 2% of net gains: 0.02 x (1 - c) if the side wins; priced at P(win) = c that is 0.02 x c x (1 - c)
    assert abs(V.px_fee(0.5) - 0.005) < 1e-12 and abs(V.px_fee(0.3) - 0.0042) < 1e-12


def test_prophetx_is_recorded_apart_and_never_changes_best():
    import datetime as dt
    row = {"venue": "prophetx", "game": "MIN|NO", "nkey": "aaron jones", "market": "rec", "line": 3.5,
           "p_over": 0.40, "p_under": 0.45, "avail_over": 30.0, "avail_under": 80.0}
    base = _rows()
    px = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, {}, V.nv_index([NV_MARKET], NV_EVENTS), {"m1": NV_BOOK},
                      PICK["run_utc"], px=({("MIN|NO", "aaron jones", "rec", 3.5): row}, "2026-10-18T15:00:00Z")).row(0, named=True)
    c, size, asof = json.loads(px["prophetx"])
    assert (c, size, asof) == (round(0.45 + 0.02 * 0.45 * 0.55, 5), 80.0, "2026-10-18T15:00:00Z")      # under side
    for k in ("venues", "venues_opp", "best_venue", "best_cost", "best_odds", "best_size", "edge_cents", "n_venues"):
        assert px[k] == base[k]                                    # frozen rules read these: unchanged
    assert base["prophetx"] == ""


def test_latest_prophetx_ignores_a_stale_snapshot(tmp_path):
    import datetime as dt, gzip
    om = pl.DataFrame([{"venue": "prophetx", "game": "MIN|NO", "nkey": "aaron jones", "player": "Aaron Jones", "market": "rec",
                        "line": 3.5, "p_over": 0.4, "p_under": 0.45, "avail_over": 30.0, "avail_under": 80.0}])
    with gzip.open(tmp_path / "20261018T1000Z_w6.csv.gz", "wb") as f:
        om.write_csv(f)
    utc = dt.timezone.utc
    idx, asof = Bp.latest_prophetx(dt.datetime(2026, 10, 18, 12, tzinfo=utc), tmp_path)
    assert asof == "2026-10-18T10:00:00Z" and ("MIN|NO", "aaron jones", "rec", 3.5) in idx
    assert Bp.latest_prophetx(dt.datetime(2026, 10, 18, 19, tzinfo=utc), tmp_path) == ({}, None)      # 9 h old


def test_venue_table_counts_prophetx_with_size_and_price_rules():
    from nflbet.gamesim import mix_live as Mx
    base = {"an_game_id": "g", "player_id": "p", "market": "rec", "side": "over", "start_time": "2026-10-18T17:00:00.000Z",
            "run_utc": "2026-10-18T15:00:00Z", "dk_cost": "0.60", "venues": "{}"}
    rows = [{**base, "prophetx": json.dumps([0.55, 50.0, "x"])},
            {**base, "player_id": "q", "prophetx": json.dumps([0.50, 5.0, "x"])},      # under $10: not counted
            {**base, "player_id": "r", "prophetx": ""}]
    t = Mx.venue_table(pl.DataFrame(rows)).filter(pl.col("venue") == "ProphetX")
    assert t.height == 1 and t["quoted"][0] == 1 and t["cheapest"][0] == 1 and abs(t["cents_vs_dk"][0] - 5.0) < 1e-9


# ------------------------------------------------------------------------------------------------ pick'em column
def _pk_rows():
    import math
    base = {"home_team": "New Orleans Saints", "away_team": "Minnesota Vikings", "player": "Aaron Jones", "period": "FULL",
            "market_key": "player_receptions", "line": 3.5, "last_update": "t"}
    def ud(line, m_over, m_under):
        d = lambda m: round(math.sqrt(3.5) * m, 2)
        return {**base, "bookmaker": "underdog", "market_key": "player_receptions", "line": line, "available_sides": ["over", "under"],
                "selection_by_side": {"over": {"payout_multiplier": m_over}, "under": {"payout_multiplier": m_under}},
                "product_quotes": {"over": {"products": {"fantasy": {"decimal": d(m_over)}}},
                                   "under": {"products": {"fantasy": {"decimal": d(m_under)}}}}}
    return [ud(3.5, 1.0, 0.91), ud(4.5, 1.1, 0.85),
            {**base, "bookmaker": "prizepicks", "odds_type": "standard", "over_price": 100, "under_price": -100},
            {**base, "bookmaker": "prizepicks", "odds_type": "goblin", "line": 2.5, "over_price": 100, "under_price": -100},
            {**base, "bookmaker": "sleeper", "over_price": -128, "under_price": -128}]


def test_pickem_quote_exact_line_underdog_and_prizepicks_standard_only():
    from nflbet.sources import parlay as Pa
    pk = Pa.parse_pickem(_pk_rows())
    q = json.loads(Bp.pickem_quote(PICK, pk))                                  # under 3.5
    assert set(q) == {"Underdog", "PrizePicks"}                                # Sleeper left out, other lines and goblin ignored
    assert q["Underdog"] == round(1 / (3.5 ** 0.5 * 0.91), 5) and q["PrizePicks"] == round(1 / 3 ** 0.5, 5)
    assert json.loads(Bp.pickem_quote({**PICK, "side": "over"}, pk))["Underdog"] == round(1 / 3.5 ** 0.5, 5)
    assert Bp.pickem_quote({**PICK, "line": 9.5}, pk) == "" and Bp.pickem_quote(PICK, None) == ""


def test_pickem_column_never_changes_best_or_frozen_columns():
    from nflbet.sources import parlay as Pa
    base = _rows()
    r = Bp.best_rows(pl.DataFrame([PICK]), Bp.an_quotes(AN), None, {}, V.nv_index([NV_MARKET], NV_EVENTS), {"m1": NV_BOOK},
                     PICK["run_utc"], pickem=Pa.parse_pickem(_pk_rows())).row(0, named=True)
    assert r["pickem"] and base["pickem"] == ""
    for k in ("venues", "venues_opp", "best_venue", "best_cost", "best_odds", "best_size", "edge_cents", "n_venues", "check"):
        assert r[k] == base[k]


def test_venue_table_counts_pickem_quotes():
    from nflbet.gamesim import mix_live as Mx
    base = {"an_game_id": "g", "player_id": "p", "market": "rec", "side": "under", "start_time": "2026-10-18T17:00:00.000Z",
            "run_utc": "2026-10-18T15:00:00Z", "dk_cost": "0.55", "venues": "{}", "prophetx": ""}
    rows = [{**base, "pickem": json.dumps({"Underdog": 0.5345, "PrizePicks": 0.5774})},
            {**base, "player_id": "q", "pickem": ""}]                           # no quote: not counted
    t = {r["venue"]: r for r in Mx.venue_table(pl.DataFrame(rows)).iter_rows(named=True)}
    assert t["Underdog"]["quoted"] == 1 and t["Underdog"]["cheapest"] == 1 and abs(t["Underdog"]["cents_vs_dk"] - 1.55) < 1e-9
    assert t["PrizePicks"]["quoted"] == 1 and t["PrizePicks"]["cheapest"] == 0 and abs(t["PrizePicks"]["cents_vs_dk"] + 2.74) < 1e-9
