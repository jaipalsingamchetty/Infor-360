import io
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.connectors import offline
from app.connectors.base import assert_read_only, fill, SQLCatalogueRunner
from app.connectors.demo import build
from app.connectors.queries import CATALOGUES, queries_for, sql_for
from app.engine import analyse
from app.main import app
from app.core.models import MODULES

PRODUCTS = ["ln", "m3", "csi"]


@pytest.mark.parametrize("product", PRODUCTS)
def test_demo_analysis_all_modules(product):
    res = analyse({"product": product, "client": "Test", "scope": None}, build(product))
    assert set(res) == {m["id"] for m in MODULES}
    for mid, r in res.items():
        assert not r.extra.get("error"), (mid, r.extra.get("error"))
        if mid != "discovery":
            assert r.score is not None and 0 <= r.score <= 100, mid
    assert res["scorecard"].charts[0]["type"] == "radar"
    assert res["upgrade"].extra["effort_days"] > 0


@pytest.mark.parametrize("product", PRODUCTS)
@pytest.mark.parametrize("dialect", ["sqlserver", "oracle", "db2"])
def test_every_catalogue_query_is_read_only(product, dialect):
    runner = SQLCatalogueRunner(product, dialect, lambda s: [], {})
    for q in queries_for(product):
        sql = fill(sql_for(q, dialect), {**runner.values, "co": "100"})
        assert "{" not in sql.replace("{{", ""), (q["key"], sql)
        assert_read_only(sql)


@pytest.mark.parametrize("bad", ["DELETE FROM x", "SELECT 1; DROP TABLE x", "UPDATE t SET a=1", "SELECT * INTO y FROM x",
                                 "EXEC sp_who", "WITH a AS (SELECT 1) DELETE FROM b"])
def test_read_only_guard_blocks_writes(bad):
    with pytest.raises(PermissionError):
        assert_read_only(bad)


def test_read_only_guard_ignores_literals():
    assert_read_only("SELECT 'DELETE' AS x FROM t -- drop")


def test_runner_maps_rows_and_logs_failures():
    calls = []

    def ex(sql):
        calls.append(sql)
        if "tttaad100000" in sql:
            return [{"company": "100", "name": "A", "currency": "", "status": "Active"}]
        if "ttdsls400100" in sql:
            return [{"PROCESS": "Order to Cash", "DOCUMENT": "Sales orders", "COMPANY": "100", "COUNT_12M": "12", "COUNT_PREV_12M": 10}]
        raise RuntimeError("Invalid object name")
    ev = SQLCatalogueRunner("ln", "sqlserver", ex, {}).run(lambda f, m: None)
    assert ev["companies"][0]["company"] == "100"
    assert ev["transactions"][0]["count_12m"] == 12
    assert any(q["status"] == "error" for q in ev["query_log"])
    assert any("ttdsls400100" in c for c in calls)   # LN per-company table names


def test_collector_pack_and_reimport():
    pack = offline.build_pack("m3", "sqlserver", "MVXJDTA")
    z = zipfile.ZipFile(io.BytesIO(pack))
    names = z.namelist()
    assert "README.txt" in names and "collect_sqlserver.ps1" in names and "SHA256SUMS.txt" in names
    assert any(n.startswith("queries/users") for n in names)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        out.writestr("users.csv", "user_id,name,status,user_type,last_login,is_admin\nU1,Ann,Active,Full,2020-01-01,0\nU2,Bob,Active,Full,,1\n")
        out.writestr("txn_co.csv", "process,document,company,count_12m,count_prev_12m\nOrder to Cash,Customer orders,,500,400\n")
    ev = offline.load_package("m3", buf.getvalue())
    assert len(ev["users"]) == 2 and ev["users"][1]["is_admin"] is True
    assert ev["transactions"][0]["count_12m"] == 500
    res = analyse({"product": "m3", "client": "T", "scope": None}, ev)
    assert all(not r.extra.get("error") for r in res.values())


def test_analysis_survives_empty_evidence():
    res = analyse({"product": "csi", "client": "T", "scope": None}, {"meta": {}})
    assert all(not r.extra.get("error") for r in res.values())
    assert res["security"].gaps


