/* Treasury headline: the balance is receipts minus outlays, never the sign of the deficit/surplus field.
   node tests/treasury.test.js            unit tests on real-shaped Monthly Treasury Statement rows
   node tests/treasury.test.js --render   also renders index.html in a headless browser with the Treasury API stubbed
                                          (needs the playwright package; skipped with a note when it is missing) */
"use strict";
const path = require("path"), fs = require("fs");
const C = require(path.join(__dirname, "..", "compare.js"));
// the balance function exactly as app.js defines it (app.js runs only in a browser, so it is read from the source)
const appSrc = fs.readFileSync(path.join(__dirname, "..", "app.js"), "utf8");
const m0 = appSrc.match(/const bal = \(row\) => \{[\s\S]*?\n    \};/);
if (!m0) { console.log("TREASURY TESTS FAILED: the balance function (const bal = (row) => {...}) was not found in app.js"); process.exit(1); }
const bal = new Function(`${m0[0]}; return bal;`)();
let fails = 0;
const ok = (name, cond, extra) => { if (!cond) fails++; console.log(`  [${cond ? "ok" : "FAIL"}] ${name}${!cond && extra ? " — " + extra : ""}`); };

// mts_table_1 rows as the API returns them (strings; in current_month_dfct_sur_amt a deficit is POSITIVE)
const row = (fy, date, rc, ou, field) => ({ record_date: date, record_fiscal_year: String(fy), classification_desc: "Year-to-Date",
  src_line_nbr: "40", current_month_gross_rcpt_amt: String(rc), current_month_gross_outly_amt: String(ou), current_month_dfct_sur_amt: String(field) });
const DEFICIT = row(2026, "2026-09-30", 5.40e12, 7.39e12, 1.99e12);      // deficit, field positive
const SURPLUS = row(2026, "2026-04-30", 3.10e12, 2.90e12, -0.20e12);    // surplus, field negative
const MISMATCH = row(2026, "2026-09-30", 5.40e12, 7.39e12, 1.50e12);    // field disagrees with receipts - outlays

console.log("TREASURY TESTS");
const d = bal(DEFICIT), s = bal(SURPLUS), m = bal(MISMATCH);
ok("receipts 5.40T, outlays 7.39T, field +1.99T -> deficit of $1.99T",
   d.ok && d.word === "deficit" && C.money(d.abs) === "$1.99T" && d.v < 0, JSON.stringify(d));
ok("receipts above outlays (field negative) -> surplus of $200B", s.ok && s.word === "surplus" && C.money(s.abs) === "$200B", JSON.stringify(s));
ok("field differs from receipts - outlays by more than 0.5% -> no deficit/surplus wording", !m.ok, JSON.stringify(m));
ok("missing numbers -> not ok", !bal({}).ok);
ok("the field's sign is ignored (a negative field on a deficit row still gives a deficit)",
   bal(row(2026, "2026-09-30", 5.40e12, 7.39e12, -1.99e12)).word === "deficit");
ok("app.js never reads the field's sign elsewhere", (appSrc.match(/dfct_sur_amt/g) || []).length === 1);

async function render() {
  let pw;
  try { pw = require("playwright"); } catch (e) { console.log("  [skip] headline render: playwright is not installed"); return; }
  const http = require("http");
  const root = path.join(__dirname, "..");
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png" };
  const srv = http.createServer((q, r) => {
    const f = path.join(root, decodeURIComponent(q.url.split("?")[0]).replace(/\/$/, "/index.html"));
    if (!f.startsWith(root) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(r);
  }).listen(0);
  const port = srv.address().port;
  const b = await pw.chromium.launch();
  const run = async (rows, label) => {
    const p = await b.newPage();
    await p.route("https://api.fiscaldata.treasury.gov/**", (rt) => {
      const u = rt.request().url();
      const data = u.includes("debt_to_penny") ? [{ record_date: "2026-11-28", tot_pub_debt_out_amt: "38000000000000" }]
        : u.includes("record_date:eq:") ? rows.filter((x) => u.includes(x.record_date)) : rows;
      rt.fulfill({ contentType: "application/json", body: JSON.stringify({ data }) });
    });
    await p.route("https://api.usaspending.gov/**", (rt) => rt.fulfill({ contentType: "application/json", body: '{"results":[]}' }));
    await p.goto(`http://localhost:${port}/index.html`);
    await p.waitForFunction(() => !/Loading/.test(document.querySelector("#headline").textContent), null, { timeout: 15000 });
    const out = { headline: await p.textContent("#headline"), figs: await p.$$eval("#figs .fig", (n) => n.map((x) => x.textContent.trim())) };
    await p.close();
    console.log(`  ${label}: ${out.headline} | ${out.figs.join(" | ")}`);
    return out;
  };
  const oct = row(2027, "2026-10-31", 0.40e12, 0.68e12, 0.28e12);
  const a = await run([oct, DEFICIT], "deficit");
  ok("rendered headline says deficit", a.headline === "In fiscal 2026 the federal government spent $7.39T and took in $5.40T, a deficit of $1.99T."
     && a.figs.some((x) => x.startsWith("$1.99T") && /FY2026 deficit/.test(x)) && a.figs.some((x) => /FY2027 deficit through October 2026/.test(x))
     && !a.figs.some((x) => /surplus/.test(x)), JSON.stringify(a));
  const mm = await run([MISMATCH], "mismatch");
  ok("rendered headline on a mismatch gives receipts and outlays only",
     mm.headline === "In fiscal 2026 the federal government spent $7.39T and took in $5.40T." && !mm.figs.some((x) => /deficit|surplus/.test(x.replace("deficit-vs-debt", ""))), JSON.stringify(mm));
  await b.close(); srv.close();
}

(process.argv.includes("--render") ? render() : Promise.resolve()).then(() => {
  console.log(`\nTREASURY TESTS ${fails ? "FAILED (" + fails + ")" : "PASSED"}`);
  process.exit(fails ? 1 : 0);
}).catch((e) => { console.error(e); process.exit(1); });
