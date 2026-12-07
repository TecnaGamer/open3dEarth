"""DETAIL-2 tests: sloped/crowned delivered parents, parent-keyed incremental tiles, recessed manhole cover.
Synthetic parents only. Run: O3E_TEST_TMP=... $PY -I -B -m unittest discover -s compiler/tests -t . -p test_detail2.py"""
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

from compiler.real.detail import build as B
from compiler.real.detail import model as M
from compiler.real.detail import parent as P

PID = "f-road-2"
EV = {"existence": "PROCEDURAL", "position": "PROCEDURAL", "geometry": "PROCEDURAL", "material": "INFERRED"}
RMH = "o3e.asset.manhole_cover_600_recessed@1"
MH = "o3e.asset.manhole_cover_600@1"
Q = M.mm_to_q


def flat(x, y):
    return 0


def slope(x, y):                       # 8 % along, 3 % across (mm in, mm out)
    return x * 8 // 100 + y * 3 // 100


def crown(x, y):                       # 4 % along + 2.5 % crossfall to both sides of the ridge y = 3000
    return x * 4 // 100 - abs(y - 3000) * 25 // 1000


def twisted(x, y):                     # crossfall rolling from -4 % to +4 % along the strip
    return (y - 3000) * (x - 8000) // 200000


def strip(f, nx=16, ys=(0, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000), dx=1000, flip=False):
    """Road-like triangle strip, stations every dx mm; returns (verts int q, tris)."""
    verts = [(Q(i * dx), Q(y), Q(f(i * dx, y))) for i in range(nx + 1) for y in ys]
    n, tris = len(ys), []
    for i in range(nx):
        for j in range(n - 1):
            a, b, c, d = i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1
            tris += [(a, b, d), (b, c, d)] if flip else [(a, b, c), (a, c, d)]
    return verts, tris


