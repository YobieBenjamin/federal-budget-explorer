/* Federal Budget Explorer — page logic. Loaded after search.js. No third-party code. */
(function () {
"use strict";
const US = "https://api.usaspending.gov/api/v2", TR = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service";
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* only http(s) URLs from API data become links */
const safeUrl = (u) => { try { const x = new URL(String(u)); return x.protocol === "https:" || x.protocol === "http:" ? x.href : ""; } catch (e) { return ""; } };
/* dollars -> "$1.2B"; zero is "$0"; null/undefined is "n/a" (not reported) */
const money = (v) => {
  if (v === null || v === undefined || v === "") return "n/a";
  v = Number(v); if (!isFinite(v)) return "n/a"; if (v === 0) return "$0";
  const a = Math.abs(v), s = v < 0 ? "−$" : "$";
  return a >= 1e12 ? s + (a / 1e12).toFixed(2) + "T" : a >= 1e9 ? s + (a / 1e9).toFixed(a >= 1e11 ? 0 : a >= 1e10 ? 1 : 2) + "B"
    : a >= 1e6 ? s + (a / 1e6).toFixed(1) + "M" : a >= 1e3 ? s + Math.round(a / 1e3) + "K" : s + Math.round(a);
};
const K = (v) => (v === null || v === undefined ? "n/a" : money(v * 1000));   // index amounts are in thousands
const now = new Date(), curFY = now.getFullYear() + (now.getMonth() >= 9 ? 1 : 0);
const fedAcctUrl = (c) => `https://www.usaspending.gov/federal_account/${encodeURIComponent(c)}`;
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const say = (msg) => { const l = $("#live"); l.textContent = ""; setTimeout(() => { l.textContent = msg; }, 30); };

/* fetch helpers: every live request can be cancelled, and only the latest answer is drawn */
const get = (u, signal) => fetch(u, { signal }).then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
const post = (u, b, signal) => fetch(u, { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) })
  .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
function latest() {
  let ctl = null, seq = 0;
  return () => { if (ctl) ctl.abort(); ctl = new AbortController(); const my = ++seq; return { signal: ctl.signal, current: () => my === seq }; };
}
const fail = (el, e) => { if (e && e.name === "AbortError") return; el.innerHTML = `<p class="status err">Could not reach the official source (${esc(e.message)}). Try again in a moment.</p>`; };

// ---------------------------------------------------------------- state in the URL (validated)
const SORTS = ["rel", "size", "req", "chg", "chgp", "name"], FACETS = ["ag", "org", "ex", "ba", "bea", "fn"];
const state = { q: "", fy: curFY - 1, kind: "contracts", t: "all", s: "rel", m: "d", r: 0, i: 0, id: "", ag: "", org: "", ex: "", ba: "", bea: "", fn: "" };
function readHash() {
  const h = new URLSearchParams(location.hash.slice(1)), str = (k) => (h.get(k) || "").slice(0, 200);
  const fy = parseInt(h.get("fy"), 10);
  state.q = str("q").trim();
  state.fy = fy >= 2008 && fy <= curFY ? fy : curFY - 1;
  state.kind = h.get("kind") === "grants" ? "grants" : "contracts";
  state.t = ["all", "acct", "dod"].includes(h.get("t")) ? h.get("t") : "all";
  state.s = SORTS.includes(h.get("s")) ? h.get("s") : "rel";
  state.m = h.get("m") === "a" ? "a" : "d";
  state.r = h.get("r") === "1" ? 1 : 0; state.i = h.get("i") === "1" ? 1 : 0;
  state.id = /^[ad]\d{1,6}:[\w.\-]{0,40}$/.test(h.get("id") || "") ? h.get("id") : "";
  for (const f of FACETS) state[f] = str(f);           // checked against the facet's options after each search
}
function writeHash() {
  const h = new URLSearchParams();
  if (state.q) h.set("q", state.q);
  h.set("fy", state.fy); if (state.kind !== "contracts") h.set("kind", state.kind);
  if (state.t !== "all") h.set("t", state.t); if (state.s !== "rel") h.set("s", state.s); if (state.m !== "d") h.set("m", state.m);
  if (state.r) h.set("r", 1); if (state.i) h.set("i", 1);
  for (const f of FACETS) if (state[f]) h.set(f, state[f]);
  if (state.id) h.set("id", state.id);
  const s = "#" + h.toString();
  if (location.hash !== s) history.replaceState(null, "", s);
}

// ---------------------------------------------------------------- the weekly index
let IDX = null, ITEMS = [], BYID = new Map(), ENGINE = null, ORGS = {};
async function loadIndex() {
  const [idx, syn] = await Promise.all([get("results/index.json"), get("synonyms.json").catch(() => ({}))]);
  if (!idx || idx.schema !== 2) throw new Error("index format not recognised");
  IDX = idx; ORGS = syn.dod_orgs || {};
  ITEMS = BudgetSearch.buildItems(IDX, ORGS);
  ITEMS.forEach((it) => BYID.set(it.id, it));
  ENGINE = BudgetSearch.createEngine(ITEMS, syn);
  const o = IDX.omb, d = IDX.dod;
  headNote();
  $("#built").textContent = `index built ${IDX.built_utc} UTC` + (o ? `; OMB FY${o.budget} budget` : "") + (d ? `; DoD FY${d.budget} exhibits${d.stale ? " (stale)" : ""}` : "");
  renderAbout();
}

const O = () => IDX.omb, D = () => IDX.dod;
const yIdx = (y) => O().years.indexOf(y);
/* DoD amounts for year slot j (0 actual, 1 enacted, 2 request) in the chosen mode */
function dodVal(it, j, mode) {
  const [t, dsc] = it.amounts[j];
  if (mode === "a" || dsc === null || dsc === undefined) return t;     // C-1 has no split: its total is shown
  return dsc;
}
/* how an account's Treasury code is shown: inferred codes are marked, missing ones said so */
const faLabel = (it) => !it.fa ? "no Treasury code in OMB’s file" : it.tacSource === "inferred" ? `≈ ${it.fa} (inferred)` : it.fa;
const isInactive = (it) => it.kind === "acct" && (it.last ?? 0) < O().actual_through - 4;
const reqOf = (it) => it.kind === "acct" ? it.request : dodVal(it, 2, state.m);
const priorOf = (it) => it.kind === "acct" ? it.estimate : dodVal(it, 1, state.m);

// ---------------------------------------------------------------- search + facets
const FACET_DEF = {
  ag: { label: "Agency", val: (it) => it.kind === "acct" ? it.agency : "Department of Defense--Military Programs" },
  org: { label: "DoD organization", val: (it) => it.kind === "dod" ? it.orgName : null },
  ex: { label: "Exhibit", val: (it) => it.kind === "dod" ? it.ex : null },
  ba: { label: "Budget activity", val: (it) => it.kind === "dod" ? it.bact : null },
  bea: { label: "Discretionary / mandatory", val: (it) => it.kind === "acct" ? (it.bea === "Discretionary|Mandatory" ? "Both" : it.bea || null) : null },
  fn: { label: "Budget function", val: (it) => it.kind === "acct" ? it.fns : ["050"] },
};
const facetMatch = (it, f) => { const v = FACET_DEF[f].val(it); return Array.isArray(v) ? v.includes(state[f]) : v === state[f]; };
let HITS = [], LIST = [], shown = 0;

function applyFilters(skip) {
  return HITS.filter(({ it }) => (state.t === "all" || it.kind === state.t) && (state.r || it.type !== "receipt") && (state.i || !isInactive(it))
    && FACETS.every((f) => f === skip || !state[f] || facetMatch(it, f)));
}
function sortList(list) {
  const by = { size: (it) => it.size, req: (it) => Math.abs(reqOf(it) || 0), chg: (it) => (reqOf(it) || 0) - (priorOf(it) || 0),
    chgp: (it) => { const p = priorOf(it) || 0, r = reqOf(it) || 0; return p ? (r - p) / Math.abs(p) : (r ? Infinity : -Infinity); } }[state.s];
  if (state.s === "name") list.sort((a, b) => String(a.it.name).localeCompare(String(b.it.name)));
  else if (by) list.sort((a, b) => { const x = by(b.it), y = by(a.it); return (x === y ? 0 : x > y ? 1 : -1); });
  return list;
}
/* program lines that differ only by budget activity are shown as one program with sub-rows */
function group(list) {
  const out = [], seen = new Map();
  for (const h of list) {
    const it = h.it;
    if (it.kind !== "dod") { out.push({ it }); continue; }
    const g = seen.get(it.group);
    if (g) { g.members.push(it); continue; }
    const e = { it, members: [it] }; seen.set(it.group, e); out.push(e);
  }
  return out;
}

function renderFacets() {
  const html = [];
  for (const f of FACETS) {
    const counts = new Map();
    for (const { it } of applyFilters(f)) {
      let v = FACET_DEF[f].val(it); if (v === null || v === undefined) continue;
      for (const x of Array.isArray(v) ? v : [v]) counts.set(x, (counts.get(x) || 0) + 1);
    }
    if (state[f] && !counts.has(state[f])) state[f] = "";               // a value from an old link that no longer applies
    if (counts.size < 2 && !state[f]) continue;
    const name = (x) => f === "fn" ? `${x} ${(O().functions || {})[x] || ""}` : x;
    const opts = [...counts].sort((a, b) => b[1] - a[1]).slice(0, 80)
      .map(([x, n]) => `<option value="${esc(x)}"${x === state[f] ? " selected" : ""}>${esc(name(x))} (${n.toLocaleString()})</option>`).join("");
    html.push(`<label>${esc(FACET_DEF[f].label)}<select data-f="${f}"><option value="">All</option>${opts}</select></label>`);
  }
  $("#facets").innerHTML = html.join("");
  document.querySelectorAll("#facets select").forEach((s) => (s.onchange = () => { state[s.dataset.f] = s.value; state.id = ""; renderBudget(true); }));
}

function runBudget() {
  HITS = IDX ? ENGINE.search(state.q) : [];
  renderBudget(true);
}

function renderBudget(reset) {
  if (!IDX) { $("#bud").innerHTML = `<p class="empty">The budget index could not be loaded. Contracts and grants still search live.</p>`; return; }
  if (reset) { renderFacets(); LIST = group(sortList(applyFilters())); shown = 0; }
  const start = shown; shown = Math.min(LIST.length, shown + 25);
  const page = LIST.slice(0, shown);
  const hidden = HITS.length - applyFilters().length;
  $("#bsub").textContent = `${LIST.length.toLocaleString()} result${LIST.length === 1 ? "" : "s"} (${hidden ? hidden.toLocaleString() + " hidden by filters; " : ""}budget accounts and defense program lines are not additive — never sum them).`;
  document.querySelectorAll("#seg button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.k === state.t));
  $("#sort").value = state.s; $("#mode").value = state.m; $("#rcpt").checked = !!state.r; $("#inact").checked = !!state.i;
  const d = D(), o = O();
  $("#banner").innerHTML = (o && d && (o.budget !== d.budget) ? `<p class="banner">Accounts are from OMB’s FY${o.budget} budget; defense lines from the Pentagon’s FY${d.budget} exhibits. Years and amounts are not directly comparable.</p>` : "")
    + (d && d.stale ? `<p class="banner">${esc(d.stale_note || "Defense lines are from an earlier build.")}</p>` : "");
  $("#bud").innerHTML = LIST.length ? page.map(rowHtml).join("") + (LIST.length > shown ? `<button class="more" id="more" type="button">Show more (${(LIST.length - shown).toLocaleString()} left)</button>` : "")
    : `<p class="empty">No budget account or program line matches${hidden ? " with these filters" : ""}. Try the formal name (e.g. “Aircraft Procurement”), an account code (057-3010), a program element (0604840F), or a contractor in the awards column.</p>`;
  document.querySelectorAll("#bud .row[data-id]").forEach((el) => {
    el.tabIndex = 0; el.setAttribute("role", "button");
    el.onclick = (e) => { e.stopPropagation(); openDetail(el.dataset.id); };
    el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); openDetail(el.dataset.id); } };
  });
  const m = $("#more");
  if (m) m.onclick = () => { renderBudget(false); const rows = document.querySelectorAll("#bud > .row"); if (rows[start]) rows[start].focus(); say(`Showing ${shown} of ${LIST.length} results`); };
  writeHash();
  if (reset) say(`${LIST.length} budget results for ${state.q}`);
}

