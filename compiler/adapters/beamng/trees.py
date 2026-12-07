"""Procedural street-tree appearance for the BeamNG package (DEMO-7, opt-in `--trees`; DESIGN.md section 13).

INVENTED DETAIL: everything here except position, yaw, height, crown radii and crown shape class (all read from the
released instance + its released asset) is made up: trunk taper, branches, leaf cards and the leaf texture. Collision
is never touched (tree collision is the released `feature-proxy` in collision.o3col, invariant I1).

One tree = tapered 8-sided trunk + a few 4-sided branches (bark set, cylindrical UVs) + alpha-tested leaf cards
(quads with an RGBA leaf-cluster atlas). Each card is emitted twice (both windings, same outward "crown" normals), so
the package does not depend on a doubleSided flag or on how the engine lights back faces (HYPOTHESES avoided).
Per-tree randomness comes from sha256(feature_id) only: same release -> byte-identical package.
"""
from __future__ import annotations

import hashlib

import numpy as np

STYLE_VERSION = "o3e-trees@1"
LEAF_MATERIAL = "o3e_v_tree_leaves"
ATLAS_PX = 2048                     # 2 x 2 cells of 1024 px (power of two)
CELL = {"broad_a": (0, 0), "broad_b": (0, 1), "inner": (1, 0), "needle": (1, 1)}     # (row from top, column)
ALPHA_REF = 110                     # 0..255 (HYPOTHESIS: BeamNG Material alphaRef scale is 0..255 like Torque3D)
BARK_REPEAT_M = 1.2
UV_INSET = 4.0 / ATLAS_PX
LEAVES_PER_CELL = 680
CARD_COVER = 3.2                    # leaf-card area / crown surface area
INNER_SHARE = 0.25                  # share of cards filling the crown interior (darker "inner" cell)
LEAF_TINT = (0.80, 0.88, 0.74)      # darkens/desaturates the scanned leaf (crowns read darker than one sunlit leaf)
CROWN_TOP_SLACK = 0.15             # a card may reach this fraction of its size above the released crown top

# per crown class: branch count, branch elevation range (deg), card size factor, card count factor, card min/max
STYLE = {
    "round": dict(branches=6, elev=(28, 58), size=0.7, dens=1.0, nmin=20, nmax=90, up_bias=0.25),
    "columnar": dict(branches=7, elev=(58, 78), size=0.9, dens=1.5, nmin=24, nmax=100, up_bias=0.15),
    "spreading": dict(branches=7, elev=(14, 36), size=0.6, dens=1.0, nmin=20, nmax=100, up_bias=0.45),
    "conifer": dict(branches=8, elev=(-15, 10), size=0.6, dens=1.0, nmin=18, nmax=80, up_bias=0.2),
}


def crown_class(asset_name: str) -> str:
    n = (asset_name or "").lower()
    for k in ("columnar", "spreading", "conifer"):
        if k in n:
            return k
    return "round"


def seed_of(feature_id: str) -> int:
    return int.from_bytes(hashlib.sha256(("o3e-demo7-tree:" + feature_id).encode()).digest()[:8], "little")


