"""DEMO-10 generated facade textures (DESIGN.md 15). INVENTED appearance, made here from fixed-seed noise; the only
outside pixels are the CC0 brick set (structure of the bricks, recoloured) when its manifest sha256 checks out.
No pixel from a city model, an aerial photo or a street photo is used.

One shared detail atlas (windows, doors, shopfronts, awnings, railings, trims) and a few tiling wall textures; every
building shares them (material count does not grow with the number of buildings). All sides are powers of two.
UV convention: Collada v up, so pixel row y maps to v = 1 - y / height.
"""
from __future__ import annotations

import numpy as np

ATLAS_PX = 2048
WALL_PX = 1024
SEED = 1010

# sRGB 0-255. Wall types: (kind, main colour, mortar colour or None, repeat metres (u, v))
# DEMO-12 palette fix: the DEMO-10 bricks had light grey mortar (about 21% of the texture) that washed them out at
# distance; mortar is now a darker, warmer tone of each brick, brick colours are slightly richer, and the table has
# more warm entries (orange, red-brown, purple-brown, yellow brick; ochre, sand, warm-grey render; light concrete).
# The same table is the palette observed wall colours snap to (nearest in CIELAB within the material class).
WALL_TYPES = {
    "brick_red": ("brick", (150, 62, 42), (150, 132, 116), (1.25, 1.25)),
    "brick_brown": ("brick", (108, 58, 40), (126, 110, 96), (1.25, 1.25)),
    "brick_dark": ("brick", (66, 46, 40), (92, 86, 80), (1.25, 1.25)),
    "brick_tan": ("brick", (184, 144, 98), (184, 170, 148), (1.25, 1.25)),
    "brick_grey": ("brick", (122, 118, 112), (150, 146, 140), (1.25, 1.25)),
    "brick_orange": ("brick", (170, 86, 50), (160, 140, 120), (1.25, 1.25)),
    "brick_redbrown": ("brick", (124, 54, 40), (134, 116, 102), (1.25, 1.25)),
    "brick_purple": ("brick", (92, 54, 54), (116, 106, 102), (1.25, 1.25)),
    "brick_yellow": ("brick", (198, 164, 104), (196, 184, 160), (1.25, 1.25)),
    "render_white": ("render", (226, 222, 212), None, (2.0, 2.0)),
    "render_cream": ("render", (216, 198, 160), None, (2.0, 2.0)),
    "render_ochre": ("render", (204, 172, 120), None, (2.0, 2.0)),
    "render_sand": ("render", (200, 188, 164), None, (2.0, 2.0)),
    "render_grey": ("render", (178, 174, 166), None, (2.0, 2.0)),
    "concrete": ("concrete", (158, 156, 150), None, (3.0, 3.0)),
    "concrete_light": ("concrete", (192, 188, 178), None, (3.0, 3.0)),
    "glass_curtain": ("glass", (64, 78, 90), None, (1.5, 3.0)),
    # DEMO-19: observed-only entries (never in a family table; reached only through an observed wall colour), for
    # walls read from street photos that no entry above comes near: charcoal-grey brick and blue-grey render/panels
    "brick_charcoal": ("brick", (66, 66, 66), (104, 104, 104), (1.25, 1.25)),
    "render_blue": ("render", (104, 124, 150), None, (2.0, 2.0)),
    # DEMO-20: observed-only black stone / panel cladding (podiums read from street photos)
    "concrete_black": ("concrete", (44, 44, 46), None, (3.0, 3.0)),
}
OBSERVED_ONLY = ("glass_curtain", "brick_charcoal", "render_blue", "concrete_black")   # not drawn unobserved
# FAC-FP (DESIGN.md 15.6): wall colours reached only through a style set that lists them (its "walls" / "pool"), so
# the palette that observed colours snap to under the older style sets does not change. Painted brick keeps the brick
# structure; its "mortar" is a slightly darker tone of the paint.
STYLE_WALL_TYPES = {
    "brick_salmon": ("brick", (172, 98, 72), (176, 152, 134), (1.25, 1.25)),
    "brick_painted_white": ("brick", (222, 218, 208), (196, 192, 184), (1.25, 1.25)),
    "brick_painted_cream": ("brick", (216, 196, 150), (190, 172, 132), (1.25, 1.25)),
    "brick_painted_yellow": ("brick", (210, 170, 88), (184, 148, 78), (1.25, 1.25)),
    "brick_painted_red": ("brick", (142, 46, 38), (122, 42, 36), (1.25, 1.25)),
    "brick_painted_blue": ("brick", (112, 138, 160), (96, 120, 140), (1.25, 1.25)),
    "brick_painted_green": ("brick", (128, 144, 112), (110, 124, 96), (1.25, 1.25)),
    "brick_painted_grey": ("brick", (152, 154, 152), (132, 134, 132), (1.25, 1.25)),
}
# FELLS-4 (DESIGN.md 15.7): painted masonry in colours no entry above comes near (coral and vermilion fronts, teal,
# turquoise, pink, sky blue, mustard). Reached ONLY through an observed wall of material "painted" with an rgb, which
# snaps among PAINTED (the style painted entries plus these); never in a family table, a style pool or the brick
# class, so every older observation snaps as before. Colours are ESTIMATE palette points (sRGB albedo guesses).
OBSERVED_PAINT = {
    "brick_painted_vermilion": ("brick", (200, 82, 58), (176, 70, 50), (1.25, 1.25)),
    "brick_painted_coral": ("brick", (214, 118, 96), (188, 102, 84), (1.25, 1.25)),
    "brick_painted_teal": ("brick", (62, 124, 122), (54, 108, 106), (1.25, 1.25)),
    "brick_painted_turquoise": ("brick", (92, 172, 170), (80, 150, 148), (1.25, 1.25)),
    "brick_painted_pink": ("brick", (218, 166, 164), (192, 146, 144), (1.25, 1.25)),
    "brick_painted_sky": ("brick", (150, 188, 210), (132, 166, 186), (1.25, 1.25)),
    "brick_painted_mustard": ("brick", (200, 156, 60), (176, 136, 52), (1.25, 1.25)),
}
ALL_WALLS = {**WALL_TYPES, **STYLE_WALL_TYPES, **OBSERVED_PAINT}
PAINTED = tuple(sorted(n for n in ALL_WALLS if n.startswith("brick_painted_")))      # the "painted" wall class
FRAMES = {"white": (236, 236, 230), "cream": (222, 210, 182), "dark_grey": (50, 52, 55), "brown": (88, 58, 40),
          "dark_green": (36, 60, 46), "alu": (170, 172, 174)}
