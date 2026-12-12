"""6. Integration landscape."""
from __future__ import annotations

from collections import Counter

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct

MODERN = {"ION BOD", "ION API", "MEC", "API", "EDI", "Web service"}
LEGACY = {"DB link", "File", "ODBC", "Database"}


def complexity(i: dict) -> str:
    if i["technology"] in LEGACY or i["direction"] == "Bi-directional":
        return "High"
    if i["messages_30d"] > 50_000:
        return "Medium"
    return "Low"


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("integration")
    intf = ctx.rows("interfaces")
    if not intf:
        ctx.gap_if_empty(r, "interfaces", "interface")
        r.gaps.append("Export the ION connection points / document flows (ION Desk) and MEC partner agreements, or fill interfaces.csv.")
        r.set_score(60, "No evidence")
        r.summary = "No interface inventory was collected."
        return r
    th = ctx.th["interface_error_rate_pct"]
    rows = []
    noisy, legacy, inactive = [], [], []
    for i in intf:
        rate = pct(i["errors_30d"], i["messages_30d"])
        cx = complexity(i)
        rows.append([i["name"], i["technology"], i["direction"], i["partner"], fmt(i["messages_30d"]), fmt(i["errors_30d"]), f"{rate}%", cx, i["status"]])
        if rate > th and i["messages_30d"] > 0:
            noisy.append((i, rate))
        if i["technology"] in LEGACY:
            legacy.append(i)
        if i["status"] != "Active":
            inactive.append(i)
    msgs = sum(i["messages_30d"] for i in intf)
    errs = sum(i["errors_30d"] for i in intf)
    overall = pct(errs, msgs)
    score = 100 - min(35, overall * 6) - min(30, pct(len(legacy), len(intf)) * 0.6) - min(15, len(noisy) * 3) - min(5, len(inactive))
    r.set_score(score)
    r.kpi("Interfaces", len(intf))
    r.kpi("Messages (30 days)", fmt(msgs))
    r.kpi("Error rate", f"{overall}%", tone="bad" if overall > th else "good")
    r.kpi("Point-to-point / legacy", len(legacy), "DB links, files", tone="warn" if legacy else "good")
    r.kpi("Interfaces above error threshold", len(noisy))
    tech = Counter(i["technology"] for i in intf)
    r.chart("Interfaces by technology", "donut", list(tech.keys()), list(tech.values()))
    r.chart("Error rate by interface (%)", "hbar", [i["name"][:40] for i, _ in sorted(noisy, key=lambda x: -x[1])][:12],
            [rt for _, rt in sorted(noisy, key=lambda x: -x[1])][:12])
    r.table("Integration catalogue", ["Interface", "Technology", "Direction", "Partner", "Messages 30d", "Errors 30d", "Error rate", "Complexity", "Status"], rows)
    lines = ["flowchart LR", f'  ERP["{ctx.product.upper()}"]']
    for k, i in enumerate(intf):
        arrow = "-->" if i["direction"] == "Outbound" else "<-->" if i["direction"] == "Bi-directional" else "<--"
        lines.append(f'  P{k}["{i["partner"][:30]}"]')
        lines.append(f'  ERP {arrow}|{i["technology"]}| P{k}')
    r.extra["mermaid"] = "\n".join(lines)
    for i, rate in sorted(noisy, key=lambda x: -x[1])[:8]:
        r.finding("High" if rate > 3 * th else "Medium", f"{i['name']}: {rate}% of messages fail",
                  f"{fmt(i['errors_30d'])} errors out of {fmt(i['messages_30d'])} messages in 30 days.",
                  "Analyse the error BODs / MEC logs, fix the master-data or mapping cause and add monitoring alerts in ION.",
                  category="Reliability", object_ref=i["name"], effort="Medium")
    if legacy:
        r.finding("High" if len(legacy) > 2 else "Medium", f"{len(legacy)} point-to-point or file / database interfaces",
                  "Interfaces: " + ", ".join(i["name"] for i in legacy) + ". Direct database links are not possible in multi-tenant CloudSuite and bypass business logic.",
                  "Re-platform onto ION (BODs or ION API) with ION Desk monitoring.", category="Architecture", effort="Large")
    if inactive:
        r.finding("Low", f"{len(inactive)} interfaces are defined but inactive", ", ".join(i["name"] for i in inactive),
                  "Remove obsolete connection points and document flows.", category="Rationalisation", effort="Quick win")
    r.summary = (f"Integration score {r.score:.0f}/100 ({r.score_label}). {len(intf)} interfaces moving {fmt(msgs)} messages a month "
                 f"with a {overall}% error rate; {len(legacy)} are point-to-point or file/DB based.")
    r.extra.update({"count": len(intf), "legacy": len(legacy), "by_cx": dict(Counter(complexity(i) for i in intf))})
    return r
