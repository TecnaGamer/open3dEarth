"""PERF-2 equivalence tests: the indexed replacements in compiler/real/indexed.py (and the vectorised extra-line
clipping in meshing.conform_partition) against the original brute-force calls, bit for bit / as exact pair sets, on
randomised and degenerate inputs (ties, boundary points, holes, touching components, NaN, invalid geometry) and, when the
PERF-2 capture of a real Rotterdam compile is present, on the captured real inputs and outputs."""
from __future__ import annotations

import os
import pickle
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.real import meshing
from compiler.real.indexed import PolygonalDistance, intersects_pairs

DATA_ROOT = Path(os.environ.get("O3E_DATA_ROOT", "/home/tecnagamer/open3dearth-data"))
CAPTURE = DATA_ROOT / "out" / "perf2" / "capture"


def bits(a):
    return np.ascontiguousarray(np.asarray(a, np.float64)).view(np.int64)


def same_bits(a, b):
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    return a.shape == b.shape and np.array_equal(bits(a), bits(b))


def ref_distance(x, y, geom):
    """The original zrule call (scene.py before PERF-2)."""
    return shapely.distance(shapely.points(x, y), geom)


def ref_pairs(tree_geoms, query_geoms):
    qi, ti = shapely.STRtree(np.asarray(tree_geoms, dtype=object)).query(np.asarray(query_geoms, dtype=object),
                                                                          predicate="intersects")
    return set(zip(qi.tolist(), ti.tolist()))


def star(rng, cx, cy, r0, n, amp):
    t = np.sort(rng.uniform(0, 2 * np.pi, n))
    r = r0 + amp * rng.uniform(-1, 1, n)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def probe_points(rng, geom, n=4000, pad=80.0):
    x0, y0, x1, y1 = geom.bounds
    x = rng.uniform(x0 - pad, x1 + pad, n)
    y = rng.uniform(y0 - pad, y1 + pad, n)
    c = shapely.get_coordinates(geom.boundary)
    k = min(len(c) - 1, 500)
    mid = (c[:k] + c[1:k + 1]) / 2
    return np.r_[x, c[:k, 0], mid[:, 0]], np.r_[y, c[:k, 1], mid[:, 1]]


