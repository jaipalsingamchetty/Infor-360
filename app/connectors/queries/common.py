"""Product-independent queries against the database catalogue: table volumes and custom database objects.

These work on every Infor product because they only read the RDBMS dictionary.
"""

QUERIES = [
    {"key": "table_stats", "dataset": "table_stats", "desc": "Row counts and size of the largest tables (dictionary statistics)",
     "sql": {
         "sqlserver": """SELECT TOP 400 t.name AS [table], SUM(p.rows) AS [rows],
                CAST(SUM(a.total_pages) * 8 / 1024.0 AS DECIMAL(18,1)) AS size_mb
              FROM sys.tables t JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0,1)
              JOIN sys.allocation_units a ON a.container_id = p.partition_id
              GROUP BY t.name ORDER BY SUM(p.rows) DESC""",
         "oracle": """SELECT * FROM (SELECT t.table_name AS "table", NVL(t.num_rows,0) AS "rows",
                ROUND(NVL(s.bytes,0)/1048576,1) AS size_mb FROM all_tables t
              LEFT JOIN (SELECT owner, segment_name, SUM(bytes) bytes FROM dba_segments GROUP BY owner, segment_name) s
                ON s.owner = t.owner AND s.segment_name = t.table_name
              WHERE t.owner = UPPER('{owner}') ORDER BY NVL(t.num_rows,0) DESC) WHERE ROWNUM <= 400""",
         "db2": """SELECT TABNAME AS "table", CARD AS "rows", 0 AS size_mb FROM SYSCAT.TABLES
              WHERE TABSCHEMA = UPPER('{owner}') AND TYPE = 'T' ORDER BY CARD DESC FETCH FIRST 400 ROWS ONLY""",
     }},
    {"key": "db_version", "dataset": "versions", "desc": "Database version",
     "sql": {
         "sqlserver": "SELECT 'Database' AS component, CAST(SERVERPROPERTY('ProductVersion') AS VARCHAR(40)) + ' ' + CAST(SERVERPROPERTY('Edition') AS VARCHAR(80)) AS version, 'SQL Server' AS notes",
         "oracle": "SELECT 'Database' AS component, banner AS version, 'Oracle' AS notes FROM v$version WHERE ROWNUM = 1",
         "db2": "SELECT 'Database' AS component, SERVICE_LEVEL AS version, 'Db2' AS notes FROM SYSIBMADM.ENV_INST_INFO",
     }},
    {"key": "custom_db_objects", "dataset": "custom_db_objects",
     "desc": "Database objects outside the Infor standard naming (custom tables, views, procedures, triggers)",
     "sql": {
         "sqlserver": """SELECT o.name AS name, o.type_desc AS kind, SCHEMA_NAME(o.schema_id) AS [schema],
                CONVERT(VARCHAR(10), o.modify_date, 120) AS modified
              FROM sys.objects o WHERE o.is_ms_shipped = 0
                AND o.type IN ('U','V','P','TR','FN','IF','TF')
                AND ({custom_filter_mssql})""",
         "oracle": """SELECT object_name AS name, object_type AS kind, owner AS "schema", TO_CHAR(last_ddl_time,'YYYY-MM-DD') AS modified
              FROM all_objects WHERE owner = UPPER('{owner}')
                AND object_type IN ('TABLE','VIEW','PROCEDURE','FUNCTION','PACKAGE','TRIGGER') AND ({custom_filter_ora})""",
         "db2": """SELECT TABNAME AS name, TYPE AS kind, TABSCHEMA AS "schema", CHAR(DATE(ALTER_TIME)) AS modified
              FROM SYSCAT.TABLES WHERE TABSCHEMA = UPPER('{owner}') AND ({custom_filter_db2})""",
     }},
]
