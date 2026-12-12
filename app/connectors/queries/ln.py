"""Infor LN / Baan query catalogue.

LN stores each table once per company: ``t<package><module><number><company>``, for example ``ttccom100100`` is
business partners (tccom100) of company 100. Tools tables live in company 000 (``tttaad200000`` = user data).
Columns are prefixed ``t_``. Queries flagged ``per_company`` run for every company in ``companies``.
Development (VRC) dictionary tables are under package ``tt`` module ``adv``; their layout differs between Baan IV,
Baan V and LN, so those queries are flagged ``verify``.
"""

QUERIES = [
    # ---------------------------------------------------------------- landscape
    {"key": "companies", "dataset": "companies", "desc": "Logistic / financial companies (ttaad100)",
     "sql": "SELECT t_comp AS company, t_desc AS name, '' AS currency, 'Active' AS status FROM {s}tttaad100000"},
    {"key": "sites", "dataset": "sites", "desc": "Warehouses per company (tcmcs003)", "per_company": True,
     "sql": "SELECT t_cwar AS site, t_dsca AS name, 'Warehouse' AS type, '{co}' AS company FROM {s}ttcmcs003{co}"},
    {"key": "versions_ln", "dataset": "versions", "desc": "Installed package VRCs (ttadv111)", "verify": True,
     "sql": "SELECT 'Package VRC ' + t_cpac AS component, t_vers + '.' + t_rele + '.' + t_cust AS version, t_desc AS notes FROM {s}tttadv111000",
     "sql_oracle": "SELECT 'Package VRC ' || t_cpac AS component, t_vers || '.' || t_rele || '.' || t_cust AS version, t_desc AS notes FROM {s}tttadv111000"},

    # ---------------------------------------------------------------- security
    {"key": "users", "dataset": "users", "desc": "LN users (ttaad200 user data)", "verify": True,
     "sql": """SELECT t_user AS user_id, t_name AS name,
                 CASE WHEN t_actv = 2 THEN 'Inactive' ELSE 'Active' END AS status,
                 CASE t_ltyp WHEN 1 THEN 'Full' WHEN 2 THEN 'Limited' WHEN 3 THEN 'Service' ELSE 'Unknown' END AS user_type,
                 '' AS last_login, CASE WHEN t_suus = 1 THEN 1 ELSE 0 END AS is_admin
               FROM {s}tttaad200000"""},
    {"key": "user_roles", "dataset": "user_roles", "desc": "Roles granted to users (ttams user-role relations)", "verify": True,
     "sql": "SELECT t_user AS user_id, t_role AS role FROM {s}tttams110000"},
    {"key": "role_functions", "dataset": "role_functions", "desc": "Session authorisations per role (ttams session authorisations)", "verify": True,
     "sql": """SELECT r.t_role AS role, r.t_sess AS [function], '' AS function_desc, SUBSTRING(r.t_sess,1,5) AS area
               FROM {s}tttams200000 r WHERE r.t_auth <> 0""",
     "sql_oracle": """SELECT r.t_role AS role, r.t_sess AS "function", '' AS function_desc, SUBSTR(r.t_sess,1,5) AS area
               FROM {s}tttams200000 r WHERE r.t_auth <> 0"""},

    # ---------------------------------------------------------------- customization (VRC dictionary)
    {"key": "cust_sessions", "dataset": "customizations", "desc": "Sessions in customer VRCs (ttadv200)", "verify": True,
     "sql": """SELECT t_cpac + t_cmod + t_sess AS object_id, t_sess AS name, 'Session' AS type, 'Modification' AS layer,
                 t_cmod AS area, t_vers + '.' + t_rele + '.' + t_cust AS owner, 0 AS lines, '' AS modified, '' AS last_used,
                 1 AS touches_standard, t_desc AS description
               FROM {s}tttadv200000 WHERE t_cust <> '' AND t_cust NOT LIKE 'std%'""",
     "sql_oracle": """SELECT t_cpac || t_cmod || t_sess AS object_id, t_sess AS name, 'Session' AS type, 'Modification' AS layer,
                 t_cmod AS area, t_vers || '.' || t_rele || '.' || t_cust AS owner, 0 AS lines, '' AS modified, '' AS last_used,
                 1 AS touches_standard, t_desc AS description
               FROM {s}tttadv200000 WHERE TRIM(t_cust) IS NOT NULL"""},
    {"key": "cust_scripts", "dataset": "customizations", "desc": "Program scripts / DAL in customer VRCs (ttadv230)", "verify": True,
     "sql": """SELECT t_cpac + t_cmod + t_cpro AS object_id, t_cpro AS name,
                 CASE WHEN t_cpro LIKE '%dal%' THEN 'DAL' ELSE 'Script' END AS type, 'Modification' AS layer,
                 t_cmod AS area, t_vers + '.' + t_rele + '.' + t_cust AS owner, 0 AS lines, '' AS modified, '' AS last_used,
                 1 AS touches_standard, t_desc AS description
               FROM {s}tttadv230000 WHERE t_cust <> ''"""},
    {"key": "cust_reports", "dataset": "customizations", "desc": "Reports in customer VRCs (ttadv300)", "verify": True,
     "sql": """SELECT t_cpac + t_cmod + t_repo AS object_id, t_repo AS name, 'Report' AS type, 'Modification' AS layer,
                 t_cmod AS area, t_vers + '.' + t_rele + '.' + t_cust AS owner, 0 AS lines, '' AS modified, '' AS last_used,
                 1 AS touches_standard, t_desc AS description
               FROM {s}tttadv300000 WHERE t_cust <> ''"""},
    {"key": "cust_tables", "dataset": "customizations", "desc": "Table definitions in customer VRCs (ttadv420)", "verify": True,
     "sql": """SELECT t_cpac + t_cmod + t_flno AS object_id, t_cpac + t_cmod + t_flno AS name, 'Table' AS type, 'Data' AS layer,
                 t_cmod AS area, t_vers + '.' + t_rele + '.' + t_cust AS owner, 0 AS lines, '' AS modified, '' AS last_used,
                 0 AS touches_standard, t_desc AS description
               FROM {s}tttadv420000 WHERE t_cust <> ''"""},

    # ---------------------------------------------------------------- batch
    {"key": "jobs", "dataset": "jobs", "desc": "Job data (ttaad500) with last run", "verify": True,
     "sql": """SELECT t_cjob AS job, t_desc AS description, '' AS schedule,
                 CASE t_stat WHEN 1 THEN 'Free' WHEN 2 THEN 'Waiting' WHEN 3 THEN 'Running' WHEN 4 THEN 'Blocked' WHEN 5 THEN 'In queue' ELSE 'Other' END AS status,
                 0 AS runs_30d, 0 AS failures_30d, 0 AS avg_minutes, 0 AS max_minutes,
                 CONVERT(VARCHAR(10), t_lrdt, 120) AS last_run, 0 AS business_hours_pct
               FROM {s}tttaad500000""",
     "sql_oracle": """SELECT t_cjob AS job, t_desc AS description, '' AS schedule,
                 DECODE(t_stat,1,'Free',2,'Waiting',3,'Running',4,'Blocked',5,'In queue','Other') AS status,
                 0 AS runs_30d, 0 AS failures_30d, 0 AS avg_minutes, 0 AS max_minutes,
                 TO_CHAR(t_lrdt,'YYYY-MM-DD') AS last_run, 0 AS business_hours_pct FROM {s}tttaad500000"""},
    {"key": "job_history", "dataset": "job_history", "desc": "Job history (ttaad511), last 30 days", "verify": True,
     "sql": """SELECT t_cjob AS job, CONVERT(VARCHAR(19), t_stdt, 120) AS started, CONVERT(VARCHAR(19), t_endt, 120) AS ended,
                 CASE WHEN t_rsts = 1 THEN 'OK' ELSE 'Error' END AS result
               FROM {s}tttaad511000 WHERE t_stdt >= {d30}""",
     "sql_oracle": """SELECT t_cjob AS job, TO_CHAR(t_stdt,'YYYY-MM-DD HH24:MI:SS') AS started, TO_CHAR(t_endt,'YYYY-MM-DD HH24:MI:SS') AS ended,
                 CASE WHEN t_rsts = 1 THEN 'OK' ELSE 'Error' END AS result FROM {s}tttaad511000 WHERE t_stdt >= {d30}"""},

    # ---------------------------------------------------------------- process volumes (per company)
    {"key": "txn_sales", "dataset": "transactions", "per_company": True, "desc": "Sales orders (tdsls400)",
     "sql": """SELECT 'Order to Cash' AS process, 'Sales orders' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_odat >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_odat >= {d24} AND t_odat < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}ttdsls400{co}"""},
    {"key": "txn_purchase", "dataset": "transactions", "per_company": True, "desc": "Purchase orders (tdpur400)",
     "sql": """SELECT 'Procure to Pay' AS process, 'Purchase orders' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_odat >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_odat >= {d24} AND t_odat < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}ttdpur400{co}"""},
    {"key": "txn_production", "dataset": "transactions", "per_company": True, "desc": "Production orders (tisfc001)",
     "sql": """SELECT 'Plan to Produce' AS process, 'Production orders' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_rdld >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_rdld >= {d24} AND t_rdld < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}ttisfc001{co}"""},
    {"key": "txn_gl", "dataset": "transactions", "per_company": True, "desc": "Finalised GL transactions (tfgld106)", "verify": True,
     "sql": """SELECT 'Record to Report' AS process, 'GL transactions' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_dcdt >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_dcdt >= {d24} AND t_dcdt < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}ttfgld106{co}"""},
    {"key": "txn_warehouse", "dataset": "transactions", "per_company": True, "desc": "Inventory transactions (whinr110)",
     "sql": """SELECT 'Warehouse Management' AS process, 'Inventory transactions' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_trdt >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_trdt >= {d24} AND t_trdt < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}twhinr110{co}"""},
    {"key": "txn_service", "dataset": "transactions", "per_company": True, "desc": "Service orders (tssoc200)", "verify": True,
     "sql": """SELECT 'Service' AS process, 'Service orders' AS document, '{co}' AS company,
                 SUM(CASE WHEN t_osdt >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN t_osdt >= {d24} AND t_osdt < {d12} THEN 1 ELSE 0 END) AS count_prev_12m
               FROM {s}ttssoc200{co}"""},

    # ---------------------------------------------------------------- data quality (per company)
    {"key": "dq_bp_no_address", "dataset": "data_quality", "per_company": True, "desc": "Business partners without an address",
     "sql": """SELECT 'Business partner' AS entity, 'No address' AS rule, '{co}' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN t_cadr = '' OR t_cadr IS NULL THEN 1 ELSE 0 END) AS failing FROM {s}ttccom100{co}"""},
    {"key": "dq_bp_dup_name", "dataset": "data_quality", "per_company": True, "desc": "Business partners sharing a name",
     "sql": """SELECT 'Business partner' AS entity, 'Duplicate name' AS rule, '{co}' AS company,
                 (SELECT COUNT(*) FROM {s}ttccom100{co}) AS total,
                 COALESCE(SUM(n) ,0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}ttccom100{co} GROUP BY UPPER(t_nama) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_item_no_group", "dataset": "data_quality", "per_company": True, "desc": "Items without an item group",
     "sql": """SELECT 'Item' AS entity, 'No item group' AS rule, '{co}' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN t_citg = '' OR t_citg IS NULL THEN 1 ELSE 0 END) AS failing FROM {s}ttcibd001{co}"""},
    {"key": "dq_item_dup_desc", "dataset": "data_quality", "per_company": True, "desc": "Items sharing a description",
     "sql": """SELECT 'Item' AS entity, 'Duplicate description' AS rule, '{co}' AS company,
                 (SELECT COUNT(*) FROM {s}ttcibd001{co}) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}ttcibd001{co} GROUP BY UPPER(t_dsca) HAVING COUNT(*) > 1) d"""},
]


# ---------------------------------------------------------------------------------------------------------------
# Version fallbacks. Tried in order when the catalogue query fails. ``auto`` variants read the table's real columns
# first, so renamed columns between Baan IV, Baan V, LN FP and LN 10.x / CloudSuite are picked up automatically.
_ACTIVE = {"1": "Active", "2": "Inactive", "*": "Active"}
_LIC = {"1": "Full", "2": "Limited", "3": "Service", "*": "Unknown"}
_YES = {"1": "1", "*": "0"}


def _cust(table: str, name_cols: list, typ: str, layer: str, touches: int) -> dict:
    return {"label": f"auto: {table} customer VRC", "auto": "rows", "table": "{s}" + table,
            "cols": {"object_id": name_cols, "name": name_cols, "area": ["t_cmod", "t_modu"], "owner": ["t_cust", "t_cvrc", "t_vrc"],
                     "description": ["t_desc", "t_dsca"]},
            "required": ["name", "owner"], "where": "{nonblank:owner} AND {col:owner} NOT LIKE '%stnd%'",
            "const_rows": {"type": typ, "layer": layer, "touches_standard": touches, "lines": 0}}


def _count(table: str, dates: list, process: str, document: str) -> list:
    return [{"label": f"auto: {table} date column", "auto": "count", "table": "{s}" + table + "{co}", "date": dates,
             "const": {"process": process, "document": document, "company": "{co}"}}]


ALTERNATIVES = {
    "companies": [{"label": "auto: ttaad100", "auto": "rows", "table": "{s}tttaad100000",
                   "cols": {"company": ["t_comp", "t_cpny"], "name": ["t_desc", "t_nama", "t_dsca"], "currency": ["t_ccur", "t_hcur"]},
                   "required": ["company"], "const_rows": {"status": "Active"}}],
    "sites": [{"label": "auto: whwmd200 warehouses (LN 10.x)", "auto": "rows", "table": "{s}twhwmd200{co}",
               "cols": {"site": ["t_cwar"], "name": ["t_dsca", "t_desc", "t_nama"]}, "required": ["site"],
               "const_rows": {"type": "Warehouse", "company": "{co}"}},
              {"label": "auto: tcmcs003 warehouses (Baan)", "auto": "rows", "table": "{s}ttcmcs003{co}",
               "cols": {"site": ["t_cwar"], "name": ["t_dsca", "t_desc"]}, "required": ["site"],
               "const_rows": {"type": "Warehouse", "company": "{co}"}}],
    "versions_ln": [{"label": "auto: ttadv111", "auto": "rows", "table": "{s}tttadv111000",
                     "cols": {"component": ["t_cpac", "t_pacd"], "version": ["t_vrc", "t_cvrc", "t_vers"], "notes": ["t_desc", "t_dsca"]},
                     "required": ["component"]}],
    "users": [{"label": "auto: ttaad200", "auto": "rows", "table": "{s}tttaad200000",
               "cols": {"user_id": ["t_user", "t_usid"], "name": ["t_name", "t_nama", "t_desc"], "status": ["t_actv", "t_stat", "t_blck"],
                        "user_type": ["t_ltyp", "t_utyp", "t_type"], "is_admin": ["t_suus", "t_supu", "t_suser"],
                        "last_login": ["t_lldt", "t_lgdt", "t_llog"]},
               "required": ["user_id"], "map_values": {"status": _ACTIVE, "user_type": _LIC, "is_admin": _YES}}],
    "user_roles": [{"label": "auto: ttams110", "auto": "rows", "table": "{s}tttams110000",
                    "cols": {"user_id": ["t_user", "t_usid"], "role": ["t_role", "t_rlid"]}, "required": ["user_id", "role"]},
                   {"label": "auto: ttaad211 (older releases)", "auto": "rows", "table": "{s}tttaad211000",
                    "cols": {"user_id": ["t_user", "t_usid"], "role": ["t_role", "t_rlid", "t_grup"]}, "required": ["user_id", "role"]}],
    "role_functions": [{"label": "auto: ttams200", "auto": "rows", "table": "{s}tttams200000",
                        "cols": {"role": ["t_role", "t_rlid"], "function": ["t_sess", "t_obje", "t_prog"]}, "required": ["role", "function"]},
                       {"label": "auto: ttams210", "auto": "rows", "table": "{s}tttams210000",
                        "cols": {"role": ["t_role", "t_rlid"], "function": ["t_sess", "t_obje", "t_prog"]}, "required": ["role", "function"]}],
    "cust_sessions": [_cust("tttadv200000", ["t_sess", "t_cses"], "Session", "Modification", 1)],
    "cust_scripts": [_cust("tttadv230000", ["t_cpro", "t_prog", "t_scpt"], "Script", "Modification", 1)],
    "cust_reports": [_cust("tttadv300000", ["t_repo", "t_crep"], "Report", "Modification", 1)],
    "cust_tables": [_cust("tttadv420000", ["t_flno", "t_tbnm", "t_tabl"], "Table", "Data", 0)],
    "jobs": [{"label": "auto: ttaad500", "auto": "rows", "table": "{s}tttaad500000",
              "cols": {"job": ["t_cjob", "t_job"], "description": ["t_desc", "t_dsca"], "status": ["t_stat", "t_jsta"],
                       "last_run": ["t_lrdt", "t_ldat", "t_date"]},
              "required": ["job"], "map_values": {"status": {"1": "Free", "2": "Waiting", "3": "Running", "4": "Blocked", "5": "In queue", "*": "Other"}}}],
    "job_history": [{"label": f"auto: {t}", "auto": "rows", "table": "{s}" + t,
                     "cols": {"job": ["t_cjob", "t_job"], "started": ["t_stdt", "t_sdat", "t_strt", "t_date"],
                              "ended": ["t_endt", "t_edat", "t_fdat"], "result": ["t_rsts", "t_stat", "t_rslt"]},
                     "required": ["job", "started"], "where": "{col:started} >= {d30}",
                     "map_values": {"result": {"1": "OK", "2": "Error", "*": "OK"}}} for t in ("tttaad511000", "tttaad520000", "tttaad510000")],
    "txn_sales": _count("ttdsls400", ["t_odat", "t_ddat", "t_prdt"], "Order to Cash", "Sales orders"),
    "txn_purchase": _count("ttdpur400", ["t_odat", "t_ddat"], "Procure to Pay", "Purchase orders"),
    "txn_production": _count("ttisfc001", ["t_rdld", "t_osdt", "t_prdt", "t_cmdt"], "Plan to Produce", "Production orders"),
    "txn_gl": _count("ttfgld106", ["t_dcdt", "t_trdt", "t_date"], "Record to Report", "GL transactions")
    + _count("ttfgld102", ["t_dcdt", "t_trdt", "t_date"], "Record to Report", "GL transactions"),
    "txn_warehouse": _count("twhinr110", ["t_trdt", "t_date"], "Warehouse Management", "Inventory transactions"),
    "txn_service": _count("ttssoc200", ["t_osdt", "t_odat", "t_crdt"], "Service", "Service orders")
    + _count("ttsmsc100", ["t_osdt", "t_odat", "t_crdt"], "Service", "Service orders"),
}
