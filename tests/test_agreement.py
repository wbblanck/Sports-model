"""Agreement tracker (docs/agreement_rules.md): hand cases, then a planted signal found and noise not."""
import datetime as dt

import numpy as np
import polars as pl
import pytest

from nflbet.engine import outcomes as OC
from nflbet.props import agreement as AG

NOW = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)


# ------------------------------------------------------------------------------------------------ small pieces

def test_week_comes_from_the_kickoff_not_a_label():
    assert AG.week_of("2026-11-20T01:15:00Z") == 11        # Thursday Nov 19, 8:15 PM ET
    assert AG.week_of("2026-11-24T01:15:00Z") == 11        # Monday night Nov 23
    assert AG.week_of("2026-11-26T21:30:00Z") == 12        # Thanksgiving, which the outliers tracker labeled 11
    assert AG.week_of("2026-12-06T18:00:00Z") == 13
    assert AG.week_of("2026-12-08T01:15:00Z") == 13        # Monday night Dec 7
    assert AG.week_of("2026-12-11T01:15:00Z") == 14        # Thursday Dec 10


def test_sample_starts_at_the_frozen_instant():
    assert not AG.in_sample("2026-12-05T23:59:59Z")
    assert AG.in_sample("2026-12-06T00:00:00Z")


def test_outlier_side_parse():
    p = AG.parse_outlier_side("Prop Receiving Yards", "Buffalo Bills @ New England Patriots", "Khalil Shakir Under 36.5")
    assert p == {"market": "rec_yds", "name": "Khalil Shakir", "side": "Under", "line": 36.5,
                 "away": "Buffalo Bills", "home": "New England Patriots"}
    assert AG.parse_outlier_side("Spread", "A @ B", "DAL -7.5") is None
    assert AG.parse_outlier_side("Prop Receptions", "no teams", "X Over 2.5") is None


def test_player_match_never_guesses():
    pool = [{"player_id": "1", "name": "Garrett Wilson", "team": "NYJ"}, {"player_id": "2", "name": "Mike Wilson", "team": "NYJ"},
            {"player_id": "3", "name": "Mike Wilson", "team": "ARI"}, {"player_id": "4", "name": "D.J. Moore", "team": "CHI"}]
    assert AG.resolve_player("Garrett Wilson", ("NYJ", "NE"), pool) == ("1", "name")
    assert AG.resolve_player("DJ Moore", ("CHI", "GB"), pool) == ("4", "name")
    assert AG.resolve_player("G. Wilson", ("NYJ", "NE"), pool) == ("1", "last+initial")   # M. Wilson is not paired with Garrett
    assert AG.resolve_player("Z. Wilson", ("NYJ", "NE"), pool)[0] is None
    assert AG.resolve_player("Mike Wilson", ("NYJ", "ARI"), pool)[0] is None         # two on the game's teams: ambiguous
    assert AG.resolve_player("Mike Wilson", ("NYJ", "NE"), pool) == ("2", "name")    # only the game's teams are searched
    assert AG.resolve_player("Nobody Here", ("NYJ", "NE"), pool) == (None, "not on either roster")
    assert AG.resolve_player("Greg Wilson", ("NYJ", "NE"), pool)[0] is None          # not Garrett: same short name only


def test_settle_and_profit():
    assert AG.settle("Over", 59.5, 60) == "win" and AG.settle("Under", 59.5, 60) == "loss"
    assert AG.settle("Over", 2.0, 2) == "push" and AG.settle("Over", 59.5, None) == "void"
    assert AG.profit_unit("win", 0.5) == pytest.approx(1.0) and AG.profit_unit("win", 0.8) == pytest.approx(0.25)
    assert AG.profit_unit("loss", 0.5) == -1.0 and AG.profit_unit("push", 0.5) == 0.0 and AG.profit_unit("void", 0.5) == 0.0
    assert AG.profit_unit("pending", 0.5) is None


def test_power_fair_and_clv_on_known_answers():
    assert AG.power_fair(2.0, 2.0) == pytest.approx(0.5)
    assert AG.power_fair(1.5, 3.0) == pytest.approx(2 / 3)                      # no vig: fair is the plain probability
    assert AG.power_fair(1.9, 1.9) == pytest.approx(0.5)
    assert AG.power_fair(1.8, 2.1) > 0.5 > AG.power_fair(2.1, 1.8)
    close = {"over_dec": 2.0, "under_dec": 2.0}
    assert AG.clv("Over", 0.48, close) == pytest.approx(0.5 / 0.48 - 1)
    assert AG.clv("Under", 0.52, close) == pytest.approx(0.5 / 0.52 - 1)
    assert AG.clv("Over", 0.48, None) is None and AG.clv("Over", None, close) is None


