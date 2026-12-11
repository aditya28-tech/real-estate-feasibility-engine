# Real Estate Feasibility Engine

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)
![Excel](https://img.shields.io/badge/Excel-Model-217346?logo=microsoftexcel&logoColor=white)
![Tests](https://img.shields.io/badge/tests-194%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)

An **adaptive feasibility model for real estate development projects** (villas, apartments, plots, commercial and mixed use), built first in Excel and then rebuilt as a Python web app.

Change the project duration, a payment plan or the product mix, and the whole model (timeline, customer collections, costs, cash flow, IRR and risk analysis) updates by itself. No quarter-by-quarter retyping.

The app opens as a **blank template: every input is 0 or empty**, exactly like the Excel template, so every number on screen comes from what you type. A live scoreboard on every page shows what your last edit did to GDV, margin, IRR, NPV and peak funding. A sample project is one click away if you just want to explore.

### ▶ Live app: **https://real-estate-feasibility.streamlit.app**

> **Disclaimer:** "Project Aurora" is a fictional sample project with illustrative numbers. Tax, stamp duty, BAR and other regulatory rates are placeholders that must be verified before any real use. Nothing here is investment advice.

---

## The problem this solves

In a typical Excel feasibility model, timing is typed by hand: each cost has a row of percentages for every quarter, and customer payment plans are tied to fixed quarters.

So when something changes (construction takes 6 years instead of 4, the payment plan gets more floors, a launch slips by two quarters), many sheets need to be fixed manually, and every manual fix is a chance for an error.

This project replaces typed timing with **rules**:

| Instead of typing… | You describe… |
|---|---|
| 12 % values, one per quarter, for construction spend | "S-curve over 16 quarters" |
| "Slab casting due in Q9" | "Slab casting due when construction reaches 35%" |
| A fixed instalment schedule | "ATS 30 days after booking", "possession 1 quarter after construction ends", "plinth in Q4", "CC on 15-Feb-2031" |
| A launch quarter for every product | "Apartments launch 1 quarter after the villas" |

The engine turns those rules into quarter-by-quarter numbers, and every row is checked to add up to exactly 100%.

---

## What the app does

| Screen | What you get |
|---|---|
| **🏠 Start** | Start from zero, load the sample or open a saved deal; a setup tracker shows which of the 8 steps are done and what to do next |
| **📊 Dashboard** | A GO / REVIEW / NO-GO verdict, an IRR-vs-hurdle gauge, a deal score, 12 KPI cards, auto-written takeaways, a quick what-if playground and 7 interactive charts |
| **🧪 Stress & Monte Carlo** | Live sliders (price, construction cost, sales period, delay), scenario comparison, tornado chart, heat maps, headroom, and a Monte Carlo simulation with probabilities |
| **1 to 8 · Inputs** | Project & land, scenarios (all % changes, 0 = no change), products (with quick-add buttons), product timing with a live Gantt chart, 21 cost heads with a "where the money goes" chart, calculators, payment plans and tax & benchmarks |
| **9 · Funding** | Optional **RERA escrow** (share of collections locked until construction ends) and a **construction loan** (sanction, interest, fee, draw window, cash sweep, repay-by quarter). Shows the developer's real equity cash flow, equity IRR, peak equity, interest cost and loan / escrow balances |
| **🎯 Deal limits** | Reverse feasibility: the **maximum land price** (outright) or **highest landowner share** (JV) that still earns your target IRR or PAT margin, solved on the full model, with a curve and the limit at other targets |
| **⚖️ Compare deals** | Save up to 4 versions of a deal (or open saved files) and compare them side by side: every headline number, the better value highlighted, cumulative cash curves and the exact inputs that differ |
| **7 · Payment plans** | Fully custom plans with 9 trigger types, ready-made templates, and an interactive "buyer's payment journey" chart |
| **✅ Checks & summary** | Every open check in plain English, grouped by step, with a "Fix →" button |
| **Saving** | A "Save progress" button at the bottom of every step and an "Unsaved changes" reminder in the sidebar. Saving downloads a small project file; "Open project file" restores every input exactly |
| **Sidebar** | Setup progress, live mini-KPIs, save / open a project file, a one-click **Excel report** and a **one-page PDF investment memo** (verdict, key numbers, funding, cash curve, land limit, takeaways) |
| **Live scoreboard** | On every input step: GDV, EBITDA margin, IRR, NPV and peak funding. Each number rolls from its previous value to the new one, with a change badge, a target bar and mini charts of collections and the funding curve |

### Sample results (Project Aurora, base case, JV deal)

| Metric | Value |
|---|---|
| Gross development value | ₹803 Cr |
| EBITDA / PAT | ₹172.4 Cr (21.5%) / ₹127.6 Cr (15.9%) |
| Developer IRR (pre-tax) | 110.2% |
| Peak investment | ₹34.3 Cr in Q2, recovered by Q8 |
| Headroom | Sales prices can fall 32.8% before developer IRR drops to the 18% hurdle |
| Monte Carlo (1,000 runs) | P10 / P50 / P90 developer IRR of 46% / 67% / 95%; 65% chance IRR is at least 60% |

![Developer cash flow and funding curve](images/funding_curve.png)

![Monte Carlo results](images/monte_carlo.png)

![Tornado chart](images/tornado.png)

**One insight worth noting:** sales speed and delays move developer IRR more than price or construction cost. In a project largely funded by customer pre-sales, *when* the cash arrives matters more than *how much* it is. Profit barely changes; IRR changes a lot.

---

## How the engine works

Every result flows through the same chain, mirroring the sheets of the Excel model:

```
inputs  ->  timeline  ->  curves  ->  collections  ->  costs  ->  cash flow  ->  report / stress / export
```

| Step | File | In simple words |
|---|---|---|
| Inputs | `engine/inputs.py` | One structured "form" per input section, saving and loading projects, and every input check with a plain-English message |
| Timeline | `engine/timeline.py` | **When** things happen: 40 quarter dates, Indian financial years, each product's launch / sales / construction quarters, links between products, project phases |
| Curves | `engine/curves.py` | **How much per quarter**: Upfront, Even, Front-loaded, Back-loaded and S-curve shapes, each always totalling exactly 100% |
| Collections | `engine/collections.py` | Bookings turned into cash: booking-linked and construction-linked payment-plan milestones, catch-up payments by late buyers, the landowner's revenue share |
| Costs | `engine/costs.py` | All 21 cost heads plus land, stamp duty, brokerage, BAR / premium FAR, AIF interest and the initial investment |
| Cash flow | `engine/cashflow.py` | Outflows by cost head, landowner advance and recovery, project and developer cash flow, P&L, IRR, NPV, peak investment, payback and 18 key metrics |
| Funding | `engine/funding.py` | RERA escrow account, construction loan waterfall, equity cash flow and finance cost (Excel FUNDING sheet) |
| Memo | `engine/memo.py` | The one-page A4 PDF investment memo |
| Report | `engine/report.py` | KPI cards and the auto-written takeaways |
| Stress | `engine/stress.py` | Levers, scenario comparison, sensitivities, heat maps, headroom, Monte Carlo |
| Export | `engine/export.py` | The Excel report (plus a Funding sheet when funding is on), and reopening a report as a project |

### A few rules worth knowing

- **Start on any date.** Type the real start date (e.g. the deal signing date). Q1 is the calendar quarter it falls in, so 15-Aug-2026 gives Q1 = Jul–Sep 2026 and Q2 = Oct–Dec 2026. Quarters therefore always line up with financial-year reporting, and Excel and the app use the same rule.
- **Payment plans with any trigger.** Each milestone uses one of 9 trigger types: *Booking + days / months / quarters* (due that long after each buyer's booking; days and months round to the nearest quarter), *Launch / Construction start / Construction end + quarters*, *Construction % complete* (due in the quarter the product's cumulative construction crosses the %), *Fixed quarter* and *Fixed date*. Buyers who book after a milestone has fallen due pay it as a catch-up shortly after booking.
- **Landowner (JV) payments.** The advance is paid first. The landowner then receives nothing more until his share of collections exceeds the advance, so the advance is recovered automatically.
- **No double counting.** Items paid early as part of the initial investment (stamp duty, brokerage, legal, part of BAR) are taken out of their cost head's normal spending curve.
- **RERA escrow (optional).** Up to the last construction quarter, the escrow % of every collection goes into a separate account that can only pay land and construction costs; the balance is released when construction ends.
- **Construction loan (optional).** Drawn only when cash is short (inside the draw window, up to the sanction). Interest is charged each quarter on the opening balance (annual rate ÷ 4); the fee is paid at the first drawdown; the sweep % of surplus cash repays early and the whole balance is repaid by the "repay by" quarter. Interest and fees are deducted before tax.
- **Two views of returns.** The verdict and benchmarks use the developer's cash before funding (the usual way to judge a deal); the Funding step shows the IRR and peak cash on the developer's own money after escrow and the loan.
- **IRR** is calculated on quarterly cash flows and annualised as (1 + quarterly IRR) to the power 4, minus 1.

---

## How it was verified

The Python engine was built to reproduce the Excel model exactly, then protected with an automated test suite.

- **Matches the Excel model** to about 0.0000000000001 in every quarter of every row: product timing, curves, collections, all 21 cost amounts, every cash-flow row, the P&L, all 18 key metrics and the full Excel stress sheet.
- **Two independent methods for collections** (fast formula vs following every group of buyers quarter by quarter) agree in 8 different situations.
- **Accounting identities hold in 54 combinations** of scenario, deal type, project type and catch-up rule: developer cash equals EBITDA, every cost is paid exactly once, the landowner receives exactly his share.
- **The new payment-plan triggers match Excel exactly**: a villa plan using every new trigger type (`data/Excel_CLP_Trigger_Check.xlsx`) gives identical collections, cash flow and P&L in Python and Excel.
- **Funding matches Excel exactly**: with 70% escrow and a ₹60 Cr loan (`data/Excel_Funding_Check.xlsx`), every escrow, loan and equity row, the P&L with finance cost and the equity IRR, NPV and peak equity are identical in Python and Excel.
- **The blank template is truly blank**: every input starts at 0 / empty, the model runs without errors, and typing the sample's inputs into it reproduces the sample's results exactly.
- **194 automated tests** run in about 20 seconds.

Run them yourself:

```
pip install -r requirements.txt pytest
python -m pytest tests -q
```

---

## Run it yourself

**Option 1: just use the live app** (link at the top).

**Option 2: on your computer**

```
pip install -r requirements.txt
streamlit run app.py
```

**Option 3: in Google Colab, no installation.** The notebooks in the `notebooks` folder show how each part of the engine was first built, step by step (Steps 1 to 9). They document the original build; the current code lives in `engine/` and the app files.

---

## Repository layout

```
app.py              the Streamlit app (start page, input screens, sidebar, navigation)
ui.py               design system: theme CSS, animated numbers, live scoreboard, KPI cards, verdict, chart theme
dashboard.py        dashboard screen and charts
stress_view.py      stress testing and Monte Carlo screen
funding_view.py     funding step charts and result tiles
limits_view.py      deal limits: maximum land price / landowner share solver
compare_view.py     compare deals side by side
engine/             the calculation engine (no screens, fully testable)
tests/              194 automated tests
assets/fonts/       DejaVu Sans (draws the ₹ sign in the PDF memo)
data/               sample project file and the Excel files used by the comparison tests
docs/               the Excel template (all inputs 0), the filled sample, the user guide and a sample report
notebooks/          step-by-step build notebooks for Google Colab (Steps 1 to 9)
images/             charts used in this README
```

---

## Limitations

- Sample project with illustrative inputs; all regulatory and tax rates must be confirmed for a real deal.
- The model horizon is 40 quarters (10 years).
- Post-tax IRR is indicative: tax is spread in line with collections rather than by revenue-recognition rules.
- No price escalation over time.
- Funding is one construction-loan facility with quarterly interest; the RERA escrow is modelled at project level (the landowner's JV share is paid from free cash).

---

## Tech stack

Python (pandas, NumPy) · Streamlit · Plotly · openpyxl · pytest · Excel · Google Colab · Streamlit Community Cloud

## Author

**Aditya Kumar Tiwari**
[LinkedIn](https://www.linkedin.com/in/aditya-tiwari-3a947a25b) · [GitHub](https://github.com/aditya28-tech)

Feedback is very welcome, especially from people working in real estate development, feasibility or finance.
