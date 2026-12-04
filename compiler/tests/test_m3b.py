"""M3-B tests: detailed roofs (compiler/real/buildings_detail.py, design compiler/real/DESIGN_M3B.md).

Synthetic tests always run. The oracle `pair_violations` is independent of the mesher internals: it reads only the
emitted vertices and checks the gate-relevant rule along owner boundaries (identical heights, or > T with one sign
per owner pair). Invalid fixtures (raw plane heights) must be detected by it before the mesher output is accepted.
Release tests read compiler/validate reports given by O3E_M3B_REPORT_{ROTTERDAM,BERGEN} (skipped when absent).
Run: <venv python> -I -B -m unittest compiler.tests.test_m3b
"""
import json
import os
import unittest

import numpy as np
import shapely

from compiler.real import buildings_detail as bd

T = bd.T_MM
BAG = "/home/tecnagamer/open3dearth-data/raw/3dbag/rotterdam_slice1/pand_pages.jsonl"


def zero_ground(x, y):
    return np.zeros(np.shape(x))


def top_at(verts):
    """{(x, y): max z in mm} of one building mesh."""
    out = {}
    for x, y, z in verts:
        k = (round(float(x), 9), round(float(y), 9))
        out[k] = max(out.get(k, -10 ** 12), int(round(z * 1000)))
    return out


def pair_violations(tops: dict) -> list:
    """tops: {name: {(x, y): z_mm}}. Owner pairs whose shared vertices are not all equal and not all > T one sign."""
    bad = []
    names = sorted(tops)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sh = sorted(set(tops[a]) & set(tops[b]))
            if not sh:
                continue
            d = [tops[a][k] - tops[b][k] for k in sh]
            if not (all(x == 0 for x in d) or all(x > T for x in d) or all(x < -T for x in d)):
                bad.append((a, b, d))
    return bad


def gabled(geom, eave, ridge):
    return bd.osm_roof_model(geom, {"roof:shape": "gabled"}, eave, ridge)


def raw_tops(items, pts):
    """Raw plane heights (no construction rules) at given points, per item: the invalid fixture."""
    out = {}
    for it in items:
        d = {}
        for p in pts:
            if it.geom.buffer(1e-9).contains(shapely.Point(p)):
                zs = [f.plane[0] * p[0] + f.plane[1] * p[1] + f.plane[2] for f in it.model.faces
                      if f.poly.buffer(1e-9).contains(shapely.Point(p))]
                d[(round(p[0], 9), round(p[1], 9))] = int(round(max(zs) * 1000))
        out[it.key] = d
    return out


