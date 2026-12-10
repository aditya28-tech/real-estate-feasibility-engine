"""
compare_view.py  -  save versions of a deal and compare them side by side (e.g. a 15% vs 20% landowner share).

Versions live in the session (and can be downloaded / re-opened as project files). The table shows every headline
number per version, marks the better one, and lists exactly which inputs differ.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import streamlit as st

import ui
from engine.cashflow import run_model
from engine.export import project_from_excel
from engine.inputs import from_dict, to_dict

MAX_VERSIONS = 4
LIVE = "Current deal (live)"
# (label, getter, format, higher is better?)
ROWS = [
    ("GDV", lambda r: r["cashflow"].pnl["revenue"], "cr", True),
    ("Total cost", lambda r: r["cashflow"].pnl["total_cost"], "cr", False),
    ("EBITDA", lambda r: r["cashflow"].pnl["ebitda"], "cr", True),
    ("EBITDA margin", lambda r: r["cashflow"].pnl["ebitda_margin"], "pct", True),
    ("Finance cost", lambda r: r["cashflow"].pnl["finance_cost"], "cr", False),
    ("PAT", lambda r: r["cashflow"].pnl["pat"], "cr", True),
    ("PAT margin", lambda r: r["cashflow"].pnl["pat_margin"], "pct", True),
    ("Developer IRR", lambda r: r["cashflow"].metrics["developer_irr"], "pct", True),
    ("Project IRR", lambda r: r["cashflow"].metrics["project_irr"], "pct", True),
    ("Developer NPV", lambda r: r["cashflow"].metrics["developer_npv"], "cr", True),
    ("Peak investment", lambda r: r["cashflow"].metrics["peak_investment"], "cr", False),
    ("IRR on developer's money", lambda r: r["cashflow"].metrics["equity_irr"], "pct", True),
    ("Peak equity (after funding)", lambda r: r["cashflow"].metrics["peak_equity"], "cr", False),
    ("Payback quarter", lambda r: r["cashflow"].metrics["payback_q"], "q", False),
]


def _fmt(v, kind):
    if v is None:
        return "–"
    return {"cr": lambda: f"₹{v:,.1f} Cr", "pct": lambda: f"{v:.1%}", "q": lambda: f"Q{v}"}[kind]()


@st.cache_data(show_spinner=False, max_entries=32)
def _run(fp: str):
    p = from_dict(json.loads(fp))
    r = run_model(p)
    out = {lab: get(r) for lab, get, _, _ in ROWS}
    from ui import verdict
    from engine.inputs import check_inputs
    code, label, _ = verdict(p, r, check_inputs(p, r["costs"]))
    n = max(r["timeline"].last_q, 2)
    return out, (code, label), np.cumsum(r["cashflow"].developer_cf)[:n].tolist(), bool(r["cashflow"].funding.on)


def _flat(d, prefix=""):
    """Flatten a project dict to {'land.lo_share': 0.32, 'products[Villas].rate': …} for the 'what is different' list."""
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flat(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            tag = v.get("name") or v.get("key") if isinstance(v, dict) else None
            out.update(_flat(v, f"{prefix}[{tag or i}]"))
    else:
        out[prefix] = d
    return out


def _pretty(path):
    return (path.replace("info.", "Project · ").replace("land.", "Land · ").replace("funding.", "Funding · ")
            .replace("finance.", "Finance · ").replace("products[", "Product ").replace("costs[", "Cost ").replace("plans[", "Plan ")
            .replace("].", " · ").replace("_", " "))


def _diffs(a: dict, b: dict, limit=14):
    fa, fb = _flat(a), _flat(b)
    keys = [k for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k)]
    show = lambda v: f"{v:.4g}" if isinstance(v, float) else str(v)
    return [(_pretty(k), show(fa.get(k, "–")), show(fb.get(k, "–"))) for k in keys[:limit]], len(keys)


def _table_html(names, results):
    head = "".join(f"<th>{n}</th>" for n in names)
    body = []
    any_funding = any(res[3] for res in results)
    for lab, _, kind, higher in ROWS:
        if not any_funding and lab in ("IRR on developer's money", "Peak equity (after funding)"):
            continue                                    # identical to the developer rows when nobody uses escrow / a loan
        vals = [res[0][lab] for res in results]
        if all(v in (None, 0) for v in vals) and lab in ("Finance cost",):
            continue
        nums = [v for v in vals if v is not None]
        best = (max(nums) if higher else min(nums)) if len(set(nums)) > 1 else None
        cells = []
        for i, v in enumerate(vals):
            win = best is not None and v == best
            delta = ""
            if i > 0 and v is not None and vals[0] is not None and v != vals[0]:
                d = v - vals[0]
                good = (d > 0) == higher
                txt = f"{d * 100:+.1f} pts" if kind == "pct" else (f"{d:+d} q" if kind == "q" else f"{d:+,.1f}")
                delta = f"<span class='d {'up' if good else 'down'}'>{txt}</span>"
            cells.append(f"<td class='{'win' if win else ''}'><span class='v'>{ui.count_html(_fmt(v, kind))}</span>{delta}</td>")
        body.append(f"<tr><th>{lab}</th>{''.join(cells)}</tr>")
    verdicts = "".join(f"<td>{ui.pill(r[1][0], r[1][1])}</td>" for r in results)
    body.append(f"<tr><th>Verdict</th>{verdicts}</tr>")
    return f"<table class='cmp'><thead><tr><th></th>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def render(P, RES, REV, load=None):
    ss = st.session_state
    ss.setdefault("versions", [])
    ui.hero("Compare deals side by side",
            "Save the current deal as a version, change something (say the landowner share from 15% to 20%), save again and "
            "compare. The better number in each row is highlighted and the inputs that differ are listed.", "Decision tool")

    # ---------- save / add versions
    c1, c2, c3 = st.columns([1.4, 1, 1.2], gap="medium")
    with c1:
        with st.container(border=True):
            st.markdown("##### :material/bookmark_add: Save the current deal")
            default = f"Version {chr(65 + len(ss.versions))}" if len(ss.versions) < 26 else "Version"
            name = st.text_input("Version name", value=default, key=f"cmp_name_{len(ss.versions)}",
                                 placeholder="e.g. LO share 20%")
            full = len(ss.versions) >= MAX_VERSIONS
            if st.button("Save as a version", type="primary", width="stretch", icon=":material/save:", disabled=full or REV <= 0):
                ss.versions.append(dict(name=name.strip() or default, fp=json.dumps(to_dict(P), sort_keys=True, default=str),
                                        saved=datetime.now().strftime("%d %b, %H:%M")))
                ss.toast_msg = f"Saved '{name}' – now change the deal and save another version"
                st.rerun()
            if full:
                st.caption(f"Up to {MAX_VERSIONS} versions – delete one to save another.")
            elif REV <= 0:
                st.caption("Fill the deal until it shows results, then save it.")
    with c2:
        with st.container(border=True):
            st.markdown("##### :material/upload_file: Add from a file")
            up = st.file_uploader("Project file (.json) or Excel report", type=["json", "xlsx"], key="cmp_up",
                                  label_visibility="collapsed")
            if up is not None and ss.get("cmp_loaded") != up.file_id and len(ss.versions) < MAX_VERSIONS:
                try:
                    raw = up.getvalue()
                    proj = project_from_excel(raw) if up.name.lower().endswith(".xlsx") else from_dict(json.loads(raw))
                    ss.versions.append(dict(name=up.name.rsplit(".", 1)[0][:28], fp=json.dumps(to_dict(proj), sort_keys=True, default=str),
                                            saved="from file"))
                    ss.cmp_loaded = up.file_id
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not open this file: {exc}")
    with c3:
        with st.container(border=True):
            st.markdown("##### :material/folder_open: Saved versions")
            if not ss.versions:
                st.caption("None yet.")
            for i, v in enumerate(ss.versions):
                a, b, c = st.columns([3, 1, 1])
                a.markdown(f"**{v['name']}**  \n<span style='font-size:.75rem;color:#64748B'>{v['saved']}</span>", unsafe_allow_html=True)
                if b.button("Open", key=f"cmp_load_{i}", help="Open this version in the editor (the current deal is replaced)"):
                    load(from_dict(json.loads(v["fp"])), f"Opened '{v['name']}' in the editor")
                if c.button("Delete", key=f"cmp_del_{i}", help="Delete this version"):
                    ss.versions.pop(i)
                    st.rerun()

    # ---------- choose what to compare
    options = [LIVE] + [v["name"] for v in ss.versions]
    if len(options) < 2:
        ui.empty_state("📝", "Save a version to start comparing",
                       "Save the current deal, change one or two inputs, and the live deal is compared with the saved version. "
                       "Save up to four versions.")
        return
    pick = st.multiselect("Compare", options, default=options[-min(len(options), 4):][::-1] if len(options) > 2 else options,
                          max_selections=4, key="cmp_pick")
    if len(pick) < 2:
        st.info("Pick at least two versions to compare.", icon=":material/info:")
        return
    fps = [json.dumps(to_dict(P), sort_keys=True, default=str) if n == LIVE else next(v["fp"] for v in ss.versions if v["name"] == n)
           for n in pick]
    results = [_run(fp) for fp in fps]

    ui.section("Headline numbers")
    st.markdown(_table_html(pick, results), unsafe_allow_html=True)
    st.caption(f"Differences are measured against the first column ({pick[0]}). Highlighted = the best value in the row.")

    # ---------- chart: cumulative developer cash for each version
    try:
        import plotly.graph_objects as go
        f = go.Figure()
        for n, res in zip(pick, results):
            cum = res[2]
            f.add_scatter(x=[f"Q{i}" for i in range(1, len(cum) + 1)], y=cum, name=n, mode="lines",
                          line=dict(width=3, shape="spline", smoothing=0.5))
        f.add_hline(y=0, line_color="#CBD5E1")
        f.update_layout(title="Developer's cumulative cash – lower dip = more funding needed; earlier rise = faster payback",
                        height=380, hovermode="x unified", yaxis_title="₹ Cr")
        st.plotly_chart(f, width="stretch", config={"displayModeBar": False})
    except ImportError:
        pass

    # ---------- what is different
    ui.section("What is different in the inputs")
    a = json.loads(fps[0])
    for n, fp in zip(pick[1:], fps[1:]):
        rows, total = _diffs(a, json.loads(fp))
        with st.expander(f":material/difference: {pick[0]}  →  {n}: {total} input(s) differ", expanded=len(pick) == 2):
            if not rows:
                st.caption("The inputs are identical.")
            else:
                st.dataframe([{"Input": k, pick[0]: x, n: y} for k, x, y in rows], hide_index=True, width="stretch")
                if total > len(rows):
                    st.caption(f"… and {total - len(rows)} more.")
