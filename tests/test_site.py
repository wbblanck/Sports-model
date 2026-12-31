"""The public dashboard page: every tab builds, every link lands, and nothing on it claims more than its record."""
import base64
import datetime as dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import polars as pl
import pytest

from nflbet import dashboard as D
from nflbet.site import field as F
from nflbet.site import grid as G
from nflbet.site import more, page, tabs, trade
from nflbet.site import parts as P
from nflbet.site import ui as U

NOW = dt.datetime(2026, 12, 23, 6, 24, tzinfo=dt.timezone.utc)
IDS = [t[0] for t in page.TABS]
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def data():
    return D.load()


@pytest.fixture(scope="module")
def doc(data):
    return page.html(data, NOW)


@pytest.fixture(scope="module")
def panes(doc):
    return dict(re.findall(r'<section class="pane" id="(\w+)"[^>]*>(.*?)</section>(?=<section class="pane"|</div></div><div class="ui eight">|</div><section class="more")', doc, re.S))


@pytest.fixture(scope="module")
def drawn(doc):
    """The data the script draws This week and Player props from."""
    return json.loads(re.search(r'id="trade-data">(.*?)</script>', doc, re.S).group(1))


def test_every_tab_renders_with_its_label(panes):
    assert list(panes) == IDS
    for t, h in panes.items():
        assert "could not be built" not in h, t
        assert h.count("<h1") == 1 and "Unvalidated" in h, t
        assert "None" not in re.findall(r">\s*(\w+)\s*<", h) and "nan" not in re.findall(r">([^<]*)<", h), t


def links(drawn):
    """Every details panel the two drawn pages can open."""
    return {k for p in drawn["picks"] + drawn["spreads"] for k in p["src"].values()} | {p["key"] for w in drawn["props"]["weeks"] for p in w["p"]}


def test_every_link_lands(doc, drawn):
    ids = set(re.findall(r'\bid="([^"]+)"', doc))
    assert set(page.ALIAS.values()) <= set(IDS)
    for h in re.findall(r'href="#([^"]+)"', doc):
        tab, _, model = h.partition("/m-")                        # All models with one model chosen
        assert tab in ids or tab in page.ALIAS, h
        assert not model or f'<option value="{P.esc(unquote(model))}">' in doc, h
    opened = set(re.findall(r'data-open="([^"$]+)"', doc))
    assert opened and not [o for o in opened if f"d-{o}" not in ids]
    assert all(f"d-{k}" in ids for k in links(drawn)), [k for k in links(drawn) if f"d-{k}" not in ids]
    for s in json.loads(re.search(r'id="find-data">(.*?)</script>', doc, re.S).group(1)):
        tab, _, pick = s["h"][1:].partition("/m-")[0].partition("/pick-")
        assert tab in ids and (not pick or f"d-{pick}" in ids), s


def test_ids_are_unique(doc):
    ids = re.findall(r'<(?!template)\w+[^>]*?\sid="([^"]+)"', re.sub(r"<script.*?</script>", "", doc, flags=re.S))
    assert len(ids) == len(set(ids)), {i for i in ids if ids.count(i) > 1}


def test_forecast_tab_has_nothing_that_looks_like_a_pick(panes):
    h = panes["tabpfn"]
    for mark in ('class="g row', "data-open", 'class="bar"', 'class="mk"', 'class="rs', 'class="p"', 'class="pk', 'class="gt"', 'class="eg', 'class="bl ', "good to", "Bet Now"):
        assert mark not in h, mark
    assert "No side, no price, no pick" in h


def test_shadow_record_is_kept_apart(panes):
    head, _, shadow = panes["engine"].partition('id="shadow"')
    assert "Engine B-1.2, " not in head and "T-props-2" not in re.sub(r"<p.*?</p>", "", head, flags=re.S)
    if shadow:
        assert "fewer weeks" in shadow


def test_page_loads_nothing_from_elsewhere(doc):
    code = re.sub(r'(?:src|href)="(?:\$\{photo\(p\)\}|logos\.css\?v=\w{8})"', "", doc)                                # saved beside the page: player photos in photos/, and the marks
    assert not re.search(r'<(?:script|img|iframe|link)[^>]+(?:src|href)="(?!data:)', code)
    assert not re.search(r"""url\((?!"?data:|\$\{small\(p\)|photos/|#|%23)|@import|fetch\(|XMLHttpRequest""", code)
    assert set(re.findall(r'["`(](\w+)/(?:s/)?\$\{f', doc)) <= {"photos"} and "photos/" in doc and "espncdn" not in doc
    assert "@" not in re.sub(r"<(script|style).*?</\1>", "", doc, flags=re.S)            # no address of any kind


def test_page_facts(doc):
    assert '<meta name="description"' in doc and 'rel="icon"' in doc and "<title>" in doc and 'lang="en"' in doc
    assert "lorem" not in doc.lower() and "todo" not in doc.lower()


def test_one_bad_tab_does_not_take_the_page_down(data, monkeypatch):
    def broken(c):
        raise ValueError("unreadable <file>")
    monkeypatch.setattr(more, "mix", broken)
    h = page.html(data, NOW)
    assert h.count("could not be built") == 1 and "classic.html" in h and h.count('class="pane"') == len(IDS)
    assert "unreadable <file>" not in h


def test_empty_season_still_builds(tmp_path):
    h = page.html(D.load(tmp_path), NOW)
    assert "could not be built" not in h
    assert h.count('class="pane"') == len(IDS) and h.endswith("</body></html>")


def test_line_geometry():
    assert P.at(0, 0.6) == P.LINE and P.at(0.6, 0.6) == 100 and P.at(-9, 0.6) >= 0
    up, dn = P.edge(0.5, 0.52, 0.55), P.edge(0.5, 0.48, 0.47)
    assert "+5.0" in up and 'class="tr up"' in up and "−3.0" in dn and 'class="tr dn"' in dn
    assert P.span_text(-0.13, -0.004) == "−13% to −0.4%" and P.span_text(-0.05, 0.06) == "−5% to +6%"


def test_good_to_price_is_where_the_weaker_check_ends():
    assert tabs.good_to({"_p": 0.574, "_fair": 0.568}) == "−131"


def test_no_timers():
    for f in (ROOT / ".github" / "workflows").glob("*.yml"):
        assert not re.search(r"^\s*schedule:", f.read_text(), re.M), f.name


def test_caveats_stay_on_the_page(doc, panes):
    assert "none is a recommendation" in doc
    assert "None is proven to make money" in panes["board"] and "adds no picks" in panes["board"] and "good to" not in panes["board"].lower()
    assert "Descriptive, no verdict yet" in panes["weather"] or "No pick is recorded" in panes["weather"]
    assert "will look good by luck" in panes["agreement"] and "will look good by luck" in panes["proptypes"] or "noise" in panes["proptypes"]
    assert "not a measured edge" in panes["mix"] and "line shopping, not a forecast" in panes["mix"]


def test_label_beside_a_mark_never_leaves_the_track():
    assert "right:60.00%" in P.tag(40, False, "−1") and f"left:{P.LINE}%" in P.tag(3, False, "−12") and "left:70.00%" in P.tag(70, True, "+3")


