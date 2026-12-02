/* Federal Budget Explorer — the three live figures at the top of the page: the national debt (Debt to the Penny),
   interest on the debt (Interest Expense on the Debt Outstanding) and the Social Security trust fund projection
   (data/projections.json). Pure functions, shared by the page and tests/counters.test.js. Amounts are dollars.
   Every estimate starts from an official figure and a stated average rate; nothing here invents a number. */
(function (root) {
  "use strict";
  /* The sentences the counters use. tests/lint.py checks them for judgment words. */
  const TEMPLATES = {
    debt_label: "National debt: total public debt outstanding (estimate since {date}, at the past year's average rate)",
    debt_label_static: "National debt (official, Treasury)",
    debt_note: "Official: {official} on {date} (Treasury). Estimate since then at the past year's average rate of {perSec} per second ({perDay} per day).",
    debt_held: "Debt held by the public: {held}; intragovernmental holdings (owed to federal trust funds and other accounts): {intra} ({date}).",
    debt_stop_negative: "The debt fell over the past year ({change}), so no estimate is shown: this is the official figure.",
    debt_stop_stale: "The latest official figure is more than {days} days old, so no estimate is shown: this is the official figure.",
    debt_how: "Estimate = official total on {date} + {perSec} × seconds since the end of that day (Eastern time). The rate is the change from {date0} ({v0}) to {date} ({official}) divided by the seconds between those two days: the trailing-12-month average, not the day-to-day change, which swings around tax dates and debt-limit periods.",
    int_label: "Gross interest on the debt so far in FY{fy} (estimate; includes interest credited to federal trust funds)",
    int_label_static: "Gross interest on the debt in FY{fy} through {month} (official, Treasury; includes interest credited to federal trust funds)",
    int_note: "On average about {perSec} per second / {perDay} per day / {perYear} per year (past 12 months through {month}).",
    int_not_net: "This is not net interest: OMB's and CBO's net interest subtracts interest credited to trust funds and interest the government receives.",
    int_split: "Through {month}: {public} on debt held by the public (paid outside the government) and {gas} credited to federal trust funds and other government accounts (intragovernmental); {total} in all.",
    int_newyear: "FY{fy} began on October 1; Treasury has not yet published a month of it, so the estimate starts from zero then.",
    int_stop_stale: "The latest monthly figure is more than {days} days old, so no estimate is shown.",
    int_how: "Estimate = fiscal-year-to-date interest through {month} ({fytd}) + {perSec} × seconds since the end of {month}. The rate is the interest of the past 12 months ({perYear}, {m0} to {month}) divided by the seconds in those months. Gross interest includes interest credited to federal trust funds, a payment from one part of the government to another; interest on debt held by the public is the part paid outside the government. OMB's and CBO's net interest also subtracts interest the government receives. Interest accrues on the outstanding debt; more debt or higher rates raise future interest.",
    int_check: "Check: the monthly figures of FY{fy} add to {sum}, the year-to-date figure is {fytd}.",
    ss_label: "Time to the start of the projected quarter ({quarter}) in which the Trustees project the Old-Age and Survivors Insurance trust fund reserves to be depleted (intermediate projection).",
    ss_quarter: "The Trustees project a quarter ({quarter}), not a date; this counts down to the first day of that quarter. The projection changes with each annual report.",
    ss_after: "After that point, incoming payroll taxes and other income would still cover about {pct}% of scheduled benefits unless Congress changes the law; benefits would not stop.",
    ss_combined: "Combined Old-Age, Survivors and Disability Insurance funds (a hypothetical combination; the funds are legally separate): {quarter}, then about {pct}% of scheduled benefits.",
    ss_projection: "A projection under the intermediate assumptions of the {year} Trustees Report; it changes with each annual report.",
    ss_how: "Countdown to {start} Eastern time, the first day of the projected quarter. Source: {year} Social Security Trustees Report, intermediate assumptions ({url}).",
    ss_reached: "The start of the projected quarter ({quarter}) has passed; see the latest Trustees Report.",
    stale: "Live Treasury data could not be loaded; these are the figures recorded when the site was last built ({built}), not live.",
  };
  const fill = (t, o) => t.replace(/\{(\w+)\}/g, (_, k) => (o[k] !== undefined ? o[k] : "{" + k + "}"));
  const PUBLIC = "INTEREST EXPENSE ON PUBLIC ISSUES", GAS = "INTEREST EXPENSE ON GOVT ACCOUNT SERIES";
  const DEBT_STALE_DAYS = 10, INTEREST_STALE_DAYS = 75;
  const num = (v) => (v === null || v === undefined || v === "" || v === "null" ? NaN : Number(v));

  /* Eastern time: UTC-4 from the second Sunday of March to the first Sunday of November, else UTC-5 */
  function etOffsetHours(y, m, d) {        // m: 1-12
    const nthSunday = (mm, n) => { const first = new Date(Date.UTC(y, mm - 1, 1)).getUTCDay(); return 1 + ((7 - first) % 7) + 7 * (n - 1); };
    const after = (mm, dd) => m > mm || (m === mm && d >= dd);
    return after(3, nthSunday(3, 2)) && !after(11, nthSunday(11, 1)) ? 4 : 5;
  }
  /* milliseconds at 00:00 Eastern time on y-m-d */
  function etMidnight(y, m, d) { return Date.UTC(y, m - 1, d, etOffsetHours(y, m, d)); }
  const parse = (s) => { const [y, m, d] = String(s).slice(0, 10).split("-").map(Number); return { y, m, d }; };
  /* the end of a record date (00:00 Eastern on the next day) */
  function endOfDay(s) { const { y, m, d } = parse(s); const n = new Date(Date.UTC(y, m - 1, d + 1)); return etMidnight(n.getUTCFullYear(), n.getUTCMonth() + 1, n.getUTCDate()); }
  function startOfMonth(s) { const { y, m } = parse(s); return etMidnight(y, m, 1); }
  const fyOfDate = (s) => { const { y, m } = parse(s); return m >= 10 ? y + 1 : y; };
  const fyOfMs = (ms) => { const t = new Date(ms - 5 * 3600e3); return t.getUTCMonth() >= 9 ? t.getUTCFullYear() + 1 : t.getUTCFullYear(); };
  const DAY = 86400e3;

  const dollars = (v) => (isFinite(v) ? (v < 0 ? "−$" : "$") + Math.round(Math.abs(v)).toLocaleString("en-US") : "n/a");
  const rateText = (v) => (isFinite(v) ? "$" + Math.round(v).toLocaleString("en-US") : "n/a");
  const monthName = (s) => { const { y, m } = parse(s); return new Date(Date.UTC(y, m - 1, 15)).toLocaleString("en-US", { month: "long", year: "numeric", timeZone: "UTC" }); };
  const dayName = (s) => { const { y, m, d } = parse(s); return new Date(Date.UTC(y, m - 1, d, 12)).toLocaleString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" }); };

  /* ---------------------------------------------------------------- national debt
     latest: the newest Debt to the Penny row; yearAgo: rows around 365 days earlier (the one nearest is used) */
  function debtModel(latest, yearAgoRows, nowMs) {
    const vL = num(latest && latest.tot_pub_debt_out_amt);
    if (!latest || !isFinite(vL)) return { ok: false, reason: "no Debt to the Penny figure" };
    const tL = endOfDay(latest.record_date), target = tL - 365 * DAY;
    const cands = (yearAgoRows || []).filter((r) => isFinite(num(r.tot_pub_debt_out_amt)));
    const a = cands.sort((x, y) => Math.abs(endOfDay(x.record_date) - target) - Math.abs(endOfDay(y.record_date) - target)
      || (x.record_date < y.record_date ? -1 : 1))[0];
    const out = { ok: true, official: vL, date: latest.record_date, held: num(latest.debt_held_public_amt), intra: num(latest.intragov_hold_amt),
      baseMs: tL, ticking: false };
    if (!a || Math.abs(endOfDay(a.record_date) - target) > 10 * DAY) { out.reason = "no figure from about a year earlier"; return out; }
    const secs = (tL - endOfDay(a.record_date)) / 1000;
    out.date0 = a.record_date; out.v0 = num(a.tot_pub_debt_out_amt);
    out.rate = (vL - out.v0) / secs;                     // dollars per second, trailing-12-month average
    if (!(out.rate > 0)) { out.reason = "negative"; return out; }
    if (nowMs - tL > DEBT_STALE_DAYS * DAY) { out.reason = "stale"; return out; }
    out.ticking = true;
    return out;
  }
  const debtAt = (m, nowMs) => (m.ticking ? m.official + m.rate * Math.max(0, nowMs - m.baseMs) / 1000 : m.official);
  function debtTexts(m, nowMs) {
    const f = { official: dollars(m.official), date: dayName(m.date), perSec: rateText(m.rate), perDay: rateText(m.rate * 86400),
      held: dollars(m.held), intra: dollars(m.intra), date0: m.date0 ? dayName(m.date0) : "", v0: dollars(m.v0),
      change: dollars(m.official - m.v0), days: DEBT_STALE_DAYS };
    return {
      label: fill(m.ticking ? TEMPLATES.debt_label : TEMPLATES.debt_label_static, f),
      value: dollars(debtAt(m, nowMs)),
      note: m.ticking ? fill(TEMPLATES.debt_note, f) : m.reason === "negative" ? fill(TEMPLATES.debt_stop_negative, f)
        : m.reason === "stale" ? fill(TEMPLATES.debt_stop_stale, f) : fill("Official: {official} on {date} (Treasury).", f),
      held: isFinite(m.held) && isFinite(m.intra) ? fill(TEMPLATES.debt_held, f) : "",
      how: m.rate !== undefined ? fill(TEMPLATES.debt_how, f) : "",
    };
  }

  /* ---------------------------------------------------------------- interest on the debt
     rows: Interest Expense rows of at least the last 12 record dates (monthly) */
  function interestModel(rows, nowMs) {
    const by = new Map();
    for (const r of rows || []) { if (!by.has(r.record_date)) by.set(r.record_date, []); by.get(r.record_date).push(r); }
    const dates = [...by.keys()].sort().reverse();
    if (!dates.length) return { ok: false, reason: "no interest expense figures" };
    const L = dates[0], rl = by.get(L);
    const sum = (rs, f, pred) => rs.filter(pred || (() => true)).reduce((s, r) => s + (isFinite(num(r[f])) ? num(r[f]) : 0), 0);
    const total = sum(rl, "fytd_expense_amt"), pub = sum(rl, "fytd_expense_amt", (r) => r.expense_catg_desc === PUBLIC),
      gas = sum(rl, "fytd_expense_amt", (r) => r.expense_catg_desc === GAS);
    const unknown = [...new Set(rl.map((r) => r.expense_catg_desc).filter((c) => c !== PUBLIC && c !== GAS))];
    if (unknown.length || Math.abs(pub + gas - total) > 1) return { ok: false, reason: "unknown interest categories: " + unknown.join(", ") };
    const out = { ok: true, month: L, fy: fyOfDate(L), fytd: total, public: pub, gas, baseMs: endOfDay(L), ticking: false };
    const last12 = dates.slice(0, 12);
    const full12 = last12.length === 12 && (startOfMonth(last12[0]) - startOfMonth(last12[11])) / DAY > 330 && (startOfMonth(last12[0]) - startOfMonth(last12[11])) / DAY < 340;
    if (full12) {
      out.sum12 = last12.reduce((s, d) => s + sum(by.get(d), "month_expense_amt"), 0);
      out.m0 = last12[11];
      out.rate = out.sum12 / ((endOfDay(L) - startOfMonth(last12[11])) / 1000);
    } else {
      out.reason = "fewer than 12 months of figures";
      return out;
    }
    // the monthly figures of the fiscal year so far should add to the year-to-date figure
    const fyDates = last12.filter((d) => fyOfDate(d) === out.fy);
    out.fyMonthSum = fyDates.reduce((s, d) => s + sum(by.get(d), "month_expense_amt"), 0);
    out.checkOk = Math.abs(out.fyMonthSum - total) <= 0.005 * Math.abs(total);
    if (nowMs - out.baseMs > INTEREST_STALE_DAYS * DAY) { out.reason = "stale"; return out; }
    out.ticking = out.rate > 0;
    return out;
  }
  function interestAt(m, nowMs) {
    if (!m.ticking) return { fy: m.fy, value: m.fytd, newYear: false };
    const fyNow = fyOfMs(nowMs);
    if (fyNow === m.fy) return { fy: m.fy, value: m.fytd + m.rate * Math.max(0, nowMs - m.baseMs) / 1000, newYear: false };
    const start = etMidnight(fyNow - 1, 10, 1);       // a new fiscal year with no monthly figure yet
    return { fy: fyNow, value: m.rate * Math.max(0, nowMs - start) / 1000, newYear: true };
  }
  function interestTexts(m, nowMs) {
    const at = interestAt(m, nowMs);
    const f = { fy: at.fy, month: monthName(m.month), m0: m.m0 ? monthName(m.m0) : "", fytd: dollars(m.fytd), perSec: rateText(m.rate),
      perDay: rateText(m.rate * 86400), perYear: dollars(m.sum12), public: dollars(m.public), gas: dollars(m.gas), total: dollars(m.fytd),
      sum: dollars(m.fyMonthSum), days: INTEREST_STALE_DAYS };
    return {
      label: m.ticking ? fill(TEMPLATES.int_label, f) : fill(TEMPLATES.int_label_static, { ...f, fy: m.fy }),
      value: dollars(at.value),
      note: [m.rate !== undefined ? fill(TEMPLATES.int_note, f) : "", at.newYear ? fill(TEMPLATES.int_newyear, f) : "",
        m.reason === "stale" ? fill(TEMPLATES.int_stop_stale, f) : ""].filter(Boolean).join(" "),
      split: fill(TEMPLATES.int_split, f),
      notNet: TEMPLATES.int_not_net,
      how: (m.rate !== undefined ? fill(TEMPLATES.int_how, f) : "") + (m.fyMonthSum !== undefined ? " " + fill(TEMPLATES.int_check, { ...f, fy: m.fy }) : ""),
    };
  }

  /* ---------------------------------------------------------------- Social Security countdown
     p: data/projections.json -> social_security */
  function quarterStart(year, q) { return etMidnight(year, 3 * (q - 1) + 1, 1); }
  const quarterName = (year, q) => ["Jan–Mar", "Apr–Jun", "Jul–Sep", "Oct–Dec"][q - 1] + " " + year;
  function countdown(p, nowMs) {
    const o = p.oasi, t = quarterStart(o.depletion_year, o.depletion_quarter);
    let s = Math.max(0, Math.floor((t - nowMs) / 1000));
    const parts = { days: Math.floor(s / 86400), hours: Math.floor((s % 86400) / 3600), minutes: Math.floor((s % 3600) / 60), seconds: s % 60 };
    return { targetMs: t, reached: t <= nowMs, ...parts };
  }
  function ssTexts(p, nowMs) {
    const c = countdown(p, nowMs), o = p.oasi, b = p.oasdi_combined;
    const f = { quarter: quarterName(o.depletion_year, o.depletion_quarter), pct: o.payable_percent_after, year: p.report_year, url: p.source_url,
      start: `${["January", "April", "July", "October"][o.depletion_quarter - 1]} 1, ${o.depletion_year}, 00:00` };
    const pad = (n) => String(n).padStart(2, "0");
    return {
      label: fill(TEMPLATES.ss_label, f),
      value: c.reached ? fill(TEMPLATES.ss_reached, f) : `${c.days.toLocaleString("en-US")} days ${pad(c.hours)}:${pad(c.minutes)}:${pad(c.seconds)}`,
      parts: c,
      after: fill(TEMPLATES.ss_after, f),
      quarterNote: fill(TEMPLATES.ss_quarter, f),
      combined: b ? fill(TEMPLATES.ss_combined, { quarter: quarterName(b.depletion_year, b.depletion_quarter), pct: b.payable_percent_after }) : "",
      projection: fill(TEMPLATES.ss_projection, f),
      how: fill(TEMPLATES.ss_how, f),
    };
  }

  const api = { TEMPLATES, fill, debtModel, debtAt, debtTexts, interestModel, interestAt, interestTexts, countdown, ssTexts,
    etMidnight, endOfDay, dollars, PUBLIC, GAS, DEBT_STALE_DAYS, INTEREST_STALE_DAYS };
  root.BudgetCounters = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
