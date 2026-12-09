"""Road and ground look at driver height (ROAD-1, opt-in `--road-look [STYLE]`; docs/ROAD_LOOK.md, DESIGN.md 21).

ONE owner for: kerb bands, kerb faces and gutter bands along carriageway edges; paving UV direction; lane-arrow
symbols. Everything is VISUAL ONLY (collision stays as released, invariant I1). Without the flag nothing here runs.

Where a kerb is comes from the released surfaces: boundary edges of the carriageway (up-facing triangles of class
`road`), classified by the released surface just outside (NEIGHBOUR_RULES). What it looks like comes from ONE style
table (STYLES), chosen by the release's lane-table country (COUNTRY_STYLE) or by name. Nothing names a city.

Labels: kerb widths, stone lengths, gutter widths, albedos, face thresholds: ESTIMATES. Grime, stone tint, granite
speckle: INVENTED. Kerb positions: DEDUCED from released surfaces.
"""
from __future__ import annotations

import hashlib
import math
import zlib
from collections import Counter, defaultdict

import numpy as np

from . import check as CK
from . import level as LV

STYLE_VERSION = "o3e-road-look@1"
CORRIDOR_M = 120.0               # carriageway edges within this distance of the route lane
SEAM_PROBE_M = 0.05              # carriageway found this far outward -> a seam between road features, not an edge
PROBES_M = (0.10, 0.30)          # neighbour surface probes outward of the edge
PROBE_DZ_M = 0.5                 # a neighbour surface must lie within this height of the edge
SEAM_DZ_M = 0.3
FACE_MIN_DZ_M = 0.03             # neighbour higher by more -> a visual kerb face fills the released step (ESTIMATE)
FACE_MAX_DZ_M = 0.30             # higher than this is a wall or quay, not a kerb (ESTIMATE)
LIFT_KERB_M = 0.012              # above the delivered collision floor (markings 0.02, covers 0.015, rails 0.025)
LIFT_GUTTER_M = 0.008
FLOOR_NUDGE_M = 0.01             # floor samples of a band's edge-side vertices are taken this far into the band
MAX_SEG_M = 0.5                  # strip vertex spacing (draping)
SIMPLIFY_M = 0.01                # Douglas-Peucker tolerance on the released edge polyline
MIN_CHAIN_M = 1.0
MITRE_MAX = 2.0
PX_PER_M = 256                   # texel density of the generated bands (the daylight asphalt has 256 px/m)
CARRIAGEWAY_CLASSES = ("road",)
PAVING_SETS = ("paving_block", "paving_brick_red", "open_paving")
GRIME_SETS = ("asphalt", "asphalt_red", "concrete")    # stochastic: a band of the same grain has no visible seam
PAVING_ELONGATION = 3.0          # principal-axis fallback only for features at least this elongated

# (feature class, o3e material or None = any) -> kind. First match wins; no match = "none" (counted, not guessed).
NEIGHBOUR_RULES = (
    ("road", None, "none"),
    ("footway", None, "kerb"),
    ("road_verge", None, "kerb"),
    ("terrain", "o3e.mat.paving_block", "kerb"),
    ("terrain", "o3e.mat.open_paving", "kerb"),
    ("terrain", "o3e.mat.grass", "kerb"),
    ("terrain", "o3e.mat.soil", "kerb"),
    ("terrain", "o3e.mat.shrub_ground", "kerb"),
    ("terrain", "o3e.mat.sand", "kerb"),
)

# Styles (ESTIMATES: NL trottoirband ~13-15 cm top, 1 m stones; US cast curb with control joints and a gutter pan;
# granite curbs of historic US streets, stones of mixed length). Albedo = target mean linear luminance.
STYLES = {
    "concrete_kerb": {"kerb": {"kind": "concrete", "top_w": 0.15, "stones_m": (1.0, 1.0, 1.0, 1.0), "albedo": 0.30},
                      "gutter": {"kind": "grime", "w": 0.25}},
    "concrete_curb_gutter": {"kerb": {"kind": "concrete", "top_w": 0.15, "stones_m": (3.0,), "albedo": 0.32},
                             "gutter": {"kind": "pan", "w": 0.5, "joint_m": 3.0, "albedo": 0.30}},
    "granite_curb": {"kerb": {"kind": "granite", "top_w": 0.15, "stones_m": (1.2, 1.8, 1.5, 2.1), "albedo": 0.22},
                     "gutter": {"kind": "grime", "w": 0.25}},
}
COUNTRY_STYLE = {"NL": "concrete_kerb", "BE": "concrete_kerb", "DE": "concrete_kerb", "US": "concrete_curb_gutter"}
DEFAULT_STYLE = "concrete_kerb"
ROUGH_TARGET = {"concrete": 0.85, "granite": 0.72, "pan": 0.86}


def resolve_style(rel, name):
    """-> (style name, how chosen). name None/'auto': from the release lane tables' majority country."""
    if name not in (None, "auto"):
        if name not in STYLES:
            raise ValueError(f"--road-look: unknown style {name!r} (known: {sorted(STYLES)})")
        return name, "flag"
    mk = getattr(rel, "markings", None) or {}
    cnt = Counter(t.get("country") for t in mk.get("lane_tables", []) or [] if isinstance(t, dict) and t.get("country"))
    if cnt:
        country = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        return COUNTRY_STYLE.get(country, DEFAULT_STYLE), f"country {country} (release lane tables)"
    return DEFAULT_STYLE, "default (no country in the release)"