def test_interim_week_range_repeats():
    import polars as pl
    d = pl.DataFrame({"week": [1, 1, 2, 3, 3, 4, 5], "result": list("WLWLWLW"), "units": [0.9, -1.0, 0.8, -1.0, 1.1, -1.0, 0.7]})
    assert D.week_ci(d) == D.week_ci(d.sample(fraction=1, shuffle=True, seed=3).sort("week", descending=True))


def test_every_model_page_opens_with_its_finding(panes):
    for t in ("engine", "agreement", "proptypes", "trends", "tabpfn"):
        first = panes[t].index('class="acc')
        assert 'class="big"' in panes[t][first:first + 400], t
        assert first < (panes[t].index("<h2") if "<h2" in panes[t] else 10**9), t


def test_game_filter_matches_the_games_on_the_page(panes):
    opts = set(re.findall(r'<option value="([^"]+)"[^>]*>[A-Z]{2,3} at ', panes["mix"]))
    assert opts and opts == set(re.findall(r'data-g="([^"]+)"', panes["mix"]))


def test_stacked_tables_carry_their_labels():
    t = P.table(["Name", "Bets"], [["a", "1"]] * 9, cap=4)
    assert t.count('data-l="Bets"') == 9 and 'data-cap="4"' in t
    assert "data-cap" not in P.table(["Name", "Bets"], [["a", "1"]] * 5, cap=4)          # no button for one more row


def plays(gains, market="rush_yds"):
    who, col = F.CREDIT[market]
    base = {c: None for c in F.PBP}
    return pl.DataFrame([{**base, "game_id": "g", "week": 3, "play_id": i, "qtr": 1, "time": f"{14 - i}:00", "game_seconds_remaining": 3600 - 60 * (i + 1), "time_of_day": f"2026-09-20T17:0{i}:00Z",
                          "play_type": "run", who: "p", col: float(g)} for i, g in enumerate(gains)], infer_schema_length=None)


def test_a_climb_is_drawn_only_when_it_adds_up_to_the_graded_result():
    r = {"week": 3, "player_id": "p", "market": "rush_yds", "actual": 4}
    d = F.climb_data(plays([7, -3]), r)
    assert [q[2] for q in d["q"]] == [7.0, 4.0] and d["g"] == "g"
    assert F.climb_data(plays([7, -3]), {**r, "actual": 5}) is None                  # does not match the grade
    assert F.climb_data(None, r) is None and F.climb_data(plays([7]), {**r, "actual": None}) is None


def test_team_tiles_and_missing_teams(data):
    css = (page.ASSETS / "logos.css").read_text()
    assert all(f"\n.{t}{{" in css for t in F.TEAMS) and set(trade.NICK) == set(F.TEAMS)
    assert "tl WAS" in F.tile("WAS") and F.tile("LAR") == F.tile("LA") and F.tile("") == F.tile("XYZ")
    c = tabs.Ctx({**data, "stats": pl.DataFrame({"player_id": ["p", "p"], "week": [1, 9], "team": ["NYJ", "GB"]})}, NOW)
    r = {"team": "", "player_id": "p", "week": 5, "away": "NYJ", "home": "MIA"}
    assert c.team(r) == "NYJ" and c.team({**r, "week": 9}) == "" and c.team({**r, "team": "MIA"}) == "MIA"       # never a team that is not in the game


def test_player_props_page_adds_up_to_the_record(data, drawn, panes):
    s, P_ = D.summarize(D.with_probs(data["rec"])), drawn["props"]
    assert (P_["W"], P_["L"], P_["units"]) == (s["W"], s["L"], round(s["units"], 2)) and f'{s["W"]}–{s["L"]}' in panes["props"]
    assert sum(w["W"] for w in P_["weeks"]) == s["W"] and sum(w["L"] for w in P_["weeks"]) == s["L"] and len(P_["eq"]) == s["n"] == sum(k[1] + k[2] for k in P_["kinds"])
    assert P_["eq"][-1][4] == P_["units"] and abs(sum(q[3] for q in P_["eq"]) - s["units"]) < 0.005 * s["n"] + 1e-9
    assert sum(p["r"] in "WL" for w in P_["weeks"] for p in w["p"]) == s["n"]                    # shown with no play-by-play loaded
    assert panes["props"].count('class="rs W"') >= s["W"]                                          # and in the plain table a page without scripts shows


def test_every_recorded_side_is_on_the_board_at_its_own_price(data, drawn, panes):
    c = tabs.Ctx(data, NOW)
    for t in ("props", "ats", "mix", "outliers"):
        getattr(tabs if hasattr(tabs, t) else more, t)(c)
    lines = [k for g in drawn["games"] for k in g["p"] if k.startswith("ats-")]
    assert len({b["key"] for b in c.board}) == len(drawn["picks"]) + len(lines) == len({k for g in drawn["games"] for k in g["p"]}) == panes["board"].split("</table>")[0].count("<tr") - 1
    by = {b["open"]: b for b in c.board}
    for p in drawn["picks"]:
        b = by[p["key"]]
        assert P.odds(p["o"]) == b["price"] and (p["be"], p["p"]) == (b["p"][0], b["p"][2]) if b.get("p") else True
        assert all(q[-1][0] <= drawn["end"] for q in p["h"].values()), p["n"]                      # no price saved after the run the picks come from
        for v, o in p["px"]:
            if v in p["h"]:
                assert abs(trade.american(p["h"][v][-1][1]) - o) <= 1, (p["n"], v)                 # the chart ends at the price beside it
    assert not [p for p in drawn["picks"] if p["hi"] and p["p"] > p["be"]]                         # folded away only when the price is too high


def test_a_run_replaces_the_snapshot_it_was_made_from():
    c = type("C", (), {"board": [], "d": {}, "week": 1, "live": None})()
    x = trade.Prices(c, 100_000, 0)
    x.hist = {("a.player", "g", "rec", 4.5): {}}
    r = {"player": "A Player", "home": "GB", "away": "CHI", "market": "rec", "line": 4.5, "side": "under", "player_id": "p"}
    k = (trade.norm_name(r["player"]), trade.game_key("GB", "CHI"), "rec", 4.5)
    x.hist = {k: {"Novig": [[50_000, 0.40, 0.55], [89_000, 0.41, 0.56], [120_000, 0.1, 0.9]], "Kalshi": [[50_000, 0.4, None]]}}
    x.runs = {("p", "rec", "under", 4.5): {90_000: [("Novig", 0.57, 50.0, True), ("Kalshi", 0.6, 1.0, False)]}}
    x.book = {k: {"t": 7, "under": [[0.55, 20.0], [0.56, 0.4], [0.95, 9.0]], "over": []}}
    h, orders, at = x.of(r, [["Novig", trade.american(0.57)]])
    assert h == {"Novig": [[50_000, 0.55], [90_000, 0.57]]} and orders == [[0.55, 20.0]] and at == 7
    h, *_ = x.of(r, [["Novig", -150]])
    assert h["Novig"][-1] == [100_000, 0.6]


