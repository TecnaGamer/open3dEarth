"""REF-2 tests (synthetic, always run): ONE reference-line owner per deck/approach group integrated into a feature list
(compiler/real/refline/integrate.py; design compiler/real/DESIGN_REF2.md).

Judged with the delivered-artifact validator code (compiler/validate/landing.deck_road_samples) and, where a frame is
needed, the exact ownership gate on shipped quanta. Fail-first / invalid fixtures: the classic construction
(independent deck and ground surfaces) shows a step the validator detects; an un-noded level-0 cut leaves T-junction
vertices that the boundary-insertion removes; a non-group deck overlapping the group is rejected, never merged.
Run: <venv python> -I -B -m unittest compiler.tests.test_ref2
"""
import unittest

import numpy as np
import shapely

from compiler.observations import Kind, Provenance
from compiler.real.refline import integrate as I
from compiler.real.refline.core import RefLine, Road, Spline1D, const_spline
from compiler.real.scene import SceneFeature
from compiler.validate import landing
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY

PROV = Provenance("test.src", "v1", "2026", "2026-12-03", "CC0-1.0", "test", ("test-fixture@1",), ())


def _road(L=200.0, deck=(60.0, 140.0), crest=6.0):
    ref = RefLine(np.c_[np.linspace(0, L, 50), 0.002 * (np.linspace(0, L, 50) - L / 2) ** 2], tol_m=0.05)
    L = ref.length
    s = np.linspace(0, L, 120)
    z = 1.0 + crest * np.exp(-((s - L / 2) / 30.0) ** 2)
    el = Spline1D.fit(s, z, np.ones(len(s)), 0, L, 5.0, 1.0)
    return Road(ref, el, const_spline(0, L, 0.02), const_spline(0, L, 0.0), const_spline(0, L, 4.0),
                const_spline(0, L, 3.0), sections=[(0.0, deck[0], "road", 0, "a"), (deck[0], deck[1], "deck", 1, "deck"),
                                                   (deck[1], L, "road", 0, "b")])


def _terrain(z=1.0, box=(-20.0, -30.0, 230.0, 60.0), cell=5.0):
    xs = np.arange(box[0], box[2] + 1e-9, cell)
    ys = np.arange(box[1], box[3] + 1e-9, cell)
    X, Y = np.meshgrid(xs, ys)
    V = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    n = len(xs)
    T = []
    for j in range(len(ys) - 1):
        for i in range(n - 1):
            a = j * n + i
            T += [[a, a + 1, a + n + 1], [a, a + n + 1, a + n]]
    return SceneFeature("test.terrain", "terrain-1", "terrain", Kind.INFERRED, V, np.array(T, np.int64),
                        {"bgt_level": 0, "material": "ground"}, PROV)


def _site(road, replace=()):
    return I.Site(site_id="s1", road=road, deck_level=1, replace=set(replace), piers=set(), prov=PROV)


def _steps(feats):
    r = landing.deck_road_samples(scene_from_features([{"feature_id": f.key, "class": f.cls, "V": f.verts,
                                                        "T": f.tris, "attrs": f.attrs} for f in feats]), DEFAULT_POLICY)
    return r[1]


