"""DEMO-16: street-level panorama poses registered to trusted geometry, and per-wall appearance facts from them.

The structure-from-motion itself (feature matching, incremental mapping) is done by an external, optional tool
(COLMAP / pycolmap, BSD-3) in the experiment drivers; this module holds the parts that decide whether a pose can be
trusted and what may be read from it. numpy only, nothing city-specific:

  * panorama geometry: equirectangular <-> unit rays (pano frame: x right, y down, z = image centre on the horizon),
    a fixed rig of virtual pinhole views;
  * registration of an SfM model to the release frame:
      1. gravity from the panoramas (a levelled equirect has its up axis at pano -y),
      2. robust 2D similarity to a GNSS prior (camera centres), heights from a ground model + eye height,
      3. Sim3 point-to-plane ICP of the SfM points against a classified lidar cloud (voxel plane map),
      4. per-panorama 6-DOF refinement from its own image observations of lidar-snapped points;
  * check points: the angle between an observed ray (picked by hand) and a projected model corner, in equirect pixels;
  * wall appearance: dominant wall colour of a rectified wall image with occluders (sky, vegetation, windows,
    shadows, the ground-floor band) rejected, a material class, and the facade observation record
    (o3e-facade-observations@1, facade.load_observations) with per-fact image ids and CC BY-SA attribution.

Labels: poses are MEASURED (SfM + registration); a wall colour or material read from a passing pose is OBSERVED;
everything the generator draws without an observation stays INVENTED (DEMO-10/12 rules).
"""
from __future__ import annotations

import math

import numpy as np

EQUI_W = 2048                       # check-point error unit: pixels of a 2048-wide equirect (0.176 deg)


# ---- rotations and panorama geometry ---------------------------------------------------------------------------------
def rot_yaw_pitch(yaw_deg, pitch_deg):
    """pano_from_cam for a virtual view turned right by yaw and up by pitch (camera frame x right, y down, z ahead)."""
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    return Ry @ Rx


def rotvec(w):
    """Rodrigues: rotation vector (3,) -> matrix."""
    w = np.asarray(w, float)
    th = float(np.linalg.norm(w))
    K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    if th < 1e-12:
        return np.eye(3) + K
    K /= th
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def mean_rotation(Rs):
    """Chordal L2 mean of rotation matrices."""
    U, _, Vt = np.linalg.svd(np.sum(Rs, axis=0))
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    return R


def ray_to_equi(d, width=EQUI_W):
    """pano-frame rays (...,3) -> equirect pixel coordinates (x, y), pixel centres at integer + 0.5 - 0.5."""
    d = np.asarray(d, float)
    lon = np.arctan2(d[..., 0], d[..., 2])
    lat = np.arcsin(np.clip(-d[..., 1] / np.linalg.norm(d, axis=-1), -1, 1))
    return (lon / (2 * np.pi) + 0.5) * width - 0.5, (0.5 - lat / np.pi) * (width / 2) - 0.5


def equi_to_ray(x, y, width=EQUI_W):
    lon = ((np.asarray(x, float) + 0.5) / width - 0.5) * 2 * np.pi
    lat = (0.5 - (np.asarray(y, float) + 0.5) / (width / 2)) * np.pi
    return np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], -1)


def project(R_pano_from_frame, C, X, width=EQUI_W):
    """Frame points (...,3) -> equirect pixels of a posed panorama."""
    return ray_to_equi((np.asarray(X, float) - C) @ np.asarray(R_pano_from_frame).T, width)


def angle_px(d_obs, d_pred, width=EQUI_W):
    """Angle between rays, in pixels of a `width`-wide equirect (the check-point error unit)."""
    a, b = np.asarray(d_obs, float), np.asarray(d_pred, float)
    c = (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1))
    return np.degrees(np.arccos(np.clip(c, -1, 1))) / (360.0 / width)


