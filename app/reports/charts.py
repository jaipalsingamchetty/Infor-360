"""Dependency-free SVG charts (bar, hbar, donut, radar) for the HTML report.

The web UI draws the same chart specs in JavaScript (app/static/app.js) so the screen and report match.
"""
from __future__ import annotations

import math
from html import escape

PALETTE = ["#2563eb", "#0d9488", "#d97706", "#7c3aed", "#db2777", "#65a30d", "#0891b2", "#dc2626", "#4b5563", "#ca8a04"]
INK, MUTED, GRID = "#1f2937", "#6b7280", "#e5e7eb"


def _n(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def bar(labels, values, w=560, h=260) -> str:
    vals = [_n(v) for v in values]
    mx = max(vals + [1])
    pad_l, pad_b = 40, 60
    bw = (w - pad_l - 10) / max(1, len(vals))
    out = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    for i in range(5):
        y = 10 + (h - pad_b - 10) * i / 4
        out.append(f'<line x1="{pad_l}" x2="{w - 5}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{pad_l - 4}" y="{y + 4:.1f}" font-size="10" text-anchor="end" fill="{MUTED}">{mx * (4 - i) / 4:,.0f}</text>')
    for i, (lb, v) in enumerate(zip(labels, vals)):
        bh = (h - pad_b - 10) * v / mx
        x = pad_l + i * bw + bw * 0.15
        out.append(f'<rect x="{x:.1f}" y="{h - pad_b - bh:.1f}" width="{bw * 0.7:.1f}" height="{bh:.1f}" rx="3" fill="{PALETTE[0]}">'
                   f'<title>{escape(str(lb))}: {v:,.1f}</title></rect>')
        out.append(f'<text x="{x + bw * 0.35:.1f}" y="{h - pad_b + 12}" font-size="10" fill="{INK}" text-anchor="end" '
                   f'transform="rotate(-35 {x + bw * 0.35:.1f} {h - pad_b + 12})">{escape(str(lb))[:22]}</text>')
    out.append("</svg>")
    return "".join(out)


def hbar(labels, values, w=560) -> str:
    vals = [_n(v) for v in values]
    mx = max(vals + [1])
    rh, pad_l = 22, 190
    h = 10 + rh * len(vals)
    out = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    for i, (lb, v) in enumerate(zip(labels, vals)):
        y = 5 + i * rh
        bw = (w - pad_l - 60) * v / mx
        out.append(f'<text x="{pad_l - 6}" y="{y + 14}" font-size="11" text-anchor="end" fill="{INK}">{escape(str(lb))[:30]}</text>')
        out.append(f'<rect x="{pad_l}" y="{y + 3}" width="{max(1, bw):.1f}" height="{rh - 8}" rx="3" fill="{PALETTE[1]}"><title>{escape(str(lb))}: {v:,.1f}</title></rect>')
        out.append(f'<text x="{pad_l + bw + 5:.1f}" y="{y + 14}" font-size="10" fill="{MUTED}">{v:,.1f}</text>')
    out.append("</svg>")
    return "".join(out)


def donut(labels, values, w=420, h=220) -> str:
    vals = [max(0.0, _n(v)) for v in values]
    tot = sum(vals) or 1
    cx, cy, r, ri = 110, h / 2, 90, 52
    out = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']
    a0 = -math.pi / 2
    for i, v in enumerate(vals):
        if v <= 0:
            continue
        a1 = a0 + 2 * math.pi * v / tot
        large = 1 if a1 - a0 > math.pi else 0
        if v >= tot:
            a1 -= 1e-4
        p = [(cx + r * math.cos(a0), cy + r * math.sin(a0)), (cx + r * math.cos(a1), cy + r * math.sin(a1)),
             (cx + ri * math.cos(a1), cy + ri * math.sin(a1)), (cx + ri * math.cos(a0), cy + ri * math.sin(a0))]
        d = (f"M{p[0][0]:.1f},{p[0][1]:.1f} A{r},{r} 0 {large} 1 {p[1][0]:.1f},{p[1][1]:.1f} L{p[2][0]:.1f},{p[2][1]:.1f} "
             f"A{ri},{ri} 0 {large} 0 {p[3][0]:.1f},{p[3][1]:.1f} Z")
        out.append(f'<path d="{d}" fill="{PALETTE[i % len(PALETTE)]}"><title>{escape(str(labels[i]))}: {v:,.0f}</title></path>')
        a0 = a1
    out.append(f'<text x="{cx}" y="{cy + 5}" font-size="16" font-weight="600" text-anchor="middle" fill="{INK}">{tot:,.0f}</text>')
    for i, (lb, v) in enumerate(zip(labels, vals)):
        y = 20 + i * 18
        out.append(f'<rect x="230" y="{y - 10}" width="11" height="11" rx="2" fill="{PALETTE[i % len(PALETTE)]}"/>')
        out.append(f'<text x="246" y="{y}" font-size="11" fill="{INK}">{escape(str(lb))[:26]} ({v:,.0f})</text>')
    out.append("</svg>")
    return "".join(out)


def radar(labels, values, w=620, h=360) -> str:
    vals = [_n(v) for v in values]
    n = max(3, len(vals))
    cx, cy, r = w / 2, h / 2 + 5, min(w, h) / 2 - 50
    out = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img">']

    def pt(i, f):
        a = -math.pi / 2 + 2 * math.pi * i / n
        return cx + r * f * math.cos(a), cy + r * f * math.sin(a)
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{pt(i, ring)[0]:.1f},{pt(i, ring)[1]:.1f}" for i in range(n))
        out.append(f'<polygon points="{pts}" fill="none" stroke="{GRID}"/>')
    for i, lb in enumerate(labels):
        x, y = pt(i, 1.0)
        lx, ly = pt(i, 1.18)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{GRID}"/>')
        anchor = "middle" if abs(lx - cx) < 10 else ("start" if lx > cx else "end")
        out.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" font-size="11" text-anchor="{anchor}" fill="{INK}">{escape(str(lb))} ({vals[i]:.0f})</text>')
    pts = " ".join(f"{pt(i, v / 100)[0]:.1f},{pt(i, v / 100)[1]:.1f}" for i, v in enumerate(vals))
    out.append(f'<polygon points="{pts}" fill="{PALETTE[0]}" fill-opacity="0.25" stroke="{PALETTE[0]}" stroke-width="2"/>')
    out.append("</svg>")
    return "".join(out)


def render(spec: dict) -> str:
    fn = {"bar": bar, "hbar": hbar, "donut": donut, "radar": radar}.get(spec.get("type"), bar)
    if not spec.get("labels"):
        return ""
    return fn(spec["labels"], spec["values"])
