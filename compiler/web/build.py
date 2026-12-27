"""WEB-1 site builder: a finished adapter build + its release -> static browser site (tiles, packs, shared materials, reader,
credits). research/places/web1/DESIGN_NOTES.md.

  L2 (128 m)  the adapter's look: its DAE tiles converted to quantised GLB (DAE -> GLB of our own DAE subset; collision dropped)
  L1 (512 m)  the release's own geometry (buildings, roads, kerbs, terrain, water; no trees), flat public-base materials
  L0 (2048 m) buildings as prisms over a 16 m ground grid, flat public-base materials
WEB-4 (research/places/web4/DESIGN_NOTES.md): by default there is NO private zone (owner 2026-12-14: only the street address
stays out of public text; the house is a normal building). The denylist text rule and tools/check_public_text.py stay the
privacy gate on every published file. `privacy_zone="on"` restores the WEB-1/2/3 zone (opt-in tooling): inside the private
zone (zone.py) L2 then holds only public-base geometry from the release. Each tile is zlib-compressed and
written twice: as its own file (plain static servers answer no byte ranges) and inside a pack per 1,024 m block (range
requests on object storage). Nothing is written unless every tile, the material library, every text file and the start views
pass the scans (scan.py), the build report passes the open-only gate, and attribution.build(distributable=True) succeeds.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import math
import re
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from . import frame_record, gltf, manifest, scan
from .dae_read import level_to_gl, read_visual
from .zone import BASE_PREFIX, FOOTPRINT_PAD_M, Zone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
L1_M, L0_M, PACK_M, L2_M = 512.0, 2048.0, 1024.0, 128.0
CELL_M = [L0_M, L1_M, L2_M]
ERR = {0: 16.0, 1: 2.0, 2: 0.0}
QUANT_MARGIN_M = 0.05
GROUND_CLASSES = ("terrain", "water", "footway", "road", "kerb", "bank_wall")
L1_CLASSES = GROUND_CLASSES + ("building",)
GROUND_ORDER = {"water": 0, "terrain": 1, "bank_wall": 1, "footway": 2, "kerb": 3, "road": 4}
THREE_FILES = {"three.min.js": "build/three.min.js", "GLTFLoader.js": "examples/js/loaders/GLTFLoader.js",
               "OrbitControls.js": "examples/js/controls/OrbitControls.js", "THREE_LICENSE.txt": "LICENSE"}
STATIC = ("index.html", "reader.js", "view.js", "reader.css", "fly.js")      # fly.js: R0 harness, loaded only with ?fly=
MAP_KEYS = {"baseColorMap": ("map", 1024), "normalMap": ("normalMap", 512), "roughnessMap": ("roughnessMap", 256),
            "ambientOcclusionMap": ("aoMap", 256)}
DISCLAIMER = "Generated from open data. Approximate; not for navigation."
# WEB-1 INTERIM fact-source mapping (NOT in the reviewed compiler/terms/attribution.json; listed as a residual for review).
# The open-only level keeps ONE height fact measured in USGS 3DEP lidar (HGT-1, source key usgs_3dep); ATTR-4 has no reviewed
# mapping for that key and fails closed (FACT_SOURCE_UNKNOWN). The mapping below names the same terms record the release
# already uses for 3DEP (us.usgs.3dep@3) and is pinned to the exact source record: any other record still fails closed.
INTERIM_FACT_SOURCES = {"usgs_3dep": {
    "terms": "us.usgs.3dep@3",
    "source_records": ["sha256:2cee7595c4672494ef5ea0884960405d49375080b831705f34c1570293211719"],
    "evidence": "WEB-1 interim (pending review): HGT-1 height fact, USGS 3DEP lidar MD_4County_D24, licence_class OPEN."}}


# WEB-4 defaults (compiler/web only): no privacy zone; report sections from non-OPEN input files accepted by owner decision
# (USER_DIRECTIVE_2026-12-14_baltimore_demo.md "photo-derived facts in the demo") WITH credits through the reviewed
# compiler/terms/level_sections.json; pavilion facts and plaza paving are held there (source terms not recorded).
# WEB-5 (research/places/web5/DESIGN_NOTES.md; owner answers after WEB-4): pavilion facts and plaza paving accepted as
# owner-supplied reference observations; the Mapillary facade facts (fact-source key "mapillary") accepted with credits
# and the Mapillary logo (Terms s.11). MD iMAP parcel facts and roof colour stay out.
PRIVACY_ZONE = "off"
PHOTO_SECTIONS = ("waterfront", "pavilions.facts", "plaza_paving")
PHOTO_FACT_SOURCES = ("mapillary",)


class BuildError(ValueError):
    pass


def _json(p: Path):
    return json.loads(Path(p).read_text())


def _ndjson(p: Path) -> list:
    return [json.loads(s) for s in Path(p).read_text().splitlines() if s.strip()]


# ---- the release (public base) ------------------------------------------------------------------------------------------
def read_release(rel: Path) -> dict:
    """-> {"features": [(class, material name, pos (n,3) LEVEL metres, tris (m,3))], "materials": {name: rec}}"""
    js, doc, binary = gltf.split((rel / "visual.glb").read_bytes())

    def acc(i, dt, w):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        if v.get("byteStride") or "sparse" in a:
            raise BuildError("release visual product outside the expected subset")
        n = a["count"] * w
        return np.frombuffer(binary, dt, count=n, offset=v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, w) \
            if w > 1 else np.frombuffer(binary, dt, count=n, offset=v.get("byteOffset", 0) + a.get("byteOffset", 0))

    mats = {}
    for m in doc["materials"]:
        pbr = m.get("pbrMetallicRoughness", {})
        mats[m["name"]] = {"color": pbr.get("baseColorFactor", [0.6, 0.6, 0.6, 1])[:3],
                           "roughness": pbr.get("roughnessFactor", 1.0), "metalness": pbr.get("metallicFactor", 0.0)}
    feats = []
    for nd in doc["nodes"]:
        if set(nd) - {"name", "mesh", "extras"}:
            raise BuildError("release node with a transform (outside the expected subset)")
        cls = (nd.get("extras") or {}).get("class")
        if cls not in L1_CLASSES:
            continue
        for pr in doc["meshes"][nd["mesh"]]["primitives"]:
            if pr.get("mode", 4) != 4:
                continue
            ca = doc["accessors"][pr["attributes"]["POSITION"]]
            if ca["componentType"] != 5126:
                raise BuildError("release positions are not float32")
            p = acc(pr["attributes"]["POSITION"], "<f4", 3).astype(np.float64)
            ia = doc["accessors"][pr["indices"]]
            ix = acc(pr["indices"], {5125: "<u4", 5123: "<u2"}[ia["componentType"]], 1).astype(np.int64).reshape(-1, 3)
            lvl = np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1)
            feats.append((cls, doc["materials"][pr["material"]]["name"], lvl, ix))
    return {"features": feats, "materials": mats}


def footprint(pos: np.ndarray, tris: np.ndarray):
    """2D footprint of a building feature (union of its projected non-degenerate triangles)"""
    import shapely
    t = pos[tris][:, :, :2]
    u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    a = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
    t = t[a > 1e-6]
    if not len(t):
        return None
    ring = np.concatenate([t, t[:, :1]], axis=1)
    return shapely.union_all(shapely.polygons(ring)).buffer(0)


def cut_region(zone: Zone, rel: dict):
    """-> (R, set of building feature indices drawn as public base at L2). R = Z u ((footprints(B) + pad) - footprints(other
    buildings)); B = buildings whose footprint meets Z."""
    import shapely
    if zone.empty:
        return None, set()
    x0, y0, x1, y1 = zone.geom.bounds
    inb, others = [], []
    for i, (cls, _, pos, tris) in enumerate(rel["features"]):
        if cls != "building":
            continue
        lo, hi = pos.min(axis=0), pos.max(axis=0)
        near = hi[0] >= x0 - 60 and lo[0] <= x1 + 60 and hi[1] >= y0 - 60 and lo[1] <= y1 + 60
        if not near:
            continue
        fp = footprint(pos, tris)
        if fp is None:
            continue
        (inb if fp.intersects(zone.geom) else others).append((i, fp))
    grown = shapely.union_all([fp.buffer(FOOTPRINT_PAD_M) for _, fp in inb]) if inb else shapely.Polygon()
    if others:
        grown = grown.difference(shapely.union_all([fp for _, fp in others]))
    R = shapely.union_all([zone.geom, grown]).buffer(QUANT_MARGIN_M)     # quantised tiles move vertices by <= step/2 (mm)
    shapely.prepare(R)
    return R, {i for i, _ in inb}


# ---- WEB-2 blended zone edge (research/places/web2/DESIGN_NOTES.md, owner decision 2026-12-14 "blend the edge") ----------
# Outside Z the adapter look fades with the distance d to Z over EDGE_BAND_M, in two ways that depend on d ONLY (radial,
# symmetric, no offset; nothing else about the zone enters):
#   1. buildings: a building at footprint distance d < EDGE_BAND_M is drawn as public-base massing with probability
#      p(d) = 1 - smoothstep(d / EDGE_BAND_M); the draw u is a hash of its own rounded footprint centroid (public geometry),
#      so it is deterministic and carries no zone information.
#   2. texture detail: every other adapter triangle within EDGE_BAND_M gets a material variant `<mat>~e<k>` whose maps are
#      downsampled (k = 1..EDGE_LEVELS, k = ceil(EDGE_LEVELS * (1 - d / EDGE_BAND_M))); d is its building's footprint distance
#      (triangle within FOOTPRINT_PAD_M of a building) or the distance of its EDGE_CELL_M ground cell centre.
# Z itself is unchanged: public base only, scanned on every tile (scan.py) exactly as before.
EDGE_BAND_M = 90.0
EDGE_LEVELS = 4
EDGE_CELL_M = 8.0
EDGE_SALT = b"o3e-web2-edge-v1|"
EDGE_COLOUR_PX = {1: 256, 2: 64, 3: 16, 4: 4}       # colour map size per fade level; normal/roughness/AO only at level 1
EDGE_GROUND_PREFIX = ("o3e_v_asphalt", "o3e_v_concrete", "o3e_v_paving_block", "o3e_v_road_", "o3e_v_marking_",
                      "o3e_v_soil", "o3e_v_water")
VARIANT_SEP = "~e"


def _smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def edge_draw(fp) -> float:
    """u in [0, 1) from the building's own rounded footprint centroid (public geometry; independent of the zone)"""
    c = fp.centroid
    h = hashlib.sha256(EDGE_SALT + f"{round(c.x, 1):.1f},{round(c.y, 1):.1f}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2.0 ** 64


def edge_level(d) -> np.ndarray:
    d = np.asarray(d, np.float64)
    k = np.ceil(EDGE_LEVELS * (1.0 - d / EDGE_BAND_M)).astype(np.int64)
    return np.where(d < EDGE_BAND_M, np.clip(k, 1, EDGE_LEVELS), 0)


class EdgePlan:
    """the blended edge: R (full cut: Z u zone buildings u massing footprints), R_relief (massing buildings' facade relief
    strip: cuts only non-ground adapter materials), base (release building indices drawn as public base), and the fade level
    of any adapter triangle."""

    def __init__(self, zone: Zone, rel: dict):
        import shapely
        self.zone, self.base, self.R, self.R_zone, self.R_relief, self.massing = zone, set(), None, None, None, 0
        self._tree, self._lvl = None, None
        if zone.empty:
            return
        x0, y0, x1, y1 = zone.geom.bounds
        reach = EDGE_BAND_M + 60
        inb, band, others = [], [], []
        for i, (cls, _, pos, tris) in enumerate(rel["features"]):
            if cls != "building":
                continue
            lo, hi = pos.min(axis=0), pos.max(axis=0)
            if not (hi[0] >= x0 - reach and lo[0] <= x1 + reach and hi[1] >= y0 - reach and lo[1] <= y1 + reach):
                continue
            fp = footprint(pos, tris)
            if fp is None:
                continue
            if fp.intersects(zone.geom):
                inb.append((i, fp))
                continue
            d = float(fp.distance(zone.geom))
            if d < EDGE_BAND_M:
                band.append((i, fp, d))
            else:
                others.append((i, fp))
        massing = [(i, fp) for i, fp, d in band if edge_draw(fp) < 1.0 - _smoothstep(d / EDGE_BAND_M)]
        kept = [(i, fp, d) for i, fp, d in band if i not in {j for j, _ in massing}]
        self.base = {i for i, _ in inb} | {i for i, _ in massing}
        self.massing = len(massing)
        # zone part exactly as WEB-1 (cut_region): Z u ((zone buildings + pad) - other footprints)
        all_other = [fp for _, fp in others] + [fp for _, fp, _ in band]
        grown = shapely.union_all([fp.buffer(FOOTPRINT_PAD_M) for _, fp in inb]) if inb else shapely.Polygon()
        if all_other:
            grown = grown.difference(shapely.union_all(all_other))
        self.R_zone = shapely.union_all([zone.geom, grown]).buffer(QUANT_MARGIN_M)     # = WEB-1 R (ground base drawn here)
        self.R = shapely.union_all([self.R_zone] + [fp.buffer(QUANT_MARGIN_M) for _, fp in massing])
        shapely.prepare(self.R_zone)
        shapely.prepare(self.R)
        if massing:
            keep_fps = [fp for _, fp in others] + [fp for _, fp, _ in kept]
            relief = shapely.union_all([fp.buffer(FOOTPRINT_PAD_M) for _, fp in massing])
            if keep_fps:
                relief = relief.difference(shapely.union_all(keep_fps))
            self.R_relief = relief.buffer(QUANT_MARGIN_M)
            shapely.prepare(self.R_relief)
        if kept:
            self._tree = shapely.STRtree([fp for _, fp, _ in kept])
            self._lvl = edge_level([d for _, _, d in kept])

    def cut(self, mat: str, tris_xy: np.ndarray) -> np.ndarray:
        hit = self.zone.tri_hits(tris_xy, self.R)
        if self.R_relief is not None and not mat.startswith(EDGE_GROUND_PREFIX):
            hit |= self.zone.tri_hits(tris_xy, self.R_relief)
        return hit

    def levels(self, tris_xy: np.ndarray) -> np.ndarray:
        """fade level (0 = full look) per kept adapter triangle"""
        import shapely
        if self.zone.empty or not len(tris_xy):
            return np.zeros(len(tris_xy), np.int64)
        c = tris_xy.mean(axis=1)
        x0, y0, x1, y1 = self.zone.geom.bounds
        r = EDGE_BAND_M + EDGE_CELL_M
        near = (c[:, 0] >= x0 - r) & (c[:, 0] <= x1 + r) & (c[:, 1] >= y0 - r) & (c[:, 1] <= y1 + r)
        out = np.zeros(len(c), np.int64)
        idx = np.nonzero(near)[0]
        if not len(idx):
            return out
        cell = np.floor(c[idx] / EDGE_CELL_M).astype(np.int64)
        uc, inv = np.unique(cell, axis=0, return_inverse=True)
        cen = (uc + 0.5) * EDGE_CELL_M
        dist = shapely.distance(shapely.points(cen), self.zone.geom)
        lv = edge_level(dist)[inv.ravel()]
        if self._tree is not None:
            pi, bi = self._tree.query_nearest(shapely.points(c[idx]), max_distance=FOOTPRINT_PAD_M, all_matches=False)
            lv[pi] = self._lvl[bi]
        out[idx] = lv
        return out


MASSING = ("massing_wall", "massing_roof")          # blend mode: public-base building colours = the site's mean look


def massing_prims(pos, tris) -> list:
    """a release building as two public-base prims: walls (|n_z| < 0.5) and roofs; -> [base prim]"""
    t = pos[tris]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ln = np.linalg.norm(n, axis=1)
    roof = np.abs(n[:, 2]) >= 0.5 * np.where(ln > 0, ln, 1)
    out = []
    for name, sel in ((MASSING[0], ~roof), (MASSING[1], roof)):
        used, tt = _keep_tris(pos, tris, sel)
        if used is not None:
            out.append(base_prim(name, pos[used], tt))
    return out


class LookMean:
    """area-weighted MEDIAN (per channel) linear colour of the adapter look kept OUTSIDE the cut region (walls / roofs of
    non-ground, non-cutout materials): site-wide constants, no zone information. Median, not mean: light stone sills and
    cornice caps would otherwise turn the dark roofs brown (LOCAL-MEASURED on the Fells site)."""

    def __init__(self, pkg: Path, amats: dict):
        self.pkg, self.amats, self.acc, self._tex = pkg, amats, {m: {} for m in MASSING}, {}

    def _texmean(self, rel):
        if rel not in self._tex:
            from PIL import Image
            src = (self.pkg / rel.lstrip("/")).resolve()
            if not src.is_relative_to(self.pkg.resolve()) or not src.is_file():
                raise BuildError("texture reference outside the package")
            with Image.open(src) as im:
                a = np.asarray(im.convert("RGB").resize((64, 64), Image.BOX), np.float64) / 255.0
            self._tex[rel] = (a ** 2.2).reshape(-1, 3).mean(axis=0)
        return self._tex[rel]

    def add(self, mat: str, pos, tris):
        m = self.amats[mat]
        if mat.startswith(EDGE_GROUND_PREFIX) or m.get("alphaTest") or re.search(r"marking|tree|crown|bark", mat):
            return
        st = m["Stages"][0]
        col = np.asarray(st.get("baseColorFactor", [1, 1, 1, 1])[:3], np.float64)
        if "baseColorMap" in st:
            col = col * self._texmean(st["baseColorMap"])
        t = pos[tris]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        ln = np.linalg.norm(n, axis=1)
        roof = np.abs(n[:, 2]) >= 0.5 * np.where(ln > 0, ln, 1)
        for name, sel in ((MASSING[0], ~roof), (MASSING[1], roof)):
            a = float(ln[sel].sum()) / 2
            k = tuple(np.round(col, 6).tolist())
            self.acc[name][k] = self.acc[name].get(k, 0.0) + a

    def materials(self) -> dict:
        out = {}
        for name, d in self.acc.items():
            c = np.array([0.3, 0.3, 0.3])
            if d:
                cols, w = np.asarray(sorted(d), np.float64), np.asarray([d[k] for k in sorted(d)])
                for ch in range(3):
                    o = np.argsort(cols[:, ch], kind="stable")
                    cw = np.cumsum(w[o])
                    c[ch] = cols[o[np.searchsorted(cw, cw[-1] / 2)], ch]
            out[BASE_PREFIX + name] = {"color": [round(float(v), 6) for v in c], "roughness": 0.9, "metalness": 0.0,
                                       "double": True, "flat": True, "under": False, "maps": {}}
        return out


def variant_name(mat: str, k: int) -> str:
    return mat if k == 0 else f"{mat}{VARIANT_SEP}{k}"


def variant_base(name: str) -> tuple:
    if VARIANT_SEP in name:
        b, k = name.rsplit(VARIANT_SEP, 1)
        return b, int(k)
    return name, 0


def has_maps(m: dict) -> bool:
    st = m["Stages"][0]
    return any(k in st for k in MAP_KEYS)


# the release palette is a preview palette (editor). As public base it must sit next to the adapter look without a jump:
# its factors are read as sRGB and linearised (DEDUCED from the first screenshots: L1 read far too pale), and the release's
# magenta placeholder (a material with no look of its own, e.g. kerb_stone [1, 0, 1]) becomes a neutral stone grey.
PLACEHOLDER_RGB = (1.0, 0.0, 1.0)
STONE_SRGB = (0.62, 0.61, 0.58)


def base_material(name: str, m: dict) -> dict:
    c = [float(v) for v in m["color"][:3]]
    if tuple(round(v, 3) for v in c) == PLACEHOLDER_RGB:
        c = list(STONE_SRGB)
    return {"color": [round(v ** 2.2, 6) for v in c], "roughness": m.get("roughness", 1.0),
            "metalness": m.get("metalness", 0.0), "double": True, "flat": True,
            "under": name != "building", "maps": {}}


# ---- tile geometry helpers ---------------------------------------------------------------------------------------------
def _cell(x, y, size):
    return int(math.floor(x / size)), int(math.floor(y / size))


def _keep_tris(pos, tris, keep):
    tris = tris[keep]
    if not len(tris):
        return None, None
    used, inv = np.unique(tris.ravel(), return_inverse=True)
    return used, inv.reshape(-1, 3)


def base_prim(name, pos_lvl, tris):
    return {"mat": BASE_PREFIX + name, "pos": level_to_gl(pos_lvl), "nrm": None, "uv": None, "idx": tris.ravel()}


def merge_prims(prims: list) -> list:
    by = {}
    for p in prims:
        by.setdefault(p["mat"], []).append(p)
    out = []
    for mat, ps in sorted(by.items()):
        base = np.cumsum([0] + [len(p["pos"]) for p in ps])
        q = {"mat": mat, "pos": np.concatenate([p["pos"] for p in ps]),
             "idx": np.concatenate([np.asarray(p["idx"]).ravel() + b for p, b in zip(ps, base)])}
        q["nrm"] = np.concatenate([p["nrm"] for p in ps]) if all(p["nrm"] is not None for p in ps) else None
        q["uv"] = np.concatenate([p["uv"] for p in ps]) if all(p["uv"] is not None for p in ps) else None
        out.append(q)
    return out


def prism_l0(pos, tris):
    """building -> flat prism (simplified footprint, base = min z, top = 90th percentile z): about 20 triangles"""
    import shapely
    fp = footprint(pos, tris)
    if fp is None:
        return None
    if fp.geom_type != "Polygon":
        fp = max(fp.geoms, key=lambda g: g.area)
    fp = shapely.Polygon(fp.exterior).simplify(1.0, preserve_topology=True)
    if fp.is_empty or fp.area < 4:
        return None
    zb, zt = float(pos[:, 2].min()), float(np.percentile(pos[:, 2], 90))
    if zt - zb < 1:
        zt = zb + 3
    tri = shapely.constrained_delaunay_triangles(fp)
    top = [np.asarray(t.exterior.coords)[:3] for t in tri.geoms]
    P, T = [], []
    for t in top:
        k = len(P)
        P += [[x, y, zt] for x, y in t]
        T.append([k, k + 1, k + 2])
    ring = np.asarray(fp.exterior.coords)
    for (ax, ay), (bx, by) in zip(ring[:-1], ring[1:]):
        k = len(P)
        P += [[ax, ay, zb], [bx, by, zb], [bx, by, zt], [ax, ay, zt]]
        T += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    return np.asarray(P, np.float64), np.asarray(T, np.int64)


def ground_grid(rel: dict, bounds, step=16.0, raw=None):
    """-> [(release material name, pos (n,3), tris)] heightfield quads sampled from the release ground at `step` metres.
    raw (INSTR-4): ground_grid_raw's result, reused (the same quads)"""
    xs, ys, z, cmat, step = raw if raw is not None else ground_grid_raw(rel, bounds, step)
    out = {}
    ny, nx = z.shape
    for j in range(ny - 1):
        for i in range(nx - 1):
            m = cmat[j, i]
            q = [z[j, i], z[j, i + 1], z[j + 1, i + 1], z[j + 1, i]]
            if not m or any(np.isnan(q)):
                continue
            P, T2 = out.setdefault(m, ([], []))
            k = len(P)
            P += [[xs[i], ys[j], q[0]], [xs[i + 1], ys[j], q[1]], [xs[i + 1], ys[j + 1], q[2]], [xs[i], ys[j + 1], q[3]]]
            T2 += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    return [(m, np.asarray(P, np.float64), np.asarray(T2, np.int64)) for m, (P, T2) in sorted(out.items())]


def ground_grid_raw(rel: dict, bounds, step=16.0):
    """-> (xs, ys, z (ny, nx) corner heights with NaN, cell material names (ny-1, nx-1) ('' = none), step): the inputs of
    ground_grid's quads (INSTR-4 HGRD records)"""
    import shapely
    tri_xyz, tri_cls, tri_mat = [], [], []
    for cls, mat, pos, tris in rel["features"]:
        if cls in GROUND_CLASSES:
            tri_xyz.append(pos[tris])
            tri_cls += [GROUND_ORDER[cls]] * len(tris)
            tri_mat += [mat] * len(tris)
    T = np.concatenate(tri_xyz)
    pri, mats = np.asarray(tri_cls), np.asarray(tri_mat)
    x0, y0, x1, y1 = bounds
    xs = np.arange(math.floor(x0 / step) * step, x1 + step, step)
    ys = np.arange(math.floor(y0 / step) * step, y1 + step, step)
    gx, gy = np.meshgrid(xs, ys)
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    tree = shapely.STRtree(shapely.polygons(np.concatenate([T[:, :, :2], T[:, :1, :2]], axis=1)))

    def sample(p):
        z = np.full(len(p), np.nan)
        best = np.full(len(p), -1)
        mat = np.full(len(p), "", object)
        pi, ti = tree.query(shapely.points(p), predicate="intersects")
        a, b, c = T[ti, 0], T[ti, 1], T[ti, 2]
        v0, v1, v2 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], p[pi] - a[:, :2]
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-9
        den = np.where(ok, den, 1)
        u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
        v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        zz = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        for k in np.argsort(pri[ti], kind="stable"):          # higher priority overwrites (water < terrain < ... < road)
            if ok[k]:
                z[pi[k]] = zz[k] if np.isnan(z[pi[k]]) else max(z[pi[k]], zz[k])
                best[pi[k]] = pri[ti[k]]
                mat[pi[k]] = mats[ti[k]]
        return z, mat

    z, _ = sample(pts)
    z = z.reshape(gx.shape)
    cen = np.column_stack([(gx[:-1, :-1] + step / 2).ravel(), (gy[:-1, :-1] + step / 2).ravel()])
    _, cmat = sample(cen)
    ny, nx = gx.shape
    return xs, ys, z, cmat.reshape(ny - 1, nx - 1), step


