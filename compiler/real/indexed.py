"""PERF-2: indexed, bit-identical replacements for two brute-force GEOS query patterns of the compiler.

1. `PolygonalDistance(geom)(x, y)` == `shapely.distance(shapely.points(x, y), geom)` element for element, bit for bit,
   for a valid Polygon/MultiPolygon `geom`. The brute-force call costs O(#vertices of geom) per point (GEOS DistanceOp:
   point-in-polygon over every ring, then point-to-segment over every segment); the Rotterdam water union made it 25 % of
   the cold compile (handoffs/PERF-1-final.md). Why the result is identical (design note: handoffs/PERF-2-final.md):
   - GEOS returns exactly 0.0 when the point is not EXTERIOR to the geometry; otherwise the minimum over the segments of
     the visited rings of Distance::pointToSegment(p, A, B), a pure function of (p, A, B). Rings are pruned only when
     their envelope distance exceeds the running minimum.
   - inside test: `intersects_xy` on the valid geometry uses the same exact ray-crossing kernel (RayCrossingCounter,
     exact orientation) as DistanceOp's PointLocator, so it decides EXTERIOR identically; those points get 0.0.
   - outside points: the rings are cut into chunks of consecutive segments in ring order (same (A, B) per segment), so
     GEOS distance(point, chunk) is the minimum of the same pointToSegment values. Candidate chunks are every chunk
     within (upper bound + MARGIN) of the point; MARGIN (1 mm) exceeds any rounding difference between two distance
     computations by >= 6 orders of magnitude, so every segment that could be the minimum is evaluated: M = min over
     ALL segments of the geometry, computed by GEOS itself.
   - GEOS's ring pruning can only differ from that minimum if another ring comes within rounding error of M; a point is
     accepted only when no chunk of a different ring lies within AMBIG (0.1 mm) of M, otherwise (and for non-finite
     input, invalid or non-polygonal geometry) the original brute-force call is made for that point.
2. `intersects_pairs(tree_geoms, query_geoms)` == the SET of pairs of `STRtree(tree_geoms).query(query_geoms,
   predicate="intersects")`. The original prepares each small query face and tests it against every large candidate
   (cost O(#vertices of the large polygon) per pair); the swapped query prepares each large geometry once. `intersects`
   is the same exact (robust-predicate) relation in both directions for VALID geometries; any invalid geometry falls
   back to the original direction. Pairs are returned sorted by (query index, tree index); callers must not depend on
   the original (tree-traversal) order.
"""
from __future__ import annotations

import numpy as np
import shapely

MARGIN = 1e-3        # m: candidate radius slack over the upper bound (rounding errors are ~1e-10 m)
AMBIG = 1e-4         # m: another ring this close to the minimum -> brute force for that point
CHUNK = 8            # segments per chunk


class PolygonalDistance:
    """Bit-identical, indexed `shapely.distance(points(x, y), geom)` for a fixed polygonal `geom` (see module doc)."""

    def __init__(self, geom, chunk: int = CHUNK):
        self.geom = geom
        self.fast = (geom is not None and not geom.is_empty
                     and shapely.get_type_id(geom) in (3, 6) and bool(shapely.is_valid(geom)))
        if not self.fast:
            return
        rings = []
        for poly in shapely.get_parts(geom):
            rings.append(poly.exterior)
            rings.extend(poly.interiors)
        chunks, ring_of = [], []
        for ri, ring in enumerate(rings):
            c = shapely.get_coordinates(ring)            # x, y only (distance is 2-D); ring order, closed
            nseg = len(c) - 1
            for s0 in range(0, nseg, chunk):
                chunks.append(c[s0:min(s0 + chunk, nseg) + 1])
                ring_of.append(ri)
        idx = np.repeat(np.arange(len(chunks)), [len(c) for c in chunks])
        self.chunks = shapely.linestrings(np.concatenate(chunks), indices=idx) if chunks else np.zeros(0, dtype=object)
        self.ring_of = np.asarray(ring_of, np.int64)
        self.tree = shapely.STRtree(self.chunks)
        shapely.prepare(geom)                            # predicates only; distance never uses the prepared form
        self.prep = geom

    def brute(self, x, y):
        return shapely.distance(shapely.points(x, y), self.geom)

    def __call__(self, x, y):
        x = np.asarray(x, np.float64)
        y = np.asarray(y, np.float64)
        if not self.fast or x.size == 0:
            return self.brute(x, y)
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        out = np.empty(x.shape, np.float64)
        fin = np.isfinite(x) & np.isfinite(y)
        slow = ~fin
        inside = np.zeros(x.shape, bool)
        inside[fin] = shapely.intersects_xy(self.prep, x[fin], y[fin])
        out[inside] = 0.0
        oi = np.flatnonzero(fin & ~inside)
        if len(oi):
            P = shapely.points(x[oi], y[oi])
            near_p, near_c = self.tree.query_nearest(P, all_matches=False)
            ub = np.full(len(oi), np.inf)
            ub[near_p] = shapely.distance(P[near_p], self.chunks[near_c])
            ok = np.isfinite(ub)
            pi, ci = self.tree.query(P, predicate="dwithin", distance=np.where(ok, ub + MARGIN, 0.0))
            d = shapely.distance(P[pi], self.chunks[ci])
            M = np.full(len(oi), np.inf)
            np.minimum.at(M, pi, d)
            # ring of the minimum, and whether another ring comes within AMBIG of it
            close = d <= M[pi] + AMBIG
            rmin = np.full(len(oi), -1, np.int64)
            amb = np.zeros(len(oi), bool)
            rc = self.ring_of[ci[close]]
            pc = pi[close]
            rmin[pc] = rc                                   # any ring of a close pair
            amb[pc[rc != rmin[pc]]] = True                  # a close pair on a different ring than the one kept
            bad = ~ok | ~np.isfinite(M) | amb
            out[oi] = M
            slow[oi[bad]] = True
        if slow.any():
            si = np.flatnonzero(slow)
            out[si] = self.brute(x[si], y[si])
        return out.reshape(shape)


def intersects_pairs(tree_geoms, query_geoms):
    """(query index, tree index) arrays: the set of STRtree(tree_geoms).query(query_geoms, "intersects"), sorted by
    (query index, tree index). Swapped (large geometries prepared) when every geometry is valid, else the original."""
    tree_geoms = np.asarray(tree_geoms, dtype=object)
    query_geoms = np.asarray(query_geoms, dtype=object)
    if len(tree_geoms) and len(query_geoms) and shapely.is_valid(tree_geoms).all() \
            and shapely.is_valid(query_geoms).all():
        ti, qi = shapely.STRtree(query_geoms).query(tree_geoms, predicate="intersects")
    else:
        qi, ti = shapely.STRtree(tree_geoms).query(query_geoms, predicate="intersects")
    o = np.lexsort((ti, qi))
    return qi[o].astype(np.int64), ti[o].astype(np.int64)
