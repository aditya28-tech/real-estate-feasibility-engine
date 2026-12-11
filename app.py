"""
app.py  -  the Real Estate Feasibility Engine (Streamlit).

Run with:   streamlit run app.py

The app starts as a BLANK TEMPLATE - every input is 0 or empty, exactly like the Excel FINAL template - and every
result is driven only by what you type. After each change the whole engine re-runs (a fraction of a second):
the live scoreboard at the top of every page shows what your last edit did, problems appear right next to the
field that caused them, and the setup tracker fills up as you go.
"""
from __future__ import annotations

import copy
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _fresh_code():
    """After an update is pulled into a running server, Python can keep the OLD engine modules in memory (the page
    reruns, but imported modules do not). If the funding step is missing from what is loaded, reload everything in order."""
    import importlib, sys
    ei, ec = sys.modules.get("engine.inputs"), sys.modules.get("engine.cashflow")
    if (ei is None or hasattr(ei, "Funding")) and (ec is None or hasattr(ec, "build_funding")):
        return
    for name in ("engine.inputs", "engine.timeline", "engine.curves", "engine.collections", "engine.costs", "engine.funding",
                 "engine.cashflow", "engine.report", "engine.stress", "engine.export", "engine.memo", "engine.excel_check",
                 "ui", "dashboard", "stress_view", "funding_view", "limits_view", "compare_view"):
        if name in sys.modules:
            importlib.reload(sys.modules[name])
        else:
            try:
                importlib.import_module(name)
            except Exception:
                pass


_fresh_code()

from engine.inputs import (
    BAR_AUTHORITIES, BAR_LAND_USES, BASIC_CURVES, BOOKING_TRIGGERS, CATEGORIES, COMPOUNDING, CONS_MODES, CONSTRUCTION_HEADS,
    CONTINGENCY_BASES, COST_CURVES, CRORE, DEAL_TYPES, EDC_BASES, ENTITIES, HORIZON_Q, LAND_CURVES, LAUNCH_MODES, LINK_EVENTS,
    PROJECT_TYPES, SPARE_BASES, SQFT_PER_SQYD, SQYD_PER_ACRE, SQYD_PER_BIGHA, TRIGGER_HELP, TRIGGERS, ZONES,
    CostHead, ClpPlan, Funding, Milestone, Product, Project, Scenario, Timing, blank_product, blank_project, check_inputs, from_dict, is_blank,
    milestone_problem, sample_project, to_dict,
)
from engine.cashflow import run_model
from engine.collections import booking_lag, due_quarter
from engine.timeline import fy_label, q1_end
from engine.export import build_excel_report, project_from_excel
from engine.stress import outcome
from dashboard import gantt_figure, render_dashboard
from stress_view import compute_tables, render_stress
import funding_view
import ui

st.set_page_config(page_title="Real Estate Feasibility Engine", page_icon=":material/domain:", layout="wide")
ui.inject_css()
if st.session_state.pop("reset_fx", False):      # one-shot 'back to zero' animation after the Blank button
    ui.reset_fx()
ss = st.session_state

# ============================================================================ state & engine run
if "project" not in ss:
    ss.project = blank_project()                 # start from zero, like the Excel template


def _upgrade(p):
    """A project created by an older version of the app (still in this browser session) has no funding block, or is an
    instance of the old class. Rebuild it from its plain data so every new step finds what it needs."""
    import dataclasses
    plain = lambda v: dataclasses.asdict(v) if dataclasses.is_dataclass(v) else (
        [dataclasses.asdict(x) if dataclasses.is_dataclass(x) else x for x in v] if isinstance(v, list) else v)
    d = {f.name: plain(getattr(p, f.name)) for f in dataclasses.fields(Project) if hasattr(p, f.name)}
    return from_dict(json.loads(json.dumps(d, default=str)))


if type(ss.project) is not Project or not hasattr(ss.project, "funding"):
    ss.project = _upgrade(ss.project)
P = ss.project

PAGES = ["🏠 Start", "📊 Dashboard", "🧪 Stress & Monte Carlo", "1 · Project & land", "2 · Scenarios", "3 · Products",
         "4 · Product timing", "5 · Cost heads", "6 · Calculators", "7 · Payment plans", "8 · Tax & benchmarks", "9 · Funding",
         "🎯 Deal limits", "⚖️ Compare deals", "✅ Checks & summary"]
STEP_PAGES = PAGES[3:12]


def go_to(page: str):
    ss.goto = page
    st.rerun()


def rerun_after_edit(editor_key: str):
    """Commit pattern for editable tables: the project is already updated -> forget the table's edits, redraw."""
    ss.pop(editor_key, None)
    st.rerun()


def load(project, message, reset=False):
    """Swap in a new project. reset=True (the Blank button) keeps the last results so the scoreboard can roll them
    down to zero, and plays a short 'back to zero' wipe."""
    ss.project = project
    keep = ("last_score",) if reset else ()
    for k in ("report", "mc", "celebrated", "done_steps", "last_score", "prev_score", "last_fp", "baseline_fp", "saved_once"):
        if k not in keep:
            ss.pop(k, None)
    ss.toast_msg = message
    if reset:
        ss.reset_fx = True
    st.rerun()


FINGERPRINT = json.dumps(to_dict(P), sort_keys=True, default=str)
ss.setdefault("baseline_fp", FINGERPRINT)            # the project as it was opened, loaded or last saved
UNSAVED = FINGERPRINT != ss.baseline_fp


def _mark_saved():
    """Runs when any 'Save' button is clicked: the downloaded file now matches the project, so the reminder clears."""
    ss.baseline_fp = json.dumps(to_dict(ss.project), sort_keys=True, default=str)
    ss.saved_once = True
    ss.toast_msg = "Progress saved – open this file any time with 'Open project file'"


def save_button(label=":material/save: Save project file", key=None, **kw):
    """One-click download of the project file (.json). Opening it later restores every input exactly."""
    st.download_button(label, json.dumps(to_dict(P), indent=2, ensure_ascii=False),
                       file_name=f"{(P.info.name or 'project').split(' (')[0].replace(' ', '_')}.json",
                       mime="application/json", on_click=_mark_saved, key=key, **kw)


@st.cache_data(show_spinner="Running the stress tables (about 150 model runs)…", max_entries=8)
def stress_tables(fp: str):
    return compute_tables(from_dict(json.loads(fp)))


try:
    RES = run_model(P)
except Exception as exc:                          # an unforeseen input combination – never crash the screens
    RES, ENGINE_ERROR = None, str(exc)
else:
    ENGINE_ERROR = ""
issues = check_inputs(P, RES["costs"] if RES else None)
EXTRA = [p for p in (RES["problems"] if RES else []) if not any(p.endswith(i.message) for i in issues)]
STEPS = ui.setup_progress(P, issues, RES)
REV = RES["cashflow"].pnl["revenue"] if RES else 0.0
ALL_OK = bool(RES) and not issues and not EXTRA and REV > 0
CUR = ui.scoreboard_values(RES)
EXTRAS = ui.scoreboard_extras(P, RES)

# ---- remember the previous results so every page can show what the last edit changed (+ small celebrations)
if ss.get("last_fp") != FINGERPRINT:
    ss.prev_score, ss.last_score, ss.last_fp = ss.get("last_score"), CUR, FINGERPRINT
    done_now = {s["page"] for s in STEPS if s["done"] and s["required"]}
    if ss.get("done_steps") is not None:
        for s in STEPS:
            if s["page"] in done_now - ss.done_steps:
                st.toast(f"{s['title']} – done", icon=":material/check_circle:")
    ss.done_steps = done_now
if ALL_OK and not ss.get("celebrated"):
    st.toast("All checks passed – your feasibility is ready.", icon=":material/verified:")
    ss.celebrated = True
elif not ALL_OK:
    ss.celebrated = False
if ss.get("toast_msg"):
    st.toast(ss.pop("toast_msg"), icon=":material/info:")


def issues_for(section: str, item: str | None = None) -> list:
    return [i for i in issues if i.section == section and (item is None or i.item == item)]


def show(section: str, item: str):
    for i in issues_for(section, item):
        st.error(i.message, icon="⚠️")


def row_status(section: str, item: str) -> str:
    msgs = [i.message.split(": ", 1)[-1] for i in issues_for(section, item)]
    return "✔" if not msgs else "⚠ " + " | ".join(msgs)


def pct_in(label, value, key=None, help=None, max_value=100.0, step=0.25, container=st):
    """Percentage field: shown as 32 (%) but stored as 0.32."""
    return container.number_input(label, value=round(float(value or 0) * 100, 6), min_value=-100.0, max_value=max_value,
                                  step=step, format="%.2f", key=key, help=help) / 100


def pick(container, label, options, current, **kw):
    """Selectbox that starts empty ('Choose…') until something is picked."""
    return container.selectbox(label, options, index=options.index(current) if current in options else None,
                               placeholder="Choose…", **kw)


def step_header(page: str, title: str, subtitle: str):
    n = STEP_PAGES.index(page) + 1
    ui.header_with_scoreboard(title, subtitle, f"Step {n} of {len(STEP_PAGES)}", CUR, ss.get("prev_score"), EXTRAS)


def step_footer(page: str):
    i = STEP_PAGES.index(page)
    st.divider()
    c1, _, c2, c3 = st.columns([1, 0.6, 1, 1])
    if i > 0 and c1.button(f"← {STEP_PAGES[i - 1]}", width="stretch", key=f"prev_{i}"):
        go_to(STEP_PAGES[i - 1])
    with c2:
        save_button(":material/save: Save progress" + (" ●" if UNSAVED else ""), key=f"save_{i}", width="stretch",
                    help="Downloads your project file. Open it later (sidebar → Save / open) to carry on exactly where you left off.")
    nxt = STEP_PAGES[i + 1] if i + 1 < len(STEP_PAGES) else "📊 Dashboard"
    if c3.button(f"{nxt} →", width="stretch", type="primary", key=f"next_{i}"):
        go_to(nxt)


