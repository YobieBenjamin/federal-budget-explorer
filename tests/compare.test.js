/* Compare rules (docs/COMPARE_METHOD.md, Part 1) against a real index: node tests/compare.test.js [index.json]
   Default index: results/index.json. Structural: the rules hold for any edition (no figures are asserted). */
"use strict";
const fs = require("fs"), path = require("path");
const C = require(path.join(__dirname, "..", "compare.js"));
const glossary = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "glossary.json"), "utf8"));
const args = process.argv.slice(2), strict = args.includes("--strict-content");
const idxPath = args.find((a) => !a.startsWith("--")) || path.join(__dirname, "..", "results", "index.json");
let warns = 0;
let fails = 0;
const ok = (name, cond, extra) => { if (!cond) fails++; console.log(`  [${cond ? "ok" : "FAIL"}] ${name}${!cond && extra ? " — " + extra : ""}`); };
const money = (v) => "$" + (v / 1e9).toFixed(2) + "B";

let IDX = null;
try { IDX = JSON.parse(fs.readFileSync(idxPath, "utf8")); } catch (e) { /* none */ }
if (!IDX || !IDX.omb || !IDX.dod || !IDX.programs) {
  console.log(`COMPARE TESTS skipped: ${idxPath} has no OMB, defense and program blocks`);
  process.exit(0);
}
const X = C.context(IDX), it = (r) => C.item(X, r);
console.log(`COMPARE TESTS against ${idxPath}`);

// items resolve
const thaad = it("p:thaad"), snap = it("p:snap");
ok("registry programs resolve (THAAD, SNAP)", thaad && snap);
ok("SNAP is gross, THAAD is TOA lines", snap.gross && thaad.toa && !snap.toa);

// common-measure rule
const cm = C.common(X, [thaad, snap]);
ok("program lines + accounts: budget authority, default year = latest actual in both sources", cm.measure === "ba" && cm.year === Math.min(IDX.dod.budget - 2, IDX.omb.actual_through), JSON.stringify(cm).slice(0, 120));
ok("enacted and request years stay selectable", [IDX.dod.budget - 1, IDX.dod.budget].every((y) => cm.years.ba.includes(y)));
const a1 = it(`a:012-3505~${IDX.omb.rows.find((r) => r[X.OF.federal_account] === "012-3505")[X.OF.account_code]}`);
const a2 = it(`a:075-0512~${IDX.omb.rows.find((r) => r[X.OF.federal_account] === "075-0512")[X.OF.account_code]}`);
const cm2 = C.common(X, [a1, a2]);
ok("two accounts: outlays in the latest actual year", cm2.measure === "outlays" && cm2.year === IDX.omb.actual_through);

// statements: THAAD vs SNAP
const st = C.statements(X, [thaad, snap], { measure: cm.measure, year: cm.year }, money);
const s0 = st.statements[0];
ok("THAAD vs SNAP gives a statement", s0 && s0.sentences && s0.sentences.length >= 2, JSON.stringify(st).slice(0, 200));
const cav = (s0.caveats || []).map((c) => c.g);
ok("caveats: one-time money, budget authority, TOA, mandatory vs discretionary", ["advance-procurement", "budget-authority", "toa", "mandatory"].every((g) => cav.includes(g)), cav.join(","));
ok("statement cites its sources and the edition", /Sources: .*FY\d{4} edition/.test(s0.cite));
const banned = glossary.banned_words.map((w) => w.toLowerCase());
const text = (s0.sentences.concat(s0.caveats.map((c) => c.t))).join(" ").toLowerCase();
ok("no judgment words in generated sentences", !banned.some((w) => new RegExp(`(?<!-)\\b${w}\\b`).test(text)), text.slice(0, 160));
ok("ratio has 3 significant figures", /= [\d,.]+ ×/.test(s0.sentences[0]) && C.sig3(130.67) === "131" && C.sig3(0.7658) === "0.766");
ok("days statement only for recurring money (SNAP is the larger, recurring)", s0.sentences.some((t) => /days of/.test(t)));
ok("sentences do not carry the item description (\"registry program, N components\")", !s0.sentences.some((t) => /registry program|components?\)/.test(t)), s0.sentences[0]);

