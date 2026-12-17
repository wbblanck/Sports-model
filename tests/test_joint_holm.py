"""One Holm family across the 18 nfelo tests: hand cases, the properties the amendment relies on (joint rejection implies
own-family rejection; pending p-values never un-reject), a planted signal and noise, and the ledger against the
registered family sizes."""
import numpy as np
import pytest

from nflbet.quant import joint_holm as J
from nflbet.quant import stats as S


def _row(i, test, p=None, status="done", family=None, B=4000):
    return {"id": f"T{test}.{i}", "test": str(test), "family": family or str(test), "status": status,
            "p_reported": "" if p is None else str(p), "resamples": str(B), "sidedness": "two-sided",
            "description": "x", "date_in": "", "note": ""}


def test_hand_case_three_statistics():
    rows = [_row("a", 1, 0.001), _row("b", 1, 0.02), _row("c", 1, 0.04)]
    out = {r["id"]: r for r in J.joint_holm(rows)}
    assert [out[k]["reject"] for k in ("T1.a", "T1.b", "T1.c")] == [True, True, True]
    assert out["T1.a"]["level"] == pytest.approx(0.05 / 3) and out["T1.c"]["level"] == pytest.approx(0.05)
    rows[1]["p_reported"] = "0.03"                       # .03 > .05/2 stops the chain: .04 fails too
    out = {r["id"]: r for r in J.joint_holm(rows)}
    assert [out[k]["reject"] for k in ("T1.a", "T1.b", "T1.c")] == [True, False, False]


def test_pending_enters_as_one_and_counts_toward_the_family():
    rows = [_row("a", 1, 0.0007)] + [_row(f"p{i}", 2, status="pending") for i in range(69)]
    assert len(rows) == 70
    out = {r["id"]: r for r in J.joint_holm(rows)}
    assert out["T1.a"]["level"] == pytest.approx(0.05 / 70)
    assert out["T1.a"]["reject"] is True                 # 0.0007 <= 0.000714
    assert all(not out[f"T2.p{i}"]["reject"] and out[f"T2.p{i}"]["p"] == 1.0 for i in range(69))
    rows[0]["p_reported"] = "0.0008"
    assert J.joint_holm(rows)[0]["reject"] is False      # 0.0008 > 0.000714


def test_reported_zero_enters_as_one_over_b_plus_one():
    assert J.entering_p(_row("a", 1, 0.0, B=10000)) == pytest.approx(1 / 10001)
    assert J.entering_p(_row("a", 1, 0.0, B=4000)) == pytest.approx(1 / 4001)
    assert J.entering_p(_row("a", 1, status="pending")) == 1.0


def test_ties_break_in_ledger_order():
    rows = [_row("a", 1, 0.01), _row("b", 2, 0.01), _row("c", 3, 0.5)]
    assert [r["id"] for r in J.joint_holm(rows)] == ["T1.a", "T2.b", "T3.c"]


def test_joint_rejection_implies_own_family_rejection_random():
    """The amendment's 'stricter, not looser' claim: no statistic is rejected jointly that its own family would not reject."""
    rng = np.random.default_rng(20261217)
    sizes = [4, 5, 6, 2, 5, 2, 2, 2, 1, 1, 1, 4, 6, 4, 4, 8, 4, 9]
    for _ in range(300):
        rows = []
        for t, n in enumerate(sizes, 1):
            for j in range(n):
                p = float(10 ** rng.uniform(-6, 0))      # log-uniform so small p-values are common
                rows.append(_row(f"s{j}", t, round(p, 8)))
        joint = {r["id"]: r["reject"] for r in J.joint_holm(rows)}
        own = J.own_family_holm(rows)
        for rid, rej in joint.items():
            if rej:
                assert own[rid][1], rid
        # joint level is never above the own level for the same statistic
        for r in J.joint_holm(rows):
            assert r["level"] <= own[r["id"]][0] + 1e-15


def test_pending_never_unrejects():
    """Holm is monotone: replacing a pending p (= 1) by any real p cannot turn an earlier rejection into a non-rejection."""
    rng = np.random.default_rng(7)
    for _ in range(300):
        rows = [_row(f"d{i}", 1, round(float(10 ** rng.uniform(-6, 0)), 8)) for i in range(10)]
        rows += [_row(f"p{i}", 2, status="pending") for i in range(60)]
        before = {r["id"]: r["reject"] for r in J.joint_holm(rows)}
        k = int(rng.integers(0, 60))
        rows[10 + k]["status"], rows[10 + k]["p_reported"] = "done", str(round(float(10 ** rng.uniform(-6, 0)), 8))
        after = {r["id"]: r["reject"] for r in J.joint_holm(rows)}
        for rid, rej in before.items():
            if rej:
                assert after[rid], rid


