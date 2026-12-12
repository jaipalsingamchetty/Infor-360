"""Paths, application settings and secret handling."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

APP_NAME = "Infor ERP Assessment 360"
APP_VERSION = "1.0.0"

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("INFOR360_DATA", ROOT / "data"))
CONFIG_DIR = ROOT / "config"
STATIC_DIR = ROOT / "app" / "static"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "infor360.db"
SETTINGS_PATH = DATA_DIR / "settings.json"
LOG_PATH = DATA_DIR / "infor360.log"

for _d in (DATA_DIR, OUTPUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULT_SETTINGS = {
    "thresholds": {
        "dormant_days": 90,             # user without a login for this long counts as dormant
        "job_failure_rate_pct": 5,      # job failure rate above this is a finding
        "long_job_minutes": 60,         # average runtime above this is "long running"
        "interface_error_rate_pct": 2,  # interface/BOD error rate above this is a finding
        "data_quality_fail_pct": 3,     # data-quality rule failure rate above this is a finding
        "large_table_rows": 20_000_000, # archive candidate
        "history_years": 7,             # transactional history beyond this is an archive candidate
    },
    "weights": {                         # 360 scorecard weights per dimension (normalised at run time)
        "health": 15, "security": 15, "license": 8, "customization": 15, "integration": 10,
        "batch": 8, "data": 12, "process": 7, "upgrade": 10,
    },
    "estimation": {                      # indicative effort model for the modernisation estimate (person-days)
        "per_customization": {"Low": 2, "Medium": 6, "High": 15, "Very High": 30},
        "per_interface": {"Low": 3, "Medium": 8, "High": 18},
        "per_data_object": 4,
        "per_report": 1.5,
        "base_programme_days": 120,
        "day_rate": 900,
        "contingency_pct": 20,
    },
    "llm": {"provider": "none", "model": "", "base_url": "", "max_calls": 20, "redact": True},
    "reference": {"custom_prefixes": "X,Y,Z,Q,CUS,ZZ", "generic_accounts": "ADMIN,TEST,TRAINING,GUEST,INTERFACE,BATCH,SUPPORT,TEMP,DEMO,SHARED"},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings() -> dict:
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    return _merge(DEFAULT_SETTINGS, saved)


def save_settings(s: dict) -> dict:
    merged = _merge(DEFAULT_SETTINGS, s)
    SETTINGS_PATH.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged


def load_config(name: str) -> dict | list:
    return json.loads((CONFIG_DIR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- secrets
# Secrets (LLM keys) go to the OS keyring when available, otherwise they live in memory for the session.
# Database passwords and ION API secrets are never stored: they are used for the run and discarded.
_mem_secrets: dict[str, str] = {}


def set_secret(name: str, value: str) -> None:
    try:
        import keyring  # type: ignore
        keyring.set_password(APP_NAME, name, value)
    except Exception:  # noqa: BLE001
        _mem_secrets[name] = value


def get_secret(name: str) -> str:
    try:
        import keyring  # type: ignore
        v = keyring.get_password(APP_NAME, name)
        if v:
            return v
    except Exception:  # noqa: BLE001
        pass
    return _mem_secrets.get(name, "")
