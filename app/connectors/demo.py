"""Fictional demo estates (Harbor Valley Industries) for Infor LN, M3 and CloudSuite Industrial.

Deterministic (seeded) so demos and tests are repeatable. All names are invented.
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

from . import schema
from .base import assemble

CLIENT = "Harbor Valley Industries (fictional)"

PROFILE = {
    "ln": {
        "release": "10.5 on-premises",
        "versions": [("Infor LN", "10.5", "Mainstream support ended; extended support only"),
                     ("Infor Enterprise Server (Tools)", "10.5.2", ""), ("Infor OS / ION", "12.0.33", "On-premises Infor OS"),
                     ("LN UI", "2019.09", ""), ("Infor Ming.le", "12.0.33", "")],
        "companies": [("100", "HVI Manufacturing US", "USD"), ("200", "HVI Europe B.V.", "EUR"), ("300", "HVI Mexico S.A.", "MXN"),
                      ("900", "HVI Consolidation", "USD")],
        "site_type": "Warehouse",
        "cust_types": [("Session", "Modification", 1), ("Script", "Modification", 1), ("DAL", "Modification", 1),
                       ("Report", "Modification", 1), ("Table", "Data", 0), ("Extension", "Extension", 0),
                       ("Customer-defined field", "Configuration", 0)],
        "areas": ["tdsls", "tdpur", "tisfc", "tfgld", "whinh", "tccom", "tcibd", "tssoc", "cprrp", "tfacr"],
        "obj": lambda a, i: f"{a}{4000 + i}m{'000' if i % 2 else '100'}",
        "roles": ["SALES_CLERK", "SALES_MGR", "BUYER", "AP_CLERK", "AR_CLERK", "GL_ACCOUNTANT", "PLANNER", "SHOP_FLOOR", "WAREHOUSE",
                  "CONTROLLER", "SERVICE_PLANNER", "IT_SUPPORT", "SUPER_USER"],
        "functions": {"vendor_master": "tccom4520m000", "purchase_order": "tdpur4100m000", "receipt": "whinh3512m000",
                      "ap_invoice": "tfacp1100m000", "payment": "tfcmg1209m000", "customer_master": "tccom4510m000",
                      "sales_order": "tdsls4100m000", "credit": "tdsls4500m000", "ar_receipt": "tfacr2100m000",
                      "journal": "tfgld1101m000", "period_close": "tfgld0105m000", "item_master": "tcibd0501m000",
                      "inventory_adjust": "whinh5120m000", "user_admin": "ttaad2100m000", "bank_master": "tfcmg0110m000",
                      "price_list": "tdpcg0131m000", "production_order": "tisfc0101m000", "cost_price": "ticpr2200m000"},
        "interfaces": [("Sync.SalesOrder (CRM)", "ION BOD"), ("Process.PurchaseOrder (supplier portal)", "ION BOD"),
                       ("Sync.ItemMaster (PLM)", "ION BOD"), ("Sync.CodeDefinition", "ION BOD"), ("EDI 850/855/856 (Seeburger)", "EDI"),
                       ("Bank statement MT940", "File"), ("Payroll journal import", "File"), ("Carrier rates API", "ION API"),
                       ("Legacy MES (ODBC)", "DB link"), ("Tax engine (Vertex)", "Web service"), ("Sync.ShipmentNotice (3PL)", "ION BOD"),
                       ("Load.Invoice to data warehouse", "ION BOD")],
        "jobs": ["MRP_NIGHTLY", "ATP_REFRESH", "INV_VALUATION", "AP_PAYMENT_RUN", "AR_STATEMENTS", "GL_INTEGRATION_POST",
                 "COST_ROLLUP", "EDI_INBOUND", "EDI_OUTBOUND", "PRINT_INVOICES", "BOD_PUBLISH_ITEMS", "ARCHIVE_SLS",
                 "CYCLE_COUNT_GEN", "SHIP_CONFIRM", "BACKFLUSH", "PLAN_RELEASE", "CURRENCY_RATES", "REPORT_DAILY_SALES"],
        "tables": ["twhinr110", "ttfgld106", "ttdsls401", "ttdpur401", "ttisfc001", "twhinh220", "ttfgld410", "ttcibd001",
                   "ttccom100", "ttdsls400", "tticst001", "twhltc100", "tttaad511", "ttfacp200", "ttfacr200"],
        "db": ("Microsoft SQL Server", "14.0.3465 (2017) Enterprise"),
        "processes": {"Order to Cash": 1, "Procure to Pay": 1, "Plan to Produce": 1, "Record to Report": 1, "Warehouse Management": 1,
                      "Service": 0.15, "Project": 0.0, "Quality": 0.3},
        "modules": [("Sales", "Order to Cash"), ("Procurement", "Procure to Pay"), ("Manufacturing", "Plan to Produce"),
                    ("Financials", "Record to Report"), ("Warehousing", "Warehouse Management"), ("Service", "Service"),
                    ("Project", "Project"), ("Quality", "Quality"), ("Freight", "Warehouse Management"), ("Enterprise Planning", "Plan to Produce")],
    },
    "m3": {
        "release": "13.4 on-premises (MAK modified)",
        "versions": [("Infor M3 Business Engine", "13.4", "Last on-premises release line; customers migrating to M3 CE"),
                     ("M3 UI (H5)", "10.3.1", ""), ("M3 Enterprise Collaborator (MEC)", "11.4.3", ""),
                     ("Infor OS / ION", "12.0.24", ""), ("Grid", "1.13", "")],
        "companies": [("100/AAA", "HVI Foods North America", "USD"), ("100/BBB", "HVI Foods Canada", "CAD"),
                      ("200/EU1", "HVI Foods Europe", "EUR")],
        "site_type": "Facility",
        "cust_types": [("MAK modification", "Modification", 1), ("XtendM3 extension", "Extension", 0), ("H5 script", "Script", 0),
                       ("MEC map", "Extension", 0), ("Mashup", "Extension", 0), ("Custom table (CUGEX/EXT)", "Data", 0),
                       ("Personalization", "Configuration", 0), ("Custom MI program", "Modification", 1)],
        "areas": ["OIS", "PPS", "MMS", "PMS", "ARS", "APS", "GLS", "CRS", "MWS", "RPS"],
        "obj": lambda a, i: f"{a}{100 + i * 7 % 900}",
        "roles": ["CS_REP", "CS_MANAGER", "PURCHASER", "AP_CLERK", "AR_CLERK", "ACCOUNTANT", "PLANNER", "PRODUCTION", "WAREHOUSE",
                  "FINANCE_MGR", "QUALITY", "M3_ADMIN", "MEC_ADMIN"],
        "functions": {"vendor_master": "CRS620", "purchase_order": "PPS200", "receipt": "PPS300", "ap_invoice": "APS100",
                      "payment": "APS130", "customer_master": "CRS610", "sales_order": "OIS100", "credit": "OIS275",
                      "ar_receipt": "ARS110", "journal": "GLS100", "period_close": "CRS750", "item_master": "MMS001",
                      "inventory_adjust": "MMS850", "user_admin": "MNS150", "bank_master": "CRS692", "price_list": "OIS017",
                      "production_order": "PMS100", "cost_price": "PCS260"},
        "interfaces": [("MEC: ORDERS EDIFACT inbound", "MEC"), ("MEC: DESADV outbound", "MEC"), ("MEC: INVOIC outbound", "MEC"),
                       ("Sync.ItemMaster (PLM)", "ION BOD"), ("Sync.CustomerPartyMaster (CRM)", "ION BOD"),
                       ("Process.ShipmentNotice (3PL)", "ION BOD"), ("Bank payment file (ISO 20022)", "File"),
                       ("Weighbridge integration", "ION API"), ("Lab LIMS results", "ION API"), ("Legacy pricing DB", "DB link"),
                       ("Load.Invoice to Birst", "ION BOD"), ("Retailer portal API", "ION API"), ("WMS (Manhattan) tasks", "MEC")],
        "jobs": ["MRP_RUN (MMS900)", "AUTO_JOB_ALLOC (MWS910)", "PICKLIST_PRINT", "INVOICE_PRINT (OIS180)", "AP_PROPOSAL (APS130)",
                 "GL_UPDATE (GLS040)", "COST_UPD (PCS200)", "STOCK_VALUE (MMS850)", "PRICE_UPD (OIS017)", "MEC_POLL",
                 "LOT_EXPIRY_CHECK", "CREDIT_CHECK_BATCH", "DELIVERY_CLOSE", "BIRST_EXTRACT", "EDI_ACK"],
        "tables": ["MITTRA", "FGLEDG", "OOLINE", "MPLINE", "MWOHED", "MITLOC", "MITBAL", "OOHEAD", "FSLEDG", "FPLEDG", "MITMAS",
                   "OCUSMA", "CIDMAS", "MHDISL", "MWOMAT"],
        "db": ("Microsoft SQL Server", "15.0.4385 (2019) Standard"),
        "processes": {"Order to Cash": 1, "Procure to Pay": 1, "Plan to Produce": 0.8, "Record to Report": 1, "Warehouse Management": 1,
                      "Service": 0.0, "Quality": 0.6, "Project": 0.0},
        "modules": [("Customer Order", "Order to Cash"), ("Purchase", "Procure to Pay"), ("Manufacturing", "Plan to Produce"),
                    ("Financials", "Record to Report"), ("Warehouse", "Warehouse Management"), ("Quality Management", "Quality"),
                    ("Rental", "Service"), ("Project", "Project"), ("Supply Chain Planning", "Plan to Produce"), ("Catch weight", "Warehouse Management")],
    },
    "csi": {
        "release": "SyteLine 9.01.10 on-premises",
        "versions": [("CloudSuite Industrial (SyteLine)", "9.01.10", "Two major versions behind CSI 10 / CloudSuite Industrial"),
                     ("Mongoose framework", "9.01.10", ""), ("Infor OS / ION", "2021.10", ""), ("Infor Ming.le", "12.0.40", "")],
        "companies": [("HVIUS", "HVI Precision US", "USD"), ("HVICA", "HVI Precision Canada", "CAD"), ("HVIUK", "HVI Precision UK", "GBP")],
        "site_type": "Warehouse",
        "cust_types": [("IDO extension class", "Extension", 0), ("Form personalization", "Configuration", 0),
                       ("Event handler", "Extension", 0), ("User-defined field", "Configuration", 0),
                       ("Stored procedure", "Modification", 1), ("Vendor-level form edit", "Modification", 1),
                       ("Custom report (SSRS)", "Report", 0)],
        "areas": ["CustomerOrders", "PurchaseOrders", "Jobs", "Items", "Ledger", "Inventory", "Shipping", "Invoices", "Planning", "Service"],
        "obj": lambda a, i: f"{a}_Custom{i}" if i % 3 else f"ue_{a}{i}",
        "roles": ["ORDER_ENTRY", "SALES_MGR", "BUYER", "AP", "AR", "GL", "PLANNER", "SHOP", "SHIPPING", "CONTROLLER", "ENGINEER",
                  "IT_ADMIN", "SITE_ADMIN"],
        "functions": {"vendor_master": "Vendors", "purchase_order": "PurchaseOrders", "receipt": "PurchaseOrderReceiving",
                      "ap_invoice": "APVouchersAndAdjustments", "payment": "APPaymentGeneration", "customer_master": "Customers",
                      "sales_order": "CustomerOrders", "credit": "OrderCreditHoldMaintenance", "ar_receipt": "ARPayments",
                      "journal": "JournalEntries", "period_close": "AccountingPeriods", "item_master": "Items",
                      "inventory_adjust": "QuantityAdjustment", "user_admin": "Users", "bank_master": "BankReconciliations",
                      "price_list": "ItemPricing", "production_order": "Jobs", "cost_price": "ItemCostMaintenance"},
        "interfaces": [("Sync.SalesOrder (Salesforce)", "ION BOD"), ("Sync.ItemMaster (PLM)", "ION BOD"), ("EDI 850/810 (TrueCommerce)", "EDI"),
                       ("Avalara tax", "Web service"), ("Bank positive pay", "File"), ("Shipping (UPS/FedEx)", "ION API"),
                       ("MES machine data", "DB link"), ("Payroll GL import", "File"), ("Sync.ShipmentNotice (3PL)", "ION BOD"),
                       ("Load.Invoice to data warehouse", "ION BOD")],
        "jobs": ["MRP/APS planning", "Backflush", "Cost rollup", "Invoicing", "Print order verification", "EDI inbound", "EDI outbound",
                 "AR finance charges", "AP payment generation", "Ledger posting", "Cycle count generation", "Replication",
                 "Purge old data", "Report daily shipments"],
        "tables": ["matltran_mst", "ledger_mst", "coitem_mst", "poitem_mst", "jobtran_mst", "job_mst", "item_mst", "co_mst",
                   "artran_mst", "aptrxp_mst", "matltrack_mst", "jobmatl_mst", "customer_mst", "vendor_mst", "BGTaskHistory"],
        "db": ("Microsoft SQL Server", "13.0.6435 (2016) Standard"),
        "processes": {"Order to Cash": 1, "Procure to Pay": 1, "Plan to Produce": 1, "Record to Report": 1, "Warehouse Management": 0.8,
                      "Service": 0.25, "Quality": 0.0, "Project": 0.1},
        "modules": [("Customer Orders", "Order to Cash"), ("Purchasing", "Procure to Pay"), ("Production / Jobs", "Plan to Produce"),
                    ("Financials", "Record to Report"), ("Inventory", "Warehouse Management"), ("Service", "Service"),
                    ("Quality", "Quality"), ("Project", "Project"), ("APS Planning", "Plan to Produce"), ("Multi-site", "Record to Report")],
    },
}

FIRST = ["Alex", "Sam", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Jamie", "Avery", "Quinn", "Drew", "Rowan", "Kai", "Robin",
         "Elliot", "Harper", "Reese", "Skyler", "Parker", "Emery", "Logan", "Dana", "Blake", "Cameron"]
LAST = ["Lee", "Patel", "Garcia", "Nguyen", "Smith", "Kowalski", "Okafor", "Jensen", "Rossi", "Silva", "Chen", "Muller", "Haddad",
        "Novak", "Brennan", "Ito", "Moreau", "Larsen", "Diaz", "Khan"]


def build(product: str = "ln") -> dict:
    if product not in PROFILE:
        raise ValueError(f"Demo data is not available for {product}")
    rnd = random.Random(f"infor360-{product}")
    P = PROFILE[product]
    today = date.today()
    ev: dict[str, list] = {k: [] for k in schema.DATASETS}

    ev["versions"] = [{"component": c, "version": v, "notes": n} for c, v, n in P["versions"]]
    ev["versions"].append({"component": "Database", "version": f"{P['db'][0]} {P['db'][1]}", "notes": ""})
    ev["companies"] = [{"company": c, "name": n, "currency": cur, "status": "Active"} for c, n, cur in P["companies"]]
    ev["companies"].append({"company": "999" if product == "ln" else "999/OLD", "name": "HVI Legacy (dormant)", "currency": "USD", "status": "Active"})
    for c, n, _ in P["companies"]:
        for w in range(rnd.randint(2, 6)):
            ev["sites"].append({"site": f"{c[-3:]}W{w + 1}", "name": f"{n.split()[-1]} site {w + 1}", "type": P["site_type"], "company": c})

    # ---------------------------------------------------------------- users and security
    n_users = rnd.randint(260, 340)
    for i in range(n_users):
        fn, ln_ = rnd.choice(FIRST), rnd.choice(LAST)
        uid = (fn[0] + ln_).lower()[:8] + (str(i) if i > 20 else "")
        r = rnd.random()
        last = today - timedelta(days=int(rnd.expovariate(1 / 25))) if r < 0.78 else (today - timedelta(days=rnd.randint(95, 900)) if r < 0.95 else None)
        ev["users"].append({"user_id": uid, "name": f"{fn} {ln_}", "status": "Active" if rnd.random() > 0.08 else "Inactive",
                            "user_type": rnd.choices(["Full", "Limited", "Self-service"], [0.62, 0.3, 0.08])[0],
                            "last_login": last.isoformat() if last else "", "is_admin": rnd.random() < 0.03})
    for g in ["admin", "test", "training", "interface", "batch", "support1", "temp_audit", "shared_wh"]:
        ev["users"].append({"user_id": g, "name": g.title() + " account", "status": "Active", "user_type": "Full",
                            "last_login": (today - timedelta(days=rnd.randint(0, 400))).isoformat(), "is_admin": g in ("admin", "support1")})
    roles = P["roles"]
    F = P["functions"]
    role_fx = {
        roles[0]: ["sales_order"], roles[1]: ["sales_order", "price_list"],
        roles[2]: ["purchase_order"], roles[3]: ["ap_invoice"],
        roles[4]: ["ar_receipt"], roles[5]: ["journal"],
        roles[6]: ["production_order", "item_master"], roles[7]: ["production_order"],
        roles[8]: ["receipt"], roles[9]: ["journal", "period_close", "bank_master", "cost_price"],
        roles[10]: ["item_master", "cost_price"], roles[11]: ["user_admin"], roles[12]: list(F),
    }
    for role, fx in role_fx.items():
        for f in fx:
            ev["role_functions"].append({"role": role, "function": F[f], "function_desc": f.replace("_", " ").title(), "area": f.split("_")[0]})
    for u in ev["users"]:
        k = 1 + int(rnd.random() < 0.18) + int(rnd.random() < 0.05)
        for role in rnd.sample(roles[:11], k):
            ev["user_roles"].append({"user_id": u["user_id"], "role": role})
        if u["is_admin"] or rnd.random() < 0.025:
            ev["user_roles"].append({"user_id": u["user_id"], "role": roles[12]})
        if u["user_id"] in ("admin", "support1"):
            ev["user_roles"].append({"user_id": u["user_id"], "role": roles[11]})

    ev["parameters"] = [
        {"area": "Authentication", "parameter": "Single sign-on (Infor Ming.le / IFS)", "value": "Enabled", "expected": "Enabled", "compliant": True},
        {"area": "Authentication", "parameter": "Password minimum length", "value": "6", "expected": ">= 12", "compliant": False},
        {"area": "Authentication", "parameter": "Password expiry (days)", "value": "0 (never)", "expected": "<= 90 or MFA", "compliant": False},
        {"area": "Authentication", "parameter": "Multi-factor authentication", "value": "Not configured", "expected": "Enabled", "compliant": False},
        {"area": "Audit", "parameter": "Table / field audit on master data", "value": "Partial (items only)", "expected": "Customers, suppliers, bank, items", "compliant": False},
        {"area": "Audit", "parameter": "Audit trail retention (days)", "value": "365", "expected": ">= 365", "compliant": True},
        {"area": "Authorisation", "parameter": "Default role for new users", "value": "None", "expected": "None", "compliant": True},
        {"area": "Authorisation", "parameter": "Company / site data restrictions", "value": "Not used", "expected": "Used for multi-company", "compliant": False},
        {"area": "System", "parameter": "Database encryption at rest (TDE)", "value": "Off", "expected": "On", "compliant": False},
        {"area": "System", "parameter": "TLS on application server / ION endpoints", "value": "TLS 1.2", "expected": "TLS 1.2+", "compliant": True},
    ]

    # ---------------------------------------------------------------- customizations
    n_cust = {"ln": 412, "m3": 286, "csi": 238}[product]
    weights = {"ln": [30, 25, 8, 20, 8, 4, 5], "m3": [24, 10, 18, 14, 8, 8, 18, 4], "csi": [18, 26, 14, 16, 12, 6, 8]}[product]
    for i in range(n_cust):
        typ, layer, touches = rnd.choices(P["cust_types"], weights)[0]
        area = rnd.choice(P["areas"])
        lines = 0 if layer == "Configuration" else int(rnd.lognormvariate(5.2, 1.1))
        mod = today - timedelta(days=int(rnd.expovariate(1 / 700)))
        used = today - timedelta(days=int(rnd.expovariate(1 / 60))) if rnd.random() < 0.72 else None
        ev["customizations"].append({
            "object_id": f"{typ[:3].upper()}-{i:04d}", "name": P["obj"](area, i), "type": typ, "layer": layer, "area": area,
            "owner": rnd.choice(["Implementation 2014", "Phase 2 2016", "Partner (Acme Consulting)", "In-house IT", "Upgrade 2019"]),
            "lines": lines, "modified": mod.isoformat(), "last_used": used.isoformat() if used else "",
            "touches_standard": bool(touches), "description": f"{typ} for {area} {rnd.choice(['pricing', 'approval', 'validation', 'print layout', 'interface', 'allocation', 'credit check', 'label', 'costing', 'planning'])}"})
    pref = {"ln": "tq", "m3": "X", "csi": "XX"}[product]
    for i in range(rnd.randint(25, 60)):
        kind = rnd.choice(["USER_TABLE", "VIEW", "SQL_STORED_PROCEDURE", "SQL_TRIGGER"])
        ev["custom_db_objects"].append({"name": f"{pref}{rnd.choice(['RPT', 'INT', 'TMP', 'HIST', 'BK'])}_{i:03d}", "kind": kind,
                                        "schema": "dbo", "modified": (today - timedelta(days=rnd.randint(10, 2500))).isoformat()})

    # ---------------------------------------------------------------- batch
    for j in P["jobs"]:
        runs = rnd.choice([30, 30, 30, 60, 120, 4, 1, 720])
        fail = int(runs * max(0, rnd.gauss(0.03, 0.05)))
        avg = round(rnd.lognormvariate(2.4, 1.0), 1)
        ev["jobs"].append({"job": j, "description": j.replace("_", " ").title(), "schedule": "Daily" if runs <= 30 else "Intraday",
                           "status": rnd.choice(["Waiting", "Waiting", "Waiting", "Blocked"]) if fail < runs else "Blocked",
                           "runs_30d": runs, "failures_30d": fail, "avg_minutes": avg, "max_minutes": round(avg * rnd.uniform(1.2, 4.5), 1),
                           "last_run": (today - timedelta(days=rnd.choice([0, 0, 0, 1, 2, 45]))).isoformat(),
                           "business_hours_pct": rnd.choice([0, 0, 5, 20, 60, 100])})

    # ---------------------------------------------------------------- integrations
    for name, tech in P["interfaces"]:
        msgs = int(rnd.lognormvariate(8, 1.5))
        err = int(msgs * max(0, rnd.gauss(0.012, 0.025)))
        ev["interfaces"].append({"name": name, "technology": tech, "direction": rnd.choice(["Inbound", "Outbound", "Bi-directional"]),
                                 "partner": name.split("(")[-1].rstrip(")") if "(" in name else "External", "messages_30d": msgs,
                                 "errors_30d": err, "status": "Active" if rnd.random() > 0.1 else "Inactive"})

    # ---------------------------------------------------------------- data
    for t in P["tables"]:
        rows = int(rnd.lognormvariate(14.5, 1.6))
        ev["table_stats"].append({"table": t, "rows": rows, "size_mb": round(rows * rnd.uniform(0.4, 1.6) / 1000, 1),
                                  "oldest_year": rnd.choice([2004, 2008, 2011, 2014, 2016])})
    for c, _, _ in P["companies"]:
        for ent, rule, base, rate in [("Business partner" if product == "ln" else "Customer", "Duplicate name", 6200, 0.041),
                                      ("Business partner" if product == "ln" else "Customer", "No credit limit", 6200, 0.12),
                                      ("Supplier", "Duplicate name", 2400, 0.028), ("Item", "No item group", 48000, 0.015),
                                      ("Item", "Duplicate description", 48000, 0.052), ("Item", "No standard cost", 48000, 0.021),
                                      ("Supplier", "No bank account / payment method", 2400, 0.034)]:
            total = int(base * rnd.uniform(0.4, 1.2))
            ev["data_quality"].append({"entity": ent, "rule": rule, "company": c, "total": total, "failing": int(total * rate * rnd.uniform(0.5, 1.6))})

    # ---------------------------------------------------------------- process volumes and modules
    docs = {"Order to Cash": [("Sales orders", 42000), ("Shipments", 51000), ("Customer invoices", 47000)],
            "Procure to Pay": [("Purchase orders", 23000), ("Receipts", 31000), ("Supplier invoices", 29000)],
            "Plan to Produce": [("Production orders", 18000), ("Planned orders released", 26000)],
            "Record to Report": [("GL transactions", 1_250_000), ("Manual journals", 3200)],
            "Warehouse Management": [("Inventory transactions", 2_600_000), ("Cycle counts", 9000)],
            "Service": [("Service orders", 6000)], "Quality": [("Inspections", 12000)], "Project": [("Project hours", 30000)]}
    for proc, act in P["processes"].items():
        for d, base in docs.get(proc, []):
            if act <= 0:
                ev["transactions"].append({"process": proc, "document": d, "company": "", "count_12m": 0, "count_prev_12m": rnd.randint(0, 40)})
                continue
            n = int(base * act * rnd.uniform(0.6, 1.4))
            ev["transactions"].append({"process": proc, "document": d, "company": "", "count_12m": n,
                                       "count_prev_12m": int(n * rnd.uniform(0.8, 1.15))})
    for mod, proc in P["modules"]:
        act = P["processes"].get(proc, 0)
        txn = sum(t["count_12m"] for t in ev["transactions"] if t["process"] == proc) if act > 0 else 0
        if mod in ("Project", "Rental", "Quality Management", "Quality") and act < 0.5:
            txn = int(txn * 0.01)
        ev["modules"].append({"module": mod, "area": proc, "installed": True, "txn_12m": txn,
                              "last_activity": (today - timedelta(days=1 if txn > 1000 else rnd.randint(200, 1500))).isoformat()})

    # ---------------------------------------------------------------- reports
    for i in range(rnd.randint(140, 220)):
        custom = rnd.random() < 0.55
        ev["reports"].append({"name": f"{'X' if custom else ''}RPT{i:04d}", "type": rnd.choice(["Application report", "SSRS", "Birst dashboard", "Excel add-in", "Output document"]),
                              "runs_90d": int(rnd.expovariate(1 / 40)) if rnd.random() < 0.7 else 0, "custom": custom})

    log = [{"key": k, "dataset": k, "status": "ok", "rows": len(v), "ms": 0, "error": "", "verify": False} for k, v in ev.items()]
    out = assemble(ev, log)
    out["meta"] = {"product": product, "source": "demo", "client": CLIENT, "release": P["release"], "database": " ".join(P["db"]),
                   "deployment": "On-premises", "generated": datetime.now().isoformat(timespec="seconds")}
    return out
