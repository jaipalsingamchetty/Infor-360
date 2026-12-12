-- Infor ERP Assessment 360: read-only login for SQL Server (Infor LN, M3, CloudSuite Industrial on-premises)
-- Run as a sysadmin. Replace <DATABASE> with the ERP database (LN: e.g. erplndb; M3: M3FDBPRD; CSI: the _App database).
-- The account can only SELECT. Remove it after the assessment:  DROP USER infor360_ro; DROP LOGIN infor360_ro;
CREATE LOGIN infor360_ro WITH PASSWORD = '<strong password>', CHECK_POLICY = ON;
GO
USE [<DATABASE>];
GO
CREATE USER infor360_ro FOR LOGIN infor360_ro;
ALTER ROLE db_datareader ADD MEMBER infor360_ro;
-- Table sizes (sys.partitions / sys.allocation_units) and object dates need VIEW DEFINITION:
GRANT VIEW DEFINITION TO infor360_ro;
-- Optional, for SQL Server version and edition details:
-- USE master; GRANT VIEW SERVER STATE TO infor360_ro;
-- To exclude sensitive tables, DENY SELECT on them explicitly, e.g.:  DENY SELECT ON dbo.<table> TO infor360_ro;
GO
