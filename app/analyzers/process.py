"""9. Process utilisation."""
from __future__ import annotations

from collections import defaultdict

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct

PROCESSES = ["Order to Cash", "Procure to Pay", "Plan to Produce", "Record to Report", "Warehouse Management", "Service", "Quality", "Project"]


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("process")
    tx = ctx.rows("transactions")
    if not tx:
        ctx.gap_if_empty(r, "transactions", "transaction volume")
        r.set_score(60, "No evidence")
        r.summary = "No transaction volumes were collected."
        return r
    by = defaultdict(lambda: [0, 0])
    docs = defaultdict(lambda: [0, 0])
    for t in tx:
        by[t["process"]][0] += t["count_12m"]
        by[t["process"]][1] += t["count_prev_12m"]
        docs[(t["process"], t["document"])][0] += t["count_12m"]
        docs[(t["process"], t["document"])][1] += t["count_prev_12m"]
    active = [p for p, (c, _) in by.items() if c > 500]
    declining = [(p, c, pv) for p, (c, pv) in by.items() if pv > 1000 and c < 0.5 * pv]
    cust = ctx.rows("customizations")
    cust_by_proc = defaultdict(int)
    area_map = {"sls": "Order to Cash", "ois": "Order to Cash", "customerorders": "Order to Cash", "invoices": "Order to Cash", "ars": "Order to Cash",
                "pur": "Procure to Pay", "pps": "Procure to Pay", "purchaseorders": "Procure to Pay", "aps": "Procure to Pay", "facp": "Procure to Pay",
                "sfc": "Plan to Produce", "pms": "Plan to Produce", "jobs": "Plan to Produce", "planning": "Plan to Produce", "cprrp": "Plan to Produce",
                "gld": "Record to Report", "gls": "Record to Report", "ledger": "Record to Report", "facr": "Order to Cash",
                "whinh": "Warehouse Management", "mws": "Warehouse Management", "mms": "Warehouse Management", "inventory": "Warehouse Management",
                "shipping": "Warehouse Management", "ssoc": "Service", "service": "Service", "rps": "Service", "cibd": "Plan to Produce",
                "items": "Plan to Produce", "tccom": "Order to Cash", "crs": "Record to Report"}
    for c in cust:
        a = str(c["area"]).lower()
        for k, p in area_map.items():
            if k in a:
                cust_by_proc[p] += 1
                break
    rows = []
    for p in PROCESSES + [x for x in by if x not in PROCESSES]:
        if p not in by:
            continue
        c, pv = by[p]
        trend = f"{pct(c - pv, pv):+}%" if pv else "new"
        intensity = round(1000 * cust_by_proc[p] / c, 2) if c else 0
        rows.append([p, fmt(c), fmt(pv), trend, cust_by_proc[p], intensity, "Active" if p in active else "Low / unused"])
    manual = next((d for d in docs if "manual" in d[1].lower()), None)
    gl = sum(v[0] for k, v in docs.items() if k[0] == "Record to Report")
    manual_share = pct(docs[manual][0], gl) if manual and gl else None
    automation = max(0.0, 100 - manual_share * 10) if manual_share is not None else None
    usage_score = pct(len(active), len(by))
    custom_intensity = sum(cust_by_proc.values()) / max(1, sum(c for c, _ in by.values()) / 1000)
    score = usage_score * 0.6 + (automation if automation is not None else 75) * 0.25 + max(0, 100 - custom_intensity * 20) * 0.15
    r.set_score(score)
    r.kpi("Processes in use", f"{len(active)} / {len(by)}")
    r.kpi("Documents (12 m)", fmt(sum(c for c, _ in by.values())))
    r.kpi("Declining processes", len(declining))
    if automation is not None:
        r.kpi("GL automation", f"{automation:.0f}%", "share of postings not entered as manual journals")
    r.table("Process utilisation", ["Process", "Documents 12 m", "Previous 12 m", "Trend", "Customizations", "Customizations per 1,000 docs", "Status"], rows)
    r.table("Documents", ["Process", "Document", "12 months", "Previous 12 months"],
            [[p, d, fmt(c), fmt(pv)] for (p, d), (c, pv) in sorted(docs.items())])
    r.chart("Documents per process, last 12 months", "hbar", [x[0] for x in rows], [by[x[0]][0] for x in rows])
    for p, c, pv in declining:
        r.finding("Low", f"{p} volume fell {pct(pv - c, pv)}% year on year",
                  f"{fmt(c)} documents in the last 12 months vs {fmt(pv)} before.",
                  "Confirm whether the process moved to another system or is being phased out; adjust scope.", category="Usage", effort="Quick win")
    hot = sorted(((p, cust_by_proc[p], by[p][0]) for p in by if by[p][0]), key=lambda x: -x[1] / max(1, x[2]))
    if hot and hot[0][1] > 20:
        p, k, c = hot[0]
        r.finding("Medium", f"{p} is the most customised process ({k} objects)",
                  f"{k} customizations against {fmt(c)} documents a year.",
                  "Run a fit-to-standard workshop for this process before the upgrade or migration design.", category="Process design", effort="Medium")
    if automation is not None and automation < 90:
        r.finding("Medium", "High share of manual journals", f"Manual journals are {manual_share}% of GL transactions (target below 1%).",
                  "Automate recurring entries (recurring journals, allocations, integration postings).", category="Automation", effort="Medium")
    r.summary = (f"Process score {r.score:.0f}/100 ({r.score_label}). {len(active)} of {len(by)} processes active; "
                 f"{len(declining)} declining year on year.")
    return r
