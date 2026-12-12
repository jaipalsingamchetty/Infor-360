# Infor ERP Assessment 360

A local, read-only assessment tool for Infor ERP estates, built on the same model as the EBS Assessment platform.
It connects to **Infor LN**, **Infor M3** or **Infor CloudSuite Industrial (SyteLine / CSI)**, collects evidence,
runs 11 assessment modules and produces a scored **360-degree view** with findings, a CloudSuite readiness verdict,
an indicative effort estimate and a roadmap. Infor Lawson / CloudSuite Financials is registered as a roadmap product.

Nothing is ever written to the ERP: every database statement passes a read-only guard (single `SELECT` / `WITH`
only), ION API access is `GET` plus Data Lake Compass queries, and passwords and ION API secrets are used for the run
and discarded.

## 1. Start it

Requirements: Python 3.10+ (python.org, tick **Add python.exe to PATH**).

| Platform | How |
|---|---|
| Windows | Double-click `start.py`, or run `py start.py` |
| macOS / Linux / WSL | `python3 start.py` |

The first run creates a private `.venv` and installs the requirements. The browser opens at
`http://127.0.0.1:8765`; the server only accepts connections from this computer. Options:
`py start.py --port 9000 --no-browser`. Behind a proxy set `HTTPS_PROXY` first. On an air-gapped laptop put wheel files
in a `wheels\` folder next to `start.py` (`pip download -r requirements.txt -d wheels` on a connected machine).

Pick **New assessment > Demo estate** to see every screen populated with a fictional LN, M3 or CSI estate.

## 2. Four ways to collect evidence

| Mode | When to use | What the client provides |
|---|---|---|
| **Database** | On-premises LN / M3 / CSI and your laptop can reach the database (VPN or client network) | Read-only database login (`sql/create_readonly_user_*.sql`) |
| **ION API** | CloudSuite multi-tenant, or on-premises Infor OS | A *Backend Service* `.ionapi` file from ION API > Authorized Apps, with Data Lake access |
| **Offline package** | No network route, or remote access is not allowed | Their DBA runs the collector pack and returns a zip of CSV files |
| **Demo estate** | Demos and training | Nothing |

**Database.** SQL Server (pyodbc with Microsoft ODBC Driver 17/18, or pymssql), Oracle (python-oracledb thin mode, no
client needed) and Db2 / IBM i (pyodbc with IBM i Access ODBC, or ibm_db). `start.py` installs pyodbc and oracledb
best-effort; the app starts without them. **Test connection** probes one query per evidence area; **Test all queries**
runs the whole catalogue and shows status, rows and errors per query.

**ION API.** Authenticates with the service-account keys in the `.ionapi` file (OAuth 2.0), then reads:
the Data Lake with Compass SQL (same query catalogue, without the schema prefix and, for LN, without the company
suffix), users with last-login dates from Infor Federation Services, and (M3) MI programs over `m3api-rest`. Routes
are in `config/ionapi_endpoints.json` so they can be adjusted per tenant.

**Offline collector pack.** New assessment > Offline package > *Download collector pack*. The zip contains every
query as a `.sql` file already filled in for the chosen database and schema, `collect_sqlserver.ps1` (Invoke-Sqlcmd),
`collect.sh`, the read-only user script, a README for the DBA and SHA-256 checksums. Upload the returned zip to run.

**Filling gaps by hand.** Some evidence lives outside the ERP database (MAK modifications and XtendM3 extensions,
MEC partner agreements, ION document flows, IFS users). Evidence & gaps > *Add evidence from a file* accepts a CSV in
the normalised format for any dataset (columns are shown on screen and in `app/connectors/schema.py`) and re-runs the
analysis.

## 3. Modules

| # | Module | What it does |
|---|---|---|
| 1 | Landscape Discovery | Release, components, companies, sites / warehouses / facilities, installed modules, evidence collection log |
| 2 | Platform Health & Currency | Application release and database support position (`config/release_kb.json`), batch reliability, data housekeeping, security configuration |
| 3 | Security, Access & SoD | Dormant, never-used, generic and super-user accounts; security parameters; 15 SoD conflict rules evaluated per role and per user from sessions / programs / forms (`config/sod_rules.json`) |
| 4 | License & Utilisation | Named users by licence type vs use, reclaimable licences, installed modules with no activity |
| 5 | Customization & Extensions | VRC / MAK / vendor-level modifications vs upgrade-safe extensions and configuration; complexity, usage, dispositions (retire, replace, rebuild, retain) and the multi-tenant route per object; custom database objects |
| 6 | Integration Landscape | ION BODs and APIs, MEC, EDI, web services, file and DB-link interfaces: volumes, error rates, legacy point-to-point, integration map (Mermaid) |
| 7 | Batch, Jobs & Performance | Job / background-task failure rates, long runners, heavy jobs in business hours, blocked and stale jobs |
| 8 | Data Quality & Volumes | Duplicate and incomplete master data per company, largest tables, archive candidates |
| 9 | Process Utilisation | Order-to-Cash, Procure-to-Pay, Plan-to-Produce, Record-to-Report, Warehouse, Service volumes and trend; customization intensity per process; GL automation |
| 10 | CloudSuite & Upgrade Readiness | Blockers for multi-tenant CloudSuite, remediation items, readiness verdict, parametric effort and cost, phased roadmap |
| 11 | 360 Scorecard & Roadmap | Weighted roll-up of the nine scored dimensions (radar), top risks, quick wins, executive narrative |

Plus: **Findings register** (status, owner, comment; decisions survive a re-run), **Evidence & gaps**, **Sign-off &
audit trail** and **Export**.

**Re-run analysis** recomputes everything from the stored evidence; nothing is collected again. Use it after changing
thresholds, weights or rates in **Settings** or after uploading extra evidence.

## 4. Deliverables

- Interactive HTML report: one self-contained file (sortable tables, filters, SVG charts, findings register), no server or internet needed
- Assessment workbook (.xlsx): summary, findings and every result table on its own sheet
- Assessment report (.docx): executive summary, module results, findings and recommendations, method and limitations
- Raw results (.json)

Copies are kept in `data/outputs/<assessment id>`.

## 5. Query catalogues and verification

The SQL per product is in `app/connectors/queries/` (`ln.py`, `m3.py`, `csi.py`, plus `common.py` for database-dictionary
queries). Each query returns rows already shaped as a normalised dataset, so the analyzers are identical across
products. Notes:

- **LN** stores each table once per company (`ttdsls400100` = sales orders of company 100); queries flagged
  `per_company` run for every company found in `tttaad100000` (or the companies you list).
- **M3** data is in `MVXJDTA` with numeric `YYYYMMDD` dates; users and function security are in the CMN* tables.
- **CSI** application tables end in `_mst`; users and permissions are in `UserNames`, `UserGroupMap`, `AccountAuthorizations`; background tasks in `BGTaskHistory`.
- **Version fallbacks.** Every query that varies by release has `ALTERNATIVES` (bottom of each product file): other
  SQL, or `auto` variants that first read the table's real column names and pick from candidate lists, or count
  documents on whichever date column exists. Older and newer releases (Baan IV to LN 10.x / CloudSuite, M3 13.x / CE,
  SyteLine 8 to CSI 10 / CloudSuite) and all supported databases plus the Data Lake are covered by one catalogue. The
  query log and **Test all queries** show which variant and which columns were used. The offline collector pack
  includes the fallbacks as `<query>__altN.sql` (whole-table exports) and maps their columns on import.
- With the ION API connector the release defaults to CloudSuite (multi-tenant); for on-premises enter the release on
  the connection page so platform currency is scored.
- Queries flagged `verify: True` (mainly LN tools / VRC dictionary tables, security tables and some job tables) have
  table or column names that vary by release. Run **Test all queries** on the first client and adjust the catalogue
  where needed. A failing query never stops a run: it becomes an evidence gap naming the query and the error.

## 6. Scoring

Every module scores 0-100 (higher is healthier). Thresholds (dormant days, failure rates, long-job minutes, data-quality
tolerance, archive limits), the 360 weights and the estimation rates are under **Settings**. The SoD screen and the
effort estimate are indicative: confirm SoD with a GRC tool and calibrate unit rates with your own delivery history
before quoting figures. Release support positions in `config/release_kb.json` are a starting point; check them
against Infor's current lifecycle policy.

## 7. Development

```
pip install -r requirements-dev.txt
pytest -q
```

Layout: `app/connectors` (database, ION API, offline, demo, query catalogues), `app/analyzers` (one file per module),
`app/reports` (HTML, Excel, Word, JSON), `app/static` (single-page UI, no external libraries), `config/` (release, SoD
and ION API reference data), `sql/` (read-only account scripts).