function tagsOf(it) {
  const t = [];
  if (it.kind === "acct") {
    const T = { receipt: ["OFFSETTING RECEIPT", "warn", "Money collected or credited, recorded as negative spending; not a program"],
      allowance: ["ALLOWANCE", "warn", "A government-wide placeholder in the budget, not an agency account"],
      proposed: ["PROPOSED", "warn", "No actual spending yet: an account proposed or created in this budget"] }[it.type];
    t.push(T ? `<span class="tag ${T[1]}" title="${esc(T[2])}">${T[0]}</span>` : `<span class="tag">ACCOUNT</span>`);
    if (/^\d{3}-4930$/.test(it.fa)) t.push(`<span class="tag">WORKING CAPITAL FUND</span>`);
    if (it.intragov) t.push(`<span class="tag warn" title="${esc(it.intragov)}">INTRAGOVERNMENTAL</span>`);
    if (isInactive(it)) t.push(`<span class="tag warn">INACTIVE</span>`);
  } else {
    t.push(`<span class="tag def">${esc(it.ex)}</span>`);
    if (it.memo) t.push(`<span class="tag warn" title="${esc(it.memo)}">MEMO</span>`);
  }
  return t.join("");
}

function dodTrio(its) {
  const d = D(), sum = (j, p) => { const v = its.map((x) => x.amounts[j][p]); return v.every((x) => x === null || x === undefined) ? null : v.reduce((a, x) => a + (x || 0), 0); };
  const val = (j) => state.m === "a" || sum(j, 1) === null ? sum(j, 0) : sum(j, 1);
  const mand = sum(2, 2), plan = sum(1, 3), mand1 = sum(1, 2);
  return `<span>${esc(d.columns[0])} (TOA) <b>${K(val(0))}</b></span>`
    + `<span>${esc(d.columns[1])} <b>${K(val(1))}</b>${state.m === "d" && plan ? `<span class="chip" title="FY${d.budget - 1} part of the P.L. 119-21 reconciliation act's spend plan (OMB scores it in FY${d.budget - 2})">+${K(plan)} P.L.119-21 plan</span>` : ""}${state.m === "d" && mand1 ? `<span class="chip" title="Shown by the exhibit as mandatory enacted">+${K(mand1)} mandatory enacted</span>` : ""}</span>`
    + `<span>${esc(d.columns[2])} <b>${K(val(2))}</b>${state.m === "d" && mand ? `<span class="chip" title="Requested as mandatory or reconciliation funding: needs new legislation">+${K(mand)} proposed mandatory</span>` : ""}<span class="pill">not enacted</span></span>`;
}

