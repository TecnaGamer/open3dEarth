"""TEX-1 shared CC0 material library (opt-in `--material-library ROOT`; DESIGN_TEX1.md).

ONE owner of the rule that picks, per building and per wall palette entry the facade generator chose, a CC0
structure set and a tint, in evidence order: observed wall fact > ortho/lidar colour class (not available for walls)
> era/region prior with a deterministic per-building step from the building id. Also stone trim cells -> a stone set,
pre-war steep roofs -> slate. Geometry is never changed: only material names and UVs of generated facade triangles.
Without the flag nothing here runs (facade.py keeps its plain Out).

Images are never per-place: every texture is a manifest-checked CC0 set, recoloured.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from . import facade_tex as FT
from . import level as LV
from .facade import Out, nearest_wall

KIND = "o3e-material-library@1"
PREFIX = "o3e_v_lib_"
SETS = ("brick_old_red", "brick_red_clean", "brick_mixed", "render_plaster", "stone_ashlar", "roof_slate")
BRICKS = ("brick_old_red", "brick_red_clean", "brick_mixed")
PAINT_CONTRAST = 0.6                   # painted brick: the clean brick's light and shade ^ this (paint fills, ESTIMATE)
PX = 512                               # colour / data map edge (ESTIMATE adequate: ~2 mm per pixel at a 1.1 m repeat)
DEFAULT_RANGE = (4.0, 3.0)             # (sL, sb) CIELAB, ESTIMATE, used when fewer than MIN_N observed walls
RANGE_CLIP = (2.0, 8.0)
MIN_N = 20
MORTAR_SHARE = 0.18                    # DEDUCED: DEMO-12 says mortar is about 21 % of the brick texture
OLD_YEAR = 1940
STONE_CELLS = ("solid_stone_light", "solid_stone_cream", "solid_stone_dark", "solid_sandstone_red")
WALL_KEY = "o3e_v_gen_wall_"
ROOF_KEY = "o3e_v_gen_roof_tile"
ROOF_REPEAT = 2.9                      # facade.py rest-roof UV repeat
DETAIL_KEY = "o3e_v_gen_detail"
K = {-1: "m", 0: "0", 1: "p"}
# COLOR-2 (research/places/color1/DESIGN.md 4.3, handoffs/COLOR-2-prereg.md): opt-in brick tint bounds. ESTIMATE values.
K5 = {-2: "n", -1: "m", 0: "0", 1: "p", 2: "q"}      # prior value steps of the bounded variant (5 steps)
BOUND_STEP_L = 2.0                                    # L* per step of the bounded variant (ESTIMATE)
TINT_BOUNDS = {"brick": {"Lmin": 28.0, "Lmax": 62.0, "Cmax": 38.0},
               "painted": {"Lmin": 30.0, "Lmax": 100.0, "Cmax": 45.0}}


# ---- colour -----------------------------------------------------------------------------------------------------------
_M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_WP = np.array([0.95047, 1.0, 1.08883])


def lab(rgb):
    """sRGB 0-255 -> CIELAB (D65), same formula as facade._lab."""
    c = np.asarray(rgb, np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = (lin @ _M.T) / _WP
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def rgb_of(L):
    """CIELAB -> sRGB 0-255 (clipped)."""
    fy = (L[0] + 16) / 116
    f = np.array([fy + L[1] / 500, fy, fy - L[2] / 200])
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * _WP
    lin = np.clip(xyz @ np.linalg.inv(_M).T, 0, 1)
    c = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.clip(c * 255.0, 0, 255)


def check_bounds(b):
    """Fail closed on an invalid envelope (COLOR-2)."""
    for cls in ("brick", "painted"):
        e = (b or {}).get(cls)
        if not isinstance(e, dict) or set(e) != {"Lmin", "Lmax", "Cmax"}:
            raise ValueError(f"tint bounds: class {cls!r} needs exactly Lmin, Lmax, Cmax")
        if not all(isinstance(e[k], (int, float)) and np.isfinite(e[k]) for k in e):
            raise ValueError(f"tint bounds {cls}: values must be finite numbers")
        if not (0 <= e["Lmin"] < e["Lmax"] <= 100) or e["Cmax"] <= 0:
            raise ValueError(f"tint bounds {cls}: need 0 <= Lmin < Lmax <= 100 and Cmax > 0, got {e}")
    return b


def clamp_lab(l, env):
    """Clamp a CIELAB triple into an envelope: L* clipped, then (a*, b*) scaled down to Cmax keeping the hue."""
    L = float(np.clip(l[0], env["Lmin"], env["Lmax"]))
    a, b = float(l[1]), float(l[2])
    c = float(np.hypot(a, b))
    if c > env["Cmax"]:
        a, b = a * env["Cmax"] / c, b * env["Cmax"] / c
    return np.array([L, a, b])


def _h(fid: str) -> bytes:
    return hashlib.sha256(("o3e-tex1:" + fid).encode()).digest()


def _year(layout):
    v = ((layout or {}).get("observed") or {}).get("construction_year")
    return v.get("value") if isinstance(v, dict) and isinstance(v.get("value"), (int, float)) else None


def _family(info):
    f = (info or {}).get("family")
    return f.get("value") if isinstance(f, dict) else f


def _old(layout, info):
    y = _year(layout)
    if y is not None:
        return y < OLD_YEAR, f"observed construction year {int(y)}"
    fam = _family(info)
    return fam == "masonry_old", f"family {fam} (INFERRED)"


# ---- the rule ---------------------------------------------------------------------------------------------------------
class MaterialLibrary:
    def __init__(self, root, log=print, tint_bounds=None):
        self.root = Path(root)
        self.bounds = check_bounds(tint_bounds) if tint_bounds else None     # COLOR-2: None = the TEX-1 behaviour
        self.tex = LV.TextureSets(self.root)
        bad = [s for s in SETS if self.tex.get(s) is None]
        if bad or self.tex.problems:                     # fail closed: never a silent flat colour
            raise ValueError(f"--material-library {root}: sets missing or failing their check: {bad} "
                             f"{self.tex.problems[:5]}")
        self.log = log
        self.range, self.range_src = DEFAULT_RANGE, f"ESTIMATE default (fewer than {MIN_N} observed wall colours)"
        self.specs = {}                                   # material name -> spec
        self.choice = {}                                  # (fid, palette) -> (name or None, record)
        self.roofs = {}                                   # fid -> name or None
        self.buildings = {}                               # fid -> report record
        self.seed_of = {}                                 # WEB-3 (opt-in): fid -> stable seed key (facade.seed_keys)
        self._src = {}

    def attach(self, obs, pool=()):
        """Measure the tint range from the observed wall colours this build was given (DESIGN_TEX1.md 2)."""
        dl, db = [], []
        for fid in sorted(obs or {}):
            w = (obs[fid].get("wall") or {}).get("value") or {}
            if w.get("rgb") is None:
                continue
            p = nearest_wall(w["rgb"], w.get("material"), pool)
            d = lab(w["rgb"]) - lab(FT.ALL_WALLS[p][1])
            dl.append(abs(d[0]))
            db.append(abs(d[2]))
        if len(dl) >= MIN_N:
            lo, hi = RANGE_CLIP
            self.range = (round(float(np.clip(np.median(dl), lo, hi)), 2), round(float(np.clip(np.median(db), lo, hi)), 2))
            self.range_src = (f"LOCAL-MEASURED: median |dL|, |db| of {len(dl)} observed wall colours vs their palette "
                              f"entries (raw {np.median(dl):.2f}, {np.median(db):.2f}; clipped to {RANGE_CLIP})")
        self.pool = tuple(pool)

    def make_out(self):
        return LibOut(self)

    # structure set for one palette entry of one building
    def _structure(self, fid, palette, layout, info):
        kind = FT.ALL_WALLS[palette][0]
        h = _h(self.seed_of.get(fid, fid))
        if kind == "brick" and palette.startswith("brick_painted_"):
            return "brick_red_clean", "painted brick (palette class): clean brick relief under one paint colour"
        if kind == "render":
            return "render_plaster", "render (palette class)"
        if kind != "brick":
            return None, f"{kind}: unchanged"
        old, why = _old(layout, info)
        if old:
            return ("brick_red_clean" if h[0] % 3 == 0 else "brick_old_red"), f"pre-{OLD_YEAR} brick: {why}"
        if _family(info) == "modern":
            return "brick_mixed", f"modern brick: {why}"
        return "brick_red_clean", f"post-{OLD_YEAR} brick: {why}"

    def wall(self, fid, palette, layout, info):
        key = (fid, palette)
        if key in self.choice:
            return self.choice[key][0]
        s, why = self._structure(fid, palette, layout, info)
        if s is None:
            self.choice[key] = (None, None)
            return None
        sL, sb = self.range
        w = (((layout or {}).get("observed") or {}).get("wall") or {})
        v = w.get("value") or {}
        ev = None
        if v.get("rgb") is not None and palette == (layout or {}).get("wall_material"):
            d = lab(v["rgb"]) - lab(FT.ALL_WALLS[palette][1])
            kL, kb = (int(np.clip(np.round(d[0] / sL), -1, 1)), int(np.clip(np.round(d[2] / sb), -1, 1)))
            ev = f"OBSERVED wall colour ({w.get('licence_class')}), snapped to the tint grid"
        bounded = ev is None and self.bounds is not None and FT.ALL_WALLS[palette][0] == "brick"     # COLOR-2: priors only, observed walls never clamped
        if ev is None:
            kL, kb = (_h(self.seed_of.get(fid, fid))[1] % 5 - 2 if bounded else _h(self.seed_of.get(fid, fid))[1] % 3 - 1), 0
            ev = "PRIOR: palette entry + per-building value step from the building id (no ortho/lidar colour class " \
                 "for walls)"
        name = f"{PREFIX}wall_{palette}_{s}_{(K5 if bounded else K)[kL]}{K[kb]}" + ("c" if bounded else "")
        if name not in self.specs:
            kind, col, mortar, rep = FT.ALL_WALLS[palette]
            col = np.asarray(col, np.float64)
            painted = palette.startswith("brick_painted_")
            base = (1 - MORTAR_SHARE) * col + MORTAR_SHARE * np.asarray(mortar, np.float64) \
                if s in BRICKS and mortar is not None and not painted else col
            tl = lab(base) + np.array([(kL * BOUND_STEP_L) if bounded else kL * sL, 0.0, kb * sb])
            if bounded and kind == "brick":
                tl = clamp_lab(tl, self.bounds["painted" if painted else "brick"])
            t = rgb_of(tl)
            srep = self.tex.get(s)["repeat_m"]
            self.specs[name] = {"kind": "wall", "set": s, "target": [round(float(c), 1) for c in t],
                                "palette": palette, "uv_scale": (rep[0] / srep[0], rep[1] / srep[1]),
                                "mode": "paint" if painted else "gain" if s in BRICKS else "luma"}
        rec = {"palette": palette, "set": s, "set_rule": why, "tint": [kL, kb], "evidence": ev, "material": name}
        if bounded:
            rec["bounds"] = "COLOR-2 envelope applied (ESTIMATE)"
        self.choice[key] = (name, rec)
        self.buildings.setdefault(fid, {}).setdefault("walls", []).append(rec)
        return name

    def roof(self, fid, layout, info):
        if fid in self.roofs:
            return self.roofs[fid]
        old, why = _old(layout, info)
        name = f"{PREFIX}roof_slate" if old else None
        if name and name not in self.specs:
            srep = self.tex.get("roof_slate")["repeat_m"]
            self.specs[name] = {"kind": "roof", "set": "roof_slate", "target": None,
                                "uv_scale": (ROOF_REPEAT / srep[0], ROOF_REPEAT / srep[1]), "mode": None}
        self.roofs[fid] = name
        self.buildings.setdefault(fid, {})["roof"] = {"set": "roof_slate" if name else "unchanged",
                                                      "rule": f"pre-{OLD_YEAR} steep roof: {why}" if name else why}
        return name

    def stone(self, cell):
        name = f"{PREFIX}stone_{cell[len('solid_'):]}"
        if name not in self.specs:
            col = {**FT.SOLIDS, **FT.EXTRA_SOLIDS, **FT.EXTRA2_SOLIDS}[cell[len("solid_"):]]
            self.specs[name] = {"kind": "stone", "set": "stone_ashlar", "target": [float(c) for c in col],
                                "uv_scale": (1.0, 1.0), "mode": "luma", "cell": cell}
        return name

    # ---- materials and maps -----------------------------------------------------------------------------------------
    def owns(self, name):
        return name.startswith(PREFIX)

    def material_info(self, name):
        sp = self.specs[name]
        t = sp["target"] if sp["target"] is not None else self._mean(sp["set"])
        return {"colour": [round((c / 255.0) ** 2.2, 4) for c in t], "roughness": 1.0, "metallic": 0.0}

    def _colour(self, s):
        if s not in self._src:
            from PIL import Image
            im = Image.open(self.tex.get(s)["files"]["color"]).convert("RGB").resize((PX, PX), Image.LANCZOS)
            self._src[s] = np.asarray(im, np.float64)
        return self._src[s]

    def _mean(self, s):
        return [float(c) for c in self._colour(s).reshape(-1, 3).mean(axis=0)]

    def write_maps(self, name, out_dir, pkg_dir):
        from PIL import Image
        sp = self.specs[name]
        s = sp["set"]
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        src = self._colour(s)
        if sp["target"] is None:
            rgb = src
        elif sp["mode"] == "gain":                       # keep per-brick variation and mortar; move the mean
            rgb = src * (np.asarray(sp["target"]) / np.maximum(src.reshape(-1, 3).mean(axis=0), 1.0))
        else:                                            # one paint / stone colour, the set's own light and shade
            lum = src.mean(axis=2)
            if sp["mode"] == "paint":
                lum = lum.mean() * (lum / max(lum.mean(), 1.0)) ** PAINT_CONTRAST
            if "ao" in self.tex.get(s)["files"]:         # joints of a painted wall read in the colour too (the
                ao = Image.open(self.tex.get(s)["files"]["ao"]).convert("L").resize((PX, PX), Image.LANCZOS)
                lum = lum * (np.asarray(ao, np.float64) / 255.0)   # paint's colour map alone is flat)
            rgb = np.asarray(sp["target"])[None, None, :] * (lum / max(lum.mean(), 1.0))[..., None]
        cname = f"{name[len(PREFIX):]}_b.color.png"
        Image.fromarray(np.clip(np.round(rgb), 0, 255).astype(np.uint8), "RGB").save(out_dir / cname, format="PNG",
                                                                                      compress_level=6)
        maps = {"baseColorMap": f"{pkg_dir}/{cname}"}
        files = self.tex.get(s)["files"]
        for kind, field, suffix in (("normal", "normalMap", "_nm.normal.png"),
                                    ("roughness", "roughnessMap", "_r.data.png")):
            if kind not in files:
                continue
            p = out_dir / f"lib_{s}{suffix}"
            if not p.exists():
                im = Image.open(files[kind]).convert("RGB" if kind == "normal" else "L").resize((PX, PX),
                                                                                                Image.LANCZOS)
                if kind == "normal" and "OpenGL" in self.tex.normal_convention:
                    a = np.asarray(im).copy()
                    a[:, :, 1] = 255 - a[:, :, 1]
                    im = Image.fromarray(a)
                im.save(p, format="PNG", compress_level=6)
            maps[field] = f"{pkg_dir}/{p.name}"
        return maps

    def report(self):
        by_ev, by_set = {}, {}
        for fid, b in self.buildings.items():
            for w in b.get("walls", []):
                e = w["evidence"].split(":")[0].split(" (")[0]
                by_ev[e] = by_ev.get(e, 0) + 1
                by_set[w["set"]] = by_set.get(w["set"], 0) + 1
        roofs = sum(1 for v in self.roofs.values() if v)
        extra = {"tint_bounds": {"values": self.bounds, "step_L": BOUND_STEP_L, "label": "ESTIMATE (handoffs/COLOR-2-prereg.md); "
                                 "priors only, observed walls unclamped"}} if self.bounds else {}
        return {"kind": KIND, "root": self.root.name, "px": PX, **extra,
                "sets": {s: {"asset_id": self.tex.get(s)["asset_id"], "licence": self.tex.get(s)["licence"],
                             "source": self.tex.get(s)["source_page"], "repeat_m": list(self.tex.get(s)["repeat_m"])}
                         for s in SETS},
                "tint_range_lab": {"sL": self.range[0], "sb": self.range[1], "source": self.range_src},
                "evidence_order": "observed wall fact > ortho/lidar colour class (not available for walls) > "
                                  "era/region prior + per-building step from the building id",
                "materials": len(self.specs), "walls_by_evidence": dict(sorted(by_ev.items())),
                "walls_by_set": dict(sorted(by_set.items())), "slate_roof_buildings": roofs,
                "buildings": {k: self.buildings[k] for k in sorted(self.buildings)},
                "labels": "sets CC0 (PUBLISHED on each asset page); set choice by class and era: ESTIMATE weights; "
                          "tint: OBSERVED where a wall colour is observed, else INVENTED per-building step"}


# ---- the facade output hook ------------------------------------------------------------------------------------------
class _Remap(dict):
    """Out.m that files each written material under the library's name for the current building."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def __getitem__(self, key):
        k = self.owner.rename(key)
        if not dict.__contains__(self, k):
            dict.__setitem__(self, k, {"P": [], "N": [], "UV": [], "T": []})
        return dict.__getitem__(self, k)


