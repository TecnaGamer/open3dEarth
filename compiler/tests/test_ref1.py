"""REF-1 prototype tests (synthetic, always run): the reference-line road meshes every section on ONE station set, so
a deck/approach joint has no step BY CONSTRUCTION, judged with the delivered-artifact validator code
(compiler/validate/landing.deck_road_samples). Deliberately invalid fixtures show the same validator detects the
classic construction (independently generated deck and ground surfaces on the same plan nodes) and a shifted row.
Design: compiler/real/DESIGN_REF1.md. Run: <venv python> -I -B -m unittest compiler.tests.test_ref1
"""
import unittest

import numpy as np

from compiler.real.refline.core import RefLine, Road, Spline1D, const_spline
from compiler.validate import landing
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY


def _road():
    th = np.linspace(0.0, 1.0, 50)
    R = 180.0
    ref = RefLine(np.c_[R * np.sin(th), R * (1 - np.cos(th))], tol_m=0.05)       # curved deck
    L = ref.length
    s = np.linspace(0, L, 80)
    z = 2.0 + 6.0 * np.exp(-((s - L / 2) / 50.0) ** 2)                              # crest
    el = Spline1D.fit(s, z, np.ones(len(s)), 0, L, 5.0, 1.0)
    xf = Spline1D.fit(s, 0.04 * np.sin(s / L * np.pi), np.ones(len(s)), 0, L, 10.0, 1.0)  # varying superelevation
    road = Road(ref, el, xf, const_spline(0, L, -0.002), const_spline(0, L, 4.0), const_spline(0, L, 3.0),
                sections=[(0, 40.0, "road", 0, "a"), (40.0, L - 40.0, "deck", 1, "deck"), (L - 40.0, L, "road", 0, "b")])
    return road


def _features(road, zfun=None, shift_deck_row=0.0):
    must = sorted({x for s in road.sections for x in s[:2]})
    st = road.stations(0.0, road.ref.length, must=must)
    fr = road.lateral_fracs()
    G, T = road.grid(st, fr)
    out = []
    for (sa, sb, kind, level, name) in road.sections:
        i0, i1 = int(np.argmin(abs(st - sa))), int(np.argmin(abs(st - sb)))
        Gs = G.copy()
        if zfun is not None:
            Gs[..., 2] = zfun[kind](np.repeat(st[:, None], len(fr), 1), T)
        if kind == "deck" and shift_deck_row:
            Gs[i0, :, 2] += shift_deck_row
        V, Tr = Road.strip(Gs, i0, i1)
        out.append({"feature_id": f"f-{name}", "class": "road", "attrs": {"bgt_level": str(level)}, "V": V, "T": Tr})
    return out, st


def _max_step(feats):
    r = landing.deck_road_samples(scene_from_features(feats), DEFAULT_POLICY)
    return len(r[1]), (float(np.abs(r[1]).max()) if len(r[1]) else None)


class TestRefline(unittest.TestCase):
    def test_shared_rows_have_no_step(self):
        feats, st = _features(_road())
        n, mx = _max_step(feats)
        self.assertGreater(n, 10)                      # both joints are seen by the validator
        self.assertLess(mx, 1e-9)                      # float plane evaluation only (shipped quanta: 0.0)

    def test_independent_surfaces_are_detected(self):
        """Fail-first fixture: deck from one profile, approaches from another (0.2 m apart at the joint)."""
        road = _road()
        zd = lambda S, T: road.z(S, T)
        zg = lambda S, T: road.z(S, T) - 0.2
        feats, _ = _features(road, zfun={"deck": zd, "road": zg})
        n, mx = _max_step(feats)
        self.assertGreater(mx, 0.05)

    def test_shifted_row_is_detected(self):
        feats, _ = _features(_road(), shift_deck_row=0.06)
        self.assertGreater(_max_step(feats)[1], 0.05)

    def test_stations_include_section_bounds_and_bound_chord_error(self):
        road = _road()
        feats, st = _features(road)
        for s in (40.0, road.ref.length - 40.0):
            self.assertIn(s, st)
        self.assertLessEqual(np.diff(st).max(), 2.0 + 1e-9)
        # mid-station height error of the linear mesh vs the model stays within the declared z tolerance (+ margin)
        mid = 0.5 * (st[1:] + st[:-1])
        lin = 0.5 * (road.z(st[1:], np.zeros(len(mid))) + road.z(st[:-1], np.zeros(len(mid))))
        self.assertLess(np.abs(lin - road.z(mid, np.zeros(len(mid)))).max(), 0.004)

    def test_reference_line_roundtrip_and_paramPoly3(self):
        road = _road()
        s = np.array([5.0, 77.0, 150.0])
        t = np.array([2.5, -1.0, 0.3])
        s2, t2 = road.ref.st(road.ref.point(s, t))
        np.testing.assert_allclose(s2, s, atol=1e-5)
        np.testing.assert_allclose(t2, t, atol=1e-6)
        pieces = road.ref.param_poly3(0.001)
        self.assertLessEqual(max(p["dev_m"] for p in pieces), 0.001)
        self.assertAlmostEqual(sum(p["length"] for p in pieces), road.ref.length, places=6)

    def test_up_normals_and_outward_fascias(self):
        road = _road()
        must = sorted({x for s in road.sections for x in s[:2]})
        st = road.stations(0.0, road.ref.length, must=must)
        fr = road.lateral_fracs()
        G, _ = road.grid(st, fr)
        V, T = Road.strip(G, 0, len(st) - 1)
        P = V[T]
        self.assertTrue((np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, 2] > 0).all())
        for Vf, Tf in road.slab(G, 5, 30, 1.0)[1:]:
            P = Vf[Tf]
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            s_, t_ = road.ref.st(P.mean(1)[:, :2])
            self.assertTrue((np.sign(np.einsum("ij,ij->i", n[:, :2], road.ref.normal(s_))) == np.sign(t_)).all())


if __name__ == "__main__":
    unittest.main()