def test_team_records_count_regular_season_games_once():
    g = lambda i, h, a, hs, as_, t="REG": {"game_id": i, "season_type": t, "home_team": h, "away_team": a, "total_home_score": hs, "total_away_score": as_}
    r = trade.records(pl.DataFrame([g("1", "GB", "CHI", 0, 3), g("1", "GB", "CHI", 10, 3), g("2", "CHI", "GB", 7, 7), g("3", "GB", "CHI", 1, 0, "PRE")]))
    assert r["GB"] == [1, 0, 1] and r["CHI"] == [0, 1, 1] and r["DAL"] == [0, 0, 0] and trade.records(None) == {}


def test_photos_come_from_the_repo_and_a_new_player_has_none():
    known = json.loads((trade.PHOTOS / "players.json").read_text())
    pid = next(iter(known))
    name, files = trade.photos({pid, "00-none"}, False)
    assert name == {pid: known[pid]} and all(p.exists() for p in files.values()) and len(files) == 2
    assert all((trade.PHOTOS / f"{e}.webp").exists() and (trade.PHOTOS / "s" / f"{e}.webp").exists() for e in known.values())


def test_plain_tables_stay_when_the_drawn_pages_fail(data, monkeypatch):
    def broken(c):
        raise KeyError("x")
    monkeypatch.setattr(trade, "payload", broken)
    h = page.html(data, NOW)
    assert 'id="trade-data">{}<' in h and "could not be built" not in h and h.count('class="plain"') == 3


def test_the_previous_dashboard_links_back(data, tmp_path):
    page.write(tmp_path, data, NOW)
    assert (tmp_path / "classic.html").read_text().count('<a href="index.html"') == 1 and 'href="classic.html"' in (tmp_path / "index.html").read_text()
    marks = re.findall(r'<link rel="stylesheet" href="(\w+\.css)\?v=\w{8}">', (tmp_path / "index.html").read_text())
    assert marks == ["logos.css"] and (tmp_path / "logos.css").read_text() == (page.ASSETS / "logos.css").read_text()


def test_spreads_page_adds_up_to_the_record(data, drawn):
    g = data["ats_rec"].filter(pl.col("result_ats").is_in(["W", "L", "P"]), pl.col("label") == "Bet Now")
    a, u = drawn["ats"], float(g["units"].cast(pl.Float64).sum())
    assert {r: a[r] for r in "WLP"} == {r: g.filter(pl.col("result_ats") == r).height for r in "WLP"} and a["units"] == round(u, 2)
    graded = [q for q in a["eq"] if q[5] in ("W", "L")]
    assert len(graded) == a["W"] + a["L"] and a["eq"][-1][3] == a["units"] and abs(sum(q[2] for q in a["eq"]) - u) < 0.005 * len(a["eq"]) + 1e-9


def test_every_heat_map_figure_can_be_seen(panes):
    """A rule that hides one class once hid every gain on Prop types, because both used the same short name."""
    css = re.sub(r"/\*.*?\*/", "", "".join((page.ASSETS / f).read_text() for f in ("base.css", "trade.css", "more.css")), flags=re.S)
    hidden = {s.strip() for sel in re.findall(r"([^{}]+)\{[^{}]*display:none", css) for s in sel.split(",")}
    for t in ("proptypes", "agreement"):
        cells = re.findall(r'<td class="(hc[^"]*)"[^>]*><b>([^<]+)</b>', panes[t])
        assert any(v[0] == "+" for _, v in cells) and any(v[0] == "−" for _, v in cells)
        assert all(("neg0" in c.split()) == (v[0] == "−") for c, v in cells if v != "0%"), t
        used = {c for cl, _ in cells for c in cl.split()} | {"hm"}
        assert not [s for s in hidden if re.search(r"\.(%s)(?![\w-])" % "|".join(used), s.split()[-1])], t


def test_by_prop_headings_can_order_its_rows(panes):
    """more.js sorts the last tbody of a ranked chart by data-v, so the totals sit in their own tbody and every square carries its return."""
    charts = re.findall(r'<div class="hm tiles rank".*?</table>', panes["agreement"], re.S)
    assert len(charts) == 2                                                                        # cheapest and dearest price
    for h in charts:
        top, rest = re.findall(r"<tbody>(.*?)</tbody>", h, re.S)
        assert 'class="roll"' in top and 'class="roll"' not in rest
        squares = re.findall(r'<td class="hc[^>]*>', h)
        assert squares and all(" data-v=" in s for s in squares)
    assert "data-v" not in panes["proptypes"].split('<div class="hm tiles"')[1].split("</table>")[0]   # other charts stay as they were


def test_sortable_columns_carry_numbers():
    t = U.table(["Week", "Cost"], [["1", ("$1,200", 1200.0)], ["2", ("$90", 90.0)], ["3", ("–", None)]])
    assert "data-sortable" in t and 'data-v="1200.0"' in t and t.count("data-v") == 2
    assert "data-sortable" not in U.table(["Week"], [["1"], ["2"]])                              # nothing to sort


def test_a_running_total_ends_where_its_games_do():
    r = U.running([(9, "a", 1.0), (9, "b", -1.0), (10, "c", 0.5)], second=[1, 1, 1], name="x")
    assert r["p"][-1] == [3, 0.5] and r["v"] == [[0, 2, 0.0], [2, 3, 0.5]] and r["e"][-1] == [3, 3.0]


def test_unread_sources_say_so_without_an_age(data):
    c = tabs.Ctx(data, NOW)
    c._trend = {**c.trend, "fresh": [{"name": "Props mix run", "at": None, "age": None, "stale": True}]}
    assert "never" in more.trends(c)


def test_opening_another_spread_redraws_its_season_chart():
    """The right column is rebuilt with the pick, so both of its charts have to be drawn again."""
    js = (Path(more.__file__).parent / "assets" / "trade.js").read_text()
    side = next(x for x in js.split("\n") if x.startswith("const side = "))
    assert "drawPick(" in side and "drawSpreads(" in side


def test_menu_styles_leave_the_details_bar_alone():
    """The menu and the bar in a pick's details share a class name. A bare .bar rule hid the bar on phones."""
    css = (Path(more.__file__).parent / "assets" / "base.css").read_text()
    assert not re.search(r"(?<!nav)\.bar\b", css)


def test_the_stadium_seats_every_graded_props_mix_pick(data, drawn, panes):
    rec = data["mix_rec"].filter(pl.col("result").is_in(["W", "L"]))
    m = drawn["mix"]
    assert sum(w["W"] + w["L"] for w in m) == rec.height and sum(w["W"] for w in m) == rec.filter(pl.col("result") == "W").height
    assert abs(sum(w["u"] for w in m) - rec["units"].cast(pl.Float64).sum()) < .01
    assert f'{sum(w["W"] for w in m)}–{sum(w["L"] for w in m)}' in panes["mix"]                         # the record its own page shows
    for w in m:
        be = [-o / (100 - o) if o < 0 else 100 / (100 + o) for o in rec.filter(pl.col("week").cast(pl.Int64) == w["w"])["odds"].cast(pl.Float64)]
        assert abs(sum(be) - w["need"]) <= .051, w["w"]
    assert sum(w["open"] for w in m) == sum("mix" in p["src"] for p in drawn["picks"])


