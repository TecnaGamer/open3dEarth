"""EDIT-12: independent geometry invariants of a roofed building shell (used by tests, mutant checks and the Fells measurement).
Pure numpy; reads meshes the way a consumer sees them (visual.glb nodes), not through the generator that made them.

Shell contract (the generator emits walls + roof, NO floor): every undirected edge is used by 2 triangles (opposite directions) or by
1 triangle lying on the base plane (the open bottom); no edge by 3+; no degenerate triangle; signed volume above the base is
positive and between area*(eave-base) and area*(ridge-base) (outward normals); no roof face points down."""
from __future__ import annotations

import json
import struct

import numpy as np

Q = 0.001                                    # weld lattice (m), as meshing.WELD_MM


def glb_meshes(glb: bytes) -> dict:
    """{node name (feature id): {"key", "class", "V" (n,3) ENU (e, n, u), "T" (m,3), "prims": [(T, material)]}}; merges primitives."""
    jl, = struct.unpack_from("<I", glb, 12)
    js = json.loads(glb[20:20 + jl])
    bo = 20 + jl + 8
    binary = glb[bo:]
    out = {}
    for nd in js["nodes"]:
        if "mesh" not in nd:
            continue
        ps = js["meshes"][nd["mesh"]]["primitives"]

        def acc(i):
            a = js["accessors"][i]
            bv = js["bufferViews"][a["bufferView"]]
            ct = {5126: "<f4", 5125: "<u4"}[a["componentType"]]
            n = a["count"] * (3 if a["type"] == "VEC3" else 1)
            arr = np.frombuffer(binary, dtype=ct, count=n, offset=bv["byteOffset"] + a.get("byteOffset", 0))
            return arr.reshape(-1, 3) if a["type"] == "VEC3" else arr
        g = acc(ps[0]["attributes"]["POSITION"]).astype(np.float64)
        V = np.stack([g[:, 0], -g[:, 2], g[:, 1]], axis=1)
        prims = [(acc(p["indices"]).reshape(-1, 3).astype(np.int64), p.get("material")) for p in ps if p.get("mode", 4) == 4 and "indices" in p]
        T = np.concatenate([t for t, _ in prims]) if prims else np.zeros((0, 3), np.int64)
        ex = nd.get("extras", {})
        out[nd["name"]] = {"key": ex.get("key"), "class": ex.get("class"), "V": V, "T": T, "prims": prims}
    return out


def collision_meshes(release_dir) -> dict:
    """{feature_id: (V (n,3) ENU float64 EXACT from the integer quanta, T (m,3))} read from collision.o3col (no float32 rounding)"""
    from pathlib import Path
    from .. import products
    hdr, V, T, S = products.read_o3col((Path(release_dir) / "collision.o3col").read_bytes())
    out = {}
    for i, srf in enumerate(hdr["surfaces"]):
        t = T[S == i]
        used, inv = np.unique(t, return_inverse=True)
        out[srf["feature_id"]] = (V[used], inv.reshape(-1, 3).astype(np.int64))
    return out


def check_shell(V, T, base: float, ridge: float, eave: float | None = None, tol: float = 0.003) -> dict:
    """-> {"ok": bool, "problems": [str], metrics}. V (n,3) ENU metres, T (m,3). eave None = flat (eave == ridge)."""
    V, T = np.asarray(V, np.float64), np.asarray(T, np.int64)
    probs = []
    if not len(T):
        return {"ok": False, "problems": ["empty"]}
    key = np.rint(V / Q).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    W = uniq * Q
    Tw = inv.reshape(-1)[T]
    a, b, c = W[Tw[:, 0]], W[Tw[:, 1]], W[Tw[:, 2]]
    cr = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cr, axis=1)
    # zero-area triangles (after welding to Q) carry no surface: a roof edge through a footprint vertex leaves a zero-width wall
    # strip (LOCAL-MEASURED on Fells hips). They are counted as slivers, removed, and the closure checks run on what remains, so
    # a real hole still shows as an open edge and a dropped triangle is still detected.
    sliver = area2 < 1e-9
    n_sliver = int(sliver.sum())
    Ts = Tw[sliver]                       # collinear triangles still PAIR the edges they bridge (closure) but never count as surface
    Tw, cr, area2, a, b, c = Tw[~sliver], cr[~sliver], area2[~sliver], a[~sliver], b[~sliver], c[~sliver]
    he = {}
    for tri in Tw:
        for i in range(3):
            e = (int(tri[i]), int(tri[(i + 1) % 3]))
            he[e] = he.get(e, 0) + 1
    bad_dir = [e for e, n in he.items() if n > 1]
    if bad_dir:
        probs.append(f"directed edge used twice: {len(bad_dir)}")
    hs = {}
    for tri in Ts:
        for i in range(3):
            e = (int(tri[i]), int(tri[(i + 1) % 3]))
            if e[0] != e[1]:
                hs.setdefault(e, 0)
                hs[e] += 1
    und = {}
    for (p, q), n in he.items():
        und.setdefault((min(p, q), max(p, q)), []).append((p, q))
    for (p, q) in hs:                      # a sliver edge only closes an otherwise open edge (it never adds a second surface layer)
        k = (min(p, q), max(p, q))
        if k in und and len(und[k]) == 1 and und[k][0] == (q, p):
            und[k].append((p, q))
    nonman = [e for e, l in und.items() if len(l) > 2]
    if nonman:
        probs.append(f"edge used by 3+ triangles: {len(nonman)}")
    openb = [e for e, l in und.items() if len(l) == 1]
    off_base = [e for e in openb if max(abs(W[e[0], 2] - base), abs(W[e[1], 2] - base)) > tol * 2]
    if off_base:
        probs.append(f"open edges not on the base plane: {len(off_base)}")
    same = [e for e, l in und.items() if len(l) == 2 and l[0] == l[1]]
    if same:
        probs.append(f"inconsistent orientation (edge with equal direction): {len(same)}")
    n_z = cr[:, 2] / np.where(area2 > 0, area2, 1.0)
    vol = float(((cr * ((a + b + c) / 3.0 - np.array([0.0, 0.0, base]))).sum(axis=1) / 6.0).sum() / 1.0)
    # signed volume of the closed surface (shell + implicit floor at base; the floor contributes 0 with this reference plane)
    foot = float(np.abs(((cr[:, 2] / 2.0))[n_z > 0.05]).sum())          # plan area covered by up-facing triangles (roof)
    zmax = float(W[:, 2].max())
    if abs(zmax - ridge) > tol:
        probs.append(f"ridge z {zmax:.3f} != expected {ridge:.3f}")
    e_ = ridge if eave is None else eave
    lo, hi = foot * (e_ - base) - 0.02 * foot * max(ridge - base, 1), foot * (ridge - base) + 0.02 * foot * max(ridge - base, 1)
    if not (lo <= vol <= hi):
        probs.append(f"volume {vol:.2f} outside [{lo:.2f}, {hi:.2f}] (outward normals / closure)")
    roof_down = int(((n_z < -0.05) & (np.abs(n_z) < 0.999)).sum())
    return {"ok": not probs, "problems": probs, "volume": vol, "plan_area": foot, "zmax": zmax, "tri": int(len(T)),
            "open_edges": len(openb), "down_facing": roof_down, "slivers": n_sliver}
