"""Connector registry: product x connection mode."""
from __future__ import annotations

from ..core.models import PRODUCTS
from .base import BaseConnector

MODES = {
    "database": "Direct database (read-only SQL: SQL Server, Oracle, Db2)",
    "ionapi": "Infor OS / ION API (CloudSuite: Data Lake Compass, IFS, M3 MI)",
    "offline": "Offline collector package (client DBA runs the SQL pack)",
    "demo": "Demo estate (fictional)",
}


def get_connector(product: str, mode: str) -> BaseConnector:
    if product not in PRODUCTS or PRODUCTS[product]["status"] != "available":
        raise ValueError(f"{PRODUCTS.get(product, {}).get('name', product)} is on the roadmap and not yet available")
    if mode == "database":
        from .database import DatabaseConnector
        return DatabaseConnector(product)
    if mode == "ionapi":
        from .ionapi import IONAPIConnector
        return IONAPIConnector(product)
    raise ValueError(f"Mode '{mode}' has no live connector")


def demo_evidence(product: str) -> dict:
    from . import demo
    return demo.build(product)


def product_catalogue() -> list[dict]:
    return [{"id": k, **v} for k, v in PRODUCTS.items()]