def test_every_game_to_come_has_a_block(drawn):
    """This week opens on the games, so a game nobody has a side in still needs its line and ours."""
    ids = [g["id"] for g in drawn["games"]]
    assert len(ids) == len(set(ids)) and {s["g"] for s in drawn["spreads"]} <= set(ids)


SIZES = {13, 14, 15, 16, 22, 44}


def test_text_keeps_to_the_sizes_in_design_md():
    """DESIGN.md, Type. The stadium's own lettering (bowl.css) is the one exception."""
    for f in ("base", "site", "trade", "more", "charts", "glass"):
        css = (page.ASSETS / f"{f}.css").read_text()
        found = {float(x) for x in re.findall(r"font(?:-size)?:[^;}]*?([\d.]+)px", css)}
        assert found <= SIZES, (f, found - SIZES)


def test_text_colors_can_be_read_on_every_ground():
    """4.5:1 for each text color on the page, a block, a band and a chosen row, dark and light."""
    css = (page.ASSETS / "base.css").read_text()
    dark, light = (dict(re.findall(r"--([\w]+):(#[0-9a-f]{3,6})\b", b)) for b in (css[css.index(":root{"):css.index(":root[data-theme=light]")], css[css.index(":root[data-theme=light]"):css.index("*{box-sizing")]))

    def lum(h):
        h = h[1:] if len(h) == 7 else "".join(c * 2 for c in h[1:])
        v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return sum(w * (x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4) for w, x in zip((.2126, .7152, .0722), v))
    for theme in (dark, {**dark, **light}):
        for fg in ("ink", "soft", "soft2", "up", "dn", "lt"):
            for bg in ("page", "bg", "band", "on"):
                a, b = sorted((lum(theme[fg]), lum(theme[bg])))
                assert (b + .05) / (a + .05) >= 4.5, (fg, theme[fg], bg, theme[bg])
        a, b = sorted((lum(theme["up"]), lum(theme["upbg"])))
        assert (b + .05) / (a + .05) >= 4.5


def test_backtests_show_the_audits_numbers_and_no_pick(panes):
    from nflbet.audit import board
    h, b = panes["backtests"], board.backtests()
    best, td = b["props"]["needs"][0], next(m for m in b["tds"]["models"] if m["name"] == "average of every model")["top10"]
    lead = re.findall(r'<p class="big">([^<]+)</p><p class="rt">([^<]+)<br>', h)
    assert lead == [(P.pct(best[k]["roi"]), f'{y}, {best[k]["bets"]:,} bets') for k, y in more.Y]
    for k, _ in more.Y:
        assert f'</span>{td[k]["model"] * 100:.1f}%' in h and f'</span>{td[k]["books"] * 100:.1f}%' in h
    # every model once, with both returns, in the order of its name and never sortable: the top of a sorted list would read as a pick
    part = h[h.index('id="models"'):h.index('id="rules"')]
    rows = [re.findall(r"<td[^>]*>(.*?)</td>", r) for r in re.findall(r"<tr>(<td.*?)</tr>", part)]
    ms = {m["name"]: m for m in b["props"]["models"]}
    assert len(rows) == len(ms) and [r[0] for r in rows] == sorted(ms, key=lambda n: (not n.startswith("average"), n.lower()))
    assert all(r[1:] == [more.result(ms[r[0]][k]) for k, _ in more.Y] for r in rows)
    # each prop type: the average of every model on its row, then every model by name when opened
    kinds = h[h.index('id="types"'):h.index('id="games"')] if h.index('id="types"') < h.index('id="games"') else h[h.index('id="types"'):]
    for x in b["types"]:
        at = kinds[kinds.index(f'<b>{x["name"]}</b>'):]
        head, body = at[:at.index("</summary>")], at[at.index("<tbody>"):at.index("</tbody>")]
        assert re.findall(r'</i>(.*?</span>)</span>', head) == [more.result(x["average"][k]) for k, _ in more.Y], x["name"]
        by = {m["name"]: m for m in x["models"]}
        got = [re.findall(r"<td[^>]*>(.*?)</td>", r) for r in re.findall(r"<tr>(<td.*?)</tr>", body)]
        assert [r[0] for r in got] == sorted(by, key=lambda n: (not n.startswith("average"), n.lower())), x["name"]
        assert all(r[1:] == [more.result(by[r[0]][k]) for k, _ in more.Y] for r in got), x["name"]
    # spreads, totals and moneylines: 2026 beside the longer record, then the winners each model picked beside the market's
    part = h[h.index('id="games"'):]
    ml, mean = b["moneylines"]["models"], lambda ms: next(m for m in ms if m["name"].startswith("average"))
    for n, ms, k in (("Spreads", b["games"]["spreads"], "y2014_24"), ("Totals", b["games"]["totals"], "y2014_24"), ("Moneylines", ml, "all")):
        at = part[part.index(f"<b>{n}</b>"):]
        assert re.findall(r'</i>(.*?</span>)</span>', at[:at.index("</summary>")]) == [more.result(mean(ms)["y2026"]), more.result(mean(ms)[k])], n
        assert at[:at.index("</tbody>")].count("<tr><td") == len(ms), n
    win = part[part.index("picking the winner"):]
    assert all(f'<b>{m["winners"]["model"] * 100:.1f}%</b>' in win for m in ml if m["winners"])
    assert "Nothing here passed its test" in part and "The 2014 to 2024 spread gain is a lead, not a finding" in part and "2025 is almost entirely missing" in part and "a lead, not a finding" in kinds
    assert "data-sortable" not in h and "carry no times" in h and "Nothing here is validated" in h


def test_a_backtest_is_colored_only_when_its_whole_range_is_on_one_side():
    x = {"bets": 47, "roi": 0.21, "lo": -1.5, "hi": 1.9}
    assert 'class=""' in more.result(x) and 'class="u"' in more.result({**x, "lo": 0.01}) and "no bets" in more.result({**x, "bets": 0, "roi": None}) and "too few" in more.result({**x, "lo": None, "hi": None})


def test_paper_rules_read_before_and_after_their_first_bet():
    from nflbet.audit import forward as FW, td_forward as TF
    r = {"id": "F1", "name": "Overs", "needs": "x", "rows": [], "tally": {"bets": 0, "open": 0, "voids": 0, "net_usd": 0.0}}
    assert "No bets yet" in more.paper_rule(r) and more.paper_bets([r]) == ""
    d = {"season": 2026, "week": 16, "player_id": "p", "player": "A B", "venue": "Novig", "be": 0.4, "p": 0.5, "moment": "2026-12-24T01:00:00Z"}
    p = pl.DataFrame({**d, "side": "under", "line": 55.5, "market": "rush_yds", "profit": [1.0, None], "result": ["win", None], "clv": [0.1, None]})
    one = more.paper_rule({**r, "tally": FW.tally(p)})
    assert "1–0" in one and "2 bets, 1 open" in one and "+$5.00 on paper" in one and "too few bets" in one and "nan" not in one
    t = pl.DataFrame({**d, "profit": [-1.0], "result": ["loss"]})
    td = more.paper_rule({**r, "id": "TD", "tally": TF.tally(t)})
    assert "0–1" in td and "−$5.00" in td and "prices needed 40.0%" in td
    assert "None finished" in more.paper_rule({**r, "tally": FW.tally(p.tail(1))})
    all_ = more.paper_bets([{**r, "rows": p.to_dicts()}, {**r, "id": "TD", "rows": t.to_dicts()}])
    assert "Every paper bet, 3" in all_ and "under 55.5" in all_ and "to score" in all_ and "Open" in all_ and "data-sortable" not in all_