def gnss_pose(xy, ground_z, heading_deg, eye=2.0):
    """Baseline pose from a GNSS position and compass heading: pano centre column = heading, levelled."""
    h = math.radians(heading_deg)
    right = np.array([math.cos(h), -math.sin(h), 0.0])
    down = np.array([0.0, 0.0, -1.0])
    fwd = np.array([math.sin(h), math.cos(h), 0.0])
    return np.stack([right, down, fwd]), np.array([xy[0], xy[1], ground_z + eye], float)


# ---- registration ------------------------------------------------------------------------------------------------------
def umeyama2(a, b, w=None):
    """2D similarity b ~ s R a + t (weighted least squares). -> s, R (2,2), t (2,)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w = np.ones(len(a)) if w is None else np.asarray(w, float)
    ma, mb = (w[:, None] * a).sum(0) / w.sum(), (w[:, None] * b).sum(0) / w.sum()
    A, B = a - ma, b - mb
    C = (w[:, None, None] * B[:, :, None] * A[:, None, :]).sum(0)
    U, sv, Vt = np.linalg.svd(C)
    Dm = np.diag([1.0, np.sign(np.linalg.det(U @ Vt))])
    R = U @ Dm @ Vt
    s = float((sv * np.diag(Dm)).sum() / (w * (A ** 2).sum(1)).sum())
    return s, R, mb - s * R @ ma


class Sim3:
    """x -> s R x + t"""

    def __init__(self, s=1.0, R=None, t=None):
        self.s, self.R = float(s), np.eye(3) if R is None else np.asarray(R, float)
        self.t = np.zeros(3) if t is None else np.asarray(t, float)

    def __call__(self, X):
        return self.s * np.asarray(X, float) @ self.R.T + self.t

    def pano(self, R_pano_from_sfm, C_sfm):
        """A pano pose in SfM coordinates -> (R_pano_from_frame, C_frame)."""
        return np.asarray(R_pano_from_sfm) @ self.R.T, self(np.asarray(C_sfm)[None])[0]

    def todict(self):
        return {"s": self.s, "R": self.R.tolist(), "t": self.t.tolist()}


def gravity_gnss_init(R_pano_from_sfm, C_sfm, gnss_xy, ground_z, eye=2.0, inlier_m=6.0, iters=2000, seed=16):
    """Initial Sim3 SfM -> frame. Gravity: mean pano up axis; plan: RANSAC 2D similarity of camera centres to the GNSS
    prior; height: ground + eye. Returns (Sim3, residual_m per pano, inlier mask)."""
    R_ps = np.asarray(R_pano_from_sfm, float)
    C = np.asarray(C_sfm, float)
    G = np.asarray(gnss_xy, float)
    up = np.einsum("nji,j->ni", R_ps, np.array([0.0, -1.0, 0.0])).mean(0)
    up /= np.linalg.norm(up)
    v = np.cross(up, [0, 0, 1.0])
    sn, cs = np.linalg.norm(v), float(up @ [0, 0, 1.0])
    Rg = np.eye(3) if sn < 1e-12 else rotvec(v / sn * math.atan2(sn, cs))
    P = C @ Rg.T
    rng = np.random.default_rng(seed)
    best = None
    n = len(P)
    for _ in range(iters):
        i, j = rng.choice(n, 2, replace=False)
        if np.linalg.norm(P[i, :2] - P[j, :2]) < 1e-6 * max(1.0, np.ptp(P[:, :2])):
            continue
        s, R2, t2 = umeyama2(P[[i, j], :2], G[[i, j]])
        inl = np.linalg.norm(s * P[:, :2] @ R2.T + t2 - G, axis=1) < inlier_m
        if best is None or inl.sum() > best.sum():
            best = inl
    s, R2, t2 = umeyama2(P[best, :2], G[best])
    R3 = np.eye(3)
    R3[:2, :2] = R2
    gz = np.asarray(ground_z, float)
    tz = float(np.nanmedian(gz + eye - s * P[:, 2]))
    T = Sim3(s, R3 @ Rg, np.array([t2[0], t2[1], tz]))
    res = np.linalg.norm(T(C)[:, :2] - G, axis=1)
    return T, res, best


class PlaneMap:
    """Voxel plane map of a point cloud: per occupied voxel the centroid and normal of its points (planar voxels only).
    query(Y) -> signed point-to-plane distance, normal, plane point, valid mask (nearest of the 27 neighbours).
    Memory: O(points) numpy only, built in chunks of voxels; the index is a sorted int64 key array (no Python dict)."""

    OFF = 1 << 20                                   # voxel coordinates packed as 3 x 21 bits

    def __init__(self, L, voxel=0.5, min_pts=6, planarity=0.12):
        L = np.asarray(L)
        self.v = float(voxel)
        key = self._pack(np.floor(L / self.v).astype(np.int64))
        order = np.argsort(key, kind="stable")
        key = key[order]
        brk = np.r_[0, np.nonzero(np.diff(key))[0] + 1, len(key)]
        cnt = np.diff(brk)
        ok = cnt >= min_pts
        idx_all = np.repeat(np.arange(len(cnt)), cnt)            # voxel id per sorted point
        cen = np.stack([np.bincount(idx_all, L[order, i].astype(float), minlength=len(cnt)) for i in range(3)], 1)
        cen /= np.maximum(cnt, 1)[:, None]
        cov = np.zeros((len(cnt), 3, 3))
        for c0 in range(0, len(key), 2_000_000):                 # chunked: no full-size temporaries
            sl = slice(c0, c0 + 2_000_000)
            Q = L[order[sl]].astype(float) - cen[idx_all[sl]]
            for i in range(3):
                for j in range(i, 3):
                    cov[:, i, j] += np.bincount(idx_all[sl], Q[:, i] * Q[:, j], minlength=len(cnt))
        cov[:, 1, 0], cov[:, 2, 0], cov[:, 2, 1] = cov[:, 0, 1], cov[:, 0, 2], cov[:, 1, 2]
        keep = np.nonzero(ok)[0]
        ev, evec = np.linalg.eigh(cov[keep])
        planar = ev[:, 0] < planarity * np.maximum(ev[:, 1], 1e-12)
        keep = keep[planar]
        self.keys = key[brk[:-1]][keep]                          # sorted (keys sorted, keep ascending)
        self.cen, self.nrm = cen[keep], evec[planar, :, 0]

    @classmethod
    def _pack(cls, k):
        k = np.asarray(k, np.int64) + cls.OFF
        return (k[..., 0] << 42) | (k[..., 1] << 21) | k[..., 2]

    def _lookup(self, k):
        pk = self._pack(k)
        i = np.searchsorted(self.keys, pk)
        i = np.minimum(i, len(self.keys) - 1)
        return np.where((len(self.keys) > 0) & (self.keys[i] == pk), i, -1)

    def query(self, Y):
        Y = np.asarray(Y, float)
        kc = np.floor(Y / self.v).astype(np.int64)
        best_d = np.full(len(Y), np.inf)
        best_i = np.full(len(Y), -1)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    ii = self._lookup(kc + np.array([dx, dy, dz]))
                    has = ii >= 0
                    if not has.any():
                        continue
                    dd = np.full(len(Y), np.inf)
                    dd[has] = np.linalg.norm(Y[has] - self.cen[ii[has]], axis=1)
                    better = dd < best_d
                    best_d[better], best_i[better] = dd[better], ii[better]
        ok = best_i >= 0
        n = np.zeros_like(Y)
        q = np.zeros_like(Y)
        n[ok], q[ok] = self.nrm[best_i[ok]], self.cen[best_i[ok]]
        r = np.where(ok, ((Y - q) * n).sum(1), np.inf)
        return r, n, q, ok & (best_d < 1.5 * self.v * math.sqrt(3))


class SegmentPlanes:
    """Exact planar wall pieces (released LoD2 walls): plane origin o (xy), right r (xy), outward normal n (xy), extent
    u0..u1 along r, v0..v1 in height. query(Y) has PlaneMap's signature: the nearest piece whose rectangle (plus a
    margin) contains the point's projection. Chunked, O(points x pieces) numpy; no sampling."""

    def __init__(self, segs, margin=0.5, chunk=4096):
        self.o = np.array([s["o"] for s in segs], float)
        self.r = np.array([s["r"] for s in segs], float)
        self.n = np.array([s["n"] for s in segs], float)
        self.ext = np.array([[s["u0"], s["u1"], s["v0"], s["v1"]] for s in segs], float)
        self.m, self.chunk = float(margin), int(chunk)

    def query(self, Y):
        Y = np.asarray(Y, float)
        r_out = np.full(len(Y), np.inf)
        n_out = np.zeros_like(Y)
        q_out = np.zeros_like(Y)
        for c0 in range(0, len(Y), self.chunk):
            y = Y[c0:c0 + self.chunk]
            d = y[:, None, :2] - self.o[None]                     # (c, s, 2)
            u = (d * self.r[None]).sum(-1)
            w = (d * self.n[None]).sum(-1)                        # signed distance to the plane
            inside = ((u >= self.ext[:, 0] - self.m) & (u <= self.ext[:, 1] + self.m)
                      & (y[:, 2:3] >= self.ext[:, 2] - self.m) & (y[:, 2:3] <= self.ext[:, 3] + self.m))
            aw = np.where(inside, np.abs(w), np.inf)
            j = np.argmin(aw, 1)
            best = aw[np.arange(len(y)), j]
            ok = np.isfinite(best)
            r_out[c0:c0 + len(y)][ok] = w[np.arange(len(y)), j][ok]
            nn = np.c_[self.n[j], np.zeros(len(y))]
            n_out[c0:c0 + len(y)][ok] = nn[ok]
            q_out[c0:c0 + len(y)][ok] = (y - w[np.arange(len(y)), j][:, None] * nn)[ok]
        return r_out, n_out, q_out, np.isfinite(r_out)


