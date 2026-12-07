"""The ONE delivered platform geometry of a route, snapped once to the 2^-17 m lattice (TERR-3-S1a-3; DESIGN_KERNEL.md).

Platform(ref, widths) builds, per side, station rows at
  * every reference vertex (mitred exactly as before: direction n = normalised sum of the adjacent normals, factor
    min(1 / cos, miter_max)), and
  * every station where THAT side's half-width actually changes (a width-transition row carrying both edge points).
A run boundary that does not change the side's half-width creates no row, so the TIN, D_g and the promotion decision are
invariant under width-neutral record splits (R-TERR3d).  Each row point is computed in float ONCE and snapped; from then on
the lattice ints are the geometry that D_g, the envelope (edge_segments / face) and L0C read.

Triangles per side between consecutive rows a, b: fan from C_a over row b (C_b, [transition point], E_b), then fan from E_b
over row a (C_a, [transition point], E_a); every triangle is stored CCW, so a triangle whose exact orientation is <= 0 is a
FOLD.  problems() also rejects interior overlaps between any two triangles (both sides) and a non-simple face ring.
"""
from __future__ import annotations

import numpy as np

from . import kernel as K


class Platform:
    def __init__(self, ref, widths, face="P", miter_max=3.0, end_faces=(None, None)):
        """widths: [(s0, s1, wl, wr)] contiguous, half widths > 0 (metres).  end_faces: barrier face ids declared at s0 / s1
        (STRUCTURE/JUNCTION ends); None = free end (the end row is an eligible contributor)."""
        self.ref, self.face, self.miter_max, self.end_faces = ref, face, miter_max, tuple(end_faces)
        pcs = sorted((float(a), float(b), K.snap(wl), K.snap(wr)) for a, b, wl, wr in widths)
        if not pcs:
            raise ValueError("no width pieces")
        for (a0, a1, *_), (b0, *_) in zip(pcs, pcs[1:]):
            if a1 != b0:
                raise ValueError("width pieces must be contiguous")
        if any(p[2] <= 0 or p[3] <= 0 for p in pcs):
            raise ValueError("platform half widths must be > 0 after snapping")
        self.S0, self.S1 = pcs[0][0], pcs[-1][1]
        if not (0.0 <= self.S0 < self.S1 <= ref.length):
            raise ValueError("width pieces outside the reference line")
        self.pieces = pcs
        self.rows = {}
        self.tris = {}
        for sg in (+1, -1):
            self.rows[sg], self.tris[sg] = self._side(sg)
        self.ring, self.ring_z = self._ring()

    # ------------------------------------------------------------------------------------------- construction
    def _w(self, sg):
        k = 2 if sg > 0 else 3
        return [(p[0], p[1], p[k]) for p in self.pieces]

    def _dir(self, s):
        ref = self.ref
        k = int(np.searchsorted(ref.s, s))
        if k < len(ref.s) and ref.s[k] == s:
            cxy = ref.xy[k]
            if k == 0 or k == len(ref.s) - 1:
                return cxy, ref.nrm[min(k, len(ref.nrm) - 1)], 1.0
            m = ref.nrm[k - 1] + ref.nrm[k]
            n = m / np.hypot(*m)
            return cxy, n, min(1.0 / max(float(n @ ref.nrm[k]), 1e-9), self.miter_max)
        j = int(ref.seg_index(s))
        return ref.xy[j] + (s - ref.s[j]) * ref.dir[j], ref.nrm[j], 1.0

    def _side(self, sg):
        ref = self.ref
        wp = self._w(sg)
        steps = {b for (a, b, w), (_, _, w2) in zip(wp, wp[1:]) if w != w2}
        st = sorted({self.S0, self.S1} | {float(x) for x in ref.s if self.S0 < x < self.S1} | steps)
        rows = []
        for s in st:
            cxy, n, f = self._dir(s)
            zc = float(ref.z_ref(s))
            cl, cr = ref.cross(s)
            c = float(cl if sg > 0 else cr)
            wb = next((w for a, b, w in wp if a < s <= b), None)          # piece ending at s
            wa = next((w for a, b, w in wp if a <= s < b), None)          # piece starting at s
            C = (K.snap(cxy[0]), K.snap(cxy[1])); zC = K.snap(zc)

            def edge(wi):
                if wi is None:
                    return None
                wm = K.to_m(wi)
                p = cxy + sg * wm * f * n
                return (K.snap(p[0]), K.snap(p[1])), K.snap(zc + c * wm)
            rows.append({"s": s, "C": C, "zC": zC, "Eb": edge(wb), "Ea": edge(wa), "wb": wb, "wa": wa})
        tris = []
        for k, (ra, rb) in enumerate(zip(rows[:-1], rows[1:])):
            La = [(ra["C"], ra["zC"])]
            if ra["wb"] is not None and ra["wb"] < ra["wa"]:
                La.append(ra["Eb"])                                      # narrower previous edge point on this row
            La.append(ra["Ea"])
            Rb = [(rb["C"], rb["zC"])]
            if rb["wa"] is not None and rb["wa"] < rb["wb"]:
                Rb.append(rb["Ea"])
            Rb.append(rb["Eb"])
            loc = []
            for i in range(len(Rb) - 1):
                loc.append((La[0], Rb[i], Rb[i + 1]))
            for i in range(len(La) - 1):
                loc.append((La[i], Rb[-1], La[i + 1]))
            for t in loc:
                if sg < 0:
                    t = (t[0], t[2], t[1])
                tris.append({"xy": tuple(v[0] for v in t), "z": tuple(v[1] for v in t), "s0": ra["s"], "s1": rb["s"]})
        return rows, tris

    def _edge_points(self, sg):
        out = []
        for r in self.rows[sg]:
            for key in ("Eb", "Ea"):
                e = r[key]
                if e is not None and (not out or out[-1] != e):
                    out.append(e)
        return out

    def _ring(self):
        R = self._edge_points(-1)
        Lf = self._edge_points(+1)
        r0, r1 = self.rows[-1][0], self.rows[-1][-1]
        pts = R + [(r1["C"], r1["zC"])] + Lf[::-1] + [(r0["C"], r0["zC"])]
        ring, zs = [], []
        for p, z in pts:
            if not ring or ring[-1] != p:
                ring.append(p); zs.append(z)
        if ring[0] == ring[-1]:
            ring.pop(); zs.pop()
        return tuple(ring), tuple(zs)

    # --------------------------------------------------------------------------------------------- consumers
    def triangles(self, sg, s0=None, s1=None):
        s0 = self.S0 if s0 is None else s0
        s1 = self.S1 if s1 is None else s1
        return [t for t in self.tris[sg] if t["s0"] >= s0 and t["s1"] <= s1]

    def units(self, sg):
        """Maximal station intervals of constant half width on side sg: the D_g / support decision units."""
        out = []
        for a, b, w in self._w(sg):
            if out and out[-1][2] == w and out[-1][1] == a:
                out[-1] = (out[-1][0], b, w)
            else:
                out.append((a, b, w))
        return out

    def problems(self):
        """[] or the reasons the delivered footprint is invalid (exact): FOLD (triangle orientation <= 0), OVERLAP (two
        triangle interiors intersect), RING (face ring not simple / not CCW)."""
        out = []
        allt = [t for sg in (+1, -1) for t in self.tris[sg]]
        for k, t in enumerate(allt):
            if K.orient(*t["xy"]) <= 0:
                out.append("FOOTPRINT_FOLD tri %d s=[%g,%g]" % (k, t["s0"], t["s1"]))
        if out:
            return out
        cell = max(1, max(max(abs(t["xy"][i][c] - t["xy"][j][c]) for i in range(3) for j in range(3) for c in (0, 1))
                          for t in allt))
        grid = {}
        for k, t in enumerate(allt):
            xs = [v[0] for v in t["xy"]]; ys = [v[1] for v in t["xy"]]
            for gx in range(min(xs) // cell, max(xs) // cell + 1):
                for gy in range(min(ys) // cell, max(ys) // cell + 1):
                    grid.setdefault((gx, gy), []).append(k)
        seen = set()
        for ks in grid.values():
            for i in range(len(ks)):
                for j in range(i + 1, len(ks)):
                    p = (ks[i], ks[j])
                    if p in seen:
                        continue
                    seen.add(p)
                    if K.tri_interiors_overlap(allt[p[0]]["xy"], allt[p[1]]["xy"]):
                        out.append("FOOTPRINT_OVERLAP tris %d,%d" % p)
        if K.ring_area2(self.ring) <= 0 or not K.ring_simple(self.ring):
            out.append("FOOTPRINT_RING_NOT_SIMPLE")
        return out

    def face_record(self, kind="platform"):
        from .envelope import Face
        return Face(self.face, tuple((K.to_m(x), K.to_m(y)) for x, y in self.ring), kind)

    def edge_segments(self, **kw):
        """Envelope contributors: every face-ring edge (CCW, outward = right => side -1), heights from the SAME snapped
        vertices.  A declared end face drops that end row and is declared as the end barrier of the adjacent edges."""
        from .envelope import Segment
        n = len(self.ring)
        r0, r1 = self.rows[-1][0], self.rows[-1][-1]
        c0, c1 = r0["C"], r1["C"]
        out = []
        for k in range(n):
            a, b = self.ring[k], self.ring[(k + 1) % n]
            za, zb = self.ring_z[k], self.ring_z[(k + 1) % n]
            start_row = c0 in (a, b) and (a == c0 or b == c0)
            end_row = c1 in (a, b)
            if (end_row and self.end_faces[1]) or (start_row and self.end_faces[0]):
                continue
            ea = eb = ""
            nxt = self.ring[(k + 2) % n]; prv = self.ring[(k - 1) % n]
            if self.end_faces[1] and nxt == c1:
                eb = self.end_faces[1]
            if self.end_faces[1] and prv == c1:
                ea = self.end_faces[1]
            if self.end_faces[0] and nxt == c0:
                eb = self.end_faces[0]
            if self.end_faces[0] and prv == c0:
                ea = self.end_faces[0]
            out.append(Segment("%s%04d" % (self.face, k), (K.to_m(a[0]), K.to_m(a[1])), K.to_m(za),
                               (K.to_m(b[0]), K.to_m(b[1])), K.to_m(zb), side=-1, face=self.face, end_a=ea, end_b=eb,
                               **kw))
        return out
