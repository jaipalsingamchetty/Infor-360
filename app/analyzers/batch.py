"""7. Batch, jobs and performance."""
from __future__ import annotations

from ..core.models import ModuleResult
from .common import AnalysisContext, fmt, pct


def run(ctx: AnalysisContext) -> ModuleResult:
    r = ModuleResult("batch")
    jobs = ctx.rows("jobs")
    if not jobs:
        ctx.gap_if_empty(r, "jobs", "batch job")
        r.set_score(60, "No evidence")
        r.summary = "No job evidence was collected."
        return r
    th = ctx.th
    runs = sum(j["runs_30d"] for j in jobs)
    fails = sum(j["failures_30d"] for j in jobs)
    rate = pct(fails, runs)
    failing = [j for j in jobs if j["runs_30d"] and pct(j["failures_30d"], j["runs_30d"]) > th["job_failure_rate_pct"]]
    long_ = [j for j in jobs if j["avg_minutes"] > th["long_job_minutes"]]
    bh = [j for j in jobs if j["business_hours_pct"] >= 50 and j["avg_minutes"] > 15]
    blocked = [j for j in jobs if str(j["status"]).lower() in ("blocked", "error", "failed")]
    stale = [j for j in jobs if (ctx.days_since(j["last_run"]) or 0) > 30]
    score = 100 - min(35, rate * 5) - min(20, len(long_) * 4) - min(15, len(bh) * 4) - min(15, len(blocked) * 5) - min(10, len(stale) * 2)
    r.set_score(score)
    r.kpi("Jobs", len(jobs))
    r.kpi("Runs (30 days)", fmt(runs))
    r.kpi("Failure rate", f"{rate}%", tone="bad" if rate > th["job_failure_rate_pct"] else "good")
    r.kpi(f"Long running (> {th['long_job_minutes']} min avg)", len(long_))
    r.kpi("Heavy jobs in business hours", len(bh))
    r.kpi("Blocked jobs", len(blocked), tone="bad" if blocked else "good")
    r.table("Job profile", ["Job", "Schedule", "Status", "Runs 30d", "Failures", "Failure %", "Avg min", "Max min", "Business-hours %", "Last run"],
            [[j["job"], j["schedule"], j["status"], j["runs_30d"], j["failures_30d"], f"{pct(j['failures_30d'], j['runs_30d'])}%",
              j["avg_minutes"], j["max_minutes"], j["business_hours_pct"], j["last_run"]]
             for j in sorted(jobs, key=lambda j: -j["avg_minutes"] * max(1, j["runs_30d"]))])
    heavy = sorted(jobs, key=lambda j: -j["avg_minutes"] * j["runs_30d"])[:12]
    r.chart("Total runtime per job, 30 days (hours)", "hbar", [j["job"] for j in heavy], [round(j["avg_minutes"] * j["runs_30d"] / 60, 1) for j in heavy])
    for j in failing[:10]:
        r.finding("High" if pct(j["failures_30d"], j["runs_30d"]) > 20 else "Medium",
                  f"Job {j['job']} fails {pct(j['failures_30d'], j['runs_30d'])}% of runs",
                  f"{j['failures_30d']} of {j['runs_30d']} runs failed in 30 days.",
                  "Check the job log / background-task output, fix the cause and add failure alerting.", category="Reliability", object_ref=j["job"], effort="Quick win")
    if long_:
        r.finding("Medium", f"{len(long_)} jobs run longer than {th['long_job_minutes']} minutes on average",
                  ", ".join(f"{j['job']} ({j['avg_minutes']} min)" for j in long_[:8]),
                  "Review selection ranges, indexes and parallelisation; split large runs by company or site.", category="Performance", effort="Medium")
    if bh:
        r.finding("Medium", f"{len(bh)} heavy jobs run during business hours", ", ".join(j["job"] for j in bh),
                  "Reschedule to the overnight window or run in a separate job queue / bshell pool.", category="Performance", effort="Quick win")
    if blocked:
        r.finding("High", f"{len(blocked)} jobs are blocked", ", ".join(j["job"] for j in blocked),
                  "Unblock or remove; blocked jobs often mean a silent failure in a business process.", category="Reliability", effort="Quick win")
    if stale:
        r.finding("Low", f"{len(stale)} scheduled jobs have not run for over 30 days", ", ".join(j["job"] for j in stale),
                  "Remove obsolete jobs or fix their schedule.", category="Housekeeping", effort="Quick win")
    r.summary = (f"Batch score {r.score:.0f}/100 ({r.score_label}). {len(jobs)} jobs, {fmt(runs)} runs in 30 days, {rate}% failed; "
                 f"{len(long_)} long runners, {len(bh)} heavy jobs in business hours, {len(blocked)} blocked.")
    return r
