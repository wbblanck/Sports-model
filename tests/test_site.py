"""The public dashboard page: every tab builds, every link lands, and nothing on it claims more than its record."""
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from nflbet import dashboard as D
from nflbet.site import page, tabs
from nflbet.site import parts as P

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
    return dict(re.findall(r'<section class="pane" id="(\w+)"[^>]*>(.*?)</section>(?=<section class="pane"|</main>)', doc, re.S))


def test_every_tab_renders_with_its_label(panes):
    assert list(panes) == IDS
    for t, h in panes.items():
        assert "could not be built" not in h, t
        assert h.count("<h1") == 1 and "Unvalidated" in h, t
        assert "None" not in re.findall(r">\s*(\w+)\s*<", h) and "nan" not in re.findall(r">([^<]*)<", h), t


def test_every_link_lands(doc):
    ids = set(re.findall(r'\bid="([^"]+)"', doc))
    assert set(page.ALIAS.values()) <= set(IDS)
    for h in re.findall(r'href="#([^"]+)"', doc):
        assert h in ids or h in page.ALIAS, h
    opened = set(re.findall(r'data-open="([^"]+)"', doc))
    assert opened and not [o for o in opened if f"d-{o}" not in ids]
    for s in json.loads(re.search(r'id="find-data">(.*?)</script>', doc, re.S).group(1)):
        tab, _, pick = s["h"][1:].partition("/pick-")
        assert tab in ids and (not pick or f"d-{pick}" in ids), s


def test_ids_are_unique(doc):
    ids = re.findall(r'<(?!template)\w+[^>]*?\sid="([^"]+)"', re.sub(r"<script.*?</script>", "", doc, flags=re.S))
    assert len(ids) == len(set(ids)), {i for i in ids if ids.count(i) > 1}


def test_forecast_tab_has_nothing_that_looks_like_a_pick(panes):
    h = panes["tabpfn"]
    for mark in ('class="g row', "data-open", 'class="bar"', 'class="mk"', 'class="rs', 'class="p"', "good to", "Bet Now"):
        assert mark not in h, mark
    assert "No side, no price, no pick" in h


def test_shadow_record_is_kept_apart(panes):
    head, _, shadow = panes["engine"].partition('id="shadow"')
    assert "Engine B-1.2, " not in head and "T-props-2" not in re.sub(r"<p.*?</p>", "", head, flags=re.S)
    if shadow:
        assert "fewer weeks" in shadow


def test_page_loads_nothing_from_elsewhere(doc):
    assert not re.search(r'<(?:script|img|iframe|link)[^>]+(?:src|href)="(?!data:)', doc)
    assert not re.search(r"url\((?!data:)|@import|fetch\(|XMLHttpRequest", doc)
    assert "@" not in re.sub(r"<(script|style).*?</\1>", "", doc, flags=re.S)            # no address of any kind


def test_page_facts(doc):
    assert '<meta name="description"' in doc and 'rel="icon"' in doc and "<title>" in doc and 'lang="en"' in doc
    assert "lorem" not in doc.lower() and "todo" not in doc.lower()


def test_one_bad_tab_does_not_take_the_page_down(data, monkeypatch):
    def broken(c):
        raise ValueError("unreadable <file>")
    monkeypatch.setattr(tabs, "mix", broken)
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
        first = panes[t].index('class="ev')
        assert 'class="rec"' in panes[t][first:first + 400], t
        assert first < (panes[t].index("<h2") if "<h2" in panes[t] else 10**9), t


def test_game_filters_match_the_games_on_the_page(doc, panes):
    for t in ("board", "mix"):
        opts = set(re.findall(r'<option value="([^"]+)">[A-Z]{2,3} at ', panes[t]))
        assert opts and opts == set(re.findall(r'data-g="([^"]+)"', panes[t])), t


def test_stacked_tables_carry_their_labels():
    t = P.table(["Name", "Bets"], [["a", "1"]] * 9, cap=4)
    assert t.count('data-l="Bets"') == 9 and 'data-cap="4"' in t
    assert "data-cap" not in P.table(["Name", "Bets"], [["a", "1"]] * 5, cap=4)          # no button for one more row
