"""Direct read-only database connector for on-premises Infor LN, M3 and CloudSuite Industrial.

Drivers are imported on demand so the platform starts without them:
  SQL Server  -> pyodbc (Microsoft ODBC Driver 17/18) or pymssql
  Oracle      -> python-oracledb (thin mode, no client needed)
  Db2 (LUW / IBM i) -> pyodbc with an IBM i Access / Db2 ODBC DSN, or ibm_db_dbi
"""
from __future__ import annotations

import time

from .base import BaseConnector, Progress, SQLCatalogueRunner, assert_read_only
from .queries import queries_for

ROW_LIMIT = 200_000


class Rows(list):
    columns: list[str] = []


def _connect(p: dict):
    db = p.get("db_type", "sqlserver")
    timeout = int(p.get("timeout") or 30)
    if db == "sqlserver":
        try:
            import pyodbc  # type: ignore
            drivers = [d for d in pyodbc.drivers() if "SQL Server" in d]
            drv = p.get("odbc_driver") or (sorted(drivers)[-1] if drivers else "ODBC Driver 18 for SQL Server")
            parts = [f"DRIVER={{{drv}}}", f"SERVER={p['host']},{p.get('port') or 1433}", f"DATABASE={p.get('database', '')}",
                     "ApplicationIntent=ReadOnly", f"Encrypt={'yes' if p.get('encrypt', True) else 'no'}",
                     f"TrustServerCertificate={'yes' if p.get('trust_cert') else 'no'}"]
            if p.get("auth") == "windows":
                parts.append("Trusted_Connection=yes")
            else:
                parts += [f"UID={p['username']}", f"PWD={p['password']}"]
            con = pyodbc.connect(";".join(parts), timeout=timeout, readonly=True)
            return con, "sqlserver"
        except ImportError:
            import pymssql  # type: ignore
            con = pymssql.connect(server=p["host"], port=int(p.get("port") or 1433), user=p.get("username"),
                                  password=p.get("password"), database=p.get("database", ""), login_timeout=timeout)
            return con, "sqlserver"
    if db == "oracle":
        import oracledb  # type: ignore
        dsn = p.get("descriptor") or f"{p['host']}:{p.get('port') or 1521}/{p.get('service') or p.get('database')}"
        con = oracledb.connect(user=p["username"], password=p["password"], dsn=dsn, tcp_connect_timeout=timeout)
        con.call_timeout = 300_000
        return con, "oracle"
    if db == "db2":
        try:
            import pyodbc  # type: ignore
            cs = p.get("odbc_dsn") and f"DSN={p['odbc_dsn']};UID={p['username']};PWD={p['password']}" or \
                f"DRIVER={{{p.get('odbc_driver') or 'IBM i Access ODBC Driver'}}};SYSTEM={p['host']};UID={p['username']};PWD={p['password']}"
            return pyodbc.connect(cs, timeout=timeout, readonly=True), "db2"
        except ImportError:
            import ibm_db_dbi  # type: ignore
            cs = (f"DATABASE={p.get('database')};HOSTNAME={p['host']};PORT={p.get('port') or 50000};PROTOCOL=TCPIP;"
                  f"UID={p['username']};PWD={p['password']};")
            return ibm_db_dbi.connect(cs, "", ""), "db2"
    raise ValueError(f"Unsupported database type '{db}'")


def _executor(con):
    def run(sql: str) -> list[dict]:
        assert_read_only(sql)
        cur = con.cursor()
        try:
            cur.execute(sql)
            cols = [c[0].lower() for c in cur.description or []]
            rows = Rows(dict(zip(cols, r)) for r in cur.fetchmany(ROW_LIMIT))
            rows.columns = cols           # lets the runner see column names even when a table is empty
            return rows
        finally:
            cur.close()
    return run


class DatabaseConnector(BaseConnector):
    def __init__(self, product: str):
        self.product = product

    def test(self, params: dict) -> dict:
        t0 = time.time()
        try:
            con, dialect = _connect(params)
        except ImportError as e:
            return {"ok": False, "message": f"Database driver not installed: {e}. See README section 4."}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "message": f"Connection failed: {str(e)[:400]}"}
        try:
            runner = SQLCatalogueRunner(self.product, dialect, _executor(con), params)
            # probe one query per dataset so the consultant sees which evidence areas are reachable
            seen, probes = set(), []
            for q in queries_for(self.product):
                if q["dataset"] in seen or q.get("per_company"):
                    continue
                seen.add(q["dataset"])
                rows = runner.run_query(q)
                lg = runner.log[-1]
                probes.append({"dataset": q["dataset"], "query": q["key"], "status": lg["status"], "rows": len(rows), "error": lg["error"]})
            ver = next((r for r in runner.log if r["key"] == "db_version"), None)
            ok_n = sum(1 for p in probes if p["status"] == "ok")
            return {"ok": True, "dialect": dialect, "elapsed_ms": int((time.time() - t0) * 1000),
                    "message": f"Connected. {ok_n} of {len(probes)} evidence areas reachable." + ("" if ver else ""),
                    "probes": probes}
        finally:
            con.close()

    def self_test(self, params: dict) -> list[dict]:
        """Run every catalogue query once (first company only) and report status, rows and errors."""
        con, dialect = _connect(params)
        try:
            runner = SQLCatalogueRunner(self.product, dialect, _executor(con), params)
            runner.run(lambda f, m: None)
            return runner.log
        finally:
            con.close()

    def extract(self, params: dict, progress: Progress) -> dict:
        progress(0.01, f"Connecting to {params.get('db_type', 'sqlserver')} at {params.get('host')}")
        con, dialect = _connect(params)
        try:
            runner = SQLCatalogueRunner(self.product, dialect, _executor(con), params)
            ev = runner.run(progress)
        finally:
            con.close()
        ev["meta"] = {"product": self.product, "source": f"database ({dialect})", "host": params.get("host", ""),
                      "release": params.get("release", "")}
        return ev
