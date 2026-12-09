"""AUTO-1 prototype: automatic building facts from posed street photos, no learned model.

Pipeline (research/places/AUTO_FACTS.md): released walls + photo poses -> view selection with 2D occlusion ->
optional heading refinement -> wall-plane rectification (metric, px per metre) -> readability gate -> classical
extraction (wall colour, material, floors, bay spacing, shopfront, frame lightness, cornice) -> fusion over views ->
predictions with confidence and abstention.

Everything is general: nothing names a place, a style or a palette. Inputs are a wall table and a photo table in one
local metric frame (x east, y north, z up):
  wall  {n: [nx, ny] outward unit, d: n.xy of the plane, u: [u0, u1] along r = (-ny, nx), z: [z0, z1], len}
  photo {id, file, xy, heading (deg clockwise from north), pano bool, date}
Photos are untrusted data: only pixels are resampled. numpy + Pillow only.
"""
import math

import numpy as np

PPM = 20.0                     # rectified pixels per metre
CAM_H_PANO, CAM_H_FLAT = 2.3, 1.6   # ESTIMATE: camera height above the wall base
FLAT_HFOV = 66.0               # ESTIMATE: phone main camera, across the long side
VIEW_MIN_D, VIEW_MAX_D, VIEW_MIN_COS = 4.0, 40.0, 0.5
GATE_IN, GATE_SKY, GATE_VEG = 0.90, 0.15, 0.25
OPEN_DE = 18.0                 # Lab distance from the wall colour that counts as "not wall" (an opening or trim)


# ---------------------------------------------------------------- geometry
def wall_frame(w):
    n = np.array(w["n"], float)
    r = np.array([-n[1], n[0]])
    return n, r


def wall_ends(w):
    n, r = wall_frame(w)
    return r * w["u"][0] + n * w["d"], r * w["u"][1] + n * w["d"]


def _seg_hit(p, q, a, b):
    """True if open segments p-q and a-b intersect (2D)."""
    d1, d2 = q - p, b - a
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return False
    t = ((a[0] - p[0]) * d2[1] - (a[1] - p[1]) * d2[0]) / den
    s = ((a[0] - p[0]) * d1[1] - (a[1] - p[1]) * d1[0]) / den
    return 0.02 < t < 0.98 and 0.0 < s < 1.0


def visible_fraction(c, w, blockers, k=7):
    """Share of k points along the wall whose 2D ray from camera c is not crossed by any blocker segment."""
    a, b = wall_ends(w)
    pts = [a + (b - a) * t for t in np.linspace(0.08, 0.92, k)]
    ok = 0
    for p in pts:
        if not any(_seg_hit(c, p, s0, s1) for s0, s1 in blockers):
            ok += 1
    return ok / k


def photo_px_per_rad(ph):
    if ph["pano"]:
        return ph["w"] / (2 * math.pi)
    return max(ph["w"], ph["h"]) / 2 / math.tan(math.radians(FLAT_HFOV / 2))


def view_candidates(w, photos, blockers):
    """All photos that see wall w well enough, best first: [(score, photo, dist, cos, vis)]."""
    n, _ = wall_frame(w)
    a, b = wall_ends(w)
    mid = (a + b) / 2
    out = []
    for ph in photos:
        c = np.array(ph["xy"], float)
        v = c - mid
        dist = float(np.hypot(*v))
        if not (VIEW_MIN_D <= dist <= VIEW_MAX_D) or n @ v <= 2.0:
            continue
        cos = float(n @ v) / dist
        if cos < VIEW_MIN_COS:
            continue
        if not ph["pano"]:
            fwd = np.array([math.sin(math.radians(ph["heading"])), math.cos(math.radians(ph["heading"]))])
            half = math.radians(FLAT_HFOV / 2 - 3)
            ok = True
            for x in (a, b):
                u = x - c
                ang = math.atan2(u[0] * fwd[1] - u[1] * fwd[0], u @ fwd)
                if abs(ang) > half or u @ fwd <= 0:
                    ok = False
            if not ok:
                continue
        vis = visible_fraction(c, w, blockers)
        if vis < 0.8:
            continue
        score = cos * photo_px_per_rad(ph) / dist
        out.append((score, ph, dist, cos, vis))
    out.sort(key=lambda t: -t[0])
    return out


