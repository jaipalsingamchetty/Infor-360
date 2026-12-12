"""1. Landscape discovery and inventory."""
from __future__ import annotations

from collections import Counter

from ..core.models import PRODUCTS, ModuleResult
from .common import AnalysisContext, fmt


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("discovery")
    m = ctx.meta()
    p = PRODUCTS[ctx.product]
    companies, sites, users = ctx.rows("companies"), ctx.rows("sites"), ctx.rows("users")
    mods = ctx.rows("modules")
    cust, intf = ctx.rows("customizations"), ctx.rows("interfaces")
    db_mb = sum(t["size_mb"] for t in ctx.rows("table_stats"))
    active_users = [u for u in users if u["status"] == "Active"]

    r.kpi("Product", p["short"], m.get("release", ""))
    r.kpi("Companies / entities", len(companies))
    r.kpi("Sites & warehouses", len(sites))
    r.kpi("Active users", fmt(len(active_users)), f"of {fmt(len(users))} defined")
    r.kpi("Modules in use", sum(1 for x in mods if x["txn_12m"] > 100), f"of {len(mods)} installed" if mods else "")
    r.kpi("Customizations", fmt(len(cust)))
    r.kpi("Interfaces", len(intf))
    r.kpi("Largest tables (GB)", f"{db_mb / 1024:,.1f}", "sum of the tables measured")

    r.table("Versions and components", ["Component", "Version", "Notes"], [[v["component"], v["version"], v["notes"]] for v in ctx.rows("versions")])
    r.table("Companies", ["Company", "Name", "Currency", "Status"], [[c["company"], c["name"], c["currency"], c["status"]] for c in companies])
    by_type = Counter((s["company"], s["type"]) for s in sites)
    r.table("Sites and warehouses per company", ["Company", "Type", "Count"], [[c, t, n] for (c, t), n in sorted(by_type.items())])
    if mods:
        r.table("Installed modules", ["Module", "Process", "Transactions (12 m)", "Last activity"],
                [[x["module"], x["area"], fmt(x["txn_12m"]), x["last_activity"]] for x in sorted(mods, key=lambda x: -x["txn_12m"])])
    ql = ctx.ev.get("query_log", [])
    r.table("Evidence collection log", ["Query", "Dataset", "Status", "Rows", "Variant used", "Errors (tried variants)"],
            [[q["key"], q.get("dataset", ""), q["status"], q["rows"], q.get("variant", ""), q.get("error", "")] for q in ql])
    fb = [q for q in ql if q["status"] == "ok" and q.get("variant") and not q["variant"].startswith("catalogue")]
    if fb:
        r.narrative.append(f"{len(fb)} queries used a version fallback (renamed or older tables/columns detected automatically); "
                           "see 'Variant used' in the evidence collection log.")
    failed = [q for q in ql if q["status"] == "error"]
    if failed:
        r.gaps.append(f"{len(failed)} of {len(ql)} evidence queries failed (missing tables or privileges); affected views say so.")
        unverified = [q["key"] for q in failed if q.get("verify")]
        if unverified:
            r.gaps.append("Queries flagged 'verify' failed: " + ", ".join(unverified[:12]) +
                          ". Their table or column names vary by release; adjust app/connectors/queries or supply the CSV.")
    tc = Counter(c["type"] for c in cust)
    if tc:
        r.chart("Customization inventory by type", "hbar", list(tc.keys()), list(tc.values()))
    r.summary = (f"{p['short']} {m.get('release', '')} ({m.get('source', 'unknown source')}) with {len(companies)} companies, "
                 f"{len(sites)} sites/warehouses, {fmt(len(active_users))} active users, {fmt(len(cust))} customizations and "
                 f"{len(intf)} interfaces.")
    r.extra["client"] = m.get("client") or ctx.a.get("client", "")
    return r
