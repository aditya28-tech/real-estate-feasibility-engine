"""
ui.py  -  look & feel of the app: design system (CSS), page headers, the live scoreboard, KPI cards, verdict panel and
the shared Plotly chart theme.

Design notes
- One calm "deal room" palette: ink navy surfaces, teal for good news / actions, coral for attention, slate for text.
- Numbers are the hero. Every headline number counts up to its value (pure CSS, no JavaScript), and on the live
  scoreboard it rolls from the PREVIOUS result to the new one, so you can literally watch what your last edit did.
- Status is shown with colour + words + a target meter, never colour alone.

Pure helpers (setup_progress, verdict, scoreboard_values, count_html, sparkline_svg, gauge figures …) have no Streamlit
calls so they can be tested; the draw_* / hero / empty_state functions render with Streamlit.
"""
from __future__ import annotations

import html as _html
import re

# ------------------------------------------------------------------ palette
INK, NAVY, NAVY2 = "#0B1324", "#0F1B33", "#16264A"
BLUE, TEAL, TEAL_D, CORAL = "#3E63DD", "#14B8A6", "#0D8B7D", "#F97316"
GREEN, AMBER, RED, GREY, SLATE = "#12A150", "#D98E04", "#E5484D", "#94A3B8", "#475569"
CHART_COLORS = [NAVY, TEAL, CORAL, BLUE, "#8B5CF6", "#64748B", "#E5484D", "#D98E04"]
STATUS = {  # code -> (main colour, soft background, label)
    "good": (GREEN, "#E7F6EC", "Beats target"),
    "review": (AMBER, "#FDF3DC", "Review"),
    "neutral": (BLUE, "#ECF0FD", "Info"),
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@20..48,400..600,0..1,0');

/* ---------- tokens */
:root { --ink:#0B1324; --navy:#0F1B33; --navy2:#16264A; --teal:#14B8A6; --tealD:#0D8B7D; --coral:#F97316; --blue:#3E63DD;
        --green:#12A150; --amber:#D98E04; --red:#E5484D; --slate:#475569; --muted:#64748B; --line:#E4E9F1; --soft:#F3F6FA;
        --shadow:0 1px 2px rgba(15,27,51,.04), 0 6px 20px rgba(15,27,51,.06);
        --shadow-hi:0 2px 4px rgba(15,27,51,.06), 0 16px 36px rgba(15,27,51,.12);
        --ease:cubic-bezier(.16,1,.3,1); }
html, body, .stApp, .stMarkdown, button, input, textarea, select, [data-baseweb] { font-family:'Manrope', system-ui, sans-serif; }
.block-container { padding-top:1.4rem; padding-bottom:3.5rem; max-width:1380px; }
h1, h2, h3, h4 { letter-spacing:-.015em; color:var(--ink); }
.ms { font-family:'Material Symbols Rounded'; font-weight:normal; font-style:normal; line-height:1; letter-spacing:normal;
      text-transform:none; display:inline-block; white-space:nowrap; width:1em; overflow:hidden; text-align:center; -webkit-font-feature-settings:'liga'; font-feature-settings:'liga';
      font-variation-settings:'FILL' 0, 'wght' 500, 'GRAD' 0, 'opsz' 24; }
.num, .cu { font-variant-numeric:tabular-nums; }

/* ---------- motion */
@keyframes rise { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
@keyframes sheen { 0% { transform:translateX(-120%) skewX(-18deg); } 55%, 100% { transform:translateX(320%) skewX(-18deg); } }
@keyframes pulse { 0%, 100% { box-shadow:0 0 0 0 rgba(45,212,191,.55); } 60% { box-shadow:0 0 0 7px rgba(45,212,191,0); } }
@keyframes grow { from { transform:scaleX(0); } to { transform:scaleX(1); } }
@keyframes draw { from { stroke-dashoffset:1; } to { stroke-dashoffset:0; } }
@keyframes fade { from { opacity:0; } to { opacity:1; } }
@keyframes sweep { from { transform:scaleX(0); opacity:1; } 70% { transform:scaleX(1); opacity:1; } to { transform:scaleX(1); opacity:0; } }
@keyframes ring { 0%, 100% { box-shadow:0 0 0 0 var(--ring); } 50% { box-shadow:0 0 0 10px transparent; } }

/* ---------- count-up numbers: an integer custom property animated by the browser, printed with a CSS counter */
@property --n { syntax:'<integer>'; inherits:false; initial-value:0; }
@counter-style pad2 { system:extends decimal; pad:2 "0"; }
@counter-style pad3 { system:extends decimal; pad:3 "0"; }
.cu { --n:var(--to); counter-reset:n var(--n); animation:cu 1.05s var(--ease) both; animation-delay:var(--d, 0s); }
.cu::after { content:counter(n); }
.cu.p2::after { content:counter(n, pad2); }
.cu.p3::after { content:counter(n, pad3); }
@keyframes cu { from { --n:var(--from, 0); } to { --n:var(--to); } }
@media (prefers-reduced-motion: reduce) { .cu, .meter i, .spark path, .hero::after, .kcard, .verdict { animation:none !important; } }

/* ---------- page header */
.hero { position:relative; overflow:hidden; border-radius:22px; padding:26px 30px 26px; margin-bottom:16px; color:#fff;
        background:
          radial-gradient(900px 260px at 92% -30%, rgba(20,184,166,.38), transparent 62%),
          radial-gradient(700px 240px at -5% 130%, rgba(249,115,22,.20), transparent 60%),
          linear-gradient(135deg, #0B1324 0%, #13234A 100%);
        box-shadow:0 10px 30px rgba(11,19,36,.18); animation:rise .5s var(--ease) both; }
.hero::before { content:""; position:absolute; inset:0; pointer-events:none;
        background-image:linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px);
        background-size:32px 32px; -webkit-mask-image:linear-gradient(90deg, transparent 0%, #000 45%, #000 100%);
        mask-image:linear-gradient(90deg, transparent 0%, #000 45%, #000 100%); }
.hero::after { content:""; position:absolute; top:-20%; bottom:-20%; left:0; width:22%; pointer-events:none;
        background:linear-gradient(90deg, transparent, rgba(255,255,255,.07), transparent); animation:sheen 9s ease-in-out 1.2s infinite; }
.hero > * { position:relative; z-index:1; }
.hero .eyebrow { display:inline-flex; align-items:center; gap:8px; font-size:.74rem; font-weight:800; letter-spacing:.12em;
        text-transform:uppercase; color:#5EEAD4; margin-bottom:10px; }
.hero .eyebrow i { width:7px; height:7px; border-radius:50%; background:#2DD4BF; animation:pulse 2.4s ease-out infinite; }
.hero h1 { font-size:2rem; font-weight:800; margin:0 0 6px 0; padding:0; color:#fff; letter-spacing:-.025em; line-height:1.15; }
.hero p { margin:0; color:#CBD5E1; font-size:.98rem; max-width:860px; line-height:1.55; }
.hero .live { position:absolute; top:22px; right:26px; display:inline-flex; align-items:center; gap:8px; font-size:.72rem;
        font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:#CBD5E1; background:rgba(255,255,255,.07);
        border:1px solid rgba(255,255,255,.12); padding:5px 11px; border-radius:999px; }
.hero .live i { width:7px; height:7px; border-radius:50%; background:#2DD4BF; animation:pulse 2s ease-out infinite; }
.hero.with-board { padding-bottom:74px; margin-bottom:0; }

/* ---------- live scoreboard (floats over the bottom of the header) */
.board { position:relative; z-index:2; display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); margin:-52px 18px 20px;
         background:rgba(255,255,255,.96); backdrop-filter:blur(8px); border:1px solid var(--line); border-radius:18px;
         box-shadow:var(--shadow-hi); animation:rise .55s var(--ease) .08s both; overflow:hidden; }
.board .cell { position:relative; padding:14px 18px 12px; min-width:0; }
.board .cell + .cell { border-left:1px solid var(--line); }
.board .cell.hit::before { content:""; position:absolute; left:0; right:0; top:0; height:3px; transform-origin:left;
         background:linear-gradient(90deg, var(--teal), #5EEAD4); animation:sweep 1.6s var(--ease) both; }
.board .l { font-size:.68rem; font-weight:800; letter-spacing:.09em; text-transform:uppercase; color:var(--muted); white-space:nowrap; }
.board .row { display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; margin-top:3px; }
.board .v { font-size:1.42rem; font-weight:800; color:var(--ink); letter-spacing:-.02em; white-space:nowrap; }
.board .foot { margin-top:6px; height:26px; display:flex; align-items:flex-end; }
.board .note { font-size:.72rem; color:var(--muted); }
@media (max-width: 1100px) { .board { grid-template-columns:repeat(2, minmax(0, 1fr)); margin-top:-40px; }
                             .board .cell + .cell { border-left:none; } .board .cell { border-top:1px solid var(--line); } }

/* delta pills (used by the scoreboard and the what-if panel) */
.d { display:inline-flex; align-items:center; gap:3px; font-size:.72rem; font-weight:800; padding:2px 8px; border-radius:999px;
     white-space:nowrap; animation:fade .6s ease .5s both; }
.d.up { color:#0E7A3E; background:#E3F5EA; } .d.down { color:#B42318; background:#FDE8E8; } .d.flat { color:var(--muted); background:var(--soft); }
.up { color:#0E7A3E; } .down { color:#B42318; } .flat { color:var(--muted); }

/* target meter: the tick is the target, the bar is how far you are (target sits in the middle) */
.meter { position:relative; width:100%; height:6px; border-radius:999px; background:#EDF1F7; overflow:visible; }
.meter i { position:absolute; left:0; top:0; bottom:0; width:var(--w); border-radius:999px; transform-origin:left;
           background:linear-gradient(90deg, var(--mc), color-mix(in srgb, var(--mc) 70%, #fff)); animation:grow 1.1s var(--ease) both;
           animation-delay:var(--d, 0s); }
.meter b { position:absolute; left:50%; top:-4px; bottom:-4px; width:2px; border-radius:2px; background:var(--ink); opacity:.55; }
.meter-cap { display:flex; justify-content:space-between; font-size:.68rem; color:var(--muted); margin-top:5px; }

/* sparkline */
.spark { width:100%; height:26px; display:block; overflow:visible; }
.spark path.ln { fill:none; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; stroke-dasharray:1; animation:draw 1.3s var(--ease) both; }
.spark path.ar { animation:fade 1.2s ease .4s both; }

/* ---------- KPI cards */
.kgrid { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:14px; margin:4px 0 8px; }
@media (max-width: 1100px) { .kgrid { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
.kcard { position:relative; background:#fff; border:1px solid var(--line); border-radius:16px; padding:15px 17px 14px;
         box-shadow:var(--shadow); animation:rise .55s var(--ease) both; transition:transform .2s var(--ease), box-shadow .2s ease, border-color .2s ease;
         overflow:hidden; }
.kcard::before { content:""; position:absolute; left:0; right:0; top:0; height:3px; background:var(--c); opacity:.9; }
.kcard:hover { transform:translateY(-3px); box-shadow:var(--shadow-hi); border-color:color-mix(in srgb, var(--c) 35%, var(--line)); }
.kcard .top { display:flex; align-items:center; justify-content:space-between; gap:8px; }
.kcard .lab { font-size:.72rem; color:var(--muted); font-weight:800; text-transform:uppercase; letter-spacing:.07em; white-space:nowrap;
              overflow:hidden; text-overflow:ellipsis; }
.kcard .val { font-size:1.72rem; font-weight:800; color:var(--ink); line-height:1.2; margin:8px 0 2px; letter-spacing:-.025em; white-space:nowrap; }
.kcard .sub { font-size:.76rem; color:var(--muted); line-height:1.4; min-height:2.1em; }
.kcard .meter { margin-top:10px; }
.tag { display:inline-flex; align-items:center; gap:5px; font-size:.66rem; font-weight:800; letter-spacing:.05em; text-transform:uppercase;
       color:var(--c); background:var(--cb); padding:3px 8px; border-radius:999px; white-space:nowrap; flex:none; }
.tag i { width:6px; height:6px; border-radius:50%; background:var(--c); }

/* ---------- verdict panel */
.verdict { --c:var(--muted); --cb:var(--soft); --ring:rgba(100,116,139,.25); position:relative; background:#fff; border:1px solid var(--line);
           border-radius:18px; padding:20px 22px; box-shadow:var(--shadow); animation:rise .5s var(--ease) both; height:100%; overflow:hidden; }
.verdict.go { --c:#0E7A3E; --cb:#E3F5EA; --ring:rgba(18,161,80,.28); }
.verdict.review { --c:#A16207; --cb:#FDF3DC; --ring:rgba(217,142,4,.28); }
.verdict.nogo { --c:#B42318; --cb:#FDE8E8; --ring:rgba(229,72,77,.28); }
.verdict::after { content:""; position:absolute; right:-60px; top:-60px; width:190px; height:190px; border-radius:50%;
                  background:radial-gradient(closest-side, var(--cb), transparent); }
.verdict > * { position:relative; z-index:1; }
.verdict .k { font-size:.7rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); }
.verdict .head { display:flex; align-items:center; gap:14px; margin:12px 0 10px; }
.verdict .badge { width:48px; height:48px; border-radius:14px; display:flex; align-items:center; justify-content:center; flex:none;
                  background:var(--cb); color:var(--c); font-size:28px; animation:ring 2.6s ease-in-out infinite; }
.verdict .name { font-size:1.45rem; font-weight:800; color:var(--c); letter-spacing:-.01em; line-height:1.1; }
.verdict p { color:var(--slate); font-size:.88rem; margin:0; line-height:1.5; }
.verdict .facts { display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; margin-top:16px; padding-top:14px; border-top:1px dashed var(--line); }
.verdict .facts .l { font-size:.66rem; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.verdict .facts .v { font-size:1.08rem; font-weight:800; color:var(--ink); margin-top:2px; white-space:nowrap; }

/* ---------- what-if result tiles */
.wif { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:12px; margin-top:6px; }
.wif .t { background:var(--soft); border:1px solid var(--line); border-radius:14px; padding:12px 14px; }
.wif .l { font-size:.68rem; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.wif .v { font-size:1.3rem; font-weight:800; color:var(--ink); margin:3px 0 4px; white-space:nowrap; }

/* ---------- generic cards, pills, takeaways */
.pill { display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:5px 13px; font-weight:800; font-size:.8rem; letter-spacing:.05em; }
.pill-go { background:#E3F5EA; color:#0E7A3E; } .pill-review { background:#FDF3DC; color:#A16207; }
.pill-nogo { background:#FDE8E8; color:#B42318; } .pill-empty { background:#EEF2F7; color:#334155; }
.card { background:#fff; border:1px solid var(--line); border-radius:18px; padding:20px; margin-bottom:10px; box-shadow:var(--shadow);
        animation:rise .5s var(--ease) both; transition:transform .2s var(--ease), box-shadow .2s ease; }
.card:hover { box-shadow:var(--shadow-hi); }
.card h3 { margin:10px 0 6px 0; padding:0; font-size:1.08rem; font-weight:800; color:var(--ink); }
.card p { color:var(--slate); font-size:.9rem; margin:0; line-height:1.55; }
.card .ico { width:44px; height:44px; border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:24px;
             color:var(--tealD); background:linear-gradient(135deg, #E6FAF6, #EEF3FF); }
.card .big { font-size:2rem; }
.takeaways { background:#fff; border:1px solid var(--line); border-radius:18px; padding:18px 20px 8px; box-shadow:var(--shadow); margin:8px 0 14px; }
.takeaways .k { display:flex; align-items:center; gap:8px; font-weight:800; color:var(--ink); font-size:1rem; margin-bottom:10px; }
.takeaways .k .ms { color:var(--tealD); font-size:22px; }
.takeaways ol { list-style:none; margin:0; padding:0; counter-reset:tk; }
.takeaways li { counter-increment:tk; position:relative; padding:10px 0 10px 40px; color:#334155; font-size:.92rem; line-height:1.55;
                border-top:1px solid #F0F3F8; animation:rise .5s var(--ease) both; }
.takeaways li:first-child { border-top:none; }
.takeaways li::before { content:counter(tk, decimal-leading-zero); position:absolute; left:0; top:10px; font-weight:800; font-size:.78rem;
                        color:var(--tealD); background:#E6FAF6; border-radius:8px; padding:2px 6px; }
.section-k { display:flex; align-items:center; gap:8px; font-size:.74rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase;
             color:var(--muted); margin:18px 0 10px; }
.section-k::after { content:""; flex:1; height:1px; background:var(--line); }

/* ---------- setup steps */
.steps { position:relative; }
.step-row { display:flex; align-items:center; gap:12px; padding:10px 12px; border-radius:12px; margin-bottom:6px; background:#fff;
            border:1px solid var(--line); animation:rise .45s var(--ease) both; transition:border-color .2s ease, transform .2s var(--ease); }
.step-row:hover { transform:translateX(2px); border-color:#CBD5E1; }
.step-row.done { background:linear-gradient(90deg, #F0FBF8, #fff 60%); border-color:#C7EFE6; }
.step-row.err { border-color:#F7C9C9; }
.step-row .n { width:28px; height:28px; border-radius:9px; display:flex; align-items:center; justify-content:center; flex:none;
               font-weight:800; font-size:.8rem; background:var(--soft); color:#334155; border:1px solid var(--line); }
.step-row.done .n { background:var(--tealD); color:#fff; border-color:var(--tealD); }
.step-row .t { font-weight:700; color:var(--ink); font-size:.92rem; }
.step-row .s { color:var(--muted); font-size:.78rem; margin-left:auto; text-align:right; }
.step-row.done .s { color:var(--tealD); font-weight:700; }
.step-row.err .s { color:#B42318; font-weight:700; }

/* ---------- comparison table */
table.cmp { width:100%; border-collapse:separate; border-spacing:0; background:#fff; border:1px solid var(--line); border-radius:16px;
            overflow:hidden; box-shadow:var(--shadow); animation:rise .5s var(--ease) both; font-size:.9rem; }
table.cmp thead th { background:#16264A; color:#fff; font-weight:800; text-align:left; padding:12px 16px; font-size:.82rem; letter-spacing:.02em; }
table.cmp tbody th { text-align:left; font-weight:700; color:var(--slate); padding:10px 16px; background:#F8FAFD; width:22%; white-space:nowrap; }
table.cmp td { padding:10px 16px; border-top:1px solid #F0F3F8; }
table.cmp tbody tr:first-child td, table.cmp tbody tr:first-child th { border-top:none; }
table.cmp tbody th { border-top:1px solid #F0F3F8; }
table.cmp td .v { font-weight:800; color:var(--ink); margin-right:8px; white-space:nowrap; }
table.cmp td.win { background:linear-gradient(90deg, #E9F8F4, #F7FDFB); box-shadow:inset 3px 0 0 var(--teal); }
table.cmp tbody tr:hover td, table.cmp tbody tr:hover th { background-color:#F3F7FC; }

/* ---------- deal score ring card */
.scorecard { --c:var(--green); --cb:#E3F5EA; position:relative; background:#fff; border:1px solid var(--line); border-radius:18px;
             padding:18px 20px 16px; box-shadow:var(--shadow); animation:rise .5s var(--ease) .1s both; min-height:348px;
             display:flex; flex-direction:column; align-items:center; overflow:hidden; }
.scorecard.mid { --c:var(--amber); --cb:#FDF3DC; } .scorecard.low { --c:var(--red); --cb:#FDE8E8; }
.scorecard::after { content:""; position:absolute; left:-50px; top:-60px; width:180px; height:180px; border-radius:50%;
                    background:radial-gradient(closest-side, var(--cb), transparent); }
.scorecard > * { position:relative; z-index:1; }
.scorecard .k { align-self:stretch; font-size:.7rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); }
.scorecard .ring { position:relative; width:132px; height:132px; margin:8px 0 6px; }
.scorecard .ring svg { width:100%; height:100%; transform:rotate(-90deg); }
.scorecard .ring circle { fill:none; stroke-width:11; stroke-linecap:round; }
.scorecard .ring .tr { stroke:#EEF2F7; }
.scorecard .ring .pr { stroke:var(--c); stroke-dasharray:327; stroke-dashoffset:var(--off); animation:ringfill 1.3s var(--ease) .15s both; }
@keyframes ringfill { from { stroke-dashoffset:327; } to { stroke-dashoffset:var(--off); } }
.scorecard .ring .mid { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.scorecard .ring .mid .sc { font-size:2.4rem; font-weight:800; color:var(--ink); line-height:1; letter-spacing:-.03em; }
.scorecard .ring .mid .of { font-size:.66rem; color:var(--muted); font-weight:800; letter-spacing:.08em; margin-top:4px; }
.scorecard .say { font-size:.86rem; color:var(--slate); font-weight:600; margin-bottom:10px; text-align:center; }
.scorecard .say b { color:var(--c); }
.scorecard .chips { display:flex; flex-wrap:wrap; gap:6px; justify-content:center; }
.scorecard .chip2 { display:inline-flex; align-items:center; gap:4px; font-size:.68rem; font-weight:800; padding:3px 9px; border-radius:999px;
                    animation:fade .5s ease both; }
.scorecard .chip2.ok { color:#0E7A3E; background:#E3F5EA; } .scorecard .chip2.no { color:#A16207; background:#FDF3DC; }
.verdict { min-height:348px; }

/* ---------- headline result cards (checks & summary) */
.hlgrid { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:14px; margin:6px 0 10px; }
@media (max-width: 1100px) { .hlgrid { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
.hl { --c:var(--navy); --cb:#EEF2FB; position:relative; overflow:hidden; border-radius:18px; padding:16px 18px 15px; background:#fff;
      border:1px solid var(--line); box-shadow:var(--shadow); animation:rise .55s var(--ease) both;
      transition:transform .2s var(--ease), box-shadow .2s ease, border-color .2s ease; }
.hl:hover { transform:translateY(-3px); box-shadow:var(--shadow-hi); border-color:color-mix(in srgb, var(--c) 30%, var(--line)); }
.hl::before { content:""; position:absolute; inset:0 0 auto 0; height:4px; background:linear-gradient(90deg, var(--c), color-mix(in srgb, var(--c) 40%, #fff)); }
.hl .wm { position:absolute; right:-8px; bottom:-16px; font-size:88px; color:var(--c); opacity:.07; }
.hl .top { display:flex; align-items:center; gap:10px; }
.hl .ico { width:36px; height:36px; border-radius:11px; display:flex; align-items:center; justify-content:center; font-size:20px;
           color:var(--c); background:var(--cb); flex:none; }
.hl .lab { font-size:.72rem; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.hl .val { font-size:1.9rem; font-weight:800; color:var(--ink); letter-spacing:-.03em; margin:12px 0 6px; white-space:nowrap; }
.hl .sub { display:flex; align-items:center; gap:6px; flex-wrap:wrap; min-height:22px; }
.hl .pill2 { font-size:.72rem; font-weight:800; padding:3px 9px; border-radius:999px; color:var(--c); background:var(--cb); white-space:nowrap; }
.hl .note { font-size:.74rem; color:var(--muted); }
.hl .meter { margin-top:10px; }
.hl.dark { background:linear-gradient(135deg, #0B1324, #16264A); border-color:#16264A; }
.hl.dark .lab, .hl.dark .note { color:#94A3B8; } .hl.dark .val { color:#fff; } .hl.dark .ico { background:rgba(94,234,212,.14); color:#5EEAD4; }
.hl.dark .pill2 { background:rgba(94,234,212,.14); color:#5EEAD4; } .hl.dark .wm { color:#5EEAD4; opacity:.08; }
.hl.dark .meter { background:rgba(255,255,255,.12); } .hl.dark .meter b { background:#fff; }

/* ---------- our offer vs market (Land box) – adapts to the width it gets (container query) */
.offer { container-type:inline-size; background:linear-gradient(180deg, #FFFFFF, #F8FAFD); border:1px solid var(--line); border-radius:16px;
         padding:14px 16px 12px; margin:6px 0 8px; box-shadow:var(--shadow); animation:rise .5s var(--ease) both; }
.offer .k { display:flex; align-items:center; gap:7px; font-size:.7rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase;
            color:var(--muted); margin-bottom:10px; }
.offer .k .ms { color:var(--tealD); font-size:18px; }
.offer .cols { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:10px; }
.offer .c { display:flex; flex-direction:column; border-radius:12px; padding:10px 12px; background:#fff; border:1px solid var(--line); min-width:0; }
.offer .c.me { background:linear-gradient(135deg, #0B1324, #16264A); border-color:#16264A; }
.offer .c .l { font-size:.64rem; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.offer .c.me .l { color:#94A3B8; }
.offer .c .v { margin-top:3px; color:var(--ink); line-height:1.15; }
.offer .c .v .n { font-size:1.15rem; font-weight:800; letter-spacing:-.01em; }
.offer .c .v .u { font-size:.72rem; font-weight:700; color:var(--muted); margin-left:3px; }
.offer .c.me .v { color:#fff; } .offer .c.me .v .u { color:#94A3B8; }
.offer .c .t { font-size:.72rem; color:var(--muted); margin-top:2px; }
.offer .c.me .t { color:#CBD5E1; }
.offer .c .bd { margin-top:auto; padding-top:7px; align-self:flex-start; }
/* narrow (e.g. the Land box): one row per item – label on the left, number on the right */
@container (max-width: 560px) {
  .offer .cols { grid-template-columns:1fr; gap:8px; }
  .offer .c { display:grid; grid-template-columns:minmax(0, 1fr) auto; grid-template-areas:"l v" "t bd"; align-items:center;
              column-gap:12px; row-gap:2px; padding:9px 12px; }
  .offer .c .l { grid-area:l; } .offer .c .t { grid-area:t; margin:0; }
  .offer .c .v { grid-area:v; margin:0; text-align:right; white-space:nowrap; }
  .offer .c .bd { grid-area:bd; margin:0; padding:0; justify-self:end; }
}
.offer .scale { position:relative; height:40px; margin:14px 8px 2px; }
.offer .scale .bar { position:absolute; left:0; right:0; top:15px; height:8px; border-radius:999px;
                     background:linear-gradient(90deg, #DDF5EF 0%, #DDF5EF var(--lim), #FBE3E4 var(--lim), #FBE3E4 100%); }
.offer .scale .mk { position:absolute; top:0; transform:translateX(-50%); display:flex; flex-direction:column; align-items:center;
                    animation:fade .6s ease .3s both; }
.offer .scale .mk i { width:3px; height:20px; border-radius:2px; background:var(--mc); margin-top:9px; }
.offer .scale .mk span { font-size:.62rem; font-weight:800; color:var(--mc); white-space:nowrap; margin-top:2px; }
.offer .scale .mk.me i { width:14px; height:14px; border-radius:50%; margin-top:12px; border:3px solid #fff; box-shadow:0 0 0 2px var(--mc); }
.offer .foot { font-size:.74rem; color:var(--muted); margin-top:12px; line-height:1.45; }

/* ---------- scenario preview cards (step 2) */
.scgrid { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:14px; margin:6px 0 10px; }
@media (max-width: 1000px) { .scgrid { grid-template-columns:1fr; } }
.sc { --c:var(--navy); --cb:#EEF2FB; position:relative; overflow:hidden; border-radius:18px; padding:16px 18px 14px; background:#fff;
      border:1px solid var(--line); box-shadow:var(--shadow); animation:rise .55s var(--ease) both;
      transition:transform .2s var(--ease), box-shadow .2s ease; }
.sc:hover { transform:translateY(-3px); box-shadow:var(--shadow-hi); }
.sc::before { content:""; position:absolute; inset:0 0 auto 0; height:4px; background:linear-gradient(90deg, var(--c), color-mix(in srgb, var(--c) 35%, #fff)); }
.sc .wm { position:absolute; right:-6px; bottom:-14px; font-size:96px; color:var(--c); opacity:.06; }
.sc .hd { display:flex; align-items:center; gap:10px; }
.sc .ico { width:34px; height:34px; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:20px; color:var(--c);
           background:var(--cb); flex:none; }
.sc .nm { font-weight:800; font-size:1rem; color:var(--ink); }
.sc .act { margin-left:auto; font-size:.62rem; font-weight:800; letter-spacing:.1em; padding:3px 8px; border-radius:999px; color:#fff;
           background:var(--c); }
.sc .two { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:14px; }
.sc .l { font-size:.66rem; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.sc .v { font-size:1.6rem; font-weight:800; color:var(--ink); letter-spacing:-.03em; margin:2px 0 4px; white-space:nowrap; }
.sc .v.s { font-size:1.25rem; margin-top:6px; }
.sc .meter { margin-top:12px; }
.sc .chips { display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; }
.sc .chip3 { font-size:.68rem; font-weight:700; color:var(--slate); background:var(--soft); border:1px solid var(--line); padding:2px 8px; border-radius:999px; }
.sc .foot { display:flex; gap:14px; margin-top:10px; padding-top:10px; border-top:1px dashed var(--line); font-size:.76rem; color:var(--muted); }
.sc .foot b { color:var(--ink); }
.sc.dark { background:linear-gradient(135deg, #0B1324, #16264A); border-color:#16264A; }
.sc.dark .nm, .sc.dark .v, .sc.dark .foot b { color:#fff; } .sc.dark .l, .sc.dark .foot { color:#94A3B8; }
.sc.dark .chip3 { background:rgba(255,255,255,.06); border-color:rgba(255,255,255,.12); color:#CBD5E1; }
.sc.dark .foot { border-color:rgba(255,255,255,.14); } .sc.dark .meter { background:rgba(255,255,255,.12); } .sc.dark .meter b { background:#fff; }
.sc.dark .ico { background:rgba(94,234,212,.14); color:#5EEAD4; } .sc.dark .wm { color:#5EEAD4; opacity:.08; }

/* ---------- save status in the sidebar */
.unsaved { display:flex; gap:9px; align-items:flex-start; margin:8px 0 8px; padding:10px 12px; border-radius:12px; font-size:.8rem;
           line-height:1.4; color:#FDE68A; background:rgba(217,142,4,.14); border:1px solid rgba(245,180,40,.35); animation:rise .4s var(--ease) both; }
.unsaved b { color:#FEF3C7; }
.unsaved .ms { color:#FBBF24; font-size:20px; margin-top:1px; }
.saved { display:flex; gap:8px; align-items:center; margin:8px 0 4px; font-size:.78rem; color:#99F6E4; }
.saved .ms { color:#5EEAD4; font-size:18px; }

/* ---------- small inline note (e.g. which quarter is Q1) */
.qnote { display:flex; align-items:center; gap:8px; margin:-4px 0 10px; padding:8px 12px; border-radius:10px; font-size:.84rem;
         color:#0F5F56; background:linear-gradient(90deg, #E6FAF6, #F3F8FF); border:1px solid #CDEFE8; animation:rise .4s var(--ease) both; }
.qnote .ms { color:var(--tealD); font-size:18px; }
.qnote.warn { color:#7A4B00; background:linear-gradient(90deg, #FDF3DC, #FFF9EC); border-color:#F3DDA5; }
.qnote.warn .ms { color:#B7791F; }

/* ---------- empty state */
.empty { text-align:center; padding:40px 24px; border:1.5px dashed #CBD5E1; border-radius:20px; color:var(--slate);
         background:linear-gradient(180deg, #FFFFFF, #F7F9FC); animation:rise .5s var(--ease) both; }
.empty .ico { width:60px; height:60px; margin:0 auto 6px; border-radius:18px; display:flex; align-items:center; justify-content:center;
              font-size:32px; color:var(--tealD); background:linear-gradient(135deg, #E6FAF6, #EEF3FF); }
.empty h3 { color:var(--ink); margin:8px 0 6px; font-weight:800; }
.empty p { max-width:620px; margin:0 auto; line-height:1.55; }

/* ---------- sidebar brand */
.brand { display:flex; align-items:center; gap:11px; margin:2px 0 6px; }
.brand .mark { width:38px; height:38px; border-radius:11px; display:flex; align-items:center; justify-content:center; color:#fff; font-size:22px;
               background:linear-gradient(135deg, #14B8A6, #3E63DD); box-shadow:0 6px 16px rgba(20,184,166,.35); }
.brand .nm { font-weight:800; font-size:1.02rem; line-height:1.1; letter-spacing:-.01em; }
.brand .tg { font-size:.7rem; opacity:.65; font-weight:600; letter-spacing:.04em; }
.side-stats { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin:6px 0 2px; }
.side-stats .s { border:1px solid rgba(148,163,184,.22); background:rgba(255,255,255,.04); border-radius:12px; padding:8px 10px; }
.side-stats .l { font-size:.62rem; font-weight:800; letter-spacing:.09em; text-transform:uppercase; opacity:.65; }
.side-stats .v { font-size:1.02rem; font-weight:800; margin-top:1px; white-space:nowrap; }

/* ---------- Streamlit widgets, restyled */
div[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:14px; padding:10px 14px; box-shadow:var(--shadow); }
section[data-testid="stSidebar"] div[data-testid="stMetric"] { background:transparent; box-shadow:none; }
div[data-testid="stMetricValue"] { font-weight:800; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
.stButton > button, .stDownloadButton > button { border-radius:11px; font-weight:700; transition:transform .15s var(--ease), box-shadow .15s ease; }
.stButton > button:hover, .stDownloadButton > button:hover { transform:translateY(-1px); }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] { box-shadow:0 6px 16px rgba(13,139,125,.28); }
div[data-testid="stExpander"] details { border-radius:14px; border-color:var(--line); background:#fff; box-shadow:var(--shadow); }
div[data-testid="stExpander"] summary { font-weight:700; }
div[data-testid="stPlotlyChart"] { background:#fff; border:1px solid var(--line); border-radius:18px; padding:10px 8px 4px; box-shadow:var(--shadow);
                                   animation:rise .55s var(--ease) both; }
div[data-testid="stDataFrame"] { border-radius:14px; overflow:hidden; border:1px solid var(--line); }
/* tabs: matched by their accessibility roles, which stay the same across Streamlit versions */
:is(.stTabs, div[data-testid="stTabs"]) [role="tablist"] { gap:6px; background:#E3EAF6; padding:5px; border-radius:14px;
        width:fit-content; max-width:100%; border:1px solid #CFDAEE; overflow-x:auto; }
:is(.stTabs, div[data-testid="stTabs"]) [role="tab"] { height:38px; padding:0 16px !important; margin:0 !important; border-radius:10px;
        font-weight:700; color:#1E3A6E !important; background:transparent; border:none !important;
        transition:background .15s ease, color .15s ease; }
:is(.stTabs, div[data-testid="stTabs"]) [role="tab"] * { color:inherit !important; font-weight:700; }
:is(.stTabs, div[data-testid="stTabs"]) [role="tab"]:hover { background:#D3DEF2; }
:is(.stTabs, div[data-testid="stTabs"]) [role="tab"][aria-selected="true"] { background:#16264A !important; color:#FFFFFF !important;
        box-shadow:0 4px 12px rgba(22,38,74,.28); }
:is(.stTabs, div[data-testid="stTabs"]) [data-baseweb="tab-highlight"],
:is(.stTabs, div[data-testid="stTabs"]) [data-baseweb="tab-border"] { display:none !important; }
div[data-testid="stToast"] { border-radius:14px; }

/* ---------- sidebar: dark glass panels instead of white cards */
section[data-testid="stSidebar"] div[data-testid="stExpander"] details {
    background:linear-gradient(180deg, rgba(30,48,90,.55), rgba(22,38,74,.40)); border:1px solid rgba(94,234,212,.16);
    box-shadow:none; transition:border-color .2s ease, background .2s ease; }
section[data-testid="stSidebar"] div[data-testid="stExpander"] details:hover { border-color:rgba(94,234,212,.38); }
section[data-testid="stSidebar"] div[data-testid="stExpander"] details[open] { background:rgba(22,38,74,.65); }
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary,
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary p,
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary span { color:#E2E8F0 !important; }
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color:#5EEAD4 !important; }
section[data-testid="stSidebar"] div[data-testid="stExpander"] summary:hover p { color:#FFFFFF !important; }

/* ---------- 'back to zero' wipe (Blank button) */
@keyframes rz-wipe { 0% { transform:translateX(-105%); } 45% { transform:translateX(0); } 100% { transform:translateX(105%); } }
@keyframes rz-chip { 0% { opacity:0; transform:translate(-50%, -40%) scale(.92); } 25%, 70% { opacity:1; transform:translate(-50%, -50%) scale(1); }
                     100% { opacity:0; transform:translate(-50%, -56%) scale(.98); } }
@keyframes rz-spin { from { transform:rotate(0deg); } to { transform:rotate(-360deg); } }
@keyframes rz-done { to { visibility:hidden; } }
.rz { position:fixed; inset:0; z-index:999999; pointer-events:none; overflow:hidden; animation:rz-done 0s linear 1.5s forwards; }
.rz .wipe { position:absolute; top:0; bottom:0; left:-10%; width:120%; transform:translateX(-105%);
            background:linear-gradient(90deg, transparent 0%, rgba(11,19,36,.10) 12%, rgba(11,19,36,.72) 40%, rgba(19,35,74,.72) 60%,
                       rgba(20,184,166,.28) 86%, transparent 100%);
            animation:rz-wipe .95s cubic-bezier(.65,0,.35,1) both; }
.rz .chip { position:absolute; left:50%; top:46%; display:flex; align-items:center; gap:10px; padding:12px 20px; border-radius:999px;
            background:#0B1324; color:#fff; font-weight:800; font-size:1rem; letter-spacing:.01em; border:1px solid rgba(94,234,212,.35);
            box-shadow:0 18px 40px rgba(11,19,36,.35); animation:rz-chip 1.35s cubic-bezier(.16,1,.3,1) both; }
.rz .chip .ms { color:#5EEAD4; font-size:22px; animation:rz-spin .9s cubic-bezier(.16,1,.3,1) both; }
.rz .chip small { color:#94A3B8; font-weight:600; font-size:.8rem; }
@media (prefers-reduced-motion: reduce) { .rz { display:none; } }
</style>
"""

# Material Symbols used in place of emojis (professional, consistent icon set)
ICONS = {"🏗️": "apartment", "🧪": "science", "📅": "calendar_month", "💳": "credit_card", "🧾": "fact_check", "📝": "edit_note",
         "✨": "auto_awesome", "📂": "folder_open"}


def icon(name: str, size: int | None = None) -> str:
    name = ICONS.get(name, name)
    style = f" style='font-size:{size}px'" if size else ""
    return f"<span class='ms'{style}>{name}</span>"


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
    ("9 · Funding", "Funding", "optional – RERA escrow & construction loan", False),
]
PAGE_SECTIONS = {
    "1 · Project & land": ["Project", "Land"], "2 · Scenarios": ["Scenarios"], "3 · Products": ["Products"],
    "4 · Product timing": ["Timing"], "5 · Cost heads": ["Costs"], "6 · Calculators": ["BAR", "AIF", "Initial investment"],
    "7 · Payment plans": ["CLP"], "8 · Tax & benchmarks": ["Finance"], "9 · Funding": ["Funding"],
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
        "9 · Funding": True,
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


def scoreboard_extras(project, res) -> dict:
    """Small visuals for the scoreboard: collection & funding sparklines, targets for the meters."""
    bm = project.finance.benchmarks
    out = dict(irr_target=bm.get("developer_irr") or 0.0, margin_target=bm.get("ebitda_margin") or 0.0,
               coe=project.finance.cost_of_equity or 0.0, collections=[], funding=[])
    if res and res["cashflow"].pnl["revenue"] > 0:
        import numpy as np
        cf, n = res["cashflow"], max(res["timeline"].last_q, 2)
        out["collections"] = [float(x) for x in np.cumsum(cf.inflow)[:n]]
        out["funding"] = [float(x) for x in np.cumsum(cf.developer_cf)[:n]]
    return out


def kpi_meters(project, res) -> dict:
    """label of a KPI card -> (value, target) for the cards that have a benchmark."""
    if not res:
        return {}
    m, pnl, bm = res["cashflow"].metrics, res["cashflow"].pnl, project.finance.benchmarks
    return {"EBITDA": (pnl["ebitda_margin"], bm["ebitda_margin"]), "PAT": (pnl["pat_margin"], bm["pat_margin"]),
            "Developer IRR (pre-tax)": (m["developer_irr"], bm["developer_irr"]), "Project IRR": (m["project_irr"], bm["project_irr"]),
            "Equity multiple": (m["equity_multiple"], bm["equity_multiple"]), "ROCE (annualised)": (m["roce"], bm["roce"]),
            "CAGR": (m["cagr"], bm["cagr"])}


# ------------------------------------------------------------------ animated numbers
_NUM = re.compile(r"([-−]?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?")


def _parse(text):
    m = _NUM.search(text or "")
    if not m:
        return None
    sign, ip, dp = m.group(1), m.group(2), m.group(3) or ""
    return m, sign, ip, dp


def count_html(text: str, prev: str | None = None, delay: float = 0.0) -> str:
    """The first number inside `text` counts up (from 0, or from the number in `prev`) when shown. The rest of the
    text (₹, Cr, %, x, Q …) stays as it is. Pure CSS: thousands groups and decimals each roll on their own counter."""
    p = _parse(text)
    if not p:
        return _html.escape(text or "")
    m, sign, ip, dp = p
    groups = ip.split(",")
    k, d = len(groups), len(dp)
    # where to roll from: the previous number, broken into the same groups (0 when there is none or the sign flipped)
    fr_groups, fr_dec = [0] * k, 0
    q = _parse(prev) if prev is not None else None
    if q and q[1] == sign:
        pi = int(q[2].replace(",", ""))
        pd_ = (q[3] + "0" * d)[:d] if d else ""
        fr_dec = int(pd_) if pd_ else 0
        fr_groups = [pi // 1000 ** (k - 1)] + [(pi // 1000 ** (k - 1 - i)) % 1000 for i in range(1, k)]
    dl = f";--d:{delay:.2f}s" if delay else ""
    span = lambda to, fr, cls="": f"<span class='cu{cls}' style='--to:{to};--from:{fr}{dl}'></span>"
    parts = [span(int(groups[0]), fr_groups[0])]
    for i in range(1, k):
        parts.append("," + span(int(groups[i]), fr_groups[i], " p3"))
    if d:
        parts.append("." + span(int(dp), fr_dec, {1: "", 2: " p2"}.get(d, " p3")))
    full = _html.escape(text)
    return (f"<span class='num' title='{full}' aria-label='{full}'>{_html.escape(text[:m.start()])}{sign.replace('−', '-')}"
            f"<span aria-hidden='true'>{''.join(parts)}</span>{_html.escape(text[m.end():])}</span>")


def sparkline_svg(values, color=TEAL, key="s", w=160, h=26) -> str:
    """A tiny line + soft area chart that draws itself on."""
    vals = [float(v) for v in values or []]
    if len(vals) < 2 or max(vals) - min(vals) < 1e-12:
        return ""
    lo, hi = min(vals + [0.0]), max(vals + [0.0])
    n = len(vals) - 1
    pts = [(i / n * w, h - 2 - (v - lo) / (hi - lo) * (h - 4)) for i, v in enumerate(vals)]
    line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    zero = h - 2 - (0 - lo) / (hi - lo) * (h - 4)
    area = line + f" L{w:.1f},{zero:.1f} L0,{zero:.1f} Z"
    gid = f"g{key}{abs(hash((tuple(round(v, 3) for v in vals), color))) % 10**8}"
    return (f"<svg class='spark' viewBox='0 0 {w} {h}' preserveAspectRatio='none'><defs><linearGradient id='{gid}' x1='0' x2='0' y1='0' y2='1'>"
            f"<stop offset='0' stop-color='{color}' stop-opacity='.28'/><stop offset='1' stop-color='{color}' stop-opacity='0'/></linearGradient></defs>"
            f"<path class='ar' d='{area}' fill='url(#{gid})'/>"
            f"<line x1='0' x2='{w}' y1='{zero:.1f}' y2='{zero:.1f}' stroke='#CBD5E1' stroke-width='1' stroke-dasharray='2 3'/>"
            f"<path class='ln' d='{line}' stroke='{color}' pathLength='1'/></svg>")


def meter_html(value, target, color=None, delay=0.0, caption=True, fmt="{:.0%}") -> str:
    """Bar against a target: the tick in the middle is the target, a full bar is twice the target."""
    if value is None or not target or target <= 0:
        return ""
    ratio = max(0.0, min(value / (2 * target), 1.0))
    col = color or (GREEN if value > target else AMBER)
    cap = (f"<div class='meter-cap'><span>{'above' if value > target else 'below'} target</span><span>target {fmt.format(target)}</span></div>"
           if caption else "")
    return (f"<div class='meter' style='--w:{ratio * 100:.1f}%;--mc:{col};--d:{delay:.2f}s'><i></i><b></b></div>{cap}")


# ------------------------------------------------------------------ Plotly theme (shared by every chart)
def plotly_theme():
    """Register and activate the 'deal' template: Manrope, quiet grids, white hover cards, brand colours."""
    try:
        import plotly.graph_objects as go
        import plotly.io as pio
    except Exception:                                   # plotly missing – charts are skipped elsewhere anyway
        return False
    try:
        t = go.layout.Template()
        t.layout = dict(
            font=dict(family="Manrope, system-ui, sans-serif", size=12, color="#334155"),
            title=dict(font=dict(size=15, color=INK, family="Manrope, system-ui, sans-serif"), x=0.01, xanchor="left"),
            colorway=CHART_COLORS, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showgrid=False, linecolor="#E2E8F0", tickcolor="#E2E8F0", ticks="outside", ticklen=4, zeroline=False,
                       tickfont=dict(color="#64748B")),
            yaxis=dict(gridcolor="#EEF2F7", zerolinecolor="#CBD5E1", zerolinewidth=1, linecolor="rgba(0,0,0,0)",
                       tickfont=dict(color="#64748B")),
            hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#E2E8F0", font=dict(family="Manrope, system-ui, sans-serif", size=12, color=INK)),
            legend=dict(orientation="h", y=-0.18, x=0, bgcolor="rgba(0,0,0,0)", font=dict(color="#475569")),
            margin=dict(l=12, r=12, t=54, b=12), bargap=0.28,
        )
        pio.templates["deal"] = t
        pio.templates.default = "plotly_white+deal"
        return True
    except Exception:
        return False


def gauge_figure(irr, hurdle, height=332):
    """Speedometer for developer IRR against the hurdle."""
    import plotly.graph_objects as go
    if irr is None:                                 # no sign change in the cash flow -> IRR cannot be calculated
        f = go.Figure(go.Indicator(mode="number", value=0, number=dict(font=dict(size=1, color="rgba(0,0,0,0)")),
                                   title=dict(text=f"Developer IRR<br><b style='font-size:26px;color:{INK}'>not defined</b><br>"
                                                   "<span style='font-size:12px'>cash never turns negative (or never positive)</span>",
                                              font=dict(size=13, color="#64748B"))))
        f.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=5), paper_bgcolor="rgba(0,0,0,0)")
        return f
    v = irr * 100
    top = max(60.0, hurdle * 100 * 2.5, v * 1.15)
    col = GREEN if irr >= hurdle else RED
    f = go.Figure(go.Indicator(
        mode="gauge+number+delta", value=v, number=dict(suffix="%", valueformat=".1f", font=dict(size=38, color=INK)),
        delta=dict(reference=hurdle * 100, valueformat=".1f", suffix=" pts vs hurdle", increasing=dict(color=GREEN),
                   decreasing=dict(color=RED), font=dict(size=13)),
        title=dict(text="DEVELOPER IRR", font=dict(size=11, color="#64748B")),
        gauge=dict(axis=dict(range=[0, top], ticksuffix="%", tickfont=dict(size=10, color="#94A3B8"), tickwidth=1, tickcolor="#CBD5E1"),
                   bar=dict(color=col, thickness=0.32), bgcolor="#EEF2F7", borderwidth=0,
                   steps=[dict(range=[0, hurdle * 100], color="#FBE3E4")],
                   threshold=dict(line=dict(color=INK, width=3), thickness=0.9, value=hurdle * 100))))
    f.update_layout(height=height, margin=dict(l=26, r=26, t=46, b=6), paper_bgcolor="rgba(0,0,0,0)")
    return f


def score_figure(score, height=250):
    """Donut showing the deal score (share of benchmarks beaten)."""
    import plotly.graph_objects as go
    col = GREEN if score >= 85 else AMBER if score >= 50 else RED
    f = go.Figure(go.Pie(values=[score, 100 - score], hole=0.78, sort=False, direction="clockwise", rotation=0,
                         marker=dict(colors=[col, "#EEF2F7"], line=dict(width=0)), textinfo="none", hoverinfo="skip"))
    f.update_layout(height=height, showlegend=False, margin=dict(l=10, r=10, t=46, b=6), paper_bgcolor="rgba(0,0,0,0)",
                    title=dict(text="DEAL SCORE · BENCHMARKS BEATEN", font=dict(size=11, color="#64748B"), x=0.5, xanchor="center"),
                    annotations=[dict(text=f"<b>{score}</b><span style='font-size:14px;color:#94A3B8'> /100</span>", showarrow=False,
                                      font=dict(size=40, color=INK))])
    return f


# ------------------------------------------------------------------ HTML builders (pure)
def hero_html(title, subtitle="", step="", live=False, board="") -> str:
    eyebrow = f"<div class='eyebrow'><i></i>{_html.escape(step)}</div>" if step else ""
    live_ = "<div class='live'><i></i>Live results</div>" if live else ""
    return (f"<div class='hero{' with-board' if board else ''}'>{live_}{eyebrow}<h1>{title}</h1><p>{subtitle}</p></div>{board}")


def pill(code, label):
    return f"<span class='pill pill-{code}'>{label}</span>"


def _delta_html(cur, prev, kind):
    if prev is None or cur is None:
        return ""
    d = cur - prev
    if abs(d) < 1e-9:
        return "<span class='d flat'>● no change</span>"
    good = d > 0 if kind != "peak" else d < 0
    arrow = "▲" if d > 0 else "▼"
    txt = f"{d * 100:+.1f} pts" if kind in ("margin", "irr") else f"{d:+,.1f}"
    return f"<span class='d {'up' if good else 'down'}'>{arrow} {txt}</span>"


def scoreboard_html(cur: dict, prev: dict | None, extras: dict | None = None) -> str:
    """The live strip: five headline numbers that roll from the last result to the new one, with what changed."""
    prev, ex = prev or {}, extras or {}
    pv = lambda k, f: f(prev[k]) if prev.get(k) is not None else None
    cells = [
        ("GDV", fmt_cr(cur["gdv"], 0), pv("gdv", lambda v: fmt_cr(v, 0)), "gdv",
         sparkline_svg(ex.get("collections"), TEAL, "c") or "<span class='note'>collections build up here</span>"),
        ("EBITDA margin", fmt_pct(cur["margin"]), pv("margin", fmt_pct), "margin",
         meter_html(cur["margin"], ex.get("margin_target"), caption=False) if cur["gdv"] > 0 else ""),
        ("Developer IRR", fmt_pct(cur["irr"]), pv("irr", fmt_pct), "irr",
         meter_html(cur["irr"], ex.get("irr_target"), caption=False) if cur["gdv"] > 0 else ""),
        ("Developer NPV", fmt_cr(cur["npv"]), pv("npv", fmt_cr), "npv",
         f"<span class='note'>at {ex['coe']:.0%} cost of equity</span>" if ex.get("coe") else ""),
        ("Peak funding", fmt_cr(cur["peak"]), pv("peak", fmt_cr), "peak", sparkline_svg(ex.get("funding"), CORAL, "f")),
    ]
    out = []
    for i, (lab, val, pval, k, foot) in enumerate(cells):
        delta = _delta_html(cur[k], prev.get(k), k)
        hit = " hit" if delta and "flat" not in delta else ""
        out.append(f"<div class='cell{hit}'><div class='l'>{lab}</div><div class='row'><span class='v'>{count_html(val, pval)}</span>"
                   f"{delta}</div><div class='foot'>{foot}</div></div>")
    return f"<div class='board'>{''.join(out)}</div>"


def kpi_card_html(c, i=0, meter=None):
    col, soft, word = STATUS[c["status"]]
    d = i * 0.05
    bar = meter_html(meter[0], meter[1], col if c["status"] != "neutral" else None, d + 0.15,
                     fmt="{:.1f}x" if "multiple" in c["label"].lower() else "{:.0%}") if meter else ""
    return (f"<div class='kcard' style='--c:{col};--cb:{soft};animation-delay:{d:.2f}s'>"
            f"<div class='top'><div class='lab'>{c['label']}</div><span class='tag'><i></i>{word}</span></div>"
            f"<div class='val'>{count_html(c['value'], delay=d)}</div><div class='sub'>{c['sub']}</div>{bar}</div>")


def kpi_grid_html(cards, meters=None) -> str:
    meters = meters or {}
    return "<div class='kgrid'>" + "".join(kpi_card_html(c, i, meters.get(c["label"])) for i, c in enumerate(cards)) + "</div>"


def benchmark_grid_html(rows) -> str:
    """rows: (label, value, target, unit '%' or 'x'). One card per benchmark: value, target, gap and a target bar."""
    cards = []
    for i, (lab, v, bm, u) in enumerate(rows):
        f = (lambda x: fmt_pct(x)) if u == "%" else (lambda x: "–" if x is None else f"{x:.2f}x")
        if v is None:
            gap = "<span class='d flat'>● not defined</span>"
        elif u == "%":
            dv = (v - bm) * 100
            gap = f"<span class='d {'up' if v > bm else 'down'}'>{'▲' if dv >= 0 else '▼'} {dv:+.1f} pts</span>"
        else:
            gap = f"<span class='d {'up' if v > bm else 'down'}'>{'▲' if v >= bm else '▼'} {v - bm:+.2f}x</span>"
        status = "good" if (v is not None and v > bm) else "review"
        col, soft, _ = STATUS[status]
        word = "Beats target" if status == "good" else "Below target"
        d = i * 0.05
        tgt = f"{bm:.0%}" if u == "%" else f"{bm:.1f}x"
        cards.append(
            f"<div class='kcard' style='--c:{col};--cb:{soft};animation-delay:{d:.2f}s'>"
            f"<div class='top'><div class='lab'>{lab}</div><span class='tag'><i></i>{word}</span></div>"
            f"<div class='val'>{count_html(f(v), delay=d)}</div>"
            f"<div class='sub' style='display:flex;align-items:center;gap:8px;flex-wrap:wrap'>target {tgt} {gap}</div>"
            f"{meter_html(v, bm, col, d + 0.15, fmt='{:.0%}' if u == '%' else '{:.1f}x')}</div>")
    return "<div class='kgrid'>" + "".join(cards) + "</div>"


BM_NAMES = {"project_irr": "Project IRR", "developer_irr": "Developer IRR", "equity_multiple": "Equity multiple", "roce": "ROCE",
            "cagr": "CAGR", "pat_margin": "PAT margin", "ebitda_margin": "EBITDA margin"}


def scorecard_html(res) -> str:
    """Deal score as an animated ring, with a chip per benchmark (✓ beaten / ✗ to review)."""
    score = deal_score(res)
    status = res["cashflow"].metrics["status"] if res else {}
    beaten = sum(1 for v in status.values() if v == "Strong")
    tone = "" if score >= 85 else ("mid" if score >= 50 else "low")
    off = 327 * (1 - score / 100)
    chips = "".join(f"<span class='chip2 {'ok' if v == 'Strong' else 'no'}' style='animation-delay:{0.6 + 0.06 * i:.2f}s'>"
                    f"{'✓' if v == 'Strong' else '✗'} {BM_NAMES.get(k, k)}</span>" for i, (k, v) in enumerate(status.items()))
    return (f"<div class='scorecard {tone}'><div class='k'>Deal score</div><div class='ring'><svg viewBox='0 0 120 120'>"
            f"<circle class='tr' cx='60' cy='60' r='52'/><circle class='pr' cx='60' cy='60' r='52' style='--off:{off:.1f}'/></svg>"
            f"<div class='mid'><div class='sc'>{count_html(str(score))}</div><div class='of'>OUT OF 100</div></div></div>"
            f"<div class='say'><b>{beaten} of {len(status)}</b> benchmarks beaten</div><div class='chips'>{chips}</div></div>")


def headline_html(cards) -> str:
    """cards: dict(icon, label, value, pill, note, color, soft, meter=(value, target) or None, dark=False)."""
    out = []
    for i, c in enumerate(cards):
        d = 0.05 * i
        bar = meter_html(c["meter"][0], c["meter"][1], c["color"], d + 0.2, caption=False) if c.get("meter") else ""
        pill_ = f"<span class='pill2'>{c['pill']}</span>" if c.get("pill") else ""
        note = f"<span class='note'>{c['note']}</span>" if c.get("note") else ""
        out.append(f"<div class='hl{' dark' if c.get('dark') else ''}' style='--c:{c['color']};--cb:{c['soft']};animation-delay:{d:.2f}s'>"
                   f"<span class='ms wm'>{c['icon']}</span><div class='top'><div class='ico'>{icon(c['icon'])}</div>"
                   f"<div class='lab'>{c['label']}</div></div><div class='val'>{count_html(c['value'], delay=d)}</div>"
                   f"<div class='sub'>{pill_}{note}</div>{bar}</div>")
    return "<div class='hlgrid'>" + "".join(out) + "</div>"


def offer_card_html(deal, offer_px, market_px, area, limit_px=None, limit_label="", hurdle=None, share=None, limit_share=None) -> str:
    """Our offer for the land against the market rate and against the highest price that still meets the hurdle."""
    cr = lambda px: px * area / 1e7
    prem = offer_px / market_px - 1 if market_px else 0.0
    pd = f"<span class='d {'down' if prem > 0 else 'up'}'>{prem:+.1%} vs market</span>" if market_px else ""
    sub_me = f"{share:.1%} revenue share" if deal == "JV" and share is not None else "purchase price"
    cols = [f"<div class='c me'><div class='l'>Our offer</div><div class='v'><span class='n'>₹{offer_px:,.0f}</span><span class='u'>/ sq yd</span></div>"
            f"<div class='t'>₹{cr(offer_px):,.1f} Cr · {sub_me}</div><div class='bd'>{pd}</div></div>",
            f"<div class='c'><div class='l'>Market value</div><div class='v'><span class='n'>₹{market_px:,.0f}</span><span class='u'>/ sq yd</span></div>"
            f"<div class='t'>₹{cr(market_px):,.1f} Cr</div></div>"]
    scale = foot = ""
    if limit_px is not None:
        room = limit_px / offer_px - 1 if offer_px else 0.0
        rd = (f"<span class='d {'up' if room >= 0 else 'down'}'>{'room' if room >= 0 else 'over by'} {abs(room):.1%}</span>")
        sub_lim = f"{limit_share:.1%} share · ₹{cr(limit_px):,.1f} Cr" if deal == "JV" and limit_share is not None else f"₹{cr(limit_px):,.1f} Cr"
        cols.append(f"<div class='c'><div class='l'>{limit_label}</div><div class='v'><span class='n'>₹{limit_px:,.0f}</span><span class='u'>/ sq yd</span></div>"
                    f"<div class='t'>{sub_lim}</div><div class='bd'>{rd}</div></div>")
        top = max(offer_px, market_px, limit_px) * 1.15 or 1.0
        pos = lambda v: f"{min(max(v / top * 100, 2), 98):.1f}%"
        mk = lambda v, cls, col, lab: f"<div class='mk {cls}' style='left:{pos(v)};--mc:{col}'><i></i><span>{lab}</span></div>"
        scale = (f"<div class='scale' style='--lim:{pos(limit_px)}'><div class='bar'></div>"
                 f"{mk(market_px, '', '#64748B', 'market')}{mk(limit_px, '', TEAL_D, 'max')}{mk(offer_px, 'me', NAVY, 'our offer')}</div>")
        foot = (f"<div class='foot'>Green zone = prices that still earn {hurdle:.0%} developer IRR. "
                f"{'You have negotiating room.' if room >= 0 else 'The offer is above what the hurdle allows.'}</div>")
    else:
        cols.append("<div class='c'><div class='l'>Max at the hurdle</div><div class='v'><span class='n'>–</span></div>"
                    "<div class='t'>appears when the deal has results</div></div>")
    return (f"<div class='offer'><div class='k'>{icon('handshake')}Our offer vs market</div><div class='cols'>{''.join(cols)}</div>"
            f"{scale}{foot}</div>")


def scenario_cards_html(rows, active, hurdle) -> str:
    """rows: dict(name, irr, pat, peak, payback, price, cost, speed, delay). Deltas are measured against the active scenario."""
    ref = next((r for r in rows if r["name"] == active), rows[0] if rows else None)
    tone = lambda n: ("#12A150", "#E3F5EA", "trending_up") if "best" in n.lower() else (
        ("#E5484D", "#FDE8E8", "trending_down") if "worst" in n.lower() else ("#3E63DD", "#ECF0FD", "balance"))
    out = []
    for i, r in enumerate(rows):
        col, soft, ic = tone(r["name"])
        is_act = r["name"] == active
        d = 0.07 * i
        irr_d = "" if is_act or r["irr"] is None or ref["irr"] is None else _delta_html(r["irr"], ref["irr"], "irr")
        pat_d = "" if is_act else _delta_html(r["pat"], ref["pat"], "pat")
        bar = meter_html(r["irr"], hurdle, "#5EEAD4" if is_act else col, d + 0.2, caption=False) if (r["irr"] is not None and hurdle) else ""
        ch = [f"price {r['price']:+.0%}", f"cost {r['cost']:+.0%}", f"sales period {r['speed']:+.0%}", f"delay {r['delay']}q"]
        chips = "".join(f"<span class='chip3'>{c}</span>" for c in ch)
        out.append(
            f"<div class='sc{' dark' if is_act else ''}' style='--c:{col};--cb:{soft};animation-delay:{d:.2f}s'><span class='ms wm'>{ic}</span>"
            f"<div class='hd'><div class='ico'>{icon(ic)}</div><div class='nm'>{_html.escape(r['name'])}</div>"
            f"{'<span class=act>ACTIVE</span>' if is_act else ''}</div>"
            f"<div class='two'><div><div class='l'>Developer IRR</div><div class='v'>{count_html(fmt_pct(r['irr']), delay=d)}</div>{irr_d}</div>"
            f"<div><div class='l'>PAT</div><div class='v s'>{count_html(fmt_cr(r['pat']), delay=d)}</div>{pat_d}</div></div>{bar}"
            f"<div class='chips'>{chips}</div>"
            f"<div class='foot'><span>Peak <b>{fmt_cr(r['peak'])}</b></span><span>Payback <b>{('Q' + str(r['payback'])) if r['payback'] else 'never'}</b></span></div></div>")
    return "<div class='scgrid'>" + "".join(out) + "</div>"


VERDICT_ICON = {"go": "verified", "review": "rule", "nogo": "block", "empty": "hourglass_empty"}


def verdict_html(code, label, reason, facts=()) -> str:
    f = "".join(f"<div><div class='l'>{l}</div><div class='v'>{count_html(v, delay=0.1 * i)}</div></div>" for i, (l, v) in enumerate(facts))
    return (f"<div class='verdict {code}'><div class='k'>Verdict</div><div class='head'><div class='badge'>{icon(VERDICT_ICON[code])}</div>"
            f"<div class='name'>{label}</div></div><p>{reason}</p>{f'<div class=facts>{f}</div>' if f else ''}</div>")


def whatif_html(items) -> str:
    """items: (label, new text, base text, delta html). Each number rolls from the base result to the stressed one."""
    t = "".join(f"<div class='t'><div class='l'>{l}</div><div class='v'>{count_html(v, b)}</div>{d}</div>" for l, v, b, d in items)
    return f"<div class='wif'>{t}</div>"


def takeaways_html(items) -> str:
    li = "".join(f"<li style='animation-delay:{0.06 * i:.2f}s'>{_html.escape(t)}</li>" for i, t in enumerate(items))
    return f"<div class='takeaways'><div class='k'>{icon('lightbulb')}Key takeaways, written by the model from your inputs</div><ol>{li}</ol></div>"


def steps_html(steps) -> str:
    rows = []
    for i, s in enumerate(steps, 1):
        status = "Done" if s["done"] else (f"{s['errors']} to fix" if s["errors"] else ("Optional" if not s["required"] else s["need"]))
        cls = "done" if s["done"] else ("err" if s["errors"] else "")
        rows.append(f"<div class='step-row {cls}' style='animation-delay:{0.03 * i:.2f}s'><div class='n'>{'✓' if s['done'] else i}</div>"
                    f"<div class='t'>{s['title']}</div><div class='s'>{status}</div></div>")
    return "<div class='steps'>" + "".join(rows) + "</div>"


def feature_card_html(ico, title, text) -> str:
    return f"<div class='card'><div class='ico'>{icon(ico)}</div><h3>{title}</h3><p>{text}</p></div>"


def brand_html() -> str:
    return ("<div class='brand'><div class='mark'>" + icon("domain") + "</div><div><div class='nm'>Feasibility Engine</div>"
            "<div class='tg'>REAL ESTATE · CASH-FLOW MODEL</div></div></div>")


def side_stats_html(items) -> str:
    return "<div class='side-stats'>" + "".join(f"<div class='s'><div class='l'>{l}</div><div class='v'>{count_html(v)}</div></div>"
                                                for l, v in items) + "</div>"


# ------------------------------------------------------------------ Streamlit drawing helpers
def inject_css():
    import streamlit as st
    plotly_theme()
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title, subtitle="", step=""):
    import streamlit as st
    st.markdown(hero_html(title, subtitle, step), unsafe_allow_html=True)


def header_with_scoreboard(title, subtitle, step, cur, prev, extras=None):
    """Page header with the live scoreboard floating over its bottom edge (one block, so they move together)."""
    import streamlit as st
    st.markdown(hero_html(title, subtitle, step, live=True, board=scoreboard_html(cur, prev, extras)), unsafe_allow_html=True)


def draw_scoreboard(cur: dict, prev: dict | None, extras: dict | None = None):
    import streamlit as st
    st.markdown(scoreboard_html(cur, prev, extras).replace("class='board'", "class='board' style='margin-top:0'"), unsafe_allow_html=True)


def section(title):
    import streamlit as st
    st.markdown(f"<div class='section-k'>{title}</div>", unsafe_allow_html=True)


def reset_fx():
    """A short (~1.4 s) wipe across the screen with a 'Back to zero' chip; the scoreboard rolls its numbers down to 0."""
    import streamlit as st
    st.markdown("<div class='rz' aria-hidden='true'><div class='wipe'></div><div class='chip'>" + icon("restart_alt") +
                "Back to zero <small>every input cleared</small></div></div>", unsafe_allow_html=True)


def empty_state(emoji, title, text):
    import streamlit as st
    st.markdown(f"<div class='empty'><div class='ico'>{icon(emoji)}</div><h3>{title}</h3><p>{text}</p></div>", unsafe_allow_html=True)
