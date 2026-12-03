"""Scene composition for one region (RD New / NAP working space -> SceneFeature list).

Ownership rule (ONE mechanism, replaces "drape everything on terrain"): for every BGT relative level L, the level's
current polygons form a planar partition resolved by an explicit class PRECEDENCE (higher precedence keeps its area,
lower precedence is trimmed; trimmed area recorded per feature). Each partition piece is one surface owned by exactly one
feature. Level-0 surfaces sample the single ground field (terrain.Field) or the recorded water level. Level >= 1 surfaces
are stacked decks whose Z comes from a documented INFERRED rule (plateau per level, ramps from landings, clamped to stay at
least min_gap above everything below). Different levels may overlap in XY but never at coincident Z (validated later).
Ground not covered by any level-0 BGT polygon becomes one 'ground_unclassified' feature.

Kind labelling: footprint/class from BGT is OBSERVED; a feature is OBSERVED only if its Z is observed too (DTM share of
void-filled vertices below a threshold, or 3D BAG heights). Water surfaces (configured level), decks (rule), piers, bank
walls and default-height buildings are INFERRED. Every inferred aspect is also named in attributes (z_rule, ...).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
import shapely

from ..observations import Kind, Provenance, Relation
from . import meshing
from .sources import load_3dbag, load_bgt, load_dtm, load_nwb, open_input
from .terrain import TERRAIN_VERSION, build_field

SCENE_VERSION = "scene@1"
LINE_CLASSES = ("road_centerline",)       # polyline features: not surface claims

# Evidence effect of every processing step used by the real path (terms.py gate; a floor, never an upgrade).
STEP_EVIDENCE = {
    "ahn-dtm": "PRESERVES", "bgt-ogc": "PRESERVES", "nwb-ogc": "PRESERVES", "3dbag-cityjson": "PRESERVES",
    "terrain-field": "PRESERVES",          # void-filled cells are flagged per feature (z_inferred_permille -> kind)
    "scene": "PRESERVES", "drape-cell-*": "PRESERVES", "drape-line": "PRESERVES", "extrude-lod1": "PRESERVES",
    "b3_h_dak_70p": "PRESERVES", "crossing-from-relatieveHoogteligging": "PRESERVES", "contrib:*": "PRESERVES",
    "drop-degenerate-tris": "PRESERVES",   # removes triangles with no surface (area <= 1.5e-6 m^2) after quantization
    "water-flat": "INFERS", "bank-wall": "INFERS", "pier-prism": "INFERS", "deck-z-rule": "INFERS",
    "deck-underside": "INFERS", "bbox-minus-bgt-level0": "INFERS",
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


@dataclass
class Piece:
    inp: str                   # input name (bgt_wegdeel ...) or role
    rec: object                # VectorRecord
    level: int
    geom: object               # owned area after precedence
    trimmed_m2: float = 0.0
    comp: int = -1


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
    def _partition(self, cands):
        """cands: [(precedence, inp, rec, geom)] -> [Piece] (one planar partition)."""
        cands = sorted(cands, key=lambda c: (c[0], c[1], c[2].key))
        geoms = np.array([c[3] for c in cands], dtype=object)
        tree = shapely.STRtree(geoms)
        li, ri = tree.query(geoms, predicate="intersects")
        m = li > ri                                        # ri has higher precedence (earlier in sorted order)
        li, ri = li[m], ri[m]
        inter = shapely.area(shapely.intersection(geoms[li], geoms[ri])) if len(li) else np.zeros(0)
        sig = inter > 1e-4
        winners = {}
        for a, b in zip(li[sig], ri[sig]):
            winners.setdefault(int(a), []).append(int(b))
        pieces = []
        min_area = self.P["min_area_mm2"] / 1e6
        for i, (pr, inp, rec, g) in enumerate(cands):
            own = g
            if i in winners:
                own = shapely.difference(g, shapely.union_all(geoms[sorted(winners[i])]))
            own = shapely.make_valid(own)
            polys = [p for p in shapely.get_parts(own) if p.geom_type == "Polygon" and p.area >= min_area]
            if not polys:
                self.report["dropped"].setdefault("trimmed_away_or_sliver", 0)
                self.report["dropped"]["trimmed_away_or_sliver"] += 1
                continue
            own = shapely.multipolygons(polys) if len(polys) > 1 else polys[0]
            pieces.append(Piece(inp, rec, rec.level, own, max(0.0, g.area - own.area)))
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
        self.levels = {L: self._partition(c) for L, c in sorted(by_level.items())}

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
        valid = self.dtm.z[np.isfinite(self.dtm.z)]
        self.g_ref = float(np.median(valid))
        self.report["ground"] = {"field_nodes": int(self.field.z.size), "field_inferred_nodes": int(self.field.inferred.sum()),
                                 "field_graded_nodes": int(self.field.graded.sum()),
                                 "g_ref_mm": int(round(self.g_ref * 1000)), "water_level_mm": self.P["water_level_nap_mm"]}

    def level0_upper(self, x, y):
        """Clamp reference for stacked surfaces: >= every level-0 surface (draped or water) near (x, y)."""
        return np.maximum(self.field.upper(x, y), self.wl)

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
        """Lowest admissible top for a level-0 structure under elevated decks (None if no deck overlaps)."""
        t = self.P["deck_thickness_mm"] / 1000.0
        g2 = self.P["min_gap_mm"] / 1000.0
        lim = None
        for c in self.comps:
            inter = shapely.intersection(c["geom"], geom)
            if inter.area <= 0.5:
                continue
            pts = np.vstack([np.concatenate([np.asarray(shapely.segmentize(shapely.linestrings(r), 1.0).coords)
                                             for r in meshing.rings_of(inter)]),
                             _grid_in(inter, 1.0)])
            pts = pts[shapely.intersects_xy(c["geom"], pts[:, 0], pts[:, 1])]
            if not len(pts):
                continue
            v = float(c["zfn"](pts[:, 0], pts[:, 1]).min()) - t - g2
            lim = v if lim is None else min(lim, v)
        return lim

    def deck_under_ok(self, x, y, ztop):
        gap = self.P["min_gap_mm"] / 1000.0
        t = self.P["deck_thickness_mm"] / 1000.0
        zb = ztop - t
        ok = zb >= self.level0_upper(x, y) + gap
        return zb, ok

    # ---- features ----------------------------------------------------------------------------------------------------------
    def z_kind(self, verts):
        """Kind from the share of vertices whose field value is void-filled (inferred weight > 0.5)."""
        if not len(verts):
            return Kind.INFERRED, 1000
        w = self.field.inferred_weight(verts[:, 0], verts[:, 1])
        pm = int(round(1000.0 * float((w > 0.5).sum()) / len(verts)))
        return (Kind.OBSERVED if pm <= self.P["observed_z_max_inferred_permille"] else Kind.INFERRED), pm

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
        # level 0 draped / flat surfaces
        for p in L0:
            r = p.rec
            base_attrs = {"bgt_level": p.level, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6))}
            base_attrs.update({f"src_{k}": v for k, v in r.props.items() if v})
            if p.inp == "bgt_pand":
                self._building(p, base_attrs, dtm_prov)
                continue
            if p.inp == "bgt_overbruggingsdeel":
                self._pier(p, base_attrs, dtm_prov)
                continue
            cls, mat = material_of(p.inp, r.props)
            if p.inp == "bgt_waterdeel":
                v, t = meshing.flat(p.geom, self.wl)
                attrs = dict(base_attrs, material=mat, z_rule="water_level_config", water_level_mm=self.P["water_level_nap_mm"])
                self._add(p.inp, r.key, cls, Kind.INFERRED, v, t, attrs,
                          combine_prov(self.prov(p.inp, r), [], ("water-flat@1",)), fp=p.geom)
                # bank walls from the water level up to the ground field, only on true shorelines: not on edges shared
                # with another water piece, not along the slice edge, not around piers (which have their own walls)
                shore = shapely.intersection(shapely.boundary(p.geom), shapely.boundary(self.water_union))
                shore = shapely.difference(shore, shapely.union_all([bbox_ring.buffer(0.01), pier_union.buffer(0.01)]))
                wv, wt = meshing.walls(None, self.field.sample, lambda x, y: np.full(np.shape(x), self.wl),
                                       max_seg=self.field.cell, rings=meshing.lines_of(shore))
                if len(wt):
                    self._add(p.inp, r.key + "#bank", "bank_wall", Kind.INFERRED, wv, wt,
                              {"material": "quay", "z_rule": "water_level_to_ground_field", "bgt_level": 0},
                              combine_prov(self.prov(p.inp, r), [dtm_prov], ("bank-wall@1",)))
                continue
            v, t = meshing.drape(p.geom, self.field)
            kind, pm = self.z_kind(v)
            attrs = dict(base_attrs, material=mat, z_rule="dtm_field" + ("_graded" if p.inp == "bgt_wegdeel" else ""),
                         z_inferred_permille=pm)
            self._add(p.inp, r.key, cls, kind, v, t, attrs, combine_prov(self.prov(p.inp, r), [dtm_prov], (cell_step,)),
                      fp=p.geom)
        # unclassified ground
        covered = shapely.union_all(np.array([p.geom for p in L0], dtype=object)) if L0 else shapely.Polygon()
        rest = shapely.difference(bbox_geom, covered)
        rest_polys = [g for g in shapely.get_parts(rest) if g.geom_type == "Polygon" and g.area >= self.P["min_area_mm2"] / 1e6]
        if rest_polys:
            g = shapely.multipolygons(rest_polys)
            v, t = meshing.drape(g, self.field)
            kind, pm = self.z_kind(v)
            prov = Provenance(DERIVED_SOURCE, f"{SCENE_VERSION}; region {self.region['name']}", dtm_prov.vintage,
                              dtm_prov.retrieved, "CC0-1.0", "BGT, Kadaster / PDOK (CC0 1.0) | " + dtm_prov.attribution,
                              (SCENE_VERSION, "bbox-minus-bgt-level0@1", cell_step),
                              tuple(sorted(set(self.inputs["bgt_wegdeel"].provenance().terms) | set(dtm_prov.terms))))
            self._add(DERIVED_SOURCE, f"unclassified-ground:{self.region['name']}", "ground_unclassified",
                      Kind.INFERRED if kind == Kind.INFERRED else Kind.UNKNOWN, v, t,
                      {"material": "ground", "z_rule": "dtm_field", "z_inferred_permille": pm, "parts": len(rest_polys),
                       "class_note": "no current BGT level-0 polygon covers this area"}, prov)
        # elevated levels
        for L in sorted(k for k in self.levels if k >= 1):
            for p in self.levels[L]:
                self._elevated(p, dtm_prov)
        self._nwb(dtm_prov)
        self._relations()

    def _add(self, source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None):
        source = prov.source_id            # identity key = (provenance source_id, external key); single authority
        clean = {}
        for k, val in attrs.items():
            if isinstance(val, bool):
                val = int(val)
            if isinstance(val, float):
                raise TypeError(f"float attribute {k}")
            clean[k] = val
        self.features.append(SceneFeature(source, key, cls, kind, np.asarray(v, np.float64), np.asarray(t, np.int64),
                                          clean, prov, lines, fp))

    def _building(self, p, attrs, dtm_prov):
        r = p.rec
        bag = r.props.get("bag_pnd", "")
        h = self.heights.get(bag) if bag else None
        ring_pts = np.concatenate(meshing.rings_of(p.geom))
        gz = self.field.sample(ring_pts[:, 0], ring_pts[:, 1])
        base = float(gz.min())
        min_h = self.P["min_building_height_mm"] / 1000.0
        extra = [dtm_prov]
        if h is not None:
            roof = h.h_roof70_mm / 1000.0
            kind, rule = Kind.OBSERVED, "3dbag_b3_h_dak_70p"
            extra.append(self.inputs["3dbag_pand"].provenance(steps=("b3_h_dak_70p@1",)))
            attrs.update(bag3d_h_maaiveld_mm=h.h_ground_mm, bag3d_h_dak_70p_mm=h.h_roof70_mm,
                         bag3d_h_dak_max_mm=h.h_roofmax_mm)
        else:
            roof = base + self.P["default_building_height_mm"] / 1000.0
            kind, rule = Kind.INFERRED, "default_height_no_3dbag_match"
        clamped = roof - base < min_h
        if clamped:
            roof = base + min_h
            kind, rule = Kind.INFERRED, rule + "+min_height_clamp"
        # a building under an elevated deck must stay below the deck underside (3D BAG heights there may describe the
        # deck itself, since AHN sees the top-most surface)
        lim = self.deck_ceiling(p.geom)
        if lim is not None and roof > lim:
            if lim < base + 0.5:
                self.report["dropped"]["building_under_deck_no_headroom"] = \
                    self.report["dropped"].get("building_under_deck_no_headroom", 0) + 1
                return
            roof = lim
            kind, rule = Kind.INFERRED, rule + "+roof_clamped_below_deck"
        rv, rt = meshing.flat(p.geom, roof)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), roof), lambda x, y: np.full(np.shape(x), base))
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="building", z_rule=rule, base_mm=int(round(base * 1000)), roof_mm=int(round(roof * 1000)),
                     lod="LoD1-like extrusion of BGT footprint")
        self._add(self.inputs[p.inp].source_id, r.key, "building", kind, v, t, attrs,
                  combine_prov(self.prov(p.inp, r), extra, ("extrude-lod1@1",)))

    def _pier(self, p, attrs, dtm_prov):
        r = p.rec
        ring = np.concatenate(meshing.rings_of(p.geom))
        base = float(self.level0_z(ring[:, 0], ring[:, 1]).min())
        lim = self.deck_ceiling(p.geom)
        tops = [] if lim is None else [lim + self.P["min_gap_mm"] / 1000.0 - self.P["pier_top_gap_mm"] / 1000.0]
        top = min(tops) if tops else base + 1.0
        if top < base + 0.5:
            self.report["dropped"]["pier_no_headroom"] = self.report["dropped"].get("pier_no_headroom", 0) + 1
            return
        rv, rt = meshing.flat(p.geom, top)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), top), lambda x, y: np.full(np.shape(x), base))
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="concrete", z_rule="pier_to_deck_underside" if tops else "pier_default_1m",
                     base_mm=int(round(base * 1000)), top_mm=int(round(top * 1000)))
        self._add(self.inputs[p.inp].source_id, r.key, "bridge_pier", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov(p.inp, r), [dtm_prov], ("pier-prism@1",)))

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
            tv, tt = meshing.drape(p.geom, self.field, zfn)          # top remainder not covered by deck surfaces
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
        v, t = meshing.drape(p.geom, self.field, zfn)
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
        is the compiler's guarantee (min_gap/2 margin), not a measured clearance."""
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
                    rp = self.inputs[inp_of[f.source_id]].provenance(steps=("crossing-from-relatieveHoogteligging@1",))
                    self.relations.append(Relation("crossing", (f.source_id, f.key), (u.source_id, u.key), clr,
                                                   Kind.OBSERVED, rp))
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
