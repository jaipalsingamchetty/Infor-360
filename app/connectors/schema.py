"""Normalised evidence datasets shared by every connector and analyzer.

The offline package and the CSV upload use exactly these file names (``<dataset>.csv``) and column names, so a
consultant can also fill gaps by hand (for example a MEC map list exported from the MEC Management Pages).
"""
from __future__ import annotations

DATASETS: dict[str, dict] = {
    "companies": {"cols": ["company", "name", "currency", "status"], "desc": "Companies / divisions / sites used as legal entities"},
    "sites": {"cols": ["site", "name", "type", "company"], "desc": "Sites, facilities and warehouses"},
    "versions": {"cols": ["component", "version", "notes"], "desc": "Application, feature pack, Infor OS / ION and database versions"},
    "modules": {"cols": ["module", "area", "installed", "last_activity", "txn_12m"], "desc": "Installed / licensed application modules"},
    "users": {"cols": ["user_id", "name", "status", "user_type", "last_login", "is_admin"], "desc": "Application users"},
    "user_roles": {"cols": ["user_id", "role"], "desc": "Role / group membership"},
    "role_functions": {"cols": ["role", "function", "function_desc", "area"], "desc": "Sessions / programs / forms a role may run"},
    "parameters": {"cols": ["area", "parameter", "value", "expected", "compliant"], "desc": "Security and system parameters"},
    "customizations": {"cols": ["object_id", "name", "type", "layer", "area", "owner", "lines", "modified", "last_used",
                                "touches_standard", "description"], "desc": "Modifications, extensions, scripts, reports, user fields"},
    "custom_db_objects": {"cols": ["name", "kind", "schema", "modified"], "desc": "Custom objects in the database dictionary"},
    "jobs": {"cols": ["job", "description", "schedule", "status", "runs_30d", "failures_30d", "avg_minutes", "max_minutes",
                      "last_run", "business_hours_pct"], "desc": "Batch jobs / background tasks / auto jobs"},
    "job_history": {"cols": ["job", "started", "ended", "result"], "desc": "Individual job runs (aggregated into jobs)"},
    "interfaces": {"cols": ["name", "technology", "direction", "partner", "messages_30d", "errors_30d", "status"],
                   "desc": "ION flows / BODs, MEC maps, EDI, APIs, file and database interfaces"},
    "table_stats": {"cols": ["table", "rows", "size_mb", "oldest_year"], "desc": "Table volumes"},
    "data_quality": {"cols": ["entity", "rule", "company", "total", "failing"], "desc": "Data-quality rule results"},
    "transactions": {"cols": ["process", "document", "company", "count_12m", "count_prev_12m"], "desc": "Business document volumes"},
    "reports": {"cols": ["name", "type", "runs_90d", "custom"], "desc": "Reports, BI / Birst dashboards, output documents"},
}

NUMERIC = {"lines", "runs_30d", "failures_30d", "avg_minutes", "max_minutes", "business_hours_pct", "messages_30d", "errors_30d",
           "rows", "size_mb", "oldest_year", "total", "failing", "count_12m", "count_prev_12m", "txn_12m", "runs_90d"}
BOOLEAN = {"is_admin", "touches_standard", "installed", "custom", "compliant"}


def _num(v):
    if v is None or v == "":
        return 0
    try:
        f = float(v)
        return int(f) if f.is_integer() else round(f, 2)
    except (TypeError, ValueError):
        return 0


def _bool(v):
    if isinstance(v, bool):
        return v
    if v is None or v == "":
        return None
    return str(v).strip().lower() in ("1", "true", "yes", "y", "t")


def normalise(dataset: str, rows: list[dict]) -> list[dict]:
    """Lower-case keys, keep the dataset columns (plus any extras), coerce numbers and booleans, trim strings."""
    spec = DATASETS.get(dataset)
    out = []
    for r in rows:
        d = {str(k).lower().strip(): v for k, v in r.items()}
        if spec:
            for c in spec["cols"]:
                d.setdefault(c, "" if c not in NUMERIC else 0)
        for k, v in list(d.items()):
            if k in NUMERIC:
                d[k] = _num(v)
            elif k in BOOLEAN:
                d[k] = _bool(v)
            elif isinstance(v, str):
                d[k] = v.strip()
            elif v is None:
                d[k] = ""
            elif not isinstance(v, (int, float)):
                d[k] = str(v)
        out.append(d)
    return out


def aggregate_job_history(history: list[dict], jobs: list[dict]) -> list[dict]:
    """Fold individual runs into per-job statistics (runs, failures, average / max minutes, business-hours share)."""
    from datetime import datetime
    by: dict[str, dict] = {j["job"]: dict(j) for j in jobs}
    stats: dict[str, dict] = {}
    for h in history:
        s = stats.setdefault(h["job"], {"runs": 0, "fail": 0, "mins": [], "bh": 0})
        s["runs"] += 1
        if str(h.get("result", "")).lower() not in ("ok", "success", "completed", "0"):
            s["fail"] += 1
        try:
            st = datetime.fromisoformat(str(h["started"])[:19])
            en = datetime.fromisoformat(str(h["ended"])[:19])
            s["mins"].append(max(0.0, (en - st).total_seconds() / 60))
            if st.weekday() < 5 and 8 <= st.hour < 18:
                s["bh"] += 1
        except (ValueError, KeyError, TypeError):
            pass
    for job, s in stats.items():
        j = by.setdefault(job, {"job": job, "description": "", "schedule": "", "status": "", "last_run": ""})
        j["runs_30d"] = s["runs"]
        j["failures_30d"] = s["fail"]
        j["avg_minutes"] = round(sum(s["mins"]) / len(s["mins"]), 1) if s["mins"] else 0
        j["max_minutes"] = round(max(s["mins"]), 1) if s["mins"] else 0
        j["business_hours_pct"] = round(100 * s["bh"] / s["runs"]) if s["runs"] else 0
    return normalise("jobs", list(by.values()))