def handle_upload(key: str, label="Open a project file or Excel report"):
    up = st.file_uploader(label, type=["json", "xlsx"], key=key)
    if up is not None and ss.get("loaded_file") != up.file_id:
        try:
            raw = up.getvalue()
            proj = project_from_excel(raw) if up.name.lower().endswith(".xlsx") else from_dict(json.loads(raw))
            ss.loaded_file = up.file_id
            load(proj, f"Opened {up.name}")
        except Exception as exc:
            st.error(f"Could not open this file: {exc}")


def make_memo() -> bytes:
    """One-page PDF memo, including the land limit at the developer-IRR hurdle (solved on the live model)."""
    from engine.memo import build_memo_pdf
    import limits_view
    limit = None
    hurdle = P.finance.benchmarks["developer_irr"]
    if P.info.deal_type in ("JV", "Outright"):
        try:
            a, s_ = limits_view.solve(P, P.info.deal_type, "developer_irr", "irr", hurdle)
            if s_ == "never":
                limit = {"text": f"Even with {'a 0% landowner share' if P.info.deal_type == 'JV' else 'free land'} the "
                                 f"{hurdle:.0%} hurdle is not reached."}
            elif P.info.deal_type == "JV":
                limit = {"text": f"At the {hurdle:.0%} hurdle the landowner can receive up to <b>{a:.1%}</b> of revenue "
                                 f"(today {P.land.lo_share:.1%})."}
            else:
                limit = {"text": f"At the {hurdle:.0%} hurdle the land is worth up to <b>₹{a:,.0f} per sq yd</b> "
                                 f"(₹{a * P.land.area_sqyd / 1e7:,.1f} Cr; today ₹{P.land.purchase_rate:,.0f})."}
        except Exception:
            limit = None
    return build_memo_pdf(P, RES, ui.verdict(P, RES, issues), limit)


def offer_card():
    """'Our offer vs market' in the Land box: the offer in ₹/sq yd and ₹ Cr, its premium to market, and the most the deal can
    pay at the developer-IRR hurdle (solved on the full model, cached until an input changes)."""
    import limits_view
    L, deal = P.land, P.info.deal_type
    if not (L.area_sqyd > 0 and L.market_rate > 0):
        return
    rev = RES["cashflow"].pnl["revenue"] if RES else 0.0
    if deal == "JV":
        if rev <= 0:
            st.caption("Our offer vs market appears once the deal has revenue (products, rates and a payment plan).")
            return
        offer_px = L.lo_share * rev * CRORE / L.area_sqyd             # JV land cost = landowner share × revenue
    else:
        offer_px = L.purchase_rate
        if offer_px <= 0:
            return
    hurdle = P.finance.benchmarks.get("developer_irr") or 0.0
    lim_px = lim_share = None
    if rev > 0 and hurdle > 0:
        fp = json.dumps(to_dict(P), sort_keys=True, default=str)
        a, status = limits_view._solve_cached(fp, deal, "developer_irr", "irr", hurdle)
        if status != "never" and a is not None:
            if deal == "JV":
                lim_share, lim_px = a, a * rev * CRORE / L.area_sqyd
            else:
                lim_px = a
    st.markdown(ui.offer_card_html(deal, offer_px, L.market_rate, L.area_sqyd, lim_px, f"Max at {hurdle:.0%} IRR", hurdle,
                                   L.lo_share if deal == "JV" else None, lim_share), unsafe_allow_html=True)


NAV_LABEL = {"🏠 Start": ":material/home: Start", "📊 Dashboard": ":material/space_dashboard: Dashboard",
             "🧪 Stress & Monte Carlo": ":material/science: Stress & Monte Carlo", "✅ Checks & summary": ":material/fact_check: Checks & summary",
             "🎯 Deal limits": ":material/target: Deal limits (max land price)", "⚖️ Compare deals": ":material/compare_arrows: Compare deals"}


def badge(page: str) -> str:
    """Navigation label: a clean icon or step number, plus a small status (open checks, done, verdict colour)."""
    label = NAV_LABEL.get(page, page)
    if page in ui.PAGE_SECTIONS:
        n = sum(1 for i in issues if i.section in ui.PAGE_SECTIONS[page])
        done = next((s["done"] for s in STEPS if s["page"] == page), False)
        return f"{label}  :orange[● {n}]" if n else (f"{label}  :green[✓]" if done else label)
    if page == "📊 Dashboard" and REV > 0:
        code = ui.verdict(P, RES, issues)[0]
        return f"{label}  " + dict(go=":green[● GO]", review=":orange[● REVIEW]", nogo=":red[● NO-GO]").get(code, ":gray[●]")
    if page == "✅ Checks & summary":
        n = len(issues) + len(EXTRA)
        return f"{label}  :orange[● {n}]" if n else label
    return label


