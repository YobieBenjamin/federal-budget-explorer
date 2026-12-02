/* The three live figures (counters.js) on real-shaped Treasury rows, and the same figures from live_figures.py.
   node tests/counters.test.js            unit tests (and the Python twin, when python3 is available)
   node tests/counters.test.js --render   also renders index.html in a headless browser with the Treasury API stubbed
                                          (needs the playwright package; skipped with a note when it is missing) */
"use strict";
const path = require("path"), fs = require("fs"), cp = require("child_process");
const C = require(path.join(__dirname, "..", "counters.js"));
let fails = 0;
const ok = (name, cond, extra) => { if (!cond) fails++; console.log(`  [${cond ? "ok" : "FAIL"}] ${name}${!cond && extra ? " — " + extra : ""}`); };
const ROOT = path.join(__dirname, "..");
const PROJ = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "projections.json"), "utf8")).social_security;

/* ---- real-shaped rows (strings, as the API returns them) */
const debtRow = (d, tot, held, intra) => ({ record_date: d, tot_pub_debt_out_amt: String(tot), debt_held_public_amt: held === null ? "null" : String(held),
  intragov_hold_amt: intra === null ? "null" : String(intra), src_line_nbr: "1" });
const LATEST = debtRow("2026-11-27", 38.4e12, 31.0e12, 7.4e12);
const AGO = [debtRow("2025-11-24", 36.15e12, 28.9e12, 7.25e12), debtRow("2025-11-28", 36.2e12, 29.0e12, 7.2e12), debtRow("2025-12-01", 36.25e12, 29.0e12, 7.25e12)];
const months = ["2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31",
  "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"];
function interestRows(extraCat, list) {
  const rows = [];
  let fy = { pub: 0, gas: 0 };
  for (const d of list || months) {
    if (d.slice(5, 7) === "10") fy = { pub: 0, gas: 0 };
    const pub = 85e9, gas = 15e9;
    fy.pub += pub; fy.gas += gas;
    // detail rows by type, as the API returns them (several per category)
    rows.push({ record_date: d, expense_catg_desc: C.PUBLIC, expense_group_desc: "ACCRUED INTEREST EXPENSE", expense_type_desc: "Treasury Notes",
      month_expense_amt: String(pub * 0.6), fytd_expense_amt: String(fy.pub * 0.6) });
    rows.push({ record_date: d, expense_catg_desc: C.PUBLIC, expense_group_desc: "ACCRUED INTEREST EXPENSE", expense_type_desc: "Treasury Bills",
      month_expense_amt: String(pub * 0.4), fytd_expense_amt: String(fy.pub * 0.4) });
    rows.push({ record_date: d, expense_catg_desc: C.GAS, expense_group_desc: "ACCRUAL BASIS GAS EXPENSE", expense_type_desc: "Interest Payments GAS C/I's Notes and Bonds",
      month_expense_amt: String(gas), fytd_expense_amt: String(fy.gas) });
  }
  if (extraCat) rows.push({ record_date: "2026-11-30", expense_catg_desc: extraCat, month_expense_amt: "1", fytd_expense_amt: "1" });
  return rows;
}
const NOW = Date.UTC(2026, 11, 2, 17, 0, 0);       // 2026-12-02 12:00 Eastern

