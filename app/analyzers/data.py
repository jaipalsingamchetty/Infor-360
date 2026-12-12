"""8. Data quality and volumes."""
from __future__ import annotations

from collections import defaultdict

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("data")
    dq = ctx.rows("data_quality")
    tbl = ctx.rows("table_stats")
    th = ctx.th
    agg: dict[tuple, list] = defaultdict(lambda: [0, 0])
    for d in dq:
        agg[(d["entity"], d["rule"])][0] += d["total"]
        agg[(d["entity"], d["rule"])][1] += d["failing"]
    rules = [(e, ru, t, f, pct(f, t)) for (e, ru), (t, f) in agg.items()]
    dq_score = 100 - sum(min(15, rt * 1.5) for *_, rt in rules) / max(1, len(rules)) * 4 if rules else None
    big = [t for t in tbl if t["rows"] >= th["large_table_rows"]]
    old = [t for t in tbl if t.get("oldest_year") and ctx.today.year - int(t["oldest_year"]) > th["history_years"]]
    vol_score = max(30, 100 - 8 * len(big) - 4 * len(old)) if tbl else None
    parts = [(dq_score, 0.7), (vol_score, 0.3)]
    tw = sum(w for s, w in parts if s is not None)
    r.set_score(sum(s * w for s, w in parts if s is not None) / tw if tw else 60)

    fail_total = sum(f for *_, f, _ in rules)
    r.kpi("Data-quality rules", len(rules))
    r.kpi("Records failing a rule", fmt(fail_total), tone="warn" if fail_total else "good")
    r.kpi("Rules above threshold", sum(1 for *_, rt in rules if rt > th["data_quality_fail_pct"]))
    r.kpi("Rows in measured tables", fmt(sum(t["rows"] for t in tbl)))
    r.kpi("Archive candidates", len({t["table"] for t in big + old}))
    if rules:
        r.table("Data-quality results", ["Entity", "Rule", "Records", "Failing", "Failure %"],
                [[e, ru, fmt(t), fmt(f), f"{rt}%"] for e, ru, t, f, rt in sorted(rules, key=lambda x: -x[4])])
        r.chart("Failure rate by rule (%)", "hbar", [f"{e}: {ru}" for e, ru, *_ in sorted(rules, key=lambda x: -x[4])],
                [rt for *_, rt in sorted(rules, key=lambda x: -x[4])])
        by_co = defaultdict(lambda: [0, 0])
        for d in dq:
            by_co[d["company"] or "all"][0] += d["total"]
            by_co[d["company"] or "all"][1] += d["failing"]
        if len(by_co) > 1:
            r.table("Data quality by company", ["Company", "Records checked", "Failing", "Failure %"],
                    [[c, fmt(t), fmt(f), f"{pct(f, t)}%"] for c, (t, f) in sorted(by_co.items())])
    else:
        ctx.gap_if_empty(r, "data_quality", "data-quality")
    if tbl:
        r.table("Largest tables", ["Table", "Rows", "Size (MB)", "Oldest data", "Archive candidate"],
                [[t["table"], fmt(t["rows"]), fmt(t["size_mb"]), t.get("oldest_year") or "", "Yes" if t in big or t in old else ""]
                 for t in sorted(tbl, key=lambda t: -t["rows"])[:40]])
        top = sorted(tbl, key=lambda t: -t["rows"])[:12]
        r.chart("Largest tables (million rows)", "hbar", [t["table"] for t in top], [round(t["rows"] / 1e6, 2) for t in top])
    for e, ru, t, f, rt in sorted(rules, key=lambda x: -x[4]):
        if rt > th["data_quality_fail_pct"]:
            r.finding("High" if rt > 3 * th["data_quality_fail_pct"] else "Medium", f"{e}: {ru} ({rt}% of {fmt(t)} records)",
                      f"{fmt(f)} records fail this rule.",
                      "Assign a data owner, cleanse in the source before migration, and add a validation rule or workflow to stop new cases.",
                      category="Data quality", object_ref=f"{e}/{ru}", effort="Medium")
    if big or old:
        r.finding("Medium", f"{len({t['table'] for t in big + old})} tables are archive candidates",
                  ", ".join(sorted({t["table"] for t in big + old})[:12]),
                  f"Use the product's archiving sessions / programs to move history older than {th['history_years']} years out of the "
                  "transactional database; it shortens upgrades, migrations and batch runtimes.", category="Volumes", effort="Medium")
    r.summary = (f"Data score {r.score:.0f}/100 ({r.score_label}). {len(rules)} rules checked, {fmt(fail_total)} failing records; "
                 f"{len({t['table'] for t in big + old})} archive-candidate tables.")
    r.extra["data_objects"] = len({e for e, *_ in rules}) or 6
    return r