# ============================================================================ sidebar
with st.sidebar:
    st.markdown(ui.brand_html(), unsafe_allow_html=True)
    st.caption(" · ".join(x for x in [P.info.name, P.info.project_type, P.info.deal_type, P.info.scenario] if x) or "Blank template – all inputs at zero")
    req = [s for s in STEPS if s["required"]]
    n_done = sum(s["done"] for s in req)
    st.progress(n_done / len(req), text=f"Setup progress · {n_done} of {len(req)} steps")
    if UNSAVED:
        st.markdown(f"<div class='unsaved'>{ui.icon('edit_note')}<span><b>Unsaved changes</b><br>Save your progress so a refresh "
                    "or a closed tab doesn't lose them.</span></div>", unsafe_allow_html=True)
        save_button(":material/save: Save progress now", key="save_side", type="primary", width="stretch")
    elif ss.get("saved_once"):
        st.markdown(f"<div class='saved'>{ui.icon('cloud_done')}<span>All changes saved to your file</span></div>", unsafe_allow_html=True)
    if "goto" in ss:
        ss.nav = ss.pop("goto")
    page = st.radio("Go to", PAGES, key="nav", format_func=badge, label_visibility="collapsed")

    st.divider()
    if ALL_OK:
        st.success("All checks passed", icon=":material/verified:")
    elif is_blank(P):
        st.info("Empty template – start with step 1", icon=":material/info:")
    else:
        st.error(f"{len(issues) + len(EXTRA) or 1} open check(s)", icon=":material/error:")
    if REV > 0:
        st.markdown(ui.side_stats_html([("GDV", f"₹{REV:,.0f} Cr"), ("EBITDA", ui.fmt_pct(CUR["margin"])),
                                        ("Dev IRR", ui.fmt_pct(CUR["irr"])), ("Peak", f"₹{CUR['peak']:,.1f} Cr")]), unsafe_allow_html=True)

    st.divider()
    with st.expander(":material/table_view: Excel report", expanded=False):
        inc_stress = st.checkbox("Include stress tests (+ ~2 s)", value=True, disabled=not ALL_OK)
        mc_now = ss.get("mc")
        mc_ok = bool(mc_now and mc_now["fp"] == FINGERPRINT)
        st.caption("Monte Carlo: " + ("included (latest run)" if mc_ok else "run it on 'Stress & Monte Carlo' to include it"))
        if st.button("Build Excel report", width="stretch", disabled=RES is None):
            with st.spinner("Building the report…"):
                data = build_excel_report(P, RES, stress_tables(FINGERPRINT) if (inc_stress and ALL_OK) else None,
                                          mc_now["res"] if mc_ok else None)
            ss.report = dict(fp=FINGERPRINT, data=data)
        rep = ss.get("report")
        if rep and rep["fp"] == FINGERPRINT:
            st.download_button(":material/download: Download Excel report", rep["data"], type="primary", width="stretch",
                               file_name=f"{(P.info.name or 'Feasibility').split(' (')[0].replace(' ', '_')}_Feasibility_Report.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        elif rep:
            st.caption("Inputs changed since the last report – build it again.")
    with st.expander(":material/picture_as_pdf: One-page PDF memo", expanded=False):
        st.caption("Verdict, key numbers, funding, cash curve, land limit and takeaways on one A4 page – ready for management.")
        if st.button("Build PDF memo", width="stretch", disabled=not (RES and REV > 0)):
            with st.spinner("Writing the memo…"):
                ss.memo = dict(fp=FINGERPRINT, data=make_memo())
        memo = ss.get("memo")
        if memo and memo["fp"] == FINGERPRINT:
            st.download_button(":material/download: Download PDF memo", memo["data"], type="primary", width="stretch",
                               file_name=f"{(P.info.name or 'Feasibility').split(' (')[0].replace(' ', '_')}_Investment_Memo.pdf",
                               mime="application/pdf")
        elif memo:
            st.caption("Inputs changed since the last memo – build it again.")
    with st.expander(":material/save: Save / open", expanded=False):
        save_button(key="save_exp", width="stretch")
        handle_upload("up_sidebar", "Open project file / report")
    c1, c2 = st.columns(2)
    if c1.button(":material/auto_awesome: Sample", width="stretch", help="Load the dummy sample project (Project Aurora) to explore"):
        load(sample_project(), "Sample project loaded – explore, then start your own")
    if c2.button(":material/restart_alt: Blank", width="stretch", help="Clear everything back to the zero template"):
        load(blank_project(), "Blank template – every input is back at zero", reset=True)


# ============================================================================ START page
if page == "🏠 Start":
    ui.hero("Real estate feasibility, without the rework",
            "Describe the deal with rules (quarters, curves, payment plans) and the engine builds all 40 quarters, the cash flow, "
            "IRR, NPV and stress tests by itself. Change the plan, not the spreadsheet.", "Welcome")
    if is_blank(P):
        c = st.columns(3)
        with c[0]:
            st.markdown(ui.feature_card_html("edit_note", "Start from zero", "Every input is 0 or empty. Fill the 8 steps in order; "
                                             "the live scoreboard shows the effect of each entry."), unsafe_allow_html=True)
            if st.button("Start step 1 →", type="primary", width="stretch"):
                go_to("1 · Project & land")
        with c[1]:
            st.markdown(ui.feature_card_html("auto_awesome", "Explore the sample", "Project Aurora, a dummy mixed-use JV deal, fully "
                                             "filled so you can click around and see every screen working."), unsafe_allow_html=True)
            if st.button("Load the sample", width="stretch"):
                load(sample_project(), "Sample project loaded – explore, then start your own")
        with c[2]:
            st.markdown(ui.feature_card_html("folder_open", "Open a saved deal", "A project file (.json) saved from this app, "
                                             "or an Excel report it produced."), unsafe_allow_html=True)
            handle_upload("up_start", "Choose a file")
        st.write("")
    left, right = st.columns([1.3, 1])
    with left:
        ui.section("Your setup")
        st.markdown(ui.steps_html(STEPS), unsafe_allow_html=True)
    with right:
        nxt = next((s for s in STEPS if s["required"] and not s["done"]), None)
        ui.section("Next step")
        if nxt:
            extra = f" · {nxt['errors']} check(s) to fix" if nxt["errors"] else ""
            st.markdown(ui.feature_card_html("arrow_forward", nxt["title"], nxt["need"].capitalize() + extra), unsafe_allow_html=True)
            if st.button(f"Go to {nxt['page']}", type="primary", width="stretch", icon=":material/arrow_forward:"):
                go_to(nxt["page"])
        else:
            code, label, reason = ui.verdict(P, RES, issues)
            st.markdown(ui.verdict_html(code, label, reason), unsafe_allow_html=True)
            if st.button("Open the dashboard →", type="primary", width="stretch"):
                go_to("📊 Dashboard")
        ui.section("How it works")
        st.markdown("1. **Rules, not numbers per quarter** – launch Q3, sell over 8 quarters, S-curve construction.\n"
                    "2. **The engine builds the quarters** – timeline, curves, collections, costs, cash flow.\n"
                    "3. **Read the verdict** – KPIs vs your benchmarks, then stress-test and run Monte Carlo.")

# ============================================================================ dashboard
elif page == "📊 Dashboard":
    if RES:
        render_dashboard(P, RES, issues)
    else:
        st.error(f"The engine could not run with these inputs: {ENGINE_ERROR}")

# ============================================================================ stress testing & Monte Carlo
elif page == "🧪 Stress & Monte Carlo":
    if ALL_OK:
        render_stress(P, FINGERPRINT, stress_tables)
    else:
        ui.hero("Stress testing & Monte Carlo", "Push the deal until it breaks.", "Risk lab")
        ui.empty_state("🧪", "The risk lab opens once the model is complete",
                       "Stress tests re-run the whole model about 150 times, so every check must pass first. "
                       "See <b>✅ Checks & summary</b> for what is still open.")

# ============================================================================ 1: project & land
elif page == "1 · Project & land":
    step_header(page, "Project & land", "Who, where, when – and what the land costs. Fields with ⚠️ underneath need fixing.")
    a, b = st.columns(2, gap="large")
    with a:
        with st.container(border=True):
            st.markdown("##### :material/sell: Project")
            P.info.name = st.text_input("Project name", P.info.name, placeholder="e.g. Project Aurora")
            P.info.location = st.text_input("Location", P.info.location, placeholder="e.g. Sample City, Rajasthan")
            P.info.project_type = pick(st, "Project type", PROJECT_TYPES, P.info.project_type,
                                       help="Only products whose zone belongs to this type are calculated (Mixed = all).") or ""
            show("Project", "Project type")
            P.info.start_date = st.date_input("Project start date", P.info.start_date, min_value=date(2020, 1, 1),
                                              max_value=date(2045, 12, 31), format="DD/MM/YYYY",
                                              help="Any date, e.g. the deal signing date. Q1 is the calendar quarter it falls in, "
                                                   "so 15-Aug-2026 gives Q1 = Jul–Sep 2026, Q2 = Oct–Dec 2026, and so on.")
            if P.info.start_date:
                q1e = q1_end(P.info.start_date)
                q1s = date(q1e.year, q1e.month - 2, 1)
                st.markdown(f"<div class='qnote'>{ui.icon('event')}<span>Q1 = <b>{q1s:%d %b} – {q1e:%d %b %Y}</b> · "
                            f"Q2 starts {q1e + timedelta(days=1):%d %b %Y} · "
                            f"{fy_label(q1e)}</span></div>", unsafe_allow_html=True)
                left = (q1e - P.info.start_date).days + 1            # days of Q1 left from the start date (inclusive)
                if left < 46:                                         # less than half of the quarter is left
                    st.markdown(f"<div class='qnote warn'>{ui.icon('schedule')}<span>Only <b>{left} day{'s' if left != 1 else ''}</b> of Q1 are left after "
                                f"{P.info.start_date:%d %b}, but the model counts Q1 as a full quarter. If little really happens "
                                f"before {q1e + timedelta(days=1):%d %b %Y}, set launches and early costs from <b>Q2</b>.</span></div>",
                                unsafe_allow_html=True)
            show("Project", "start_date")
            c1, c2 = st.columns(2)
            P.info.deal_type = c1.radio("Deal type", DEAL_TYPES, index=DEAL_TYPES.index(P.info.deal_type) if P.info.deal_type in DEAL_TYPES else None,
                                        horizontal=True) or ""
            P.info.entity = c2.radio("Taxable entity", ENTITIES, index=ENTITIES.index(P.info.entity) if P.info.entity in ENTITIES else None,
                                     horizontal=True) or ""
            show("Project", "Deal type"); show("Project", "Taxable entity")
            P.info.scenario = pick(st, "Active scenario", [s.name for s in P.scenarios], P.info.scenario,
                                   help="Scenario values are set on step 2 (all 0% = no change).") or ""
            show("Project", "scenario")
            ov = st.number_input("Lifecycle for ROCE / CAGR (years) – 0 = use the project span",
                                 value=float(P.info.lifecycle_override_years or 0), min_value=0.0, step=0.5)
            P.info.lifecycle_override_years = ov or None
    with b:
        with st.container(border=True):
            st.markdown("##### :material/map: Land")
            L = P.land
            L.area_sqyd = st.number_input("Land area (sq yd)", value=float(L.area_sqyd), min_value=0.0, step=100.0)
            st.caption(f"= **{L.area_sqyd * SQFT_PER_SQYD:,.0f}** sq ft · **{L.area_sqyd / SQYD_PER_ACRE:,.2f}** acres · "
                       f"**{L.area_sqyd / SQYD_PER_BIGHA:,.2f}** bigha")
            c1, c2 = st.columns(2)
            L.market_rate = c1.number_input("Market rate (₹ / sq yd)", value=float(L.market_rate), min_value=0.0, step=500.0)
            L.dlc_rate_sqm = c2.number_input("DLC / circle rate (₹ / sq m)", value=float(L.dlc_rate_sqm), min_value=0.0, step=100.0)
            show("Land", "land_rates")
            if P.info.deal_type == "JV":
                c1, c2 = st.columns(2)
                L.lo_share = pct_in("Landowner revenue share (%)", L.lo_share, container=c1)
                L.stamp_duty_jv = pct_in("Stamp duty – JV (% of DLC value)", L.stamp_duty_jv, step=0.05, container=c2)
                show("Land", "lo_share")
                offer_card()
            elif P.info.deal_type == "Outright":
                c1, c2 = st.columns(2)
                L.purchase_rate = c1.number_input("Purchase rate (₹ / sq yd)", value=float(L.purchase_rate), min_value=0.0, step=500.0)
                L.stamp_duty_outright = pct_in("Stamp duty – outright (%)", L.stamp_duty_outright, step=0.05, container=c2)
                show("Land", "purchase_rate")
                offer_card()
                c1, c2, c3 = st.columns(3)
                L.payment_curve = pick(c1, "Land payment curve", LAND_CURVES, L.payment_curve) or ""
                L.payment_start_q = int(c2.number_input("Start quarter", value=int(L.payment_start_q), min_value=0, max_value=HORIZON_Q))
                L.payment_end_q = int(c3.number_input("End quarter", value=int(L.payment_end_q), min_value=0, max_value=HORIZON_Q,
                                                      disabled=L.payment_curve == "Upfront"))
                show("Land", "payment")
            else:
                st.info("Pick a deal type on the left to see the JV or outright land fields.", icon="👈")
            if RES and (RES["costs"].land_value_market or RES["costs"].stamp_duty):
                st.caption(f"Land value at market ₹{RES['costs'].land_value_market:,.2f} Cr · stamp duty ₹{RES['costs'].stamp_duty:,.2f} Cr")
    step_footer(page)

# ============================================================================ 2: scenarios
elif page == "2 · Scenarios":
    step_header(page, "Scenarios", "Every value is a % change, so 0 = no change. Delay pushes every fixed launch / construction start later.")
    df = pd.DataFrame([{"Scenario": s.name, "Sales period change %": s.sales_period_change * 100, "Price change %": s.price_change * 100,
                        "Construction cost change %": s.cost_change * 100, "Delay (quarters)": int(s.delay_q),
                        "Check": row_status("Scenarios", s.name)} for s in P.scenarios])
    ed = st.data_editor(df, key="ed_scen", hide_index=True, width="stretch", num_rows="fixed", column_config={
        "Scenario": st.column_config.TextColumn(disabled=True),
        "Sales period change %": st.column_config.NumberColumn(min_value=-90.0, step=5.0, format="%+.1f%%", help="+50 = sales take 50% longer"),
        "Price change %": st.column_config.NumberColumn(min_value=-90.0, step=0.5, format="%+.1f%%"),
        "Construction cost change %": st.column_config.NumberColumn(min_value=-90.0, step=0.5, format="%+.1f%%"),
        "Delay (quarters)": st.column_config.NumberColumn(min_value=0, step=1),
        "Check": st.column_config.TextColumn(disabled=True)})
    if not ed.equals(df):
        for s, (_, r) in zip(P.scenarios, ed.iterrows()):
            n = lambda c: 0.0 if pd.isna(r[c]) else float(r[c])
            s.sales_period_change, s.price_change, s.cost_change = n("Sales period change %") / 100, n("Price change %") / 100, \
                n("Construction cost change %") / 100
            s.delay_q = int(n("Delay (quarters)"))
        rerun_after_edit("ed_scen")
    if ALL_OK:
        ui.section("Scenario preview")
        rows = []
        for s in P.scenarios:
            o = outcome(P, scenario=s.name)
            rows.append(dict(name=s.name, irr=o["developer_irr"], pat=o["pat"], peak=o["peak"], payback=o["payback_q"],
                             price=s.price_change, cost=s.cost_change, speed=s.sales_period_change, delay=s.delay_q))
        st.markdown(ui.scenario_cards_html(rows, P.info.scenario, P.finance.benchmarks.get("developer_irr") or 0), unsafe_allow_html=True)
        st.caption("Badges compare each scenario with the active one. The bar's dark tick is your developer-IRR hurdle.")
    else:
        st.caption("A side-by-side preview of the three scenarios appears here once all checks pass.")
    step_footer(page)

# ============================================================================ 3: products
elif page == "3 · Products":
    step_header(page, "Product mix", "One row per product. Use a quick-add button or the ➕ under the table, then fill the zeros. "
                "**Active** is automatic: included AND its zone fits the project type.")
    q = st.columns(5)
    presets = [("🏡 Villa", "Villas", "Villa Development", "Villa"), ("🏢 Apartments", "Apartments", "Apartment Development", "Apartment"),
               ("🛏️ Studios", "Studios", "Apartment Development", "Studio"), ("🏬 Commercial", "Retail", "Apartment Development", "Commercial"),
               ("🗺️ Plots", "Plots", "Plotted Development", "Plot")]
    for col, (lab, name, zone, cat) in zip(q, presets):
        if col.button(f"➕ {lab}", width="stretch"):
            existing = {p.name for p in P.products}
            k, nm = 1, name
            while nm in existing:
                k += 1; nm = f"{name} {k}"
            P.products.append(blank_product(nm, zone, cat))
            rerun_after_edit("ed_prod")
    active = {p.name for p in P.active_products()}
    plans = [pl.name for pl in P.plans]
    rev = RES["curves"].revenue if RES else {}
    COLS = ["Include", "Product", "Zone", "Category", "Area (sq ft)", "Sales rate (₹/sq ft)", "Construction (₹/sq ft)", "Launch Q (fixed)",
            "Sales period (qtrs)", "Sales curve", "Payment plan", "Construction start Q (fixed)", "Construction (qtrs)", "Construction curve",
            "Active", "Revenue (₹ Cr)", "Check"]
    df = pd.DataFrame([{
        "Include": p.include, "Product": p.name, "Zone": p.zone or None, "Category": p.category or None,
        "Area (sq ft)": float(p.area_sqft), "Sales rate (₹/sq ft)": float(p.rate), "Construction (₹/sq ft)": float(p.construction_rate),
        "Launch Q (fixed)": int(p.launch_q), "Sales period (qtrs)": int(p.sales_period_q), "Sales curve": p.sales_curve or None,
        "Payment plan": p.clp_plan or None, "Construction start Q (fixed)": int(p.construction_start_q),
        "Construction (qtrs)": int(p.construction_duration_q), "Construction curve": p.construction_curve or None,
        "Active": "Yes" if p.name in active else ("Excluded by type" if p.include else "Off"),
        "Revenue (₹ Cr)": round(rev.get(p.name, 0.0), 2), "Check": row_status("Products", p.name)} for p in P.products], columns=COLS)
    if df.empty:
        df = df.astype({"Include": bool, "Product": object, "Area (sq ft)": float, "Sales rate (₹/sq ft)": float,
                        "Construction (₹/sq ft)": float, "Launch Q (fixed)": "Int64", "Sales period (qtrs)": "Int64",
                        "Construction start Q (fixed)": "Int64", "Construction (qtrs)": "Int64", "Revenue (₹ Cr)": float})
    num = lambda **k: st.column_config.NumberColumn(**k)
    ed = st.data_editor(df, key="ed_prod", hide_index=True, width="stretch", num_rows="dynamic", column_config={
        "Include": st.column_config.CheckboxColumn(default=True),
        "Zone": st.column_config.SelectboxColumn(options=ZONES), "Category": st.column_config.SelectboxColumn(options=CATEGORIES),
        "Area (sq ft)": num(min_value=0, step=1000, format="%d"), "Sales rate (₹/sq ft)": num(min_value=0, step=100, format="%d"),
        "Construction (₹/sq ft)": num(min_value=0, step=50, format="%d"),
        "Launch Q (fixed)": num(min_value=0, max_value=HORIZON_Q, step=1), "Sales period (qtrs)": num(min_value=0, max_value=HORIZON_Q, step=1),
        "Sales curve": st.column_config.SelectboxColumn(options=BASIC_CURVES), "Payment plan": st.column_config.SelectboxColumn(options=plans),
        "Construction start Q (fixed)": num(min_value=0, max_value=HORIZON_Q, step=1),
        "Construction (qtrs)": num(min_value=0, max_value=HORIZON_Q, step=1),
        "Construction curve": st.column_config.SelectboxColumn(options=BASIC_CURVES),
        "Active": st.column_config.TextColumn(disabled=True), "Revenue (₹ Cr)": num(disabled=True, format="%.2f"),
        "Check": st.column_config.TextColumn(disabled=True, width="large")})
    if not ed.equals(df):
        old = {i: p for i, p in enumerate(P.products)}
        new = []
        for i, r in ed.reset_index(drop=True).iterrows():
            v = lambda col, d: d if pd.isna(r[col]) else r[col]
            prev = old.get(i)
            name = str(v("Product", ""))
            prod = Product(name, v("Zone", ""), v("Category", ""), bool(v("Include", True)),
                           float(v("Area (sq ft)", 0)), float(v("Sales rate (₹/sq ft)", 0)), float(v("Construction (₹/sq ft)", 0)),
                           int(v("Launch Q (fixed)", 0)), int(v("Sales period (qtrs)", 0)), v("Sales curve", ""),
                           v("Payment plan", ""), int(v("Construction start Q (fixed)", 0)),
                           int(v("Construction (qtrs)", 0)), v("Construction curve", ""),
                           copy.deepcopy(prev.timing) if prev else Timing())
            if prev and prev.name != name:                       # renamed -> keep links pointing to it
                for q_ in P.products + new:
                    for attr in ("launch_link_product", "cons_link_product"):
                        if getattr(q_.timing, attr) == prev.name: setattr(q_.timing, attr, name)
            new.append(prod)
        P.products = new
        rerun_after_edit("ed_prod")
    show("Products", "names"); show("Products", "active")
    if not plans and P.products:
        st.info("No payment plan exists yet – create one on **7 · Payment plans**, then pick it in the 'Payment plan' column.", icon="💳")
    if RES and REV > 0:
        cr = RES["costs"]
        c1, c2 = st.columns(2)
        r_ = pd.Series(RES["curves"].revenue).sort_values()
        f = go.Figure(go.Bar(x=r_.values, y=r_.index, orientation="h", marker_color=ui.BLUE, text=[f"₹{x:,.0f} Cr" for x in r_.values],
                             textposition="outside"))
        f.update_layout(title="Revenue by product (₹ Cr)", height=300, margin=dict(l=10, r=40, t=40, b=10), plot_bgcolor="white")
        c1.plotly_chart(f, width="stretch")
        a_ = pd.Series({p.name: p.area_sqft for p in P.active_products()})
        f = go.Figure(go.Pie(labels=a_.index, values=a_.values, hole=0.6, textinfo="label+percent"))
        f.update_layout(title="Saleable area mix", height=300, margin=dict(l=10, r=10, t=40, b=10), showlegend=False,
                        annotations=[dict(text=f"{cr.total_sa:,.0f}<br>sq ft", showarrow=False, font=dict(size=14))])
        c2.plotly_chart(f, width="stretch")
    step_footer(page)

# ============================================================================ 4: product timing
elif page == "4 · Product timing":
    step_header(page, "Product timing", "Fixed = uses the quarter typed on step 3. Linked = X quarters after an event of a product listed "
                "ABOVE it (put the lead product first). Offset 0 = same quarter, 1 = next, −1 = one before.")
    if not P.products:
        ui.empty_state("📅", "No products yet", "Add products on step 3 – their launch and construction timing is set here.")
    else:
        names = [p.name for p in P.products]
        notes = {n: t.note for n, t in RES["timeline"].products.items()} if RES else {}
        df = pd.DataFrame([{
            "Product": p.name, "Launch timing": p.timing.launch_mode or None, "Launch – linked product": p.timing.launch_link_product,
            "Launch – event": p.timing.launch_link_event, "Launch offset": int(p.timing.launch_offset or 0),
            "Construction timing": p.timing.cons_mode or None, "Construction – linked product": p.timing.cons_link_product,
            "Construction – event": p.timing.cons_link_event, "Construction offset": int(p.timing.cons_offset or 0),
            "Result": notes.get(p.name, "— (not active)"), "Check": row_status("Timing", p.name)} for p in P.products])
        sel = lambda opts: st.column_config.SelectboxColumn(options=opts)
        ed = st.data_editor(df, key="ed_time", hide_index=True, width="stretch", num_rows="fixed", column_config={
            "Product": st.column_config.TextColumn(disabled=True), "Launch timing": sel(LAUNCH_MODES),
            "Launch – linked product": sel(names), "Launch – event": sel(LINK_EVENTS),
            "Launch offset": st.column_config.NumberColumn(min_value=-8, max_value=40, step=1),
            "Construction timing": sel(CONS_MODES), "Construction – linked product": sel(names), "Construction – event": sel(LINK_EVENTS),
            "Construction offset": st.column_config.NumberColumn(min_value=-8, max_value=40, step=1),
            "Result": st.column_config.TextColumn(disabled=True, width="large"), "Check": st.column_config.TextColumn(disabled=True)})
        if not ed.equals(df):
            for p, (_, r) in zip(P.products, ed.iterrows()):
                n = lambda col, d=None: d if pd.isna(r[col]) else r[col]
                p.timing = Timing(n("Launch timing", "Fixed quarter"), n("Launch – linked product"), n("Launch – event"), int(n("Launch offset", 0)),
                                  n("Construction timing", "Fixed quarter"), n("Construction – linked product"), n("Construction – event"),
                                  int(n("Construction offset", 0)))
            rerun_after_edit("ed_time")
        if RES:
            for e in RES["timeline"].errors: st.error(e, icon="⚠️")
            if RES["timeline"].products:
                st.plotly_chart(gantt_figure(P, RES["timeline"]), width="stretch")
                st.caption(f"The project runs {RES['timeline'].last_q} quarters. Drag a slider on the dashboard's quick what-if to see delays.")
    step_footer(page)

# ============================================================================ 5: cost heads
elif page == "5 · Cost heads":
    step_header(page, "Cost heads", "All 21 heads start at zero and switched off. Tick **Applicable**, type the rate and pick how the cost "
                "is spread. 'Auto' rows are calculated from other steps. Percent inputs are typed as % (4 = 4%).")
    META = {
        "land": ("JV: landowner share × revenue | Outright: price × area", "Auto", ""), "sd": ("From the land step", "Auto", ""),
        "brok": ("% × land value", "%", ""), "ovh": ("% × total revenue", "%", ""),
        "mkt": ("Input 1 % × built-up revenue + Input 2 % × plotted revenue", "%", "%"),
        "legal": ("₹/sq ft × total saleable area", "₹/sq ft", ""), "ews": ("Loss ₹/sq ft × EWS share × saleable area", "₹/sq ft", "%"),
        "cont": ("% × base chosen in 'Basis'", "%", ""), "edc": ("Input 1 per 'Basis'", "per basis", ""),
        "hotel": ("Fee per key (₹) × number of keys", "₹/key", "keys"), "furn": ("₹/sq ft × studio area", "₹/sq ft", ""),
        "gst": ("(Commercial + plot revenue) × unsold % × GST % × developer share", "% GST", "% unsold"),
        "aif": ("Calculator, step 6", "Auto", ""), "bar": ("Calculator, step 6", "Auto", "")}
    for k, n, cat in CONSTRUCTION_HEADS: META[k] = (f"Σ {cat} products (step 3)", "Auto", "")
    PCT1 = {"brok", "ovh", "mkt", "cont", "gst"}; PCT2 = {"mkt", "ews", "gst"}
    amounts = RES["costs"].amounts if RES else {}
    tsa = RES["costs"].total_sa if RES else 0

    def is_pct1(c, basis=None):
        b_ = basis if basis is not None else (c.rate2 if c.key == "edc" else c.basis)
        return c.key in PCT1 or (c.key == "edc" and b_ == "% of construction cost") or \
            (c.key.startswith("spare") and b_ in ("% of total revenue", "% of construction cost"))

    df = pd.DataFrame([{
        "Cost head": c.name, "How it is calculated": META.get(c.key, ("Spare: per 'Basis'", "per basis", ""))[0],
        "Input 1": None if c.rate1 is None else (c.rate1 * 100 if is_pct1(c) else float(c.rate1)),
        "Unit 1": META.get(c.key, ("", "per basis", ""))[1],
        "Input 2": (c.rate2 * 100 if c.key in PCT2 else float(c.rate2)) if isinstance(c.rate2, (int, float)) and not isinstance(c.rate2, bool) else None,
        "Unit 2": META.get(c.key, ("", "", ""))[2],
        "Basis": (c.rate2 or None) if c.key in ("cont", "edc") else (c.basis if c.key.startswith("spare") else None),
        "Applicable": bool(c.applicable),
        "Phasing curve": ("Follow Collections" if P.info.deal_type == "JV" else (P.land.payment_curve or None)) if c.key == "land" else (c.curve or None),
        "Start Q": c.start_q, "End Q": c.end_q,
        "Amount (₹ Cr)": round(amounts.get(c.key, 0.0), 2),
        "₹ / sq ft": round(amounts.get(c.key, 0.0) * CRORE / tsa, 0) if tsa else 0.0,
        "Check": row_status("Costs", c.key)} for c in P.costs])
    ed = st.data_editor(df, key="ed_cost", hide_index=True, width="stretch", num_rows="fixed", column_config={
        "Cost head": st.column_config.TextColumn(width="medium"), "How it is calculated": st.column_config.TextColumn(disabled=True),
        "Unit 1": st.column_config.TextColumn(disabled=True), "Unit 2": st.column_config.TextColumn(disabled=True),
        "Basis": st.column_config.SelectboxColumn(options=sorted(set(SPARE_BASES + EDC_BASES + CONTINGENCY_BASES))),
        "Phasing curve": st.column_config.SelectboxColumn(options=COST_CURVES),
        "Start Q": st.column_config.NumberColumn(min_value=0, max_value=HORIZON_Q, step=1),
        "End Q": st.column_config.NumberColumn(min_value=0, max_value=HORIZON_Q, step=1),
        "Amount (₹ Cr)": st.column_config.NumberColumn(disabled=True, format="%.2f"),
        "₹ / sq ft": st.column_config.NumberColumn(disabled=True, format="%d"),
        "Check": st.column_config.TextColumn(disabled=True, width="large")})
    if not ed.equals(df):
        auto = {"land", "aif", "bar", "sd"} | {k for k, _, _ in CONSTRUCTION_HEADS}
        for c, (_, r) in zip(P.costs, ed.iterrows()):
            g = lambda col: None if pd.isna(r[col]) else r[col]
            if c.key.startswith("spare"): c.name = str(g("Cost head") or c.name); c.basis = g("Basis")
            if c.key not in ("land", "sd"):
                c.applicable = bool(r["Applicable"])
            if c.key != "land":
                c.curve = g("Phasing curve") or ""
                c.start_q = None if g("Start Q") is None else int(g("Start Q"))
                c.end_q = None if g("End Q") is None else int(g("End Q"))
            if c.key in auto: continue
            if c.key in ("cont", "edc"):
                c.rate2 = g("Basis") or ""
            v1 = g("Input 1")
            if v1 is not None:
                c.rate1 = float(v1) / 100 if is_pct1(c, g("Basis") if c.key in ("edc",) or c.key.startswith("spare") else None) else float(v1)
            if c.key in PCT2 or c.key == "hotel":
                v2 = g("Input 2")
                c.rate2 = (float(v2) / 100 if c.key in PCT2 else float(v2)) if v2 is not None else c.rate2
        rerun_after_edit("ed_cost")
    show("Costs", "construction")
    c1, c2 = st.columns([1, 3])
    if c1.button("➕ Add a spare cost head", width="stretch"):
        n = sum(1 for c in P.costs if c.key.startswith("spare")) + 1
        P.costs.append(CostHead(f"spare{n}", f"Other cost {n}", rate1=0.0, applicable=False, curve="", basis=""))
        rerun_after_edit("ed_cost")
    if RES and RES["costs"].total_cost > 0:
        cr = RES["costs"]
        big = max(((c.name, amounts[c.key]) for c in P.costs if amounts.get(c.key, 0) > 0), key=lambda x: x[1], default=("–", 0.0))
        cgdv = cr.total_cost / cr.total_revenue if cr.total_revenue else None
        st.markdown(ui.headline_html([
            dict(icon="construction", label="Total cost", value=f"₹{cr.total_cost:,.2f} Cr", color="#F97316", soft="#FFF1E6", dark=True,
                 pill=f"{sum(1 for c in P.costs if amounts.get(c.key, 0) > 0)} active cost heads", note="incl. land"),
            dict(icon="pie_chart", label="Cost / GDV", value=ui.fmt_pct(cgdv) if cgdv is not None else "–", color=ui.CORAL, soft="#FFF1E6",
                 pill=f"EBITDA margin {1 - cgdv:.1%}" if cgdv is not None else "add revenue", note="lower is better"),
            dict(icon="square_foot", label="Cost per sq ft", value=f"₹{cr.total_cost * CRORE / tsa:,.0f}" if tsa else "–", color=ui.BLUE,
                 soft="#ECF0FD", pill=f"on {tsa:,.0f} sq ft" if tsa else "add saleable area", note="saleable area"),
            dict(icon="leaderboard", label="Largest cost head", value=f"₹{big[1]:,.1f} Cr", color=ui.NAVY, soft="#EEF2FB",
                 pill=f"{big[1] / cr.total_cost:.0%} of total" if cr.total_cost else "", note=big[0][:34]),
        ]), unsafe_allow_html=True)
        top = pd.Series({c.name: amounts[c.key] for c in P.costs if amounts.get(c.key, 0) > 0}).sort_values()
        f = go.Figure(go.Bar(x=top.values, y=top.index, orientation="h", marker_color=ui.NAVY, text=[f"₹{x:,.1f}" for x in top.values],
                             textposition="outside"))
        f.update_layout(title="Where the money goes (₹ Cr)", height=max(260, 26 * len(top) + 80), margin=dict(l=10, r=40, t=40, b=10),
                        plot_bgcolor="white")
        st.plotly_chart(f, width="stretch")
    step_footer(page)

# ============================================================================ 6: calculators
elif page == "6 · Calculators":
    step_header(page, "Calculators", "BAR / premium FAR, AIF interest and the early (initial) investment. Each only counts when its cost "
                "head is switched on (step 5).")
    t1, t2, t3 = st.tabs([":material/account_balance: BAR / premium FAR", ":material/savings: AIF cost", ":material/work: Initial investment"])
    with t1:
        b = P.bar
        c1, c2 = st.columns(2)
        b.authority = pick(c1, "Authority", BAR_AUTHORITIES, b.authority) or ""
        b.land_use = pick(c2, "Land use", BAR_LAND_USES, b.land_use) or ""
        b.free_far = c1.number_input("Free FAR (× land area)", value=float(b.free_far), min_value=0.0, step=0.1)
        b.loading_factor = c2.number_input("Loading factor (saleable ÷ built-up)", value=float(b.loading_factor), min_value=0.0, step=0.05)
        b.reserved_price_sqm = c1.number_input("Reserved price (₹ / sq m)", value=float(b.reserved_price_sqm), min_value=0.0, step=100.0)
        b.gst_applicable = c2.checkbox("GST on BAR applicable", b.gst_applicable)
        b.gst_rate = pct_in("GST rate on BAR (%)", b.gst_rate, container=c2)
        st.write("**BAR reserved-price % table** (0 or blank = combination not allowed)")
        df = pd.DataFrame({a: {u: (None if b.pct_table.get(u, {}).get(a) is None else b.pct_table[u][a] * 100) for u in BAR_LAND_USES}
                           for a in BAR_AUTHORITIES})
        ed = st.data_editor(df, key="ed_bar")
        if not ed.equals(df):
            b.pct_table = {u: {a: (None if pd.isna(ed.loc[u, a]) else float(ed.loc[u, a]) / 100) for a in BAR_AUTHORITIES} for u in BAR_LAND_USES}
            rerun_after_edit("ed_bar")
        show("BAR", "bar")
        if RES:
            x = RES["costs"].bar
            st.success(f"Free {x['free_sqm']:,.0f} sq m · planned {x['planned_sqm']:,.0f} sq m · extra {x['extra_sqm']:,.0f} sq m × "
                       f"₹{b.reserved_price_sqm:,.0f} × {x['pct']:.0%} = **₹{x['cost']:.2f} Cr**")
    with t2:
        a = P.aif
        c1, c2, c3 = st.columns(3)
        a.rate = pct_in("Interest rate (% p.a.)", a.rate, container=c1)
        a.tenure_years = c2.number_input("Tenure (years)", value=float(a.tenure_years), min_value=0.0, step=0.5)
        a.compounding = pick(c3, "Compounding", list(COMPOUNDING), a.compounding) or ""
        show("AIF", "aif")
        if RES:
            x = RES["costs"].aif
            st.info(f"Principal (land + stamp duty + brokerage) ₹{x['principal']:,.2f} Cr → interest **₹{x['cost']:,.2f} Cr**. "
                    f"Switch the 'AIF Cost' head on (step 5) to include it.", icon="💡")
    with t3:
        ii = P.initial
        st.write("**JV – advance to landowner and early payments** (only used in JV deals)")
        c1, c2, c3 = st.columns(3)
        ii.advance_pct = pct_in("Advance to landowner (% of land value at market)", ii.advance_pct, container=c1)
        ii.dd_amount = c2.number_input("Paid on due diligence (₹ Cr)", value=float(ii.dd_amount), min_value=0.0, step=0.5)
        ii.da_amount = c3.number_input("Paid at DA (₹ Cr)", value=float(ii.da_amount), min_value=0.0, step=0.5)
        show("Initial investment", "dd_da")
        ii.legal_share = pct_in("Share of legal & compliance paid before DA (%)", ii.legal_share, container=c1)
        ii.bar_share = pct_in("Share of BAR paid upfront (%)", ii.bar_share, container=c2)
        ii.dev_cost_pre_da = c3.number_input("Development cost before DA (₹ Cr)", value=float(ii.dev_cost_pre_da), min_value=0.0, step=0.5)
        ii.marketing_pre_launch = c3.number_input("Pre-launch marketing (₹ Cr)", value=float(ii.marketing_pre_launch), min_value=0.0, step=0.5)
        labels = {"token": "Term-sheet token (balance)", "dd": "Due diligence", "da": "At DA", "legal": "Legal & compliance",
                  "dev": "Pre-DA development", "marketing": "Pre-launch marketing", "sd": "Stamp duty", "brok": "Brokerage", "bar": "BAR (upfront share)"}
        items = RES["costs"].initial_items if RES else {}
        df = pd.DataFrame([{"Item": labels[k], "Amount (₹ Cr)": round(items.get(k, 0.0), 2), "Payout quarter": int(q or 0)}
                           for k, q in ii.payout_q.items()])
        ed = st.data_editor(df, key="ed_ii", hide_index=True, num_rows="fixed", column_config={
            "Item": st.column_config.TextColumn(disabled=True), "Amount (₹ Cr)": st.column_config.NumberColumn(disabled=True, format="%.2f"),
            "Payout quarter": st.column_config.NumberColumn(min_value=0, max_value=HORIZON_Q, step=1)})
        if not ed.equals(df):
            for k, (_, r) in zip(list(ii.payout_q), ed.iterrows()):
                ii.payout_q[k] = int(r["Payout quarter"]) if not pd.isna(r["Payout quarter"]) else 0
            rerun_after_edit("ed_ii")
        show("Initial investment", "payout_q")
        st.write("**Outright – initial outlay** = land + stamp duty + brokerage + shares below")
        c1, c2 = st.columns(2)
        ii.outright_construction_share = pct_in("Share of built-up construction (%)", ii.outright_construction_share, container=c1)
        ii.outright_legal_share = pct_in("Share of legal & compliance (%)", ii.outright_legal_share, container=c2)
        if RES:
            cr = RES["costs"]
            st.success(f"Initial investment – JV ₹{cr.initial_jv:,.2f} Cr · Outright ₹{cr.initial_outright:,.2f} Cr · "
                       f"**used ({P.info.deal_type or 'no deal type yet'}) ₹{cr.initial_used:,.2f} Cr**")
    step_footer(page)

# ============================================================================ 7: payment plans
elif page == "7 · Payment plans":
    step_header(page, "Payment plans (CLP)", "Any plan you like: each milestone can fall due days / months / quarters after booking, "
                "quarters after launch or construction start / end, at a construction %, in a fixed quarter or on a fixed date.")
    P.catch_up_lag = int(st.number_input("Catch-up lag – buyers who book after a milestone has fallen due pay it this many quarters "
                                         "after booking", value=int(P.catch_up_lag), min_value=0, max_value=4, step=1))
    show("CLP", "catch_up_lag")
    TEMPLATES = {pl.name: pl for pl in sample_project().plans}
    TEMPLATES["Time-linked – every quarter"] = ClpPlan("Time-linked – every quarter", [
        Milestone("Booking", "Booking + days", 0, 0.10), Milestone("Agreement (30 days)", "Booking + days", 30, 0.10)]
        + [Milestone(f"Instalment {k}", "Booking + quarters", k, 0.10) for k in range(1, 8)]
        + [Milestone("Possession", "Construction end + quarters", 1, 0.10)])
    names = [pl.name for pl in P.plans]

    with st.expander(":material/add: Create a plan" + ("" if names else " – start here"), expanded=not names):
        c1, c2 = st.columns(2)
        nn = c1.text_input("New plan name", placeholder="e.g. CLP – 12-Floor Tower")
        if c1.button("Create empty plan", disabled=not nn or nn in names):
            P.plans.append(ClpPlan(nn, [])); ss.plan_pending = nn; st.rerun()
        tpl = c2.selectbox("…or copy a ready-made template", list(TEMPLATES), index=None, placeholder="Choose a template")
        if c2.button("Copy template", disabled=tpl is None):
            k, nm = 1, tpl
            while nm in names:
                k += 1; nm = f"{tpl} ({k})"
            P.plans.append(ClpPlan(nm, copy.deepcopy(TEMPLATES[tpl].milestones))); ss.plan_pending = nm; st.rerun()

    if not names:
        ui.empty_state("💳", "No payment plan yet", "Create an empty plan or copy a template above. Every product needs a plan.")
    else:
        used_by = {pl: [p.name for p in P.products if p.clp_plan == pl] for pl in names}
        c1, c2 = st.columns([2, 1])
        if "plan_pending" in ss:
            ss.plan_sel = ss.pop("plan_pending")
        if ss.get("plan_sel") not in names:
            ss.plan_sel = names[0]
        choice = c1.selectbox("Plan", names, key="plan_sel", format_func=lambda n: f"{n}  {'⚠️' if issues_for('CLP', n) else '✔'}  "
                                                                                  f"(used by: {', '.join(used_by[n]) or 'none'})")
        plan = P.plan(choice)
        new_name = c2.text_input("Rename plan", plan.name)
        if new_name and new_name != plan.name and new_name not in names:
            for p in P.products:
                if p.clp_plan == plan.name: p.clp_plan = new_name
            plan.name = new_name
            ss.plan_pending = new_name
            st.rerun()

        # when each milestone falls due, for the first active product that uses this plan
        tl, cv = (RES["timeline"], RES["curves"]) if RES else (None, None)
        users = [p.name for p in P.active_products() if p.clp_plan == plan.name and tl and p.name in tl.products]

        def falls_due(m, prod):
            if not prod or milestone_problem(m):
                return "—"
            k = booking_lag(m)
            if k is not None:
                return "at booking" if k == 0 else f"{k} qtr(s) after booking"
            q = due_quarter(m, tl.products[prod], cv.cons_cum[prod], tl.end_dates[0])
            return "NOT REACHED" if q > HORIZON_Q else f"Q{q} ({tl.end_dates[q - 1]:%b %Y})"

        COLS = ["Milestone", "Trigger", "Value", "Date", "% of sale", "What to type", "Falls due"]
        df = pd.DataFrame([{"Milestone": m.name, "Trigger": m.trigger,
                            "Value": None if m.trigger == "Fixed date" else (round(m.value * 100, 4) if m.trigger == "Construction % complete" else float(m.value)),
                            "Date": date.fromisoformat(m.due_date) if m.due_date else None,
                            "% of sale": round(m.pct * 100, 4), "What to type": TRIGGER_HELP.get(m.trigger, ""),
                            "Falls due": falls_due(m, users[0] if users else None)} for m in plan.milestones], columns=COLS)
        if df.empty:
            df = df.astype({"Milestone": object, "Trigger": object, "Value": float, "% of sale": float, "What to type": object,
                            "Falls due": object})
        df["Date"] = pd.to_datetime(df["Date"])                 # datetime column -> date picker in the table
        ed = st.data_editor(df, key=f"ed_plan_{choice}", hide_index=True, width="stretch", num_rows="dynamic", column_config={
            "Milestone": st.column_config.TextColumn(width="medium"),
            "Trigger": st.column_config.SelectboxColumn(options=TRIGGERS, width="medium"),
            "Value": st.column_config.NumberColumn(help="days / months / quarters, or % for 'Construction % complete'", format="%g"),
            "Date": st.column_config.DateColumn(help="Only for 'Fixed date'", format="DD-MMM-YYYY"),
            "% of sale": st.column_config.NumberColumn(min_value=0, max_value=100, step=0.5, format="%.2f"),
            "What to type": st.column_config.TextColumn(disabled=True, width="large"),
            "Falls due": st.column_config.TextColumn(disabled=True, help=f"For {users[0]}" if users else "Assign this plan to an active product")})
        if not ed.equals(df):
            ms = []
            for _, r in ed.iterrows():
                if pd.isna(r["Milestone"]) and pd.isna(r["% of sale"]) and pd.isna(r["Trigger"]): continue
                trig = "" if pd.isna(r["Trigger"]) else r["Trigger"]
                val = 0.0 if pd.isna(r["Value"]) else float(r["Value"])
                d_ = None if (r["Date"] is None or pd.isna(r["Date"])) else pd.Timestamp(r["Date"]).date().isoformat()
                ms.append(Milestone("" if pd.isna(r["Milestone"]) else str(r["Milestone"]), trig,
                                    val / 100 if trig == "Construction % complete" else val,
                                    0.0 if pd.isna(r["% of sale"]) else float(r["% of sale"]) / 100, d_))
            plan.milestones = ms
            rerun_after_edit(f"ed_plan_{choice}")
        total = sum(m.pct for m in plan.milestones)
        st.progress(min(max(total, 0.0), 1.0), text=f"Plan total {total:.2%}" + (" ✔" if abs(total - 1) < 1e-6 else " – must be exactly 100%"))
        for i in issues_for("CLP", plan.name):
            if "totals" not in i.message: st.error(i.message, icon="⚠️")

        # ---- the buyer's payment journey
        if users and plan.milestones and not issues_for("CLP", plan.name):
            st.markdown("##### :material/route: A buyer's payment journey")
            c1, c2 = st.columns([1, 2])
            if ss.get("journey_prod") not in users:
                ss.pop("journey_prod", None)
            prod = c1.selectbox("Product", users, key="journey_prod")
            t = tl.products[prod]
            lo_q, hi_q = t.launch, max(t.launch + 1, t.sales_end)
            if not (lo_q <= ss.get("journey_q", lo_q) <= hi_q):
                ss.pop("journey_q", None)
            b_q = c2.slider("Buyer books in quarter", lo_q, hi_q, lo_q, key="journey_q")
            pay = np.zeros(HORIZON_Q + 60)
            for m in plan.milestones:
                k = booking_lag(m)
                due = b_q + k if k is not None else max(due_quarter(m, t, cv.cons_cum[prod], tl.end_dates[0]), b_q + P.catch_up_lag)
                pay[due - 1] += m.pct
            last = max(int(np.flatnonzero(pay)[-1]) + 1 if pay.any() else b_q, b_q) + 1
            x = [f"Q{q}" for q in range(1, min(last, HORIZON_Q) + 1)]
            f = go.Figure()
            f.add_bar(x=x, y=pay[:len(x)] * 100, name="Paid this quarter", marker_color=ui.TEAL,
                      text=[f"{v:.0f}%" if v else "" for v in pay[:len(x)] * 100], textposition="outside")
            f.add_scatter(x=x, y=np.cumsum(pay[:len(x)]) * 100, name="Cumulative paid", line=dict(color=ui.NAVY, width=3), mode="lines+markers")
            f.add_vline(x=b_q - 1, line_dash="dot", line_color=ui.CORAL)
            f.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white", yaxis_title="% of sale value",
                            legend=dict(orientation="h", y=-0.2))
            st.plotly_chart(f, width="stretch")
            first_full = int(np.argmax(np.cumsum(pay) >= 1 - 1e-9)) + 1 if np.cumsum(pay)[-1] >= 1 - 1e-9 else None
            st.caption(f"A buyer of **{prod}** who books in **Q{b_q}** pays {pay[b_q - 1]:.0%} straight away"
                       + (f" and has paid in full by **Q{first_full}**." if first_full else "."))
        elif not users:
            st.caption("Assign this plan to an active product on step 3 to see when each milestone falls due and the buyer's payment journey.")

        st.divider()
        c1, c2 = st.columns(2)
        if c1.button("⧉ Duplicate this plan", width="stretch"):
            k = 2
            while f"{plan.name} ({k})" in names: k += 1
            P.plans.append(ClpPlan(f"{plan.name} ({k})", copy.deepcopy(plan.milestones))); ss.plan_pending = f"{plan.name} ({k})"; st.rerun()
        if c2.button("🗑 Delete this plan", width="stretch", disabled=bool(used_by[plan.name]),
                     help="Only plans not used by any product can be deleted."):
            P.plans = [pl for pl in P.plans if pl.name != plan.name]; ss.plan_pending = None; st.rerun()
        show("CLP", "plan_names")
    step_footer(page)