class CombinedPlanes:
    """Nearest answer of several plane sources (e.g. lidar PlaneMap + released SegmentPlanes)."""

    def __init__(self, *sources):
        self.sources = sources

    def query(self, Y):
        best = None
        for src in self.sources:
            r, n, q, ok = src.query(Y)
            a = np.where(ok, np.abs(r), np.inf)
            if best is None:
                best = [a, r, n, q, ok]
                continue
            b = a < best[0]
            best[0][b], best[1][b], best[2][b], best[3][b], best[4][b] = a[b], r[b], n[b], q[b], ok[b]
        return best[1], best[2], best[3], best[4]


def icp_sim3(X, pmap, T0, schedule=(3.0, 2.0, 1.5, 1.0, 0.7, 0.5, 0.4, 0.4, 0.4), huber=0.15, gn_iters=8,
             prior=None, degenerate_ratio=0.02):
    """Robust point-to-plane ICP with scale. X (n,3) SfM points; returns (Sim3, log).
    prior = (C_sfm (m,3), target_xy (m,2), sigma_m): camera centres held weakly to the GNSS prior in plan. Without it a
    street of parallel facades and flat ground leaves the along-street direction unconstrained and the fit can slide
    (DEMO-16, sequence 2: 25 m). Point residuals have sigma = huber."""
    X = np.asarray(X, float)
    T = Sim3(T0.s, T0.R.copy(), T0.t.copy())
    log = []
    for thr in schedule:
        Y = T(X)
        r, n, q, ok = pmap.query(Y)
        ok &= np.abs(r) < thr
        if ok.sum() < 30:
            log.append({"thr": thr, "n": int(ok.sum()), "stopped": "too few correspondences"})
            break
        Xs, ns, qs = X[ok], n[ok], q[ok]
        for _ in range(gn_iters):
            Y = T(Xs)
            mu = Y.mean(0)
            Yc = Y - mu
            res = ((Y - qs) * ns).sum(1)
            w = np.where(np.abs(res) <= huber, 1.0, huber / np.maximum(np.abs(res), 1e-12))
            J = np.concatenate([np.cross(Yc, ns), ns, (ns * Yc).sum(1, keepdims=True)], 1)   # d/dw, d/dt, d/dlog s
            H = (J * w[:, None]).T @ J / huber ** 2 + 1e-9 * np.eye(7)
            g = (J * w[:, None]).T @ res / huber ** 2
            if prior is not None:
                # degeneracy-aware (cf. Zhang, Kaess & Singh 2016): a translation direction the planes barely see
                # (eigenvalue < degenerate_ratio of the best) gets its update from the prior only
                ev, V = np.linalg.eigh(H[3:6, 3:6])
                for i in np.nonzero(ev < degenerate_ratio * ev.max())[0]:
                    u = np.zeros(7)
                    u[3:6] = V[:, i]
                    Q = np.eye(7) - np.outer(u, u)
                    H, g = Q @ H @ Q + 1e-9 * np.outer(u, u), Q @ g
                degenerate = [V[:, i].round(3).tolist() for i in np.nonzero(ev < degenerate_ratio * ev.max())[0]]
                Cp = T(prior[0]) - mu
                rp = (Cp + mu)[:, :2] - np.asarray(prior[1], float)          # plan residuals (m,2)
                for ax in (0, 1):
                    e = np.zeros(3)
                    e[ax] = 1.0
                    Jp = np.concatenate([np.cross(Cp, e), np.tile(e, (len(Cp), 1)), Cp[:, ax:ax + 1]], 1)
                    H += Jp.T @ Jp / prior[2] ** 2
                    g += Jp.T @ rp[:, ax] / prior[2] ** 2
            dx = -np.linalg.solve(H, g)
            Rd, es = rotvec(dx[:3]), math.exp(dx[6])
            # Y' = mu + es Rd (Y - mu) + dt  =>  compose into T
            T = Sim3(es * T.s, Rd @ T.R, es * Rd @ (T.t - mu) + mu + dx[3:6])
            if np.linalg.norm(dx) < 1e-7:
                break
        r2 = np.abs(((T(Xs) - qs) * ns).sum(1))
        log.append({"thr": thr, "n": int(ok.sum()), "median_abs_m": float(np.median(r2)), "scale": T.s,
                    "degenerate_dirs": degenerate if prior is not None else None})
    return T, log


