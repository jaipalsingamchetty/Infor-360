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
        self._cols: dict[str, list[str] | None] = {}
        self.compass = dialect == "compass"
        if self.compass:                    # Data Lake Compass: ANSI SQL, no schema prefix, '||' concatenation
            self.dialect = "oracle"
            self.values.update({k: f"DATE '{v[1:-1]}'" for k, v in list(self.values.items()) if k in ("d12", "d24", "d30")})
            self.values["s"] = ""

    # ------------------------------------------------------------ version-tolerant execution
    def _variants(self, q: dict) -> list[dict]:
        """The query itself, then its ``alternatives`` in order (older / newer releases, other column names)."""
        main = {k: v for k, v in q.items() if k != "alternatives"}
        out = [main] if (main.get("sql") or main.get("auto")) else []
        for i, alt in enumerate(q.get("alternatives", []), 1):
            out.append({"key": q["key"], "dataset": q["dataset"], "label": alt.get("label", f"alternative {i}"), **alt})
        return out

    def columns(self, table: str) -> list[str] | None:
        """Column names of a table (lower case), read with a one-row SELECT; None if the table cannot be read."""
        if table in self._cols:
            return self._cols[table]
        if self.compass:
            sql = f"SELECT * FROM {table} LIMIT 1"
        elif self.dialect == "sqlserver":
            sql = f"SELECT TOP 1 * FROM {table}"
        elif self.dialect == "oracle":
            sql = f"SELECT * FROM {table} WHERE ROWNUM <= 1"
        else:
            sql = f"SELECT * FROM {table} FETCH FIRST 1 ROWS ONLY"
        try:
            rows = self.execute(sql)
            cols = list(getattr(rows, "columns", None) or (rows[0].keys() if rows else []))
            self._cols[table] = [str(c).lower() for c in cols]
        except Exception:  # noqa: BLE001
            self._cols[table] = None
        return self._cols[table]

    def _quote(self, alias: str) -> str:
        return f"[{alias}]" if self.dialect == "sqlserver" and not self.compass else f'"{alias}"'

    def _auto_sql(self, v: dict, values: dict) -> tuple[str, dict]:
        """Build SQL from a table and candidate column lists, picking the names this release actually has."""
        table = fill(v["table"], values)
        cols = self.columns(table)
        if cols is None:
            raise LookupError(f"table {table} not found or not readable")
        if not cols:                                       # empty table: nothing to map, nothing to count
            return "", {"empty": True}

        def pick(cands):
            return next((c for c in cands if c.lower() in cols), None)
        if v["auto"] == "rows":
            sel, chosen = [], {}
            for out, cands in v["cols"].items():
                c = pick(cands)
                if c is None and out in v.get("required", []):
                    raise LookupError(f"{table} has none of {', '.join(cands)}")
                chosen[out] = c
                sel.append(f"{c} AS {self._quote(out)}" if c else f"'' AS {self._quote(out)}")
            where = f" WHERE {self._where(v['where'], chosen, values)}" if v.get("where") else ""
            return f"SELECT {', '.join(sel)} FROM {table}{where}", {"chosen": chosen}
        if v["auto"] == "count":
            d = pick(v["date"])
            if d is None:
                raise LookupError(f"{table} has none of the date columns {', '.join(v['date'])}")
            num = v.get("numeric_dates")
            d12, d24 = (values["n12"], values["n24"]) if num else (values["d12"], values["d24"])
            consts = ", ".join(f"'{fill(str(val), values)}' AS {self._quote(k)}" for k, val in v.get("const", {}).items())
            sql = (f"SELECT {consts}, SUM(CASE WHEN {d} >= {d12} THEN 1 ELSE 0 END) AS {self._quote('count_12m')}, "
                   f"SUM(CASE WHEN {d} >= {d24} AND {d} < {d12} THEN 1 ELSE 0 END) AS {self._quote('count_prev_12m')} FROM {table}")
            return sql, {"chosen": {"date": d}}
        raise ValueError(f"unknown auto kind {v['auto']}")

    def _where(self, text: str, chosen: dict, values: dict) -> str:
        """Fill ``{col:x}`` with the column chosen for output x and ``{nonblank:x}`` with a dialect-safe non-blank test."""
        def col(name):
            c = chosen.get(name)
            if not c:
                raise LookupError(f"no column for {name} in the filter")
            return c

        def rep(m):
            kind, name = m.group(1), m.group(2)
            c = col(name)
            if kind == "col":
                return c
            return f"LTRIM(RTRIM({c})) <> ''" if self.dialect == "sqlserver" and not self.compass else f"COALESCE(TRIM({c}), '') <> ''"
        return fill(re.sub(r"\{(col|nonblank):(\w+)\}", rep, text), values)

    @staticmethod
    def _post(v: dict, rows: list[dict], values: dict) -> list[dict]:
        """Apply value maps (status codes etc.) and constants in Python, so the SQL stays dialect-neutral."""
        vm, const = v.get("map_values", {}), v.get("const_rows", {})
        if not vm and not const:
            return rows
        out = []
        for r in rows:
            r = {str(k).lower(): val for k, val in r.items()}
            for col, m in vm.items():
                key = str(r.get(col, "")).strip()
                r[col] = m.get(key, m.get("*", r.get(col, "")))
            for col, val in const.items():
                r[col] = fill(str(val), values)
            out.append(r)
        return out

    def run_query(self, q: dict, extra: dict | None = None) -> list[dict]:
        values = {**self.values, **(extra or {})}
        tag = q["key"] + (f"[{extra['co']}]" if extra and "co" in extra else "")
        errors = []
        t0 = time.time()
        for v in self._variants(q):
            label = v.get("label", "catalogue")
            try:
                info: dict = {}
                if v.get("auto"):
                    sql, info = self._auto_sql(v, values)
                else:
                    sql = fill(sql_for(v, self.dialect), values)
                if info.get("empty"):
                    rows = [{**{k: fill(str(c), values) for k, c in v.get("const", {}).items()}, "count_12m": 0, "count_prev_12m": 0}] \
                        if v.get("auto") == "count" else []
                else:
                    assert_read_only(sql)
                    rows = self._post(v, list(self.execute(sql)), values)
                detail = label + (f" ({', '.join(f'{k}={c}' for k, c in info.get('chosen', {}).items() if c)})" if info.get("chosen") else "")
                self.log.append({"key": tag, "dataset": q["dataset"], "status": "ok", "rows": len(rows),
                                 "ms": int((time.time() - t0) * 1000), "error": "; ".join(errors)[:300] if errors else "",
                                 "variant": detail, "verify": bool(q.get("verify"))})
                return rows
            except PermissionError:
                raise
            except Exception as e:  # noqa: BLE001 - try the next variant; a final failure becomes an evidence gap
                errors.append(f"{label}: {str(e)[:160]}")
        self.log.append({"key": tag, "dataset": q["dataset"], "status": "error", "rows": 0, "ms": int((time.time() - t0) * 1000),
                         "error": " | ".join(errors)[:600], "variant": "", "verify": bool(q.get("verify"))})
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