# ============================================================================ 8: tax & benchmarks
elif page == "8 · Tax & benchmarks":
    step_header(page, "Tax, cost of equity & KPI benchmarks", "Benchmarks decide the green / amber colours and the deal verdict.")
    f = P.finance
    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("##### :material/receipt_long: Tax & discount rate")
            f.tax_company = pct_in("Tax rate – Company (%)", f.tax_company, help="Verify with Finance (statutory 115BAA ≈ 25.17%)")
            f.tax_llp = pct_in("Tax rate – LLP (%)", f.tax_llp, help="Verify with Finance (statutory ≈ 34.94%)")
            f.cost_of_equity = pct_in("Cost of equity / discount rate (%)", f.cost_of_equity)
            show("Finance", "finance")
    labels = {"project_irr": "Project IRR (%)", "developer_irr": "Developer IRR (%)", "roce": "ROCE (%)", "cagr": "CAGR (%)",
              "pat_margin": "PAT margin (%)", "ebitda_margin": "EBITDA margin (%)"}
    with c2:
        with st.container(border=True):
            st.markdown("##### :material/flag: Benchmarks (1/2)")
            for k in ["project_irr", "developer_irr", "roce"]: f.benchmarks[k] = pct_in(labels[k], f.benchmarks[k], key=f"bm_{k}")
    with c3:
        with st.container(border=True):
            st.markdown("##### :material/flag: Benchmarks (2/2)")
            for k in ["cagr", "pat_margin", "ebitda_margin"]: f.benchmarks[k] = pct_in(labels[k], f.benchmarks[k], key=f"bm_{k}")
            f.benchmarks["equity_multiple"] = st.number_input("Equity multiple (x)", value=float(f.benchmarks["equity_multiple"]),
                                                              min_value=0.0, step=0.1)
    if RES and REV > 0:
        m = RES["cashflow"].metrics
        st.markdown("##### :material/straighten: Your deal against the benchmarks")
        rows = [("Developer IRR", m["developer_irr"], f.benchmarks["developer_irr"], "%"), ("Project IRR", m["project_irr"], f.benchmarks["project_irr"], "%"),
                ("EBITDA margin", m["ebitda_margin"], f.benchmarks["ebitda_margin"], "%"), ("PAT margin", m["pat_margin"], f.benchmarks["pat_margin"], "%"),
                ("ROCE", m["roce"], f.benchmarks["roce"], "%"), ("CAGR", m["cagr"], f.benchmarks["cagr"], "%"),
                ("Equity multiple", m["equity_multiple"], f.benchmarks["equity_multiple"], "x")]
        st.markdown(ui.benchmark_grid_html(rows), unsafe_allow_html=True)
        st.caption("On each bar the dark tick is your target; a full bar means twice the target.")
    step_footer(page)

