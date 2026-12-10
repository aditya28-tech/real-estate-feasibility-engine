"""
engine/memo.py  -  STEP 7c: a one-page A4 investment memo (PDF) for management.

Verdict, the headline numbers, funding (if switched on), the developer's cash curve, the land limit at the hurdle,
benchmarks and the key takeaways – all from the live model. Built with reportlab (pure Python); the DejaVu Sans font is
bundled in assets/fonts because the standard PDF fonts cannot draw the rupee sign.
"""
from __future__ import annotations

import io
import os
from datetime import date

import numpy as np
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.pdfgen import canvas

from .report import takeaways

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
INK, NAVY, TEAL, CORAL, SLATE, MUTED, LINE = (HexColor(c) for c in
                                               ("#0B1324", "#16264A", "#0D8B7D", "#F97316", "#475569", "#64748B", "#E4E9F1"))
SOFT = HexColor("#F3F6FA")
STATUS = {"go": ("#0E7A3E", "#E3F5EA"), "review": ("#A16207", "#FDF3DC"), "nogo": ("#B42318", "#FDE8E8"), "empty": ("#334155", "#EEF2F7")}


def _fonts():
    """Register DejaVu Sans (has ₹). Falls back to Helvetica + 'Rs' if the font files are missing."""
    try:
        pdfmetrics.getFont("Memo")
        return "Memo", "Memo-Bold", "₹"
    except KeyError:
        pass
    try:
        pdfmetrics.registerFont(TTFont("Memo", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("Memo-Bold", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))
        return "Memo", "Memo-Bold", "₹"
    except Exception:
        return "Helvetica", "Helvetica-Bold", "Rs "


def build_memo_pdf(project, res, verdict: tuple, limit: dict | None = None) -> bytes:
    """verdict = (code, label, reason) from ui.verdict; limit = {'text': ...} from the deal-limit solver (optional)."""
    R, B, RS = _fonts()
    cr_ = lambda v, d=1: f"{RS}{v:,.{d}f} Cr".replace("₹-", "-₹")
    pc = lambda v, d=1: "n/a" if v is None else f"{v:.{d}%}"
    info, cf, m, pnl = project.info, res["cashflow"], res["cashflow"].metrics, res["cashflow"].pnl
    bm, fd = project.finance.benchmarks, res["cashflow"].funding
    W, H = A4
    M = 36                                         # page margin
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Investment memo – {info.name or 'Untitled project'}")
    c.setAuthor("Real Estate Feasibility Engine")

    def text(x, y, s, size=9, font=R, color=INK, anchor="l"):
        c.setFont(font, size); c.setFillColor(color)
        {"l": c.drawString, "r": c.drawRightString, "c": c.drawCentredString}[anchor](x, y, s)

    def fit(s, width, size, font):
        """Shorten a note so it fits its tile."""
        while s and pdfmetrics.stringWidth(s, font, size) > width:
            s = s[:-2].rstrip(" ·") + "…"
        return s

    def para(x, y_top, w, html, size=8.6, color=SLATE, lead=1.35):
        p = Paragraph(html.replace("₹", RS), ParagraphStyle("p", fontName=R, fontSize=size, leading=size * lead, textColor=color))
        _, h = p.wrap(w, 400)
        p.drawOn(c, x, y_top - h)
        return h

    # ---------- header band
    c.setFillColor(NAVY); c.rect(0, H - 96, W, 96, stroke=0, fill=1)
    c.setFillColor(HexColor("#14B8A6")); c.rect(0, H - 99, W, 3, stroke=0, fill=1)
    text(M, H - 30, "INVESTMENT MEMO · FEASIBILITY", 8, B, HexColor("#5EEAD4"))
    text(M, H - 56, (info.name or "Untitled project")[:48], 21, B, white)
    sub = " · ".join(x for x in (info.location, info.project_type, f"{info.deal_type} deal" if info.deal_type else "",
                                 f"start {info.start_date:%d %b %Y}" if info.start_date else "") if x)
    text(M, H - 76, sub, 9, R, HexColor("#CBD5E1"))
    text(W - M, H - 30, f"{date.today():%d %b %Y}", 8.5, R, HexColor("#CBD5E1"), "r")
    text(W - M, H - 76, "All figures ₹ Crore unless stated · indicative".replace("₹", RS), 7.5, R, HexColor("#94A3B8"), "r")

    # ---------- verdict
    code, label, reason = verdict
    fg, bg = (HexColor(x) for x in STATUS.get(code, STATUS["empty"]))
    y = H - 118
    c.setFillColor(bg); c.roundRect(M, y - 48, W - 2 * M, 48, 8, stroke=0, fill=1)
    c.setFillColor(fg); c.roundRect(M, y - 48, 5, 48, 2, stroke=0, fill=1)
    text(M + 16, y - 19, "VERDICT", 7, B, MUTED)
    text(M + 16, y - 38, label, 15, B, fg)
    para(M + 175, y - 9, W - 2 * M - 190, reason, 8.8, INK)

    # ---------- KPI tiles (2 rows x 4)
    tiles = [
        ("GDV", cr_(pnl["revenue"], 0), "total revenue"),
        ("EBITDA", cr_(pnl["ebitda"]), f"{pc(pnl['ebitda_margin'])} margin · target {bm['ebitda_margin']:.0%}"),
        ("PAT", cr_(pnl["pat"]), f"{pc(pnl['pat_margin'])} margin" + (f" · net of {cr_(pnl['finance_cost'])} interest" if pnl["finance_cost"] else "")),
        ("Developer IRR", pc(m["developer_irr"]), f"hurdle {bm['developer_irr']:.0%} · post-tax {pc(m['developer_irr_post_tax'], 0)}"),
        ("Developer NPV", cr_(m["developer_npv"]), f"at {project.finance.cost_of_equity:.0%} cost of equity"),
        ("Peak investment", cr_(m["peak_investment"]), f"in Q{m['peak_quarter']}" if m["peak_quarter"] else "never negative"),
        ("Payback", f"Q{m['payback_q']}" if m["payback_q"] else "never", f"{m['payback_date']:%b %Y}" if m["payback_date"] else ""),
        ("Equity multiple", f"{m['equity_multiple']:.2f}x", f"target {bm['equity_multiple']:.1f}x"),
    ]
    y = H - 184
    tw, th, gap = (W - 2 * M - 3 * 8) / 4, 50, 8
    for i, (lab, val, note) in enumerate(tiles):
        x, yy = M + (i % 4) * (tw + gap), y - (i // 4) * (th + gap)
        c.setFillColor(white); c.setStrokeColor(LINE); c.roundRect(x, yy - th, tw, th, 6, stroke=1, fill=1)
        text(x + 9, yy - 13, lab.upper(), 6.6, B, MUTED)
        text(x + 9, yy - 31, val.replace("₹", RS), 13.5, B, INK)
        text(x + 9, yy - 43, fit(note.replace("₹", RS), tw - 16, 6.6, R), 6.6, R, MUTED)
    y -= 2 * th + gap + 10

    # ---------- funding strip
    if fd.on:
        c.setFillColor(SOFT); c.roundRect(M, y - 34, W - 2 * M, 34, 6, stroke=0, fill=1)
        text(M + 10, y - 14, "FUNDING", 6.8, B, TEAL)
        f = project.funding
        parts = []
        if f.escrow_pct:
            parts.append(f"RERA escrow {f.escrow_pct:.0%} (peak {cr_(m['escrow_peak'])}, released Q{fd.lock_q})")
        if f.loan_amount:
            parts.append(f"loan {cr_(f.loan_amount)} @ {f.interest_rate:.1%} (max {cr_(m['loan_max_balance'])}, cost {cr_(m['finance_cost'])})")
        text(M + 10, y - 27, " · ".join(parts).replace("₹", RS)[:120], 7.6, R, INK)
        text(W - M - 10, y - 14, f"IRR on developer's money {pc(m['equity_irr'])}", 8.4, B, INK, "r")
        text(W - M - 10, y - 27, f"peak equity {cr_(m['peak_equity'])}".replace("₹", RS), 7.6, R, SLATE, "r")
        y -= 46

    # ---------- chart: quarterly developer cash (bars) + cumulative (line)
    n = max(res["timeline"].last_q, 2)
    flows = (fd.equity_cf if fd.on else cf.developer_cf)[:n]
    cum = np.cumsum(flows)
    ch_h, ch_w = 170, W - 2 * M
    text(M, y - 10, ("Developer's money after escrow & loan" if fd.on else "Developer cash flow") +
         " – quarterly (bars) and cumulative (line)", 9.5, B, INK)
    top, bot = y - 22, y - 22 - ch_h
    lo, hi = min(0.0, cum.min(), flows.min()), max(0.0, cum.max(), flows.max())
    raw = (hi - lo) / 4 or 1.0                                     # tidy axis: steps of 1, 2, 2.5 or 5 x 10^k
    mag = 10 ** np.floor(np.log10(raw))
    stp = next(k * mag for k in (1, 2, 2.5, 5, 10) if k * mag >= raw)
    lo, hi = np.floor(lo / stp) * stp, np.ceil(hi / stp) * stp
    span = (hi - lo) or 1.0
    Y = lambda v: bot + (v - lo) / span * ch_h
    X0, step = M + 34, (ch_w - 40) / n
    c.setStrokeColor(LINE); c.setLineWidth(0.6)
    for k in range(int(round(span / stp)) + 1):                   # grid + axis labels
        v = lo + stp * k
        c.line(X0, Y(v), M + ch_w, Y(v))
        text(X0 - 4, Y(v) - 2.5, f"{v:,.0f}", 6.2, R, MUTED, "r")
    c.setStrokeColor(HexColor("#94A3B8")); c.setLineWidth(0.8); c.line(X0, Y(0), M + ch_w, Y(0))
    for i, v in enumerate(flows):
        c.setFillColor(HexColor("#14B8A6") if v >= 0 else HexColor("#E5484D"))
        x = X0 + i * step + step * 0.18
        c.rect(x, min(Y(0), Y(v)), step * 0.64, abs(Y(v) - Y(0)), stroke=0, fill=1)
    c.setStrokeColor(NAVY); c.setLineWidth(1.8)
    pts = [(X0 + (i + 0.5) * step, Y(v)) for i, v in enumerate(cum)]
    pth = c.beginPath(); pth.moveTo(*pts[0])
    for p in pts[1:]:
        pth.lineTo(*p)
    c.drawPath(pth, stroke=1, fill=0)
    k = int(np.argmin(cum))
    if cum[k] < 0:
        c.setFillColor(CORAL); c.circle(*pts[k], 2.6, stroke=0, fill=1)
        lab = f"peak {cr_(-cum[k])} (Q{k + 1})".replace("₹", RS)
        right = pts[k][0] > M + ch_w * 0.7
        text(pts[k][0] + (-5 if right else 5), pts[k][1] + 5, lab, 7, B, CORAL, "r" if right else "l")
    for i in range(0, n, max(1, n // 10)):
        text(X0 + (i + 0.5) * step, bot - 9, f"Q{i + 1}", 6.2, R, MUTED, "c")
    y = bot - 24

    # ---------- two columns: benchmarks (left) and takeaways (right)
    colw = (W - 2 * M - 16) / 2
    text(M, y, "Against your benchmarks", 9.5, B, INK)
    rows = [("Developer IRR", m["developer_irr"], bm["developer_irr"], "%"), ("Project IRR", m["project_irr"], bm["project_irr"], "%"),
            ("EBITDA margin", pnl["ebitda_margin"], bm["ebitda_margin"], "%"), ("PAT margin", pnl["pat_margin"], bm["pat_margin"], "%"),
            ("ROCE", m["roce"], bm["roce"], "%"), ("CAGR", m["cagr"], bm["cagr"], "%"),
            ("Equity multiple", m["equity_multiple"], bm["equity_multiple"], "x")]
    yy = y - 8
    for i, (lab, v, t, u) in enumerate(rows):
        yy -= 15
        if i % 2 == 0:
            c.setFillColor(SOFT); c.rect(M, yy - 4, colw, 15, stroke=0, fill=1)
        ok = v is not None and v > t
        f_ = (lambda z: pc(z)) if u == "%" else (lambda z: "n/a" if z is None else f"{z:.2f}x")
        text(M + 6, yy, lab, 7.8, R, INK)
        text(M + colw * 0.58, yy, f_(v), 7.8, B, INK, "r")
        text(M + colw * 0.78, yy, f"target {f_(t)}", 7, R, MUTED, "r")
        text(M + colw - 6, yy, "beats" if ok else "below", 7, B, HexColor("#0E7A3E") if ok else HexColor("#B42318"), "r")
    if limit and limit.get("text"):
        yy -= 22
        c.setFillColor(HexColor("#E6FAF6")); c.roundRect(M, yy - 22, colw, 34, 5, stroke=0, fill=1)
        text(M + 8, yy + 2, "LAND LIMIT AT THE HURDLE", 6.6, B, TEAL)
        para(M + 8, yy - 3, colw - 16, limit["text"], 7.6, INK)

    x2 = M + colw + 16
    text(x2, y, "Key takeaways", 9.5, B, INK)
    yy = y - 10
    for i, t in enumerate(takeaways(project, res)[:4], 1):
        h = para(x2 + 14, yy, colw - 14, t.replace("&", "&amp;"), 7.8, SLATE, 1.32)
        text(x2, yy - 8, f"{i:02d}", 7, B, TEAL)
        yy -= h + 6
        if yy < 70:
            break

    # ---------- footer
    c.setStrokeColor(LINE); c.line(M, 46, W - M, 46)
    text(M, 34, "Generated by the Real Estate Feasibility Engine · indicative – verify tax, approvals and funding terms "
                "before decisions.", 6.6, R, MUTED)
    text(M, 23, "Change the plan, not the spreadsheet.", 6.6, B, TEAL)
    c.showPage(); c.save()
    return buf.getvalue()
