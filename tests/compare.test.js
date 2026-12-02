/* Compare rules (docs/COMPARE_METHOD.md, Part 1) against a real index: node tests/compare.test.js [index.json]
   Default index: results/index.json. Structural: the rules hold for any edition (no figures are asserted). */
"use strict";
const fs = require("fs"), path = require("path");
const C = require(path.join(__dirname, "..", "compare.js"));
const glossary = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "glossary.json"), "utf8"));
const idxPath = process.argv[2] || path.join(__dirname, "..", "results", "index.json");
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
ok("program lines + accounts: budget authority in the enacted year", cm.measure === "ba" && cm.year === IDX.dod.budget - 1, JSON.stringify(cm).slice(0, 120));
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
console.log(fails ? `\nCOMPARE TESTS FAILED (${fails})` : "\nCOMPARE TESTS PASSED");
process.exit(fails ? 1 : 0);
