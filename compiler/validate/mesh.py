"""Mesh helpers shared by the checks: exact welding and per-feature edge incidence (VAL-1), geodetic plan (VAL-1 fix)."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from ..coordinates import Q
from .sources import GRS80_A, GRS80_F, ToFrame


def geodetic_plan(scene):
    """The scene with plan x,y taken along the ELLIPSOID NORMAL (plumb line) onto the frame origin height, instead of
    along the frame's z axis; z, topology and features are unchanged. The frame is a tangent-plane ENU frame, in which
    a plumb line at plan distance d from the origin leans by ~d/R: a plumb wall of height H then spans a strip H*d/R
    wide in frame x,y that no up-facing triangle covers, although ground and roof edges are vertically above each
    other. Plan coverage (is there a surface above/below this point) is a statement about plumb lines, so it is measured
    here. This is a coordinate change, not a tolerance: a gap between two edges keeps its true horizontal width,
    whatever walls stand next to it. A scene without a frame record (synthetic) is returned unchanged."""
    if "geodetic_plan" not in scene._cache:
        rec = scene.meta.get("frame_record")
        if rec is None or not len(scene.V):
            return scene
        to = ToFrame(rec, None)
        _check_chords(scene)
        p = to.origin + scene.V @ to.basis                          # ECEF
        e2 = GRS80_F * (2 - GRS80_F)
        r = np.hypot(p[:, 0], p[:, 1])
        lat = np.arctan2(p[:, 2], r * (1 - e2))
        for _ in range(6):
            N = GRS80_A / np.sqrt(1 - e2 * np.sin(lat) ** 2)
            lat = np.arctan2(p[:, 2] + e2 * N * np.sin(lat), r)
        h = r * np.cos(lat) + p[:, 2] * np.sin(lat) - GRS80_A * np.sqrt(1 - e2 * np.sin(lat) ** 2)
        lon = np.arctan2(p[:, 1], p[:, 0])
        n = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)
        foot = p - (h - to.h0)[:, None] * n
        V = np.array(scene.V, np.float64)
        V[:, :2] = ((foot - to.origin) @ to.basis.T)[:, :2]
        scene._cache["geodetic_plan"] = replace(scene, V=V, _cache={})
    return scene._cache["geodetic_plan"]


def _check_chords(scene):
    """geodetic_plan moves vertices and keeps edges straight. A straight 3D edge of length L sags L^2/8R below the
    ellipsoid, so at distance d from the origin its true plan image bows by L^2 d / 8R^2 (R-VAL1: a 1.5 km edge hides a
    ~25 um slit). Refuse to measure when that could reach half a product quantum (compiled edges: ~90 m at <1 km)."""
    if not len(scene.T):
        return
    P = scene.V[scene.T]
    L = float(np.linalg.norm(P - np.roll(P, 1, axis=1), axis=2).max())
    d = float(np.hypot(scene.V[:, 0], scene.V[:, 1]).max())
    bow = L * L * d / (8 * GRS80_A ** 2)
    if bow > Q / 2:
        raise ValueError(f"geodetic_plan: edge {L:.0f} m at {d:.0f} m from origin bows {bow * 1e6:.1f} um in plan; "
                         "subdivide before measuring")


def weld(scene):
    """Canonical vertex id per vertex: identical float64 coordinates -> one id (products derive every vertex from
    int quanta through one function, so shared quanta give identical doubles)."""
    if "weld" not in scene._cache:
        V = np.ascontiguousarray(scene.V)
        if not len(V):
            scene._cache["weld"] = (np.zeros(0, np.int64), 0)
        else:
            _, inv = np.unique(V.view(np.dtype((np.void, V.dtype.itemsize * 3))).ravel(), return_inverse=True)
            scene._cache["weld"] = (inv.astype(np.int64).ravel(), int(inv.max()) + 1)
    return scene._cache["weld"]


def edges(scene, tri_sel):
    """Edge incidence of the selected triangles, grouped per feature.
    Returns dict of arrays over unique (feature, lo, hi) edges: f, lo, hi, count, signsum, tri (one incident
    triangle), side (0..2 edge slot of that triangle)."""
    cid, n = weld(scene)
    tri_sel = np.asarray(tri_sel, np.int64)
    C = cid[scene.T[tri_sel]]                                     # (k,3) canonical ids
    u = np.concatenate([C[:, 0], C[:, 1], C[:, 2]])
    v = np.concatenate([C[:, 1], C[:, 2], C[:, 0]])
    tri = np.concatenate([tri_sel] * 3)
    side = np.repeat(np.arange(3), len(tri_sel))
    f = scene.S[tri]
    lo, hi = np.minimum(u, v), np.maximum(u, v)
    sign = np.where(u < v, 1, -1)
    N = np.int64(n + 1)
    key = (f.astype(np.int64) * N + lo) * N + hi
    order = np.argsort(key, kind="stable")
    ks = key[order]
    first = np.r_[True, ks[1:] != ks[:-1]] if len(ks) else np.zeros(0, bool)
    grp = np.cumsum(first) - 1
    starts = np.flatnonzero(first)
    count = np.bincount(grp, minlength=len(starts)) if len(ks) else np.zeros(0, int)
    signsum = np.bincount(grp, weights=sign[order], minlength=len(starts)).astype(np.int64) if len(ks) else count
    o = order[starts]
    return {"f": f[o], "lo": lo[o], "hi": hi[o], "count": count, "signsum": signsum, "tri": tri[o], "side": side[o],
            "u": u[o], "v": v[o]}


def boundary_segments(scene, tri_sel):
    """Boundary edges (used once within their feature) of the selected triangles, oriented as in their triangle.
    Returns (f, tri, A (k,3), B (k,3))."""
    e = edges(scene, tri_sel)
    b = e["count"] == 1
    tri, side = e["tri"][b], e["side"][b]
    T = scene.T[tri]
    A = scene.V[T[np.arange(len(T)), side]]
    B = scene.V[T[np.arange(len(T)), (side + 1) % 3]]
    return e["f"][b], tri, A, B


def per_feature_counts(f, n):
    return np.bincount(f, minlength=n) if len(f) else np.zeros(n, np.int64)