// programs without program-activity figures are shown as their account, never under the program's name
for (const p of IDX.programs.items.filter((x) => x.account_only)) {
  const x = it("p:" + p.id), st2 = C.statements(X, [x, thaad], { measure: "ba", year: cm.year }, money).statements[0];
  ok(`${p.id}: named as its account (${x.name})`, x.name.includes(p.account_only.federal_account) && x.accountOnly);
  ok(`${p.id}: no statement starts with the program's name, and the account-total caveat is present`,
    !st2.sentences.some((t) => t.startsWith(p.name.replace(/\s*\(.*\)$/, "") + ",") || t.startsWith(p.name + ",")) && st2.caveats.some((c) => /account total, not program-only/.test(c.t)));
}

// the mandatory caveat names the kind of money: permanent law, the P.L. 119-21 spend plan, or a proposal
const mk = (y) => C.statements(X, [thaad, snap], { measure: "ba", year: y }, money).statements[0].caveats.map((c) => c.t).join(" | ");
ok("SNAP (benefit program): 'the amount is set by eligibility rules in permanent law'", /SNAP[^|]*mandatory: the amount is set by eligibility rules in permanent law/.test(mk(cm.year)), mk(cm.year));
ok("THAAD vs SNAP in the actual year: no P.L. 119-21 timing caveat (neither holds that money)", !/P\.L\. 119-21 money enacted/.test(mk(cm.year)), mk(cm.year));
// the exhibits' reconciliation column is reconciliation-act money, never "permanent law"
if (X.recYear) {
  ok(`exhibit column "FY ${X.recYear} Reconciliation" is classed as reconciliation-act money`, X.mandKind("R-1", X.recYear) === "plan" && X.mandKind("R-1", IDX.dod.budget) === "proposed");
  const gd = it("p:golden-dome"), wic = it("p:wic");
  if (gd && wic && (gd.parts[X.recYear] || {}).plan > 0) {
    const t = C.statements(X, [gd, wic], { measure: "ba", year: X.recYear }, money).statements[0].caveats.map((c) => c.t).join(" | ");
    ok(`Golden Dome FY${X.recYear}: 'provided by the 2025 reconciliation act (P.L. 119-21)', not 'permanent law'`, /Golden Dome[^|]*reconciliation act \(P\.L\. 119-21\)/.test(t) && !/Golden Dome[^|]*permanent law/.test(t), t);
    ok(`Golden Dome vs WIC: P.L. 119-21 timing caveat`, new RegExp(`P\\.L\\. 119-21 money enacted in FY${X.recYear} is counted by OMB in FY${X.recYear} and by the Pentagon in FY${X.recYear + 1}`).test(t), t);
  }
}
ok("THAAD request year: 'proposed mandatory funding requiring new law'", /THAAD[^|]*proposed mandatory funding requiring new law/.test(mk(IDX.dod.budget)), mk(IDX.dod.budget));
const DF0 = X.DF, planLine = IDX.dod.rows.find((r) => !r[DF0.memo] && r[DF0.amounts][1][3] > 2 * Math.max(1, r[DF0.amounts][1][1] || 0) && r[DF0.amounts][1][3] > 500000);
if (planLine) {
  const pl = it(`d:${planLine[DF0.exhibit]}/${planLine[DF0.account]}/${planLine[DF0.line_id]}`), disc = it("p:f-35");
  const t = C.statements(X, [pl, disc], { measure: "ba", year: IDX.dod.budget - 1 }, money).statements[0].caveats.map((c) => c.t).join(" | ");
  ok(`spend-plan line (${planLine[DF0.line_id]}): 'provided by the 2025 reconciliation act (P.L. 119-21)'`, /reconciliation act \(P\.L\. 119-21\)/.test(t), t);
}

// money: rounded, never truncated; the JS and Python formatters agree
const vals = [38183658000, 38095858000, 31250315000, 1326221000, 823125000, 12489188000, 999949999, 99950000000, 7011e9, -1.82e12, 0, 4500, 1234567];
ok("money(38,183,658K) = $38.2B", money_ok());
function money_ok() { return C.money(38183658000) === "$38.2B" && C.money(38095858000) === "$38.1B" && C.money(1326221000) === "$1.33B"; }
try {
  const py = require("child_process").execFileSync(process.env.PYTHON || "python3", ["-c", `import sys,json; sys.path.insert(0, ${JSON.stringify(path.join(__dirname, ".."))}); import glossary; print(json.dumps([glossary.money(v) for v in ${JSON.stringify(vals)}]))`]).toString();
  const js = vals.map(C.money), pv = JSON.parse(py);
  ok("JS and Python money() agree", JSON.stringify(js) === JSON.stringify(pv), `js ${js} py ${pv}`);
} catch (e) { console.log("  [skip] python not available for the money() parity check"); }

