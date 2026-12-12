"""Infor M3 query catalogue.

M3 business data is in the MVXJDTA schema (``{s}`` = ``MVXJDTA.`` by default). Every table carries the company in
its ``xxCONO`` column, column names start with a two-letter table prefix, and dates are numbers (YYYYMMDD).
Users, roles and function security are in the CMN* tables. MAK modifications, XtendM3 extensions, H5 scripts and
MEC maps are not in the business database: they come from the ION API (M3 Cloud) or from the offline package.
"""

QUERIES = [
    # ---------------------------------------------------------------- landscape
    {"key": "companies", "dataset": "companies", "desc": "Companies and divisions (CMNDIV)",
     "sql": """SELECT CAST(CCCONO AS VARCHAR(10)) + '/' + CCDIVI AS company, CCCONM AS name, CCLOCD AS currency, 'Active' AS status
               FROM {s}CMNDIV""",
     "sql_oracle": """SELECT TO_CHAR(CCCONO) || '/' || CCDIVI AS company, CCCONM AS name, CCLOCD AS currency, 'Active' AS status
               FROM {s}CMNDIV"""},
    {"key": "facilities", "dataset": "sites", "desc": "Facilities (CFACIL)",
     "sql": "SELECT CFFACI AS site, CFFACN AS name, 'Facility' AS type, CAST(CFCONO AS VARCHAR(10)) AS company FROM {s}CFACIL",
     "sql_oracle": "SELECT CFFACI AS site, CFFACN AS name, 'Facility' AS type, TO_CHAR(CFCONO) AS company FROM {s}CFACIL"},
    {"key": "warehouses", "dataset": "sites", "desc": "Warehouses (MITWHL)",
     "sql": "SELECT MWWHLO AS site, MWWHNM AS name, 'Warehouse' AS type, CAST(MWCONO AS VARCHAR(10)) AS company FROM {s}MITWHL",
     "sql_oracle": "SELECT MWWHLO AS site, MWWHNM AS name, 'Warehouse' AS type, TO_CHAR(MWCONO) AS company FROM {s}MITWHL"},

    # ---------------------------------------------------------------- security
    {"key": "users", "dataset": "users", "desc": "M3 users (CMNUSR)", "verify": True,
     "sql": """SELECT JUUSID AS user_id, JUTX40 AS name, CASE WHEN JUSTAT = '90' THEN 'Inactive' ELSE 'Active' END AS status,
                 'Unknown' AS user_type, '' AS last_login, 0 AS is_admin FROM {s}CMNUSR"""},
    {"key": "user_roles", "dataset": "user_roles", "desc": "Roles per user (CMNRUS)", "verify": True,
     "sql": "SELECT KPUSID AS user_id, KPROLL AS role FROM {s}CMNRUS"},
    {"key": "role_functions", "dataset": "role_functions", "desc": "Function authority per role (CMNPUS)", "verify": True,
     "sql": """SELECT KPROLL AS role, KPFNID AS [function], '' AS function_desc, SUBSTRING(KPFNID,1,3) AS area
               FROM {s}CMNPUS WHERE KPALO = 1""",
     "sql_oracle": """SELECT KPROLL AS role, KPFNID AS "function", '' AS function_desc, SUBSTR(KPFNID,1,3) AS area
               FROM {s}CMNPUS WHERE KPALO = 1"""},

    # ---------------------------------------------------------------- process volumes
    {"key": "txn_co", "dataset": "transactions", "desc": "Customer orders (OOHEAD)",
     "sql": """SELECT 'Order to Cash' AS process, 'Customer orders' AS document, '' AS company,
                 SUM(CASE WHEN OAORDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN OAORDT >= {n24} AND OAORDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}OOHEAD"""},
    {"key": "txn_po", "dataset": "transactions", "desc": "Purchase orders (MPHEAD)",
     "sql": """SELECT 'Procure to Pay' AS process, 'Purchase orders' AS document, '' AS company,
                 SUM(CASE WHEN IAPUDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN IAPUDT >= {n24} AND IAPUDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}MPHEAD"""},
    {"key": "txn_mo", "dataset": "transactions", "desc": "Manufacturing orders (MWOHED)",
     "sql": """SELECT 'Plan to Produce' AS process, 'Manufacturing orders' AS document, '' AS company,
                 SUM(CASE WHEN VHSTDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN VHSTDT >= {n24} AND VHSTDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}MWOHED"""},
    {"key": "txn_gl", "dataset": "transactions", "desc": "General ledger lines (FGLEDG)",
     "sql": """SELECT 'Record to Report' AS process, 'GL lines' AS document, '' AS company,
                 SUM(CASE WHEN EGACDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN EGACDT >= {n24} AND EGACDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}FGLEDG"""},
    {"key": "txn_whs", "dataset": "transactions", "desc": "Stock transactions (MITTRA)",
     "sql": """SELECT 'Warehouse Management' AS process, 'Stock transactions' AS document, '' AS company,
                 SUM(CASE WHEN MTTRDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN MTTRDT >= {n24} AND MTTRDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}MITTRA"""},
    {"key": "txn_ap", "dataset": "transactions", "desc": "Supplier invoices (FPLEDG)",
     "sql": """SELECT 'Procure to Pay' AS process, 'Supplier invoices' AS document, '' AS company,
                 SUM(CASE WHEN EPIVDT >= {n12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN EPIVDT >= {n24} AND EPIVDT < {n12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}FPLEDG"""},

    # ---------------------------------------------------------------- data quality
    {"key": "dq_cust_credit", "dataset": "data_quality", "desc": "Customers without a credit limit (OCUSMA)",
     "sql": """SELECT 'Customer' AS entity, 'No credit limit' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN OKCRL2 = 0 THEN 1 ELSE 0 END) AS failing FROM {s}OCUSMA WHERE OKSTAT = '20'"""},
    {"key": "dq_cust_dup", "dataset": "data_quality", "desc": "Customers sharing a name",
     "sql": """SELECT 'Customer' AS entity, 'Duplicate name' AS rule, '' AS company, (SELECT COUNT(*) FROM {s}OCUSMA) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}OCUSMA GROUP BY OKCONO, UPPER(OKCUNM) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_supp_dup", "dataset": "data_quality", "desc": "Suppliers sharing a name (CIDMAS)",
     "sql": """SELECT 'Supplier' AS entity, 'Duplicate name' AS rule, '' AS company, (SELECT COUNT(*) FROM {s}CIDMAS) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}CIDMAS GROUP BY IDCONO, UPPER(IDSUNM) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_item_group", "dataset": "data_quality", "desc": "Active items without an item group (MITMAS)",
     "sql": """SELECT 'Item' AS entity, 'No item group' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN MMITGR = '' OR MMITGR IS NULL THEN 1 ELSE 0 END) AS failing FROM {s}MITMAS WHERE MMSTAT = '20'"""},
    {"key": "dq_item_dup", "dataset": "data_quality", "desc": "Items sharing a description",
     "sql": """SELECT 'Item' AS entity, 'Duplicate description' AS rule, '' AS company, (SELECT COUNT(*) FROM {s}MITMAS) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}MITMAS GROUP BY MMCONO, UPPER(MMITDS) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_item_cost", "dataset": "data_quality", "desc": "Item/warehouse records without a cost (MITFAC)", "verify": True,
     "sql": """SELECT 'Item' AS entity, 'No standard cost' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN M9APPR = 0 THEN 1 ELSE 0 END) AS failing FROM {s}MITFAC"""},
]


# ---------------------------------------------------------------------------------------------------------------
# Version fallbacks (tried in order when the catalogue query fails); ``auto`` variants pick the columns that exist.
def _count(table: str, dates: list, process: str, document: str) -> list:
    return [{"label": f"auto: {table} date column", "auto": "count", "table": "{s}" + table, "date": dates, "numeric_dates": True,
             "const": {"process": process, "document": document, "company": ""}}]


ALTERNATIVES = {
    "companies": [{"label": "auto: CMNDIV", "auto": "rows", "table": "{s}CMNDIV",
                   "cols": {"company": ["CCDIVI", "CCCONO"], "name": ["CCCONM", "CCTX40"], "currency": ["CCLOCD", "CCCUCD"]},
                   "required": ["company"], "const_rows": {"status": "Active"}},
                  {"label": "auto: CMNCMP", "auto": "rows", "table": "{s}CMNCMP",
                   "cols": {"company": ["JICONO", "JCCONO"], "name": ["JICONM", "JCCONM", "JITX40"]}, "required": ["company"],
                   "const_rows": {"status": "Active"}}],
    "facilities": [{"label": "auto: CFACIL", "auto": "rows", "table": "{s}CFACIL", "cols": {"site": ["CFFACI"], "name": ["CFFACN", "CFTX40"],
                    "company": ["CFCONO"]}, "required": ["site"], "const_rows": {"type": "Facility"}}],
    "warehouses": [{"label": "auto: MITWHL", "auto": "rows", "table": "{s}MITWHL", "cols": {"site": ["MWWHLO"], "name": ["MWWHNM", "MWTX40"],
                    "company": ["MWCONO"]}, "required": ["site"], "const_rows": {"type": "Warehouse"}}],
    "users": [{"label": "auto: CMNUSR", "auto": "rows", "table": "{s}CMNUSR",
               "cols": {"user_id": ["JUUSID"], "name": ["JUTX40", "JUNAME", "JUTX15"], "status": ["JUSTAT"], "user_type": ["JUUSTP", "JUUSTY"]},
               "required": ["user_id"], "map_values": {"status": {"90": "Inactive", "*": "Active"}, "user_type": {"*": "Unknown"}}}],
    "user_roles": [{"label": f"auto: {t}", "auto": "rows", "table": "{s}" + t,
                    "cols": {"user_id": ["KRUSID", "KPUSID", "JRUSID", "JUUSID"], "role": ["KRROLL", "KPROLL", "JRROLL"]},
                    "required": ["user_id", "role"]} for t in ("CMNRUS", "CMNURO")],
    "role_functions": [{"label": "auto: CMNPUS", "auto": "rows", "table": "{s}CMNPUS",
                        "cols": {"role": ["KPROLL", "KRROLL"], "function": ["KPFNID", "KPPGNM", "KRFNID"]}, "required": ["role", "function"]}],
    "txn_co": _count("OOHEAD", ["OAORDT", "OARLDT", "OARGDT"], "Order to Cash", "Customer orders"),
    "txn_po": _count("MPHEAD", ["IAPUDT", "IARGDT"], "Procure to Pay", "Purchase orders"),
    "txn_mo": _count("MWOHED", ["VHSTDT", "VHRGDT"], "Plan to Produce", "Manufacturing orders"),
    "txn_gl": _count("FGLEDG", ["EGACDT", "EGRGDT"], "Record to Report", "GL lines"),
    "txn_whs": _count("MITTRA", ["MTTRDT", "MTRGDT"], "Warehouse Management", "Stock transactions"),
    "txn_ap": _count("FPLEDG", ["EPIVDT", "EPACDT", "EPRGDT"], "Procure to Pay", "Supplier invoices"),
    "dq_item_cost": [{"label": "MITFAC unit cost (M9UCOS)", "sql": """SELECT 'Item' AS entity, 'No standard cost' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN M9UCOS = 0 THEN 1 ELSE 0 END) AS failing FROM {s}MITFAC"""}],
}