def pin(rows):
    return pl.DataFrame(rows, schema={"snap_utc": pl.Utf8, "game": pl.Utf8, "kickoff": pl.Utf8, "nkey": pl.Utf8, "player": pl.Utf8,
                                      "market": pl.Utf8, "line": pl.Float64, "over_dec": pl.Float64, "under_dec": pl.Float64})


def test_close_rules():
    ko = "2026-12-06T18:00:00Z"
    base = dict(game="BUF|NE", kickoff=ko, nkey="khalil shakir", player="Khalil Shakir", market="rec_yds", line=36.5,
                over_dec=1.9, under_dec=1.95)
    q = pin([dict(base, snap_utc="2026-12-06T17:40:00Z"), dict(base, snap_utc="2026-12-06T17:50:00Z", over_dec=1.85),
             dict(base, snap_utc="2026-12-06T17:20:00Z"),                                   # 40 min before: too old
             dict(base, snap_utc="2026-12-06T17:55:00Z", line=37.5),                        # line moved
             dict(base, snap_utc="2026-12-06T17:58:00Z", over_dec=1.5, under_dec=1.5),      # hold 33%: junk quote
             dict(base, snap_utc="2026-12-06T18:01:00Z")])                                  # after kickoff
    c = AG.find_close(q, "BUF|NE", ko, "Khalil Shakir", "rec_yds", 36.5)
    assert c == {"close_utc": "2026-12-06T17:50:00Z", "over_dec": 1.85, "under_dec": 1.95}   # latest valid quote
    assert AG.find_close(q, "BUF|NE", ko, "Khalil Shakir", "rec_yds", 38.5) is None           # no quote at that line
    assert AG.find_close(q.filter(pl.col("snap_utc") == "2026-12-06T17:20:00Z"), "BUF|NE", ko, "Khalil Shakir", "rec_yds", 36.5) is None
    assert AG.find_close(q, "BUF|NE", ko, "Khalil Shakir", "rec", 36.5) is None


# ------------------------------------------------------------------------------------------------ the TabPFN rule

def snap(rows):
    return pl.DataFrame(rows, schema={"book": pl.Utf8, "game": pl.Utf8, "nkey": pl.Utf8, "player": pl.Utf8, "market": pl.Utf8,
                                      "line": pl.Float64, "over": pl.Float64, "under": pl.Float64, "last_update": pl.Utf8})


def cdf_with(at30: float, n=80):
    """CDF whose P(Y <= 30) is at30 (so P(over 30.5) = 1 - at30), flat elsewhere enough for a hand case."""
    return [at30 * (k + 1) / 31 if k <= 30 else at30 + (1 - at30) * (k - 30) / (n - 31) for k in range(n)]


def fc(player, at30, pid):
    return {"game_id": "2026_13_BUF_NE", "team": "BUF", "player_id": pid, "position": "QB", "player_name": player,
            "market": "pass_att", "cdf": cdf_with(at30)}


def row(book, name, line, over, under):
    return {"book": book, "game": "BUF|NE", "nkey": AG.norm_name(name), "player": name, "market": "pass_att", "line": line,
            "over": over, "under": under, "last_update": ""}


def test_tabpfn_rule_hand_cases():
    forecasts = pl.DataFrame([fc("Josh Allen", 0.30, "p1"), fc("Drake Maye", 0.50, "p2"), fc("Mac Jones", 0.30, "p3"),
                              fc("Jake Browning", 0.30, "p4")], infer_schema_length=None)
    ko = {"2026_13_BUF_NE": "2026-12-06T21:25:00Z"}
    early = [row("dk", "Josh Allen", 30.5, -110, -110), row("fd", "Josh Allen", 30.5, -105, -115),
             row("dk", "Drake Maye", 30.5, -110, -110),
             row("dk", "Mac Jones", 30.5, -300, 250),                       # de-vigged P(over) 0.70: outside 0.35-0.65, dropped
             row("dk", "Jake Browning", 30.0, -110, -110)]                  # whole-number line: not matched
    late = [row("dk", "Josh Allen", 30.5, -500, 400)]                       # saved after kickoff: must be ignored
    out = AG.tabpfn_sides(forecasts, ko, [("20261205T1200Z", snap(early)), ("20261206T2200Z", snap(late))])
    assert out.height == 1
    r = out.row(0, named=True)
    assert (r["player_id"], r["side"], r["line"], r["venue"], r["week"]) == ("p1", "Over", 30.5, "FanDuel", 13)
    assert r["cost"] == pytest.approx(105 / 205)                            # the cheaper of DK -110 and FD -105
    assert r["entry_utc"] == "2026-12-05T12:00:00Z"


