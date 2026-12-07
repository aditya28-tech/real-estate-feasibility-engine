"""
engine/collections.py  -  STEP 3: the COLLECTIONS engine (Python version of the Excel COLLECTIONS sheet).

Bookings  ->  payment-plan (CLP) milestones  ->  cash actually received.

Rules (same as Excel):
  * Bookings in quarter t = product revenue x sales % in t.
  * BOOKING-LINKED milestones (Booking + days / months / quarters): every buyer pays it k quarters after
    booking. Days and months are turned into quarters and rounded (bookings assumed mid-quarter):
    k = round(days / 91.3125), k = round(months / 3).
  * TIME-FIXED milestones fall due in one quarter Q for the whole product:
        Launch / Construction start / Construction end + n  ->  that event's quarter + n
        Construction % complete x  ->  first quarter in which cumulative construction reaches x (never before start)
        Fixed quarter (Q no.)      ->  that quarter
        Fixed date                 ->  the quarter that contains the date
    - buyers who booked early enough pay it in quarter Q;
    - later buyers have missed it, so they pay it as a CATCH-UP, `catch_up_lag` quarters after booking.
    Formula for quarter t:  t < Q -> 0 ;  t = Q -> pct x (all bookings up to t - lag) ;  t > Q -> pct x bookings(t - lag)
  * JV: the landowner gets his revenue share of every rupee collected.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import math
from datetime import date

import numpy as np

from .inputs import Project, HORIZON_Q, DAYS_PER_QUARTER, BOOKING_TRIGGERS
from .timeline import Timeline
from .curves import Curves

TOL = 1e-9


@dataclass
class MilestoneDue:
    product: str
    plan: str
    name: str
    trigger: str
    value: float
    pct: float
    due_q: int | None          # time-fixed: quarter it falls due (None for booking-linked)
    text: str                  # plain English
    lag: int | None = None     # booking-linked: quarters after booking


@dataclass
class Collections:
    bookings: dict = field(default_factory=dict)          # product -> 40 values (Rs Cr)
    booking_linked: dict = field(default_factory=dict)    # product -> cash from booking-linked milestones
    construction_linked: dict = field(default_factory=dict)
    collections: dict = field(default_factory=dict)       # product -> total cash received per quarter
    receivables: dict = field(default_factory=dict)       # product -> booked but not yet paid (cumulative)
    schedule: list = field(default_factory=list)          # list of MilestoneDue
    total: np.ndarray = None
    landowner: np.ndarray = None
    developer: np.ndarray = None
    profile: np.ndarray = None                            # share of total collections per quarter
    checks: list = field(default_factory=list)


def _shift(arr: np.ndarray, k: int) -> np.ndarray:
    """Value of arr k quarters earlier (zeros before Q1)."""
    out = np.zeros_like(arr)
    if k == 0:
        return arr.copy()
    if k < len(arr):
        out[k:] = arr[:-k]
    return out


def trigger_quarter(cons_cum: np.ndarray, x: float, cons_start: int) -> int:
    """First quarter in which cumulative construction >= x (never before construction starts)."""
    q = int(np.sum(cons_cum < x - TOL)) + 1
    return max(q, cons_start)


def _round_half_up(x: float) -> int:
    """Excel ROUND(x, 0) for x >= 0 (Python's round() would round 0.5 to the even number)."""
    return int(math.floor(x + 0.5))


def booking_lag(m) -> int | None:
    """Quarters after booking for a booking-linked milestone (None for time-fixed ones)."""
    if m.trigger == "Booking + quarters": return int(m.value)
    if m.trigger == "Booking + months":   return _round_half_up(m.value / 3)
    if m.trigger == "Booking + days":     return _round_half_up(m.value / DAYS_PER_QUARTER)
    return None


def due_quarter(m, t, cons_cum: np.ndarray, start: date) -> int | None:
    """Quarter in which a time-fixed milestone falls due for a product with timing t (exact Excel rules)."""
    tr, v = m.trigger, m.value
    if tr == "Construction % complete":       return trigger_quarter(cons_cum, v, t.cons_start)
    if tr == "Construction start + quarters": return max(1, t.cons_start + int(v))
    if tr == "Construction end + quarters":   return max(1, t.cons_end + int(v))
    if tr == "Launch + quarters":             return max(1, t.launch + int(v))
    if tr == "Fixed quarter (Q no.)":         return max(1, int(v))
    if tr == "Fixed date":
        d = date.fromisoformat(str(m.due_date))
        return max(1, 1 + math.ceil(((d.year - start.year) * 12 + d.month - start.month) / 3))
    return None


def milestone_text(m, lag, Q) -> str:
    if lag is not None:
        base = "in the booking quarter" if lag == 0 else f"{lag} qtr(s) after booking"
        unit = {"Booking + days": f" ({m.value:g} days)", "Booking + months": f" ({m.value:g} months)"}.get(m.trigger, "")
        return base + unit
    if Q is None: return "CHECK the trigger value"
    if Q > HORIZON_Q: return "NOT REACHED in model"
    extra = {"Construction % complete": f" (construction {m.value:.0%})",
             "Fixed date": f" ({date.fromisoformat(str(m.due_date)):%d-%b-%Y})" if m.trigger == "Fixed date" else ""}.get(m.trigger, "")
    return f"due in Q{Q}{extra}"


def build_collections(project: Project, tl: Timeline, cv: Curves) -> Collections:
    co = Collections()
    lag = project.catch_up_lag
    qs = np.arange(1, HORIZON_Q + 1)

    for p in project.active_products():
        t = tl.products[p.name]
        B = cv.revenue[p.name] * cv.sales_pct[p.name]                  # bookings
        CB = np.cumsum(B)                                              # cumulative bookings
        B_lag, CB_lag = _shift(B, lag), _shift(CB, lag)
        book, cons = np.zeros(HORIZON_Q), np.zeros(HORIZON_Q)
        plan = project.plan(p.clp_plan)
        start = tl.end_dates[0]
        for m in (plan.milestones if plan else []):
            if not m.pct:
                continue
            lag_m = booking_lag(m) if m.trigger in BOOKING_TRIGGERS else None
            try:
                Q = None if lag_m is not None else due_quarter(m, t, cv.cons_cum[p.name], start)
            except (ValueError, TypeError):
                Q = None
            if lag_m is not None:
                book += m.pct * _shift(B, lag_m) if lag_m < HORIZON_Q else 0.0
            elif Q is not None:
                cons += m.pct * np.where(qs < Q, 0.0, np.where(qs == Q, CB_lag, B_lag))
            co.schedule.append(MilestoneDue(p.name, plan.name, m.name, m.trigger, m.value, m.pct, Q,
                                            milestone_text(m, lag_m, Q), lag_m))
            if lag_m is None and (Q is None or Q > HORIZON_Q):
                co.checks.append(f"[Collections] '{p.name}': milestone '{m.name}' never falls due inside the model.")
        co.bookings[p.name] = B
        co.booking_linked[p.name] = book
        co.construction_linked[p.name] = cons
        co.collections[p.name] = book + cons
        co.receivables[p.name] = CB - np.cumsum(book + cons)

        rev = cv.revenue[p.name]                                       # product checks
        if abs(B.sum() - rev) > 1e-6 or abs((book + cons).sum() - rev) > 1e-6:
            co.checks.append(f"[Collections] '{p.name}': bookings {B.sum():.4f} / collections {(book + cons).sum():.4f} "
                             f"do not both equal revenue {rev:.4f} (cash lost beyond the horizon or plan not 100%).")
        if co.receivables[p.name].min() < -1e-6:
            co.checks.append(f"[Collections] '{p.name}': cash collected before it was booked.")

    co.total = sum(co.collections.values()) if co.collections else np.zeros(HORIZON_Q)
    lo_share = project.land.lo_share if project.info.deal_type == "JV" else 0.0
    co.landowner = co.total * lo_share
    co.developer = co.total - co.landowner
    tot = co.total.sum()
    co.profile = co.total / tot if tot > 0 else np.zeros(HORIZON_Q)

    # complete every cost head that follows collections (e.g. the JV landowner share)
    for c in project.costs:
        if cv.cost_pct.get(c.key) is None:
            cv.cost_pct[c.key] = co.profile.copy() if c.applicable else np.zeros(HORIZON_Q)

    if abs(tot - sum(cv.revenue.values())) > 1e-6:
        co.checks.append("[Collections] total collections do not equal total revenue.")
    return co


def verify_by_cohorts(project: Project, tl: Timeline, cv: Curves, co: Collections) -> float:
    """Independent second method: follow every booking quarter (cohort) of buyers one by one.
    Returns the largest difference against the fast engine above (should be ~0)."""
    lag, worst = project.catch_up_lag, 0.0
    for p in project.active_products():
        t = tl.products[p.name]
        cash = np.zeros(HORIZON_Q + 200)
        for b in range(1, HORIZON_Q + 1):
            booked = cv.revenue[p.name] * cv.sales_pct[p.name][b - 1]
            if booked == 0:
                continue
            for m in project.plan(p.clp_plan).milestones:
                k = booking_lag(m)
                due = b + k if k is not None else max(due_quarter(m, t, cv.cons_cum[p.name], tl.end_dates[0]), b + lag)
                cash[due] += booked * m.pct
        worst = max(worst, float(np.abs(cash[1:HORIZON_Q + 1] - co.collections[p.name]).max()))
    return worst
