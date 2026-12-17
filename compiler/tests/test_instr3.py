"""INSTR-3: facades from instruction objects in the browser site (research/places/instr3/DESIGN_NOTES.md).

Fail-first: a tampered brotli object, a tampered payload, a swapped object, an orphan object, an unknown critical chunk
and a denylisted text are refused by the scanner (and the browser container reader refuses tampered bytes and a wrong
root); a facade record that no longer expands to the generator's facade, a truth dump of another level and facade
triangles from another writer are refused by the build; a coarser quantum (positions or uvs over the budget) is refused;
missing logo/credits still refuse the site. Plus: quantiser exactness on synthetic meshes, serve.py Content-Encoding,
the real Fells site (determinism, scan) and flags-off identity with the WEB-5 site.

Synthetic tests need node (>= 22). Real-data tests need <data>/instr3/truth (compiler/instr/facade_dump.py, run_dump.sh),
<data>/web5/build_look, the cv9 release and <data>/instr3/site; they are skipped when absent.
Run: <data>/envs/py/bin/python -I -B -m unittest compiler.tests.test_instr3   (from the repo root, with sys.path set)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

import numpy as np

from compiler.instr import container as K, records as R
from compiler.ops.ui.privacy import Denylist

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
TRUTH = DATA / "instr3" / "truth"
LEVEL = DATA / "web5" / "build_look"
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
SITE = Path(os.environ.get("O3E_INSTR_SITE_ROOT") or DATA) / "instr3" / "site_r24c2"
WEB5_BUILD = "0f8838ac77c1fd03"
NODE = shutil.which("node")
HAVE_REAL = TRUTH.is_dir() and LEVEL.is_dir() and REL.is_dir()
HAVE_SITE = (SITE / "tiles" / "fellspoint" / "latest.json").is_file()


def _node(*args):
    return subprocess.run([NODE, "--max-old-space-size=8000", *map(str, args)], capture_output=True, text=True, timeout=1800)


def _site_base(site):
    b = json.loads((Path(site) / "tiles/fellspoint/latest.json").read_text())["build"]
    return Path(site) / "tiles/fellspoint" / b


# ---- quantiser (synthetic, node) -------------------------------------------------------------------------------------
@unittest.skipUnless(NODE, "node not found")
class Quantiser(unittest.TestCase):
    SCRIPT = r"""
import { quantise, checkBudget, fromHalf, toHalf } from "%s/facade_quant.mjs";
const opt = JSON.parse(process.argv[2]);
// a 140 m wide 'tile' of quads with long walls (uv span up to 40 repeats) and small atlas quads, duplicate vertices
let seed = 7; const rnd = () => (seed = (seed * 16807) %% 2147483647) / 2147483647;
const P = [], N = [], U = [], I = [];
for (let q = 0; q < 400; q++) {
  const x = rnd() * 140 - 6, y = rnd() * 30, z = -rnd() * 140, w = q %% 5 === 0 ? 40 * rnd() : rnd(), h = rnd() * 3;
  const u0 = q %% 3 === 0 ? 1000 * rnd() : rnd(), nx = rnd() - 0.5, nz = rnd() - 0.5, l = Math.hypot(nx, nz);
  const b = P.length / 3;
  for (const [a, c] of [[0, 0], [1, 0], [1, 1], [0, 1]]) { P.push(x + a * w, y + c * h, z); N.push(nx / l, 0, nz / l); U.push(u0 + a * w / 2, c * h / 2); }
  I.push(b, b + 1, b + 2, b, b + 2, b + 3);
  if (q %% 7 === 0) { P.push(x, y, z); N.push(nx / l, 0, nz / l); U.push(u0, 0); I.push(b, b + 1, P.length / 3 - 1); }   // exact duplicate vertex
}
const m = { material: "m", position: Float32Array.from(P), normal: Float32Array.from(N), uv: Float32Array.from(U), index: Uint32Array.from(I) };
const r = quantise([m], opt);
// dequantise: same triangle count, same total area and same first moment of area (every triangle kept, none moved)
const mom = (get, n) => { let A = 0, M = [0, 0, 0]; for (let k = 0; k < n; k += 3) { const a = get(k), b = get(k + 1), c = get(k + 2);
  const u = [0, 1, 2].map((i) => b[i] - a[i]), v = [0, 1, 2].map((i) => c[i] - a[i]);
  const ar = 0.5 * Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]); A += ar;
  for (let i = 0; i < 3; i++) M[i] += ar * (a[i] + b[i] + c[i]) / 3; } return [A, M]; };