def _rule(cls, mat):
    for c, m, kind in NEIGHBOUR_RULES:
        if c == cls and (m is None or m == mat):
            return kind
    return "none"


# ---- geometry helpers ------------------------------------------------------------------------------------------------
def boundary_edges(C):
    """C (m,3,3) up-facing triangles, counter-clockwise from above. -> (P0, P1, a, b, tri): directed boundary edges
    (used by one triangle), the interior on the LEFT of P0 -> P1; a, b vertex ids (exact positions, mm keys)."""
    m = len(C)
    if m == 0:
        z = np.zeros((0, 3))
        return z, z, np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.int64)
    key = np.round(C.reshape(-1, 3) * 1000.0).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel().reshape(m, 3)
    a = vid[:, [0, 1, 2]].ravel()
    b = vid[:, [1, 2, 0]].ravel()
    und = np.minimum(a, b) * (int(vid.max()) + 1) + np.maximum(a, b)
    _, inv, cnt = np.unique(und, return_inverse=True, return_counts=True)
    once = (cnt[inv.ravel()] == 1) & (a != b)
    ti = np.repeat(np.arange(m), 3)[once]
    k = np.tile([0, 1, 2], m)[once]
    return C[ti, k], C[ti, (k + 1) % 3], a[once], b[once], ti


def _nearest_hit(ground, xy, zref, max_dz):
    """Per point: (z, triangle) of the hit nearest in height to zref within max_dz, else (nan, -1)."""
    z_out = np.full(len(xy), np.nan)
    t_out = np.full(len(xy), -1, np.int64)
    if len(xy) == 0 or len(ground.idx) == 0:
        return z_out, t_out
    rows, z, tri = ground.heights(xy)
    dz = np.abs(z - zref[rows])
    ok = dz <= max_dz
    rows, z, tri, dz = rows[ok], z[ok], tri[ok], dz[ok]
    order = np.lexsort((tri, dz, rows))
    rows, z, tri = rows[order], z[order], tri[order]
    first = np.ones(len(rows), bool)
    first[1:] = rows[1:] != rows[:-1]
    z_out[rows[first]] = z[first]
    t_out[rows[first]] = tri[first]
    return z_out, t_out


def chains(a, b):
    """Directed edges (a[i] -> b[i]) -> list of edge-index lists, each a walk; starts first at edges with no
    incoming edge, then the remaining cycles. Deterministic (edge order)."""
    out_e = defaultdict(list)
    has_in = set(b.tolist())
    for i, v in enumerate(a.tolist()):
        out_e[v].append(i)
    used = np.zeros(len(a), bool)
    res = []
    order = [i for i in range(len(a)) if int(a[i]) not in has_in] + list(range(len(a)))
    for i0 in order:
        if used[i0]:
            continue
        walk, i = [], i0
        while i is not None and not used[i]:
            used[i] = True
            walk.append(i)
            nxt = [j for j in out_e[int(b[i])] if not used[j]]
            i = nxt[0] if nxt else None
        res.append(walk)
    return res


def simplify(X, tol=SIMPLIFY_M):
    """Douglas-Peucker in XY (keeps first and last). X (n,3) -> (k,3)."""
    n = len(X)
    if n <= 2:
        return X
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        p, q = X[i, :2], X[j, :2]
        d = q - p
        L = float(np.hypot(*d))
        seg = X[i + 1:j, :2] - p
        dist = np.abs(seg[:, 0] * d[1] - seg[:, 1] * d[0]) / L if L > 1e-12 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return X[keep]


def densify(X, step=MAX_SEG_M):
    out = [X[:1]]
    for p, q in zip(X[:-1], X[1:]):
        k = max(1, int(math.ceil(float(np.hypot(*(q[:2] - p[:2]))) / step)))
        t = (np.arange(1, k + 1) / k)[:, None]
        out.append(p + (q - p) * t)
    return np.concatenate(out)


def right_normals(X):
    """Per-vertex unit right normals (mitred, clamped) of an XY polyline, and the arc length."""
    d = np.diff(X[:, :2], axis=0)
    L = np.hypot(d[:, 0], d[:, 1])
    d = d / np.maximum(L, 1e-12)[:, None]
    ns = np.stack([d[:, 1], -d[:, 0]], axis=1)
    nv = np.vstack([ns[:1], ns[:-1] + ns[1:], ns[-1:]])
    nl = np.hypot(nv[:, 0], nv[:, 1])
    bad = nl < 1e-9
    nv[bad] = np.vstack([ns[:1], ns])[bad]
    nv = nv / np.maximum(np.hypot(nv[:, 0], nv[:, 1]), 1e-12)[:, None]
    ref = np.vstack([ns[:1], ns])
    cosv = np.maximum((nv * ref).sum(axis=1), 1.0 / MITRE_MAX)
    return nv / cosv[:, None], np.concatenate([[0.0], np.cumsum(L)])


