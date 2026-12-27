"""BNEPACK-1 tests: corrected shells as BeamNG.Earth building parts (compiler/adapters/beamng/bne_pack.py). Synthetic
shapes only.
Run: O3E_TEST_TMP=... <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_bnepack1.py"""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]
from beamng import bne_pack as BP  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

OSM = [["org.osm.overpass", "way/1"]]


def frame_forward(frame):
    """lon/lat -> frame metres, straight through WGS 84 (stands in for furniture.georef's mapping)."""
    from compiler.coordinates import quantize_ecef
    e2 = BP.WGS84_E2

    def f(lon, lat):
        la, lo = np.radians(lat), np.radians(lon)
        n = BP.WGS84_A / np.sqrt(1 - e2 * np.sin(la) ** 2)
        x = np.stack([n * np.cos(la) * np.cos(lo), n * np.cos(la) * np.sin(lo), n * (1 - e2) * np.sin(la)], axis=1)
        return frame.ecef_q_to_local(quantize_ecef(x))[:, :2]
    return f


def terraces(rects, base=2.0):
    """A shell-like roof soup of [(polygon, top)] (caps only: the roof is all the exporter reads) and a base corner."""
    V, T = [], []
    for g, z in rects:
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            c = np.asarray(t.exterior.coords)[:3, :2]
            if np.cross(np.r_[c[1] - c[0], 0], np.r_[c[2] - c[0], 0])[2] < 0:
                c = c[::-1]
            T.append([len(V), len(V) + 1, len(V) + 2])
            V += [[x, y, base + z] for x, y in c]
    return np.array(V + [[0.0, 0.0, base]]), np.array(T)


class Parts(unittest.TestCase):
    def one(self, V, T):
        base = float(V[:, 2].min())
        parts = BP.parts_of(V, T, base)
        return parts, BP.check(parts, V, T, base)

    def test_gable_is_two_opposite_slopes(self):
        parts, c = self.one(*T10.gable_house())
        self.assertEqual(len(parts), 2)
        self.assertTrue(c["ok"])
        self.assertLess(c["p95_m"], 0.02)
        for p in parts:
            self.assertAlmostEqual(p["top"], 12.0, places=2)
            self.assertAlmostEqual(p["rise"], 5.0, places=2)
        np.testing.assert_allclose(sorted(p["down"][1] for p in parts), [-1.0, 1.0], atol=1e-6)

    def test_flat_steps(self):
        parts, c = self.one(*T10.step_building())
        self.assertEqual([(round(p["bot"], 2), round(p["top"], 2), p["rise"]) for p in parts], [(0, 8, 0), (0, 16, 0)])
        self.assertTrue(c["ok"])

    def test_bulkhead_stands_on_the_roof_and_a_light_well_stays_open(self):
        out, up = shapely.box(0, 0, 20, 20), shapely.box(4, 4, 8, 8)
        parts, c = self.one(*terraces([(out - up, 10.0), (up, 13.0)]))
        self.assertEqual([(round(p["bot"], 2), round(p["top"], 2)) for p in parts], [(0, 10), (10, 13)])
        self.assertAlmostEqual(shapely.Polygon(parts[0]["ring"]).area, 400.0, places=2)
        self.assertTrue(c["ok"])
        parts, c = self.one(*terraces([(out - up, 10.0), (up, 3.0)]))
        well = shapely.union_all([shapely.Polygon(p["ring"]) for p in parts if p["top"] > 9])
        self.assertAlmostEqual(well.area, 384.0, places=2)
        self.assertFalse(well.contains(shapely.Point(6, 6)))
        self.assertTrue(c["ok"])
        parts, c = self.one(*terraces([(out - up, 10.0)]))                 # (an open yard)
        self.assertAlmostEqual(sum(shapely.Polygon(p["ring"]).area for p in parts), 384.0, places=2)

    def test_wrong_parts_are_refused(self):
        V, T = T10.gable_house()
        base = float(V[:, 2].min())
        parts = BP.parts_of(V, T, base)
        self.assertFalse(BP.check(parts[:1], V, T, base)["ok"], "half the roof missing")
        turned = [dict(p, down=-p["down"]) for p in parts]
        self.assertFalse(BP.check(turned, V, T, base)["ok"], "sloping the wrong way")
        self.assertFalse(BP.check([dict(p, top=p["top"] + 0.6) for p in parts], V, T, base)["ok"], "too high")


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fwd = staticmethod(frame_forward(T2.FRAME))
        cls.back = staticmethod(BP.inverse(cls.fwd, *BP.frame_lonlat(T2.FRAME)))
        cls.shells = {k: (*mk(), "building") for k, (mk, _a) in T10.BUILDINGS.items()}
        cls.keys = {k: OSM for k in cls.shells}

    def test_frame_inverse(self):
        xy = np.array([[0.0, 0.0], [1500.0, -900.0], [-4000.0, 4000.0]])
        np.testing.assert_allclose(self.fwd(*self.back(xy)), xy, atol=2e-3)

    def test_round_trip_through_the_shard(self):
        cells, rep = BP.pack(self.shells, self.keys, self.back)
        self.assertEqual((rep["shells"], rep["exported"], rep["skipped"]), (4, 4, {}))
        got = 0
        for (x, y), recs in cells.items():
            with np.load(io.BytesIO(BP.shard_bytes(recs)), allow_pickle=False) as z:
                a = {k: z[k] for k in z.files}
            self.assertEqual(set(a), {"pt", "area", "nparts", "bot", "top", "rise", "dir", "pnv", "xy"})
            self.assertEqual(int(a["nparts"].sum()), len(a["top"]))
            self.assertEqual(int(a["pnv"].sum()), len(a["xy"]))
            own = np.repeat(np.repeat(np.arange(len(a["pt"])), a["nparts"]), a["pnv"])
            ll = (a["pt"][own].astype(np.int64) + a["xy"]) * BP.DEG
            xy = self.fwd(ll[:, 1], ll[:, 0])
            want = np.concatenate([V[:, :2] for V, _T, _p in self.shells.values()])
            d = np.abs(xy[:, None] - want[None]).max(axis=2).min(axis=1)
            self.assertLess(d.max(), 0.02, "every corner on a shell corner")
            for la, lo in a["pt"] * BP.DEG:
                self.assertEqual(BP.cell_of(lo, la), (x, y))
            got += len(a["pt"])
        self.assertEqual(got, 4)

    def test_direction_is_from_true_north(self):
        cells, _ = BP.pack({"f-bld-gable": self.shells["f-bld-gable"]}, self.keys, self.back)
        dirs = sorted(p["dir"] / 100 for p in next(iter(cells.values()))[0]["parts"])
        near = [min(abs(d - w) for w in (0.0, 180.0, 360.0)) for d in dirs]
        self.assertLess(max(near), 0.2)
        self.assertAlmostEqual(abs(dirs[1] - dirs[0]), 180.0, delta=0.2)

    def test_only_allowed_outline_sources(self):
        keys = dict(self.keys)
        keys["f-bld-tall"] = [["nl.3dbag", "x"]]
        keys["f-bld-low"] = OSM + [["private.survey", "y"]]
        keys["f-bld-step"] = []
        cells, rep = BP.pack(self.shells, keys, self.back)
        self.assertEqual(rep["exported"], 1)
        self.assertEqual(rep["skipped"], {"outline source not allowed": 3})

    def test_write(self):
        cells, rep = BP.pack(self.shells, self.keys, self.back)
        with tempfile.TemporaryDirectory(dir=os.environ.get("O3E_TEST_TMP")) as d:
            a, b = Path(d) / "a", Path(d) / "b"
            self.assertEqual(BP.write(a, cells, rep, "ab" * 32, "x"), BP.write(b, cells, rep, "ab" * 32, "x"), "same bytes")
            m = json.loads((a / "manifest.json").read_text())
            self.assertEqual(sum(c["buildings"] for c in m["cells"].values()), 4)
            for k, c in m["cells"].items():
                self.assertEqual((a / f"{k}.npz").stat().st_size, c["bytes"])
            text = (a / "manifest.json").read_text()
            self.assertFalse([k for k in [*self.shells, "way/1"] if k in text], "no ids")
            with self.assertRaises(BP.PackError):
                BP.write(a, cells, rep, "ab" * 32, "x")                    # (not empty)
            with self.assertRaises(BP.PackError):
                BP.write(Path(d) / "c", cells, rep, "ab" * 32, " ")        # (no credit)
            with self.assertRaises(BP.PackError):
                BP.write(Path(d) / "c", {}, rep, "ab" * 32, "x")
        with self.assertRaises(BP.PackError):
            BP.write(ROOT / "build" / "pack", cells, rep, "ab" * 32, "x")


