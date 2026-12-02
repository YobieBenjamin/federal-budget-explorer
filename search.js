/* Federal Budget Explorer — search engine (shared by the page and tests/search.test.js).
   Items come from results/index.json; aliases from synonyms.json. No network, no DOM. */
(function (root) {
  "use strict";
  const STOP = new Set(["the", "of", "and", "for", "to", "in", "on", "a", "an", "by", "with", "at", "or", "from", "as", "fy"]);

  /* lower case, '&' -> 'and', punctuation -> space, letters and digits split ('F-35' = 'F35' = 'f 35') */
  function norm(s) {
    return String(s == null ? "" : s).toLowerCase().replace(/&/g, " and ").replace(/['’]/g, "")
      .replace(/[^a-z0-9]+/g, " ").replace(/([a-z])([0-9])/g, "$1 $2").replace(/([0-9])([a-z])/g, "$1 $2")
      .replace(/\s+/g, " ").trim();
  }
  /* light stemming: plurals only (programs -> program, activities -> activity, hypersonics -> hypersonic) */
  function stem(t) {
    if (/^\d/.test(t) || t.length < 4) return t;
    if (t.length > 4 && t.endsWith("ies")) return t.slice(0, -3) + "y";
    if (t.length > 4 && /(ses|xes|ches|shes)$/.test(t)) return t.slice(0, -2);
    if (t.endsWith("s") && !/(ss|us|is)$/.test(t)) return t.slice(0, -1);
    return t;
  }
  const toks = (s) => norm(s).split(" ").filter(Boolean).map(stem);
  const compact = (s) => String(s == null ? "" : s).toLowerCase().replace(/[^a-z0-9]/g, "");
  const phraseOf = (s) => " " + toks(s).join(" ") + " ";

  /* -------- items from the index (field positions are read from the index's own "fields" list) */
  function buildItems(IDX, orgNames) {
    const items = [], o = IDX && IDX.omb, d = IDX && IDX.dod, fn = (o && o.functions) || {};
    orgNames = orgNames || {};
    if (o) {
      const F = Object.fromEntries(o.fields.map((f, i) => [f, i]));
      const ai = o.years.indexOf(o.actual_through), bi = o.years.indexOf(o.budget), ei = o.years.indexOf(o.estimate_year);
      o.rows.forEach((r, n) => {
        const subf = String(r[F.subfunctions] || ""), fcodes = [...new Set(subf.split("|").map((x) => x.slice(0, 2) + "0").filter((x) => /^\d{3}$/.test(x)))];
        const ba = r[F.ba], ol = r[F.outlays], type = r[F.account_type];
        const it = {
          kind: "acct", id: "a" + n + ":" + (r[F.federal_account] || r[F.account_code] || ""), name: r[F.account],
          agency: r[F.agency], bureau: r[F.bureau], fa: r[F.federal_account], code: r[F.account_code],
          agencyCode: r[F.agency_code], bureauCode: r[F.bureau_code], tacSource: r[F.tac_source], type,
          linkable: !!r[F.linkable], subf, fns: fcodes, bea: String(r[F.bea] || ""), onoff: r[F.on_off_budget],
          last: r[F.last_active_year], intragov: r[F.intragov] || "", ba, ol, bam: r[F.ba_mandatory], olm: r[F.outlays_mandatory],
          note: (F.note != null && r[F.note]) || "",
          actual: ol[ai], request: ba[bi], estimate: ba[ei],
          // one size measure for ranking: |outlays| in the latest actual year (budget authority if no outlays);
          // receipts are offsets, not programs, so they never rank by size
          size: type === "receipt" ? 0 : Math.abs(ol[ai] || ba[ai] || ba[bi] || 0),
        };
        it.fields = [
          { w: 5, name: true, p: phraseOf(it.name) },
          { w: 3, primary: true, p: phraseOf(it.agency + " | " + it.bureau) },
          { w: 1, p: phraseOf(subf.replace(/\d{3} /g, " ") + " " + fcodes.map((c) => fn[c] || "").join(" ")) },
        ];
        it.codes = new Set([compact(it.fa), compact(it.code), compact(it.agencyCode + it.bureauCode + it.code)].filter((x) => x.length >= 4));
        items.push(it);
      });
    }
    if (d) {
      const F = Object.fromEntries(d.fields.map((f, i) => [f, i]));
      d.rows.forEach((r, n) => {
        const a = r[F.amounts], org = r[F.organization];
        const it = {
          kind: "dod", id: "d" + n + ":" + r[F.line_id], ex: r[F.exhibit], acct: r[F.account], acctTitle: r[F.account_title],
          org, orgName: orgNames[org] || org, bact: r[F.budget_activity], lineId: r[F.line_id], name: r[F.title],
          fa: r[F.federal_account], linkable: !!r[F.linkable], memo: r[F.memo] || "", cls: r[F.classification],
          amounts: a, qty: r[F.quantities], request: a[2][0], enacted: a[1][0], actual: a[0][0], note: (F.note != null && r[F.note]) || "",
          // size: the largest of the three years' totals (a program funded last year but not requested still ranks)
          size: r[F.memo] ? 0 : Math.max(...a.map((y) => Math.abs(y[0] || 0))),
          zeroAll: a.every((y) => !y[0]),
        };
        it.group = [it.ex, it.acct, it.lineId, it.name].join("|");
        it.fields = [
          { w: 5, name: true, p: phraseOf(it.name) },
          { w: 3, primary: true, p: phraseOf(org + " " + it.orgName) },
          { w: 2, primary: true, p: phraseOf(it.acctTitle) },
          { w: 1, p: phraseOf(it.bact + " " + it.ex) },
        ];
        it.codes = new Set([compact(it.lineId), compact(it.acct), compact(it.fa)].filter((x) => x.length >= 3));
        items.push(it);
      });
    }
    return items;
  }

  /* -------- query parsing: the words typed, plus one alternative per alias found in the query */
  function compileAliases(syn) {
    const out = [];
    for (const [k, vs] of Object.entries((syn && syn.aliases) || {})) {
      const key = toks(k).join(" ");
      if (key) out.push({ key, alts: vs.map((v) => toks(v).filter((t) => !STOP.has(t))) });
    }
    // exact aliases REPLACE the words typed (F-35A means the Air Force variant only, not every F-35 line)
    for (const [k, vs] of Object.entries((syn && syn.exact_aliases) || {})) {
      const key = toks(k).join(" ");
      if (key) out.push({ key, exact: true, alts: vs.map((v) => toks(v).filter((t) => !STOP.has(t))) });
    }
    return out.sort((a, b) => (b.exact ? 1 : 0) - (a.exact ? 1 : 0) || b.key.length - a.key.length);
  }
  function parse(q, aliases) {
    const all = toks(q);
    let words = all.filter((t) => !STOP.has(t));
    const years = words.filter((t) => /^(19|20)\d\d$/.test(t));
    if (years.length && years.length < words.length) words = words.filter((t) => !years.includes(t));   // "navy shipbuilding <year>"
    if (!words.length && all.length) words = all;                                                        // a query of only stop words
    const alts = words.length ? [{ t: words, syn: false }] : [];
    const joined = " " + all.join(" ") + " ";          // aliases see every word typed ('F-35A' = 'f 35 a', 'a' included)
    for (const a of aliases) {
      const k = " " + a.key + " ";
      if (!joined.includes(k)) continue;
      const rest = joined.replace(k, " ").trim().split(" ").filter((t) => t && !STOP.has(t) && !/^(19|20)\d\d$/.test(t));
      if (a.exact) { alts.length = 0; for (const alt of a.alts) alts.push({ t: rest.concat(alt), syn: false }); break; }
      for (const alt of a.alts) alts.push({ t: rest.concat(alt), syn: true });
    }
    return { words, alts, compact: compact(q), phrase: " " + words.join(" ") + " " };
  }

  /* -------- matching and ranking
     quality 3: the query is the item's code, or exactly its name
     quality 2: the words appear together (as a phrase, or all in one field) in the name, organisation,
                account title, agency or bureau
     quality 1: every word appears somewhere in the item
     Within a quality level items are ordered by log10(size) plus 1 when the match is in the name, so a
     $580B trust fund matched through its bureau outranks a $3B account that merely has the word in its
     name, while a name match still wins between similar sizes. */
  function matchAlt(it, words, phrase) {
    let all = true, inName = false;
    for (const w of words) {
      const pw = " " + w + " ";
      let hit = false;
      for (const f of it.fields) if (f.p.includes(pw)) { hit = true; break; }
      if (!hit && w.length >= 5) for (const f of it.fields) if (f.name && f.p.includes(" " + w)) { hit = true; break; }   // prefix of a long word, name only
      if (!hit) { all = false; break; }
    }
    if (!all) return 0;
    let q = 1;
    for (const f of it.fields) {
      if (!(f.name || f.primary)) continue;
      const together = f.p.includes(phrase) || words.every((w) => f.p.includes(" " + w + " "));
      if (together) { q = 2; if (f.name) inName = true; }
    }
    if (it.fields[0].p === phrase) q = 3;
    return q + (inName ? 0.5 : 0);
  }

  function createEngine(items, syn) {
    const aliases = compileAliases(syn);
    function search(q) {
      const P = parse(q, aliases);
      if (!P.alts.length && !P.compact) return [];
      const out = [];
      for (const it of items) {
        let best = 0;
        if (P.compact.length >= 3 && it.codes.has(P.compact)) best = 3.5;
        for (const a of P.alts) {
          if (best >= 3.5) break;
          let m = matchAlt(it, a.t, " " + a.t.join(" ") + " ");
          if (m && a.syn) m = Math.min(m, 2.5);
          if (m > best) best = m;
        }
        if (!best) continue;
        let quality = Math.floor(best), nameBonus = best % 1 ? 1 : 0, penalty = 0;
        // a defense line with no money in any year ranks below funded lines of the same match quality
        if (it.zeroAll) { quality = Math.min(quality, 2); penalty = 3; }
        out.push({ it, quality, score: (it.size > 0 ? Math.log10(it.size * 1000) : 0) + nameBonus - penalty });
      }
      // among exact matches (code or full name), the one with the larger request comes first
      const req = (h) => (h.quality >= 3 ? Math.abs(h.it.request || 0) : 0);
      out.sort((a, b) => b.quality - a.quality || req(b) - req(a) || b.score - a.score || String(a.it.name).localeCompare(String(b.it.name)));
      return out;
    }
    return { search, parse: (q) => parse(q, aliases) };
  }

  const api = { norm, stem, toks, compact, buildItems, createEngine, STOP };
  root.BudgetSearch = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