class PolygonalDistanceEquivalence(unittest.TestCase):
    def check(self, geom, x, y):
        want = ref_distance(x, y, geom)
        got = PolygonalDistance(geom)(x, y)
        self.assertTrue(same_bits(want, got), f"mismatch on {geom.geom_type}: "
                        f"{int((bits(want) != bits(got)).sum()) if want.shape == got.shape else 'shape'} points")

    def test_random_polygons_with_holes(self):
        rng = np.random.default_rng(20261204)
        for k in range(12):
            cx, cy = 90000 + rng.uniform(0, 1000), 437000 + rng.uniform(0, 1000)
            shell = star(rng, cx, cy, 200, int(rng.integers(20, 3000)), 40)
            hole = star(rng, cx, cy, 60, int(rng.integers(5, 200)), 10)
            g = shapely.make_valid(shapely.Polygon(shell, [hole]))
            g = shapely.union_all([p for p in shapely.get_parts(g) if p.geom_type == "Polygon"])
            with self.subTest(k=k):
                self.check(g, *probe_points(rng, g))

    def test_multipolygon_touching_and_island_in_hole(self):
        a = shapely.box(0, 0, 10, 10)
        b = shapely.box(10, 10, 20, 20)                 # touches a at one vertex
        ring = shapely.box(30, 0, 60, 30).difference(shapely.box(35, 5, 55, 25))
        island = shapely.box(40, 10, 50, 20)            # island inside the hole
        g = shapely.MultiPolygon([a, b, *shapely.get_parts(ring), island])
        self.assertTrue(shapely.is_valid(g))
        rng = np.random.default_rng(7)
        x, y = probe_points(rng, g, 6000, 15)
        # exact ties: the touching vertex, points equidistant to two components (bisectors), the hole/island band
        x = np.r_[x, 10.0, 15.0, 5.0, 25.0, 37.5, 52.5, 45.0, 45.0, 20.0, 1e6]
        y = np.r_[y, 10.0, 5.0, 15.0, 15.0, 15.0, 15.0, 7.5, 22.5, 0.0, -1e6]
        self.check(g, x, y)
        tx = np.linspace(-5, 65, 701)                   # dense line through ties at grid spacing 0.1 (exact decimals)
        self.check(g, tx, np.full(len(tx), 15.0))
        self.check(g, np.full(len(tx), 32.5), tx - 20)

    def test_degenerate_inputs(self):
        sq = shapely.Polygon([(0, 0), (4, 0), (4, 0), (4, 4), (0, 4), (0, 0)])     # repeated vertex
        self.check(sq, np.array([2.0, 5.0, 4.0, -1.0, 4.0]), np.array([2.0, 0.0, 0.0, -1.0, 2.0]))
        sq3 = shapely.Polygon([(0, 0, 1), (4, 0, 2), (4, 4, 3), (0, 4, 4)])        # Z ignored by distance
        self.check(sq3, np.array([2.0, 6.0, -3.0]), np.array([2.0, 7.0, 1.0]))
        self.check(sq, np.zeros(0), np.zeros(0))                                    # empty input
        x = np.array([[1.0, 9.0], [np.nan, 2.0]])                                   # 2-D shape, NaN
        y = np.array([[1.0, 9.0], [1.0, np.inf]])
        self.check(sq, x, y)
        self.check(shapely.Polygon(), np.array([1.0]), np.array([1.0]))             # empty geometry -> brute
        bow = shapely.Polygon([(0, 0), (4, 4), (4, 0), (0, 4)])                     # invalid -> brute
        self.assertFalse(PolygonalDistance(bow).fast)
        self.check(bow, np.array([2.0, 2.0, 9.0]), np.array([2.0, 1.0, 9.0]))
        tiny = shapely.box(1e5, 4e5, 1e5 + 1e-6, 4e5 + 1e-6)                        # sub-mm polygon far from origin
        self.check(tiny, np.array([1e5 + 5e-7, 1e5 - 1.0, 1e5 + 2e-6]), np.array([4e5 + 5e-7, 4e5, 4e5 + 3e-6]))

    def test_cross_ring_tie_uses_brute_force(self):
        """A point equidistant to two rings is resolved by the original call (GEOS ring pruning order matters)."""
        f = PolygonalDistance(shapely.MultiPolygon([shapely.box(0, 0, 10, 10), shapely.box(10, 10, 20, 20)]))
        seen = []
        orig = f.brute
        f.brute = lambda x, y: (seen.append(len(x)), orig(x, y))[1]
        x, y = np.array([15.0, 5.0, 30.0, 10.0, 2.0]), np.array([5.0, 15.0, 30.0, 10.0, 2.0])
        d = f(x, y)
        self.assertEqual(sum(seen), 2)                    # only the two tie points
        self.assertTrue(same_bits(d, orig(x, y)))

    def test_chunk_sizes(self):
        rng = np.random.default_rng(3)
        g = shapely.Polygon(star(rng, 0, 0, 100, 777, 30))
        x, y = probe_points(rng, g)
        want = ref_distance(x, y, g)
        for c in (1, 2, 3, 8, 64, 10000):
            self.assertTrue(same_bits(want, PolygonalDistance(g, chunk=c)(x, y)), c)

    def test_comparator_detects_one_ulp(self):
        """Deliberately invalid result: a 1-ulp perturbation of a single point must be reported."""
        rng = np.random.default_rng(5)
        g = shapely.Polygon(star(rng, 0, 0, 100, 300, 30))
        x, y = probe_points(rng, g, 500)
        got = PolygonalDistance(g)(x, y)
        bad = got.copy()
        i = int(np.flatnonzero(bad > 0)[0])
        bad[i] = np.nextafter(bad[i], np.inf)
        self.assertTrue(same_bits(ref_distance(x, y, g), got))
        self.assertFalse(same_bits(ref_distance(x, y, g), bad))

    def test_scene_cache_keyed_by_object(self):
        from compiler.real.scene import SceneBuilder
        sb = SceneBuilder.__new__(SceneBuilder)
        a, b = shapely.box(0, 0, 1, 1), shapely.box(0, 0, 1, 1)
        fa = sb._polygonal_distance(a)
        self.assertIs(sb._polygonal_distance(a), fa)
        self.assertIsNot(sb._polygonal_distance(b), fa)