# ---- materials ---------------------------------------------------------------------------------------------------------
def _encode(path: Path, max_px: int, alpha: bool, grey: bool) -> tuple:
    from PIL import Image, features
    with Image.open(path) as im:
        im = im.convert("RGBA" if alpha else ("L" if grey else "RGB"))
        if max(im.size) > max_px:
            f = max_px / max(im.size)
            im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
        buf = io.BytesIO()
        if features.check("webp"):
            if grey:
                im = im.convert("RGB")
            im.save(buf, "WEBP", quality=80, method=6, lossless=False)
            return buf.getvalue(), ".webp"
        im.save(buf, "PNG" if alpha else "JPEG", **({"optimize": True} if alpha else {"quality": 85}))
        return buf.getvalue(), ".png" if alpha else ".jpg"


def adapter_material(m: dict) -> dict:
    st = m["Stages"][0]
    alpha = bool(m.get("alphaTest"))
    return {"color": st.get("baseColorFactor", [1, 1, 1, 1])[:3], "roughness": st.get("roughnessFactor", 1.0),
            "metalness": st.get("metallicFactor", 0.0), "double": bool(m.get("doubleSided")) or alpha,
            "alpha_test": m.get("alphaRef", 128) / 255.0 if alpha else 0, "emissive": bool(st.get("emissive")),
            "overlay": bool(re.search(r"road_surface|road_mark|marking", m.get("name", "")))}