def test_tabpfn_picks_the_larger_ev_across_sides_and_lines_and_needs_three_percent():
    forecasts = pl.DataFrame([fc("Josh Allen", 0.30, "p1"), fc("Drake Maye", 0.485, "p2")], infer_schema_length=None)
    ko = {"2026_13_BUF_NE": "2026-12-06T21:25:00Z"}
    s = snap([row("dk", "Josh Allen", 29.5, -110, -110), row("fd", "Josh Allen", 30.5, -110, -110),
              row("dk", "Drake Maye", 30.5, -110, -110)])
    out = AG.tabpfn_sides(forecasts, ko, [("20261205T1200Z", s)])
    # Allen at 29.5: P(over) uses cdf[29] < cdf[30], so a bigger over chance than at 30.5: that line wins
    assert out.filter(pl.col("player_id") == "p1")["line"].to_list() == [29.5]
    # Maye: P(over 30.5) = 0.515 against cost 0.5238 on Over and 0.485 against 0.5238 on Under: both below +3%: no side
    assert out.filter(pl.col("player_id") == "p2").height == 0


def test_tabpfn_no_snapshot_before_kickoff_no_side():
    forecasts = pl.DataFrame([fc("Josh Allen", 0.30, "p1")], infer_schema_length=None)
    out = AG.tabpfn_sides(forecasts, {"2026_13_BUF_NE": "2026-12-06T21:25:00Z"},
                          [("20261206T2200Z", snap([row("dk", "Josh Allen", 30.5, -110, -110)]))])
    assert out.height == 0


# ------------------------------------------------------------------------------------------------ loaders and ledger

def part(src, **kw):
    base = {"src": src, "week": 13, "game": "BUF|NE", "kickoff": "2026-12-06T21:25:00Z", "player_id": "p1", "player": "Josh Allen",
            "market": "pass_att", "line": 30.5, "side": "Over", "cost": 0.5, "venue": "Novig", "entry_utc": "2026-12-05T12:00:00Z"}
    return AG.frame([{**base, **kw}])


def test_ledger_labels_opposites_phase_and_kickoff_source():
    parts = [part("A", kickoff="2026-12-06T21:25:07Z", cost=0.48), part("O", cost=0.47),
             part("B", side="Under", cost=0.52), part("M", player_id="p9", player="Other", week=12, kickoff="2026-11-29T18:00:00Z")]
    led = AG.build_ledger(parts)
    assert led.height == 3
    a = led.filter(pl.col("player_id") == "p1", pl.col("side") == "Over").row(0, named=True)
    assert (a["srcs"], a["n_src"], a["opp"], a["phase"]) == ("A+O", 2, "B", "sample")
    assert a["kickoff"] == "2026-12-06T21:25:00Z"                           # the outlier's exact kickoff, not the engine's
    assert (a["cost_A"], a["cost_O"], a["cost_B"]) == (0.48, 0.47, None)
    b = led.filter(pl.col("side") == "Under").row(0, named=True)
    assert (b["srcs"], b["opp"]) == ("B", "A+O")
    assert led.filter(pl.col("player_id") == "p9")["phase"].to_list() == ["descriptive"]


def test_same_source_twice_is_one_flag():
    led = AG.build_ledger([part("A", entry_utc="2026-12-05T10:00:00Z", cost=0.5), part("A", entry_utc="2026-12-05T12:00:00Z", cost=0.49)])
    assert led.height == 1 and led["n_src"][0] == 1


