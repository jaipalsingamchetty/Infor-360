"""Shared analysis context and helpers."""
from __future__ import annotations

from datetime import date, datetime

from ..config import load_config
from ..core.models import ModuleResult  # noqa: F401  (re-exported for analyzers)


class AnalysisContext:
    def __init__(self, assessment: dict, evidence: dict, settings: dict):
        self.a = assessment
        self.product = assessment["product"]
        self.ev = evidence
        self.settings = settings
        self.th = settings["thresholds"]
        self.results: dict[str, ModuleResult] = {}
        self.today = date.today()
        self._cfg: dict = {}

    def rows(self, key: str) -> list[dict]:
        return self.ev.get(key) or []

    def meta(self) -> dict:
        return self.ev.get("meta") or {}

    def cfg(self, name: str):
        if name not in self._cfg:
            self._cfg[name] = load_config(name)
        return self._cfg[name]

    def gap_if_empty(self, res: ModuleResult, key: str, what: str) -> bool:
        """Record an evidence gap when a dataset is empty; returns True if data is present."""
        if self.rows(key):
            return True
        failed = [q for q in self.ev.get("query_log", []) if q.get("dataset") == key and q.get("status") == "error"]
        why = f" ({failed[0]['key']}: {failed[0]['error'][:140]})" if failed else ""
        res.gaps.append(f"No {what} evidence{why}. Upload '{key}.csv' or grant read access to complete this view.")
        return False

    def days_since(self, d: str) -> int | None:
        if not d:
            return None
        try:
            return (self.today - datetime.fromisoformat(str(d)[:10]).date()).days
        except ValueError:
            return None


def pct(a: float, b: float) -> float:
    return round(100.0 * a / b, 1) if b else 0.0


def fmt(n) -> str:
    if isinstance(n, float) and not n.is_integer():
        return f"{n:,.1f}"
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return str(n)


def top(rows: list, key, n: int = 10, reverse: bool = True) -> list:
    return sorted(rows, key=key, reverse=reverse)[:n]