def triangulate(poly):
    """Ear clipping of a simple polygon (n,2+) -> (k,3) indices into poly, counter-clockwise. A polygon that is not
    simple, has non-finite coordinates or fewer than 3 distinct points raises ValueError (fail closed)."""
    P = np.asarray(poly, np.float64)
    if not np.isfinite(P).all():
        raise ValueError("symbol outline has non-finite coordinates")
    xy = P[:, :2]
    idx = [0]
    for i in range(1, len(xy)):
        if np.hypot(*(xy[i] - xy[idx[-1]])) > 1e-6:
            idx.append(i)
    if len(idx) > 1 and np.hypot(*(xy[idx[-1]] - xy[idx[0]])) <= 1e-6:
        idx.pop()
    n = len(idx)
    if n < 3:
        raise ValueError("symbol outline has fewer than 3 distinct points")
    q = xy[idx]
    area2 = float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))
    if abs(area2) < 1e-9:
        raise ValueError("symbol outline has no area")
    for i in range(n):                                  # simple: no two non-adjacent edges intersect
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _seg_cross(q[i], q[(i + 1) % n], q[j], q[(j + 1) % n]):
                raise ValueError("symbol outline is not simple (self-intersecting)")
    ring = list(range(n)) if area2 > 0 else list(range(n))[::-1]
    tris = []
    guard = 0
    while len(ring) > 3:
        guard += 1
        if guard > 10 * n * n:
            raise ValueError("symbol outline could not be triangulated")
        for k in range(len(ring)):
            i0, i1, i2 = ring[k - 1], ring[k], ring[(k + 1) % len(ring)]
            a, b, c = q[i0], q[i1], q[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue                                 # reflex or degenerate corner
            if any(_in_tri(q[j], a, b, c) for j in ring if j not in (i0, i1, i2)):
                continue
            tris.append((idx[i0], idx[i1], idx[i2]))
            ring.pop(k)
            break
        else:
            raise ValueError("symbol outline could not be triangulated")
    tris.append((idx[ring[0]], idx[ring[1]], idx[ring[2]]))
    return np.array(tris, np.int64)


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _seg_cross(p1, p2, p3, p4):
    d1, d2 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    d3, d4 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and min(abs(d1), abs(d2), abs(d3), abs(d4)) > 1e-12


def _in_tri(p, a, b, c):
    return _orient(a, b, p) >= -1e-12 and _orient(b, c, p) >= -1e-12 and _orient(c, a, p) >= -1e-12


# ---- the look -------------------------------------------------------------------------------------------------------
class RoadLook:
    """Built once per package. `paving_uv` is asked during the visual pass; `strips` after the collision is known;
    `symbols` with the markings; `write_maps` per generated material."""

    def __init__(self, rel, tex, lane, skip=(), style=None, daylight=False, log=print):
        self.rel, self.tex, self.daylight, self.log = rel, tex, daylight, log
        self.style_name, self.style_how = resolve_style(rel, style)
        self.style = STYLES[self.style_name]
        self.lane = np.asarray(lane, np.float64)
        self.mats = {}                                   # BeamNG material name -> generation recipe
        self.report = {"style": STYLE_VERSION, "style_name": self.style_name, "style_chosen_by": self.style_how,
                       "corridor_m": CORRIDOR_M,
                       "labels": {"kerb_positions": "DEDUCED (boundary of the released carriageway surface)",
                                  "kerb_and_gutter_sizes": "ESTIMATE (style table)",
                                  "grime_tint_speckle": "INVENTED (seeded)",
                                  "collision": "unchanged (visual only)"}}
        car, other, other_lab, other_fid = [], [], [], []
        self.car_set = []                                # per carriageway triangle: texture set of its material
        feat_tris = defaultdict(list)                    # paving feature -> up triangles (corridor)
        for vm in rel.visual_meshes(skip):
            P, T = vm["P"], vm["T"]
            if not len(T):
                continue
            Ct = P[T]
            n = np.cross(Ct[:, 1] - Ct[:, 0], Ct[:, 2] - Ct[:, 0])
            ln = np.linalg.norm(n, axis=1)
            up = n[:, 2] > 0.5 * np.maximum(ln, 1e-18)
            if not up.any():
                continue
            Ct = Ct[up]
            Ct = Ct[CK.corridor_filter(Ct, self.lane, CORRIDOR_M + 2.0)]
            if not len(Ct):
                continue
            if vm["class"] in CARRIAGEWAY_CLASSES:
                car.append(Ct)
                self.car_set += [LV.material_key(vm["material"], True)[1]] * len(Ct)
            else:
                other.append(Ct)
                other_lab += [f"{vm['class']}|{vm['material']}"] * len(Ct)
                other_fid += [vm["feature_id"]] * len(Ct)
                if LV.material_key(vm["material"], True)[1] in PAVING_SETS:
                    feat_tris[vm["feature_id"]].append(Ct)
        self.car = np.concatenate(car) if car else np.zeros((0, 3, 3))
        self.car_set = np.array(self.car_set, dtype=object)
        oth = np.concatenate(other) if other else np.zeros((0, 3, 3))
        self.other_lab = np.array(other_lab, dtype=object)
        self.other_fid = np.array(other_fid, dtype=object)
        self.g_car = CK.Ground(self.car)
        self.g_oth = CK.Ground(oth)
        self._classify()
        self.paving_angle = self._paving_angles(feat_tris)
        self.report["paving"] = {"features_aligned": len(self.paving_angle),
                                 "by_kerb": sum(1 for v in self._angle_src.values() if v == "kerb"),
                                 "by_axis": sum(1 for v in self._angle_src.values() if v == "axis"),
                                 "label": "DEDUCED direction (adjoining kerb or the feature's own long axis)"}

    # ---- edges ------------------------------------------------------------------------------------------------------
    def _classify(self):
        P0, P1, a, b, ti = boundary_edges(self.car)
        d = P1[:, :2] - P0[:, :2]
        L = np.hypot(d[:, 0], d[:, 1])
        ok = L > 1e-4
        P0, P1, a, b, ti, d, L = P0[ok], P1[ok], a[ok], b[ok], ti[ok], d[ok], L[ok]
        right = np.stack([d[:, 1], -d[:, 0]], axis=1) / L[:, None]
        mid = (P0 + P1) / 2.0
        zs, _ = _nearest_hit(self.g_car, mid[:, :2] + right * SEAM_PROBE_M, mid[:, 2], SEAM_DZ_M)
        seam = np.isfinite(zs)
        zn = np.full(len(mid), np.nan)
        tn = np.full(len(mid), -1, np.int64)
        for pr in PROBES_M:
            todo = ~seam & ~np.isfinite(zn)
            if not todo.any():
                break
            z, t = _nearest_hit(self.g_oth, mid[todo, :2] + right[todo] * pr, mid[todo, 2], PROBE_DZ_M)
            zn[todo], tn[todo] = z, t
        lab = np.array([self.other_lab[t] if t >= 0 else "" for t in tn], dtype=object)
        dz = zn - mid[:, 2]
        kind = np.array(["seam" if s else (_rule(*l.split("|", 1)) if l else "none")
                         for s, l in zip(seam, lab)], dtype=object)
        wall = (kind == "kerb") & (dz > FACE_MAX_DZ_M)
        lower = (kind == "kerb") & (dz < -FACE_MIN_DZ_M)
        stats = defaultdict(float)
        for k, l, ln, w, lo in zip(kind, lab, L, wall, lower):
            key = "seam_between_road_features" if k == "seam" else (l or "no_surface")
            key += " (higher: wall/quay, no kerb)" if w else " (lower than the road, no kerb)" if lo else ""
            stats[key] += float(ln)
        self.report["edges_m"] = {k: round(v, 1) for k, v in sorted(stats.items())}
        keep = (kind == "kerb") & ~wall & ~lower
        self.edges = {"P0": P0[keep], "P1": P1[keep], "a": a[keep], "b": b[keep], "ti": ti[keep], "dz": dz[keep],
                      "fid": np.array([self.other_fid[t] for t in tn[keep]], dtype=object)}

    def _paving_angles(self, feat_tris):
        self._angle_src = {}
        acc = defaultdict(lambda: np.zeros(2))
        e = self.edges
        d = e["P1"][:, :2] - e["P0"][:, :2]
        L = np.hypot(d[:, 0], d[:, 1])
        ang = np.arctan2(d[:, 1], d[:, 0])
        for f, l, t in zip(e["fid"], L, ang):
            if f in feat_tris:
                acc[f] += l * np.array([math.cos(2 * t), math.sin(2 * t)])
        out = {}
        for f in sorted(feat_tris):
            v = acc.get(f)
            if v is not None and np.hypot(*v) > 1e-6:
                out[f] = 0.5 * math.atan2(v[1], v[0])
                self._angle_src[f] = "kerb"
                continue
            C = np.concatenate(feat_tris[f])[:, :, :2]
            cen = C.mean(axis=1)
            e1, e2 = C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]
            w = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
            if w.sum() <= 0:
                continue
            mu = (cen * w[:, None]).sum(axis=0) / w.sum()
            X, G = C - mu, cen - mu                     # exact area second moment: A/12 (sum v v' + 9 g g')
            S = np.einsum("tki,tkj->tij", X, X) + 9.0 * np.einsum("ti,tj->tij", G, G)
            cov = (S * (w / 12.0)[:, None, None]).sum(axis=0) / w.sum()
            ev, evec = np.linalg.eigh(cov)
            if ev[0] > 0 and ev[1] / ev[0] >= PAVING_ELONGATION ** 2 or ev[0] <= 0 < ev[1]:
                out[f] = math.atan2(evec[1, 1], evec[0, 1])
                self._angle_src[f] = "axis"
        return {f: round(t % math.pi, 6) for f, t in out.items()}

    def paving_uv(self, feature_id, mat_info, P, T):
        """(n,2) per-vertex UVs rotated to the feature's paving direction, or None (world-axis UVs as before)."""
        th = self.paving_angle.get(feature_id)
        if th is None or mat_info.get("set") not in PAVING_SETS:
            return None
        c, s = math.cos(th), math.sin(th)
        rep = mat_info["repeat"]
        return np.stack([(P[:, 0] * c + P[:, 1] * s) / rep[0], (-P[:, 0] * s + P[:, 1] * c) / rep[1]], axis=1)

    # ---- strips -----------------------------------------------------------------------------------------------------
    def strips(self, ground):
        """ground: CK.Ground of the delivered collision near the route. -> {material: (P, T, None, UV)}."""
        e = self.edges
        ks, gs = self.style["kerb"], self.style["gutter"]
        kname = f"o3e_v_road_kerb_{self.style_name}"
        acc = defaultdict(list)
        st = Counter()
        for walk in chains(e["a"], e["b"]):
            X = np.concatenate([e["P0"][walk], e["P1"][walk[-1:]]])
            length = float(np.hypot(*np.diff(X[:, :2], axis=0).T).sum())
            if length < MIN_CHAIN_M:
                st["chains_too_short"] += 1
                continue
            X = densify(simplify(X))
            nv, s = right_normals(X)
            sets = Counter()
            for i in walk:
                sets[self.car_set[e["ti"][i]]] += 1
            car_set = sorted(sets.items(), key=lambda kv: (-kv[1], str(kv[0])))[0][0]
            zk_in = self._floor(ground, X, nv, FLOOR_NUDGE_M)
            zk_out = self._floor(ground, X, nv, ks["top_w"])
            zg_in = self._floor(ground, X, nv, -FLOOR_NUDGE_M)
            Lk = float(sum(ks["stones_m"]))
            kerb = self._band(X, nv, 0.0, ks["top_w"], zk_in, zk_out, LIFT_KERB_M, s / Lk, (0.0, 1.0))
            if kerb is not None:
                acc[kname].append(kerb)
                st["kerb_m"] += length
            dzv = zk_in - zg_in
            face = self._face(X, nv, zg_in, zk_in, dzv, s / Lk)
            if face is not None:
                acc[kname].append(face[0])
                st["face_m"] += face[1]
            gname = self._gutter_material(car_set)
            if gname is not None:
                zg_out = self._floor(ground, X, nv, -gs["w"])
                L_u = self.mats[gname]["u_m"]
                g = self._band(X, nv, 0.0, -gs["w"], zg_in, zg_out, LIFT_GUTTER_M, s / L_u, (0.0, 1.0))
                if g is not None:
                    acc[gname].append(g)
                    st["gutter_m"] += length
            else:
                st["gutter_skipped_patterned_m"] += length
            st["chains"] += 1
        if kname in acc:
            self.mats[kname] = {**ks, "kind": "kerb", "stone": ks["kind"]}
        out = {}
        for name in sorted(acc):
            parts = acc[name]
            o = np.cumsum([0] + [len(p[0]) for p in parts])[:-1]
            out[name] = (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] + k for p, k in zip(parts, o)]),
                         None, np.concatenate([p[2] for p in parts]))
        self.report["strips"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sorted(st.items())}
        self.report["strip_tris"] = {k: int(len(v[1])) for k, v in out.items()}
        return out

    @staticmethod
    def _floor(ground, X, nv, off):
        z, _, _ = ground.floor(X[:, :2] + nv * off, X[:, 2])
        z[np.abs(z - X[:, 2]) > PROBE_DZ_M] = np.nan
        return z

    @staticmethod
    def _band(X, nv, a, b, za, zb, lift, u, v):
        """Ribbon between lateral offsets a and b (right positive); z per side; quads with all 4 corners on a floor."""
        n = len(X)
        A = np.column_stack([X[:, :2] + nv * a, za + lift])
        B = np.column_stack([X[:, :2] + nv * b, zb + lift])
        ok = np.isfinite(za) & np.isfinite(zb)
        q = np.nonzero(ok[:-1] & ok[1:])[0]
        if not len(q):
            return None
        P = np.concatenate([A, B])
        P[~np.isfinite(P)] = 0.0
        UV = np.concatenate([np.column_stack([u, np.full(n, v[0])]), np.column_stack([u, np.full(n, v[1])])])
        T = np.concatenate([np.stack([q, q + 1, n + q + 1], axis=1), np.stack([q, n + q + 1, n + q], axis=1)])
        Pc = P[T]
        nz = np.cross(Pc[:, 1] - Pc[:, 0], Pc[:, 2] - Pc[:, 0])[:, 2]
        T[nz < 0] = T[nz < 0][:, ::-1]                  # up-facing whatever the side
        return P, T, UV

    @staticmethod
    def _face(X, nv, zb, zt, dz, u):
        """Vertical kerb face where the released neighbour is higher (FACE_MIN..FACE_MAX), facing the road (left)."""
        n = len(X)
        ok = np.isfinite(dz) & (dz >= FACE_MIN_DZ_M) & (dz <= FACE_MAX_DZ_M)
        q = np.nonzero(ok[:-1] & ok[1:])[0]
        if not len(q):
            return None
        Bt = np.column_stack([X[:, :2], np.where(ok, zb, 0.0)])
        Tp = np.column_stack([X[:, :2], np.where(ok, zt + LIFT_KERB_M, 0.0)])
        P = np.concatenate([Bt, Tp])
        T = np.concatenate([np.stack([q, q + 1, n + q + 1], axis=1), np.stack([q, n + q + 1, n + q], axis=1)])
        Pc = P[T]
        nrm = np.cross(Pc[:, 1] - Pc[:, 0], Pc[:, 2] - Pc[:, 0])[:, :2]
        left = -nv[T[:, 0] % n]
        flip = (nrm * left).sum(axis=1) < 0
        T[flip] = T[flip][:, ::-1]
        vv = np.concatenate([np.zeros(n), np.full(n, 0.25)])
        UV = np.column_stack([np.concatenate([u, u]), vv])
        m = float(np.hypot(*(X[q + 1, :2] - X[q, :2]).T).sum())
        return (P, T, UV), m

    def _gutter_material(self, car_set):
        gs = self.style["gutter"]
        if gs["kind"] == "pan":
            name = f"o3e_v_road_gutter_pan_{self.style_name}"
            self.mats.setdefault(name, {**gs, "kind": "pan", "u_m": gs["joint_m"]})
            return name
        if car_set not in GRIME_SETS:
            return None
        name = f"o3e_v_road_gutter_{car_set}"
        s = self.tex.get(car_set)
        u_m = float(s["repeat_m"][0]) if s and s.get("repeat_m") else 2.0
        self.mats.setdefault(name, {**gs, "kind": "grime", "set": car_set, "u_m": u_m})
        return name

    # ---- markings ---------------------------------------------------------------------------------------------------
    def symbols(self, lift):
        """[(colour class, P (n,3), T (k,3))] for every released closed symbol (lane arrows), lifted like lines."""
        out = []
        for mid, colour, poly in self.rel.marking_symbols():
            T = triangulate(poly)
            P = np.asarray(poly, np.float64) + np.array([0.0, 0.0, lift])
            out.append((colour, P, T))
        self.report["symbols"] = {"drawn": len(out),
                                  "label": "released marking symbols (markings.json geometry_kind symbol)"}
        return out

    # ---- materials --------------------------------------------------------------------------------------------------
    def material_info(self, name):
        r = self.mats[name]
        rough = 1.0 if (self.daylight or r["kind"] != "grime") else self._road_roughness(r["set"])
        return {"colour": [0.3, 0.3, 0.3], "roughness": rough, "metallic": 0.0, "set": None, "wanted_set": None,
                "repeat": (1.0, 1.0), "o3e_id": "procedural.road", "emissive": False, "double_sided": False,
                "road": True}

    def _road_roughness(self, set_name):
        o3e = {"asphalt": "o3e.mat.asphalt", "asphalt_red": "o3e.mat.asphalt_red", "concrete": "o3e.mat.concrete"}
        d = self.rel.material_defs.get(o3e.get(set_name, ""))
        return d["pbr"]["roughness_permille"] / 1000.0 if d else 0.9

    def write_maps(self, name, out_dir, pkg_dir) -> dict:
        r = self.mats[name]
        out_dir.mkdir(parents=True, exist_ok=True)
        if r["kind"] == "kerb":
            maps = kerb_maps(self.tex, r, name)
        elif r["kind"] == "pan":
            maps = pan_maps(self.tex, r, name)
        else:
            maps = grime_maps(self.tex, r, name, self.daylight)
        out, info = {}, {}
        for field in sorted(k for k in maps if not k.startswith("_")):
            arr, mode, suffix = maps[field]
            fn = f"{name}{suffix}"
            _save(arr, out_dir / fn, mode)
            out[field] = f"{pkg_dir}/{fn}"
            info[field] = hashlib.sha256((out_dir / fn).read_bytes()).hexdigest()[:16]
        self.report.setdefault("textures", {})[name] = {"source": maps["_source"], "sha256": info,
                                                       "px": list(maps["baseColorMap"][0].shape[1::-1])}
        return out


