-- Infor ERP Assessment 360: read-only account for Oracle (Infor LN / M3 on Oracle)
-- Run as a DBA. Replace <OWNER> with the ERP schema owner (LN: e.g. BAANDB; M3: MVXJDTA).
CREATE USER infor360_ro IDENTIFIED BY "<strong password>" DEFAULT TABLESPACE users QUOTA 0 ON users;
GRANT CREATE SESSION TO infor360_ro;
GRANT SELECT_CATALOG_ROLE TO infor360_ro;          -- dictionary: all_tables, all_objects, dba_segments
-- Grant SELECT on every table of the ERP owner:
BEGIN
  FOR t IN (SELECT table_name FROM dba_tables WHERE owner = UPPER('<OWNER>')) LOOP
    EXECUTE IMMEDIATE 'GRANT SELECT ON <OWNER>."' || t.table_name || '" TO infor360_ro';
  END LOOP;
END;
/
-- Remove after the assessment:  DROP USER infor360_ro CASCADE;