class RealProducer(unittest.TestCase):
    def test_shells_of_the_lidar_producer(self):
        """The shells lidar_shapes itself writes (plane roofs fitted to a synthetic cloud) become accepted parts."""
        from compiler.tests import test_acc8 as A8
        A8.Bound.setUpClass()
        try:
            shells = LS.load_shapes(A8.Bound.tmp / "bind" / "building_shapes.json", A8.Bound.rel)
            self.assertTrue(shells)
            _c, rep = BP.pack(shells, {k: OSM for k in shells}, Pack_back())
            self.assertEqual(rep["exported"], len(shells), rep)
        finally:
            A8.Bound.tearDownClass()


class Command(unittest.TestCase):
    def test_the_command_writes_a_pack(self):
        """main() on a real shapes file and release; only the national grid lookup (furniture.georef) is stood in for."""
        import contextlib
        from unittest import mock
        from beamng import furniture
        from compiler.tests import test_acc8 as A8
        A8.Bound.setUpClass()
        try:
            shapes = A8.Bound.tmp / "bind" / "building_shapes.json"
            out = A8.Bound.tmp / "pack"
            keys = {k: (OSM, v[1]) for k, v in LS.building_identity(A8.Bound.rel).items()}
            loaded = LS.load_shapes(shapes, A8.Bound.rel)
            args = ["--release", str(A8.Bound.real.dir), "--shapes", str(shapes), "--out", str(out), "--credit", "synthetic"]
            text = io.StringIO()
            with mock.patch.object(furniture, "georef", lambda rel: (None, frame_forward(rel.frame), 0, "test")), \
                    mock.patch.object(LS, "building_identity", lambda rel: keys), \
                    mock.patch.object(LS, "load_shapes", lambda *a: loaded), contextlib.redirect_stdout(text):
                BP.main(args)
                with self.assertRaises(BP.PackError):
                    BP.main(args + ["--sha256", "00"])
            rep = json.loads(text.getvalue())
            self.assertEqual(rep["exported"], len(loaded))
            self.assertTrue((out / "manifest.json").is_file())
        finally:
            A8.Bound.tearDownClass()


def Pack_back():
    return BP.inverse(frame_forward(T2.FRAME), *BP.frame_lonlat(T2.FRAME))


if __name__ == "__main__":
    unittest.main()