// presentation accounts such as 075-9915 carry their money in OMB's data and can be compared
const nihRow = IDX.omb.rows.find((r) => r[X.OF.federal_account] === "075-9915");
if (nihRow) ok("075-9915 (NIH, consolidated) is not refused", !it(`a:075-9915~${nihRow[X.OF.account_code]}`).refuse);

// an OMB-side detection is hedged ("largely"), never attributed to P.L. 119-21 outright
if (X.recYear) {
  const F2 = X.OF, row = IDX.omb.rows.find((r) => r[F2.account_type] === "expenditure" && it(`a:${r[F2.federal_account]}~${r[F2.account_code]}`).plOMB);
  if (row) {
    const t = C.statements(X, [it(`a:${row[F2.federal_account]}~${row[F2.account_code]}`), it("p:wic")], { measure: "ba", year: X.recYear }, money).statements[0];
    const c = (t.caveats || []).map((x) => x.t).join(" | ");
    ok(`OMB-side detection (${row[F2.federal_account]}): hedged wording, not 'P.L. 119-21 money enacted'`,
      /received one-time mandatory money in FY\d{4} \(largely from the 2025 reconciliation act, P\.L\. 119-21\)\. OMB counts such money in FY\d{4}; the Pentagon counts its P\.L\. 119-21 money in FY\d{4}\./.test(c) && !/P\.L\. 119-21 money enacted/.test(c), c);
  }
}

// edition content (tests/editions/FY<year>/compare_content.json): blocking with --strict-content, else warnings
const cp = path.join(__dirname, "editions", `FY${IDX.omb.budget}`, "compare_content.json");
if (fs.existsSync(cp)) {
  console.log(`\nCOMPARE CONTENT, FY${IDX.omb.budget} edition${strict ? " (strict)" : " (warnings only)"}`);
  const CC2 = JSON.parse(fs.readFileSync(cp, "utf8"));
  const acc = (fa) => { const r = IDX.omb.rows.find((x) => x[X.OF.federal_account] === fa); return r && it(`a:${fa}~${r[X.OF.account_code]}`); };
  for (const [want, list] of [[true, (CC2.pl11921_omb || {}).flagged || []], [false, (CC2.pl11921_omb || {}).not_flagged || []]]) for (const ref of list) {
    const x = ref.startsWith("p:") ? it(ref) : acc(ref), pass = !!x && x.plOMB === want;
    if (!pass && !strict) { warns++; console.log(`  [warn] P.L. 119-21 detection ${ref}: ${x && x.plOMB}`); continue; }
    ok(`P.L. 119-21 money detected in OMB's FY${X.recYear}: ${ref} ${x ? x.name : ""} -> ${want}`, pass);
  }
  for (const t of CC2.programs) {
    const p = IDX.programs.items.find((x) => x.id === t.id);
    for (const [y, v] of Object.entries(t.ba || {})) {
      const got = p && p.measures.ba && p.measures.ba[y], pass = got === v;
      if (!pass && !strict) { warns++; console.log(`  [warn] ${t.id} FY${y}: ${got} (expected ${v})`); continue; }
      ok(`${t.id} FY${y} = ${v}K (${t.why || ""})`, pass, `got ${got}`);
    }
  }
}

