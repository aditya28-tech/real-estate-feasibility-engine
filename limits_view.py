"""
limits_view.py  -  "reverse feasibility": the most you can pay for the land (outright) or the highest landowner share
you can give (JV) and still hit a target return. Like Excel's Goal Seek, but built in and run on the full model.

How it works: the chosen return falls as the land price / landowner share rises, so the answer is found by bisection
(about 40 model runs, each ~10 ms). Nothing in your inputs is changed.
"""
from __future__ import annotations

import copy
import json

import numpy as np
import streamlit as st

import ui
from engine.cashflow import run_model
from engine.inputs import CRORE, from_dict, to_dict

METRICS = {
    "Developer IRR (project basis)": ("developer_irr", "irr"),
    "IRR on developer's money (after escrow & loan)": ("equity_irr", "irr"),
    "PAT margin": ("pat_margin", "pnl"),
}


def _value(res, key, kind):
    """The metric as a number. An undefined IRR counts as +∞ when cash never goes negative, −∞ when it never turns positive."""
    if kind == "pnl":
        return res["cashflow"].pnl[key]
    v = res["cashflow"].metrics[key]
    if v is not None:
        return v
    flows = res["cashflow"].funding.equity_cf if key == "equity_irr" else res["cashflow"].developer_cf
    return np.inf if flows.min() >= -1e-9 else -np.inf


def _with(project, deal, x):
    p = copy.deepcopy(project)
    if deal == "JV":
        p.land.lo_share = x
    else:
        p.land.purchase_rate = x
    return p


def _metric(project, deal, x, key, kind):
    return _value(run_model(_with(project, deal, x)), key, kind)