# ---- site --------------------------------------------------------------------------------------------------------------
def _write(p: Path, data: bytes | str):
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode()
    if p.name in ("latest.json", "index.json"):
        from .chunks import atomic_write
        atomic_write(p, data)
    else:
        p.write_bytes(data)


def credits_html(doc: dict, extra: dict) -> str:
    e = html.escape

    def link(u):
        return f'<a href="{e(u)}" rel="noopener">{e(u)}</a>' if re.match(r"https?://", u or "") else e(u or "")

    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
           'initial-scale=1"><title>Credits - open3dearth demo</title><link rel="stylesheet" href="../reader.css"></head>'
           '<body class="page"><main>', '<h1>Credits and licences</h1>',
           f'<p>{e(DISCLAIMER)} This view of {e(extra["area"])} was generated by open3dearth from the sources below. '
           'Generated from the build&#39;s pinned terms registry by compiler/attribution.py (do not edit by hand).</p>',
           '<h2>Required attribution</h2><ul>'] + [f"<li>{e(s)}</li>" for s in doc["mandatory_attribution"]] + ["</ul>"]
    if doc["required_notices"]:
        out += ["<h2>Notices</h2><ul>"] + [f"<li>{e(n['text'])}</li>" for n in doc["required_notices"]] + ["</ul>"]
    out += [f"<p><b>What changed:</b> {e(doc['modification_notice'])}</p>", "<h2>Sources</h2>"]
    for t, info in sorted(doc["terms"].items()):
        out += [f"<h3>{e(info['publisher'])}</h3><ul>"]
        out += [f"<li>Licence: {e(x['name'])} ({e(x['id'])}) {link(x['url'])}</li>" for x in info["licences"]]
        out += [f"<li>Credit: {e(s)}</li>" for s in info["mandatory"] + info["courtesy"]]
        out += [f"<li>Notice: {e(s)}</li>" for s in info["required_notices"]]
        out += [f"<li>Link: {link(s)}</li>" for s in info["links"]]
        out += ["</ul>"]
    if doc["assets"]:
        out += ["<h2>Material textures</h2><ul>"]
        out += [f"<li>{e(a['set'])}: {e(a['asset_id'])} {link(a['url'])}</li>" for a in doc["assets"]]
        out += ["</ul>"]
    if doc["fact_credits"]:
        out += ["<h2>Facade facts</h2><ul>"]
        out += [f"<li>{e(c['source'])}: {e('; '.join(c['attribution']))}</li>" for c in doc["fact_credits"]]
        out += ["</ul>"]
    if doc.get("level_sections"):                       # WEB-4: photo-derived facts accepted by owner decision
        out += ["<h2>Photo-derived facts</h2>"]
        for sec in doc["level_sections"]:
            out += [f"<h3>{e(sec['name'])}</h3><ul>"]
            for x in sec["sources"]:
                if x.get("kind") == "owner_observation":          # WEB-5: no terms record, no licence text
                    out += [f"<li>{e(c)}</li>" for c in x["credits"]]
                    continue
                pub = doc["terms"].get(x["terms"], {}).get("publisher", x["terms"])
                out += [f"<li>{e(pub)}" + (f": {e(x['report_attribution'])}" if x["report_attribution"] else "")]
                if x["credits"]:
                    out += ["<ul>"] + [f"<li>{e(c)}</li>" for c in x["credits"]] + ["</ul>"]
                out += ["</li>"]
            out += ["</ul>"]
        out += ['<p>Street photos: <a href="https://www.mapillary.com" rel="noopener">Mapillary</a> (facts read from '
                'the photos; no photo is published).</p>'] if any(x["terms"] == "com.mapillary@1" for s in
                                                                   doc["level_sections"] for x in s["sources"]) else []
    for a in doc.get("accepted_fact_sources") or []:     # WEB-5
        pub = doc["terms"].get(a["terms"], {}).get("publisher", a["terms"])
        out += [f"<p>Facade facts from {e(pub)} ({a['facts']} facts read by eye from street photos; no photo is "
                "published) are included by the project owner's decision; their creators are listed under Facade facts "
                "above.</p>"]
    for x in doc.get("logos") or []:                     # WEB-5: brand mark required where the data ships (s.11)
        pub = doc["terms"].get(x["terms"], {}).get("publisher", x["terms"])
        out += [f'<p class="logo"><a href="{e(x["href"])}" rel="noopener"><img src="{e(x["name"])}" alt="{e(x["alt"])}" '
                f'width="180" height="60"></a> Facts derived from {e(pub)} street photos. '
                f'<a href="{e(x["href"])}" rel="noopener">{e(x["href"])}</a></p>']
    if doc["courtesy_attribution"]:
        out += ["<h2>Also thanks to</h2><ul>"] + [f"<li>{e(s)}</li>" for s in doc["courtesy_attribution"]] + ["</ul>"]
    out += ["<h2>Software</h2><ul><li>three.js (MIT licence): <a href=\"../vendor/THREE_LICENSE.txt\">licence</a></li>",
            "<li>open3dearth (MIT licence): <a href=\"../LICENSE.txt\">licence</a></li></ul>",
            f"<h2>Status</h2><p>Local test build {e(extra['build'])}. Distribution status recorded by attribution.py: "
            f"{e(doc['distribution_status'])}. Machine-readable list: <a href=\"../credits.json\">credits.json</a>.</p>",
            '<p><a href="../">Back to the map</a></p></main></body></html>']
    return "\n".join(out) + "\n"


