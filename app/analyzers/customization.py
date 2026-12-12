"""5. Customization and extensions."""
from __future__ import annotations

from collections import Counter

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct

# What a multi-tenant CloudSuite allows for each kind of customization (used here and by the upgrade module)
CLOUD_ROUTE = {
    "ln": {"Modification": "Rebuild as LN Extension / Infor OS app (VRC modifications are not allowed in multi-tenant)",
           "Extension": "Re-test; extensions carry forward", "Script": "Re-test", "Data": "Customer-defined fields / extension tables",
           "Configuration": "Carry forward", "Report": "Rebuild in Infor Birst / Document Output Management"},
    "m3": {"Modification": "Rebuild as XtendM3 extension or ION workflow (MAK modifications are not allowed in M3 CE)",
           "Extension": "Re-test; XtendM3 / MEC / Mashups carry forward", "Script": "Re-test H5 scripts against the new UI",
           "Data": "CUGEX / dynamic tables", "Configuration": "Carry forward", "Report": "Rebuild in Birst / M3 Output Management"},
    "csi": {"Modification": "Rebuild as IDO extension or AES event (direct stored-procedure and vendor-form changes are not allowed in multi-tenant)",
            "Extension": "Re-test; IDO extensions and event handlers carry forward", "Script": "Re-test",
            "Data": "User-defined fields carry forward", "Configuration": "Carry forward", "Report": "Rebuild as Birst / standard SSRS-equivalent report"},
}


def complexity(c: dict) -> str:
    lines = c["lines"] or 0
    s = 0
    s += 3 if lines > 2000 else 2 if lines > 500 else 1 if lines > 100 else 0
    s += 1 if c["touches_standard"] else 0
    s += 1 if c["layer"] == "Modification" else 0
    return "Very High" if s >= 5 else "High" if s >= 4 else "Medium" if s >= 2 else "Low"


def disposition(ctx: AnalysisContext, c: dict) -> str:
    days = ctx.days_since(c["last_used"])
    if c["last_used"] == "" and c["layer"] not in ("Configuration", "Data"):
        return "Retire (no recorded use)"
    if days is not None and days > 365:
        return "Retire (unused > 12 months)"
    if c["layer"] == "Modification":
        return "Replace with standard or rebuild as extension"
    if c["layer"] == "Report":
        return "Rationalise reports"
    return "Retain"


