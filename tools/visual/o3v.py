"""Read-only helpers for the visual baseline: release loading, collision reader, height queries, raster diagnostics.
Self-contained (does not import compiler/); reads release files only.  Run with `python -I -B`."""
from __future__ import annotations

import collections
import json
import struct
from pathlib import Path

import numpy as np

MAGIC = b"O3ECOL\x00\x01"
MAGIC_V2 = b"O3ECOL\x00\x02"
WALKABLE = ("road", "deck_surface", "terrain", "road_verge", "tunnel_road", "ground_unclassified", "bridge_structure")


def find_release(build: Path) -> tuple[Path, str]:
    """build dir -> (release dir, commit digest) via CURRENT -> commits/<hex> -> releases/<manifest digest hex>."""
    build = Path(build)
    cur = json.loads((build / "CURRENT").read_bytes())
    commit = cur["commit"]
    c = json.loads((build / "commits" / commit.split(":")[1]).read_bytes())
    rel = build / "releases" / c["release"].split(":")[-1] if (build / "releases" / c["release"].split(":")[-1]).exists() \
        else build / "releases" / c["release"]
    if not rel.is_dir():
        raise SystemExit(f"release dir not found for {c['release']}")
    return rel, commit


def read_collision(path: Path):
    """o3col v1 (f64 ENU) or v2 (int32 ECEF-quanta offsets, welded; BIN-1) -> (header, ENU f64 v, t, s per tri).
    v2 decode mirrors compiler.coordinates.LocalFrame.ecef_q_to_local (same operation order -> same doubles)."""
    data = Path(path).read_bytes()
    if data[:8] not in (MAGIC, MAGIC_V2):
        raise ValueError("not an o3col v1/v2 file")
    (hl,) = struct.unpack_from("<I", data, 8)
    header = json.loads(data[12:12 + hl])
    off = 12 + hl
    n, m = header["n_vertices"], header["n_triangles"]
    if data[:8] == MAGIC:
        v = np.frombuffer(data, "<f8", n * 3, off).reshape(n, 3)
        off += n * 24
        t = np.frombuffer(data, "<u4", m * 3, off).reshape(m, 3)
        off += m * 12
        s = np.frombuffer(data, "<u4", m, off)
        return header, v, t, s
    if header.get("schema") != "o3e.collision" or header.get("schema_version") != 2:
        raise ValueError("unsupported o3col v2 header")
    ns = header["n_surfaces"]
    if off + n * 12 + m * 12 + (ns + 1) * 4 != len(data):
        raise ValueError("o3col v2: truncated or trailing bytes")
    d = np.frombuffer(data, "<i4", n * 3, off).reshape(n, 3).astype(np.float64) * 2.0 ** header["frame_record"]["crs"]["quantum_exp"]
    off += n * 12
    t = np.frombuffer(data, "<u4", m * 3, off).reshape(m, 3)
    off += m * 12
    st = np.frombuffer(data, "<u4", ns + 1, off).astype(np.int64)
    s = np.repeat(np.arange(ns), np.diff(st)).astype(np.uint32)
    b = np.array([float.fromhex(x) for x in header["frame_record"]["basis_hex"]]).reshape(3, 3)
    v = np.empty_like(d)
    for r in range(3):
        v[:, r] = (d[:, 0] * b[r, 0] + d[:, 1] * b[r, 1]) + d[:, 2] * b[r, 2]
    return header, v, t, s


class Collision:
    """ENU (x=e, y=n, z=u) triangle soup with per-triangle surface/class/kind."""

    def __init__(self, path: Path):
        self.header, self.v, self.t, self.s = read_collision(path)
        tab = self.header["surfaces"]
        self.classes = sorted({x["class"] for x in tab})
        cmap = {c: i for i, c in enumerate(self.classes)}
        self.surf_class = np.array([cmap[x["class"]] for x in tab])
        self.surf_fid = [x["feature_id"] for x in tab]
        self.surf_kind = np.array([x.get("kind", "?") for x in tab])
        self.tri_class = self.surf_class[self.s]
        self.tri = self.v[self.t]                      # (m,3,3)
        self.cen = self.tri.mean(1)
        self._wk = None

    def class_mask(self, names):
        return np.isin(self.tri_class, [self.classes.index(c) for c in names if c in self.classes])

    def _walk(self):
        if self._wk is None:
            idx = np.nonzero(self.class_mask(WALKABLE))[0]
            tr = self.tri[idx]
            self._wk = (idx, tr, tr[:, :, :2].min(1), tr[:, :, :2].max(1))
        return self._wk

    def height_hits(self, e, n):
        """All walkable-surface heights (sorted desc) under (e, n) with their class names."""
        idx, tr, lo, hi = self._walk()
        c = np.nonzero((lo[:, 0] <= e) & (hi[:, 0] >= e) & (lo[:, 1] <= n) & (hi[:, 1] >= n))[0]
        out = []
        for k in c:
            a, b, d = tr[k]
            det = (b[1] - d[1]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[1] - d[1])
            if abs(det) < 1e-12:
                continue
            l1 = ((b[1] - d[1]) * (e - d[0]) + (d[0] - b[0]) * (n - d[1])) / det
            l2 = ((d[1] - a[1]) * (e - d[0]) + (a[0] - d[0]) * (n - d[1])) / det
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) >= -1e-9:
                out.append((float(l1 * a[2] + l2 * b[2] + l3 * d[2]), self.classes[self.tri_class[idx[k]]]))
        return sorted(out, reverse=True)

    def ground_z(self, e, n, max_z=None):
        for r in (0.0, 0.5, 1.0, 2.0):          # fall back to a ring of probes if the point sits in a gap between features
            for de, dn in ((0, 0),) if r == 0 else ((r, 0), (-r, 0), (0, r), (0, -r)):
                hits = self.height_hits(e + de, n + dn)
                if max_z is not None:
                    hits = [h for h in hits if h[0] <= max_z]
                if hits:
                    return hits[0][0]
        return None


