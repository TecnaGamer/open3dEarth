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
import json
from dataclasses import dataclass, field

import numpy as np
import shapely

from ..observations import Kind, Provenance, Relation, meet
from . import meshing
from . import indexed
from . import buildings_detail
from . import kerbs                                        # M3-T3 walkable-only class + kerbs (hook)
from ..ownership_exact import DEFAULT_POLICY
from .sources import VectorRecord, load_3dbag, load_bgt, load_dtm, load_nwb, open_input
from .terrain import TERRAIN_VERSION, build_field
from . import terrain_adaptive

SCENE_VERSION = "scene@1"
LINE_CLASSES = ("road_centerline", "bench", "sign")   # polyline features: not surface claims (bench, sign: M3-V2 VISUAL-ONLY instances)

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
    "deck-z-observed": "PRESERVES",        # M2-a: deck vertex z = PC-1 AHN4 fit (seg_code 1/4), unedited
    "deck-fit-sidecar": "PRESERVES", "abutment-wall": "INFERS",
    "deck-z-fit-influenced": "INFERS",
    "pier-bearing": "INFERS",              # EDGE-1: pier head at the gate's minimum flat separation below the deck     # EDGE-1 / M2-R2-06: rule / blend / interpolation influenced by the PC-1 fit
    "building-under-deck-band": "INFERS",  # M2-c: pand split into prism parts below the emitted decks
    "step-lattice": "INFERS", "shore-rule": "PRESERVES",   # shore raise downgrades the height assertion per vertex              # flat tops on the 2T lattice, > T above their ring ground (exact gate rule)
}
STEP_EVIDENCE.update(buildings_detail.STEP_EVIDENCE)      # M3-B roof steps
STEP_EVIDENCE.update(kerbs.STEP_EVIDENCE)                 # M3-T3 kerb steps
DERIVED_SOURCE = "o3e.derived"

# precedence: lower number wins inside one level
# M2-b: a BGT pier at relatieveHoogteligging >= 1 lies over a level-0 polygon (in Rotterdam every one lies entirely
# inside a level-0 pand); it is the column through that level, so it takes precedence over it (-1)
PRECEDENCE = {"bgt_overbruggingsdeel:pier_ge1": -1, "bgt_pand": 0, "bgt_overbruggingsdeel:pier": 1, "bgt_overigbouwwerk": 2, "bgt_wegdeel": 3,
              "bgt_ondersteunendwegdeel": 4, "bgt_waterdeel": 5, "bgt_scheiding_vlak": 6, "bgt_onbegroeidterreindeel": 7,
              "bgt_begroeidterreindeel": 8, "bgt_kunstwerkdeel_vlak": 9, "bgt_overbruggingsdeel": 10}
TRANSPORT = {"bgt_wegdeel", "bgt_ondersteunendwegdeel", "bgt_onbegroeidterreindeel", "bgt_overbruggingsdeel"}
ROADLIKE = {"bgt_wegdeel", "bgt_ondersteunendwegdeel"}
WATER_INPUTS = ("bgt_waterdeel", "water")             # level-0 inputs emitted at the water level (NL, NO profiles)
STRUCTURE_INPUTS = ("bgt_pand", "bgt_overbruggingsdeel", "building", "pier")   # flat-topped prisms under decks: deck_ceiling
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


# inputs whose geometry the PC-1 deck fit is computed from (deck footprints / groups / NWB lines), as PC-1 declares them
DECK_FIT_DEPENDENCIES = ("bgt_begroeidterreindeel", "bgt_kunstwerkdeel_vlak", "bgt_onbegroeidterreindeel",
                         "bgt_ondersteunendwegdeel", "bgt_overbruggingsdeel", "bgt_pand", "bgt_wegdeel", "nwb_wegvakken")


