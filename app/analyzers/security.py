"""3. Security, access and segregation of duties."""
from __future__ import annotations

from collections import Counter, defaultdict

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct


def activity_index(ctx: AnalysisContext) -> dict[str, str]:
    """Map each role function to a business activity using the product's prefix list in sod_rules.json."""
    acts = ctx.cfg("sod_rules.json")["activities"].get(ctx.product, {})
    pats = [(p.lower(), a) for a, plist in acts.items() for p in plist]
    pats.sort(key=lambda x: -len(x[0]))
    out = {}
    for rf in ctx.rows("role_functions"):
        fn = str(rf["function"]).lower()
        for p, a in pats:
            if fn.startswith(p) or fn == p:
                out[rf["function"]] = a
                break
    return out


def user_activities(ctx: AnalysisContext) -> tuple[dict[str, set], dict[str, set]]:
    idx = activity_index(ctx)
    role_acts: dict[str, set] = defaultdict(set)
    for rf in ctx.rows("role_functions"):
        a = idx.get(rf["function"])
        if a:
            role_acts[rf["role"]].add(a)
    user_acts: dict[str, set] = defaultdict(set)
    for ur in ctx.rows("user_roles"):
        user_acts[ur["user_id"]] |= role_acts.get(ur["role"], set())
    return role_acts, user_acts


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("security")
    users = ctx.rows("users")
    if not ctx.gap_if_empty(r, "users", "user"):
        r.set_score(50, "No evidence")
        r.summary = "User evidence is missing, so access risk could not be assessed."
        return r
    dormant_days = ctx.th["dormant_days"]
    active = [u for u in users if u["status"] == "Active"]
    has_login = any(u["last_login"] for u in users)
    dormant = [u for u in active if has_login and (ctx.days_since(u["last_login"]) or 10**6) > dormant_days]
    never = [u for u in active if has_login and not u["last_login"]]
    gen_words = [g.strip().lower() for g in ctx.settings["reference"]["generic_accounts"].split(",") if g.strip()]
    generic = [u for u in active if any(str(u["user_id"]).lower().startswith(g) for g in gen_words)]
    admins = [u for u in active if u["is_admin"]]
    if not has_login:
        r.gaps.append("Last-login dates are not available from this source (LN and M3 keep them in Infor OS / IFS or the "
                      "application-server logs). Dormant-account analysis needs IFS user data or a users.csv with last_login.")

    # role-based super users: holders of roles granting user administration or > 60% of mapped activities
    role_acts, user_acts = user_activities(ctx)
    all_acts = {a for s in role_acts.values() for a in s}
    super_roles = {ro for ro, s in role_acts.items() if "user_admin" in s or (all_acts and len(s) >= 0.6 * len(all_acts))}
    super_users = sorted({ur["user_id"] for ur in ctx.rows("user_roles") if ur["role"] in super_roles})
    active_ids = {u["user_id"] for u in active}
    super_users = [u for u in super_users if u in active_ids]

    # SoD
    rules = ctx.cfg("sod_rules.json")["conflicts"]
    conflicts = []
    for uid, acts in user_acts.items():
        if uid not in active_ids:
            continue
        for c in rules:
            if c["a"] in acts and c["b"] in acts:
                conflicts.append((uid, c))
    by_rule = Counter(c["id"] for _, c in conflicts)
    users_in_conflict = sorted({u for u, _ in conflicts})
    role_conf = []
    for ro, acts in role_acts.items():
        for c in rules:
            if c["a"] in acts and c["b"] in acts:
                role_conf.append((ro, c))
    if not ctx.rows("role_functions"):
        r.gaps.append("Role permissions are missing, so the SoD screen could not run.")

    params = ctx.rows("parameters")
    bad_params = [p for p in params if p["compliant"] is False]

    # score
    n = max(1, len(active))
    score = 100
    score -= min(20, pct(len(dormant) + len(never), n) * 0.6)
    score -= min(10, len(generic) * 1.5)
    score -= min(15, max(0, pct(len(set(super_users) | {a["user_id"] for a in admins}), n) - 2) * 3)
    score -= min(30, pct(len(users_in_conflict), n) * 0.6)
    score -= min(20, len(bad_params) * 3)
    r.set_score(score)

    r.kpi("Active users", fmt(len(active)))
    r.kpi(f"Dormant > {dormant_days} days", fmt(len(dormant)), f"{pct(len(dormant), n)}% of active" if has_login else "no login data",
          tone="bad" if pct(len(dormant), n) > 10 else "neutral")
    r.kpi("Never logged in", fmt(len(never)))
    r.kpi("Generic / shared accounts", len(generic), tone="bad" if generic else "good")
    r.kpi("Super-users", len(set(super_users) | {a["user_id"] for a in admins}), "admin flag or broad roles")
    r.kpi("Users with SoD conflicts", fmt(len(users_in_conflict)), f"{pct(len(users_in_conflict), n)}% of active",
          tone="bad" if users_in_conflict else "good")
    r.kpi("Non-compliant parameters", f"{len(bad_params)} / {len(params)}" if params else "n/a")

    r.table("SoD conflicts by rule", ["Rule", "Activity A", "Activity B", "Risk", "Severity", "Users", "Roles with the conflict built in"],
            [[c["id"], c["a"], c["b"], c["risk"], c["severity"], by_rule.get(c["id"], 0),
              ", ".join(sorted({ro for ro, cc in role_conf if cc["id"] == c["id"]}))[:200]] for c in rules])
    r.table("Users with conflicts", ["User", "Conflicts", "Rules"],
            [[u, sum(1 for x, _ in conflicts if x == u), ", ".join(sorted({c["id"] for x, c in conflicts if x == u}))]
             for u in sorted(users_in_conflict, key=lambda u: -sum(1 for x, _ in conflicts if x == u))][:500])
    r.table("Dormant and never-used accounts", ["User", "Name", "Type", "Last login", "Days"],
            [[u["user_id"], u["name"], u["user_type"], u["last_login"] or "never", ctx.days_since(u["last_login"]) or ""]
             for u in sorted(dormant + never, key=lambda u: u["last_login"] or "")][:500])
    r.table("Generic and super-user accounts", ["User", "Name", "Why"],
            [[u["user_id"], u["name"], "generic name"] for u in generic] +
            [[u, "", "user administration or broad role"] for u in super_users] +
            [[u["user_id"], u["name"], "administrator flag"] for u in admins])
    if params:
        r.table("Security parameters", ["Area", "Parameter", "Value", "Expected", "Compliant"],
                [[p["area"], p["parameter"], p["value"], p["expected"], "Yes" if p["compliant"] else "No" if p["compliant"] is False else "?"] for p in params])
    r.chart("SoD conflicts by rule (users)", "bar", [c["id"] for c in rules], [by_rule.get(c["id"], 0) for c in rules])
    r.chart("Account status", "donut", ["Active, recently used", "Dormant", "Never logged in", "Inactive"],
            [len(active) - len(dormant) - len(never), len(dormant), len(never), len(users) - len(active)])

    # findings
    if dormant:
        r.finding("High" if pct(len(dormant), n) > 10 else "Medium", f"{len(dormant)} active accounts unused for over {dormant_days} days",
                  "Dormant accounts keep access rights and licences without a business owner using them.",
                  "Lock or end-date dormant accounts and introduce a quarterly access recertification.",
                  category="Access", effort="Quick win", evidence=", ".join(u["user_id"] for u in dormant[:15]))
    if generic:
        r.finding("High", f"{len(generic)} generic or shared accounts are active",
                  "Actions under shared accounts cannot be attributed to a person, which breaks audit trails.",
                  "Replace with named accounts; restrict technical accounts to service use with no interactive login.",
                  category="Access", effort="Quick win", evidence=", ".join(u["user_id"] for u in generic))
    su = set(super_users) | {a["user_id"] for a in admins}
    if pct(len(su), n) > 2:
        r.finding("High", f"{len(su)} users hold super-user or administration rights",
                  f"{pct(len(su), n)}% of active users can administer security or run most of the application.",
                  "Limit super-user roles to a small, named IT group with firefighter access and review logging.",
                  category="Privileged access", effort="Quick win", evidence=", ".join(sorted(su)[:20]))
    for c in rules:
        k = by_rule.get(c["id"], 0)
        if k:
            r.finding(c["severity"] if k >= 3 else "Medium", f"{c['id']}: {k} users hold both {c['a'].replace('_', ' ')} and {c['b'].replace('_', ' ')} rights",
                      f"Risk: {c['risk']}.", "Split the duties across roles, or document a mitigating control (review report, approval workflow).",
                      category="Segregation of duties", object_ref=c["id"], effort="Medium")
    for p in bad_params:
        r.finding("Medium", f"{p['parameter']} is not compliant", f"Value '{p['value']}', expected {p['expected']}.",
                  f"Change the {p['area'].lower()} setting to the expected value.", category="Configuration", effort="Quick win")
    r.summary = (f"Security score {r.score:.0f}/100 ({r.score_label}). {fmt(len(active))} active users, {len(dormant)} dormant, "
                 f"{len(generic)} generic, {len(su)} super-users; {len(users_in_conflict)} users hold at least one SoD conflict "
                 f"across {sum(1 for c in rules if by_rule.get(c['id']))} rules. Indicative screen; confirm with a GRC tool.")
    r.extra.update({"dormant": len(dormant), "never": len(never), "conflict_users": len(users_in_conflict), "super_users": len(su)})
    return r
