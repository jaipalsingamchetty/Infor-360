-- Infor ERP Assessment 360: read-only access for Db2 / IBM i (Infor M3 on IBM i, LN on Db2)
-- IBM i: create a user profile with *USER class and no special authorities, then grant *USE on the data library:
--   CRTUSRPRF USRPRF(INF360RO) PASSWORD(<pwd>) USRCLS(*USER) SPCAUT(*NONE) INLMNU(*SIGNOFF) LMTCPB(*YES)
--   GRTOBJAUT OBJ(MVXJDTA/*ALL) OBJTYPE(*FILE) USER(INF360RO) AUT(*USE)
-- Db2 LUW:
GRANT CONNECT ON DATABASE TO USER INF360RO;
-- Replace <SCHEMA>; repeat per table or use a role:
-- GRANT SELECT ON TABLE <SCHEMA>.<TABLE> TO USER INF360RO;
GRANT SELECT ON SYSCAT.TABLES TO USER INF360RO;