# ============================================================================ 9: funding (RERA escrow + construction loan)
elif page == "9 · Funding":
    step_header(page, "Funding: RERA escrow & construction loan", "Optional. With everything at 0 there is no escrow and no loan, so "
                "the results stay as before. Switch either on to see what the developer really has to put in.")
    fu = P.funding
    lock_q = RES["cashflow"].funding.lock_q if RES else 0
    cons_cost = RES["costs"].construction_heads_total if RES else 0.0
    if st.button("Fill typical values (70% escrow, loan = 50% of construction cost at 11%)", icon=":material/auto_fix_high:",
                 disabled=cons_cost <= 0, help="A starting point you can change – add products and construction costs first"):
        fu.escrow_pct, fu.loan_amount, fu.interest_rate, fu.processing_fee, fu.sweep_pct = 0.70, round(cons_cost * 0.5, 1), 0.11, 0.01, 1.0
        for k in ("fu_escrow", "fu_rate", "fu_fee", "fu_sweep", "fu_loan"):
            ss.pop(k, None)
        ss.toast_msg = "Typical funding values filled in – adjust them to your term sheet"
        st.rerun()
    c1, c2 = st.columns([1, 2], gap="medium")
    with c1:
        with st.container(border=True):
            st.markdown("##### :material/account_balance: RERA escrow account")
            fu.escrow_pct = pct_in("Share of customer collections locked (%)", fu.escrow_pct, key="fu_escrow",
                                   help="RERA requires 70% of money collected from buyers to go into a separate project account. "
                                        "It can only pay land and construction costs and is released when construction ends.")
            if fu.escrow_pct > 0:
                st.markdown(f"<div class='qnote'>{ui.icon('lock')}<span>Locked until <b>Q{lock_q}</b> (last construction quarter); "
                            f"pays land + construction costs only.</span></div>" if lock_q else
                            f"<div class='qnote'>{ui.icon('info')}<span>Add products with construction timing to see the lock period.</span></div>",
                            unsafe_allow_html=True)
            else:
                st.caption("0% = no escrow (all collections are free cash).")
            show("Funding", "escrow")
    with c2:
        with st.container(border=True):
            st.markdown("##### :material/payments: Construction loan")
            a, b, c = st.columns(3)
            fu.loan_amount = a.number_input("Loan sanction (₹ Cr)", value=float(fu.loan_amount), min_value=0.0, step=5.0, format="%.2f", key="fu_loan",
                                            help="Maximum that can be drawn in total. 0 = no loan." +
                                                 (f" Construction cost is ₹{cons_cost:,.1f} Cr." if cons_cost else ""))
            fu.interest_rate = pct_in("Interest rate (% p.a.)", fu.interest_rate, key="fu_rate", container=b,
                                      help="Charged every quarter on the opening balance (rate ÷ 4).")
            fu.processing_fee = pct_in("Processing fee (% of sanction)", fu.processing_fee, key="fu_fee", container=c, step=0.05,
                                       help="Paid once, in the first drawdown quarter.")
            a, b, c, d = st.columns(4)
            fu.draw_from_q = int(a.number_input("Draw from Q (0 = Q1)", value=int(fu.draw_from_q), min_value=0, max_value=HORIZON_Q, step=1))
            fu.draw_to_q = int(b.number_input("Draw until Q (0 = construction end)", value=int(fu.draw_to_q), min_value=0,
                                              max_value=HORIZON_Q, step=1))
            fu.repay_by_q = int(c.number_input("Repay all by Q (0 = project end)", value=int(fu.repay_by_q), min_value=0,
                                               max_value=HORIZON_Q, step=1))
            fu.sweep_pct = pct_in("Cash sweep (%)", fu.sweep_pct, key="fu_sweep", container=d,
                                  help="Share of each quarter's surplus cash used to repay the loan early. 0 = repay everything at the end.")
            st.caption("The loan is drawn only when cash is short, inside the draw window and up to the sanction. Interest and fees "
                       "are finance costs: they reduce taxable profit and PAT.")
            show("Funding", "loan")
    for p_ in [p for p in EXTRA if p.startswith("[Funding]")]:
        st.error(p_.replace("[Funding] ", "").capitalize(), icon="⚠️")
    if RES and REV > 0 and RES["cashflow"].funding.on:
        base = funding_view.unfunded(P)
        ui.section("What funding changes for the developer")
        st.markdown(ui.whatif_html(funding_view.compare_items(RES, base)), unsafe_allow_html=True)
        st.caption("Each number rolls from the result without escrow and loan to the result with them.")
        st.markdown(ui.whatif_html(funding_view.facts_items(RES)), unsafe_allow_html=True)
        g1, g2 = st.columns(2)
        g1.plotly_chart(funding_view.cash_figure(RES, base), width="stretch", config={"displayModeBar": False})
        g2.plotly_chart(funding_view.balance_figure(RES), width="stretch", config={"displayModeBar": False})
        st.info("The verdict, benchmarks and scoreboard stay on the project basis (developer cash before funding), the usual way to "
                "judge a deal. The numbers above show the developer's own money after escrow and the loan.", icon=":material/info:")
    elif RES and REV > 0:
        ui.empty_state("💳", "No escrow or loan yet", "Type an escrow % or a loan sanction above (or use the typical values button) "
                       "and this page shows how they change the IRR, the peak cash the developer needs, PAT and the loan balance.")
    step_footer(page)