# ---- textures (arrays are built with row 0 = v 0 and flipped on save: Collada v is up, image row 0 is v = 1) --------
def _seed(*parts) -> int:
    return zlib.crc32(("o3e-road:" + ":".join(parts)).encode())


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def _load(tex, set_name, kind, px, mode):
    """The set's map resized to px x px (one repeat), float [0,1], or None if the set or the map is absent."""
    from PIL import Image
    s = tex.get(set_name) if tex is not None else None
    if not s or kind not in s["files"]:
        return None
    im = Image.open(s["files"][kind]).convert(mode)
    if im.size != (px, px):
        im = im.resize((px, px), Image.LANCZOS)
    return np.asarray(im, np.float64) / 255.0


def _noise(shape, seed, scale_px=1):
    rng = np.random.default_rng(seed)
    a = rng.random((max(1, shape[0] // scale_px + 1), max(1, shape[1] // scale_px + 1)))
    if scale_px > 1:
        a = np.kron(a, np.ones((scale_px, scale_px)))
    return a[:shape[0], :shape[1]]


def _periodic_u(nu, nv, seed, k_max=4, modes=6):
    """Low-frequency field periodic along u (seamless repeat), in [-1, 1]."""
    rng = np.random.default_rng(seed)
    u = np.arange(nu) / nu * 2 * np.pi
    v = np.arange(nv) / max(nv, 1)
    U, V = np.meshgrid(u, v)
    f = np.zeros((nv, nu))
    for _ in range(modes):
        k = int(rng.integers(1, k_max + 1))
        f += np.cos(k * U + rng.uniform(0, 2 * np.pi)) * (1 + 0.5 * np.cos(2 * np.pi * V * rng.uniform(0, 2)))
    return f / max(np.abs(f).max(), 1e-9)


def _to_albedo(rgb, target, desat):
    lin = _lin(rgb)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722])
    grey = lum[..., None] * np.ones(3)
    lin = lin * (1 - desat) + grey * desat
    return lin * (target / max(float(lum.mean()), 1e-6))


def _normal_from(tex, set_name, ny, nx, src_px, rows_from=None):
    """Tangent-space normal map in the package convention (as level.write_textures: green flipped for OpenGL
    sources), tiled from the set; flat if absent."""
    n = _load(tex, set_name, "normal", src_px, "RGB")
    if n is None:
        out = np.zeros((ny, nx, 3))
        out[..., 0] = out[..., 1] = 0.5
        out[..., 2] = 1.0
        return out
    if "OpenGL" in getattr(tex, "normal_convention", ""):
        n = n.copy()
        n[..., 1] = 1.0 - n[..., 1]
    return n


def _sample(src, ys, xs):
    return src[np.mod(ys, src.shape[0])[:, None], np.mod(xs, src.shape[1])[None, :]]


def kerb_maps(tex, r, name):
    stones = list(r["stones_m"])
    L = float(sum(stones))
    nx = _pow2(L * PX_PER_M, 2048)
    ny = 64
    ppm_u, ppm_v = nx / L, ny / r["top_w"]
    src_px = PX_PER_M                                   # the kerb_stone set read as 1 m per repeat (ESTIMATE)
    col = _load(tex, "kerb_stone", "color", src_px, "RGB")
    rough = _load(tex, "kerb_stone", "roughness", src_px, "L")
    source = "CC0 kerb_stone set (manifest sha256 checked)" if col is not None else "procedural (kerb_stone absent)"
    if col is None:
        g = 0.55 + 0.15 * _noise((src_px, src_px), _seed(name, "c"), 2)
        col = np.repeat(g[..., None], 3, axis=2)
    if rough is None:
        rough = 0.8 + 0.1 * _noise((src_px, src_px), _seed(name, "r"), 2)
    nrm = _normal_from(tex, "kerb_stone", ny, nx, src_px)
    um = (np.arange(nx) + 0.5) / ppm_u                  # metres along
    vm = (np.arange(ny) + 0.5) / ppm_v                  # metres across (0 = road side)
    edges = np.concatenate([[0.0], np.cumsum(stones)])
    stone = np.clip(np.searchsorted(edges, um, side="right") - 1, 0, len(stones) - 1)
    rng = np.random.default_rng(_seed(name, "stones"))
    offs = rng.integers(0, src_px, size=(len(stones), 2))
    tint = 1.0 + rng.uniform(-0.05, 0.05, size=len(stones))
    ys = (vm * src_px).astype(np.int64)
    C = np.zeros((ny, nx, 3))
    R = np.zeros((ny, nx))
    N = np.zeros((ny, nx, 3))
    for k in range(len(stones)):
        cols = np.nonzero(stone == k)[0]
        xs = (um[cols] * src_px).astype(np.int64) + offs[k, 0]
        C[:, cols] = _sample(col, ys + offs[k, 1], xs) * tint[k]
        R[:, cols] = _sample(rough, ys + offs[k, 1], xs)
        N[:, cols] = _sample(nrm, ys + offs[k, 1], xs) if nrm.shape[:2] == (src_px, src_px) else nrm[:, cols]
    lin = _to_albedo(np.clip(C, 0, 1), r["albedo"], 0.6)
    if r["stone"] == "granite":                          # salt-and-pepper speckle (INVENTED), 2-4 mm grains
        sp = _noise((ny, nx), _seed(name, "speckle"), 1)
        lin = lin * np.where(sp < 0.14, 0.35, np.where(sp > 0.92, 1.6, 1.0))[..., None]
    # joints: 5 mm gap, 1 cm shoulder; road-side arris 1.5 cm darker; grime towards the road
    dj = np.min(np.abs(um[:, None] - edges[None, :]), axis=1)
    jf = np.where(dj < 0.0025, 0.45, np.where(dj < 0.0125, 0.85 + 0.15 * (dj - 0.0025) / 0.01, 1.0))
    vf = np.where(vm < 0.015, 0.8, 1.0) * (1.0 - 0.12 * np.clip(1.0 - vm / r["top_w"], 0, 1) ** 3)
    grime = 1.0 - 0.05 * _periodic_u(nx, ny, _seed(name, "grime"))
    lin = lin * jf[None, :, None] * vf[:, None, None] * grime[..., None]
    target = ROUGH_TARGET[r["stone"]]
    R = np.clip(target + (R - R.mean()) + np.where(dj < 0.0025, 0.08, 0.0)[None, :], 0.55, 1.0)
    # joint grooves in the normal map: slope across u only (red channel), so the v orientation cannot invert them
    gx = np.zeros(nx)
    gx[(dj >= 0.0025) & (dj < 0.0125)] = 0.25
    side = np.sign(um - edges[np.argmin(np.abs(um[:, None] - edges[None, :]), axis=1)])
    N = N.copy()
    N[..., 0] = np.clip(N[..., 0] - side[None, :] * gx[None, :], 0, 1)
    return _pack(lin, R, N, None, source)


def grime_maps(tex, r, name, daylight):
    """Gutter band of the carriageway's own set: same grain and texel density, darker and silted towards the kerb,
    exactly the set's colour at the inner edge (v = 1)."""
    from . import look as LK
    set_name = r["set"]
    s = tex.get(set_name) if tex is not None else None
    u_m = r["u_m"]
    nx = _pow2(u_m * PX_PER_M, 1024)
    ny = _pow2(r["w"] * PX_PER_M, 256)
    col = _load(tex, set_name, "color", nx, "RGB")
    source = f"CC0 {set_name} set (manifest sha256 checked)" if col is not None else f"procedural ({set_name} absent)"
    if col is None:
        g = 0.35 + 0.1 * _noise((nx, nx), _seed(name, "c"), 1)
        col = np.repeat(g[..., None], 3, axis=2)
    C = col[:ny]
    rough = _load(tex, set_name, "roughness", nx, "L")
    R = rough[:ny] if rough is not None else np.full((ny, nx), 0.9)
    if daylight and set_name in LK.GROUND:
        R = LK.GROUND[set_name][0] + (R - (rough.mean() if rough is not None else 0.9))
    nrm = _normal_from(tex, set_name, ny, nx, nx)
    N = nrm[:ny] if nrm.shape[0] >= ny and nrm.shape[1] == nx else nrm
    t = 1.0 - (np.arange(ny) + 0.5) / ny               # 1 at the kerb (v = 0), 0 at the inner edge
    prof = np.clip(t / 0.75, 0, 1) ** 1.5              # the last quarter towards the road is exactly the set
    blot = 0.5 + 0.5 * _periodic_u(nx, ny, _seed(name, "blot"))
    dark = 1.0 - (0.30 + 0.12 * blot) * prof[:, None]
    silt = np.array([0.42, 0.38, 0.31])
    w = (0.35 * prof[:, None] * blot)[..., None]
    lin = _lin(C) * dark[..., None]
    lin = lin * (1 - w) + _lin(silt) * lin.mean(axis=2, keepdims=True) / _lin(silt).mean() * w
    R = np.clip(R - 0.08 * prof[:, None], LK.ROUGH_MIN if daylight else 0.0, 1.0)
    ao = None
    if daylight and set_name in LK.GROUND and not (s and "ao" in s["files"]):
        lum = _srgb(lin).mean(axis=2)
        from PIL import Image, ImageFilter
        l8 = Image.fromarray(np.clip(lum * 255, 0, 255).astype(np.uint8), "L")
        lb = np.asarray(l8.filter(ImageFilter.GaussianBlur(3)), np.float64) / 255.0
        ao = np.clip(1.0 - 2.5 * np.clip(lb - lum, 0, None), LK.AO_MIN, 1.0)
    elif s and "ao" in s["files"]:
        a = _load(tex, set_name, "ao", nx, "L")
        ao = a[:ny] if a is not None else None
    return _pack(lin, R, N, ao, source)


def pan_maps(tex, r, name):
    """Concrete gutter pan (cast, tooled joints every joint_m)."""
    nx = _pow2(r["joint_m"] * PX_PER_M, 1024)
    ny = _pow2(r["w"] * PX_PER_M, 256)
    src_px = PX_PER_M * 2                              # the concrete set read as 2 m per repeat (ESTIMATE)
    col = _load(tex, "concrete", "color", src_px, "RGB")
    source = "CC0 concrete set (manifest sha256 checked)" if col is not None else "procedural (concrete absent)"
    if col is None:
        g = 0.6 + 0.1 * _noise((src_px, src_px), _seed(name, "c"), 2)
        col = np.repeat(g[..., None], 3, axis=2)
    rough = _load(tex, "concrete", "roughness", src_px, "L")
    um = (np.arange(nx) + 0.5) / nx * r["joint_m"]
    vm = (np.arange(ny) + 0.5) / ny * r["w"]
    xs = (um * PX_PER_M).astype(np.int64)             # src_px covers 2 m: PX_PER_M px per metre
    ys = (vm * PX_PER_M).astype(np.int64)
    C = _sample(col, ys, xs)
    R = _sample(rough, ys, xs) if rough is not None else np.full((ny, nx), 0.86)
    lin = _to_albedo(C, r["albedo"], 0.7)
    dj = np.minimum(um, r["joint_m"] - um)
    lin = lin * np.where(dj < 0.003, 0.5, 1.0)[None, :, None]
    t = np.clip(1.0 - vm / r["w"], 0, 1)
    lin = lin * (1.0 - 0.25 * t[:, None] ** 2 * (0.6 + 0.4 * _periodic_u(nx, ny, _seed(name, "g"))))[..., None]
    R = np.clip(ROUGH_TARGET["pan"] + (R - R.mean()), 0.55, 1.0)
    nrm = _normal_from(tex, "concrete", ny, nx, src_px)
    N = _sample(nrm, ys, xs) if nrm.shape[:2] == (src_px, src_px) else nrm
    return _pack(lin, R, N, None, source)


def _pow2(x, cap):
    p = 16
    while p < x and p < cap:
        p *= 2
    return p


def _pack(lin, R, N, ao, source):
    out = {"baseColorMap": (np.flipud(np.clip(_srgb(lin) * 255 + 0.5, 0, 255).astype(np.uint8)), "RGB",
                            "_b.color.png"),
           "roughnessMap": (np.flipud(np.clip(R * 255 + 0.5, 0, 255).astype(np.uint8)), "L", "_r.data.png"),
           "normalMap": (np.flipud(np.clip(N * 255 + 0.5, 0, 255).astype(np.uint8)), "RGB", "_nm.normal.png"),
           "_source": source}
    if ao is not None:
        out["ambientOcclusionMap"] = (np.flipud(np.clip(ao * 255 + 0.5, 0, 255).astype(np.uint8)), "L",
                                      "_ao.data.png")
    return out


def _save(a, path, mode):
    from PIL import Image
    Image.fromarray(np.ascontiguousarray(a), mode).save(path, format="PNG", optimize=False, compress_level=6)


def readme_lines(r) -> list:
    st = r.get("strips", {})
    return ["", f"## Road look (ROAD-1, opt-in `--road-look`): style `{r['style_name']}` ({r['style_chosen_by']})",
            f"- Kerb bands {st.get('kerb_m', 0)} m, kerb faces {st.get('face_m', 0)} m (only where the release has a "
            f"step), gutter bands {st.get('gutter_m', 0)} m, along carriageway edges within {r['corridor_m']:.0f} m of "
            "the route that meet a footway, verge or paving. Positions DEDUCED from the released surfaces; sizes are "
            "ESTIMATES; tint, grime and speckle are INVENTED. Everything is visual only: the kerbs cannot be felt "
            "(the release has no kerb step here, so none is invented in the collision).",
            f"- Paving laid along the kerb: {r.get('paving', {}).get('features_aligned', 0)} paving features turned to "
            "their kerb (or long axis).",
            f"- Lane arrows from the release: {r.get('symbols', {}).get('drawn', 0)}.",
            "- Textures are made from the CC0 sets (kerb_stone = ambientCG Concrete046, the road's own asphalt set, "
            "concrete) or procedurally; see `build_report.json` `road_look.textures`.",
            "- Please look at: does the edge of the road read as a kerb and gutter from the driver's seat; any "
            "flicker (z-fighting) at the kerb or under markings; a visible line along the inner edge of the gutter."]