function rowHtml(e) {
  const it = e.it;
  if (it.kind === "acct") {
    const o = O(), ai = yIdx(o.actual_through), bi = yIdx(o.budget), mixed = Array.isArray(it.bam);
    return `<div class="row click" data-id="${esc(it.id)}"><div><div class="n">${tagsOf(it)}${esc(it.name)}</div>
      <div class="m">${esc(it.agency)} · ${esc(it.bureau)} · ${esc(faLabel(it))}${it.bea ? " · " + esc(it.bea.replace("|", " & ")) : ""}</div>
      <div class="trio"><span>FY${o.actual_through} actual outlays <b>${K(it.ol[ai])}</b></span><span>FY${o.budget} request, budget authority <b>${K(it.ba[bi])}</b>${mixed && it.bam[bi] ? `<span class="chip">of which mandatory ${K(it.bam[bi])}</span>` : ""}</span></div></div>
      <div>${spark(it)}</div></div>`;
  }
  const its = e.members || [it], d = D();
  const head = `<div class="n">${tagsOf(it)}${esc(it.name)}</div>
      <div class="m">${esc(it.orgName)} · ${esc(it.acctTitle)} · ${esc(it.lineId)}${its.length > 1 ? ` · <b>${its.length} budget activities</b>` : " · " + esc(it.bact)}</div>
      <div class="trio">${dodTrio(its)}</div>`;
  const sub = its.length > 1 ? `<div class="subrows">${its.map((x) => `<div class="row click" data-id="${esc(x.id)}"><div><div class="m">${esc(x.bact)}${x.memo ? " · memo" : ""}</div></div><div class="v">${K(dodVal(x, 2, state.m))}<small>${esc(d.columns[2])}</small></div></div>`).join("")}</div>` : "";
  const tot = its.map((x) => dodVal(x, 2, state.m)); const total = tot.every((x) => x === null) ? null : tot.reduce((a, x) => a + (x || 0), 0);
  // C-1 projects in accounts where OMB shows mandatory money: the split exists only at account level
  const c1mixed = (it.ex === "C-1" && /account level/.test(it.note) && state.m === "d" ? `<span class="chip" title="${esc(it.note)}">incl. mandatory (see account)</span>` : "")
    + (/request moved to/.test(it.note) ? `<span class="chip">${esc(it.note)}</span>` : "");
  return `<div class="row${its.length > 1 ? "" : " click"}" ${its.length > 1 ? "" : `data-id="${esc(it.id)}"`}><div>${head}</div>
    <div class="v">${K(total)}<small>${esc(d.columns[2])}${state.m === "d" && it.amounts[2][1] !== null ? ", discretionary" : ", total"} (TOA)</small>${c1mixed}</div>${sub}</div>`;
}

function spark(it) {
  const o = O(), v = it.ba.map((x) => x * 1000), W = 120, H = 30;
  const hi = Math.max(...v, 0), lo = Math.min(...v, 0), span = (hi - lo) || 1;
  const X = (i) => (i / (v.length - 1)) * (W - 2) + 1, Y = (x) => H - 2 - ((x - lo) / span) * (H - 6);
  const cut = yIdx(o.actual_through);
  const p = (a, b) => v.slice(a, b + 1).map((x, i) => `${X(a + i).toFixed(1)},${Y(x).toFixed(1)}`).join(" ");
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" aria-hidden="true">${lo < 0 ? `<line x1="0" x2="${W}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="currentColor" stroke-opacity=".3"/>` : ""}<polyline points="${p(0, cut)}" fill="none" stroke="currentColor" stroke-width="1.5"/>
    <polyline points="${p(cut, v.length - 1)}" fill="none" stroke="var(--red)" stroke-width="1.5" stroke-dasharray="3 2"/></svg>`;
}