def refine_pano(R0, C0, obs_cam, obs_uv, obs_X, R_pano_from_cam, f, cx, cy, huber_px=2.0, iters=15):
    """6-DOF refinement of one panorama (rig of pinhole views with fixed pano_from_cam rotations) from observations of
    known 3D points. obs_cam (n,) view index, obs_uv (n,2) pixels, obs_X (n,3) frame points.
    Returns (R, C, median |residual| px before, after)."""
    k = np.asarray(obs_cam, int)
    Rk = np.stack([np.asarray(R_pano_from_cam[i]).T for i in k])          # cam <- pano
    uv, Xo = np.asarray(obs_uv, float), np.asarray(obs_X, float)

    def resid(x):
        R = rotvec(x[:3]) @ R0
        v = np.einsum("nij,nj->ni", Rk, (Xo - (C0 + x[3:])) @ R.T)
        z = np.where(v[:, 2] > 1e-3, v[:, 2], np.nan)
        e = np.concatenate([f * v[:, 0] / z + cx - uv[:, 0], f * v[:, 1] / z + cy - uv[:, 1]])
        return np.nan_to_num(e, nan=1e3)

    x = np.zeros(6)
    r0 = resid(x)
    lam = 1e-3
    for _ in range(iters):
        r = resid(x)
        J = np.stack([(resid(x + h) - r) / 1e-6 for h in np.eye(6) * 1e-6], 1)
        w = np.where(np.abs(r) <= huber_px, 1.0, huber_px / np.maximum(np.abs(r), 1e-12))
        H = (J * w[:, None]).T @ J
        g = (J * w[:, None]).T @ r
        dx = -np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-9), g)
        rn = resid(x + dx)
        if (w * rn ** 2).sum() < (w * r ** 2).sum():
            x, lam = x + dx, lam * 0.3
            if np.linalg.norm(dx) < 1e-8:
                break
        else:
            lam *= 10
    return rotvec(x[:3]) @ R0, C0 + x[3:], float(np.median(np.abs(r0))), float(np.median(np.abs(resid(x))))


