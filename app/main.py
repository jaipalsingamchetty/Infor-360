"""FastAPI application - local web server (127.0.0.1 only)."""
from __future__ import annotations

import logging

from fastapi import Body, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import engine
from .config import APP_NAME, APP_VERSION, LOG_PATH, STATIC_DIR, load_settings, save_settings
from .connectors import offline, schema
from .connectors.base import PRODUCT_DEFAULTS
from .connectors.registry import MODES, get_connector, product_catalogue
from .core import store
from .core.models import MODULES, new_id
from .reports import exporter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()])
log = logging.getLogger("infor360")

app = FastAPI(title=APP_NAME, version=APP_VERSION)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

LOCAL = {"127.0.0.1", "::1", "localhost", "testclient"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.client.host if request.client else ""
    if host not in LOCAL:
        return JSONResponse({"detail": "Local access only"}, status_code=403)
    resp = await call_next(request)
    if request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def _get(aid: str) -> dict:
    a = store.get_assessment(aid)
    if not a:
        raise HTTPException(404, "Assessment not found")
    return a


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- meta and settings
@app.get("/api/meta")
def meta():
    return {"app": APP_NAME, "version": APP_VERSION, "products": product_catalogue(), "modules": MODULES, "modes": MODES,
            "datasets": {k: v for k, v in schema.DATASETS.items()}, "exports": exporter.EXPORTS, "defaults": PRODUCT_DEFAULTS,
            "settings": load_settings()}


@app.get("/api/settings")
def get_settings():
    return load_settings()


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    return save_settings(body)


# ---------------------------------------------------------------- connection
@app.post("/api/connection/test")
def test_connection(body: dict = Body(...)):
    try:
        con = get_connector(body["product"], body["mode"])
        return con.test(dict(body.get("params") or {}))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)[:400]}


@app.post("/api/connection/selftest")
def self_test(body: dict = Body(...)):
    if body.get("mode") != "database":
        raise HTTPException(400, "The query self-test runs against a direct database connection")
    try:
        return {"log": get_connector(body["product"], "database").self_test(dict(body.get("params") or {}))}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e)[:400]) from e


@app.get("/api/collector-pack")
def collector_pack(product: str, db_type: str = "sqlserver", schema_name: str = "", prefixes: str = "", companies: str = ""):
    if product not in PRODUCT_DEFAULTS:
        raise HTTPException(400, "Unknown product")
    data = offline.build_pack(product, db_type, schema_name, prefixes, companies)
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="infor360_collector_{product}_{db_type}.zip"'})


# ---------------------------------------------------------------- assessments
@app.get("/api/assessments")
def list_assessments():
    out = []
    for a in store.list_assessments():
        sc = store.load_results(a["id"]).get("scorecard")
        a["score"] = sc["score"] if sc else None
        a.pop("connection_meta", None)
        out.append(a)
    return out


@app.post("/api/assessments")
def create_assessment(body: dict = Body(...)):
    product, mode = body.get("product", "ln"), body.get("mode", "demo")
    params = dict(body.get("params") or {})
    if mode not in MODES:
        raise HTTPException(400, "Unknown mode")
    scope = [m for m in body.get("scope") or [x["id"] for x in MODULES] if m in {x["id"] for x in MODULES}]
    safe_meta = {k: v for k, v in params.items() if k in ("db_type", "host", "port", "database", "schema", "companies", "release", "custom_prefixes")}
    aid = new_id("A-")
    store.create_assessment(aid, body.get("name") or "Infor 360 assessment", body.get("client") or "", product,
                            body.get("environment") or "PROD", mode, scope, mode == "demo", safe_meta)
    if mode != "offline":
        try:
            engine.start(aid, params)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e
    return store.get_assessment(aid)


@app.post("/api/assessments/{aid}/package")
async def upload_package(aid: str, file: UploadFile = File(...)):
    _get(aid)
    data = await file.read()
    engine.start(aid, {}, package=data)
    return {"ok": True}


@app.get("/api/assessments/{aid}")
def get_assessment(aid: str):
    a = _get(aid)
    a["running"] = engine.is_running(aid)
    return a


@app.get("/api/assessments/{aid}/results")
def results(aid: str):
    _get(aid)
    return store.load_results(aid)


@app.post("/api/assessments/{aid}/rerun")
def rerun(aid: str):
    _get(aid)
    engine.rerun(aid)
    return {"ok": True}


@app.post("/api/assessments/{aid}/cancel")
def cancel(aid: str):
    engine.cancel(aid)
    return {"ok": True}


@app.delete("/api/assessments/{aid}")
def delete(aid: str):
    if engine.is_running(aid):
        raise HTTPException(409, "Assessment is running")
    store.delete_assessment(aid)
    return {"ok": True}


@app.get("/api/assessments/{aid}/findings")
def findings(aid: str):
    _get(aid)
    return store.list_findings(aid)


@app.patch("/api/assessments/{aid}/findings/{fid}")
def update_finding(aid: str, fid: str, body: dict = Body(...)):
    _get(aid)
    if body.get("status") and body["status"] not in ("Open", "Accepted", "In progress", "Resolved", "Rejected", "Risk accepted"):
        raise HTTPException(400, "Invalid status")
    store.update_finding(aid, fid, body.get("status"), body.get("owner"), body.get("comment"), body.get("actor", "consultant"))
    return {"ok": True}


@app.post("/api/assessments/{aid}/upload/{dataset}")
async def upload_dataset(aid: str, dataset: str, file: UploadFile = File(...)):
    _get(aid)
    ev = store.load_evidence(aid)
    if not ev:
        raise HTTPException(400, "Run the assessment before adding evidence")
    try:
        n = offline.merge_upload(ev, dataset, await file.read())
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    store.save_evidence(aid, ev)
    store.audit(aid, "Evidence uploaded", f"{dataset}: {n} rows from {file.filename}")
    engine.rerun(aid)
    return {"ok": True, "rows": n}


@app.post("/api/assessments/{aid}/signoff")
def signoff(aid: str, body: dict = Body(...)):
    _get(aid)
    who = (body.get("by") or "").strip()
    if not who:
        raise HTTPException(400, "Name required")
    store.update_assessment(aid, signed_off_by=who, signed_off_at=store.now(), signoff_note=body.get("note", ""))
    store.audit(aid, "Signed off", body.get("note", ""), who)
    return {"ok": True}


@app.get("/api/assessments/{aid}/evidence")
def evidence(aid: str):
    _get(aid)
    ev = store.load_evidence(aid)
    return {"summary": store.evidence_summary(aid), "query_log": ev.get("query_log", []), "meta": ev.get("meta", {})}


@app.get("/api/assessments/{aid}/audit")
def audit(aid: str):
    _get(aid)
    return store.list_audit(aid)


@app.get("/api/assessments/{aid}/export/{fmt}")
def export(aid: str, fmt: str):
    _get(aid)
    if fmt not in exporter.EXPORTS:
        raise HTTPException(400, "Unknown format")
    data, name, mime = exporter.export(aid, fmt)
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})
