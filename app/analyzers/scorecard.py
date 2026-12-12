"""11. 360 scorecard and roadmap: weighted roll-up of every scored module."""
from __future__ import annotations

from collections import Counter

from ..core.models import MODULE_BY_ID, SEVERITIES, ModuleResult, band
from .common import AnalysisContext


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("scorecard")
    weights = ctx.settings["weights"]
    dims = []
    for mid, w in weights.items():
        res = ctx.results.get(mid)
        if res is None or res.score is None or w <= 0:
            continue
        dims.append((MODULE_BY_ID[mid]["dimension"], mid, res.score, w, res.score_label))
    tw = sum(d[3] for d in dims) or 1
    overall = sum(d[2] * d[3] for d in dims) / tw if dims else 0
    r.set_score(overall)
    allf = [f for m, res in ctx.results.items() if m != "scorecard" for f in res.findings]
    sev = Counter(f.severity for f in allf)
    r.kpi("360 score", f"{overall:.0f}", band(overall), tone="good" if overall >= 75 else "warn" if overall >= 55 else "bad")
    for s in SEVERITIES[:4]:
        r.kpi(f"{s} findings", sev.get(s, 0), tone="bad" if s in ("Critical", "High") and sev.get(s) else "neutral")
    up = ctx.results.get("upgrade")
    if up:
        r.kpi("CloudSuite readiness", up.extra.get("verdict", ""), up.extra.get("target", ""))
    r.chart("360 view", "radar", [d[0] for d in dims], [round(d[2]) for d in dims], series="Score")
    r.table("Dimension scores", ["Dimension", "Score", "Rating", "Weight"], [[d[0], round(d[2]), d[4], d[3]] for d in sorted(dims, key=lambda d: d[2])])
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    risks = sorted([f for f in allf if f.severity in ("Critical", "High")], key=lambda f: rank[f.severity])[:15]
    r.table("Top risks", ["Severity", "Area", "Finding", "Recommendation"],
            [[f.severity, MODULE_BY_ID[f.module]["name"], f.title, f.recommendation] for f in risks])
    qw = [f for f in allf if f.effort == "Quick win" and f.severity in ("Critical", "High", "Medium")]
    r.table("Quick wins (high value, low effort)", ["Severity", "Area", "Action"],
            [[f.severity, MODULE_BY_ID[f.module]["name"], f.recommendation or f.title] for f in sorted(qw, key=lambda f: rank[f.severity])[:15]])
    weakest = sorted(dims, key=lambda d: d[2])[:3]
    r.summary = (f"Overall 360 score {overall:.0f}/100 ({band(overall)}) across {len(dims)} dimensions. "
                 f"{sev.get('Critical', 0)} critical and {sev.get('High', 0)} high findings. "
                 f"Weakest areas: {', '.join(f'{d[0]} ({d[2]:.0f})' for d in weakest)}."
                 + (f" CloudSuite readiness: {up.extra.get('verdict')}." if up else ""))
    r.narrative = [
        f"The {ctx.a.get('client') or 'client'} {ctx.product.upper()} estate scores {overall:.0f} out of 100 on the 360 view.",
        "Strengths: " + ", ".join(f"{d[0]} ({d[2]:.0f})" for d in sorted(dims, key=lambda d: -d[2])[:3]) + ".",
        "Priorities: " + ", ".join(f"{d[0]} ({d[2]:.0f})" for d in weakest) + ". Start with the quick wins, then the "
        "clean-up phase of the roadmap in the CloudSuite & Upgrade Readiness module.",
    ]
    r.extra["dimensions"] = [{"dimension": d[0], "module": d[1], "score": round(d[2], 1), "weight": d[3]} for d in dims]
    return r
