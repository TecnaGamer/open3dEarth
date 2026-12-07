"""DEMO-6: drape the 2025 aerial photo (ortho) on ground surfaces and on roofs (DESIGN.md section 12). Opt-in only.

Owners (one mechanism each):
- RDMap: release-frame ENU metres -> RD New (EPSG:28992) metres. Derived ONLY from the release's own forward
  transformation (the repo's geodesy authority, compiler/real/geodesy.Converter, whose record must equal the
  release manifest's `config.coordinate_conversion`, then LocalFrame.ecef_q_to_local), by least squares on a grid
  and validated on an independent holdout grid. No second RD<->ETRS89 implementation exists in the adapter.
- Ortho: the manifest-checked (sha256) ortho tiles; georeferenced by their .jgw world files (pixel-CENTRE
  convention), cross-checked against the manifest geotransform (pixel-CORNER convention). The one sampler.
- photo_texture: the delivered texture for one level tile window, sampled through RDMap + Ortho.
- register: measured alignment of the DELIVERED texture path against released kerb lines (fail closed).

Pixel conventions (fixed here, tested): a raster of n x n texels covers the local window [x0, x0 + W] x
[y0, y0 + W]; texel (row i, col j) has its centre at x = x0 + (j + 0.5) W / n, y = y0 + W - (i + 0.5) W / n
(row 0 = north). Collada UV: u = (x - x0) / W, v = (y - y0) / W (v up), so row 0 is v = 1.
"""
from __future__ import annotations

import hashlib
import io
import json
from collections import OrderedDict
from pathlib import Path

import numpy as np

from . import mesh as M

ATTRIBUTION = "Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0"
CRS = "EPSG:28992"
MARGIN_M = 32                     # texture window = level tile grown by this on every side (overhang of triangles)
PX_NEAR = 2048                    # texture edge for windows within NEAR_M of the route lane (9.4 cm per texel)
PX_FAR = 1024                     # elsewhere (18.8 cm per texel); both powers of two
NEAR_M = 64.0
FIT_TOL_M = 0.002                 # RDMap fit + holdout residual bound (2 mm << 8 cm ground sample distance)
AFFINE_TOL_M = 0.001              # per-window affine of RDMap
REG_TOL_M = 0.30                  # registration acceptance (research/demo-3-assets.md section 8: < 0.3 m)
REG_SEARCH_M = 2.4
REG_GSD_M = 0.08
REG_HALF_M = 32.0
REG_MIN_DISTINCT = 1.15           # peak / median score of the summed surface; below = inconclusive (fail closed)
REG_MIN_ISOTROPY = 0.1            # min/max eigenvalue of the summed edge-normal tensor: kerbs in one direction only
                                  # cannot measure the offset along them -> inconclusive, fail closed
ROOF_LEAN_PER_M = 0.15            # roof search radius = this x height + base (relief displacement; ESTIMATE bound)
ROOF_SEARCH_BASE_M = 1.0
ROOF_SEARCH_MAX_M = 6.0
ROOF_MAX_H_M = 40.0               # taller buildings: lean beyond the search -> no photo on the roof
ROOF_MAX_HALF_M = 96.0
ROOF_MIN_EDGE_PX = 150
ROOF_MIN_DISTINCT = 1.5           # roof outline peak / median; below = keep the CC0 roof material

# Which released surfaces take the photo (up-facing faces only, n_z >= level.ROOF_NZ). Reasons: DESIGN.md 12.
PHOTO_GROUND = {("footway", "o3e.mat.paving_block"), ("footway", "o3e.mat.asphalt_red"),
                ("terrain", "o3e.mat.paving_block"), ("terrain", "o3e.mat.grass"), ("terrain", "o3e.mat.soil"),
                ("terrain", "o3e.mat.sand"), ("terrain", "o3e.mat.shrub_ground"), ("road_verge", "o3e.mat.soil"),
                ("ground_unclassified", "o3e.mat.soil")}
PHOTO_ROOF_CLASSES = {"building"}  # roofs of buildings NOT replaced by photo meshes (replaced ones never get here)


class OrthoError(ValueError):
    pass


def takes_photo(cls: str, material: str) -> str | None:
    """'ground', 'roof' or None for the up-facing faces of one released visual primitive."""
    if cls in PHOTO_ROOF_CLASSES:
        return "roof"
    if (cls, material) in PHOTO_GROUND:
        return "ground"
    return None


# ---- local frame -> RD New ----------------------------------------------------------------------------------------
def _terms(L, centre, scale):
    x = (L[:, 0] - centre[0]) / scale
    y = (L[:, 1] - centre[1]) / scale
    z = (L[:, 2] - centre[2]) / 50.0
    return np.stack([np.ones_like(x), x, y, z, x * x, x * y, y * y, x * z, y * z, z * z,
                     x ** 3, x * x * y, x * y * y, y ** 3], axis=1)


