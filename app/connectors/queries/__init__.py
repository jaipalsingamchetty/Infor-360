"""Read-only query catalogues per Infor product.

Every query returns rows already shaped as one of the normalised evidence datasets (see ``schema.DATASETS``):
column aliases are the normalised column names. Placeholders are filled by the connector:

    {s}       schema / owner prefix with trailing dot (e.g. ``dbo.``, ``BAANDB.``, ``MVXJDTA.``), may be empty
    {co}      LN company number (3 digits); queries flagged ``per_company`` run once per company
    {cono}    M3 company number (CONO)
    {d12}     date literal 12 months ago, in the dialect of the target database
    {d24}     date literal 24 months ago
    {d30}     date literal 30 days ago
    {n12}     the same date as a YYYYMMDD number (M3 stores dates as numbers)
    {n24}     24 months ago as YYYYMMDD
    {n30}     30 days ago as YYYYMMDD
    {top}     row limit clause start (``TOP 5000`` on SQL Server, empty elsewhere)
    {limit}   row limit clause end (``FETCH FIRST 5000 ROWS ONLY`` on Oracle / Db2, empty on SQL Server)

``sql`` may be a string (all dialects) or a dict keyed by ``sqlserver`` / ``oracle`` / ``db2`` with ``default`` as fallback.
``verify: True`` marks queries whose table or column names vary by release or customer and should be confirmed
with the query self-test (Connect > Test queries) before relying on the result. A failing query never stops the run:
it is logged and reported as an evidence gap.
"""
from __future__ import annotations

from . import common, csi, ln, m3

CATALOGUES = {"ln": ln.QUERIES, "m3": m3.QUERIES, "csi": csi.QUERIES}


def queries_for(product: str) -> list[dict]:
    return list(CATALOGUES.get(product, [])) + list(common.QUERIES)


def sql_for(q: dict, dialect: str) -> str:
    """Pick the SQL text for a dialect: ``sql_<dialect>``, then (Db2 only) ``sql_oracle`` since both use ``||`` and
    ANSI functions, then a dict entry, then the plain string."""
    for k in (f"sql_{dialect}",) + (("sql_oracle",) if dialect == "db2" else ()):
        if q.get(k):
            return q[k]
    s = q["sql"]
    if isinstance(s, str):
        return s
    return s.get(dialect) or (s.get("oracle") if dialect == "db2" else "") or s.get("default", "")