const [A0, M0] = mom((k) => [0, 1, 2].map((a) => P[3 * I[k] + a]), I.length);
let A1 = 0, M1 = [0, 0, 0], T1 = 0;
for (const q of r.meshes) { const [a, m] = mom((k) => [0, 1, 2].map((x) => q.pos[4 * q.index[k] + x] * q.step + q.lo[x]), q.index.length);
  A1 += a; for (let i = 0; i < 3; i++) M1[i] += m[i]; T1 += q.index.length / 3; }
const left = (T1 === I.length / 3 && Math.abs(A1 - A0) < 1e-4 * A0 && [0, 1, 2].every((i) => Math.abs(M1[i] - M0[i]) < 1e-4 * A0 * 150)) ? 0 : 1;
console.log(JSON.stringify({ totals: r.totals, over: checkBudget(r.totals), left, half_ok: fromHalf(toHalf(0.333251953125)) === 0.333251953125 }));
"""

    def run_q(self, opt):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "q.mjs"
            p.write_text(self.SCRIPT % JS.as_posix())
            r = _node(p, json.dumps(opt))
        self.assertEqual(r.returncode, 0, r.stderr[-500:] + r.stdout[-300:])
        return json.loads(r.stdout)

    def test_within_budget_same_triangles(self):
        d = self.run_q({})
        t = d["totals"]
        self.assertEqual(d["over"], [])
        self.assertEqual(d["left"], 0)                       # every input triangle once in the output, none extra
        self.assertEqual(t["triangles"], 400 * 2 + len(range(0, 400, 7)))
        self.assertLess(t["vertices"], t["vertices_in"])     # the exact duplicates were welded
        self.assertGreater(t["uv_f32_meshes"], 0)            # long-span components keep Float32 uvs (budget)
        self.assertLess(t["bytes"], 0.75 * t["bytes_f32"])
        self.assertTrue(d["half_ok"])

    def test_fail_first_coarse_position_quantum(self):
        d = self.run_q({"stepScale": 4})
        self.assertTrue(any("position" in o for o in d["over"]), d["over"])

    def test_fail_first_half_uvs_over_budget(self):
        d = self.run_q({"uvHalfForce": True})
        self.assertTrue(any("uv error" in o for o in d["over"]), d["over"])


# ---- serve.py ---------------------------------------------------------------------------------------------------------
class Serve(unittest.TestCase):
    def _get(self, extra):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "a.o3i.br").write_bytes(b"\x1b\x03\x00")
            (Path(td) / "b.json").write_text("{}")
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
            s.close()
            p = subprocess.Popen([sys.executable, "-I", "-B", str(REPO / "compiler/web/serve.py"), "--dir", td, "--port",
                                  str(port)] + extra, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(50):
                    try:
                        req = urllib.request.Request(f"http://127.0.0.1:{port}/a.o3i.br", headers={"Accept-Encoding": "identity"})
                        with urllib.request.urlopen(req, timeout=2) as r:
                            h1, body = dict(r.headers), r.read()
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/b.json", timeout=2) as r:
                            h2 = dict(r.headers)
                        return h1, body, h2
                    except OSError:
                        time.sleep(0.1)
                self.fail("server did not start")
            finally:
                p.kill()
                p.wait()

    def test_br_objects_carry_the_encoding(self):
        h1, body, h2 = self._get([])
        self.assertEqual(h1.get("Content-Encoding"), "br")
        self.assertEqual(h1.get("Content-Type"), "application/octet-stream")
        self.assertEqual(body, b"\x1b\x03\x00")                 # stored bytes, unchanged
        self.assertNotIn("Content-Encoding", h2)

    def test_no_br_switch(self):
        h1, _, _ = self._get(["--no-br"])
        self.assertNotIn("Content-Encoding", h1)


# ---- the scanner and the browser container reader on the published objects (real site, copied) -----------------------
@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr3/site")
class ScanObjects(unittest.TestCase):
    def setUp(self):
        from compiler.web import scan
        self.scan = scan
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr3_"))
        src = _site_base(SITE)
        self.base = self.td / "tiles/fellspoint" / src.name
        shutil.copytree(src / "f", self.base / "f")
        # Preserve the frozen objects and table pin, stage the current reader.
        from compiler.web import facades
        facades.site_files(self.td)
        self.index = json.loads((src / "index.json").read_text())

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def check(self, deny=None, index=None):
        return self.scan.scan_facades(self.td, self.base, index or self.index, None, deny)

    def node_of(self):
        return next(n for n in self.index["nodes"] if "fac" in n and n["fac"]["bytes"] > 20000)

    def raw(self, n):
        from compiler.web import facades as FC
        out = self.td / "x.o3i"
        FC.brotli([(self.base / n["fac"]["file"], out)], "decompress")
        return out.read_bytes()

    def put(self, n, raw):
        from compiler.web import facades as FC
        p = self.td / "y.o3i"
        p.write_bytes(raw)
        FC.brotli([(p, self.base / n["fac"]["file"])], "compress")

    def test_clean(self):
        self.assertEqual(self.check(), sum(1 for n in self.index["nodes"] if "fac" in n))

    def test_format1_worker(self):
        n = self.node_of()["fac"]
        (self.td / "object").write_bytes(self.raw({"fac": n}))
        js = self.td / "worker.mjs"
        js.write_text("""
