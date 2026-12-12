"""Infor OS / ION API connector for CloudSuite (multi-tenant) and on-premises Infor OS.

Authentication uses an ION API *backend service* client (.ionapi file downloaded from ION API > Authorized Apps):
OAuth 2.0 resource-owner grant with the service-account access key / secret key (``saak`` / ``sask``).

Evidence comes from:
  * Data Lake Compass SQL (the same query catalogue as the database connector, run read-only in the Data Lake)
  * M3 MI programs over m3api-rest (M3 only)
  * Infor Federation Services user management (users and their status / last login)
Secrets are held in memory for the run only.
"""
from __future__ import annotations

import json
import re
import time

from ..config import load_config
from .base import BaseConnector, Progress, SQLCatalogueRunner, assemble
from . import schema

REQUIRED = ("ti", "ci", "cs", "iu", "pu", "ot", "saak", "sask")


def parse_ionapi(text: str) -> dict:
    try:
        d = json.loads(text)
    except ValueError as e:
        raise ValueError(f"The .ionapi file is not valid JSON: {e}") from e
    missing = [k for k in REQUIRED if not d.get(k)]
    if missing:
        raise ValueError(f"The .ionapi file is missing {', '.join(missing)}. Download a 'Backend Service' client from ION API > Authorized Apps.")
    return d


class IONClient:
    def __init__(self, creds: dict, proxy: str = "", verify: bool | str = True):
        import httpx
        self.c = creds
        self.base = creds["iu"].rstrip("/") + "/" + creds["ti"]
        self.http = httpx.Client(timeout=120, proxy=proxy or None, verify=verify)
        self.token = ""
        self.cfg = load_config("ionapi_endpoints.json")

    def close(self):
        self.http.close()

    def authenticate(self) -> None:
        url = self.c["pu"].rstrip("/") + "/" + self.c["ot"].lstrip("/")
        r = self.http.post(url, data={"grant_type": "password", "username": self.c["saak"], "password": self.c["sask"],
                                      "client_id": self.c["ci"], "client_secret": self.c["cs"]})
        if r.status_code != 200:
            raise PermissionError(f"Token request failed ({r.status_code}): {r.text[:200]}")
        self.token = r.json()["access_token"]

    def _h(self, extra: dict | None = None) -> dict:
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/json", **(extra or {})}

    def get(self, path: str, params: dict | None = None):
        r = self.http.get(self.base + path, headers=self._h(), params=params)
        r.raise_for_status()
        return r

    # ------------------------------------------------------------ Data Lake Compass
    def compass(self, sql: str) -> list[dict]:
        cp = self.cfg["compass"]
        r = self.http.post(self.base + cp["submit"], params={"resultFormat": "application/x-ndjson"},
                           headers=self._h({"Content-Type": "text/plain"}), content=sql.encode("utf-8"))
        r.raise_for_status()
        qid = r.json().get("queryId")
        if not qid:
            raise RuntimeError(f"Compass did not return a queryId: {r.text[:200]}")
        deadline = time.time() + cp["timeout_seconds"]
        while True:
            s = self.get(cp["status"].format(queryId=qid)).json()
            st = str(s.get("status", "")).upper()
            if st == "FINISHED":
                break
            if st in ("FAILED", "CANCELLED", "TIMEOUT"):
                raise RuntimeError(f"Compass query {st.lower()}: {s.get('message') or s.get('error') or ''}"[:300])
            if time.time() > deadline:
                raise TimeoutError("Compass query did not finish in time")
            time.sleep(cp["poll_seconds"])
        rows, offset = [], 0
        while True:
            r = self.http.get(self.base + cp["result"].format(queryId=qid), headers=self._h({"Accept": "application/x-ndjson"}),
                              params={"offset": offset, "limit": cp["page_size"]})
            r.raise_for_status()
            page = [json.loads(line) for line in r.text.splitlines() if line.strip()]
            rows += page
            if len(page) < cp["page_size"]:
                return rows
            offset += len(page)

    # ------------------------------------------------------------ M3 MI
    def mi(self, program: str, transaction: str, params: dict | None = None) -> list[dict]:
        path = self.cfg["m3_mi"].format(program=program, transaction=transaction)
        data = self.get(path, {"maxrecs": 0, **(params or {})}).json()
        out = []
        for res in data.get("results", []):
            if res.get("errorMessage"):
                raise RuntimeError(f"{program}/{transaction}: {res['errorMessage']}")
            out += res.get("records", [])
        return out


def _compass_sql(product: str, sql: str, cfg: dict) -> str:
    """Data Lake tables have no schema prefix and LN tables no company suffix."""
    if product == "ln":
        pat = cfg.get("ln_compass_table", "{table}")
        sql = re.sub(r"\bt([a-z]{5}\d{3})(\d{3})\b", lambda m: pat.format(table=m.group(1)), sql)
    return sql