def solve(project, deal, key, kind, target):
    """Highest land price (₹/sq yd) or landowner share that still meets `target`. Returns (answer, status)."""
    f = lambda x: _metric(project, deal, x, key, kind) - target
    lo = 0.0
    if f(lo) < 0:
        return None, "never"                                         # misses the target even with free land / 0% share
    if deal == "JV":
        hi = 0.95
        if f(hi) >= 0:
            return hi, "cap"
    else:
        hi = max(project.land.purchase_rate, 1000.0)
        for _ in range(30):
            if f(hi) < 0:
                break
            hi *= 2
        else:
            return hi, "cap"
    for _ in range(45):
        mid = (lo + hi) / 2
        if f(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return lo, "ok"


@st.cache_data(show_spinner="Searching for the limit (about 40 model runs)…", max_entries=16)
def _solve_cached(fp, deal, key, kind, target):
    return solve(from_dict(json.loads(fp)), deal, key, kind, target)


@st.cache_data(show_spinner=False, max_entries=16)
def _curve_cached(fp, deal, key, kind, top):
    p = from_dict(json.loads(fp))
    xs = np.linspace(0, top, 26)
    ys = [_metric(p, deal, x, key, kind) for x in xs]
    return xs.tolist(), [None if not np.isfinite(y) else y for y in ys]


def _fmt_x(deal, x, area):
    if deal == "JV":
        return f"{x:.1%}"
    return f"₹{x:,.0f} / sq yd"


def render(P, RES, REV):
    ui.hero("Deal limits: how far can you go on the land?",
            "Reverse feasibility. Pick the return you must earn and the app finds the highest land price (outright deal) or the "
            "highest landowner share (JV) that still earns it – on the full model, including escrow and the loan if they are on.",
            "Negotiation tool")
    deal = P.info.deal_type
    if not RES or REV <= 0 or deal not in ("JV", "Outright"):
        ui.empty_state("🧪", "Fill the deal first", "Choose the deal type on step 1 and complete the steps until the dashboard shows "
                       "results. This tool then solves backwards from your target return.")
        return
    if RES["problems"]:
        st.warning("Some checks are still open – the limit below is indicative until they are fixed.", icon=":material/warning:")

    fu_on = bool(getattr(RES["cashflow"], "funding", None) and RES["cashflow"].funding.on)
    names = [n for n in METRICS if fu_on or METRICS[n][0] != "equity_irr"]
    bm = P.finance.benchmarks
    c1, c2 = st.columns([1.3, 1])
    name = c1.selectbox("Return that must be met", names, key="lim_metric")
    key, kind = METRICS[name]
    default = bm["pat_margin"] if key == "pat_margin" else bm["developer_irr"]
    target = c2.number_input("Target (%)", value=round(default * 100, 2), step=0.5, format="%.2f", key=f"lim_t_{key}") / 100
    area = P.land.area_sqyd
    cur_x = P.land.lo_share if deal == "JV" else P.land.purchase_rate
    cur_v = _value(RES, key, kind)

    fp = json.dumps(to_dict(P), sort_keys=True, default=str)
    ans, status = _solve_cached(fp, deal, key, kind, target)
    what = "landowner share you can give" if deal == "JV" else "land price you can pay"

    # ---------- the answer
    if status == "never":
        body = (f"Even with {'a 0% landowner share' if deal == 'JV' else 'free land'} the deal does not reach "
                f"{target:.1%} {name.split(' (')[0]}. The land is not the problem – look at prices, costs or timing.")
        st.markdown(ui.verdict_html("nogo", "TARGET NOT REACHABLE", body), unsafe_allow_html=True)
        return
    head = cur_x and ans / cur_x - 1 if deal != "JV" else ans - cur_x
    code = "go" if ans >= cur_x else "nogo"
    if deal == "JV":
        facts = [("Highest share", f"{ans:.1%}"), ("Your share now", f"{cur_x:.1%}"), ("Room left", f"{head * 100:+.1f} pts")]
        reason = (f"Up to <b>{ans:.1%}</b> of revenue can go to the landowner while still earning {target:.1%} "
                  f"{name.split(' (')[0]}." + (" (Capped at 95% – the target is met at any share.)" if status == "cap" else ""))
    else:
        total = ans * area / CRORE
        facts = [("Max price", f"₹{ans:,.0f}"), ("Max land value", f"₹{total:,.1f} Cr"),
                 ("Room left", f"{head:+.1%}" if cur_x else "–")]
        reason = (f"You can pay up to <b>₹{ans:,.0f} per sq yd</b> (₹{total:,.1f} Cr for {area:,.0f} sq yd) and still earn "
                  f"{target:.1%} {name.split(' (')[0]}. Stamp duty, brokerage and land-linked costs move with the price.")
    label = f"MAX {what.split(' you')[0].upper()}"
    c1, c2 = st.columns([1.2, 1], gap="medium")
    with c1:
        st.markdown(ui.verdict_html(code, label, reason, facts), unsafe_allow_html=True)
    with c2:
        now = "n/a" if not np.isfinite(cur_v) else f"{cur_v:.1%}"
        st.markdown(ui.whatif_html([
            ("Your deal today", _fmt_x(deal, cur_x, area), None, ""),
            (name.split(" (")[0], now, None, ui._delta_html(cur_v, target, "irr") if np.isfinite(cur_v) else ""),
        ]), unsafe_allow_html=True)
        st.caption("Green 'Room left' = you are below the limit and have negotiating room; red = you are already paying more "
                   "than the target allows.")

    # ---------- the curve
    try:
        import plotly.graph_objects as go
        top = 0.95 if deal == "JV" else max(ans * 1.6, cur_x * 1.3, 1.0)
        xs, ys = _curve_cached(fp, deal, key, kind, top)
        X = [x * 100 for x in xs] if deal == "JV" else xs
        f = go.Figure()
        f.add_scatter(x=X, y=[None if y is None else y * 100 for y in ys], mode="lines", name=name,
                      line=dict(color=ui.NAVY, width=3, shape="spline", smoothing=0.6))
        f.add_hline(y=target * 100, line=dict(color=ui.CORAL, dash="dash"), annotation_text=f"target {target:.1%}",
                    annotation_position="top right")
        xa = ans * 100 if deal == "JV" else ans
        xc = cur_x * 100 if deal == "JV" else cur_x
        f.add_vline(x=xa, line=dict(color=ui.TEAL_D, width=2), annotation_text="limit", annotation_position="top left")
        f.add_vline(x=xc, line=dict(color="#94A3B8", dash="dot"), annotation_text="today", annotation_position="bottom right")
        f.update_layout(title=f"{name} at every {'landowner share' if deal == 'JV' else 'land price'}", height=380,
                        xaxis_title="Landowner share (%)" if deal == "JV" else "Land price (₹ per sq yd)", yaxis_title="%",
                        showlegend=False)
        st.plotly_chart(f, width="stretch", config={"displayModeBar": False})
    except ImportError:
        pass

    # ---------- the limit at a few targets
    ui.section("The limit at other targets")
    rows = []
    for t in sorted({round(target - 0.05, 4), target, round(target + 0.05, 4), round(target + 0.10, 4)}):
        a, s_ = _solve_cached(fp, deal, key, kind, t)
        rows.append({"Target": f"{t:.1%}", f"Max {what.split(' you')[0]}": "not reachable" if s_ == "never" else _fmt_x(deal, a, area),
                     **({"Max land value (₹ Cr)": "–" if s_ == "never" else f"{a * area / CRORE:,.1f}"} if deal != "JV" else {})})
    st.dataframe(rows, hide_index=True, width="stretch")