def short_attribution(doc: dict) -> list:
    """the always-visible line: one entry per publisher, from the doc's mandatory credits (never typed here)"""
    return list(doc["mandatory_attribution"])


def build_site(build_dir, release_dir, region_path, out_dir, denylist_path, three_dir, data_root, area="fellspoint",
               log=print, zone_edge="blend", zone_core="massing", generic_build=None, privacy_zone=PRIVACY_ZONE,
               photo_sections=PHOTO_SECTIONS, section_specs=None, photo_fact_sources=PHOTO_FACT_SOURCES,
               facade_truth=None, instr_classes=None, instr_format=1) -> dict:
    """privacy_zone (WEB-4): "off" (default: no zone geometry; the denylist is loaded for the text rule only) or "on" (the
    WEB-1/2/3 zone with the options below; they are refused with "off", where they would do nothing).
    photo_sections (WEB-4): report sections accepted although their input file is not OPEN class; each needs its input
    file in section_specs {name: path} (pinned by the report digest; creator credits) and a reviewed entry in
    compiler/terms/level_sections.json (attribution.py). () = the strict WEB-1 open-only gate.
    photo_fact_sources (WEB-5): facade fact-source keys whose non-OPEN facts are accepted (scan.open_only_problems
    accept_fact_sources + attribution accept_fact_sources); used only when the report declares the key. () = strict.
    zone_edge: "blend" (WEB-2 default, EdgePlan) or "hard" (the WEB-1 flat patch, byte-identical to WEB-1).
    zone_core (WEB-3): "massing" (default, WEB-2 byte-identical) or "generic": the zone and the plan's drawn buildings come
    from `generic_build`, a fact-free adapter level of the same release (research/places/web3/DESIGN_NOTES.md B).
    facade_truth (INSTR-3, opt-in; research/places/instr3/DESIGN_NOTES.md): the facade truth dump of this level
    (compiler/instr/facade_dump.py with the level's adapter flags). The facade materials then leave the L2 tiles and every
    L2 tile gets ONE brotli-encoded instruction object (f/2_<x>_<y>.o3i.br) the reader expands (compiler/web/facades.py).
    None (default): unchanged.
    instr_classes (INSTR-4, opt-in; research/places/instr4/DESIGN_NOTES.md): tile classes ('all' or a list of
    compiler/web/geoms.TOKENS) whose primitives leave the GLB tiles for one brotli instruction object per tile
    (g/<lvl>_<x>_<y>.o3i.br, compiler/web/geoms.py). None (default): unchanged.
    instr_format (INSTR-5, opt-in; research/places/instr5/DESIGN_NOTES.md): 1 (default, INSTR-3/4 objects) or 2: geometry
    codec GEO2 and ONE object per tile o/<lvl>_<x>_<y>.o3i.br holding the facade and geometry chunks
    (compiler/web/objects5.py); needs instr_classes."""
    if privacy_zone not in ("off", "on"):
        raise BuildError("privacy_zone must be off or on")
    if privacy_zone == "off" and (zone_edge != "blend" or zone_core != "massing" or generic_build is not None):
        raise BuildError("zone options need privacy_zone on")
    if zone_edge not in ("blend", "hard"):
        raise BuildError("zone_edge must be blend or hard")
    if zone_core not in ("massing", "generic"):
        raise BuildError("zone_core must be massing or generic")
    if (zone_core == "generic") != (generic_build is not None):
        raise BuildError("zone_core generic needs a generic level, and only then")
    if zone_core == "generic" and zone_edge != "blend":
        raise BuildError("the generic zone core uses the blended edge plan")
    if facade_truth is not None and privacy_zone != "off":
        raise BuildError("facade instruction objects need privacy_zone off (the zone cut works on baked triangles)")
    if instr_format not in (1, 2) or instr_format == 2 and instr_classes is None:
        raise BuildError("instr_format is 1, or 2 together with instr_classes")
    if instr_classes is not None and privacy_zone != "off":
        raise BuildError("geometry instruction objects need privacy_zone off (the zone cut works on baked triangles)")
    from .. import attribution as A
    t0 = time.time()
    build_dir, release_dir, out = Path(build_dir), Path(release_dir), Path(out_dir)
    if out.resolve().is_relative_to(REPO):
        raise BuildError("the site must be written outside the repository")
    report_path = build_dir / "build_report.json"
    raw_report = report_path.read_bytes()
    report = json.loads(raw_report)
    layouts = _json(build_dir / "facade_layouts.json") if (build_dir / "facade_layouts.json").is_file() else None
    photo_sections = tuple(photo_sections or ())
    obs_src = (((report.get("facades") or {}).get("observations") or {}).get("sources") or {})
    fact_keys = tuple(k for k in (photo_fact_sources or ()) if k in obs_src)
    probs = scan.open_only_problems(report, layouts, accept=photo_sections, accept_fact_sources=fact_keys)
    if probs:
        raise BuildError("the level is not an open-only build: " + "; ".join(probs[:8]))
    present = [k for k in photo_sections if scan.section_get(report, k) is not None]
    specs = dict(section_specs or {})
    if sorted(specs) != sorted(present):
        raise BuildError("every accepted photo section in the report needs its input file (section_specs), and only those")
    if report.get("release") != release_dir.name:
        raise BuildError("the release is not the one the level was built from")
    region = _json(region_path)
    zone, deny = Zone.load(denylist_path, region, report["frame"])
    if privacy_zone == "off":
        zone = Zone(None)                               # WEB-4: no zone geometry; `deny` keeps the text rule
    # attribution: fail closed on anything not distributable (PRIVATE facts, local-only layers)
    rules = json.loads(A.RULES_PATH.read_text())
    for k, v in INTERIM_FACT_SOURCES.items():
        if k in rules["fact_sources"]:
            raise BuildError("an interim fact-source mapping is now reviewed: remove it from compiler/web/build.py")
        rules["fact_sources"][k] = v
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(rules, fh)
    try:
        doc = A.build(release_dir, region_path, data_root, rules_path=Path(fh.name),
                      texture_sets=A.texture_sets_from_report(report_path, report),
                      facts=A.facts_from_report(report_path, (raw_report, report)), distributable=True,
                      **({"sections": A.sections_from_report(report, specs)} if present else {}),
                      **({"accept_fact_sources": fact_keys} if fact_keys else {}))
    finally:
        Path(fh.name).unlink(missing_ok=True)
    logo_files = load_logos(doc, data_root)
    log(f"attribution: {len(doc['mandatory_attribution'])} required credits, {len(doc['terms'])} terms records")

    pkg = build_dir / "package"
    lvl = [p for p in (pkg / "levels").iterdir() if p.is_dir()]
    if len(lvl) != 1:
        raise BuildError("expected exactly one level")
    lvl = lvl[0]
    amats = _json(lvl / "art/o3e/main.materials.json")
    tiles = sorted(_ndjson(lvl / "main/MissionGroup/O3E_Tiles/items.level.json"), key=lambda t: t["name"])
    rel = read_release(release_dir)
    fplan = None
    if facade_truth is not None:                         # INSTR-3
        from . import facades as FC
        try:
            fplan = FC.Plan(facade_truth, build_dir, release_dir, log)
        except FC.FacadeError as e:
            raise BuildError(str(e)) from None

    gplan = None
    if instr_classes is not None:                        # INSTR-4
        from . import geoms as GM
        try:
            gplan = GM.Plan(instr_classes, log, fmt=instr_format)
        except GM.GeomError as e:
            raise BuildError(str(e)) from None

    def l2_source():
        for t in tiles:
            offset = np.asarray(t["position"], np.float64)
            key = _cell(offset[0] + 1e-6, offset[1] + 1e-6, L2_M)
            dae = (pkg / t["shapeName"].lstrip("/")).resolve()
            if not dae.is_relative_to(pkg.resolve()):
                raise BuildError("tile reference outside the package")
            yield key, [(mat, [(pos + offset, nrm, uv, idx) for pos, nrm, uv, idx in parts])
                        for mat, parts in sorted(read_visual(dae).items())]

    generic = load_generic(generic_build, release_dir, report, zone, log) if zone_core == "generic" else None
    views = lambda lo, hi: start_views(build_dir, lo, hi, zone)       # noqa: E731
    return assemble(rel, l2_source(), amats, pkg, zone, deny, doc, report.get("daylight"), views, out, three_dir, area,
                    "Fells Point, Baltimore", zone_edge, log, t0, generic=generic, logos=logo_files,
                    frame=report["frame"], crs_epsg=region["crs_epsg"],
                    frame_rec=_json(release_dir / "manifest.json")["frame"]["record"] if instr_format == 2 else None,
                    **({"facades": fplan} if fplan is not None else {}), **({"geoms": gplan} if gplan is not None else {}))


