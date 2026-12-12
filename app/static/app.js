/* Infor ERP Assessment 360 - single-page UI (no external libraries, works offline). */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const S = { meta: null, timer: null, results: null, tables: {} };

async function api(path, opts = {}) {
  const o = { headers: {}, ...opts };
  if (o.body && !(o.body instanceof FormData)) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(o.body); }
  const r = await fetch(path, o);
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) { /* ignore */ } throw new Error(m); }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r;
}
function toast(msg, ms = 3500) { const t = $("#toast"); t.textContent = msg; t.style.display = "block"; clearTimeout(t._h); t._h = setTimeout(() => (t.style.display = "none"), ms); }
const tone = (s) => (s == null ? "" : s >= 75 ? "tone-good" : s >= 55 ? "tone-warn" : "tone-bad");
const fmtScore = (s) => (s == null ? "-" : Math.round(s));

/* ------------------------------------------------------------------ charts (mirror app/reports/charts.py) */
const PAL = ["#2563eb", "#0d9488", "#d97706", "#7c3aed", "#db2777", "#65a30d", "#0891b2", "#dc2626", "#4b5563", "#ca8a04"];
const Charts = {
  bar(L, V, w = 560, h = 260) {
    const mx = Math.max(1, ...V), pl = 40, pb = 60, bw = (w - pl - 10) / Math.max(1, V.length);
    let o = `<svg viewBox="0 0 ${w} ${h}" class="chart">`;
    for (let i = 0; i < 5; i++) { const y = 10 + (h - pb - 10) * i / 4; o += `<line x1="${pl}" x2="${w - 5}" y1="${y}" y2="${y}" stroke="#e5e7eb"/><text x="${pl - 4}" y="${y + 4}" font-size="10" text-anchor="end" fill="#6b7280">${Math.round(mx * (4 - i) / 4).toLocaleString()}</text>`; }
    V.forEach((v, i) => { const bh = (h - pb - 10) * v / mx, x = pl + i * bw + bw * 0.15, cx = x + bw * 0.35;
      o += `<rect x="${x}" y="${h - pb - bh}" width="${bw * 0.7}" height="${bh}" rx="3" fill="${PAL[0]}"><title>${esc(L[i])}: ${v.toLocaleString()}</title></rect>`;
      o += `<text x="${cx}" y="${h - pb + 12}" font-size="10" text-anchor="end" transform="rotate(-35 ${cx} ${h - pb + 12})">${esc(String(L[i]).slice(0, 22))}</text>`; });
    return o + "</svg>";
  },
  hbar(L, V, w = 560) {
    const mx = Math.max(1, ...V), rh = 22, pl = 190, h = 10 + rh * V.length;
    let o = `<svg viewBox="0 0 ${w} ${h}" class="chart">`;
    V.forEach((v, i) => { const y = 5 + i * rh, bw = (w - pl - 60) * v / mx;
      o += `<text x="${pl - 6}" y="${y + 14}" font-size="11" text-anchor="end">${esc(String(L[i]).slice(0, 30))}</text><rect x="${pl}" y="${y + 3}" width="${Math.max(1, bw)}" height="${rh - 8}" rx="3" fill="${PAL[1]}"><title>${esc(L[i])}: ${v}</title></rect><text x="${pl + bw + 5}" y="${y + 14}" font-size="10" fill="#6b7280">${v.toLocaleString()}</text>`; });
    return o + "</svg>";
  },
  donut(L, V, w = 420, h = 220) {
    const tot = V.reduce((a, b) => a + Math.max(0, b), 0) || 1, cx = 110, cy = h / 2, r = 90, ri = 52;
    let o = `<svg viewBox="0 0 ${w} ${h}" class="chart">`, a0 = -Math.PI / 2;
    V.forEach((v, i) => { if (v <= 0) return; let a1 = a0 + 2 * Math.PI * v / tot; if (v >= tot) a1 -= 1e-4; const lg = a1 - a0 > Math.PI ? 1 : 0;
      const p = (rr, a) => `${cx + rr * Math.cos(a)},${cy + rr * Math.sin(a)}`;
      o += `<path d="M${p(r, a0)} A${r},${r} 0 ${lg} 1 ${p(r, a1)} L${p(ri, a1)} A${ri},${ri} 0 ${lg} 0 ${p(ri, a0)} Z" fill="${PAL[i % 10]}"><title>${esc(L[i])}: ${v}</title></path>`; a0 = a1; });
    o += `<text x="${cx}" y="${cy + 5}" font-size="16" font-weight="600" text-anchor="middle">${Math.round(tot).toLocaleString()}</text>`;
    L.forEach((l, i) => { const y = 20 + i * 18; o += `<rect x="230" y="${y - 10}" width="11" height="11" rx="2" fill="${PAL[i % 10]}"/><text x="246" y="${y}" font-size="11">${esc(String(l).slice(0, 26))} (${(V[i] || 0).toLocaleString()})</text>`; });
    return o + "</svg>";
  },
  radar(L, V, w = 620, h = 360) {
    const n = Math.max(3, V.length), cx = w / 2, cy = h / 2 + 5, r = Math.min(w, h) / 2 - 50;
    const pt = (i, f) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + r * f * Math.cos(a), cy + r * f * Math.sin(a)]; };
    let o = `<svg viewBox="0 0 ${w} ${h}" class="chart">`;
    [0.25, 0.5, 0.75, 1].forEach((g) => { o += `<polygon points="${[...Array(n).keys()].map((i) => pt(i, g).join(",")).join(" ")}" fill="none" stroke="#e5e7eb"/>`; });
    L.forEach((l, i) => { const [x, y] = pt(i, 1), [lx, ly] = pt(i, 1.18); const an = Math.abs(lx - cx) < 10 ? "middle" : lx > cx ? "start" : "end";
      o += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#e5e7eb"/><text x="${lx}" y="${ly + 4}" font-size="11" text-anchor="${an}">${esc(l)} (${Math.round(V[i])})</text>`; });
    o += `<polygon points="${V.map((v, i) => pt(i, v / 100).join(",")).join(" ")}" fill="${PAL[0]}" fill-opacity=".25" stroke="${PAL[0]}" stroke-width="2"/>`;
    return o + "</svg>";
  },
  render(c) { if (!c.labels || !c.labels.length) return ""; return (this[c.type] || this.bar).call(this, c.labels, c.values.map(Number)); },
};

