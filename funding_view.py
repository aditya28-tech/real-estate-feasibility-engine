"""
funding_view.py  -  charts and result tiles for the Funding step (RERA escrow + construction loan) and the dashboard.
"""
from __future__ import annotations

import copy

import numpy as np

import ui
from engine.cashflow import run_model


def unfunded(project):
    """The same project with funding switched off – the 'before' case the tiles roll from."""
    p = copy.deepcopy(project)
    p.funding.escrow_pct = 0.0
    p.funding.loan_amount = 0.0
    return run_model(p)


def compare_items(res, base):
    """(label, after, before, delta html) for the 'what funding changes' tiles."""
    m, b = res["cashflow"].metrics, base["cashflow"].metrics
    pc = lambda v: "n/a" if v is None else f"{v:.1%}"
    irr_d = "" if m["equity_irr"] is None or b["developer_irr"] is None else ui._delta_html(m["equity_irr"], b["developer_irr"], "irr")
    pat, pat0 = res["cashflow"].pnl["pat"], base["cashflow"].pnl["pat"]
    return [
        ("IRR on developer's money", pc(m["equity_irr"]), pc(b["developer_irr"]), irr_d),
        ("Peak cash the developer puts in", ui.fmt_cr(m["peak_equity"]), ui.fmt_cr(b["peak_investment"]),
         ui._delta_html(m["peak_equity"], b["peak_investment"], "peak")),
        ("NPV of developer's money", ui.fmt_cr(m["equity_npv"]), ui.fmt_cr(b["developer_npv"]),
         ui._delta_html(m["equity_npv"], b["developer_npv"], "npv")),
        ("PAT (after interest & tax)", ui.fmt_cr(pat), ui.fmt_cr(pat0), ui._delta_html(pat, pat0, "pat")),
    ]


def facts_items(res):
    m, fd = res["cashflow"].metrics, res["cashflow"].funding
    q = f"Q{m['peak_equity_quarter']}" if m["peak_equity_quarter"] else "none"
    return [
        ("Loan interest + fees", ui.fmt_cr(m["finance_cost"]), None, "<span class='d flat'>deducted before tax</span>"),
        ("Highest loan balance", ui.fmt_cr(m["loan_max_balance"]), None, f"<span class='d flat'>drawn ₹{m['loan_drawn']:,.1f} Cr in total</span>"),
        ("Highest escrow balance", ui.fmt_cr(m["escrow_peak"]), None,
         f"<span class='d flat'>released in Q{fd.lock_q}</span>" if fd.lock_q else ""),
        ("Peak equity reached in", q, None, ""),
    ]


def cash_figure(res, base):
    """Cumulative cash: without funding (developer) vs with funding (equity)."""
    import plotly.graph_objects as go
    tl, n = res["timeline"], max(res["timeline"].last_q, 2)
    Q = [f"Q{i}" for i in range(1, n + 1)]
    f = go.Figure()
    f.add_scatter(x=Q, y=np.cumsum(base["cashflow"].developer_cf)[:n], name="Without escrow & loan", mode="lines",
                  line=dict(color="#94A3B8", width=2.5, dash="dot"))
    f.add_scatter(x=Q, y=np.cumsum(res["cashflow"].funding.equity_cf)[:n], name="With escrow & loan (developer's money)",
                  mode="lines", line=dict(color=ui.NAVY, width=3, shape="spline", smoothing=0.5), fill="tozeroy",
                  fillcolor="rgba(15,27,51,0.07)")
    f.add_hline(y=0, line_color="#CBD5E1")
    f.update_layout(title="Developer's cumulative cash – the lowest point is the peak cash needed", height=360,
                    hovermode="x unified", yaxis_title="₹ Cr")
    return f


def balance_figure(res):
    """Escrow account and loan balance quarter by quarter, with drawdowns and repayments."""
    import plotly.graph_objects as go
    fd, n = res["cashflow"].funding, max(res["timeline"].last_q, 2)
    Q = [f"Q{i}" for i in range(1, n + 1)]
    f = go.Figure()
    f.add_scatter(x=Q, y=fd.escrow_balance[:n], name="RERA escrow balance", mode="lines", line=dict(color=ui.TEAL, width=2.5),
                  fill="tozeroy", fillcolor="rgba(20,184,166,0.12)")
    f.add_scatter(x=Q, y=fd.closing[:n], name="Loan balance", mode="lines", line=dict(color=ui.CORAL, width=3))
    f.add_bar(x=Q, y=fd.draw[:n], name="Drawdown", marker=dict(color="rgba(249,115,22,0.35)", cornerradius=3))
    f.add_bar(x=Q, y=-fd.repay[:n], name="Repayment", marker=dict(color="rgba(15,27,51,0.30)", cornerradius=3))
    f.update_layout(title="Escrow account and loan balance (₹ Cr)", height=360, barmode="relative", hovermode="x unified")
    return f