def load_deck_fits(inp, inputs: dict) -> list:
    """PC-1 deck fit sidecar (kind deck_obs) -> [DeckFit]. Data only: the compiler never runs PDAL. A fit computed from
    BGT/NWB inputs other than the region's (digest differs or input absent) is STALE and fails loudly (never a silent
    fallback to the rule). Datum: NAP, the native vertical of the NL working space (geodesy nl-rdnap2018 converts it with
    every other scene height; no offset)."""
    from ..adapters import AdapterError
    from .pointcloud import load_observations
    doc = json.loads(inp.path.read_bytes())
    if doc.get("schema") != "o3e.deck_height_observations" or doc.get("schema_version") != 1:
        raise AdapterError(f"{inp.name}: not a deck height observation document v1")
    if not str(doc.get("vertical_datum", "")).startswith("NAP"):
        raise AdapterError(f"{inp.name}: vertical datum {doc.get('vertical_datum')!r} is not NAP")
    deps = doc.get("inputs", {}).get("bgt_nwb") or {}
    expected = sorted(n for n in DECK_FIT_DEPENDENCIES if n in inputs)
    missing = [n for n in expected if n not in deps]
    if not deps or missing:
        # EDGE-1 / M2-R2-06: a fit document must declare every input the deck composition feeds it (an absent or
        # empty dependency map can no longer pass as "nothing stale")
        raise AdapterError(f"{inp.name}: deck fit dependency set incomplete: missing {missing or expected}")
    for name, rec in sorted(deps.items()):
        cur = inputs.get(name)
        if cur is None or cur.digest != rec["sha256"]:
            raise AdapterError(f"{inp.name}: STALE deck fit: input {name} digest {rec['sha256']} != region "
                               f"{cur.digest if cur is not None else 'absent'}")
    return load_observations(inp.path)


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
            elif inp.kind == "deck_obs":
                self.deck_fits = load_deck_fits(inp, self.inputs)
                self.report["inputs"][n] = {"decks": len(self.deck_fits),
                                            "fitted": sum(f.status == "fitted" for f in self.deck_fits)}
                continue
            elif inp.kind in ("veg_obs", "furn_obs"):   # M3-V/V2: consumed by the assets/instances.py wrapper only
                continue
            else:
                raise ValueError(inp.kind)
            self.vec[n] = recs
            self.report["inputs"][n] = rep.to_record()

    def prov(self, name, rec=None, steps=()):
        return self.inputs[name].provenance(vintage=(rec.vintage if rec is not None and rec.vintage else None),
                                            steps=steps)

    # ---- partition -------------------------------------------------------------------------------------------------
    def _partition(self, cands, layers=(), extra_lines=(), cell=None):
        """cands: [(precedence, inp, rec, geom)] -> [Piece] (one planar partition of conforming faces).

        ONE mechanism: meshing.conform_partition nodes all candidate boundaries + the field grid on the 1 mm lattice;
        each face belongs to the highest-precedence candidate containing it, so pieces never overlap (no area
        threshold decides an overlap) and neighbours share exact boundary vertices. Pieces whose owned area is below
        min_area_mm2 (construction policy) release their faces to the level's unowned remainder."""
        cands = sorted(cands, key=lambda c: (c[0], c[1], c[2].key))
        geoms = np.array([shapely.make_valid(c[3]) for c in cands], dtype=object)
        res = meshing.conform_partition(geoms, self.bbox, self.P["drape_cell_mm"] / 1000.0 if cell is None else cell,
                                        layers=layers, extra_lines=extra_lines)       # cell: M3-T2 level-0 hook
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
                key, lev = n, r.level
                if n == "bgt_overbruggingsdeel" and r.level == 0:
                    key = "bgt_overbruggingsdeel:pier"
                elif n == "bgt_overbruggingsdeel" and r.props.get("type_overbruggingsdeel") == "pijler":
                    # M2-b: a BGT pier (type pijler) is a support column whatever its relatieveHoogteligging. At level
                    # >= 1 M2-a modelled it as a floating 2 m^2 deck plate at the rule plateau; it is an observed
                    # pier footprint and becomes a level-0 pier (ground to deck underside, _plan_pier).
                    key, lev = "bgt_overbruggingsdeel:pier_ge1", 0
                    self.report.setdefault("piers_from_level_ge1", []).append(r.key)
                by_level.setdefault(lev, []).append((PRECEDENCE[key], n, r, r.geom))
        self.report["dropped"]["underground_or_unsupported_level"] = dict(sorted(skipped.items()))
        self.levels, self.unowned = {}, {}
        # M2-a: level 0 is partitioned here, with every elevated level's outline noded into it (no level-0 face
        # straddles a deck outline, so at-grade deck zones drop whole faces). Elevated levels are partitioned in
        # build_decks, after their at-grade zones and deck joints are known.
        self.elev_cands = {L: c for L, c in sorted(by_level.items()) if L >= 1}
        outlines = []
        for L, c in self.elev_cands.items():
            u = shapely.union_all(np.array([shapely.make_valid(x[3]) for x in c], dtype=object))
            outlines.append(shapely.boundary(u))
        self.levels[0] = self._partition(by_level.get(0, []), extra_lines=outlines + self._adaptive_terrain(outlines),
                                         cell=terrain_adaptive.level0_cell(self.P))
        self.unowned[0] = self._unowned

    # ---- ground ------------------------------------------------------------------------------------------------------
    def _adaptive_terrain(self, deck_outlines=()):
        """M3-T (DESIGN_M3T.md): with terrain_mode 'adaptive' build the source-resolution field now (grading mask from
        the raw level-0 wegdeel footprint) and return its error-bounded refinement lines for the level-0 arrangement."""
        if self.P.get("terrain_mode", "grid") != "adaptive":
            return []
        roads = [r.geom for r in self.vec.get("bgt_wegdeel", []) if r.level == 0 and r.geom.area > 0]
        water = [r.geom for r in self.vec.get("bgt_waterdeel", []) if r.level == 0 and r.geom.area > 0]
        self.field, lines, self.report["terrain_adaptive"] = terrain_adaptive.prepare(self.dtm, self.bbox, self.P,
                                                                                       roads, water, deck_outlines,
                                                                                       kerbs.carriage_sources(self.P, self.vec))
        return lines

    def build_ground(self):
        L0 = self.levels.get(0, [])
        roads = [p.geom for p in L0 if p.inp in ("bgt_wegdeel",)]
        road_union = shapely.union_all(np.array(roads, dtype=object)) if roads else None
        if self.P.get("terrain_mode", "grid") != "adaptive":       # adaptive: field built before the partition (M3-T)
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
        kerbs.setup(self)             # M3-K hook: kerb decisions + band field BEFORE the decks (KerbTinField only)

    def level0_upper(self, x, y):
        """Clamp reference for stacked surfaces: >= every EMITTED level-0 surface (draped or water) near (x, y),
        including ground raised by the shore rule (M1-R03)."""
        return np.maximum(np.maximum(self.field.upper(x, y), self.wl), self.shore_upper(x, y))

    def level0_cell_max(self, ii, jj):
        """Upper bound of every emitted level-0 surface inside field cell (ii, jj) ITSELF (M2-a): draped triangles never
        leave their cell and their vertices are bilinear samples of the cell's nodes, so the bound is the node max,
        raised to the water level where the cell meets water and to the shore height on shore cells."""
        f = self.field
        ii, jj = np.asarray(ii, np.int64), np.asarray(jj, np.int64)
        cmax = f.cell_max(ii, jj)                     # node max (M3-T adaptive field: max over the cell's fine nodes)
        if not self.water_union.is_empty:
            boxes = shapely.box(f.x0 + ii * f.cell, f.y0 + jj * f.cell, f.x0 + (ii + 1) * f.cell, f.y0 + (jj + 1) * f.cell)
            cmax = np.where(shapely.intersects(self.water_union, boxes), np.maximum(cmax, self.wl), cmax)
        shc = getattr(self, "_shore_cells", None)
        if shc is not None and len(shc):
            cmax = np.where(np.isin(ii * (1 << 32) + jj, shc), np.maximum(cmax, self._shore_z), cmax)
        return cmax

    def continuous_clamp(self) -> bool:
        """M3-T3 (DESIGN_M3T3.md): with the TIN ground the deck clamp reference is continuous (TIN mode only)."""
        return self.P.get("terrain_mode", "grid") == "adaptive" and self.P.get("terrain_mesh", "quadtree") == "tin" \
            and self.P.get("deck_clamp_ref", "continuous") == "continuous"

    def level0_cell_bound_bilinear(self, x, y, ci, cj):
        """Continuous clearance reference (M3-T3): bilinear interpolation, inside cell (ci, cj), of corner values K =
        max of level0_cell_max over the (up to 4) cells sharing the corner. Every corner of a cell is >= that cell's
        bound, so the value is >= level0_cell_max(ci, cj) everywhere in the closed cell (rigour unchanged: every deck
        triangle lies in one cell and is planar between vertices that are each >= the bound), and it is continuous
        across cell edges. Replaces the per-cell constant whose jumps at cell edges (larger with the TIN's exact cell
        extrema than with the node-ring maxima) left 0.8 m near-vertical deck slivers (Rotterdam 0499, M3-T2)."""
        f = self.field
        if getattr(self, "_corner_bound", None) is None:
            nyc, nxc = f.z.shape[0] - 1, f.z.shape[1] - 1
            jj, ii = np.meshgrid(np.arange(nyc), np.arange(nxc), indexing="ij")
            cm = self.level0_cell_max(ii.ravel(), jj.ravel()).reshape(nyc, nxc)
            p = np.pad(cm, 1, mode="edge")
            self._corner_bound = np.maximum(np.maximum(p[:-1, :-1], p[:-1, 1:]), np.maximum(p[1:, :-1], p[1:, 1:]))
        K = self._corner_bound
        ci = np.clip(np.asarray(ci, np.int64), 0, K.shape[1] - 2)
        cj = np.clip(np.asarray(cj, np.int64), 0, K.shape[0] - 2)
        tx = np.clip((np.asarray(x, np.float64) - f.x0) / f.cell - ci, 0.0, 1.0)
        ty = np.clip((np.asarray(y, np.float64) - f.y0) / f.cell - cj, 0.0, 1.0)
        return ((K[cj, ci] * (1 - tx) + K[cj, ci + 1] * tx) * (1 - ty) + (K[cj + 1, ci] * (1 - tx) + K[cj + 1, ci + 1] * tx) * ty)

    def level0_z(self, x, y):
        z = self.field.sample(x, y)
        inw = shapely.contains_xy(self.water_union, x, y)
        return np.where(inw, self.wl, z)

    # ---- elevated decks -------------------------------------------------------------------------------------------------
    def build_decks(self):
        """Per elevated level L (ascending): components = connected parts of the union of level-L candidates; each gets a
        height function (_make_comp). Then the level's at-grade zones and deck joints are known, the level is
        partitioned (joint strips are top-precedence candidates whose faces are released), and pieces are assigned to
        components. Finally level-0 faces under at-grade zones are removed (the deck is the surface there)."""
        gap = self.P["min_gap_mm"] / 1000.0
        rise = self.P["level_rise_mm"] / 1000.0
        slope = self.P["ramp_slope_permille"] / 1000.0
        L0 = self.levels.get(0, [])
        land = [p for p in L0 if p.inp in TRANSPORT]
        land_geoms = np.array([p.geom for p in land], dtype=object)
        land_tree = shapely.STRtree(land_geoms) if len(land) else None
        self.comps = []               # dicts: level, geom, zfn, ...
        self.report["deck_fits"] = {"available": int(len(getattr(self, "deck_fits", ()))), "matched": [],
                                    "component_mismatch": 0, "not_fitted": {}}
        self.report["at_grade"] = []
        self.report["deck_stack_push"] = []          # M2-b item 4 (validator-visible; empty = no push)
        jw = self.P.get("deck_joint_mm", 0) / 1000.0
        # M2-b: vertices of the level-0 arrangement (deck outlines are noded into it): the approach-road mesh along a
        # deck outline is linear between exactly these nodes, so landing heights are taken from that mesh
        l0f = [p.faces for p in L0 if p.faces is not None and len(p.faces)] + [self.unowned.get(0, np.zeros(0, dtype=object))]
        l0f = np.concatenate([np.asarray(a, dtype=object) for a in l0f if len(a)]) if l0f else np.zeros(0, dtype=object)
        nv = np.unique(np.rint(shapely.get_coordinates(l0f) * 1000.0).astype(np.int64), axis=0) / 1000.0 \
            if len(l0f) else np.zeros((0, 2))
        self._l0_nodes = nv
        self._l0_tree = shapely.STRtree(shapely.points(nv)) if len(nv) else None
        for L in sorted(self.elev_cands):
            cands = self.elev_cands[L]
            cpieces = [Piece(c[1], c[2], L, shapely.make_valid(c[3])) for c in cands]
            u = shapely.union_all(np.array([q.geom for q in cpieces], dtype=object))
            u = shapely.intersection(u, shapely.box(*self.bbox))
            parts = [g for g in shapely.get_parts(u) if g.geom_type == "Polygon" and g.area > 0]
            parts = sorted(parts, key=lambda g: (round(g.bounds[0], 3), round(g.bounds[1], 3)))
            base_idx = len(self.comps)
            for g in parts:
                self.comps.append(self._make_comp(L, g, cpieces, land, land_geoms, land_tree, gap, rise, slope))
            joints = []
            for ci in range(base_idx, len(self.comps)):
                c = self.comps[ci]
                if c["joint"] is not None and jw > 0:
                    joints.append((-1, "deck_joint", VectorRecord(f"joint:{L}:{ci}", c["joint"], L, {}, ""), c["joint"]))
            ticks = [self.comps[ci]["ticks"] for ci in range(base_idx, len(self.comps))
                     if self.comps[ci].get("ticks") is not None]
            pieces = self._partition(list(cands) + joints, extra_lines=ticks)
            self.unowned[L] = self._unowned
            jp = [q for q in pieces if q.inp == "deck_joint"]
            pieces = [q for q in pieces if q.inp != "deck_joint"]
            for q in jp:
                ci = int(q.rec.key.rsplit(":", 1)[1])
                self.comps[ci]["joint_mm2"] = int(round(q.geom.area * 1e6))
            reps = _rep_points([q.geom for q in pieces])
            for q, rp in zip(pieces, reps):
                for ci in range(base_idx, len(self.comps)):
                    if self.comps[ci]["geom"].buffer(1e-6).contains(rp):
                        q.comp = ci
                        break
                if q.comp < 0:
                    raise RuntimeError("piece without component")
            self.levels[L] = pieces
        self._drop_level0_under_at_grade()

    def _match_fit(self, L, g, cpieces):
        """The PC-1 DeckFit whose level equals L and whose member set equals this component's eligible pieces (PC-1
        group rule: deck inputs, no piers, area >= 1 m^2), or None (rule kept, counted)."""
        fits = getattr(self, "deck_fits", None)
        if not fits:
            return None
        from .pointcloud import ROTTERDAM_DECK_INPUTS
        shapely.prepare(g)
        mem = set()
        for q in cpieces:
            if q.inp not in ROTTERDAM_DECK_INPUTS or q.geom.area < 1.0:
                continue
            if q.inp == "bgt_overbruggingsdeel" and q.rec.props.get("type_overbruggingsdeel") == "pijler":
                continue
            if g.contains(shapely.point_on_surface(q.geom)):
                mem.add((self.inputs[q.inp].source_id, q.rec.key))
        if not mem:
            return None
        for f in fits:
            if f.level == L and {(m["source_id"], m["key"]) for m in f.members} == mem:
                st = self.report["deck_fits"]
                if f.status != "fitted":
                    st["not_fitted"][f.status] = st["not_fitted"].get(f.status, 0) + 1
                    return None
                st["matched"].append(f.group_id)
                return f
            if f.level == L and {(m["source_id"], m["key"]) for m in f.members} & mem:
                self.report["deck_fits"]["component_mismatch"] += 1
                return None
        return None

    def _outline_stations(self, g, step):
        """Outline stations of a deck component (M2-b): every ring vertex, every field-grid crossing and points every
        `step` m, per ring in ring order. Ring vertices and grid crossings are the mesh nodes of the deck and of the
        level-0 surfaces along the outline (outline and grid are noded into both arrangements), so a height defined
        exactly at the stations is exact at those nodes. Returns pts (n,2), normals (n,2), ring id (n,), arc pos (n,)."""
        f = self.field
        x0b, y0b, x1b, y1b = g.bounds
        gx = f.x0 + f.cell * np.arange(np.floor((x0b - f.x0) / f.cell), np.ceil((x1b - f.x0) / f.cell) + 1)
        gy = f.y0 + f.cell * np.arange(np.floor((y0b - f.y0) / f.cell), np.ceil((y1b - f.y0) / f.cell) + 1)
        grid = shapely.multilinestrings([[(x, y0b - 1), (x, y1b + 1)] for x in gx] + [[(x0b - 1, y), (x1b + 1, y)] for y in gy])
        P, N, R, S, Z = [], [], [], [], []
        tree = getattr(self, "_l0_tree", None)
        for ri, ring in enumerate([g.exterior, *g.interiors]):
            line = shapely.LineString(ring.coords)
            Lr = line.length
            if Lr <= 0:
                continue
            cv = np.asarray(line.coords)[:, :2]
            sv = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(cv, axis=0).T))])
            cr = shapely.get_coordinates(shapely.intersection(line, grid))
            sc = shapely.line_locate_point(line, shapely.points(cr)) if len(cr) else np.zeros(0)
            # level-0 mesh nodes ON this outline (snap-rounded: within 2 mm), with their own coordinates
            if tree is not None:
                ni = tree.query(line, predicate="dwithin", distance=2e-3)
                nxy = self._l0_nodes[np.sort(ni)]
            else:
                nxy = np.zeros((0, 2))
            sn = shapely.line_locate_point(line, shapely.points(nxy)) if len(nxy) else np.zeros(0)
            s = np.concatenate([sv, sc, sn, np.arange(0.0, Lr, step)])
            s = np.unique(np.rint(np.mod(s, Lr) * 1000.0)) / 1000.0     # 1 mm lattice of arc length, closed ring
            s = s[s < Lr - 5e-4]
            p = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
            nb = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
            n = np.stack([nb[:, 1], -nb[:, 0]], axis=1)
            ln = np.hypot(n[:, 0], n[:, 1])
            ok = ln > 0
            n[ok] /= ln[ok, None]
            # approach-surface height AT each station as the level-0 mesh carries it: ground_z at the level-0 nodes,
            # linear in arc length between them (the mesh edge along the outline); ground_z where no node is known
            zs = self.ground_z(p[:, 0], p[:, 1])
            if len(nxy) >= 2:
                sk = np.rint(np.mod(sn, Lr) * 1000.0) / 1000.0
                o = np.argsort(sk, kind="stable")
                sk, zk = sk[o], self.ground_z(nxy[o, 0], nxy[o, 1])
                zs = np.interp(s, np.concatenate([sk - Lr, sk, sk + Lr]), np.concatenate([zk, zk, zk]))
            P.append(p), N.append(n), R.append(np.full(len(p), ri)), S.append(s), Z.append(zs)
        return np.concatenate(P), np.concatenate(N), np.concatenate(R), np.concatenate(S), np.concatenate(Z)

    def _polygonal_distance(self, geom):
        """PERF-2: cached indexed point distance to `geom` (bit-identical to shapely.distance; compiler/real/indexed.py),
        keyed by the geometry object itself so a reassigned water union never reuses a stale index."""
        c = getattr(self, "_pdist_cache", None)
        if c is None or c.geom is not geom:
            c = self._pdist_cache = indexed.PolygonalDistance(geom)
        return c

    def _make_comp(self, L, g, cpieces, land, land_geoms, land_tree, gap, rise, slope):
        pts, nrm, st_ring, st_pos, st_z = self._outline_stations(g, self.P.get("deck_station_mm", 500) / 1000.0)
        p_a, p_b = pts + 0.5 * nrm, pts - 0.5 * nrm
        a_out = ~shapely.contains_xy(g, p_a[:, 0], p_a[:, 1])
        p_out = np.where(a_out[:, None], p_a, p_b)
        p_in = np.where(a_out[:, None], p_b, p_a)
        lz, lxy, gland = [], [], []
        # A landing is a boundary point where a ROAD piece of this deck continues, with the same BGT functie, into a
        # lower-level road piece that ends at the deck edge (does not continue underneath). Lateral edges over quays
        # (different functie, or the lower piece continues under the deck) are not landings.
        own = cpieces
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
            gland.append(pi)
        for LL in sorted(k for k in self.levels if 1 <= k < L):
            lp = self.levels[LL]
            lg = np.array([q.geom for q in lp], dtype=object)
            for pi, q in lower_hits(lp, lg, shapely.STRtree(lg), carriageway_only=True):
                c = self.comps[q.comp]
                lxy.append(pts[pi])
                lz.append(float(c["zfn"](p_out[pi, 0:1], p_out[pi, 1:2])[0]))
        fit = self._match_fit(L, g, cpieces)
        mine = [q for q in cpieces if g.contains(shapely.point_on_surface(q.geom))]
        orphan_landing = False
        if not lxy and fit is None and mine and all(q.inp in TRANSPORT for q in mine) and land_tree is not None:
            # M2-b orphan rule: a walkable deck component with NO height evidence (no fit, no landing by the functie
            # rule) would sit at the rule plateau whatever surrounds it (M2-a: a paved 8 m^2 level-1 piece 2.7 m
            # above the Erasmusbrug SE landing road). Its only evidence is its contact with level-0 transport
            # surfaces that end at its edge; those contacts are its landings (any functie). INFERRED, counted.
            for pi, li in zip(*land_tree.query(shapely.points(p_out), predicate="intersects")):
                if shapely.contains_xy(land_geoms[li], p_in[pi, 0], p_in[pi, 1]):
                    continue
                lxy.append(pts[pi])
                lz.append(float(st_z[pi]))
                gland.append(int(pi))
            orphan_landing = bool(gland)
            if orphan_landing:
                self.report["orphan_deck_landings"] = self.report.get("orphan_deck_landings", 0) + 1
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
        water, wl, water_clear = self.water_union, self.wl, rise * L     # clearance cone over water (ESTIMATE rule)

        def zrule(x, y, arr=arr, plateau=plateau):
            """M1 deck rule without any clamp: plateau, ramps from landings, clearance cone over water."""
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            z = np.full(x.shape, plateau)
            for k0 in range(0, len(arr), 256):
                a = arr[k0:k0 + 256]
                d = np.hypot(x[:, None] - a[None, :, 0], y[:, None] - a[None, :, 1])
                z = np.minimum(z, (a[None, :, 2] + slope * d).min(axis=1))
            if water_clear > 0 and not water.is_empty:
                dw = self._polygonal_distance(water)(x, y)     # == shapely.distance(points(x, y), water), indexed
                z = np.maximum(z, np.minimum(plateau, wl + water_clear - slope * dw))
            return z

        blend_min = self.P.get("deck_blend_min_mm", 10000) / 1000.0

        def zfree(x, y):
            """(z, code, rule_weight): observed fit where seg_code is 1/2/4, else the rule blended to the nearest
            observed knot intervals over max(blend_min, |dz| / ramp slope) (INFERRED)."""
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            zr = zrule(x, y)
            if fit is None:
                return zr, np.zeros(x.shape, np.int64), np.ones(x.shape)
            from .pointcloud import _eval, station_offset
            zo, code = fit.z_at(x, y, apply_ramps=False)
            miss = code == 0
            z = np.where(miss, zr, zo)
            w_rule = miss.astype(np.float64)
            if miss.any():
                sc = np.asarray(fit.seg_code, np.int64)
                good = np.flatnonzero(sc != 0)
                s0, h = fit.s0_mm / 1000.0, fit.h_mm / 1000.0
                A = np.asarray(fit.a_mm) / 1000.0
                B = np.asarray(fit.b_um_per_m) / 1e6
                C = np.asarray(fit.c_per_m_e6) / 1e6
                xm, ym = x[miss], y[miss]
                s, tt = station_offset(fit.axis(), xm, ym)
                lo_edges, hi_edges = s0 + good * h, s0 + (good + 1) * h
                num, den = np.zeros(len(xm)), np.zeros(len(xm))
                for side in (0, 1):
                    if side == 0:      # nearest observed interval below s: its upper edge
                        j = np.searchsorted(hi_edges, s, side="right") - 1
                        valid = j >= 0
                        se = np.where(valid, hi_edges[np.clip(j, 0, None)], s)
                    else:
                        j = np.searchsorted(lo_edges, s, side="left")
                        valid = j < len(lo_edges)
                        se = np.where(valid, lo_edges[np.clip(j, None, len(lo_edges) - 1)], s)
                    ze = _eval(A, B, C, np.clip(se, s0, s0 + len(sc) * h - 1e-9), tt, s0, h)
                    dz = ze - zr[miss]
                    Lb = np.maximum(blend_min, np.abs(dz) / slope)
                    w = np.where(valid, np.clip(1.0 - np.abs(s - se) / Lb, 0.0, 1.0), 0.0)
                    num += w * dz
                    den += w
                corr = num / np.maximum(den, 1.0)
                z[miss] = zr[miss] + corr
                w_rule[miss] = 1.0 - np.minimum(den, 1.0)
            return z, code, w_rule

        # ground landings: deck edge height must meet the road surface (ground_z at the outline point)
        max_step = self.P.get("deck_max_landing_step_mm", 1000) / 1000.0
        runs = []                     # landing runs: (LineString or Point, cumulative arc length, dz per station)
        if gland:
            gi = np.asarray(sorted(set(gland)))
            gp = pts[gi]
            zf_l, code_l, _ = zfree(gp[:, 0], gp[:, 1])
            dz_l = st_z[gi] - zf_l               # road height at the station as the level-0 mesh carries it (M2-b)
            # PC-1 rule: an OBSERVED deck edge (fit code 1/2/4) more than max_step from the road is an elevated end
            # (abutment / lateral edge), not a landing. An unobserved edge height (rule) never overrides the road.
            okl = (np.abs(dz_l) <= max_step) | (code_l == 0)
            elevated_ends = int((~okl).sum())
            self.report.setdefault("elevated_end_points_mm", []).extend(
                [[int(round(x_ * 1000)), int(round(y_ * 1000)), L, int(round(d_ * 1000))]
                 for (x_, y_), d_ in zip(gp[~okl], dz_l[~okl])])
            gi, gp, dz_l = gi[okl], gp[okl], dz_l[okl]
            # M2-b: consecutive landing stations of one ring form a run; along a run the correction is the arc-length
            # linear interpolation of the station dz (exact at every station, hence at every outline mesh node). The
            # M2-a inverse-distance blend of sparse 2 m samples was exact only AT the samples: between them the deck
            # mesh missed the road by up to 0.34 m (handoffs/M2-b-2.md).
            runs = landing_runs(gi, st_ring, gp, dz_l)
        else:
            gp, dz_l, elevated_ends = np.zeros((0, 2)), np.zeros(0), 0
        L_corr = max(blend_min, float(np.abs(dz_l).max()) / slope) if len(dz_l) else blend_min
        taper = self.P.get("deck_taper_permille", 0) / 1000.0
        if runs and taper > 0:
            # M2-c (DESIGN_M2c.md): the run ends no longer switch hard from "follow the road" to "follow the fit"; the
            # deck/road step grows from 0 at no more than `taper` per metre of outline (exact at the shared stations)
            c_pts = np.zeros(len(pts), bool)
            if land_tree is not None:            # transport surface just across the joint (0.1 m outward)
                q_out = np.where(a_out[:, None], pts + 0.1 * nrm, pts - 0.1 * nrm)
                c_pts[land_tree.query(shapely.points(q_out), predicate="intersects")[0]] = True
            zf_all = zfree(pts[:, 0], pts[:, 1])[0]
            z0_all = zf_all + run_correction(runs, L_corr, pts[:, 0], pts[:, 1])
            ring_len = np.array([shapely.length(r) for r in [g.exterior, *g.interiors]])
            groups = [[int(gi[k]) for k in r] for r in landing_run_indices(gi, st_ring)]
            groups, dz_ext, n_ext = taper_groups(groups, st_ring, st_pos, ring_len, st_z, zf_all, z0_all, c_pts, taper,
                                                 self.P.get("deck_taper_max_mm", 5000) / 1000.0)
            dz_of = {int(i): float(d) for i, d in zip(gi.tolist(), dz_l.tolist())}
            dz_of.update(dz_ext)
            runs = build_runs(groups, {int(i): pts[i] for g_ in groups for i in g_}, dz_of)
            if n_ext:
                ext_i = np.array(sorted(dz_ext), np.int64)
                step_mm = np.abs(st_z[ext_i] - zf_all[ext_i] - np.array([dz_ext[i] for i in ext_i.tolist()])) * 1000
                self.report.setdefault("landing_taper", []).append(
                    [L, int(round(g.centroid.x * 1000)), int(round(g.centroid.y * 1000)), int(n_ext),
                     int(round(float(step_mm.max())))])

        def corr_fn(x, y):
            return run_correction(runs, L_corr, x, y)

        def zpre(x, y):
            z, code, wr = zfree(x, y)
            return z + corr_fn(x, y)

        # at-grade cells: footprint cells connected to a ground landing whose sampled deck height is within min_gap of
        # the emitted level-0 surface (level0_upper). Ground there is removed; the deck is not clamped there.
        f = self.field
        cs = f.cell
        x0b, y0b, x1b, y1b = g.bounds
        i0, i1 = int(np.floor((x0b - f.x0) / cs)), int(np.ceil((x1b - f.x0) / cs))
        j0, j1 = int(np.floor((y0b - f.y0) / cs)), int(np.ceil((y1b - f.y0) / cs))
        ii, jj = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1))
        ii, jj = ii.ravel(), jj.ravel()
        boxes = shapely.box(f.x0 + ii * cs, f.y0 + jj * cs, f.x0 + (ii + 1) * cs, f.y0 + (jj + 1) * cs)
        shapely.prepare(g)
        inter = shapely.intersects(g, boxes) & ~shapely.touches(g, boxes)
        ii, jj, boxes = ii[inter], jj[inter], boxes[inter]
        foot = set((ii * (1 << 32) + jj).tolist())
        acells = set()
        if len(gp) and len(ii):
            # samples: 3x3 per cell (clipped to the footprint) + outline points every 0.5 m
            fr = np.array([0.0, 0.5, 1.0])
            sx = (f.x0 + (ii[:, None, None] + fr[None, :, None]) * cs + 0 * fr[None, None, :]).reshape(-1)
            sy = (f.y0 + (jj[:, None, None] + fr[None, None, :]) * cs + 0 * fr[None, :, None]).reshape(-1)
            sc_ = np.repeat(np.arange(len(ii)), 9)
            inside = shapely.intersects_xy(g, sx, sy)
            op = shapely.get_coordinates(shapely.segmentize(shapely.boundary(g), 0.5))
            oc_i = np.floor((op[:, 0] - f.x0) / cs).astype(np.int64)
            oc_j = np.floor((op[:, 1] - f.y0) / cs).astype(np.int64)
            key_of = {k: n for n, k in enumerate((ii * (1 << 32) + jj).tolist())}
            oc = np.array([key_of.get(int(k), -1) for k in (oc_i * (1 << 32) + oc_j)], np.int64)
            X = np.concatenate([sx[inside], op[oc >= 0, 0]])
            Y = np.concatenate([sy[inside], op[oc >= 0, 1]])
            Ci = np.concatenate([sc_[inside], oc[oc >= 0]])
            margin = zpre(X, Y) - self.level0_cell_max(ii, jj)[Ci]
            cmin = np.full(len(ii), np.inf)
            np.minimum.at(cmin, Ci, margin)
            fail = cmin < gap
            lci = np.floor((gp[:, 0] - f.x0) / cs).astype(np.int64)
            lcj = np.floor((gp[:, 1] - f.y0) / cs).astype(np.int64)
            seeds = []
            for a, b in zip(lci.tolist(), lcj.tolist()):
                for da in (-1, 0, 1):             # a landing point on a cell edge seeds both cells
                    for db in (-1, 0, 1):
                        k = (a + da) * (1 << 32) + (b + db)
                        if k in key_of and fail[key_of[k]]:
                            seeds.append(k)
            near = set()
            for (x_, y_) in gp:                   # only cells that actually contain/touch a landing point
                for dx in (-1e-6, 1e-6):
                    for dy in (-1e-6, 1e-6):
                        near.add(int(np.floor((x_ + dx - f.x0) / cs)) * (1 << 32) + int(np.floor((y_ + dy - f.y0) / cs)))
            stack = sorted(k for k in set(seeds) if k in near)
            failset = {k for k, n in key_of.items() if fail[n]}
            while stack:
                k = stack.pop()
                if k in acells:
                    continue
                acells.add(k)
                a, b = k >> 32, k & 0xFFFFFFFF
                for nk in ((a + 1) * (1 << 32) + b, (a - 1) * (1 << 32) + b, a * (1 << 32) + b + 1, a * (1 << 32) + b - 1):
                    if nk in failset and nk not in acells:
                        stack.append(nk)
        foot_arr = np.array(sorted(foot), np.int64)
        a_arr = np.array(sorted(acells), np.int64)

        nx_c, ny_c = f.z.shape[1] - 1, f.z.shape[0] - 1

        def clamp_ref(x, y):
            """Clearance reference of a deck vertex: max over the footprint cells it touches that are NOT at-grade of the
            cell-local level-0 bound (level0_cell_max). Rigorous: every deck triangle lies inside one field cell (grid
            lines are in the arrangement) and every level-0 triangle too, so a triangle needs clearance only over its
            own cell, which all its vertices touch. -inf where every touched footprint cell is at-grade (no ground)."""
            ref = np.full(np.shape(x), -np.inf)
            for dx in (-1e-6, 1e-6):
                for dy in (-1e-6, 1e-6):
                    ci = np.floor((x + dx - f.x0) / cs).astype(np.int64)
                    cj = np.floor((y + dy - f.y0) / cs).astype(np.int64)
                    k = ci * (1 << 32) + cj
                    use = np.isin(k, foot_arr) & ~np.isin(k, a_arr)
                    if use.any():
                        if self.continuous_clamp():           # M3-T3 (TIN): continuous majorant of the cell bounds
                            cm = self.level0_cell_bound_bilinear(x[use], y[use], ci[use], cj[use])
                        else:
                            cm = self.level0_cell_max(np.clip(ci[use], 0, nx_c - 1), np.clip(cj[use], 0, ny_c - 1))
                        ref[use] = np.maximum(ref[use], cm)
            return ref

        def zground(x, y):
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            z = zpre(x, y)
            ref = clamp_ref(x, y)
            return np.where(np.isfinite(ref), np.maximum(z, ref + gap), z)

        def zfn(x, y, lower=lower):
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            z = zground(x, y)
            for c in lower:
                inside = shapely.intersects_xy(c["geom"], x, y)
                if inside.any():
                    z = np.where(inside, np.maximum(z, c["zfn"](x, y) + gap), z)
            return z

        def zinfo(x, y):
            """Per-point height provenance: fit z/code, rule weight, landing correction, final z."""
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            zf, code, wr = zfree(x, y)
            cr = corr_fn(x, y)
            zo = fit.z_at(x, y, apply_ramps=False)[0] if fit is not None else np.full(x.shape, np.nan)
            return {"z_obs": zo, "code": code, "w_rule": wr, "corr": cr, "z_pre": zf + cr, "z": zfn(x, y),
                    "z_ground": zground(x, y)}

        joint, abut, ticks = None, None, None
        if acells:
            abox = shapely.union_all(boxes[np.isin(ii * (1 << 32) + jj, a_arr)])
            seg = shapely.intersection(shapely.boundary(g), abox)
            jw = self.P.get("deck_joint_mm", 0) / 1000.0
            if jw > 0 and not seg.is_empty:
                joint = shapely.intersection(shapely.buffer(seg, jw), g)
                joint = joint if not joint.is_empty and joint.area > 0 else None
                # M2-b: short ticks across the joint at every outline station in the at-grade zone, so the deck's
                # edge (the joint's inner line) has a mesh node at each station. The deck is then piecewise linear
                # between the same stations as the corrected height field, which is exact there (no interpolation
                # across a landing-run end). Ticks node linework only; they own nothing (extra_lines).
                ina = shapely.intersects_xy(shapely.buffer(abox, 1e-6), pts[:, 0], pts[:, 1])
                if ina.any():
                    tl = 4.0 * jw
                    a_, b_ = pts[ina] - tl * nrm[ina], pts[ina] + tl * nrm[ina]
                    ticks = shapely.multilinestrings(list(np.stack([a_, b_], axis=1)))
            inner = shapely.intersection(shapely.boundary(abox), g)
            inner = shapely.difference(inner, shapely.buffer(shapely.boundary(g), 1e-4))
            abut = inner if not inner.is_empty else None
        clipped = bool(shapely.intersects(shapely.boundary(g), shapely.boundary(shapely.box(*self.bbox)).buffer(1e-3)))
        self.report.setdefault("landing_points_mm", []).extend([[int(round(x_ * 1000)), int(round(y_ * 1000)), L]
                                                                for x_, y_ in gp])
        rec = {"level": L, "geom": g, "zfn": zfn, "zinfo": zinfo, "lower": [self.comps.index(c) for c in lower], "landings": int(len(arr)),
               "plateau_mm": int(round(plateau * 1000)), "fit": fit, "acells": acells, "joint": joint, "abut": abut, "ticks": ticks,
               "ground_landings": int(len(gp)), "elevated_ends": elevated_ends, "clipped_by_region": int(clipped),
               "orphan_landing": int(orphan_landing),
               "landing_dz_max_mm": int(round(float(np.abs(dz_l).max()) * 1000)) if len(dz_l) else 0}
        self.report["at_grade"].append({"level": L, "x_mm": int(round(g.centroid.x * 1000)),
                                        "y_mm": int(round(g.centroid.y * 1000)),
                                        "fit": fit.group_id if fit is not None else None, "cells": len(acells),
                                        "ground_landing_points": int(len(gp)), "elevated_end_points": elevated_ends,
                                        "landing_dz_max_mm": rec["landing_dz_max_mm"],
                                        "clipped_by_region": int(clipped),
                                        "joint_mm2": int(round(joint.area * 1e6)) if joint is not None else 0,
                                        "abutment_mm": int(round(abut.length * 1000)) if abut is not None else 0})
        return rec

    def _drop_level0_under_at_grade(self, pieces=None, rest=None):
        """Level-0 faces inside a deck footprint at an at-grade cell are not emitted (area majority inside the deck;
        faces never straddle deck outlines because the outlines are noded into the level-0 arrangement)."""
        zones, zfns = [], []
        f = self.field
        gap = self.P["min_gap_mm"] / 1000.0
        for c in self.comps:
            if not c["acells"]:
                continue
            ks = np.array(sorted(c["acells"]), np.int64)
            ci, cj = ks >> 32, ks & 0xFFFFFFFF
            boxes = shapely.box(f.x0 + ci * f.cell, f.y0 + cj * f.cell, f.x0 + (ci + 1) * f.cell, f.y0 + (cj + 1) * f.cell)
            z_ = shapely.intersection(c["geom"], shapely.union_all(boxes))
            shapely.prepare(z_)
            zones.append(z_)
            zfns.append(c["zfn"])
        self.report["at_grade_level0"] = {"zones": len(zones), "faces_dropped": 0, "pieces_emptied": 0,
                                          "by_input": {}, "faces_kept_clear_below_deck": 0}
        if not zones:
            return pieces, rest

        def keep_mask(faces, surface=None):
            """surface: None (draped ground: ground_z), 'water' (water level) or 'structure' (building / pier tops,
            governed by deck_ceiling: dropped by area majority as in M2-a). M2-b: a draped or water face in the zone
            is dropped only if it CONFLICTS with the deck (its highest vertex within min_gap + 50 mm of the lowest
            deck height at its vertices). A face the deck clears (water 6 m below a landing ramp, ground falling away
            under a deck edge) is a surface that exists and is kept; M2-a dropped it."""
            m = np.ones(len(faces), bool)
            if not len(faces):
                return m
            for z_, zfn in zip(zones, zfns):
                hit = np.flatnonzero(m & shapely.intersects(z_, faces))
                if not len(hit):
                    continue
                fa = shapely.area(faces[hit])
                ia = shapely.area(shapely.intersection(faces[hit], z_))
                hit = hit[ia > 0.5 * fa]
                if not len(hit):
                    continue
                if surface == "structure":
                    m[hit] = False
                    continue
                cc = shapely.get_coordinates(faces[hit], return_index=False)
                idx = shapely.get_num_coordinates(faces[hit])
                fid = np.repeat(np.arange(len(hit)), idx)
                zs = np.full(len(cc), self.wl) if surface == "water" else self.ground_z(cc[:, 0], cc[:, 1])
                zd = zfn(cc[:, 0], cc[:, 1])
                smax = np.full(len(hit), -np.inf)
                dmin = np.full(len(hit), np.inf)
                np.maximum.at(smax, fid, zs)
                np.minimum.at(dmin, fid, zd)
                conflict = smax + gap + 0.05 > dmin
                m[hit[conflict]] = False
                self.report["at_grade_level0"]["faces_kept_clear_below_deck"] += int((~conflict).sum())
            return m
        st = self.report["at_grade_level0"]
        keep = []
        own = pieces is not None              # Norway profile (M2-b): pieces/rest passed in and returned
        for p in (pieces if own else self.levels.get(0, [])):
            if p.faces is None or not len(p.faces):
                keep.append(p)
                continue
            m = keep_mask(p.faces, "water" if p.inp in WATER_INPUTS else
                          "structure" if p.inp in STRUCTURE_INPUTS else None)
            if m.all():
                keep.append(p)
                continue
            n = int((~m).sum())
            st["faces_dropped"] += n
            st["by_input"][p.inp] = st["by_input"].get(p.inp, 0) + n
            # M2-b: per piece, so a removed building or water area is visible in the report (not only a face count)
            c_ = shapely.centroid(shapely.coverage_union_all(p.faces[~m]))
            st.setdefault("pieces", []).append([p.inp, p.rec.key, int(round(float(shapely.area(p.faces[~m]).sum()) * 1e6)),
                                                int(round(float(shapely.area(p.faces[m]).sum()) * 1e6)),
                                                int(round(c_.x * 1000)), int(round(c_.y * 1000))])
            if not m.any():
                st["pieces_emptied"] += 1
                continue
            p.faces = p.faces[m]
            p.geom = shapely.coverage_union_all(p.faces)
            keep.append(p)
        if not own:
            self.levels[0] = keep
            rest = self.unowned.get(0, np.zeros(0, dtype=object))
        if len(rest):
            m = keep_mask(rest)
            st["faces_dropped"] += int((~m).sum())
            st["by_input"]["unclassified"] = int((~m).sum())
            st["unclassified_m2"] = int(round(float(shapely.area(rest[~m]).sum())))
            rest = rest[m]
        if not own:
            self.unowned[0] = rest
        return keep, rest

    def deck_ceiling(self, geom, exact=False):
        """Lowest admissible top for a level-0 structure under elevated decks (None if no deck overlaps).

        Exact over the EMITTED deck meshes (decks are composed first): a planar triangle's minimum is at a vertex, so
        the minimum vertex height of every non-vertical deck triangle meeting the footprint bounds the deck there.
        Bridges carry their own underside mesh (top <= underside - gap); other decks are slabs (top <= surface -
        thickness - gap)."""
        if getattr(self, "_deck_index", None) is None:
            t = self.P["deck_thickness_mm"] / 1000.0
            g2 = self.P["min_gap_mm"] / 1000.0
            polys, vals, tri3, offs = [], [], [], []
            for v, tri, is_bridge in getattr(self, "_deck_meshes", ()):
                if not len(tri):
                    continue
                a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
                cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
                m = cr != 0
                polys.append(shapely.polygons(np.stack([a[m, :2], b[m, :2], c[m, :2], a[m, :2]], axis=1)))
                off = g2 + (0.0 if is_bridge else t)
                vals.append(np.minimum(np.minimum(a[m, 2], b[m, 2]), c[m, 2]) - off)
                tri3.append(np.stack([a[m], b[m], c[m]], axis=1))
                offs.append(np.full(int(m.sum()), off))
            polys = np.concatenate(polys) if polys else np.zeros(0, dtype=object)
            self._deck_index = (shapely.STRtree(polys) if len(polys) else None, polys,
                                np.concatenate(vals) if vals else np.zeros(0),
                                np.concatenate(tri3) if tri3 else np.zeros((0, 3, 3)),
                                np.concatenate(offs) if offs else np.zeros(0))
        tree, polys, vals, tri3, offs = self._deck_index
        if tree is None:
            return None
        hit = tree.query(geom, predicate="intersects")
        if not len(hit):
            return None
        if not exact:
            return float(vals[hit].min())
        # EDGE-1 (pier bearing): the exact minimum over the footprint itself. Each deck triangle is planar, so its
        # minimum over (triangle  footprint) is attained at a vertex of that clipped polygon.
        best = np.inf
        for k in hit:
            piece = shapely.intersection(polys[k], geom)
            if piece.is_empty or piece.area <= 0:
                continue
            P3 = tri3[k]
            xy = shapely.get_coordinates(piece)
            M = np.column_stack([P3[:, :2], np.ones(3)])
            coef = np.linalg.solve(M, P3[:, 2])
            z = xy @ coef[:2] + coef[2]
            best = min(best, float(z.min()) - float(offs[k]))
        return best if np.isfinite(best) else float(vals[hit].min())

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

    def _plan_level0_structures(self):
        """Plan every level-0 building and pier top (deck meshes must already be emitted: deck_ceiling).

        QUAL-1 invariant: every level-0 arrangement face is emitted by exactly one owner. A pier that cannot be built
        (pier_no_headroom) is removed from level 0 and its faces are RELEASED to the owner the partition would have
        chosen without it (_release_level0), never left unowned (it was: a 1.66 m^2 shaft with no surface at any
        level inside a Rotterdam pand, where a BGT pijler at relatieveHoogteligging >= 1 had precedence -1).
        Piers are planned first so a receiving building is planned on its final footprint. Returns {id(piece): plan}
        and sets self._wall_levels."""
        L0 = self.levels.get(0, [])
        plans, self._wall_levels, dropped = {}, {}, []
        for p in L0:
            if p.inp == "bgt_overbruggingsdeel":
                plan = self._plan_pier(p)
                if plan is None:
                    dropped.append(p)
                else:
                    plans[id(p)] = plan
        if dropped:
            self._release_level0(dropped)
            L0 = self.levels.get(0, [])
        for p in L0:
            if p.inp == "bgt_pand":
                plan = self._plan_building(p)
                if plan is None:
                    plan = self._plan_building_bands(p)          # M2-c: never silently dropped
                    if plan is None:
                        self.report["dropped"]["building_no_admissible_top"] = \
                            self.report["dropped"].get("building_no_admissible_top", 0) + 1
                if plan is not None:
                    plans[id(p)] = plan
        for p in L0:
            plan = plans.get(id(p))
            if plan is None:
                continue
            for part in plan.get("parts", [plan]):
                ring = np.concatenate(meshing.rings_of(part.get("geom", p.geom)))
                kx, ky = meshing.lattice_key(ring[:, 0], ring[:, 1])
                for k in zip(kx.tolist(), ky.tolist()):
                    self._wall_levels.setdefault(k, set()).update((part["base"], part["top"]))
        self._wall_levels = {k: sorted(v) for k, v in self._wall_levels.items()}
        return plans

    def _release_level0(self, dropped):
        """Remove `dropped` level-0 pieces and hand each of their faces to the next owner by the partition's own rule
        (meshing._membership: lowest rank whose source polygon covers more than half of the face) among the remaining
        level-0 pieces, in level-0 order (= precedence order); faces no remaining source covers join the unowned
        remainder (emitted as ground_unclassified). Faces are moved unchanged (same arrangement, so every boundary
        vertex stays shared with its neighbours). Recorded in report['released_level0']."""
        gone = {id(p) for p in dropped}
        keep = [p for p in self.levels.get(0, []) if id(p) not in gone]
        faces = [p.faces for p in dropped if p.faces is not None and len(p.faces)]
        faces = np.concatenate(faces) if faces else np.zeros(0, dtype=object)
        src = np.array([p.src if p.src is not None else p.geom for p in keep], dtype=object)
        owner = meshing._membership(src, faces) if len(keep) and len(faces) else np.full(len(faces), -1, np.int64)
        rec = self.report.setdefault("released_level0", [])
        for p in dropped:
            rec.append([p.inp, p.rec.key, int(round(float(shapely.area(p.faces).sum()) * 1e6))
                        if p.faces is not None and len(p.faces) else 0])
        touched_water = False
        for j in sorted(set(owner.tolist())):
            fs = faces[owner == j]
            if j < 0:
                rest = self.unowned.get(0, np.zeros(0, dtype=object))
                self.unowned[0] = np.concatenate([rest, fs])
                self._unowned = self.unowned[0]
                rec.append(["unowned", "", int(round(float(shapely.area(fs).sum()) * 1e6))])
                touched_water |= bool(self.water_union.intersects(shapely.union_all(fs).buffer(1e-3)))
                continue
            q = keep[j]
            q.faces = np.concatenate([q.faces, fs]) if q.faces is not None else fs
            q.geom = shapely.coverage_union_all(q.faces)
            q.trimmed_m2 = max(0.0, (q.src.area if q.src is not None else q.geom.area) - q.geom.area)
            rec.append([q.inp, q.rec.key, int(round(float(shapely.area(fs).sum()) * 1e6))])
            if q.inp in WATER_INPUTS:
                touched_water = True
            elif q.inp not in STRUCTURE_INPUTS:
                touched_water |= bool(self.water_union.intersects(shapely.union_all(fs).buffer(1e-3)))
        self.levels[0] = keep
        if touched_water:
            # water outline / shore keys are derived from the level-0 pieces (build_ground): recompute them
            water = [p.geom for p in keep if p.inp == "bgt_waterdeel"]
            self.water_union = shapely.union_all(np.array(water, dtype=object)) if water else shapely.Polygon()
            shapely.prepare(self.water_union)
            self.set_shore([p for p in keep if p.inp == "bgt_waterdeel"],
                           [p for p in keep if p.inp not in ("bgt_waterdeel", "bgt_pand", "bgt_overbruggingsdeel")],
                           self.wl)

    def compose(self):
        self.features = []
        self.relations = []
        dtm_prov = self.inputs["ahn4_dtm"].provenance(steps=(TERRAIN_VERSION,))
        bbox_geom = shapely.box(*self.bbox)
        bbox_ring = shapely.boundary(bbox_geom)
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
        plans = self._plan_level0_structures()
        L0 = self.levels.get(0, [])                      # a dropped pier is no longer a level-0 piece (QUAL-1)
        piers = [p for p in L0 if p.inp == "bgt_overbruggingsdeel"]
        pier_union = shapely.union_all(np.array([p.geom for p in piers], dtype=object)) if piers else shapely.Polygon()
        # M3-B: LoD2.2 roofs for eligible building blocks (region param building_detail; compiler/real/buildings_detail.py)
        self._detail = buildings_detail.plan_scene_nl(self, L0, plans) if self.P.get("building_detail") == "lod22" else {}
        # level 0 draped / flat surfaces
        for p in L0:
            r = p.rec
            base_attrs = {"bgt_level": p.level, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6))}
            base_attrs.update({f"src_{k}": v for k, v in r.props.items() if v})
            if p.inp == "bgt_pand":
                if id(p) in plans:
                    pl = plans[id(p)]
                    if "parts" in pl:
                        for n, part in enumerate(pl["parts"]):
                            a = dict(base_attrs, trimmed_mm2=pl["trimmed_mm2"] if n == 0 else 0,
                                     building_split_parts=len(pl["parts"]), building_faces_to_ground_mm2=pl["ground_mm2"])
                            self._building(p, a, dtm_prov, part, suffix="" if n == 0 else f"#part{n}")
                    elif id(p) in self._detail:
                        buildings_detail.emit_nl(self, p, base_attrs, dtm_prov, pl, self._detail[id(p)])
                    else:
                        self._building(p, base_attrs, dtm_prov, pl)
                continue
            if p.inp == "bgt_overbruggingsdeel":
                if id(p) in plans:
                    self._pier(p, base_attrs, dtm_prov, plans[id(p)])
                continue
            cls, mat = material_of(p.inp, r.props)
            cls = kerbs.surface_class(self.P, p.inp, r.props, cls)        # M3-T3 hook (decision P)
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
            v, t = meshing.drape_faces(p.faces, kerbs.drape_fn(self, p))   # M3-T3 hook: ground_z unless kerbs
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
            v, t = meshing.drape_faces(rest_faces, kerbs.drape_fn(self, None))   # M3-T3 hook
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
        kerbs.emit(self, dtm_prov)                                  # M3-T3 hook: kerb walls (None unless kerbs)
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
            return None            # M2-c: compose splits it by band (_plan_building_bands); never silently dropped
        top = self.record_edit(ed, res[1], res[0])
        if top != roof:
            kind = Kind.INFERRED if abs(top - roof) > 0 else kind
            rule += "+step_lattice"
        return {"base": base, "top": top, "kind": kind, "rule": rule, "h": h, "edit": self.edit_attrs(src, ed)}

    def _plan_building_bands(self, p):
        """M2-c (DESIGN_M2c.md rule 3): a pand with no single admissible top under the emitted decks is split along its
        own level-0 faces (deck outlines and the field grid are noded into them). Faces under no deck keep the
        observed roof; faces under decks are grouped by min(roof, deck_ceiling(face)) floored to a band; each group is
        one prism part on the step lattice. Faces with no admissible top become draped ground (released to the level-0
        remainder, declared per key). None only if the pand has no faces."""
        if p.faces is None or not len(p.faces):
            return None
        r = p.rec
        bag = r.props.get("bag_pnd", "")
        h = self.heights.get(bag) if bag else None
        ring_pts = np.concatenate(meshing.rings_of(p.geom))
        base0 = float(self.field.sample(ring_pts[:, 0], ring_pts[:, 1]).min())
        if h is not None:
            roof, kind, rule = h.h_roof70_mm / 1000.0, Kind.OBSERVED, "3dbag_b3_h_dak_70p"
        else:
            roof, kind, rule = base0 + self.P["default_building_height_mm"] / 1000.0, Kind.INFERRED, \
                "default_height_no_3dbag_match"
        band = self.P.get("building_deck_band_mm", 1000) / 1000.0
        lims = [self.deck_ceiling(fc) for fc in p.faces]
        tops = np.array([roof if lm is None else np.floor(min(roof, lm) / band) * band for lm in lims])
        keys = np.rint(tops * 1000).astype(np.int64)
        parts, ground = [], []
        for kv in sorted(set(keys.tolist()), reverse=True):
            fi = np.flatnonzero(keys == kv)
            geom = shapely.coverage_union_all(p.faces[fi])
            cap = min((lims[i] for i in fi if lims[i] is not None), default=None)
            base = base0           # one base for every part: per-part bases differ by mm and split walls into slivers
            src, ed = roof, {"z": roof, "edits": []}
            z = float(tops[fi[0]])
            prule = rule
            if cap is not None and z < roof:
                z = self.record_edit(ed, "deck_clamp", z)        # min(roof, ceiling) floored to the band: a deck clamp
                prule += "+building_under_deck_band"
            elif cap is None and z - base < self.P["min_building_height_mm"] / 1000.0:
                z = self.record_edit(ed, "min_height_clamp", base + self.P["min_building_height_mm"] / 1000.0)
                prule += "+min_height_clamp"
            res = self.step_level_rule(z, self.ring_ground_max(geom), cap=cap)
            if res is None:
                ground.append(fi)
                continue
            top = self.record_edit(ed, res[1], res[0])
            pk = kind if (cap is None and top == roof) else Kind.INFERRED
            if top != z:
                prule += "+step_lattice"
            parts.append({"geom": geom, "base": base, "top": top, "kind": pk, "rule": prule, "h": h,
                          "edit": self.edit_attrs(src, ed)})
        gi = np.concatenate(ground) if ground else np.zeros(0, np.int64)
        g_m2 = float(shapely.area(p.faces[gi]).sum()) if len(gi) else 0.0
        if len(gi):
            self.unowned[0] = np.concatenate([self.unowned.get(0, np.zeros(0, dtype=object)), p.faces[gi]])
        delivered = sum(float(pt["geom"].area) for pt in parts)
        self.report.setdefault("building_split_under_deck", []).append(
            [r.key, len(parts), int(round(delivered * 1e6)), int(round(g_m2 * 1e6))])
        if not parts:
            self.report["dropped"]["building_faces_all_to_ground"] = \
                self.report["dropped"].get("building_faces_all_to_ground", 0) + 1
            return None
        return {"parts": parts, "base": min(pt["base"] for pt in parts), "top": max(pt["top"] for pt in parts),
                "ground_mm2": int(round(g_m2 * 1e6)),
                "trimmed_mm2": int(round(max(0.0, float(shapely.area(p.src)) - delivered) * 1e6))}

    def _building(self, p, attrs, dtm_prov, plan, suffix=""):
        r = p.rec
        base, roof, kind, rule, h = plan["base"], plan["top"], plan["kind"], plan["rule"], plan["h"]
        geom = plan.get("geom", p.geom)
        extra = [dtm_prov]
        if h is not None:
            extra.append(self.inputs["3dbag_pand"].provenance(steps=("b3_h_dak_70p@1",)))
            attrs.update(bag3d_h_maaiveld_mm=h.h_ground_mm, bag3d_h_dak_70p_mm=h.h_roof70_mm,
                         bag3d_h_dak_max_mm=h.h_roofmax_mm)
        rv, rt = meshing.flat(geom, roof)
        wv, wt = meshing.walls(geom, lambda x, y: np.full(np.shape(x), roof), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="building", z_rule=rule, base_mm=int(round(base * 1000)), roof_mm=int(round(roof * 1000)),
                     lod="LoD1-like extrusion of BGT footprint", **plan["edit"])
        # flat roof + vertical walls + DTM base are constructed (extrude-lod1 INFERS): surface INFERRED
        fpk = self.footprint_kind(p) if "geom" not in plan else Kind.INFERRED      # M2-c split part: not the source
        asr = (("footprint", fpk), ("height", kind), ("surface", Kind.INFERRED))
        steps = ("extrude-lod1@1",) + (("step-lattice@1",) if "step_lattice" in rule else ()) + \
            (("building-under-deck-band@1",) if "geom" in plan else ())
        self._add(self.inputs[p.inp].source_id, r.key + suffix, "building", meet(k for _, k in asr), v, t, attrs,
                  combine_prov(self.prov(p.inp, r), extra, steps), assertions=asr)

    def _plan_pier(self, p):
        ring = np.concatenate(meshing.rings_of(p.geom))
        base = float(self.level0_z(ring[:, 0], ring[:, 1]).min())
        if not self.water_union.is_empty and shapely.intersects(self.water_union, shapely.buffer(p.geom, 1e-3)):
            # M2-b: a pier standing in water is founded below the water surface. Its ring lies ON the water boundary
            # (the pier is cut out of the water polygon), where level0_z fell back to the DTM: bases 2.6-2.7 m above
            # the water (VAL-1 ground_contact.piers)
            base = min(base, self.wl)
        lim = self.deck_ceiling(p.geom, exact=self.P["pier_top_gap_mm"] < 2 * DEFAULT_POLICY.coincide_mm)
        if lim is None:
            top, rule = base + 1.0, "pier_default_1m"
        else:
            top, rule = lim + self.P["min_gap_mm"] / 1000.0 - self.P["pier_top_gap_mm"] / 1000.0, "pier_to_deck_underside"
            T = DEFAULT_POLICY.coincide_mm
            g_mm = max(int(self.P["pier_top_gap_mm"]), T + 1)
            if self.P["pier_top_gap_mm"] >= 2 * T:
                pass                                    # legacy declared gap: lattice rule below (M2-a/b behaviour)
            else:
                # EDGE-1 bearing: the pier head meets the deck at the closest separation the exact gate admits for two
                # flat surfaces (> T along the up axis; flat-flat contact within T is DOUBLE_OWNERSHIP, LOCAL-MEASURED:
                # a 0 mm gap failed the Bergen gate with min |dz| 7 mm). top = lowest underside vertex over the
                # footprint - (T + 1 mm), floored to the mm: NOT rounded to the 2T lattice, which would add up to 2T of
                # void. The head is far above its ring ground, so the lattice's ground rule is checked directly.
                top = np.floor((lim + self.P["min_gap_mm"] / 1000.0 - g_mm / 1000.0) * 1000.0) / 1000.0
                need = self.ring_ground_max(p.geom) + (T + 1) / 1000.0
                if top < max(need, base + 0.5):
                    self.report["dropped"]["pier_no_headroom"] = self.report["dropped"].get("pier_no_headroom", 0) + 1
                    return None
                return {"base": base, "top": top, "rule": "pier_bearing_gate_T",
                        "edit": self.edit_attrs(top, {"z": top, "edits": []})}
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
                  combine_prov(self.prov(p.inp, r), [dtm_prov], ("pier-prism@1", "step-lattice@1"
                                                                 if "step_lattice" in plan["rule"] else "pier-bearing@1")))

    def _deck_height(self, c, v):
        """Height assertion + attributes of deck vertices v (n,3) of component c (M2-a property-level provenance).
        OBSERVED only if EVERY vertex is a PC-1 observed fit value (seg_code 1/4) with no rule blend, no landing
        correction and no clamp (meet over vertices, no share threshold)."""
        zi = c["zinfo"](v[:, 0], v[:, 1])
        obs_code = np.isin(zi["code"], (1, 4))
        clamp = v[:, 2] - zi["z_pre"]
        unedited = obs_code & (zi["w_rule"] == 0) & (np.abs(zi["corr"]) < 5e-4) & (np.abs(clamp) < 5e-4)
        n = len(v)
        a = {"deck_z_observed_permille": int(round(1000.0 * unedited.sum() / n)) if n else 0,
             "deck_z_fit_code_permille": int(round(1000.0 * obs_code.sum() / n)) if n else 0,
             "deck_landing_corr_max_mm": int(round(float(np.abs(zi["corr"]).max()) * 1000)) if n else 0,
             "deck_clamp_max_mm": int(round(float(np.maximum(clamp, 0).max()) * 1000)) if n else 0}
        fit = c["fit"]
        if fit is not None:
            dev = np.abs(v[:, 2] - zi["z_obs"])[unedited]
            a.update(deck_fit_group=fit.group_id, deck_fit_status=fit.status,
                     deck_fit_n_points=int(fit.stats.get("n_points_deck") or 0),
                     deck_fit_n_inlier=int(fit.stats.get("n_points_inlier") or 0),
                     deck_fit_rmse_inlier_mm=int(fit.stats.get("rmse_inlier_mm") or 0),
                     deck_fit_mad_mm=int(fit.stats.get("mad_mm") or 0),
                     deck_fit_robust_sd_mm=int(fit.stats.get("robust_sd_mm") or 0),
                     deck_obs_max_dev_mm=int(np.ceil(float(dev.max()) * 1000)) if len(dev) else 0)
            obs_clamp = np.maximum(clamp, 0)[obs_code]
            big = obs_clamp > self.P.get("deck_obs_clamp_report_mm", 300) / 1000.0
            if big.any():
                self.report.setdefault("deck_obs_clamps_over_report", []).append(
                    {"group": fit.group_id, "vertices": int(big.sum()), "max_mm": int(round(float(obs_clamp.max()) * 1000))})
        # M2-b item 4: push of this deck by LOWER decks (z - ground-clamped z). An observed upper deck pushed up by a
        # rule-height lower deck would be an evidence inversion; it is reported (validator-visible attribute + report)
        push = np.maximum(v[:, 2] - zi["z_ground"], 0.0) if n else np.zeros(0)
        a["deck_lower_deck_push_max_mm"] = int(round(float(push.max()) * 1000)) if n else 0
        if n and push.max() > 5e-4:
            lows = [self.comps[i] for i in c.get("lower", [])]
            self.report.setdefault("deck_stack_push", []).append(
                {"upper_fit": fit.group_id if fit is not None else None, "upper_obs_vertices": int(obs_code[push > 5e-4].sum()),
                 "lower_fits": [lc["fit"].group_id if lc["fit"] is not None else None for lc in lows],
                 "vertices": int((push > 5e-4).sum()), "max_mm": int(round(float(push.max()) * 1000)),
                 "evidence_inversion": int(bool(obs_code[push > 5e-4].any() and any(lc["fit"] is None for lc in lows)))})
        if n and unedited.all():
            src, kind = "ahn4_class26_fit", Kind.OBSERVED
        elif fit is not None and obs_code.any():
            src, kind = "ahn4_fit+rule_blend_landing_clamp", Kind.INFERRED
        else:
            src, kind = "rule_plateau_ramp_clamp", Kind.INFERRED
        a["deck_z_source"] = src
        if n:
            ed = self.report.setdefault("displacement", {})
            for rule, d in (("deck_clamp_ground", np.maximum(clamp, 0)), ("deck_landing_blend", np.abs(zi["corr"]))):
                m = d > 5e-4
                if m.any():
                    s = ed.setdefault(rule, {"count": 0, "max_abs_mm": 0})
                    s["count"] += int(m.sum())
                    s["max_abs_mm"] = max(s["max_abs_mm"], int(round(float(d.max()) * 1000)))
        # EDGE-1 / M2-R2-06: the fit contributes whenever any vertex takes a fit value (codes 1-4, incl. interpolated
        # code 2 / ramp code 3) or a blend weight toward it (w_rule < 1), observed or not
        infl = (zi["code"] > 0) | (zi["w_rule"] < 1.0)
        a["deck_fit_influence_permille"] = int(round(1000.0 * infl.sum() / n)) if (n and fit is not None) else 0
        self._fit_influenced = bool(fit is not None and n and infl.any())
        return kind, a, bool(obs_code.any()), bool(not unedited.all())

    def _elevated(self, p, dtm_prov):
        r = p.rec
        c = self.comps[p.comp]
        zfn = c["zfn"]
        attrs = {"bgt_level": p.level, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6)), "deck_plateau_mm": c["plateau_mm"],
                 "deck_landings": c["landings"], "deck_ground_landings": c["ground_landings"],
                 "deck_at_grade_cells": len(c["acells"]), "clipped_by_region": c["clipped_by_region"]}
        attrs.update({f"src_{k}": v for k, v in r.props.items() if v})
        if p.inp == "bgt_pand":
            return
        tv, tt = meshing.drape_faces(p.faces, zfn)               # walkable top (joint strips excluded)
        hkind, hattrs, any_obs, any_rule = self._deck_height(c, tv) if len(tv) else (Kind.INFERRED, {}, False, True)
        attrs.update(hattrs)
        attrs["z_rule"] = {"ahn4_class26_fit": "deck_fit_observed"}.get(hattrs.get("deck_z_source"),
                                                                          "deck_fit_blend_rule_clamp" if any_obs
                                                                          else "deck_plateau_ramp_clamp")
        fit_infl = bool(len(tv)) and getattr(self, "_fit_influenced", False)
        self._fit_influenced = False
        steps = (("deck-z-observed@1",) if any_obs else ()) + (("deck-z-fit-influenced@1",) if fit_infl and not any_obs
                                                               else ()) + (("deck-z-rule@1",) if any_rule else ())
        fsteps = ("deck-z-observed@1",) if any_obs else ("deck-z-fit-influenced@1",)
        extra = [dtm_prov] + ([self.inputs["deck_fits"].provenance(steps=fsteps)] if (any_obs or fit_infl) else [])
        fpk = self.footprint_kind(p)
        if p.inp == "bgt_overbruggingsdeel":
            parts = [(tv, tt)]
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
                         src_type=r.props.get("type_overbruggingsdeel", ""), surface_model="solid")
            # top height may be observed; underside / walls / thickness are constructed (ESTIMATE): surface INFERRED
            asr = (("footprint", fpk), ("width", fpk), ("height", hkind), ("surface", Kind.INFERRED))
            self._add(self.inputs[p.inp].source_id, r.key, "bridge_structure", meet(k for _, k in asr), v, t, attrs,
                      combine_prov(self.prov(p.inp, r), extra, steps + ("deck-underside@1",)), assertions=asr)
            self._abutment(p, c, dtm_prov)
            return
        cls, mat = material_of(p.inp, r.props)
        cls = kerbs.surface_class(self.P, p.inp, r.props, cls)            # M3-T3 hook (decision P)
        attrs["material"] = mat
        # EDGE-1: what the free edges of this surface mean (wall_closure@2). A BGT kunstwerkdeel / overig bouwwerk above
        # level 0 (steiger, ponton) is emitted as a thin top-only deck: BGT and the PC-1 fit give its top only (no
        # thickness, underside or supports), so its free edges are declared physical (open_surface), not closed by
        # invented fascia. Travel surfaces above level 0 must be carried by a delivered structure (carried_surface).
        if cls == "structure":
            attrs.update(surface_model="open_surface",
                         surface_model_reason="bgt_top_only:no_thickness_underside_or_support_in_source")
        else:
            attrs["surface_model"] = "carried_surface"
        # draped on the fit model where observed (like the DTM drape): surface follows the height assertion
        asr = (("footprint", fpk), ("width", fpk), ("height", hkind), ("surface", hkind))
        self._add(self.inputs[p.inp].source_id, r.key, cls if cls != "terrain" else "deck_surface",
                  meet(k for _, k in asr), tv, tt, attrs, combine_prov(self.prov(p.inp, r), extra, steps),
                  assertions=asr)
        self._abutment(p, c, dtm_prov)

    def _abutment(self, p, c, dtm_prov):
        """Abutment wall where an at-grade zone meets kept ground under the deck (inside the footprint): vertical, from
        the emitted level-0 height up to the deck height. Emitted once per component, by the piece that covers the
        largest part of the line (deterministic)."""
        line = c.get("abut")
        if line is None or c.get("abut_done"):
            return
        pieces = [q for q in self.levels[c["level"]] if q.comp == p.comp]
        best = max(pieces, key=lambda q: (round(shapely.intersection(line, q.geom.buffer(1e-3)).length, 3), q.rec.key))
        if best is not p:
            return
        c["abut_done"] = True

        def bottom(x, y):
            z = self.ground_z(x, y)
            return np.where(shapely.contains_xy(self.water_union, x, y), np.maximum(z, self.wl), z)
        wv, wt = meshing.walls(None, c["zfn"], bottom, max_seg=self.field.cell, rings=meshing.lines_of(line))
        if not len(wt):
            return
        self._add(self.inputs[p.inp].source_id, p.rec.key + "#abutment", "bridge_abutment", Kind.INFERRED, wv, wt,
                  {"material": "concrete", "z_rule": "at_grade_zone_edge_ground_to_deck", "bgt_level": p.level,
                   "length_mm": int(round(line.length * 1000))},
                  combine_prov(self.prov(p.inp, p.rec), [dtm_prov], ("abutment-wall@1",)))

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
                 f.cls in ("road", "road_verge", "terrain", "water", "structure", "ground_unclassified", "footway")]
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
        terrain_adaptive.mark_shading(self.features, self.P)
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