def test_engine_loader_prefers_official_fills_and_week_from_kickoff():
    fills = pl.DataFrame([{"engine": "A", "week": 11, "game_id": "2026_11_IND_HOU", "player_id": "p1", "player": "X",
                           "market": "rec", "line": 4.5, "side": "Over", "all_in": 0.5, "book_fetched_utc": "2026-11-19T22:33:51+00:00",
                           "minutes_before_start": 161.1}])
    prev = pl.DataFrame([{"engine": "A", "week": 11, "game_id": "2026_11_IND_HOU", "player_id": "p1", "player": "X", "market": "rec",
                          "line": 4.5, "side": "Over", "all_in": 0.4, "book_fetched_utc": "2026-11-19T20:00:00+00:00",
                          "minutes_before_start": 300.0, "kickoff_et": "2026-11-19 20:15"},
                         {"engine": "B", "week": 13, "game_id": "2026_13_JAX_CHI", "player_id": "p2", "player": "Y", "market": "rec",
                          "line": 4.5, "side": "Under", "all_in": 0.45, "book_fetched_utc": "2026-12-04T04:58:25+00:00",
                          "minutes_before_start": 3661.6, "kickoff_et": "2026-12-06 13:00"}])
    out = AG.load_engines(fills, prev)
    assert out.height == 2
    a = out.filter(pl.col("src") == "A").row(0, named=True)
    assert a["cost"] == 0.5 and a["week"] == 11 and a["game"] == "HOU|IND"              # official fill, not the preview
    b = out.filter(pl.col("src") == "B").row(0, named=True)
    assert (b["kickoff"], b["week"], b["game"]) == ("2026-12-06T18:00:00Z", 13, "CHI|JAX")


def test_outlier_loader_leaves_unmatched_players_out():
    rec = pl.DataFrame([{"side_id": "s1", "week": "11", "kind": "Prop Receptions", "game": "Buffalo Bills @ New England Patriots",
                         "side": "Khalil Shakir Over 4.5", "starts": "2026-12-06T21:25:00Z", "best_cost": "0.49", "venue": "Novig",
                         "first_utc": "2026-12-05T10:00:00Z"},
                        {"side_id": "s2", "week": "11", "kind": "Prop Receptions", "game": "Buffalo Bills @ New England Patriots",
                         "side": "Ghost Player Over 4.5", "starts": "2026-12-06T21:25:00Z", "best_cost": "0.49", "venue": "Novig",
                         "first_utc": "2026-12-05T10:00:00Z"},
                        {"side_id": "s3", "week": "11", "kind": "Spread", "game": "Buffalo Bills @ New England Patriots",
                         "side": "BUF -3.5", "starts": "2026-12-06T21:25:00Z", "best_cost": "0.5", "venue": "Novig",
                         "first_utc": "2026-12-05T10:00:00Z"}])
    pool = [{"player_id": "p5", "name": "Khalil Shakir", "team": "BUF"}]
    rows, miss = AG.load_outliers(rec, pool)
    assert rows.height == 1 and rows["player_id"][0] == "p5" and rows["week"][0] == 13   # week from kickoff, not the label
    assert [m["side_id"] for m in miss] == ["s2"]                                         # the game line is simply not a prop


# ------------------------------------------------------------------------------------------------ enrich, one look

def test_enrich_grades_and_voids_only_after_the_game_is_in_nflverse():
    led = AG.build_ledger([part("A", cost=0.5), part("O", cost=0.4, player_id="p2", player="Other")])
    pw = pl.DataFrame([{"player_id": "p1", "week": 13, "team": "BUF", "attempts": 35}])
    out = AG.enrich(led, pin([]), pw, NOW)
    byp = {r["player_id"]: r for r in out.iter_rows(named=True)}
    assert byp["p1"]["result"] == "win" and byp["p1"]["y"] == 35 and byp["p1"]["profit_A"] == pytest.approx(1.0)
    assert byp["p2"]["result"] == "void" and byp["p2"]["profit_O"] == 0.0               # played game, no stat row, no snaps
    early = AG.enrich(led, pin([]), pw, dt.datetime(2026, 12, 6, 12, tzinfo=dt.timezone.utc))
    assert set(early["result"].to_list()) == {"pending"}                                # before kickoff nothing is graded
    assert set(AG.enrich(led, pin([]), None, NOW)["result"].to_list()) == {"pending"}   # no stats table: nothing graded


