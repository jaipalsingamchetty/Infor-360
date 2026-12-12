"""10. CloudSuite and upgrade readiness, with an indicative effort estimate."""
from __future__ import annotations

from collections import Counter

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt
from .customization import enrich
from .integration import LEGACY, complexity as intf_complexity

TARGET = {"ln": "Infor CloudSuite Industrial Enterprise (LN multi-tenant)", "m3": "Infor M3 Cloud Edition (CloudSuite multi-tenant)",
          "csi": "Infor CloudSuite Industrial (multi-tenant)"}
EXT_FRAMEWORK = {"ln": "LN Extensions / Infor OS (Mongoose, ION workflow)", "m3": "XtendM3, H5 scripts, Mashups, ION workflow",
                 "csi": "IDO extensions, AES events, Mongoose forms"}


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("upgrade")
    est = ctx.settings["estimation"]
    cust = enrich(ctx)
    intf = ctx.rows("interfaces")
    dbo = ctx.rows("custom_db_objects")
    reports = ctx.rows("reports")
    health = ctx.results.get("health")
    data = ctx.results.get("data")

    blockers, remediation = [], []
    invasive = [c for c in cust if c["touches_standard"] and not c["disposition"].startswith("Retire")]
    if invasive:
        blockers.append(("Invasive customizations", len(invasive), f"Rebuild with {EXT_FRAMEWORK[ctx.product]} or adopt standard"))
    legacy = [i for i in intf if i["technology"] in LEGACY and i["status"] == "Active"]
    if legacy:
        blockers.append(("Direct database / file interfaces", len(legacy), "Re-platform onto ION BODs or ION API"))
    if dbo:
        blockers.append(("Custom database objects", len(dbo), "No database access in multi-tenant: move to Data Lake / Birst or extension tables"))
    custom_rep = [x for x in reports if x["custom"] and x["runs_90d"] > 0]
    if custom_rep:
        remediation.append(("Custom reports in use", len(custom_rep), "Rebuild in Birst / Document Output Management or retire"))
    unused_rep = [x for x in reports if x["custom"] and x["runs_90d"] == 0]
    if unused_rep:
        remediation.append(("Custom reports unused for 90 days", len(unused_rep), "Retire"))
    if health and health.score is not None and health.score < 50:
        remediation.append(("Release currency", 1, "Technical upgrade path or direct migration with data conversion"))
    dq_fail = [f for f in (data.findings if data else []) if f.category == "Data quality"]
    if dq_fail:
        remediation.append(("Data-quality issues above threshold", len(dq_fail), "Cleanse before conversion"))

    # effort model (person-days)
    pc, pi = est["per_customization"], est["per_interface"]
    keep = [c for c in cust if not c["disposition"].startswith("Retire")]
    cx = Counter(c["complexity"] for c in keep)
    d_cust = sum(pc.get(k, 6) * n for k, n in cx.items())
    icx = Counter(intf_complexity(i) for i in intf if i["status"] == "Active")
    d_int = sum(pi.get(k, 8) * n for k, n in icx.items())
    d_data = est["per_data_object"] * ((data.extra.get("data_objects") if data else 6) + 8)
    d_rep = est["per_report"] * len(custom_rep)
    d_base = est["base_programme_days"]
    sub = d_cust + d_int + d_data + d_rep + d_base
    cont = sub * est["contingency_pct"] / 100
    total = sub + cont
    cost = total * est["day_rate"]

    score = 100
    score -= min(40, len(invasive) / 4)
    score -= min(20, len(legacy) * 4)
    score -= min(15, len(dbo) / 3)
    score -= min(10, len(custom_rep) / 10)
    score -= 0 if not health or health.score is None else max(0, (60 - health.score) / 3)
    r.set_score(score)
    verdict = ("Ready" if score >= 80 else "Ready with remediation" if score >= 60 else "Significant remediation needed" if score >= 40
               else "Not ready: re-implementation recommended")
    r.score_label = verdict
    r.kpi("Readiness verdict", verdict, TARGET[ctx.product], tone="good" if score >= 70 else "warn" if score >= 45 else "bad")
    r.kpi("Blocking items", sum(n for _, n, _ in blockers), tone="bad" if blockers else "good")
    r.kpi("Customizations to rebuild", fmt(len([c for c in keep if c["layer"] == "Modification"])))
    r.kpi("Indicative effort (person-days)", fmt(round(total)))
    r.kpi("Indicative cost", f"{fmt(round(cost / 1000))}k", f"at {fmt(est['day_rate'])} per day, {est['contingency_pct']}% contingency")
    r.table("Blocking items for multi-tenant CloudSuite", ["Item", "Count", "Route"], [list(b) for b in blockers])
    r.table("Remediation items", ["Item", "Count", "Route"], [list(x) for x in remediation])
    r.table("Indicative effort model", ["Workstream", "Basis", "Person-days"],
            [["Customizations (retained)", ", ".join(f"{n} {k}" for k, n in cx.most_common()), round(d_cust)],
             ["Interfaces (active)", ", ".join(f"{n} {k}" for k, n in icx.most_common()), round(d_int)],
             ["Data conversion", f"{(data.extra.get('data_objects') if data else 6) + 8} data objects", round(d_data)],
             ["Reports", f"{len(custom_rep)} custom reports in use", round(d_rep)],
             ["Programme (PMO, testing, training, cut-over)", "base", d_base],
             ["Contingency", f"{est['contingency_pct']}%", round(cont)],
             ["Total", "", round(total)]],
            note="Indicative only. Calibrate the unit rates under Settings > Estimation with your own delivery history.")
    phases = [
        ["0. Mobilise (4-6 weeks)", "Confirm scope, licences and target; fit-to-standard workshops for the most customised processes."],
        ["1. Clean up (2-3 months)", f"Retire {fmt(len([c for c in cust if c['disposition'].startswith('Retire')]))} unused customizations and "
                                     f"{len(unused_rep)} unused reports; fix security quick wins; cleanse master data; archive history."],
        ["2. Re-platform integrations", f"Move {len(legacy)} point-to-point interfaces to ION; set up ION Desk monitoring."],
        ["3. Rebuild extensions", f"Rebuild {len([c for c in keep if c['layer'] == 'Modification'])} invasive modifications with {EXT_FRAMEWORK[ctx.product]}."],
        ["4. Migrate and test", "Data conversion rehearsals, end-to-end and regression testing, user acceptance."],
        ["5. Cut-over and hypercare", "Go-live, hypercare and decommissioning of on-premises components."],
    ]
    r.table("Roadmap", ["Phase", "Scope"], phases)
    r.chart("Effort by workstream (person-days)", "bar", ["Customizations", "Interfaces", "Data", "Reports", "Programme", "Contingency"],
            [round(d_cust), round(d_int), round(d_data), round(d_rep), d_base, round(cont)])
    for name, n, route in blockers:
        r.finding("High" if n > 10 else "Medium", f"Cloud blocker: {n} {name.lower()}", f"{name}: {n}. These cannot move to {TARGET[ctx.product]} as they are.",
                  route + ".", category="CloudSuite readiness", effort="Large")
    r.summary = (f"Readiness {r.score:.0f}/100: {verdict} for {TARGET[ctx.product]}. {sum(n for _, n, _ in blockers)} blocking items; "
                 f"indicative effort {fmt(round(total))} person-days (about {fmt(round(cost / 1000))}k).")
    r.extra.update({"verdict": verdict, "effort_days": round(total), "cost": round(cost), "target": TARGET[ctx.product]})
    return r