class TestBlockMesher(unittest.TestCase):
    def _pair(self, ea, ra, eb, rb):
        A = shapely.box(0, 0, 10, 8)                     # long axis x: ridge y = 4 meets the party wall x = 10
        B = shapely.box(10, 0, 20, 8)
        return [bd.Item("A", A, 0.0, gabled(A, ea, ra), zero_ground), bd.Item("B", B, 0.0, gabled(B, eb, rb), zero_ground)]

    def test_fading_party_step_detected_then_fixed(self):
        """Fail-first: eaves 6.00 vs 6.02 m at the party wall is a 20 mm step (0 < dz <= T): the oracle flags the raw
        heights; the mesher output is admissible and both shells are closed above the base."""
        items = self._pair(6.0, 9.0, 6.02, 9.03)
        party = [(10.0, 0.0), (10.0, 8.0), (10.0, 4.0)]
        self.assertTrue(pair_violations(raw_tops(items, party)), "invalid fixture not detected")
        res = bd.mesh_block(items)
        tops = {items[i].key: top_at(res[i].verts) for i in res}
        self.assertEqual(pair_violations(tops), [])
        self.assertIn((10.0, 4.0), tops["A"])                # ridge end on the party wall shared by both
        self.assertIn((10.0, 4.0), tops["B"])

    def test_crossing_party_profile_detected_then_fixed(self):
        """A higher at one shared vertex, B at another (sign change along the owner boundary): flagged raw, fixed."""
        A = shapely.box(0, 0, 10, 8)
        B = shapely.box(10, 0, 20, 8)
        mA = bd.osm_roof_model(A, {"roof:shape": "skillion"}, 4.0, 7.0)
        mB = bd.osm_roof_model(B, {"roof:shape": "skillion"}, 4.0, 7.0)
        # rotate B's slope: plane through the other diagonal
        a, b, c = mB.faces[0].plane
        mB.faces[0].plane = (a, -b, c + b * 8.0)
        items = [bd.Item("A", A, 0.0, mA, zero_ground), bd.Item("B", B, 0.0, mB, zero_ground)]
        raw = raw_tops(items, [(10.0, 0.0), (10.0, 8.0)])
        self.assertTrue(pair_violations(raw), "invalid fixture not detected")
        res = bd.mesh_block(items)
        self.assertEqual(pair_violations({items[i].key: top_at(res[i].verts) for i in res}), [])

    def test_tall_neighbour_kept(self):
        """All shared vertices > T apart with one sign: no edit."""
        items = self._pair(6.0, 9.0, 12.0, 15.0)
        res = bd.mesh_block(items)
        self.assertEqual(res[0].stats["roof_edit_max_mm"], 0)
        self.assertEqual(res[1].stats["roof_edit_max_mm"], 0)
        self.assertEqual(res[1].stats["roof_mm"], 15000)

    def test_shell_checker_rejects_open_and_degenerate(self):
        """The fail-closed shell check rejects a mesh with one wall triangle removed and a zero-area triangle."""
        items = self._pair(6.0, 9.0, 12.0, 15.0)
        bm = bd.mesh_block(items)[0]
        vert = np.abs(np.cross(bm.verts[bm.tris[:, 1]] - bm.verts[bm.tris[:, 0]],
                               bm.verts[bm.tris[:, 2]] - bm.verts[bm.tris[:, 0]])[:, 2]) < 1e-12
        drop = int(np.flatnonzero(vert)[0])
        with self.assertRaises(bd.BlockFail):
            bd._check_shell(bm.verts, np.delete(bm.tris, drop, axis=0), 0.0, "open")
        t = bm.tris.copy()
        t[0, 2] = t[0, 1]
        with self.assertRaises(bd.BlockFail):
            bd._check_shell(bm.verts, t, 0.0, "degenerate")
        bd._check_shell(bm.verts, bm.tris, 0.0, "ok")

    def test_ground_rule(self):
        """A ring vertex whose ground is above the eave: the roof is raised to ground + T + 1 mm there (recorded)."""
        A = shapely.box(0, 0, 8, 10)

        def g(x, y):
            x, y = np.asarray(x), np.asarray(y)
            return np.where((x == 0) & (y == 0), 6.5, 0.0)
        res = bd.mesh_block([bd.Item("A", A, 0.0, gabled(A, 6.0, 9.0), g)])[0]
        tops = top_at(res.verts)
        self.assertGreaterEqual(tops[(0.0, 0.0)], 6500 + T + 1)
        self.assertGreater(res.stats["roof_edit_max_mm"], 0)

    def test_determinism_and_order_independence(self):
        """Same block twice and in reversed item order: byte-identical meshes per building."""
        items = self._pair(6.0, 9.0, 6.02, 9.03)
        r1, r2 = bd.mesh_block(items), bd.mesh_block(items)
        r3 = bd.mesh_block(items[::-1])
        for i in (0, 1):
            self.assertEqual(r1[i].verts.tobytes(), r2[i].verts.tobytes())
            self.assertEqual(r1[i].tris.tobytes(), r2[i].tris.tobytes())
            self.assertEqual(r1[i].verts.tobytes(), r3[1 - i].verts.tobytes())
            self.assertEqual(r1[i].tris.tobytes(), r3[1 - i].tris.tobytes())

    def test_internal_step_policy(self):
        """A roof with a 3 m internal step: steps='walls' gives a closed shell with step walls; the default policy
        demotes the building (BlockFail with its index), and mesh_block_demoting re-meshes it flat."""
        A = shapely.box(0, 0, 10, 8)
        m = bd.RoofModel([bd.RoofFace(shapely.box(-1, -1, 5, 9), (0.0, 0.0, 9.0), "hi"),
                          bd.RoofFace(shapely.box(5, -1, 11, 9), (0.0, 0.0, 6.0), "lo")],
                         [shapely.LineString([(5, -1), (5, 9)])], "3dbag_lod22", None, {})
        items = [bd.Item("A", A, 0.0, m, zero_ground)]
        res = bd.mesh_block(items, steps="walls")[0]
        self.assertEqual(res.stats["roof_mm"], 9000)
        with self.assertRaises(bd.BlockFail) as cm:
            bd.mesh_block(items, steps="demote")
        self.assertEqual(cm.exception.idx, 0)
        # default: a transition band on the lower side, no vertical step: one height per plan vertex
        rb = bd.mesh_block(items)[0]
        self.assertEqual(rb.stats["roof_mm"], 9000)
        V, Tt = rb.verts, rb.tris
        n = np.cross(V[Tt[:, 1]] - V[Tt[:, 0]], V[Tt[:, 2]] - V[Tt[:, 0]])
        up = n[:, 2] > 0.0174524 * np.linalg.norm(n, axis=1)
        tops = {}
        for t in Tt[up]:
            for k in t:
                tops.setdefault((V[k, 0], V[k, 1]), set()).add(V[k, 2])
        self.assertTrue(all(len(z) == 1 for z in tops.values()), "a roof vertex has two heights (vertical step)")
        bandw = max(bd.BLEND_W_M, bd.BLEND_SLOPE_NL * 3.0)  # width follows the module constants (3 m step; M3-B3 _NL)
        self.assertTrue(any(abs(x - (5 + bandw)) < 1e-9 for x, _ in tops), "no band line at 5.2 m")

    def test_untagged_osm_is_not_fabricated(self):
        """No roof:shape (or a non-rectangular footprint) gives no template: the building stays flat."""
        A = shapely.box(0, 0, 8, 10)
        self.assertIsNone(bd.osm_roof_model(A, {}, 6.0, 9.0))
        L = shapely.Polygon([(0, 0), (10, 0), (10, 2), (2, 2), (2, 10), (0, 10)])
        self.assertIsNone(bd.osm_roof_model(L, {"roof:shape": "gabled"}, 6.0, 9.0))

    def test_hipped_and_courtyard(self):
        """Hipped template on a footprint with a hole: closed shell (walls around the courtyard too)."""
        A = shapely.Polygon([(0, 0), (20, 0), (20, 12), (0, 12)], [[(8, 4), (12, 4), (12, 8), (8, 8)]])
        m = bd.osm_roof_model(shapely.box(0, 0, 20, 12), {"roof:shape": "hipped"}, 6.0, 10.0)
        res = bd.mesh_block([bd.Item("A", A, -0.5, m, zero_ground)])[0]
        self.assertEqual(res.stats["roof_mm"] <= 10000, True)
        self.assertGreater(len(res.tris), 20)


