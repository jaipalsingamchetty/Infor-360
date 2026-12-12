"""Offline evidence: collector pack generation and import of the returned zip.

When the consultant's laptop cannot reach the database or ION API, the client's DBA runs the collector pack:
  * ``queries/<key>.sql``  - every catalogue query, already filled in for the chosen database and schema
  * ``collect_sqlserver.ps1`` - runs them all with Invoke-Sqlcmd / sqlcmd and writes ``<key>.csv`` files
  * ``collect.sh`` - the same for sqlcmd / sqlplus / db2 on Linux
  * ``README.txt`` and a SHA-256 manifest
The DBA returns a zip of the CSV files. Any ``<dataset>.csv`` in the normalised format (see schema.DATASETS) is
accepted too, so gaps such as MEC maps or XtendM3 extensions can be filled from exports.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from datetime import date

from . import schema
from .base import PRODUCT_DEFAULTS, SQLCatalogueRunner, assemble, assert_read_only, fill
from .queries import queries_for, sql_for

README = """Infor ERP Assessment 360 - offline collector pack
Product: {product}   Database: {db}   Schema: {schema}   Generated: {today}

What this does
  Every file in queries/ is a single read-only SELECT statement. Nothing is written to the database.
  Run them with a read-only account (see create_readonly_user_*.sql) and save each result as <name>.csv
  (comma separated, header row, UTF-8) in an output folder, then zip that folder and return it.

How to run
  SQL Server : powershell -ExecutionPolicy Bypass -File collect_sqlserver.ps1 -Server HOST -Database DB [-User U]
  Linux/Unix : bash collect.sh   (edit the connection line at the top first)
  Manually   : open each .sql file in SSMS / SQL Developer / ACS, run it, export the grid as <name>.csv

{per_company}
A query that fails (for example a table that does not exist on this release) can simply be skipped:
the assessment reports it as an evidence gap.