def pose_gate(errors_px, buildings, min_points=8, min_buildings=3, median_px=6.0, p90_px=12.0):
    """Pre-registered check-point bar (handoffs/DEMO-16-1.md). -> (passes, stats)."""
    e = np.asarray(errors_px, float)
    st = {"n": int(len(e)), "buildings": int(len(set(buildings)))}
    if len(e):
        st.update(median_px=float(np.median(e)), p90_px=float(np.percentile(e, 90)), max_px=float(e.max()))
    ok = (st["n"] >= min_points and st["buildings"] >= min_buildings and st["median_px"] <= median_px
          and st["p90_px"] <= p90_px) if len(e) else False
    return bool(ok), st


# ---- wall appearance --------------------------------------------------------------------------------------------------
def srgb_to_lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def wall_pixel_mask(img, res_m, skip_bottom_m=3.0, skip_top_m=0.5, side_m=0.5, prm=None):
    """Candidate wall-material pixels of a rectified wall image (rows top -> bottom = wall top -> bottom).
    Rejects the ground-floor band (vehicles, people, shopfronts), the eave band, the wall ends, unprojected pixels,
    sky (bright, bluish, low texture), vegetation (green-dominant), dark pixels (windows, shadows, frames) and
    specular highlights. -> bool mask."""
    p = dict(dark_L=28.0, bright_L=97.0, veg_ga=-6.0, sky_b=-8.0, sky_L=70.0)
    p.update(prm or {})
    img = np.asarray(img)
    H, Wd = img.shape[:2]
    m = np.zeros((H, Wd), bool)
    top = int(round(skip_top_m / res_m))
    bot = H - int(round(skip_bottom_m / res_m))
    sd = int(round(side_m / res_m))
    if bot - top < 3 or Wd - 2 * sd < 3:
        return m
    m[top:bot, sd:Wd - sd] = True
    lab = srgb_to_lab(img)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    m &= img.sum(-1) > 0                                         # outside the panorama / unprojected
    m &= L > p["dark_L"]
    m &= L < p["bright_L"]
    m &= ~((a < p["veg_ga"]) & (b > 0))                         # vegetation: green (a < 0) and yellowish
    m &= ~((b < p["sky_b"]) & (L > p["sky_L"]))                 # sky / sky reflections: bright and blue
    return m