# ============================================================================ deal limits (max land price / JV share)
elif page == "🎯 Deal limits":
    import limits_view
    limits_view.render(P, RES, REV)

# ============================================================================ compare deals
elif page == "⚖️ Compare deals":
    import compare_view
    compare_view.render(P, RES, REV, load)

# ============================================================================ checks & summary
else:
    ui.hero("Checks & summary", "Every rule the model checks, grouped by step – fix the first one first.", "Quality control")
    if ALL_OK:
        st.success("✔ ALL CHECKS PASSED – the results can be used.")
    elif is_blank(P):
        ui.empty_state("🧾", "Nothing entered yet", "The list below shows what the empty template still needs – work through the steps in order.")
    for page_name, secs in ui.PAGE_SECTIONS.items():
        mine = [i for i in issues if i.section in secs]
        if mine:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"**{page_name}** – {len(mine)} open")
                if c2.button("Fix →", key=f"fix_{page_name}", width="stretch"):
                    go_to(page_name)
                for i in mine: st.error(i.message, icon="⚠️")
    for p in EXTRA: st.error(p, icon="⚠️")
    if ENGINE_ERROR:
        st.error(f"The engine could not run with these inputs: {ENGINE_ERROR}")
    if RES and REV > 0:
        pnl, m = RES["cashflow"].pnl, RES["cashflow"].metrics
        ui.section("Headline results")
        bm = P.finance.benchmarks
        TEAL_S, NAVY_S, CORAL_S, GREEN_S, BLUE_S = "#E6FAF6", "#EEF2FB", "#FFF1E6", "#E3F5EA", "#ECF0FD"
        irr = m["developer_irr"]
        st.markdown(ui.headline_html([
            dict(icon="payments", label="GDV (revenue)", value=f"₹{pnl['revenue']:,.1f} Cr", color="#14B8A6", soft=TEAL_S, dark=True,
                 pill=f"₹{pnl['revenue'] * 1e7 / (RES['costs'].total_sa or 1):,.0f} / sq ft", note="average realisation"),
            dict(icon="construction", label="Total cost", value=f"₹{pnl['total_cost']:,.1f} Cr", color=ui.CORAL, soft=CORAL_S,
                 pill=f"{pnl['total_cost'] / pnl['revenue']:.1%} of GDV", note="incl. land"),
            dict(icon="trending_up", label="EBITDA", value=f"₹{pnl['ebitda']:,.1f} Cr", color=ui.TEAL_D, soft=TEAL_S,
                 pill=f"{pnl['ebitda_margin']:.1%} margin", note=f"target {bm['ebitda_margin']:.0%}",
                 meter=(pnl["ebitda_margin"], bm["ebitda_margin"])),
            dict(icon="account_balance_wallet", label="PAT", value=f"₹{pnl['pat']:,.1f} Cr", color=ui.GREEN, soft=GREEN_S,
                 pill=f"{pnl['pat_margin']:.1%} margin", note=f"target {bm['pat_margin']:.0%}", meter=(pnl["pat_margin"], bm["pat_margin"])),
            dict(icon="speed", label="Developer IRR", value=ui.fmt_pct(irr), color="#14B8A6", soft=TEAL_S, dark=True,
                 pill=("beats hurdle" if irr is not None and irr > bm["developer_irr"] else "below hurdle"),
                 note=f"hurdle {bm['developer_irr']:.0%}", meter=(irr, bm["developer_irr"]) if irr is not None else None),
            dict(icon="savings", label="Developer NPV", value=f"₹{m['developer_npv']:,.1f} Cr", color=ui.BLUE, soft=BLUE_S,
                 pill="value created" if m["developer_npv"] > 0 else "value lost", note=f"at {P.finance.cost_of_equity:.0%} cost of equity"),
            dict(icon="account_balance", label="Peak investment", value=f"₹{m['peak_investment']:,.1f} Cr", color=ui.NAVY, soft=NAVY_S,
                 pill=f"in Q{m['peak_quarter']}" if m["peak_quarter"] else "never negative",
                 note=f"{m['peak_date']:%b %Y}" if m["peak_date"] else ""),
            dict(icon="event_available", label="Payback", value=f"Q{m['payback_q']}" if m["payback_q"] else "never", color=ui.BLUE,
                 soft=BLUE_S, pill=f"{m['payback_date']:%b %Y}" if m["payback_date"] else "not recovered",
                 note="cash fully back"),
        ]), unsafe_allow_html=True)

# ============================================================================ keep results in step with the inputs
# Fields above change the project while this page is drawn; if anything changed, redraw once so every number,
# check, badge and the scoreboard reflect the new inputs.
if json.dumps(to_dict(P), sort_keys=True, default=str) != FINGERPRINT:
    st.rerun()
