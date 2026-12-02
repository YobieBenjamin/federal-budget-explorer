#!/usr/bin/env python3
"""Cache-busting tests: stamp_assets.py gives every first-party script/stylesheet in index.html the current hash.

  python3 tests/assets_test.py             on a scratch copy (stamp, check, idempotent, a changed file is caught),
                                           then the repository's own index.html (must be current)"""
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import stamp_assets as S  # noqa: E402

fails = 0


def ok(name, cond, extra=""):
    global fails
    fails += not cond
    print(f"  [{'ok' if cond else 'FAIL'}] {name}" + (f" — {extra}" if not cond and extra else ""))


print("ASSET TESTS")
tmp = Path(tempfile.mkdtemp(prefix="assets_"))
shutil.copy(ROOT / "index.html", tmp)
local = sorted({m.group(2) for m in S.REF.finditer((ROOT / "index.html").read_text()) if (ROOT / m.group(2)).is_file()})
for f in local:
    (tmp / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / f, tmp / f)
ok(f"index.html loads first-party scripts ({', '.join(local)})", {"app.js", "search.js", "compare.js"} <= set(local), local)
# unstamp, then stamp
p = tmp / "index.html"
p.write_text(re.sub(r'\?v=[0-9a-f]*"', '"', p.read_text()))
ok("unstamped references are reported", len(S.check(tmp)) == len(local))
S.stamp(tmp)
html = p.read_text()
cur = {f: hashlib.sha256((tmp / f).read_bytes()).hexdigest()[:8] for f in local}
ok("every reference carries ?v=<sha256-8> of its file", all(f'"{f}?v={h}"' in html for f, h in cur.items()) and not S.check(tmp))
ok("stamping again changes nothing", S.stamp(tmp) == [] and p.read_text() == html)
(tmp / "app.js").write_text((tmp / "app.js").read_text() + "\n// changed\n")
ok("a changed file is caught by --check", subprocess.run([sys.executable, str(ROOT / "stamp_assets.py"), "--check", "--root", str(tmp)],
                                                       capture_output=True).returncode == 1)
ok("external and absolute URLs are left alone", not S.REF.search('<script src="https://cdn.example/x.js"></script><script src="/x.js"></script>'))
shutil.rmtree(tmp)
bad = S.check(ROOT)
ok("the repository's index.html carries the current hashes (run: python3 stamp_assets.py)", not bad, "; ".join(bad))
print(f"\nASSET TESTS {'FAILED (' + str(fails) + ')' if fails else 'PASSED'}")
sys.exit(1 if fails else 0)