def test_api_end_to_end_demo():
    c = TestClient(app)
    meta = c.get("/api/meta").json()
    assert {p["id"] for p in meta["products"]} >= set(PRODUCTS)
    a = c.post("/api/assessments", json={"product": "ln", "mode": "demo", "client": "HVI", "name": "t"}).json()
    for _ in range(100):
        s = c.get(f"/api/assessments/{a['id']}").json()
        if s["status"] in ("Completed", "Failed"):
            break
        time.sleep(0.1)
    assert s["status"] == "Completed", s["message"]
    res = c.get(f"/api/assessments/{a['id']}/results").json()
    assert "scorecard" in res
    fs = c.get(f"/api/assessments/{a['id']}/findings").json()
    assert fs
    assert c.patch(f"/api/assessments/{a['id']}/findings/{fs[0]['id']}", json={"status": "Accepted", "owner": "QA"}).status_code == 200
    for fmt in ("html", "xlsx", "docx", "json"):
        r = c.get(f"/api/assessments/{a['id']}/export/{fmt}")
        assert r.status_code == 200 and len(r.content) > 1000, fmt
    # reviewer decisions survive a re-run
    c.post(f"/api/assessments/{a['id']}/rerun")
    for _ in range(100):
        if c.get(f"/api/assessments/{a['id']}").json()["status"] == "Completed" and not c.get(f"/api/assessments/{a['id']}").json()["running"]:
            break
        time.sleep(0.1)
    fs2 = {f["title"]: f for f in c.get(f"/api/assessments/{a['id']}/findings").json()}
    assert fs2[fs[0]["title"]]["status"] == "Accepted"
    assert c.get("/api/collector-pack", params={"product": "ln", "db_type": "oracle", "companies": "100,200"}).status_code == 200


def test_ionapi_file_validation():
    from app.connectors.ionapi import parse_ionapi, _compass_sql
    with pytest.raises(ValueError):
        parse_ionapi('{"ti": "X"}')
    assert "tdsls400" in _compass_sql("ln", "SELECT * FROM ttdsls400100", {"ln_compass_table": "{table}"})


def _sqlite_exec(con):
    """Executes catalogue SQL on SQLite in Data Lake (Compass) mode: ANSI SQL, LIMIT, DATE literals as ISO text."""
    import re as _re

    def run(sql):
        sql = _re.sub(r"DATE '(\d{4}-\d{2}-\d{2})'", r"'\1'", sql)
        cur = con.execute(sql)
        cols = [c[0].lower() for c in cur.description or []]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    return run


def test_version_fallbacks_pick_renamed_columns():
    """An 'older release' LN schema: catalogue queries fail, auto variants map the columns that exist."""
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.executescript("""
      CREATE TABLE tttaad100000 (t_comp TEXT, t_nama TEXT);  INSERT INTO tttaad100000 VALUES ('100','HVI');
      CREATE TABLE tttaad200000 (t_user TEXT, t_nama TEXT, t_stat INT);
      INSERT INTO tttaad200000 VALUES ('ann','Ann',1),('bob','Bob',2);
      CREATE TABLE tttadv200000 (t_cpac TEXT, t_cmod TEXT, t_cses TEXT, t_vrc TEXT, t_dsca TEXT);
      INSERT INTO tttadv200000 VALUES ('td','sls','tdsls4100m000','B61U_a_stnd','std'),('td','sls','tdsls4100m900','B61U_a_cus','custom');
      CREATE TABLE ttdsls400100 (t_orno TEXT, t_ddat TEXT);
      INSERT INTO ttdsls400100 VALUES ('1', date('now','-10 day')),('2', date('now','-400 day')),('3', date('now','-1000 day'));
    """)
    r = SQLCatalogueRunner("ln", "compass", _sqlite_exec(con), {})
    ev = r.run(lambda f, m: None)
    assert ev["companies"][0]["company"] == "100"
    users = {u["user_id"]: u for u in ev["users"]}
    assert users["ann"]["status"] == "Active" and users["bob"]["status"] == "Inactive" and users["bob"]["name"] == "Bob"
    assert [c["name"] for c in ev["customizations"]] == ["tdsls4100m900"]
    sales = next(t for t in ev["transactions"] if t["document"] == "Sales orders")
    assert (sales["count_12m"], sales["count_prev_12m"]) == (1, 1)
    log = {q["key"]: q for q in r.log}
    assert log["users"]["status"] == "ok" and "auto" in log["users"]["variant"] and "t_nama" in log["users"]["variant"]
    assert "t_ddat" in log["txn_sales[100]"]["variant"]


def test_offline_pack_carries_fallbacks_and_maps_them():
    pack = zipfile.ZipFile(io.BytesIO(offline.build_pack("csi", "sqlserver")))
    assert any("users__alt1" in n for n in pack.namelist())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        out.writestr("users__alt1.csv", "UserName,Description,Active,LastLoginDate,SuperUser\nU1,Ann,1,2026-01-01,True\nU2,Bob,0,,False\n")
    ev = offline.load_package("csi", buf.getvalue())
    u = {x["user_id"]: x for x in ev["users"]}
    assert u["U1"]["is_admin"] is True and u["U2"]["status"] == "Inactive" and u["U1"]["last_login"] == "2026-01-01"