# ---------------------------------------------------------------- projection
def _cam_dirs(heading_deg):
    b = math.radians(heading_deg)
    F = np.array([math.sin(b), math.cos(b), 0.0])
    R = np.array([math.cos(b), -math.sin(b), 0.0])
    U = np.array([0.0, 0.0, 1.0])
    return F, R, U


def project(ph, C, X, dheading=0.0, size=None):
    """World points X (..., 3) -> pixel (x, y) arrays and a valid mask. size = (W, H) of the image array used."""
    W, H = size if size else (ph["w"], ph["h"])
    d = X - C
    if ph["pano"]:
        brg = np.degrees(np.arctan2(d[..., 0], d[..., 1]))
        el = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1])))
        x = (((brg - ph["heading"] - dheading) / 360.0 + 0.5) % 1.0) * W
        y = (0.5 - el / 180.0) * H
        return x, y, np.ones(x.shape, bool)
    F, R, U = _cam_dirs(ph["heading"] + dheading)
    f = max(W, H) / 2 / math.tan(math.radians(FLAT_HFOV / 2))
    fw = d @ F
    valid = fw > 0.5
    fw = np.where(valid, fw, 1.0)
    return W / 2 + f * (d @ R) / fw, H / 2 - f * (d @ U) / fw, valid


def camera_centre(ph, z_base):
    return np.array([ph["xy"][0], ph["xy"][1], z_base + (CAM_H_PANO if ph["pano"] else CAM_H_FLAT)])


