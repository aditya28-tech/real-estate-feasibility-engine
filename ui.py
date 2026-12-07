"""
ui.py  -  look & feel of the app: theme CSS, hero banners, live scoreboard, setup progress, deal verdict.

Pure helpers (setup_progress, verdict, scoreboard_values, gauge figures) have no Streamlit calls so they can be
tested; the draw_* functions render with Streamlit.
"""
from __future__ import annotations

NAVY, BLUE, TEAL, CORAL, GREEN, AMBER, RED, GREY = "#1F3864", "#2E5AAC", "#14B8A6", "#F97316", "#16A34A", "#D97706", "#DC2626", "#94A3B8"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select { font-family: 'Plus Jakarta Sans', sans-serif; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }

@keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes glow { 0%, 100% { box-shadow: 0 0 0 0 rgba(20,184,166,.0); } 50% { box-shadow: 0 0 0 6px rgba(20,184,166,.18); } }
@keyframes shimmer { from { background-position: 0% 50%; } to { background-position: 100% 50%; } }

.hero { border-radius: 18px; padding: 22px 26px; margin-bottom: 14px; color: #fff; animation: rise .45s ease-out;
        background: linear-gradient(120deg, #1F3864 0%, #2E5AAC 55%, #14B8A6 100%); background-size: 160% 160%;
        animation: rise .45s ease-out, shimmer 12s ease-in-out infinite alternate; }
.hero h1 { font-size: 1.75rem; font-weight: 800; margin: 0 0 4px 0; color: #fff; letter-spacing: -.01em; }
.hero p { margin: 0; opacity: .92; font-size: .98rem; }
.hero .step { display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px; padding: 2px 12px;
              font-size: .78rem; font-weight: 700; margin-bottom: 8px; letter-spacing: .04em; text-transform: uppercase; }

.kcard { background: #fff; border-radius: 14px; padding: 12px 16px 12px 16px; margin-bottom: 12px; border: 1px solid #E5EAF2;
         border-left: 6px solid var(--c); box-shadow: 0 2px 10px rgba(31,56,100,.06); animation: rise .5s ease-out both;
         transition: transform .15s ease, box-shadow .15s ease; }
.kcard:hover { transform: translateY(-3px); box-shadow: 0 8px 22px rgba(31,56,100,.12); }
.kcard .lab { font-size: .76rem; color: #64748B; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
.kcard .val { font-size: 1.65rem; font-weight: 800; color: var(--c); line-height: 1.25; }
.kcard .sub { font-size: .74rem; color: #64748B; }

.pill { display: inline-block; border-radius: 999px; padding: 4px 14px; font-weight: 800; font-size: .9rem; letter-spacing: .03em; }
.pill-go { background: #DCFCE7; color: #166534; animation: glow 2.4s ease-in-out infinite; }
.pill-review { background: #FEF3C7; color: #92400E; }
.pill-nogo { background: #FEE2E2; color: #991B1B; }
.pill-empty { background: #E2E8F0; color: #334155; }

.score { display: flex; gap: 10px; flex-wrap: wrap; margin: 2px 0 14px 0; animation: rise .35s ease-out; }
.chip { flex: 1 1 150px; background: linear-gradient(180deg, #FFFFFF, #F6F8FC); border: 1px solid #E2E8F0; border-radius: 12px;
        padding: 8px 12px; }
.chip .l { font-size: .7rem; color: #64748B; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }
.chip .v { font-size: 1.15rem; font-weight: 800; color: #1F3864; }
.chip .d { font-size: .74rem; font-weight: 700; margin-left: 6px; }
.up { color: #16A34A; } .down { color: #DC2626; } .flat { color: #94A3B8; }

.card { background: #fff; border: 1px solid #E5EAF2; border-radius: 16px; padding: 18px; margin-bottom: 10px;
        box-shadow: 0 2px 10px rgba(31,56,100,.05); animation: rise .5s ease-out both; }
.card h3 { margin: 6px 0 6px 0; font-size: 1.1rem; color: #1F3864; }
.card p { color: #475569; font-size: .9rem; margin: 0; }
.card .big { font-size: 2rem; }

.step-row { display: flex; align-items: center; gap: 10px; padding: 7px 10px; border-radius: 10px; margin-bottom: 4px;
            background: #F8FAFC; border: 1px solid #EEF2F7; }
.step-row.done { background: #F0FDF4; border-color: #BBF7D0; }
.step-row .n { width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
               font-weight: 800; font-size: .8rem; background: #E2E8F0; color: #334155; }
.step-row.done .n { background: #16A34A; color: #fff; }
.step-row .t { font-weight: 700; color: #1F3864; font-size: .92rem; }
.step-row .s { color: #64748B; font-size: .8rem; margin-left: auto; text-align: right; }

.empty { text-align: center; padding: 34px 20px; border: 2px dashed #CBD5E1; border-radius: 18px; color: #475569;
         background: #F8FAFC; animation: rise .5s ease-out; }
.empty .e { font-size: 2.6rem; }
.empty h3 { color: #1F3864; margin: 6px 0; }

section[data-testid="stSidebar"] { background: linear-gradient(180deg, #F4F7FC 0%, #E9EFF9 100%); }
section[data-testid="stSidebar"] .brand { font-weight: 800; font-size: 1.15rem; color: #1F3864; }
div[data-testid="stMetric"] { background: #fff; border: 1px solid #E5EAF2; border-radius: 12px; padding: 8px 12px; }
.stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 700; transition: transform .1s ease; }
.stButton > button:hover, .stDownloadButton > button:hover { transform: translateY(-1px); }
div[data-testid="stExpander"] { border-radius: 12px; }
</style>
"""


# ------------------------------------------------------------------ pure helpers (testable)
def fmt_pct(v, d=1):
    return "–" if v is None else f"{v:.{d}%}"


def fmt_cr(v, d=1):
    return f"₹{v:,.{d}f} Cr"


SETUP_STEPS = [  # (page, title, what it needs, required?)
    ("1 · Project & land", "Project & land", "dates, type, deal and land", True),
    ("2 · Scenarios", "Scenarios", "optional – 0 = no change", False),
    ("3 · Products", "Products", "at least one product with area & rate", True),
    ("4 · Product timing", "Product timing", "how launches are decided", True),
    ("5 · Cost heads", "Cost heads", "rates, on/off and phasing", True),
    ("6 · Calculators", "Calculators", "BAR, AIF, initial investment", False),
    ("7 · Payment plans", "Payment plans", "a plan for every product", True),
    ("8 · Tax & benchmarks", "Tax & benchmarks", "tax, cost of equity, targets", True),
]
PAGE_SECTIONS = {
    "1 · Project & land": ["Project", "Land"], "2 · Scenarios": ["Scenarios"], "3 · Products": ["Products"],
    "4 · Product timing": ["Timing"], "5 · Cost heads": ["Costs"], "6 · Calculators": ["BAR", "AIF", "Initial investment"],
    "7 · Payment plans": ["CLP"], "8 · Tax & benchmarks": ["Finance"],
}


def setup_progress(project, issues, res) -> list:
    """For every setup step: dict(page, title, need, required, done, errors). 'done' means filled AND error-free."""
    info, fin = project.info, project.finance
    active = project.active_products()
    amounts = res["costs"].amounts if res else {}
    err = lambda page: sum(1 for i in issues if i.section in PAGE_SECTIONS[page])
    filled = {
        "1 · Project & land": bool(info.start_date and info.project_type and info.deal_type and project.land.area_sqyd > 0),
        "2 · Scenarios": True,
        "3 · Products": bool(active),
        "4 · Product timing": bool(active),
        "5 · Cost heads": any(abs(v) > 1e-9 for k, v in amounts.items() if k not in ("land",)),
        "6 · Calculators": True,
        "7 · Payment plans": bool(active) and all(project.plan(p.clp_plan) for p in active),
        "8 · Tax & benchmarks": (fin.tax_company > 0 or fin.tax_llp > 0) and fin.cost_of_equity > 0,
    }
    out = []
    for page, title, need, req in SETUP_STEPS:
        e = err(page)
        out.append(dict(page=page, title=title, need=need, required=req, errors=e, done=filled[page] and e == 0))
    return out


def verdict(project, res, issues) -> tuple:
    """(code, label, reason): code in go / review / nogo / empty."""
    if not res or res["cashflow"].pnl["revenue"] <= 0:
        return "empty", "NOT STARTED", "Add products, rates and a payment plan to see a verdict."
    if issues or res["problems"]:
        return "empty", "FIX CHECKS", f"{len(issues) or len(res['problems'])} check(s) still open – the numbers are not final yet."
    m, pnl, bm = res["cashflow"].metrics, res["cashflow"].pnl, project.finance.benchmarks
    irr = m["developer_irr"]
    beaten = sum(1 for s in m["status"].values() if s == "Strong")
    if irr is None and m["peak_investment"] <= 1e-9 and pnl["pat"] > 0:      # cash never goes negative -> IRR undefined
        return ("go" if beaten >= len(m["status"]) - 2 else "review", "SELF-FUNDED",
                "Customer collections cover every cost from day one, so no developer money is at risk and IRR is not defined.")
    if irr is None or irr < bm["developer_irr"] or m["developer_npv"] < 0 or pnl["pat"] < 0:
        return "nogo", "NO-GO", "Developer IRR is below the hurdle (or value is destroyed)."
    if beaten == len(m["status"]):
        return "go", "GO", "Every benchmark is beaten."
    return "review", "GO WITH REVIEW", f"IRR beats the hurdle; {len(m['status']) - beaten} benchmark(s) to review."


def deal_score(res) -> int:
    """0–100: share of the 7 benchmarks that are beaten."""
    if not res or res["cashflow"].pnl["revenue"] <= 0:
        return 0
    st_ = res["cashflow"].metrics["status"]
    return round(100 * sum(1 for s in st_.values() if s == "Strong") / len(st_))


def scoreboard_values(res) -> dict:
    if not res:
        return dict(gdv=0.0, margin=0.0, irr=None, npv=0.0, peak=0.0)
    m, pnl = res["cashflow"].metrics, res["cashflow"].pnl
    return dict(gdv=pnl["revenue"], margin=pnl["ebitda_margin"], irr=m["developer_irr"], npv=m["developer_npv"], peak=m["peak_investment"])


def gauge_figure(irr, hurdle, height=230):
    """Speedometer for developer IRR against the hurdle."""
    import plotly.graph_objects as go
    if irr is None:                                 # no sign change in the cash flow -> IRR cannot be calculated
        f = go.Figure(go.Indicator(mode="number", value=0, number=dict(font=dict(size=1, color="rgba(0,0,0,0)")),
                                   title=dict(text="Developer IRR<br><b style='font-size:26px;color:#1F3864'>not defined</b><br>"
                                                   "<span style='font-size:12px'>cash never turns negative (or never positive)</span>",
                                              font=dict(size=13, color="#64748B"))))
        f.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=5), paper_bgcolor="rgba(0,0,0,0)")
        return f
    v = irr * 100
    top = max(60.0, hurdle * 100 * 2.5, v * 1.15)
    f = go.Figure(go.Indicator(
        mode="gauge+number+delta", value=v, number=dict(suffix="%", valueformat=".1f", font=dict(size=34, color=NAVY)),
        delta=dict(reference=hurdle * 100, valueformat=".1f", suffix=" pts", increasing=dict(color=GREEN), decreasing=dict(color=RED)),
        title=dict(text="Developer IRR vs hurdle", font=dict(size=13, color="#64748B")),
        gauge=dict(axis=dict(range=[0, top], ticksuffix="%"), bar=dict(color=NAVY, thickness=0.28),
                   steps=[dict(range=[0, hurdle * 100], color="#FEE2E2"), dict(range=[hurdle * 100, hurdle * 200], color="#FEF3C7"),
                          dict(range=[hurdle * 200, top], color="#DCFCE7")],
                   threshold=dict(line=dict(color=RED, width=3), thickness=0.8, value=hurdle * 100))))
    f.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=5), paper_bgcolor="rgba(0,0,0,0)")
    return f


def score_figure(score, height=230):
    """Donut showing the deal score (share of benchmarks beaten)."""
    import plotly.graph_objects as go
    col = GREEN if score >= 85 else AMBER if score >= 50 else RED
    f = go.Figure(go.Pie(values=[score, 100 - score], hole=0.72, sort=False, direction="clockwise",
                         marker=dict(colors=[col, "#E2E8F0"]), textinfo="none", hoverinfo="skip"))
    f.update_layout(height=height, showlegend=False, margin=dict(l=10, r=10, t=40, b=5), paper_bgcolor="rgba(0,0,0,0)",
                    title=dict(text="Deal score (benchmarks beaten)", font=dict(size=13, color="#64748B"), x=0.5),
                    annotations=[dict(text=f"<b>{score}</b><br><span style='font-size:11px'>/ 100</span>", showarrow=False,
                                      font=dict(size=30, color=col))])
    return f


# ------------------------------------------------------------------ Streamlit drawing helpers
def inject_css():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title, subtitle="", step=""):
    import streamlit as st
    st.markdown(f"<div class='hero'>{f'<span class=step>{step}</span>' if step else ''}<h1>{title}</h1>"
                f"<p>{subtitle}</p></div>", unsafe_allow_html=True)


def pill(code, label):
    return f"<span class='pill pill-{code}'>{label}</span>"


def _delta_html(cur, prev, kind):
    if prev is None or cur is None:
        return ""
    d = cur - prev
    if abs(d) < 1e-9:
        return "<span class='d flat'>●</span>"
    good = d > 0 if kind != "peak" else d < 0
    arrow = "▲" if d > 0 else "▼"
    txt = f"{d * 100:+.1f} pts" if kind in ("margin", "irr") else f"{d:+,.1f}"
    return f"<span class='d {'up' if good else 'down'}'>{arrow} {txt}</span>"


def draw_scoreboard(cur: dict, prev: dict | None):
    """Live strip at the top of every input page – shows what your last edit did to the results."""
    import streamlit as st
    prev = prev or {}
    items = [("GDV", fmt_cr(cur["gdv"], 0), "gdv"), ("EBITDA margin", fmt_pct(cur["margin"]), "margin"),
             ("Developer IRR", fmt_pct(cur["irr"]), "irr"), ("Developer NPV", fmt_cr(cur["npv"]), "npv"),
             ("Peak funding", fmt_cr(cur["peak"]), "peak")]
    html = "".join(f"<div class='chip'><div class='l'>{lab}</div><span class='v'>{val}</span>"
                   f"{_delta_html(cur[k], prev.get(k), k)}</div>" for lab, val, k in items)
    st.markdown(f"<div class='score'>{html}</div>", unsafe_allow_html=True)


def kpi_card_html(c, i=0):
    col = {"good": GREEN, "review": AMBER, "neutral": BLUE}[c["status"]]
    return (f"<div class='kcard' style='--c:{col};animation-delay:{i * 0.04:.2f}s'><div class='lab'>{c['label']}</div>"
            f"<div class='val'>{c['value']}</div><div class='sub'>{c['sub']}</div></div>")


def empty_state(emoji, title, text):
    import streamlit as st
    st.markdown(f"<div class='empty'><div class='e'>{emoji}</div><h3>{title}</h3><p>{text}</p></div>", unsafe_allow_html=True)


def steps_html(steps) -> str:
    rows = []
    for i, s in enumerate(steps, 1):
        status = "✔ done" if s["done"] else (f"⚠ {s['errors']} to fix" if s["errors"] else ("optional" if not s["required"] else s["need"]))
        rows.append(f"<div class='step-row {'done' if s['done'] else ''}'><div class='n'>{'✓' if s['done'] else i}</div>"
                    f"<div class='t'>{s['title']}</div><div class='s'>{status}</div></div>")
    return "".join(rows)