LAYOUTS = ("casement", "single", "sash")
BARE_GLASS = ("sky", "net", "curtain", "blind", "dark", "sky2", "lit", "net2")
DOORS = ("wood", "green", "black", "white", "glass_alu", "redbrown")
SHOPS = 4
RAILS = ("glass", "bars", "sheet")
AWNINGS = ("stripe_green", "stripe_red", "black", "burgundy")
FASCIAS = ("black", "green", "blue", "burgundy")
SOLIDS = {"stone_light": (206, 202, 192), "stone_cream": (214, 200, 168), "stone_dark": (72, 72, 74),
          "slab": (170, 168, 162), "metal_dark": (58, 60, 63), "fascia_dark": (34, 34, 37), "soffit": (188, 186, 180),
          "glass_rail": (150, 172, 182), **{"frame_" + k: v for k, v in FRAMES.items()}}
# FAC-FP: further flat cells (red sandstone, brick lintels, door-yard paints). They sit after every older cell and are
# painted only when a layout uses one, so the atlas of a build that uses none is unchanged.
EXTRA_SOLIDS = {"sandstone_red": (146, 84, 66), "brick_lintel": (126, 50, 36), "paint_black": (30, 30, 32),
                "paint_red": (124, 34, 30), "paint_blue": (38, 62, 102)}
EXTRA_CELLS = tuple("solid_" + s for s in EXTRA_SOLIDS)
# FELLS-4: trim paints for painted wooden shopfronts, frames and cornices, and a green marble kick plate. A second
# tier after every older cell, painted only when a layout uses one of them (an older build's atlas is unchanged).
EXTRA2_SOLIDS = {"paint_royal_blue": (22, 82, 168), "paint_sky_blue": (118, 196, 222), "paint_teal": (34, 104, 104),
                 "paint_yellow": (222, 184, 46), "paint_cream": (226, 214, 180), "stone_green": (98, 118, 98)}
EXTRA2_CELLS = tuple("solid_" + s for s in EXTRA2_SOLIDS)
ROUGH = {"glass": 30, "frame": 140, "stone": 215, "metal": 110, "fabric": 230, "door": 150, "wall": 220}