def enu_to_gl(p):
    return [float(p[0]), float(p[2]), float(-p[1])]


def raster_diagnostics(col: Collision, cell=1.0):
    """Top-down raster over the footprint (1 m cells, triangles whose centre-sampled cell is covered): coincident /
    near-coincident layered surfaces (z-fighting candidates), interior holes, building base vs ground.
    All numbers are LOCAL-MEASURED on the collision product (which derives from the same feature records as the visual)."""
    skip_cls = [col.classes.index(c) for c in ("building",) if c in col.classes]
    nz = np.abs(np.cross(col.tri[:, 1] - col.tri[:, 0], col.tri[:, 2] - col.tri[:, 0])[:, 2])
    flat = nz > 1e-6          # all non-vertical triangles; buildings count for coverage but not for layering
    lo = col.v.min(0)[:2]
    hi = col.v.max(0)[:2]
    nx, ny = int(np.ceil((hi[0] - lo[0]) / cell)), int(np.ceil((hi[1] - lo[1]) / cell))
    # sample points: cell centres inside each triangle's bbox, tested by barycentric (vectorised per triangle-size bucket)
    ids = np.nonzero(flat)[0]
    cells, zs, sf, bl = [], [], [], []
    tri = col.tri
    for k0 in range(0, len(ids), 200000):
        blk = ids[k0:k0 + 200000]
        T = tri[blk]
        a, b, d = T[:, 0], T[:, 1], T[:, 2]
        mn = np.floor((T[:, :, :2].min(1) - lo) / cell).astype(int)
        mx = np.floor((T[:, :, :2].max(1) - lo) / cell).astype(int)
        w = np.clip(mx - mn + 1, 1, 64)
        for dx in range(int(w[:, 0].max())):
            for dy in range(int(w[:, 1].max())):
                ok = (dx < w[:, 0]) & (dy < w[:, 1])
                ii = np.nonzero(ok)[0]
                ci = mn[ii, 0] + dx
                cj = mn[ii, 1] + dy
                px = lo[0] + (ci + 0.5) * cell
                py = lo[1] + (cj + 0.5) * cell
                A, B, D = a[ii], b[ii], d[ii]
                det = (B[:, 1] - D[:, 1]) * (A[:, 0] - D[:, 0]) + (D[:, 0] - B[:, 0]) * (A[:, 1] - D[:, 1])
                det = np.where(np.abs(det) < 1e-12, 1e-12, det)
                l1 = ((B[:, 1] - D[:, 1]) * (px - D[:, 0]) + (D[:, 0] - B[:, 0]) * (py - D[:, 1])) / det
                l2 = ((D[:, 1] - A[:, 1]) * (px - D[:, 0]) + (A[:, 0] - D[:, 0]) * (py - D[:, 1])) / det
                l3 = 1 - l1 - l2
                inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0) & (ci >= 0) & (ci < nx) & (cj >= 0) & (cj < ny)
                jj = ii[inside]
                cells.append(ci[inside] * ny + cj[inside])
                zs.append((l1 * A[:, 2] + l2 * B[:, 2] + l3 * D[:, 2])[inside])
                sf.append(col.s[blk[jj]])
                bl.append(np.isin(col.tri_class[blk[jj]], skip_cls))
    cells = np.concatenate(cells)
    zs = np.concatenate(zs)
    sf = np.concatenate(sf)
    bl = np.concatenate(bl)
    order = np.lexsort((zs, cells))
    cells, zs, sf, bl = cells[order], zs[order], sf[order], bl[order]
    covered_cells_all = cells
    keep = ~bl
    cells, zs, sf = cells[keep], zs[keep], sf[keep]
    same = (cells[1:] == cells[:-1]) & (sf[1:] != sf[:-1])
    gap = np.where(same, zs[1:] - zs[:-1], np.inf)
    covered = np.zeros(nx * ny, bool)
    covered[np.unique(covered_cells_all)] = True
    res = {"cell_m": cell, "grid": [nx, ny], "layered_pairs_total": int(same.sum())}
    for name, thr in (("coincident_lt_1mm", 1e-3), ("lt_1cm", 1e-2), ("lt_5cm", 5e-2), ("lt_30cm", 0.3)):
        res[name] = int((gap < thr).sum())
    # which class pairs are coincident (<1 cm)
    pairs = collections.Counter()
    for k in np.nonzero(gap < 1e-2)[0]:
        pairs[tuple(sorted((col.classes[col.surf_class[sf[k]]], col.classes[col.surf_class[sf[k + 1]]])))] += 1
    res["coincident_lt_1cm_class_pairs"] = {"/".join(k): v for k, v in pairs.most_common(8)}
    # holes: uncovered cells not 4-connected to the grid border
    cov = covered.reshape(nx, ny)
    unc = ~cov
    reach = np.zeros_like(unc)
    reach[0, :] = unc[0, :]
    reach[-1, :] |= unc[-1, :]
    reach[:, 0] |= unc[:, 0]
    reach[:, -1] |= unc[:, -1]
    while True:
        nxt = reach.copy()
        nxt[1:, :] |= reach[:-1, :] & unc[1:, :]
        nxt[:-1, :] |= reach[1:, :] & unc[:-1, :]
        nxt[:, 1:] |= reach[:, :-1] & unc[:, 1:]
        nxt[:, :-1] |= reach[:, 1:] & unc[:, :-1]
        if (nxt == reach).all():
            break
        reach = nxt
    holes = unc & ~reach
    res["covered_cells"] = int(cov.sum())
    res["uncovered_outside_cells"] = int(reach.sum())
    res["interior_hole_cells"] = int(holes.sum())
    # hole components (4-connected), largest few
    comps = []
    seen = np.zeros_like(holes)
    for i, j in zip(*np.nonzero(holes)):
        if seen[i, j]:
            continue
        stack, cnt, sx, sy = [(i, j)], 0, 0, 0
        seen[i, j] = True
        while stack:
            x, y = stack.pop()
            cnt += 1
            sx += x
            sy += y
            for xx, yy in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= xx < nx and 0 <= yy < ny and holes[xx, yy] and not seen[xx, yy]:
                    seen[xx, yy] = True
                    stack.append((xx, yy))
        comps.append((cnt, lo[0] + (sx / cnt + .5) * cell, lo[1] + (sy / cnt + .5) * cell))
    comps.sort(reverse=True)
    res["interior_hole_components"] = len(comps)
    res["largest_holes_cells_e_n"] = [[c, round(float(e), 1), round(float(n), 1)] for c, e, n in comps[:8]]
    return res