def bilinear(img, x, y):
    H, W = img.shape[:2]
    x = np.clip(x, 0, W - 1.001)
    y = np.clip(y, 0, H - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    b = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def rectify(img, ph, w, dheading=0.0, ppm=PPM, z_base=None):
    """Metric image of wall w: rows top (z1) to bottom (z0), columns u0 -> u1 (left to right seen from outside).
    Returns (rgb float 0-255 array, inside mask)."""
    n, r = wall_frame(w)
    z0, z1 = w["z"]
    zb = z0 if z_base is None else z_base
    C = camera_centre(ph, zb)
    nu = max(2, int(round((w["u"][1] - w["u"][0]) * ppm)))
    nz = max(2, int(round((z1 - z0) * ppm)))
    uu = np.linspace(w["u"][0], w["u"][1], nu)
    zz = np.linspace(z1, z0, nz)
    U, Z = np.meshgrid(uu, zz)
    xy = r[None, None] * U[..., None] + n[None, None] * (w["d"] + 0.05)
    X = np.concatenate([xy, Z[..., None]], -1)
    H, W = img.shape[:2]
    x, y, valid = project(ph, C, X, dheading, (W, H))
    inside = valid & (x >= 0) & (x < W - 1) & (y >= 0) & (y < H - 1)
    return bilinear(img.astype(np.float32), x, y), inside


def refine_heading(img, ph, walls_near, z_base, span=20, step=1.0, min_corners=3):
    """Heading offset (deg) that maximises the horizontal gradient at projected building corners (vertical edges).
    Returns (offset, peak_ratio); offset 0 when the peak is not distinct (ratio < 1.15)."""
    g = img.astype(np.float32).mean(-1)
    gx = np.abs(np.diff(g, axis=1))
    H, W = gx.shape
    C = camera_centre(ph, z_base)
    segs = []
    for w in walls_near:
        for e in wall_ends(w):
            z0, z1 = w["z"]
            if z1 - z0 < 4.0 or np.hypot(*(e - C[:2])) > 35:
                continue
            zs = np.linspace(z0 + 3.0, z1 - 0.3, 12)
            segs.append(np.array([[e[0], e[1], z] for z in zs]))
    if len(segs) < min_corners:
        return 0.0, 0.0
    P = np.stack(segs)
    offs = np.arange(-span, span + 1e-9, step)
    sc = []
    for dh in offs:
        x, y, v = project(ph, C, P, dh, (W + 1, H))
        ok = v & (x >= 1) & (x < W - 2) & (y >= 0) & (y < H)
        if ok.sum() < 20:
            sc.append(0.0)
            continue
        xi, yi = x[ok].astype(int), y[ok].astype(int)
        val = np.maximum(np.maximum(gx[yi, xi], gx[yi, xi - 1]), gx[yi, xi + 1])
        sc.append(float(val.mean()))
    sc = np.array(sc)
    k = int(sc.argmax())
    ratio = float(sc[k] / max(np.median(sc), 1e-6))
    return (float(offs[k]) if ratio >= 1.15 else 0.0), ratio


# ---------------------------------------------------------------- colour helpers
def rgb_to_lab_arr(rgb):
    c = np.clip(rgb, 0, 255) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def hsv(rgb):
    c = np.asarray(rgb, float) / 255.0
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(d == 0, 0.0,
                 np.where(mx == r, ((g - b) / np.maximum(d, 1e-9)) % 6,
                          np.where(mx == g, (b - r) / np.maximum(d, 1e-9) + 2, (r - g) / np.maximum(d, 1e-9) + 4)))
    return (h * 60) % 360, s, mx


def sky_mask(px, white=True):
    """Blue sky; with `white` also near-white pixels (overcast sky, but also white walls: used only by the gate)."""
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    m = (b > r + 20) & (b > 140)
    return (m | ((r > 225) & (g > 225) & (b > 225))) if white else m


def veg_mask(px):
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    return (g > r + 8) & (g > b + 8)


def kmeans_major(q, k=3, it=20, seed=0):
    """Median of the largest of k clusters (deterministic)."""
    if len(q) < k * 10:
        return np.median(q, 0), 1.0
    rng = np.random.default_rng(seed)
    c = q[rng.choice(len(q), k, replace=False)]
    for _ in range(it):
        lab = np.argmin(((q[:, None] - c[None]) ** 2).sum(2), 1)
        c = np.array([q[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
    j = np.bincount(lab, minlength=k).argmax()
    return np.median(q[lab == j], 0), float((lab == j).mean())


# ---------------------------------------------------------------- per-view extraction
def gate(rgb, inside, z0, z1, ppm=PPM):
    """Readability of one rectified view: share inside the image, sky-like and vegetation-like shares of the wall
    above the ground storey. Returns (ok, stats)."""
    nz = rgb.shape[0]
    top = int(0.6 * ppm)
    bot = nz - int(min(3.0, 0.4 * (z1 - z0)) * ppm)
    a, m = rgb[top:bot], inside[top:bot]
    st = {"inside": float(m.mean()) if m.size else 0.0}
    px = a[m] if m.any() else np.zeros((0, 3))
    st["sky"] = float(sky_mask(px).mean()) if len(px) else 1.0
    st["veg"] = float(veg_mask(px).mean()) if len(px) else 1.0
    ok = st["inside"] >= GATE_IN and st["sky"] <= GATE_SKY and st["veg"] <= GATE_VEG
    return ok, st


def _smooth(p, n):
    if n <= 1:
        return p
    k = np.ones(n) / n
    return np.convolve(np.pad(p, (n // 2, n - 1 - n // 2), mode="edge"), k, mode="valid")


def trim_sky_rows(rgb, inside, z1, ppm=PPM, share=0.5):
    """v2 (post-hoc): drop top rows that are mostly blue sky; returns (rgb, inside, new top z)."""
    rows = sky_mask(rgb, white=False).mean(1)
    k = 0
    while k < rgb.shape[0] - int(2 * ppm) and rows[k] > share:
        k += 1
    return rgb[k:], inside[k:], z1 - k / ppm


def extract_view(rgb, inside, z0, z1, ppm=PPM, central=1.0, trim=False):
    """Classical facts from one rectified view. Returns a dict of raw measurements.
    v1 (pre-registered): central=1.0, trim=False. v2 (post-hoc after viewing dev crops): central=0.5, trim=True."""
    if trim:
        rgb, inside, z1 = trim_sky_rows(rgb, inside, z1, ppm)
    nz, nu = rgb.shape[:2]
    h = z1 - z0
    ground_top = min(3.6, 0.45 * h)
    upper = slice(int(0.6 * ppm), max(int(0.6 * ppm) + 2, nz - int(ground_top * ppm)))
    cu0 = int(nu * (1 - central) / 2)
    cu1 = max(cu0 + 1, nu - cu0)
    px = rgb[upper, cu0:cu1][inside[upper, cu0:cu1]]
    keep = ~sky_mask(px, white=False) & ~veg_mask(px) & (px.max(-1) > 40)
    q = px[keep]
    out = {"n_wall_px": int(len(q)), "h_used": round(float(z1 - z0), 2)}
    if len(q) < 200:
        return out
    wall, share = kmeans_major(q)
    out["wall_rgb"] = [float(v) for v in wall]
    out["wall_share"] = share
    lab = rgb_to_lab_arr(rgb)
    wl = rgb_to_lab_arr(np.array(wall))
    de = np.linalg.norm(lab - wl, axis=-1)
    notwall = (de > OPEN_DE) & inside
    c0, c1 = int(0.1 * nu), max(int(0.1 * nu) + 1, int(0.9 * nu))
    rowp = notwall[:, c0:c1].mean(1)[::-1]          # index 0 = bottom (z0)
    rowp = _smooth(rowp, max(1, int(0.3 * ppm)))
    zs = z0 + (np.arange(nz) + 0.5) / ppm
    # floors: bands of openings
    lim = (zs > z0 + 0.3) & (zs < z1 - 0.6)
    t = max(0.25, float(rowp[lim].mean())) if lim.any() else 1.0
    on = (rowp > t) & lim
    bands, s = [], None
    for i, v in enumerate(on):
        if v and s is None:
            s = i
        if (not v or i == len(on) - 1) and s is not None:
            e = i if not v else i + 1
            bands.append([zs[s], zs[e - 1]])
            s = None
    merged = []
    for b in bands:
        if merged and b[0] - merged[-1][1] < 0.4:
            merged[-1][1] = b[1]
        else:
            merged.append(list(b))
    merged = [b for b in merged if b[1] - b[0] >= 0.6]
    out["bands"] = [[round(a, 2), round(b, 2)] for a, b in merged]
    out["floors_bands"] = len(merged)
    # shopfront: ground band vs upper openings
    gb = (zs >= z0 + 0.3) & (zs <= z0 + min(2.6, ground_top))
    ub = (zs >= z0 + ground_top) & (zs <= z1 - 0.6)
    out["ground_open"] = float(rowp[gb].mean()) if gb.any() else None
    out["upper_open"] = float(rowp[ub].mean()) if ub.any() else None
    # bay spacing: autocorrelation of the column opening profile in the upper zone
    rows_up = np.zeros(nz, bool)
    rows_up[::-1][ub] = True                           # back to image row order
    colp = notwall[rows_up].mean(0) if rows_up.any() else np.zeros(nu)
    colp = _smooth(colp, max(1, int(0.2 * ppm)))
    x = colp - colp.mean()
    if x.std() > 1e-3 and nu > 4 * ppm:
        ac = np.correlate(x, x, "full")[nu - 1:] / (x.var() * nu)
        lo, hi = int(1.0 * ppm), min(int(4.0 * ppm), nu // 2)
        if hi > lo + 2:
            seg = ac[lo:hi]
            k = int(np.argmax(seg))
            if seg[k] > 0.15 and 0 < k < len(seg) - 1:
                out["bay_spacing_m"] = (lo + k) / ppm
                out["bay_ac"] = float(seg[k])
    # peaks for a bay count
    thr = colp.mean() + 0.3 * colp.std()
    pk = [i for i in range(1, nu - 1) if colp[i] >= colp[i - 1] and colp[i] > colp[i + 1] and colp[i] > thr]
    sel = []
    for i in sorted(pk, key=lambda i: -colp[i]):
        if all(abs(i - j) >= 0.9 * ppm for j in sel):
            sel.append(i)
    out["bays_peaks"] = len(sel)
    # frame lightness: bright, low-saturation pixels that are not wall, in the upper zone
    up_px = rgb[::-1][ub][inside[::-1][ub]] if ub.any() else np.zeros((0, 3))
    if len(up_px):
        _, s_, v_ = hsv(up_px)
        wl_v = max(wall) / 255.0
        out["light_trim_share"] = float(((v_ > max(0.75, wl_v + 0.15)) & (s_ < 0.18)).mean())
    # cornice: the top 0.8 m differs from the wall
    tb = (zs >= z1 - 0.8)
    out["top_open"] = float(rowp[tb].mean()) if tb.any() else None
    return out


# ---------------------------------------------------------------- fusion and rules
def floors_prior(h):
    """Geometry-only floors (no photo): ground storey 3.6 m, upper storeys 3.1 m, 0.3 m roof edge (ESTIMATE)."""
    return max(1, 1 + int(round((h - 0.3 - 3.6) / 3.1)))


def fuse(views, wall_h):
    """Combine per-view measurements into predictions {fact: {value, confidence}} (abstain = absent)."""
    ok = [v for v in views if v.get("wall_rgb")]
    pred = {}
    if not ok:
        return pred
    n = len(ok)
    rgb = np.median(np.array([v["wall_rgb"] for v in ok]), 0)
    pred["wall_rgb"] = {"value": [int(round(c)) for c in rgb], "confidence": round(min(1.0, 0.4 + 0.2 * n), 2)}
    h, s, val = hsv(rgb)
    brick = (h <= 40 or h >= 345) and s >= 0.25 and val <= 0.80
    pred["material"] = {"value": "brick" if brick else "painted", "confidence": 0.5}
    fl = [v["floors_bands"] for v in ok if v.get("floors_bands")]
    if fl:
        vals, cnt = np.unique(fl, return_counts=True)
        f = int(vals[cnt.argmax()])
        storey = float(np.median([v.get("h_used", wall_h) for v in ok])) / f
        if 2.4 <= storey <= 6.0:
            pred["floors"] = {"value": f, "confidence": round(float(cnt.max() / len(fl)), 2)}
    sp = [v["bay_spacing_m"] for v in ok if v.get("bay_spacing_m")]
    if sp:
        pred["bay_spacing_m"] = {"value": float(np.median(sp)), "confidence": round(len(sp) / n, 2)}
    bp = [v["bays_peaks"] for v in ok if v.get("bays_peaks")]
    if bp:
        pred["bays"] = {"value": int(np.median(bp)), "confidence": 0.3}
    votes = []
    for v in ok:
        g, u = v.get("ground_open"), v.get("upper_open")
        if g is not None and u is not None:
            votes.append(g >= 0.40 and g >= 1.25 * u)
    if votes:
        yes = sum(votes)
        pred["shop"] = {"value": yes * 2 > len(votes) or (yes * 2 == len(votes) and None),
                        "confidence": round(max(yes, len(votes) - yes) / len(votes), 2)}
        if pred["shop"]["value"] is None:
            del pred["shop"]
    lt = [v["light_trim_share"] for v in ok if v.get("light_trim_share") is not None]
    if lt:
        pred["frame_light"] = {"value": bool(np.median(lt) >= 0.03), "confidence": 0.4}
    tp = [(v["top_open"], v.get("upper_open") or 0) for v in ok if v.get("top_open") is not None]
    if tp:
        pred["cornice"] = {"value": bool(np.median([a for a, _ in tp]) >= 0.35), "confidence": 0.3}
    return pred


def observation_facts(pred, ids, attribution, licence, licence_class):
    """Map predictions to `o3e-facade-observations@1` facts (DESIGN.md 15.1) with confidence words. Only facts that
    passed the evaluation bars should be passed in (the caller decides)."""
    word = lambda c: "high" if c >= 0.8 else ("medium" if c >= 0.5 else "low")   # noqa: E731
    base = {"source": "street photos, automatic extraction (tools/acquire/facade_facts.py)",
            "label": "MEASURED-AUTO (automatic extraction from posed street photos; see confidence)",
            "ids": list(ids), "attribution": attribution, "licence": licence, "licence_class": licence_class}
    out = {}
    if "wall_rgb" in pred:
        out["wall"] = dict(base, value={"material": pred.get("material", {}).get("value", "brick"),
                                        "rgb": pred["wall_rgb"]["value"]},
                           confidence=word(pred["wall_rgb"]["confidence"]))
    if "floors" in pred:
        out["floors"] = dict(base, value=pred["floors"]["value"], confidence=word(pred["floors"]["confidence"]))
    if "shop" in pred:
        out["shop"] = dict(base, value=bool(pred["shop"]["value"]), confidence=word(pred["shop"]["confidence"]))
    return out