def synth(agree_mean, n=60, weeks=6, seed=3, sd=0.04, ref="A", kind="O"):
    """A ledger with reference-source rows: n 'alone' and n 'agree' (flagged by O) with CLV means 0 and agree_mean."""
    rng = np.random.default_rng(seed)
    rows = []
    for arm in ("alone", "agree"):
        for i in range(n):
            clv = rng.normal(agree_mean if arm == "agree" else 0.0, sd)
            r = {"week": 13 + i % weeks, "game": f"G{arm}{i // 2}", "phase": "sample", "n_src": 2 if arm == "agree" else 1}
            for s in AG.SOURCES:
                r[f"cost_{s}"] = 0.5 if s == ref or (s == "O" and arm == "agree") else None
                r[f"clv_{s}"] = clv if s == ref else None
            rows.append(r)
    return pl.DataFrame(rows, schema_overrides={f"{p}_{s}": pl.Float64 for p in ("cost", "clv") for s in AG.SOURCES})


def test_one_look_finds_a_planted_edge_and_not_noise():
    hit = AG.one_look(synth(0.03))
    assert hit["family"] == ["A:O"] and hit["comparisons"]["A:O"]["pass"] and hit["any_pass"]
    assert hit["comparisons"]["A:O"]["diff"] == pytest.approx(0.03, abs=0.015)
    assert hit["comparisons"]["A:O"]["lo"] > 0
    for seed in range(5):
        miss = AG.one_look(synth(0.0, seed=seed))
        assert not miss["any_pass"]


def test_one_look_family_is_decided_by_counts_and_a_thin_arm_is_inconclusive():
    thin = AG.one_look(synth(0.05, n=20))
    assert thin["family"] == [] and not thin["any_pass"]
    assert thin["comparisons"]["A:O"]["eligible"] is False
    few_weeks = AG.one_look(synth(0.05, weeks=3))
    assert few_weeks["family"] == [] and not few_weeks["any_pass"]
    assert AG.one_look(synth(0.05).with_columns(pl.lit("descriptive").alias("phase")))["family"] == []   # only the sample phase counts


def test_game_clustered_diff_known_answer():
    a, ga = np.array([1.0, 1.0, 1.0, 1.0]), np.array(["g1", "g1", "g2", "g2"])
    b, gb = np.array([0.0, 0.0, 0.0, 0.0]), np.array(["g1", "g1", "g2", "g2"])
    d, lo, hi, p = AG.game_clustered_diff(a, ga, b, gb, reps=500)
    assert d == 1.0 and lo == 1.0 and hi == 1.0 and p == 0.0                            # identical gap in every game
    a2, b2 = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    d, lo, hi, p = AG.game_clustered_diff(a2, np.array(["g1", "g2"]), b2, np.array(["g1", "g2"]), reps=2000)
    assert d == 0.0 and lo <= 0 <= hi and 0.2 < p < 0.8


def test_labels_table_counts_and_per_leg_clv():
    led = AG.build_ledger([part("A", cost=0.5), part("O", cost=0.4), part("A", player_id="p2", player="Z", cost=0.5)])
    pw = pl.DataFrame([{"player_id": "p1", "week": 13, "team": "BUF", "attempts": 35}, {"player_id": "p2", "week": 13, "team": "BUF", "attempts": 20}])
    pn = pin([dict(snap_utc="2026-12-06T21:00:00Z", game="BUF|NE", kickoff="2026-12-06T21:25:00Z", nkey="josh allen", player="Josh Allen",
                   market="pass_att", line=30.5, over_dec=2.0, under_dec=2.0)])
    t = AG.label_table(AG.enrich(led, pn, pw, NOW), "sample")
    ao = next(r for r in t if r["label"] == "A+O")
    assert ao["n"] == 1 and ao["win"] == 1
    assert ao["legs"]["A"]["clv_mean"] == pytest.approx(0.5 / 0.5 - 1) and ao["legs"]["O"]["clv_mean"] == pytest.approx(0.5 / 0.4 - 1)
    assert ao["legs"]["O"]["roi"] == pytest.approx(1.5)
    a = next(r for r in t if r["label"] == "A")
    assert a["loss"] == 1 and a["legs"]["A"]["clv_n"] == 0 and a["legs"]["A"]["roi"] == -1.0