def released_dims(parts, scale):
    """From the released asset parts [(material, P asset-local ENU, T, N)] and the instance scale (sx, sy, sz):
    dict(trunk_r, trunk_top, trunk_bottom, crown_z0, crown_z1, crown_rx, crown_ry). Crown = foliage part bounds,
    trunk = bark part bounds; scaled per axis exactly like the released instance mesh."""
    s = np.asarray(scale, np.float64)
    out = {}
    for mat, P, _, _ in parts:
        Q = P * s
        lo, hi = Q.min(axis=0), Q.max(axis=0)
        if mat.endswith("foliage"):
            out.update(crown_z0=lo[2], crown_z1=hi[2], crown_rx=(hi[0] - lo[0]) / 2, crown_ry=(hi[1] - lo[1]) / 2,
                       crown_cx=(hi[0] + lo[0]) / 2, crown_cy=(hi[1] + lo[1]) / 2)
        elif mat.endswith("bark"):
            out.update(trunk_r=max((hi[0] - lo[0]), (hi[1] - lo[1])) / 2, trunk_top=hi[2], trunk_bottom=lo[2])
    if "crown_z0" not in out or "trunk_r" not in out:
        return None
    return out


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _tube(a, b, r0, r1, sides, u_turns_m):
    """Tapered open tube a -> b. -> (P (k,3), T, N, UV) with a duplicated seam column (UVs continuous)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = _unit(b - a)
    ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = _unit(np.cross(ax, ref))
    e2 = np.cross(ax, e1)
    ang = np.linspace(0.0, 2 * np.pi, sides + 1)
    ring = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2            # (sides+1, 3)
    P = np.concatenate([a + r0 * ring, b + r1 * ring])
    N = np.concatenate([ring, ring])
    length = float(np.linalg.norm(b - a))
    u = ang / (2 * np.pi) * (2 * np.pi * max(r0, 0.05)) / u_turns_m
    UV = np.concatenate([np.stack([u, np.zeros_like(u)], 1), np.stack([u, np.full_like(u, length / u_turns_m)], 1)])
    n = sides + 1
    k = np.arange(sides)
    T = np.concatenate([np.stack([k, k + 1, n + k + 1], 1), np.stack([k, n + k + 1, n + k], 1)])
    return P, T, N, UV


class TreeMaker:
    """Builds per-tree meshes in the release frame. `uv_cell(name)` gives the atlas rectangle of a card kind."""

    def __init__(self):
        self.stats = {"trees": 0, "by_class": {}, "leaf_tris": 0, "wood_tris": 0, "cards": 0, "max_tris": 0,
                      "skipped_no_dims": 0}

    @staticmethod
    def uv_rect(cell):
        r, c = CELL[cell]
        u0, u1 = c / 2 + UV_INSET, (c + 1) / 2 - UV_INSET
        v0, v1 = 1 - (r + 1) / 2 + UV_INSET, 1 - r / 2 - UV_INSET          # Collada v up; image row 0 = top
        return u0, u1, v0, v1

    def tree(self, feature_id, cls, dims, anchor, yaw_deg):
        """-> {"wood": (P, T, N, UV), "leaves": (P, T, N, UV)} in release ENU; None if the released dims are missing."""
        st = STYLE[cls]
        rng = np.random.default_rng(seed_of(feature_id))
        cx, cy = dims["crown_cx"], dims["crown_cy"]
        rh = max(0.5 * (dims["crown_rx"] + dims["crown_ry"]), 0.3)
        z0, z1 = dims["crown_z0"], dims["crown_z1"]
        rv = max((z1 - z0) / 2, 0.3)
        zc = (z0 + z1) / 2
        conifer = cls == "conifer"
        r0 = max(dims["trunk_r"], 0.05)
        zb = dims["trunk_bottom"]
        wood, leaves = [], []

        # ---- trunk: from the released trunk bottom into the crown, tapered -------------------------------------------
        t_top = z1 - 0.15 * (z1 - z0) if conifer else zc + 0.2 * rv
        t_top = max(t_top, dims["trunk_top"])
        lean = rng.normal(0, 0.012, 2) * (t_top - zb)
        top = np.array([cx + lean[0], cy + lean[1], t_top])
        wood.append(_tube([0.0, 0.0, zb], top, r0, 0.35 * r0, 8, BARK_REPEAT_M))

        # ---- branches ------------------------------------------------------------------------------------------------
        nb = st["branches"] if rh >= 1.0 else max(3, st["branches"] - 3)
        az0 = rng.uniform(0, 2 * np.pi)
        tips = []
        for i in range(nb):
            az = az0 + 2 * np.pi * i / nb + rng.uniform(-0.35, 0.35)
            el = np.radians(rng.uniform(*st["elev"]))
            if conifer:
                h = z0 + (i + 0.5) / nb * 0.8 * (z1 - z0)
                reach = rh * (1 - (h - z0) / (z1 - z0)) * 0.85
            else:
                h = rng.uniform(z0 + 0.1 * rv, zc + 0.1 * rv)
                reach = None
            f = (h - zb) / max(top[2] - zb, 1e-6)
            start = np.array([f * top[0], f * top[1], h])
            d = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])
            if reach is None:                        # stop at ~0.8 of the ellipsoid surface along d
                q = start - [cx, cy, zc]
                A = (d[0] ** 2 + d[1] ** 2) / rh ** 2 + d[2] ** 2 / rv ** 2
                B = 2 * ((q[0] * d[0] + q[1] * d[1]) / rh ** 2 + q[2] * d[2] / rv ** 2)
                C = (q[0] ** 2 + q[1] ** 2) / rh ** 2 + q[2] ** 2 / rv ** 2 - 1
                t = (-B + np.sqrt(max(B * B - 4 * A * C, 0.0))) / (2 * A)
                reach = 0.8 * max(t, 0.2)
            end = start + d * reach
            rb = max(0.45 * r0 * (1 - 0.5 * f), 0.025)
            wood.append(_tube(start, end, rb, max(0.3 * rb, 0.012), 4, BARK_REPEAT_M))
            tips.append((start, end))
            if rh >= 1.5 and not conifer:            # one fork per branch on larger trees
                m = start + 0.55 * (end - start)
                d2 = _unit(d + rng.normal(0, 0.5, 3) + [0, 0, 0.3])
                e2 = m + d2 * 0.45 * reach
                wood.append(_tube(m, e2, 0.6 * rb, max(0.2 * rb, 0.01), 4, BARK_REPEAT_M))
                tips.append((m, e2))

        # ---- leaf cards ------------------------------------------------------------------------------------------
        size = float(np.clip(st["size"] * rh, 0.7, 2.8))
        area = 4 * np.pi * (((rh * rh) ** 1.6 + 2 * (rh * rv) ** 1.6) / 3) ** (1 / 1.6)    # Knud Thomsen
        if conifer:
            area = np.pi * rh * np.hypot(rh, z1 - z0)
        n = int(np.clip(round(st["dens"] * CARD_COVER * area / (size * size)), st["nmin"], st["nmax"]))
        cards = self._cards(rng, n, size, cls, (cx, cy, zc), rh, rv, z0, z1, tips, st["up_bias"])
        leaves.extend(cards)

        th = np.radians(yaw_deg)
        c, s = np.cos(th), np.sin(th)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
        out = {}
        for key, parts in (("wood", wood), ("leaves", leaves)):
            P, T, N, UV, o = [], [], [], [], 0
            for p, t, nn, uv in parts:
                P.append(p)
                T.append(t + o)
                N.append(nn)
                UV.append(uv)
                o += len(p)
            out[key] = (np.concatenate(P) @ R.T + anchor, np.concatenate(T), _unit(np.concatenate(N) @ R.T),
                        np.concatenate(UV))
        nl, nw = len(out["leaves"][1]), len(out["wood"][1])
        self.stats["trees"] += 1
        self.stats["by_class"][cls] = self.stats["by_class"].get(cls, 0) + 1
        self.stats["leaf_tris"] += nl
        self.stats["wood_tris"] += nw
        self.stats["cards"] += n
        self.stats["max_tris"] = max(self.stats["max_tris"], nl + nw)
        return out

    def _cards(self, rng, n, size, cls, centre, rh, rv, z0, z1, tips, up_bias):
        cx, cy, zc = centre
        conifer = cls == "conifer"
        cards = []
        h = size / 2
        k = 0
        tries = 0
        while k < n and tries < 20 * n:
            tries += 1
            if conifer:
                zz = rng.uniform(z0 + 0.05 * (z1 - z0), z1 - 0.25 * size)
                rmax = rh * (z1 - zz) / (z1 - z0)
                rr = rmax * np.sqrt(rng.uniform(0.25, 1.0))
                a = rng.uniform(0, 2 * np.pi)
                p = np.array([cx + rr * np.cos(a), cy + rr * np.sin(a), zz])
                outward = _unit(np.array([np.cos(a), np.sin(a), 0.15]))
                frac = rr / max(rmax, 1e-6)
            elif k >= n - int(INNER_SHARE * n):                  # interior fill (no see-through crown core)
                g = _unit(rng.normal(size=3))
                frac = float(rng.uniform(0.15, 0.6))
                p = np.array([cx, cy, zc]) + g * [rh, rh, rv] * frac
                outward = _unit(g / [rh, rh, rv])
            elif k < len(tips) * 2 and rng.uniform() < 0.6:      # a card at each branch tip (structure reads)
                st_, en = tips[k % len(tips)]
                p = en + rng.normal(0, 0.12 * size, 3)
                g = (p - [cx, cy, zc]) / [rh, rh, rv]
                frac = float(np.linalg.norm(g))
                outward = _unit(g / [rh, rh, rv])
            else:
                g = _unit(rng.normal(size=3))
                frac = float(rng.uniform(0.55, 1.0) ** 0.6)
                p = np.array([cx, cy, zc]) + g * [rh, rh, rv] * frac
                outward = _unit(g / [rh, rh, rv])
            nrm = _unit(outward + rng.normal(0, 0.8, 3) + [0, 0, up_bias])
            v = outward - np.dot(outward, nrm) * nrm
            if np.linalg.norm(v) < 1e-3:
                v = np.cross(nrm, [1.0, 0.0, 0.0])
            v = _unit(v)
            ang = rng.uniform(-0.6, 0.6)
            v = np.cos(ang) * v + np.sin(ang) * np.cross(v, nrm)
            u = np.cross(v, nrm)                                  # u x v = nrm: corners below are CCW about nrm
            sz = h * rng.uniform(0.8, 1.15)
            corners = np.array([p - u * sz - v * sz, p + u * sz - v * sz, p + u * sz + v * sz, p - u * sz + v * sz])
            # keep the card inside the released crown height (+ a small ragged-edge slack at the top)
            if corners[:, 2].max() > z1 + CROWN_TOP_SLACK * size or corners[:, 2].min() < z0 - 0.35 * size:
                continue
            # twig base (texture bottom) sits towards the crown centre: v points outward
            cell = "needle" if conifer else (
                "inner" if frac < 0.62 else ("broad_a" if rng.uniform() < 0.5 else "broad_b"))
            u0, u1, v0, v1 = self.uv_rect(cell)
            if rng.uniform() < 0.5:
                u0, u1 = u1, u0                                   # mirrored copies
            UV = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
            g = (corners - [cx, cy, zc]) / [rh, rh, rv]
            N = _unit(_unit(g) + [0, 0, 0.25])                    # crown-volume normals (lit like a ball of leaves)
            P = np.concatenate([corners, corners])
            NN = np.concatenate([N, N])
            UV2 = np.concatenate([UV, UV])
            T = np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]])      # front (CCW about nrm) + back
            cards.append((P, T, NN, UV2))
            k += 1
        return cards


# ---- leaf atlas (procedural composition; leaf sprites from the CC0 foliage set when present) -------------------------
def _leaf_sprites(color_path, opacity_path, px=110):
    from PIL import Image
    if color_path is None or opacity_path is None:
        return _procedural_leaves(px)
    c = Image.open(color_path).convert("RGB")
    a = Image.open(opacity_path).convert("L")
    im = c.copy()
    im.putalpha(a)
    W, H = im.size
    out = []
    for r in range(3):                                   # LeafSet024: 3 x 3 leaves (LOCAL-MEASURED by eye, DEMO-7)
        for q in range(3):
            cell = im.crop((q * W // 3, r * H // 3, (q + 1) * W // 3, (r + 1) * H // 3))
            bb = cell.getchannel("A").point(lambda v: 255 if v > 127 else 0).getbbox()
            if not bb:
                continue
            leaf = cell.crop(bb)
            s = px / max(leaf.size)
            out.append(leaf.resize((max(2, round(leaf.size[0] * s)), max(2, round(leaf.size[1] * s))),
                                   Image.LANCZOS))
    return out or _procedural_leaves(px)


def _procedural_leaves(px):
    from PIL import Image, ImageDraw
    out = []
    for k in range(4):
        im = Image.new("RGBA", (px // 2 + 2, px), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        w = px // 2 - 2 - 6 * k
        t = np.linspace(0, np.pi, 24)
        pts =[(px // 4 + 1 + np.sin(a) * w / 2, px - 1 - (1 - np.cos(a)) / 2 * (px - 2)) for a in t] + \
              [(px // 4 + 1 - np.sin(a) * w / 2, px - 1 - (1 - np.cos(a)) / 2 * (px - 2)) for a in t[::-1]]
        d.polygon(pts, fill=(96 - 6 * k, 132 + 4 * k, 58, 255))
        d.line([(px // 4 + 1, px - 1), (px // 4 + 1, 4)], fill=(150, 170, 90, 255), width=2)
        out.append(im)
    return out


def _twigs(rng, n_side, needle=False):
    """Twig polylines in cell coordinates (0..1, y down). Main stem from the bottom centre upwards."""
    segs = []
    base = np.array([0.5 + rng.uniform(-0.04, 0.04), 1.0])
    tip = np.array([0.5 + rng.uniform(-0.08, 0.08), 0.12])
    jitter = np.concatenate([[0, 0]] + [rng.normal(0, 0.015, 2) for _ in range(5)]).reshape(6, 2)
    stem = np.linspace(base, tip, 6) + jitter
    segs.append((stem, 9.0))
    for i in range(n_side):
        f = 0.25 + 0.65 * i / max(n_side - 1, 1)
        o = stem[0] + (stem[-1] - stem[0]) * f
        side = -1 if i % 2 else 1
        ang = np.radians(rng.uniform(25, 60) if not needle else rng.uniform(50, 80))
        L = (0.42 - 0.25 * f) * rng.uniform(0.8, 1.1)
        e = o + L * np.array([side * np.sin(ang), -np.cos(ang)])
        mid = (o + e) / 2 + rng.normal(0, 0.015, 2)
        segs.append((np.array([o, mid, e]), 5.0))
        if not needle and L > 0.2:
            m2 = o + (e - o) * 0.5
            e2 = m2 + 0.15 * np.array([side * 0.2, -1.0]) + rng.normal(0, 0.02, 2)
            segs.append((np.array([m2, e2]), 3.0))
    return segs


def _compose_cell(rng, sprites, kind, px):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    needle = kind == "needle"
    segs = _twigs(rng, 9 if needle else 7, needle)
    for pts, w in segs:
        d.line([tuple(p * px) for p in pts], fill=(72, 56, 42, 255), width=max(2, int(w * px / 1024)), joint="curve")
    if needle:
        for pts, _ in segs:
            for a, b in zip(pts[:-1], pts[1:]):
                for t in np.linspace(0, 1, 26):
                    p = a + (b - a) * t
                    dirv = (b - a) / max(np.linalg.norm(b - a), 1e-9)
                    for side in (-1, 1):
                        ang = side * np.radians(rng.uniform(35, 70))
                        rot = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
                        q = p + (rot @ dirv) * rng.uniform(0.035, 0.06)
                        g = rng.uniform(0.75, 1.1)
                        d.line([tuple(p * px), tuple(q * px)], width=max(2, px // 300),
                               fill=(int(38 * g), int(72 * g), int(44 * g), 255))
        return im
    dark = kind == "inner"
    n_leaves = LEAVES_PER_CELL if not dark else int(0.7 * LEAVES_PER_CELL)
    base = np.array([0.5, 1.0])
    margin = 6
    k = 0
    while k < n_leaves:
        r = np.sqrt(rng.uniform()) ** 0.8                   # spray silhouette: round, ragged edge
        a_ = rng.uniform(0, 2 * np.pi)
        p = np.array([0.5, 0.48]) + r * np.array([0.44 * np.cos(a_), 0.46 * np.sin(a_)])
        if r > 0.8 and rng.uniform() < (r - 0.8) * 3.5:
            continue
        k += 1
        dirv = p - base
        sp = sprites[int(rng.integers(len(sprites)))]
        sc = rng.uniform(0.45, 0.75) * px / 1024
        ang = np.degrees(np.arctan2(-dirv[1], dirv[0])) - 90 + rng.uniform(-75, 75)
        leaf = sp.resize((max(2, int(sp.size[0] * sc)), max(2, int(sp.size[1] * sc))))
        leaf = leaf.rotate(ang, resample=Image.BICUBIC, expand=True)
        a = np.asarray(leaf, np.float64).copy()
        depth = k / n_leaves                              # later leaves lie on top: lighter (cheap self-shadow)
        g = (0.5 + 0.5 * depth) * rng.uniform(0.85, 1.08) * (0.6 if dark else 1.0)
        tint = np.array([1.0, 1.0, 1.0]) + rng.normal(0, 0.06, 3) * [1.0, 0.5, 1.0]
        a[:, :, :3] = np.clip(a[:, :, :3] * g * tint * ([0.78, 0.9, 1.0] if dark else LEAF_TINT), 0, 255)
        leaf = Image.fromarray(a.astype(np.uint8), "RGBA")
        x = int(np.clip(p[0] * px - leaf.size[0] / 2, margin, px - margin - leaf.size[0]))
        y = int(np.clip(p[1] * px - leaf.size[1] / 2, margin, px - margin - leaf.size[1]))
        im.alpha_composite(leaf, (x, y))
    return im


def _bleed(rgba):
    """Binary alpha (alpha test) + colour pushed into transparent texels (no dark fringes when the game filters or
    builds mips)."""
    a = np.asarray(rgba, np.float64)
    alpha = (a[:, :, 3] >= 128).astype(np.float64)
    rgb = a[:, :, :3] * alpha[:, :, None]
    acc_c = np.zeros_like(rgb)
    acc_w = np.zeros_like(alpha)
    def box(x, r):                                       # separable box blur, edge-clamped
        for ax in (0, 1):
            pad = [(0, 0), (0, 0)]
            pad[ax] = (r + 1, r)
            c = np.cumsum(np.pad(x, pad, mode="edge"), axis=ax)
            x = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1),
                                                                            axis=ax)) / (2 * r + 1)
        return x

    for r in (2, 8, 32):
        bl = lambda x: box(x, r)
        w = bl(alpha)
        c = np.stack([bl(rgb[:, :, i]) for i in range(3)], axis=2)
        take = (acc_w == 0) & (w > 1e-4)
        acc_c[take] = c[take] / w[take][:, None]
        acc_w[take] = 1
    fill = acc_c.sum(axis=(0, 1)) / max(acc_w.sum(), 1)
    acc_c[acc_w == 0] = fill
    out = np.where(alpha[:, :, None] > 0, a[:, :, :3], acc_c)
    return np.dstack([np.clip(out, 0, 255), alpha * 255]).astype(np.uint8)


def leaf_atlas(color_path=None, opacity_path=None, px=ATLAS_PX):
    """-> (RGBA uint8 (px, px, 4), source label). Deterministic (fixed seed)."""
    from PIL import Image
    rng = np.random.default_rng(7_000_007)
    cell = px // 2
    sprites = _leaf_sprites(color_path, opacity_path, px=int(110 * cell / 1024))
    atlas = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    for kind, (r, c) in sorted(CELL.items(), key=lambda kv: kv[1]):
        atlas.paste(_compose_cell(rng, sprites, kind if kind != "broad_b" else "broad", cell), (c * cell, r * cell))
    src = "CC0 leaf sprites (foliage set) composed procedurally" if color_path else "procedural leaves (no foliage set)"
    return _bleed(atlas), src


# ---- release -> per-material tree meshes ---------------------------------------------------------------------------
def tree_meshes(rel, maker=None, skip=frozenset()):
    """Yield (feature_id, {"wood": ..., "leaves": ...}) for every released tree instance whose asset has a foliage
    and a bark part (others are counted in maker.stats["skipped_no_dims"]; the caller keeps their released parts, so
    nothing silently disappears). Anchor, yaw, per-axis scale and the asset's crown/trunk bounds are the released
    values (scaled like Release.instance_meshes)."""
    maker = maker or TreeMaker()
    rows = rel.instances["rows"]
    if not rows:
        return
    assets = rel.asset_meshes()
    names = {a["asset_id"]: a.get("name", "") for a in rel.instances.get("assets", [])}
    anchors = rel.frame.ecef_q_to_local(np.array([r["anchor_q"] for r in rows], np.int64))
    for r, a in zip(rows, anchors):
        if r["class"] != "tree" or r["feature_id"] in skip:       # skip: drawn by another style (DEMO-9 pollards)
            continue
        parts = assets.get(r["asset_id"])          # unknown asset: left to Release.instance_meshes (fails closed)
        dims = released_dims(parts, np.array(r["scale_ppm"], np.float64) / 1e6) if parts else None
        if dims is None:
            maker.stats["skipped_no_dims"] += 1
            continue
        yield r["feature_id"], maker.tree(r["feature_id"], crown_class(names.get(r["asset_id"], "")), dims, a,
                                          r["yaw_mdeg"] / 1000.0)
