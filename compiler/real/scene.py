"""Scene composition for one region (RD New / NAP working space -> SceneFeature list).

Ownership rule (ONE mechanism, replaces "drape everything on terrain"): for every BGT relative level L, the level's
current polygons form a planar partition resolved by an explicit class PRECEDENCE (higher precedence keeps its area,
lower precedence is trimmed; trimmed area recorded per feature). Each partition piece is one surface owned by exactly one
feature. Level-0 surfaces sample the single ground field (terrain.Field) or the recorded water level. Level >= 1 surfaces
are stacked decks whose Z comes from a documented INFERRED rule (plateau per level, ramps from landings, clamped to stay at
least min_gap above everything below). Different levels may overlap in XY but never at coincident Z (validated later).
Ground not covered by any level-0 BGT polygon becomes one 'ground_unclassified' feature.

Evidence (ADR-reassessment 1b): every feature carries an assertion vector {footprint, height, surface}, each with its
own kind, and the feature kind is the MEET (weakest) of them, with no thresholds. A draped surface's height is OBSERVED
only if NO vertex depends on a void-filled or graded field node (any weight > 0 -> INFERRED). Extruded buildings have an
inferred surface (flat roof, vertical walls, DTM base), so they are INFERRED even with an observed 3D BAG height. A
declared crossing has an OBSERVED order (relatieveHoogteligging) and an INFERRED clearance (compiler policy), so the
relation is INFERRED. Water surfaces (configured level), decks (rule), piers and bank walls are INFERRED.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
import shapely

from ..observations import Kind, Provenance, Relation, meet
from . import meshing
from ..ownership_exact import DEFAULT_POLICY
from .sources import load_3dbag, load_bgt, load_dtm, load_nwb, open_input
from .terrain import TERRAIN_VERSION, build_field

SCENE_VERSION = "scene@1"
LINE_CLASSES = ("road_centerline",)       # polyline features: not surface claims

# Evidence effect of every processing step used by the real path (terms.py gate; a floor, never an upgrade).
STEP_EVIDENCE = {
    "ahn-dtm": "PRESERVES", "bgt-ogc": "PRESERVES", "nwb-ogc": "PRESERVES", "3dbag-cityjson": "PRESERVES",
    "terrain-field": "PRESERVES",          # void-filled / graded nodes downgrade the height assertion (any weight > 0)
    "scene": "PRESERVES", "drape-cell-*": "PRESERVES", "drape-line": "PRESERVES", "extrude-lod1": "INFERS",
    "b3_h_dak_70p": "PRESERVES", "crossing-from-relatieveHoogteligging": "PRESERVES", "contrib:*": "PRESERVES",
    "drop-degenerate-tris": "PRESERVES",   # removes ONLY triangles that are exactly degenerate in the shipped quanta
    "clearance-policy": "INFERS",          # the crossing clearance value is the compiler's guarantee, not measured
    "water-flat": "INFERS", "bank-wall": "INFERS", "pier-prism": "INFERS", "deck-z-rule": "INFERS",
    "deck-underside": "INFERS", "bbox-minus-bgt-level0": "INFERS",
    "step-lattice": "INFERS", "shore-rule": "PRESERVES",   # shore raise downgrades the height assertion per vertex              # flat tops on the 2T lattice, > T above their ring ground (exact gate rule)
}
DERIVED_SOURCE = "o3e.derived"

# precedence: lower number wins inside one level
PRECEDENCE = {"bgt_pand": 0, "bgt_overbruggingsdeel:pier": 1, "bgt_overigbouwwerk": 2, "bgt_wegdeel": 3,
              "bgt_ondersteunendwegdeel": 4, "bgt_waterdeel": 5, "bgt_scheiding_vlak": 6, "bgt_onbegroeidterreindeel": 7,
              "bgt_begroeidterreindeel": 8, "bgt_kunstwerkdeel_vlak": 9, "bgt_overbruggingsdeel": 10}
TRANSPORT = {"bgt_wegdeel", "bgt_ondersteunendwegdeel", "bgt_onbegroeidterreindeel", "bgt_overbruggingsdeel"}
ROADLIKE = {"bgt_wegdeel", "bgt_ondersteunendwegdeel"}
CARRIAGEWAY = ("rijbaan", "ov-baan")     # elevated->elevated landings only via carriageway continuity (not stairs/footways)


@dataclass
class SceneFeature:
    source_id: str
    key: str
    cls: str
    kind: Kind
    verts: np.ndarray          # (n,3) RD x, RD y, NAP z (metres, float64)
    tris: np.ndarray           # (m,3) int64; empty for line features
    attrs: dict
    prov: Provenance
    lines: bool = False        # True: verts are an ordered polyline (no triangles)
    fp: object = None          # XY footprint of the surface triangles when known exactly (partition piece)
    assertions: tuple = ()     # ((name, Kind), ...) footprint/height/surface; kind == meet(assertions)


@dataclass
class Piece:
    inp: str                   # input name (bgt_wegdeel ...) or role
    rec: object                # VectorRecord
    level: int
    geom: object               # owned area after precedence
    trimmed_m2: float = 0.0
    comp: int = -1
    faces: object = None       # conforming arrangement faces owned by this piece (meshing.conform_partition)
    src: object = None         # the candidate's source polygon (before precedence trimming)


def material_of(inp: str, p: dict) -> tuple:
    f = (p.get("functie") or "").lower()
    fv = (p.get("fysiek_voorkomen") or "").lower()
    if inp == "bgt_wegdeel":
        if "fietspad" in f:
            return "road", "bike_path"
        if "voetpad" in f or "voetganger" in f or "trap" in f or "woonerf" in f:
            return "road", "pavement"
        if "ov-baan" in f:
            return "road", "transit_lane"
        if "parkeer" in f:
            return "road", "parking"
        if "spoor" in f:
            return "road", "rail_bed"
        return "road", "asphalt"
    if inp == "bgt_ondersteunendwegdeel":
        return "road_verge", "verge_grass" if "groen" in fv or "gras" in fv else "verge"
    if inp == "bgt_begroeidterreindeel":
        return "terrain", "vegetation" if any(s in fv for s in ("bos", "struik", "houtig")) else "grass"
    if inp == "bgt_onbegroeidterreindeel":
        if "zand" in fv:
            return "terrain", "sand"
        if "erf" in fv:
            return "terrain", "yard"
        if "verhard" in fv or "verharding" in fv:
            return "terrain", "paved"
        return "terrain", "bare"
    if inp == "bgt_waterdeel":
        return "water", "water"
    if inp == "bgt_pand":
        return "building", "building"
    if inp == "bgt_scheiding_vlak":
        return "structure", "wall"
    if inp in ("bgt_kunstwerkdeel_vlak", "bgt_overigbouwwerk"):
        return "structure", "structure"
    raise ValueError(inp)


def combine_prov(base: Provenance, extra: list, steps: tuple, vintage: str | None = None) -> Provenance:
    """Primary-source provenance plus every contributing source's licence/attribution (SPDX 'AND' expression), so a
    licence audit of the feature sees all terms (e.g. CC-BY-4.0 of 3D BAG heights)."""
    lic = sorted({base.licence_id} | {e.licence_id for e in extra})
    att = sorted({base.attribution} | {e.attribution for e in extra})
    contrib = ",".join(sorted({e.source_id + "@" + e.source_version.split("; ")[-1][:19] for e in extra}))
    proc = base.processing + tuple(steps) + ((f"contrib:{contrib}@1",) if contrib else ())
    terms = tuple(sorted(set(base.terms).union(*(e.terms for e in extra))))
    return Provenance(base.source_id, base.source_version, vintage or base.vintage, base.retrieved,
                      " AND ".join(lic), " | ".join(att), proc, terms)


def _rep_points(geoms):
    return shapely.point_on_surface(np.asarray(geoms, dtype=object))


class SceneBuilder:
    def __init__(self, region: dict, data_root):
        self.region = region
        self.P = region["params"]
        b = region["bbox_rd_mm"]
        self.bbox = tuple(v / 1000.0 for v in b)
        self.data_root = data_root
        self.inputs = {n: open_input(n, s, data_root) for n, s in sorted(region["inputs"].items())}
        self.report = {"inputs": {}, "dropped": {}, "notes": []}

    # ---- loading -------------------------------------------------------------------------------------------------
    def load(self):
        self.vec = {}
        for n, inp in self.inputs.items():
            if inp.kind == "bgt":
                recs, rep = load_bgt(inp, self.bbox)
            elif inp.kind == "nwb":
                recs, rep = load_nwb(inp, self.bbox)
            elif inp.kind == "3dbag":
                self.heights, rep = load_3dbag(inp)
                self.report["inputs"][n] = rep.to_record()
                continue
            elif inp.kind == "raster":
                self.dtm = load_dtm(inp, self.bbox)
                self.report["inputs"][n] = {"nodata_share_permille": self.dtm.nodata_share_permille}
                continue
            else:
                raise ValueError(inp.kind)
            self.vec[n] = recs
            self.report["inputs"][n] = rep.to_record()

    def prov(self, name, rec=None, steps=()):
        return self.inputs[name].provenance(vintage=(rec.vintage if rec is not None and rec.vintage else None),
                                            steps=steps)

    # ---- partition -------------------------------------------------------------------------------------------------
    def _partition(self, cands, layers=()):
        """cands: [(precedence, inp, rec, geom)] -> [Piece] (one planar partition of conforming faces).

        ONE mechanism: meshing.conform_partition nodes all candidate boundaries + the field grid on the 1 mm lattice;
        each face belongs to the highest-precedence candidate containing it, so pieces never overlap (no area
        threshold decides an overlap) and neighbours share exact boundary vertices. Pieces whose owned area is below
        min_area_mm2 (construction policy) release their faces to the level's unowned remainder."""
        cands = sorted(cands, key=lambda c: (c[0], c[1], c[2].key))
        geoms = np.array([shapely.make_valid(c[3]) for c in cands], dtype=object)
        res = meshing.conform_partition(geoms, self.bbox, self.P["drape_cell_mm"] / 1000.0, layers=layers)
        owner, faces = res[0], res[1]
        self._layer_faces = [[faces[lo == i] for i in range(len(lay))] for lay, lo in zip(layers, res[2])] \
            if layers else []
        pieces = []
        min_area = self.P["min_area_mm2"] / 1e6
        order = np.argsort(owner, kind="stable")
        bounds = np.searchsorted(owner[order], np.arange(len(cands) + 1))
        released = [faces[owner < 0]]
        for i, (pr, inp, rec, g) in enumerate(cands):
            fi = order[bounds[i]:bounds[i + 1]]
            own = shapely.coverage_union_all(faces[fi]) if len(fi) else shapely.Polygon()
            if own.is_empty or own.area < min_area:
                self.report["dropped"].setdefault("trimmed_away_or_sliver", 0)
                self.report["dropped"]["trimmed_away_or_sliver"] += 1
                released.append(faces[fi])
                continue
            pieces.append(Piece(inp, rec, rec.level, own, max(0.0, g.area - own.area), faces=faces[np.sort(fi)],
                                src=geoms[i]))
        self._unowned = np.concatenate(released) if released else np.zeros(0, dtype=object)
        return pieces

    def partition_levels(self):
        by_level = {}
        skipped = {}
        for n in sorted(self.vec):
            if not n.startswith("bgt_"):
                continue
            for r in self.vec[n]:
                if r.geom.area <= 0:
                    continue
                if n == "bgt_tunneldeel" or r.level < 0:
                    skipped[n] = skipped.get(n, 0) + 1       # underground: not modelled in M1-a
                    continue
                if n == "bgt_pand" and r.level != 0:
                    skipped["bgt_pand(level!=0)"] = skipped.get("bgt_pand(level!=0)", 0) + 1
                    continue
                key = n
                if n == "bgt_overbruggingsdeel" and r.level == 0:
                    key = "bgt_overbruggingsdeel:pier"
                by_level.setdefault(r.level, []).append((PRECEDENCE[key], n, r, r.geom))
        self.report["dropped"]["underground_or_unsupported_level"] = dict(sorted(skipped.items()))
        self.levels, self.unowned = {}, {}
        for L, c in sorted(by_level.items()):
            self.levels[L] = self._partition(c)
            self.unowned[L] = self._unowned

    # ---- ground ------------------------------------------------------------------------------------------------------
    def build_ground(self):
        L0 = self.levels.get(0, [])
        roads = [p.geom for p in L0 if p.inp in ("bgt_wegdeel",)]
        road_union = shapely.union_all(np.array(roads, dtype=object)) if roads else None
        self.field = build_field(self.dtm, self.bbox, self.P["drape_cell_mm"] / 1000.0, road_union,
                                 self.P["road_grading_window_cells"])
        water = [p.geom for p in L0 if p.inp == "bgt_waterdeel"]
        self.water_union = shapely.union_all(np.array(water, dtype=object)) if water else shapely.Polygon()
        shapely.prepare(self.water_union)
        self.wl = self.P["water_level_nap_mm"] / 1000.0
        self._unowned = self.unowned.get(0, np.zeros(0, dtype=object))
        self.set_shore([p for p in L0 if p.inp == "bgt_waterdeel"],
                       [p for p in L0 if p.inp not in ("bgt_waterdeel", "bgt_pand", "bgt_overbruggingsdeel")], self.wl)
        valid = self.dtm.z[np.isfinite(self.dtm.z)]
        self.g_ref = float(np.median(valid))
        self.report["ground"] = {"field_nodes": int(self.field.z.size), "field_inferred_nodes": int(self.field.inferred.sum()),
                                 "field_graded_nodes": int(self.field.graded.sum()),
                                 "g_ref_mm": int(round(self.g_ref * 1000)), "water_level_mm": self.P["water_level_nap_mm"]}

    def level0_upper(self, x, y):
        """Clamp reference for stacked surfaces: >= every EMITTED level-0 surface (draped or water) near (x, y),
        including ground raised by the shore rule (M1-R03)."""
        return np.maximum(np.maximum(self.field.upper(x, y), self.wl), self.shore_upper(x, y))

    def level0_z(self, x, y):
        z = self.field.sample(x, y)
        inw = shapely.contains_xy(self.water_union, x, y)
        return np.where(inw, self.wl, z)

    # ---- elevated decks -------------------------------------------------------------------------------------------------
    def build_decks(self):
        gap = self.P["min_gap_mm"] / 1000.0
        rise = self.P["level_rise_mm"] / 1000.0
        slope = self.P["ramp_slope_permille"] / 1000.0
        L0 = self.levels.get(0, [])
        land = [p for p in L0 if p.inp in TRANSPORT]
        land_geoms = np.array([p.geom for p in land], dtype=object)
        land_tree = shapely.STRtree(land_geoms) if len(land) else None
        self.comps = []               # dicts: level, geom, zfn
        for L in sorted(k for k in self.levels if k >= 1):
            pieces = self.levels[L]
            u = shapely.union_all(np.array([p.geom for p in pieces], dtype=object))
            parts = sorted(shapely.get_parts(u), key=lambda g: (round(g.bounds[0], 3), round(g.bounds[1], 3)))
            base_idx = len(self.comps)
            for g in parts:
                self.comps.append(self._make_comp(L, g, land, land_geoms, land_tree, gap, rise, slope))
            reps = _rep_points([p.geom for p in pieces])
            for p, rp in zip(pieces, reps):
                for ci in range(base_idx, len(self.comps)):
                    if self.comps[ci]["geom"].buffer(1e-6).contains(rp):
                        p.comp = ci
                        break
                if p.comp < 0:
                    raise RuntimeError("piece without component")

    def _make_comp(self, L, g, land, land_geoms, land_tree, gap, rise, slope):
        ring = shapely.segmentize(shapely.boundary(g), 2.0)
        pts = shapely.get_coordinates(ring)
        nb = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
        nrm = np.stack([nb[:, 1], -nb[:, 0]], axis=1)
        ln = np.hypot(nrm[:, 0], nrm[:, 1])
        ok = ln > 0
        nrm[ok] /= ln[ok, None]
        p_a, p_b = pts + 0.5 * nrm, pts - 0.5 * nrm
        a_out = ~shapely.contains_xy(g, p_a[:, 0], p_a[:, 1])
        p_out = np.where(a_out[:, None], p_a, p_b)
        p_in = np.where(a_out[:, None], p_b, p_a)
        lz, lxy = [], []
        # A landing is a boundary point where a ROAD piece of this deck continues, with the same BGT functie, into a
        # lower-level road piece that ends at the deck edge (does not continue underneath). Lateral edges over quays
        # (different functie, or the lower piece continues under the deck) are not landings.
        own = self.levels[L]
        own_geoms = np.array([q.geom for q in own], dtype=object)
        own_tree = shapely.STRtree(own_geoms)
        oi_pt, oi_piece = own_tree.query(shapely.points(p_in), predicate="intersects")
        in_fun = {}
        for a, b in zip(oi_pt, oi_piece):
            q = own[b]
            if q.inp in ROADLIKE:
                in_fun.setdefault(int(a), set()).add((q.inp, q.rec.props.get("functie", "")))

        def lower_hits(pieces, geoms, tree, carriageway_only=False):
            hits = []
            if tree is None:
                return hits
            for pi, li in zip(*tree.query(shapely.points(p_out), predicate="intersects")):
                q = pieces[li]
                if q.inp not in ROADLIKE or int(pi) not in in_fun:
                    continue
                fun = q.rec.props.get("functie", "")
                if (q.inp, fun) not in in_fun[int(pi)]:
                    continue
                if carriageway_only and not any(s in fun.lower() for s in CARRIAGEWAY):
                    continue
                if shapely.contains_xy(geoms[li], p_in[pi, 0], p_in[pi, 1]):
                    continue
                hits.append((int(pi), q))
            return hits
        for pi, q in lower_hits(land, land_geoms, land_tree):
            lxy.append(pts[pi])
            lz.append(float(self.field.sample(p_out[pi, 0:1], p_out[pi, 1:2])[0]))
        for LL in sorted(k for k in self.levels if 1 <= k < L):
            lp = self.levels[LL]
            lg = np.array([q.geom for q in lp], dtype=object)
            for pi, q in lower_hits(lp, lg, shapely.STRtree(lg), carriageway_only=True):
                c = self.comps[q.comp]
                lxy.append(pts[pi])
                lz.append(float(c["zfn"](p_out[pi, 0:1], p_out[pi, 1:2])[0]))
        plateau = self.g_ref + rise * L
        lower = [c for c in self.comps if c["level"] < L and c["geom"].intersects(g)]
        if lxy:
            # dedupe by 1 mm lattice, deterministic
            arr = np.column_stack([np.asarray(lxy), np.asarray(lz)])
            q = np.rint(arr * 1000).astype(np.int64)
            _, ui = np.unique(q, axis=0, return_index=True)
            arr = arr[np.sort(ui)]
        else:
            arr = np.zeros((0, 3))
        level0_z = self.level0_upper
        water, wl, water_clear = self.water_union, self.wl, rise * L     # clearance cone over water (ESTIMATE rule)

        def zfn(x, y, arr=arr, plateau=plateau, lower=lower):
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            z = np.full(x.shape, plateau)
            for k0 in range(0, len(arr), 256):
                a = arr[k0:k0 + 256]
                d = np.hypot(x[:, None] - a[None, :, 0], y[:, None] - a[None, :, 1])
                z = np.minimum(z, (a[None, :, 2] + slope * d).min(axis=1))
            if water_clear > 0 and not water.is_empty:
                dw = shapely.distance(shapely.points(x, y), water)
                z = np.maximum(z, np.minimum(plateau, wl + water_clear - slope * dw))
            z = np.maximum(z, level0_z(x, y) + gap)
            for c in lower:
                inside = shapely.intersects_xy(c["geom"], x, y)
                if inside.any():
                    z = np.where(inside, np.maximum(z, c["zfn"](x, y) + gap), z)
            return z
        return {"level": L, "geom": g, "zfn": zfn, "landings": int(len(arr)), "plateau_mm": int(round(plateau * 1000))}

    def deck_ceiling(self, geom):
        """Lowest admissible top for a level-0 structure under elevated decks (None if no deck overlaps).

        Exact over the EMITTED deck meshes (decks are composed first): a planar triangle's minimum is at a vertex, so
        the minimum vertex height of every non-vertical deck triangle meeting the footprint bounds the deck there.
        Bridges carry their own underside mesh (top <= underside - gap); other decks are slabs (top <= surface -
        thickness - gap)."""
        if getattr(self, "_deck_index", None) is None:
            t = self.P["deck_thickness_mm"] / 1000.0
            g2 = self.P["min_gap_mm"] / 1000.0
            polys, vals = [], []
            for v, tri, is_bridge in getattr(self, "_deck_meshes", ()):
                if not len(tri):
                    continue
                a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
                cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
                m = cr != 0
                polys.append(shapely.polygons(np.stack([a[m, :2], b[m, :2], c[m, :2], a[m, :2]], axis=1)))
                vals.append(np.minimum(np.minimum(a[m, 2], b[m, 2]), c[m, 2]) - g2 - (0.0 if is_bridge else t))
            polys = np.concatenate(polys) if polys else np.zeros(0, dtype=object)
            self._deck_index = (shapely.STRtree(polys) if len(polys) else None, polys,
                                np.concatenate(vals) if vals else np.zeros(0))
        tree, polys, vals = self._deck_index
        if tree is None:
            return None
        hit = tree.query(geom, predicate="intersects")
        return float(vals[hit].min()) if len(hit) else None

    def step_level(self, z, gmax, cap=None):
        """Construction rule for flat tops beside other owners (ADR-reassessment 1a.5): a top sits on a 2T lattice
        (adjacent tops are equal or differ by >= 2T) and more than T above every ground vertex of its ring, so no
        shared edge has a step 0 < |dz| <= T (which the exact gate rejects). cap lowers to the lattice level below;
        None -> no admissible level (the structure is dropped)."""
        res = self.step_level_rule(z, gmax, cap)
        return None if res is None else res[0]

    def step_level_rule(self, z, gmax, cap=None):
        """step_level plus the rule that decided the edit (M1-R03): 'step_lattice_round' (nearest 2T lattice level,
        |edit| <= T by construction: the declared rounding bound), 'step_ground_lift' (raised to the lowest lattice
        level > T above ring ground: unbounded, an explicit construction choice), 'step_cap' (lowered to the lattice
        level below the cap)."""
        T = DEFAULT_POLICY.coincide_mm
        s = 2 * T
        need = int(np.ceil(gmax * 1000.0)) + T + 1
        r = int(np.floor(z * 1000.0 / s + 0.5)) * s
        rule = "step_lattice_round"
        if r < need:
            r, rule = -(-need // s) * s, "step_ground_lift"
        if cap is not None and r > cap * 1000.0:
            r, rule = int(np.floor(cap * 1000.0 / s)) * s, "step_cap"
            if r < need:
                return None
        return r / 1000.0, rule

    def set_shore(self, water_pieces, other_pieces, wl):
        """Shore rule (ADR-reassessment 1a.5): a ground vertex shared with a water surface lies more than T above the
        water level, so no shoreline edge fades from a 0 step (which the exact gate rejects). Records the lattice keys
        of every vertex shared by a water face and a non-water level-0 face."""
        def keys(pieces):
            fs = [p.faces for p in pieces if p.faces is not None and len(p.faces)]
            if not fs:
                return np.zeros(0, np.int64)
            c = shapely.get_coordinates(shapely.boundary(np.concatenate(fs)))
            kx, ky = meshing.lattice_key(c[:, 0], c[:, 1])
            return np.unique(kx * (1 << 32) + ky)
        rest = [self._unowned] if len(getattr(self, "_unowned", ())) else []
        other = keys(other_pieces)
        if rest:
            c = shapely.get_coordinates(shapely.boundary(rest[0]))
            kx, ky = meshing.lattice_key(c[:, 0], c[:, 1])
            other = np.union1d(other, kx * (1 << 32) + ky)
        self._shore = np.intersect1d(keys(water_pieces), other)
        self._shore_z = wl + (DEFAULT_POLICY.coincide_mm + 1) / 1000.0
        # field cells touched by a shore vertex (a vertex on a cell edge/corner touches every adjacent cell): draped
        # triangles never leave their grid cell, so only these cells can carry raised ground
        f = self.field
        fs = [p.faces for p in water_pieces if p.faces is not None and len(p.faces)]
        c = shapely.get_coordinates(shapely.boundary(np.concatenate(fs))) if fs else np.zeros((0, 2))
        kx, ky = meshing.lattice_key(c[:, 0], c[:, 1])
        on = np.isin(kx * (1 << 32) + ky, self._shore)
        sx, sy = c[on, 0], c[on, 1]
        cells = set()
        for dx in (-1e-6, 1e-6):
            for dy in (-1e-6, 1e-6):
                ci = np.floor((sx + dx - f.x0) / f.cell).astype(np.int64)
                cj = np.floor((sy + dy - f.y0) / f.cell).astype(np.int64)
                cells.update((ci * (1 << 32) + cj).tolist())
        self._shore_cells = np.array(sorted(cells), np.int64)

    def shore_upper(self, x, y):
        """Upper bound of shore-raised ground at (x, y): the shore height inside a cell touched by a shore vertex."""
        sc = getattr(self, "_shore_cells", None)
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        if sc is None or not len(sc):
            return np.full(x.shape, -np.inf)
        f = self.field
        c = np.floor((x - f.x0) / f.cell).astype(np.int64) * (1 << 32) + np.floor((y - f.y0) / f.cell).astype(np.int64)
        return np.where(np.isin(c, sc), self._shore_z, -np.inf)

    def ground_z(self, x, y):
        """Height of every draped level-0 ground surface: the field, raised to the shore level on shoreline vertices
        (one pointwise function, so shared vertices of neighbouring owners get identical heights)."""
        z = self.field.sample(x, y)
        sh = getattr(self, "_shore", None)
        if sh is not None and len(sh):
            kx, ky = meshing.lattice_key(x, y)
            on = np.isin(kx * (1 << 32) + ky, sh)
            z = np.where(on, np.maximum(z, self._shore_z), z)
        return z

    def ring_ground_max(self, geom):
        pts = np.concatenate(meshing.rings_of(geom))
        g = float(self.ground_z(pts[:, 0], pts[:, 1]).max())
        if not self.water_union.is_empty and shapely.intersects(self.water_union, geom.buffer(0.01)):
            g = max(g, self.wl)
        return g

    def deck_under_ok(self, x, y, ztop):
        gap = self.P["min_gap_mm"] / 1000.0
        t = self.P["deck_thickness_mm"] / 1000.0
        zb = ztop - t
        ok = zb >= self.level0_upper(x, y) + gap          # level0_upper includes emitted shore heights
        return zb, ok

    # ---- features ----------------------------------------------------------------------------------------------------------
    def z_kind(self, verts, shore=False):
        """Height evidence = meet over every vertex: OBSERVED only if no vertex depends on a void-filled or graded
        field node or was raised by the shore rule (any weight > 0 -> INFERRED; no share threshold). pm = permille
        of such vertices (information)."""
        if not len(verts):
            return Kind.INFERRED, 1000
        w = self.field.inferred_weight(verts[:, 0], verts[:, 1]) + self.field.graded_weight(verts[:, 0], verts[:, 1])
        if shore:
            w = w + (verts[:, 2] != self.field.sample(verts[:, 0], verts[:, 1]))
        n = int((w > 0).sum())
        return (Kind.INFERRED if n else Kind.OBSERVED), int(round(1000.0 * n / len(verts)))

    @staticmethod
    def footprint_kind(p) -> Kind:
        """Footprint assertion of an emitted piece (M1-R06): OBSERVED only if the emitted footprint IS the source
        polygon up to the declared snap-rounding bound (Hausdorff <= OWNER_EPS_MM, checked both ways); a footprint
        trimmed by higher-precedence owners is a model choice: INFERRED."""
        if p.src is None:
            return Kind.INFERRED
        eps = meshing.OWNER_EPS_MM / 1000.0
        ok = bool(shapely.covers(shapely.buffer(p.geom, eps), p.src)) and \
            bool(shapely.covers(shapely.buffer(p.src, eps), p.geom))
        return Kind.OBSERVED if ok else Kind.INFERRED

    @staticmethod
    def drape_assertions(zkind, fpkind=Kind.INFERRED):
        """Footprint (fpkind: OBSERVED only if untrimmed), DTM height (zkind), surface = the draped DTM field."""
        return (("footprint", fpkind), ("height", zkind), ("surface", Kind.OBSERVED))

    # ---- displacement accounting (M1-R03) ---------------------------------------------------------------------------
    def record_edit(self, plan, rule, new_z):
        """Append one elevation edit (rule, delta mm) to a plan's edit list; returns new_z."""
        d = int(round(new_z * 1000.0)) - int(round(plan["z"] * 1000.0))
        if d:
            plan["edits"].append((rule, d))
            s = self.report.setdefault("displacement", {}).setdefault(rule, {"count": 0, "max_abs_mm": 0})
            s["count"] += 1
            s["max_abs_mm"] = max(s["max_abs_mm"], abs(d))
        plan["z"] = new_z
        return new_z

    @staticmethod
    def edit_attrs(source_z, plan) -> dict:
        """Per-feature displacement record: source height, ordered edits, total displacement (emitted - source)."""
        return {"z_source_mm": int(round(source_z * 1000.0)),
                "z_edits": ";".join(f"{r}:{d:+d}" for r, d in plan["edits"]) or "none",
                "z_displacement_mm": sum(d for _, d in plan["edits"])}

    def shore_lift_mm(self, v) -> int:
        """Largest raise of a draped vertex above the DTM field by the shore rule (mm; 0 if none)."""
        if not len(v):
            return 0
        d = v[:, 2] - self.field.sample(v[:, 0], v[:, 1])
        return max(0, int(np.ceil(float(d.max()) * 1000.0 - 1e-6)))

    def compose(self):
        self.features = []
        self.relations = []
        dtm_prov = self.inputs["ahn4_dtm"].provenance(steps=(TERRAIN_VERSION,))
        bbox_geom = shapely.box(*self.bbox)
        bbox_ring = shapely.boundary(bbox_geom)
        L0 = self.levels.get(0, [])
        piers = [p for p in L0 if p.inp == "bgt_overbruggingsdeel"]
        pier_union = shapely.union_all(np.array([p.geom for p in piers], dtype=object)) if piers else shapely.Polygon()
        cell_step = f"drape-cell-{self.P['drape_cell_mm']}mm@1"
        # elevated levels FIRST: their emitted meshes bound every level-0 structure under them (deck_ceiling)
        self._deck_meshes, self._deck_index = [], None
        for L in sorted(k for k in self.levels if k >= 1):
            for p in self.levels[L]:
                n0 = len(self.features)
                self._elevated(p, dtm_prov)
                for f in self.features[n0:]:
                    self._deck_meshes.append((f.verts, f.tris, f.cls == "bridge_structure"))
        # buildings and piers: plan tops first, then emit walls split at every neighbour's levels (conforming corners)
        plans, self._wall_levels = {}, {}
        for p in L0:
            if p.inp in ("bgt_pand", "bgt_overbruggingsdeel"):
                plan = self._plan_building(p) if p.inp == "bgt_pand" else self._plan_pier(p)
                if plan is None:
                    continue
                plans[id(p)] = plan
                ring = np.concatenate(meshing.rings_of(p.geom))
                kx, ky = meshing.lattice_key(ring[:, 0], ring[:, 1])
                for k in zip(kx.tolist(), ky.tolist()):
                    self._wall_levels.setdefault(k, set()).update((plan["base"], plan["top"]))
        self._wall_levels = {k: sorted(v) for k, v in self._wall_levels.items()}
        # level 0 draped / flat surfaces
        for p in L0:
            r = p.rec
            base_attrs = {"bgt_level": p.level, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6))}
            base_attrs.update({f"src_{k}": v for k, v in r.props.items() if v})
            if p.inp == "bgt_pand":
                if id(p) in plans:
                    self._building(p, base_attrs, dtm_prov, plans[id(p)])
                continue
            if p.inp == "bgt_overbruggingsdeel":
                if id(p) in plans:
                    self._pier(p, base_attrs, dtm_prov, plans[id(p)])
                continue
            cls, mat = material_of(p.inp, r.props)
            if p.inp == "bgt_waterdeel":
                v, t = meshing.drape_faces(p.faces, lambda x, y: np.full(np.shape(x), self.wl))
                attrs = dict(base_attrs, material=mat, z_rule="water_level_config", water_level_mm=self.P["water_level_nap_mm"])
                self._add(p.inp, r.key, cls, Kind.INFERRED, v, t, attrs,
                          combine_prov(self.prov(p.inp, r), [], ("water-flat@1",)), fp=p.geom)
                # bank walls from the water level up to the ground field, only on true shorelines: not on edges shared
                # with another water piece, not along the slice edge, not around piers (which have their own walls)
                shore = shapely.intersection(shapely.boundary(p.geom), shapely.boundary(self.water_union))
                shore = shapely.difference(shore, shapely.union_all([bbox_ring.buffer(0.01), pier_union.buffer(0.01)]))
                wv, wt = meshing.walls(None, self.ground_z, lambda x, y: np.full(np.shape(x), self.wl),
                                       max_seg=self.field.cell, rings=meshing.lines_of(shore))
                if len(wt):
                    self._add(p.inp, r.key + "#bank", "bank_wall", Kind.INFERRED, wv, wt,
                              {"material": "quay", "z_rule": "water_level_to_ground_field", "bgt_level": 0},
                              combine_prov(self.prov(p.inp, r), [dtm_prov], ("bank-wall@1",)))
                continue
            v, t = meshing.drape_faces(p.faces, self.ground_z)
            kind, pm = self.z_kind(v, shore=True)
            attrs = dict(base_attrs, material=mat, z_rule="dtm_field" + ("_graded" if p.inp == "bgt_wegdeel" else ""),
                         z_inferred_permille=pm, z_shore_lift_max_mm=self.shore_lift_mm(v))
            asr = self.drape_assertions(kind, self.footprint_kind(p))
            self._add(p.inp, r.key, cls, meet(k for _, k in asr), v, t, attrs,
                      combine_prov(self.prov(p.inp, r), [dtm_prov], (cell_step,)), fp=p.geom, assertions=asr)
        # unclassified ground
        rest_faces = self.unowned.get(0, np.zeros(0, dtype=object))       # faces of the SAME arrangement
        rest_polys = list(shapely.get_parts(shapely.coverage_union_all(rest_faces))) if len(rest_faces) else []
        if rest_polys:
            v, t = meshing.drape_faces(rest_faces, self.ground_z)
            kind, pm = self.z_kind(v, shore=True)
            # pinned: the remainder is determined by every level-0 input and the DTM (digest over their digests)
            pin = "sha256:" + hashlib.sha256("|".join(sorted(i.digest for i in self.inputs.values())).encode()).hexdigest()
            prov = Provenance(DERIVED_SOURCE, f"{SCENE_VERSION}; region {self.region['name']}; inputs {pin}", dtm_prov.vintage,
                              dtm_prov.retrieved, "CC0-1.0", "BGT, Kadaster / PDOK (CC0 1.0) | " + dtm_prov.attribution,
                              (SCENE_VERSION, "bbox-minus-bgt-level0@1", cell_step),
                              tuple(sorted(set(self.inputs["bgt_wegdeel"].provenance().terms) | set(dtm_prov.terms))))
            self._add(DERIVED_SOURCE, f"unclassified-ground:{self.region['name']}", "ground_unclassified",
                      Kind.INFERRED if kind == Kind.INFERRED else Kind.UNKNOWN, v, t,
                      {"material": "ground", "z_rule": "dtm_field", "z_inferred_permille": pm, "parts": len(rest_polys),
                       "z_shore_lift_max_mm": self.shore_lift_mm(v),
                       "class_note": "no current BGT level-0 polygon covers this area"}, prov)
        self._nwb(dtm_prov)
        self._relations()

    def _add(self, source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None, assertions=()):
        source = prov.source_id            # identity key = (provenance source_id, external key); single authority
        if assertions and meet(k for _, k in assertions) != kind:
            raise ValueError(f"{key}: kind {kind} != meet of assertions {assertions}")
        clean = {}
        for k, val in attrs.items():
            if isinstance(val, bool):
                val = int(val)
            if isinstance(val, float):
                raise TypeError(f"float attribute {k}")
            clean[k] = val
        self.features.append(SceneFeature(source, key, cls, kind, np.asarray(v, np.float64), np.asarray(t, np.int64),
                                          clean, prov, lines, fp, tuple(assertions)))

    def _plan_building(self, p):
        """Base, top and height evidence of one LoD1 building (None -> dropped, reported)."""
        r = p.rec
        bag = r.props.get("bag_pnd", "")
        h = self.heights.get(bag) if bag else None
        ring_pts = np.concatenate(meshing.rings_of(p.geom))
        base = float(self.field.sample(ring_pts[:, 0], ring_pts[:, 1]).min())
        gmax = self.ring_ground_max(p.geom)
        min_h = self.P["min_building_height_mm"] / 1000.0
        if h is not None:
            roof, kind, rule = h.h_roof70_mm / 1000.0, Kind.OBSERVED, "3dbag_b3_h_dak_70p"   # HEIGHT assertion
        else:
            roof, kind, rule = base + self.P["default_building_height_mm"] / 1000.0, Kind.INFERRED, \
                "default_height_no_3dbag_match"
        src, ed = roof, {"z": roof, "edits": []}          # M1-R03: every edit of the source height is recorded
        if roof - base < min_h:
            roof, kind, rule = self.record_edit(ed, "min_height_clamp", base + min_h), Kind.INFERRED, \
                rule + "+min_height_clamp"
        # a building under an elevated deck must stay below the deck underside (3D BAG heights there may describe the
        # deck itself, since AHN sees the top-most surface)
        lim = self.deck_ceiling(p.geom)
        if lim is not None and roof > lim:
            roof, kind, rule = self.record_edit(ed, "deck_clamp", lim), Kind.INFERRED, rule + "+roof_clamped_below_deck"
        res = self.step_level_rule(roof, gmax, cap=lim)
        if res is None:
            self.report["dropped"]["building_no_admissible_top"] = \
                self.report["dropped"].get("building_no_admissible_top", 0) + 1
            return None
        top = self.record_edit(ed, res[1], res[0])
        if top != roof:
            kind = Kind.INFERRED if abs(top - roof) > 0 else kind
            rule += "+step_lattice"
        return {"base": base, "top": top, "kind": kind, "rule": rule, "h": h, "edit": self.edit_attrs(src, ed)}

    def _building(self, p, attrs, dtm_prov, plan):
        r = p.rec
        base, roof, kind, rule, h = plan["base"], plan["top"], plan["kind"], plan["rule"], plan["h"]
        extra = [dtm_prov]
        if h is not None:
            extra.append(self.inputs["3dbag_pand"].provenance(steps=("b3_h_dak_70p@1",)))
            attrs.update(bag3d_h_maaiveld_mm=h.h_ground_mm, bag3d_h_dak_70p_mm=h.h_roof70_mm,
                         bag3d_h_dak_max_mm=h.h_roofmax_mm)
        rv, rt = meshing.flat(p.geom, roof)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), roof), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="building", z_rule=rule, base_mm=int(round(base * 1000)), roof_mm=int(round(roof * 1000)),
                     lod="LoD1-like extrusion of BGT footprint", **plan["edit"])
        # flat roof + vertical walls + DTM base are constructed (extrude-lod1 INFERS): surface INFERRED
        asr = (("footprint", self.footprint_kind(p)), ("height", kind), ("surface", Kind.INFERRED))
        steps = ("extrude-lod1@1",) + (("step-lattice@1",) if "step_lattice" in rule else ())
        self._add(self.inputs[p.inp].source_id, r.key, "building", meet(k for _, k in asr), v, t, attrs,
                  combine_prov(self.prov(p.inp, r), extra, steps), assertions=asr)

    def _plan_pier(self, p):
        ring = np.concatenate(meshing.rings_of(p.geom))
        base = float(self.level0_z(ring[:, 0], ring[:, 1]).min())
        lim = self.deck_ceiling(p.geom)
        if lim is None:
            top, rule = base + 1.0, "pier_default_1m"
        else:
            top, rule = lim + self.P["min_gap_mm"] / 1000.0 - self.P["pier_top_gap_mm"] / 1000.0, "pier_to_deck_underside"
        src, ed = top, {"z": top, "edits": []}
        res = self.step_level_rule(top, self.ring_ground_max(p.geom), cap=top)
        if res is None or res[0] < base + 0.5:
            self.report["dropped"]["pier_no_headroom"] = self.report["dropped"].get("pier_no_headroom", 0) + 1
            return None
        top = self.record_edit(ed, res[1], res[0])
        return {"base": base, "top": top, "rule": rule + "+step_lattice", "edit": self.edit_attrs(src, ed)}

    def _pier(self, p, attrs, dtm_prov, plan):
        r = p.rec
        base, top = plan["base"], plan["top"]
        rv, rt = meshing.flat(p.geom, top)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), top), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="concrete", z_rule=plan["rule"], base_mm=int(round(base * 1000)), top_mm=int(round(top * 1000)),
                     **plan["edit"])
        self._add(self.inputs[p.inp].source_id, r.key, "bridge_pier", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov(p.inp, r), [dtm_prov], ("pier-prism@1", "step-lattice@1")))

    def _elevated(self, p, dtm_prov):
        r = p.rec
        c = self.comps[p.comp]
        zfn = c["zfn"]
        attrs = {"bgt_level": p.level, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6)), "deck_plateau_mm": c["plateau_mm"],
                 "deck_landings": c["landings"], "z_rule": "deck_plateau_ramp_clamp"}
        attrs.update({f"src_{k}": v for k, v in r.props.items() if v})
        steps = ("deck-z-rule@1",)
        if p.inp == "bgt_overbruggingsdeel":
            parts = []
            tv, tt = meshing.drape_faces(p.faces, zfn)               # top remainder not covered by deck surfaces
            parts.append((tv, tt))
            full = r.geom
            uv, ut = meshing.drape(full, self.field, zfn)
            zb, ok = self.deck_under_ok(uv[:, 0], uv[:, 1], uv[:, 2])
            uv = np.column_stack([uv[:, :2], zb])
            ut = ut[ok[ut].all(axis=1)][:, [0, 2, 1]]                 # facing down
            parts.append((uv, ut))
            t_m = self.P["deck_thickness_mm"] / 1000.0
            gap = self.P["min_gap_mm"] / 1000.0
            wv, wt = meshing.walls(full, zfn, lambda x, y: np.maximum(zfn(x, y) - t_m, self.level0_upper(x, y) + gap),
                                   max_seg=self.field.cell)
            parts.append((wv, wt))
            v, t = meshing.merge(*parts)
            if not len(t):
                self.report["dropped"]["bridge_no_geometry"] = self.report["dropped"].get("bridge_no_geometry", 0) + 1
                return
            attrs.update(material="concrete", underside_triangles=int(len(ut)),
                         src_type=r.props.get("type_overbruggingsdeel", ""))
            self._add(self.inputs[p.inp].source_id, r.key, "bridge_structure", Kind.INFERRED, v, t, attrs,
                      combine_prov(self.prov(p.inp, r), [dtm_prov], steps + ("deck-underside@1",)))
            return
        if p.inp == "bgt_pand":
            return
        cls, mat = material_of(p.inp, r.props)
        v, t = meshing.drape_faces(p.faces, zfn)
        attrs["material"] = mat
        self._add(self.inputs[p.inp].source_id, r.key, cls if cls != "terrain" else "deck_surface", Kind.INFERRED, v, t,
                  attrs, combine_prov(self.prov(p.inp, r), [dtm_prov], steps))

    def _nwb(self, dtm_prov):
        if "nwb_wegvakken" not in self.vec:
            return
        elev = [c for c in self.comps]
        eu = shapely.union_all(np.array([c["geom"] for c in elev], dtype=object)) if elev else shapely.Polygon()
        dropped = 0
        for r in self.vec["nwb_wegvakken"]:
            if r.level < 0:
                dropped += 1
                continue
            for k, line in enumerate(shapely.get_parts(r.geom)):
                if line.geom_type != "LineString" or line.length < 0.5:
                    continue
                pts = shapely.get_coordinates(shapely.segmentize(line, self.field.cell))
                frac = shapely.intersection(line, eu).length / line.length if not eu.is_empty else 0.0
                z = self.field.sample(pts[:, 0], pts[:, 1])
                rule = "ground_field"
                if frac > 0.5:
                    rule = "on_deck(>50% length over elevated BGT)"
                    for c in sorted(elev, key=lambda c: -c["level"]):
                        inside = shapely.intersects_xy(c["geom"].buffer(1.0), pts[:, 0], pts[:, 1])
                        z = np.where(inside, np.maximum(z, c["zfn"](pts[:, 0], pts[:, 1])), z)
                v = np.column_stack([pts, z])
                attrs = {f"src_{a}": b for a, b in r.props.items() if b}
                attrs.update(material="centerline", z_rule=rule, part=k, over_deck_permille=int(round(frac * 1000)))
                key = r.key if k == 0 else f"{r.key}#{k}"
                self._add(self.inputs["nwb_wegvakken"].source_id, key, "road_centerline",
                          Kind.INFERRED if rule != "ground_field" else self.z_kind(v)[0], v,
                          np.zeros((0, 3), np.int64), attrs,
                          combine_prov(self.prov("nwb_wegvakken", r), [dtm_prov], ("drape-line@1",)), lines=True)
        self.report["dropped"]["nwb_underground"] = dropped

    def _relations(self):
        """Declared crossings: each bridge_structure (BGT overbruggingsdeel, level >= 1) passes over every level-0
        surface feature its own mesh footprint overlaps. Order is OBSERVED (relatieveHoogteligging); the clearance value
        is the compiler's guarantee (min_gap/2 margin), not a measured clearance: assertion INFERRED, relation INFERRED
        (meet)."""
        by_key = {(f.source_id, f.key): f for f in self.features}
        lower = [f for f in self.features if not f.lines and f.attrs.get("bgt_level", 0) == 0 and
                 f.cls in ("road", "road_verge", "terrain", "water", "structure", "ground_unclassified")]
        lower_fp = np.array([_footprint(f) for f in lower], dtype=object)
        tree = shapely.STRtree(lower_fp)
        clr = self.P["min_gap_mm"] // 2
        inp_of = {i.source_id: n for n, i in self.inputs.items()}
        for f in sorted(self.features, key=lambda f: f.key):
            if f.cls != "bridge_structure":
                continue
            fp = _footprint(f)
            for j in sorted(tree.query(fp, predicate="intersects")):
                if shapely.intersection(fp, lower_fp[j]).area > 1.0:
                    u = lower[j]
                    # the ORDER comes from BGT relatieveHoogteligging (observed); the bridge's geometric processing
                    # (inferred deck heights) is not part of this claim, so its provenance is the source record only
                    rp = self.inputs[inp_of[f.source_id]].provenance(steps=("crossing-from-relatieveHoogteligging@1",
                                                                            "clearance-policy@1"))
                    # M1-R06: the derived remainder has no relatieveHoogteligging of its own: order model-selected
                    order = Kind.INFERRED if u.source_id == DERIVED_SOURCE else Kind.OBSERVED
                    self.relations.append(Relation("crossing", (f.source_id, f.key), (u.source_id, u.key), clr,
                                                   Kind.INFERRED, rp, (("order", order),
                                                                       ("clearance", Kind.INFERRED))))
        assert all(r.over in by_key and r.under in by_key for r in self.relations)

    def run(self):
        self.load()
        self.partition_levels()
        self.build_ground()
        self.build_decks()
        self.compose()
        counts = {}
        for f in self.features:
            counts[f.cls] = counts.get(f.cls, 0) + 1
        kinds = {}
        for f in self.features:
            kinds[f.kind.value] = kinds.get(f.kind.value, 0) + 1
        self.report["feature_counts"] = dict(sorted(counts.items()))
        self.report["kind_counts"] = dict(sorted(kinds.items()))
        self.report["relations"] = len(self.relations)
        self.report["decks"] = [{"level": c["level"], "area_m2": int(round(c["geom"].area)), "landings": c["landings"],
                                 "plateau_mm": c["plateau_mm"]} for c in self.comps]
        return self.features, self.relations, self.report


def _footprint(f: SceneFeature):
    if f.fp is not None:
        return f.fp
    v, t = f.verts, f.tris
    if not len(t):
        return shapely.Polygon()
    a, b, c = v[t[:, 0], :2], v[t[:, 1], :2], v[t[:, 2], :2]
    cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    keep = np.abs(cross) > 1e-9
    tri = np.stack([a[keep], b[keep], c[keep], a[keep]], axis=1)
    polys = shapely.polygons(tri)
    return shapely.union_all(polys)


def _grid_in(geom, step):
    x0, y0, x1, y1 = geom.bounds
    X, Y = np.meshgrid(np.arange(x0, x1 + step, step), np.arange(y0, y1 + step, step))
    X, Y = X.ravel(), Y.ravel()
    m = shapely.intersects_xy(geom, X, Y)
    return np.column_stack([X[m], Y[m]]).reshape(-1, 2)