def load_logos(doc: dict, data_root) -> dict:
    """WEB-5: {site name: bytes} of the brand marks the used terms require (attribution doc 'logos', pinned files in the
    data root). Fail closed: a used record whose required notices ask for a logo without a reviewed logo entry, or a
    logo file missing or not the reviewed bytes."""
    have = {x["terms"] for x in doc.get("logos") or []}
    need = sorted({n["terms"] for n in doc["required_notices"] if re.search(r"\blogo\b", n["text"], re.I)})
    miss = [t for t in need if t not in have]
    if miss:
        raise BuildError(f"terms {miss} require a logo where their data ships; no reviewed logo entry")
    out = {}
    for x in doc.get("logos") or []:
        p = Path(data_root) / x["file"]
        try:
            data = p.read_bytes()
        except OSError:
            raise BuildError(f"logo of {x['terms']} missing in the data root") from None
        if "sha256:" + hashlib.sha256(data).hexdigest() != x["sha256"] or data[:8] != b"\x89PNG\r\n\x1a\n":
            raise BuildError(f"logo of {x['terms']} is not the reviewed file")
        out[x["name"]] = data
    return out


def level_tiles(build_dir: Path):
    """-> (package dir, level material dict, tile records) of an adapter build"""
    pkg = Path(build_dir) / "package"
    lvl = [p for p in (pkg / "levels").iterdir() if p.is_dir()]
    if len(lvl) != 1:
        raise BuildError("expected exactly one level")
    amats = _json(lvl[0] / "art/o3e/main.materials.json")
    tiles = sorted(_ndjson(lvl[0] / "main/MissionGroup/O3E_Tiles/items.level.json"), key=lambda t: t["name"])
    return pkg, amats, tiles


def load_generic(generic_build, release_dir, look_report, zone, log=print) -> dict:
    """WEB-3: the generic level (fact-free, same release and frame) -> {"pkg", "amats", "tiles": {cell: [(mat, parts)]},
    "ref": scan.GenericRef of its triangles meeting Z}. Refused (BuildError) unless scan.generic_problems is empty."""
    gb = Path(generic_build)
    rep = _json(gb / "build_report.json")
    lays = _json(gb / "facade_layouts.json") if (gb / "facade_layouts.json").is_file() else None
    probs = scan.generic_problems(rep, lays)
    if probs:
        raise BuildError("the generic level is not fact-free: " + "; ".join(probs[:8]))
    if rep.get("release") != Path(release_dir).name or rep.get("frame") != look_report.get("frame"):
        raise BuildError("the generic level is not built from the same release and frame")
    if rep.get("tile_m") != look_report.get("tile_m"):
        raise BuildError("the generic level uses another tile size")
    pkg, amats, tiles = level_tiles(gb)
    cells, in_z = {}, {}
    # the proof set: generic triangles meeting Z grown by the quantisation margin (a triangle 0.5 mm outside Z can be moved
    # inside by the tile's quantisation; LOCAL-MEASURED: 10 such triangles on the Fells site)
    zq = None if zone.empty else zone.geom.buffer(QUANT_MARGIN_M)
    for t in tiles:
        offset = np.asarray(t["position"], np.float64)
        key = _cell(offset[0] + 1e-6, offset[1] + 1e-6, L2_M)
        dae = (pkg / t["shapeName"].lstrip("/")).resolve()
        if not dae.is_relative_to(pkg.resolve()):
            raise BuildError("tile reference outside the package")
        parts = [(mat, [(pos + offset, nrm, uv, idx) for pos, nrm, uv, idx in ps]) for mat, ps in sorted(read_visual(dae).items())]
        cells[key] = parts
        if zone.empty:
            continue
        for mat, ps in parts:
            for pos, _, _, idx in ps:
                tri = pos[idx.reshape(-1, 3)]
                hit = zone.tri_hits(tri[:, :, :2], zq)
                if hit.any():
                    in_z.setdefault(mat, []).append(tri[hit])
    ref = scan.GenericRef({m: np.concatenate(v) for m, v in in_z.items()})
    log(f"generic level: {len(cells)} tiles, {ref.n} triangles meet the zone, {len(ref.materials)} materials there")
    return {"pkg": pkg, "amats": amats, "tiles": cells, "ref": ref}


def link_nodes(index_nodes):
    """Link the sorted 128 / 512 / 2048 m grid, including cells west and south of zero."""
    byid = {n["id"]: n for n in index_nodes}
    if len(byid) != len(index_nodes):
        raise BuildError("duplicate tile id")
    for n in index_nodes:
        lv, x, y = map(int, n["id"].split("_"))
        if lv != n["lvl"] or lv not in ERR or n["children"]:
            raise BuildError("invalid tile before linking")
        if lv:
            ratio = int((L1_M / L2_M) if lv == 2 else (L0_M / L1_M))
            parent = f"{lv - 1}_{x // ratio}_{y // ratio}"
            if parent not in byid:
                raise BuildError("a tile has no parent tile")
            byid[parent]["children"].append(n["id"])
    return byid


def object_node(key, record, node=None):
    """Project one checked Writer record into the index. A partial class switch can retain a GLB."""
    from . import objects5 as O5
    lv, x, y = key
    nid = f"{lv}_{x}_{y}"
    if node is None:
        node = {"id": nid, "lvl": lv, "err": ERR[lv], "bbox": None, "bytes": 0, "raw": 0, "children": []}
    if node["id"] != nid or record["file"] != nid + O5.SUFFIX:
        raise BuildError("tile object and node key disagree")
    for part in ("fac", "geo"):
        v = record[part]
        if v is None:
            continue
        node[part] = {"origin": v["origin"], "gpu": v["gpu_bytes"]}
        if v.get("frame") is not None:
            node[part]["frame"] = v["frame"]
        b, fb = node["bbox"], v["bbox_gl"]
        if len(fb) != 6 or not all(map(math.isfinite, fb)) or any(fb[i] > fb[i+3] for i in range(3)):
            raise BuildError("invalid object bounds")
        node["bbox"] = fb if b is None else [round(min(b[i], fb[i]), 2) for i in range(3)] + [
            round(max(b[i], fb[i]), 2) for i in range(3, 6)]
    node["obj"] = {"file": f"{O5.DIR}/" + record["file"], "root": record["root"], "sha256": record["sha256"],
                   "bytes": record["bytes"], "raw": record["raw"],
                   "bake": O5.bake_entry(lv, record["frame_fits"])}
    return node


def seal_objects(index, materials, frame, crs_epsg, daylight, store_plan_sha256=None, water_only=None, no_terrain=None):
    try:
        return manifest.seal(index, materials, frame, crs_epsg, CELL_M, daylight, store_plan_sha256, water_only, no_terrain)
    except ValueError as e:
        raise BuildError("invalid format-2 manifest") from e


