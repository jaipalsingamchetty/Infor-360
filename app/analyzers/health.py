"""2. Platform health and release currency."""
from __future__ import annotations

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt


def _match(text: str, rules: list[dict]) -> dict | None:
    t = (text or "").lower()
    hit = None
    for rule in rules:                    # last match wins (rules are ordered oldest -> newest)
        if rule["match"].lower() in t:
            hit = rule
    return hit


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("health")
    kb = ctx.cfg("release_kb.json")
    pkb = kb["products"].get(ctx.product, {})
    versions = ctx.rows("versions")
    release = ctx.meta().get("release", "") or " ".join(v["version"] for v in versions[:1])
    app = _match(release, pkb.get("releases", []))
    db_row = next((v for v in versions if v["component"].lower().startswith("database")), None)
    db = _match(db_row["version"] if db_row else ctx.meta().get("database", ""), kb["databases"])

    scores = {}
    rows = []
    if app:
        scores["Application release"] = app["score"]
        rows.append(["Application", release, app["status"], pkb.get("latest", ""), app["score"]])
    else:
        r.gaps.append("Application release not recognised; enter it on the connection page (Release) to score currency.")
    if db:
        scores["Database platform"] = db["score"]
        rows.append(["Database", db_row["version"] if db_row else "", db["status"], "", db["score"]])

    # housekeeping: job reliability and archive backlog feed health too (detail is in their own modules)
    jobs = ctx.rows("jobs")
    if jobs:
        runs = sum(j["runs_30d"] for j in jobs)
        fails = sum(j["failures_30d"] for j in jobs)
        rate = 100 * fails / runs if runs else 0
        scores["Batch reliability"] = max(0, 100 - rate * 8)
        rows.append(["Batch reliability", f"{rate:.1f}% failed runs", "", f"< {ctx.th['job_failure_rate_pct']}%", round(scores['Batch reliability'])])
    tbl = ctx.rows("table_stats")
    if tbl:
        big = [t for t in tbl if t["rows"] >= ctx.th["large_table_rows"]]
        old = [t for t in tbl if t.get("oldest_year") and ctx.today.year - int(t["oldest_year"]) > ctx.th["history_years"]]
        scores["Data housekeeping"] = max(20, 100 - 6 * len(big) - 4 * len(old))
        rows.append(["Data housekeeping", f"{len(big)} very large, {len(old)} with old history", "", "Archiving in place",
                     round(scores['Data housekeeping'])])
    params = [p for p in ctx.rows("parameters") if p["compliant"] is not None]
    if params:
        ok = sum(1 for p in params if p["compliant"])
        scores["Security configuration"] = 100 * ok / len(params)
        rows.append(["Security configuration", f"{ok} of {len(params)} parameters compliant", "", "All compliant", round(scores['Security configuration'])])

    weights = {"Application release": 0.35, "Database platform": 0.2, "Batch reliability": 0.15, "Data housekeeping": 0.15, "Security configuration": 0.15}
    tw = sum(weights[k] for k in scores) or 1
    total = sum(scores[k] * weights[k] for k in scores) / tw if scores else 50
    r.set_score(total)
    r.table("Health dimensions", ["Area", "Current", "Support position", "Target", "Score"], rows)
    r.table("Component versions", ["Component", "Version", "Notes"], [[v["component"], v["version"], v["notes"]] for v in versions])
    r.chart("Health by area", "bar", list(scores.keys()), [round(v) for v in scores.values()], series="Score (0-100)")
    for k, v in scores.items():
        r.kpi(k, round(v), tone="good" if v >= 75 else "warn" if v >= 50 else "bad")

    if app and app["score"] < 60:
        r.finding("High" if app["score"] < 40 else "Medium", f"Application release is {app['status'].lower()}",
                  f"{release} is {app['status']}. Fixes, statutory updates and security patches are limited or no longer delivered. "
                  f"Latest: {pkb.get('latest', 'n/a')}.",
                  "Plan an upgrade to the latest on-premises release or a move to Infor CloudSuite multi-tenant; see the CloudSuite & Upgrade Readiness module.",
                  category="Release currency", effort="Large", evidence=release)
    if db and db["score"] < 50:
        r.finding("High", f"Database platform: {db['status']}", f"{db_row['version'] if db_row else ''}: {db['status']}.",
                  "Upgrade the database to a supported release (check the Infor compatibility matrix for your application release first).",
                  category="Platform", effort="Medium")
    r.summary = (f"Platform health {r.score:.0f}/100 ({r.score_label}). Application: {app['status'] if app else 'not recognised'}; "
                 f"database: {db['status'] if db else 'not recognised'}. {fmt(len(versions))} components inventoried.")
    return r