# ---- amendment 2026-12-18: the engines' eight new paper-fill markets
def test_engine_markets_are_renamed_to_the_ledgers_names_and_new_rows_leave_the_verdict():
    assert AG.ENGINE_ALIAS == {"tds": "td", "pass_int": "int"}
    ko = "2026-12-20T18:00:00Z"
    assert AG.phase_of(ko, "rec", ["M", "A"]) == "sample"
    assert AG.phase_of(ko, "td", ["O"]) == "sample"                           # outliers alone on td: as registered
    assert AG.phase_of(ko, "td", ["O", "A"]) == "new_markets" and AG.phase_of(ko, "int", ["B"]) == "new_markets"
    assert AG.phase_of(ko, "long_rec", ["A"]) == "new_markets" and AG.phase_of(ko, "pass_rush_yds", ["A", "B"]) == "new_markets"
    assert AG.phase_of("2026-12-01T18:00:00Z", "long_rec", ["A"]) == "descriptive"


def test_longest_and_combined_markets_are_graded_and_voided_by_the_documented_rules():
    now = AG.utc("2026-12-22T00:00:00Z")
    done = {(15, "SF"), (15, "LA")}
    stat = {("p1", 15): {"passing_yards": 250, "rushing_yards": 20, "receiving_yards": 0, "long_rec": 31, "long_rush": None},
            ("p2", 15): {"passing_yards": 0, "rushing_yards": 0, "receiving_yards": 0}}
    base = {"game": "LA|SF", "week": 15, "kickoff": "2026-12-20T18:00:00Z", "side": "Over"}
    r = lambda pid, mk, line: {**base, "player_id": pid, "market": mk, "line": line}
    assert AG.result_of(r("p1", "pass_rush_yds", 269.5), done, stat, now) == (270.0, "win")
    assert AG.result_of(r("p1", "long_rec", 30.5), done, stat, now) == (31.0, "win")
    assert AG.result_of(r("p1", "long_rush", 5.5), done, stat, now) == (None, "void")             # no carry: not graded, as in the paper record
    assert AG.result_of(r("p3", "long_rec", 5.5), done, stat, now) == (None, "void")             # no stat row and no snap
    assert AG.result_of(r("p2", "long_rec", 5.5), done, stat, now) == (None, "pending")          # table lacks the column (no play-by-play)


def test_with_longest_adds_the_columns_and_is_a_noop_without_pbp():
    import polars as pl
    pw = pl.DataFrame({"game_id": ["g1", "g1"], "player_id": ["a", "b"], "week": [15, 15]})
    assert OC.with_longest(pw, None).columns == pw.columns
    pbp = pl.DataFrame({"game_id": ["g1"], "season_type": ["REG"], "two_point_attempt": [0], "passer_player_id": [None],
                        "receiver_player_id": ["a"], "rusher_player_id": [None], "complete_pass": [1], "rush_attempt": [0],
                        "receiving_yards": [22], "rushing_yards": [None]}, schema_overrides={"passer_player_id": pl.Utf8, "rusher_player_id": pl.Utf8, "rushing_yards": pl.Int64})
    out = OC.with_longest(pw, pbp).sort("player_id")
    assert out["long_rec"].to_list() == [22, None]


def test_b_flag_stays_on_b11_where_the_live_record_takes_b12():
    from nflbet.engine import paper as PP
    assert (AG.B12_FROM_WEEK, AG.B12_MARKETS) == (PP.LIVE_B12_FROM_WEEK, PP.LIVE_B12_MARKETS)       # two copies of one decision
    row = lambda e, w, m, s: {"engine": e, "week": w, "game_id": f"2026_{w}_BUF_MIA", "player_id": "p", "player": "P", "market": m, "line": 30.5,  # noqa: E731
                              "side": s, "all_in": 0.5, "book_fetched_utc": "2026-12-27T15:00:00Z" if w == 16 else "2026-12-20T15:00:00Z", "minutes_before_start": 180.0}
    fills = pl.DataFrame([row("B", 16, "pass_att", "Over"), row("B11", 16, "pass_att", "Under"), row("B", 16, "rec", "Over"), row("A", 16, "pass_att", "Over"),
                          row("B", 15, "pass_att", "Over")])
    d = AG.load_engines(fills, pl.DataFrame())
    got = {(r["src"], r["week"], r["market"], r["side"]) for r in d.iter_rows(named=True)}
    assert got == {("B", 16, "pass_att", "Under"), ("B", 16, "rec", "Over"), ("A", 16, "pass_att", "Over"), ("B", 15, "pass_att", "Over")}