def assemble(rel, l2_source, amats, pkg, zone, deny, doc, daylight, views_fn, out, three_dir, area, area_title,
             zone_edge="blend", log=print, t0=None, generic=None, logos=None, facades=None, geoms=None,
             frame=None, crs_epsg=None, frame_rec=None) -> dict:
    """the site from loaded inputs (build_site for one adapter build; chunks.stitch for a chunked build).
    l2_source yields (L2 cell key, [(adapter material, [(pos level metres, nrm, uv, idx)])]) in key order.
    generic (WEB-3, load_generic): the plan's cut is filled from the generic level instead of public-base massing; no
    texture fade; every tile is scanned against the generic level (scan.GenericRef) and for zone-only materials.
    facades (INSTR-3, compiler/web/facades.Plan): facade materials leave the L2 tiles; one instruction object per L2 tile.
    frame_rec: the record behind `frame`, published beside a format-2 index (frame_record.py)."""
    t0 = time.time() if t0 is None else t0
    if facades is not None and (generic is not None or not zone.empty):
        raise BuildError("facade instruction objects need privacy_zone off")
    if geoms is not None and (generic is not None or not zone.empty):
        raise BuildError("geometry instruction objects need privacy_zone off")
    if not area or area.startswith(".") or "/" in area:
        raise BuildError("invalid site area")
    plan = None
    if zone_edge == "hard":
        R, inb = cut_region(zone, rel)
        R_ground = R
    else:
        plan = EdgePlan(zone, rel)
        R, inb, R_ground = plan.R, plan.base, plan.R_zone
    msrc = {}                                            # WEB-3: material name -> (level materials, package) it is drawn from
    gen_l2, gen_tris, checked, far_look, alias = {}, 0, set(), set(), {}
    if generic is not None:
        if plan is None or R is None:
            raise BuildError("the generic zone core needs the blended edge plan and a zone")
        gx0, gy0, gx1, gy1 = R.bounds
        for key, mparts in sorted(generic["tiles"].items()):
            for mat, parts in mparts:
                for pos, nrm, uv, idx in parts:
                    tris = idx.reshape(-1, 3)
                    lo, hi = pos[:, :2].min(axis=0), pos[:, :2].max(axis=0)
                    if hi[0] < gx0 or lo[0] > gx1 or hi[1] < gy0 or lo[1] > gy1:
                        continue
                    sel = plan.cut(mat, pos[tris][:, :, :2])
                    used, tt = _keep_tris(pos, tris, sel)
                    if used is None:
                        continue
                    gen_l2.setdefault(key, []).append((mat, pos[used], nrm[used], uv[used], tt))
                    gen_tris += len(tt)
                    if mat in checked:
                        continue
                    checked.add(mat)
                    gm = generic["amats"][mat]
                    if mat in amats and (adapter_material(amats[mat]) != adapter_material(gm) or
                                         _map_digests(amats[mat], pkg) != _map_digests(gm, generic["pkg"])):
                        raise BuildError("one material name, two looks in the look and the generic level")
                    if mat not in amats:
                        msrc[mat] = (generic["amats"], generic["pkg"])

    out.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        budget, expected = None, {}
        if geoms is not None and geoms.fmt == 2:
            from . import object_store, stitch_cache
            from .diskbudget import DiskBudget
            budget = DiskBudget(out.parent)
            stack.enter_context(budget.stitch_batch(out.parent, 0))
            stack.enter_context(stitch_cache.publisher(out))
            # A city work tree must be separate from the output. Use the
            # output itself as the stable district transaction identity.
            transaction = stitch_cache.StitchCache(out, out)
            object_store.check_journals(out)
            budget.check(4096, path=out.parent)
            transaction.start(budget)
            stack.callback(transaction.discard_stage)
            stage = transaction.stage
        else:
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".web1_", dir=out.parent)))

        def write(path, data):
            if budget:
                data = data.encode() if isinstance(data, str) else data
                budget.check(len(data), path=stage)
                expected[path.relative_to(stage).as_posix()] = hashlib.sha256(data).hexdigest()
            _write(path, data)

        library, nodes = {}, {}
        for name, m in rel["materials"].items():
            library[BASE_PREFIX + name] = base_material(name, m)
        # ---- L2: adapter look, zone replaced by public base
        base_l2 = {}
        for i, (cls, mat, pos, tris) in enumerate(rel["features"]):
            if R is None or generic is not None:
                break
            if i in inb:
                c = pos[tris].reshape(-1, 3)[:, :2].mean(axis=0)
                base_l2.setdefault(_cell(c[0], c[1], L2_M), []).extend(
                    massing_prims(pos, tris) if plan is not None else [base_prim(mat, pos, tris)])
            elif cls in GROUND_CLASSES:
                hit = zone.tri_hits(pos[tris][:, :, :2], R_ground)
                if hit.any():
                    t = tris[hit]
                    cen = pos[t].mean(axis=1)
                    for key in {_cell(x, y, L2_M) for x, y in cen[:, :2]}:
                        sel = np.array([_cell(x, y, L2_M) == key for x, y in cen[:, :2]])
                        used, tt = _keep_tris(pos, t, sel)
                        base_l2.setdefault(key, []).append(base_prim(mat, pos[used], tt))
        used_mats, cut_tris, l2_tris, faded_tris = set(), 0, 0, 0
        look = LookMean(pkg, amats) if plan is not None else None
        for key, mparts in l2_source:
            prims = []
            for mat, parts in mparts:
                if mat not in amats:
                    raise BuildError("tile material not in the level's material list")
                for pos, nrm, uv, idx in parts:
                    tris = idx.reshape(-1, 3)
                    if facades is not None and facades.drop(mat, pos, tris):     # INSTR-3: drawn from the objects
                        if look is not None:                     # still drawn: the site's mean look keeps them (L0/L1 massing)
                            look.add(mat, pos, tris)
                        continue
                    if geoms is not None and geoms.take_l2(key, mat, pos, nrm, uv, tris):     # INSTR-4: drawn from g/ objects
                        if look is not None:
                            look.add(mat, pos, tris)
                        used_mats.add(mat)
                        l2_tris += len(tris)
                        continue
                    if R is not None:
                        xy = pos[tris][:, :, :2]
                        hit = plan.cut(mat, xy) if plan is not None else zone.tri_hits(xy, R)
                        cut_tris += int(hit.sum())
                        used, tris = _keep_tris(pos, tris, ~hit)
                        if used is None:
                            continue
                        pos, nrm, uv = pos[used], nrm[used], uv[used]
                    if look is not None:
                        look.add(mat, pos, tris)
                    if generic is not None and not zone.empty:      # WEB-3: look materials drawn far from Z
                        t2 = pos[tris][:, :, :2]
                        zx0, zy0, zx1, zy1 = zone.geom.bounds
                        lo2, hi2 = t2.min(axis=1), t2.max(axis=1)
                        if ((hi2[:, 0] < zx0 - scan.FAR_M) | (lo2[:, 0] > zx1 + scan.FAR_M) |
                                (hi2[:, 1] < zy0 - scan.FAR_M) | (lo2[:, 1] > zy1 + scan.FAR_M)).any():
                            far_look.add(mat)
                    lv = None
                    if plan is not None and generic is None and has_maps(amats[mat]) and not amats[mat].get("alphaTest"):
                        lv = plan.levels(pos[tris][:, :, :2])
                    if lv is None or not lv.any():
                        prims.append({"mat": mat, "pos": level_to_gl(pos), "nrm": level_to_gl(nrm), "uv": uv,
                                      "idx": tris.ravel()})
                        used_mats.add(mat)
                    else:
                        for k in sorted(set(lv.tolist())):
                            used, tt = _keep_tris(pos, tris, lv == k)
                            vname = variant_name(mat, k)
                            prims.append({"mat": vname, "pos": level_to_gl(pos[used]), "nrm": level_to_gl(nrm[used]),
                                          "uv": uv[used], "idx": tt.ravel()})
                            used_mats.add(vname)
                            faded_tris += len(tt) if k else 0
                    l2_tris += len(tris)
            prims += base_l2.pop(key, [])
            prims += _generic_prims(gen_l2.pop(key, []), used_mats)
            if prims or (geoms is not None and (2, key[0], key[1]) in geoms.tiles):
                nodes[f"2_{key[0]}_{key[1]}"] = {"lvl": 2, "cell": key,
                                                 "prims": prims if generic is not None else merge_prims(prims)}
        for key in sorted(gen_l2):                       # WEB-3: a generic tile the look level has no tile for
            nodes[f"2_{key[0]}_{key[1]}"] = {"lvl": 2, "cell": key, "prims": _generic_prims(gen_l2[key], used_mats)}
        gen_l2 = {}
        if generic is not None:
            # WEB-3 no revealing marker: a generic material that no look triangle far from Z uses is drawn with the nearest
            # far-used look material of the same textures (only the tint differs); the scanner accepts exactly this alias
            gen_used = {p["mat"] for n in nodes.values() for p in n["prims"] if p.get("gen")}
            alias = generic_alias(gen_used - far_look, far_look, amats, pkg, generic["amats"], generic["pkg"])
            generic["ref"].alias = {}
            for g, m in alias.items():
                generic["ref"].alias.setdefault(m, set()).add(g)
            used_mats = set()
            for n in nodes.values():
                for p in n["prims"]:
                    if p.get("gen"):
                        p["mat"] = alias.get(p["mat"], p["mat"])
                    used_mats.add(p["mat"])
                n["prims"] = merge_prims(n["prims"])
            for m in set(alias.values()):
                msrc.pop(m, None)
        if base_l2:
            raise BuildError("public-base geometry fell outside every L2 tile")
        fac_drop = None
        if facades is not None:                          # INSTR-3: the emitter alone wrote them, all of them left the tiles
            from .facades import FacadeError
            try:
                fac_drop = facades.check_dropped()
            except FacadeError as e:
                raise BuildError(str(e)) from None
            used_mats |= facades.mats
        log(f"L2: {len(nodes)} tiles, {l2_tris} adapter triangles kept")
        for name in sorted(used_mats):
            library[name] = dict(adapter_material(msrc.get(variant_base(name)[0], (amats, pkg))[0][variant_base(name)[0]]),
                                 maps={})
        if look is not None:
            library.update(look.materials())
        # ---- L1: release geometry per 512 m cell
        l1 = {}
        for cls, mat, pos, tris in rel["features"]:
            cen = pos[tris].mean(axis=1)
            keys = np.floor(cen[:, :2] / L1_M).astype(np.int64)
            for key in {tuple(k) for k in keys.tolist()}:
                sel = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
                used, tt = _keep_tris(pos, tris, sel)
                l1.setdefault(key, []).extend(massing_prims(pos[used], tt) if plan is not None and cls == "building"
                                              else [base_prim(mat, pos[used], tt)])
        for key, prims in l1.items():
            nodes[f"1_{key[0]}_{key[1]}"] = {"lvl": 1, "cell": key, "prims": merge_prims(prims)}
            if geoms is not None and geoms.l1:                 # INSTR-4: the whole L1 tile from its object
                geoms.take_prims(1, key, nodes[f"1_{key[0]}_{key[1]}"]["prims"])
                nodes[f"1_{key[0]}_{key[1]}"]["prims"] = []
        # ---- L0: prisms + 16 m ground grid per 2048 m cell
        allpos = np.concatenate([f[2] for f in rel["features"]])
        lo, hi = allpos.min(axis=0), allpos.max(axis=0)
        l0 = {}
        graw = None
        if geoms is not None and geoms.l0:                     # INSTR-4: the grid itself becomes HGRD records
            graw = ground_grid_raw(rel, (lo[0], lo[1], hi[0], hi[1]))
        for mat, P, T in ground_grid(rel, (lo[0], lo[1], hi[0], hi[1]), raw=graw):
            cen = P[T].mean(axis=1)
            keys = np.floor(cen[:, :2] / L0_M).astype(np.int64)
            for key in {tuple(k) for k in keys.tolist()}:
                sel = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
                used, tt = _keep_tris(P, T, sel)
                l0.setdefault(key, []).append(base_prim(mat, P[used], tt))
        for cls, mat, pos, tris in rel["features"]:
            if cls != "building":
                continue
            pr = prism_l0(pos, tris)
            if pr is None:
                continue
            c = pr[0].mean(axis=0)
            l0.setdefault(_cell(c[0], c[1], L0_M), []).extend(massing_prims(*pr) if plan is not None
                                                               else [base_prim(mat, *pr)])
        for key, prims in l0.items():
            nodes[f"0_{key[0]}_{key[1]}"] = {"lvl": 0, "cell": key, "prims": merge_prims(prims)}
            if geoms is not None and geoms.l0:                 # INSTR-4: grid -> HGRD, prisms -> GEOM
                merged = nodes[f"0_{key[0]}_{key[1]}"]["prims"]
                gm = {BASE_PREFIX + m for m in set(graw[3].ravel().tolist()) if m}
                allp = np.concatenate([p["pos"] for p in merged])
                geoms.take_hgrd(key, graw[0], graw[1], graw[2], graw[3], [p for p in merged if p["mat"] in gm], graw[4],
                                all_prims_pos=allp)
                geoms.take_prims(0, key, [p for p in merged if p["mat"] not in gm])
                geoms.baked_step[(0, key[0], key[1])] = float(max((allp.max(axis=0) - allp.min(axis=0)).max(), 1e-3)) / 65535
                nodes[f"0_{key[0]}_{key[1]}"]["prims"] = []

        # ---- encode tiles; scan each BEFORE it is written
        for name, m in library.items():
            m.setdefault("maps", {})
        tex_cache, tex_bytes = {}, 0
        for name in sorted(used_mats):
            bname, k = variant_base(name)
            m_amats, m_pkg = msrc.get(bname, (amats, pkg))
            st = m_amats[bname]["Stages"][0]
            for key, (slot, px) in MAP_KEYS.items():
                if key not in st:
                    continue
                if k:                                       # WEB-2 fade variant: less texture detail nearer the zone
                    if slot == "map":
                        px = min(px, EDGE_COLOUR_PX[k])
                    elif k == 1:
                        px = min(px, 256 if slot == "normalMap" else 128)
                    else:
                        continue
                src = (m_pkg / st[key].lstrip("/")).resolve()
                if not src.is_relative_to(m_pkg.resolve()) or not src.is_file():
                    raise BuildError("texture reference outside the package")
                ck = (str(src), px, bool(library[name]["alpha_test"]) and slot == "map")
                if ck not in tex_cache:
                    data, ext = _encode(src, px, ck[2], slot in ("roughnessMap", "aoMap"))
                    fn = "materials/" + hashlib.sha256(data).hexdigest()[:32] + ext
                    if not (stage / fn).exists():
                        write(stage / fn, data)
                        tex_bytes += len(data)
                    tex_cache[ck] = fn
                library[name]["maps"][slot] = tex_cache[ck]
        scan.scan_library(library, stage)
        index_nodes, blobs, marks = [], {}, {}
        gref = generic["ref"] if generic is not None else None
        for nid in sorted(nodes, key=lambda k: (nodes[k]["lvl"], k)):
            n = nodes[nid]
            if geoms is not None and not any(len(p["idx"]) for p in n["prims"]):     # INSTR-4: no GLB, object only
                index_nodes.append({"id": nid, "lvl": n["lvl"], "err": ERR[n["lvl"]], "bbox": None, "bytes": 0, "raw": 0,
                                    "children": []})
                continue
            glb = gltf.write_tile(n["prims"], library)
            scan.scan_tile(glb, zone, deny, library, nid, gref, marks)
            z = zlib.compress(glb, 9)
            blobs[nid] = z
            allp = np.concatenate([p["pos"] for p in n["prims"]])
            index_nodes.append({"id": nid, "lvl": n["lvl"], "err": ERR[n["lvl"]],
                                "bbox": [round(float(v), 2) for v in list(allp.min(axis=0)) + list(allp.max(axis=0))],
                                "bytes": len(z), "raw": len(glb), "children": []})
        scan.check_markers(marks.get("zone", set()), marks.get("far", set()))
        byid = link_nodes(index_nodes)
        fac_info, fac_files = None, None
        if facades is not None:                          # INSTR-3: objects, identity + budget checks, before the build id
            from . import facades as FC
            have = {tuple(nodes[n["id"]]["cell"]) for n in index_nodes if n["lvl"] == 2}
            try:
                fac_info = facades.write_objects(stage / ".fac_objects", deny, have, log)
            except FC.FacadeError as e:
                raise BuildError(str(e)) from None
            fac_files = FC.site_files(stage) if geoms is None or geoms.fmt == 1 else None
            for (tx, ty), v in sorted(fac_info.items()) if fac_files is not None else ():
                n = byid[f"2_{tx}_{ty}"]
                n["fac"] = {"file": "f/" + v["file"], "root": v["root"], "bytes": v["bytes"], "raw": v["raw"],
                            "origin": v["origin"], "gpu": v["gpu_bytes"]}
                b, fb = n["bbox"], v["bbox_gl"]
                n["bbox"] = fb if b is None else \
                    [round(min(b[i], fb[i]), 2) for i in range(3)] + [round(max(b[i], fb[i]), 2) for i in range(3, 6)]
        geo_info, geo_files = None, None
        obj_info, obj_files = None, None
        if geoms is not None:                            # INSTR-4: objects, identity check, before the build id
            from . import geoms as GM, objects5 as O5
            try:
                if geoms.fmt == 2:
                    from .tilewriter import Writer
                    writer = Writer(stage / ".obj_objects", deny, measure_geometry=True, budget=budget)
                    obj_info = dict(writer.write_tiles(geoms.format2_tiles(stage / ".fac_objects", fac_info)))
                    geo_info = {k: v["geo"] for k, v in obj_info.items() if v["geo"]}
                    geoms.check_report = {"totals": writer.geo_totals}
                    obj_rep = {"totals": writer.obj_totals}
                    log(f"tile objects (format 2): {len(obj_info)}, {sum(v['bytes'] for v in obj_info.values())} bytes (brotli-11)")
                else:
                    geo_info = geoms.write_objects(stage / ".geo_objects", deny, log)
            except (GM.GeomError, O5.ObjectError) as e:
                raise BuildError(str(e)) from None
            geo_files = GM.site_files(stage) if geoms.fmt == 1 else None
            for (lv, tx, ty), v in sorted(geo_info.items()) if obj_info is None else ():
                n = byid.get(f"{lv}_{tx}_{ty}")
                if n is None:
                    raise BuildError("a geometry object has no tile node")
                n["geo"] = {"file": "g/" + v["file"], "root": v["root"], "bytes": v["bytes"], "raw": v["raw"],
                            "origin": v["origin"], "gpu": v["gpu_bytes"]}
                b, fb = n["bbox"], v["bbox_gl"]
                n["bbox"] = fb if b is None else [round(min(b[i], fb[i]), 2) for i in range(3)] + \
                    [round(max(b[i], fb[i]), 2) for i in range(3, 6)]
            if obj_info is not None:
                for key, v in sorted(obj_info.items()):
                    lv, tx, ty = key
                    object_node(key, v, byid[f"{lv}_{tx}_{ty}"])
            if any(n["bbox"] is None for n in index_nodes):
                raise BuildError("a tile has neither a GLB nor an object")
        if obj_info is not None:
            obj_files = O5.site_files(stage, budget=budget)
            if fac_info is not None:
                shutil.rmtree(stage / ".fac_objects")
        # start views (route cameras and overviews kept only when clear of the zone) are part of the build identity
        views = views_fn(lo, hi)
        if not views:
            raise BuildError("no start view is clear of the private zone")
        # Mixed format-2 builds need final GLB pack offsets before naming the directory.
        if obj_info is not None:
            base = ".release"
        else:
            h = hashlib.sha256()
            for nid in sorted(blobs):
                h.update(nid.encode() + hashlib.sha256(blobs[nid]).digest())
            if fac_info is not None:
                for k in sorted(fac_info):
                    h.update(("f/" + fac_info[k]["file"]).encode() + bytes.fromhex(fac_info[k]["sha256"]))
                h.update(json.dumps(fac_files).encode())
            if geo_info is not None:
                for k in sorted(geo_info):
                    h.update(("g/" + geo_info[k]["file"]).encode() + bytes.fromhex(geo_info[k]["sha256"]))
                h.update(json.dumps(geo_files).encode())
            h.update(json.dumps(library, sort_keys=True).encode())
            h.update(json.dumps([views, daylight, short_attribution(doc), DISCLAIMER], sort_keys=True).encode())
            build_id = h.hexdigest()[:16]
            base = f"tiles/{area}/{build_id}"
        packs = {}
        for n in index_nodes:
            if n["id"] not in blobs:                     # INSTR-4: an object-only tile has no GLB and no pack entry
                continue
            b = n["bbox"]
            k = (math.floor((b[0] + b[3]) / 2 / PACK_M), math.floor(-(b[2] + b[5]) / 2 / PACK_M))
            packs.setdefault(k, []).append(n)
            n["file"] = f"t/{n['id']}.glbz"
            if obj_info is not None:
                n["sha256"] = hashlib.sha256(blobs[n["id"]]).hexdigest()
            write(stage / base / n["file"], blobs[n["id"]])
        for k, members in sorted(packs.items()):
            head = {"tiles": {}}
            body, off = [], 0
            hdr_guess = len(json.dumps({"tiles": {m["id"]: [10 ** 9, 10 ** 9] for m in members}}).encode()) + 8
            for m in members:
                head["tiles"][m["id"]] = [hdr_guess + off, len(blobs[m["id"]])]
                m["pack"], m["off"], m["len"] = f"packs/{k[0]}_{k[1]}.o3p", hdr_guess + off, len(blobs[m["id"]])
                body.append(blobs[m["id"]])
                off += len(blobs[m["id"]])
            hj = json.dumps(head, separators=(",", ":")).encode()
            hj = hj + b" " * (hdr_guess - 8 - len(hj))
            write(stage / base / f"packs/{k[0]}_{k[1]}.o3p", b"O3P1" + len(hj).to_bytes(4, "little") + hj + b"".join(body))
        if fac_info is not None and obj_info is None:    # INSTR-3: one object per L2 tile (no pack, no ranges: br)
            (stage / base / "f").mkdir(parents=True, exist_ok=True)
            for v in fac_info.values():
                (stage / ".fac_objects" / v["file"]).rename(stage / base / "f" / v["file"])
            (stage / ".fac_objects").rmdir()
        if geo_info is not None and obj_info is None:    # INSTR-4: one object per tile, brotli encoded
            (stage / base / "g").mkdir(parents=True, exist_ok=True)
            for v in geo_info.values():
                (stage / ".geo_objects" / v["file"]).rename(stage / base / "g" / v["file"])
            (stage / ".geo_objects").rmdir()
        if obj_info is not None:                         # INSTR-5: one object per tile, brotli encoded
            (stage / base / O5.DIR).mkdir(parents=True, exist_ok=True)
            for v in obj_info.values():
                (stage / ".obj_objects" / v["file"]).rename(stage / base / O5.DIR / v["file"])
            (stage / ".obj_objects").rmdir()
        index = {"schema": "o3e.web.index", "version": 1, "build": None, "area": area,
                 "axes": "glTF (x, y, z) = (east, up, -north) metres, level frame",
                 "roots": [n["id"] for n in index_nodes if n["lvl"] == 0], "nodes": index_nodes, "views": views,
                 "sun": {k: daylight["sun"][k] for k in ("elevation_deg", "azimuth_deg")}
                 if daylight else {"elevation_deg": 48.0, "azimuth_deg": 215.0},
                 "attribution": short_attribution(doc), "disclaimer": DISCLAIMER, "materials": "materials.json"}
        if fac_info is not None and obj_info is None:
            index["requires"] = [FC.REQUIRES]
            index["facades"] = FC.index_block(fac_files)
        if geo_info is not None and obj_info is None:
            index["requires"] = index.get("requires", []) + [GM.REQUIRES]
            index["geoms"] = GM.index_block(geoms.classes, geo_files)
        materials = json.dumps(library, separators=(",", ":"), sort_keys=True).encode()
        if obj_info is not None:
            index["requires"] = [O5.REQUIRES]
            index["objects"] = O5.index_block(geoms.classes, obj_files, any(v["fac"] for v in obj_info.values()))
            latest = seal_objects(index, materials, frame, crs_epsg, daylight)
            build_id = latest["build"]
            base = f"tiles/{area}/{build_id}"
            (stage / base).parent.mkdir(parents=True, exist_ok=True)
            (stage / ".release").rename(stage / base)
        else:
            latest = {"build": build_id}
            index["build"] = build_id
        write(stage / base / "materials.json", materials)
        write(stage / base / "index.json", json.dumps(index, separators=(",", ":")))
        if obj_info is not None and frame_rec is not None:
            write(stage / base / frame_record.NAME, frame_record.record_bytes(frame_rec))
        # reader shell, vendored three.js r147, credits
        for f in STATIC:
            write(stage / f, (HERE / "static" / f).read_bytes())
        for name, src in THREE_FILES.items():
            write(stage / "vendor" / name, (Path(three_dir) / src).read_bytes())
        write(stage / "LICENSE.txt", (REPO / "LICENSE").read_bytes())
        cdoc = {k: v for k, v in doc.items() if k not in ("sources",)}
        write(stage / "credits.json", json.dumps(cdoc, indent=1, sort_keys=True))
        write(stage / "credits/index.html", credits_html(doc, {"area": area_title, "build": build_id}))
        if sorted(logos or {}) != sorted(x["name"] for x in doc.get("logos") or []):
            raise BuildError("the credits page names logos that were not loaded (load_logos)")
        for name, data in sorted((logos or {}).items()):          # WEB-5: required brand marks (Terms s.11)
            write(stage / "credits" / name, data)
        if obj_info is not None:
            # Mixed builds assigned GLB offsets before the manifest ID was known.
            expected = {name.replace(".release/", base + "/", 1) if name.startswith(".release/") else name: sha
                        for name, sha in expected.items()}
            expected.update(obj_files)
            reused = object_store.prepare(out, stage, index, latest, expected, budget)
        write(stage / f"tiles/{area}/latest.json", json.dumps(latest))
        stats = scan.scan_site(stage, zone, deny, generic=gref, budget=budget,
                               expected_base=stage / base if budget else None)
        if obj_info is not None:
            transaction.publish(expected)
        else:
            from .object_store import install_legacy
            install_legacy(stage, out)
    sizes = {lv: sum(n["bytes"] for n in index_nodes if n["lvl"] == lv) for lv in (0, 1, 2)}
    return {"status": "OK", "build": build_id, "site": str(out), "tiles": {lv: sum(1 for n in index_nodes if n["lvl"] == lv)
            for lv in (0, 1, 2)}, "tile_bytes": sizes, "texture_bytes": tex_bytes, "textures": len(set(tex_cache.values())),
            "materials": len(library), "adapter_triangles_cut": cut_tris, "packs": len(packs), "scan": stats,
            "zone_buildings_as_base": len(inb), "zone_edge": zone_edge,
            "edge_massing_buildings": plan.massing if plan is not None else 0, "edge_faded_triangles": faded_tris,
            **({"zone_core": "generic", "generic_triangles": gen_tris, "generic_alias": dict(sorted(alias.items()))}
               if generic is not None else {}),
            **({"facades": {"objects": len(fac_info), "object_bytes": sum(v["bytes"] for v in fac_info.values()),
                            "object_raw_bytes": sum(v["raw"] for v in fac_info.values()), "dropped": fac_drop,
                            "check": {k: facades.check_report[k] for k in ("identity", "totals", "budget")}}}
               if fac_info is not None else {}),
            **({"geoms": {"classes": list(geoms.classes), "objects": len(geo_info),
                          "object_bytes": sum(v["bytes"] for v in geo_info.values()),
                          "object_raw_bytes": sum(v["raw"] for v in geo_info.values()),
                          "by_level": {lv: sum(v["bytes"] for k, v in geo_info.items() if k[0] == lv) for lv in (0, 1, 2)},
                          "taken_triangles": dict(sorted(geoms.taken.items())),
                          "check": geoms.check_report["totals"]}} if geo_info is not None else {}),
            **({"objects": {"format": 2, "objects": len(obj_info), "object_bytes": sum(v["bytes"] for v in obj_info.values()),
                            "object_raw_bytes": sum(v["raw"] for v in obj_info.values()),
                            "by_level": {lv: sum(v["bytes"] for k, v in obj_info.items() if k[0] == lv) for lv in (0, 1, 2)},
                            "reused": len(reused), "check": obj_rep["totals"]}} if obj_info is not None else {}),
            "seconds": round(time.time() - t0, 1)}


