"""WEB-1 local test server: the standard library static file server plus single byte ranges (`Range: bytes=a-b`, 206 with
Content-Range, Accept-Ranges on every file), so the reader's pack path can be tested locally the way object storage answers.
Local testing only: binds 127.0.0.1 by default, serves one directory, no writes.
INSTR-3: a file whose name ends in `.br` is a pre-compressed brotli object (the facade instruction objects): it is served
as stored with `Content-Encoding: br` (Content-Type application/octet-stream, no byte ranges), the way object storage
serves an object whose metadata names the encoding. `--no-br` serves the same bytes WITHOUT the header (to test the
reader's fallback for a host that drops the encoding).

  python3 -I -B compiler/web/serve.py --dir <site> [--port 8731] [--no-range] [--no-br]"""
from __future__ import annotations

import argparse
import functools
import http.server
import os
import re

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)\Z")


class RangeHandler(http.server.SimpleHTTPRequestHandler):
    ranges = True
    br = True

    def end_headers(self):
        if self.ranges:
            self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def send_head(self):
        path = self.translate_path(self.path)
        if path.endswith(".br") and os.path.isfile(path):         # INSTR-3: stored brotli object, whole, never a range
            f = open(path, "rb")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            if self.br:
                self.send_header("Content-Encoding", "br")
            self.send_header("Content-Length", str(os.fstat(f.fileno()).st_size))
            self.end_headers()
            self._remaining = None
            return f
        rng = self.headers.get("Range") if self.ranges else None
        m = RANGE_RE.match(rng.strip()) if rng else None
        path = self.translate_path(self.path)
        if not m or os.path.isdir(path) or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        a, b = m.groups()
        if a == "" and b == "":
            return super().send_head()
        if a == "":
            start, end = max(0, size - int(b)), size - 1
        else:
            start, end = int(a), min(int(b) if b else size - 1, size - 1)
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        n = getattr(self, "_remaining", None)
        if n is None:
            return super().copyfile(source, outputfile)
        self._remaining = None
        while n > 0:
            buf = source.read(min(65536, n))
            if not buf:
                break
            outputfile.write(buf)
            n -= len(buf)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--port", type=int, default=8731)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--no-range", action="store_true")
    ap.add_argument("--no-br", action="store_true", help="INSTR-3: serve .br objects without Content-Encoding (fallback test)")
    a = ap.parse_args(argv)
    RangeHandler.ranges = not a.no_range
    RangeHandler.br = not a.no_br
    handler = functools.partial(RangeHandler, directory=a.dir)
    with http.server.ThreadingHTTPServer((a.bind, a.port), handler) as srv:
        srv.serve_forever()


if __name__ == "__main__":
    main()