class RDMap:
    """Polynomial (cubic in x, y; quadratic with z) local ENU -> RD (X, Y), fitted to a forward function."""

    def __init__(self, coef, centre, scale, record):
        self.coef = np.asarray(coef, np.float64)
        self.centre = np.asarray(centre, np.float64)
        self.scale = float(scale)
        self.record = record

    @classmethod
    def fit(cls, forward, rd_bbox, heights=(-5.0, 20.0, 60.0), n=21, holdout_heights=(0.0, 7.3, 45.0),
            tol=FIT_TOL_M, label=""):
        """forward(X, Y, H) -> (k, 3) local ENU for RD New X, Y and NAP height H (arrays)."""
        x0, y0, x1, y1 = (float(v) for v in rd_bbox)
        gx, gy = np.meshgrid(np.linspace(x0, x1, n), np.linspace(y0, y1, n))
        X, Y = gx.ravel(), gy.ravel()
        L = np.concatenate([forward(X, Y, np.full_like(X, h)) for h in heights])
        RD = np.tile(np.stack([X, Y], axis=1), (len(heights), 1))
        centre = L.mean(axis=0)
        scale = max(float(np.abs(L[:, :2] - centre[:2]).max()), 1.0)
        coef, *_ = np.linalg.lstsq(_terms(L, centre, scale), RD, rcond=None)
        m = cls(coef, centre, scale, {})
        fit_max = float(np.abs(m.to_rd(L) - RD).max())
        st = (x1 - x0) / (n - 1)
        hx, hy = np.meshgrid(np.arange(x0 + st / 2, x1, st), np.arange(y0 + st / 2, y1, st))
        HX, HY = hx.ravel(), hy.ravel()
        hold = 0.0
        for h in holdout_heights:
            e = m.to_rd(forward(HX, HY, np.full_like(HX, h))) - np.stack([HX, HY], axis=1)
            hold = max(hold, float(np.abs(e).max()))
        m.record = {"method": "least squares on the release's forward RD New + NAP -> ECEF quanta -> frame ENU",
                    "forward": label, "rd_bbox_m": [x0, y0, x1, y1], "fit_points": int(len(L)),
                    "fit_heights_m": list(heights), "holdout_points": int(len(HX) * len(holdout_heights)),
                    "fit_max_mm": round(fit_max * 1000, 4), "holdout_max_mm": round(hold * 1000, 4),
                    "tolerance_mm": tol * 1000}
        if not (fit_max <= tol and hold <= tol):
            raise OrthoError(f"local->RD fit residual {fit_max * 1000:.2f} mm / holdout {hold * 1000:.2f} mm "
                             f"exceeds {tol * 1000:.1f} mm")
        return m

    def to_rd(self, L) -> np.ndarray:
        L = np.asarray(L, np.float64).reshape(-1, 3)
        return _terms(L, self.centre, self.scale) @ self.coef

    def window_affine(self, x0, y0, w, z):
        """(2, 3) affine A with RD = A @ [1, x, y] over the window at height z; residual checked."""
        g = np.linspace(0.0, 1.0, 9)
        gx, gy = np.meshgrid(x0 + g * w, y0 + g * w)
        L = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, float(z))], axis=1)
        RD = self.to_rd(L)
        A1 = np.stack([np.ones(len(L)), L[:, 0], L[:, 1]], axis=1)
        c, *_ = np.linalg.lstsq(A1, RD, rcond=None)
        res = float(np.abs(A1 @ c - RD).max())
        if res > AFFINE_TOL_M:
            raise OrthoError(f"window affine residual {res * 1000:.2f} mm > {AFFINE_TOL_M * 1000} mm")
        return c.T


def release_forward(rel):
    """(forward function, rd bbox, label) from the release's own coordinate record. Fails closed if the repo's
    geodesy authority does not reproduce that record exactly (another pipeline, grid or PROJ build)."""
    from compiler import canon
    from compiler.real import geodesy as G
    man = json.loads((rel.dir / "manifest.json").read_text())
    cfg = man.get("config", {})
    rec = cfg.get("coordinate_conversion")
    bbox = cfg.get("bbox_rd_mm")
    if not rec or not bbox:
        raise OrthoError("release manifest lacks config.coordinate_conversion / bbox_rd_mm (not an RD release)")
    if "28992" not in str(rec.get("source_crs", "")) and "RD New" not in str(rec.get("source_crs", "")):
        raise OrthoError(f"release source CRS is {rec.get('source_crs')!r}, not RD New")
    cv = G.Converter(rec["profile"])
    if canon.digest_obj(cv.record) != canon.digest_obj(rec):
        raise OrthoError("this machine's geodesy record differs from the release's coordinate_conversion record")
    frame = rel.frame

    def forward(X, Y, H):
        return frame.ecef_q_to_local(cv.to_ecef_q(np.stack([X, Y, H], axis=1)))

    return forward, [v / 1000.0 for v in bbox], f"{rec['profile']} record {canon.hex_of(canon.digest_obj(rec))[:16]}"