def landing_runs(gi, st_ring, gp, dz):
    """M2-b: landing stations (indices gi into the ring-ordered station arrays, coordinates gp, height differences dz)
    -> runs of consecutive stations of one ring: [(LineString | Point, cumulative arc length, dz per station)]. A run
    crossing the ring start is closed. Along a run the landing correction is the arc-length linear interpolation of the
    station dz, exact at every station (run_correction)."""
    runs = landing_run_indices(gi, st_ring)
    return build_runs([[gi[k] for k in r] for r in runs], gp_by_station(gi, gp), {int(gi[k]): dz[k] for k in range(len(gi))})


def gp_by_station(gi, gp):
    return {int(i): gp[k] for k, i in enumerate(np.asarray(gi).tolist())}


def build_runs(groups, xy_of, dz_of):
    """groups: lists of station indices in ring order -> [(LineString | Point, cumulative arc length, dz per station)]."""
    built = []
    for r in groups:
        q = np.array([xy_of[int(i)] for i in r], np.float64)
        dz = np.array([dz_of[int(i)] for i in r], np.float64)
        if len(r) == 1:
            built.append((shapely.Point(q[0]), np.zeros(1), dz))
        else:
            cs = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            built.append((shapely.LineString(q), cs, dz))
    return built


def landing_run_indices(gi, st_ring):
    """Positions k into gi grouped into runs of consecutive stations of one ring (a run crossing the ring start is
    closed)."""
    runs, cur = [], []
    for k, i in enumerate(np.asarray(gi).tolist()):
        if cur and not (st_ring[i] == st_ring[gi[cur[-1]]] and i == gi[cur[-1]] + 1):
            runs.append(cur)
            cur = []
        cur.append(k)
    if cur:
        runs.append(cur)
    if len(runs) > 1:
        a0, z1 = gi[runs[0][0]], gi[runs[-1][-1]]
        rid = st_ring[a0]
        ring_idx = np.flatnonzero(st_ring == rid)
        if st_ring[z1] == rid and a0 == ring_idx[0] and z1 == ring_idx[-1]:
            runs[0] = runs.pop() + runs[0]
    return runs


