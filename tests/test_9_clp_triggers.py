"""STEP 11 – fully custom payment plans: all trigger types give exactly the same cash as the Excel model.

data/Excel_CLP_Trigger_Check.xlsx is the Excel sample with the villa plan rewritten to use the new trigger
types (days, months, launch / construction start / end + quarters, construction %, fixed quarter, fixed date).
"""
import os
from datetime import date

import numpy as np
import pytest

from engine.cashflow import run_model
from engine.collections import booking_lag, due_quarter, verify_by_cohorts
from engine.inputs import Milestone, sample_project
from conftest import TRIGGER_CHECK_PATH

VILLA_PLAN = [
    ("Earnest money", "Booking + days", 0, 0.10, None),
    ("Agreement to sell (ATS)", "Booking + days", 60, 0.10, None),
    ("Commencement of construction", "Construction start + quarters", 0, 0.10, None),
    ("Ground plinth", "Fixed quarter (Q no.)", 4, 0.10, None),
    ("First floor roof casting", "Construction % complete", 0.35, 0.15, None),
    ("Second floor roof casting", "Booking + months", 9, 0.15, None),
    ("Third floor roof casting", "Launch + quarters", 6, 0.15, None),
    ("Completion certificate (CC)", "Fixed date", 0, 0.05, "2031-02-15"),
    ("Possession", "Construction end + quarters", 1, 0.10, None),
]


def trigger_project():
    p = sample_project()
    p.plan("CLP – Villa").milestones = [Milestone(n, t, v, pct, d) for n, t, v, pct, d in VILLA_PLAN]
    return p


@pytest.fixture(scope="module")
def res():
    return run_model(trigger_project())


def test_runs_without_problems_and_collects_everything(res):
    assert res["problems"] == []
    v = res["collections"].collections["Villas"]
    assert abs(v.sum() - res["curves"].revenue["Villas"]) < 1e-9


def test_due_quarters_and_lags(res):
    s = {x.name: (x.lag, x.due_q) for x in res["collections"].schedule if x.product == "Villas"}
    assert s["Earnest money"] == (0, None) and s["Agreement to sell (ATS)"] == (1, None)        # 60 days -> 1 quarter
    assert s["Second floor roof casting"] == (3, None)                                          # 9 months -> 3 quarters
    assert s["Ground plinth"] == (None, 4)                                                      # fixed Q4, as asked
    assert s["Commencement of construction"] == (None, 4) and s["First floor roof casting"] == (None, 8)
    assert s["Third floor roof casting"] == (None, 9)                                           # launch Q3 + 6
    assert s["Completion certificate (CC)"] == (None, 16)                                       # 15-Feb-2031 is in Q16
    assert s["Possession"] == (None, 16)                                                        # construction end Q15 + 1


def test_rounding_rules():
    m = lambda t, v: Milestone("x", t, v, 0.1)
    assert [booking_lag(m("Booking + days", d)) for d in (0, 45, 46, 91, 137, 1096)] == [0, 0, 1, 1, 2, 12]
    assert [booking_lag(m("Booking + months", x)) for x in (0, 1, 2, 4, 5, 36)] == [0, 0, 1, 1, 2, 12]


def test_fixed_date_quarter_mapping():
    class T: launch = cons_start = cons_end = 1
    start = date(2027, 6, 30)
    q = lambda d: due_quarter(Milestone("x", "Fixed date", 0, 0.1, d), T, np.zeros(40), start)
    assert [q("2027-06-15"), q("2027-07-01"), q("2027-09-30"), q("2027-10-01"), q("2020-01-01")] == [1, 2, 2, 3, 1]


def test_independent_cohort_method_agrees(res):
    p = trigger_project()
    assert verify_by_cohorts(p, res["timeline"], res["curves"], res["collections"]) < 1e-9


@pytest.mark.skipif(not os.path.exists(TRIGGER_CHECK_PATH), reason="Excel trigger-check file not found in data/")
def test_matches_the_excel_model_exactly(res):
    from engine.excel_check import read_excel_cashflow, read_excel_collections
    xc, xf = read_excel_collections(TRIGGER_CHECK_PATH), read_excel_cashflow(TRIGGER_CHECK_PATH)
    co, cf = res["collections"], res["cashflow"]
    for n in co.collections:
        assert np.abs(co.collections[n] - xc["collections"][n]).max() < 1e-9, n
    for k, v in xf["rows"].items():
        assert np.abs(getattr(cf, k) - v).max() < 1e-9, k
    for k, v in xf["pnl"].items():
        assert abs(cf.pnl[k] - v) < 1e-9, k
    due = {name: q for name, q in xc["triggers"]["Villas"]}
    for x in co.schedule:
        if x.product == "Villas":
            assert due[x.name] == x.due_q, x.name
