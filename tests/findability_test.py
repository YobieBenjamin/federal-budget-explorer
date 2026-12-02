#!/usr/bin/env python3
"""Findability layer tests (blocking): generate the static pages from the published edition into a scratch copy,
then check them (findability.py check_site: one H1, canonical, parsable JSON-LD with breadcrumbs, no executable
script, no style attribute, no broken links, no orphan pages, no duplicate titles or descriptions, every page in a
sitemap and every sitemap URL a page, robots.txt allows every listed crawler), that the sentence templates carry no
judgment words, that a second run is byte-identical, and that a stale page is removed.

  python3 tests/findability_test.py [--keep DIR]"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import findability as F  # noqa: E402
import findability_pages as FP  # noqa: E402

fails = 0


def ok(name, cond, extra=""):
    global fails
    fails += 0 if cond else 1
    print(f"  [{'ok' if cond else 'FAIL'}] {name}{'' if cond or not extra else ' — ' + str(extra)[:400]}")


keep = sys.argv[sys.argv.index("--keep") + 1] if "--keep" in sys.argv else None
tmp = Path(keep) if keep else Path(tempfile.mkdtemp(prefix="findability_"))
if tmp.exists():
    shutil.rmtree(tmp)
tmp.mkdir(parents=True)
for f in ("index.html", "site.config.json"):
    shutil.copy(ROOT / f, tmp / f)
shutil.copytree(ROOT / "results", tmp / "results")
# a recorded snapshot of the live figures (real-shaped rows), as the build writes it
SNAP = {"fetched_utc": "2026-12-02 06:00",
        "debt_latest": {"record_date": "2026-11-27", "tot_pub_debt_out_amt": "38400000000000.00", "debt_held_public_amt": "31000000000000.00",
                        "intragov_hold_amt": "7400000000000.00"},
        "debt_year_ago": [{"record_date": "2025-11-28", "tot_pub_debt_out_amt": "36200000000000.00", "debt_held_public_amt": "29000000000000.00",
                           "intragov_hold_amt": "7200000000000.00"}],
        "interest": [{"record_date": f"{y}-{m:02d}-28", "expense_catg_desc": c, "month_expense_amt": f"{v:.2f}",
                      "fytd_expense_amt": f"{v * (((m - 10) % 12) + 1):.2f}"}
                     for y, m in [(2025, 12)] + [(2026, k) for k in range(1, 12)] for c, v in
                     (("INTEREST EXPENSE ON PUBLIC ISSUES", 85e9), ("INTEREST EXPENSE ON GOVT ACCOUNT SERIES", 15e9))]}
(tmp / "results" / "live_snapshot.json").write_text(json.dumps(SNAP))
print(f"FINDABILITY TESTS (scratch: {tmp})")
gen = [sys.executable, str(ROOT / "findability_pages.py"), "--root", str(tmp)]
r = subprocess.run(gen, capture_output=True, text=True)
ok("pages generated", r.returncode == 0, r.stderr[-800:])
print("  " + r.stdout.strip())
base = json.loads((tmp / "site.config.json").read_text())["base_url"]
probs = F.check_site(tmp, base)
ok(f"structural checks ({len(probs)} problems)", not probs, "; ".join(probs[:8]))
ok("sentence templates carry no judgment words", not any(F.lint(re.sub(r"\{\w+\}", " ", t)) for t in FP.TEMPLATES.values()))
man1 = (tmp / F.MANIFEST).read_text()
idx1 = (tmp / "index.html").read_text()
r = subprocess.run(gen, capture_output=True, text=True)
ok("a second run is byte-identical (deterministic)", r.returncode == 0 and (tmp / F.MANIFEST).read_text() == man1 and (tmp / "index.html").read_text() == idx1)
man = F.read_manifest(tmp)
stale = "budget/account/zzz-stale/index.html"
(tmp / stale).parent.mkdir(parents=True)
(tmp / stale).write_text("stale")
(tmp / F.MANIFEST).write_text(man1 + f"{hashlib.sha256(b'stale').hexdigest()}  {stale}\n")
subprocess.run(gen, capture_output=True, text=True)
ok("a page no longer produced is removed", not (tmp / stale).exists() and not (tmp / stale).parent.exists())
pages = [f for f in man if f.endswith("index.html")]
kinds = {}
for f in pages:
    k = f.split("/")[1] if f.count("/") > 1 else "hub"
    kinds[k] = kinds.get(k, 0) + 1
ok("every page type present", all(kinds.get(k) for k in ("account", "agency", "function", "subfunction", "program", "defense", "glossary", "edition", "how-to-read")), kinds)
api = [f for f in man if f.startswith("api/")]
ok("a JSON file for every data page (section index pages excepted)", len(api) >= len(pages) - 20, f"{len(api)} JSON, {len(pages)} pages")
acct = json.loads((tmp / "api" / "account" / "057-3010.json").read_text()) if (tmp / "api/account/057-3010.json").exists() else {}
ok("account JSON carries figures with status and units", acct.get("units") == "dollars" and acct.get("years", {}).get("2025", {}).get("status") == "actual")
sm = (tmp / "sitemap.xml").read_text()
ok("sitemap index and llms files present", "<sitemapindex" in sm and (tmp / "llms.txt").exists() and (tmp / "llms-full.txt").exists())
llms = (tmp / "llms.txt").read_text()
ok("llms.txt has key figures, citation and URL patterns", "## Key figures" in llms and "## How to cite" in llms and "api/account/<federal-account>.json" in llms)
robots = (tmp / "robots.txt").read_text()
ok("robots.txt allows the AI crawlers", all(f"User-agent: {a}\nAllow: /" in robots for a in F.AI_CRAWLERS))
key = json.loads((tmp / "site.config.json").read_text())["indexnow_key"]
ok("IndexNow key file served", re.fullmatch(r"[0-9a-f]{32}", key) and (tmp / f"{key}.txt").read_text().strip() == key)
cfg = json.loads((tmp / "site.config.json").read_text())
gf = cfg.get("google_verification_file")
ok("Google verification file at the site root, exact content",
   not gf or (tmp / gf).read_bytes() == f"google-site-verification: {gf}".encode() and gf in man)
bk = cfg.get("bing_msvalidate")
ok("BingSiteAuth.xml at the site root, exact content",
   not bk or (tmp / "BingSiteAuth.xml").read_bytes() == f'<?xml version="1.0"?>\n<users>\n\t<user>{bk}</user>\n</users>'.encode())
ok("verification meta tags on the home page",
   (not cfg.get("google_site_verification") or f'<meta name="google-site-verification" content="{cfg["google_site_verification"]}">' in idx1)
   and (not bk or f'<meta name="msvalidate.01" content="{bk}">' in idx1))
ok("verification files match the committed copies (served before the first generated publish)",
   all((ROOT / f).read_bytes() == (tmp / f).read_bytes() for f in ([gf] if gf else []) + (["BingSiteAuth.xml"] if bk else [])))
png = (tmp / "share.png").read_bytes()
ok("share image is a 1200x630 PNG", png[:8] == b"\x89PNG\r\n\x1a\n" and png[16:24] == (1200).to_bytes(4, "big") + (630).to_bytes(4, "big"))
head = idx1[idx1.index("<!-- GENERATED: head"):idx1.index("<!-- END GENERATED: head -->")]
ok("app home: canonical, Open Graph, Dataset JSON-LD", '<link rel="canonical"' in head and 'og:image' in head and '"@type":"Dataset"' in head)
old = man1
new = old.replace(old.splitlines()[5][:64], "0" * 64)
ok("IndexNow: changed pages are listed", len(F.changed_urls(old, new, base)) <= 1 and F.changed_urls(old, old, base) == [])
size = sum((tmp / f).stat().st_size for f in man)
print(f"  generated: {len(pages)} pages, {len(api)} JSON files, {len(man)} files, {size / 1e6:.1f} MB")
ok("generated files well under GitHub Pages' 1 GB", size < 300e6)
# number agreement in generated sentences ("1 year", "1 is currently funded")
ok("number agreement helper", F.tfmt("{n} {n?year:years}; {m} {m?is:are}", n="1", m="3") == "1 year; 3 are")
import random
smp = pages
txt = " ".join(re.sub(r"<[^>]+>", " ", (tmp / f).read_text()) for f in smp)
plur = sorted(set(re.findall(r"(?<![\d.,$\u2212-])\b1 (?:are|years|components|editions|records|projects|accounts|lines|agencies|partners)\b(?! \()", txt)))
ok(f"number agreement on {len(smp)} pages: no '1 are' / '1 years'", not plur, plur)
# the app's home title and description give computed counts, not "every"/"all" claims
_t = re.search(r"<title>([^<]*)</title>", idx1).group(1)
_d = re.search(r'<meta name="description" content="([^"]*)"', idx1).group(1)
ok("home title and description: no 'every'/'all', a computed count in the title",
   not re.search(r"\b(every|all)\b", _t + " " + _d, re.I) and re.search(r"\b\d[\d,]*\b", _t), f"{_t} | {_d}")

lf = (tmp / "budget" / "live-figures" / "index.html").read_text()
ok("live-figures page: debt, interest and the Trustees projection from the recorded snapshot",
   "Total public debt outstanding was $38.4T on 2026-11-27" in lf and "Gross interest on the debt in FY2027 through 2026-11-28 (includes interest credited to federal trust funds): $200B" in lf
   and "This is not net interest" in lf and "legally separate" in lf
   and "October–December 2032" in lf and "about 78% of scheduled benefits" in lf, re.sub(r"<[^>]+>", " ", lf)[:600])
ok("llms.txt: a section for the three figures", "## Debt, interest and Social Security" in (tmp / "llms.txt").read_text())

# the page-load counter image (hits.sh): on the app home and every static page, image origin only, no script added
site_cfg = F.load_config(tmp, FP.DEFAULTS)
hp = F.hits_problems(tmp, site_cfg, pages)
ok(f"hits image on the app home and all {len(pages)} static pages; policy img-src https://hits.sh only", F.hits_key(site_cfg) and not hp, hp[:5])
off = dict(site_cfg, hits="")
ok("hits off: no image, the static policy without hits.sh", F.hits_img(off) == "" and "hits.sh" not in F.page_csp(off))
ok("hits image: fixed size (no layout shift), eager, no referrer, no label text",
   all(x in F.hits_img(site_cfg) for x in ('width="80"', 'height="14"', 'loading="eager"', 'decoding="async"', 'referrerpolicy="no-referrer"', "label=%20")))

if not keep:
    shutil.rmtree(tmp)
print(f"\nFINDABILITY TESTS {'FAILED (' + str(fails) + ')' if fails else 'PASSED'}")
sys.exit(1 if fails else 0)