def _generic_prims(parts: list, used_mats: set) -> list:
    out = []
    for mat, pos, nrm, uv, tt in parts:
        out.append({"mat": mat, "pos": level_to_gl(pos), "nrm": level_to_gl(nrm), "uv": uv, "idx": tt.ravel(), "gen": True})
        used_mats.add(mat)
    return out


def generic_alias(zone_only: set, far: set, amats: dict, pkg, gamats: dict, gpkg) -> dict:
    """WEB-3: generic material -> the far-used look material with the same texture files (same alpha and sidedness) and
    the nearest base colour factor; fallback: same name family up to the wall palette (`o3e_v_lib_wall_`) by nearest
    colour. No candidate: not remapped (the marker scan then refuses the site)."""
    dig = {}

    def d(name, mats, pk):
        if (name, id(mats)) not in dig:
            dig[(name, id(mats))] = json.dumps(_map_digests(mats[name], pk), sort_keys=True)
        return dig[(name, id(mats))]

    def col(m):
        return np.asarray(m["Stages"][0].get("baseColorFactor", [1, 1, 1, 1])[:3], np.float64)

    out = {}
    far_look = sorted(m for m in far if m in amats and not m.startswith(BASE_PREFIX))
    for g in sorted(zone_only):
        gm, gsrc = (amats[g], (amats, pkg)) if g in amats else (gamats[g], (gamats, gpkg))
        key = (bool(gm.get("alphaTest")), bool(gm.get("doubleSided")))
        same = [m for m in far_look if (bool(amats[m].get("alphaTest")), bool(amats[m].get("doubleSided"))) == key
                and d(m, amats, pkg) == d(g, *gsrc)]
        if not same and g.startswith("o3e_v_lib_wall_"):
            same = [m for m in far_look if m.startswith("o3e_v_lib_wall_") and
                    (bool(amats[m].get("alphaTest")), bool(amats[m].get("doubleSided"))) == key]
        if same:
            out[g] = min(same, key=lambda m: (float(((col(amats[m]) - col(gm)) ** 2).sum()), m))
    return out