# ---- ortho tiles ----------------------------------------------------------------------------------------------------
def read_world_file(path) -> tuple:
    vals = [float(s) for s in Path(path).read_text().split()]
    if len(vals) != 6:
        raise OrthoError(f"{path}: world file needs 6 numbers")
    a, d, b, e, c, f = vals
    if d != 0.0 or b != 0.0 or a <= 0 or e >= 0:
        raise OrthoError(f"{path}: rotated or flipped world file not supported")
    return a, e, c, f                                         # c, f = centre of the top-left pixel


class Ortho:
    """Manifest-checked ortho tiles on one RD pixel grid; bilinear sampling at RD coordinates."""

    def __init__(self, root, cache_tiles=6):
        self.root = Path(root)
        man_p = self.root / "manifest.json"
        if not man_p.is_file():
            raise OrthoError(f"no ortho manifest at {man_p}")
        self.manifest = man = json.loads(man_p.read_text())
        if man.get("crs") != CRS:
            raise OrthoError(f"ortho CRS {man.get('crs')!r} is not {CRS}")
        self.attribution = man.get("attribution") or ATTRIBUTION
        self.licence = man.get("licence")
        tiles, g = [], None
        for t in man["tiles"]:
            p = self.root / t["file"]
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != t["sha256"]:
                raise OrthoError(f"ortho tile {t['file']} missing or sha256 mismatch")
            a, e, c, f = read_world_file(self.root / t["world_file"])
            if abs(a + e) > 1e-12:
                raise OrthoError(f"{t['world_file']}: non-square pixels")
            if g is None:
                g = a
            elif abs(a - g) > 1e-12:
                raise OrthoError("ortho tiles have different pixel sizes")
            x0, y1 = c - a / 2.0, f - e / 2.0                 # outer corner of the top-left pixel
            gt = t.get("geotransform_gdal")
            if gt and (abs(gt[0] - x0) > 1e-3 or abs(gt[3] - y1) > 1e-3 or abs(gt[1] - a) > 1e-9):
                raise OrthoError(f"{t['file']}: world file disagrees with the manifest geotransform")
            tiles.append({"path": p, "x0": x0, "y1": y1, "sha256": t["sha256"]})
        if not tiles:
            raise OrthoError("ortho manifest lists no tiles")
        self.gsd = g
        self.gx0 = min(t["x0"] for t in tiles)
        self.gy1 = max(t["y1"] for t in tiles)
        from PIL import Image
        for t in tiles:
            co, ro = (t["x0"] - self.gx0) / g, (self.gy1 - t["y1"]) / g
            if abs(co - round(co)) > 1e-6 or abs(ro - round(ro)) > 1e-6:
                raise OrthoError(f"{t['path'].name}: not on the common pixel grid")
            t["c0"], t["r0"] = int(round(co)), int(round(ro))
            with Image.open(t["path"]) as im:
                t["w"], t["h"] = im.size
        self.tiles = sorted(tiles, key=lambda t: (t["r0"], t["c0"]))
        self.ncols = max(t["c0"] + t["w"] for t in tiles)
        self.nrows = max(t["r0"] + t["h"] for t in tiles)
        self._cache = OrderedDict()
        self._cache_n = cache_tiles
        self.digest = hashlib.sha256("".join(t["sha256"] for t in self.tiles).encode()).hexdigest()

    def rd_bounds(self):
        return (self.gx0, self.gy1 - self.nrows * self.gsd, self.gx0 + self.ncols * self.gsd, self.gy1)

    def _tile_pixels(self, t):
        k = str(t["path"])
        if k in self._cache:
            self._cache.move_to_end(k)
            return self._cache[k]
        from PIL import Image
        with Image.open(t["path"]) as im:
            a = np.asarray(im.convert("RGB"), np.uint8)
        self._cache[k] = a
        while len(self._cache) > self._cache_n:
            self._cache.popitem(last=False)
        return a

    def _crop(self, r0, r1, c0, c1):
        """uint8 (r1-r0, c1-c0, 3) of the mosaic rows r0:r1, cols c0:c1 and a coverage mask."""
        out = np.zeros((r1 - r0, c1 - c0, 3), np.uint8)
        cov = np.zeros((r1 - r0, c1 - c0), bool)
        for t in self.tiles:
            a0, a1 = max(r0, t["r0"]), min(r1, t["r0"] + t["h"])
            b0, b1 = max(c0, t["c0"]), min(c1, t["c0"] + t["w"])
            if a0 >= a1 or b0 >= b1:
                continue
            px = self._tile_pixels(t)
            out[a0 - r0:a1 - r0, b0 - c0:b1 - c0] = px[a0 - t["r0"]:a1 - t["r0"], b0 - t["c0"]:b1 - t["c0"]]
            cov[a0 - r0:a1 - r0, b0 - c0:b1 - c0] = True
        return out, cov

    def covered(self, X, Y, margin_px=1.0):
        """True where RD (X, Y) lies inside the mosaic with margin_px pixels to spare (bilinear neighbours exist)."""
        col = (np.asarray(X) - self.gx0) / self.gsd - 0.5
        row = (self.gy1 - np.asarray(Y)) / self.gsd - 0.5
        return (col >= margin_px - 0.5) & (row >= margin_px - 0.5) & (col <= self.ncols - 0.5 - margin_px) & \
               (row <= self.nrows - 0.5 - margin_px)

    def sample(self, X, Y) -> tuple:
        """Bilinear RGB float (..., 3) at RD (X, Y) (pixel-centre convention) and a validity mask."""
        X = np.asarray(X, np.float64)
        Y = np.asarray(Y, np.float64)
        col = (X - self.gx0) / self.gsd - 0.5
        row = (self.gy1 - Y) / self.gsd - 0.5
        c0 = int(np.floor(col.min())) - 1
        c1 = int(np.floor(col.max())) + 3
        r0 = int(np.floor(row.min())) - 1
        r1 = int(np.floor(row.max())) + 3
        crop, cov = self._crop(r0, r1, c0, c1)
        cl, rl = col - c0, row - r0
        ci = np.clip(np.floor(cl).astype(np.int64), 0, crop.shape[1] - 2)
        ri = np.clip(np.floor(rl).astype(np.int64), 0, crop.shape[0] - 2)
        fc = np.clip(cl - ci, 0.0, 1.0)[..., None]
        fr = np.clip(rl - ri, 0.0, 1.0)[..., None]
        c = crop.astype(np.float32)
        v = (c[ri, ci] * (1 - fc) * (1 - fr) + c[ri, ci + 1] * fc * (1 - fr) + c[ri + 1, ci] * (1 - fc) * fr
             + c[ri + 1, ci + 1] * fc * fr)
        ok = cov[ri, ci] & cov[ri, ci + 1] & cov[ri + 1, ci] & cov[ri + 1, ci + 1]
        return v, ok