def test_a_tabpfn_forecast_draws_its_saved_shape_and_no_line_to_beat(data, panes):
    fc = data["tabpfn"][0]
    rows = panes["tabpfn"].split('<li class="fc">')[1:]
    assert len(rows) == fc.filter(pl.col("market").is_in(["pass_att", "rush_att"])).height > 0
    x = [r for m in ("pass_att", "rush_att") for r in fc.filter(pl.col("market") == m).sort("mean", descending=True).to_dicts()]
    for r, row in zip(x, rows, strict=True):  # the tallest bar stands at the likeliest count
        chance = [p - q for p, q in zip(r["cdf"], [0, *r["cdf"]])]
        assert f"M{chance.index(max(chance))} 40V2h1" in row
    assert all('class="z"' not in r and 'class="u"' not in r and 'class="d"' not in r for r in rows)


def test_all_models_carries_every_saved_forecast_and_no_pick(data, panes):
    fc, man = data["all_models"]
    js = json.loads(more.every_model(data).removeprefix("window.EVERY=").removesuffix(";"))
    assert sorted(js["models"]) == man["models"] and js["hawk"] == len((more.HAWK | more.SLOW).keys() & set(man["models"]))
    want = {(r["market"], r["player_id"], r["model"]): r for r in fc.to_dicts()}
    seen = 0
    for m, s in js["stats"].items():
        for pid, _, _, _, avg, vals in s["rows"]:
            for n, v in [*zip(js["models"], vals), (more.AVERAGE, avg)]:
                r = want.get((m, pid, n))
                assert (r is None) == (v == -2)
                if r:
                    seen += 1
                    assert v == -1 and r["value"] == s["low"] if r["where"] == "low" else abs(v / s["k"] - r["value"]) <= 0.51 / s["k"]
    assert seen == fc.height
    h = panes["allmodels"]
    for mark in ("data-open", 'class="pk', 'class="gt', 'class="eg', 'class="bl ', "Bet Now"):
        assert mark not in h, mark
    assert "No side, no price, no pick" in h and all(f"<dt>{n}</dt>" in h or f">{n}</a></dt>" in h for n in [*more.HAWK, *more.SLOW]) and all(n in h for n in more.NEVER)


def test_retrained_market_hawk_models_take_the_place_of_the_first_versions(tmp_path):
    """The page's forecasts: every model once, the retrained ones where there are any, the rest untouched. The first versions' own file stays as saved."""
    import hashlib
    row = lambda model, v, m="rec": {"market": m, "game_id": "2026_16_A_B", "player_id": "p", "model": model, "value": v, "where": "", "player_name": "P", "team": "A"}
    wk = tmp_path / "2026_w16"
    wk.mkdir()
    pl.DataFrame([row("ridge_v3", 1.0), row("A-1.0", 2.0), row(more.AVERAGE, 3.0)]).write_parquet(wk / "forecasts.parquet")
    (wk / "manifest.json").write_text(json.dumps({"models": ["A-1.0", "ridge_v3"]}))
    assert D.model_forecasts(tmp_path)[0].height == 3 and "retrained" not in D.model_forecasts(tmp_path)[1]
    pl.DataFrame([row("ridge_v3", 5.0), row("tabpfn_v2", 6.0), row(more.AVERAGE, 7.0)]).write_parquet(wk / "retrained.parquet")
    (wk / "retrained.json").write_text(json.dumps({"models": ["ridge_v3", "tabpfn_v2"]}))
    fc, man = D.model_forecasts(tmp_path)
    assert dict(fc.select("model", "value").iter_rows()) == {"A-1.0": 2.0, "ridge_v3": 5.0, "tabpfn_v2": 6.0, more.AVERAGE: 7.0} and man["models"] == ["A-1.0", "ridge_v3", "tabpfn_v2"]
    for f in (ROOT / "data" / "live" / "model_forecasts").glob("*_w*/retrained.json"):
        r, first = json.loads(f.read_text()), json.loads((f.parent / "manifest.json").read_text())
        assert r["sha256"] == hashlib.sha256((f.parent / "retrained.parquet").read_bytes()).hexdigest() and r["beside"] == first["sha256"] == hashlib.sha256((f.parent / "forecasts.parquet").read_bytes()).hexdigest()


def test_tabfm_joins_all_models_and_the_new_input_versions_get_their_own_view(tmp_path):
    """TabFM is one more model outside the average. The versions with 22 more inputs sit apart, under the same names, with their own average."""
    row = lambda model, v: {"market": "rec", "game_id": "2026_17_A_B", "player_id": "p", "model": model, "value": v, "where": "", "player_name": "P", "team": "A"}
    wk = tmp_path / "2026_w17"
    wk.mkdir()
    pl.DataFrame([row("ridge_v3", 1.0), row("A-1.0", 2.0), row(more.AVERAGE, 3.0)]).write_parquet(wk / "forecasts.parquet")
    (wk / "manifest.json").write_text(json.dumps({"week": 17, "models": ["A-1.0", "ridge_v3"]}))
    pl.DataFrame([row("TabFM", 9.0), row("TabFM + new inputs", 8.0), row("ridge_v3 + new inputs", 4.0), row(more.AVERAGE + " + new inputs", 5.0)]).write_parquet(wk / "newinputs.parquet")
    (wk / "newinputs.json").write_text(json.dumps({"saved_utc": "2026-12-30T20:00:00+00:00"}))
    fc, man = D.model_forecasts(tmp_path)
    assert man["models"] == ["A-1.0", "TabFM", "ridge_v3"] and dict(fc.select("model", "value").iter_rows())[more.AVERAGE] == 3.0
    js = json.loads(more.every_model({"all_models": (fc, man)}).removeprefix("window.EVERY=").removesuffix(";"))
    one = lambda v: (v["models"], v["stats"]["rec"]["rows"][0][4:])
    assert one(js) == (["ridge_v3", "A-1.0", "TabFM"], [30, [10, 20, 90]])
    assert one(js["new"]) == (["ridge_v3", "TabFM"], [50, [40, 80]])