What is NOT collected: passwords, personal data beyond user id / name / status / last login, transactional amounts.
"""

PS1 = r"""param([Parameter(Mandatory=$true)][string]$Server,[Parameter(Mandatory=$true)][string]$Database,[string]$User="",[string]$Out=".\output")
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$pw = $null
if ($User) { $sec = Read-Host -AsSecureString "Password for $User"; $pw = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)) }
Get-ChildItem .\queries\*.sql | ForEach-Object {
  $name = $_.BaseName
  try {
    $q = Get-Content $_.FullName -Raw
    if ($User) { $rows = Invoke-Sqlcmd -ServerInstance $Server -Database $Database -Username $User -Password $pw -Query $q -QueryTimeout 600 -ApplicationIntent ReadOnly -TrustServerCertificate }
    else { $rows = Invoke-Sqlcmd -ServerInstance $Server -Database $Database -Query $q -QueryTimeout 600 -ApplicationIntent ReadOnly -TrustServerCertificate }
    $rows | Select-Object * -ExcludeProperty RowError,RowState,Table,ItemArray,HasErrors | Export-Csv -NoTypeInformation -Encoding UTF8 "$Out\$name.csv"
    Write-Host "OK    $name"
  } catch { Write-Host "SKIP  $name : $($_.Exception.Message)"; "$name : $($_.Exception.Message)" | Add-Content "$Out\_errors.txt" }
}
Compress-Archive -Force -Path "$Out\*" -DestinationPath ".\infor360_evidence.zip"
Write-Host "Return infor360_evidence.zip to the assessment team."
"""

SH = """#!/bin/sh
# Edit ONE of the following lines for your database, then: bash collect.sh
# SQL Server : RUN='sqlcmd -S HOST -d DATABASE -U USER -P PASSWORD -s, -W -h -1 -i'
# Oracle     : (use SQL Developer / SQLcl:  sql USER/PASSWORD@HOST:1521/SERVICE @queries/<name>.sql with SET SQLFORMAT CSV)
# Db2        : RUN='db2 -x -tf'
RUN="${RUN:-sqlcmd -S HOST -d DATABASE -E -s, -W -i}"
mkdir -p output
for f in queries/*.sql; do
  n=$(basename "$f" .sql)
  if $RUN "$f" > "output/$n.csv" 2> "output/$n.err"; then echo "OK    $n"; rm -f "output/$n.err"; else echo "SKIP  $n"; fi
done
(cd output && zip -q ../infor360_evidence.zip *.csv)
echo "Return infor360_evidence.zip to the assessment team."
"""


def build_pack(product: str, db_type: str, schema_name: str = "", custom_prefixes: str = "", companies: str = "") -> bytes:
    dflt = PRODUCT_DEFAULTS.get(product, {})
    params = {"schema": schema_name or dflt.get("schema", ""), "custom_prefixes": custom_prefixes or dflt.get("custom_prefixes", "")}
    runner = SQLCatalogueRunner(product, db_type, lambda s: [], params)
    buf = io.BytesIO()
    manifest = []
    cos = [c.strip().zfill(3) for c in companies.split(",") if c.strip()] if companies else []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def add(name, text):
            data = text.encode("utf-8")
            z.writestr(name, data)
            manifest.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
        for q in queries_for(product):
            raw = sql_for(q, db_type)
            if not raw:
                continue
            targets = [(q["key"], {})]
            if q.get("per_company"):
                targets = [(f"{q['key']}__{co}", {"co": co}) for co in (cos or ["{co}"])]
            # version fallbacks: 'auto: rows' variants export the whole table; columns are mapped on import
            for i, alt in enumerate(q.get("alternatives", []), 1):
                if alt.get("auto") != "rows":
                    continue
                alt_targets = [(f"{q['key']}__alt{i}", {})] if not q.get("per_company") else \
                    [(f"{q['key']}__alt{i}__{co}", {"co": co}) for co in (cos or ["{co}"])]
                for name, extra in alt_targets:
                    sql = fill(f"SELECT * FROM {alt['table']}", {**runner.values, **extra})
                    add(f"queries/{name}.sql", f"-- {q['desc']} - fallback for other releases ({alt.get('label', '')}); "
                                               f"run only if {q['key']} fails\n-- dataset: {q['dataset']}\n{sql}\n")
            for name, extra in targets:
                sql = fill(raw, {**runner.values, **extra}).strip()
                if "{co}" not in sql:
                    assert_read_only(sql)
                header = f"-- {q['desc']}\n-- dataset: {q['dataset']}{'  (VERIFY table/column names for your release)' if q.get('verify') else ''}\n"
                add(f"queries/{name}.sql", header + sql + "\n")
        pc = ("LN: queries ending __<company> are per company. " + ("Generated for companies " + ", ".join(cos) + "."
              if cos else "No companies were given, so replace {co} with each company number (for example 100) and save as <name>__<co>.csv."))
        add("README.txt", README.format(product=product, db=db_type, schema=params["schema"], today=date.today().isoformat(),
                                        per_company=pc if product == "ln" else ""))
        if db_type == "sqlserver":
            add("collect_sqlserver.ps1", PS1)
        add("collect.sh", SH)
        from ..config import ROOT
        for f in (ROOT / "sql").glob(f"create_readonly_user_{db_type}*.sql"):
            add(f.name, f.read_text(encoding="utf-8"))
        z.writestr("SHA256SUMS.txt", "\n".join(manifest) + "\n")
    return buf.getvalue()


def _read_csv(data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [dict(r) for r in csv.DictReader(io.StringIO(text), dialect=dialect)]


def load_package(product: str, data: bytes) -> dict:
    """Read a returned zip (or a single CSV) and build the evidence snapshot."""
    qmap = {q["key"]: q for q in queries_for(product)}
    by_key = {k: q["dataset"] for k, q in qmap.items()}
    raw: dict[str, list] = {k: [] for k in schema.DATASETS}
    log = []
    files: list[tuple[str, bytes]] = []
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if n.lower().endswith(".csv") and not n.startswith("__MACOSX"):
                    if z.getinfo(n).file_size > 500_000_000:
                        raise ValueError(f"{n} is larger than 500 MB")
                    files.append((n.rsplit("/", 1)[-1], z.read(n)))
    else:
        raise ValueError("Upload the zip returned by the collector pack")
    for name, blob in files:
        stem = name[:-4]
        parts = stem.split("__")
        key = parts[0]
        alt = next((int(p_[3:]) for p_ in parts[1:] if re.fullmatch(r"alt\d+", p_)), None)
        co = next((p_ for p_ in parts[1:] if not re.fullmatch(r"alt\d+", p_)), "")
        ds = by_key.get(key) or (key if key in schema.DATASETS else None)
        if not ds:
            log.append({"key": stem, "dataset": "", "status": "skipped", "rows": 0, "ms": 0, "error": "unknown file name", "verify": False})
            continue
        try:
            rows = _read_csv(blob)
            if alt:
                rows = map_alternative(qmap[key]["alternatives"][alt - 1], rows, co)
            if co and ds in ("transactions", "data_quality", "sites"):
                for r in rows:
                    r.setdefault("company", co)
            raw[ds] += rows
            log.append({"key": stem, "dataset": ds, "status": "ok", "rows": len(rows), "ms": 0, "error": "", "verify": False})
        except Exception as e:  # noqa: BLE001
            log.append({"key": stem, "dataset": ds, "status": "error", "rows": 0, "ms": 0, "error": str(e)[:200], "verify": False})
    ev = assemble(raw, log)
    ev["meta"] = {"product": product, "source": "offline collector package"}
    return ev


def map_alternative(spec: dict, rows: list[dict], co: str = "") -> list[dict]:
    """Map a whole-table export onto a dataset using the alternative's candidate column lists (offline fallback)."""
    from datetime import date, timedelta
    if not rows:
        return []
    have = {k.lower(): k for k in rows[0].keys()}
    chosen = {out: next((have[c.lower()] for c in cands if c.lower() in have), None) for out, cands in spec["cols"].items()}
    if any(chosen.get(r) is None for r in spec.get("required", [])):
        raise ValueError(f"none of the expected columns found ({spec.get('label', '')})")
    out = []
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    for r in rows:
        d = {o: (r.get(c, "") if c else "") for o, c in chosen.items()}
        if "{nonblank:owner}" in spec.get("where", "") and (not str(d.get("owner", "")).strip() or "stnd" in str(d.get("owner", ""))):
            continue
        if "{col:started}" in spec.get("where", "") and str(d.get("started", ""))[:10] < cutoff:
            continue
        for col, m in spec.get("map_values", {}).items():
            k = str(d.get(col, "")).strip()
            d[col] = m.get(k, m.get("*", d.get(col, "")))
        for col, val in spec.get("const_rows", {}).items():
            d[col] = str(val).replace("{co}", co)
        out.append(d)
    return out


def merge_upload(evidence: dict, dataset: str, data: bytes) -> int:
    """Add a hand-made <dataset>.csv (e.g. MEC map list, XtendM3 extensions) to stored evidence."""
    if dataset not in schema.DATASETS:
        raise ValueError(f"Unknown dataset '{dataset}'")
    rows = schema.normalise(dataset, _read_csv(data))
    evidence[dataset] = (evidence.get(dataset) or []) + rows
    evidence.setdefault("query_log", []).append({"key": f"upload:{dataset}", "dataset": dataset, "status": "ok", "rows": len(rows),
                                                 "ms": 0, "error": "", "verify": False})
    return len(rows)


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)[:80]
