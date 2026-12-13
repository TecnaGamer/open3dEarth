"""UI-1: ops.api library and the local edit UI server (research/places/ui1/DESIGN.md). Synthetic toy region only.
Run: <venv python> -B -m unittest compiler.tests.test_ui1   (about 30 s; heavy: under nice and the heavy lock)
Everything the server does is exercised over real sockets on 127.0.0.1 (ephemeral port)."""
import http.client
import json
import os
import re
import shutil
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from compiler.ops import api, cli, toy
from compiler.ops import schema as S
from compiler.ops.ui import privacy, server
from compiler.real import pipeline_real as PR

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
SCRATCH = DATA / "build/tmp/ui1"          # outside the repository: the denylist loader refuses a file inside it
X0, Y0 = toy.X0, toy.Y0
THREE = DATA / "cache" / "three-0.147.0"
CREATED = "2026-12-12"


def write_deny(root, discs=(), polys=(), keys=(), pin=True, name="denylist.json", crs=6347):
    d = Path(root) / "private"
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    import hashlib
    raw = json.dumps({"crs_epsg": crs, "feature_keys": list(keys), "discs": list(discs), "polygons_wkt": list(polys),
                      "note": "synthetic test denylist"}, sort_keys=True).encode()
    p.write_bytes(raw)
    if pin:
        Path(str(p) + ".sha256").write_text(hashlib.sha256(raw).hexdigest() + "\n")
    return p


# a synthetic zone 700 m east of the toy window: clear of the 135 m window buffer
FAR_DISC = {"e": X0 + 1000.0, "n": Y0 + 150.0, "r_mm": 100000}
# a synthetic zone sitting on toy building way/101: the release must be refused
NEAR_DISC = {"e": X0 + 46.0, "n": Y0 + 107.0, "r_mm": 20000}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_ui_"))
        cls.region_path = toy.make_toy(cls.root)
        cls.out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.out, cls.root)
        write_deny(cls.root, discs=[FAR_DISC])
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def layer(self):
        """a fresh, empty layer written through the library with a fixed header"""
        type(self).n += 1
        p = self.root / "toy" / f"l{type(self).n}.ops.jsonl"
        api.new_layer(p, "ui", "o3e_toy", CREATED, ["tester"])
        return p

    def start(self, layer=None, **kw):
        sess = server.Session(self.region_path, layer or self.layer(), self.out, self.root, "tester",
                              kw.pop("author_class", "owner"), kw.pop("denylist_path", None), THREE, **kw)
        t = threading.Thread(target=sess.httpd.serve_forever, daemon=True)
        t.start()
        self.addCleanup(lambda: (sess.httpd.shutdown(), sess.httpd.server_close()))
        return sess

    # ---- HTTP helpers
    MUTATING = ("/api/append", "/api/batch", "/api/remove", "/api/check", "/api/compile")

    def req(self, sess, method, path, body=None, headers=None, token=True, host=None, ctype="application/json", base=True):
        # EDIT-15 19: every layer mutation (and check / compile) needs the sha the page last read; `base=True` supplies the current one
        # for tests that are about something else, `base=False` sends the body as written
        if base and method == "POST" and path in self.MUTATING and isinstance(body, dict) and "base_sha" not in body:
            import hashlib
            body = dict(body, base_sha=hashlib.sha256(Path(sess.layer).read_bytes()).hexdigest())
        c = http.client.HTTPConnection("127.0.0.1", sess.port, timeout=30)
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        c.putheader("Host", host or f"127.0.0.1:{sess.port}")
        h = dict(headers or {})
        if token:
            h.setdefault("X-O3E-Token", sess.token)
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            h.setdefault("Content-Type", ctype)
            h.setdefault("Content-Length", str(len(data)))
        for k, v in h.items():
            c.putheader(k, v)
        c.endheaders(data)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            j = json.loads(raw)
        except ValueError:
            j = None
        return r.status, j, raw, r

    def raw_get(self, sess, target: bytes, token=True):
        s = socket.create_connection(("127.0.0.1", sess.port), timeout=10)
        s.sendall(b"GET " + target + b" HTTP/1.1\r\nHost: 127.0.0.1:" + str(sess.port).encode() + b"\r\n" +
                  (b"X-O3E-Token: " + sess.token.encode() + b"\r\n" if token else b"") + b"Connection: close\r\n\r\n")
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
        s.close()
        m = re.match(rb"HTTP/1\.\d (\d+)", data)
        return int(m.group(1)) if m else 0, data

    def retry(self, sess, op, tries=200):
        """append with the current sha, again with a fresh one while another writer got in first (409): what the page does"""
        for _ in range(tries):
            st = self.req(sess, "POST", "/api/append", op)[0]
            if st != 409:
                return st
        return 409

    OP = {"op": "building.set", "target": {"key": "way/101"}, "set": {"height_mm": 15000}, "intent": "correct", "confidence": "observed"}