def building_base_check(col: Collision):
    """Per building feature: base z (min vertex z) vs highest non-building walkable surface under its footprint centroid
    vertices' mean xy. Report distribution of (base - ground)."""
    bi = col.classes.index("building") if "building" in col.classes else None
    if bi is None:
        return {}
    out = []
    sidx = np.nonzero(col.surf_class == bi)[0]
    sel = np.nonzero(col.tri_class == bi)[0]
    order = np.argsort(col.s[sel], kind="stable")
    sel = sel[order]
    ss = col.s[sel]
    bounds = np.searchsorted(ss, sidx)
    bounds_end = np.searchsorted(ss, sidx, side="right")
    for si, a, b in zip(sidx, bounds, bounds_end):
        if b <= a:
            continue
        vv = col.tri[sel[a:b]].reshape(-1, 3)
        base = vv[:, 2].min()
        c = vv[vv[:, 2] < base + 0.3][:, :2].mean(0)
        g = col.ground_z(float(c[0]), float(c[1]))
        if g is not None:
            out.append((base - g, col.surf_fid[si], float(c[0]), float(c[1]), float(base), float(g)))
    d = np.array([o[0] for o in out]) if out else np.zeros(0)
    res = {"buildings_checked": len(out), "base_minus_ground_m_percentiles_0_5_50_95_100":
           [round(float(x), 2) for x in np.percentile(d, [0, 5, 50, 95, 100])] if len(d) else None,
           "floating_gt_0p5m": int((d > 0.5).sum()), "sunken_lt_minus_0p5m": int((d < -0.5).sum())}
    worst = sorted(out, key=lambda o: -abs(o[0]))[:5]
    res["worst"] = [{"feature": w[1], "e": round(w[2], 1), "n": round(w[3], 1), "base": round(w[4], 2), "ground": round(w[5], 2)}
                    for w in worst]
    return res