console.log("COUNTER TESTS");
/* ---- national debt */
const dm = C.debtModel(LATEST, AGO, NOW);
const secs = (C.endOfDay("2026-11-27") - C.endOfDay("2025-11-28")) / 1000;
ok("debt: year-ago row is the one nearest 365 days earlier (2025-11-28)", dm.date0 === "2025-11-28", dm.date0);
ok("debt: rate = (latest - year ago) / seconds between the two days", Math.abs(dm.rate - 2.2e12 / secs) < 1e-6 && dm.ticking, String(dm.rate));
const at = C.debtAt(dm, NOW), el = (NOW - C.endOfDay("2026-11-27")) / 1000;
ok("debt: estimate = official + rate × seconds since the end of the record day", Math.abs(at - (38.4e12 + dm.rate * el)) < 1);
ok("debt: ticks (one second later is higher by the rate)", Math.abs(C.debtAt(dm, NOW + 1000) - at - dm.rate) < 0.01);
const dt = C.debtTexts(dm, NOW);
ok("debt: label says total public debt outstanding, estimate since the official date", dt.label === "National debt: total public debt outstanding (estimate since November 27, 2026, at the past year's average rate)", dt.label);
ok("debt: the note names the official figure, its date and the rate", /^Official: \$38,400,000,000,000 on November 27, 2026 \(Treasury\)\. Estimate since then at the past year's average rate of \$[\d,]+ per second \(\$[\d,]+ per day\)\.$/.test(dt.note), dt.note);
ok("debt: held by the public shown", /Debt held by the public: \$31,000,000,000,000/.test(dt.held), dt.held);
const neg = C.debtModel(debtRow("2026-11-27", 36.0e12, 29e12, 7e12), AGO, NOW);
ok("debt: negative trailing change -> no ticking, official figure only, with a note", !neg.ticking && neg.reason === "negative"
   && C.debtAt(neg, NOW) === 36.0e12 && /fell over the past year/.test(C.debtTexts(neg, NOW).note));
const stale = C.debtModel(LATEST, AGO, NOW + 11 * 864e5);
ok("debt: data older than 10 days -> no ticking, with a note", !stale.ticking && stale.reason === "stale" && /more than 10 days old/.test(C.debtTexts(stale, NOW).note));
ok("debt: no year-ago row -> official only", !C.debtModel(LATEST, [], NOW).ticking);
ok("debt: missing figure -> not ok", !C.debtModel(null, AGO, NOW).ok && !C.debtModel(debtRow("2026-11-27", "null", 1, 1), AGO, NOW).ok);

/* ---- interest */
const im = C.interestModel(interestRows(), NOW);
ok("interest: FYTD through the latest month = sum of its fytd rows (Oct + Nov)", im.ok && im.fytd === 200e9 && im.month === "2026-11-30" && im.fy === 2027, JSON.stringify(im).slice(0, 200));
ok("interest: split public / intragovernmental adds to the total", im.public === 170e9 && im.gas === 30e9 && im.public + im.gas === im.fytd);
ok("interest: trailing 12 months = sum of month amounts", im.sum12 === 1200e9);
const isecs = (C.endOfDay("2026-11-30") - C.etMidnight(2025, 12, 1)) / 1000;
ok("interest: rate = past 12 months / seconds in those months", Math.abs(im.rate - 1200e9 / isecs) < 1e-6 && im.ticking);
ok("interest: monthly figures of the fiscal year add to the year-to-date figure", im.checkOk && im.fyMonthSum === 200e9);
const it = C.interestTexts(im, NOW);
ok("interest: label and rates", it.label === "Gross interest on the debt so far in FY2027 (estimate; includes interest credited to federal trust funds)" && /^On average about \$[\d,]+ per second \/ \$[\d,]+ per day \/ \$1,200,000,000,000 per year \(past 12 months through November 2026\)\.$/.test(it.note)
   && /^This is not net interest/.test(it.notNet), it.label + " | " + it.note);
ok("interest: estimate = FYTD + rate × seconds since the end of the month", Math.abs(C.interestAt(im, NOW).value - (200e9 + im.rate * (NOW - C.endOfDay("2026-11-30")) / 1000)) < 1);
ok("interest: an unknown category is refused (the split would not add up)", !C.interestModel(interestRows("SOMETHING ELSE"), NOW).ok);
const FY26 = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31",
  "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30"], OCT20 = Date.UTC(2026, 9, 20, 16);
const sep = C.interestModel(interestRows(null, FY26), OCT20), sepAt = sep.ok && C.interestAt(sep, OCT20);
ok("interest: a new fiscal year without a monthly figure starts from zero on October 1",
   sep.ok && sep.fy === 2026 && sepAt.newYear && sepAt.fy === 2027 && Math.abs(sepAt.value - sep.rate * (OCT20 - C.etMidnight(2026, 10, 1)) / 1000) < 1
   && /FY2027 began on October 1/.test(C.interestTexts(sep, OCT20).note), JSON.stringify(sepAt));
const ist = C.interestModel(interestRows(), NOW + 80 * 864e5);
ok("interest: data older than 75 days -> no ticking", !ist.ticking && ist.reason === "stale");
ok("interest: no rows -> not ok", !C.interestModel([], NOW).ok);
ok("interest: wording avoids 'compounding'", !/compound/i.test(JSON.stringify(C.TEMPLATES)));

/* ---- Social Security */
const ss = C.ssTexts(PROJ, NOW);
const target = C.etMidnight(PROJ.oasi.depletion_year, 3 * (PROJ.oasi.depletion_quarter - 1) + 1, 1);
ok("countdown: to the start of the projected quarter, 00:00 Eastern", ss.parts.targetMs === target && new Date(target).toISOString() === "2032-10-01T04:00:00.000Z");
const d = Math.floor((target - NOW) / 1000);
ok("countdown: days, hours, minutes, seconds", ss.parts.days === Math.floor(d / 86400) && ss.parts.seconds === d % 60 && /^[\d,]+ days \d\d:\d\d:\d\d$/.test(ss.value), ss.value);
ok("countdown: label, quarter note, 78% and the combined 83% line", /^Time to the start of the projected quarter \(Oct–Dec 2032\)/.test(ss.label)
   && ss.quarterNote === "The Trustees project a quarter (Oct–Dec 2032), not a date; this counts down to the first day of that quarter. The projection changes with each annual report." && /about 78% of scheduled benefits/.test(ss.after)
   && /benefits would not stop/.test(ss.after) && /legally separate\): Jul–Sep 2034, then about 83%/.test(ss.combined), ss.label);