class TestRef2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.road = _road()
        cls.ter = _terrain()
        cls.feats, cls.rels, cls.rep = I.integrate([cls.ter], [], {}, [_site(cls.road)], SceneFeature, I.Params())

    def test_group_accepted_and_landing_steps_zero(self):
        g = self.rep["refline"]["groups"]
        self.assertEqual(len(g), 1, self.rep["refline"])
        tops = [f for f in self.feats if f.attrs.get("refline_kind") in ("deck", "approach")]
        dz = _steps(tops)
        self.assertGreater(len(dz), 10)
        self.assertLess(float(np.abs(dz).max()), 1e-12)          # float interpolation rounding only (rows identical)

    def test_independent_profiles_are_detected(self):
        # fail-first: the classic construction (deck and approach from separate profiles on the same nodes)
        road = _road()
        tops = I.group_features(SceneFeature, _site(road), I.mesh_group(_site(road), I.SurfaceIndex([], (0, 0, 1, 1)),
                                                                       I.SurfaceIndex([], (0, 0, 1, 1)), I.Params()),
                                I.SurfaceIndex([], (0, 0, 1, 1)))
        bad = []
        for f in tops:
            if f.attrs.get("refline_kind") == "deck":
                V = f.verts.copy()
                V[:, 2] += 0.15                                      # an independent deck fit, 150 mm off
                f = SceneFeature(f.source_id, f.key, f.cls, f.kind, V, f.tris, f.attrs, f.prov)
            if f.attrs.get("refline_kind") in ("deck", "approach"):
                bad.append(f)
        self.assertGreater(float(np.abs(_steps(bad)).max()), 0.05)

    def test_ground_cut_conformed_and_area_conserved(self):
        ter = [f for f in self.feats if f.key == "terrain-1"][0]
        P = ter.verts[ter.tris]
        polys = shapely.polygons(P[:, :, :2])
        g = self.rep["refline"]["groups"][0]
        # no terrain triangle interior inside the contact region (area of overlap ~ 0)
        M = I.mesh_group(_site(_road()), I.SurfaceIndex([(self.ter.verts, self.ter.tris)], (-50, -50, 300, 100)),
                         I.SurfaceIndex([], (0, 0, 1, 1)), I.Params())
        ov = float(shapely.area(shapely.intersection(polys, M["C"])).sum())
        self.assertLess(ov, 1e-6)
        # area conservation: kept terrain + removed area == original terrain area
        orig = float(shapely.area(shapely.polygons(self.ter.verts[self.ter.tris][:, :, :2])).sum())
        self.assertAlmostEqual(float(shapely.area(polys).sum()) + g["level0_cut_mm2"] / 1e6, orig, places=2)
        # conformed vertices: terrain vertices on the refline outer edge take the edge height (road-first)
        conf = I.Conformer(M["conform_segs"], 1e-6)
        zc = conf.z(ter.verts[:, :2])
        on = np.isfinite(zc)
        self.assertGreater(int(on.sum()), 20)
        self.assertLess(float(np.abs(zc[on] - ter.verts[on, 2]).max()), 1e-9)
        self.assertIn("refline-conform@1", ter.prov.processing)

    def test_no_t_junctions_on_conformed_edge(self):
        # every conformed terrain vertex is also a vertex of the refline top (identical 3D vertex)
        ter = [f for f in self.feats if f.key == "terrain-1"][0]
        tops = np.concatenate([f.verts for f in self.feats if f.attrs.get("refline_kind") in ("deck", "approach")])
        M = I.mesh_group(_site(_road()), I.SurfaceIndex([(self.ter.verts, self.ter.tris)], (-50, -50, 300, 100)),
                         I.SurfaceIndex([], (0, 0, 1, 1)), I.Params())
        on = np.isfinite(I.Conformer(M["conform_segs"], 1e-6).z(ter.verts[:, :2]))
        topset = {tuple(v) for v in np.round(tops, 12)}
        miss = [tuple(v) for v in np.round(ter.verts[on], 12) if tuple(v) not in topset]
        self.assertEqual(miss, [])

    def test_insert_on_boundary_removes_t_junction(self):
        V = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0]], float)
        T = np.array([[0, 1, 2]])
        V2, T2 = I.insert_on_boundary(V, T, np.array([[1.0, 0.0, 0.0]]), 1e-6)
        self.assertEqual(len(T2), 2)
        self.assertAlmostEqual(float(shapely.area(shapely.polygons(V2[T2][:, :, :2])).sum()), 2.0)

    def test_overlapping_foreign_deck_rejects_group(self):
        # invalid fixture: a non-group deck at the same height overlapping the group's deck is NOT merged
        road = _road()
        s = np.linspace(80, 120, 20)
        xy = road.ref.xy(s)
        z = road.z(s, np.zeros(len(s)))
        V = np.r_[np.c_[xy + [0, -2], z], np.c_[xy + [0, 2], z]]
        n = len(s)
        T = np.array([[i, i + 1, n + i + 1] for i in range(n - 1)] + [[i, n + i + 1, n + i] for i in range(n - 1)])
        other = SceneFeature("test.deck", "deck-2", "bridge_structure", Kind.INFERRED, V, T, {"level": 1}, PROV)
        feats, _, rep = I.integrate([_terrain(), other], [], {}, [_site(road)], SceneFeature, I.Params())
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertEqual(rep["refline"]["rejected"][0]["conflicts"][0]["code"], "DECK_DECK_OVERLAP")
        self.assertTrue(any(f.key == "deck-2" for f in feats))
        self.assertTrue(any(f.key == "terrain-1" and "refline_cut_mm2" not in f.attrs for f in feats))

    def test_slab_clears_ground_and_abutments_on_transitions(self):
        slab = [f for f in self.feats if f.attrs.get("refline_kind") == "deck" and f.attrs.get("slab_runs")]
        self.assertTrue(slab)
        for f in slab:
            P = f.verts[f.tris]
            dn = I._tri_normals_z(P) < -1e-9
            self.assertTrue(dn.any())
            self.assertGreaterEqual(float(P[dn][:, :, 2].min()), 1.0 + 0.2 - 1e-6)    # terrain at z = 1.0, gap 0.2
        self.assertTrue([f for f in self.feats if f.attrs.get("refline_kind") == "abutment"])

    def test_deterministic(self):
        a = I.integrate([_terrain()], [], {}, [_site(_road())], SceneFeature, I.Params())
        b = I.integrate([_terrain()], [], {}, [_site(_road())], SceneFeature, I.Params())
        self.assertEqual(len(a[0]), len(b[0]))
        for fa, fb in zip(a[0], b[0]):
            self.assertEqual(fa.key, fb.key)
            self.assertTrue(np.array_equal(fa.verts, fb.verts) and np.array_equal(fa.tris, fb.tris))


if __name__ == "__main__":
    unittest.main()
