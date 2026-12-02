#!/usr/bin/env python3
"""Cache-busting: every first-party script and stylesheet that index.html loads gets ?v=<first 8 hex of its sha256>,
so a returning visitor's browser fetches the new file as soon as it changes (GitHub Pages lets browsers cache for
10 minutes, some keep files longer).

  python3 stamp_assets.py [--root DIR]            rewrite the references in DIR/index.html (default: here)
  python3 stamp_assets.py --check [--root DIR]    exit 1 if a reference is missing its hash or carries an old one

publish.sh stamps before every publish and then checks; tests/assets_test.py tests both."""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

REF = re.compile(r'(<script\b[^>]*\bsrc|<link\b[^>]*\bhref)="(?![a-z]+:|//|/)([^"?#]+\.(?:js|css))(?:\?v=([0-9a-f]*))?"')


def refs(html: str, root: Path):
    """(match, path, hash in the page, current hash) for each local script or stylesheet that exists."""
    out = []
    for m in REF.finditer(html):
        f = root / m.group(2)
        if f.is_file():
            out.append((m, m.group(2), m.group(3), hashlib.sha256(f.read_bytes()).hexdigest()[:8]))
    return out


def stamp(root: Path) -> list[str]:
    page = root / "index.html"
    html = page.read_text(encoding="utf-8")
    changed = []

    def sub(m):
        f = root / m.group(2)
        if not f.is_file():
            return m.group(0)
        h = hashlib.sha256(f.read_bytes()).hexdigest()[:8]
        if m.group(3) != h:
            changed.append(f"{m.group(2)}?v={h}")
        return f'{m.group(1)}="{m.group(2)}?v={h}"'
    new = REF.sub(sub, html)
    if new != html:
        page.write_text(new, encoding="utf-8")
    return changed


def check(root: Path) -> list[str]:
    html = (root / "index.html").read_text(encoding="utf-8")
    return [f"{p}: page has ?v={have or '(none)'}, file is {cur}" for _, p, have, cur in refs(html, root) if have != cur]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    root = Path(a.root)
    if a.check:
        bad = check(root)
        for b in bad:
            print("stale asset reference:", b)
        n = len(refs((root / "index.html").read_text(encoding="utf-8"), root))
        print(f"asset references: {n} checked, {len(bad)} stale")
        sys.exit(1 if bad or not n else 0)
    ch = stamp(root)
    print("stamped: " + (", ".join(ch) if ch else "all references already current"))


if __name__ == "__main__":
    main()