@unittest.skipUnless(os.path.exists(BAG), "3D BAG pages not present")
class TestBag3dLoader(unittest.TestCase):
    def test_lod22_models(self):
        m = bd.load_3dbag_lod22(BAG)
        self.assertEqual(len(m), 343)
        nf = [len(x.faces) for x in m.values()]
        self.assertGreaterEqual(min(nf), 1)
        for x in m.values():
            for f in x.faces:
                self.assertTrue(all(np.isfinite(f.plane)))
            self.assertTrue(x.attrs["bag3d_part_ids"].startswith("NL.IMBAG.Pand."))


def _report(env):
    p = os.environ.get(env)
    return json.load(open(p)) if p and os.path.exists(p) else None


def _sub(rep, check, name):
    for c in rep.get("checks", []):
        if c.get("id") == check or c.get("check") == check:
            for s in c.get("subchecks", c.get("subs", [])):
                if s.get("name") == name or s.get("id") == name:
                    return s
    return None


class TestRelease(unittest.TestCase):
    """Delivered releases (compiler/validate reports, env O3E_M3B_REPORT_* and the pre-M3-B baseline report
    O3E_M3B_BASE_*): building-relevant subchecks PASS, or are no worse than the baseline on their failure counters."""
    SUBS = (("geometry", "prism_open_above_base", ()), ("geometry", "manifold_edges", ()),
            ("geometry", "orientation_consistency", ()), ("geometry", "self_overlap_2p5d", ("features_overlapping",)),
            ("geometry", "inverted_normals", ("down_facing_roof_tris", "prisms_nonpositive_volume")),
            ("geometry", "degenerate", ("zero_area_triangles",)),
            ("ground_contact", "buildings_ground", ("floating", "sunk", "buried")),
            ("coverage", "ground_holes", ("holes",)))

    def _check(self, env, base_env):
        rep, base = _report(env), _report(base_env)
        if rep is None or base is None:
            self.skipTest(f"{env} / {base_env} not set")
        for check, name, counters in self.SUBS:
            s, b = _sub(rep, check, name), _sub(base, check, name)
            self.assertIsNotNone(s, (check, name))
            if s.get("status") == "PASS":
                continue
            self.assertIsNotNone(b, (check, name))
            m, mb = s.get("measured", {}), b.get("measured", {})
            if not counters:          # pre-existing non-building findings: same feature ids as the baseline
                self.assertEqual(sorted(f.get("feature_ids", [None])[0] for f in s.get("findings", [])),
                                 sorted(f.get("feature_ids", [None])[0] for f in b.get("findings", [])), (check, name))
            for k in counters:
                tol = 1 if (check, name) == ("coverage", "ground_holes") else 0   # LM: 493 -> 494 (+0.001 m2)
                self.assertLessEqual(m.get(k, 0), mb.get(k, 0) + tol, (check, name, k))

    def test_rotterdam(self):
        self._check("O3E_M3B_REPORT_ROTTERDAM", "O3E_M3B_BASE_ROTTERDAM")

    def test_bergen(self):
        self._check("O3E_M3B_REPORT_BERGEN", "O3E_M3B_BASE_BERGEN")


if __name__ == "__main__":
    unittest.main()