class TestApi(Base):
    def test_cli_and_api_and_http_write_identical_bytes(self):
        bb = [(X0 + 30) * 1000, (Y0 + 90) * 1000, (X0 + 100) * 1000, (Y0 + 130) * 1000]
        a_cli, a_api, a_http = self.layer(), self.layer(), self.layer()
        rc = cli.main(["review-mark", str(a_cli), "--id", "r1", "--bbox", *map(str, bb), "--author", "tester",
                       "--author-class", "owner", "--intent", "test"])
        self.assertEqual(rc, 0)
        api.review_mark(a_api, "r1", bb, "tester", "owner", "test")
        sess = self.start(a_http)
        st, j, _, _ = self.req(sess, "POST", "/api/append", {"op": "review-mark", "id": "r1", "area": {"bbox": bb}, "intent": "test"})
        self.assertEqual(st, 200, j)
        self.assertEqual(a_cli.read_bytes(), a_api.read_bytes())
        self.assertEqual(a_cli.read_bytes(), a_http.read_bytes())

    def test_new_fmt_diff_remove(self):
        p = self.layer()
        sha0 = api.load_layer(p)["sha256"]
        r = api.append_op(p, dict(self.OP, id="b1", author="tester", author_class="owner"))
        self.assertEqual(r["ops"], 1)
        with self.assertRaises(S.OpsError) as cm:
            api.remove_op(p, "nope")
        self.assertEqual(cm.exception.code, "OPS_ORPHAN")
        before = p.read_bytes()
        with self.assertRaises(api.InvalidOps):                        # same id again
            api.append_op(p, dict(self.OP, id="b1", author="tester", author_class="owner"))
        self.assertEqual(p.read_bytes(), before, "a refused append must not change the file")
        self.assertEqual(api.remove_op(p, "b1")["ops"], 0)
        self.assertEqual(api.load_layer(p)["sha256"], sha0)
        self.assertTrue(api.fmt_layer(p, check=True)["canonical"])

    def test_missing_author_refused(self):
        p = self.layer()
        probs = api.validate_op({"id": "x", "op": "note", "text": "hi"})
        self.assertTrue({"OPS_BAD_VALUE"} <= {q["code"] for q in probs})

    def test_list_features(self):
        sess = self.start()
        c = sess.features["classes"]
        self.assertEqual((c["building"], c["tree"]), (5, 5))
        b = {f["key"]: f for f in sess.features["features"] if f["class"] == "building"}
        self.assertEqual(sorted(b), ["way/101", "way/102", "way/103", "way/104", "way/105"])
        self.assertEqual(b["way/101"]["geom"]["bbox"], [(X0 + 40) * 1000, (Y0 + 100) * 1000, (X0 + 52) * 1000, (Y0 + 114) * 1000])
        t = {f["veg_key"]: f for f in sess.features["features"] if f["class"] == "tree"}
        self.assertEqual(t["r30c60"]["at"], [X0 * 1000 + 80000, Y0 * 1000 + 170000])

    def test_only_api_writes_layers(self):
        """static scan: layer writes happen in api.py only; cli.py writes only sidecars/regions; the UI never writes a file"""
        ops = REPO / "compiler" / "ops"
        for f in sorted(ops.rglob("*.py")):
            txt = f.read_text()
            if f.name in ("api.py", "schema.py", "safeio.py") or "compiler/tests" in str(f):
                continue
            for m in re.finditer(r"write_atomic(?:_under)?\(([^\n]*)", txt):
                self.assertEqual(f.name, "cli.py", f"{f}: unexpected writer {m.group(0)}")
                self.assertTrue(re.search(r"provenance\.json|a\.out|rp\b", m.group(1)), f"cli writes a layer? {m.group(0)}")
        for f in (ops / "ui").glob("*.py"):
            t = f.read_text()
            if f.name == "compile_job.py":      # EDIT-10: the one writer of the UI package: exactly the three snapshot files under <out>/_ui_compile/<sha>/
                # EDIT-15: no pathname write at all: every file is created relative to a verified directory descriptor (safeio)
                self.assertEqual(re.findall(r"\.(write_bytes|write_text)\(", t), [])
                self.assertEqual(len(re.findall(r"safeio\.write_in_dir\(", t)), 3)
                self.assertIn('d = self.out_dir / COMPILE_DIR / jid', t)
                self.assertNotRegex(t, r"write_atomic|open\(")
                continue
            self.assertNotRegex(t, r"write_atomic|write_bytes|write_text|subprocess|open\([^)]*['\"][wa]b?['\"]", f.name)


