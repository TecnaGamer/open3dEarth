"""INSTR-2: reader-side facade expander (JS port) against the generator, the BSHL shell / records decoders, the
mesh v2 predictor codec, the O3A coder's exact round trip, and THE privacy rule of the facade writer (fail-first: a
zone-private record is refused at write and, with the write gate bypassed, by the read-time check).

Needs node (>= 22) for the JS parts and the INSTR-2 truth dump (<data>/instr2/tmp/truth, compiler/instr/facade_dump.py)
plus the cv9 release for the Fells parts; those tests are skipped when the data is absent. Synthetic tests always run.
Run: <data>/envs/py/bin/python -I -B -m unittest compiler.tests.test_instr2   (from the repo root, with sys.path set)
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

from compiler.instr import codec as C, container as K, mesh as M, mesh2 as M2, records as R, shell as S
from compiler.instr.codec import InstrError

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
TRUTH = DATA / "instr2" / "tmp" / "truth"
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
NODE = shutil.which("node")


def _node(*args, check=False):
    return subprocess.run([NODE, "--max-old-space-size=6000", *map(str, args)], capture_output=True, text=True,
                          timeout=900, check=check)


# ---- synthetic -------------------------------------------------------------------------------------------------------
class Mesh2Tests(unittest.TestCase):
    def test_round_trip_random_and_quads(self):
        rng = np.random.default_rng(3)
        for uv in (False, True):
            P = rng.integers(-40000, 40000, (400, 3))
            T = rng.integers(0, 400, (700, 3))
            V, T2, UV = M.canon(P, T, rng.integers(-3000, 3000, (400, 2)) if uv else None)
            a = M2.decode(M2.encode(V, T2, UV))
            self.assertTrue((a[0] == V).all() and (a[1] == T2).all())
            self.assertTrue((a[2] is None) if UV is None else (a[2] == UV).all())
        # a strip of quads: every 4th vertex is predicted exactly by the parallelogram rule (zero residuals)
        V = np.array([[i * 1000, (i % 2) * 0, z] for i in range(20) for z in (0, 3000)], np.int64)
        T = np.array([[2 * i, 2 * i + 2, 2 * i + 3] for i in range(19)] + [[2 * i, 2 * i + 3, 2 * i + 1] for i in range(19)])
        V2, T2, _ = M.canon(V, T)
        b = M2.encode(V2, T2)
        st = C.unpack_streams(b)
        res = C.svarint_decode(st[2][2], st[2][1])
        self.assertGreater(int((res == 0).sum()), len(V2) // 3)
        self.assertTrue((M2.decode(b)[0] == V2).all())

    def test_corrupt_index_codes_refused(self):
        P = np.arange(30).reshape(10, 3) * 1000
        V, T, _ = M.canon(P, np.array([[0, 1, 2], [2, 3, 4], [4, 5, 6]]))
        b = bytearray(M2.encode(V, T))
        st = C.unpack_streams(bytes(b))
        bad = C.pack_streams([st[0], (2, st[1][1], C.uvarint_encode([0, 0, 0, 9, 0, 0, 0, 0, 0])), *st[2:]])
        with self.assertRaises(InstrError):
            M2.decode(bad)


class ShellTests(unittest.TestCase):
    def _bld(self):
        n = np.array([0.6, 0.8])
        r = np.array([-0.8, 0.6])
        d = 12.3456
        o = n * d
        def P(u, z, w=0.0):
            xy = o + u * r + w * n
            return [xy[0], xy[1], z]
        seg = np.array([[P(-2, 1), P(3, 1), P(3, 9)], [P(-2, 1), P(3, 9.0004), P(-2, 9, 0.004)]])
        rest = np.array([[[1.0, 2.0, 3.0], [1.5, 2.0, 3.2], [1.0, 2.6, 3.0]]])
        lay = {"walls": [{"plane": {"n": [0.6, 0.8], "d": d}, "u": [-2.0, 3.0], "elements": []}],
               "floors": {"z0": 1.0}}
        return {"layout": lay, "segs": [seg], "rest_wall": rest, "rest_roof": np.zeros((0, 3, 3))}

    def test_round_trip_within_half_quantum(self):
        b = self._bld()
        for q_um in (1000, 100):
            out = S.decode(S.encode([b], (0, 0), q_um), [b["layout"]])
            self.assertLessEqual(float(np.abs(out[0]["segs"][0] - b["segs"][0]).max()), q_um / 2e6 + 1e-9)
            self.assertLessEqual(float(np.abs(out[0]["rest_wall"] - b["rest_wall"]).max()), q_um / 2e6 + 1e-9)

    def test_mismatched_records_refused(self):
        b = self._bld()
        buf = S.encode([b], (0, 0))
        with self.assertRaises(InstrError):
            S.decode(buf, [])
        lay2 = json.loads(json.dumps(b["layout"]))
        lay2["walls"].append(lay2["walls"][0])
        with self.assertRaises(InstrError):
            S.decode(buf, [lay2])
        with self.assertRaises(InstrError):
            S.decode(buf + b"\0", [b["layout"]])


@unittest.skipUnless(NODE, "node not found")
class JsDecoderTests(unittest.TestCase):
    def test_records_and_shell_decode_equal_python(self):
        doc = {"layouts": [{"kind": "x", "feature_id": "f1", "floors": {"z0": 1.25}, "wall_material": "brick_red",
                            "walls": [{"plane": {"n": [0.6, 0.8], "d": 12.3456}, "u": [-2.0, 3.0], "elements": [
                                {"type": "band", "u": [0.1, 0.9], "v": [1.5, 1.7], "depth": 0.05, "material": "solid_slab",
                                 "ok": True, "none": None, "big": 2 ** 40, "neg": -7, "s": "äé"}]}]}]}
        b = ShellTests()._bld()
        b["layout"] = doc["layouts"][0]
        rec, sh = R.encode_records(doc), S.encode([b], (2, -3))
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "r.bin").write_bytes(rec)
            (Path(td) / "s.bin").write_bytes(sh)
            js = ("import {decodeRecords, decodeShell} from '%s';import {readFileSync} from 'node:fs';"
                  "const r=decodeRecords(readFileSync('%s/r.bin'));const s=decodeShell(readFileSync('%s/s.bin'), r.layouts);"
                  "console.log(JSON.stringify({r, s: s.map(x=>({segs:x.segs.map(g=>Array.from(g.src)), rw:Array.from(x.restWall)}))}))"
                  % ((JS / "o3i_facade.mjs").as_uri(), td, td))
            p = subprocess.run([NODE, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            got = json.loads(p.stdout)
        self.assertEqual(got["r"], R.decode_records(rec))   # value-equal (JS has one number type: -2.0 prints as -2)
        py = S.decode(sh, doc["layouts"])
        self.assertTrue(np.allclose(np.asarray(got["s"][0]["segs"][0]).reshape(-1, 3, 3), py[0]["segs"][0], atol=1e-12))
        self.assertTrue(np.allclose(np.asarray(got["s"][0]["rw"]).reshape(-1, 3, 3), py[0]["rest_wall"], atol=1e-12))

    def test_o3a_round_trip_exact(self):
        mb = M2.encode(*M.canon(np.random.default_rng(1).integers(-9000, 9000, (200, 3)),
                                np.random.default_rng(2).integers(0, 200, (300, 3)))[:2])
        chunk = C.uvarint_encode([1, 7, len(mb)]) + mb
        payloads = {"MRDL": chunk, "FACD": R.encode_records({"a": [1, 2.5, "x", {"b": [None, True]}] * 20}),
                    "ATTR": b'{"credits": ["x", "y"]}'}
        with tempfile.TemporaryDirectory() as td:
            for k, v in payloads.items():
                (Path(td) / k).write_bytes(v)
            js = ("import {encode, decode} from '%s';import {readFileSync} from 'node:fs';let ok=true;"
                  "for (const t of ['MRDL','FACD','ATTR']) { const b=readFileSync('%s/'+t); const c=encode(t,b);"
                  "const d=decode(t,c,b.length); ok = ok && Buffer.compare(Buffer.from(d), b)===0;"
                  "c[Math.floor(c.length/2)] ^= 0x10; let same=false; try { same = Buffer.compare(Buffer.from(decode(t,c,b.length)), b)===0; } catch(e) {}"
                  "ok = ok && !same; } console.log(ok)" % ((JS / "o3a.mjs").as_uri(), td))
            p = subprocess.run([NODE, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.stdout.strip(), "true", p.stderr)


# ---- against the generator (Fells truth) ------------------------------------------------------------------------------
@unittest.skipUnless(NODE and (TRUTH / "truth.json").exists(), "node or the INSTR-2 truth dump missing")
class ExpanderFidelityTests(unittest.TestCase):
    def _check(self, *extra):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "r.json"
            p = _node(JS / "facade_check.mjs", TRUTH, "--rounds", "1", "--json", out, *extra)
            return p.returncode, json.loads(out.read_text()), p.stderr

    def test_exact_port_matches_generator(self):
        rc, rep, err = self._check("--mode", "exact", "--limit", "150")
        self.assertEqual(rc, 0, err)
        self.assertEqual(rep["ok"], rep["buildings"])
        self.assertLess(rep["max_dP_mm"], 1e-3)

    def test_fail_first_wrong_record_or_table_detected(self):
        rc, rep, _ = self._check("--mode", "exact", "--limit", "150", "--inject", "record")
        self.assertEqual(rc, 1)
        self.assertEqual(rep["failed"], 1)
        rc, rep, _ = self._check("--mode", "exact", "--limit", "40", "--inject", "table")
        self.assertEqual(rc, 1)
        self.assertEqual(rep["failed"], rep["buildings"])

    def test_quantised_format_is_equivalent(self):
        rc, rep, err = self._check("--mode", "format", "--limit", "150")
        self.assertEqual(rc, 0, err)
        eq = rep["equivalence"]
        self.assertEqual((eq["decision_differences"], eq["detail_count_differences"]), (0, 0))
        self.assertLess(eq["detail_max_dP_mm"], 1.0)


# ---- THE privacy rule: write gate and read-time check (fail-first) -----------------------------------------------------
@unittest.skipUnless(NODE and (TRUTH / "truth.json").exists() and REL.exists(), "node, truth dump or release missing")
class ZoneWriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.instr import facade_file as F
        cls.F = F
        bs, cls.lib = F.load_truth(TRUTH)
        cls.fps_all = F.release_footprints(REL, {b["fid"] for b in bs})
        tiles = {}
        for b in bs:
            tiles.setdefault(F.tile_of(cls.fps_all[b["fid"]]), []).append(b)
        key = max(tiles, key=lambda k: len(tiles[k]))
        cls.bs = sorted(tiles[key], key=lambda b: b["fid"])[:8]
        cls.fps = {b["fid"]: cls.fps_all[b["fid"]] for b in cls.bs}

    def _zone(self, polys=(), discs=()):
        """an exact test zone (no placement margin or buffer): Zone(geometry)"""
        import shapely
        from compiler.web.zone import Zone
        return Zone(shapely.union_all(list(polys) + [shapely.Point(x, y).buffer(r) for x, y, r in discs]))

    def _far_zone(self):
        b = np.array([fp.bounds for fp in self.fps.values()])
        return self._zone(discs=[(float(b[:, 0].min()) - 500.0, float(b[:, 1].min()) - 500.0, 5.0)])

    def test_clean_file_written_and_scanned(self):
        F = self.F
        zone = self._far_zone()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ok.o3i"
            rep = F.write_file(path, F.build_chunks(self.bs, self.fps, self.lib), zone, self.fps, self.bs)
            self.assertTrue(path.exists())
            self.assertEqual((rep["buildings"], rep["zone_hits"]), (len(self.bs), 0))
            self.assertGreater(rep["triangles"], 1000)

    def test_zone_private_record_refused_at_write(self):
        F = self.F
        target = self.bs[3]
        zone = self._zone(polys=[self.fps[target["fid"]].representative_point().buffer(0.5)])
        keep, held = F.select_public(self.bs, self.fps, zone)
        expect = {f for f, fp in self.fps.items() if fp.buffer(F.FOOTPRINT_PAD_M).intersects(zone.geom)}
        self.assertIn(target["fid"], expect)                   # row houses: the neighbours' 3 m pads meet it too
        self.assertEqual(held, len(expect))
        self.assertFalse({b["fid"] for b in keep} & expect)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.o3i"
            with self.assertRaises(F.ZoneRefusal) as cm:
                F.write_file(path, F.build_chunks(self.bs, self.fps, self.lib), zone, self.fps, self.bs)
            self.assertFalse(path.exists())
            self.assertFalse(any(Path(td).iterdir()))           # nothing written, no staging file left
            self.assertNotRegex(str(cm.exception), r"\d+\.\d")  # no coordinates in the message
            # the public subset passes
            F.write_file(path, F.build_chunks(keep, self.fps, self.lib), zone, self.fps, keep)
            self.assertTrue(path.exists())

    def test_zone_private_record_refused_by_read_check_when_gate_bypassed(self):
        F = self.F
        target = self.bs[5]
        zone = self._zone(polys=[self.fps[target["fid"]].representative_point().buffer(0.5)])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.o3i"
            with self.assertRaises(F.ZoneRefusal):
                F.write_file(path, F.build_chunks(self.bs, self.fps, self.lib), zone, self.fps, self.bs,
                             force_unsafe_for_test=True)
            self.assertFalse(path.exists())
            self.assertFalse(any(Path(td).iterdir()))
            # and a file that slipped past every writer (written raw) is refused by scan_file alone
            raw = Path(td) / "raw.o3i"
            raw.write_bytes(K.write(F.build_chunks(self.bs, self.fps, self.lib)))
            with self.assertRaises(F.ZoneRefusal):
                F.scan_file(raw, zone, self.fps)

    def test_geometric_scan_catches_relief_outside_the_footprint(self):
        """A tiny zone that misses every footprint but meets one expanded facade triangle (relief in front of the wall):
        the geometric scan alone (no footprint rule) must refuse."""
        import shapely
        F = self.F
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "raw.o3i"
            raw.write_bytes(K.write(F.build_chunks(self.bs, self.fps, self.lib)))
            union = shapely.union_all(list(self.fps.values()))
            pt = None
            for _x, _y, _i, _fid, xy in F.expand_file_node(raw):
                c = xy.mean(axis=1)
                far = [k for k in range(len(c)) if union.distance(shapely.Point(*c[k])) > 0.2]
                if far:
                    pt = c[far[0]]
                    break
            self.assertIsNotNone(pt, "no facade triangle outside the footprints (fixture)")
            zone = self._zone(discs=[(float(pt[0]), float(pt[1]), 0.05)])
            self.assertFalse(zone.geom.intersects(union))     # no footprint meets this zone
            with self.assertRaises(F.ZoneRefusal):
                F.scan_file(raw, zone)                          # fps=None: geometry only

    def test_read_check_refuses_corrupted_file(self):
        F = self.F
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "raw.o3i"
            buf = bytearray(K.write(F.build_chunks(self.bs, self.fps, self.lib)))
            buf[len(buf) // 2] ^= 0x01
            raw.write_bytes(bytes(buf))
            with self.assertRaises(InstrError):
                F.scan_file(raw, self._far_zone(), self.fps)


if __name__ == "__main__":
    unittest.main()