ok("countdown: after the date it says so instead of counting", /has passed/.test(C.ssTexts(PROJ, target + 1000).value));

/* ---- Python twin (live_figures.summarize) gives the same official figures and rates */
const snap = { fetched_utc: "2026-12-02 06:00", debt_latest: LATEST, debt_year_ago: AGO, interest: interestRows() };
let py = null;
try {
  py = JSON.parse(cp.execFileSync("python3", ["-c", "import json,sys; sys.path.insert(0, sys.argv[1]); import live_figures as L; print(json.dumps(L.summarize(json.load(sys.stdin))))", ROOT],
    { input: JSON.stringify(snap) }).toString());
} catch (e) { console.log("  [skip] Python twin: " + e.message.split("\n")[0]); }
if (py) {
  ok("Python twin: same debt rate and figures", Math.abs(py.debt.rate_per_second - dm.rate) < 1e-6 && py.debt.total === 38.4e12 && py.debt.year_ago_date === "2025-11-28");
  ok("Python twin: same interest FYTD, split and rate", py.interest.fytd === im.fytd && py.interest.public === im.public
     && py.interest.intragovernmental === im.gas && Math.abs(py.interest.rate_per_second - im.rate) < 1e-6);
}

/* ---- projections: a build warning once the report is more than 15 months old; the review issue lists them every year */
try {
  const r = JSON.parse(cp.execFileSync("python3", ["-c", `import json,sys,datetime as d; sys.path.insert(0, sys.argv[1]); import live_figures as L
y = L.projections()["social_security"]["report_year"]
print(json.dumps([L.projections_warnings(d.date(y + 1, 10, 15)), L.projections_warnings(d.date(y + 1, 9, 15)), L.review_items()]))`, ROOT]).toString());
  ok("projections: warning after 15 months, none before; listed for the yearly review", r[0].length === 1 && r[1].length === 0 && /Trustees Report/.test(r[2][0]), JSON.stringify(r));
} catch (e) { console.log("  [skip] projections check: " + e.message.split("\n")[0]); }

