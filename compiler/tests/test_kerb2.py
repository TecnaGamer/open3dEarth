"""KERB-2: kerbs on the integrated configuration (handoffs/KERB-2-final.md).

Root cause 1 (LOCAL-MEASURED, Rotterdam int3 + kerbs, exact gate ERROR, 3 x DOUBLE_OWNERSHIP steep tree|kerb and
streetlight|kerb): the instance siting (assets/instances.py, M3-V) tests exclusion by plan point-in-triangle hits, so a
vertical kerb wall (no plan area) is invisible to it, and a trunk / lamp-post proxy is placed straddling the kerb line.
The real BGT lamp post G0599.16fd... stood 3 cm from the kerb vertex; two AHN trees within 0.4 m.
Invariant: a PHYSICAL proxy keeps > T (exact-gate tolerance, 50 mm) plan gap from every kerb wall; ONE rule in _site
(near_kerb, exact segment distance, KERB_CLEAR_MM = PROXY_GAP_MM) used by every placement path; near_kerb sites are
relocated like on_carriageway sites. Without kerb features nothing changes (default output identical).

Fail-first: test_gate_rejects_the_real_placement reproduces the gate error with the real triangles;
test_old_rule_admits_it / test_site_reports_near_kerb fail on the pre-KERB-2 code (the ring probes miss a wall)."""
import types
import unittest

import numpy as np

from compiler.ownership_exact import validate
from compiler.real.assets import instances as I
from compiler.tests.fixtures_rca import FRAME, claim_m, rect


def feat(cls, verts, tris, **attrs):
    return types.SimpleNamespace(cls=cls, verts=np.asarray(verts, np.float64), tris=np.asarray(tris, np.int64),
                                 attrs=dict({"level": 0, "bgt_level": 0}, **attrs), lines=False)


def scene_feats(with_kerb=True, h=0.10):
    """Carriageway x < 0 (z 0), footway x > 0 (z h), kerb wall on x = 0 from y = -10 to 10 (faces the road, -x)."""
    road = rect(-6.0, -10.0, 0.0, 10.0, 0.0)
    foot = rect(0.0, -10.0, 4.0, 10.0, h)
    out = [feat("road", np.reshape(road, (-1, 3)), np.arange(6).reshape(2, 3), material="asphalt"),
           feat("footway", np.reshape(foot, (-1, 3)), np.arange(6).reshape(2, 3), material="paving_block")]
    if with_kerb:
        V = [(0.0, -10.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, h), (0.0, -10.0, h)]
        out.append(feat("kerb", V, [(0, 2, 1), (0, 3, 2)], material="kerb_stone", collision="physical"))
    return out


def kerb_tris(h=0.10):
    V = np.array([(0.0, -10.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, h), (0.0, -10.0, h)])
    return V[[[0, 2, 1], [0, 3, 2]]]


def proxy_tris(x, y, r, z0=-0.4, z1=3.0, rot_deg=-22.5):
    """Instance proxy (instances.prism_xyz), rotated about its axis so that one face is PARALLEL to the kerb wall x = 0
    (worst case for the gate: same-facing steep faces closer than T are one surface)."""
    v, t = I.prism_xyz(0.0, 0.0, z0, z1, r)
    a = np.radians(rot_deg)
    v = v @ np.array([[np.cos(a), np.sin(a), 0.0], [-np.sin(a), np.cos(a), 0.0], [0.0, 0.0, 1.0]])
    return (v + np.array([x, y, 0.0]))[t]


def gate(x, r):
    return validate([claim_m("f-kerb", "kerb", kerb_tris()), claim_m("f-p", "streetlight", proxy_tris(x, 0.0, r))],
                    [], FRAME)