def _layout():
    """name -> (x0, y0, x1, y1) pixel cell; fixed shelf layout (deterministic)."""
    cells, x, y, row_h = {}, 0, 0, 0

    def put(name, w, h):
        nonlocal x, y, row_h
        if x + w > ATLAS_PX:
            x, y, row_h = 0, y + row_h, 0
        cells[name] = (x, y, x + w, y + h)
        x += w
        row_h = max(row_h, h)

    for f in FRAMES:
        for lay in LAYOUTS:
            for k in range(2):
                put(f"glass_{f}_{lay}_{k}", 128, 256)
    for g in BARE_GLASS:
        put(f"bare_{g}", 128, 256)
    for d in DOORS:
        put(f"door_{d}", 128, 256)
    x, y, row_h = 0, y + row_h, 0
    for k in range(SHOPS):
        put(f"shop_{k}", 256, 256)
    for r in RAILS:
        put(f"rail_{r}", 128, 128)
    for a in AWNINGS:
        put(f"awning_{a}", 128, 128)
    x, y, row_h = 0, y + row_h, 0
    for f in FASCIAS:
        put(f"fascia_{f}", 256, 64)
    x, y, row_h = 0, y + row_h, 0
    for s in SOLIDS:
        put(f"solid_{s}", 32, 32)
    for s in EXTRA_SOLIDS:
        put(f"solid_{s}", 32, 32)
    for s in EXTRA2_SOLIDS:
        put(f"solid_{s}", 32, 32)
    assert y + row_h <= ATLAS_PX
    return cells


CELLS = _layout()


def cell_uv(name: str, inset_px: float = 3.0):
    """(s0, t0, s1, t1) of a cell, inset against bleeding. Solid cells collapse to their centre."""
    x0, y0, x1, y1 = CELLS[name]
    if name.startswith("solid_"):
        inset_px = 15.0
    W = float(ATLAS_PX)
    return ((x0 + inset_px) / W, 1.0 - (y1 - inset_px) / W, (x1 - inset_px) / W, 1.0 - (y0 + inset_px) / W)


# ---- noise ----------------------------------------------------------------------------------------------------------
def periodic_noise(rng, h, w, sy, sx):
    """Gaussian-filtered white noise that tiles exactly (FFT), unit std. sy, sx: filter widths in pixels."""
    n = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2 * (np.pi ** 2) * ((fy * sy) ** 2 + (fx * sx) ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(n) * g))
    return out / max(out.std(), 1e-9)


def _blank(h, w, c):
    return np.broadcast_to(np.asarray(c, np.float64), (h, w, 3)).copy()


def _rect(img, y0, y1, x0, x1, c, a=1.0):
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + np.asarray(c, np.float64) * a