/* ---- the page, with the Treasury API stubbed */
async function render() {
  let pw;
  try { pw = require("playwright"); } catch (e) { console.log("  [skip] render: playwright is not installed"); return; }
  const http = require("http");
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png" };
  const srv = http.createServer((q, r) => {
    const f = path.join(ROOT, decodeURIComponent(q.url.split("?")[0]).replace(/\/$/, "/index.html"));
    if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(r);
  }).listen(0);
  const port = srv.address().port;
  const b = await pw.chromium.launch();
  const page = async (opts, api, snapshot) => {
    const ctx = await b.newContext(opts);
    await ctx.addInitScript(`{ const T = ${NOW}; const R = Date.now(); const N = Date.now.bind(Date); Date.now = () => T + (N() - R); }
      window.__csp = []; document.addEventListener("securitypolicyviolation", (e) => window.__csp.push(e.violatedDirective + " " + e.blockedURI));`);
    const p = await ctx.newPage();
    await p.route("https://api.fiscaldata.treasury.gov/**", (rt) => {
      const u = decodeURIComponent(rt.request().url());
      if (api === "fail") return rt.abort();
      let data = [];
      if (u.includes("debt_to_penny")) data = u.includes("record_date:gte") ? AGO : [LATEST];
      else if (u.includes("interest_expense")) data = interestRows().reverse();
      else if (u.includes("mts_table_1")) data = [];
      rt.fulfill({ contentType: "application/json", body: JSON.stringify({ data }) });
    });
    if (snapshot !== undefined) await p.route("**/results/live_snapshot.json", (rt) => (snapshot ? rt.fulfill({ contentType: "application/json", body: JSON.stringify(snapshot) }) : rt.fulfill({ status: 404, body: "" })));
    if (snapshot === null) await p.route(/\/results\/(FY\d{4}\/)?index\.json/, async (rt) => {   // no recorded figures anywhere
      const r = await rt.fetch(); const j = await r.json(); delete j.live_snapshot;
      rt.fulfill({ response: r, body: JSON.stringify(j) });
    });
    await p.route("https://api.usaspending.gov/**", (rt) => rt.fulfill({ contentType: "application/json", body: '{"results":[]}' }));
    await p.goto(`http://localhost:${port}/index.html`);
    return { ctx, p };
  };
  const text = (p, sel) => p.$eval(sel, (e) => e.innerText.replace(/\s+/g, " ").trim());
  // 1. live, desktop
  let { ctx, p } = await page({ viewport: { width: 1280, height: 900 } });
  await p.waitForSelector('[data-ctr="debt"]', { timeout: 15000 });
  const v1 = await p.textContent('[data-ctr="debt"]'), s1 = await p.textContent('[data-ctr="ss"]');
  await p.waitForTimeout(2200);
  const v2 = await p.textContent('[data-ctr="debt"]'), s2 = await p.textContent('[data-ctr="ss"]');
  ok("page: the debt and the countdown tick once a second", v1 !== v2 && s1 !== s2, `${v1} -> ${v2}; ${s1} -> ${s2}`);
  const visible = (sel) => p.$eval(sel, (e) => { const c = e.cloneNode(true); c.querySelectorAll(".sr").forEach((x) => x.remove());
    c.querySelectorAll("details").forEach((x) => { x.open = true; }); return c.innerText.replace(/\s+/g, " ").trim(); });
  const all = { debt: await visible("#ctr-debt"), int: await visible("#ctr-int"), ss: await visible("#ctr-ss") };
  for (const k of Object.keys(all)) console.log(`    ${k}: ${all[k]}`);
  ok("page: aria-live off for the counters, static summaries for screen readers",
     await p.$eval("#counters", (e) => e.getAttribute("aria-live") === "off") && (await p.$$("#counters .sr")).length >= 3
     && await p.$$eval("[data-ctr]", (es) => es.every((e) => e.getAttribute("aria-hidden") === "true")));
  ok("page: no CSP violations", (await p.evaluate(() => window.__csp)).length === 0, JSON.stringify(await p.evaluate(() => window.__csp)));
  ok("page: tabular digits", await p.$eval('[data-ctr="debt"]', (e) => getComputedStyle(e).fontVariantNumeric.includes("tabular-nums")));
  await ctx.close();
  // 2. reduced motion: once a minute
  ({ ctx, p } = await page({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" }));
  await p.waitForSelector('[data-ctr="debt"]', { timeout: 15000 });
  const r1 = await p.textContent('[data-ctr="ss"]'); await p.waitForTimeout(2200); const r2 = await p.textContent('[data-ctr="ss"]');
  ok("page: reduced motion -> no update within a few seconds", r1 === r2, `${r1} -> ${r2}`);
  ok("page: 390px wide, no horizontal scroll", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await ctx.close();
  // 3. API failure with a build-time snapshot: official figures only, marked not live; 4. without one: "unavailable"
  const vis = (p, sel) => p.$eval(sel, (e) => { const c = e.cloneNode(true); c.querySelectorAll(".sr, details").forEach((x) => x.remove()); return c.innerText.replace(/\s+/g, " ").trim(); });
  ({ ctx, p } = await page({ viewport: { width: 1280, height: 900 } }, "fail", snap));
  await p.waitForSelector('[data-ctr="debt"]', { timeout: 15000 });
  const fd = await vis(p, "#ctr-debt"), fi = await vis(p, "#ctr-int"), fst = await p.$eval("#ctr-stale", (e) => (e.hidden ? "" : e.innerText));
  const f1 = await p.textContent('[data-ctr="debt"]'); await p.waitForTimeout(1500); const f2 = await p.textContent('[data-ctr="debt"]');
  ok("page: API failure -> the build-time figures, official only (no ticking), marked not live",
     /not live/.test(fst) && /\(official, Treasury\)/.test(fd) && f1 === f2 && f1 === "$38,400,000,000,000" && /official, Treasury; includes interest credited to federal trust funds/.test(fi) && /This is not net interest/.test(fi), fd + " | " + fst);
  console.log(`    failure (snapshot): ${fd} | ${fi} | ${fst}`);
  await ctx.close();
  ({ ctx, p } = await page({ viewport: { width: 1280, height: 900 } }, "fail", null));
  await p.waitForFunction(() => /unavailable/.test(document.querySelector("#ctr-debt").innerText), null, { timeout: 15000 });
  ok("page: API failure without a snapshot -> 'unavailable', no figures, no stale note",
     await p.$eval("#ctr-stale", (e) => e.hidden) && !(await p.$('[data-ctr="debt"]')));
  await ctx.close();
  await b.close(); srv.close();
}

(process.argv.includes("--render") ? render() : Promise.resolve()).then(() => {
  console.log(`\nCOUNTER TESTS ${fails ? "FAILED (" + fails + ")" : "PASSED"}`);
  process.exit(fails ? 1 : 0);
}).catch((e) => { console.error(e); process.exit(1); });