def taper_groups(groups, st_ring, st_pos, ring_len, road_z, z_free, z0, contact, r, L_max):
    """M2-c landing taper (DESIGN_M2c.md, ONE mechanism). groups: landing runs as station-index lists in ring order.
    From both ends of every run the run continues station by station along its ring (u = arc distance from the run
    end) with deck target road + clip(z0 - road, -r u, +r u), where z0 is the deck without the extension (inside the
    cone the target IS z0: no edit). It stops at a station of another run or extension, at a station without
    transport contact, or beyond L_max (not at the first station inside the cone: the free deck may leave it again). Returns (groups with extensions, dz per station index for the
    extension stations, extension station count). The deck/road step along the outline is then continuous: 0 on the
    run, <= r u on the extension (exact at stations, linear between them)."""
    used = {int(i) for g in groups for i in g}
    dz_ext, out, n_ext = {}, [], 0
    for grp in groups:
        rid = int(st_ring[grp[0]])
        ridx = np.flatnonzero(st_ring == rid)
        n = len(ridx)
        pos = {int(i): k for k, i in enumerate(ridx.tolist())}
        Lr = float(ring_len[rid])
        ext = {}
        for direction, start in ((+1, int(grp[-1])), (-1, int(grp[0]))):
            ext[direction] = []
            k0, prev, u = pos[start], start, 0.0
            for step in range(1, n):
                i = int(ridx[(k0 + direction * step) % n])
                if i in used or not contact[i]:
                    break
                u += float(np.mod(direction * (st_pos[i] - st_pos[prev]), Lr))
                prev = i
                if u > L_max:
                    break
                d0 = z0[i] - road_z[i]
                dz_ext[i] = road_z[i] + float(np.clip(d0, -r * u, r * u)) - z_free[i]
                ext[direction].append(i)
                used.add(i)
                n_ext += 1
        out.append(ext[-1][::-1] + [int(i) for i in grp] + ext[+1])
    return out, dz_ext, n_ext


def run_correction(runs, L_corr, x, y):
    """Landing correction at (x, y): per run, dz at the nearest point of the run (arc-length linear between stations);
    runs combined by inverse squared distance (a point ON a run takes that run's value to ~1e-12), faded to 0 over
    L_corr from the nearest run (INFERRED)."""
    x = np.asarray(x, np.float64)
    y = np.asarray(y, np.float64)
    if not runs:
        return np.zeros(x.shape)
    P = shapely.points(x, y)
    num, den = np.zeros(x.shape), np.zeros(x.shape)
    dmin = np.full(x.shape, np.inf)
    for line, cs, dz in runs:
        d = shapely.distance(line, P)
        v = np.full(x.shape, dz[0]) if len(cs) == 1 else np.interp(shapely.line_locate_point(line, P), cs, dz)
        w = 1.0 / (d * d + 1e-12)
        num += w * v
        den += w
        dmin = np.minimum(dmin, d)
    return num / den * np.clip(1.0 - dmin / L_corr, 0.0, 1.0)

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