// overlaps are refused
const F = X.DF, thaadLine = IDX.dod.rows.find((r) => r[F.line_id] === "8046C20200");
const line = it(`d:${thaadLine[F.exhibit]}/${thaadLine[F.account]}/${thaadLine[F.line_id]}`);
const acct = it(`a:${thaadLine[F.federal_account]}~${IDX.omb.rows.find((r) => r[X.OF.federal_account] === thaadLine[F.federal_account])[X.OF.account_code]}`);
const r1 = C.statements(X, [line, acct], { measure: "ba", year: IDX.dod.budget }, money).statements[0];
ok("a line and its own account: no ratio", r1.refused && /overlap/.test(r1.refused));
const r2 = C.statements(X, [thaad, line], { measure: "ba", year: IDX.dod.budget }, money).statements[0];
ok("a program and its own component: no ratio", r2.refused && /overlap/.test(r2.refused));
const ed = Object.keys(IDX.omb.totals_by_agency).find((a) => /^Department of Education$/.test(a));
const r3 = C.statements(X, [it("g:" + ed), it("f:500")], { measure: "outlays", year: IDX.omb.actual_through }, money).statements[0];
ok("an agency and a function it spends in: no ratio", r3.refused && /overlap/.test(r3.refused));
const payer = IDX.omb.rows.find((r) => r[X.OF.intragov] && /\b\d{3}-\d{4}\b/.test(r[X.OF.intragov]));
if (payer) {
  const recvFa = payer[X.OF.intragov].match(/\b\d{3}-\d{4}\b/)[0], recv = IDX.omb.rows.find((r) => r[X.OF.federal_account] === recvFa);
  if (recv) {
    const r4 = C.overlaps(X, [it(`a:${payer[X.OF.federal_account]}~${payer[X.OF.account_code]}`), it(`a:${recvFa}~${recv[X.OF.account_code]}`)]);
    ok(`an intragovernmental payment and the fund that receives it (${payer[X.OF.federal_account]} → ${recvFa}): overlap`, r4.some((o) => /intragovernmental/.test(o.text)));
  }
}
const rcpt = IDX.omb.rows.find((r) => r[X.OF.account_type] === "receipt");
ok("an offsetting receipt account is refused with a reason", /receipt/.test(it(`a:${rcpt[X.OF.federal_account]}~${rcpt[X.OF.account_code]}`).refuse));
ok("gross vs net flagged: account vs agency total", (() => { const s = C.statements(X, [a2, it("g:" + ed)], { measure: "outlays", year: IDX.omb.actual_through }, money).statements[0];
  return s.caveats && s.caveats.some((c) => c.g === "gross-vs-net"); })());

// units
const der = IDX.derived || {};
const haveGdp = der.hist10_1 && der.hist10_1.values;
const v = C.value(X, snap, "outlays", IDX.omb.actual_through, "pct_gdp", der);
ok(haveGdp ? "% of GDP computed from Table 10.1" : "% of GDP unavailable without Table 10.1 (reason given)", haveGdp ? v.v > 0 : v.v === null && /GDP/.test(v.why));
const pt = C.value(X, snap, "outlays", IDX.omb.actual_through, "pct_total", der);
ok("% of total federal outlays is between 0 and 100", pt.v > 0 && pt.v < 100);
const fake = { hist10_1: { values: { gdp_billions: { [IDX.omb.actual_through]: 30000 }, chained_price_index: { [IDX.omb.actual_through]: 1.0, [IDX.omb.budget]: 1.1 } } },
  population: { values: { [IDX.omb.actual_through]: 3.4e8 } }, households: { values: { [IDX.omb.actual_through]: 1.3e8 } } };
const nom = C.value(X, snap, "outlays", IDX.omb.actual_through, "nominal", fake).v;
ok("real dollars use the chained price index to the budget year", Math.abs(C.value(X, snap, "outlays", IDX.omb.actual_through, "real", fake).v - nom * 1.1) < 1);
ok("per person divides by population", Math.abs(C.value(X, snap, "outlays", IDX.omb.actual_through, "per_capita", fake).v - nom / 3.4e8) < 1e-6);
ok("per household is refused for a request year", C.value(X, snap, "ba", IDX.omb.budget, "per_household", fake).v === null);

// templates carry no judgment words (also in tests/lint.py)
ok("templates carry no judgment words", !Object.values(C.TEMPLATES).some((t) => banned.some((w) => new RegExp(`(?<!-)\\b${w}\\b`).test(t.replace(/\{\w+\}/g, " ").toLowerCase()))));
console.log(fails ? `\nCOMPARE TESTS FAILED (${fails})` : `\nCOMPARE TESTS PASSED${warns ? ` (${warns} warnings)` : ""}`);
process.exit(fails ? 1 : 0);