// ---------------------------------------------------------------- CSV export of the current results
function exportCsv() {
  const o = O(), d = D(), ys = o ? [o.actual_through, o.estimate_year, o.budget] : [];
  const parts = ["total", "discretionary", "mandatory_or_reconciliation", "PL119-21_spend_plan"];
  const head = ["kind", "code", "name", "agency_or_organization", "bureau_or_account_title", "federal_account", "account_type", "exhibit", "budget_activity", "tags", "usaspending_url"]
    .concat(ys.flatMap((y) => [`ba_FY${y}`, `outlays_FY${y}`]))
    .concat(d ? d.columns.flatMap((c) => parts.map((p) => `${c.replace(/\s+/g, "_")}_${p}`)) : []);
  const cell = (v) => { v = v === null || v === undefined ? "" : String(v); if (/^[=+\-@\t\r]/.test(v) && !/^-?\d/.test(v)) v = "'" + v; return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  const rows = [head];
  for (const e of LIST) for (const it of e.members || [e.it]) {
    const tags = [it.type, it.memo ? "memo" : "", it.intragov ? "intragovernmental" : "", isInactive(it) ? "inactive" : ""].filter(Boolean).join(";");
    const base = [it.kind === "acct" ? "account" : "defense line", it.kind === "acct" ? it.code : it.lineId, it.name, it.kind === "acct" ? it.agency : it.orgName,
      it.kind === "acct" ? it.bureau : it.acctTitle, it.fa, it.type || "", it.ex || "", it.bact || "", tags, it.linkable ? fedAcctUrl(it.fa) : ""];
    const ac = it.kind === "acct" ? ys.flatMap((y) => [it.ba[yIdx(y)] * 1000, it.ol[yIdx(y)] * 1000]) : ys.flatMap(() => ["", ""]);
    const dd = d ? (it.kind === "dod" ? it.amounts.flatMap((r) => r.map((x) => (x === null ? "" : x * 1000))) : d.columns.flatMap(() => parts.map(() => ""))) : [];
    rows.push(base.concat(ac, dd));
  }
  const note = `# Federal Budget Explorer export, ${new Date().toISOString().slice(0, 10)}; query "${state.q}"; dollars; blank = not reported; rows are NOT additive (accounts contain program lines; receipts are offsets)`;
  const blob = new Blob(["﻿" + note + "\n" + rows.map((r) => r.map(cell).join(",")).join("\n")], { type: "text/csv" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
  a.download = `budget-search-${(state.q || "all").replace(/[^\w-]+/g, "_").slice(0, 40)}.csv`;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  say(`Exported ${rows.length - 1} rows`);
}

// ---------------------------------------------------------------- detail dialog (deep-linkable with #id=)
let lastFocus = null;
const liveSnap = latest();
function openDetail(id) {
  const it = BYID.get(id); if (!it) return;
  lastFocus = document.activeElement;
  state.id = id; writeHash();
  const body = $("#dlg-body");
  body.innerHTML = it.kind === "acct" ? acctDetail(it) : dodDetail(it);
  const dlg = $("#dlg"); if (!dlg.open) dlg.showModal();
  if (it.kind === "acct") {
    const o = O();
    drawLines($("#ch"), o.years, [it.ba.map((x) => x * 1000), it.ol.map((x) => x * 1000)], o.actual_through);
    if (it.linkable) liveActuals(it);
  }
  body.querySelectorAll("[data-open]").forEach((b) => (b.onclick = () => openDetail(b.dataset.open)));
  $("#dlg-title").focus();
}
function closeDetail() { state.id = ""; writeHash(); if (lastFocus && document.contains(lastFocus)) lastFocus.focus(); }

function acctDetail(it) {
  const o = O(), ys = o.years, ai = yIdx(o.actual_through), bi = yIdx(o.budget), mixed = Array.isArray(it.bam);
  const status = (y) => y <= o.actual_through ? "actual" : y === o.estimate_year ? "estimate" : y === o.budget ? "request (not enacted)" : "projection";
  const agt = (o.totals_by_agency || {})[it.agency], fnt = it.fns.map((f) => [f, (o.totals_by_function || {})[f]]).filter((x) => x[1]);
  const dodLines = ITEMS.filter((x) => x.kind === "dod" && x.fa === it.fa && it.fa);
  const tie = dodLines.length ? (() => { const req = dodLines.filter((x) => !x.memo).reduce((a, x) => a + (x.amounts[2][0] || 0), 0);
    return `<p class="sub">The Pentagon’s ${dodLines.length} program lines in this account add to <b>${K(req)}</b> for FY${D().budget} (TOA, memo lines excluded) against OMB’s <b>${K(it.ba[bi])}</b> budget authority${D().budget === o.budget ? `; difference ${K(req - it.ba[bi])}` : ""}.
      <button type="button" class="btnlink" id="showlines">Show these lines</button></p>`; })() : "";
  setTimeout(() => { const b = $("#showlines"); if (b) b.onclick = () => { $("#dlg").close(); state.q = it.fa; state.t = "dod"; $("#q").value = it.fa; runAll(); }; }, 0);
  return `<h3 id="dlg-title" tabindex="-1">${esc(it.name)}</h3>
    <p class="sub">${tagsOf(it)} ${esc(it.agency)} · ${esc(it.bureau)} · account ${esc(faLabel(it))}${it.tacSource === "inferred" ? " (blank in OMB’s file; taken from the agency’s usual code)" : ""} · OMB code ${esc(it.code || "n/a")} · ${esc(it.bea.replace("|", " & "))} · ${esc(it.onoff || "")}</p>
    ${it.note ? `<p class="sub">${esc(it.note)}.</p>` : ""}
    ${it.intragov ? `<p class="banner">Intragovernmental: ${esc(it.intragov)}. Adding this account to the receiving fund double counts.</p>` : ""}
    ${it.type === "receipt" ? `<p class="banner">Offsetting receipt account: collections recorded as negative spending. Not a program; no USAspending page.</p>` : ""}
    <div class="links">${it.linkable ? `<a href="${fedAcctUrl(it.fa)}" target="_blank" rel="noopener">Account ${esc(it.fa)} on USAspending.gov →</a>` : `<span class="sub">No USAspending.gov account page (${it.type !== "expenditure" ? it.type : it.tacSource === "inferred" ? "Treasury code not in OMB’s file" : "presentation or legislative-branch account"})</span>`}
      <a href="${esc(safeUrl(o.source))}" target="_blank" rel="noopener">OMB Public Budget Database, FY${o.budget} →</a></div>
    <p class="sub" id="snap"></p>${tie}
    <div class="legend"><span><i></i>budget authority</span><span><s></s>outlays</span><span>after FY${o.actual_through}: estimate, request (not enacted) and projections, dashed</span></div>
    <div class="chart" id="ch" role="img" aria-label="Budget authority and outlays by year; the table below has the numbers"></div>
    <div class="scroll"><table><caption class="sr">Budget authority and outlays by fiscal year</caption><thead><tr><th scope="col">Fiscal year</th><th scope="col">Budget authority</th>${mixed ? `<th scope="col">of which mandatory</th>` : ""}<th scope="col">Outlays</th>${mixed ? `<th scope="col">of which mandatory</th>` : ""}<th scope="col" class="l">Status</th></tr></thead><tbody>
    ${ys.map((y, i) => `<tr><td>FY${y}</td><td>${K(it.ba[i])}</td>${mixed ? `<td>${K(it.bam[i])}</td>` : ""}<td>${K(it.ol[i])}</td>${mixed ? `<td>${K(it.olm[i])}</td>` : ""}<td class="l">${status(y)}</td></tr>`).reverse().join("")}
    </tbody></table></div>
    <h4>Net totals for context (every account, offsetting receipts included)</h4>
    <div class="scroll"><table><thead><tr><th scope="col" class="l">Group</th><th scope="col">FY${o.actual_through} outlays</th><th scope="col">FY${o.budget} request, outlays</th></tr></thead><tbody>
    ${agt ? `<tr><td class="l">${esc(it.agency)} (agency)</td><td>${K(agt.outlays[ai])}</td><td>${K(agt.outlays[bi])}</td></tr>` : ""}
    ${fnt.map(([f, t]) => `<tr><td class="l">${esc(f)} ${esc((o.functions || {})[f] || "")} (function)</td><td>${K(t.outlays[ai])}</td><td>${K(t.outlays[bi])}</td></tr>`).join("")}
    </tbody></table></div>
    <p class="sub" style="margin-top:8px">Subfunctions: ${esc(it.subf.replace(/\|/g, "; "))}. Last year with any amount: FY${esc(it.last ?? "n/a")}. The FY${o.estimate_year} figures are OMB’s estimate from the budget; actuals come from USAspending (live, above) when available.</p>`;
}

/* live FY actuals for a linkable account, from USAspending's agency/federal-account listing (best effort) */
function liveActuals(it) {
  const t = liveSnap(), fy = O().estimate_year, top = /^(021|017|057)$/.test(it.fa.slice(0, 3)) ? "097" : it.fa.slice(0, 3);
  get(`${US}/agency/${top}/federal_account/?fiscal_year=${fy}&limit=100&filter=${encodeURIComponent(it.name.slice(0, 60))}`, t.signal)
    .then((r) => { if (!t.current()) return; const x = (r.results || []).find((a) => a.code === it.fa);
      if (x) $("#snap").textContent = `${fy < curFY ? `FY${fy} (closed year)` : `FY${fy} so far`}, as reported to USAspending.gov (live): ${money(x.obligated_amount)} obligated, ${money(x.gross_outlay_amount)} gross outlays. OMB’s budget estimate for FY${fy} (table below): ${K(it.ol[yIdx(fy)])} outlays.`; })
    .catch(() => {});
}

function dodDetail(it) {
  const d = D(), o = O(), group = ITEMS.filter((x) => x.kind === "dod" && x.group === it.group && x !== it);
  const parent = ITEMS.find((x) => x.kind === "acct" && x.fa === it.fa && (x.type === "expenditure" || x.type === "proposed"));
  const labels = ["total", "discretionary", "mandatory / reconciliation", "P.L. 119-21 spend plan"];
  const max = Math.max(1, ...it.amounts.map((r) => Math.abs(r[0] || 0)));
  const yr = (j) => {
    const [t, dsc, mnd, pln] = it.amounts[j];
    const status = j === 2 ? `<span class="pill">request — not enacted</span>` : j === 1 ? `<span class="pill">enacted (per DoD exhibit)</span>` : `<span class="pill">actual</span>`;
    const w = (v) => (100 * Math.max(0, v || 0) / max).toFixed(1);
    const bar = t === null ? "" : dsc === null && mnd === null && pln === null
      ? `<div class="splitbar" aria-hidden="true"><i style="width:${w(t)}%"></i></div>`
      : `<div class="splitbar" aria-hidden="true"><i style="width:${w(dsc)}%"></i><i class="mand" style="width:${w(mnd)}%"></i><i class="plan" style="width:${w(pln)}%"></i></div>`;
    return `<tr><td class="l"><b>${esc(d.columns[j])}</b> ${status}${bar}</td>${it.amounts[j].map((v) => `<td>${K(v)}</td>`).join("")}</tr>`;
  };
  return `<h3 id="dlg-title" tabindex="-1">${esc(it.name)}</h3>
    <p class="sub">${tagsOf(it)} ${esc(it.orgName)} · ${esc(it.acctTitle)} (${esc(it.acct)}) · ${esc(it.bact)} · ${esc(it.lineId)}${it.cls ? " · classification " + esc(it.cls) : ""}</p>
    ${it.memo ? `<p class="banner">Memo line: ${esc(it.memo)}.</p>` : ""}${it.note ? `<p class="banner">${esc(it.note)}.</p>` : ""}
    <div class="links">${it.linkable ? `<a href="${fedAcctUrl(it.fa)}" target="_blank" rel="noopener">Account ${esc(it.fa)} on USAspending.gov →</a>` : ""}
      <a href="${esc(safeUrl(d.source))}" target="_blank" rel="noopener">Pentagon budget materials, FY${d.budget} (exhibits and justification books) →</a></div>
    <div class="scroll"><table><caption class="sr">Amounts by year and type of funding, total obligational authority</caption><thead><tr><th scope="col" class="l">Year (TOA)</th>${labels.map((l) => `<th scope="col">${l}</th>`).join("")}</tr></thead><tbody>${[0, 1, 2].map(yr).join("")}</tbody></table></div>
    <div class="legend" style="margin-top:6px"><span><i></i>discretionary</span><span><s></s>mandatory / reconciliation (hatched red)</span><span>P.L. 119-21 spend plan (hatched grey)</span><span>n/a = not reported in this exhibit; $0 = reported as zero</span></div>
    ${it.qty ? `<p class="sub">Quantities (P-1): ${it.qty.map((q, j) => `${esc(d.columns[j])} ${q === null ? "n/a" : q.toLocaleString()}`).join(" · ")}</p>` : ""}
    ${parent ? `<p class="sub">Parent account (OMB): <button type="button" class="btnlink" data-open="${esc(parent.id)}">${esc(parent.name)} (${esc(parent.fa)})</button> — FY${o.budget} request ${K(parent.request)} budget authority.</p>` : `<p class="sub">Treasury account ${esc(it.fa || "n/a")}.</p>`}
    ${group.length ? `<p class="sub">Same program in other budget activities: ${group.map((x) => `<button type="button" class="btnlink" data-open="${esc(x.id)}">${esc(x.bact)}</button>`).join(", ")}</p>` : ""}
    ${it.ex === "C-1" ? `<p class="sub">The C-1 lists construction projects in the FY${d.budget} request only, so earlier years are n/a.</p>${c1Account(it.fa)}` : ""}
    <p class="sub">FY${d.budget - 1} “enacted” is the exhibit’s total, including any P.L. 119-21 (reconciliation) spend-plan money, which OMB scores in FY${d.budget - 2}. The FY${d.budget} request includes proposed mandatory or reconciliation funding that needs new law. Amounts are totals across the line’s cost types, as in the official exhibit.</p>`;
}

/* C-1 has no discretionary/mandatory columns: the account-level split comes from OMB's database */
function c1Account(fa) {
  const r = (D().c1_accounts || []).find((x) => x.federal_account === fa); if (!r) return "";
  return `<h4>Account ${esc(fa)} ${esc(r.account)} — OMB budget authority, account level</h4><div class="scroll"><table><thead><tr><th class="l">Year</th><th>Total</th><th>Discretionary</th><th>Mandatory</th></tr></thead><tbody>
    ${r.years.map((y, j) => `<tr><td class="l">FY${y} (OMB ${["actual", "estimate", "request"][j]})</td><td>${K(r.omb_ba[j])}</td><td>${K(r.omb_ba[j] - r.omb_ba_mandatory[j])}</td><td>${K(r.omb_ba_mandatory[j])}</td></tr>`).join("")}
    </tbody></table></div><p class="sub">Source: OMB Public Budget Database (BEA category by account). The C-1 projects in this account add to ${K(r.c1_lines_request)} for FY${r.years[2]}.</p>`;
}

function drawLines(box, ys, series, cut) {
  const draw = () => {
    const W = box.clientWidth, H = box.clientHeight, L = 60, R = 10, T = 10, B = 26;
    if (!W || !H) return;
    const flat = series.flat(), hi = Math.max(...flat, 0), lo = Math.min(...flat, 0), span = (hi - lo) || 1;
    const X = (i) => L + (i / (ys.length - 1)) * (W - L - R), Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const ci = ys.indexOf(cut);
    const ticks = [0, .25, .5, .75, 1].map((f) => lo + f * span).map((t) => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="currentColor" stroke-opacity=".12"/>
      <text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end">${Math.abs(t) < span * 1e-9 ? "$0" : money(t)}</text>`).join("")
      + (lo < 0 ? `<line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" stroke-opacity=".5"/><text x="${W - R}" y="${Y(0) - 4}" text-anchor="end">$0</text>` : "");
    const step = W < 520 ? 10 : 5;
    const xl = ys.map((y, i) => y % step === 0 ? `<text x="${X(i)}" y="${H - 6}" text-anchor="middle">${y}</text>` : "").join("");
    const line = (s, col, a, b, dash) => `<polyline fill="none" stroke="${col}" stroke-width="2" ${dash ? 'stroke-dasharray="5 4"' : ""}
      points="${s.slice(a, b + 1).map((v, i) => `${X(a + i).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}"/>`;
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${ticks}${xl}
      ${line(series[0], "currentColor", 0, ci)}${line(series[0], "currentColor", ci, ys.length - 1, 1)}
      ${line(series[1], "var(--red)", 0, ci)}${line(series[1], "var(--red)", ci, ys.length - 1, 1)}</svg>`;
  };
  draw();
  const ro = new ResizeObserver(draw); ro.observe(box);
  $("#dlg").addEventListener("close", () => ro.disconnect(), { once: true });
}

// ---------------------------------------------------------------- about the data
function renderAbout() {
  const o = O(), d = D(), s = IDX.sources || {}, rec = (IDX.reconciliation || {}).omb, tie = (IDX.reconciliation || {}).dod_vs_omb || [];
  const intr = ITEMS.filter((x) => x.kind === "acct" && x.intragov);
  const ch = (v) => ({ live: "downloaded from the official site", archive: "Internet Archive copy", seed: "committed seed copy", cache: "cached copy" }[v] || v);
  $("#about-body").innerHTML = `
    <h3>Sources in this index</h3>
    <ul>${o ? `<li>OMB Public Budget Database, FY${o.budget}: ${esc(ch(s.omb && s.omb.channel))}${s.omb && s.omb.as_of ? `, as of ${esc(s.omb.as_of)}` : ""}. Years through FY${o.actual_through} are actual; FY${o.estimate_year} is OMB’s estimate; FY${o.budget} is the President’s request; later years are projections.</li>` : ""}
    ${d ? `<li>Pentagon FY${d.budget} exhibits: ${Object.entries((s.dod && s.dod.via) || {}).map(([e, v]) => `${esc(e.toUpperCase())} ${esc(ch(v))}${s.dod.as_of && s.dod.as_of[e] ? ` (${esc(s.dod.as_of[e])})` : ""}`).join("; ") || "n/a"}${d.stale ? " — <b>stale</b>: " + esc(d.stale_note || "") : ""}.</li>` : ""}</ul>
    <h3>Timing: why OMB and the Pentagon differ</h3>
    <p>The Pentagon’s exhibits show FY${d ? d.budget - 1 : ""} “enacted” including the P.L. 119-21 (reconciliation) spend plan; OMB scores that money in FY${d ? d.budget - 2 : ""}. The FY${d ? d.budget : ""} request includes proposed mandatory/reconciliation money that needs new law. The page shows discretionary amounts by default; switch “Defense amounts” to include the rest. Continuing resolutions and supplementals after the budget was printed are not in either source.</p>
    ${d ? `<h3>Defense detail in this build</h3><ul>
      <li>P-1 quantities and cost types (full funding, advance procurement, less prior-year advance procurement): ${d.has_quantities || d.has_cost_types ? "included where the exhibit reports them (blank where it does not)" : "<b>not available in this build</b> — the exhibit files used lacked them; they are populated from the real P-1 when the weekly build downloads it. Blank, never zero, where missing"}.</li>
      ${(d.c1_accounts || []).length ? `<li>Military construction (C-1) has no discretionary/mandatory columns. From OMB at account level: FY${d.budget - 1} budget authority ${K(d.c1_accounts.reduce((a, r) => a + r.omb_ba[1], 0))} (OMB’s FY${d.budget - 1} estimate column); FY${d.budget} request ${K(d.c1_accounts.reduce((a, r) => a + r.omb_ba[2], 0))}, of which mandatory ${K(d.c1_accounts.reduce((a, r) => a + r.omb_ba_mandatory[2], 0))} (family housing). Projects in accounts with no mandatory money count as discretionary.</li>` : ""}
      ${d.budget === 2027 ? "" : "<!-- RF-1 note applies to the FY2027 exhibit only -->"}<li${d.budget === 2027 ? "" : " hidden"}>RF-1’s FY${d.budget - 1} “Mandatory Enacted” ($2.05B in the FY2027 exhibit) is $2.0B for the National Defense Stockpile, matching P.L. 119-21 §20004(a)(40) exactly, plus $52.4M for Air Force working-capital-fund transportation whose source is not stated in the exhibit.</li></ul>` : ""}
    ${rec ? `<h3>FY${rec.estimate_year}: OMB’s estimate vs the Treasury’s actual</h3><div class="scroll"><table><tbody>
      <tr><td class="l">Total outlays, OMB budget estimate (Public Budget Database)</td><td>${K(rec.outlays_official_total_estimate_year)}</td></tr>
      <tr><td class="l">Total outlays, actual (Monthly Treasury Statement, September)</td><td>${MTS_FULL && MTS_FULL.fy === rec.estimate_year ? money(MTS_FULL.outlays) : "not available"}</td></tr>
    </tbody></table></div>` : ""}
    ${rec ? `<h3>Gross vs net (FY${rec.year} outlays)</h3>
    <div class="scroll"><table><tbody>
      <tr><td class="l">Official total (every account, offsetting receipts netted)</td><td>${K(rec.outlays_official_total)}</td></tr>
      <tr><td class="l">Sum of spending accounts only (gross)</td><td>${K(rec.outlays_expenditure_rows)}</td></tr>
      <tr><td class="l">Offsetting receipt accounts</td><td>${K(rec.outlays_receipt_rows)}</td></tr>
      <tr><td class="l">Intragovernmental payment accounts (counted again by the receiving fund)</td><td>${K(rec.outlays_intragovernmental_payment_rows)}</td></tr>
    </tbody></table></div><p class="sub">So search results must never be added up: spending accounts alone exceed the official total by ${K(rec.outlays_expenditure_rows - rec.outlays_official_total)}.</p>` : ""}
    ${tie.length ? `<h3>Pentagon lines vs OMB accounts (differences over 2%)</h3><div class="scroll"><table><thead><tr><th class="l">Account</th><th>Year</th><th>DoD lines</th><th>OMB budget authority</th><th>Difference</th></tr></thead><tbody>
      ${tie.map((r) => `<tr><td class="l">${esc(r.federal_account)} ${esc(r.account)}</td><td>FY${esc(r.year)}</td><td>${K(r.dod_lines)}</td><td>${K(r.omb_budget_authority)}</td><td>${K(r.difference)}</td></tr>`).join("")}
    </tbody></table></div><p class="sub">The FY2027 releases place about $5.76B of missile defense (THAAD and others) in Army missile procurement (021-2032) in the Pentagon’s P-1 but in Procurement, Defense-wide (097-0300) in OMB’s database. Both are shown as published.</p>` : ""}
    ${intr.length ? `<h3>Intragovernmental payments</h3><ul>${intr.map((x) => `<li>${esc(x.fa)} ${esc(x.name)}: ${esc(x.intragov)} (FY${o.actual_through} outlays ${K(x.actual)}; FY${o.budget} request ${K(x.request)} budget authority)</li>`).join("")}</ul>` : ""}
    <p>More, including every known limitation, in the <a href="https://github.com/YobieBenjamin/federal-budget-explorer#known-problems-limitations-and-risks">README</a>.</p>`;
}

// ---------------------------------------------------------------- Treasury headline
let MTS_FULL = null;
function headNote() {
  const rec = IDX && IDX.reconciliation && IDX.reconciliation.omb;
  $("#headnote").textContent = MTS_FULL && rec && rec.estimate_year === MTS_FULL.fy
    ? `Actual (Treasury). OMB’s budget had estimated FY${MTS_FULL.fy} outlays at ${K(rec.outlays_official_total_estimate_year)}; the account figures on this page use OMB’s estimate for FY${MTS_FULL.fy}.` : "";
}
/* rows are chosen by record date and line number, never by position:
   - current fiscal-year-to-date = the highest-numbered Year-to-Date line of the latest statement
   - last complete fiscal year = the same line of the September statement of that year */
async function figures() {
  try {
    const base = `${TR}/v1/accounting/mts/mts_table_1?filter=classification_desc:eq:Year-to-Date`;
    const [mts, debt] = await Promise.all([get(`${base}&sort=-record_date&page[size]=10`), get(`${TR}/v2/accounting/od/debt_to_penny?sort=-record_date&page[size]=1`)]);
    const pick = (rows, date) => rows.filter((r) => r.record_date === date).sort((a, b) => Number(b.src_line_nbr) - Number(a.src_line_nbr))[0];
    const cur = pick(mts.data, mts.data[0].record_date), fy = Number(cur.record_fiscal_year);
    let full = cur;
    if (!cur.record_date.endsWith("-09-30")) {
      const sep = await get(`${base},record_date:eq:${fy - 1}-09-30&page[size]=10`);
      full = pick(sep.data, `${fy - 1}-09-30`);
    }
    const fullFY = Number(full.record_fiscal_year);
    if (!full || full.record_date !== `${fullFY}-09-30`) throw new Error("no full-year statement");
    const bal = (v) => { v = Number(v); return { word: v < 0 ? "deficit" : "surplus", abs: Math.abs(v) }; };
    const fb = bal(full.current_month_dfct_sur_amt), cb = bal(cur.current_month_dfct_sur_amt), d = debt.data[0];
    const month = new Date(cur.record_date + "T12:00").toLocaleString("en-US", { month: "long", year: "numeric" });
    MTS_FULL = { fy: fullFY, outlays: Number(full.current_month_gross_outly_amt) };
    headNote(); if (IDX) renderAbout();
    $("#headline").textContent = `In fiscal ${fullFY} the federal government spent ${money(full.current_month_gross_outly_amt)} and took in ${money(full.current_month_gross_rcpt_amt)}, a ${fb.word} of ${money(fb.abs)}.`;
    const figs = [[money(full.current_month_gross_outly_amt), `FY${fullFY} outlays`], [money(full.current_month_gross_rcpt_amt), `FY${fullFY} receipts`],
      [money(fb.abs), `FY${fullFY} ${fb.word}`, fb.word === "deficit" ? "red" : ""], [money(d.tot_pub_debt_out_amt), `debt outstanding, ${d.record_date}`]];
    if (cur !== full) figs.splice(3, 0, [money(cb.abs), `FY${fy} ${cb.word} through ${month}`, cb.word === "deficit" ? "red" : ""]);
    $("#figs").innerHTML = figs.map(([v, l, c]) => `<div class="fig ${c || ""}"><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("");
  } catch (e) { $("#headline").textContent = "Treasury figures are unavailable right now."; }
}

// ---------------------------------------------------------------- agencies
let agencies = [], reportFY = curFY - 1, allAgencies = false;
const drillReq = latest();
async function loadAgencies() {
  try {
    const r = await get(`${US}/references/toptier_agencies/?sort=budget_authority_amount&order=desc`);
    agencies = (r.results || []).filter((a) => a.budget_authority_amount > 0).sort((a, b) => b.budget_authority_amount - a.budget_authority_amount);
    reportFY = Number(agencies[0]?.active_fy) || reportFY;
    $("#agh").textContent = `Where the money goes, by agency (FY${reportFY})`;
    drawAgencies();
  } catch (e) { fail($("#agencies"), e); }
}
function drawAgencies() {
  const max = Math.max(1, ...agencies.map((a) => Math.max(a.budget_authority_amount, a.outlay_amount || 0)));
  const pct = (v) => Math.min(100, Math.max(0, 100 * (v || 0) / max)).toFixed(2);
  const list = allAgencies ? agencies : agencies.slice(0, 25);
  $("#agencies").innerHTML = list.map((a) => `
    <button type="button" class="ag" data-c="${esc(a.toptier_code)}" aria-expanded="false" aria-controls="drill"><span class="nm">${esc(a.agency_name)}</span>
      <span class="bars" aria-hidden="true"><i style="width:${pct(a.budget_authority_amount)}%"></i><s style="width:${pct(a.outlay_amount)}%"></s></span>
      <span class="v">${money(a.budget_authority_amount)}<span class="sr"> budget authority, ${money(a.outlay_amount)} outlays</span></span></button>`).join("")
    + `<p class="sub" style="margin-top:8px">${allAgencies ? `All ${agencies.length}` : `The 25 largest of ${agencies.length}`} agencies. Budget authority includes trust funds and offsetting collections, so agencies sum to more than total outlays.
       <button type="button" class="btnlink" id="agall">${allAgencies ? "Show the 25 largest" : `Show all ${agencies.length}`}</button></p>`;
  document.querySelectorAll(".ag").forEach((b) => (b.onclick = () => drill(b.dataset.c, b)));
  $("#agall").onclick = () => { allAgencies = !allAgencies; drawAgencies(); };
}
async function drill(code, btn) {
  document.querySelectorAll(".ag").forEach((b) => b.setAttribute("aria-expanded", b === btn));
  const a = agencies.find((x) => x.toptier_code === code), box = $("#drill"), t = drillReq();
  if (!a) return;
  box.innerHTML = `<div class="drill"><p class="status">Loading ${esc(a.agency_name)}…</p></div>`;
  box.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  try {
    const [bf, fa] = await Promise.all([
      get(`${US}/agency/${encodeURIComponent(code)}/budget_function/?fiscal_year=${reportFY}&limit=10&order=desc&sort=obligated_amount`, t.signal),
      get(`${US}/agency/${encodeURIComponent(code)}/federal_account/?fiscal_year=${reportFY}&limit=12&order=desc&sort=obligated_amount`, t.signal)]);
    if (!t.current()) return;
    const rows = (list, nameOf, link) => {
      const max = Math.max(...list.map((x) => Math.abs(x.obligated_amount || 0)), 1);
      return list.map((x) => `<div class="row"><div><div class="n">${link ? `<a href="${link(x)}" target="_blank" rel="noopener">${esc(nameOf(x))}</a>` : esc(nameOf(x))}</div>
        <div class="m">outlays ${money(x.gross_outlay_amount)}</div></div><div class="v">${money(x.obligated_amount)}<small>obligated</small></div>
        <div class="track"><i style="width:${(100 * Math.max(0, x.obligated_amount || 0) / max).toFixed(1)}%;background:var(--bar)"></i></div></div>`).join("") || `<p class="empty">No data reported.</p>`;
    };
    const cj = safeUrl(a.congressional_justification_url);
    box.innerHTML = `<div class="drill"><h3>${esc(a.agency_name)}</h3>
      <p class="sub">FY${reportFY}: ${money(a.budget_authority_amount)} budget authority · ${money(a.obligated_amount)} obligated · ${money(a.outlay_amount)} outlays ·
        <a href="https://www.usaspending.gov/agency/${encodeURIComponent(a.agency_slug || "")}?fy=${reportFY}" target="_blank" rel="noopener">agency profile</a>
        ${cj ? ` · <a href="${esc(cj)}" target="_blank" rel="noopener">budget justification</a>` : ""}</p>
      <div class="cols"><div><h2>By budget function</h2><p class="sub">Obligated in FY${reportFY}</p>${rows(bf.results || [], (x) => x.name)}</div>
      <div><h2>Largest accounts</h2><p class="sub">Obligated in FY${reportFY}; each links to the official account page</p>
        ${rows(fa.results || [], (x) => `${x.name} (${x.code})`, (x) => fedAcctUrl(x.code))}</div></div></div>`;
  } catch (e) { if (t.current()) fail(box, e); }
}

// ---------------------------------------------------------------- contracts and grants (live)
const awardReq = latest();
function runAwards() {
  const q = state.q, fy = state.fy, kind = state.kind, t = awardReq();
  $("#awh").textContent = kind === "grants" ? "Grants" : "Contracts";
  if (q.length < 3) { $("#aw").innerHTML = `<p class="empty">USAspending.gov needs at least 3 characters to search ${kind}.</p>`; return; }
  $("#aw").innerHTML = `<p class="status">Searching USAspending.gov…</p>`;
  const codes = kind === "grants" ? ["02", "03", "04", "05"] : ["A", "B", "C", "D"];
  post(`${US}/search/spending_by_award/`, {
    filters: { keywords: [q], award_type_codes: codes, time_period: [{ start_date: `${fy - 1}-10-01`, end_date: `${fy}-09-30` }] },
    fields: ["Award ID", "Recipient Name", "Award Amount", "Awarding Agency", "Awarding Sub Agency", "Description", "generated_internal_id"],
    limit: 15, page: 1, sort: "Award Amount", order: "desc" }, t.signal)
    .then((r) => {
      if (!t.current()) return;
      const list = r.results || [], max = Math.max(...list.map((x) => Math.abs(x["Award Amount"] || 0)), 1);
      $("#aw").innerHTML = list.length ? list.map((x) => `<div class="row"><div>
          <div class="n"><a href="https://www.usaspending.gov/award/${encodeURIComponent(x.generated_internal_id)}" target="_blank" rel="noopener">${esc(x["Recipient Name"] || "Recipient not listed")}</a></div>
          <div class="m">${esc(x["Awarding Sub Agency"] || x["Awarding Agency"])} · ${esc(x["Award ID"])}</div>
          <div class="m">${esc(String(x.Description || "").slice(0, 140))}</div></div><div class="v">${money(x["Award Amount"])}<small>total award value</small></div>
          <div class="track"><i style="width:${(100 * Math.max(0, x["Award Amount"] || 0) / max).toFixed(1)}%"></i></div></div>`).join("")
        : `<p class="empty">No ${kind} matched “${esc(q)}” in FY${fy}.</p>`;
    }).catch((e) => { if (t.current()) fail($("#aw"), e); });
}

// ---------------------------------------------------------------- wire
function runAll() {
  if (!state.q) return;
  $("#results").hidden = false;
  runBudget(); runAwards();
}
function fromForm() { state.q = $("#q").value.trim().slice(0, 200); state.fy = Number($("#fy").value) || curFY - 1; state.kind = $("#kind").value === "grants" ? "grants" : "contracts"; }
for (let y = curFY; y >= 2008; y--) $("#fy").insertAdjacentHTML("beforeend", `<option value="${y}">FY${y}</option>`);
const examples = ["F-35", "ICBM", "hypersonic", "shipbuilding", "Medicaid", "National Institutes of Health", "wildfire", "border wall"];
$("#chips").innerHTML = "Try: " + examples.map((x) => `<button type="button">${esc(x)}</button>`).join("");
document.querySelectorAll("#chips button").forEach((b) => (b.onclick = () => { $("#q").value = b.textContent; fromForm(); FACETS.forEach((f) => (state[f] = "")); runAll(); }));
document.querySelectorAll("#seg button").forEach((b) => (b.onclick = () => { state.t = b.dataset.k; renderBudget(true); }));
$("#form").addEventListener("submit", (e) => { e.preventDefault(); fromForm(); FACETS.forEach((f) => (state[f] = "")); state.id = ""; runAll(); });
$("#fy").onchange = () => { fromForm(); writeHash(); if (state.q) runAwards(); };
$("#kind").onchange = () => { fromForm(); writeHash(); if (state.q) runAwards(); };
$("#sort").onchange = () => { state.s = SORTS.includes($("#sort").value) ? $("#sort").value : "rel"; renderBudget(true); };
$("#mode").onchange = () => { state.m = $("#mode").value === "a" ? "a" : "d"; renderBudget(true); };
$("#rcpt").onchange = () => { state.r = $("#rcpt").checked ? 1 : 0; renderBudget(true); };
$("#inact").onchange = () => { state.i = $("#inact").checked ? 1 : 0; renderBudget(true); };
$("#export").onclick = exportCsv;
$("#copy").onclick = () => { writeHash(); (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(() => say("Link copied"), () => say("Copy the address bar to share this view")); };
$("#dlg-x").onclick = () => $("#dlg").close();
$("#dlg").addEventListener("close", closeDetail);
$("#dlg").addEventListener("click", (e) => { if (e.target.id === "dlg") $("#dlg").close(); });
function applyHash() {
  readHash();
  $("#q").value = state.q; $("#fy").value = String(state.fy); $("#kind").value = state.kind;
  if (state.q) runAll();
  if (state.id && BYID.has(state.id)) openDetail(state.id); else if ($("#dlg").open) $("#dlg").close();
}
window.addEventListener("hashchange", applyHash);   // back/forward or an edited address (our own updates use replaceState)
figures();
loadAgencies();
readHash(); $("#q").value = state.q; $("#fy").value = String(state.fy); $("#kind").value = state.kind;
loadIndex().catch((e) => { IDX = null; $("#about-body").innerHTML = `<p class="status err">The budget index could not be loaded (${esc(e.message)}).</p>`; })
  .then(() => applyHash());
})();