def test_depth_fix_lines_replace_only_their_own_model_player_and_market(tmp_path):
    """scripts/depth_fix_week.py: a fixed line takes the place of the saved one; the same model's other players and markets, and every other model, stay."""
    import hashlib
    row = lambda model, v, player="p", m="pass_att": {"market": m, "game_id": "2026_17_A_B", "player_id": player, "model": model, "value": v, "where": "", "player_name": player, "team": "A"}
    wk = tmp_path / "2026_w17"
    wk.mkdir()
    pl.DataFrame([row("B-1.2", 1.0), row("B-1.2", 2.0, "q"), row("B-1.2", 3.0, m="rec"), row("A-1.0", 4.0), row(more.AVERAGE, 5.0)]).write_parquet(wk / "forecasts.parquet")
    (wk / "manifest.json").write_text(json.dumps({"models": ["A-1.0", "B-1.2"]}))
    assert "depthfix" not in D.model_forecasts(tmp_path)[1]
    pl.DataFrame([row("B-1.2", 10.0), row(more.AVERAGE, 50.0)]).write_parquet(wk / "depthfix.parquet")
    sha = hashlib.sha256((wk / "forecasts.parquet").read_bytes()).hexdigest()
    (wk / "depthfix.json").write_text(json.dumps({"starters": [{"name": "p", "team": "A"}], "beside": {"forecasts.parquet": "made from an earlier save"}}))
    assert "depthfix" not in D.model_forecasts(tmp_path)[1]                 # a fix made from an earlier save of the week is not laid over the new one
    (wk / "depthfix.json").write_text(json.dumps({"starters": [{"name": "p", "team": "A"}], "beside": {"forecasts.parquet": sha}}))
    fc, man = D.model_forecasts(tmp_path)
    got = {(r["model"], r["player_id"], r["market"]): r["value"] for r in fc.iter_rows(named=True)}
    assert got == {("B-1.2", "p", "pass_att"): 10.0, ("B-1.2", "q", "pass_att"): 2.0, ("B-1.2", "p", "rec"): 3.0, ("A-1.0", "p", "pass_att"): 4.0, (more.AVERAGE, "p", "pass_att"): 50.0}
    assert man["depthfix"]["starters"] and man["models"] == ["A-1.0", "B-1.2"]
    for f in (ROOT / "data" / "live" / "model_forecasts").glob("*_w*/depthfix.json"):
        r = json.loads(f.read_text())
        assert r["sha256"] == hashlib.sha256((f.parent / "depthfix.parquet").read_bytes()).hexdigest()
        assert all(v == hashlib.sha256((f.parent / n).read_bytes()).hexdigest() for n, v in r["beside"].items())


def test_the_backup_game_fix_goes_over_the_depth_chart_fix_and_names_its_quarterbacks(tmp_path, data):
    import hashlib
    row = lambda model, v, player="p", m="pass_att": {"market": m, "game_id": "2026_17_A_B", "player_id": player, "model": model, "value": v, "where": "", "player_name": player, "team": "A"}
    wk = tmp_path / "2026_w17"
    wk.mkdir()
    sha = lambda n: hashlib.sha256((wk / n).read_bytes()).hexdigest()
    pl.DataFrame([row("player_sim", 1.0), row("player_sim", 2.0, "q"), row("player_sim", 3.0, m="rush_att"), row(more.AVERAGE, 4.0), row(more.AVERAGE, 5.0, "q")]).write_parquet(wk / "forecasts.parquet")
    (wk / "manifest.json").write_text(json.dumps({"models": ["player_sim"]}))
    pl.DataFrame([row(more.AVERAGE, 40.0), row(more.AVERAGE, 50.0, "q")]).write_parquet(wk / "depthfix.parquet")
    (wk / "depthfix.json").write_text(json.dumps({"starters": [], "beside": {"forecasts.parquet": sha("forecasts.parquet")}}))
    pl.DataFrame([row("player_sim", 10.0), row(more.AVERAGE, 400.0)]).write_parquet(wk / "backupfix.parquet")
    rec = {"starters": [{"name": "p", "team": "A"}], "beside": {n: sha(n) for n in ("forecasts.parquet", "depthfix.parquet")}}
    (wk / "backupfix.json").write_text(json.dumps(rec | {"beside": {"depthfix.parquet": "made from an earlier save"}}))
    assert "backupfix" not in D.model_forecasts(tmp_path)[1]
    (wk / "backupfix.json").write_text(json.dumps(rec))
    fc, man = D.model_forecasts(tmp_path)
    got = {(r["model"], r["player_id"], r["market"]): r["value"] for r in fc.iter_rows(named=True)}
    assert got == {("player_sim", "p", "pass_att"): 10.0, ("player_sim", "q", "pass_att"): 2.0, ("player_sim", "p", "rush_att"): 3.0, (more.AVERAGE, "p", "pass_att"): 400.0, (more.AVERAGE, "q", "pass_att"): 50.0}
    assert man["backupfix"]["starters"] == rec["starters"]
    for f in (ROOT / "data" / "live" / "model_forecasts").glob("*_w*/backupfix.json"):
        r, x = json.loads(f.read_text()), pl.read_parquet(f.parent / "backupfix.parquet")
        assert r["sha256"] == hashlib.sha256((f.parent / "backupfix.parquet").read_bytes()).hexdigest() and r["by_line_sha256"] == hashlib.sha256((f.parent / "backupfix_by_line.parquet").read_bytes()).hexdigest()
        assert all(v == hashlib.sha256((f.parent / n).read_bytes()).hexdigest() for n, v in r["beside"].items())
        sims, only = {"player_sim", "player_sim_recalibrated", "game_sim_props"}, {s["player_id"] for s in r["added"]}
        usual, extra = x.filter(~pl.col("player_id").is_in(only)), x.filter(pl.col("player_id").is_in(only), ~pl.col("model").is_in(sims))
        assert set(usual["model"]) == sims | {more.AVERAGE} and set(x["market"]) == {"pass_att", "pass_cmp", "pass_yds", "pass_rush_yds"}
        assert set(x["player_id"]) == {s["player_id"] for s in r["starters"]} | only
        # starters the page's rule leaves out: the tested models on the tested props, one average each, and none without them
        for (p, m), g in extra.group_by("player_id", "market"):
            assert (g["model"] == more.AVERAGE).sum() == 1 and g["model"].n_unique() == g.height == r["tested"][m] + 1 and r["tested"][m] == (42 if m == "pass_cmp" else 43)


def test_a_player_without_an_average_stands_by_the_models_he_has():
    row = lambda model, v, player: {"market": "pass_att", "game_id": "2026_17_A_B", "player_id": player, "model": model, "value": v, "where": "", "player_name": player, "team": "A"}
    fc = pl.DataFrame([row("player_sim", 30.0, "high"), row(more.AVERAGE, 30.0, "high"), row("player_sim", 20.0, "none"), row("player_sim", 10.0, "low"), row(more.AVERAGE, 10.0, "low")])
    rows = more.one_view(fc, ["player_sim"])["stats"]["pass_att"]["rows"]
    assert [r[1] for r in rows] == ["high", "none", "low"] and rows[1][4] == -2


