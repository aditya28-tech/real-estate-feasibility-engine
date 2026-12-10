"""STEP 12 – funding: RERA escrow + construction loan -> equity cash flow, and finance cost in the P&L.

data/Excel_Funding_Check.xlsx is the Excel sample with the FUNDING sheet switched on
(70% RERA escrow, ₹60 Cr loan at 12%, 1% fee, 100% cash sweep).
"""
import os

import numpy as np
import pytest

from engine.cashflow import run_model
from engine.inputs import sample_project, from_dict, to_dict
from conftest import FUNDING_CHECK_PATH

ON = dict(escrow_pct=0.7, loan_amount=60, interest_rate=0.12, processing_fee=0.01, sweep_pct=1.0)


def funded(**kw):
    p = sample_project()
    for k, v in {**ON, **kw}.items():
        setattr(p.funding, k, v)
    return p


@pytest.fixture(scope="module")
def res():
    return run_model(funded())


def test_switched_off_changes_nothing():
    r = run_model(sample_project())
    m, fd = r["cashflow"].metrics, r["cashflow"].funding
    assert not fd.on and m["finance_cost"] == 0
    assert np.allclose(fd.equity_cf, r["cashflow"].developer_cf)
    assert m["equity_irr"] == m["developer_irr"] and m["peak_equity"] == m["peak_investment"]


def test_runs_clean_and_cash_adds_up(res):
    cf, fd = res["cashflow"], res["cashflow"].funding
    assert res["problems"] == []
    assert abs(fd.equity_cf.sum() - (cf.developer_cf.sum() - cf.pnl["finance_cost"])) < 1e-9
    assert abs(fd.closing[-1]) < 1e-9 and abs(fd.escrow_balance[-1]) < 1e-9
    assert fd.draw.sum() <= 60 + 1e-9


def test_escrow_locks_cash_until_construction_ends(res):
    fd = res["cashflow"].funding
    assert fd.lock_q == max(p.cons_end for p in res["timeline"].products.values())
    assert np.all(fd.escrow_balance[fd.lock_q:] < 1e-9)                       # released at completion
    assert np.all(fd.withdrawal <= fd.eligible + 1e-9)                          # only pays land + construction
    assert res["cashflow"].metrics["peak_equity"] > res["cashflow"].metrics["peak_investment"]


def test_interest_reduces_tax_and_pat(res):
    base = run_model(sample_project())["cashflow"].pnl
    pnl = res["cashflow"].pnl
    assert pnl["finance_cost"] > 0
    assert abs(pnl["tax"] - max(0, pnl["ebitda"] - pnl["finance_cost"]) * pnl["tax_rate"]) < 1e-9
    assert abs(pnl["pat"] - (pnl["ebitda"] - pnl["finance_cost"] - pnl["tax"])) < 1e-9 and pnl["pat"] < base["pat"]


def test_loan_rules():
    r = run_model(funded(escrow_pct=0, loan_amount=40, draw_from_q=2, draw_to_q=10, repay_by_q=18, sweep_pct=0.5))
    fd = r["cashflow"].funding
    t = np.arange(1, 41)
    assert np.all(fd.draw[(t < 2) | (t > 10)] == 0)                             # only inside the draw window
    assert np.all(fd.closing[t >= 18] < 1e-9)                                   # fully repaid by Q18
    assert abs(fd.fee.sum() - 0.01 * 40) < 1e-9 and fd.fee[1] > 0               # fee in the first draw quarter
    assert np.allclose(fd.interest[1:], fd.closing[:-1] * 0.12 / 4)             # interest on the opening balance


def test_bad_inputs_are_caught():
    msgs = " ".join(run_model(funded(escrow_pct=1.5, draw_from_q=12, draw_to_q=5))["problems"])
    assert "escrow" in msgs and "quarters must run in order" in msgs


def test_old_files_without_funding_still_open():
    d = to_dict(sample_project()); d.pop("funding")
    assert from_dict(d).funding.loan_amount == 0


@pytest.mark.skipif(not os.path.exists(FUNDING_CHECK_PATH), reason="funding check workbook not found")
def test_matches_excel_funding_sheet(res):
    from engine.excel_check import read_excel_funding, read_excel_cashflow
    x, xc = read_excel_funding(FUNDING_CHECK_PATH), read_excel_cashflow(FUNDING_CHECK_PATH)
    cf, fd = res["cashflow"], res["cashflow"].funding
    for k, v in x["rows"].items():
        mine = cf.equity_cf_post_tax if k == "equity_cf_post_tax" else getattr(fd, k)
        assert np.abs(mine - v).max() < 1e-9, k
    for k, v in xc["pnl"].items():
        assert abs(cf.pnl[k] - v) < 1e-9, k
    m, xm = cf.metrics, x["metrics"]
    assert abs(m["equity_irr"] - xm["Equity IRR – annualised (pre-tax)"]) < 1e-6
    assert abs(m["equity_npv"] - xm["Equity NPV @ cost of equity (₹ Cr)"]) < 1e-6
    assert abs(m["peak_equity"] - xm["Peak equity (₹ Cr)"]) < 1e-6
    assert abs(m["loan_interest"] - xm["Total loan interest (₹ Cr)"]) < 1e-6
