"""
dashboard.py  -  STEP 7b: the DASHBOARD screen (KPI cards, takeaways, interactive charts).

`charts(project, res)` builds every Plotly figure (testable without a screen);
`render_dashboard(project, res)` draws the page inside the Streamlit app.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from engine.inputs import CONSTRUCTION_HEADS
from engine.report import key_metrics_table, kpi_cards, takeaways
from engine.timeline import quarter_end, project_q1_end, project_start

import ui

# brand palette (shared with ui.py) – navy for structure, teal for money in, coral/red for money out
NAVY, BLUE, GREEN, RED, ORANGE, GREY = ui.NAVY, ui.BLUE, ui.TEAL, ui.RED, ui.CORAL, "#CBD5E1"
STATUS_STYLE = {"good": ("#E2F0D9", "#548235"), "review": ("#FFF2CC", "#BF8F00"), "neutral": ("#F2F5FA", NAVY)}


def _layout(fig, title, height=380):
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=15)), height=height, margin=dict(l=12, r=12, t=54, b=12),
                      legend=dict(orientation="h", y=-0.16), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      hovermode="x unified", font=dict(family="Manrope, system-ui, sans-serif"))
    fig.update_xaxes(showgrid=False); fig.update_yaxes(gridcolor="#EEF2F7", zerolinecolor="#CBD5E1")
    return fig


def gantt_figure(project, tl):
    """Selling & construction bars per product on a calendar axis."""
    start = project_q1_end(project)
    rows = []
    for t in tl.products.values():
        rows.append(dict(Product=t.name, Activity="Selling", Start=quarter_end(start, t.launch - 1) + timedelta(days=1), End=quarter_end(start, t.sales_end)))
        rows.append(dict(Product=t.name, Activity="Construction", Start=quarter_end(start, t.cons_start - 1) + timedelta(days=1), End=quarter_end(start, t.cons_end)))
    df = pd.DataFrame(rows, columns=["Product", "Activity", "Start", "End"])
    f = px.timeline(df, x_start="Start", x_end="End", y="Product", color="Activity",
                    color_discrete_map={"Selling": GREEN, "Construction": NAVY})
    f.update_yaxes(autorange="reversed"); f.update_layout(barmode="group")
    f = _layout(f, "Project timeline (selling & construction)", max(260, 70 * len(tl.products) + 120))
    f.update_layout(hovermode="closest")
    return f


def charts(project, res) -> dict:
    tl, cv, co, cr, cf = res["timeline"], res["curves"], res["collections"], res["costs"], res["cashflow"]
    n = max(tl.last_q, 4) + 1
    Q = [f"Q{q}" for q in range(1, min(n, 40) + 1)]
    k = len(Q)
    figs = {}

    # 1. developer cash flow + funding curve
    dcf = cf.developer_cf[:k]; cum = np.cumsum(cf.developer_cf)[:k]
    f = go.Figure()
    f.add_bar(x=Q, y=dcf, name="Net cash flow (quarter)", marker=dict(color=[RED if v < 0 else GREEN for v in dcf], cornerradius=4),
              opacity=.85, hovertemplate="%{x}: ₹%{y:,.1f} Cr<extra></extra>")
    f.add_scatter(x=Q, y=cum, name="Cumulative = funding curve", line=dict(color=NAVY, width=3, shape="spline", smoothing=0.6),
                  mode="lines", fill="tozeroy", fillcolor="rgba(15,27,51,0.06)", hovertemplate="cumulative ₹%{y:,.1f} Cr<extra></extra>")
    m = cf.metrics
    if m["peak_quarter"]:
        f.add_annotation(x=f"Q{m['peak_quarter']}", y=-m["peak_investment"], text=f"Peak ₹{m['peak_investment']:,.1f} Cr",
                         showarrow=True, arrowhead=0, ay=44, bgcolor="#FFFFFF", bordercolor=RED, borderpad=4, font=dict(color=RED, size=12))
    if m["payback_q"] and m["payback_q"] <= k:
        f.add_annotation(x=f"Q{m['payback_q']}", y=cum[m["payback_q"] - 1], text="Payback", showarrow=True, arrowhead=0, ay=-44,
                         bgcolor="#FFFFFF", bordercolor=GREEN, borderpad=4, font=dict(color=ui.TEAL_D, size=12))
    figs["cashflow"] = _layout(f, "Developer cash flow (₹ Cr) and funding curve", 420)

    # 2. cost breakdown (grouped)
    A = cr.amounts
    groups = {"Land / landowner share": A["land"] + A["sd"] + A["brok"],
              "Construction": sum(A[key] for key, _, _ in CONSTRUCTION_HEADS),
              "Marketing & sales": A["mkt"], "Corporate overheads": A["ovh"], "Approvals, legal & BAR": A["legal"] + A["bar"]}
    groups["Other (EWS, contingency, EDC, GST, AIF …)"] = cr.total_cost - sum(groups.values())
    g = pd.Series(groups).sort_values()
    f = go.Figure(go.Bar(x=g.values, y=g.index, orientation="h", marker=dict(color=NAVY, cornerradius=6), text=[f"₹{v:,.1f} Cr" for v in g.values],
                         textposition="outside", hovertemplate="%{y}: ₹%{x:,.1f} Cr<extra></extra>"))
    figs["costs"] = _layout(f, f"Cost breakdown – total ₹{cr.total_cost:,.1f} Cr", 380)
    figs["costs"].update_layout(hovermode="closest")

    # 3. revenue mix by product
    rev = pd.Series(cv.revenue).sort_values(ascending=False)
    f = go.Figure(go.Pie(labels=rev.index, values=rev.values, hole=0.64, textinfo="label+percent", sort=False,
                         marker=dict(colors=ui.CHART_COLORS, line=dict(color="#FFFFFF", width=3)),
                         hovertemplate="%{label}: ₹%{value:,.1f} Cr<extra></extra>"))
    f.update_layout(annotations=[dict(text=f"<b>₹{rev.sum():,.0f} Cr</b><br><span style='font-size:11px;color:#64748B'>GDV</span>",
                                      showarrow=False, font=dict(size=20, color=ui.INK))], showlegend=False)
    figs["revenue"] = _layout(f, "Revenue mix by product", 380)

    # 4. cash by financial year
    fy = pd.DataFrame(cf.fy_summary).T
    fy = fy[fy.abs().sum(axis=1) > 1e-9]
    f = go.Figure()
    for col, name, colr in [("collections", "Collections", GREEN), ("costs_paid", "Costs paid", RED), ("paid_to_landowner", "Paid to landowner", GREY)]:
        f.add_bar(x=fy.index, y=fy[col], name=name, marker=dict(color=colr, cornerradius=4), hovertemplate=name + ": ₹%{y:,.1f} Cr<extra></extra>")
    f.add_scatter(x=fy.index, y=fy["developer_net"], name="Developer net", mode="lines+markers", line=dict(color=NAVY, width=3))
    figs["fy"] = _layout(f, "Cash by financial year (₹ Cr)", 380)

    # 5. bookings vs collections + receivables
    bookings = sum(co.bookings.values())[:k]
    f = go.Figure()
    f.add_bar(x=Q, y=bookings, name="Bookings (sales value)", marker=dict(color="#99E6DA", cornerradius=4))
    f.add_bar(x=Q, y=co.total[:k], name="Cash collected", marker=dict(color=NAVY, cornerradius=4))
    f.add_scatter(x=Q, y=(np.cumsum(sum(co.bookings.values())) - np.cumsum(co.total))[:k], name="Receivables (sold, not yet paid)",
                  line=dict(color=ORANGE, dash="dot", width=2.5))
    figs["collections"] = _layout(f, "Bookings vs cash collected (₹ Cr)", 380)

    # 6. cumulative cash in vs out
    f = go.Figure()
    f.add_scatter(x=Q, y=np.cumsum(cf.inflow)[:k], name="Cumulative collections", line=dict(color=GREEN, width=3), fill="tozeroy",
                  fillcolor="rgba(20,184,166,0.12)")
    f.add_scatter(x=Q, y=np.cumsum(cf.total_outflow + cf.lo_paid)[:k], name="Cumulative cash out (costs + landowner)",
                  line=dict(color=RED, width=3))
    figs["cumulative"] = _layout(f, "Cumulative cash in vs cash out (₹ Cr) – the gap is profit building up", 380)

    # 7. Gantt
    figs["gantt"] = gantt_figure(project, tl)
    return figs


def render_dashboard(project, res, issues=()):
    import streamlit as st
    import ui
    from engine.stress import outcome
    info, tl, pnl = project.info, res["timeline"], res["cashflow"].pnl
    code, label, reason = ui.verdict(project, res, list(issues))
    when = f"{project_start(project):%b %Y} – {tl.end_dates[tl.last_q - 1]:%b %Y}" if tl.last_q else "timeline not set yet"
    ui.hero(f"{info.name or 'Untitled project'}", f"{info.location or 'Location –'} · {info.project_type or 'type –'} · "
            f"{info.deal_type or 'deal –'} · scenario {info.scenario or 'base'} · {when}", "Feasibility dashboard")

    if pnl["revenue"] <= 0:
        ui.empty_state("🏗️", "Your dashboard is waiting for numbers",
                       "Every input starts at zero. Fill <b>1 · Project & land</b>, add a product on <b>3 · Products</b> and give it a "
                       "payment plan. The KPIs, verdict and charts appear here and update with every keystroke.")
        return

    # ---------- verdict, gauge and deal score
    ui.section("The verdict")
    c1, c2, c3 = st.columns([1.2, 1, 1], gap="medium")
    with c1:
        st.markdown(ui.verdict_html(code, label, reason, [("PAT", ui.fmt_cr(pnl["pat"])), ("GDV", ui.fmt_cr(pnl["revenue"], 0)),
                                                          ("EBITDA margin", ui.fmt_pct(pnl["ebitda_margin"]))]), unsafe_allow_html=True)
    c2.plotly_chart(ui.gauge_figure(res["cashflow"].metrics["developer_irr"], project.finance.benchmarks["developer_irr"]),
                    width="stretch", config={"displayModeBar": False})
    c3.plotly_chart(ui.score_figure(ui.deal_score(res)), width="stretch", config={"displayModeBar": False})

    # ---------- KPI cards
    ui.section("Key numbers")
    st.markdown(ui.kpi_grid_html(kpi_cards(project, res), ui.kpi_meters(project, res)), unsafe_allow_html=True)
    st.caption("Beats target = better than your benchmark on page 8 · Review = short of it · Info = no benchmark. "
               "On a bar, the dark tick is the target; a full bar is twice the target.")

    st.markdown(ui.takeaways_html(takeaways(project, res)), unsafe_allow_html=True)

    # ---------- funding (only when RERA escrow or a loan is switched on, step 9)
    if getattr(res["cashflow"], "funding", None) is not None and res["cashflow"].funding.on:
        import funding_view
        ui.section("Funding: RERA escrow & construction loan")
        base = funding_view.unfunded(project)
        st.markdown(ui.whatif_html(funding_view.compare_items(res, base)), unsafe_allow_html=True)
        st.caption("Each number rolls from the deal without escrow and loan to the deal with them. Details and charts: step 9 · Funding.")

    # ---------- quick what-if playground
    with st.expander(":material/tune: Quick what-if: drag a slider and watch the deal react (your inputs are not changed)", expanded=False):
        q = st.columns(4)
        price = q[0].slider("Sales price", -30, 30, 0, 1, format="%d%%", key="qw_price") / 100
        cost = q[1].slider("Construction cost", -20, 40, 0, 1, format="%d%%", key="qw_cost") / 100
        speed = q[2].slider("Sales period", -50, 150, 0, 5, format="%+d%%", key="qw_speed",
                            help="+50% = every product takes 50% longer to sell") / 100
        delay = q[3].slider("Delay (quarters)", 0, 8, 0, 1, key="qw_delay")
        if price or cost or speed or delay:
            b, s = outcome(project), outcome(project, price=price, cost=cost, speed=speed, delay=delay)
            pp = lambda v: "n/a" if v is None else f"{v:.1%}"
            irr_d = "" if s["developer_irr"] is None or b["developer_irr"] is None else \
                ui._delta_html(s["developer_irr"], b["developer_irr"], "irr")
            st.markdown(ui.whatif_html([
                ("Developer IRR", pp(s["developer_irr"]), pp(b["developer_irr"]), irr_d),
                ("PAT", ui.fmt_cr(s["pat"]), ui.fmt_cr(b["pat"]), ui._delta_html(s["pat"], b["pat"], "pat")),
                ("Developer NPV", ui.fmt_cr(s["developer_npv"]), ui.fmt_cr(b["developer_npv"]),
                 ui._delta_html(s["developer_npv"], b["developer_npv"], "npv")),
                ("Peak funding", ui.fmt_cr(s["peak"]), ui.fmt_cr(b["peak"]), ui._delta_html(s["peak"], b["peak"], "peak")),
            ]), unsafe_allow_html=True)
            st.caption("Each number rolls from your base case to the stressed result.")
            if not s["ok"]:
                st.warning("This combination breaks a model check (e.g. the project runs past 40 quarters).")
        else:
            st.caption("Move any slider and the full model re-runs instantly. The Stress & Monte Carlo page goes much deeper.")

    ui.section("Charts")
    figs = charts(project, res)
    t1, t2, t3, t4 = st.tabs([":material/monitoring: Cash flow & funding", ":material/donut_large: Costs & revenue",
                              ":material/account_balance: Collections", ":material/calendar_month: Timeline"])
    with t1:
        st.plotly_chart(figs["cashflow"], width="stretch")
        c1, c2 = st.columns(2)
        c1.plotly_chart(figs["fy"], width="stretch")
        c2.plotly_chart(figs["cumulative"], width="stretch")
    with t2:
        c1, c2 = st.columns(2)
        c1.plotly_chart(figs["costs"], width="stretch")
        c2.plotly_chart(figs["revenue"], width="stretch")
        st.dataframe(pd.DataFrame([["Revenue", pnl["revenue"]], ["Total cost", pnl["total_cost"]], ["EBITDA", pnl["ebitda"]],
                                   [f"Tax ({pnl['tax_rate']:.1%})", pnl["tax"]], ["PAT", pnl["pat"]]],
                                  columns=["P&L", "₹ Crore"]).round(2), hide_index=True)
    with t3:
        st.plotly_chart(figs["collections"], width="stretch")
        st.dataframe(pd.DataFrame([{"Product": s.product, "Milestone": s.name, "Trigger": s.trigger, "% of sale": f"{s.pct:.1%}",
                                    "Falls due": s.text} for s in res["collections"].schedule]), hide_index=True, width="stretch", height=300)
    with t4:
        st.plotly_chart(figs["gantt"], width="stretch")
        st.dataframe(pd.DataFrame([{"Product": t.name, "How it was decided": t.note} for t in tl.products.values()]),
                     hide_index=True, width="stretch")
    with st.expander(":material/table_chart: All 18 key metrics (same as the Excel OUTPUT sheet)"):
        df = pd.DataFrame(key_metrics_table(project, res))
        st.dataframe(df.rename(columns=str.title), hide_index=True, width="stretch")