import assert from "node:assert/strict";
import {readFileSync as read} from "node:fs";
const [root,origin,pin]=process.argv.slice(2);
let last;
globalThis.self={postMessage:(m,tr)=>{last=structuredClone(m,{transfer:tr});}};
globalThis.fetch=async url=>new Response(read(url));
await import("./instr/facade_worker.mjs");
const send=async data=>{await self.onmessage({data});return last;};
const tablesUrl=new URL("./instr/facade_tables.json",import.meta.url);
assert.equal((await send({type:"init",tablesUrl,tablesSha256:pin})).type,"ready");
const buf=Uint8Array.from(read(new URL("./object",import.meta.url))).buffer;
let triangles;
for(const [quant,half] of [[false,true],[true,false],[true,true]]){
  const tile=await send({type:"tile",id:1,root,origin:JSON.parse(origin),buf,quant,half});
  assert.equal(tile.type,"tile",tile.error);
  assert(tile.stats.triangles>0&&tile.stats.buildings>0);
  triangles??=tile.stats.triangles;
  assert.equal(tile.stats.triangles,triangles);
  for(const m of tile.meshes){
    assert((quant?m.pos:m.position).length&&m.index.length);
    if(!quant||!half)assert(m.uv instanceof Float32Array);
  }
}
""")
        result = _node(js, n["root"], json.dumps(n["origin"]), self.index["facades"]["tables_sha256"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fail_first_tampered_brotli_stream(self):
        n = self.node_of()
        p = self.base / n["fac"]["file"]
        b = bytearray(p.read_bytes())
        b[len(b) // 2] ^= 0x10
        p.write_bytes(bytes(b))
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_tampered_payload(self):
        n = self.node_of()
        raw = bytearray(self.raw(n))
        raw[-100] ^= 0x01                                   # inside the last chunk's payload
        self.put(n, bytes(raw))
        n["fac"]["bytes"] = (self.base / n["fac"]["file"]).stat().st_size
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_swapped_object(self):
        a, b = [n for n in self.index["nodes"] if "fac" in n][:2]
        pa, pb = self.base / a["fac"]["file"], self.base / b["fac"]["file"]
        da, db = pa.read_bytes(), pb.read_bytes()
        pa.write_bytes(db)
        pb.write_bytes(da)
        a["fac"]["bytes"], b["fac"]["bytes"], a["fac"]["raw"], b["fac"]["raw"] = len(db), len(da), b["fac"]["raw"], a["fac"]["raw"]
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_orphan_object(self):
        shutil.copyfile(self.base / self.node_of()["fac"]["file"], self.base / "f" / "2_99_99.o3i.br")
        with self.assertRaisesRegex(self.scan.ScanError, "differ"):
            self.check()

    def test_fail_first_unknown_critical_chunk(self):
        n = self.node_of()
        t = K.read(self.raw(n), frozenset((b"FACD", b"BSHL", b"FMAT", b"IDS ")))
        ch = [{"type": c["type"], "level": c["level"], "x": c["x"], "y": c["y"], "payload": c["payload"],
               "critical": bool(c["flags"] & 1)} for c in t["chunks"]]
        ch.append(dict(ch[0], type=b"XTRA", payload=b"\x00", critical=True))
        buf = K.write(ch)
        self.put(n, buf)
        n["fac"].update(bytes=(self.base / n["fac"]["file"]).stat().st_size, raw=len(buf),
                        root=K.read_table(buf, frozenset((b"FACD", b"BSHL", b"FMAT", b"IDS ", b"XTRA")))["root"].hex())
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_denylisted_text(self):
        n = self.node_of()
        t = K.read(self.raw(n), frozenset((b"FACD", b"BSHL", b"FMAT", b"IDS ")))
        ids = R.decode_records(next(c["payload"] for c in t["chunks"] if c["type"] == b"IDS "))
        key = next(k for _c, _s, k in ids if k)
        self.check(deny=Denylist([], [], [], 2248))         # an unrelated denylist passes
        with self.assertRaisesRegex(self.scan.ScanError, "denied identifier|text rules"):
            self.check(deny=Denylist([key], [], [], 2248))

    def test_fail_first_tables_changed(self):
        p = self.td / "instr" / "facade_tables.json"
        p.write_bytes(p.read_bytes().replace(b'"MATCH_COS":', b'"MATCH_COS": '))
        with self.assertRaisesRegex(self.scan.ScanError, "pinned expander tables"):
            self.check()

    def test_browser_reader_refuses_tampering_and_wrong_root(self):
        n = self.node_of()
        good = self.td / "good.o3i"
        good.write_bytes(self.raw(n))
        bad = self.td / "bad.o3i"
        b = bytearray(good.read_bytes())
        e = next(c for c in K.read_table(bytes(b), frozenset((b"FACD", b"BSHL", b"FMAT", b"IDS ")))["chunks"] if c["type"] == b"FACD")
        b[e["offset"] + e["stored"] // 2] ^= 0x01                 # inside a critical chunk the reader uses
        bad.write_bytes(bytes(b))
        js = self.td / "r.mjs"
        js.write_text(f'import {{ readO3I }} from "{JS.as_posix()}/o3i_read.mjs"; import {{ readFileSync }} from "node:fs";\n'
                      'const K = new Set(["FACD","BSHL","FMAT"]); const out = [];\n'
                      'for (const [f, root] of JSON.parse(process.argv[2])) { try { const b = readFileSync(f); '
                      'await readO3I(new Uint8Array(b.buffer, b.byteOffset, b.byteLength), K, root); out.push("ok"); } '
                      'catch (e) { out.push(e.name); } }\nconsole.log(JSON.stringify(out));')
        r = _node(js, json.dumps([[str(good), n["fac"]["root"]], [str(bad), n["fac"]["root"]], [str(good), "0" * 64]]))
        self.assertEqual(json.loads(r.stdout), ["ok", "O3IError", "O3IError"], r.stderr[-400:])


# ---- the build's facade step (real level) ------------------------------------------------------------------------------
@unittest.skipUnless(NODE and HAVE_REAL, "needs node, the INSTR-3 truth dump, the WEB-5 level and the cv9 release")
class BuildChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.web import facades as FC
        cls.FC = FC
        cls.plan = FC.Plan(TRUTH, LEVEL, REL, log=lambda *a: None)

    def test_fail_first_expansion_mismatch(self):
        """a record that differs from what the generator drew (one window moved by 2 mm) is refused by the identity check"""
        plan = self.FC.Plan.__new__(self.FC.Plan)
        plan.__dict__.update(self.plan.__dict__)
        plan.buildings = [dict(b) for b in self.plan.buildings]
        for b in plan.buildings:
            lay = json.loads(json.dumps(b["layout"]))
            ws = [w for w in lay["walls"] if any(e.get("type") == "window" for e in w.get("elements", []))]
            if ws:
                e = next(e for e in ws[0]["elements"] if e.get("type") == "window")
                e["u"] = [e["u"][0] + 0.002, e["u"][1] + 0.002]
                b["layout"] = lay
                break
        with tempfile.TemporaryDirectory() as td:
            have = {(x, y) for x in range(-20, 20) for y in range(-20, 20)}
            with self.assertRaisesRegex(self.FC.FacadeError, "do not expand to the generator"):
                plan.write_objects(Path(td) / "f", None, have, log=lambda *a: None)

    def test_fail_first_dump_of_another_level(self):
        with tempfile.TemporaryDirectory() as td:
            lay = json.loads((LEVEL / "facade_layouts.json").read_text())
            lay["layouts"][0]["floors"]["upper"] = lay["layouts"][0]["floors"]["upper"] + 1
            (Path(td) / "facade_layouts.json").write_text(json.dumps(lay))
            with self.assertRaisesRegex(self.FC.FacadeError, "does not belong to this level"):
                self.FC.Plan(TRUTH, td, REL, log=lambda *a: None)

    def test_fail_first_foreign_or_missing_facade_triangles(self):
        m = sorted(self.plan.mats)[0]
        n, a = self.plan.truth[m]
        self.plan.dropped = {k: list(v) for k, v in self.plan.truth.items()}
        self.plan.check_dropped()                                       # equal: accepted
        self.plan.dropped[m] = [n + 1, a + 0.5]                         # another writer drew one more triangle
        with self.assertRaisesRegex(self.FC.FacadeError, "not drawn by the facade emitter alone"):
            self.plan.check_dropped()
        self.plan.dropped[m] = [n, a]
        del self.plan.dropped[sorted(self.plan.mats)[1]]                # a material missing from the level
        with self.assertRaises(self.FC.FacadeError):
            self.plan.check_dropped()

    def test_fail_first_quantum_over_budget_on_real_objects(self):
        objs = sorted((_site_base(SITE) / "f").glob("*.br"))[:3] if HAVE_SITE else []
        if not objs:
            self.skipTest("no site")
        ok = _node(JS / "quant_check.mjs", *objs)
        self.assertEqual(ok.returncode, 0, ok.stdout[-300:])
        bad = _node(JS / "quant_check.mjs", *objs, "--step-scale", "3")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("position error", json.loads(bad.stdout)["over_budget"][0])


# ---- whole site (real; slow: three site builds) -----------------------------------------------------------------------
@unittest.skipUnless(NODE and HAVE_REAL, "needs node and the real inputs")
class RealSite(unittest.TestCase):
    ARGS = None

    def build(self, out, **kw):
        from compiler.web import build as B
        specs = {"waterfront": DATA / "derived/fells7_2026-12-09/waterfront.json",
                 "pavilions.facts": DATA / "derived/pav1_2026-12-10/pavilion_facts.json",
                 "plaza_paving": DATA / "derived/pav1_2026-12-10/paving_spec.json"}
        return B.build_site(LEVEL, REL, REPO / "compiler/real/regions/fellspoint_place3_cv9r.json", out,
                            DATA / "private/denylist.json", DATA / "cache/three-0.147.0", DATA, section_specs=specs,
                            log=lambda *a: None, **kw)

    def test_site_deterministic_scanned_and_flags_off_identity(self):
        with tempfile.TemporaryDirectory(dir=DATA / "build" / "tmp" if (DATA / "build" / "tmp").is_dir() else None) as td:
            r = self.build(Path(td) / "s1", facade_truth=TRUTH)
            self.assertEqual(r["status"], "OK")
            self.assertEqual(r["scan"]["facade_objects"], r["facades"]["objects"])
            self.assertEqual(r["facades"]["check"]["identity"]["buildings"], 1177)
            if HAVE_SITE:
                self.assertEqual(r["build"], _site_base(SITE).name)      # same inputs -> same build id
            idx = json.loads((Path(td) / "s1/tiles/fellspoint" / r["build"] / "index.json").read_text())
            self.assertEqual(idx["requires"], ["o3e-facades-o3i@1"])
            shutil.rmtree(Path(td) / "s1")
            r0 = self.build(Path(td) / "s0")                                  # flags off
            self.assertEqual(r0["build"], WEB5_BUILD)
            self.assertNotIn("facades", r0)
            web5 = DATA / "web5/site/tiles/fellspoint" / WEB5_BUILD
            if web5.is_dir():
                for f in ("index.json", "materials.json"):
                    self.assertEqual((Path(td) / "s0/tiles/fellspoint" / WEB5_BUILD / f).read_bytes(), (web5 / f).read_bytes())

    def test_fail_first_missing_logo_still_refuses(self):
        from compiler.web import build as B
        orig = B.load_logos
        B.load_logos = lambda doc, root: {}
        try:
            with tempfile.TemporaryDirectory() as td:
                with self.assertRaisesRegex(B.BuildError, "logo"):
                    self.build(Path(td) / "s", facade_truth=TRUTH)
                self.assertFalse((Path(td) / "s").exists())
        finally:
            B.load_logos = orig


if __name__ == "__main__":
    unittest.main()
