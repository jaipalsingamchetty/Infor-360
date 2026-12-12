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
