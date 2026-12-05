"""Draped road-marking ribbon meshes from a release's markings.json (INT-3, VISUAL_ONLY), shared by the baseline renderer and
the static web viewer. Render-only lift; the product itself is on-surface."""
from __future__ import annotations

import collections
from pathlib import Path

import numpy as np

PAINT = {"white": (240, 240, 236), "yellow": (238, 196, 30)}
MARK_LIFT_M = 0.004          # RENDER-ONLY lift (+ polygonOffset) against z-fighting; the product itself is on-surface


def marking_mesh(rel: Path):
    """markings.json (INT-3, VISUAL_ONLY) -> {colour: (pos float32 glTF, idx uint32)}: ribbons of width_mm around
    every draped run (plan normals), arrows as their triangulated draped outline. None if the release has none."""
    mp = rel / "markings.json"
    if not mp.is_file():
        return None
    from . import product as PR
    import shapely
    doc = PR.decode(mp.read_bytes())
    acc = collections.defaultdict(lambda: ([], []))
    for m in doc["markings"]:
        col = PAINT.get(m["colour_class"], (255, 0, 255))
        P_, I_ = acc[col]
        w = m["width_mm"] / 2000.0
        for p in m["pieces"]:
            for r in PR.runs_enu(doc, p):
                if len(r) < 2:
                    continue
                base = sum(len(x) for x in P_)
                if p.get("closed"):
                    poly = shapely.Polygon(r[:, :2])
                    if not poly.is_valid or poly.area <= 0:
                        continue
                    tris = [t for t in shapely.get_parts(shapely.delaunay_triangles(shapely.multipoints(r[:, :2])))
                            if poly.contains(t.centroid)]
                    V, ix = [], []
                    for t in tris:
                        for x, y in list(t.exterior.coords)[:3]:
                            z = r[np.argmin(np.hypot(r[:, 0] - x, r[:, 1] - y)), 2]
                            V.append([x, y, z + MARK_LIFT_M])
                            ix.append(base + len(ix))
                    if V:
                        P_.append(np.array(V)); I_.append(np.array(ix))
                    continue
                d = np.diff(r[:, :2], axis=0)
                n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
                nv = np.r_[n[:1], 0.5 * (n[1:] + n[:-1]), n[-1:]]
                nv /= np.maximum(np.hypot(nv[:, 0], nv[:, 1]), 1e-9)[:, None]
                L = np.c_[r[:, :2] + w * nv, r[:, 2] + MARK_LIFT_M]
                R = np.c_[r[:, :2] - w * nv, r[:, 2] + MARK_LIFT_M]
                k = len(r)
                P_.append(np.r_[L, R])
                a = np.arange(k - 1)
                I_.append(base + np.c_[a, a + k, a + 1, a + 1, a + k, a + k + 1].ravel())
    out = {}
    for col, (P_, I_) in acc.items():
        if not P_:
            continue
        V = np.concatenate(P_)
        out[col] = (np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype("<f4"), np.concatenate(I_).astype("<u4"))
    return out