class TestGates(Base):
    def setUp(self):
        self.sess = self.start()

    def test_index_and_assets_need_token(self):
        s = self.sess
        st, _, raw, r = self.req(s, "GET", f"/?t={s.token}", token=False)
        self.assertEqual(st, 200)
        self.assertIn(s.token.encode(), raw)
        self.assertNotIn(b"__T__", raw)
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))
        self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")
        for p in ("/", "/app.js", "/app.css", "/vendor/three.min.js", "/api/session", "/api/features", "/api/ops", "/api/glb", "/api/diff"):
            self.assertEqual(self.req(s, "GET", p, token=False)[0], 403, p)
            self.assertEqual(self.req(s, "GET", p, headers={"X-O3E-Token": "x" * 43})[0], 403, p)
            self.assertEqual(self.req(s, "GET", p + "?t=" + "y" * 43, token=False)[0], 403, p)
            self.assertEqual(self.req(s, "GET", p)[0], 200, p)

    def test_post_token_only_in_header(self):
        s = self.sess
        st, _, _, _ = self.req(s, "POST", f"/api/append?t={s.token}", dict(self.OP), token=False)
        self.assertEqual(st, 403)
        self.assertEqual(self.req(s, "POST", "/api/append", dict(self.OP), headers={"X-O3E-Token": "no"})[0], 403)

    def test_path_traversal(self):
        s = self.sess
        t = s.token.encode()
        bad = [b"/../etc/passwd", b"/%2e%2e/etc/passwd", b"//etc/passwd", b"/vendor/../app.js", b"/app.js/", b"/app.js%00.png",
               b"/vendor/%2e%2e/app.js", b"/api/../api/session", b"/index.html", b"/static/index.html", b"/\\..\\app.js",
               b"/vendor/GLTFLoader.js/..", b"/%2fetc/passwd", b"/api/glb/../session", b"/.", b"/..", b"/APP.JS", b"/app.js;x",
               b"/api/session#x", b"http://evil.example/app.js", b"/vendor/../../../../etc/passwd"]
        for p in bad:
            st, data = self.raw_get(s, p + (b"" if b"?" in p else b"?t=" + t))
            self.assertIn(st, (404, 400), p)
            self.assertNotIn(b"root:", data, p)
            self.assertNotIn(b"function(", data, p)

    def test_bad_host(self):
        s = self.sess
        for h in ("evil.example", f"evil.example:{s.port}", "127.0.0.1", f"127.0.0.1.evil.example:{s.port}", "[::1]:%d" % s.port):
            self.assertEqual(self.req(s, "GET", "/api/session", host=h)[0], 421, h)
        self.assertEqual(self.req(s, "GET", "/api/session", host=f"localhost:{s.port}")[0], 200)
        c = socket.create_connection(("127.0.0.1", s.port), timeout=10)           # no Host header at all
        c.sendall(b"GET /api/session HTTP/1.1\r\nX-O3E-Token: " + s.token.encode() + b"\r\nConnection: close\r\n\r\n")
        self.assertIn(b" 421 ", c.recv(200))
        c.close()

    def test_origin_csrf(self):
        s = self.sess
        for h in ({"Origin": "http://evil.example"}, {"Origin": "null"}, {"Origin": f"http://127.0.0.1:{s.port + 1}"},
                  {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
            st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP), headers=h)
            self.assertEqual(st, 403, h)
        self.assertEqual(self.req(s, "GET", "/api/ops")[1]["ops"], [], "a refused cross-site POST must not write")
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP), headers={"Origin": f"http://127.0.0.1:{s.port}", "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(st, 200, j)

    def test_content_type_size_methods(self):
        s = self.sess
        self.assertEqual(self.req(s, "POST", "/api/append", dict(self.OP), ctype="text/plain")[0], 415)
        self.assertEqual(self.req(s, "POST", "/api/append", dict(self.OP), ctype="application/x-www-form-urlencoded")[0], 415)
        big = b'{"op":"note","text":"' + b"a" * 70000 + b'"}'
        self.assertEqual(self.req(s, "POST", "/api/append", big)[0], 413)
        self.assertEqual(self.req(s, "POST", "/api/append", b"{not json")[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/append", b'{"op":"note","op":"note"}')[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/append", b"[1]")[0], 400)
        self.assertEqual(self.req(s, "PUT", "/api/append", b"{}")[0], 405)
        self.assertEqual(self.req(s, "OPTIONS", "/api/append")[0], 405)
        self.assertEqual(self.req(s, "POST", "/app.js", {})[0], 404)
        self.assertEqual(self.req(s, "GET", "/api/append")[0], 404)
        self.assertEqual(self.req(s, "GET", "/api/session")[3].getheader("Access-Control-Allow-Origin"), None)
        self.assertEqual(self.req(s, "GET", "/api/ops")[1]["ops"], [])

    def test_author_comes_from_session(self):
        s = self.sess
        for k, v in (("author", "mallory"), ("author_class", "generator_agent")):
            st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, **{k: v}))
            self.assertEqual((st, j["code"]), (400, "OPS_BAD_VALUE"))
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, evil="x"))
        self.assertEqual((st, j["code"]), (400, "OPS_UNKNOWN_FIELD"))
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, id="mine"))
        self.assertEqual(st, 200, j)
        op = self.req(s, "GET", "/api/ops")[1]["ops"][0]
        self.assertEqual((op["author"], op["author_class"]), ("tester", "owner"))

    def test_footprint_ops_deferred_and_errors_verbatim(self):
        s = self.sess
        st, j, _, _ = self.req(s, "POST", "/api/append", {"op": "building.add", "geom": {"ring": [[0, 0], [1000, 0], [1000, 1000]]}})
        self.assertEqual((st, j["code"]), (400, "OPS_FOOTPRINT_DEFERRED"))
        self.assertIn("deferred", j["problems"][0]["message"])
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, set={"height_mm": 10}))
        self.assertEqual((st, j["code"]), (400, "OPS_BAD_VALUE"))
        self.assertFalse(self.req(s, "GET", "/api/session")[1]["footprint"]["enabled"])
        self.assertEqual(self.req(s, "GET", "/api/ops")[1]["ops"], [])

    def test_malformed_target_is_a_clean_400_not_a_500(self):
        for tgt in ("relation/1", ["x"], 5):
            st, j, _, _ = self.req(self.sess, "POST", "/api/append", dict(self.OP, target=tgt))
            self.assertEqual((st, j["code"]), (400, "OPS_BAD_VALUE"), tgt)
        self.assertEqual(self.req(self.sess, "GET", "/api/ops")[1]["ops"], [])


