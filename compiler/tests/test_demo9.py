"""DEMO-9 tests: street details in the BeamNG adapter (compiler/adapters/beamng/DESIGN.md 14): tram rails, contact
wires, cantilever arms, photo-observed pollarded trees, and the lane clearance (obstruction) check.
Synthetic fixtures only (the DEMO-7 street release + two streetlights, a fake BGT spoor file, a fake OSM file, an
observation spec); the RD -> level georeference is replaced by a fixed shift (the real one is ortho.release_forward).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo9.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import street as ST  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo7 as T7  # noqa: E402

RD0 = np.array([1000.0, 2000.0])
LAMP = "sha256:" + "0a" * 32
TRACK_Y = 3.0
# (feature id, anchor, height mm): 3.5 m from the track and tall -> arm; 3.0 m but only 4 m tall -> no arm
LAMPS = [("f-lamp-1", (0.0, TRACK_Y + 3.5, 1.12), 9000), ("f-lamp-2", (60.0, TRACK_Y + 3.0, 1.12), 4000)]


def fake_forward(rel):
    return (lambda X, Y, H: np.stack([X - RD0[0], Y - RD0[1], H], axis=1)), [0, 0, 1, 1], "test shift"


def make_release(d: Path):
    d = T7.make_release(d)
    rows = []
    for fid, asset, a, yaw, s in T7.TREES:
        rows.append({"feature_id": fid, "class": "tree", "asset_id": asset,
                     "anchor_q": [int(v) for v in T2.FRAME.local_to_ecef_q(np.array([a]))[0]],
                     "yaw_mdeg": int(yaw * 1000), "scale_ppm": [int(v * 1e6) for v in s], "height_mm": 0,
                     "crown_diameter_mm": 0, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
                     "collision": "feature-proxy"})
    for fid, a, h in LAMPS:
        rows.append({"feature_id": fid, "class": "streetlight", "asset_id": LAMP,
                     "anchor_q": [int(v) for v in T2.FRAME.local_to_ecef_q(np.array([a]))[0]],
                     "yaw_mdeg": 0, "scale_ppm": [1000000, 1000000, int(h / 9.0 * 1000)], "height_mm": h,
                     "crown_diameter_mm": 0, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
                     "collision": "feature-proxy"})
    idx = [{"asset_id": T7.ROUND, "kind": "tree", "name": "tree_broadleaf_round"},
           {"asset_id": T7.COLUMNAR, "kind": "tree", "name": "tree_broadleaf_columnar"},
           {"asset_id": T7.BARE, "kind": "tree", "name": "tree_test"},
           {"asset_id": LAMP, "kind": "streetlight", "name": "streetlight_test"}]
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, T2.FRAME.to_record(), idx))
    PB, TB = T2._box(-0.16, 0.16, -0.16, 0.16, -0.3, 5.2)
    PR, TR_ = T7._ellipsoid(6.8, 3.0, 3.2)
    PC, TC = T7._ellipsoid(6.2, 1.5, 3.8)
    PL, TL = T2._box(-0.08, 0.08, -0.08, 0.08, -0.3, 9.0)
    (d / "assets.glb").write_bytes(T2._glb([(T7.ROUND, [(PB, TB, 0), (PR, TR_, 1)]),
                                            (T7.COLUMNAR, [(PB, TB, 0), (PC, TC, 1)]), (T7.BARE, [(PB, TB, 0)]),
                                            (LAMP, [(PL, TL, 2)])],
                                           [{"name": "o3e.mat.bark"}, {"name": "o3e.mat.foliage"},
                                            {"name": "o3e.mat.bark"}]))
    return d


def _line(lid, pts, functie="tram", eind=None, hl=0):
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(RD0 + p) for p in pts]},
            "properties": {"lokaal_id": lid, "functie": functie, "eind_registratie": eind,
                           "relatieve_hoogteligging": hl}}


def make_spec(d: Path, gauge="1435", bad_sha=False):
    d.mkdir(parents=True, exist_ok=True)
    spoor = {"type": "FeatureCollection", "features": [
        _line("t-along", [(-120.0, TRACK_Y), (120.0, TRACK_Y)]),
        _line("t-cross", [(-40.0, -4.5), (-20.0, 4.5)]),                  # crosses the driven lane
        _line("t-old", [(-100.0, -3.0), (100.0, -3.0)], eind="2020-01-01"),   # historic version: ignored
        _line("t-bridge", [(-100.0, -4.0), (100.0, -4.0)], hl=1),             # not at grade: ignored
        _line("t-train", [(-100.0, 4.5), (100.0, 4.5)], functie="trein")]}    # not a tram: ignored
    osm = {"elements": [{"type": "way", "tags": {"railway": "tram", "gauge": gauge,
                                                  "electrified": "contact_line"}}]}
    (d / "spoor.geojson").write_text(json.dumps(spoor))
    (d / "osm.json").write_text(json.dumps(osm))
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    spec = {"kind": ST.SPEC_KIND,
            "sources": {"bgt_spoor": {"path": "spoor.geojson", "sha256": "0" * 64 if bad_sha else
                                      sha(d / "spoor.geojson"), "licence": "CC0-1.0"},
                        "osm_street": {"path": "osm.json", "sha256": sha(d / "osm.json"), "licence": "ODbL-1.0"}},
            "observations": {"pollarded_trees": {"label": "OBSERVED (photo)", "images": [{"id": "123"}],
                                                 "match_radius_m": 1.0,
                                                 "trees": [{"rd_xy": list(RD0 + [50.3, 12.2])},
                                                           {"rd_xy": list(RD0 + [140.0, 40.0])}]}}}
    (d / "street.json").write_text(json.dumps(spec))
    return d / "street.json"


def files(out):
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}


def nodes_by(out, prefix):
    return np.concatenate([nd["tris"] + pos for pos, nd in T7.nodes(out) if nd["name"].startswith(prefix + "_")] or
                          [np.zeros((0, 3, 3))])


class Demo9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo9_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.rel = make_release(cls.tmp / "rel")
        cls.tex = T7.make_foliage(cls.tmp / "tex")
        cls.spec = make_spec(cls.tmp / "spec")
        q = lambda *a: None
        with mock.patch.object(ST, "release_forward", fake_forward):
            cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", cls.tex, log=q, write_zip=False)
            cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                             street=cls.spec)
            cls.on2 = B.build(cls.rel, cls.tmp / "on2", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                              street=cls.spec)
            cls.ontr = B.build(cls.rel, cls.tmp / "ontr", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                               street=cls.spec, trees=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_package_passes_with_clearance_check(self):
        ck = self.on["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"])
        self.assertTrue(ck["route"]["obstruction"]["pass"])
        self.assertNotIn("obstruction", self.off["check"]["route"])

    def test_default_path_byte_identical_and_untouched(self):
        with mock.patch.object(ST, "Street", side_effect=AssertionError("called")), \
                mock.patch.object(CK, "route_obstruction", side_effect=AssertionError("called")):
            B.build(self.rel, self.tmp / "off2", self.tmp / "route.json", self.tex, log=lambda *a: None,
                    write_zip=False)
        self.assertEqual(files(self.tmp / "off"), files(self.tmp / "off2"))
        self.assertNotIn("street", self.off)

    def test_collision_identical_rails_cannot_bump(self):
        col = lambda out: sorted((tuple(pos), nd["material"], nd["tris"].round(4).tobytes())
                                 for pos, nd in T7.nodes(out) if nd["name"] == D.COLLISION_NODE)
        self.assertEqual(col(self.tmp / "off"), col(self.tmp / "on"))
        self.assertEqual(self.off["check"]["route"]["lines"], self.on["check"]["route"]["lines"])

    def test_deterministic(self):
        self.assertEqual(files(self.tmp / "on"), files(self.tmp / "on2"))

    def test_rails_follow_data_and_sit_on_surface(self):
        R = nodes_by(self.tmp / "on", "o3e_v_street_rail")
        G = nodes_by(self.tmp / "on", "o3e_v_street_groove")
        self.assertGreater(len(R), 0)
        self.assertGreater(len(G), 0)
        V = np.concatenate([R, G]).reshape(-1, 3)
        along = V[(np.abs(V[:, 0]) < 110) & (np.abs(V[:, 0] + 30) > 15)]          # away from the crossing track
        along = along[np.abs(along[:, 1] - TRACK_Y) < 1.0]
        off = np.abs(along[:, 1] - TRACK_Y)
        g2 = ST.GAUGE_DEFAULT_M / 2
        self.assertAlmostEqual(off.max(), g2 + ST.HEAD_W_M, delta=0.002)
        self.assertAlmostEqual(off.min(), g2 - ST.GROOVE_W_M - ST.LIP_W_M, delta=0.002)
        # ignored lines (historic, elevated, train) draw nothing
        far = V[(np.abs(V[:, 0]) < 100) & (np.abs(V[:, 0] + 30) > 15)]
        self.assertFalse(np.any(np.abs(far[:, 1] + 3.0) < 0.9) or np.any(np.abs(far[:, 1] + 4.0) < 0.9)
                         or np.any(np.abs(far[:, 1] - 4.5) < 0.05))
        # lift above the delivered floor: road z 1.0 (synthetic release); every rail vertex exactly lifted
        on_road = V[np.abs(V[:, 1]) < 4.9]
        self.assertTrue(np.allclose(on_road[:, 2], 1.0 + ST.RAIL_LIFT_M, atol=1e-3))
        self.assertTrue(np.all(np.cross(R[:, 1] - R[:, 0], R[:, 2] - R[:, 0])[:, 2] > 0))   # up-facing
        self.assertGreater(self.on["street"]["tracks"]["runs"], 1)                           # the crossing track too

    def test_wire_height_and_arms(self):
        W = nodes_by(self.tmp / "on", "o3e_v_street_wire").reshape(-1, 3)
        self.assertGreater(len(W), 0)
        ctr = W[np.abs(W[:, 1] - TRACK_Y) < 0.1]
        self.assertTrue(np.allclose(ctr[:, 2].mean(), 1.0 + ST.WIRE_H_M, atol=0.02))
        st = self.on["street"]["tracks"]
        self.assertEqual(st["arms"], 1)               # f-lamp-1 only
        self.assertEqual(st["masts_too_low"], 1)      # f-lamp-2 is 4 m tall
        steel = nodes_by(self.tmp / "on", "o3e_v_street_steel").reshape(-1, 3)
        arm = steel[(steel[:, 2] > 1.0 + ST.WIRE_H_M) & (np.abs(steel[:, 0]) < 0.5)]
        self.assertGreater(len(arm), 0)
        self.assertLess(arm[:, 1].min(), TRACK_Y)     # reaches over the track

    def test_pollard_replaces_observed_tree_only(self):
        p = self.on["street"]["pollards"]
        self.assertEqual((p["observed"], p["matched"], p["unmatched"], p["drawn"]), (2, 1, 1, 1))
        on, off = nodes_by(self.tmp / "on", "o3e_v_bark"), nodes_by(self.tmp / "off", "o3e_v_bark")
        near = lambda X, x, y: X[np.linalg.norm(X.mean(axis=1)[:, :2] - [x, y], axis=1) < 4]
        self.assertGreater(len(near(on, 50, 12)), 10 * len(near(off, 50, 12)))
        self.assertEqual(len(near(on, 20, 12)), len(near(off, 20, 12)))              # other trees untouched
        fol = lambda out: [nd for pos, nd in T7.nodes(out) if nd["name"].startswith("o3e_v_foliage")]
        f_on = np.concatenate([nd["tris"] + pos for pos, nd in T7.nodes(self.tmp / "on")
                               if nd["name"].startswith("o3e_v_foliage")])
        self.assertFalse(np.any(np.linalg.norm(f_on.mean(axis=1)[:, :2] - [50, 12], axis=1) < 4))
        self.assertTrue(fol(self.tmp / "off"))
        top = near(on, 50, 12)[:, :, 2].max()
        self.assertLessEqual(top, 1.12 + 6.8 + 3.2 + 0.05)                          # within the released crown top

    def test_pollard_with_trees_gets_leaves_and_is_not_also_a_leaf_card_tree(self):
        self.assertEqual(self.ontr["trees"]["trees"], 2)                             # 3 crowned trees - 1 pollard
        L = nodes_by(self.tmp / "ontr", "o3e_v_tree_leaves")
        self.assertTrue(np.any(np.linalg.norm(L.mean(axis=1)[:, :2] - [50, 12], axis=1) < 4))

    def test_readme_and_report_labels(self):
        txt = (self.tmp / "on" / "README.md").read_text()
        for w in ("INVENTED", "HYPOTHESIS", "PHOTO OBSERVATION", "ESTIMATE", "NO collision", "ODbL", "CC0"):
            self.assertIn(w, txt)
        self.assertNotIn("Street details", (self.tmp / "off" / "README.md").read_text())


class Demo9FailClosed(unittest.TestCase):
    def setUp(self):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="demo9f_", dir=base))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sha_mismatch_refused(self):
        with self.assertRaises(ST.StreetError):
            ST.load_spec(make_spec(self.tmp / "s", bad_sha=True))

    def test_unknown_gauge_refused(self):
        rel = make_release(self.tmp / "rel")
        from beamng.release import Release
        with mock.patch.object(ST, "release_forward", fake_forward), self.assertRaises(ST.StreetError):
            ST.Street(Release(rel), make_spec(self.tmp / "s", gauge="1000"), np.zeros((2, 3)), np.zeros(2))


class ObstructionCheck(unittest.TestCase):
    """The clearance check must DETECT deliberately invalid fixtures and ignore legitimate surroundings."""

    @staticmethod
    def _route():
        lane = np.array([[x, 0.0, 0.0] for x in np.linspace(0, 100, 11)])
        return {"lane": lane.tolist(), "s": np.linspace(0, 100, 11).tolist()}

    @staticmethod
    def _floor():
        P, T = T2._grid(-10, 110, -6, 6, 0.0)
        return P[T]

    def _run(self, *boxes):
        tris = [self._floor()] + [T2._box(*b)[0][T2._box(*b)[1]] for b in boxes]
        allt = np.concatenate(tris)
        g = CK.Ground(allt)
        return CK.route_obstruction(allt, None, g, self._route())

    def test_clear_lane_passes(self):
        self.assertTrue(self._run()["pass"])

    def test_detects_bollard_in_lane(self):
        r = self._run((50.0, 50.2, 0.3, 0.5, 0.0, 1.0))
        self.assertFalse(r["pass"])
        self.assertAlmostEqual(r["hits"][0]["s_m"], 50.0, delta=0.5)

    def test_detects_wall_across_lane(self):                  # large triangles, no vertex inside the envelope
        self.assertFalse(self._run((70.0, 70.3, -5.0, 5.0, 0.0, 3.0))["pass"])

    def test_detects_low_overhang(self):                      # a beam at 1.5-1.8 m over the lane
        self.assertFalse(self._run((30.0, 31.0, -5.0, 5.0, 1.5, 1.8))["pass"])

    def test_ignores_pole_beside_lane_kerb_and_high_wire(self):
        r = self._run((40.0, 40.2, 1.4, 1.6, 0.0, 8.0),       # pole 1.4 m to the side
                      (10.0, 90.0, 1.0, 1.3, 0.0, 0.12),       # kerb 12 cm high at 1.0 m
                      (20.0, 80.0, -0.01, 0.01, 5.9, 5.92))    # wire 5.9 m up
        self.assertTrue(r["pass"], r["hits"][:3])


class Units(unittest.TestCase):
    def test_tram_lines_filter(self):
        g = {"features": [_line("a", [(0, 0), (1, 0)]), _line("b", [(0, 0), (1, 0)], eind="x"),
                          _line("c", [(0, 0), (1, 0)], hl=-1), _line("d", [(0, 0), (1, 0)], functie="trein"),
                          _line("e", [(0, 0), (1, 0)], functie="sneltram")]}
        self.assertEqual([k.split("#")[0] for k, _ in ST.tram_lines(g)], ["a", "e"])

    def test_polytube_faces_outward(self):
        P = np.array([[0.0, 0, 5], [2.0, 0, 5], [4.0, 0, 5]])
        V, T, N = ST.polytube(P, 0.01, 4)
        fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        cen = V[T].mean(axis=1)
        radial = cen - np.column_stack([cen[:, 0], np.zeros(len(cen)), np.full(len(cen), 5.0)])
        self.assertTrue(np.all((fn * radial).sum(axis=1) > 0))


if __name__ == "__main__":
    unittest.main()
