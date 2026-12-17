"""INSTR-5: GEO2 codec (GEOM v2) and ONE instruction object per tile (research/places/instr5/DESIGN_NOTES.md, FORMAT_V2.md).

Codec: GEO2 round trip (Python reference decoder) on synthetic meshes with per-corner normals, welded corners, duplicate and
degenerate triangles; the FORMAT_V2 reference test vectors decode (Python and JS) to their listed arrays and the writer
reproduces their bytes; position topology beats GEOM v1 on a flat-shaded soup; malformed streams fail closed.
JS identity (geom_check.mjs, the reader's own GEO2 decoder): fail-first wrong position / uv / normal prediction in the
writer, a coarse position quantum on an L1-style mesh (no normals, no uv: the L1 class) labelled 1 mm.
Merged objects: merge() refuses a merged container that drops or alters a chunk; the scanner refuses a tampered brotli
stream, a tampered payload, swapped objects, an orphan object, an unknown critical chunk, re-keyed chunks, a facade or
geometry part the index does not name, a leftover INSTR-3/4 folder, a changed reader file; the browser tile worker refuses
tampering, a wrong root and a v1 GEOM chunk. Real data: the format-2 Fells build has one object per tile, 0 GLB tiles,
scans, stays under the size budget, and is deterministic.

Synthetic tests need node (>= 22). Real-data tests need <data>/instr5/site (<data>/instr5/site.sh <out>) and the real
inputs of test_instr4; they are skipped when absent.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler.instr import codec as C
from compiler.instr import container as K
from compiler.instr import geom as G
from compiler.instr import geom2 as G2
from compiler.instr.codec import InstrError
from compiler.tests.test_instr4 import synth_mesh

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
VECTORS = REPO / "research" / "places" / "instr5" / "test_vectors.json"
TRUTH = DATA / "instr3" / "truth"
LEVEL = DATA / "web5" / "build_look"
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
SITE = Path(os.environ.get("O3E_INSTR_SITE_ROOT") or DATA) / "instr5" / "site_r24c2"
NODE = shutil.which("node")
HAVE_REAL = TRUTH.is_dir() and LEVEL.is_dir() and REL.is_dir()
HAVE_SITE = (SITE / "tiles" / "fellspoint" / "latest.json").is_file()
# size regression budget (served bytes of the o/ objects, Fells all classes, format 2): LOCAL-MEASURED value + 2 %
OBJ_BUDGET = int(os.environ.get("O3E_INSTR5_OBJ_BUDGET", "0")) or None
ALL_TYPES = frozenset((b"FACD", b"BSHL", b"FMAT", b"IDS ", b"GEO2", b"GMAT", b"HGRD", b"GEOM", b"XTRA"))


def _node(*args):
    return subprocess.run([NODE, "--max-old-space-size=8000", *map(str, args)], capture_output=True, text=True, timeout=1800)


def _site_base(site):
    b = json.loads((Path(site) / "tiles/fellspoint/latest.json").read_text())["build"]
    return Path(site) / "tiles/fellspoint" / b


def _q(P, N, UV, T):
    return np.round(P * 1000).astype(np.int64), N, None if UV is None else np.round(UV * 1e4).astype(np.int64), T


def l1_mesh(seed=4):
    """an L1-style mesh: a welded box shell (positions only, no normals, no uv), as the release base prims"""
    r = np.random.default_rng(seed)
    x0, y0, w, d, h = 10 + r.random(), 20 + r.random(), 8.3, 5.7, 11.2
    P = np.array([[x0, y0, 0], [x0 + w, y0, 0], [x0 + w, y0 + d, 0], [x0, y0 + d, 0],
                  [x0, y0, h], [x0 + w, y0, h], [x0 + w, y0 + d, h], [x0, y0 + d, h]])
    T = np.array([[4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return P, None, None, T


def write_case(td: Path, meshes, encode=None, budget=2.0, lvl=2, xy=(0, 0)):
    """meshes [(name, P metres, N8, UV, T)] -> GEO2 object + truth + manifest (geom_check.mjs) -> manifest path"""
    enc = encode or G2.encode_tile
    payload = enc([_q(P, N, UV, T) for _, P, N, UV, T in meshes])
    ch = [{"type": b"GMAT", "level": lvl, "x": xy[0], "y": xy[1], "payload": json.dumps([m[0] for m in meshes]).encode()},
          {"type": b"GEO2", "level": lvl, "x": xy[0], "y": xy[1], "payload": payload}]
    (td / "o.o3i").write_bytes(K.write(ch))
    out = []
    with open(td / "o.truth", "wb") as fh:
        for name, P, N, UV, T in meshes:
            c = T.ravel()
            fh.write(np.ascontiguousarray(P[c], "<f8").tobytes())
            if N is not None:
                fh.write(np.ascontiguousarray(N[c], "<f8").tobytes())
            if UV is not None:
                fh.write(np.ascontiguousarray(UV[c], "<f8").tobytes())
            out.append({"mat": name, "nt": len(T), "nrm": N is not None, "uv": UV is not None})
    (td / "m.json").write_text(json.dumps([{"file": str(td / "o.o3i"), "truth": str(td / "o.truth"), "lvl": lvl, "x": xy[0],
                                            "y": xy[1], "gpu_budget_mm": budget, "meshes": out}]))
    return td / "m.json"


class Codec2(unittest.TestCase):
    def test_round_trip_reference_decoder(self):
        cases = [synth_mesh(s, nrm=n, uv=u, noise=z) for s, (n, u, z) in
                 enumerate([(True, True, False), (True, True, True), (False, False, False), (True, False, True), (False, True, False)])]
        cases.append(l1_mesh())
        for P, N, UV, T in cases:
            Pq, N, UVq, T = _q(P, N, UV, T)
            q, u, [(P2, N2, UV2, T2)] = G2.decode_tile(G2.encode_tile([(Pq, N, UVq, T)]))
            self.assertEqual((q, u), (G.POS_Q_UM, G.UV_UNITS))
            self.assertEqual(len(T2), len(T))
            np.testing.assert_array_equal(P2[T2.ravel()], Pq[T.ravel()])
            if N is not None:
                np.testing.assert_array_equal(N2[T2.ravel()], N[T.ravel()])
            if UV is not None:
                np.testing.assert_array_equal(UV2[T2.ravel()], UVq[T.ravel()])
            # same output vertices and triangles as GEOM v1 (same GPU arrays)
            _, _, [(P1, N1, UV1, T1)] = G.decode_tile(G.encode_tile([(Pq, N, UVq, T)]))
            np.testing.assert_array_equal(T1, T2)
            np.testing.assert_array_equal(P1, P2)

    def test_position_topology_beats_v1_on_a_flat_shaded_soup(self):
        P, N, UV, T = synth_mesh(3)                          # per-corner normals: the v1 weld fails
        m = _q(P, N, UV, T)
        self.assertLess(len(G2.encode_tile([m])), 0.8 * len(G.encode_tile([m])))

    def test_test_vectors(self):
        vec = json.loads(VECTORS.read_text())
        self.assertGreaterEqual(len(vec["vectors"]), 3)
        for v in vec["vectors"]:
            m = v["mesh"]
            P = np.asarray(m["P"], np.int64).reshape(-1, 3)
            N = None if m["N"] is None else np.asarray(m["N"], np.int64).reshape(-1, 3)
            UV = None if m["UV"] is None else np.asarray(m["UV"], np.int64).reshape(-1, 2)
            T = np.asarray(m["T"], np.int64).reshape(-1, 3)
            self.assertEqual(G2.encode_tile([(P, N, UV, T)]).hex(), v["geo2_hex"], v["name"])
            _, _, [(P2, N2, UV2, T2)] = G2.decode_tile(bytes.fromhex(v["geo2_hex"]))
            self.assertEqual(P2.ravel().tolist(), v["decoded"]["P"])
            self.assertEqual(T2.ravel().tolist(), v["decoded"]["T"])
            self.assertEqual(None if N2 is None else N2.ravel().tolist(), v["decoded"]["N"])
            self.assertEqual(None if UV2 is None else UV2.ravel().tolist(), v["decoded"]["UV"])

    def test_fail_first_malformed_streams(self):
        P, N, UV, T = _q(*synth_mesh(2))
        good = G2.encode_tile([(P, N, UV, T)])
        st = C.unpack_streams(good)
        with self.assertRaisesRegex(InstrError, "version"):
            G2.decode_tile(C.pack_streams([(1, 4, C.uvarint_encode([1, 1, 1000, 10000]))] + st[1:]))
        rc = C.uvarint_decode(st[3][2]).astype(np.int64)
        rc[5] = 10 ** 6                                      # a position reference outside the positions so far
        with self.assertRaisesRegex(InstrError, "position reference"):
            G2.decode_tile(C.pack_streams([(t, c, C.uvarint_encode(rc) if t == 4 else d) for t, c, d in st]))
        ic = C.uvarint_decode(st[2][2]).astype(np.int64)
        ic[4] = 30                                           # an MRU slot that does not exist yet
        with self.assertRaises(InstrError):
            G2.decode_tile(C.pack_streams([(t, c, C.uvarint_encode(ic) if t == 3 else d) for t, c, d in st]))
        with self.assertRaises(InstrError):
            G2.decode_tile(good[:-3])


@unittest.skipUnless(NODE, "node not found")
class JsIdentity2(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr5_"))
        self.meshes = [(f"m{k}",) + synth_mesh(k, noise=bool(k % 2)) for k in range(3)]
        self.meshes.append(("flat",) + synth_mesh(9, nrm=False, uv=False))
        self.meshes.append(("l1",) + l1_mesh())

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def run_check(self, man):
        r = _node(JS / "geom_check.mjs", man)
        try:
            return r.returncode, json.loads(r.stdout)
        except ValueError:
            return r.returncode, {"pass": False, "problems": [r.stderr[-300:]]}

    def patched(self, name, fn):
        orig = getattr(G2, name)
        setattr(G2, name, fn(orig))
        try:
            return write_case(self.td, self.meshes)
        finally:
            setattr(G2, name, orig)

    def test_identity(self):
        rc, rep = self.run_check(write_case(self.td, self.meshes))
        self.assertEqual(rc, 0, rep["problems"])
        self.assertEqual(rep["totals"]["normals_differing"], 0)
        self.assertEqual(rep["totals"]["max_dUV"], 0)
        self.assertLessEqual(rep["totals"]["max_dP_mm"], 0.5 + 1e-3)

    def test_fail_first_wrong_position_prediction_in_writer(self):
        n = [0]

        def f(orig):
            def g(*a):
                n[0] += 1
                out = orig(*a)
                return [out[0], out[1], out[2] + 1] if n[0] == 7 else out
            return g
        rc, rep = self.run_check(self.patched("pos_pred", f))
        self.assertNotEqual(rc, 0)
        self.assertFalse(rep["pass"])

    def test_fail_first_wrong_uv_prediction_in_writer(self):
        def f(orig):
            def g(*a):
                out = orig(*a)
                return None if out is None else [out[0] + 1, out[1]]
            return g
        rc, rep = self.run_check(self.patched("uv_bary", f))
        self.assertNotEqual(rc, 0)

    def test_fail_first_wrong_normal_rule_in_writer(self):
        def f(orig):
            def g(Tl, Pl, Ul, Nl, t, sw, w):
                return Nl[sw] if sw is not None else orig(Tl, Pl, Ul, Nl, t, sw, w)   # same-position normal on every split
            return g
        rc, rep = self.run_check(self.patched("nrm_pred", f))
        self.assertNotEqual(rc, 0)

    def test_test_vectors_js(self):
        js = self.td / "v.mjs"
        js.write_text(f'import {{ decodeGeo2 }} from "{JS.as_posix()}/geo2_decode.mjs"; import {{ readFileSync }} from "node:fs";\n'
                      'const vec = JSON.parse(readFileSync(process.argv[2], "utf8")).vectors, out = [];\n'
                      'const arr = (a) => a === null ? null : Array.from(a);\n'
                      'for (const v of vec) { const u8 = Uint8Array.from(Buffer.from(v.geo2_hex, "hex")); const m = decodeGeo2(u8).meshes[0];\n'
                      '  out.push(JSON.stringify([arr(m.P), arr(m.N), arr(m.UV), arr(m.T)]) === '
                      'JSON.stringify([v.decoded.P, v.decoded.N, v.decoded.UV, v.decoded.T]) ? "ok" : v.name);\n'
                      '  const bad = u8.slice(); bad[bad.length - 1] ^= 0x7f; try { decodeGeo2(bad.subarray(0, bad.length - 1)); out.push("accepted truncated"); } catch (e) { } }\n'
                      'console.log(JSON.stringify(out));')
        r = _node(js, VECTORS)
        out = json.loads(r.stdout)
        self.assertEqual(out, ["ok"] * len(out), r.stderr[-400:])
        self.assertGreaterEqual(len(out), 3)

    def test_fail_first_l1_mesh_coarse_quantum(self):
        def coarse(meshes):
            return G2.encode_tile([((P // 5) * 5, N, UV, T) for P, N, UV, T in meshes])
        rc, rep = self.run_check(write_case(self.td, [("l1",) + l1_mesh()], encode=coarse, lvl=1))
        self.assertNotEqual(rc, 0)
        self.assertTrue(any("position error" in p for p in rep["problems"]))


@unittest.skipUnless(NODE, "node not found")
class Merge(unittest.TestCase):
    def setUp(self):
        from compiler.web import facades as FC
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr5m_"))
        g = self.td / "g"
        g.mkdir()
        meshes = [("m0",) + synth_mesh(0), ("l1",) + l1_mesh()]
        ch = [{"type": b"GMAT", "level": 1, "x": 3, "y": -2, "payload": json.dumps([m[0] for m in meshes]).encode()},
              {"type": b"GEO2", "level": 1, "x": 3, "y": -2, "payload": G2.encode_tile([_q(*m[1:]) for m in meshes])}]
        buf = K.write(ch)
        (self.td / "1_3_-2.o3i").write_bytes(buf)
        FC.brotli([(self.td / "1_3_-2.o3i", g / "1_3_-2.o3i.br")], "compress")
        self.geo = {(1, 3, -2): {"file": "1_3_-2.o3i.br", "root": K.read_table(buf, ALL_TYPES)["root"].hex()}}

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_merge_and_fail_first_dropped_chunk(self):
        from compiler.web import objects5 as O5
        info, rep = O5.merge(self.td / "o", None, None, self.td / "g", self.geo, None, log=lambda *a: None)
        self.assertEqual(rep["totals"]["geo_meshes"], 2)
        self.assertEqual(info[(1, 3, -2)]["geo"], True)
        orig = K.write
        K.write = lambda chunks, dicts=None: orig(chunks[:-1], dicts)       # the merge drops a chunk
        try:
            with self.assertRaisesRegex(O5.ObjectError, "differ"):
                O5.merge(self.td / "o2", None, None, self.td / "g", self.geo, None, log=lambda *a: None)
        finally:
            K.write = orig

    def test_fail_first_wrong_source_object(self):
        from compiler.web import objects5 as O5
        geo = {k: dict(v, root="0" * 64) for k, v in self.geo.items()}
        with self.assertRaisesRegex(O5.ObjectError, "not the checked one"):
            O5.merge(self.td / "o", None, None, self.td / "g", geo, None, log=lambda *a: None)


@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr5/site")
class ScanTileObjects(unittest.TestCase):
    def setUp(self):
        from compiler.web import scan
        self.scan = scan
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr5s_"))
        src = _site_base(SITE)
        self.base = self.td / "tiles/fellspoint" / src.name
        shutil.copytree(src / "o", self.base / "o")
        from compiler.web import objects5
        self.index = json.loads((src / "index.json").read_text())
        self.index["objects"]["files"] = dict(objects5.site_files(self.td))
        self.lib = json.loads((src / "materials.json").read_text())

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def check(self, deny=None):
        return self.scan.scan_objects(self.td, self.base, self.index, self.lib, None, deny)

    def node_of(self, fac=True):
        return next(n for n in self.index["nodes"] if "obj" in n and ("fac" in n) == fac and n["obj"]["bytes"] > 20000)

    def raw(self, n):
        from compiler.web import facades as FC
        out = self.td / "x.o3i"
        FC.brotli([(self.base / n["obj"]["file"], out)], "decompress")
        return out.read_bytes()

    def put(self, n, raw):
        from compiler.web import facades as FC
        p = self.td / "y.o3i"
        p.write_bytes(raw)
        FC.brotli([(p, self.base / n["obj"]["file"])], "compress")
        n["obj"].update(bytes=(self.base / n["obj"]["file"]).stat().st_size, raw=len(raw),
                        root=K.read_table(raw, ALL_TYPES)["root"].hex())

    def chunks(self, n):
        t = K.read(self.raw(n), ALL_TYPES)
        return [{"type": c["type"], "level": c["level"], "x": c["x"], "y": c["y"], "payload": c["payload"],
                 "critical": bool(c["flags"] & 1)} for c in t["chunks"]]

    def test_clean(self):
        r = self.check()
        self.assertEqual(r["objects"], sum(1 for n in self.index["nodes"] if "obj" in n))
        self.assertEqual(r["facade_parts"], sum(1 for n in self.index["nodes"] if "fac" in n))

    def test_fail_first_tampered_brotli_stream(self):
        p = self.base / self.node_of()["obj"]["file"]
        b = bytearray(p.read_bytes())
        b[len(b) // 2] ^= 0x10
        p.write_bytes(bytes(b))
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_tampered_payload(self):
        n = self.node_of()
        raw = bytearray(self.raw(n))
        root = n["obj"]["root"]
        raw[-100] ^= 0x01                                    # payload changed, table (root) kept
        from compiler.web import facades as FC
        p = self.td / "y.o3i"
        p.write_bytes(bytes(raw))
        FC.brotli([(p, self.base / n["obj"]["file"])], "compress")
        n["obj"]["bytes"] = (self.base / n["obj"]["file"]).stat().st_size
        self.assertEqual(n["obj"]["root"], root)
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_swapped_objects(self):
        a, b = [n for n in self.index["nodes"] if "obj" in n and n["lvl"] == 2][:2]
        pa, pb = self.base / a["obj"]["file"], self.base / b["obj"]["file"]
        da, db = pa.read_bytes(), pb.read_bytes()
        pa.write_bytes(db)
        pb.write_bytes(da)
        a["obj"]["bytes"], b["obj"]["bytes"], a["obj"]["raw"], b["obj"]["raw"] = len(db), len(da), b["obj"]["raw"], a["obj"]["raw"]
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_orphan_object_and_leftover_folder(self):
        shutil.copyfile(self.base / self.node_of()["obj"]["file"], self.base / "o" / "2_99_99.o3i.br")
        with self.assertRaisesRegex(self.scan.ScanError, "differ"):
            self.check()
        (self.base / "o" / "2_99_99.o3i.br").unlink()
        (self.base / "g").mkdir()
        with self.assertRaisesRegex(self.scan.ScanError, "INSTR-3/4 object folders"):
            self.check()

    def test_fail_first_unknown_critical_chunk(self):
        n = self.node_of()
        ch = self.chunks(n)
        ch.append(dict(ch[0], type=b"XTRA", payload=b"\x00", critical=True))
        self.put(n, K.write(ch))
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_rekeyed_chunks(self):
        n = self.node_of()
        self.put(n, K.write([dict(c, x=c["x"] + 1) for c in self.chunks(n)]))
        with self.assertRaisesRegex(self.scan.ScanError, "keyed"):
            self.check()

    def test_fail_first_parts_the_index_does_not_name(self):
        n = self.node_of()
        ch = self.chunks(n)
        self.put(n, K.write([c for c in ch if c["type"] not in (b"FACD", b"BSHL", b"FMAT", b"IDS ")]))
        with self.assertRaisesRegex(self.scan.ScanError, "facade chunks missing"):
            self.check()
        self.put(n, K.write(ch))
        del n["fac"]
        with self.assertRaisesRegex(self.scan.ScanError, "facade chunks the index does not name|disagree"):
            self.check()

    def test_fail_first_reader_file_changed(self):
        p = self.td / "instr" / "core_worker.mjs"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(self.scan.ScanError, "pinned tile reader file"):
            self.check()

    def test_browser_tile_worker_refuses_tampering_wrong_root_and_v1_chunk(self):
        n = self.node_of(fac=False)
        good = self.td / "good.o3i"
        good.write_bytes(self.raw(n))
        b = bytearray(good.read_bytes())
        e = next(c for c in K.read_table(bytes(b), ALL_TYPES)["chunks"] if c["type"] == b"GEO2")
        b[e["offset"] + e["stored"] // 2] ^= 0x01
        bad = self.td / "bad.o3i"
        bad.write_bytes(bytes(b))
        ch = [dict(c, type=b"GEOM") if c["type"] == b"GEO2" else c for c in self.chunks(n)]
        v1 = self.td / "v1.o3i"
        v1buf = K.write(ch)
        v1.write_bytes(v1buf)
        v1root = K.read_table(v1buf, ALL_TYPES)["root"].hex()
        js = self.td / "r.mjs"
        js.write_text(f'''
import {{decodeTileObject}} from "{JS.as_posix()}/legacy_tile_worker.mjs";
import {{readFileSync}} from "node:fs";
import assert from "node:assert/strict";
const oracle=[],shipped=[];
let reply;
globalThis.self={{postMessage:m=>reply(m)}};
await import("./instr/tile_worker.mjs");
const send=data=>new Promise(resolve=>{{reply=resolve;self.onmessage({{data}});}});
const module=await WebAssembly.compile(readFileSync(new URL("./instr/o3e_reader.wasm",import.meta.url)));
const frame="sha256:"+"a".repeat(64),key={json.dumps(list(map(int, n["id"].split("_"))))};
assert.equal((await send({{type:"init",frame,core:{{module}}}})).core,true);
for (const [f,root] of JSON.parse(process.argv[2])) {{
  const b=readFileSync(f);
  try {{
    const r=await decodeTileObject(b,root);
    oracle.push(r.geo?.meshes.length ? "ok" : "empty");
  }} catch(e) {{oracle.push(e.name);}}
  const m=await send({{type:"tile",id:oracle.length,root,frame,key,quant:true,buf:Uint8Array.from(b).buffer}});
  assert.ok(!m.fallback&&!m.geo&&!m.fac);
  if(m.type==="error")assert.ok(!m.blob&&m.code>0&&m.code<900);
  else assert.ok(m.blob?.byteLength);
  shipped.push(m.type);
}}
console.log(JSON.stringify({{oracle,shipped}}));
''')
        r = _node(js, json.dumps([[str(good), n["obj"]["root"]], [str(bad), n["obj"]["root"]], [str(good), "0" * 64],
                                  [str(v1), v1root]]))
        self.assertEqual(json.loads(r.stdout), {"oracle": ["ok", "O3IError", "O3IError", "O3IError"],
                                                "shipped": ["tile", "error", "error", "error"]}, r.stderr[-400:])


@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr5/site")
class Site5(unittest.TestCase):
    def test_one_object_per_tile_no_glb_and_size_budget(self):
        base = _site_base(SITE)
        idx = json.loads((base / "index.json").read_text())
        self.assertEqual(idx["requires"], ["o3e-tile-o3i@2"])
        self.assertTrue(all("obj" in n and "file" not in n and n["bytes"] == 0 for n in idx["nodes"]))
        self.assertFalse((base / "f").exists() or (base / "g").exists())
        total = sum((base / n["obj"]["file"]).stat().st_size for n in idx["nodes"])
        self.assertEqual(total, sum(p.stat().st_size for p in (base / "o").iterdir()))
        budget = OBJ_BUDGET or json.loads((REPO / "research/places/instr5/size_budget.json").read_text())["o_objects_max_bytes"]
        self.assertLessEqual(total, budget)


def check_reader_build(site, build):
    """Reproduce the archive hash and independently verify the C-3a migration with both readers."""
    import hashlib
    from compiler.web import objects5, facades
    ref = _site_base(SITE)
    old = json.loads((ref / "index.json").read_bytes())
    base = _site_base(site)
    fresh = json.loads((base / "index.json").read_bytes())
    from compiler.tests.test_r24f_ship import check_files
    check_files(site, fresh["objects"]["files"])
    files = [("instr/" + k, hashlib.sha256(facades.reader_bytes(k)).hexdigest()) for k in objects5.SITE_JS]
    assert len(files) == len(dict(files))
    assert set((site / "instr").iterdir()) == {site / k for k, _ in files}
    for k, sha in files:
        assert hashlib.sha256((site / k).read_bytes()).hexdigest() == sha
    assert not {"facade_expand.mjs", "reader_hook.mjs", "o3i_facade.mjs", "facade_quant.mjs",
                "oracle_tile.mjs"}.intersection(objects5.SITE_JS + facades.SITE_JS)
    obj = hashlib.sha256()
    for n in sorted(old["nodes"], key=lambda n: tuple(map(int, n["id"].split("_")))):
        path = n["obj"]["file"]
        data = (base / path).read_bytes()
        assert data == (ref / path).read_bytes()
        obj.update(path.encode() + hashlib.sha256(data).digest())
    lib = (ref / "materials.json").read_bytes()
    assert lib == (base / "materials.json").read_bytes()
    daylight = json.loads((LEVEL / "build_report.json").read_bytes()).get("daylight")
    def digest(manifest):
        h = obj.copy()
        h.update(json.dumps(manifest).encode())
        h.update(json.dumps(json.loads(lib), sort_keys=True).encode())
        h.update(json.dumps([old["views"], daylight, old["attribution"], old["disclaimer"]], sort_keys=True).encode())
        return h.hexdigest()[:16]
    assert digest(list(old["objects"]["files"].items())) == ref.name
    # C-3a: the archive retains its original path. Recompute the new identity
    # with an independent JS encoder, including each reader file and placement.
    result = _node("-e", """
      const read = p => JSON.parse(require("fs").readFileSync(p));
      function encode(x) {
        if (Array.isArray(x)) return "[" + x.map(encode).join(",") + "]";
        if (x && typeof x === "object") return "{" + Object.keys(x).sort().map(
          k => JSON.stringify(k) + ":" + encode(x[k])).join(",") + "}";
        return JSON.stringify(x);
      }
      const hash = x => require("crypto").createHash("sha256").update(encode(x)).digest("hex");
      const index = read(process.argv[1]);
      delete index.build;
      const current = hash(index);
      index.objects.files = read(process.argv[2]).objects.files;
      console.log(JSON.stringify([current, hash(index), hash(read(process.argv[3]).daylight ?? null)]));
    """, base / "index.json", ref / "index.json", LEVEL / "build_report.json")
    assert result.returncode == 0, result.stderr
    current, archived, sunlight = json.loads(result.stdout)
    assert current[:16] == build == base.name
    assert archived[:16] == "92c00e71d66ceb73"
    assert json.loads((base.parent / "latest.json").read_bytes()) == dict(build=build, manifest_sha256=current)
    # Compare every new field before returning the old shape for R2-4c's
    # independent check against the pre-bake reference.
    frame = json.loads((LEVEL / "build_report.json").read_bytes())["frame"]
    assert fresh.pop("manifest") == dict(version=1, frame=frame, crs_epsg=6347, cell_m=[2048, 512, 128],
                                          daylight_sha256=sunlight, materials_sha256=hashlib.sha256(lib).hexdigest(),
                                          store_plan_sha256=None)
    for n in fresh["nodes"]:
        o = n["obj"]
        assert o.pop("sha256") == hashlib.sha256((base / o["file"]).read_bytes()).hexdigest()
    old["build"] = build
    old["objects"]["files"] = dict(files)
    assert fresh == old
    return fresh


@unittest.skipUnless(NODE and HAVE_REAL and HAVE_SITE, "needs node, the real inputs and <data>/instr5/site")
class RealBuild5(unittest.TestCase):
    def test_format2_deterministic(self):
        from compiler.web import build as B
        specs = {"waterfront": DATA / "derived/fells7_2026-12-09/waterfront.json",
                 "pavilions.facts": DATA / "derived/pav1_2026-12-10/pavilion_facts.json",
                 "plaza_paving": DATA / "derived/pav1_2026-12-10/paving_spec.json"}
        with tempfile.TemporaryDirectory(prefix="o3e_t_instr5b_") as td:
            r = B.build_site(LEVEL, REL, REPO / "compiler/real/regions/fellspoint_place3_cv9r.json", Path(td) / "a",
                             DATA / "private/denylist.json", DATA / "cache/three-0.147.0", DATA, section_specs=specs,
                             facade_truth=TRUTH, instr_classes="all", instr_format=2, log=lambda *a: None)
            check_reader_build(Path(td) / "a", r["build"])
        with self.assertRaises(B.BuildError):
            B.build_site(LEVEL, REL, REPO / "compiler/real/regions/fellspoint_place3_cv9r.json", Path("/nonexistent"),
                         DATA / "private/denylist.json", DATA / "cache/three-0.147.0", DATA, instr_format=2)


class ReaderLimits5(unittest.TestCase):
    def test_position_and_units(self):
        for sign in (-1, 1):
            for extra in (0, 1):
                p = [[sign * ((1 << 51) + extra), 0, 0]]
                mesh = (p, None, None, [[0, 0, 0]])
                if extra:
                    with self.assertRaises(InstrError):
                        G2.encode_tile([mesh])
                else:
                    self.assertEqual(G2.decode_tile(G2.encode_tile([mesh]))[2][0][0].tolist(), p)
        for args in [(0, 1), (1, 0)]:
            with self.assertRaises(InstrError):
                G2.encode_tile([([[0]*3], None, None, [[0]*3])], *args)

    def test_chunk_budgets_after_welding(self):
        from unittest.mock import patch
        mesh = (np.eye(3, dtype=int), None, None, [[0, 1, 2]])
        for name, limit in [('MAX_VERTICES', 1 << 20), ('MAX_CORNERS', 3 << 20), ('MAX_MESHES', 65536)]:
            self.assertEqual(getattr(G2, name), limit)
            with patch.object(G2, name, 1 if name == 'MAX_MESHES' else 3):
                G2.encode_tile([mesh])
                with self.assertRaises(InstrError):
                    G2.encode_tile([mesh, mesh])
        with patch.object(G2, 'MAX_VERTICES', 1):
            G2.encode_tile([(np.zeros((3, 3)), None, None, mesh[3])])

    def test_incidence_in_position_space(self):
        # Split each position across 257 UV seams. Each source still costs 257.
        p = np.tile(np.eye(3, dtype=int), (257, 1))
        uv = np.arange(len(p)*2).reshape(-1, 2)
        t = np.arange(len(p)).reshape(-1, 3)
        G2.encode_tile([(p, None, uv, t[:256])])
        with self.assertRaises(InstrError):
            G2.encode_tile([(p, None, uv, t)])
        G2.encode_tile([(p * 0, None, uv, t)])  # all loops cost zero

    def test_projection_rounding_cannot_emit_unsafe_uv(self):
        # Exact cross = (1, 1, -1), but binary64 loses the first component.
        # JS projects along y and reconstructs 3 * (2^52 - 1) on the fourth vertex.
        k = 1 << 30
        p = [[0, 0, 0], [1, k, k+1], [1, k-1, k], [1, k+2, k+3]]
        uv = [[0, 0], [(1 << 52)-1, 0], [0, 0], [0, 0]]
        with self.assertRaises(InstrError):
            G2.encode_tile([(p, None, uv, [[0, 1, 2], [0, 1, 3]])])

    def test_unsafe_uv(self):
        uv = [[i * (1 << 51), 0] for i in range(5)]
        with self.assertRaises(InstrError):
            G2.encode_tile([(np.zeros((5, 3)), None, uv, [[i]*3 for i in range(5)])])


if __name__ == "__main__":
    unittest.main()