def test_simulator_page_shows_forecasts_without_a_line_to_beat(data, panes):
    h = panes["simulator"]
    v = data["sim_tests"]["versions"]["mean_miss"]
    assert f'{v["next"]["margin"]:.2f}' in h and f'{v["older"]["total"]:.2f}' in h and "has not beaten the closing line" in h and "Closing line" in h
    for mark in ("data-open", 'class="eg', 'class="bl ', "Bet Now"):
        assert mark not in h, mark
    games = pl.DataFrame([{"run_utc": run, "week": "17", "game_id": "g", "start_time": "2027-01-03T18:00:00Z", "home": "PHI", "away": "HOU",
                           "margin_v2": m, "total_v2": "41.5", "margin_v1": "-1.0", "total_v1": "42.0"}
                          for run, m in (("2027-01-02T10:00:00Z", "1.0"), ("2027-01-03T10:00:00Z", "3.1"), ("2027-01-03T19:00:00Z", "9.0"))])
    rows = more.sim_rows(games, pl.DataFrame())
    assert [r["margin"] for r in rows] == [3.1] and rows[0]["result"] is None
    assert more.by(3.1, "PHI", "HOU") == "PHI by 3.1" and more.by(-1.0, "PHI", "HOU") == "HOU by 1" and more.by(0.02, "PHI", "HOU") == "Even"


def test_the_retro_game_replays_saved_games_and_picks_no_side(data, panes):
    w, h = data["sim_replays"], panes["simulator"]
    assert [m for m in re.findall(r'<option value="([^"]+)"', h) if "_" in m] == [g["id"] for g in w["games"]]
    js = more.retro_file(data)
    kept = json.loads(js[len("window.RETRO="):js.index(";\n")])
    assert kept["sims"] == w["sims"] and [(g["win"], g["runs"]) for g in kept["games"]] == [(g["win"], g["runs"]) for g in w["games"]]
    assert "one whole game our simulator played" in h and "no side is picked" in h
    assert all(g["players"] and g["kickers"] for g in kept["games"]) and "data-box hidden" in h and "read them as a story, not a forecast" in h
    assert more.retro({}) == "" and more.retro_file({}) == "window.RETRO=null;"
    assert set(re.findall(r"\b([A-Z]{2,3}): \"[0-9a-f]", js)) == set(trade.NICK)                     # every team has a shirt


def test_a_models_own_line_is_where_over_and_under_are_even():
    sys.path.insert(0, str(ROOT / "scripts"))
    from model_forecasts import own_line
    row = lambda who, ps, m="rec": [{"market": m, "game_id": "g", "player_id": who, "model": "x", "line": i + .5, "p": p} for i, p in enumerate(ps)]
    got = {r["player_id"]: (r["value"], r["where"]) for r in own_line(pl.DataFrame(row("mid", [.9, .6, .4]) + row("low", [.4, .2]) + row("high", [.9, .8]) + row("int", [.3, .1], "pass_int") + row("td", [.7, .25], "pass_td"))).to_dicts()}
    assert got == {"mid": (pytest.approx(2.0), ""), "low": (.5, "low"), "high": (1.5, "high"), "int": (.3, "chance"), "td": (.25, "chance")}


def test_the_page_stays_under_400_kb_zipped(doc):
    import gzip
    assert len(gzip.compress(doc.encode())) < 400_000


def test_drag_chart_holds_every_graded_pick_once(data, panes):
    """The squares behind "Do bigger edges win more?" add up to the trackers' own records, and the numbers under it add up to the squares."""
    e = more.edge_picks(data)
    mix, ats = data["mix_rec"], data["ats_rec"]
    for k, rec, col in (("mix", mix, "result"), ("ats", ats, "result_ats")):
        g, p = rec.filter(pl.col(col).is_in(["W", "L"])), e[k]["p"]
        assert len(p) == g.height and sum(q[1] > 0 for q in p) == (g[col] == "W").sum(), k
        assert abs(sum(q[1] for q in p) - g["units"].cast(pl.Float64).sum()) < 0.0001 * len(p) and {q[3] for q in p} == set(range(e[k]["g"])), k
        assert e[k]["lo"] <= min(q[0] for q in p) and e[k]["lo"] < e[k]["a"] < e[k]["hi"], k
        w, l = map(sum, zip(*((int(a), int(b)) for a, b in re.findall(r"<td>(\d+)–(\d+)</td>", more.edge_table(e[k])))))
        assert (w, l) == ((g[col] == "W").sum(), (g[col] == "L").sum()), k
    assert 'class="sift"' in panes["trends"] and "this is not a test" in panes["trends"]
    empty = {"mix_rec": mix.clear(), "ats_rec": ats.clear()}
    assert more.edge_picks(empty) == {}


def test_glass_stays_off_figures_and_has_a_solid_fallback():
    css = re.sub(r"/\*.*?\*/", "", (page.ASSETS / "glass.css").read_text(), flags=re.S)
    assert "prefers-reduced-transparency" in css and "@supports not" in css
    assert not re.search(r"\.(sec|tbl|cols|acc|pk|fo|pc|fg)\b", css)


def test_every_model_by_prop_reads_the_saved_tests_and_picks_no_side(panes):
    """Prop types' second chart. The All props figures are docs/edge_audit/report_tables.md's own."""
    g = json.loads(G.file()[len("window.GRID="):-1])
    both = {y: g["views"][f"both|{y}"]["own"] for y in G.YEARS}
    assert both["2025"]["A-1.0"]["all"][:2] == [1.7, 538] and both["2026"]["A-1.0"]["all"][:2] == [-10.5, 334]
    assert both["2025"]["CatBoost"]["all"][:2] == [6.8, 535] and both["2026"]["c2"]["all"][:2] == [4.9, 366]
    for view in g["views"].values():
        for cells in (c for own in view.values() for row in own.values() for c in row.values()):
            roi, n, won, lost, mark, *rng = cells
            assert won + lost <= n and mark in (-1, 0, 1, 2) and (mark == 2 or n >= 30)
            assert mark != 1 or rng[0] >= 0                                  # the range shown is rounded, the mark is not
            assert mark != -1 or rng[1] <= 0
    assert set(g["together"]) <= set(both["2025"]) and set(g["untested"]).isdisjoint(g["accuracy"]) and g["unpriced"]
    assert 'data-grid' in panes["proptypes"] and "Every model, every prop" in panes["proptypes"]
    assert G.file(page_data={"all_models": 5}) == "window.GRID=null;"


