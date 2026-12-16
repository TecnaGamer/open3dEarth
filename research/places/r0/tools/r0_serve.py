"""R0-hitch local test server: compiler/web/serve.py (byte ranges, native Content-Encoding: br for .br objects) plus a
result sink: POST /__sink/<name> writes the body to <out>/<name> (name [A-Za-z0-9_.-], at most 64 MB). Scripts and pages
are sent with Cache-Control: no-cache so an edited reader.js is revalidated. Binds 127.0.0.1 only; local testing only.

  python3 -I -B research/places/r0/tools/r0_serve.py --dir <site> --out <results dir> [--port 8961]"""
from __future__ import annotations

import argparse
import functools
import http.server
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from compiler.web import serve  # noqa: E402

NAME = re.compile(r"/__sink/([A-Za-z0-9_.-]{1,120})\Z")


class Handler(serve.RangeHandler):
    out: Path = None

    def end_headers(self):
        if self.path.split("?")[0].endswith((".js", ".mjs", ".html", "/")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_POST(self):
        m = NAME.match(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        if not m or n <= 0 or n > 64 << 20:
            self.send_error(400)
            return
        data = self.rfile.read(n)
        (self.out / m.group(1)).write_bytes(data)
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8961)
    a = ap.parse_args()
    Handler.out = Path(a.out)
    Handler.out.mkdir(parents=True, exist_ok=True)
    h = functools.partial(Handler, directory=a.dir)
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), h).serve_forever()


if __name__ == "__main__":
    main()