# ---- painters ---------------------------------------------------------------------------------------------------------
def paint_glass(h, w, kind, rng):
    y = np.linspace(0.0, 1.0, h)[:, None]
    x = np.linspace(0.0, 1.0, w)[None, :]
    top, low = np.array([168, 182, 196.0]), np.array([46, 54, 64.0])
    if kind == "sky2":
        top, low = np.array([150, 160, 168.0]), np.array([60, 64, 70.0])
    t = np.clip(y * 1.25, 0, 1) ** 0.8
    img = top * (1 - t[..., None]) + low * t[..., None]
    streak = 22.0 * np.exp(-((x - 0.55 * y - 0.25) / 0.09) ** 2)
    img = img + streak[..., None]
    img = img * (1 + 0.03 * periodic_noise(rng, h, w, 8, 8))[..., None]
    if kind == "dark":
        img = img * 0.5
    elif kind in ("net", "net2"):
        y0 = int(h * (0.42 if kind == "net" else 0.0))
        pleat = 0.9 + 0.1 * np.sin(np.linspace(0, 40 * np.pi, w))[None, :]
        net = np.array([214, 212, 204.0]) * pleat[..., None]
        img[y0:] = img[y0:] * 0.25 + net * 0.75 * np.ones((h - y0, 1, 1))
    elif kind == "curtain":
        col = np.array([[196, 176, 140.0], [150, 60, 52.0], [70, 86, 120.0]])[rng.integers(3)]
        fold = 0.85 + 0.15 * np.sin(np.linspace(0, 10 * np.pi, w // 5))[None, :, None]
        cw = w // 5
        img[:, :cw] = col * fold
        img[:, w - cw:] = col * fold[:, ::-1]
    elif kind == "blind":
        y1 = int(h * 0.38)
        slat = 0.92 + 0.08 * (np.arange(y1) % 6 < 1)[:, None, None]
        img[:y1] = np.array([228, 226, 218.0]) * slat
    elif kind == "lit":
        warm = np.array([208, 176, 120.0])
        a = np.clip((y - 0.35) * 1.6, 0, 0.6)
        img = img * (1 - a[..., None]) + warm * a[..., None]
    return img


def paint_frame(img, colour, layout):
    h, w, _ = img.shape
    c = np.asarray(colour, np.float64)
    shade = c * 0.75
    tb = 8
    _rect(img, 0, tb, 0, w, c)
    _rect(img, h - tb - 2, h, 0, w, c)
    _rect(img, 0, h, 0, tb, c)
    _rect(img, 0, h, w - tb, w, c)
    _rect(img, tb, tb + 2, tb, w - tb, shade)                  # shadow under the head
    if layout == "casement":
        _rect(img, 0, h, w // 2 - 3, w // 2 + 3, c)
        _rect(img, int(h * 0.30) - 3, int(h * 0.30) + 3, 0, w, c)
    elif layout == "single":
        _rect(img, int(h * 0.26) - 3, int(h * 0.26) + 3, 0, w, c)
    else:                                                        # sash: meeting rail + glazing bars in the top sash
        _rect(img, h // 2 - 4, h // 2 + 4, 0, w, c)
        _rect(img, 0, h // 2, w // 2 - 2, w // 2 + 2, c)
    return img


def paint_door(h, w, kind, rng):
    if kind == "glass_alu":
        img = paint_glass(h, w, "lit", rng)
        paint_frame(img, FRAMES["alu"], "single")
        _rect(img, int(h * 0.5) - 3, int(h * 0.5) + 3, 12, w - 12, (200, 200, 202))
        return img
    col = {"wood": (112, 72, 42), "green": (36, 66, 50), "black": (32, 32, 34), "white": (226, 226, 220),
           "redbrown": (96, 42, 34)}[kind]
    img = _blank(h, w, col)
    img = img * (1 + 0.05 * periodic_noise(rng, h, w, 1, 12))[..., None]
    dark, light = np.asarray(col) * 0.6, np.minimum(np.asarray(col) * 1.25 + 10, 255)
    _rect(img, 0, 6, 0, w, dark)
    _rect(img, 0, h, 0, 6, dark)
    _rect(img, 0, h, w - 6, w, dark)
    g0, g1 = int(h * 0.06), int(h * 0.36)                       # glass panel
    img[g0:g1, 18:w - 18] = paint_glass(g1 - g0, w - 36, "dark", rng)
    for y0, y1 in ((int(h * 0.42), int(h * 0.66)), (int(h * 0.72), int(h * 0.93))):
        _rect(img, y0, y0 + 2, 18, w - 18, dark)
        _rect(img, y0, y1, 18, 20, dark)
        _rect(img, y1 - 2, y1, 18, w - 18, light)
        _rect(img, y0, y1, w - 20, w - 18, light)
    _rect(img, int(h * 0.52), int(h * 0.55), w - 30, w - 22, (200, 190, 150))       # handle
    return img


def paint_shop(h, w, k, rng):
    img = paint_glass(h, w, "sky", rng)
    interior = np.array([[150, 128, 100.0], [128, 126, 120.0], [122, 106, 88.0], [98, 106, 112.0]])[k]
    # a dim room seen through glass (DEMO-32): darker than the street, no saturated shapes that read as repeated dots
    y0, floor = int(h * 0.16), int(h * 0.76)
    depth = np.linspace(0.75, 0.45, floor - y0)[:, None, None]
    img[y0:floor] = img[y0:floor] * 0.28 + interior * depth * 0.72
    img[floor:] = img[floor:] * 0.28 + interior * np.linspace(0.55, 0.8, h - floor)[:, None, None] * 0.72
    for x0 in range(30, w - 40, 62):                            # ceiling lamps
        _rect(img, y0 + 8, y0 + 12, x0, x0 + 22, (236, 222, 186), 0.7)
    x = 14
    while x < w - 40:                                           # display units and counters, muted
        wd, ht = int(rng.integers(26, 62)), int(rng.integers(int(h * 0.14), int(h * 0.36)))
        c = interior * rng.uniform(0.3, 0.75) + rng.integers(-10, 11, 3)
        x1 = min(x + wd, w - 14)
        _rect(img, floor - ht, floor + 6, x, x1, c, 0.85)
        _rect(img, floor - ht, floor - ht + 3, x, x1, c * 1.5, 0.6)
        x = x1 + int(rng.integers(6, 34))
    frame = (FRAMES["dark_grey"], FRAMES["alu"], (24, 24, 26), FRAMES["dark_green"])[k]
    _rect(img, 0, 6, 0, w, frame)
    _rect(img, 0, h, 0, 6, frame)
    _rect(img, 0, h, w - 6, w, frame)
    _rect(img, h - int(h * 0.1), h, 0, w, np.asarray(frame) * 0.8)                   # kick panel
    if k % 2:
        _rect(img, 0, h, w // 3 - 2, w // 3 + 2, frame)
    return img


def paint_awning(h, w, kind, rng):
    x = np.arange(w)
    if kind.startswith("stripe"):
        a, b = ((34, 76, 52), (226, 220, 200)) if kind == "stripe_green" else ((150, 40, 38), (230, 224, 206))
        m = ((x // 16) % 2 == 0)[None, :, None]
        img = np.where(m, np.asarray(a, np.float64), np.asarray(b, np.float64)) * np.ones((h, 1, 1))
    else:
        img = _blank(h, w, (26, 26, 28) if kind == "black" else (92, 30, 36))
    fold = 0.9 + 0.1 * np.cos(np.linspace(0, 8 * np.pi, w))[None, :, None]
    return img * fold * (1 + 0.03 * periodic_noise(rng, h, w, 2, 2))[..., None]


def paint_rail(h, w, kind, rng):
    if kind == "glass":
        img = paint_glass(h, w, "sky2", rng) * 0.55 + np.array([150, 172, 182.0]) * 0.45
    elif kind == "bars":                                         # light metal railing seen against the wall
        img = _blank(h, w, (150, 146, 138))
        img[:, (np.arange(w) % 12) < 2] = (205, 206, 204)
    else:
        img = _blank(h, w, (120, 122, 124))
        yy, xx = np.mgrid[0:h, 0:w]
        img[((yy % 6) < 2) & ((xx % 6) < 2)] = (70, 72, 74)
    edge = (210, 210, 208) if kind == "bars" else (48, 50, 52)
    _rect(img, 0, 10, 0, w, edge)
    _rect(img, h - 6, h, 0, w, edge)
    return img


def paint_fascia(h, w, kind, rng):
    col = {"black": (30, 30, 32), "green": (30, 62, 46), "blue": (34, 46, 80), "burgundy": (86, 30, 36)}[kind]
    img = _blank(h, w, col) * (1 + 0.03 * periodic_noise(rng, h, w, 2, 6))[..., None]
    _rect(img, 0, 4, 0, w, np.asarray(col) * 0.6)
    _rect(img, h - 4, h, 0, w, np.asarray(col) * 0.6)
    return img


def detail_atlas(extra: bool = False, extra2: bool = False):
    """-> (rgb uint8 (N, N, 3), roughness uint8 (N, N)). Deterministic (fixed seed). extra / extra2: paint the
    FAC-FP / FELLS-4 cells (left black otherwise, so the atlas of a build that uses none of them is unchanged)."""
    rng = np.random.default_rng(SEED)
    img = np.zeros((ATLAS_PX, ATLAS_PX, 3))
    rough = np.full((ATLAS_PX, ATLAS_PX), ROUGH["stone"], np.uint8)
    for name, (x0, y0, x1, y1) in CELLS.items():
        if name in EXTRA_CELLS or name in EXTRA2_CELLS:
            if extra if name in EXTRA_CELLS else extra2:
                img[y0:y1, x0:x1] = {**EXTRA_SOLIDS, **EXTRA2_SOLIDS}[name[6:]]
                rough[y0:y1, x0:x1] = ROUGH["frame"] if name.startswith("solid_paint") else ROUGH["stone"]
            continue
        h, w = y1 - y0, x1 - x0
        kind = ROUGH["stone"]
        if name.startswith("glass_"):
            parts = name.split("_")
            k = int(parts[-1])
            lay = parts[-2]
            f = "_".join(parts[1:-2])
            px = paint_frame(paint_glass(h, w, ("sky", "net")[k] if lay != "sash" else ("sky2", "blind")[k], rng),
                             FRAMES[f], lay)
            kind = ROUGH["glass"]
        elif name.startswith("bare_"):
            px, kind = paint_glass(h, w, name[5:], rng), ROUGH["glass"]
        elif name.startswith("door_"):
            px, kind = paint_door(h, w, name[5:], rng), ROUGH["door"]
        elif name.startswith("shop_"):
            px, kind = paint_shop(h, w, int(name[5:]), rng), ROUGH["glass"]
        elif name.startswith("awning_"):
            px, kind = paint_awning(h, w, name[7:], rng), ROUGH["fabric"]
        elif name.startswith("rail_"):
            px, kind = paint_rail(h, w, name[5:], rng), ROUGH["metal"]
        elif name.startswith("fascia_"):
            px, kind = paint_fascia(h, w, name[7:], rng), ROUGH["metal"]
        else:
            s = name[6:]
            px = _blank(h, w, SOLIDS[s])
            kind = ROUGH["frame"] if s.startswith("frame_") else ROUGH["metal"] if s.startswith(("metal", "glass")) \
                else ROUGH["stone"]
        img[y0:y1, x0:x1] = px
        rough[y0:y1, x0:x1] = kind
    return np.clip(np.round(img), 0, 255).astype(np.uint8), rough


# ---- tiling wall textures ---------------------------------------------------------------------------------------------
def wall_texture(name: str, brick_rgb=None):
    """-> rgb uint8 (WALL_PX, WALL_PX, 3), tiling. brick_rgb: the CC0 brick colour map as a float array (any square
    size) or None (procedural running bond)."""
    kind, col, mortar, _ = ALL_WALLS[name]
    rng = np.random.default_rng(SEED + sum(map(ord, name)))
    n = WALL_PX
    col = np.asarray(col, np.float64)
    if kind == "brick":
        if brick_rgb is not None:
            src = _resize(brick_rgb, n)
        else:
            src = _procedural_brick(n)
        mx, mn = src.max(axis=2), src.min(axis=2)
        sat = (mx - mn) / np.maximum(mx, 1.0)
        m = np.clip((sat - 0.12) / 0.12, 0.0, 1.0)[..., None]   # 1 = brick, 0 = mortar
        lum = src.mean(axis=2)
        bl = np.median(lum[m[..., 0] > 0.9]) if (m > 0.9).any() else lum.mean()
        ml = np.median(lum[m[..., 0] < 0.1]) if (m < 0.1).any() else lum.mean()
        mott = 1 + 0.08 * periodic_noise(rng, n, n, 6, 14)
        brick = col * np.clip(lum / bl, 0.6, 1.5)[..., None] * mott[..., None]
        mort = np.asarray(mortar, np.float64) * np.clip(lum / ml, 0.7, 1.2)[..., None]
        out = brick * m + mort * (1 - m)
    elif kind == "glass":                                         # curtain wall: dark glass panes, light mullions
        base = 1 + 0.06 * periodic_noise(rng, n, n, 30, 30)
        sky = np.linspace(1.25, 0.85, n)[:, None]                 # reflection brighter at the top of each pane
        out = col * (base * sky)[..., None]
        bar = max(6, n // 64)
        out[:bar] = (150, 154, 156)
        out[:, :bar] = (150, 154, 156)
    else:
        a = 0.035 if kind == "render" else 0.05
        base = 1 + a * periodic_noise(rng, n, n, 40, 40) + 0.025 * periodic_noise(rng, n, n, 1.2, 1.2)
        streak = 0.012 * periodic_noise(rng, n, n, 40, 12)        # faint weathering; stronger read as stretching
        out = col * (base - np.abs(streak))[..., None]
        if kind == "concrete":                                    # panel joint at the repeat edge
            out[:6] *= 0.7
            out[:, :6] *= 0.7
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def _resize(a, n):
    from PIL import Image
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return np.asarray(im.resize((n, n), Image.LANCZOS), np.float64)


def _procedural_brick(n):
    """Running bond: 16 courses per tile, 4 bricks per course; brick (150, 70, 50) with mortar (170, 168, 160)."""
    rng = np.random.default_rng(SEED)
    img = np.empty((n, n, 3))
    ch, bw = n // 16, n // 4
    yy, xx = np.mgrid[0:n, 0:n]
    course = yy // ch
    shift = (course % 2) * (bw // 2)
    brick_id = course * 8 + ((xx + shift) // bw) % 4
    tint = 1 + 0.08 * rng.standard_normal(16 * 8)[brick_id]
    img[:] = np.array([150, 70, 50.0]) * tint[..., None]
    mort = ((yy % ch) < max(2, ch // 6)) | (((xx + shift) % bw) < max(2, ch // 6))
    img[mort] = (170, 168, 160)
    return img
