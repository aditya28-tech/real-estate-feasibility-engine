"""
engine/funding.py  -  STEP 4c: FUNDING  (Excel FUNDING sheet)  -  RERA escrow + construction loan -> equity cash flow

Everything is switched off at 0, so a project without funding inputs gives exactly the old results.

1) RERA ESCROW (Real Estate Regulation Act: 70% of money collected from buyers goes into a separate project account)
   * every quarter up to the LAST CONSTRUCTION QUARTER, escrow % x customer collections is deposited
   * money comes out of the account only to pay land + construction costs (land, stamp duty, brokerage and the
     construction heads), up to what is in the account
   * whatever is left is released to the developer in the last construction quarter (project complete)
   -> cash available to the developer = developer cash flow - deposits + withdrawals + release

2) CONSTRUCTION LOAN (one facility, drawn only when cash is short)
   * interest each quarter = opening balance x (annual rate / 4), paid in cash
   * processing fee = fee % x sanction, paid in the first drawdown quarter
   * if cash after interest & fees is negative, the loan is drawn (inside the draw window, up to the sanction);
     anything the loan does not cover is put in by the developer as equity
   * if cash is positive, sweep % of it repays the loan; the full balance is repaid in the 'repay by' quarter
   -> equity cash flow = cash available - interest - fees + drawdowns - repayments

3) P&L: finance cost (interest + fees) is deducted before tax: tax = max(0, EBITDA - finance cost) x tax rate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .inputs import HORIZON_Q, CONSTRUCTION_HEADS

ESCROW_KEYS = ["land", "sd", "brok"] + [k for k, _, _ in CONSTRUCTION_HEADS]   # costs the escrow may pay


@dataclass
class FundingResult:
    on: bool = False
    lock_q: int = 0                       # last construction quarter (escrow released here)
    draw_from: int = 1
    draw_to: int = 0
    repay_by: int = 0
    qrate: float = 0.0
    # escrow
    deposit: np.ndarray = None
    eligible: np.ndarray = None
    withdrawal: np.ndarray = None
    release: np.ndarray = None
    escrow_balance: np.ndarray = None
    available: np.ndarray = None          # developer cash after escrow
    # loan
    opening: np.ndarray = None
    interest: np.ndarray = None
    fee: np.ndarray = None
    net: np.ndarray = None                # available - interest - fee
    draw: np.ndarray = None
    repay: np.ndarray = None
    closing: np.ndarray = None
    equity_cf: np.ndarray = None          # pre-tax
    totals: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)


def build_funding(project, tl, inflow: np.ndarray, outflows: dict, developer_cf: np.ndarray) -> FundingResult:
    f, r = project.funding, FundingResult()
    z = lambda: np.zeros(HORIZON_Q)
    t = np.arange(1, HORIZON_Q + 1)
    r.lock_q = max([p.cons_end for n, p in tl.products.items() if p.cons_end] or [0])
    r.on = bool(f.escrow_pct > 0 or f.loan_amount > 0)
    r.draw_from = int(f.draw_from_q) if f.draw_from_q else 1
    r.draw_to = int(f.draw_to_q) if f.draw_to_q else r.lock_q
    r.repay_by = int(f.repay_by_q) if f.repay_by_q else tl.last_q
    r.qrate = f.interest_rate / 4

    # ---------------- 1) RERA escrow
    r.deposit, r.withdrawal, r.release, r.escrow_balance = z(), z(), z(), z()
    r.eligible = sum((outflows[k] for k in ESCROW_KEYS if k in outflows), z())
    bal = 0.0
    for i in range(HORIZON_Q):
        if t[i] <= r.lock_q:
            r.deposit[i] = f.escrow_pct * inflow[i]
            r.withdrawal[i] = min(bal + r.deposit[i], r.eligible[i])
            if t[i] == r.lock_q:
                r.release[i] = bal + r.deposit[i] - r.withdrawal[i]
        bal = bal + r.deposit[i] - r.withdrawal[i] - r.release[i]
        r.escrow_balance[i] = bal
    r.available = developer_cf - r.deposit + r.withdrawal + r.release

    # ---------------- 2) construction loan
    for k in ("opening", "interest", "fee", "net", "draw", "repay", "closing"):
        setattr(r, k, z())
    bal, drawn = 0.0, 0.0
    for i in range(HORIZON_Q):
        q = t[i]
        r.opening[i] = bal
        r.interest[i] = bal * r.qrate
        r.fee[i] = f.processing_fee * f.loan_amount if (f.loan_amount > 0 and q == r.draw_from) else 0.0
        net = r.available[i] - r.interest[i] - r.fee[i]
        r.net[i] = net
        if f.loan_amount > 0 and r.draw_from <= q <= r.draw_to and net < 0:
            r.draw[i] = min(-net, f.loan_amount - drawn)
        drawn += r.draw[i]
        owed = bal + r.draw[i]
        r.repay[i] = owed if q >= r.repay_by else min(owed, max(0.0, net) * f.sweep_pct)
        bal = owed - r.repay[i]
        r.closing[i] = bal
    r.equity_cf = r.net + r.draw - r.repay

    fin = float(r.interest.sum() + r.fee.sum())
    r.totals = dict(interest=float(r.interest.sum()), fees=float(r.fee.sum()), finance_cost=fin, drawn=float(r.draw.sum()),
                    max_balance=float(r.closing.max()), peak_escrow=float(r.escrow_balance.max()),
                    deposits=float(r.deposit.sum()))

    # ---------------- checks (same as Excel FUNDING section F)
    name = "[Funding]"
    if not (0 <= f.escrow_pct <= 1): r.checks.append(f"{name} RERA escrow % must be between 0% and 100%.")
    if f.loan_amount < 0 or f.interest_rate < 0 or f.processing_fee < 0:
        r.checks.append(f"{name} loan amount, interest rate and fee cannot be negative.")
    if not (0 <= f.sweep_pct <= 1): r.checks.append(f"{name} cash sweep must be between 0% and 100%.")
    if f.loan_amount > 0 and not (1 <= r.draw_from <= r.draw_to <= r.repay_by <= HORIZON_Q):
        r.checks.append(f"{name} loan quarters must run in order: draw from ≤ draw until ≤ repay by ≤ Q{HORIZON_Q}.")
    if abs(r.closing[-1]) > 1e-6: r.checks.append(f"{name} the loan is not fully repaid by Q{HORIZON_Q}.")
    if abs(r.escrow_balance[-1]) > 1e-6: r.checks.append(f"{name} money is left in the RERA escrow account at the end.")
    if abs(r.equity_cf.sum() - (developer_cf.sum() - fin)) > 1e-6:
        r.checks.append(f"{name} equity cash does not equal developer cash minus finance cost.")
    return r