def enrich(ctx: AnalysisContext) -> list[dict]:
    out = []
    for c in ctx.rows("customizations"):
        d = dict(c)
        d["complexity"] = complexity(c)
        d["disposition"] = disposition(ctx, c)
        d["cloud_route"] = CLOUD_ROUTE.get(ctx.product, {}).get(c["layer"], "Review")
        out.append(d)
    return out


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("customization")
    rows = enrich(ctx)
    if not rows:
        ctx.gap_if_empty(r, "customizations", "customization")
        r.gaps.append("For M3, MAK modifications and XtendM3 extensions are listed outside the database; export them "
                      "(MAK project list / XtendM3 extension list) as customizations.csv.")
        r.set_score(60, "No evidence")
        r.summary = "No customization inventory was collected."
        return r
    n = len(rows)
    by_layer = Counter(c["layer"] for c in rows)
    by_type = Counter(c["type"] for c in rows)
    by_cx = Counter(c["complexity"] for c in rows)
    by_disp = Counter(c["disposition"] for c in rows)
    invasive = [c for c in rows if c["touches_standard"]]
    retire = [c for c in rows if c["disposition"].startswith("Retire")]
    lines = sum(c["lines"] for c in rows)
    dbo = ctx.rows("custom_db_objects")

    inv_pct = pct(len(invasive), n)
    score = 100 - min(45, inv_pct * 0.9) - min(20, n / 40) - min(15, pct(by_cx["Very High"] + by_cx["High"], n) * 0.4) - min(10, len(dbo) / 8)
    r.set_score(score)
    r.kpi("Customizations", fmt(n))
    r.kpi("Invasive (change standard)", fmt(len(invasive)), f"{inv_pct}%", tone="bad" if inv_pct > 30 else "warn")
    r.kpi("Upgrade-safe (extension / config)", fmt(by_layer["Extension"] + by_layer["Configuration"]))
    r.kpi("High / very high complexity", fmt(by_cx["High"] + by_cx["Very High"]))
    r.kpi("Retirement candidates", fmt(len(retire)), "no use recorded or unused > 12 months", tone="good" if retire else "neutral")
    r.kpi("Lines of custom code", fmt(lines))
    r.kpi("Custom database objects", fmt(len(dbo)))

    r.chart("Customizations by layer", "donut", list(by_layer.keys()), list(by_layer.values()))
    r.chart("Customizations by type", "hbar", list(by_type.keys()), list(by_type.values()))
    r.chart("Complexity", "bar", ["Low", "Medium", "High", "Very High"], [by_cx[k] for k in ("Low", "Medium", "High", "Very High")])
    area = Counter(c["area"] for c in rows)
    r.table("Hot-spots by functional area", ["Area", "Objects", "Invasive", "High+ complexity"],
            [[a, k, sum(1 for c in rows if c["area"] == a and c["touches_standard"]),
              sum(1 for c in rows if c["area"] == a and c["complexity"] in ("High", "Very High"))] for a, k in area.most_common()])
    r.table("Disposition summary", ["Disposition", "Objects"], [[d, k] for d, k in by_disp.most_common()])
    r.table("Customization inventory (RICEFW)", ["Object", "Name", "Type", "Layer", "Area", "Lines", "Complexity", "Last used", "Disposition", "CloudSuite route", "Description"],
            [[c["object_id"], c["name"], c["type"], c["layer"], c["area"], c["lines"], c["complexity"], c["last_used"] or "never",
              c["disposition"], c["cloud_route"], c["description"]] for c in sorted(rows, key=lambda c: (-c["touches_standard"], -c["lines"]))])
    if dbo:
        r.table("Custom database objects", ["Name", "Kind", "Schema", "Modified"], [[d["name"], d["kind"], d["schema"], d["modified"]] for d in dbo])

    if inv_pct > 20:
        r.finding("High", f"{len(invasive)} customizations change standard Infor code ({inv_pct}%)",
                  "Invasive changes (VRC / MAK / vendor-level changes) must be re-applied and re-tested on every update and block a move to multi-tenant CloudSuite.",
                  "Replace with standard functionality where the current release covers it; rebuild the rest with the product's extensibility framework.",
                  category="Upgrade risk", effort="Large")
    if retire:
        r.finding("Medium", f"{len(retire)} customizations show no recent use",
                  "Unused objects add test and upgrade effort with no business benefit.",
                  "Confirm with process owners and retire them before the upgrade or migration.", category="Rationalisation", effort="Quick win")
    vh = [c for c in rows if c["complexity"] == "Very High"]
    if vh:
        r.finding("Medium", f"{len(vh)} very high complexity customizations",
                  "Large, invasive objects: " + ", ".join(c["name"] for c in vh[:10]) + ("..." if len(vh) > 10 else ""),
                  "Prioritise them for functional review and fit-to-standard workshops.", category="Complexity", effort="Medium")
    if dbo:
        r.finding("Medium" if len(dbo) > 20 else "Low", f"{len(dbo)} custom objects directly in the ERP database",
                  "Custom tables, views, procedures and triggers in the application database are invisible to the application's "
                  "upgrade tooling and are not possible in multi-tenant CloudSuite.",
                  "Move reporting objects to the Data Lake / a reporting database; drop backup and temporary tables.", category="Database", effort="Medium")
    r.summary = (f"Customization score {r.score:.0f}/100 ({r.score_label}). {fmt(n)} objects, {inv_pct}% invasive, "
                 f"{by_cx['High'] + by_cx['Very High']} high or very high complexity, {len(retire)} retirement candidates and "
                 f"{len(dbo)} custom database objects.")
    r.extra.update({"invasive": len(invasive), "total": n, "by_cx": dict(by_cx), "retire": len(retire), "db_objects": len(dbo)})
    return r