/* ------------------------------------------------------------------ tables */
let tableSeq = 0;
function tableHTML(t, opts = {}) {
  const id = "t" + (++tableSeq);
  S.tables[id] = t;
  const head = t.columns.map((c, i) => `<th data-i="${i}">${esc(c)}</th>`).join("");
  const rows = t.rows.slice(0, opts.limit || 3000).map((r) => "<tr>" + r.map((v) => `<td>${esc(v)}</td>`).join("") + "</tr>").join("");
  return `<div class="row" style="margin:6px 0"><input placeholder="Filter rows" style="max-width:260px" data-filter="${id}">
    <button class="secondary" data-csv="${id}">CSV</button><span class="muted small">${t.rows.length.toLocaleString()} rows${t.note ? " | " + esc(t.note) : ""}</span></div>
    <div class="tablewrap"><table id="${id}"><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function wireTables(root = document) {
  $$("input[data-filter]", root).forEach((inp) => (inp.oninput = () => { const q = inp.value.toLowerCase(); $$(`#${inp.dataset.filter} tbody tr`).forEach((tr) => (tr.style.display = tr.innerText.toLowerCase().includes(q) ? "" : "none")); }));
  $$("button[data-csv]", root).forEach((b) => (b.onclick = () => { const t = S.tables[b.dataset.csv]; const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const csv = [t.columns.map(q).join(","), ...t.rows.map((r) => r.map(q).join(","))].join("\r\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); a.download = (t.name || "table").replace(/\W+/g, "_") + ".csv"; a.click(); }));
  $$("table th[data-i]", root).forEach((th) => (th.onclick = () => { const tb = th.closest("table").tBodies[0], i = +th.dataset.i, asc = th.dataset.s !== "1"; th.dataset.s = asc ? "1" : "0";
    const rows = [...tb.rows]; rows.sort((x, y) => { const a = x.cells[i].innerText, b = y.cells[i].innerText, na = parseFloat(a.replace(/[,%]/g, "")), nb = parseFloat(b.replace(/[,%]/g, ""));
      return (isNaN(na) || isNaN(nb) ? a.localeCompare(b) : na - nb) * (asc ? 1 : -1); }); rows.forEach((r) => tb.appendChild(r)); }));
}

/* ------------------------------------------------------------------ router */
async function route() {
  clearInterval(S.timer);
  S.tables = {};
  const h = location.hash || "#/";
  const app = $("#app");
  try {
    if (!S.meta) S.meta = await api("/api/meta");
    if (h === "#/" || h === "") return home(app);
    if (h === "#/new") return wizard(app);
    if (h === "#/settings") return settings(app);
    const m = h.match(/^#\/a\/([\w-]+)(?:\/(\w+))?/);
    if (m) return assessment(app, m[1], m[2] || "scorecard");
    app.innerHTML = "<p>Not found</p>";
  } catch (e) { app.innerHTML = `<div class="card err">${esc(e.message)}</div>`; }
}
window.addEventListener("hashchange", route);
window.addEventListener("load", route);

/* ------------------------------------------------------------------ home */
async function home(app) {
  const list = await api("/api/assessments");
  const prod = Object.fromEntries(S.meta.products.map((p) => [p.id, p.short]));
  app.innerHTML = `<div class="row" style="justify-content:space-between"><div><h1>Assessments</h1>
    <p class="muted">Read-only 360-degree assessment of Infor LN, M3 and CloudSuite Industrial estates.</p></div>
    <a class="btn" href="#/new">New assessment</a></div>
    <div class="card">${list.length ? `<table><thead><tr><th>Assessment</th><th>Client</th><th>Product</th><th>Mode</th><th>Status</th><th>360 score</th><th>Created</th><th></th></tr></thead><tbody>
    ${list.map((a) => `<tr><td><a href="#/a/${a.id}">${esc(a.name)}</a></td><td>${esc(a.client)}</td><td>${esc(prod[a.product] || a.product)} ${esc(a.release || "")}${a.demo ? ' <span class="badge">demo</span>' : ""}</td>
      <td>${esc(a.mode)}</td><td>${esc(a.status)}</td><td class="${tone(a.score)}"><b>${fmtScore(a.score)}</b></td><td>${esc(a.created_at)}</td>
      <td><button class="danger" data-del="${a.id}">Delete</button></td></tr>`).join("")}</tbody></table>`
      : `<p>No assessments yet. Start with <a href="#/new">New assessment</a>; pick <b>Demo estate</b> to see every screen populated.</p>`}</div>`;
  $$("[data-del]").forEach((b) => (b.onclick = async () => { if (!confirm("Delete this assessment and its evidence?")) return; await api(`/api/assessments/${b.dataset.del}`, { method: "DELETE" }); route(); }));
}

/* ------------------------------------------------------------------ new assessment wizard */
function wizard(app) {
  const W = (S.wiz = S.wiz || { product: "ln", mode: "demo" });
  const prods = S.meta.products.map((p) => `<option value="${p.id}" ${p.status !== "available" ? "disabled" : ""} ${p.id === W.product ? "selected" : ""}>${esc(p.name)}${p.status !== "available" ? " (roadmap)" : ""}</option>`).join("");
  const modes = Object.entries(S.meta.modes).map(([k, v]) => `<div class="mode ${k === W.mode ? "on" : ""}" data-mode="${k}"><b>${{ database: "Database", ionapi: "ION API", offline: "Offline package", demo: "Demo estate" }[k]}</b><span class="small muted">${esc(v)}</span></div>`).join("");
  const p = S.meta.products.find((x) => x.id === W.product);
  const d = S.meta.defaults[W.product] || {};
  app.innerHTML = `<h1>New assessment</h1>
  <div class="card"><h2>1. Product and engagement</h2><div class="grid3">
    <div><label>Infor product</label><select id="product">${prods}</select><div class="small muted" style="margin-top:4px">${esc(p.versions)}<br>Customization model: ${esc(p.customization_model)}</div></div>
    <div><label>Client</label><input id="client" value="${esc(W.client || "")}" placeholder="Client name"><label>Assessment name</label><input id="aname" value="${esc(W.name || "Infor 360 assessment")}"></div>
    <div><label>Environment</label><input id="env" value="${esc(W.env || "PROD")}"><label>Release (shown in reports, used for currency scoring)</label><input id="release" value="${esc(W.release || "")}" placeholder="e.g. LN 10.7, M3 13.4, CSI 9.01"></div>
  </div></div>
  <div class="card"><h2>2. How to collect evidence</h2><div class="modes">${modes}</div><div id="modeForm" style="margin-top:14px"></div></div>
  <div class="card"><h2>3. Scope</h2><div class="checks">${S.meta.modules.map((m) => `<label class="check"><input type="checkbox" class="scope" value="${m.id}" ${m.id === "discovery" || m.id === "scorecard" ? "checked disabled" : "checked"}><span><b>${m.no}. ${esc(m.name)}</b><br><span class="small muted">${esc(m.desc)}</span></span></label>`).join("")}</div></div>
  <div class="row"><button id="start">Start assessment</button><span id="startMsg" class="muted"></span></div>`;
  $("#product").onchange = (e) => { Object.assign(W, readCommon()); W.product = e.target.value; wizard(app); };
  $$(".mode").forEach((el) => (el.onclick = () => { Object.assign(W, readCommon()); W.mode = el.dataset.mode; wizard(app); }));
  const f = $("#modeForm");
  if (W.mode === "demo") f.innerHTML = `<p>Runs every module against a fictional ${esc(p.short)} estate (Harbor Valley Industries). No connection needed.</p>`;
  if (W.mode === "database") f.innerHTML = `<div class="grid3">
      <div><label>Database type</label><select id="db_type">${p.databases.map((x) => `<option value="${x}">${{ sqlserver: "Microsoft SQL Server", oracle: "Oracle", db2: "IBM Db2 / IBM i" }[x]}</option>`).join("")}</select>
        <label>Host</label><input id="host" placeholder="db-server.client.local"><label>Port</label><input id="port" placeholder="1433 / 1521 / 50000"></div>
      <div><label>Database / service name</label><input id="database" placeholder="${W.product === "ln" ? "erplndb" : W.product === "m3" ? "M3FDBPRD" : "CSI_App"}">
        <label>Schema / owner</label><input id="schema" value="${esc(d.schema || "")}"><label>Authentication</label><select id="auth"><option value="sql">Database login</option><option value="windows">Windows (SQL Server)</option></select></div>
      <div><label>Read-only user</label><input id="username" autocomplete="off"><label>Password (used for this run only, never stored)</label><input id="password" type="password" autocomplete="new-password">
        <label>Custom object prefixes</label><input id="custom_prefixes" value="${esc(d.custom_prefixes || "")}">${W.product === "ln" ? '<label>LN companies (blank = all)</label><input id="companies" placeholder="100,200">' : ""}</div></div>
      <div class="row" style="margin-top:10px"><button class="secondary" id="test">Test connection</button><button class="secondary" id="selftest">Test all queries</button>
      <label class="small" style="margin:0"><input type="checkbox" id="trust_cert" style="width:auto"> Trust server certificate</label></div><div id="testOut"></div>`;
  if (W.mode === "ionapi") f.innerHTML = `<div class="grid2"><div><label>.ionapi file (ION API > Authorized Apps > Backend Service > Download credentials)</label>
      <input type="file" id="ionfile" accept=".ionapi,.json"><label>or paste its contents</label><textarea id="ionapi" placeholder='{"ti":"TENANT_PRD","ci":"...","cs":"...","iu":"https://mingle-ionapi...","pu":"https://mingle-sso...","ot":"token.oauth2","saak":"...","sask":"..."}'></textarea></div>
      <div><label>HTTPS proxy (optional)</label><input id="proxy" placeholder="http://proxy:8080"><label>Custom object prefixes</label><input id="custom_prefixes" value="${esc(d.custom_prefixes || "")}">
      <p class="small muted">Reads the Data Lake through Compass SQL, users from Infor Federation Services and (M3) MI programs. Secrets stay in memory for this run only.</p></div></div>
      <div class="row"><button class="secondary" id="test">Test connection</button></div><div id="testOut"></div>`;
  if (W.mode === "offline") f.innerHTML = `<div class="grid2"><div><h3>a. Download the collector pack for the client's DBA</h3>
      <label>Database type</label><select id="pk_db">${p.databases.map((x) => `<option value="${x}">${x}</option>`).join("")}</select>
      <label>Schema / owner</label><input id="pk_schema" value="${esc(d.schema || "")}">${W.product === "ln" ? '<label>LN companies</label><input id="pk_cos" placeholder="100,200,300">' : ""}
      <div class="row" style="margin-top:10px"><button class="secondary" id="pack">Download collector pack</button></div></div>
      <div><h3>b. Upload the returned zip</h3><input type="file" id="pkfile" accept=".zip"><p class="small muted">The zip holds one CSV per query (or per normalised dataset). Start the assessment and the zip is read immediately.</p></div></div>`;
  if (W.mode === "ionapi") $("#ionfile").onchange = async (e) => { $("#ionapi").value = await e.target.files[0].text(); };
  if (W.mode === "offline") $("#pack").onclick = () => { location.href = `/api/collector-pack?product=${W.product}&db_type=${$("#pk_db").value}&schema_name=${encodeURIComponent($("#pk_schema").value)}&companies=${encodeURIComponent(($("#pk_cos") || {}).value || "")}`; };
  if ($("#test")) $("#test").onclick = () => testConn(false);
  if ($("#selftest")) $("#selftest").onclick = () => testConn(true);
  $("#start").onclick = startAssessment;
}
function readCommon() { return { client: $("#client")?.value, name: $("#aname")?.value, env: $("#env")?.value, release: $("#release")?.value }; }
function connParams() {
  const ids = ["db_type", "host", "port", "database", "schema", "auth", "username", "password", "custom_prefixes", "companies", "ionapi", "proxy"];
  const p = {}; ids.forEach((i) => { const el = $("#" + i); if (el && el.value) p[i] = el.value.trim(); });
  if ($("#trust_cert")?.checked) p.trust_cert = true;
  if ($("#release")?.value) p.release = $("#release").value;
  return p;
}
async function testConn(all) {
  const out = $("#testOut"); out.innerHTML = '<p class="muted">Testing...</p>';
  try {
    const W = S.wiz;
    if (all) { const r = await api("/api/connection/selftest", { method: "POST", body: { product: W.product, mode: W.mode, params: connParams() } });
      out.innerHTML = `<h3>Query self-test</h3>` + tableHTML({ name: "selftest", columns: ["Query", "Dataset", "Status", "Rows", "ms", "Variant used", "Verify", "Errors (tried variants)"], rows: r.log.map((q) => [q.key, q.dataset, q.status, q.rows, q.ms, q.variant || "", q.verify ? "yes" : "", q.error]) }); wireTables(out); return; }
    const r = await api("/api/connection/test", { method: "POST", body: { product: W.product, mode: W.mode, params: connParams() } });
    out.innerHTML = `<p class="${r.ok ? "ok" : "err"}"><b>${esc(r.message)}</b></p>` + (r.probes ? `<table class="probes"><thead><tr><th>Evidence area</th><th>Status</th><th>Rows</th><th>Error</th></tr></thead><tbody>${r.probes.map((p) => `<tr><td>${esc(p.dataset)}</td><td class="${p.status === "ok" ? "ok" : "err"}">${esc(p.status)}</td><td>${p.rows}</td><td class="small">${esc(p.error)}</td></tr>`).join("")}</tbody></table>` : "");
  } catch (e) { out.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
}
async function startAssessment() {
  const W = S.wiz, c = readCommon();
  const scope = $$(".scope").filter((x) => x.checked).map((x) => x.value);
  const body = { product: W.product, mode: W.mode, client: c.client, name: c.name, environment: c.env, scope, params: connParams() };
  try {
    if (W.mode === "offline" && !$("#pkfile").files.length) return toast("Choose the returned zip first");
    $("#start").disabled = true;
    const a = await api("/api/assessments", { method: "POST", body });
    if (W.mode === "offline") { const fd = new FormData(); fd.append("file", $("#pkfile").files[0]); await api(`/api/assessments/${a.id}/package`, { method: "POST", body: fd }); }
    if ($("#password")) $("#password").value = "";
    location.hash = `#/a/${a.id}`;
  } catch (e) { $("#start").disabled = false; toast(e.message); }
}

/* ------------------------------------------------------------------ assessment workspace */
async function assessment(app, id, view) {
  const a = await api(`/api/assessments/${id}`);
  if (a.status === "Running" || a.status === "Created") {
    app.innerHTML = `<h1>${esc(a.name)}</h1><div class="card"><p>${esc(a.message || "Waiting for evidence...")}</p><div class="progress"><div style="width:${Math.round((a.progress || 0) * 100)}%"></div></div>
      <div class="row" style="margin-top:10px"><button class="danger" id="cancel">Cancel</button>${a.mode === "offline" && a.status === "Created" ? `<input type="file" id="pkfile" accept=".zip" style="max-width:320px"><button id="up">Upload package</button>` : ""}</div></div>`;
    $("#cancel").onclick = () => api(`/api/assessments/${id}/cancel`, { method: "POST" });
    if ($("#up")) $("#up").onclick = async () => { const fd = new FormData(); fd.append("file", $("#pkfile").files[0]); await api(`/api/assessments/${id}/package`, { method: "POST", body: fd }); route(); };
    S.timer = setInterval(async () => { const x = await api(`/api/assessments/${id}`); if (x.status !== "Running" && x.status !== "Created") route(); else { $(".progress>div").style.width = Math.round(x.progress * 100) + "%"; $(".card p").textContent = x.message; } }, 1200);
    return;
  }
  if (a.status === "Failed" || a.status === "Cancelled") { app.innerHTML = `<h1>${esc(a.name)}</h1><div class="card err"><b>${esc(a.status)}</b>: ${esc(a.message)}</div><a href="#/new">Start again</a>`; return; }
  const res = await api(`/api/assessments/${id}/results`);
  S.results = res;
  const prod = S.meta.products.find((p) => p.id === a.product);
  const mods = S.meta.modules.filter((m) => res[m.id]);
  const side = mods.map((m) => `<a href="#/a/${id}/${m.id}" class="${view === m.id ? "on" : ""}"><span>${m.no}. ${esc(m.name)}</span><span class="sc ${tone(res[m.id].score)}">${fmtScore(res[m.id].score)}</span></a>`).join("")
    + `<hr><a href="#/a/${id}/findings" class="${view === "findings" ? "on" : ""}">Findings register</a><a href="#/a/${id}/evidence" class="${view === "evidence" ? "on" : ""}">Evidence & gaps</a>`
    + `<a href="#/a/${id}/governance" class="${view === "governance" ? "on" : ""}">Sign-off & audit</a><a href="#/a/${id}/export" class="${view === "export" ? "on" : ""}">Export</a>`;
  app.innerHTML = `<div class="row" style="justify-content:space-between"><div><h1>${esc(a.name)}</h1><div class="muted">${esc(a.client)} | ${esc(prod.short)} ${esc(a.release || "")} | ${esc(a.environment)} | ${esc(a.mode)}${a.demo ? ' <span class="badge">demo data</span>' : ""}${a.signed_off_by ? ` | signed off by ${esc(a.signed_off_by)}` : ""}</div></div>
    <div class="row"><button class="secondary" id="rerun">Re-run analysis</button><a class="btn" href="/api/assessments/${id}/export/html">HTML report</a></div></div>
    <div class="layout" style="margin-top:14px"><aside class="side">${side}</aside><section id="view"></section></div>`;
  $("#rerun").onclick = async () => { await api(`/api/assessments/${id}/rerun`, { method: "POST" }); route(); };
  const v = $("#view");
  if (res[view]) moduleView(v, res[view]);
  else if (view === "findings") await findingsView(v, id);
  else if (view === "evidence") await evidenceView(v, id);
  else if (view === "governance") await governanceView(v, id, a);
  else if (view === "export") exportView(v, id);
  wireTables(v);
}

function moduleView(v, r) {
  const head = `<div class="card"><div class="row" style="justify-content:space-between;align-items:flex-start"><div style="max-width:80%"><h2>${esc(r.title)}</h2><p>${esc(r.summary)}</p>${(r.narrative || []).map((p) => `<p>${esc(p)}</p>`).join("")}</div>
    ${r.score != null ? `<div style="text-align:right"><div class="score-big ${tone(r.score)}">${Math.round(r.score)}</div><div class="muted">${esc(r.score_label)}</div></div>` : ""}</div>
    <div class="kpis">${r.kpis.map((k) => `<div class="kpi ${k.tone}"><div class="v" style="${String(k.value).length > 14 ? "font-size:15px" : ""}">${esc(k.value)}</div><div class="l">${esc(k.label)}${k.hint ? "<br>" + esc(k.hint) : ""}</div></div>`).join("")}</div>
    ${r.gaps.map((g) => `<div class="gap">${esc(g)}</div>`).join("")}</div>`;
  const charts = r.charts.filter((c) => c.labels && c.labels.length).map((c) => `<div class="card"><h3 style="margin-top:0">${esc(c.title)}</h3>${Charts.render(c)}</div>`).join("");
  const mer = r.extra && r.extra.mermaid ? `<div class="card"><h3 style="margin-top:0">Integration map (Mermaid source: paste into any Mermaid viewer)</h3><pre class="mermaid">${esc(r.extra.mermaid)}</pre></div>` : "";
  const tables = r.tables.map((t) => `<div class="card"><h3 style="margin-top:0">${esc(t.name)}</h3>${tableHTML(t)}</div>`).join("");
  const f = r.findings.length ? `<div class="card"><h3 style="margin-top:0">Findings (${r.findings.length})</h3>${r.findings.map(findingHTML).join("")}</div>` : "";
  v.innerHTML = head + `<div class="charts">${charts}</div>` + mer + f + tables;
}
const findingHTML = (f) => `<div class="find" style="border-left-color:var(--${f.severity === "Critical" || f.severity === "High" ? "bad" : f.severity === "Medium" ? "warn" : "accent2"})"><span class="sev sev-${f.severity}">${f.severity}</span> <b>${esc(f.title)}</b>${f.effort ? ` <span class="badge">${esc(f.effort)}</span>` : ""}<div>${esc(f.detail)}</div>${f.recommendation ? `<div class="muted">Recommendation: ${esc(f.recommendation)}</div>` : ""}</div>`;

async function findingsView(v, id) {
  const fs = await api(`/api/assessments/${id}/findings`);
  const mod = Object.fromEntries(S.meta.modules.map((m) => [m.id, m.name]));
  const sts = ["Open", "Accepted", "In progress", "Resolved", "Rejected", "Risk accepted"];
  v.innerHTML = `<div class="card"><h2>Findings register (${fs.length})</h2><p class="muted">Set status, owner and comment; decisions survive a re-run of the analysis.</p>
    <div class="row"><input id="ff" placeholder="Filter" style="max-width:280px"><select id="fsev" style="max-width:160px"><option value="">All severities</option>${["Critical", "High", "Medium", "Low", "Info"].map((s) => `<option>${s}</option>`).join("")}</select></div>
    <div class="tablewrap" style="max-height:none;margin-top:8px"><table><thead><tr><th>Severity</th><th>Module</th><th>Finding</th><th>Recommendation</th><th>Effort</th><th>Status</th><th>Owner</th><th>Comment</th></tr></thead><tbody>
    ${fs.map((f) => `<tr data-sev="${f.severity}"><td><span class="sev sev-${f.severity}">${f.severity}</span></td><td>${esc(mod[f.module])}</td><td><b>${esc(f.title)}</b><div class="small muted">${esc(f.detail)}</div></td><td class="small">${esc(f.recommendation)}</td><td>${esc(f.effort)}</td>
      <td><select data-f="${f.id}" data-k="status">${sts.map((s) => `<option ${s === f.status ? "selected" : ""}>${s}</option>`).join("")}</select></td>
      <td><input data-f="${f.id}" data-k="owner" value="${esc(f.owner)}"></td><td><input data-f="${f.id}" data-k="comment" value="${esc(f.comment)}"></td></tr>`).join("")}</tbody></table></div></div>`;
  const filt = () => { const q = $("#ff").value.toLowerCase(), s = $("#fsev").value; $$("tbody tr", v).forEach((tr) => (tr.style.display = (!s || tr.dataset.sev === s) && tr.innerText.toLowerCase().includes(q) ? "" : "none")); };
  $("#ff").oninput = filt; $("#fsev").onchange = filt;
  $$("[data-f]", v).forEach((el) => (el.onchange = async () => { await api(`/api/assessments/${id}/findings/${el.dataset.f}`, { method: "PATCH", body: { [el.dataset.k]: el.value } }); toast("Saved"); }));
}

async function evidenceView(v, id) {
  const e = await api(`/api/assessments/${id}/evidence`);
  const ds = S.meta.datasets;
  const gaps = Object.values(S.results).flatMap((r) => r.gaps.map((g) => [r.title, g]));
  v.innerHTML = `<div class="card"><h2>Evidence gaps (${gaps.length})</h2>${gaps.map(([m, g]) => `<div class="gap"><b>${esc(m)}:</b> ${esc(g)}</div>`).join("") || '<p class="ok">No gaps.</p>'}</div>
    <div class="card"><h2>Add evidence from a file</h2><p class="muted">Upload a CSV in the normalised format to fill a gap (for example MEC maps, XtendM3 extensions or IFS users). The analysis re-runs automatically.</p>
    <div class="row"><select id="ds" style="max-width:220px">${Object.keys(ds).map((k) => `<option>${k}</option>`).join("")}</select><input type="file" id="dsfile" accept=".csv" style="max-width:300px"><button id="dsup">Upload and re-run</button></div>
    <p class="small muted" id="dscols"></p></div>
    <div class="card"><h2>Datasets collected</h2>${tableHTML({ name: "datasets", columns: ["Dataset", "Rows", "Collected"], rows: e.summary.map((s) => [s.key, s.row_count, s.collected_at]) })}</div>
    <div class="card"><h2>Query log</h2>${tableHTML({ name: "query_log", columns: ["Query", "Dataset", "Status", "Rows", "ms", "Variant used", "Verify", "Errors (tried variants)"], rows: e.query_log.map((q) => [q.key, q.dataset, q.status, q.rows, q.ms, q.variant || "", q.verify ? "yes" : "", q.error]) })}</div>`;
  const cols = () => ($("#dscols").textContent = "Columns: " + ds[$("#ds").value].cols.join(", ") + " | " + ds[$("#ds").value].desc);
  $("#ds").onchange = cols; cols();
  $("#dsup").onclick = async () => { const f = $("#dsfile").files[0]; if (!f) return toast("Choose a CSV"); const fd = new FormData(); fd.append("file", f);
    try { const r = await api(`/api/assessments/${id}/upload/${$("#ds").value}`, { method: "POST", body: fd }); toast(`${r.rows} rows added; re-running`); setTimeout(route, 800); } catch (err) { toast(err.message); } };
}

async function governanceView(v, id, a) {
  const au = await api(`/api/assessments/${id}/audit`);
  v.innerHTML = `<div class="card"><h2>Sign-off</h2>${a.signed_off_by ? `<p class="ok">Signed off by <b>${esc(a.signed_off_by)}</b> on ${esc(a.signed_off_at)}. ${esc(a.signoff_note || "")}</p>` : ""}
    <div class="grid2"><div><label>Name</label><input id="sby"></div><div><label>Note</label><input id="snote"></div></div><div class="row" style="margin-top:10px"><button id="sign">Sign off</button></div></div>
    <div class="card"><h2>Audit trail</h2>${tableHTML({ name: "audit", columns: ["When", "Who", "Action", "Detail"], rows: au.map((x) => [x.at, x.actor, x.action, x.detail]) })}</div>`;
  $("#sign").onclick = async () => { try { await api(`/api/assessments/${id}/signoff`, { method: "POST", body: { by: $("#sby").value, note: $("#snote").value } }); toast("Signed off"); route(); } catch (e) { toast(e.message); } };
}

function exportView(v, id) {
  v.innerHTML = `<div class="card"><h2>Export deliverables</h2><p class="muted">Copies are also kept in data/outputs/${esc(id)}.</p>
    ${Object.entries(S.meta.exports).map(([k, x]) => `<p><a class="btn ${k === "html" ? "" : "secondary"}" href="/api/assessments/${id}/export/${k}">${esc(x.label)}</a></p>`).join("")}</div>`;
}

/* ------------------------------------------------------------------ settings */
async function settings(app) {
  const s = await api("/api/settings");
  const num = (grp, k, v) => `<div><label>${esc(k.replace(/_/g, " "))}</label><input type="number" step="any" data-g="${grp}" data-k="${k}" value="${v}"></div>`;
  app.innerHTML = `<h1>Settings</h1>
    <div class="card"><h2>Thresholds</h2><div class="grid3">${Object.entries(s.thresholds).map(([k, v]) => num("thresholds", k, v)).join("")}</div></div>
    <div class="card"><h2>360 dimension weights</h2><div class="grid3">${Object.entries(s.weights).map(([k, v]) => num("weights", k, v)).join("")}</div></div>
    <div class="card"><h2>Estimation (person-days and rates)</h2><div class="grid3">${Object.entries(s.estimation).filter(([, v]) => typeof v === "number").map(([k, v]) => num("estimation", k, v)).join("")}</div>
      <label>Per customization by complexity</label><textarea id="pc">${esc(JSON.stringify(s.estimation.per_customization))}</textarea>
      <label>Per interface by complexity</label><textarea id="pi">${esc(JSON.stringify(s.estimation.per_interface))}</textarea></div>
    <div class="card"><h2>Reference</h2><label>Generic account name prefixes</label><input id="gen" value="${esc(s.reference.generic_accounts)}"></div>
    <div class="row"><button id="save">Save settings</button><span class="muted">Then use Re-run analysis on an assessment; nothing is collected again.</span></div>`;
  $("#save").onclick = async () => {
    $$("[data-g]").forEach((el) => (s[el.dataset.g][el.dataset.k] = Number(el.value)));
    try { s.estimation.per_customization = JSON.parse($("#pc").value); s.estimation.per_interface = JSON.parse($("#pi").value); } catch (e) { return toast("Invalid JSON in estimation"); }
    s.reference.generic_accounts = $("#gen").value;
    await api("/api/settings", { method: "PUT", body: s }); toast("Saved");
  };
}
