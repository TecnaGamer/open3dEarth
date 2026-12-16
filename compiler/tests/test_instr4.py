"""INSTR-4: tile classes from geometry instruction objects (research/places/instr4/DESIGN_NOTES.md).

Codec: GEOM round trip (Python reference decoder) on synthetic meshes with welded, duplicate and degenerate corners; the
JS decoder (geom_check.mjs, the reader's own code) gives the generator's corners; HGRD expands to build.ground_grid's
quads. Fail-first: a wrong prediction in the writer, a coarser position quantum, a GPU budget below the quantum, a mesh
missing or doubled against the level are refused by the identity check; a tampered brotli stream, a tampered payload, a
swapped object, an orphan object, an unknown critical chunk, a denylisted material name, a material not in the library
and an object-only node naming GLB bytes are refused by the scanner; the browser container reader refuses a tampered
object and a wrong root. Real data: the all-classes Fells build is deterministic and scans; one class switched leaves
exactly that class's materials out of the GLB tiles.

Synthetic tests need node (>= 22). Real-data tests need <data>/instr3/truth, <data>/web5/build_look, the cv9 release and
<data>/instr4/site_all (<data>/instr4/site.sh <out> --instr-classes all); they are skipped when absent.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np

from compiler.instr import container as K
from compiler.instr import geom as G
from compiler.instr import geom_l0 as H
from compiler.ops.ui.privacy import Denylist

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
TRUTH = DATA / "instr3" / "truth"
LEVEL = DATA / "web5" / "build_look"
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
SITE = Path(os.environ.get("O3E_INSTR_SITE_ROOT") or DATA) / "instr4" / "site_all_r24c2"
NODE = shutil.which("node")
HAVE_REAL = TRUTH.is_dir() and LEVEL.is_dir() and REL.is_dir()
HAVE_SITE = (SITE / "tiles" / "fellspoint" / "latest.json").is_file()
GEO_TYPES = frozenset((b"GEOM", b"GMAT", b"HGRD"))


def _node(*args):
    return subprocess.run([NODE, "--max-old-space-size=8000", *map(str, args)], capture_output=True, text=True, timeout=1800)


def _site_base(site):
    b = json.loads((Path(site) / "tiles/fellspoint/latest.json").read_text())["build"]
    return Path(site) / "tiles/fellspoint" / b


def synth_mesh(seed, n=12, nrm=True, uv=True, noise=False):
    """a bumpy n x n grid strip (metres, level frame) with planar rotated uvs, per-corner (unwelded) vertices, one duplicate
    and one degenerate triangle"""
    r = np.random.default_rng(seed)
    xs, ys = np.meshgrid(np.arange(n) * 1.7, np.arange(n) * 1.3)
    z = 3 + 0.2 * np.sin(xs) + 0.1 * np.cos(ys)
    V = np.stack([xs.ravel() + 5, ys.ravel() + 7, z.ravel()], axis=1)
    T = []
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            T += [[a, a + 1, a + n + 1], [a, a + n + 1, a + n]]
    T = np.asarray(T)
    T = np.concatenate([T, T[:1], [[T[3, 0], T[3, 0], T[3, 1]]]])           # duplicate + degenerate
    P = V[T.ravel()]
    if noise:
        P = P + r.normal(0, 0.01, P.shape)
    th = 0.3 + seed
    UV = np.stack([(P[:, 0] * np.cos(th) + P[:, 1] * np.sin(th)) / 1.5, (-P[:, 0] * np.sin(th) + P[:, 1] * np.cos(th)) / 1.5], 1)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    N = np.repeat(fn, 3, axis=0) + r.normal(0, 0.05, (len(P), 3))
    N8 = np.clip(np.round(N / np.linalg.norm(N, axis=1, keepdims=True) * 127), -127, 127).astype(np.int64)
    return P, (N8 if nrm else None), (np.round(UV, 4) if uv else None), np.arange(len(P)).reshape(-1, 3)


def write_case(td: Path, meshes, encode=None, budget=2.0, lvl=2, xy=(0, 0), truth_meshes=None):
    """meshes [(name, P metres, N8, UV, T)] -> object + truth + manifest; returns the manifest path"""
    enc = encode or (lambda m: G.encode_tile(m))
    names = [m[0] for m in meshes]
    payload = enc([(np.round(P * 1000).astype(np.int64), N, None if UV is None else np.round(UV * 1e4).astype(np.int64), T)
                   for _, P, N, UV, T in meshes])
    ch = [{"type": b"GMAT", "level": lvl, "x": xy[0], "y": xy[1], "payload": json.dumps(names).encode()},
          {"type": b"GEOM", "level": lvl, "x": xy[0], "y": xy[1], "payload": payload}]
    (td / "o.o3i").write_bytes(K.write(ch))
    man = []
    out = []
    with open(td / "o.truth", "wb") as fh:
        for name, P, N, UV, T in (truth_meshes or meshes):
            c = T.ravel()
            fh.write(np.ascontiguousarray(P[c], "<f8").tobytes())
            if N is not None:
                fh.write(np.ascontiguousarray(N[c], "<f8").tobytes())
            if UV is not None:
                fh.write(np.ascontiguousarray(UV[c], "<f8").tobytes())
            out.append({"mat": name, "nt": len(T), "nrm": N is not None, "uv": UV is not None})
    man.append({"file": str(td / "o.o3i"), "truth": str(td / "o.truth"), "lvl": lvl, "x": xy[0], "y": xy[1],
                "gpu_budget_mm": budget, "meshes": out})
    (td / "m.json").write_text(json.dumps(man))
    return td / "m.json"


class Codec(unittest.TestCase):
    def test_round_trip_reference_decoder(self):
        for seed, (nrm, uv, noise) in enumerate([(True, True, False), (True, True, True), (False, False, False),
                                                 (True, False, True), (False, True, False)]):
            P, N, UV, T = synth_mesh(seed, nrm=nrm, uv=uv, noise=noise)
            Pq = np.round(P * 1000).astype(np.int64)
            UVq = None if UV is None else np.round(UV * 1e4).astype(np.int64)
            q, u, [(P2, N2, UV2, T2)] = G.decode_tile(G.encode_tile([(Pq, N, UVq, T)]))
            self.assertEqual((q, u), (G.POS_Q_UM, G.UV_UNITS))
            self.assertEqual(len(T2), len(T))                                 # degenerate + duplicate kept
            np.testing.assert_array_equal(P2[T2.ravel()], Pq[T.ravel()])
            if N is not None:
                np.testing.assert_array_equal(N2[T2.ravel()], N[T.ravel()])
            if UV is not None:
                np.testing.assert_array_equal(UV2[T2.ravel()], UVq[T.ravel()])

    def test_prediction_helps(self):
        """on a welded mesh (no per-corner normals) the planar uv is predicted to the 1e-4 rounding. Per-corner normals stop
        the weld, so a flat-shaded mesh falls back to the previous vertex (DESIGN_NOTES 6.2: topology on positions next)"""
        P, N, UV, T = synth_mesh(1, nrm=False)
        Pq, UVq = np.round(P * 1000).astype(np.int64), np.round(UV * 1e4).astype(np.int64)
        b = G.encode_mesh(Pq, N, UVq, T)
        st = dict((t, d) for t, _, d in __import__("compiler.instr.codec", fromlist=["x"]).unpack_streams(b))
        from compiler.instr import codec as C
        ru = C.svarint_decode(st[9], None)
        self.assertGreater(float((np.abs(ru) <= 1).mean()), 0.7)             # planar uv predicted to the rounding

    def test_fail_first_malformed_streams(self):
        P, N, UV, T = synth_mesh(2)
        b = G.encode_tile([(np.round(P * 1000).astype(np.int64), N, np.round(UV * 1e4).astype(np.int64), T)])
        with self.assertRaises(G.InstrError):
            G.decode_tile(b[:-3])
        with self.assertRaises(G.InstrError):
            G.decode_tile(b + b"\x00")

    def test_hgrd_equals_ground_grid_quads(self):
        from compiler.web import build as B
        r = np.random.default_rng(5)
        xs, ys = np.arange(0, 16 * 6, 16.0), np.arange(-32, 16 * 5 - 32, 16.0)
        z = r.uniform(0, 5, (len(ys), len(xs)))
        z[2, 3] = np.nan
        cm = np.array([["", "a", "b"][k] for k in r.integers(0, 3, (len(ys) - 1) * (len(xs) - 1))], object)
        cm = cm.reshape(len(ys) - 1, len(xs) - 1)
        quads = B.ground_grid(None, None, raw=(xs, ys, z, cm, 16.0))
        names = sorted({n for n in cm.ravel() if n})
        cell = np.full(cm.shape, -1)
        for k, n in enumerate(names):
            cell[cm == n] = k
        valid = ~np.isnan(z)
        buf = H.encode(0, -32000, 16000, np.where(valid, np.round(np.nan_to_num(z) * 1000), 0).astype(np.int64), valid, cell, names)
        got = H.expand(buf)
        self.assertEqual([g[0] for g in got], [q[0] for q in quads])
        for (n, P, T), (m, Pq, Tq) in zip(got, quads):
            np.testing.assert_array_equal(T, Tq)
            self.assertLessEqual(np.abs(P / 1000 - Pq).max(), 0.0005 + 1e-9)


@unittest.skipUnless(NODE, "node not found")
class JsIdentity(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr4_"))
        self.meshes = [(f"m{k}",) + synth_mesh(k, noise=bool(k % 2)) for k in range(3)]
        self.meshes.append(("flat",) + synth_mesh(9, nrm=False, uv=False))

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def run_check(self, man):
        r = _node(JS / "geom_check.mjs", man)
        try:
            return r.returncode, json.loads(r.stdout)
        except ValueError:
            return r.returncode, {"pass": False, "problems": [r.stderr[-300:]]}

    def test_identity(self):
        rc, rep = self.run_check(write_case(self.td, self.meshes))
        self.assertEqual(rc, 0, rep["problems"])
        self.assertEqual(rep["totals"]["normals_differing"], 0)
        self.assertLessEqual(rep["totals"]["max_dP_mm"], 0.5 + 1e-3)

    def test_fail_first_wrong_prediction_in_writer(self):
        orig = G.pred_pos

        def off_by_one(P, A, B, Cn):
            out = orig(P, A, B, Cn)
            out[len(out) // 2, 2] += 1                       # the writer predicts something the reader does not
            return out
        G.pred_pos = off_by_one
        try:
            man = write_case(self.td, self.meshes)
        finally:
            G.pred_pos = orig
        rc, rep = self.run_check(man)
        self.assertNotEqual(rc, 0)
        self.assertFalse(rep["pass"])

    def test_fail_first_wrong_uv_prediction_in_writer(self):
        orig = G.pred_uv

        def shifted(P, UV, A, B, Cn):
            out = orig(P, UV, A, B, Cn)
            out[3] += 1
            return out
        G.pred_uv = shifted
        try:
            man = write_case(self.td, self.meshes)
        finally:
            G.pred_uv = orig
        rc, rep = self.run_check(man)
        self.assertNotEqual(rc, 0)

    def test_fail_first_coarse_position_quantum(self):
        def coarse(meshes):
            return G.encode_tile([((P // 5) * 5, N, UV, T) for P, N, UV, T in meshes])      # 5 mm steps, labelled 1 mm
        rc, rep = self.run_check(write_case(self.td, self.meshes, encode=coarse))
        self.assertNotEqual(rc, 0)
        self.assertTrue(any("position error" in p for p in rep["problems"]))

    def test_fail_first_gpu_budget(self):
        rc, rep = self.run_check(write_case(self.td, self.meshes, budget=0.0001))
        self.assertNotEqual(rc, 0)
        self.assertTrue(any("GPU position" in p for p in rep["problems"]))

    def test_fail_first_mesh_missing_or_doubled(self):
        rc, _ = self.run_check(write_case(self.td, self.meshes, truth_meshes=self.meshes + [self.meshes[0]]))
        self.assertNotEqual(rc, 0)                           # the level has a mesh the object does not
        rc, _ = self.run_check(write_case(self.td, self.meshes, truth_meshes=self.meshes[1:]))
        self.assertNotEqual(rc, 0)                           # the object draws a mesh the level does not


@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr4/site_all")
class ScanObjects(unittest.TestCase):
    def setUp(self):
        from compiler.web import scan
        self.scan = scan
        self.td = Path(tempfile.mkdtemp(prefix="o3e_t_instr4s_"))
        src = _site_base(SITE)
        self.base = self.td / "tiles/fellspoint" / src.name
        shutil.copytree(src / "g", self.base / "g")
        shutil.copytree(SITE / "instr", self.td / "instr")
        self.index = json.loads((src / "index.json").read_text())
        self.lib = json.loads((src / "materials.json").read_text())

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def check(self, deny=None, index=None, lib=None):
        return self.scan.scan_geoms(self.td, self.base, index or self.index, lib or self.lib, deny)

    def node_of(self, lvl=2):
        return next(n for n in self.index["nodes"] if "geo" in n and n["lvl"] == lvl and n["geo"]["bytes"] > 20000)

    def raw(self, n):
        from compiler.web import facades as FC
        out = self.td / "x.o3i"
        FC.brotli([(self.base / n["geo"]["file"], out)], "decompress")
        return out.read_bytes()

    def put(self, n, raw):
        from compiler.web import facades as FC
        p = self.td / "y.o3i"
        p.write_bytes(raw)
        FC.brotli([(p, self.base / n["geo"]["file"])], "compress")
        n["geo"]["bytes"] = (self.base / n["geo"]["file"]).stat().st_size

    def rewrite(self, n, chunks):
        buf = K.write(chunks)
        self.put(n, buf)
        n["geo"].update(raw=len(buf), root=K.read_table(buf, frozenset(GEO_TYPES | {b"XTRA"}))["root"].hex())

    def chunks(self, n):
        t = K.read(self.raw(n), GEO_TYPES)
        return [{"type": c["type"], "level": c["level"], "x": c["x"], "y": c["y"], "payload": c["payload"],
                 "critical": bool(c["flags"] & 1)} for c in t["chunks"]]

    def test_clean(self):
        self.assertEqual(self.check(), sum(1 for n in self.index["nodes"] if "geo" in n))

    def test_fail_first_tampered_brotli_stream(self):
        p = self.base / self.node_of()["geo"]["file"]
        b = bytearray(p.read_bytes())
        b[len(b) // 2] ^= 0x10
        p.write_bytes(bytes(b))
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_tampered_payload(self):
        n = self.node_of()
        raw = bytearray(self.raw(n))
        raw[-100] ^= 0x01
        self.put(n, bytes(raw))
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_swapped_object(self):
        a, b = [n for n in self.index["nodes"] if "geo" in n and n["lvl"] == 2][:2]
        pa, pb = self.base / a["geo"]["file"], self.base / b["geo"]["file"]
        da, db = pa.read_bytes(), pb.read_bytes()
        pa.write_bytes(db)
        pb.write_bytes(da)
        a["geo"]["bytes"], b["geo"]["bytes"], a["geo"]["raw"], b["geo"]["raw"] = len(db), len(da), b["geo"]["raw"], a["geo"]["raw"]
        with self.assertRaises(self.scan.ScanError):
            self.check()

    def test_fail_first_orphan_object(self):
        shutil.copyfile(self.base / self.node_of()["geo"]["file"], self.base / "g" / "2_99_99.o3i.br")
        with self.assertRaisesRegex(self.scan.ScanError, "differ"):
            self.check()

    def test_fail_first_unknown_critical_chunk(self):
        n = self.node_of()
        ch = self.chunks(n)
        ch.append(dict(ch[0], type=b"XTRA", payload=b"\x00", critical=True))
        self.rewrite(n, ch)
        with self.assertRaisesRegex(self.scan.ScanError, "invalid instruction container"):
            self.check()

    def test_fail_first_rekeyed_chunks(self):
        n = self.node_of()
        self.rewrite(n, [dict(c, x=c["x"] + 1) for c in self.chunks(n)])
        with self.assertRaisesRegex(self.scan.ScanError, "keyed"):
            self.check()

    def test_fail_first_denylisted_material_name(self):
        n = self.node_of()
        name = json.loads(next(c["payload"] for c in self.chunks(n) if c["type"] == b"GMAT"))[0]
        self.check(deny=Denylist([], [], [], 2248))
        with self.assertRaisesRegex(self.scan.ScanError, "denied identifier"):
            self.check(deny=Denylist([name], [], [], 2248))

    def test_fail_first_material_not_in_library(self):
        n = self.node_of()
        name = json.loads(next(c["payload"] for c in self.chunks(n) if c["type"] == b"GMAT"))[0]
        lib = dict(self.lib)
        del lib[name]
        with self.assertRaisesRegex(self.scan.ScanError, "not in the library"):
            self.check(lib=lib)

    def test_fail_first_reader_file_changed(self):
        p = self.td / "instr" / "geom_decode.mjs"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(self.scan.ScanError, "pinned geometry reader file"):
            self.check()

    def test_l0_carries_the_heightfield(self):
        n = self.node_of(0) if any(x["lvl"] == 0 and "geo" in x and x["geo"]["bytes"] > 20000 for x in self.index["nodes"]) \
            else next(x for x in self.index["nodes"] if x["lvl"] == 0 and "geo" in x)
        self.assertIn(b"HGRD", [c["type"] for c in self.chunks(n)])

    def test_browser_reader_refuses_tampering_and_wrong_root(self):
        n = self.node_of()
        good = self.td / "good.o3i"
        good.write_bytes(self.raw(n))
        bad = self.td / "bad.o3i"
        b = bytearray(good.read_bytes())
        e = next(c for c in K.read_table(bytes(b), GEO_TYPES)["chunks"] if c["type"] == b"GEOM")
        b[e["offset"] + e["stored"] // 2] ^= 0x01
        bad.write_bytes(bytes(b))
        js = self.td / "r.mjs"
        js.write_text(f'import {{ decodeTile }} from "{JS.as_posix()}/geom_worker.mjs"; import {{ readFileSync }} from "node:fs";\n'
                      'const out = [];\n'
                      'for (const [f, root] of JSON.parse(process.argv[2])) { try { const b = readFileSync(f); '
                      'const r = await decodeTile(new Uint8Array(b.buffer, b.byteOffset, b.byteLength), root); '
                      'out.push(r.meshes.length > 0 ? "ok" : "empty"); } catch (e) { out.push(e.name); } }\n'
                      'console.log(JSON.stringify(out));')
        r = _node(js, json.dumps([[str(good), n["geo"]["root"]], [str(bad), n["geo"]["root"]], [str(good), "0" * 64]]))
        self.assertEqual(json.loads(r.stdout), ["ok", "O3IError", "O3IError"], r.stderr[-400:])


@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr4/site_all")
class SiteIndex(unittest.TestCase):
    def test_object_only_nodes_and_scan_rule(self):
        from compiler.web import scan
        idx = json.loads((_site_base(SITE) / "index.json").read_text())
        self.assertTrue(all("geo" in n and "file" not in n and n["bytes"] == 0 for n in idx["nodes"]))   # no GLB left
        self.assertIn("o3e-geom-o3i@1", idx["requires"])
        td = Path(tempfile.mkdtemp(prefix="o3e_t_instr4i_"))
        try:
            shutil.copytree(SITE, td / "s")
            ip = _site_base(td / "s") / "index.json"
            j = json.loads(ip.read_text())
            j["nodes"][0]["bytes"] = 5                       # an object-only node that names GLB bytes
            ip.write_text(json.dumps(j))
            with self.assertRaisesRegex(scan.ScanError, "names GLB bytes"):
                scan.scan_site(td / "s", None, None)
        finally:
            shutil.rmtree(td, ignore_errors=True)


@unittest.skipUnless(NODE and HAVE_REAL and HAVE_SITE, "needs node, the real inputs and <data>/instr4/site_all")
class RealBuild(unittest.TestCase):
    def build(self, out, classes):
        from compiler.web import build as B
        specs = {"waterfront": DATA / "derived/fells7_2026-12-09/waterfront.json",
                 "pavilions.facts": DATA / "derived/pav1_2026-12-10/pavilion_facts.json",
                 "plaza_paving": DATA / "derived/pav1_2026-12-10/paving_spec.json"}
        return B.build_site(LEVEL, REL, REPO / "compiler/real/regions/fellspoint_place3_cv9r.json", out,
                            DATA / "private/denylist.json", DATA / "cache/three-0.147.0", DATA, section_specs=specs,
                            facade_truth=TRUTH, instr_classes=classes, log=lambda *a: None)

    def test_all_classes_deterministic_and_one_class_switch(self):
        with tempfile.TemporaryDirectory(prefix="o3e_t_instr4b_", dir=DATA / "instr4") as td:
            r = self.build(Path(td) / "a", "all")
            self.assertEqual(r["build"], json.loads((SITE / "tiles/fellspoint/latest.json").read_text())["build"])
            r2 = self.build(Path(td) / "k", "kerbs")
            base = _site_base(Path(td) / "k")
            idx = json.loads((base / "index.json").read_text())
            from compiler.web import gltf
            from compiler.instr.inventory4 import class_of
            mats = set()
            for n in idx["nodes"]:
                for m, _, _ in gltf.read_tile(zlib.decompress((base / n["file"]).read_bytes())):
                    mats.add(m)
            self.assertFalse([m for m in mats if class_of(m) == "kerbs"])          # kerbs left the GLB in full
            self.assertTrue([m for m in mats if class_of(m) == "roads_surface"])   # the other classes stayed
            self.assertEqual(r2["geoms"]["taken_triangles"], {"kerbs": 145096})


class ReaderLimits4(unittest.TestCase):
    def grid(self, names=('a',), step=1, x=0, cell=0, n=1, z=None, mask=None):
        h = np.zeros((2, n+1), np.int64) if z is None else np.array(z, np.int64)
        return H.encode(x, 0, step, h, np.ones_like(h, bool) if mask is None else mask,
                        np.full((1, n), cell), names)

    def test_names(self):
        self.grid(['😀'*99 + 'a'])
        for names in [[''], [1], ['\ud800'], ['\udfff'], ['😀'*100], ['x']*65537]:
            with self.subTest(length=len(names)), self.assertRaises(H.InstrError):
                self.grid(names)

    def test_shape_step_cell_and_coordinates(self):
        self.grid(step=(1 << 53)-1)
        for kwargs in [dict(step=0), dict(n=0), dict(n=1 << 17), dict(cell=1), dict(cell=-2),
                       dict(step=(1 << 53)-1, x=1)]:
            with self.subTest(kwargs=kwargs), self.assertRaises(H.InstrError):
                self.grid(**kwargs)

    def test_reconstructed_heights(self):
        # All finite differences fit the signed codec, including the zero nodata residual.
        d = 1 << 51
        for last in [True, False]:
            with self.assertRaises(H.InstrError):
                self.grid(n=2, z=[[d, 2*d, 3*d], [2*d, 3*d, 4*d]],
                          mask=np.array([[1, 1, 1], [1, 1, last]], bool))

    def test_counts_and_mask_runs(self):
        st = H.C.unpack_streams(self.grid(mask=np.array([[0, 1], [0, 1]], bool)))
        self.assertEqual([c for _, c, _ in st], [4, 2, 1, 1, 1])
        runs = H.C.unpack_streams(st[2][2])[1]
        self.assertEqual(H.C.uvarint_decode(runs[2], runs[1]).tolist(), [0, 1, 1, 1, 1])

    def test_height_rounding_at_safe_limit(self):
        # Adding the diagonal before subtracting it rounds 5*d-1 up to 5*d in f64.
        d = 1 << 51
        with self.assertRaises(H.InstrError):
            self.grid(z=[[d, 2*d], [2*d, 4*d-1]])

    def test_coordinate_rounding_at_safe_limit(self):
        # 3 * step rounds up by one before the reader adds the negative origin.
        with self.assertRaises(H.InstrError):
            self.grid(n=3, x=-8, step=3002399751580333)


if __name__ == "__main__":
    unittest.main()
