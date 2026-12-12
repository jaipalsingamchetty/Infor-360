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