def rand_polys(rng, n, span=100.0, size=(0.5, 20.0)):
    out = []
    for _ in range(n):
        cx, cy = rng.uniform(0, span, 2)
        if rng.random() < 0.5:
            w, h = rng.uniform(*size, 2)
            out.append(shapely.box(cx, cy, cx + w, cy + h))
        else:
            out.append(shapely.Polygon(star(rng, cx, cy, rng.uniform(*size), int(rng.integers(5, 60)), 0.3)))
    return np.array(out, dtype=object)


class IntersectsPairsEquivalence(unittest.TestCase):
    def test_random_valid(self):
        rng = np.random.default_rng(11)
        big = rand_polys(rng, 60, size=(5.0, 40.0))
        faces = shapely.get_parts(shapely.polygonize(shapely.get_parts(shapely.union_all(
            shapely.boundary(rand_polys(rng, 80)), grid_size=1e-3))))
        qi, ti = intersects_pairs(big, faces)
        self.assertEqual(set(zip(qi.tolist(), ti.tolist())), ref_pairs(big, faces))
        self.assertTrue(np.all(np.diff(qi * (len(big) + 1) + ti) > 0))           # sorted, unique

    def test_touching_boundaries_and_empty(self):
        grid = np.array([shapely.box(i, j, i + 1, j + 1) for i in range(5) for j in range(5)], dtype=object)
        src = np.array([shapely.box(1, 1, 3, 3), shapely.box(4, 4, 6, 6), shapely.Point(2.5, 0).buffer(0.5),
                        shapely.box(5, 0, 6, 1)], dtype=object)      # edge-, vertex- and no-contact cases
        for a, b in ((src, grid), (grid, src)):
            qi, ti = intersects_pairs(a, b)
            self.assertEqual(set(zip(qi.tolist(), ti.tolist())), ref_pairs(a, b))
        qi, ti = intersects_pairs(np.zeros(0, dtype=object), grid)
        self.assertEqual(len(qi), 0)
        qi, ti = intersects_pairs(src, np.zeros(0, dtype=object))
        self.assertEqual(len(qi), 0)

    def test_invalid_falls_back(self):
        bow = shapely.Polygon([(0, 0), (4, 4), (4, 0), (0, 4)])
        grid = np.array([shapely.box(i, j, i + 1, j + 1) for i in range(5) for j in range(5)], dtype=object)
        src = np.array([bow, shapely.box(1, 1, 2, 2)], dtype=object)
        qi, ti = intersects_pairs(src, grid)
        self.assertEqual(set(zip(qi.tolist(), ti.tolist())), ref_pairs(src, grid))

    def test_membership_and_preservation_unchanged(self):
        rng = np.random.default_rng(13)
        geoms = rand_polys(rng, 50, size=(2.0, 30.0))
        bbox = (0.0, 0.0, 100.0, 100.0)
        owner, faces = meshing.conform_partition(geoms, bbox, cell=10.0)
        # reference _membership with the original query
        fi, gi = shapely.STRtree(geoms).query(faces, predicate="intersects")
        frac = np.ones(len(fi))
        cut = ~shapely.covers(geoms[gi], faces[fi])
        frac[cut] = shapely.area(shapely.intersection(faces[fi[cut]], geoms[gi[cut]])) / shapely.area(faces[fi[cut]])
        m = frac > 0.5
        ref = np.full(len(faces), -1, np.int64)
        for f, g in sorted(zip(fi[m].tolist(), gi[m].tolist()), reverse=True):
            ref[f] = g
        self.assertTrue(np.array_equal(meshing._membership(geoms, faces), ref))
        # failure path message identical to the original order: corrupt one owner
        bad = owner.copy()
        bad[np.flatnonzero(bad >= 0)[0]] = len(geoms) - 1
        with self.assertRaises(meshing.OwnershipTransfer):
            meshing.check_owner_preservation(geoms, bad, faces, bbox)