# the real conflicting triangles (RD metres - (92320, 436322, 0); gate_diag on the failed int3+kerbs compile rot_k):
# BGT lamp post G0599.16fd016f... proxy face vs kerb wall G0599.170ade24...#kerb, same-facing, 17 mm apart
REAL_KERB = [[0.268, 0.9916, 1.0836], [1.36, 1.4596, 1.2439], [1.36, 1.4596, 1.0761]]
REAL_LAMP = [[1.3607, 1.4296, 0.7497], [1.3042, 1.4062, 0.7497], [1.3037, 1.4065, 6.1297]]


class KerbAwareSiting(unittest.TestCase):
    R = 0.08                                          # lamp post radius (POLE_DIAMETER_MM / 2)
    X_OLD = 0.01 + 0.08 * np.cos(np.radians(22.5))   # parallel face 10 mm in front of the wall (footway side)

    def test_gate_rejects_the_real_placement(self):
        """Fail-first evidence: the real lamp-post face and kerb-wall triangle -> exact gate DOUBLE_OWNERSHIP steep."""
        rep = validate([claim_m("f-kerb", "kerb", [REAL_KERB]), claim_m("f-pole", "streetlight", [REAL_LAMP])], [], FRAME)
        self.assertEqual(rep["status"], "ERROR")
        self.assertEqual([(e["code"], e["geometry"]) for e in rep["errors"]], [("DOUBLE_OWNERSHIP", "steep")])

    def test_gate_rejects_the_synthetic_old_placement(self):
        rep = gate(self.X_OLD, self.R)
        self.assertEqual(rep["status"], "ERROR")
        self.assertIn(("DOUBLE_OWNERSHIP", ("kerb", "streetlight")),
                      [(e["code"], tuple(sorted(e["classes"]))) for e in rep["errors"]])

    def test_old_rule_admits_it(self):
        """The plan-hit exclusion cannot see a vertical wall: before KERB-2 this site had no reason (None)."""
        G = I.Ground(scene_feats())
        self.assertIsNone(G.excluded(self.X_OLD, 0.0))
        for px, py in I._ring(self.X_OLD, 0.0, self.R + I.CLEAR_MM / 1000.0):
            self.assertIsNone(G.excluded(px, py))

    def test_site_reports_near_kerb(self):
        G = I.Ground(scene_feats())
        gf, z, why = I._site(G, self.X_OLD, 0.0, self.R)
        self.assertEqual(why, "near_kerb")
        self.assertIn("near_kerb", I.RELOCATABLE)

    def test_boundary_is_exact(self):
        """Admissible iff the plan distance to the wall >= r + KERB_CLEAR (no ring sampling)."""
        G = I.Ground(scene_feats())
        d = self.R + I.KERB_CLEAR_MM / 1000.0
        self.assertEqual(I._site(G, d - 1e-4, 0.0, self.R)[2], "near_kerb")
        self.assertIsNone(I._site(G, d + 1e-4, 0.0, self.R)[2])
        self.assertIsNone(I._site(G, d + 1e-4, 9.999, self.R)[2])     # near the wall end: segment distance, not line

    def test_admissible_site_passes_the_gate(self):
        """The whole invariant: any site _site admits next to a kerb is accepted by the exact gate."""
        G = I.Ground(scene_feats())
        for r in (0.06, self.R, 0.25, 0.5):
            x = r + I.KERB_CLEAR_MM / 1000.0 + 1e-4
            self.assertIsNone(I._site(G, x, 0.0, r)[2])
            rep = gate(x, r)
            self.assertEqual(rep["status"], "OK", (r, rep["errors"][:2]))

    def test_visual_only_items_are_not_moved(self):
        G = I.Ground(scene_feats())
        self.assertIsNone(I._site(G, 0.03, 0.0, 0.04, physical=False)[2])

    def test_no_kerb_features_no_change(self):
        """Default output identity: without kerb features the rule never fires (same reasons as before)."""
        G = I.Ground(scene_feats(with_kerb=False))
        self.assertIsNone(G.kerb_tree)
        self.assertIsNone(I._site(G, 0.03, 0.0, self.R)[2])
        self.assertEqual(I._site(G, -1.0, 0.0, self.R)[2], "on_carriageway")

    def test_carriageway_reason_takes_precedence(self):
        G = I.Ground(scene_feats())
        self.assertEqual(I._site(G, -0.03, 0.0, self.R)[2], "on_carriageway")


