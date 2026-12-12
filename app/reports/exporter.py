"""Deliverables: interactive HTML report, Excel workbook, Word report and JSON."""
from __future__ import annotations

import io
import json
from datetime import datetime
from html import escape

from ..config import APP_NAME, APP_VERSION, OUTPUT_DIR
from ..core import store
from ..core.models import MODULE_BY_ID, MODULES, PRODUCTS, SEVERITIES
from . import charts

EXPORTS = {
    "html": {"label": "Interactive HTML report (.html)", "mime": "text/html", "ext": "html"},
    "xlsx": {"label": "Assessment workbook (.xlsx)", "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "ext": "xlsx"},
    "docx": {"label": "Assessment report (.docx)", "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "ext": "docx"},
    "json": {"label": "Raw results (.json)", "mime": "application/json", "ext": "json"},
}
SEV_COLOR = {"Critical": "#991b1b", "High": "#dc2626", "Medium": "#d97706", "Low": "#2563eb", "Info": "#6b7280"}


def _bundle(aid: str) -> dict:
    a = store.get_assessment(aid)
    if not a:
        raise KeyError("Assessment not found")
    res = store.load_results(aid)
    ordered = [res[m["id"]] for m in MODULES if m["id"] in res]
    return {"assessment": a, "results": ordered, "findings": store.list_findings(aid), "audit": store.list_audit(aid)}


def export(aid: str, fmt: str) -> tuple[bytes, str, str]:
    b = _bundle(aid)
    a = b["assessment"]
    name = f"Infor360_{(a['client'] or 'client').replace(' ', '_')[:30]}_{a['product']}_{datetime.now():%Y%m%d}.{EXPORTS[fmt]['ext']}"
    data = {"html": html, "xlsx": xlsx, "docx": docx, "json": lambda b: json.dumps(b, indent=2, default=str).encode()}[fmt](b)
    out = OUTPUT_DIR / aid
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_bytes(data)
    store.audit(aid, "Export", name)
    return data, name, EXPORTS[fmt]["mime"]


# ---------------------------------------------------------------- HTML
CSS = """
*{box-sizing:border-box}body{font-family:Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:0;color:#1f2937;background:#f8fafc}
header{background:linear-gradient(120deg,#0f172a,#1e3a8a);color:#fff;padding:28px 40px}header h1{margin:0 0 6px;font-size:26px}
header .sub{opacity:.8}nav{position:sticky;top:0;background:#fff;border-bottom:1px solid #e5e7eb;padding:8px 40px;z-index:5;display:flex;gap:6px;flex-wrap:wrap}
nav a{font-size:13px;color:#1e3a8a;text-decoration:none;padding:4px 8px;border-radius:6px}nav a:hover{background:#eef2ff}
main{padding:24px 40px;max-width:1400px;margin:auto}section{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:20px 24px;margin:0 0 20px}
h2{margin:0 0 4px;font-size:20px}.score{float:right;font-size:28px;font-weight:700}.lbl{font-size:12px;color:#6b7280;text-align:right}
.kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;margin:14px 0}.kpi{border:1px solid #e5e7eb;border-radius:10px;padding:10px 12px}
.kpi .v{font-size:20px;font-weight:650}.kpi .l{font-size:12px;color:#6b7280}.kpi.bad .v{color:#dc2626}.kpi.warn .v{color:#d97706}.kpi.good .v{color:#059669}
.charts{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:16px}.chart{width:100%;height:auto}figure{margin:0}figcaption{font-size:13px;font-weight:600;margin:6px 0}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:6px 0 14px}th{background:#f1f5f9;text-align:left;cursor:pointer;position:sticky;top:44px}
th,td{border-bottom:1px solid #e5e7eb;padding:5px 8px;vertical-align:top}tr:hover td{background:#f8fafc}
details{margin:8px 0}summary{cursor:pointer;font-weight:600;font-size:14px}.sev{color:#fff;border-radius:6px;padding:1px 7px;font-size:11px;font-weight:600}
.gap{background:#fffbeb;border-left:4px solid #f59e0b;padding:6px 10px;font-size:13px;margin:4px 0}.muted{color:#6b7280}.find{border-left:4px solid #e5e7eb;padding:6px 12px;margin:8px 0}
input.filter{padding:6px 10px;border:1px solid #cbd5e1;border-radius:8px;width:320px;margin:4px 0}
@media print{nav{display:none}section{break-inside:avoid}}
"""
JS = """
document.querySelectorAll('table').forEach(t=>{t.querySelectorAll('th').forEach((th,i)=>th.onclick=()=>{const b=t.tBodies[0];const r=[...b.rows];const asc=th.dataset.s!=='1';th.dataset.s=asc?'1':'0';
r.sort((x,y)=>{const a=x.cells[i].innerText,c=y.cells[i].innerText;const na=parseFloat(a.replace(/[,%]/g,'')),nc=parseFloat(c.replace(/[,%]/g,''));
return (isNaN(na)||isNaN(nc)?a.localeCompare(c):na-nc)*(asc?1:-1)});r.forEach(x=>b.appendChild(x))})});
document.querySelectorAll('input.filter').forEach(inp=>inp.oninput=()=>{const q=inp.value.toLowerCase();document.querySelectorAll(inp.dataset.t+' tbody tr').forEach(tr=>tr.style.display=tr.innerText.toLowerCase().includes(q)?'':'none')});
"""


def _table(t: dict, limit: int = 2000) -> str:
    head = "".join(f"<th>{escape(str(c))}</th>" for c in t["columns"])
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>" for row in t["rows"][:limit])
    more = f'<div class="muted">Showing {limit:,} of {len(t["rows"]):,} rows; the workbook has all.</div>' if len(t["rows"]) > limit else ""
    note = f'<div class="muted">{escape(t.get("note", ""))}</div>' if t.get("note") else ""
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{more}{note}"


def html(b: dict) -> bytes:
    a = b["assessment"]
    res = b["results"]
    sc = next((r for r in res if r["module"] == "scorecard"), None)
    prod = PRODUCTS[a["product"]]["short"]
    nav = "".join(f'<a href="#{r["module"]}">{escape(r["title"])}</a>' for r in res) + '<a href="#findings">Findings</a>'
    parts = []
    for r in ([sc] if sc else []) + [x for x in res if x["module"] != "scorecard"]:
        score = f'<div class="score">{r["score"]:.0f}<div class="lbl">{escape(r["score_label"])}</div></div>' if r["score"] is not None else ""
        kp = "".join(f'<div class="kpi {k["tone"]}"><div class="v">{escape(str(k["value"]))}</div><div class="l">{escape(k["label"])}'
                     f'{"<br>" + escape(str(k["hint"])) if k.get("hint") else ""}</div></div>' for k in r["kpis"])
        ch = "".join(f'<figure><figcaption>{escape(c["title"])}</figcaption>{charts.render(c)}</figure>' for c in r["charts"] if c.get("labels"))
        gaps = "".join(f'<div class="gap">{escape(g)}</div>' for g in r["gaps"])
        narr = "".join(f"<p>{escape(p)}</p>" for p in r.get("narrative", []))
        tabs = "".join(f'<details {"open" if i == 0 and len(t["rows"]) < 40 else ""}><summary>{escape(t["name"])} ({len(t["rows"]):,})</summary>{_table(t)}</details>'
                       for i, t in enumerate(r["tables"]))
        fnd = "".join(f'<div class="find" style="border-color:{SEV_COLOR[f["severity"]]}"><span class="sev" style="background:{SEV_COLOR[f["severity"]]}">'
                      f'{f["severity"]}</span> <b>{escape(f["title"])}</b><div>{escape(f["detail"])}</div>'
                      f'<div class="muted">Recommendation: {escape(f["recommendation"])}</div></div>' for f in r["findings"])
        parts.append(f'<section id="{r["module"]}">{score}<h2>{escape(r["title"])}</h2><p>{escape(r["summary"])}</p>{narr}'
                     f'<div class="kpis">{kp}</div><div class="charts">{ch}</div>{gaps}{tabs}'
                     f'{"<details><summary>Findings (" + str(len(r["findings"])) + ")</summary>" + fnd + "</details>" if fnd else ""}</section>')
    frows = [[f["severity"], MODULE_BY_ID[f["module"]]["name"], f["title"], f["recommendation"], f.get("effort", ""), f["status"], f["owner"], f["comment"]]
             for f in b["findings"]]
    parts.append(f'<section id="findings"><h2>Findings register ({len(frows)})</h2><input class="filter" data-t="#findings" placeholder="Filter findings">'
                 + _table({"columns": ["Severity", "Module", "Finding", "Recommendation", "Effort", "Status", "Owner", "Comment"], "rows": frows}) + "</section>")
    signed = f" | Signed off by {escape(a['signed_off_by'])} on {escape(a['signed_off_at'])}" if a.get("signed_off_by") else ""
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(APP_NAME)} - {escape(a['client'] or '')}</title><style>{CSS}</style></head><body>
<header><h1>{escape(APP_NAME)}</h1><div class="sub">{escape(a['client'] or '')} | {escape(prod)} {escape(a.get('release') or '')} | {escape(a['environment'] or '')}
| {escape(a['name'])} | generated {datetime.now():%Y-%m-%d %H:%M}{signed}{' | DEMO DATA' if a['demo'] else ''}</div></header>
<nav>{nav}</nav><main>{''.join(parts)}<p class="muted">{escape(APP_NAME)} v{APP_VERSION}. Read-only assessment; scores are rule-based and indicative.</p></main>
<script>{JS}</script></body></html>"""
    return doc.encode("utf-8")


# ---------------------------------------------------------------- Excel
def xlsx(b: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    hdr_fill, hdr_font = PatternFill("solid", fgColor="1E3A8A"), Font(color="FFFFFF", bold=True)

    def sheet(ws, columns, rows):
        ws.append(columns)
        for c in ws[1]:
            c.fill, c.font = hdr_fill, hdr_font
        for row in rows:
            ws.append([v if isinstance(v, (int, float)) else str(v) for v in row])
        for i, col in enumerate(columns, 1):
            width = max([len(str(col))] + [len(str(r[i - 1])) for r in rows[:200] if i - 1 < len(r)])
            ws.column_dimensions[get_column_letter(i)].width = min(60, max(10, width + 2))
        ws.freeze_panes = "A2"
        if rows:
            ws.auto_filter.ref = ws.dimensions

    a = b["assessment"]
    ws = wb.active
    ws.title = "Summary"
    ws.append([APP_NAME])
    ws["A1"].font = Font(size=16, bold=True)
    for k, v in [("Client", a["client"]), ("Product", PRODUCTS[a["product"]]["name"]), ("Release", a.get("release")), ("Environment", a["environment"]),
                 ("Assessment", a["name"]), ("Generated", datetime.now().strftime("%Y-%m-%d %H:%M")), ("Demo data", "Yes" if a["demo"] else "No")]:
        ws.append([k, v or ""])
    ws.append([])
    ws.append(["Module", "Score", "Rating", "Findings", "Summary"])
    for c in ws[ws.max_row]:
        c.fill, c.font = hdr_fill, hdr_font
    for r in b["results"]:
        ws.append([r["title"], r["score"] if r["score"] is not None else "", r["score_label"], len(r["findings"]), r["summary"]])
        ws.cell(ws.max_row, 5).alignment = Alignment(wrap_text=True)
    ws.column_dimensions["A"].width, ws.column_dimensions["E"].width = 34, 110
    sheet(wb.create_sheet("Findings"), ["ID", "Severity", "Module", "Category", "Finding", "Detail", "Recommendation", "Effort", "Status", "Owner", "Comment"],
          [[f["id"], f["severity"], MODULE_BY_ID[f["module"]]["name"], f["category"], f["title"], f["detail"], f["recommendation"], f.get("effort", ""),
            f["status"], f["owner"], f["comment"]] for f in b["findings"]])
    used = {"Summary", "Findings"}
    for r in b["results"]:
        for t in r["tables"]:
            if not t["rows"]:
                continue
            base = f"{r['module'][:6]}-{t['name']}"
            for ch in "[]:*?/\\":
                base = base.replace(ch, " ")
            nm, k = base[:31], 2
            while nm in used:
                nm = f"{base[:28]}~{k}"
                k += 1
            used.add(nm)
            sheet(wb.create_sheet(nm), t["columns"], t["rows"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- Word
def docx(b: dict) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor
    a = b["assessment"]
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)
    t = d.add_heading(APP_NAME, 0)
    t.alignment = WD_ALIGN_PARAGRAPH.LEFT
    d.add_paragraph(f"{a['client'] or ''} | {PRODUCTS[a['product']]['name']} {a.get('release') or ''} | {a['environment'] or ''}")
    d.add_paragraph(f"Generated {datetime.now():%d %B %Y}" + (" | DEMO DATA" if a["demo"] else ""))
    sc = next((r for r in b["results"] if r["module"] == "scorecard"), None)
    d.add_heading("1. Executive summary", 1)
    if sc:
        d.add_paragraph(sc["summary"])
        for p in sc.get("narrative", []):
            d.add_paragraph(p)
        tb = next((t for t in sc["tables"] if t["name"] == "Dimension scores"), None)
        if tb:
            _doc_table(d, tb["columns"], tb["rows"])
    sev = {s: sum(1 for f in b["findings"] if f["severity"] == s) for s in SEVERITIES}
    d.add_paragraph("Findings by severity: " + ", ".join(f"{k} {v}" for k, v in sev.items() if v))
    d.add_heading("2. Module results", 1)
    for i, r in enumerate([x for x in b["results"] if x["module"] != "scorecard"], 1):
        d.add_heading(f"2.{i} {r['title']}" + (f"  ({r['score']:.0f}/100, {r['score_label']})" if r["score"] is not None else ""), 2)
        d.add_paragraph(r["summary"])
        if r["kpis"]:
            _doc_table(d, ["Indicator", "Value", "Note"], [[k["label"], k["value"], k.get("hint", "")] for k in r["kpis"]])
        for g in r["gaps"]:
            p = d.add_paragraph(f"Evidence gap: {g}")
            p.runs[0].font.color.rgb = RGBColor(0xB4, 0x53, 0x09)
        for t in r["tables"][:3]:
            if t["rows"]:
                d.add_paragraph(t["name"], style="Heading 4")
                _doc_table(d, t["columns"], t["rows"][:25])
                if len(t["rows"]) > 25:
                    d.add_paragraph(f"First 25 of {len(t['rows'])} rows; the workbook has all of them.").runs[0].italic = True
    d.add_heading("3. Findings and recommendations", 1)
    for f in b["findings"]:
        if f["severity"] in ("Info",):
            continue
        p = d.add_paragraph()
        run = p.add_run(f"[{f['severity']}] {f['title']}")
        run.bold = True
        d.add_paragraph(f["detail"])
        if f["recommendation"]:
            d.add_paragraph(f"Recommendation: {f['recommendation']}")
    d.add_heading("4. Method and limitations", 1)
    d.add_paragraph("Evidence was collected read-only (SELECT statements, ION API GET / Compass queries, or an offline package run by the client). "
                    "Scores are rule-based and indicative; thresholds and weights are listed in the application settings. "
                    "The SoD screen is indicative and should be confirmed with a GRC tool. Effort figures are a parametric estimate.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _doc_table(d, cols, rows):
    t = d.add_table(rows=1, cols=len(cols))
    t.style = "Light Grid Accent 1"
    for i, c in enumerate(cols):
        t.rows[0].cells[i].text = str(c)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row[:len(cols)]):
            cells[i].text = str(v)
