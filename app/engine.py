"""Assessment orchestration: evidence -> analyzers -> persistence, in a background thread."""
from __future__ import annotations

import logging
import threading
import time
import traceback

from .analyzers import batch, customization, data, discovery, health, integration, license, process, scorecard, security, upgrade
from .analyzers.common import AnalysisContext
from .config import load_settings
from .connectors import offline
from .connectors.registry import demo_evidence, get_connector
from .core import store
from .core.models import MODULE_BY_ID, REQUIRES, RUN_ORDER, ModuleResult

log = logging.getLogger("infor360.engine")

RUNNERS = {"discovery": discovery.run, "health": health.run, "security": security.run, "license": license.run,
           "customization": customization.run, "integration": integration.run, "batch": batch.run, "data": data.run,
           "process": process.run, "upgrade": upgrade.run, "scorecard": scorecard.run}

_running: dict[str, threading.Thread] = {}
_cancel: set[str] = set()


def closure(selected: list[str]) -> list[str]:
    need = set(selected) | {"discovery", "scorecard"}
    changed = True
    while changed:
        changed = False
        for m in list(need):
            for dep in REQUIRES.get(m, []):
                if dep not in need:
                    need.add(dep)
                    changed = True
    return [m for m in RUN_ORDER if m in need]


def is_running(aid: str) -> bool:
    t = _running.get(aid)
    return bool(t and t.is_alive())


def cancel(aid: str) -> None:
    _cancel.add(aid)


def start(aid: str, params: dict, package: bytes | None = None, wait: bool = False) -> None:
    if is_running(aid):
        raise RuntimeError("Assessment already running")
    t = threading.Thread(target=_run, args=(aid, params, package), daemon=True, name=f"assess-{aid}")
    _running[aid] = t
    t.start()
    if wait:
        t.join()


def rerun(aid: str, wait: bool = False) -> None:
    if is_running(aid):
        raise RuntimeError("Assessment already running")
    t = threading.Thread(target=_analyse_only, args=(aid,), daemon=True, name=f"rerun-{aid}")
    _running[aid] = t
    t.start()
    if wait:
        t.join()


def _progress_fn(aid: str, lo: float, hi: float):
    def fn(frac, msg):
        if aid in _cancel:
            raise InterruptedError("Cancelled by user")
        f = lo + (hi - lo) * max(0.0, min(1.0, frac or 0))
        store.update_assessment(aid, progress=round(f, 3), message=str(msg)[:200])
    return fn


def _run(aid: str, params: dict, package: bytes | None) -> None:
    a = store.get_assessment(aid)
    try:
        store.update_assessment(aid, status="Running", progress=0.01, message="Starting")
        mode = a["mode"]
        store.audit(aid, "Run started", f"mode: {mode}")
        p = _progress_fn(aid, 0.0, 0.6)
        if mode == "demo":
            p(0.5, "Loading the demo estate (Harbor Valley Industries, fictional)")
            evidence = demo_evidence(a["product"])
            time.sleep(0.3)
        elif mode == "offline":
            p(0.2, "Reading the offline collector package")
            evidence = offline.load_package(a["product"], package or b"")
            store.audit(aid, "Evidence imported", "offline collector package")
        else:
            evidence = get_connector(a["product"], mode).extract(params, p)
        if params.get("release"):
            evidence.setdefault("meta", {})["release"] = params["release"]
        for k in ("password", "ionapi", "sask"):
            params.pop(k, None)
        store.save_evidence(aid, evidence)
        store.update_assessment(aid, release=(evidence.get("meta") or {}).get("release", ""))
        _analyse(aid, evidence, 0.6)
    except InterruptedError:
        store.update_assessment(aid, status="Cancelled", message="Cancelled by user")
        store.audit(aid, "Run cancelled")
    except Exception as e:  # noqa: BLE001
        log.exception("Assessment %s failed", aid)
        store.update_assessment(aid, status="Failed", message=str(e)[:400])
        store.audit(aid, "Run failed", traceback.format_exc()[-1500:])
    finally:
        params.clear()
        _cancel.discard(aid)


def _analyse_only(aid: str) -> None:
    try:
        evidence = store.load_evidence(aid)
        if not evidence:
            raise RuntimeError("No evidence stored for this assessment - run it first")
        store.update_assessment(aid, status="Running", progress=0.05, message="Re-running analysis on stored evidence")
        store.audit(aid, "Re-run analysis")
        _analyse(aid, evidence, 0.05)
    except InterruptedError:
        store.update_assessment(aid, status="Cancelled", message="Cancelled by user")
    except Exception as e:  # noqa: BLE001
        log.exception("Re-run failed")
        store.update_assessment(aid, status="Failed", message=str(e)[:400])
    finally:
        _cancel.discard(aid)


def analyse(assessment: dict, evidence: dict, settings: dict | None = None) -> dict[str, ModuleResult]:
    """Pure analysis (no persistence) - used by the engine and the tests."""
    ctx = AnalysisContext(assessment, evidence, settings or load_settings())
    for m in closure(assessment.get("scope") or RUN_ORDER):
        ctx.results[m] = _safe(m, ctx)
    return ctx.results


def _safe(m: str, ctx: AnalysisContext) -> ModuleResult:
    try:
        return RUNNERS[m](ctx)
    except InterruptedError:
        raise
    except Exception as e:  # noqa: BLE001 - one module's failure must not stop the assessment
        log.exception("Module %s failed", m)
        res = ModuleResult(m)
        res.summary = f"This module could not complete on the collected evidence ({type(e).__name__}: {e}). Other modules are unaffected."
        res.gaps.append(f"Analysis error: {type(e).__name__}: {e}")
        res.extra["error"] = traceback.format_exc()[-1200:]
        return res


def _analyse(aid: str, evidence: dict, start: float) -> None:
    a = store.get_assessment(aid)
    ctx = AnalysisContext(a, evidence, load_settings())
    modules = closure(a["scope"])
    span = (0.98 - start) / max(1, len(modules))
    failed = []
    for i, m in enumerate(modules):
        p = _progress_fn(aid, start + i * span, start + (i + 1) * span)
        p(0.0, f"Analysing: {MODULE_BY_ID[m]['name']}")
        res = _safe(m, ctx)
        if res.extra.get("error"):
            failed.append(MODULE_BY_ID[m]["name"])
            store.audit(aid, f"Module failed: {MODULE_BY_ID[m]['name']}", res.extra["error"])
        ctx.results[m] = res
        store.save_result(aid, m, res.to_dict())
    sc = ctx.results.get("scorecard")
    store.update_assessment(aid, status="Completed", progress=1.0,
                            message=f"Completed: {len(modules)} modules" + (f", 360 score {sc.score:.0f}" if sc and sc.score is not None else "")
                            + (f"; could not complete: {', '.join(failed)}" if failed else ""))
    store.audit(aid, "Run completed", f"modules: {', '.join(modules)}")