def pothole(s=6000, t=3000, depth=80, R=350, slot=0):
    return M.Pothole(PID, M.local_key(s, t, slot), s, t, R, R * 4 // 7, depth, 150, 15, EV, "synthetic fixture")


def cover(s=11000, t=3200, recess=20, asset=RMH):
    return M.Placement(PID, M.local_key(s, t), asset, s, t, 0, EV, "synthetic fixture", recess_mm=recess)


def scene(f=crown, potholes=None, placements=None, mesh=None, **kw):
    v, t = mesh or strip(f, **kw)
    return P.ParentScene(PID, P.ParentMesh(v, t), [pothole()] if potholes is None else potholes,
                         [cover()] if placements is None else placements)


def codes(exc):
    return sorted({e[0] for e in exc.args[0]})


def directed_edges(tri_arrays):
    c = Counter()
    for tris in tri_arrays:
        for tri in tris:
            p = [tuple(int(a) for a in v) for v in tri]
            for i in range(3):
                c[(p[i], p[(i + 1) % 3])] += 1
    return c


class Sampler(unittest.TestCase):
    def test_sampler_is_the_delivered_triangles_not_a_bilinear_resample(self):
        quad = [(0, 0, Q(1000)), (Q(1000), 0, 0), (Q(1000), Q(1000), 0), (0, Q(1000), 0)]
        a = P.ParentMesh(quad, [(0, 1, 2), (0, 2, 3)])
        b = P.ParentMesh(quad, [(0, 1, 3), (1, 2, 3)])
        mid = (Q(500), Q(500))
        self.assertEqual(a.z(*mid), Q(500))                      # diagonal through the raised corner
        self.assertEqual(b.z(*mid), 0)
        self.assertNotEqual(a.digest, b.digest)
        self.assertIsNone(a.z(Q(1001), 0))

    def test_tie_rule_and_canonical_order(self):
        v, t = strip(crown)
        a = P.ParentMesh(v, t)
        perm = list(range(len(v)))[::-1]
        inv = {old: new for new, old in enumerate(perm)}
        b = P.ParentMesh([v[i] for i in perm], [(inv[c], inv[a_], inv[b_]) for a_, b_, c in t][::-1])
        self.assertEqual(a.digest, b.digest)
        self.assertEqual(a.z(Q(1000), Q(3000)), Q(crown(1000, 3000)))          # vertex on the ridge

    def test_exact_duplicate_vertices_of_tile_cuts_are_welded(self):
        v, t = strip(slope)
        soup = [v[i] for tri in t for i in tri]
        m = P.ParentMesh(soup, [(3 * k, 3 * k + 1, 3 * k + 2) for k in range(len(t))])
        self.assertEqual(m.digest, P.ParentMesh(v, t).digest)

    def test_invalid_parents_refused(self):
        v, t = strip(flat, nx=2)
        def bad(vv, tt):
            with self.assertRaises(ValueError) as c:
                P.ParentMesh(vv, tt)
            return codes(c.exception)
        n = len(v)
        up = [(x, y, z + Q(500)) for x, y, z in v]                                   # second sheet above
        self.assertIn("NOT_ONE_SHEET", bad(v + up, t + [tuple(i + n for i in tr) for tr in t]))
        self.assertIn("NOT_ONE_SHEET", bad(v, t + [(t[0][0], t[0][2], t[0][1])]))   # inverted triangle
        step = list(v) + [(v[0][0], v[0][1], v[0][2] + 5)]
        self.assertIn("NOT_ONE_SHEET", bad(step, [(n, t[0][1], t[0][2])] + t[1:]))   # two z at one (x, y)
        s = Q(1000)
        tj = [(0, 0, 0), (2 * s, 0, 0), (0, s, 0), (2 * s, s, 0), (s, s, 0), (s, 2 * s, 0)]
        self.assertIn("NON_CONFORMING", bad(tj, [(0, 1, 3), (0, 3, 2), (2, 4, 5), (4, 3, 5)]))


class Surfaces(unittest.TestCase):
    PARENTS = {"flat": flat, "slope": slope, "crown": crown, "twisted": twisted}

    @classmethod
    def setUpClass(cls):
        cls.prods = {k: P.build(scene(f)) for k, f in cls.PARENTS.items()}

    def test_collision_error_within_criterion_on_every_parent_shape(self):
        for name, pr in self.prods.items():
            e = P.collision_errors(pr, pr.scene.potholes[0])
            self.assertTrue(all(x is not None for x in e), name)
            self.assertLessEqual(max(abs(x) for x in e) / 131.072, 0.20 * 80, name)

    def test_crown_through_pothole_keeps_the_ridge(self):
        pr = self.prods["crown"]
        x = Q(6000)
        for off in (-1200, 1200):                                                    # outside influence
            self.assertAlmostEqual(P.ray(pr, x, Q(3000 + off), "collision"), pr.scene.parent.z(x, Q(3000 + off)), delta=2)
        self.assertAlmostEqual(P.ray(pr, x, Q(3000), "visual"), pr.scene.parent.z(x, Q(3000)) - Q(80), delta=Q(3))

    def test_surface_outside_influence_equals_parent(self):
        for name, pr in self.prods.items():
            self.assertLessEqual(P.preservation_error_q(pr), 2.0, name)

    def test_fail_first_flat_lattice_cannot_represent_a_sloped_parent(self):
        old = B.build(B.Scene(PID, 4, 2, 0, [pothole()], []))
        par = P.ParentMesh(*strip(slope))
        err = abs(B.surface_height_from_mesh(old.meshes, Q(10000), Q(5000)) - par.z(Q(10000), Q(5000)))
        self.assertGreater(err, Q(500))

    def test_conforming_gate_ok_and_provenance(self):
        for name, pr in self.prods.items():
            for kind in ("visual", "collision"):
                tris = [v[t] for (tx, ty, k), (v, t, _) in pr.meshes.items() if k == kind]
                tris += [P.instance_triangles(i) for i in pr.instances.values()]
                c = directed_edges(tris)
                self.assertTrue(all(n == 1 for n in c.values()), name)
                open_ = [(a, b) for a, b in c if (b, a) not in c]
                W, H = Q(16000), Q(8000)
                for a, b in open_:
                    self.assertTrue(a[0] == b[0] in (0, W) or a[1] == b[1] in (0, H), (name, a, b))
            r = B.gate(P.claims(pr))
            self.assertEqual(r["status"], "OK", (name, r["errors"][:2]))
            for b in pr.details.values():
                rec = json.loads(b)
                self.assertNotIn("OBSERVED", rec["evidence"].values())
                self.assertEqual(rec["parent_rev"], pr.scene.parent.digest)

    def test_material_labels_and_boundary_loop(self):
        pr = self.prods["crown"]
        be = B.material_boundary(pr, pr.scene.potholes[0])
        deg = Counter()
        for e in be:
            deg[e["a"]] += 1
            deg[e["b"]] += 1
        self.assertGreater(len(be), 16)
        self.assertEqual(set(deg.values()), {2})

    def test_pothole_and_cover_straddling_tile_seams(self):
        sc = scene(crown, [pothole(8000, 3000)], [cover(12000, 4000)])               # both on tile seams
        pr = P.build(sc)
        self.assertLessEqual(P.preservation_error_q(pr), 2.0)
        self.assertEqual(B.gate(P.claims(pr))["status"], "OK")
        self.assertGreater(len({k[:2] for k, (v, t, l) in pr.meshes.items() if any(l)}), 1)

    def test_refusals(self):
        def bad(sc):
            with self.assertRaises(ValueError) as c:
                P.build(sc)
            return codes(c.exception)
        self.assertIn("ORPHANED", bad(scene(potholes=[pothole(30000, 3000)], placements=[])))
        self.assertIn("OUT_OF_PARENT", bad(scene(potholes=[pothole(6000, 300)], placements=[])))
        self.assertIn("RECESS_DEPTH", bad(scene(placements=[cover(recess=0)])))
        self.assertIn("RECESS_DEPTH", bad(scene(placements=[cover(asset=MH, recess=20)])))
        self.assertIn("DETAIL_CONFLICT", bad(scene(placements=[cover(6100, 3000)])))
        lat = B.Scene(PID, 6, 2, 0, [], [cover()])
        self.assertIn("RECESS_UNSUPPORTED", sorted({e[0] for e in B.validate_scene(lat)}))

    def test_detail_crowding_a_recess_is_refused(self):
        pt = pothole()
        s = 6000 + (pt.influence_q() + Q(300)) * 1000 // M.QPM + 20                   # 20 mm beyond the two discs
        with self.assertRaises(ValueError) as c:
            P.build(scene(potholes=[pt], placements=[cover(s, 3000)]))
        self.assertIn("DETAIL_CONFLICT", codes(c.exception))

    def test_parent_boundary_is_never_split(self):
        s = 1000001                                                                  # odd quanta: midpoints inexact
        v = [(0, 0, 0), (s, 0, 1), (s, s, 3), (0, s, 7)]
        pt = M.Pothole(PID, M.local_key(3800, 3800), 3800, 3800, 350, 200, 80, 150, 15, EV)
        pr = P.build(P.ParentScene(PID, P.ParentMesh(v, [(0, 1, 2), (0, 2, 3)]), [pt], []))
        c = directed_edges([vv[t] for (_, _, k), (vv, t, _l) in pr.meshes.items() if k == "visual"])
        self.assertEqual({e for e in c if e[::-1] not in c}, set(pr.scene.parent.boundary))   # perimeter byte-identical
        self.assertEqual(B.gate(P.claims(pr))["status"], "OK")
        self.assertLessEqual(max(abs(x) for x in P.collision_errors(pr, pt)) / 131.072, 16.0)
        for pr2 in (P.build(scene(f)) for f in (crown, twisted)):
            e = directed_edges([vv[t] for (_, _, k), (vv, t, _l) in pr2.meshes.items() if k == "visual"])
            self.assertTrue(set(pr2.scene.parent.boundary) <= set(e))

    def test_unrefinable_parent_is_refused(self):
        s = Q(8000)
        pt = M.Pothole(PID, M.local_key(5000, 2000), 5000, 2000, 350, 200, 80, 150, 15, EV)
        with self.assertRaises(ValueError) as c:                                     # one triangle: no interior edge
            P.build(P.ParentScene(PID, P.ParentMesh([(0, 0, 0), (s, 0, 0), (s, s, 0)], [(0, 1, 2)]), [pt], []))
        self.assertIn("REFINE_STUCK", codes(c.exception))


class Recess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pr = P.build(scene(crown, [], [cover()]))
        cls.iid = cls.pr.scene.placements[0].id

    def test_recess_is_real_in_collision(self):
        par = self.pr.scene.parent
        for dx, dy in ((0, 0), (150, -120), (-200, 100), (0, 270)):
            x, y = Q(11000 + dx), Q(3200 + dy)
            self.assertIsNone(P.ray(self.pr, x, y, "collision", instances=False))   # parent has a hole
            self.assertAlmostEqual(P.ray(self.pr, x, y, "collision"), par.z(x, y) - Q(20), delta=2)
        x = Q(11000 + 330)
        self.assertAlmostEqual(P.ray(self.pr, x, Q(3200), "collision"), par.z(x, Q(3200)), delta=2)

    def test_outline_follows_the_cover_radius(self):
        inst = self.pr.instances[self.iid]
        r = np.hypot(inst["ring"][:, 0] - Q(11000), inst["ring"][:, 1] - Q(3200)) / 131.072
        self.assertLess(float(np.abs(r - 300).max()), 3.0)
        self.assertGreater(len(r), 20)

    def test_gate_ok_and_ownership_is_a_partition(self):
        from compiler.tests import fixtures_rca as F
        self.assertEqual(B.gate(P.claims(self.pr))["status"], "OK")
        uncut = P.build(scene(crown, [], []))                                       # invalid: lowered cover, uncut road
        road, cov = P.claims(uncut)[0], P.claims(self.pr)[1]
        r = B.gate([road, cov])
        self.assertIn("DOUBLE_OWNERSHIP", [e["code"] for e in r["errors"]])
        self.assertEqual(cov.owner, self.iid)

    def test_record(self):
        rec = json.loads(self.pr.details[self.iid])
        self.assertEqual((rec["content_class"], rec["collision"], rec["recess_mm"]), ("PHYSICAL", "OWN_SURFACE", 20))
        self.assertEqual(rec["evidence"]["geometry"], "PROCEDURAL")
        self.assertEqual(rec["asset_digest"], M.asset_digest(RMH))


class Incremental(unittest.TestCase):
    def base(self, **kw):
        return scene(crown, [pothole(), pothole(13000, 5500, 60, 300)], [cover()], **kw)

    def edits(self):
        def moved_z(f, at, dz):
            v, t = strip(f)
            return [(x, y, z + (Q(dz) if (x, y) == (Q(at[0]), Q(at[1])) else 0)) for x, y, z in v], t
        pa, pb, c = pothole(), pothole(13000, 5500, 60, 300), cover()
        return {
            "depth": scene(crown, [pothole(depth=110), pb], [c]),
            "move": scene(crown, [pothole(6700, 3000), pb], [c]),
            "add": scene(crown, [pa, pb, pothole(2500, 6000, 50, 300)], [c]),
            "remove": scene(crown, [pa], []),
            "recess_depth": scene(crown, [pa, pb], [cover(recess=30)]),
            "parent_vertex_under_pothole": scene(crown, [pa, pb], [c], mesh=moved_z(crown, (6000, 3000), 40)),
            "parent_vertex_far": scene(crown, [pa, pb], [c], mesh=moved_z(crown, (2000, 7000), 40)),
            "crossfall_law": scene(slope, [pa, pb], [c]),
            "diagonal_flip": scene(crown, [pa, pb], [c], flip=True),
        }

    def test_incremental_equals_clean_for_every_edit_class(self):
        prev = P.build(self.base())
        for name, sc in self.edits().items():
            clean, inc = P.build(sc), P.build(sc, previous=prev)
            self.assertEqual(inc.tiles, clean.tiles, name)
            self.assertEqual(inc.digests, clean.digests, name)
            self.assertEqual(inc.keys, clean.keys, name)
            back = P.build(self.base(), previous=inc)
            self.assertEqual(back.tiles, prev.tiles, name)

    def test_unchanged_tiles_are_reused_and_far_parent_edit_stays_local(self):
        prev = P.build(self.base())
        self.assertEqual(len(P.build(self.base(), previous=prev).reused), 2 * len(prev.tiles))
        inc = P.build(self.edits()["parent_vertex_far"], previous=prev)
        d = B.diff(prev, inc)
        self.assertEqual(d["changed_tiles"], [(0, 1)])
        self.assertEqual(len(inc.reused), 2 * (len(prev.tiles) - 1))

    def test_parent_digest_is_in_the_tile_key(self):
        a = P.build(self.base())
        b = P.build(self.edits()["parent_vertex_far"])
        self.assertNotEqual(a.keys[(0, 1, "visual")], b.keys[(0, 1, "visual")])
        head = json.loads(b.tiles[(0, 1)]["visual"][8:].split(b"\n", 1)[0])
        self.assertEqual(head["parent_local"], b.parent_local[(0, 1)])
        self.assertNotEqual(a.parent_local[(0, 1)], b.parent_local[(0, 1)])

    def test_fail_first_key_without_parent_geometry_reuses_stale_tiles(self):
        real = P.tile_key
        try:
            P.tile_key = lambda ti: real(P.TileInput(ti.kind, ti.tile, ti.parent_id, "", ti.base[:0], ti.potholes))
            prev = P.build(self.base())
            sc = self.edits()["parent_vertex_far"]
            stale = P.build(sc, previous=prev)
        finally:
            P.tile_key = real
        self.assertNotEqual(stale.tiles, P.build(sc).tiles)

    def test_deterministic_across_processes_and_hash_seeds(self):
        want = P.build(self.base()).digest()
        code = ("import sys;sys.path.insert(0,'.');from compiler.tests.test_detail2 import *;"
                "print(P.build(Incremental().base()).digest())")
        for seed in ("1", "977"):
            r = subprocess.run(["nice", "-n", "19", sys.executable, "-I", "-B", "-c", code], capture_output=True,
                               text=True, timeout=120, cwd=str(Path(__file__).resolve().parents[2]),
                               env=dict(os.environ, PYTHONHASHSEED=seed, OMP_NUM_THREADS="1"))
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            self.assertEqual(r.stdout.strip(), want)


if __name__ == "__main__":
    unittest.main()