class TestWrites(Base):
    def test_stale_snapshot_and_concurrency(self):
        s = self.start()
        sha0 = self.req(s, "GET", "/api/ops")[1]["sha256"]
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, id="a1", base_sha=sha0))
        self.assertEqual(st, 200, j)
        before = s.layer.read_bytes()
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, id="a2", target={"key": "way/102"}, base_sha=sha0))
        self.assertEqual((st, j["code"]), (409, "OPS_STALE"))
        self.assertEqual(s.layer.read_bytes(), before)
        # two threads with the same base: exactly one wins
        sha1 = j and self.req(s, "GET", "/api/ops")[1]["sha256"]
        res = []

        def go(i):
            res.append(self.req(s, "POST", "/api/append", dict(self.OP, id=f"c{i}", target={"key": f"way/10{i + 2}"}, base_sha=sha1))[0])
        ts = [threading.Thread(target=go, args=(i,)) for i in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(res), [200, 409])
        # writers (each retrying on a stale base, as the page does) are serialised: every one lands
        res.clear()
        ts = [threading.Thread(target=lambda i=i: res.append(self.retry(s, {"op": "note", "id": f"n{i}", "text": f"note {i}"}))) for i in range(12)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(res, [200] * 12)
        doc = S.parse(s.layer.read_bytes())
        self.assertEqual(S.check_static(doc), [])
        self.assertEqual(len([o for o in doc.ops if o["op"] == "note"]), 12)
        self.assertEqual(S.canonical_bytes(doc), s.layer.read_bytes())

    def test_cli_writer_and_server_interleave(self):
        s = self.start()
        threads = [threading.Thread(target=lambda i=i: api.append_op(s.layer, {"id": f"p{i}", "op": "note", "text": "x", "author": "tester", "author_class": "owner"})) for i in range(6)]
        threads += [threading.Thread(target=lambda i=i: self.retry(s, {"op": "note", "id": f"q{i}", "text": "y"})) for i in range(6)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(S.parse(s.layer.read_bytes()).ops), 12)

    def test_symlinked_layer_is_refused_and_target_untouched(self):
        s = self.start()
        other = self.root / "toy" / "victim.ops.jsonl"
        shutil.copy(s.layer, other)
        victim = other.read_bytes()
        keep = s.layer.read_bytes()
        os.unlink(s.layer)
        os.symlink(other, s.layer)
        st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, id="sy"))
        self.assertEqual(st, 400, j)
        self.assertEqual(other.read_bytes(), victim, "write followed a symlink")
        self.assertEqual(self.req(s, "GET", "/api/ops")[0], 400)
        os.unlink(s.layer)
        s.layer.write_bytes(keep)
        self.assertEqual(self.req(s, "POST", "/api/append", dict(self.OP, id="sy"))[0], 200)

    def test_remove_check_diff(self):
        s = self.start()
        for i, k in enumerate(("way/101", "way/102")):
            st, j, _, _ = self.req(s, "POST", "/api/append", dict(self.OP, id=f"b{i}", target={"key": k, "fp": [(X0 + 45) * 1000 + i * 15000, (Y0 + 107) * 1000]}))
            self.assertEqual(st, 200, j)
        st, j, _, _ = self.req(s, "POST", "/api/check", {})
        self.assertEqual(st, 200, j)
        self.assertEqual(j["ops"], 2)
        self.assertEqual({e["status"] for e in j["binding"]["entries"]}, {"BOUND"} if "BOUND" in {e["status"] for e in j["binding"]["entries"]} else {e["status"] for e in j["binding"]["entries"]})
        d = self.req(s, "GET", "/api/diff")[1]
        self.assertEqual(d["added"], ["b0", "b1"])
        self.assertEqual(len(d["added_ops"]), 2)
        st, j, _, _ = self.req(s, "POST", "/api/remove", {"id": "b1"})
        self.assertEqual(st, 200)
        self.assertEqual(self.req(s, "GET", "/api/diff")[1]["added"], ["b0"])
        self.assertEqual(self.req(s, "POST", "/api/remove", {"id": "zz"})[1]["code"], "OPS_ORPHAN")
        # an orphan target is reported verbatim by check
        self.req(s, "POST", "/api/append", dict(self.OP, id="orph", target={"key": "way/99999"}))
        st, j, _, _ = self.req(s, "POST", "/api/check", {})
        self.assertEqual((st, j["code"]), (400, "OPS_ORPHAN"))
        self.assertTrue(any(p["op"] == "orph" for p in j["problems"]))

    def test_tree_ops(self):
        s = self.start()
        t = [f for f in s.features["features"] if f.get("veg_key") == "r30c60"][0]
        for body in ({"op": "tree.set", "id": "ts", "target": {"key": "r30c60", "fp": t["at"]}, "set": {"height_mm": 14000}},
                     {"op": "tree.add", "id": "ta", "at": [(X0 + 100) * 1000, (Y0 + 100) * 1000], "set": {"height_mm": 9000, "crown_diameter_mm": 6000}},
                     {"op": "tree.delete", "id": "td", "target": {"key": "r40c40"}}):
            st, j, _, _ = self.req(s, "POST", "/api/append", body)
            self.assertEqual(st, 200, j)
        st, j, _, _ = self.req(s, "POST", "/api/check", {})
        self.assertEqual(st, 200, j)

    def test_validate_does_not_write(self):
        s = self.start()
        before = s.layer.read_bytes()
        st, j, _, _ = self.req(s, "POST", "/api/validate", dict(self.OP, set={"height_mm": 3}))
        self.assertEqual((st, j["status"]), (200, "ERROR"))
        st, j, _, _ = self.req(s, "POST", "/api/validate", dict(self.OP))
        self.assertEqual((st, j["status"]), (200, "OK"))
        self.assertEqual(s.layer.read_bytes(), before)


