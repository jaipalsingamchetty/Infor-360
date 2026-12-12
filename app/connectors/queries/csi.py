"""Infor CloudSuite Industrial (SyteLine / CSI) query catalogue (SQL Server only).

Application tables end in ``_mst`` and carry ``site_ref``; user and security tables (UserNames, UserGroupMap,
AccountAuthorizations) and background task history (BGTaskHistory) are in the application database. Form
personalisations live in the Forms database and IDO extension classes in the Objects database, so those are
read from the configured databases when the account can see them, otherwise from the offline package.
"""

QUERIES = [
    # ---------------------------------------------------------------- landscape
    {"key": "sites", "dataset": "sites", "desc": "Sites (site)",
     "sql": "SELECT site AS site, site_name AS name, 'Site' AS type, '' AS company FROM {s}site"},
    {"key": "companies", "dataset": "companies", "desc": "Sites as reporting entities with their currency (parms_mst / currparms_mst)", "verify": True,
     "sql": """SELECT p.site AS company, s.site_name AS name, c.curr_code AS currency, 'Active' AS status
               FROM {s}parms_mst p JOIN {s}site s ON s.site = p.site LEFT JOIN {s}currparms_mst c ON c.site_ref = p.site"""},
    {"key": "warehouses", "dataset": "sites", "desc": "Warehouses (whse_mst)",
     "sql": "SELECT whse AS site, name AS name, 'Warehouse' AS type, site_ref AS company FROM {s}whse_mst"},

    # ---------------------------------------------------------------- security
    {"key": "users", "dataset": "users", "desc": "Users (UserNames)", "verify": True,
     "sql": """SELECT Username AS user_id, UserDesc AS name,
                 CASE WHEN Status = 1 THEN 'Active' ELSE 'Inactive' END AS status,
                 CASE WHEN LicenseType IS NULL THEN 'Unknown' ELSE CAST(LicenseType AS VARCHAR(40)) END AS user_type,
                 CONVERT(VARCHAR(10), LastLogin, 120) AS last_login,
                 CASE WHEN SuperUserFlag = 1 THEN 1 ELSE 0 END AS is_admin
               FROM {s}UserNames"""},
    {"key": "user_roles", "dataset": "user_roles", "desc": "Group membership (UserGroupMap / groupnames)", "verify": True,
     "sql": """SELECT u.Username AS user_id, g.group_name AS role FROM {s}UserGroupMap m
               JOIN {s}UserNames u ON u.UserId = m.UserId JOIN {s}groupnames g ON g.group_id = m.group_id"""},
    {"key": "role_functions", "dataset": "role_functions", "desc": "Form and IDO permissions per group (AccountAuthorizations)", "verify": True,
     "sql": """SELECT a.UserFlag AS role_kind, g.group_name AS role, a.ObjectName AS [function], a.ObjectType AS function_desc,
                 '' AS area FROM {s}AccountAuthorizations a JOIN {s}groupnames g ON g.group_id = a.Id
               WHERE a.UserFlag = 0 AND (a.EditPrivilege = 1 OR a.InsertPrivilege = 1 OR a.DeletePrivilege = 1 OR a.ExecutePrivilege = 1)"""},

    # ---------------------------------------------------------------- customization
    {"key": "event_handlers", "dataset": "customizations", "desc": "Event handlers (EventHandler)", "verify": True,
     "sql": """SELECT CAST(EventHandlerRowPointer AS VARCHAR(40)) AS object_id, EventName AS name, 'Event handler' AS type,
                 'Extension' AS layer, '' AS area, AccessAs AS owner, 0 AS lines, CONVERT(VARCHAR(10), RecordDate, 120) AS modified,
                 '' AS last_used, 0 AS touches_standard, Description AS description FROM {s}EventHandler
               WHERE AccessAs NOT IN ('Core','Infor','Mongoose')"""},
    {"key": "custom_procs", "dataset": "customizations", "desc": "Custom stored procedures (sys.procedures, custom prefixes)",
     "sql": """SELECT p.name AS object_id, p.name AS name, 'Stored procedure' AS type,
                 CASE WHEN p.name LIKE 'ue[_]%' OR p.name LIKE 'Ue[_]%' THEN 'Extension' ELSE 'Modification' END AS layer,
                 '' AS area, SCHEMA_NAME(p.schema_id) AS owner,
                 (LEN(m.definition) - LEN(REPLACE(m.definition, CHAR(10), ''))) AS lines,
                 CONVERT(VARCHAR(10), p.modify_date, 120) AS modified, '' AS last_used,
                 CASE WHEN p.name LIKE 'ue[_]%' THEN 0 ELSE 1 END AS touches_standard, '' AS description
               FROM sys.procedures p JOIN sys.sql_modules m ON m.object_id = p.object_id WHERE ({custom_filter_proc})"""},
    {"key": "user_fields", "dataset": "customizations", "desc": "User-defined fields and extended tables (UserDefinedFields)", "verify": True,
     "sql": """SELECT TableName + '.' + FieldName AS object_id, FieldName AS name, 'User-defined field' AS type, 'Configuration' AS layer,
                 TableName AS area, '' AS owner, 0 AS lines, '' AS modified, '' AS last_used, 0 AS touches_standard,
                 '' AS description FROM {s}UserDefinedFields"""},

    # ---------------------------------------------------------------- batch
    {"key": "job_history", "dataset": "job_history", "desc": "Background task history, last 30 days (BGTaskHistory)", "verify": True,
     "sql": """SELECT TaskName AS job, CONVERT(VARCHAR(19), StartDate, 120) AS started, CONVERT(VARCHAR(19), CompletionDate, 120) AS ended,
                 CASE WHEN CompletionStatus = 0 THEN 'OK' ELSE 'Error' END AS result
               FROM {s}BGTaskHistory WHERE StartDate >= {d30}"""},

    # ---------------------------------------------------------------- process volumes
    {"key": "txn_co", "dataset": "transactions", "desc": "Customer orders (co_mst)",
     "sql": """SELECT 'Order to Cash' AS process, 'Customer orders' AS document, '' AS company,
                 SUM(CASE WHEN order_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN order_date >= {d24} AND order_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}co_mst"""},
    {"key": "txn_po", "dataset": "transactions", "desc": "Purchase orders (po_mst)",
     "sql": """SELECT 'Procure to Pay' AS process, 'Purchase orders' AS document, '' AS company,
                 SUM(CASE WHEN order_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN order_date >= {d24} AND order_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}po_mst"""},
    {"key": "txn_job", "dataset": "transactions", "desc": "Jobs / production orders (job_mst)",
     "sql": """SELECT 'Plan to Produce' AS process, 'Jobs' AS document, '' AS company,
                 SUM(CASE WHEN job_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN job_date >= {d24} AND job_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}job_mst WHERE type = 'J'"""},
    {"key": "txn_gl", "dataset": "transactions", "desc": "Ledger lines (ledger_mst)",
     "sql": """SELECT 'Record to Report' AS process, 'Ledger lines' AS document, '' AS company,
                 SUM(CASE WHEN trans_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN trans_date >= {d24} AND trans_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}ledger_mst"""},
    {"key": "txn_matl", "dataset": "transactions", "desc": "Material transactions (matltran_mst)",
     "sql": """SELECT 'Warehouse Management' AS process, 'Material transactions' AS document, '' AS company,
                 SUM(CASE WHEN trans_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN trans_date >= {d24} AND trans_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}matltran_mst"""},
    {"key": "txn_fs", "dataset": "transactions", "desc": "Service orders (fs_sro_mst, if Service is installed)", "verify": True,
     "sql": """SELECT 'Service' AS process, 'Service orders' AS document, '' AS company,
                 SUM(CASE WHEN open_date >= {d12} THEN 1 ELSE 0 END) AS count_12m,
                 SUM(CASE WHEN open_date >= {d24} AND open_date < {d12} THEN 1 ELSE 0 END) AS count_prev_12m FROM {s}fs_sro_mst"""},

    # ---------------------------------------------------------------- data quality
    {"key": "dq_cust_credit", "dataset": "data_quality", "desc": "Customers without a credit limit",
     "sql": """SELECT 'Customer' AS entity, 'No credit limit' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN ISNULL(credit_limit,0) = 0 THEN 1 ELSE 0 END) AS failing FROM {s}customer_mst WHERE cust_seq = 0"""},
    {"key": "dq_cust_dup", "dataset": "data_quality", "desc": "Customers sharing a name (custaddr_mst)",
     "sql": """SELECT 'Customer' AS entity, 'Duplicate name' AS rule, '' AS company, (SELECT COUNT(*) FROM {s}custaddr_mst WHERE cust_seq = 0) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}custaddr_mst WHERE cust_seq = 0 GROUP BY site_ref, UPPER(name) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_vend_dup", "dataset": "data_quality", "desc": "Vendors sharing a name (vendaddr_mst)",
     "sql": """SELECT 'Supplier' AS entity, 'Duplicate name' AS rule, '' AS company, (SELECT COUNT(*) FROM {s}vendaddr_mst) AS total,
                 COALESCE(SUM(n),0) AS failing FROM (SELECT COUNT(*) AS n FROM {s}vendaddr_mst GROUP BY site_ref, UPPER(name) HAVING COUNT(*) > 1) d"""},
    {"key": "dq_item_cost", "dataset": "data_quality", "desc": "Active items without a unit cost (item_mst)",
     "sql": """SELECT 'Item' AS entity, 'No standard cost' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN ISNULL(unit_cost,0) = 0 THEN 1 ELSE 0 END) AS failing FROM {s}item_mst WHERE stat = 'A'"""},
    {"key": "dq_item_pc", "dataset": "data_quality", "desc": "Active items without a product code",
     "sql": """SELECT 'Item' AS entity, 'No product code' AS rule, '' AS company, COUNT(*) AS total,
                 SUM(CASE WHEN ISNULL(product_code,'') = '' THEN 1 ELSE 0 END) AS failing FROM {s}item_mst WHERE stat = 'A'"""},
]


# ---------------------------------------------------------------------------------------------------------------
# Version fallbacks (SyteLine 8 / 9 / CSI 10 / CloudSuite); ``auto`` variants pick the columns that exist.
ALTERNATIVES = {
    "companies": [{"label": "site table only", "sql": "SELECT site AS company, site_name AS name, '' AS currency, 'Active' AS status FROM {s}site"}],
    "users": [{"label": "auto: UserNames", "auto": "rows", "table": "{s}UserNames",
               "cols": {"user_id": ["Username", "UserName", "UserId"], "name": ["UserDesc", "Description", "FullName"],
                        "status": ["Status", "Active", "UserStatus"], "user_type": ["LicenseType", "UserType", "ModuleLicense"],
                        "last_login": ["LastLogin", "LastLoginDate", "LastSignOn"], "is_admin": ["SuperUserFlag", "SuperUser", "IsSuperUser"]},
               "required": ["user_id"], "map_values": {"status": {"0": "Inactive", "False": "Inactive", "*": "Active"},
                                                        "is_admin": {"1": "1", "True": "1", "*": "0"}}}],
    "user_roles": [{"label": "GroupNames / GroupId (CSI 10)", "sql": """SELECT u.Username AS user_id, g.GroupName AS role FROM {s}UserGroupMap m
               JOIN {s}UserNames u ON u.UserId = m.UserId JOIN {s}GroupNames g ON g.GroupId = m.GroupId"""}],
    "role_functions": [{"label": "GroupNames / GroupId (CSI 10)", "sql": """SELECT g.GroupName AS role, a.ObjectName AS [function], '' AS function_desc, '' AS area
               FROM {s}AccountAuthorizations a JOIN {s}GroupNames g ON g.GroupId = a.Id WHERE a.UserFlag = 0"""}],
    "event_handlers": [{"label": "auto: EventHandler", "auto": "rows", "table": "{s}EventHandler",
                        "cols": {"object_id": ["EventHandlerRowPointer", "RowPointer", "Id"], "name": ["EventName", "Name"],
                                 "owner": ["AccessAs", "Owner"], "modified": ["RecordDate", "CreateDate", "UpdatedOn"],
                                 "description": ["Description", "Purpose"]},
                        "required": ["name"], "const_rows": {"type": "Event handler", "layer": "Extension", "touches_standard": 0, "lines": 0}}],
    "user_fields": [{"label": "auto: UserDefinedFields", "auto": "rows", "table": "{s}UserDefinedFields",
                     "cols": {"object_id": ["FieldName", "Name"], "name": ["FieldName", "Name"], "area": ["TableName", "Class", "ClassName"]},
                     "required": ["name"], "const_rows": {"type": "User-defined field", "layer": "Configuration", "touches_standard": 0, "lines": 0}}],
    "job_history": [{"label": "auto: BGTaskHistory", "auto": "rows", "table": "{s}BGTaskHistory",
                     "cols": {"job": ["TaskName", "TaskDescription"], "started": ["StartDate", "SubmissionDate", "StartTime"],
                              "ended": ["CompletionDate", "EndDate", "CompletionTime"], "result": ["CompletionStatus", "ReturnStatus", "Status"]},
                     "required": ["job", "started"], "where": "{col:started} >= {d30}", "map_values": {"result": {"0": "OK", "*": "Error"}}}],
    "txn_fs": [{"label": "auto: fs_sro_mst date column", "auto": "count", "table": "{s}fs_sro_mst", "date": ["open_date", "sro_date", "RecordDate"],
                "const": {"process": "Service", "document": "Service orders", "company": ""}}],
    "txn_job": [{"label": "auto: job_mst without type filter", "auto": "count", "table": "{s}job_mst", "date": ["job_date", "RecordDate"],
                 "const": {"process": "Plan to Produce", "document": "Jobs", "company": ""}}],
}
