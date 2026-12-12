"""Product-agnostic assessment model.

Every connector (live database, ION API, offline package, demo) produces an *evidence snapshot*: a dict
of normalised datasets with the same shape for Infor LN, M3 and CloudSuite Industrial. Every analyzer turns
that evidence into a ModuleResult, so the UI, governance and reports work the same way for every product.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

SEVERITIES = ["Critical", "High", "Medium", "Low", "Info"]
SEV_WEIGHT = {"Critical": 10, "High": 6, "Medium": 3, "Low": 1, "Info": 0}

PRODUCTS = {
    "ln": {
        "name": "Infor LN (CloudSuite Industrial Enterprise / Baan)",
        "short": "Infor LN",
        "status": "available",
        "versions": "Baan IV/V, LN FP3 - 10.8, CloudSuite LN (multi-tenant)",
        "databases": ["sqlserver", "oracle", "db2"],
        "customization_model": "VRC (customer package VRC), LN Studio / Extensions, customer-defined fields, DAL hooks",
    },
    "m3": {
        "name": "Infor M3 (CloudSuite Distribution / Food & Beverage / Fashion / Equipment)",
        "short": "Infor M3",
        "status": "available",
        "versions": "M3 13.x (on-premises), M3 Cloud Edition (multi-tenant)",
        "databases": ["sqlserver", "db2", "oracle"],
        "customization_model": "MAK Java modifications, XtendM3 extensions, H5 scripts, MEC maps, Mashups, Personalizations",
    },
    "csi": {
        "name": "Infor CloudSuite Industrial (SyteLine / CSI)",
        "short": "Infor CSI / SyteLine",
        "status": "available",
        "versions": "SyteLine 8.x / 9.x, CSI 10.x, CloudSuite Industrial (multi-tenant)",
        "databases": ["sqlserver"],
        "customization_model": "IDO extension classes, form personalisations, event handlers, user-defined fields, custom stored procedures",
    },
    "lawson": {
        "name": "Infor Lawson / CloudSuite Financials & Supply Management",
        "short": "Infor Lawson",
        "status": "planned",
        "versions": "Lawson S3 10.x, Landmark, CloudSuite FSM",
        "databases": ["sqlserver", "oracle", "db2"],
        "customization_model": "4GL modifications, Landmark configurations, Process Automation flows",
    },
}

# 360 dimensions (one per scored module). Each analyzer sets ModuleResult.score 0-100 (higher = healthier).
MODULES = [
    {"id": "discovery", "no": 1, "name": "Landscape Discovery", "dimension": "",
     "desc": "Product, release, database, companies, sites/warehouses, installed modules and environment inventory.",
     "outputs": "Application landscape and inventory"},
    {"id": "health", "no": 2, "name": "Platform Health & Currency", "dimension": "Platform Health",
     "desc": "Release currency and support position, feature-pack / CU level, Infor OS / ION level, database housekeeping.",
     "outputs": "Health scorecard, support position, patch gap"},
    {"id": "security", "no": 3, "name": "Security, Access & SoD", "dimension": "Security & Controls",
     "desc": "Users, dormant and generic accounts, super-users, role design, password/audit parameters, segregation-of-duties conflicts.",
     "outputs": "Access risk register, SoD conflict matrix"},
    {"id": "license", "no": 4, "name": "License & Utilisation", "dimension": "License & Utilisation",
     "desc": "Named users by type vs activity, installed vs used modules, reclaimable licences.",
     "outputs": "Utilisation and reclaim candidates"},
    {"id": "customization", "no": 5, "name": "Customization & Extensions", "dimension": "Customization",
     "desc": "VRC / MAK modifications, extensions, scripts, IDOs, personalisations, user-defined fields: inventory, complexity, upgrade-safe vs invasive, usage.",
     "outputs": "RICEFW inventory, complexity, upgrade risk, dispositions"},
    {"id": "integration", "no": 6, "name": "Integration Landscape", "dimension": "Integration",
     "desc": "ION connection points and BOD flows, MEC/EDI maps, APIs, file and database interfaces with volumes and error rates.",
     "outputs": "Integration catalogue, error hot-spots, dependency map"},
    {"id": "batch", "no": 7, "name": "Batch, Jobs & Performance", "dimension": "Batch & Performance",
     "desc": "Job schedules, failure rates, long runners, jobs running in business hours, auto-job / background task health.",
     "outputs": "Job reliability and performance profile"},
    {"id": "data", "no": 8, "name": "Data Quality & Volumes", "dimension": "Data Quality",
     "desc": "Master data quality rules, duplicates, incomplete records, table growth, archive candidates, migration volumes.",
     "outputs": "Data quality scorecard, cleansing backlog, archive plan"},
    {"id": "process", "no": 9, "name": "Process Utilisation", "dimension": "Process Utilisation",
     "desc": "Order-to-Cash, Procure-to-Pay, Plan-to-Produce, Record-to-Report, Warehouse and Service activity and automation level.",
     "outputs": "Process usage heat-map, automation opportunities"},
    {"id": "upgrade", "no": 10, "name": "CloudSuite & Upgrade Readiness", "dimension": "Upgrade Readiness",
     "desc": "Readiness for the latest release / Infor CloudSuite multi-tenant: blockers, remediation and indicative effort.",
     "outputs": "Readiness verdict, blockers, effort and roadmap"},
    {"id": "scorecard", "no": 11, "name": "360 Scorecard & Roadmap", "dimension": "",
     "desc": "Weighted 360-degree score across all dimensions, top risks, quick wins and a phased roadmap.",
     "outputs": "Executive 360 view and roadmap"},
]
MODULE_BY_ID = {m["id"]: m for m in MODULES}
RUN_ORDER = [m["id"] for m in MODULES]
REQUIRES = {
    "upgrade": ["discovery", "health", "customization", "integration", "data"],
    "scorecard": ["discovery"],
    "license": ["security"],
}


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:10]}"


@dataclass
class Finding:
    module: str
    severity: str
    title: str
    detail: str
    recommendation: str = ""
    evidence: str = ""
    category: str = ""
    object_ref: str = ""
    effort: str = ""            # Quick win | Medium | Large
    source: str = "rules"
    id: str = field(default_factory=lambda: new_id("F-"))

    def to_dict(self) -> dict:
        return asdict(self)


class ModuleResult:
    """Uniform container every analyzer returns."""

    def __init__(self, module_id: str):
        self.module = module_id
        self.title = MODULE_BY_ID.get(module_id, {}).get("name", module_id)
        self.summary = ""
        self.score: float | None = None
        self.score_label = ""
        self.kpis: list[dict] = []
        self.tables: list[dict] = []
        self.charts: list[dict] = []
        self.findings: list[Finding] = []
        self.gaps: list[str] = []
        self.narrative: list[str] = []
        self.extra: dict[str, Any] = {}

    def kpi(self, label: str, value: Any, hint: str = "", tone: str = "neutral"):
        self.kpis.append({"label": label, "value": value, "hint": hint, "tone": tone})

    def table(self, name: str, columns: list[str], rows: list[list], note: str = ""):
        self.tables.append({"name": name, "columns": columns, "rows": rows, "note": note})

    def chart(self, title: str, ctype: str, labels: list, values: list, note: str = "", series: str = ""):
        """ctype: bar | hbar | donut | radar."""
        self.charts.append({"title": title, "type": ctype, "labels": labels, "values": values, "note": note, "series": series})

    def finding(self, severity: str, title: str, detail: str, recommendation: str = "", **kw) -> Finding:
        f = Finding(module=self.module, severity=severity, title=title, detail=detail, recommendation=recommendation, **kw)
        self.findings.append(f)
        return f

    def set_score(self, score: float, label: str = ""):
        self.score = round(max(0.0, min(100.0, score)), 1)
        self.score_label = label or band(self.score)

    def to_dict(self) -> dict:
        return {"module": self.module, "title": self.title, "summary": self.summary, "score": self.score,
                "score_label": self.score_label, "kpis": self.kpis, "tables": self.tables, "charts": self.charts,
                "findings": [f.to_dict() for f in self.findings], "gaps": self.gaps, "narrative": self.narrative,
                "extra": self.extra}


def band(score: float | None, good: float = 75, fair: float = 55) -> str:
    if score is None:
        return "n/a"
    if score >= good:
        return "Good"
    if score >= fair:
        return "Fair"
    if score >= 35:
        return "Poor"
    return "Critical"
