"""M3-T visual normals (VISUAL-ONLY; never used for collision or authority).

crease_normals: vertex normals for a set of triangle meshes that share vertices by exact integer position (ECEF
quanta), so shading is continuous across feature boundaries (terrain / road / verge) where the surface is.
Per (vertex, triangle) corner: normal = sum of area-weighted face normals of the triangles around that vertex whose
face normal is within `crease_deg` of this triangle's normal (the triangle itself always counts). Edges sharper than
the crease therefore keep split normals (cliff tops, kerbs, embankment toes); smooth ground is smooth-shaded.
split=False (delivered): the feature topology is kept (validate.artifacts requires visual topology == feature
topology), so each feature vertex gets the area-weighted mean of its corner normals: creases are exact at feature
boundaries (vertices are per feature) and smeared over one triangle inside a feature. split=True: corners with equal
normals (1e-6) are merged, others split the vertex (exact creases; needs a topology-remap contract). Deterministic.
"""
from __future__ import annotations

import numpy as np

NORMALS_VERSION = "crease-normals@1"


def crease_normals(meshes, crease_deg: float, split: bool = False):
    """meshes: list of (key_q (n,3) int64 weld keys, pos (n,3) float64 local metres, tris (m,3) int64).
    Returns list of (pos2 (n2,3), nrm2 (n2,3) unit float64, tris2 (m,3)) per input mesh."""
    if not meshes:
        return []
    offs = np.cumsum([0] + [len(k) for k, _, _ in meshes])
    toffs = np.cumsum([0] + [len(t) for _, _, t in meshes])
    K = np.concatenate([k for k, _, _ in meshes]).astype(np.int64)
    Pp = np.concatenate([p for _, p, _ in meshes]).astype(np.float64)
    T = np.concatenate([t + o for (_, _, t), o in zip(meshes, offs[:-1])]).astype(np.int64)
    _, vid = np.unique(K, axis=0, return_inverse=True)
    vid = vid.ravel()
    a, b, c = Pp[T[:, 0]], Pp[T[:, 1]], Pp[T[:, 2]]
    fn = np.cross(b - a, c - a)                                   # |fn| = 2 area
    ln = np.linalg.norm(fn, axis=1)
    fu = fn / np.where(ln > 0, ln, 1.0)[:, None]
    m = len(T)
    cv = vid[T].ravel()                                           # corner -> welded vertex
    cf = np.repeat(np.arange(m), 3)                               # corner -> face
    o = np.lexsort((cf, cv))
    cv_s, cf_s = cv[o], cf[o]
    starts = np.flatnonzero(np.r_[True, cv_s[1:] != cv_s[:-1]])
    deg = np.diff(np.r_[starts, len(cv_s)])
    gdeg = np.repeat(deg, deg)                                    # degree of each sorted corner's vertex
    gstart = np.repeat(starts, deg)
    cosc = np.cos(np.radians(crease_deg))
    acc = np.zeros((len(cv_s), 3))
    idx = np.arange(len(cv_s))
    chunk = 2_000_000
    pos = 0
    while pos < len(idx):                                         # pairs (corner i, corner j of the same vertex)
        tot = np.cumsum(gdeg[pos:])
        end = pos + int(np.searchsorted(tot, chunk, side="right")) + 1
        end = min(end, len(idx))
        ii = np.repeat(idx[pos:end], gdeg[pos:end])
        rs = np.repeat(np.cumsum(gdeg[pos:end]) - gdeg[pos:end], gdeg[pos:end])
        jj = gstart[ii] + (np.arange(len(ii)) - rs)
        fi, fj = cf_s[ii], cf_s[jj]
        ok = np.einsum("ij,ij->i", fu[fi], fu[fj]) >= cosc
        ok |= fi == fj
        np.add.at(acc, ii[ok], fn[fj[ok]])
        pos = end
    nl = np.linalg.norm(acc, axis=1)
    nrm_s = acc / np.where(nl > 0, nl, 1.0)[:, None]
    fallback = nl == 0
    nrm_s[fallback] = fu[cf_s[fallback]]
    corner_n = np.empty_like(nrm_s)
    corner_n[o] = nrm_s                                           # back to corner order (face*3 + slot)
    out = []
    for mi, (key, p, t) in enumerate(meshes):
        if not len(t):
            out.append((p, np.zeros((len(p), 3)), t))
            continue
        c0, c1 = 3 * toffs[mi], 3 * toffs[mi + 1]
        cn = corner_n[c0:c1]
        if not split:                     # topology kept: one normal per feature vertex (area-weighted corner mean)
            acc_v = np.zeros((len(p), 3))
            np.add.at(acc_v, t.ravel(), cn * np.repeat(ln[toffs[mi]:toffs[mi + 1]], 3)[:, None])
            nv = np.linalg.norm(acc_v, axis=1)
            used = nv > 0
            n2 = np.zeros((len(p), 3))
            n2[:, 2] = 1.0
            n2[used] = acc_v[used] / nv[used][:, None]
            out.append((p, n2, t))
            continue
        lv = t.ravel()
        q = np.rint(cn * 1e6).astype(np.int64)
        rec = np.column_stack([lv, q])
        uniq, inv = np.unique(rec, axis=0, return_inverse=True)
        inv = inv.ravel()
        first = np.full(len(uniq), -1, np.int64)
        first[inv[::-1]] = np.arange(len(inv))[::-1]
        p2 = p[uniq[:, 0]]
        n2 = cn[first]
        n2 = n2 / np.linalg.norm(n2, axis=1)[:, None]
        out.append((p2, n2, inv.reshape(-1, 3).astype(np.int64)))
    return out