def window_of(tx, ty, tile_m, margin=MARGIN_M):
    """(x0, y0, W) of the photo texture window of level tile (tx, ty)."""
    return float(tx * tile_m - margin), float(ty * tile_m - margin), float(tile_m + 2 * margin)


def raster(rdmap, ortho, x0, y0, w, n, z, block=256):
    """uint8 (n, n, 3) texels of the local window (module docstring convention) and the covered fraction."""
    A = rdmap.window_affine(x0, y0, w, z)
    out = np.zeros((n, n, 3), np.uint8)
    good = 0
    j = (np.arange(n) + 0.5) * (w / n)
    for i0 in range(0, n, block):
        i = np.arange(i0, min(n, i0 + block))
        yy = (y0 + w - (i + 0.5) * (w / n))[:, None]
        xx = (x0 + j)[None, :]
        X = A[0, 0] + A[0, 1] * xx + A[0, 2] * yy
        Y = A[1, 0] + A[1, 1] * xx + A[1, 2] * yy
        v, ok = ortho.sample(X, Y)
        out[i0:i0 + len(i)] = np.clip(np.rint(v), 0, 255).astype(np.uint8)
        good += int(ok.sum())
    return out, good / float(n * n)


def photo_uv(C, x0, y0, w):
    """(m, 3, 2) Collada UVs of triangle corners C (m, 3, 3) in the window."""
    return np.stack([(C[:, :, 0] - x0) / w, (C[:, :, 1] - y0) / w], axis=2)


def encode_png(px) -> bytes:
    """`.color.png`: the game's texture cooker takes PNG colour maps as sRGB; `.color.jpg` maps were not cooked and
    rendered washed out in game (DEMO-4/5 in-game result, replace.cookable_png)."""
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(px, "RGB").save(b, format="PNG", compress_level=6)
    return b.getvalue()


def texture_bytes_estimate(n):
    """GPU bytes of an uncompressed RGBA8 texture with a full mip chain (upper bound; ESTIMATE)."""
    return int(n * n * 4 * 4 / 3)


