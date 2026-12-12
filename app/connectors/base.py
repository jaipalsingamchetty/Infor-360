"""Connector contract and shared helpers (placeholders, read-only guard, evidence assembly)."""
from __future__ import annotations

import re
import time
from abc import ABC, abstractmethod
from datetime import date, timedelta
from typing import Callable

from . import schema
from .queries import queries_for, sql_for

Progress = Callable[[float, str], None]

PRODUCT_DEFAULTS = {
    "ln": {"schema": "dbo", "custom_prefixes": "tq,tx,ty,tz"},
    "m3": {"schema": "MVXJDTA", "custom_prefixes": "X,Z,EXT"},
    "csi": {"schema": "dbo", "custom_prefixes": "ue_,XX,Z"},
}

_WRITE = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|EXEC|EXECUTE|CALL|INTO)\b", re.I)


def assert_read_only(sql: str) -> None:
    """Every statement the platform sends must be a single SELECT / WITH query."""
    body = re.sub(r"'[^']*'", "''", sql)            # ignore string literals
    body = re.sub(r"--[^\n]*|/\*.*?\*/", " ", body, flags=re.S)
    if ";" in body.strip().rstrip(";"):
        raise PermissionError("Multiple statements are not allowed")
    if not re.match(r"\s*(SELECT|WITH)\b", body, re.I):
        raise PermissionError("Only SELECT queries are allowed")
    if _WRITE.search(body):
        raise PermissionError("Query contains a write or DDL keyword")


def date_literals(dialect: str, today: date | None = None) -> dict:
    t = today or date.today()
    d = {"d12": t - timedelta(days=365), "d24": t - timedelta(days=730), "d30": t - timedelta(days=30)}
    out = {}
    for k, v in d.items():
        iso = v.isoformat()
        out[k] = {"oracle": f"DATE '{iso}'", "db2": f"DATE('{iso}')"}.get(dialect, f"'{iso}'")
        out["n" + k[1:]] = v.strftime("%Y%m%d")
    return out


def custom_filters(prefixes: str) -> dict:
    pf = [p.strip() for p in (prefixes or "").split(",") if p.strip() and re.fullmatch(r"[A-Za-z0-9_]+", p.strip())]
    if not pf:
        pf = ["XX"]

    def like(col, esc_underscore):
        parts = []
        for p in pf:
            pat = p.replace("_", "[_]") if esc_underscore else p
            parts.append(f"UPPER({col}) LIKE '{pat.upper()}%'")
        return " OR ".join(parts)
    return {"custom_filter_mssql": like("o.name", True), "custom_filter_ora": like("object_name", False),
            "custom_filter_db2": like("TABNAME", False), "custom_filter_proc": like("p.name", True)}


def fill(sql: str, values: dict) -> str:
    def rep(m):
        k = m.group(1)
        return str(values[k]) if k in values else m.group(0)
    return re.sub(r"\{(\w+)\}", rep, sql)


class BaseConnector(ABC):
    product: str = ""

    @abstractmethod
    def test(self, params: dict) -> dict:
        """Validate access and report version + which evidence areas are reachable. Never persists secrets."""

    @abstractmethod
    def extract(self, params: dict, progress: Progress) -> dict:
        """Return an evidence snapshot: {dataset: rows, 'meta': {...}, 'query_log': [...]}."""


class SQLCatalogueRunner:
    """Runs a product query catalogue through any ``execute(sql) -> list[dict]`` callable and assembles evidence."""

    def __init__(self, product: str, dialect: str, execute: Callable[[str], list[dict]], params: dict):
        self.product, self.dialect, self.execute, self.params = product, dialect, execute, params
        dflt = PRODUCT_DEFAULTS.get(product, {})
        owner = (params.get("schema") or dflt.get("schema", "")).strip()
        self.values = {"s": f"{owner}." if owner else "", "owner": owner, "cono": params.get("cono") or "100",
                       "top": "TOP 5000" if dialect == "sqlserver" else "",
                       "limit": "" if dialect == "sqlserver" else "FETCH FIRST 5000 ROWS ONLY"}
        self.values.update(date_literals(dialect))
        self.values.update(custom_filters(params.get("custom_prefixes") or dflt.get("custom_prefixes", "")))
        self.log: list[dict] = []

    def run_query(self, q: dict, extra: dict | None = None) -> list[dict]:
        sql = fill(sql_for(q, self.dialect), {**self.values, **(extra or {})})
        assert_read_only(sql)
        t0 = time.time()
        try:
            rows = self.execute(sql)
            self.log.append({"key": q["key"] + (f"[{extra['co']}]" if extra and "co" in extra else ""), "dataset": q["dataset"],
                             "status": "ok", "rows": len(rows), "ms": int((time.time() - t0) * 1000), "error": "",
                             "verify": bool(q.get("verify"))})
            return rows
        except Exception as e:  # noqa: BLE001 - a failing query becomes an evidence gap
            self.log.append({"key": q["key"], "dataset": q["dataset"], "status": "error", "rows": 0,
                             "ms": int((time.time() - t0) * 1000), "error": str(e)[:300], "verify": bool(q.get("verify"))})
            return []

    def run(self, progress: Progress, only: set[str] | None = None) -> dict:
        qs = [q for q in queries_for(self.product) if not only or q["key"] in only]
        ev: dict[str, list] = {k: [] for k in schema.DATASETS}
        companies: list[str] = []
        # companies first: LN per-company queries need them
        first = [q for q in qs if q["dataset"] == "companies"]
        rest = [q for q in qs if q["dataset"] != "companies"]
        for q in first:
            ev["companies"] += self.run_query(q)
        companies = [str(c.get("company") or c.get("COMPANY") or "").strip() for c in ev["companies"]]
        companies = [c for c in companies if re.fullmatch(r"\d{1,4}", c)] or ([self.params["company"]] if self.params.get("company") else [])
        if self.params.get("companies"):
            wanted = {c.strip() for c in str(self.params["companies"]).split(",") if c.strip()}
            companies = [c for c in companies if c in wanted] or sorted(wanted)
        for i, q in enumerate(rest):
            progress((i + 1) / max(1, len(rest)), f"Query {q['key']}: {q['desc']}")
            if q.get("per_company"):
                for co in companies:
                    ev[q["dataset"]] += self.run_query(q, {"co": co.zfill(3)})
            else:
                ev[q["dataset"]] += self.run_query(q)
        return assemble(ev, self.log)


def assemble(raw: dict, log: list[dict]) -> dict:
    ev = {k: schema.normalise(k, raw.get(k) or []) for k in schema.DATASETS}
    if ev["job_history"]:
        ev["jobs"] = schema.aggregate_job_history(ev["job_history"], ev["jobs"])
    ev["query_log"] = log
    return ev