def test_planted_signal_found_and_noise_not():
    """70 statistics; three planted at p about 1e-6 are found, and with every p uniform the family-wise error stays near 0.05."""
    rng = np.random.default_rng(11)
    rows = [_row(f"s{i}", 1 + i // 4, round(float(rng.uniform(0.01, 1)), 6)) for i in range(70)]
    for i in (3, 20, 41):
        rows[i]["p_reported"] = "0.000001"
    out = {r["id"]: r["reject"] for r in J.joint_holm(rows)}
    assert all(out[rows[i]["id"]] for i in (3, 20, 41))
    assert sum(out.values()) == 3
    false = 0
    for _ in range(2000):
        noise = [_row(f"s{i}", 1, float(rng.uniform())) for i in range(70)]
        false += any(r["reject"] for r in J.joint_holm(noise))
    assert false / 2000 <= 0.075                          # nominal 0.05 plus Monte Carlo slack


def test_matches_the_shared_holm_helper():
    rows = [_row(f"s{i}", 1, p) for i, p in enumerate([0.0001, 0.0006, 0.004, 0.2, 0.9])]
    ref = S.holm_levels({r["id"]: float(r["p_reported"]) for r in rows}, 0.05)
    got = {r["id"]: (r["level"], r["reject"]) for r in J.joint_holm(rows)}
    assert got == ref


# ---- the real ledger ----------------------------------------------------------------------------------------------
REGISTERED_SIZES = {1: 4, 2: 5, 3: 6, 4: 2, 5: 5, 6: 2, 7: 2, 8: 2, 9: 1, 10: 1, 11: 1, 12: 4, 13: 6, 14: 4, 15: 4,
                    16: 8, 17: 4, 18: 9}


def test_ledger_has_the_registered_family_sizes():
    rows = J.load_ledger()
    assert J.family_sizes(rows) == REGISTERED_SIZES
    assert len(rows) == 70 == sum(REGISTERED_SIZES.values())
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == 70
    for r in rows:
        assert r["status"] in ("done", "pending", "untestable") and r["sidedness"] in ("one-sided", "two-sided")
        if r["status"] == "done":
            assert 0.0 <= float(r["p_reported"]) <= 1.0 and r["date_in"]
        else:
            assert r["p_reported"] == ""


def test_ledger_done_rows_and_own_family_verdicts_match_the_reports():
    rows = J.load_ledger()
    done = sorted(r["id"] for r in rows if r["status"] == "done")
    assert done == sorted(["T1.H1", "T1.H2", "T1.H3", "T1.H4", "T7.S1", "T7.S2", "T9.S", "T10.W",
                           "T14.T1", "T14.T2", "T14.T3", "T14.T4", "T15.H1", "T15.H2", "T15.H3", "T15.H4",
                           "T5.FG", "T5.PUNT", "T5.KO", "T5.MARGIN", "T5.SLOPE",
                           "T12.HM(L)", "T12.HM(R)", "T12.HQ(L)", "T12.HQ(R)",
                           "T16.M1", "T16.M2", "T16.M3", "T16.M4", "T16.Q1", "T16.Q2", "T16.Q3", "T16.Q4", "T6.P1", "T6.P2", "T8.P1", "T8.P2", "T4.P1", "T4.P2",
                           "T2.H1", "T2.H2", "T2.H3", "T2.H4", "T2.H5",
                           "T13.E1(A)", "T13.E2(A)", "T13.E3(A)", "T13.E1(B)", "T13.E2(B)", "T13.E3(B)",
                           "T3.O1-spread", "T3.O1-total", "T3.O2-spread", "T3.O2-total", "T3.O3-spread", "T3.O3-total",
                           "T17.PA-A", "T17.PA-B", "T17.EM-A", "T17.EM-B",
                           "T18.H1", "T18.H2", "T18.H3", "T18.H4", "T18.H5",
                           "T18.B-kneels", "T18.B-spikes", "T18.B-timeouts", "T18.B-onside", "T11.B"])
    own = J.own_family_holm(rows)
    assert {k for k, (_, rej) in own.items() if rej} == {"T1.H2", "T14.T1", "T5.PUNT", "T4.P1", "T2.H3",
                                                           "T13.E3(A)", "T13.E3(B)", "T3.O2-spread", "T17.PA-B",
                                                           "T18.H1", "T18.H4", "T18.H5", "T18.B-kneels", "T18.B-spikes",
                                                           "T18.B-timeouts"}   # as the reports state
    assert own["T1.H2"][0] == pytest.approx(0.0125) and own["T14.T1"][0] == pytest.approx(0.0125)
    assert own["T5.PUNT"][0] == pytest.approx(0.01)      # first step of a family of five
    assert own["T1.H4"][0] == pytest.approx(0.05 / 3) and own["T7.S2"][0] == pytest.approx(0.025)
    # every family that still has a pending statistic has no own verdict yet
    assert own["T3.O2-spread"][0] == pytest.approx(0.05 / 6)      # family of six
    assert own["T11.B"] == (0.05, False)                                           # family of one, p 0.315
    assert {k for k in own if k.startswith("T17.") and own[k][1]} == {"T17.PA-B"}   # as the report states
    assert own["T2.H3"][0] == pytest.approx(0.01) and "T2.H2" in own        # test 2: family of five once H2 ran (Amendment 3)
    assert own["T4.P1"][0] == pytest.approx(0.025)       # first Holm step of a family of two
    assert not any(own[k][1] for k in own if k.startswith("T8."))                   # test 8: inconclusive
    assert not any(own[k][1] for k in own if k.startswith("T6."))                   # test 6: inconclusive
    assert not any(own[k][1] for k in own if k.startswith("T16."))                  # test 16: nothing passes
    assert not any(own[k][1] for k in own if k.startswith("T12."))                  # test 12: nothing passes


def test_ledger_joint_result_today():
    res = J.joint_holm(J.load_ledger())
    assert {r["id"] for r in res if r["reject"]} == {"T14.T1", "T13.E3(A)", "T13.E3(B)", "T3.O2-spread",
                                                     "T18.H4", "T18.B-spikes", "T18.B-timeouts"}
    top = res[0]
    assert top["id"] == "T14.T1" and top["level"] == pytest.approx(0.05 / 70)
    assert all(r["p"] == 1.0 for r in res if r["status"] != "done")   # none left: all 70 have a p-value
    assert all(r["status"] == "done" for r in res)


def test_untestable_stays_in_the_joint_family_but_not_the_own_one():
    rows = [_row("a", 1, 0.02), _row("b", 1, status="untestable"), _row("c", 1, 0.9)]
    out = {r["id"]: r for r in J.joint_holm(rows)}
    assert out["T1.b"]["p"] == 1.0 and not out["T1.b"]["reject"] and out["T1.a"]["level"] == pytest.approx(0.05 / 3)
    assert set(J.own_family_holm(rows)) == {"T1.a", "T1.c"}
    assert J.own_family_holm(rows)["T1.a"][0] == pytest.approx(0.025)             # family of two, not three


def test_resolution_flag_is_descriptive_and_counts_draws():
    assert J.resolution_limited(_row("a", 1, 0.0005, B=2000))             # 1 draw of 2,000
    assert J.resolution_limited(_row("a", 1, 0.0, B=10000))
    assert not J.resolution_limited(_row("a", 1, 0.01, B=4000))           # 40 draws
    assert not J.resolution_limited(_row("a", 1, status="pending"))
    r = _row("a", 1, 0.0005, B=2000); r["resamples"] = "sign-flip"
    assert not J.resolution_limited(r)
    flagged = {r["id"] for r in J.load_ledger() if J.resolution_limited(r)}
    assert {"T14.T1", "T13.E3(A)", "T13.E3(B)", "T5.PUNT", "T3.O2-spread", "T18.H4"} <= flagged


def test_double_rule_matches_the_registered_two_sided_interval_rule():
    """Test 17's report prints one-sided shares; a two-sided interval at tail t passes iff share <= t, i.e. 2 x share <= 2t."""
    base = _row("a", 17, 0.0020, B=4000); base["p_rule"] = "double"
    assert J.entering_p(base) == pytest.approx(0.0040)
    big = _row("b", 17, 0.9305, B=4000); big["p_rule"] = "double"
    assert J.entering_p(big) == 1.0                                  # capped at 1
    zero = _row("c", 17, 0.0, B=4000); zero["p_rule"] = "double"
    assert J.entering_p(zero) == pytest.approx(2 / 4001)
    plain = _row("d", 17, 0.0020, B=4000)                            # no p_rule: as printed
    assert J.entering_p(plain) == pytest.approx(0.0020)
    # own family of four with the report's numbers: only the first Holm step (tail 0.00625 per side) passes
    rows = []
    for k, v in (("PA-A", 0.9305), ("PA-B", 0.0020), ("EM-A", 0.0147), ("EM-B", 0.0100)):
        r = _row(k, 17, v, B=4000); r["p_rule"] = "double"; rows.append(r)
    own = J.own_family_holm(rows)
    assert {k for k, (_, rej) in own.items() if rej} == {"T17.PA-B"}