class IONAPIConnector(BaseConnector):
    def __init__(self, product: str):
        self.product = product

    def _client(self, params: dict) -> IONClient:
        creds = parse_ionapi(params.get("ionapi") or "")
        cl = IONClient(creds, proxy=params.get("proxy", ""), verify=params.get("ca_bundle") or True)
        cl.authenticate()
        return cl

    def test(self, params: dict) -> dict:
        try:
            cl = self._client(params)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "message": str(e)[:400]}
        probes = []
        try:
            try:
                n = cl.compass("SELECT 1 AS ok")
                probes.append({"dataset": "Data Lake (Compass)", "status": "ok", "rows": len(n), "error": ""})
            except Exception as e:  # noqa: BLE001
                probes.append({"dataset": "Data Lake (Compass)", "status": "error", "rows": 0, "error": str(e)[:200]})
            try:
                u = cl.get(cl.cfg["ifs_users"]["path"], {"limit": 1})
                probes.append({"dataset": "IFS users", "status": "ok", "rows": len(u.json() if isinstance(u.json(), list) else [1]), "error": ""})
            except Exception as e:  # noqa: BLE001
                probes.append({"dataset": "IFS users", "status": "error", "rows": 0, "error": str(e)[:200]})
            if self.product == "m3":
                try:
                    cl.mi("MNS150MI", "LstUserData", {"maxrecs": 1})
                    probes.append({"dataset": "M3 MI (m3api-rest)", "status": "ok", "rows": 1, "error": ""})
                except Exception as e:  # noqa: BLE001
                    probes.append({"dataset": "M3 MI (m3api-rest)", "status": "error", "rows": 0, "error": str(e)[:200]})
        finally:
            cl.close()
        ok = sum(p["status"] == "ok" for p in probes)
        return {"ok": ok > 0, "message": f"Authenticated to tenant. {ok} of {len(probes)} ION API sources reachable.", "probes": probes}

    def extract(self, params: dict, progress: Progress) -> dict:
        progress(0.01, "Authenticating to ION API")
        cl = self._client(params)
        try:
            cfg = cl.cfg
            runner = SQLCatalogueRunner(self.product, "compass", lambda sql: cl.compass(_compass_sql(self.product, sql, cfg)),
                                        {**params, "schema": ""})
            runner.values["s"] = ""
            # Compass understands ANSI date literals; give it the Oracle-style variants
            runner.dialect = "oracle"
            runner.values.update({k: f"DATE '{v[1:-1]}'" for k, v in runner.values.items() if k in ("d12", "d24", "d30")})
            # LN per-company queries run once against the Data Lake object
            runner.params = {**runner.params, "companies": params.get("companies") or "000"}
            from .queries import CATALOGUES   # dictionary queries (sys.*, all_tables) do not exist in the Data Lake
            ev = runner.run(lambda f, m: progress(0.05 + 0.75 * f, m), only={q["key"] for q in CATALOGUES.get(self.product, [])})
            log = ev.pop("query_log")
            raw = {k: v for k, v in ev.items()}
            # IFS users carry last-login dates the ERP tables do not have
            progress(0.85, "Reading Infor Federation Services users")
            try:
                m = cfg["ifs_users"]["map"]
                data = cl.get(cfg["ifs_users"]["path"], {"limit": 10000}).json()
                items = data if isinstance(data, list) else data.get("users") or data.get("items") or []
                ifs = [{k: it.get(v, "") for k, v in m.items()} for it in items]
                if ifs:
                    raw["users"] = schema.normalise("users", ifs)
                log.append({"key": "ifs_users", "dataset": "users", "status": "ok", "rows": len(ifs), "ms": 0, "error": "", "verify": True})
            except Exception as e:  # noqa: BLE001
                log.append({"key": "ifs_users", "dataset": "users", "status": "error", "rows": 0, "ms": 0, "error": str(e)[:200], "verify": True})
            if self.product == "m3":
                for call in cfg.get("m3_mi_calls", []):
                    if raw.get(call["dataset"]):
                        continue
                    progress(0.92, f"M3 MI {call['program']}/{call['transaction']}")
                    try:
                        recs = cl.mi(call["program"], call["transaction"])
                        raw[call["dataset"]] = schema.normalise(call["dataset"], [{k: r.get(v, "") for k, v in call["map"].items()} for r in recs])
                        log.append({"key": f"{call['program']}/{call['transaction']}", "dataset": call["dataset"], "status": "ok",
                                    "rows": len(recs), "ms": 0, "error": "", "verify": True})
                    except Exception as e:  # noqa: BLE001
                        log.append({"key": f"{call['program']}/{call['transaction']}", "dataset": call["dataset"], "status": "error",
                                    "rows": 0, "ms": 0, "error": str(e)[:200], "verify": True})
        finally:
            cl.close()
        ev = assemble(raw, log)
        ev["meta"] = {"product": self.product, "source": "ION API (Data Lake Compass)", "tenant": parse_ionapi(params["ionapi"])["ti"],
                      "deployment": "CloudSuite multi-tenant", "release": params.get("release", "")}
        return ev