def test_weeks_since_the_audit_have_their_own_view_and_mark_nothing(panes):
    files = G.later()
    g = json.loads(G.file()[len("window.GRID="):-1])
    cells = [c for v in g["views"]["both|later"].values() for row in v.values() for c in row.values()]
    assert g["later"]["label"] == G.later_label(files) and G.later_label(files) in panes["proptypes"]
    assert ("TabFM" in g["later"]["missing"]) != any("TabFM" in f["views"]["both|own"] for f in files)      # named as missing until a week has it
    slow = json.loads((G.BT.parent / "live/model_forecasts/2026_w16/slow_by_model_rebuilt_after_games.json").read_text())["models"]
    made_after = [*slow, "A-1.0, B-1.1 and T-props-2 all"]                                                  # the row built from T-props-2 too
    assert sorted(files[0]["rebuilt"]) == sorted(made_after) and all(g["later"]["rebuilt"][m] == [16] and m in g["views"]["both|later"]["own"] for m in made_after)
    assert set(g["later"]["rebuilt"]) == set(made_after) and not set(made_after) & set(g["later"]["missing"])
    assert cells and all(len(c) == 5 and c[4] == 2 for c in cells)                                # under 5 weeks: faded, no range, never above or below
    a = files[0]["views"]["both|own"]["mkt"]["all"]
    if len(files) == 1:
        assert g["views"]["both|later"]["own"]["mkt"]["all"][:4] == [round(100 * a[3] / a[0], 1), *a[:3]]
    for f in files:                                                        # one bet per prop, so a model's props add up to its total
        for by in f["views"]["both|own"].values():
            assert [sum(c[i] for k, c in by.items() if k not in ("all", "tds")) for i in range(3)] == by["all"][:3]
        assert f["td_from"] and any("tds" in by for by in f["views"]["both|own"].values())        # touchdowns have their own column, outside All props
        assert not any("tds" in by for by in f["views"]["both|mixed"].values())


def test_2026_so_far_adds_the_weeks_and_keeps_the_audits_range(panes):
    files, v = G.later(), G.returns()
    assert f'<option value="season">{G.season_label(files)}</option>' in panes["proptypes"] and G.season_label(files) .startswith("2026 so far, weeks 5 to ")
    assert G.season_label([{"week": 16}, {"week": 17}]) == "2026 so far, weeks 5 to 17" and G.season_label([{"week": 16}, {"week": 18}]) == "2026 so far, weeks 5 to 15, 16, 18"
    alone, off = G.season([]), []                                          # the totals file by itself gives back the audit's own squares, range included
    for show in G.GROUPS:
        for version in ("own", "mixed"):
            a, b = alone[f"{show}|{version}"], v[f"{show}|2026"][version]
            assert {(m, p) for m, r in a.items() for p in r} == {(m, p) for m, r in b.items() for p in r}
            off += [(show, version, m, p) for m, r in a.items() for p, c in r.items() if c[1:] != b[m][p][1:] or abs(c[0] - b[m][p][0]) > .11]
            for m, r in v[f"{show}|season"][version].items():              # and with the weeks since, bets and money add up
                for p, c in r.items():
                    x, y = a.get(m, {}).get(p, [0] * 5), v[f"{show}|later"][version].get(m, {}).get(p, [0] * 5)
                    assert c[1:4] == [x[i] + y[i] for i in (1, 2, 3)] and abs(c[0] * c[1] - x[0] * x[1] - y[0] * y[1]) < .11 * c[1] + .01
    assert set(off) == {("model", "mixed", m, p) for m, p in (("kalman_gs_v1", "all"), ("kalman_gs_v1", "rec_yds"), ("oa_mkt", "all"), ("oa_mkt", "pass_att"))}


def test_the_bets_behind_each_square_add_up_to_it():
    """Tapping a square lists its bets (grid.bet_files); they are the bets the square counted."""
    g = json.loads(G.file()[len("window.GRID="):-1])
    files, off = G.bet_files(), set()
    for name, script in files.items():
        view, body = name[len("bets-"):-len(".js")], json.loads(script.split("]=", 1)[1][:-1].replace("<\\/", "</"))
        rows, keys = body["b"], body["k"]
        assert not any("price" in k or "odds" in k for k in body)
        for show in G.GROUPS:
            for version, models in g["views"][f"{show}|{view}"].items():
                for model, cells in models.items():
                    bits = base64.b64decode(body["m"].get(f"{show}|{version}|{model}", ""))
                    mine = [r for i, r in enumerate(rows) if i >> 3 < len(bits) and bits[i >> 3] >> (i & 7) & 1]
                    for prop, c in cells.items():
                        on = [r for r in mine if (keys[r[3]] != "tds" if prop == "all" else keys[r[3]] == prop)]
                        if [len(on), sum(r[6] == 1 for r in on), sum(r[6] == 0 for r in on)] != c[1:4]:
                            assert abs(len(on) - c[1]) <= 1, (view, show, version, model, prop, len(on), c[:4])
                            off.add((view, show, version, model, prop))
    assert set(files) == {"bets-2025.js", "bets-2026.js", "bets-later.js", "bets-season.js"}
    # the mixed version's weights are read back from a rounded file, which moves one bet in these four squares; the pop-up says so
    assert off == {("2026", "model", "mixed", m, p) for m, p in (("kalman_gs_v1", "all"), ("kalman_gs_v1", "rec_yds"), ("oa_mkt", "all"), ("oa_mkt", "pass_att"))}


def test_bet_lists_are_one_bit_a_bet():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import grid_week as W
    x = pl.DataFrame({"group": ["both"] * 3, "version": ["own"] * 3, "model": ["a", "a", "b"], "season": [2026] * 3, "week": [16, 15, 16], "game_id": ["g2", "g1", "g2"],
                      "player_id": ["p1", "p2", "p1"], "market": ["rec"] * 3, "line": [4.5, 2.5, 4.5], "side": ["over", "under", "over"], "result": ["win", "loss", "win"]})
    bets, models = W.packed(x, {"p1": "One Player", "p2": "Two Player"})
    assert bets.rows() == [(2026, 16, "One Player", "rec", 4.5, "over", "win"), (2026, 15, "Two Player", "rec", 2.5, "under", "loss")]
    assert {m: b for _, _, m, b in models.iter_rows()} == {"a": bytes([3]), "b": bytes([1])}


def test_earlier_weeks_of_the_props_mix_are_files_that_add_up_to_the_record(data, tmp_path):
    """Each earlier week's rows are written beside the page, one row a recorded pick, and the page offers exactly those weeks and this one."""
    page.write(tmp_path, {**data, "mix_now": pl.DataFrame(), "photo_fetch": False}, NOW)
    rec = data["mix_rec"].with_columns(pl.col("week").cast(pl.Int64))
    now = int(data["mix_runs"]["week"].cast(pl.Int64).max())
    weeks = sorted(set(rec["week"]) - {now})
    assert weeks and sorted(int(f.stem.split("-")[1]) for f in tmp_path.glob("picks-*.js")) == weeks
    index = (tmp_path / "index.html").read_text()
    menu = re.search(r'data-sel="week"[^>]*>(.*?)</select>', index, re.S).group(1)
    assert [int(v) for v in re.findall(r'value="(\d+)"', menu)] == sorted({*weeks, now}) and f'value="{now}" selected' in menu
    for w in weeks:
        rows = json.loads(re.search(r'\["\d+"\]=(.*);$', (tmp_path / f"picks-{w}.js").read_text(), re.S).group(1))
        x = rec.filter(pl.col("week") == w)
        got = re.findall(r'class="pk" data-k="(\w+)" data-res="(\w*)" data-u="([^"]*)"', rows)
        assert sorted((k, r) for k, r, _ in got) == sorted(x.select("market", "result").iter_rows()), w
        assert sum(float(u) for *_, u in got if u) == pytest.approx(x["units"].cast(pl.Float64).sum()), w
        assert rows.count('<details class="wg">') == x.select("start_time", "away", "home").n_unique() and "data-ph=" not in rows, w
