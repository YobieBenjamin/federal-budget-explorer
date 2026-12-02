#!/usr/bin/env python3
"""Unit tests for tests/check_links.py: what counts as an address, and how answers are judged (local server)."""
import http.server
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_links as C  # noqa: E402

fails = 0


def ok(name, cond, extra=""):
    global fails
    fails += not cond
    print(f"  [{'ok' if cond else 'FAIL'}] {name}" + (f" — {extra}" if not cond and extra else ""))


print("LINK CHECK TESTS")
line = ("see https://a.example/x, `https://b.example/v2/od?sort=-d&page[size]=1` and [doc](https://c.example/p.html). "
        "Patterns: `https://d.example/<year>/f.xlsx`, https://e.example/{y}, http://localhost:8000/")
kept = C.extract(line)
ok("addresses: punctuation stripped, page[size] kept, markdown link closed", kept[:3] == ["https://a.example/x", "https://b.example/v2/od?sort=-d&page[size]=1", "https://c.example/p.html"], str(kept))
ok("placeholders and localhost are skipped", all(not C.PLACEHOLDER.search(u) for u in kept) and len(kept) == 3, str(kept))
docs = C.addresses()
ok("the documentation's addresses include the CRS reports and the Trustees summary",
   "https://www.everycrsreport.com/reports/R48891.html" in docs and "https://www.ssa.gov/OACT/TRSUM/index.html" in docs)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self):
        code = {"/ok": 200, "/gone": 404, "/post": 405, "/bot": 403}.get(self.path, 500)
        self.send_response(code)
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(b"x")
    do_GET = do_HEAD = answer


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
C.time.sleep = lambda s: None          # no back-off waits in the test
ok("200 answers", C.check(base + "/ok", tries=1)[0])
ok("404 is broken at once", not C.check(base + "/gone", tries=1)[0])
ok("405 (POST-only API) and 403 (bot filter) count as answering", C.check(base + "/post", tries=1)[0] and C.check(base + "/bot", tries=1)[0])
ok("a server error is broken after the tries", not C.check(base + "/err", tries=2)[0])
srv.shutdown()
print(f"\nLINK CHECK TESTS {'FAILED (' + str(fails) + ')' if fails else 'PASSED'}")
sys.exit(1 if fails else 0)