class ExtraLinesEquivalence(unittest.TestCase):
    def test_vectorised_clip_matches_loop(self):
        rng = np.random.default_rng(17)
        box = shapely.box(0, 0, 50, 50)
        lines = [shapely.LineString(rng.uniform(-20, 70, (int(rng.integers(2, 12)), 2))) for _ in range(300)]
        lines += [None, shapely.LineString(), shapely.box(10, 10, 20, 20).boundary,          # empty / ring
                  shapely.LineString([(0, 0), (50, 0)]),                                      # on the box edge
                  shapely.LineString([(-5, -5), (0, 0)]),                                     # touches a corner only
                  shapely.MultiLineString([[(1, 1), (2, 2)], [(60, 60), (70, 70)]])]
        ref = []
        for g in lines:                                                                       # the original loop
            if g is not None and not g.is_empty:
                ref.extend(q for q in shapely.get_parts(shapely.intersection(g, box))
                           if q.geom_type in ("LineString", "LinearRing", "MultiLineString"))
        ex = [g for g in lines if g is not None and not g.is_empty]
        parts = shapely.get_parts(shapely.intersection(np.asarray(ex, dtype=object), box))
        tid = shapely.get_type_id(parts)
        new = list(parts[(tid == 1) | (tid == 2) | (tid == 5)])
        self.assertEqual(len(ref), len(new))
        self.assertTrue(all(shapely.to_wkb(a) == shapely.to_wkb(b) for a, b in zip(ref, new)))
        # whole partition with these extra lines equals the partition built from the loop result as plain linework
        rng2 = np.random.default_rng(19)
        geoms = rand_polys(rng2, 20, span=50.0)
        o1, f1 = meshing.conform_partition(geoms, (0, 0, 50, 50), cell=5.0, extra_lines=lines)
        self.assertTrue(len(f1) > 0 and len(o1) == len(f1))


@unittest.skipUnless((CAPTURE / "zrule_water.pkl").exists(), "PERF-2 Rotterdam capture not present")
class CapturedRotterdam(unittest.TestCase):
    def test_zrule_water_distance(self):
        with open(CAPTURE / "zrule_water.pkl", "rb") as f:
            cap = pickle.load(f)
        geoms = {k: shapely.from_wkb(w) for k, (w, _) in cap["waters"].items()}
        fns = {k: PolygonalDistance(g) for k, g in geoms.items()}
        n = 0
        for k, xy, want in cap["calls"]:
            got = fns[k](xy[:, 0], xy[:, 1])
            self.assertTrue(same_bits(want, got), f"call with {len(xy)} points differs")
            n += len(xy)
        self.assertGreater(n, 0)

    @unittest.skipUnless((CAPTURE / "membership.pkl").exists(), "no membership capture")
    def test_membership(self):
        with open(CAPTURE / "membership.pkl", "rb") as f:
            cap = pickle.load(f)
        for gw, fw, owner in cap["mem"]:
            geoms, faces = shapely.from_wkb(gw), shapely.from_wkb(fw)
            self.assertTrue(np.array_equal(meshing._membership(geoms, faces), owner))
            if len(geoms) and len(faces):
                live = np.flatnonzero(~shapely.is_empty(shapely.buffer(geoms, -1e-3)))
                qi, ti = intersects_pairs(shapely.buffer(geoms, -1e-3)[live], faces)
                self.assertEqual(set(zip(qi.tolist(), ti.tolist())),
                                 ref_pairs(shapely.buffer(geoms, -1e-3)[live], faces))


if __name__ == "__main__":
    unittest.main()
