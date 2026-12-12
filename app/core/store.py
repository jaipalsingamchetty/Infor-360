"""SQLite persistence: assessments, evidence, results, findings governance and the audit trail."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from ..config import DB_PATH

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS assessments (
    id TEXT PRIMARY KEY, name TEXT, client TEXT, product TEXT, environment TEXT, mode TEXT,
    created_at TEXT, updated_at TEXT, status TEXT, progress REAL DEFAULT 0, message TEXT,
    scope TEXT, release TEXT, demo INTEGER DEFAULT 0, connection_meta TEXT,
    signed_off_by TEXT, signed_off_at TEXT, signoff_note TEXT
);
CREATE TABLE IF NOT EXISTS evidence (
    assessment_id TEXT, key TEXT, payload TEXT, row_count INTEGER, collected_at TEXT,
    PRIMARY KEY (assessment_id, key)
);
CREATE TABLE IF NOT EXISTS results (
    assessment_id TEXT, module TEXT, payload TEXT, created_at TEXT,
    PRIMARY KEY (assessment_id, module)
);
CREATE TABLE IF NOT EXISTS findings (
    id TEXT, assessment_id TEXT, module TEXT, severity TEXT, title TEXT, detail TEXT,
    recommendation TEXT, evidence TEXT, category TEXT, object_ref TEXT, effort TEXT, source TEXT,
    status TEXT DEFAULT 'Open', owner TEXT DEFAULT '', comment TEXT DEFAULT '', updated_at TEXT,
    PRIMARY KEY (assessment_id, id)
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, assessment_id TEXT, at TEXT, actor TEXT, action TEXT, detail TEXT
);
CREATE INDEX IF NOT EXISTS ix_find_ass ON findings(assessment_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    con.commit()
    return con


_con = _connect()


@contextmanager
def tx():
    with _lock:
        try:
            yield _con
            _con.commit()
        except Exception:
            _con.rollback()
            raise


def _row(r) -> dict:
    d = dict(r)
    for k in ("scope", "connection_meta"):
        if k in d and isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except ValueError:
                pass
    d["demo"] = bool(d.get("demo"))
    return d


# ---------------------------------------------------------------- assessments
def create_assessment(aid: str, name: str, client: str, product: str, environment: str, mode: str,
                      scope: list[str], demo: bool, connection_meta: dict) -> dict:
    t = now()
    with tx() as c:
        c.execute("INSERT INTO assessments (id,name,client,product,environment,mode,created_at,updated_at,status,progress,message,"
                  "scope,demo,connection_meta) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (aid, name, client, product, environment, mode, t, t, "Created", 0, "", json.dumps(scope), int(demo),
                   json.dumps(connection_meta)))
    audit(aid, "Assessment created", f"{product} / {mode} / modules: {', '.join(scope)}")
    return get_assessment(aid)


def get_assessment(aid: str) -> dict | None:
    with _lock:
        r = _con.execute("SELECT * FROM assessments WHERE id=?", (aid,)).fetchone()
    return _row(r) if r else None


def list_assessments() -> list[dict]:
    with _lock:
        rows = _con.execute("SELECT * FROM assessments ORDER BY created_at DESC").fetchall()
    return [_row(r) for r in rows]


def update_assessment(aid: str, **kw) -> None:
    if not kw:
        return
    kw["updated_at"] = now()
    cols = ", ".join(f"{k}=?" for k in kw)
    vals = [json.dumps(v) if isinstance(v, (list, dict)) else v for v in kw.values()]
    with tx() as c:
        c.execute(f"UPDATE assessments SET {cols} WHERE id=?", (*vals, aid))


def delete_assessment(aid: str) -> None:
    with tx() as c:
        for t in ("assessments", "evidence", "results", "findings", "audit"):
            col = "id" if t == "assessments" else "assessment_id"
            c.execute(f"DELETE FROM {t} WHERE {col}=?", (aid,))


# ---------------------------------------------------------------- evidence
def save_evidence(aid: str, evidence: dict) -> None:
    t = now()
    with tx() as c:
        c.execute("DELETE FROM evidence WHERE assessment_id=?", (aid,))
        for k, v in evidence.items():
            n = len(v) if isinstance(v, list) else 1
            c.execute("INSERT INTO evidence VALUES (?,?,?,?,?)", (aid, k, json.dumps(v, default=str), n, t))


def load_evidence(aid: str) -> dict:
    with _lock:
        rows = _con.execute("SELECT key, payload FROM evidence WHERE assessment_id=?", (aid,)).fetchall()
    return {r["key"]: json.loads(r["payload"]) for r in rows}


def evidence_summary(aid: str) -> list[dict]:
    with _lock:
        rows = _con.execute("SELECT key, row_count, collected_at FROM evidence WHERE assessment_id=? ORDER BY key", (aid,)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- results and findings
def save_result(aid: str, module: str, payload: dict) -> None:
    with tx() as c:
        c.execute("INSERT OR REPLACE INTO results VALUES (?,?,?,?)", (aid, module, json.dumps(payload, default=str), now()))
        # keep reviewer decisions for findings that survive a re-run (matched on module + title + object)
        prev = {(r["title"], r["object_ref"]): r for r in
                c.execute("SELECT * FROM findings WHERE assessment_id=? AND module=?", (aid, module)).fetchall()}
        c.execute("DELETE FROM findings WHERE assessment_id=? AND module=?", (aid, module))
        for f in payload.get("findings", []):
            p = prev.get((f["title"], f.get("object_ref", "")))
            status, owner, comment = (p["status"], p["owner"], p["comment"]) if p else ("Open", "", "")
            c.execute("INSERT INTO findings (id,assessment_id,module,severity,title,detail,recommendation,evidence,category,object_ref,"
                      "effort,source,status,owner,comment,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (f["id"], aid, module, f["severity"], f["title"], f["detail"], f.get("recommendation", ""),
                       f.get("evidence", ""), f.get("category", ""), f.get("object_ref", ""), f.get("effort", ""),
                       f.get("source", "rules"), status, owner, comment, now()))


def load_results(aid: str) -> dict[str, dict]:
    with _lock:
        rows = _con.execute("SELECT module, payload FROM results WHERE assessment_id=?", (aid,)).fetchall()
    return {r["module"]: json.loads(r["payload"]) for r in rows}


def list_findings(aid: str) -> list[dict]:
    order = "CASE severity WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 ELSE 4 END"
    with _lock:
        rows = _con.execute(f"SELECT * FROM findings WHERE assessment_id=? ORDER BY {order}, module", (aid,)).fetchall()
    return [dict(r) for r in rows]


def update_finding(aid: str, fid: str, status: str | None, owner: str | None, comment: str | None, actor: str = "consultant") -> None:
    sets, vals = [], []
    for k, v in (("status", status), ("owner", owner), ("comment", comment)):
        if v is not None:
            sets.append(f"{k}=?")
            vals.append(v)
    if not sets:
        return
    with tx() as c:
        c.execute(f"UPDATE findings SET {', '.join(sets)}, updated_at=? WHERE assessment_id=? AND id=?", (*vals, now(), aid, fid))
    audit(aid, "Finding updated", f"{fid}: " + ", ".join(f"{k}={v}" for k, v in (("status", status), ("owner", owner)) if v), actor)


# ---------------------------------------------------------------- audit
def audit(aid: str, action: str, detail: str = "", actor: str = "system") -> None:
    with tx() as c:
        c.execute("INSERT INTO audit (assessment_id, at, actor, action, detail) VALUES (?,?,?,?,?)", (aid, now(), actor, action, detail[:4000]))


def list_audit(aid: str) -> list[dict]:
    with _lock:
        rows = _con.execute("SELECT at, actor, action, detail FROM audit WHERE assessment_id=? ORDER BY id", (aid,)).fetchall()
    return [dict(r) for r in rows]