def _map_digests(m: dict, pkg: Path) -> dict:
    """texture slot -> sha256 of the file (two levels name the same texture by different paths)"""
    st = m["Stages"][0]
    out = {}
    for key in MAP_KEYS:
        if key in st:
            src = (Path(pkg) / st[key].lstrip("/")).resolve()
            out[key] = hashlib.sha256(src.read_bytes()).hexdigest() if src.is_file() else None
    return out


def start_views(build_dir: Path, lo, hi, zone: Zone) -> list:
    """overview from the harbour side plus the route cameras; each must keep BOOKMARK_CLEAR_M from Z (eye and target)"""
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    cand = [{"name": "Overview", "target": [cx, cy, 5.0], "eye": [cx + 120, lo[1] - 380, 320.0]},
            {"name": "Overview east", "target": [cx + 100, cy - 200, 0.0], "eye": [hi[0] + 45, cy - 100, 150.0]}]
    cams = _json(build_dir / "cameras.json").get("cameras", []) if (build_dir / "cameras.json").is_file() else []
    for c in cams:
        p, d = c["position"], c["direction"]
        cand.append({"name": "Street", "eye": [p[0], p[1], p[2] + 0.5],
                     "target": [p[0] + 40 * d[0], p[1] + 40 * d[1], p[2]]})
    out, street = [], 0
    for v in cand:
        if zone.point_clear(*v["eye"][:2]) and zone.point_clear(*v["target"][:2]):
            if v["name"] == "Street":
                street += 1
                v["name"] = f"Street {street}"
            out.append({"name": v["name"], "eye": [round(x, 2) for x in v["eye"]],
                        "target": [round(x, 2) for x in v["target"]]})
    return out
