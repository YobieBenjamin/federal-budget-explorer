/* Federal Budget Explorer — compare logic (docs/COMPARE_METHOD.md, Part 1). Pure functions, shared by the page
   and tests/compare.test.js. Amounts are thousands of dollars, as in the index. */
(function (root) {
  "use strict";
  /* The only sentence templates the site uses. tests/lint.py checks them for judgment words. */
  const TEMPLATES = {
    times: "{A} = {N} × {B}.",
    percent: "{A} = {P}% of {B}.",
    days: "{A} ≈ {D} days of {B}.",
    item: "{name}, FY{year} {status} {measure}, {amount}",
    caveat_onetime: "Procurement and construction are funded up front for items delivered over several years; benefits and operations are paid as they occur.",
    caveat_ba: "Budget authority is what may be spent; outlays are what was spent.",
    caveat_toa: "Pentagon lines are total obligation authority (TOA), treated as budget authority; the difference is small transfers and prior-year adjustments.",
    caveat_proposed: "Proposed in the President's budget; not enacted.",
    caveat_mandatory: "{X} is mostly {M}; {Y} is mostly discretionary.",
    caveat_mandatory_both: "{X} is mostly {M}; {Y} is mostly {N}.",
    mand_law: "mandatory (set by permanent law, not annual appropriations)",
    mand_eligibility: "mandatory: the amount is set by eligibility rules in permanent law",
    mand_plan: "money provided by the 2025 reconciliation act (P.L. 119-21)",
    mand_proposed: "proposed mandatory funding requiring new law",
    caveat_pl11921: "P.L. 119-21 money enacted in FY{Y} is counted by OMB in FY{Y} and by the Pentagon in FY{Z}.",
    caveat_onetime_omb: "{X} received one-time mandatory money in FY{Y} (largely from the 2025 reconciliation act, P.L. 119-21). OMB counts such money in FY{Y}; the Pentagon counts its P.L. 119-21 money in FY{Z}.",
    caveat_account_only: "{X} is an account total, not program-only: program-activity figures were not available for this edition.",
    caveat_net: "{X} is net of offsetting receipts; {Y} is gross.",
    caveat_years: "The two amounts are for different fiscal years.",
    caveat_status: "The two amounts have different statuses ({S1} and {S2}).",
  };
  const ONE_TIME = /procurement|research, development|construction|shipbuilding|golden dome/i;
  const sig3 = (x) => { if (!isFinite(x) || x === 0) return "0"; const d = Math.min(6, Math.max(0, 2 - Math.floor(Math.log10(Math.abs(x))))); return Number(x.toPrecision(3)).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }); };
  /* dollars -> "$1.2B" (rounded, never truncated); zero is "$0"; null is "n/a". glossary.money is the same in Python. */
  const money = (v) => {
    if (v === null || v === undefined || v === "") return "n/a";
    v = Number(v); if (!isFinite(v)) return "n/a"; if (v === 0) return "$0";
    const a = Math.abs(v), s = v < 0 ? "−$" : "$";
    return a >= 1e12 ? s + (a / 1e12).toFixed(a >= 1e13 ? 1 : 2) + "T" : a >= 1e9 ? s + (a / 1e9).toFixed(a >= 1e11 ? 0 : a >= 1e10 ? 1 : 2) + "B"
      : a >= 1e6 ? s + (a / 1e6).toFixed(1) + "M" : a >= 1e3 ? s + Math.round(a / 1e3) + "K" : s + Math.round(a);
  };
  const fill = (t, o) => t.replace(/\{(\w+)\}/g, (_, k) => (o[k] !== undefined ? o[k] : "{" + k + "}"));

  /* ---------------------------------------------------------------- items */
  function context(IDX) {
    const o = IDX.omb, d = IDX.dod;
    const OF = o ? Object.fromEntries(o.fields.map((f, i) => [f, i])) : {}, DF = d ? Object.fromEntries(d.fields.map((f, i) => [f, i])) : {};
    const ys = o ? o.years : [], dys = d ? [d.budget - 2, d.budget - 1, d.budget] : [];
    const ostatus = (y) => !o ? "" : y <= o.actual_through ? "actual" : y === o.estimate_year ? "estimate" : y === o.budget ? "request (proposed)" : "projection";
    const dstatus = (y) => !d ? "" : y === d.budget ? "request (proposed)" : y === d.budget - 1 ? "enacted" : "actual";
    // total outlays / BA by year: every account, offsetting receipts included (the official totals)
    const totals = { outlays: {}, ba: {} };
    if (o) for (const t of Object.values(o.totals_by_agency || {})) for (const m of ["outlays", "ba"]) t[m].forEach((v, i) => { totals[m][ys[i]] = (totals[m][ys[i]] || 0) + v; });
    // what an exhibit's non-discretionary column holds in a year, from the column names: "FY <y> Reconciliation"
    // and "PL 119-21 Spend Plan" are reconciliation-act money; "Mandatory Request" / "Reconciliation Request" in the
    // request year is a proposal; anything else ("Mandatory Enacted") is permanent law
    const cols = (d && d.source_columns) || {};
    const mandKind = (ex, y) => {
      if (d && y === d.budget) return "proposed";
      const c = (cols[ex] || []).filter((x) => x.startsWith(`FY ${y} `) && !/Actual|Total|Discretionary|Spend Plan|Authoriz|Appropriation|Obligation/.test(x));
      return c.some((x) => /Reconcil|119-21/.test(x)) ? "plan" : "law";
    };
    // the year whose "Reconciliation" column holds P.L. 119-21 money in the exhibits
    const recYear = d ? [d.budget - 2, d.budget - 1].find((y) => Object.values(cols).some((c) => c.includes(`FY ${y} Reconciliation`))) : undefined;
    return { IDX, o, d, OF, DF, ys, dys, ostatus, dstatus, totals, mandKind, recYear };
  }

  /* OMB records P.L. 119-21 money as mandatory budget authority in the reconciliation year, unlabelled. Detection on
     OMB rows, on the jump over the year before: mandatory BA in that year minus the year before at least $100M and at
     least twice the year before, and the year after at most 50% of it (one-time money, not a running mandatory
     program such as SNAP or Medicaid). Other laws of that year can also cause such a jump, so the caveat says
     "largely" and does not attribute the money to P.L. 119-21 alone. */
  function plFlag(C, rows) {
    const y = C.recYear; if (!C.o || !y) return false;
    const F = C.OF, i = C.ys.indexOf(y); if (i < 1) return false;
    const m = [i - 1, i, i + 1].map((k) => rows.reduce((a, r) => {
      if (r[F.account_type] !== "expenditure") return a;
      const arr = r[F.ba_mandatory]; return a + ((arr ? arr[k] : r[F.bea] === "Mandatory" ? r[F.ba][k] : 0) || 0);
    }, 0));
    const base = Math.max(0, m[0]), jump = m[1] - base;
    return jump >= 100000 && jump >= 2 * base && (m[2] || 0) <= 0.5 * m[1];
  }
  const BENEFIT_FN = /^(55|57|60|65|70)/;   // health, Medicare, income security, Social Security, veterans

  function accountItem(C, row) {
    const F = C.OF, ba = {}, ol = {}, mand = {};
    C.ys.forEach((y, i) => {
      ba[y] = row[F.ba][i]; ol[y] = row[F.outlays][i];
      const bam = row[F.ba_mandatory];
      mand[y] = bam ? bam[i] : row[F.bea] === "Mandatory" ? row[F.ba][i] : 0;
    });
    const fa = row[F.federal_account], code = row[F.account_code], type = row[F.account_type];
    // consolidated (presentation) accounts such as 075-9915 carry their money in OMB's data and are comparable
    const refuse = type === "receipt" ? "an offsetting receipt account (shown as context only)" : type === "allowance" ? "an allowance, not a program"
      : type === "proposed" ? "a proposed account with no history" : "";
    const parts = {}; C.ys.forEach((y) => { parts[y] = { law: mand[y] || 0, plan: 0, proposed: 0 }; });
    return { ref: `a:${fa}~${code}`, kind: "account", name: row[F.account], what: `account ${fa}`, source: "OMB Public Budget Database",
      plOMB: plFlag(C, [row]), benefit: String(row[F.subfunctions] || "").split("|").some((x) => BENEFIT_FN.test(x)),
      gross: true, measures: { outlays: ol, ba }, mand, parts, status: C.ostatus, onetime: ONE_TIME.test(row[F.account]),
      keys: { fa: [fa], agency: [row[F.agency]], fn: String(row[F.subfunctions] || "").split("|").map((x) => x.slice(0, 2) + "0") },
      intragov: row[F.intragov] || "", refuse, agency: row[F.agency] };
  }
  /* the three kinds of non-discretionary money a defense line can hold in a year */
  const dodParts = (C, y, mnd, pln, kind) => { const k = kind || C.mandKind("", y), p = { law: 0, proposed: 0, plan: pln }; p[k] += mnd; return p; };
  function lineItem(C, rows) {
    const F = C.DF, ba = {}, mand = {}, parts = {};
    C.dys.forEach((y, j) => {
      const v = rows.map((r) => r[F.amounts][j][0]); if (v.every((x) => x === null)) return;
      ba[y] = v.reduce((a, x) => a + (x || 0), 0);
      const mnd = rows.reduce((a, r) => a + (r[F.amounts][j][2] || 0), 0), pln = rows.reduce((a, r) => a + (r[F.amounts][j][3] || 0), 0);
      mand[y] = mnd + pln; parts[y] = dodParts(C, y, mnd, pln, C.mandKind(rows[0][F.exhibit], y));
    });
    const r = rows[0];
    return { ref: `d:${r[F.exhibit]}/${r[F.account]}/${r[F.line_id]}`, kind: "line", name: r[F.title],
      what: `${r[F.exhibit]} line ${r[F.line_id]}, ${r[F.account_title]}${rows.length > 1 ? `, ${rows.length} budget activities` : ""}`,
      source: `DoD ${r[F.exhibit]}`, gross: true, measures: { ba }, toa: true, mand, parts, status: C.dstatus,
      onetime: /^(P|R|C)-1$/.test(r[F.exhibit]), keys: { fa: [r[F.federal_account]], line: [`${r[F.exhibit]}/${r[F.account]}/${r[F.line_id]}`],
        agency: ["Department of Defense--Military Programs"], fn: ["050"] }, refuse: "" };
  }
  function programItem(C, p) {
    const lines = p.basis === "lines";
    const m = {}; for (const [k, v] of Object.entries(p.measures)) m[k] = Object.fromEntries(Object.entries(v).map(([y, x]) => [+y, x]));
    const mand = {}, parts = {};
    if (lines && p.split) {
      for (const k of ["mand", "plan"]) for (const [y, v] of Object.entries(p.split[k] || {})) mand[+y] = (mand[+y] || 0) + v;
      const exs = [...new Set(p.components.flatMap((c) => (c.refs || []).map((r) => r.split("/")[0])))];
      for (const y of Object.keys(mand).map(Number)) {
        const kind = exs.map((e) => C.mandKind(e, y)).sort((a, b) => "plan proposed law".indexOf(a) - "plan proposed law".indexOf(b))[0];
        parts[y] = dodParts(C, y, (p.split.mand || {})[y] || 0, (p.split.plan || {})[y] || 0, kind);
      }
    } else if (p.mandatory && p.mandatory.ba) for (const [y, v] of Object.entries(p.mandatory.ba)) { mand[+y] = v; parts[+y] = { law: v, plan: 0, proposed: 0 }; }
    const keys = { fa: [], line: [], agency: [], fn: [] };
    for (const c of p.components) {
      if (c.type === "account") keys.fa.push(...c.refs);
      if (c.type === "agency") keys.agency.push(...c.refs);
      if (c.type === "function") keys.fn.push(...c.refs);
      if (c.type === "line" || c.type === "lines_matching") keys.line.push(...c.refs);
    }
    const net = p.components.some((c) => c.type === "agency" || c.type === "function");
    // a program whose program-only figures are missing is shown as its account, never under the program's name
    const ao = p.account_only, F = C.OF;
    const orows = lines || !C.o ? [] : C.o.rows.filter((r) => p.components.some((c) => (c.type === "account" && (c.refs || []).includes(r[F.federal_account]))
      || (c.type === "agency" && (c.refs || []).includes(r[F.agency]))
      || (c.type === "function" && String(r[F.subfunctions] || "").split("|").some((x) => (c.refs || []).includes(x.slice(0, 2) + "0")))));
    return { ref: `p:${p.id}`, kind: "program", name: ao ? ao.label : p.name, plOMB: plFlag(C, orows), benefit: /benefit/.test(p.kind || ""),
      what: ao ? `account total, not program-only (registry entry: ${p.name})` : `registry program, ${p.components.length} component${p.components.length > 1 ? "s" : ""}`,
      source: lines ? "DoD exhibits" : "OMB Public Budget Database", gross: !net, measures: m, toa: lines, mand, parts,
      status: lines ? C.dstatus : C.ostatus, onetime: p.kind === "weapon system", keys, refuse: "", reviewed: p.reviewed, caveat: p.caveat, accountOnly: !!ao };
  }
  function totalItem(C, kind, key) {
    const t = kind === "agency" ? (C.o.totals_by_agency || {})[key] : (C.o.totals_by_function || {})[key];
    if (!t) return null;
    const ba = {}, ol = {};
    C.ys.forEach((y, i) => { ba[y] = t.ba[i]; ol[y] = t.outlays[i]; });
    const name = kind === "agency" ? key : `Function ${key} ${(C.o.functions || {})[key] || ""}`.trim();
    const F = C.OF, rows = C.o.rows.filter((r) => kind === "agency" ? r[F.agency] === key : String(r[F.subfunctions] || "").split("|").some((x) => x.slice(0, 2) + "0" === key));
    return { ref: `${kind === "agency" ? "g" : "f"}:${key}`, kind, name, what: `${kind === "agency" ? "agency" : "budget function"} total, net`, plOMB: plFlag(C, rows),
      source: "OMB Public Budget Database", gross: false, measures: { outlays: ol, ba }, mand: {}, status: C.ostatus, onetime: false,
      keys: { fa: [], agency: kind === "agency" ? [key] : [], fn: kind === "function" ? [key] : [] }, refuse: "" };
  }
  function item(C, ref) {
    const [kind, ...restA] = ref.split(":"); const rest = restA.join(":");
    if (kind === "a" && C.o) {
      const [fa, code] = rest.split("~"), F = C.OF;
      const row = C.o.rows.find((r) => r[F.federal_account] === fa && (!code || r[F.account_code] === code));
      return row ? accountItem(C, row) : null;
    }
    if (kind === "d" && C.d) {
      const [ex, acct, lid] = rest.split("/"), F = C.DF;
      const rows = C.d.rows.filter((r) => r[F.exhibit] === ex && r[F.account] === acct && r[F.line_id] === lid && !r[F.memo]);
      return rows.length ? lineItem(C, rows) : null;
    }
    if (kind === "p") { const p = ((C.IDX.programs || {}).items || []).find((x) => x.id === rest); return p ? programItem(C, p) : null; }
    if ((kind === "g" || kind === "f") && C.o) return totalItem(C, kind === "g" ? "agency" : "function", rest);
    return null;
  }

  /* ---------------------------------------------------------------- the common-measure rule (1.2) */
  function common(C, items) {
    const has = (m) => items.every((it) => it.measures[m] && Object.keys(it.measures[m]).length);
    const yearsOf = (m) => items.map((it) => Object.keys(it.measures[m] || {}).map(Number)).reduce((a, b) => a.filter((y) => b.includes(y)));
    const measures = ["outlays", "ba"].filter(has);
    // default year: the latest year that is "actual" for every item (in both sources when lines and accounts mix);
    // estimate, enacted and request years stay selectable, labelled with their status
    const latestActual = (m) => yearsOf(m).filter((y) => items.every((it) => it.status(y) === "actual")).sort((a, b) => b - a)[0];
    let measure = null, year = null;
    if (has("outlays")) { measure = "outlays"; year = latestActual("outlays") ?? (C.o ? C.o.actual_through : null); }
    else if (has("ba")) { measure = "ba"; const ys = yearsOf("ba").sort((a, b) => a - b); year = latestActual("ba") ?? ys[ys.length - 1]; }
    return { measures, measure, year, years: Object.fromEntries(measures.map((m) => [m, yearsOf(m)])), latestActual };
  }

  /* ---------------------------------------------------------------- overlaps (1.7) */
  function contains(a, b) {   // is b part of a?
    if (a === b) return false;
    const K = a.keys, k = b.keys;
    if (a.kind === "account" && b.kind === "line") return K.fa.some((x) => k.fa.includes(x));
    if (a.kind === "agency") return b.kind !== "function" && b.kind !== "agency" && k.agency.some((x) => K.agency.includes(x));
    if (a.kind === "function") return b.kind !== "agency" && b.kind !== "function" && k.fn.some((x) => K.fn.includes(x));
    if (a.kind === "program") return (b.kind === "line" && k.line.some((x) => K.line.includes(x))) || (b.kind === "account" && k.fa.some((x) => K.fa.includes(x)))
      || (b.kind === "line" && k.fa.some((x) => K.fa.includes(x)))
      || ((b.kind === "account" || b.kind === "line") && (k.fn.some((x) => K.fn.includes(x)) || k.agency.some((x) => K.agency.includes(x))));
    return false;
  }
  function overlaps(C, items) {
    const out = [];
    for (let i = 0; i < items.length; i++) for (let j = 0; j < items.length; j++) {
      if (i === j) continue;
      const a = items[i], b = items[j];
      if (contains(a, b)) out.push({ a: i, b: j, text: `overlapping: ${b.name} is part of ${a.name}` });
      if (j > i && a.kind === "program" && b.kind === "program") {
        const shared = a.keys.line.filter((x) => b.keys.line.includes(x)).concat(a.keys.fa.filter((x) => b.keys.fa.includes(x)));
        if (shared.length) out.push({ a: i, b: j, text: `overlapping: ${a.name} and ${b.name} share ${shared.join(", ")}` });
      }
      if (a.intragov) {
        const codes = (a.intragov.match(/\b\d{3}-\d{4}\b/g) || []);
        const recv = codes.some((c) => b.keys.fa.includes(c)) || (b.kind === "agency" && b.keys.agency.includes(a.agency)) || (b.kind === "function" && /medicare/i.test(a.intragov) && b.keys.fn.includes("570"));
        if (recv) out.push({ a: i, b: j, text: `overlapping: ${a.name} is a payment that ${b.name} spends again (intragovernmental)` });
      }
      if (j > i && a.kind === "agency" && b.kind === "function" || j > i && a.kind === "function" && b.kind === "agency") {
        const ag = a.kind === "agency" ? a : b, fn = a.kind === "function" ? a : b, F = C.OF;
        const any = C.o.rows.some((r) => r[F.agency] === ag.keys.agency[0] && String(r[F.subfunctions]).split("|").some((s) => s.slice(0, 2) + "0" === fn.keys.fn[0]));
        if (any) out.push({ a: i, b: j, text: `overlapping: part of ${ag.name} is in ${fn.name}` });
      }
    }
    return out;
  }

  /* ---------------------------------------------------------------- values and statements (1.5, 1.6) */
  function value(C, it, measure, year, unit, derived) {
    let v = (it.measures[measure] || {})[year];
    if (v === undefined || v === null) return { v: null, why: "not available for this year" };
    v = v * 1000;
    const h = (derived && derived.hist10_1 && derived.hist10_1.values) || null;
    if (unit === "nominal") return { v };
    if (unit === "real") {
      const ix = h && h.chained_price_index; const base = C.o ? C.o.budget : C.d.budget;
      if (!ix || !ix[year] || !ix[base]) return { v: null, why: "price index not available" };
      return { v: v * ix[base] / ix[year] };
    }
    if (unit === "pct_total") { const t = C.totals[measure][year]; return t ? { v: v / (t * 1000) * 100, pct: true } : { v: null, why: "total not available" }; }
    if (unit === "pct_gdp") { const g = h && h.gdp_billions && h.gdp_billions[year]; return g ? { v: v / (g * 1e9) * 100, pct: true } : { v: null, why: "GDP not available" }; }
    if (unit === "per_capita" || unit === "per_household") {
      const src = derived && derived[unit === "per_capita" ? "population" : "households"];
      const n = src && src.values && src.values[year];
      if (unit === "per_household" && C.o && year > C.o.actual_through) return { v: null, why: "per household is shown for actual years only" };
      return n ? { v: v / n, per: true } : { v: null, why: "population data not available" };
    }
    return { v: null, why: "unknown unit" };
  }
  const measureLabel = (it, m) => (m === "outlays" ? "outlays" : it.toa ? "TOA" : "budget authority");
  function statements(C, items, sel, money) {
    const ov = overlaps(C, items);
    const out = [];
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      if (ov.some((o) => (o.a === i && o.b === j) || (o.a === j && o.b === i))) { out.push({ refused: `No ratio: ${items[i].name} and ${items[j].name} overlap.` }); continue; }
      const A0 = items[i], B0 = items[j];
      const va = (A0.measures[sel.measure] || {})[sel.year], vb = (B0.measures[sel.measure] || {})[sel.year];
      if (va == null || vb == null) { out.push({ refused: `No ratio: no common measure for ${A0.name} and ${B0.name} in FY${sel.year}.` }); continue; }
      if (!(va > 0 && vb > 0)) { out.push({ refused: `No ratio: an amount is zero or negative (${A0.name}, ${B0.name}).` }); continue; }
      const [A, B, a, b] = va >= vb ? [A0, B0, va, vb] : [B0, A0, vb, va];
      const desc = (it, v) => fill(TEMPLATES.item, { name: it.name, what: it.what, year: sel.year, status: it.status(sel.year), measure: measureLabel(it, sel.measure), amount: money(v * 1000) });
      const sA = desc(A, a), sB = desc(B, b), r = a / b;
      const sents = [fill(TEMPLATES.times, { A: sA, N: sig3(r), B: sB }), fill(TEMPLATES.percent, { A: desc(B, b), P: sig3(100 / r), B: desc(A, a) })];
      if (!A.onetime) sents.push(fill(TEMPLATES.days, { A: desc(B, b), D: sig3(b / (a / 365)), B: desc(A, a) }));
      const cav = [];
      if (A.onetime !== B.onetime) cav.push({ t: TEMPLATES.caveat_onetime, g: "advance-procurement" });
      if (sel.measure === "ba") cav.push({ t: TEMPLATES.caveat_ba, g: "budget-authority" });
      if (A.toa || B.toa) cav.push({ t: TEMPLATES.caveat_toa, g: "toa" });
      if ([A, B].some((it) => /proposed/.test(it.status(sel.year)))) cav.push({ t: TEMPLATES.caveat_proposed, g: "status" });
      const sa = A.status(sel.year), sb = B.status(sel.year);
      if (sa !== sb) cav.push({ t: fill(TEMPLATES.caveat_status, { S1: sa, S2: sb }), g: "status" });
      const mandShare = (it, v) => (it.mand && it.mand[sel.year] != null ? it.mand[sel.year] / v : null);
      const ma = mandShare(A, a), mb = mandShare(B, b);
      // which kind of non-discretionary money dominates: permanent law, the P.L. 119-21 spend plan, or a proposal
      const kindOf = (it) => { const pt = (it.parts || {})[sel.year] || { law: 1, plan: 0, proposed: 0 }; return ["law", "plan", "proposed"].reduce((k, x) => (pt[x] > pt[k] ? x : k), "law"); };
      const word = (it, k) => TEMPLATES[k === "law" && it.benefit ? "mand_eligibility" : "mand_" + k];
      const gOf = (k) => (k === "law" ? "mandatory" : k === "plan" ? "spend-plan" : "reconciliation");
      if (ma != null && mb != null && (ma >= 0.5) !== (mb >= 0.5)) {
        const [X, Y] = ma >= 0.5 ? [A, B] : [B, A], k = kindOf(X);
        cav.push({ t: fill(TEMPLATES.caveat_mandatory, { X: X.name, Y: Y.name, M: word(X, k) }), g: gOf(k) });
      } else if (ma != null && mb != null && ma >= 0.5 && mb >= 0.5 && kindOf(A) !== kindOf(B)) {
        cav.push({ t: fill(TEMPLATES.caveat_mandatory_both, { X: A.name, Y: B.name, M: word(A, kindOf(A)), N: word(B, kindOf(B)) }), g: gOf(kindOf(A)) });
      }
      // timing of P.L. 119-21 money: OMB records it in the reconciliation year, the Pentagon's exhibits in the next year
      // the exact P.L. 119-21 wording only where the Pentagon's exhibit columns name it; OMB-side detections are hedged
      const dodPL = (it) => it.toa && Object.values(it.parts || {}).some((pt) => pt.plan > 0);
      if (C.recYear && (dodPL(A) || dodPL(B)))
        cav.push({ t: fill(TEMPLATES.caveat_pl11921, { Y: C.recYear, Z: C.recYear + 1 }), g: "reconciliation" });
      if (C.recYear && sel.year === C.recYear) for (const it of [A, B]) if (it.plOMB)
        cav.push({ t: fill(TEMPLATES.caveat_onetime_omb, { X: it.name, Y: C.recYear, Z: C.recYear + 1 }), g: "reconciliation" });
      for (const it of [A, B]) if (it.accountOnly) cav.push({ t: fill(TEMPLATES.caveat_account_only, { X: it.name }), g: "federal-account" });
      if (A.gross !== B.gross) { const [X, Y] = A.gross ? [B, A] : [A, B]; cav.push({ t: fill(TEMPLATES.caveat_net, { X: X.name, Y: Y.name }), g: "gross-vs-net" }); }
      const cite = `Sources: ${[...new Set([A.source, B.source])].join("; ")}; Federal Budget Explorer, FY${C.o ? C.o.budget : C.d.budget} edition.`;
      out.push({ sentences: sents, caveats: cav, cite });
    }
    return { statements: out, overlaps: ov };
  }

  const api = { TEMPLATES, context, item, common, overlaps, value, statements, sig3, money };
  root.BudgetCompare = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