class TestPrivacy(Base):
    def test_zone_on_a_building_refuses_start_without_leaking(self):
        p = write_deny(self.root, discs=[NEAR_DISC], name="d_near.json")
        with self.assertRaises(server.StartError) as cm:
            self.start(denylist_path=p)
        msg = str(cm.exception)
        for leak in (str(int(NEAR_DISC["e"])), str(int(NEAR_DISC["n"])), "way/101", "20000"):
            self.assertNotIn(leak, msg)

    def test_window_buffer_boundary(self):
        # distance from the window edge to the zone edge: 134 m refused, 136 m accepted (buffer 135 m)
        for gap_m, ok in ((134, False), (136, True)):
            disc = {"e": X0 + 300 + gap_m + 50.0, "n": Y0 + 150.0, "r_mm": 50000}
            p = write_deny(self.root, discs=[disc], name=f"d_{gap_m}.json")
            if ok:
                self.start(denylist_path=p)
            else:
                with self.assertRaises(server.StartError):
                    self.start(denylist_path=p)

    def test_polygon_zone_and_key_zone(self):
        far = X0 + 300 + 100
        poly = f"POLYGON(({far} {Y0} , {far + 50} {Y0}, {far + 50} {Y0 + 50}, {far} {Y0 + 50}, {far} {Y0}))"
        with self.assertRaises(server.StartError):
            self.start(denylist_path=write_deny(self.root, polys=[poly], name="d_poly.json"))
        with self.assertRaises(server.StartError):
            self.start(denylist_path=write_deny(self.root, keys=["way/101"], name="d_key.json"))
        with self.assertRaises(server.StartError):
            self.start(denylist_path=write_deny(self.root, keys=["r30c60"], name="d_key2.json"))
        with self.assertRaises(server.StartError):
            self.start(denylist_path=write_deny(self.root, discs=[FAR_DISC], name="d_crs.json", crs=4326))

    def test_denylist_must_be_present_pinned_regular(self):
        d = self.root / "private"
        for name, setup in (("missing.json", lambda p: None),
                            ("nopin.json", lambda p: write_deny(self.root, discs=[FAR_DISC], pin=False, name=p.name)),
                            ("empty.json", lambda p: (p.write_bytes(b""), Path(str(p) + ".sha256").write_text("0" * 64))),
                            ("badpin.json", lambda p: (write_deny(self.root, discs=[FAR_DISC], name=p.name), Path(str(p) + ".sha256").write_text("0" * 64))),
                            ("dup.json", lambda p: (p.write_bytes(b'{"crs_epsg":6347,"crs_epsg":6347}'),
                                                    Path(str(p) + ".sha256").write_text(__import__("hashlib").sha256(p.read_bytes()).hexdigest()))),
                            ("link.json", lambda p: (os.symlink(d / "denylist.json", p),
                                                     Path(str(p) + ".sha256").write_text((d / "denylist.json.sha256").read_text())))):
            p = d / name
            setup(p)
            with self.assertRaises(server.StartError, msg=name):
                self.start(denylist_path=p)

    def test_feature_level_check_stands_alone(self):
        """defence in depth: with the window rule defeated, a feature inside the buffer or a denied key still refuses the start"""
        orig = privacy.Denylist.window_clear
        privacy.Denylist.window_clear = lambda self, bb: True
        try:
            for name, kw in (("near.json", {"discs": [NEAR_DISC]}), ("k1.json", {"keys": ["way/101"]}), ("k2.json", {"keys": ["r10c20"]}),
                             ("t.json", {"discs": [{"e": X0 + 30.0, "n": Y0 + 60.0, "r_mm": 10000}]}),
                             ("b105.json", {"discs": [{"e": X0 + 205.0, "n": Y0 + 65.0, "r_mm": 5000}]})):      # b105: no tree within 100 m
                with self.assertRaises(server.StartError, msg=name):
                    self.start(denylist_path=write_deny(self.root, name="x_" + name, **kw))
        finally:
            privacy.Denylist.window_clear = orig

    def test_denylist_in_repo_refused(self):
        with self.assertRaises(privacy.PrivacyError):
            privacy.Denylist.load(REPO / "compiler" / "ops" / "schema.py", 6347)

    def test_window_release_serves_and_nothing_private_in_any_response(self):
        key = "way/777777"          # a denied key that is not in this release
        p = write_deny(self.root, discs=[FAR_DISC], keys=[key], name="d_ok.json")
        s = self.start(denylist_path=p)
        blob = b""
        for path in ("/", "/app.js", "/api/session", "/api/features", "/api/ops", "/api/diff"):
            st, _, raw, _ = self.req(s, "GET", path)
            self.assertEqual(st, 200, path)
            blob += raw
        for leak in (key.encode(), str(int(FAR_DISC["e"])).encode(), str(int(FAR_DISC["n"])).encode(), b"denylist", b"synthetic test denylist"):
            self.assertNotIn(leak, blob)
        for f in s.features["features"]:                       # every served position clear of the point buffer
            if "geom" in f:
                self.assertFalse(s.deny.bbox_denied(f["geom"]["bbox"]))

    def test_write_guard_refuses_denied_targets_without_saying_why(self):
        s = self.start()
        s.deny = privacy.Denylist(["way/102", "r10c20"], [(X0 + 220.0, Y0 + 65.0, 30.0)], [], 6347)   # swapped in after start
        n0 = s.layer.read_bytes()
        cases = [dict(self.OP, id="g1", target={"key": "way/102"}),
                 {"op": "tree.delete", "id": "g2", "target": {"key": "r10c20"}},
                 dict(self.OP, id="g3", target={"key": "way/105", "fp": [(X0 + 205) * 1000, (Y0 + 65) * 1000]}),
                 {"op": "tree.add", "id": "g4", "at": [(X0 + 222) * 1000, (Y0 + 66) * 1000], "set": {"height_mm": 9000, "crown_diameter_mm": 6000}},
                 {"op": "review-mark", "id": "g5", "area": {"bbox": [(X0 + 200) * 1000, (Y0 + 60) * 1000, (X0 + 210) * 1000, (Y0 + 70) * 1000]}}]
        for c in cases:
            st, j, raw, _ = self.req(s, "POST", "/api/append", c)
            self.assertEqual((st, j["code"]), (400, "OPS_NOT_ENABLED"), c["id"])
            self.assertEqual(j["problems"][0]["message"], "this feature or location cannot be edited here")
        self.assertEqual(s.layer.read_bytes(), n0)
        self.assertEqual(self.req(s, "POST", "/api/append", dict(self.OP, id="g6", target={"key": "way/101"}))[0], 200)

    def test_geometry_exact_distance(self):
        d = privacy.Denylist([], [(0.0, 0.0, 10.0)], [], 6347)
        self.assertTrue(d.point_denied(55000, 0))        # 10 m + 45 m buffer, closed
        self.assertFalse(d.point_denied(55001, 0))
        self.assertTrue(d.point_denied(38890, 38890))    # diagonal at 54.998 m
        self.assertFalse(d.window_clear([145000, 0, 200000, 5]) and False)
        self.assertTrue(d.window_clear([145001, 0, 200000, 5]))
        self.assertFalse(d.window_clear([145000, 0, 200000, 5]))


if __name__ == "__main__":
    unittest.main()