# ---- registration (measured alignment of the delivered texture path) ------------------------------------------------
def _rasterize(tris_xy, labels, x0, y1, g, n):
    """uint8 (n, n) label image; pixel (r, c) takes the label of the triangle containing its centre
    (x0 + (c + .5) g, y1 - (r + .5) g). Exact point-in-triangle test: no polygon-outline growth, so the result does
    not depend on drawing order (PIL polygons fill both end pixels, a measured 1-texel bias)."""
    lab = np.zeros((n, n), np.uint8)
    for tri, lv in zip(np.asarray(tris_xy, np.float64), labels):
        c = (tri[:, 0] - x0) / g - 0.5                      # continuous pixel-centre coordinates
        r = (y1 - tri[:, 1]) / g - 0.5
        c0, c1 = max(int(np.ceil(c.min())), 0), min(int(np.floor(c.max())), n - 1)
        r0, r1 = max(int(np.ceil(r.min())), 0), min(int(np.floor(r.max())), n - 1)
        if c0 > c1 or r0 > r1:
            continue
        cc, rr = np.meshgrid(np.arange(c0, c1 + 1, dtype=np.float64), np.arange(r0, r1 + 1, dtype=np.float64))
        d = [(c[(k + 1) % 3] - c[k]) * (rr - r[k]) - (r[(k + 1) % 3] - r[k]) * (cc - c[k]) for k in range(3)]
        inside = ((d[0] >= 0) & (d[1] >= 0) & (d[2] >= 0)) | ((d[0] <= 0) & (d[1] <= 0) & (d[2] <= 0))
        sub = lab[r0:r1 + 1, c0:c1 + 1]
        sub[inside] = int(lv)
    return lab


def _blur(a):
    p = np.pad(a, 1, mode="edge")
    return sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9