class SharedVoidFill(unittest.TestCase):
    """Root cause 2 (NOT fixed; see test_void_nodes_carry_one_surface) (LOCAL-MEASURED: with every kerb group forced flush, i.e. the two-domain ground alone, the
    Rotterdam int3 validators already show landing_steps FAIL 67 mm, ground_under_elevated 30 -> 54 m2, centreline
    54 -> 61): kerb-domains@1 filled a DTM void (under a deck) from each domain's OWN observed nodes, so two INFERRED
    surfaces metres apart met at the carriageway boundary (NW bridge node: G_C 3.12, G_R 5.38 m) and the band forced
    the difference into 1 m. Invariant: a height difference between the domains comes from observed nodes only; at a
    node observed in neither domain both TINs carry the shared fill (|G_C - G_R| <= 2 eps)."""
    P = {"drape_cell_mm": 2000, "terrain_fine_cell_mm": 500, "terrain_max_error_mm": 10, "terrain_mode": "adaptive",
         "terrain_mesh": "tin", "terrain_tin_step_mm": 8000, "road_grading_window_cells": 3, "kerbs": "dtm"}
    CAR = __import__("shapely").box(1010.1, 2000.0, 1018.1, 2032.0)

    def field(self):
        from compiler.real import terrain_adaptive
        from compiler.tests.test_m3t import BBOX, _dtm
        import shapely
        walk = shapely.box(1000.0, 2000.0, 1032.0, 2032.0).difference(self.CAR)

        def z(X, Y):                     # carriageway 2 m, embankment 5 m, deck shadow (void) across both
            v = np.where((X > 1010.1) & (X < 1018.1), 2.0, 5.0)
            return np.where((Y > 2012.0) & (Y < 2020.0), np.nan, v)
        return terrain_adaptive.prepare_field(_dtm(z), BBOX, self.P, [self.CAR, walk], [self.CAR])

    @unittest.expectedFailure
    def test_void_nodes_carry_one_surface(self):
        """KNOWN DEFECT of kerb-domains@1 (HEAD: |G_C - G_R| = 3.0 m at void nodes). Two shared-fill repairs were
        measured on Rotterdam (KERB-2 kvoid / kvoid2: sunk buildings 5 -> 1, bridge-end grade breaks 48 -> 37, but
        centreline 65 -> 73 / 76, drivable_slope 49 -> 148 / 128 features, landing 67 mm unchanged) and REVERTED: the
        two global domain TINs are a second terrain model; the redesign (kerbs as a local edit of the one default
        ground) must make this pass. Kept as the invariant the redesign has to meet."""
        f = self.field()
        ny, nx = f.zf.shape
        J, I = np.mgrid[0:ny, 0:nx]
        x, y = f.x0 + (I + 0.5) * f.fcell, f.y0 + (J + 0.5) * f.fcell
        void = f.inferred_f
        self.assertTrue(void.any())
        d = np.abs(f.tin_c.sample(x[void], y[void]) - f.tin_r.sample(x[void], y[void]))
        self.assertLessEqual(float(d.max()), 2 * f.eps + 1e-9)

    def test_observed_step_is_kept(self):
        """Observed nodes keep their own domain value (a real kerb / step outside the void is not smoothed)."""
        f = self.field()
        yy = np.array([2004.0, 2026.0])
        self.assertLess(abs(float(f.tin_c.sample(np.array([1014.0]), yy[:1])[0]) - 2.0), 0.011)
        self.assertLess(abs(float(f.tin_r.sample(np.array([1005.0]), yy[1:])[0]) - 5.0), 0.011)


if __name__ == "__main__":
    unittest.main()
