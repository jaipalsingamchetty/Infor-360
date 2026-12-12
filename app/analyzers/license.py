"""4. License and utilisation."""
from __future__ import annotations

from collections import Counter

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("license")
    users = ctx.rows("users")
    mods = ctx.rows("modules")
    sec = ctx.results.get("security")
    active = [u for u in users if u["status"] == "Active"]
    dormant_n = (sec.extra.get("dormant", 0) + sec.extra.get("never", 0)) if sec else 0
    by_type = Counter(u["user_type"] or "Unknown" for u in active)
    used_by_type = Counter(u["user_type"] or "Unknown" for u in active
                           if u["last_login"] and (ctx.days_since(u["last_login"]) or 10**6) <= ctx.th["dormant_days"])
    has_login = any(u["last_login"] for u in users)
    rows = [[t, n, used_by_type.get(t, 0) if has_login else "n/a", f"{pct(used_by_type.get(t, 0), n)}%" if has_login else "n/a"]
            for t, n in by_type.most_common()]
    r.table("Named users by licence type", ["Licence / user type", "Active accounts", "Used in period", "Utilisation"], rows)
    unused_mods = [m for m in mods if m["installed"] and m["txn_12m"] < 100]
    if mods:
        r.table("Module utilisation", ["Module", "Process", "Transactions (12 m)", "Last activity", "Status"],
                [[m["module"], m["area"], fmt(m["txn_12m"]), m["last_activity"], "Unused" if m in unused_mods else "In use"]
                 for m in sorted(mods, key=lambda m: m["txn_12m"])])
    util_users = pct(len(active) - dormant_n, len(active)) if has_login else None
    util_mods = pct(len(mods) - len(unused_mods), len(mods)) if mods else None
    parts = [v for v in (util_users, util_mods) if v is not None]
    r.set_score(sum(parts) / len(parts) if parts else 60)
    r.kpi("User utilisation", f"{util_users}%" if util_users is not None else "n/a", "active accounts used in the period")
    r.kpi("Reclaimable named users", fmt(dormant_n), tone="warn" if dormant_n else "good")
    r.kpi("Modules installed", len(mods))
    r.kpi("Modules unused (12 m)", len(unused_mods), tone="warn" if unused_mods else "good")
    if by_type:
        r.chart("Active accounts by licence type", "donut", list(by_type.keys()), list(by_type.values()))
    if dormant_n:
        r.finding("Medium", f"{dormant_n} named-user licences can be reclaimed",
                  "Accounts not used within the dormant period still count against named-user entitlements.",
                  "Reclaim or downgrade these users before the next renewal; reconcile with the Infor order form.",
                  category="Licence", effort="Quick win")
    if unused_mods:
        r.finding("Low", f"{len(unused_mods)} installed modules show no meaningful use",
                  "Modules: " + ", ".join(m["module"] for m in unused_mods) + ".",
                  "Confirm whether they are licensed; drop them from maintenance or scope them out of the target design.",
                  category="Licence", effort="Medium")
    if not has_login:
        r.gaps.append("Utilisation by user needs last-login data (Infor OS / IFS users or users.csv).")
    r.gaps.append("Entitlements are not read from Infor: compare these figures with the client's order form before quoting savings.")
    r.summary = (f"Utilisation {r.score:.0f}/100. {fmt(len(active))} active named users, {fmt(dormant_n)} reclaimable; "
                 f"{len(unused_mods)} of {len(mods)} installed modules unused in 12 months.")
    return r