def _sobel(a):
    p = np.pad(a, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    return gx, gy


def _luminance(px):
    return px[..., 0] * 0.299 + px[..., 1] * 0.587 + px[..., 2] * 0.114


def _edge_window(rdmap, ortho, tris, labels, cx, cy, half, g, k, z, a_label, b_label, min_edge=200):
    """Released boundary pixels (rows, cols, unit normals) and the photo's smoothed gradient in one window, or None.
    Window texel (r, c) centre = (cx - half + (c + .5) g, cy + half - (r + .5) g), photo sampled by raster()."""
    n = int(round(2 * half / g))
    x0, y1 = cx - half, cy + half
    cxy = tris[:, :, :2].mean(axis=1)
    near = (np.abs(cxy[:, 0] - cx) < half + 60) & (np.abs(cxy[:, 1] - cy) < half + 60)
    if not near.any():
        return None
    lab = _rasterize(tris[near, :, :2], labels[near], x0, y1, g, n)
    a, b = lab == a_label, lab == b_label
    edge = np.zeros_like(a)
    for dr_, dc in ((0, 1), (1, 0)):                  # both pixels of a label change: no half-texel bias
        e = (a[:n - dr_, :n - dc] & b[dr_:, dc:]) | (b[:n - dr_, :n - dc] & a[dr_:, dc:])
        edge[:n - dr_, :n - dc] |= e
        edge[dr_:, dc:] |= e
    edge[:k + 2] = edge[-k - 2:] = False
    edge[:, :k + 2] = edge[:, -k - 2:] = False
    rr, cc = np.nonzero(edge)
    if len(rr) < min_edge:
        return None
    px, cov = raster(rdmap, ortho, x0, cy - half, 2 * half, n, z)
    if cov < 0.99:
        return None
    # boundary normal from the smoothed label step; the photo gradient is projected on it (edges of other
    # orientations, e.g. shadows across the street, do not count) and capped (one hard shadow cannot dominate)
    nx, ny = _sobel(_blur(a.astype(np.float64)))
    nn = np.hypot(nx[rr, cc], ny[rr, cc])
    good = nn > 1e-9
    rr, cc = rr[good], cc[good]
    ux, uy = nx[rr, cc] / nn[good], ny[rr, cc] / nn[good]
    gx, gy = _sobel(_blur(_luminance(px.astype(np.float64))))
    cap = float(np.percentile(np.hypot(gx, gy), 95)) + 1e-9
    return rr, cc, ux, uy, gx, gy, cap


def _surface(w, sy, sx):
    """score[iy, ix] for photo displaced by (sx[ix] east, sy[iy] north) texels, normalised by the median."""
    rr, cc, ux, uy, gx, gy, cap = w
    surf = np.empty((len(sy), len(sx)))
    for iy, dy in enumerate(sy):
        for ix, dx in enumerate(sx):
            r2, c2 = rr - dy, cc + dx
            surf[iy, ix] = np.minimum(np.abs(gx[r2, c2] * ux + gy[r2, c2] * uy), cap).mean()
    return surf


def _refine(f_m, f_0, f_p):
    den = f_m - 2 * f_0 + f_p
    return 0.0 if den >= 0 else float(np.clip(0.5 * (f_m - f_p) / den, -0.5, 0.5))


def _peak(surf, steps, g):
    iy, ix = np.unravel_index(np.argmax(surf), surf.shape)
    m = len(steps) - 1
    sx = _refine(surf[iy, ix - 1], surf[iy, ix], surf[iy, ix + 1]) if 0 < ix < m else 0.0
    sy = _refine(surf[iy - 1, ix], surf[iy, ix], surf[iy + 1, ix]) if 0 < iy < m else 0.0
    off = [round(float((steps[ix] + sx) * g), 3), round(float((steps[iy] + sy) * g), 3)]
    return off, float(surf[iy, ix]), bool(0 < ix < m and 0 < iy < m)


def register(rdmap, ortho, tris, labels, centres, z, half=REG_HALF_M, g=REG_GSD_M, search=REG_SEARCH_M,
             a_label=1, b_label=2, tol=REG_TOL_M, min_distinct=REG_MIN_DISTINCT):
    """Measure where the photo's edges lie relative to the released boundary between label a and label b.

    tris (m, 3, >=2) local triangles, labels (m,); centres [(x, y)] local window centres. The photo is sampled
    through the SAME path as the textures (RDMap window affine + Ortho.sample). Per window, score(d) = mean photo
    gradient (projected on the boundary normal, capped) at the released boundary pixels displaced by d; the
    median-normalised surfaces are averaged over windows (streets of different directions constrain both axes)
    and the peak is the measured photo offset (east, north) in metres. Fails closed: |offset| > tol, a peak on
    the search border, or a flat surface (distinct < min_distinct) -> pass False."""
    tris = np.asarray(tris, np.float64)
    labels = np.asarray(labels)
    k = int(round(search / g))
    steps = np.arange(-k, k + 1)
    total = np.zeros((len(steps), len(steps)))
    tensor = np.zeros((2, 2))                         # edge-normal structure: both axes must be constrained
    windows = []
    for cx, cy in centres:
        w = _edge_window(rdmap, ortho, tris, labels, float(cx), float(cy), half, g, k, z, a_label, b_label)
        if w is None:
            continue
        surf = _surface(w, steps, steps)
        surf /= max(float(np.median(surf)), 1e-9)
        off, d, _ = _peak(surf, steps, g)
        windows.append({"centre": [round(float(cx), 1), round(float(cy), 1)], "edge_px": int(len(w[0])),
                        "peak_m": off, "distinct": round(d, 3)})
        total += surf
        u = np.stack([w[2], w[3]], axis=1)
        tensor += u.T @ u
    if not windows:
        return {"pass": False, "reason": "no window with enough released boundary inside the photo", "windows": [],
                "n_windows": 0}
    total /= len(windows)
    off, distinct, inside = _peak(total, steps, g)
    mag = float(np.hypot(*off))
    ev = np.linalg.eigvalsh(tensor)
    iso = float(ev[0] / max(ev[1], 1e-12))
    ok = mag <= tol and distinct >= min_distinct and inside and iso >= REG_MIN_ISOTROPY
    return {"pass": bool(ok), "offset_m": off, "offset_abs_m": round(mag, 3), "distinct": round(distinct, 3),
            "edge_isotropy": round(iso, 3), "min_isotropy": REG_MIN_ISOTROPY, "peak_inside_search": inside,
            "tolerance_m": tol, "min_distinct": min_distinct, "search_m": search, "gsd_m": g,
            "windows": windows, "n_windows": len(windows),
            "method": "edge correlation: released carriageway/other-ground boundary vs photo gradient, sampled "
                      "through the delivered texture path"}


def roof_offset(rdmap, ortho, roof_tris, z, height_m, g=REG_GSD_M):
    """Measured photo displacement (east, north) of ONE building's roof outline (relief displacement: the ortho is
    not a true ortho, research/demo-3-assets.md section 6). Coarse (3 texel) then fine search within
    ROOF_SEARCH_M(height). -> dict(offset_m, distinct, ok, reason)."""
    roof_tris = np.asarray(roof_tris, np.float64)
    if height_m > ROOF_MAX_H_M:
        return {"ok": False, "reason": f"taller than {ROOF_MAX_H_M} m (lean beyond the search)"}
    search = min(ROOF_LEAN_PER_M * height_m + ROOF_SEARCH_BASE_M, ROOF_SEARCH_MAX_M)
    xy = roof_tris[:, :, :2].reshape(-1, 2)
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    cx, cy = (lo + hi) / 2
    half = float(np.ceil((hi - lo).max() / 2 + search + 4.0))
    if half > ROOF_MAX_HALF_M:
        return {"ok": False, "reason": "roof larger than the measurement window"}
    k = int(round(search / g))
    w = _edge_window(rdmap, ortho, roof_tris, np.ones(len(roof_tris), np.uint8), cx, cy, half, g, k, z, 1, 0,
                     min_edge=ROOF_MIN_EDGE_PX)
    if w is None:
        return {"ok": False, "reason": "outline too short or outside the photo"}
    coarse = np.arange(-k, k + 1, 3)
    cs = _surface(w, coarse, coarse)
    med = max(float(np.median(cs)), 1e-9)
    iy, ix = np.unravel_index(np.argmax(cs), cs.shape)
    fy = np.arange(coarse[iy] - 3, coarse[iy] + 4)
    fx = np.arange(coarse[ix] - 3, coarse[ix] + 4)
    fs = _surface(w, fy, fx) / med
    jy, jx = np.unravel_index(np.argmax(fs), fs.shape)
    sx = _refine(fs[jy, jx - 1], fs[jy, jx], fs[jy, jx + 1]) if 0 < jx < 6 else 0.0
    sy = _refine(fs[jy - 1, jx], fs[jy, jx], fs[jy + 1, jx]) if 0 < jy < 6 else 0.0
    off = [round(float((fx[jx] + sx) * g), 3), round(float((fy[jy] + sy) * g), 3)]
    distinct = float(fs[jy, jx])
    inside = abs(fx[jx]) < k - 1 and abs(fy[jy]) < k - 1
    ok = inside and distinct >= ROOF_MIN_DISTINCT
    return {"ok": bool(ok), "offset_m": off, "distinct": round(distinct, 3), "search_m": round(search, 2),
            "reason": "" if ok else ("peak on the search border" if not inside else "inconclusive (flat score)")}


# ---- the drape: which triangles take the photo, their UVs, the per-tile textures ----------------------------------------
class Drape:
    """Collects photo triangles while the build walks the released visual meshes (take), then hands them to the
    build's collector per level tile (parts) and renders one texture per tile (texture). Triangles that cannot be
    textured correctly (outside the photo, outside their tile's window, roof not measurable) are returned to the
    normal material path and counted; nothing is silently mis-textured."""

    def __init__(self, rel, ortho_root, tile_m, lane, roof_nz, log=print, ground=True):
        self.ground = ground                 # False: roofs only (ground edges are still used to check alignment)
        self.ortho = Ortho(ortho_root)
        fwd, bbox, label = release_forward(rel)
        self.rdmap = RDMap.fit(fwd, bbox, label=label)
        self.tile_m = tile_m
        self.lane = np.asarray(lane, np.float64)
        self.roof_nz = roof_nz
        self.log = log
        self.tiles = {}                      # (tx, ty) -> [(Pc, Nc, S)], S (m,3,2) = local xy whose photo colour each corner shows
        self.reg_tris, self.reg_labels = [], []
        self.roofs = {}
        self.counts = {"ground_tris": 0, "roof_tris": 0, "rejected_outside_photo": 0, "rejected_outside_window": 0,
                       "roof_buildings_photo": 0, "roof_buildings_kept": 0}
        self.area = {"ground_m2": 0.0, "roof_m2": 0.0}
        self.by_class = {}
        log(f"ortho: local->RD fit {self.rdmap.record['fit_max_mm']} mm, holdout "
            f"{self.rdmap.record['holdout_max_mm']} mm ({label})")

    def take(self, vm):
        """-> triangle index array (m, 3) of vm that stays on the normal material path."""
        P, T = vm["P"], vm["T"]
        cls, mat = vm.get("class", ""), vm["material"]
        if cls == "road":
            fn, _ = M.face_normals(P, T)
            up = fn[:, 2] >= self.roof_nz
            if up.any():
                self.reg_tris.append(P[T[up]])
                self.reg_labels.append(np.full(int(up.sum()), 1, np.uint8))
        kind = takes_photo(cls, mat)
        if kind is None or not len(T):
            return T
        fn, area = M.face_normals(P, T)
        up = fn[:, 2] >= self.roof_nz
        if not up.any():
            return T
        C = P[T[up]]
        shift = np.zeros(2)
        if kind == "ground":
            self.reg_tris.append(C)
            self.reg_labels.append(np.full(len(C), 2, np.uint8))
            if not self.ground:
                return T
        else:
            h = float(C[:, :, 2].max() - P[:, 2].min())
            r = roof_offset(self.rdmap, self.ortho, C, float(C[:, :, 2].mean()), h)
            r["height_m"] = round(h, 2)
            self.roofs[vm.get("feature_id") or f"anon{len(self.roofs)}"] = r
            if not r["ok"]:
                self.counts["roof_buildings_kept"] += 1
                return T
            self.counts["roof_buildings_photo"] += 1
            shift = np.asarray(r["offset_m"], np.float64)
        S = C[:, :, :2] + shift                          # where each corner's colour is in the photo (local xy)
        rd = self.rdmap.to_rd(np.concatenate([S.reshape(-1, 2), C[:, :, 2].reshape(-1, 1)], axis=1))
        inside = self.ortho.covered(rd[:, 0], rd[:, 1], margin_px=2.0).reshape(-1, 3).all(axis=1)
        tiles = np.floor(C.mean(axis=1)[:, :2] / self.tile_m).astype(np.int64)
        lo = tiles * self.tile_m - MARGIN_M
        inwin = ((S >= lo[:, None, :]) & (S <= lo[:, None, :] + self.tile_m + 2 * MARGIN_M)).all(axis=(1, 2))
        self.counts["rejected_outside_photo"] += int((~inside).sum())
        self.counts["rejected_outside_window"] += int((inside & ~inwin).sum())
        ok = inside & inwin
        idx_up = np.nonzero(up)[0]
        if ok.any():
            Tok = T[idx_up[ok]]
            Nc = M.corner_normals(P, Tok, vm.get("N"))
            for key in np.unique(tiles[ok], axis=0):
                sel = np.all(tiles[ok] == key, axis=1)
                self.tiles.setdefault((int(key[0]), int(key[1])), []).append((C[ok][sel], Nc[sel], S[ok][sel]))
            self.counts[f"{kind}_tris"] += int(ok.sum())
            a = float(area[idx_up[ok]].sum())
            self.area[f"{kind}_m2"] += a
            k = f"{cls}/{mat}"
            self.by_class[k] = round(self.by_class.get(k, 0.0) + a, 1)
        keep = np.ones(len(T), bool)
        keep[idx_up[ok]] = False
        return T[keep]

    def verify(self, lane_s):
        """Ground registration on the released kerb lines along the route (fail closed)."""
        s = np.asarray(lane_s, np.float64)
        cs = [(float(np.interp(si, s, self.lane[:, 0])), float(np.interp(si, s, self.lane[:, 1])))
              for si in np.arange(20.0, float(s[-1]), 60.0)]
        z = float(np.median(self.lane[:, 2]))
        if not self.reg_tris:
            raise OrthoError("no carriageway / photo-ground boundary in the release: alignment cannot be measured")
        r = register(self.rdmap, self.ortho, np.concatenate(self.reg_tris), np.concatenate(self.reg_labels), cs, z)
        self.registration = r
        self.log(f"ortho: measured photo offset {r.get('offset_m')} m (|d| {r.get('offset_abs_m')}, distinct "
                 f"{r.get('distinct')}, {r.get('n_windows')} windows) pass={r['pass']}")
        if not r["pass"]:
            raise OrthoError(f"photo registration failed: {json.dumps({k: v for k, v in r.items() if k != 'windows'})}")
        return r

    def px_for(self, tx, ty):
        x0, y0, w = window_of(tx, ty, self.tile_m)
        q = np.clip(self.lane[:, :2], [x0, y0], [x0 + w, y0 + w])
        d = float(np.min(np.linalg.norm(q - self.lane[:, :2], axis=1)))
        return PX_NEAR if d <= NEAR_M else PX_FAR

    def parts(self):
        """Yield (tx, ty, Pc (m,3,3), Nc (m,3,3), UVc (m,3,2)) per level tile, sorted."""
        for (tx, ty) in sorted(self.tiles):
            x0, y0, w = window_of(tx, ty, self.tile_m)
            ps = self.tiles[(tx, ty)]
            Pc = np.concatenate([p[0] for p in ps])
            Nc = np.concatenate([p[1] for p in ps])
            S = np.concatenate([p[2] for p in ps])
            yield tx, ty, Pc, Nc, np.stack([(S[:, :, 0] - x0) / w, (S[:, :, 1] - y0) / w], axis=2)

    def texture(self, tx, ty):
        """(png bytes, px, covered fraction) of the tile's photo window."""
        x0, y0, w = window_of(tx, ty, self.tile_m)
        z = float(np.median(np.concatenate([p[0][:, :, 2].ravel() for p in self.tiles[(tx, ty)]])))
        n = self.px_for(tx, ty)
        px, cov = raster(self.rdmap, self.ortho, x0, y0, w, n, z)
        return encode_png(px), n, cov

    def report(self, textures):
        roofs = {k: v for k, v in sorted(self.roofs.items())}
        return {"attribution": self.ortho.attribution, "licence": self.ortho.licence, "crs": CRS,
                "gsd_m": self.ortho.gsd, "source_digest": self.ortho.digest, "local_to_rd": self.rdmap.record,
                "registration": self.registration, "counts": self.counts,
                "area_m2": {k: round(v, 1) for k, v in self.area.items()}, "area_by_class_m2": self.by_class,
                "surfaces": {"ground": sorted(f"{c}/{m}" for c, m in PHOTO_GROUND) if self.ground else [],
                             "roof_classes": sorted(PHOTO_ROOF_CLASSES), "up_faces_only_nz_min": self.roof_nz},
                "roofs": roofs, "textures": textures,
                "texture_gpu_bytes_estimate": sum(texture_bytes_estimate(t["px"]) for t in textures.values()),
                "window": {"margin_m": MARGIN_M, "px_near": PX_NEAR, "px_far": PX_FAR, "near_m": NEAR_M,
                           "format": "PNG (.color.png, sRGB)"}}