def _stone_boxes():
    out = []
    for c in STONE_CELLS:
        s0, t0, s1, t1 = FT.cell_uv(c)
        out.append((c, s0 - 1e-6, t0 - 1e-6, s1 + 1e-6, t1 + 1e-6))
    return out


STONE_BOXES = _stone_boxes()


def _stone_cell(uv):
    a = np.asarray(uv, np.float64).reshape(-1, 2)
    if not len(a):
        return None
    for c, s0, t0, s1, t1 in STONE_BOXES:
        if (a[:, 0] >= s0).all() and (a[:, 0] <= s1).all() and (a[:, 1] >= t0).all() and (a[:, 1] <= t1).all():
            return c
    return None


def _planar(coords, nrm, rep):
    """UVs of points from the two axes across the dominant normal axis, at repeat rep (m)."""
    c = np.asarray(coords, np.float64)
    n = np.abs(np.asarray(nrm, np.float64))
    if n.ndim == 1:
        n = np.broadcast_to(n, c.shape)
    ax = np.argmax(n, axis=1)
    keep = np.array([[1, 2], [0, 2], [0, 1]])[ax]
    return np.take_along_axis(c, keep, axis=1) / np.asarray(rep, np.float64)


class LibOut(Out):
    """facade.Out with library renaming (the facade generator writes; this decides the material name)."""

    def __init__(self, lib):
        super().__init__()
        self.lib, self.ctx = lib, None
        self.m = _Remap(self)

    def begin(self, fid, layout, info):
        self.ctx = (fid, layout, info)

    def end(self):
        self.ctx = None

    def rename(self, key):
        if self.ctx is None or key.startswith(PREFIX):
            return key
        fid, layout, info = self.ctx
        if key.startswith(WALL_KEY):
            return self.lib.wall(fid, key[len(WALL_KEY):], layout, info) or key
        if key == ROOF_KEY:
            return self.lib.roof(fid, layout, info) or key
        return key

    def _emit(self, mat, seg, pts, nrm, uv):
        if mat == DETAIL_KEY and self.ctx is not None:
            c = _stone_cell(uv)
            if c is not None:
                uv = [tuple(x) for x in _planar(pts, nrm, self.lib.tex.get("stone_ashlar")["repeat_m"])]
                return super()._emit(self.lib.stone(c), seg, pts, nrm, uv)
        return super()._emit(mat, seg, pts, nrm, uv)

    def soup(self, mat, P, T, N, UV):
        if mat == DETAIL_KEY and self.ctx is not None:
            c = _stone_cell(UV)
            if c is not None:
                UV = _planar(P, N, self.lib.tex.get("stone_ashlar")["repeat_m"])
                return super().soup(self.lib.stone(c), P, T, N, UV)
        return super().soup(mat, P, T, N, UV)

    def arrays(self):
        for mat, (P, T, N, UV) in super().arrays():
            sp = self.lib.specs.get(mat)
            if sp is not None and sp["uv_scale"] != (1.0, 1.0):
                UV = UV * np.asarray(sp["uv_scale"], np.float64)
            yield mat, (P, T, N, UV)