def dominant_colour(img, mask, k=3, seed=0):
    """Dominant colour of the masked pixels: k-means in CIELAB, the largest cluster; its median sRGB.
    -> (rgb (3,), share of masked pixels within dE 15 of it, n pixels)."""
    px = np.asarray(img, float)[mask]
    if len(px) < 50:
        return None, 0.0, int(len(px))
    lab = srgb_to_lab(px)
    rng = np.random.default_rng(seed)
    cen = lab[rng.choice(len(lab), k, replace=False)]
    for _ in range(25):
        lbl = np.argmin(((lab[:, None] - cen[None]) ** 2).sum(-1), 1)
        new = np.stack([lab[lbl == j].mean(0) if (lbl == j).any() else cen[j] for j in range(k)])
        if np.allclose(new, cen):
            break
        cen = new
    cnt = np.bincount(lbl, minlength=k)
    j = int(np.argmax(cnt))
    rgb = np.median(px[lbl == j], 0)
    share = float((np.linalg.norm(lab - srgb_to_lab(rgb), axis=1) < 15.0).mean())   # pixels within dE 15 of it
    return rgb, share, int(len(px))


def texture_energy(img, mask):
    """Mean absolute luminance difference to the 3x3 neighbourhood on masked pixels (brick joints raise it)."""
    g = np.asarray(img, float).mean(-1)
    pad = np.pad(g, 1, mode="edge")
    nb = sum(pad[1 + dy:1 + dy + g.shape[0], 1 + dx:1 + dx + g.shape[1]] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    e = np.abs(g - nb)
    return float(e[mask].mean()) if mask.any() else float("nan")


COLOUR_FAMILIES = ("red_brick", "brown_brick", "dark_brick", "yellow_tan", "cream", "white", "grey", "glass")


def colour_family(rgb, prm=None):
    """sRGB -> one of COLOUR_FAMILIES by CIELAB rules (thresholds tuned on non-GT walls only). 'glass' is never
    answered from colour alone."""
    p = dict(chroma_grey=9.0, L_white=80.0, L_dark=25.0, hue_red=55.0, C_red=40.0, L_cream=74.0, L_brown=45.0)
    p.update(prm or {})
    L, a, b = srgb_to_lab(np.asarray(rgb, float))
    C = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360
    if C < p["chroma_grey"] or b < 0:
        return "white" if L >= p["L_white"] else "grey"
    if L < p["L_dark"]:
        return "dark_brick"
    if h < p["hue_red"]:
        return "red_brick" if C >= p["C_red"] else "brown_brick"
    if L >= p["L_cream"]:
        return "cream"
    return "brown_brick" if L < p["L_brown"] else "yellow_tan"


def material_class(rgb, tex, family, prm=None):
    """Coarse material from colour family and texture energy (thresholds tuned on non-GT walls only)."""
    p = dict(tex_brick=7.0)
    p.update(prm or {})
    if family in ("red_brick", "brown_brick", "dark_brick"):
        return "brick"
    if family == "glass":
        return "glass"
    if tex >= p["tex_brick"] and family == "yellow_tan":
        return "brick"
    if family in ("white", "cream"):
        return "render"
    return "concrete" if family == "grey" else "render"


# ---- observation file --------------------------------------------------------------------------------------------------
OBS_KIND = "o3e-facade-observations@1"
CC_BY_SA = "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)"


def observation_doc(frame, facts_by_building, created_utc, task, source_note):
    """facts_by_building: {feature id: {fact name: {value, image_ids, creators, wall, ...}}} -> o3e-facade-observations@1
    document; every fact is labelled source=mapillary with its image ids and CC BY-SA attribution."""
    b = {}
    for fid, facts in sorted(facts_by_building.items()):
        out = {}
        for name, f in sorted(facts.items()):
            ids = [f"mapillary:{i}" for i in f["image_ids"]] + ([f"wall:{f['wall']}"] if f.get("wall") else [])
            rec = {"value": f["value"], "source": f"mapillary street panoramas ({source_note})",
                   "licence_class": "OPEN", "licence": CC_BY_SA,
                   "attribution": "Mapillary contributors: " + ", ".join(sorted(set(f["creators"]))),
                   "label": "OBSERVED", "ids": ids}
            for k in ("confidence", "measured"):
                if k in f:
                    rec[k] = f[k]
            out[name] = rec
        if out:
            b[fid] = {"facts": out}
    return {"kind": OBS_KIND, "frame": frame, "created_utc": created_utc, "task": task,
            "sources": {"mapillary": {"licence_class": "OPEN", "licence": CC_BY_SA,
                                      "attribution": "Mapillary contributors (creator per fact)",
                                      "note": "share-alike may apply to a derived database (not legal advice)"}},
            "buildings": b}
