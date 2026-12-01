#!/usr/bin/env node
/* Tests for search.js.  node tests/search.test.js [index.json]
   1. unit tests on a small synthetic index (always)
   2. golden queries (tests/golden.json) against a real index: the path given, else results/index.json.
      Skipped with a notice when no index with the current schema exists. Exit code 1 on any failure. */
"use strict";
const fs = require("fs"), path = require("path");
const S = require(path.join(__dirname, "..", "search.js"));
const syn = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "synonyms.json"), "utf8"));
let fails = 0, warns = 0;
const ok = (name, cond, extra) => { if (!cond) fails++; console.log(`  [${cond ? "ok" : "FAIL"}] ${name}${!cond && extra ? " — " + extra : ""}`); };
const label = (it) => `${it.kind === "acct" ? it.fa : it.lineId} ${it.name}`;

console.log("SEARCH UNIT TESTS");
const yrs = [2023, 2024, 2025, 2026, 2027];
const A = (agency, bureau, account, fa, type, ol, subf = "051 Department of Defense-Military") =>
  [agency, bureau, account, fa, "007", "15", fa.split("-")[1], "treasury", type, type === "expenditure" ? 1 : 0, subf,
   "Discretionary", "On-budget", 2027, "", yrs.map(() => ol), yrs.map(() => ol), null, null];
const L = (ex, acct, title, org, id, name, req) =>
  [ex, acct, title, org, "Activity", id, name, "057-3010", 1, "", "U", [[1, 1, 0, null], [1, 1, null, 0], [req, req, 0, null]], null];
const IDX = {
  omb: { budget: 2027, years: yrs, actual_through: 2025, estimate_year: 2026, functions: { "050": "National Defense", "570": "Medicare" },
    fields: ["agency", "bureau", "account", "federal_account", "agency_code", "bureau_code", "account_code", "tac_source", "account_type",
             "linkable", "subfunctions", "bea", "on_off_budget", "last_active_year", "intragov", "ba", "outlays", "ba_mandatory", "outlays_mandatory"],
    rows: [A("Department of Defense--Military Programs", "Procurement", "Aircraft Procurement, Air Force", "057-3010", "expenditure", 20000000),
           A("Department of Health and Human Services", "Centers for Medicare and Medicaid Services", "Federal Supplementary Medical Insurance Trust Fund", "075-8004", "expenditure", 580000000, "571 Medicare"),
           A("Department of Defense--Military Programs", "Retiree Health Care", "Medicare-Eligible Retiree Health Fund Contribution, Army", "021-1004", "expenditure", 3000000),
           A("Department of Health and Human Services", "Centers for Medicare and Medicaid Services", "Federal Contributions, FSMI Fund", "075-800410", "receipt", -90000000, "571 Medicare"),
           A("Environmental Protection Agency", "Environmental Protection Agency", "State and Tribal Assistance Grants", "068-0103", "expenditure", 4000000, "304 Pollution control")] },
  dod: { budget: 2027, columns: ["FY2025 actual", "FY2026 enacted", "FY2027 request"],
    fields: ["exhibit", "account", "account_title", "organization", "budget_activity", "line_id", "title", "federal_account", "linkable", "memo", "classification", "amounts", "quantities"],
    rows: [L("R-1", "3600F", "Research, Development, Test and Evaluation, Air Force", "F", "0605238F", "Ground Based Strategic Deterrent EMD", 4521370),
           L("P-1", "2035A", "Other Procurement, Army", "A", "0125WK5057", "Sentinel Mods", 485840),
           L("P-1", "3010F", "Aircraft Procurement, Air Force", "F", "F15EWS", "F-15 EPAW", 140000),
           L("O-1", "0100D", "Operation and Maintenance, Defense-Wide", "SOCOM", "1PLR", "Theater Forces", 3700000),
           L("P-1", "1611N", "Shipbuilding and Conversion, Navy", "N", "1045", "COLUMBIA Class Submarine", 15200000)] },
};
const items = S.buildItems(IDX, syn.dod_orgs), E = S.createEngine(items, syn);
const top = (q, n = 1) => E.search(q).slice(0, n).map((x) => label(x.it));
ok("normalisation: F-35 = F35 = f 35", S.norm("F-35") === "f 35" && S.norm("F35") === "f 35");
ok("stemming: submarines -> submarine, activities -> activity", S.stem("submarines") === "submarine" && S.stem("activities") === "activity");
ok("alias is additive: 'ICBM' finds the GBSD line first, not the Army 'Sentinel Mods' radar", top("ICBM")[0].startsWith("0605238F"));
ok("'Sentinel' ranks GBSD above the Army radar", top("Sentinel", 2)[0].startsWith("0605238F"));
ok("'EPA' does not match inside 'EPAW'", !E.search("EPA").some((x) => /EPAW/.test(x.it.name)), top("EPA", 3).join("; "));
ok("organisation is searchable: SOCOM finds O-1 lines of org SOCOM", top("SOCOM")[0].startsWith("1PLR"));
ok("plural query finds singular title", top("submarines")[0].includes("COLUMBIA"));
ok("year tokens do not block a match ('navy shipbuilding 2027')", E.search("navy shipbuilding 2027").length > 0);
ok("bureau match + size outranks a small name match ('medicare': SMI first)", top("medicare")[0].startsWith("075-8004"));
ok("receipts never rank by size (FSMI receipt not first)", !top("medicare")[0].includes("800410"));
ok("code search: 0573010 and 057-3010 find the account", top("0573010")[0].startsWith("057-3010") && top("057-3010")[0].startsWith("057-3010"));
ok("nonsense returns nothing", E.search("xyzzy").length === 0);

// ---- golden queries against the real index
const idxPath = process.argv[2] || path.join(__dirname, "..", "results", "index.json");
let REAL = null;
try { REAL = JSON.parse(fs.readFileSync(idxPath, "utf8")); } catch (e) { /* none */ }
if (!REAL || REAL.schema !== 2) {
  console.log(`\nGOLDEN QUERIES skipped: no schema-2 index at ${idxPath} (build one with ./run.sh, then: node tests/search.test.js output/index.json)`);
} else {
  const G = JSON.parse(fs.readFileSync(path.join(__dirname, "golden.json"), "utf8")).queries;
  const RE = S.createEngine(S.buildItems(REAL, syn.dod_orgs), syn);
  console.log(`\nGOLDEN QUERIES (${G.length}) against ${idxPath}`);
  for (const g of G) {
    const res = RE.search(g.q), labels = res.slice(0, g.top).map((x) => label(x.it));
    const miss = g.expect.filter((rx) => !labels.some((l) => new RegExp(rx).test(l)));
    const bad = (g.none || []).filter((rx) => labels.some((l) => new RegExp(rx).test(l)));
    const countOk = (g.min_results == null || res.length >= g.min_results) && (g.max_results == null || res.length <= g.max_results);
    const pass = !miss.length && !bad.length && countOk;
    if (!pass && g.soft) { warns++; console.log(`  [warn] "${g.q}" — missing ${JSON.stringify(miss)}; top: ${labels.join(" | ")}`); continue; }
    ok(`"${g.q}" (${res.length} results)`, pass, `missing ${JSON.stringify(miss)} unwanted ${JSON.stringify(bad)} count ${res.length}; top: ${labels.join(" | ")}`);
  }
}
console.log(fails ? `\nSEARCH TESTS FAILED (${fails})` : `\nSEARCH TESTS PASSED${warns ? ` (${warns} warnings)` : ""}`);
process.exit(fails ? 1 : 0);
