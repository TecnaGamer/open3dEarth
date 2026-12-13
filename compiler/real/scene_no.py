"""Scene composition for the Norway profile (TASK M1-b, Bergen slice 1). Design: compiler/real/DESIGN_M1b_bergen.md.

Working space: region CRS (EPSG:25833 metres) + NN2000 heights. Same SceneFeature/relation contract as scene.py, so
the region pipeline, identity ledger, terms gate, ownership validator and products are shared unchanged.

ONE ownership mechanism (as scene.py): level-0 polygons form a planar partition by explicit PRECEDENCE; the residual
is terrain (DTM tiles). Terrain heights come only from the DTM field and are never modified. Stacked structures:
  * bridge decks (NVDB Bru): emitted only on field cells where the deck top - thickness - gap clears field.upper
    (and the water level); Z = NVDB centreline Z at the nearest projection (no cross-fall);
  * tunnels (NVDB Tunnelløp): per in-bbox endpoint a portal cut (removes terrain only inside the cut), then a bored
    section (floor = tunnel_road, ceiling + side walls = tunnel_bore) whose every vertex is verified at least `gap`
    below field.lower; terrain above the bore is NOT cut.
Every inferred value is labelled (kind, z_rule, *_rule attributes, processing steps with registered evidence effects).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import shapely

from ..observations import Kind, Provenance, Relation, meet
from . import meshing
from . import buildings_detail
from .scene import STEP_EVIDENCE as NL_STEP_EVIDENCE
from .scene import SceneBuilder, SceneFeature, _footprint, combine_prov  # noqa: F401
from ..ownership_exact import DEFAULT_POLICY
from .sources import load_dtm, open_input
from .sources_no import load_nvdb_objects, load_nvdb_segments, load_osm, refs_overlap, sea_polygon_ways
from .terrain import TERRAIN_VERSION, build_field, finish_field
from . import terrain_adaptive
from . import corridor_v1

SCENE_VERSION = "scene-no@1"
LINE_CLASSES = ("road_centerline", "bench", "sign")   # bench, sign: M3-V2 VISUAL-ONLY instance lines (no surface claim)

STEP_EVIDENCE = dict(NL_STEP_EVIDENCE, **{
    "hoydedata-wcs": "PRESERVES", "nvdb-vegobjekt": "PRESERVES", "nvdb-vegnett": "PRESERVES", "osm-overpass": "PRESERVES",
    "tile-minus-level0": "INFERS",           # tile footprint = remainder after (inferred) road buffers: not observed
    "osm-height-tag": "PRESERVES", "dom-comparison-attr": "PRESERVES", "coastline-sea": "PRESERVES",
    "osm-levels-height": "INFERS", "default-height": "INFERS", "roof-slope-raise": "INFERS",
    "roof-clamp-below-deck": "INFERS", "road-buffer-width": "INFERS", "pond-level": "INFERS",
    "deck-nvdb-z": "INFERS", "tunnel-corridor": "INFERS", "tunnel-portal-cut": "INFERS", "bore-side-offset": "INFERS",
    "crossing-from-nvdb-bru": "PRESERVES", "crossing-from-nvdb-tunnellop": "PRESERVES",
    "clearance-policy": "INFERS",
})

# level-0 precedence (lower wins)
PREC = {"tunnel_cut": 0, "pier": 1, "building": 1, "road_car": 2, "road_lane": 3, "road_cycle": 4, "road_walk": 4,
        "road_sidewalk": 5, "road_stairs": 6, "water": 7}
CAR = {"Enkel bilveg", "Kanalisert veg", "Rampe"}
WALK = {"Gangveg": ("road_walk", "pavement"), "Gågate": ("road_walk", "pavement"),
        "Fortau": ("road_sidewalk", "pavement"), "Trapp": ("road_stairs", "pavement"),
        "Gang- og sykkelveg": ("road_cycle", "bike_path"), "Sykkelveg": ("road_cycle", "bike_path")}
LOWER_CLASSES = ("road", "terrain", "water", "footway")
WALK_ROLES = ("road_walk", "road_sidewalk", "road_cycle", "road_stairs")     # M3-T3: walkable-only (decision P)


@dataclass
class Cand:
    key: str
    data: object
    level: int = 0


def _substring(line, a, b):
    from shapely.ops import substring
    return substring(line, a, b)


class CentrelineZ:
    """z(x, y) = NVDB centreline Z at the nearest projection onto the observed 3D polyline (vectorised)."""
    def __init__(self, line_xyz: np.ndarray):
        self.xyz = np.asarray(line_xyz, np.float64)
        self.line = shapely.linestrings(self.xyz[:, :2])
        seg = np.hypot(*np.diff(self.xyz[:, :2], axis=0).T)
        self.cum = np.concatenate([[0.0], np.cumsum(seg)])

    def __call__(self, x, y):
        x = np.asarray(x, np.float64)
        y = np.asarray(y, np.float64)
        if not x.size:
            return np.zeros(x.shape)
        s = shapely.line_locate_point(self.line, shapely.points(x, y))
        return np.interp(s, self.cum, self.xyz[:, 2])


class NorwaySceneBuilder(SceneBuilder):
    def __init__(self, region: dict, data_root):
        self.region = region
        self.P = region["params"]
        self.bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
        self.epsg = int(region["crs_epsg"])
        self.data_root = data_root
        self.inputs = {n: open_input(n, s, data_root) for n, s in sorted(region["inputs"].items())}
        self.report = {"inputs": {}, "dropped": {}, "notes": [], "structures": {}}
        self.comps = []

    def _drop(self, what, n=1):
        self.report["dropped"][what] = self.report["dropped"].get(what, 0) + n

    # ---- loading -------------------------------------------------------------------------------------------------
    def load(self):
        I = self.inputs
        self.dtm = load_dtm(I["dtm"], self.bbox, self.epsg)
        self.report["inputs"]["dtm"] = {"nodata_share_permille": self.dtm.nodata_share_permille}
        self.dom = load_dtm(I["dom"], self.bbox, self.epsg) if "dom" in I else None
        if self.dom is not None:
            self.report["inputs"]["dom"] = {"nodata_share_permille": self.dom.nodata_share_permille,
                                            "use": "comparison attribute only (never terrain)"}
        self.bridges, r = load_nvdb_objects(I["nvdb_bru"], self.bbox)
        self.report["inputs"]["nvdb_bru"] = r.to_record()
        self.tunnels, r = load_nvdb_objects(I["nvdb_tunnellop"], self.bbox)
        self.report["inputs"]["nvdb_tunnellop"] = r.to_record()
        self.segments, r = load_nvdb_segments(I["nvdb_vegnett"], self.bbox)
        self.report["inputs"]["nvdb_vegnett"] = r.to_record()
        self.osm, r = load_osm(I["osm"], self.bbox, self.epsg)
        self.osm_vintage = I["osm"].sidecar.get("source_version", "unknown")
        self.report["inputs"]["osm"] = r.to_record()

    def prov(self, name, rec=None, steps=()):
        v = getattr(rec, "vintage", None) if rec is not None else None
        return self.inputs[name].provenance(vintage=v or None, steps=steps)

    def osm_prov(self, steps=()):
        return self.inputs["osm"].provenance(vintage=self.osm_vintage, steps=steps)

    # ---- ground / water --------------------------------------------------------------------------------------------
    def build_ground(self):
        self.field = build_field(self.dtm, self.bbox, self.P["drape_cell_mm"] / 1000.0, None, 1)
        self.wl = self.P["sea_level_mm"] / 1000.0
        self.sea, votes, self.sea_ways = sea_polygon_ways(self.osm["coastline"], self.bbox)      # EDIT-25: provenance from the same set as the geometry
        self.report["sea"] = {"area_m2": int(round(self.sea.area)), **votes}
        self._terrain_lines = []
        if self.P.get("terrain_mode", "grid") == "adaptive":     # M3-T (DESIGN_M3T.md): source-resolution field
            self.field = terrain_adaptive.prepare_field(self.dtm, self.bbox, self.P)   # lines: compose (deck outlines)
        self.field = finish_field(self.field, getattr(self, "sculpt_ops", None))     # TERRAIN-1: the one factory (adaptive: refused by the ops plan)
        self.water_union = self.sea                       # used by level0 bounds (ponds handled by their own level)
        shapely.prepare(self.water_union)
        self.dtm_prov = self.inputs["dtm"].provenance(steps=(TERRAIN_VERSION,))
        self.report["ground"] = {"field_nodes": int(self.field.z.size), "field_inferred_nodes": int(self.field.inferred.sum()),
                                 "sea_level_mm": self.P["sea_level_mm"]}

    def level0_upper(self, x, y):
        """>= every EMITTED level-0 surface near (x, y), including shore-raised ground (M1-R03)."""
        return np.maximum(np.maximum(self.field.upper(x, y), self.wl), self.shore_upper(x, y))

    def level0_lower(self, x, y):
        lo = self.field.lower(x, y)
        inw = shapely.contains_xy(self.water_union, x, y)
        return np.where(inw, np.minimum(lo, self.wl), lo)

    # ---- bridges ---------------------------------------------------------------------------------------------------
    def build_decks(self):
        """NVDB Bru -> deck components (M2-b: the Rotterdam at-grade landing mechanism, ported).

        Per bridge: footprint fp = flat buffer of the NVDB centreline by Bredde / 2. Landings are outline stations on the
        flat end caps of fp where a NVDB road segment continues outside the deck; dz = ground - NVDB Z there. An end with
        |dz| > deck_max_landing_step is an ELEVATED end (NVDB Z is observed; reported, no blend). The landing correction
        is the arc-length run interpolation of scene.run_correction (exact at stations), faded over max(blend_min,
        |dz| / ramp slope). Cells: CLEAR where the corrected top clears the cell-local level-0 bound by min_gap
        (+50 mm sampling margin); AT-GRADE (A) = non-clear cells 4-connected to a landing cell. The deck is fp restricted
        to CLEAR + A cells. In A there is no ground (level-0 faces dropped, compose) and no clamp; elsewhere the clamp
        reference is the cell-local bound (as scene.py). A 5 mm joint insets the deck along its outline inside A; an
        abutment wall closes A / non-A boundaries inside the deck."""
        from .scene import landing_runs, run_correction
        t = self.P["deck_thickness_mm"] / 1000.0
        gap = self.P["min_gap_mm"] / 1000.0
        slope = self.P.get("ramp_slope_permille", 50) / 1000.0
        blend_min = self.P.get("deck_blend_min_mm", 10000) / 1000.0
        max_step = self.P.get("deck_max_landing_step_mm", 1000) / 1000.0
        f = self.field
        cs = f.cell
        box = shapely.box(*self.bbox)
        inner_box = shapely.buffer(box, -1.0)
        roads = [s.line[:, :2] for s in self.segments
                 if s.props["detaljniva"] != "Vegtrase" and (s.props["type_veg"] in CAR or s.props["type_veg"] in WALK)]
        road_union = shapely.union_all([shapely.linestrings(r) for r in roads if len(r) >= 2]) if roads \
            else shapely.LineString()
        shapely.prepare(road_union)
        decks, skipped = [], []
        self.report["deck_ends"] = []
        for b in self.bridges:
            name = b.props.get("name", "")
            w = b.props.get("bredde_mm", 0) / 1000.0
            width_rule = "nvdb_bredde"
            if w <= 0:
                w, width_rule = self.P["default_deck_width_mm"] / 1000.0, "default_deck_width"
            if b.props.get("bru_kategori", "") == "St\u00f8ttekonstruksjon":
                # a retaining structure (NVDB Brukategori), not a deck: M1/M2-a dropped it only because its mask was
                # too small; with landings it would be emitted as a slab (M2-b: explicit rule, reported)
                skipped.append([b.key, name, "not_a_deck (%s)" % b.props.get("bru_kategori", "")])
                continue
            zf = CentrelineZ(b.line)
            fp = shapely.intersection(shapely.buffer(zf.line, w / 2.0, cap_style="flat"), box)
            if fp.is_empty or fp.area < 1.0:
                skipped.append([b.key, name, "outside"])
                continue
            fp = shapely.make_valid(fp)
            fpp = [p for p in shapely.get_parts(fp) if p.geom_type == "Polygon"]
            fp = max(fpp, key=lambda p: p.area) if len(fpp) == 1 else shapely.union_all(fpp)
            # ---- landing stations on the end caps ----------------------------------------------------------------
            lines = [p for p in shapely.get_parts(fp) if p.geom_type == "Polygon"]
            P_, N_, R_, Z_, base = [], [], [], [], 0
            for poly in lines:
                pts, nrm, rr, _, zs = self._outline_stations(poly, self.P.get("deck_station_mm", 500) / 1000.0)
                P_.append(pts), N_.append(nrm), R_.append(rr + base), Z_.append(zs)
                base += int(rr.max()) + 1 if len(rr) else 0
            pts, nrm, st_ring, st_z = (np.concatenate(P_), np.concatenate(N_), np.concatenate(R_), np.concatenate(Z_))
            xyz = zf.xyz
            land_idx, ends = [], []
            for E, T in ((xyz[0, :2], xyz[1, :2] - xyz[0, :2]), (xyz[-1, :2], xyz[-2, :2] - xyz[-1, :2])):
                T = T / max(np.hypot(*T), 1e-12)          # inward tangent at this end
                if b.props.get("byggverkstype", "").startswith("Tunnelportal"):
                    # NVDB says this structure is a tunnel portal (a lid over the tunnel mouth, cf. the Nygard lids):
                    # the road passes UNDER it into the tunnel, so its ends are not road landings (M2-b: treating
                    # them as landings dropped the Floyfjell portal cut and its road under an at-grade zone)
                    ends.append({"end": [int(round(E[0] * 1000)), int(round(E[1] * 1000))], "status": "tunnel_portal_structure"})
                    continue
                if not shapely.contains_xy(inner_box, E[0], E[1]):
                    ends.append({"end": [int(round(E[0] * 1000)), int(round(E[1] * 1000))], "status": "outside_or_region_edge"})
                    continue
                rel = pts - E
                on_cap = (np.abs(rel @ T) < 0.01) & (np.hypot(rel[:, 0], rel[:, 1]) <= w / 2.0 + 0.01)
                probe = shapely.difference(shapely.buffer(shapely.Point(E), 3.0), fp)
                if not on_cap.any():
                    ends.append({"end": [int(round(E[0] * 1000)), int(round(E[1] * 1000))], "status": "no_cap"})
                    continue
                if not shapely.intersects(road_union, probe):
                    ends.append({"end": [int(round(E[0] * 1000)), int(round(E[1] * 1000))], "status": "no_road",
                                 "stations": int(on_cap.sum())})
                    continue
                k = np.flatnonzero(on_cap)
                dz = st_z[k] - zf(pts[k, 0], pts[k, 1])
                rec = {"end": [int(round(E[0] * 1000)), int(round(E[1] * 1000))], "stations": int(len(k)),
                       "dz_min_mm": int(round(float(dz.min()) * 1000)), "dz_max_mm": int(round(float(dz.max()) * 1000))}
                # PC-1 rule per station (as scene.py): observed NVDB Z more than max_step from the road = elevated end
                okl = np.abs(dz) <= max_step
                rec["landing_stations"] = int(okl.sum())
                rec["status"] = "landing" if okl.all() else ("partial_landing" if okl.any() else "elevated_end")
                land_idx.extend(k[okl].tolist())
                ends.append(rec)
            gi = np.asarray(sorted(set(land_idx)), np.int64)
            gp = pts[gi] if len(gi) else np.zeros((0, 2))
            dz_l = st_z[gi] - zf(gp[:, 0], gp[:, 1]) if len(gi) else np.zeros(0)
            runs = landing_runs(gi, st_ring, gp, dz_l) if len(gi) else []
            L_corr = max(blend_min, float(np.abs(dz_l).max()) / slope) if len(dz_l) else blend_min
            d = {"rec": b, "zf_obs": zf, "w": w, "width_rule": width_rule, "level": 1, "trimmed_m2": 0.0, "fp": fp,
                 "runs": runs, "L_corr": L_corr, "land_idx": gi, "ends": ends}

            def zpre(x, y, d=d, zf=zf):
                return zf(x, y) + run_correction(d["runs"], d["L_corr"], x, y)
            # ---- cells ---------------------------------------------------------------------------------------------
            full, cut = meshing.grid_pieces(fp, f.x0, f.y0, cs)
            cells = np.concatenate([full, cut]) if len(cut) else full
            if not len(cells):
                skipped.append([b.key, name, "no_cells"])
                continue
            bx = shapely.bounds(cells)
            ci = np.floor((bx[:, 0] + 1e-9 - f.x0) / cs).astype(np.int64)
            cj = np.floor((bx[:, 1] + 1e-9 - f.y0) / cs).astype(np.int64)
            cxs = np.stack([bx[:, 0], bx[:, 2], bx[:, 2], bx[:, 0], (bx[:, 0] + bx[:, 2]) / 2], axis=1)
            cys = np.stack([bx[:, 1], bx[:, 1], bx[:, 3], bx[:, 3], (bx[:, 1] + bx[:, 3]) / 2], axis=1)
            ztop = zpre(cxs.ravel(), cys.ravel()).reshape(cxs.shape).min(axis=1)
            up = self.level0_cell_max(ci, cj)
            # M2-a deck mask (top clears the emitted ground by min_gap), now on the landing-corrected top
            clear = ztop - gap - 0.05 >= up
            if not clear.any():
                skipped.append([b.key, name, "never_clears_ground (%s)" % b.props.get("bru_kategori", "")])
                continue
            keys = ci * (1 << 32) + cj
            key_of = {int(k): n for n, k in enumerate(keys.tolist())}
            fail = {int(k) for k in keys[~clear].tolist()}
            seeds = set()
            for (x_, y_) in gp:
                for dx in (-1e-6, 1e-6):
                    for dy in (-1e-6, 1e-6):
                        k = int(np.floor((x_ + dx - f.x0) / cs)) * (1 << 32) + int(np.floor((y_ + dy - f.y0) / cs))
                        if k in fail:
                            seeds.add(k)
            acells, stack = set(), sorted(seeds)
            while stack:
                k = stack.pop()
                if k in acells:
                    continue
                acells.add(k)
                a, c = k >> 32, k & 0xFFFFFFFF
                for nk in ((a + 1) * (1 << 32) + c, (a - 1) * (1 << 32) + c, a * (1 << 32) + c + 1, a * (1 << 32) + c - 1):
                    if nk in fail and nk not in acells:
                        stack.append(nk)
            keep = clear | np.isin(keys, np.array(sorted(acells), np.int64))
            cb = shapely.box(f.x0 + ci[keep] * cs, f.y0 + cj[keep] * cs, f.x0 + (ci[keep] + 1) * cs, f.y0 + (cj[keep] + 1) * cs)
            e = shapely.intersection(shapely.union_all(cb), fp)
            parts = [p for p in shapely.get_parts(shapely.make_valid(e)) if p.geom_type == "Polygon"
                     and p.area >= self.P["min_deck_area_mm2"] / 1e6]
            if not parts:
                skipped.append([b.key, name, "elevated_part_too_small (%s)" % b.props.get("bru_kategori", "")])
                continue
            d.update(geom=shapely.union_all(parts), acells=acells, foot=np.sort(keys[keep]),
                     a_arr=np.array(sorted(acells), np.int64))
            d["zfn"] = self._deck_zfn(d, zpre, gap)
            self.report["deck_ends"].append({"key": b.key, "name": name, "ends": ends, "at_grade_cells": len(acells),
                                             "landing_dz_max_mm": int(round(float(np.abs(dz_l).max()) * 1000))
                                             if len(dz_l) else 0})
            decks.append(d)
        # overlapping decks at similar heights: the later NVDB id yields (deterministic); clearly stacked decks stay
        for i in range(len(decks)):
            for j in range(i + 1, len(decks)):
                a, c = decks[i], decks[j]
                inter = shapely.intersection(a["geom"], c["geom"])
                if inter.area <= 1e-5:
                    continue
                pts = np.vstack([_grid_pts(inter, 1.0), shapely.get_coordinates(shapely.point_on_surface(inter))])
                dz = a["zfn"](pts[:, 0], pts[:, 1]) - c["zfn"](pts[:, 0], pts[:, 1])
                if np.all(dz >= t + 2 * gap) or np.all(-dz >= t + 2 * gap):
                    continue
                before = c["geom"].area
                # mitre joins (M2-b): round 1 cm arcs have ~2 mm vertices that fold under the 1 mm weld
                c["geom"] = shapely.make_valid(shapely.difference(c["geom"], shapely.buffer(a["geom"], 0.01,
                                                                                            join_style="mitre")))
                c["geom"] = shapely.union_all([p for p in shapely.get_parts(c["geom"]) if p.geom_type == "Polygon"
                                               and p.area >= self.P["min_deck_area_mm2"] / 1e6] or [shapely.Polygon()])
                c["trimmed_m2"] += before - c["geom"].area
        self.comps = [d for d in decks if not d["geom"].is_empty]
        for d in self.comps:
            self._deck_joint(d)
        self.report["structures"]["bridges_emitted"] = [[d["rec"].key, d["rec"].props.get("name", ""),
                                                         int(round(d["geom"].area))] for d in self.comps]
        self.report["structures"]["bridges_not_emitted"] = skipped

    def _deck_zfn(self, d, zpre, gap):
        f = self.field
        cs = f.cell
        nx_c, ny_c = f.z.shape[1] - 1, f.z.shape[0] - 1

        def zfn(x, y):
            """Corrected NVDB top, clamped to the cell-local level-0 bound + gap over every touched deck cell that is
            NOT at-grade (scene.py clamp_ref rule); unclamped where every touched cell is at-grade."""
            x = np.asarray(x, np.float64)
            y = np.asarray(y, np.float64)
            z = zpre(x, y)
            ref = np.full(np.shape(x), -np.inf)
            for dx in (-1e-6, 1e-6):
                for dy in (-1e-6, 1e-6):
                    ci = np.floor((x + dx - f.x0) / cs).astype(np.int64)
                    cj = np.floor((y + dy - f.y0) / cs).astype(np.int64)
                    k = ci * (1 << 32) + cj
                    use = np.isin(k, d["foot"]) & ~np.isin(k, d["a_arr"])
                    if use.any():
                        cm = self.level0_cell_max(np.clip(ci[use], 0, nx_c - 1), np.clip(cj[use], 0, ny_c - 1))
                        ref[use] = np.maximum(ref[use], cm)
            return np.where(np.isfinite(ref), np.maximum(z, ref + gap), z)
        d["zpre"] = zpre
        return zfn

    def _deck_joint(self, d):
        """At-grade zone, 5 mm joint along the outline inside it, abutment line, and the drawn top geometry."""
        f = self.field
        jw = self.P.get("deck_joint_mm", 5) / 1000.0
        g = d["geom"]
        d["joint"] = d["abut"] = None
        d["draw"] = g
        d["zone"] = None
        if not d["acells"]:
            return
        ks = d["a_arr"]
        ci, cj = ks >> 32, ks & 0xFFFFFFFF
        abox = shapely.union_all(shapely.box(f.x0 + ci * f.cell, f.y0 + cj * f.cell, f.x0 + (ci + 1) * f.cell,
                                             f.y0 + (cj + 1) * f.cell))
        zone = shapely.intersection(g, abox)
        d["zone"] = zone if not zone.is_empty else None
        seg = shapely.intersection(shapely.boundary(g), abox)
        if jw > 0 and not seg.is_empty:
            # flat caps / mitre joins: a round 5 mm cap has sub-mm arc vertices that fold under the 1 mm weld
            j = shapely.intersection(shapely.buffer(seg, jw, cap_style="flat", join_style="mitre"), g)
            if not j.is_empty and j.area > 0:
                d["joint"] = j
                dr = shapely.make_valid(shapely.difference(g, j))
                d["draw"] = shapely.union_all([p for p in shapely.get_parts(dr) if p.geom_type == "Polygon"])
        inner = shapely.intersection(shapely.boundary(abox), g)
        inner = shapely.difference(inner, shapely.buffer(shapely.boundary(g), 1e-4))
        d["abut"] = inner if not inner.is_empty else None

    def refine_landings(self):
        """Phase 2 (after the level-0 partition, M2-b): landing dz from the level-0 mesh nodes on the deck outline
        (ground_z at the nodes, linear between them: what the approach-road mesh carries), same landing stations
        as phase 1 by rule (cap + road + |dz| <= max_step); at-grade cells and geometry stay as decided."""
        from .scene import landing_runs
        L0f = [p.faces for p in self.L0 if p.faces is not None and len(p.faces)] + [self._unowned]
        L0f = np.concatenate([np.asarray(a, dtype=object) for a in L0f if len(a)])
        nv = np.unique(np.rint(shapely.get_coordinates(L0f) * 1000.0).astype(np.int64), axis=0) / 1000.0
        self._l0_nodes, self._l0_tree = nv, shapely.STRtree(shapely.points(nv))
        slope = self.P.get("ramp_slope_permille", 50) / 1000.0
        blend_min = self.P.get("deck_blend_min_mm", 10000) / 1000.0
        for d in self.comps:
            if not len(d["land_idx"]):
                continue
            fp = d["fp"]
            P_, R_, Z_, base = [], [], [], 0
            for poly in [p for p in shapely.get_parts(fp) if p.geom_type == "Polygon"]:
                pts, _, rr, _, zs = self._outline_stations(poly, self.P.get("deck_station_mm", 500) / 1000.0)
                P_.append(pts), R_.append(rr + base), Z_.append(zs)
                base += int(rr.max()) + 1 if len(rr) else 0
            pts, st_ring, st_z = np.concatenate(P_), np.concatenate(R_), np.concatenate(Z_)
            old = d["runs"]
            on_run = np.zeros(len(pts), bool)
            for line, _, _ in old:
                on_run |= shapely.distance(line, shapely.points(pts)) < 1e-6
            gi = np.flatnonzero(on_run)
            if not len(gi):
                continue
            gp = pts[gi]
            dz = st_z[gi] - d["zf_obs"](gp[:, 0], gp[:, 1])
            d["runs"] = landing_runs(gi, st_ring, gp, dz)
            d["L_corr"] = max(blend_min, float(np.abs(dz).max()) / slope)
            d["landing_pts"] = gp
            taper = self.P.get("deck_taper_permille", 0) / 1000.0
            if taper > 0:
                # M2-c (DESIGN_M2c.md): bounded-rate taper beyond the run ends along the outline (same rule as scene.py)
                from .scene import build_runs, landing_run_indices, run_correction, taper_groups
                polys = [p for p in shapely.get_parts(fp) if p.geom_type == "Polygon"]
                S_, ring_len = [], []
                for poly in polys:
                    _, nrm_, rr_, ss_, _ = self._outline_stations(poly, self.P.get("deck_station_mm", 500) / 1000.0)
                    S_.append(ss_)
                    ring_len.extend(shapely.length(r) for r in [poly.exterior, *poly.interiors])
                st_pos = np.concatenate(S_)
                _, nrm_all, _, _, _ = zip(*[self._outline_stations(poly, self.P.get("deck_station_mm", 500) / 1000.0)
                                            for poly in polys])
                nrm_all = np.concatenate(nrm_all)
                pa, pb = pts + 0.1 * nrm_all, pts - 0.1 * nrm_all      # just across the joint
                p_out = np.where((~shapely.contains_xy(fp, pa[:, 0], pa[:, 1]))[:, None], pa, pb)
                roads = [p.geom for p in self.L0 if p.inp.startswith("road_")]
                contact = np.zeros(len(pts), bool)
                if roads:
                    contact[shapely.STRtree(roads).query(shapely.points(p_out), predicate="intersects")[0]] = True
                # only inside the at-grade zone: there the deck IS the surface (no clamp, no abutment). Outside it the
                # slab, its clearance clamp and the abutment walls were sized in phase 1; a taper there gave
                # DOUBLE_OWNERSHIP (steep) deck/abutment pairs in the gate (first Bergen run, 2 errors)
                a_arr = d.get("a_arr", np.zeros(0, np.int64))
                non_a = np.setdiff1d(d.get("foot", np.zeros(0, np.int64)), a_arr)
                f = self.field
                ci0 = np.floor((pts[:, 0] - f.x0) / f.cell).astype(np.int64)
                cj0 = np.floor((pts[:, 1] - f.y0) / f.cell).astype(np.int64)
                for dx in (-1, 0, 1):          # keep one field cell away from any non-at-grade deck cell (abutment)
                    for dy in (-1, 0, 1):
                        contact &= ~np.isin((ci0 + dx) * (1 << 32) + cj0 + dy, non_a)
                for dx in (-1e-6, 1e-6):
                    for dy in (-1e-6, 1e-6):
                        ci = np.floor((pts[:, 0] + dx - f.x0) / f.cell).astype(np.int64)
                        cj = np.floor((pts[:, 1] + dy - f.y0) / f.cell).astype(np.int64)
                        contact &= np.isin(ci * (1 << 32) + cj, a_arr)
                zf_all = d["zf_obs"](pts[:, 0], pts[:, 1])
                z0_all = zf_all + run_correction(d["runs"], d["L_corr"], pts[:, 0], pts[:, 1])
                groups = [[int(gi[k]) for k in r] for r in landing_run_indices(gi, st_ring)]
                groups, dz_ext, n_ext = taper_groups(groups, st_ring, st_pos, np.array(ring_len), st_z, zf_all, z0_all,
                                                     contact, taper, self.P.get("deck_taper_max_mm", 5000) / 1000.0)
                if n_ext:
                    dz_of = {int(i): float(v) for i, v in zip(gi.tolist(), dz.tolist())}
                    dz_of.update(dz_ext)
                    d["runs"] = build_runs(groups, {int(i): pts[i] for g_ in groups for i in g_}, dz_of)
                    self.report.setdefault("landing_taper", []).append([d["rec"].key, int(n_ext)])

    # ---- bridge supports (M2-b) ------------------------------------------------------------------------------------
    def build_piers(self):
        """Support rule from observed NVDB evidence: a bridge whose longest span is S ('Lengste spenn') and whose
        centreline is Lc long has at least n = ceil(Lc / S) spans, hence n - 1 intermediate supports. They are placed
        at equal spacing Lc / n (<= S) along the NVDB centreline. COUNT bound and span limit are observed; POSITIONS
        are INFERRED (NVDB carries no pier positions). A support is placed only where the deck is elevated (not
        at-grade) with >= 1 m below the slab underside; a position that hits a road, building or tunnel cut moves
        along the line by at most (S - Lc / n) / 2 (keeps every span <= S) in 0.5 m steps, else it is skipped
        (report.piers). Footprint: pier_len_mm along x pier_width_permille of the deck width across (ESTIMATE)."""
        self.pier_cands = []
        tk = self.P["deck_thickness_mm"] / 1000.0
        gap = self.P["min_gap_mm"] / 1000.0
        plen = self.P.get("pier_len_mm", 1000) / 1000.0
        pwf = self.P.get("pier_width_permille", 500) / 1000.0
        block = [g for (_, _, _, g) in self.road_cands] + [g for (_, _, _, g) in self.cut_cands] + \
            [b.geom for b in self.osm["building"]]
        btree = shapely.STRtree(np.array(block, dtype=object)) if block else None
        rep = self.report.setdefault("piers", [])
        for d in self.comps:
            b = d["rec"]
            S = b.props.get("lengste_spenn_mm", 0) / 1000.0
            line = d["zf_obs"].line
            Lc = float(line.length)
            if S <= 0:
                rep.append({"bridge": b.key, "status": "no_declared_span"})
                continue
            n = int(np.ceil(Lc / S - 1e-9))
            if n < 2:
                rep.append({"bridge": b.key, "status": "single_span", "span_mm": int(round(Lc * 1000))})
                continue
            slack = max(0.0, (S - Lc / n) / 2.0)
            shapely.prepare(d["geom"])
            zone = d.get("zone")
            for k in range(1, n):
                s0 = k * Lc / n
                tries = [0.0] + [v for j in range(1, int(slack / 0.5) + 1) for v in (0.5 * j, -0.5 * j)]
                placed, why = None, "outside_deck"
                for ds in tries:
                    s = s0 + ds
                    a = shapely.line_interpolate_point(line, max(s - plen / 2, 0.0))
                    c = shapely.line_interpolate_point(line, min(s + plen / 2, Lc))
                    m = shapely.line_interpolate_point(line, s)
                    u = np.array([c.x - a.x, c.y - a.y])
                    if np.hypot(*u) == 0:
                        continue
                    u /= np.hypot(*u)
                    nrm = np.array([-u[1], u[0]]) * (pwf * d["w"] / 2.0)
                    q = np.array([[a.x, a.y] - nrm, [c.x, c.y] - nrm, [c.x, c.y] + nrm, [a.x, a.y] + nrm])
                    fp = shapely.Polygon(np.rint(q * 1000.0) / 1000.0)
                    if not d["geom"].contains(fp) or (zone is not None and zone.intersects(fp)):
                        why = "outside_deck_or_at_grade"
                        continue
                    if btree is not None and len(btree.query(fp, predicate="intersects")):
                        why = "blocked_by_road_building_or_cut"
                        continue
                    cq = shapely.get_coordinates(fp)
                    room = float((d["zfn"](cq[:, 0], cq[:, 1]) - tk - gap - self.level0_upper(cq[:, 0], cq[:, 1])).min())
                    if room < 1.0:
                        why = "no_room_below_deck"
                        continue
                    placed = (fp, ds, s)
                    break
                if placed is None:
                    rep.append({"bridge": b.key, "k": k, "status": why})
                    continue
                fp, ds, s = placed
                key = f"{b.key}#pier{k}"
                self.pier_cands.append((PREC["pier"], "pier", Cand(key, {"bridge": b, "k": k, "n": n, "S": S, "Lc": Lc,
                                                                          "shift": ds, "s": s}), fp))
                rep.append({"bridge": b.key, "k": k, "status": "placed", "n_spans": n, "spacing_mm": int(round(Lc / n * 1000)),
                            "shift_mm": int(round(ds * 1000))})
            # EDGE-1 / M2-R2-07: the count is a DERIVED lower bound over the centreline geometry length (not the NVDB
            # Lengde field); both lengths are declared so the validator can say which run the bound applies to
            rep.append({"bridge": b.key, "status": "count_basis", "count_basis": "DERIVED", "n_spans_min": n,
                        "centreline_length_mm": int(round(Lc * 1000)), "lengste_spenn_mm": int(round(S * 1000)),
                        "nvdb_lengde_mm": b.props.get("lengde_mm"), "candidates": n - 1})

    def _pier_no(self, p, attrs):
        d = p.rec.data
        plan = self._plan_pier(p)
        if plan is None:
            return
        base, top = plan["base"], plan["top"]
        rv, rt = meshing.flat(p.geom, top)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), top), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update(material="concrete", z_rule=plan["rule"], base_mm=int(round(base * 1000)), top_mm=int(round(top * 1000)),
                     support_rule="nvdb_lengste_spenn_min_supports_equal_spacing", nvdb_bridge=d["bridge"].key,
                     n_spans=d["n"], declared_longest_span_mm=int(round(d["S"] * 1000)),
                     centreline_length_mm=int(round(d["Lc"] * 1000)),
                     support_count_basis="DERIVED:ceil(centreline_length/lengste_spenn)-1 lower bound; not observed",
                     spacing_mm=int(round(d["Lc"] / d["n"] * 1000)), shift_mm=int(round(d["shift"] * 1000)), **plan["edit"])
        self._add(None, p.rec.key, "bridge_pier", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov("nvdb_bru", d["bridge"]), [self.dtm_prov], ("pier-prism@1", "step-lattice@1" if "step_lattice" in plan["rule"] else "pier-bearing@1")),
                  fp=p.geom, assertions=(("footprint", Kind.INFERRED), ("height", Kind.INFERRED),
                                         ("surface", Kind.INFERRED)))

    # ---- tunnels ---------------------------------------------------------------------------------------------------
    def build_tunnels(self):
        gap = self.P["min_gap_mm"] / 1000.0
        step = 1.0
        box = shapely.box(*self.bbox)
        inner = shapely.buffer(box, -1.0)
        recs = []
        for t in self.tunnels:
            w = t.props.get("bredde_mm", 0) / 1000.0
            width_rule = "nvdb_bredde"
            m = re.match(r"T(\d+)[,.](\d)", t.props.get("tunnelprofil", ""))
            if m and float(f"{m.group(1)}.{m.group(2)}") > w:
                w, width_rule = float(f"{m.group(1)}.{m.group(2)}"), "nvdb_tunnelprofil_width"
            if w <= 0:
                w, width_rule = self.P["default_tunnel_width_mm"] / 1000.0, "default_tunnel_width"
            H = t.props.get("hoyde_mm", 0) / 1000.0
            h_rule = "nvdb_hoyde"
            if H <= 0:
                H, h_rule = self.P["default_tunnel_height_mm"] / 1000.0, "default_tunnel_height"
            recs.append({"rec": t, "zfn": CentrelineZ(t.line), "w": w, "H": H, "width_rule": width_rule,
                         "height_rule": h_rule, "offset": 0.0})
        # bores sharing one NVDB centreline (e.g. Nygårdtunnelen vest/øst on the same Vegtrase): offset by lane side
        # (odd lanes right of the metering direction, even lanes left; geometry direction ASSUMED = metering direction)
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, c = recs[i], recs[j]
                la = shapely.intersection(a["zfn"].line, box)
                lc = shapely.intersection(c["zfn"].line, box)
                if la.is_empty or lc.is_empty or shapely.hausdorff_distance(la, lc) > 3.0:
                    continue
                for r in (a, c):
                    side = _lane_side(r["rec"])
                    if side and r["offset"] == 0.0:
                        r["offset"] = side * (r["w"] / 2.0 + self.P["bore_pillar_mm"] / 2000.0)
        self.tun = []
        self.cut_cands = []
        for r in recs:
            t = r["rec"]
            line = r["zfn"].line
            if r["offset"]:
                # shapely offset_curve: positive distance = left side
                line = shapely.offset_curve(line, -r["offset"])
                if line.geom_type != "LineString":
                    line = max(shapely.get_parts(line), key=lambda g: g.length)
            L = line.length
            n = int(np.floor(L / step)) + 1
            s = np.minimum(np.arange(n + 1) * step, L)
            s = np.unique(s)
            p = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
            d = np.gradient(p, axis=0)
            nrm = np.stack([-d[:, 1], d[:, 0]], axis=1)
            nrm /= np.maximum(np.hypot(nrm[:, 0], nrm[:, 1]), 1e-12)[:, None]
            offs = np.linspace(-r["w"] / 2.0, r["w"] / 2.0, int(np.ceil(r["w"])) + 1)
            cx = p[:, 0, None] + nrm[:, 0, None] * offs[None, :]
            cy = p[:, 1, None] + nrm[:, 1, None] * offs[None, :]
            zc = r["zfn"](cx.ravel(), cy.ravel()).reshape(cx.shape)
            lo = self.level0_lower(cx.ravel(), cy.ravel()).reshape(cx.shape)
            ok = np.all(lo - (zc + r["H"]) >= gap + 0.05, axis=1)
            inb = shapely.contains_xy(box, p[:, 0], p[:, 1])
            cut = np.zeros(len(s), bool)
            portals = []
            for end in (0, -1):
                if not shapely.contains_xy(inner, p[end, 0], p[end, 1]):
                    continue
                idx = range(len(s)) if end == 0 else range(len(s) - 1, -1, -1)
                k_portal = None
                for k in idx:
                    if not inb[k]:
                        break
                    if ok[k]:
                        k_portal = k
                        break
                    cut[k] = True
                if k_portal is None:
                    self.report["notes"].append(f"tunnel {t.key}: no covered station inside the bbox from end {end}")
                    continue
                portals.append({"end": end, "k": k_portal, "s": float(s[k_portal]), "s_end": float(s[end]),
                                "cut_len_m": abs(float(s[k_portal] - s[end])),
                                "nrm": (float(nrm[k_portal, 0]), float(nrm[k_portal, 1]))})
            bored = inb & ok & ~cut
            gaps = int((inb & ~ok & ~cut).sum())
            runs = _runs(bored)
            entry = {"r": r, "line": line, "runs": [(float(s[a]), float(s[b])) for a, b in runs if b > a],
                     "portals": portals, "cover_gap_stations": gaps}
            for pi, po in enumerate(portals):
                a, b = sorted((po["s_end"], po["s"]))
                if b - a < 0.5:
                    po["geom"] = None
                    continue
                g = shapely.intersection(shapely.buffer(_substring(line, a, b), r["w"] / 2.0, cap_style="flat"), box)
                po["geom"] = g
                self.cut_cands.append((PREC["tunnel_cut"], "tunnel_cut", Cand(f"{t.key}#portal{pi}", (entry, pi)), g))
            self.tun.append(entry)
            self.report["structures"].setdefault("tunnels", []).append(
                {"key": t.key, "name": t.props.get("name", ""), "width_mm": int(round(r["w"] * 1000)),
                 "height_mm": int(round(r["H"] * 1000)), "offset_mm": int(round(r["offset"] * 1000)),
                 "width_rule": r["width_rule"], "height_rule": r["height_rule"],
                 "bored_runs_m": [[int(round(a)), int(round(b))] for a, b in entry["runs"]],
                 "portals": [{"end": po["end"], "station_mm": int(round(po["s"] * 1000)),
                              "cut_len_mm": int(round(po["cut_len_m"] * 1000))} for po in portals],
                 "cover_gap_stations": gaps})

    # ---- roads -----------------------------------------------------------------------------------------------------
    def build_roads(self):
        box = shapely.box(*self.bbox)
        lane_w = self.P["lane_width_mm"] / 1000.0
        widths = {k: v / 1000.0 for k, v in self.P["path_widths_mm"].items()}
        tun_geoms = {e["r"]["rec"].key: shapely.buffer(e["line"], e["r"]["w"] / 2.0 + 0.5, cap_style="flat")
                     for e in self.tun}
        deck_geoms = {d["rec"].key: shapely.buffer(d["geom"], 1.0) for d in self.comps}
        deck_union = shapely.union_all(list(deck_geoms.values())) if deck_geoms else shapely.Polygon()
        # M2-a: a road linked to a deck is cut back only by the deck joint (5 mm), not 1 m, so the approach road
        # reaches the deck end (no gap); the Z safety net keeps the 1 m buffered union
        jw = self.P.get("deck_joint_mm", 5) / 1000.0
        link_geoms = {d["rec"].key: shapely.buffer(d["geom"], jw, join_style="mitre") for d in self.comps}
        shapely.prepare(deck_union)
        out = []
        for sg in self.segments:
            tv, dn = sg.props["type_veg"], sg.props["detaljniva"]
            if dn == "Vegtrase":
                self._drop("road_alignment_only(Vegtrase)")
                continue
            if tv == "Gangfelt":
                self._drop("road_crossing_marking(Gangfelt)")
                continue
            if tv in CAR:
                role = "road_lane" if dn == "Kjørefelt" else "road_car"
                w, mat = max(sg.props["lanes"], 1) * lane_w, "asphalt"
                wrule = f"lanes({max(sg.props['lanes'], 1)})x{int(lane_w * 1000)}mm"
            elif tv in WALK:
                role, mat = WALK[tv]
                w, wrule = widths.get(tv, 2.5), f"type_default({tv})"
            else:
                self._drop(f"road_type_unsupported({tv})")
                continue
            line = shapely.intersection(shapely.linestrings(sg.line[:, :2]), box)
            removed = []
            for t in self.tun:
                if refs_overlap(sg.refs, t["r"]["rec"].refs):
                    line = shapely.difference(line, tun_geoms[t["r"]["rec"].key])
                    removed.append("tunnel:" + t["r"]["rec"].key)
            for d in self.comps:
                if refs_overlap(sg.refs, d["rec"].refs):
                    line = shapely.difference(line, link_geoms[d["rec"].key])
                    removed.append("deck:" + d["rec"].key)
            # Z safety net (NVDB segment Z vs DTM field): underground portions and unlinked portions on a deck go
            if not sg.props["z_sentinel"] and not line.is_empty:
                line, nz = self._z_filter(line, CentrelineZ(sg.line), deck_union)
                if nz:
                    removed.append(f"zfilter:{nz}")
            parts = [g for g in shapely.get_parts(line) if g.geom_type == "LineString" and g.length >= 0.5]
            if not parts:
                self._drop("road_fully_on_structure_or_outside")
                continue
            cap = "round" if role in ("road_car", "road_lane") else "flat"
            g = shapely.intersection(shapely.buffer(shapely.multilinestrings(parts), w / 2.0, cap_style=cap), box)
            if g.is_empty or g.area <= 0:
                continue
            out.append((PREC[role], role, Cand(sg.key, {"seg": sg, "w": w, "wrule": wrule, "mat": mat,
                                                         "removed": removed, "parts": parts}), g))
        self.road_cands = out

    def _z_filter(self, line, zf, deck_union):
        under = self.P["road_underground_mm"] / 1000.0
        above = self.P["road_on_structure_mm"] / 1000.0
        keep = []
        nrem = 0
        for part in shapely.get_parts(line):
            if part.geom_type != "LineString" or part.length < 0.5:
                continue
            s = np.unique(np.minimum(np.arange(int(part.length) + 2) * 1.0, part.length))
            p = shapely.get_coordinates(shapely.line_interpolate_point(part, s))
            z = zf(p[:, 0], p[:, 1])
            g = self.field.sample(p[:, 0], p[:, 1])
            bad = (z < g - under) | ((z > g + above) & shapely.contains_xy(deck_union, p[:, 0], p[:, 1]))
            if not bad.any():
                keep.append(part)
                continue
            nrem += int(bad.sum())
            for a, b in _runs(~bad):
                if s[b] - s[a] >= 0.5:
                    keep.append(_substring(part, float(s[a]), float(s[b])))
        return (shapely.multilinestrings(keep) if keep else shapely.LineString()), nrem

    # ---- buildings / water candidates -----------------------------------------------------------------------------
    def building_cands(self):
        out = []
        for b in self.osm["building"]:
            bt = b.tags.get("building", "")
            if bt in self.P["skip_building_types"]:
                self._drop(f"building_type_skipped({bt})")
                continue
            try:
                lay = int(b.tags.get("layer", "0") or 0)
            except ValueError:
                lay = 0
            if lay < 0 or b.tags.get("location") == "underground":
                self._drop("building_underground")
                continue
            out.append((PREC["building"], "building", Cand(b.key, b), b.geom))
        return out

    def water_cands(self):
        out = []
        if not self.sea.is_empty:
            out.append((PREC["water"], "water", Cand("coastline-sea:" + self.region["name"], "sea"), self.sea))
        for w in self.osm["water"]:
            out.append((PREC["water"], "water", Cand(w.key, w), w.geom))
        return out

    # ---- composition -----------------------------------------------------------------------------------------------
    def level0_setup(self):
        """Level-0 candidates and the shared linework of the level-0 arrangement (bore floor layer, deck outlines,
        terrain refinement lines); compose() partitions them (TERR-3-V3: tools re-plan the corridor through this)."""
        cands = self.cut_cands + self.pier_cands + self.building_cands() + self.road_cands + self.water_cands()
        # tunnel floor corridors join the SAME arrangement as a second layer: portal floors and bore floors then share
        # their boundary vertices exactly (no T-junction at the portal)
        box = shapely.box(*self.bbox)
        self._bore_runs = []
        for ei, e in enumerate(self.tun):
            for k, (a, b) in enumerate(e["runs"]):
                if b - a < 1.0:
                    continue
                sub = _substring(e["line"], a, b)
                g = shapely.intersection(shapely.buffer(sub, e["r"]["w"] / 2.0, cap_style="flat"), box)
                if not g.is_empty:
                    self._bore_runs.append((ei, k, a, b, sub, g))
        # M2-b: deck outlines are noded into the level-0 arrangement (no face straddles a deck outline, so at-grade
        # zones drop whole faces); then landing heights are re-read from the level-0 mesh nodes (refine_landings)
        outl = [shapely.boundary(d["geom"]) for d in self.comps]
        if self.P.get("terrain_mode", "grid") == "adaptive":     # M3-T refinement lines (DESIGN_M3T.md)
            self._terrain_lines, self.report["terrain_adaptive"] = terrain_adaptive.refine_lines(
                self.field, self.P, [self.sea], outl)
        self._l0_lines = outl + list(getattr(self, "_terrain_lines", []))
        return cands

    def partition_l0(self, cands, lines=()):
        """TERR-3-V3 (DESIGN_TERR3_V1.md section 7): ONE level-0 partition as a delivered arrangement for
        corridor_v1.judge, without lasting side effects (the report counter is restored; _adopt_l0 applies the chosen
        one). items: {("piece", input, key) | ("tile", terrain tile key): (footprint, faces, receivable)}; receivable =
        draped by the ground function and emitted by _road / _terrain_tiles (they read the receivers map)."""
        box = shapely.box(*self.bbox)
        dr = self.report["dropped"]
        k_ = "trimmed_away_or_sliver"
        before = dr.get(k_)
        pieces = self._partition(cands, layers=[[r[5] for r in self._bore_runs]],
                                 extra_lines=self._l0_lines + [shapely.intersection(g, box) for g in lines],
                                 cell=terrain_adaptive.level0_cell(self.P))
        delta = dr.get(k_, 0) - (before or 0)
        if before is None:
            dr.pop(k_, None)
        else:
            dr[k_] = before
        items = {}
        for p in pieces:
            iid = ("piece", p.inp, p.rec.key)
            if iid in items:                    # several pieces of one key: one item (merged)
                g0, f0, r0 = items[iid]
                items[iid] = (shapely.union(g0, p.geom), np.concatenate([f0, p.faces]), r0)
            else:
                items[iid] = (p.geom, p.faces, p.inp not in ("tunnel_cut", "building", "pier", "water"))
        un = self._unowned
        if len(un):
            ti, tj = self._tile_ij(un)
            xs, ys = self._tile_origins()
            for a, b in sorted(set(zip(ti.tolist(), tj.tolist()))):
                fi = np.flatnonzero((ti == a) & (tj == b))
                key = f"terrain-tile:E{int(round(xs[a]))}N{int(round(ys[b]))}"
                items[("tile", key)] = (shapely.coverage_union_all(un[fi]), un[fi], True)
        return SimpleNamespace(items=items, state=(pieces, self._layer_faces, self._unowned, delta))

    def _adopt_l0(self, state):
        pieces, self._layer_faces, self._unowned, delta = state
        if delta:
            self.report["dropped"]["trimmed_away_or_sliver"] = self.report["dropped"].get("trimmed_away_or_sliver", 0) + delta
        return pieces

    def _tile_origins(self):
        tile = self.P["terrain_tile_mm"] / 1000.0
        x0, y0, x1, y1 = self.bbox
        return np.arange(x0, x1 - 1e-6, tile), np.arange(y0, y1 - 1e-6, tile)

    def _tile_ij(self, faces):
        """Terrain tile index of every unowned face (by its point on surface); shared by _terrain_tiles and partition_l0."""
        tile = self.P["terrain_tile_mm"] / 1000.0
        x0, y0 = self.bbox[0], self.bbox[1]
        reps = shapely.get_coordinates(shapely.point_on_surface(faces)) if len(faces) else np.zeros((0, 2))
        ti = np.floor((reps[:, 0] - x0) / tile).astype(np.int64) if len(faces) else np.zeros(0, np.int64)
        tj = np.floor((reps[:, 1] - y0) / tile).astype(np.int64) if len(faces) else np.zeros(0, np.int64)
        return ti, tj

    def compose(self):
        self.features, self.relations = [], []
        cands = self.level0_setup()
        self.corridor = None
        if corridor_v1.enabled(self.region):           # TERR-3-V1 (DESIGN_TERR3_V1.md): opt-in corridor slice
            base = lambda x, y: SceneBuilder.ground_z(self, x, y)       # noqa: E731
            cands, self.corridor, self.report["corridor_v1"] = corridor_v1.plan(self, cands, base)
            self.L0 = self._adopt_l0(self.corridor.delivered.state)    # TERR-3-V3: the judged arrangement, adopted
        else:
            self.L0 = self._partition(cands, layers=[[r[5] for r in self._bore_runs]], extra_lines=self._l0_lines,
                                      cell=terrain_adaptive.level0_cell(self.P))          # M3-T2 hook
        self._bore_faces = self._layer_faces[0] if self._layer_faces else []
        self.refine_landings()
        self.L0, self._unowned = self._drop_level0_under_at_grade(self.L0, self._unowned)
        self._tunnel_wall_levels()
        self.water_union = shapely.union_all(np.array([p.geom for p in self.L0 if p.inp == "water"], dtype=object)) \
            if any(p.inp == "water" for p in self.L0) else shapely.Polygon()
        self.set_shore([p for p in self.L0 if p.inp == "water" and p.rec.data == "sea"],
                       [p for p in self.L0 if p.inp not in ("water", "building", "tunnel_cut")], self.wl)
        self._level0_ready()                          # KERB-1 hook (generic kerbs); no-op here
        cell_step = f"drape-cell-{self.P['drape_cell_mm']}mm@1"
        # decks FIRST: their emitted meshes bound every level-0 structure under them (deck_ceiling)
        self._deck_meshes, self._deck_index = [], None
        for d in self.comps:
            n0 = len(self.features)
            self._deck(d)
            for f in self.features[n0:]:
                self._deck_meshes.append((f.verts, f.tris, f.cls == "bridge_structure"))
        plans, self._wall_levels = {}, {}
        for p in self.L0:
            if p.inp == "building":
                plan = self._plan_building_no(p)
                if plan is None:
                    continue
                plans[id(p)] = plan
                ring = np.concatenate(meshing.rings_of(p.geom))
                kx, ky = meshing.lattice_key(ring[:, 0], ring[:, 1])
                for k in zip(kx.tolist(), ky.tolist()):
                    self._wall_levels.setdefault(k, set()).update((plan["base"], plan["roof"]))
        self._wall_levels = {k: sorted(v) for k, v in self._wall_levels.items()}
        # M3-B: OSM roof:shape templates for eligible building blocks (region param building_detail; buildings_detail.py)
        self._detail = buildings_detail.plan_scene_no(self, self.L0, plans) \
            if (self.P.get("building_detail") == "osm_roof_shape" or self.P.get("roof_shapes") in ("tags", "ops")) else {}
        for p in self.L0:
            attrs = {"level": 0, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6))}
            if p.inp == "tunnel_cut":
                self._portal(p, attrs)
            elif p.inp == "building":
                if id(p) in self._detail:
                    buildings_detail.emit_no(self, p, attrs, plans[id(p)], self._detail[id(p)])
                elif id(p) in plans:
                    self._building_no(p, attrs, plans[id(p)])
            elif p.inp == "pier":
                self._pier_no(p, attrs)
            elif p.inp == "water":
                self._water(p, attrs)
            else:
                self._road(p, attrs, cell_step)
        self._terrain_tiles(cell_step)
        for e in self.tun:
            self._bore(e)
        self._relations_no()

    def _level0_ready(self):
        """KERB-1 hook: the level-0 partition and shore are final, nothing is draped yet (identity here)."""

    def rest_ground_z(self, x, y):
        """KERB-1 hook: height of draped level-0 ground that is not a carriageway (identity here: ground_z)."""
        return self.ground_z(x, y)

    def _bank_wall_mesh(self, shore, wl):
        """Bank wall from the water level up to the ground along the shore lines (KERB-1 hook; Norway unchanged)."""
        return meshing.walls(None, self.ground_z, lambda x, y: np.full(np.shape(x), wl),
                             max_seg=self.field.cell, rings=meshing.lines_of(shore))

    def ground_z(self, x, y):
        """TERR-3-V1: the ONE level-0 height function; inside opt-in corridor zones the platform/ring law replaces the
        draped field (corridor_v1.CorridorField), ground_z everywhere else."""
        z = SceneBuilder.ground_z(self, x, y)
        cv = getattr(self, "corridor", None)
        return z if cv is None else cv.apply(x, y, z)

    def shore_lift_mm(self, v) -> int:
        if getattr(self, "corridor", None) is None or not len(v):
            return SceneBuilder.shore_lift_mm(self, v)
        b = np.array(v, np.float64, copy=True)        # shore lift only: measured on the pre-corridor height
        b[:, 2] = SceneBuilder.ground_z(self, b[:, 0], b[:, 1])
        return SceneBuilder.shore_lift_mm(self, b)

    def _corridor_receiving(self, iid):
        """TERR-3-V3 (R-TERR3V2 finding 3): (stretch keys, extra inputs, extra steps) for a delivered level-0 item that
        is not itself a treated road but whose footprint or heights the corridor changed (corridor_v1.judge compared the
        delivered arrangement with the legacy one, so a surface that only shrank is included); None otherwise."""
        cv = getattr(self, "corridor", None)
        keys = (cv.receivers or {}).get(iid) if cv is not None else None
        if not keys:
            return None
        ev = {s.info.get("width_evidence", "OBSERVED") for s in cv.stretches if s.key in keys}
        cfg = corridor_v1.config(self.P)
        ins = [self.inputs[n].provenance() for n in cfg["width_inputs"]] if "OBSERVED" in ev else []
        steps = (("corridor-v1-width@1",) if "OBSERVED" in ev else ()) + \
            (("corridor-v2-width-inferred@1",) if "INFERRED" in ev else ()) + ("corridor-v1-platform@1", "corridor-v1-ring@1")
        return keys, ins, steps

    def _road(self, p, attrs, cell_step):
        d = p.rec.data
        sg = d["seg"]
        v, t = meshing.drape_faces(p.faces, self.ground_z)
        kind, pm = self.z_kind(v, shore=True)
        attrs.update({f"src_{k}": val for k, val in sg.props.items() if val not in ("", 0)})
        attrs.update(material=d["mat"], z_rule="dtm_field", width_rule=d["wrule"], width_mm=int(round(d["w"] * 1000)),
                     z_inferred_permille=pm, removed_on_structures=",".join(d["removed"]),
                     z_shore_lift_max_mm=self.shore_lift_mm(v))
        cls = "footway" if self.P.get("walkable_class") and p.inp in WALK_ROLES else "road"     # M3-T3 hook (decision P)
        prov = combine_prov(self.prov("nvdb_vegnett", sg), [self.dtm_prov], ("road-buffer-width@1", cell_step))
        if d.get("width_source") or d.get("corridor"):        # TERR-3-V1 (opt-in only)
            cfg = corridor_v1.config(self.P)
            inferred = d.get("width_evidence") == "INFERRED"   # TERR-3-V2 experiment: design-prior width, no width input
            steps = ("road-buffer-width@1", cell_step,
                     "corridor-v2-width-inferred@1" if inferred else "corridor-v1-width@1") + \
                (("corridor-v1-platform@1", "corridor-v1-ring@1") if d.get("corridor") else ())
            ins = [] if inferred else [self.inputs[n].provenance() for n in cfg["width_inputs"]]
            prov = combine_prov(self.prov("nvdb_vegnett", sg), [self.dtm_prov] + ins, steps)
            attrs.update(z_rule="corridor_v1_platform+dtm_field" if d.get("corridor") else "dtm_field",
                         corridor_v1=",".join(d.get("corridor", [])))
            if inferred:
                attrs.update(width_evidence="INFERRED")
        else:
            rc = self._corridor_receiving(("piece", p.inp, p.rec.key))     # TERR-3-V3: delivered receivers
            if rc:
                prov = combine_prov(self.prov("nvdb_vegnett", sg), [self.dtm_prov] + rc[1],
                                    ("road-buffer-width@1", cell_step) + rc[2])
                attrs.update(z_rule="dtm_field+corridor_v1_ring", corridor_v1=",".join(rc[0]))
        self._add(None, sg.key, cls, Kind.INFERRED, v, t, attrs,
                  prov,
                  fp=p.geom, assertions=(("footprint", Kind.INFERRED), ("height", kind), ("surface", Kind.OBSERVED)))

    def _water(self, p, attrs):
        steps = ("water-flat@1",)
        if p.rec.data == "sea":
            wl, rule = self.wl, "sea_level_config"
            base = self.osm_prov(("coastline-sea@1",) + steps)
            key = p.rec.key
            attrs["coastline_ways"] = ",".join(self.sea_ways)
        else:
            ring = np.concatenate(meshing.rings_of(p.geom))
            # pond level on the 2T lattice and more than T below every ring ground vertex (no fading shore step)
            T = DEFAULT_POLICY.coincide_mm
            rz = self.field.sample(ring[:, 0], ring[:, 1])
            g = int(np.floor(float(rz.min()) * 1000.0)) - T - 1
            wl, rule = (g // (2 * T)) * (2 * T) / 1000.0, "pond_below_lowest_ring_ground"
            # M1-R03: the pond level is a construction choice; record how far it sits below its ring ground
            attrs.update(pond_below_min_ring_mm=int(round((float(rz.min()) - wl) * 1000)),
                         pond_below_max_ring_mm=int(round((float(rz.max()) - wl) * 1000)))
            base = self.osm_prov(("pond-level@1",) + steps)
            key = p.rec.key
            attrs["osm_water"] = p.rec.data.tags.get("water", "")
        v, t = meshing.drape_faces(p.faces, lambda x, y: np.full(np.shape(x), wl))
        attrs.update(material="water", z_rule=rule, water_level_mm=int(round(wl * 1000)))
        self._add(None, key, "water", Kind.INFERRED, v, t, attrs,
                  combine_prov(base, [self.dtm_prov] if rule.startswith("pond") else [], ()), fp=p.geom)
        bbox_ring = shapely.boundary(shapely.box(*self.bbox))
        shore = self._bank_shore(shapely.difference(shapely.boundary(p.geom), bbox_ring.buffer(0.01)))
        wv, wt = self._bank_wall_mesh(shore, wl)
        if len(wt):
            self._add(None, key + "#bank", "bank_wall", Kind.INFERRED, wv, wt,
                      {"material": "quay", "z_rule": "water_level_to_ground_field", "level": 0},
                      combine_prov(base, [self.dtm_prov], ("bank-wall@1",)))

    def _bank_shore(self, shore):
        """Shore lines that get a bank wall (PLACE-2 hook; Norway: all of them, unchanged)."""
        return shore

    def _plan_building_no(self, p):
        b = p.rec.data
        tg = b.tags
        ring = np.concatenate(meshing.rings_of(p.geom))
        gz = self.field.sample(ring[:, 0], ring[:, 1])
        base, gmax = float(gz.min()), self.ring_ground_max(p.geom)
        steps, kind = ["extrude-lod1@1"], Kind.OBSERVED          # kind of the HEIGHT assertion
        h = _num(tg.get("height", ""))
        if h is not None and h > 0:
            rule = "osm_height_tag"
            steps.append("osm-height-tag@1")
        else:
            lv = _num(tg.get("building:levels", ""))
            if lv is not None and lv > 0:
                h = lv * self.P["storey_height_mm"] / 1000.0 + self.P["roof_allowance_mm"] / 1000.0
                rule, kind = "osm_levels_x_storey", Kind.INFERRED
                steps.append("osm-levels-height@1")
            else:
                bt = tg.get("building", "yes")
                h = self.P["default_heights_mm"].get(bt, self.P["default_heights_mm"]["*"]) / 1000.0
                rule, kind = f"default_height({bt})", Kind.INFERRED
                steps.append("default-height@1")
        roof = base + h
        src, ed = roof, {"z": roof, "edits": []}          # M1-R03: every edit of the source height is recorded
        min_above = self.P["min_roof_above_ground_mm"] / 1000.0
        if roof < gmax + min_above:
            roof = self.record_edit(ed, "slope_raise", gmax + min_above)
            rule, kind = rule + "+slope_raise", Kind.INFERRED
            steps.append("roof-slope-raise@1")
        lim = self.deck_ceiling(p.geom)
        if lim is not None and roof > lim:
            if lim < gmax + 0.5:
                self._drop("building_under_deck_no_headroom")
                return None
            roof = self.record_edit(ed, "deck_clamp", lim)
            rule, kind = rule + "+roof_clamped_below_deck", Kind.INFERRED
            steps.append("roof-clamp-below-deck@1")
        res = self.step_level_rule(roof, gmax, cap=lim)
        if res is None:
            self._drop("building_no_admissible_top")
            return None
        top = self.record_edit(ed, res[1], res[0])
        if top != roof:
            rule, kind = rule + "+step_lattice", Kind.INFERRED
            steps.append("step-lattice@1")
        return {"base": base, "roof": top, "rule": rule, "kind": kind, "steps": steps, "edit": self.edit_attrs(src, ed)}

    def _building_no(self, p, attrs, plan):
        b = p.rec.data
        tg = b.tags
        base, roof, rule, kind, steps = plan["base"], plan["roof"], plan["rule"], plan["kind"], plan["steps"]
        extra = [self.dtm_prov]
        if self.dom is not None:
            dd = self._dom_minus_dtm(p.geom)
            if dd is not None:
                attrs["cmp_dom_minus_dtm_p90_mm"] = dd
                attrs["cmp_note"] = "DOM-DTM comparison only (not used for geometry)"
                extra.append(self.inputs["dom"].provenance(steps=("dom-comparison-attr@1",)))
        rv, rt = meshing.flat(p.geom, roof)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), roof), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(tg.items())
                      if k in ("building", "height", "building:levels", "name", "ref:bygningsnr")})
        attrs.update(material="building", z_rule=rule, base_mm=int(round(base * 1000)), roof_mm=int(round(roof * 1000)),
                     lod="LoD1-like extrusion of OSM footprint", **plan["edit"])
        asr = (("footprint", self.footprint_kind(p)), ("height", kind), ("surface", Kind.INFERRED))   # extrude INFERS
        self._add(None, b.key, "building", meet(k for _, k in asr), v, t, attrs,
                  combine_prov(self.osm_prov(), extra, tuple(steps)), assertions=asr)

    def _dom_minus_dtm(self, geom):
        x0, y0, x1, y1 = geom.bounds
        res = self.dom.res
        X, Y = np.meshgrid(np.arange(np.floor(x0) + res / 2, x1, res), np.arange(np.floor(y0) + res / 2, y1, res))
        X, Y = X.ravel(), Y.ravel()
        m = shapely.contains_xy(geom, X, Y)
        if not m.any():
            return None
        c = ((X[m] - self.dom.x0) / res).astype(np.int64)
        r = ((self.dom.y1 - Y[m]) / res).astype(np.int64)
        ok = (c >= 0) & (r >= 0) & (c < self.dom.z.shape[1]) & (r < self.dom.z.shape[0])
        d = self.dom.z[r[ok], c[ok]] - self.dtm.z[r[ok], c[ok]]
        d = d[np.isfinite(d)]
        return int(round(float(np.percentile(d, 90)) * 1000)) if len(d) else None

    def _bore_sides(self, idx):
        """Side edges of a bore run, taken from the CONFORMED floor boundary (lattice vertices shared with the portal):
        ring segments whose both endpoints lie on the corridor's side offset lines (2 mm selection radius)."""
        ei, k, a, b, sub, g = self._bore_runs[idx]
        faces = self._bore_faces[idx]
        if not len(faces):
            return []
        w = self.tun[ei]["r"]["w"]
        side = shapely.union_all([shapely.offset_curve(sub, s * w / 2.0) for s in (1, -1)])
        out = []
        for ring in meshing.rings_of(shapely.coverage_union_all(faces)):
            d = shapely.distance(shapely.points(ring), side)
            on = d <= 0.002
            seg = on[:-1] & on[1:]
            for s0, s1 in _runs(seg):
                out.append(ring[s0:s1 + 2])
        return out

    def _portal_fns(self, p):
        entry, pi = p.rec.data
        r, po = entry["r"], entry["portals"][pi]
        zf, H = r["zfn"], r["H"]
        pp = shapely.line_interpolate_point(entry["line"], po["s"])
        c = np.asarray(pp.coords[0])
        nv = np.asarray(po["nrm"])
        hw_line = shapely.buffer(shapely.linestrings([c - nv * (r["w"] / 2.0 + 0.5), c + nv * (r["w"] / 2.0 + 0.5)]),
                                 0.05)
        ztop = lambda x, y: np.maximum(self.field.sample(x, y), zf(x, y))      # noqa: E731
        zbot = lambda x, y: np.minimum(self.field.sample(x, y), zf(x, y))      # noqa: E731

        def wall_bot(x, y):
            return np.where(shapely.intersects_xy(hw_line, x, y), zf(x, y) + H, zbot(x, y))
        return ztop, wall_bot, pp

    def _tunnel_wall_levels(self):
        """Column levels shared by portal walls and bore walls (conforming vertical edges at the portal)."""
        lv = {}

        def add(pts, *fns):
            kx, ky = meshing.lattice_key(pts[:, 0], pts[:, 1])
            vals = [f(pts[:, 0], pts[:, 1]) for f in fns]
            for i, k in enumerate(zip(kx.tolist(), ky.tolist())):
                lv.setdefault(k, set()).update(float(v[i]) for v in vals)
        for p in self.L0:
            if p.inp == "tunnel_cut":
                ztop, wall_bot, _ = self._portal_fns(p)
                add(np.concatenate(meshing.rings_of(p.geom)), ztop, wall_bot)
        for idx, (ei, *_r) in enumerate(self._bore_runs):
            r = self.tun[ei]["r"]
            sides = self._bore_sides(idx)
            if sides:
                add(np.concatenate(sides), r["zfn"], lambda x, y, r=r: r["zfn"](x, y) + r["H"])
        self._tun_levels = {k: sorted(v) for k, v in lv.items()}

    def _portal(self, p, attrs):
        entry, pi = p.rec.data
        r, po = entry["r"], entry["portals"][pi]
        t, zf, H = r["rec"], r["zfn"], r["H"]
        line = entry["line"]
        ztop = lambda x, y: np.maximum(self.field.sample(x, y), zf(x, y))      # noqa: E731
        zbot = lambda x, y: np.minimum(self.field.sample(x, y), zf(x, y))      # noqa: E731
        # headwall edge = transverse line at the portal station: wall from the bore ceiling up to the ground field
        pp = shapely.line_interpolate_point(line, po["s"])
        c = np.asarray(pp.coords[0])
        nv = np.asarray(po["nrm"])
        hw_line = shapely.buffer(shapely.linestrings([c - nv * (r["w"] / 2.0 + 0.5), c + nv * (r["w"] / 2.0 + 0.5)]),
                                 0.05)

        def on_hw(x, y):
            return shapely.intersects_xy(hw_line, x, y)

        def wall_bot(x, y):
            return np.where(on_hw(x, y), zf(x, y) + H, zbot(x, y))
        fv, ft = meshing.drape_faces(p.faces, zf)
        wv, wt = meshing.walls(p.geom, ztop, wall_bot, levels=self._tun_levels)
        prov_t = self.prov("nvdb_tunnellop", t)
        base_attrs = dict(attrs, nvdb_name=t.props.get("name", ""), width_rule=r["width_rule"],
                          height_rule=r["height_rule"], bore_offset_mm=int(round(r["offset"] * 1000)),
                          cut_len_mm=int(round(po["cut_len_m"] * 1000)))
        portal_structs = [b.key for b in self.bridges if "Tunnelportal" in b.props.get("byggverkstype", "")
                          and shapely.distance(shapely.linestrings(b.line[:, :2]), pp) < r["w"] + 5.0]
        if portal_structs:
            base_attrs["nvdb_portal_structures"] = ",".join(portal_structs)
        steps = ("tunnel-corridor@1", "tunnel-portal-cut@1") + (("bore-side-offset@1",) if r["offset"] else ())
        self._add(None, p.rec.key + "#floor", "road", Kind.INFERRED, fv, ft,
                  dict(base_attrs, material="asphalt", z_rule="nvdb_centreline_z_in_portal_cut"),
                  combine_prov(prov_t, [self.dtm_prov], steps), fp=p.geom)    # cut extent is chosen from the DTM
        if len(wt):
            self._add(None, p.rec.key, "tunnel_portal", Kind.INFERRED, wv, wt,
                      dict(base_attrs, material="concrete", z_rule="cut_walls_floor_to_ground+headwall_ceiling_to_ground"),
                      combine_prov(prov_t, [self.dtm_prov], steps))

    def _terrain_tiles(self, cell_step):
        tile = self.P["terrain_tile_mm"] / 1000.0
        x0, y0, x1, y1 = self.bbox
        faces = self._unowned                               # unowned faces of the SAME level-0 arrangement
        ti, tj = self._tile_ij(faces)
        contrib = self._terrain_contrib()
        nt = 0
        for j, ty in enumerate(np.arange(y0, y1 - 1e-6, tile)):
            for i, tx in enumerate(np.arange(x0, x1 - 1e-6, tile)):
                fi = np.flatnonzero((ti == i) & (tj == j))
                if not len(fi):
                    continue
                g = shapely.coverage_union_all(faces[fi])
                polys = list(shapely.get_parts(g))
                v, t = meshing.drape_faces(faces[fi], self.rest_ground_z)     # KERB-1 hook (= ground_z here)
                kind, pm = self.z_kind(v, shore=True)
                key = f"terrain-tile:E{int(round(tx))}N{int(round(ty))}"
                ta = {"material": "ground", "z_rule": "dtm_field", "z_inferred_permille": pm, "level": 0,
                      "z_shore_lift_max_mm": self.shore_lift_mm(v),
                      "parts": len(polys), "class_note": "DTM ground not owned by another level-0 feature"}
                tp = combine_prov(self.dtm_prov, contrib, ("tile-minus-level0@1", cell_step))
                rc = self._corridor_receiving(("tile", key))      # TERR-3-V3: delivered receivers
                if rc:
                    ta.update(z_rule="dtm_field+corridor_v1_ring", corridor_v1=",".join(rc[0]))
                    tp = combine_prov(self.dtm_prov, contrib + rc[1], ("tile-minus-level0@1", cell_step) + rc[2])
                self._add(None, key, "terrain", Kind.INFERRED, v, t, ta, tp, fp=g,
                          assertions=(("footprint", Kind.INFERRED), ("height", kind), ("surface", Kind.OBSERVED)))
                nt += 1
        self.report["terrain_tiles"] = nt

    def _terrain_contrib(self):
        """Inputs whose features were subtracted from the terrain remainder (PLACE-2 hook; Norway list unchanged)."""
        return [self.osm_prov(), self.inputs["nvdb_vegnett"].provenance(), self.inputs["nvdb_tunnellop"].provenance()]

    def _deck(self, d):
        b, zf = d["rec"], d["zfn"]
        tk = self.P["deck_thickness_mm"] / 1000.0
        g = d["draw"]                                   # deck minus the at-grade joint strip (M2-b)
        gap = self.P["min_gap_mm"] / 1000.0
        faces = self._deck_faces(d)
        tv, tt = meshing.drape_faces(faces, zf)
        uv, ut = meshing.drape_faces(faces, lambda x, y: zf(x, y) - tk)
        okv = uv[:, 2] >= self.level0_upper(uv[:, 0], uv[:, 1]) + gap       # slab underside only where it clears
        ut = ut[okv[ut].all(axis=1)][:, [0, 2, 1]]
        # walls only on free edges: an edge within 20 mm of another deck's footprint is a junction with that deck
        # (overlapping decks at similar Z are trimmed against each other), not a slab edge
        others = [o["geom"] for o in self.comps if o is not d]
        ring = shapely.boundary(shapely.orient_polygons(g))
        if others:
            ring = shapely.difference(ring, shapely.buffer(shapely.union_all(others), 0.02))
        wv, wt = meshing.walls(None, zf, lambda x, y: np.maximum(zf(x, y) - tk, self.level0_upper(x, y) + gap),
                               max_seg=self.field.cell, rings=meshing.lines_of(ring))
        v, t = meshing.merge((tv, tt), (uv, ut), (wv, wt))
        # property-level provenance (M2-a, extended M2-b): height OBSERVED only if no vertex of the top was moved by
        # the landing correction or the clamp (meet over vertices); otherwise INFERRED with the edit sizes
        z_obs = d["zf_obs"](tv[:, 0], tv[:, 1]) if len(tv) else np.zeros(0)
        edit = np.abs(tv[:, 2] - z_obs) if len(tv) else np.zeros(0)
        corr = np.abs(d["zpre"](tv[:, 0], tv[:, 1]) - z_obs) if len(tv) else np.zeros(0)
        hkind = Kind.OBSERVED if (not len(edit) or edit.max() < 5e-4) else Kind.INFERRED
        attrs = {"level": 1, "material": "concrete", "surface_model": "solid",
                 "z_rule": "nvdb_centreline_z_flat_crossfall" + ("" if hkind == Kind.OBSERVED else "+landing_blend_clamp"),
                 "width_rule": d["width_rule"], "width_mm": int(round(d["w"] * 1000)),
                 "deck_thickness_mm": self.P["deck_thickness_mm"], "elevated_area_mm2": int(round(d["geom"].area * 1e6)),
                 "underside_triangles": int(len(ut)), "trimmed_mm2": int(round(d["trimmed_m2"] * 1e6)),
                 "deck_at_grade_cells": len(d["acells"]),
                 "deck_landing_corr_max_mm": int(round(float(corr.max()) * 1000)) if len(corr) else 0,
                 "deck_z_edit_max_mm": int(round(float(edit.max()) * 1000)) if len(edit) else 0,
                 "deck_z_observed_permille": int(round(1000.0 * float((edit < 5e-4).mean()))) if len(edit) else 0}
        attrs.update({f"nvdb_{k}": val for k, val in sorted(b.props.items()) if val not in ("", 0)})
        # horizontal = buffer of the NVDB centreline (constructed: INFERRED), width = NVDB Bredde (OBSERVED) or default
        # (INFERRED), height = NVDB centreline Z (OBSERVED unless edited, see above), surface = slab (INFERRED)
        asr = (("footprint", Kind.INFERRED),
               ("width", Kind.OBSERVED if d["width_rule"] == "nvdb_bredde" else Kind.INFERRED),
               ("height", hkind), ("surface", Kind.INFERRED))
        steps = ("deck-nvdb-z@1", "deck-underside@1") + (() if hkind == Kind.OBSERVED else ("deck-z-rule@1",))
        self._add(None, b.key, "bridge_structure", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov("nvdb_bru", b), [self.dtm_prov], steps), fp=g,
                  assertions=asr)
        if d.get("abut") is not None:
            # abutment (M2-b, as scene.py, its own feature): where the at-grade zone meets kept ground under the deck,
            # a vertical wall from the emitted level-0 height up to the deck closes the space under the deck end
            av, at = meshing.walls(None, zf, self.ground_z, max_seg=self.field.cell, rings=meshing.lines_of(d["abut"]))
            if len(at):
                self._add(None, b.key + "#abutment", "bridge_abutment", Kind.INFERRED, av, at,
                          {"material": "concrete", "z_rule": "at_grade_zone_edge_ground_to_deck", "level": 1,
                           "nvdb_name": b.props.get("name", "")},
                          combine_prov(self.prov("nvdb_bru", b), [self.dtm_prov], ("abutment-wall@1",)))

    def _deck_faces(self, d):
        """Grid pieces of the drawn deck, whose outline carries a vertex at the projection of every landing station
        (M2-b): the deck edge then has a mesh node at each station, so the deck is exact there (the overlay in
        grid_pieces keeps collinear input vertices; scene.py uses level-L ticks for the same purpose)."""
        f = self.field
        g = d["draw"]
        lp = d.get("landing_pts")
        if lp is not None and len(lp):
            g = _insert_vertices(g, lp, 0.01)
        full, cut = meshing.grid_pieces(g, f.x0, f.y0, f.cell)
        pieces = np.concatenate([full, cut]) if len(cut) else full
        # snap-round every piece to the 1 mm weld lattice BEFORE triangulating: the CDT then never sees sub-mm slivers
        # that the weld would fold into duplicate triangles (VAL-1 orientation_consistency)
        pieces = shapely.set_precision(pieces, meshing.WELD_MM / 1000.0)
        pieces = np.array([q for q in shapely.get_parts(pieces) if q.geom_type == "Polygon" and q.area > 0],
                          dtype=object)
        return pieces

    def _bore(self, e):
        r = e["r"]
        t, zf, H, w = r["rec"], r["zfn"], r["H"], r["w"]
        gap = self.P["min_gap_mm"] / 1000.0
        steps = ("tunnel-corridor@1",) + (("bore-side-offset@1",) if r["offset"] else ())
        ei = next(i for i, x in enumerate(self.tun) if x is e)
        for idx, (ej, k, a, b, sub, g) in enumerate(self._bore_runs):
            if ej != ei:
                continue
            fv, ft = meshing.drape_faces(self._bore_faces[idx], zf)
            ceil = fv[:, 2] + H
            bad = ceil > self.level0_lower(fv[:, 0], fv[:, 1]) - gap
            if bad.any() or not len(ft):
                # M1-R05: cover is verified, not assumed, and an interrupted run is REJECTED WHOLE. Culling only the
                # uncovered triangles left side walls and the relation footprint of the uncut run (detached lining,
                # crossings from pre-cull area). Transitions inside a run are not modelled in M1.
                self._drop("tunnel_runs_without_cover")
                self.report["notes"].append(f"tunnel {t.key} run {int(round(a))}-{int(round(b))} m rejected: "
                                            f"{int(bad.sum())} floor vertices without cover")
                continue
            g = shapely.coverage_union_all(self._bore_faces[idx])     # emitted floor footprint (relations use it)
            sides = self._bore_sides(idx)
            wv, wt = meshing.walls(None, lambda x, y: zf(x, y) + H, zf, rings=sides, levels=self._tun_levels)
            cv, ct = np.column_stack([fv[:, :2], ceil]), ft[:, [0, 2, 1]]
            base_attrs = {"level": -1, "nvdb_name": t.props.get("name", ""), "width_rule": r["width_rule"],
                          "width_mm": int(round(w * 1000)), "height_rule": r["height_rule"],
                          "clear_height_mm": int(round(H * 1000)), "bore_offset_mm": int(round(r["offset"] * 1000)),
                          "run_m": f"{int(round(a))}-{int(round(b))}"}
            suffix = "" if k == 0 else f"~{k}"
            prov = combine_prov(self.prov("nvdb_tunnellop", t), [self.dtm_prov], steps)
            self._add(None, f"{t.key}#road{suffix}", "tunnel_road", Kind.INFERRED, fv, ft,
                      dict(base_attrs, material="asphalt", z_rule="nvdb_centreline_z_flat_crossfall"), prov, fp=g)
            v, tt = meshing.merge((cv, ct), (wv, wt))
            self._add(None, f"{t.key}#bore{suffix}", "tunnel_bore", Kind.INFERRED, v, tt,
                      dict(base_attrs, material="tunnel_lining", z_rule="floor_plus_clear_height"), prov, fp=g)

    def _relations_no(self):
        clr = self.P["min_gap_mm"] // 2
        lower = [f for f in self.features if not f.lines and f.cls in LOWER_CLASSES and f.attrs.get("level", 0) == 0]
        lower_fp = np.array([_footprint(f) for f in lower], dtype=object)
        tree = shapely.STRtree(lower_fp)
        for f in sorted(self.features, key=lambda f: f.key):
            if f.cls == "bridge_structure":
                inp, step, over_is_f = "nvdb_bru", "crossing-from-nvdb-bru@1", True
            elif f.cls in ("tunnel_road", "tunnel_bore"):
                inp, step, over_is_f = "nvdb_tunnellop", "crossing-from-nvdb-tunnellop@1", False
            else:
                continue
            fp = _footprint(f)
            for j in sorted(tree.query(fp, predicate="intersects")):
                if shapely.intersection(fp, lower_fp[j]).area <= 1.0:
                    continue
                u = lower[j]
                rp = self.inputs[inp].provenance(steps=(step, "clearance-policy@1"))
                a, b = ((f.source_id, f.key), (u.source_id, u.key)) if over_is_f else ((u.source_id, u.key),
                                                                                      (f.source_id, f.key))
                # M1-R06: an NVDB bru/tunnelløp record states that a structure exists, not the vertical order of this
                # particular pair (e.g. a buffered road or a terrain remainder): the ordering is model-selected
                self.relations.append(Relation("crossing", a, b, clr, Kind.INFERRED, rp,
                                               (("order", Kind.INFERRED), ("clearance", Kind.INFERRED))))

    def run(self):
        self.load()
        self.build_ground()
        self.build_decks()
        self.build_tunnels()
        self.build_roads()
        self.build_piers()
        self.compose()
        terrain_adaptive.mark_shading(self.features, self.P)
        counts, kinds = {}, {}
        for f in self.features:
            counts[f.cls] = counts.get(f.cls, 0) + 1
            kinds[f.kind.value] = kinds.get(f.kind.value, 0) + 1
        self.report["feature_counts"] = dict(sorted(counts.items()))
        self.report["kind_counts"] = dict(sorted(kinds.items()))
        self.report["relations"] = len(self.relations)
        return self.features, self.relations, self.report


def _lane_side(rec) -> int:
    """+1 right (odd lanes), -1 left (even lanes), 0 unknown/mixed, from the object's stedfesting lane list."""
    lanes = rec.props.get("kjorefelt")
    if lanes is None:
        return 0
    nums = [int(re.match(r"\d+", s).group()) for s in lanes.split(",") if re.match(r"\d+", s)]
    if nums and all(n % 2 for n in nums):
        return 1
    if nums and not any(n % 2 for n in nums):
        return -1
    return 0


def _runs(mask):
    """[(first, last)] index pairs of consecutive True runs."""
    m = np.asarray(mask, bool)
    out, start = [], None
    for k, v in enumerate(m):
        if v and start is None:
            start = k
        elif not v and start is not None:
            out.append((start, k - 1))
            start = None
    if start is not None:
        out.append((start, len(m) - 1))
    return out


def _num(s):
    m = re.match(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(m)?\s*$", s or "")
    return float(m.group(1).replace(",", ".")) if m else None


def _grid_pts(geom, step):
    x0, y0, x1, y1 = geom.bounds
    X, Y = np.meshgrid(np.arange(x0, x1 + step, step), np.arange(y0, y1 + step, step))
    X, Y = X.ravel(), Y.ravel()
    m = shapely.intersects_xy(geom, X, Y)
    return np.column_stack([X[m], Y[m]]).reshape(-1, 2)


def _insert_vertices(geom, pts, tol):
    """Polygon(s) with extra (collinear) vertices at the nearest ring point of every point within tol of a ring.
    The shape is unchanged; only ring vertex lists grow (M2-b: mesh nodes at landing stations)."""
    P = shapely.points(np.asarray(pts, np.float64))
    out = []
    for poly in shapely.get_parts(geom):
        if poly.geom_type != "Polygon":
            continue
        rings = []
        for ring in [poly.exterior, *poly.interiors]:
            line = shapely.LineString(ring.coords)
            Lr = line.length
            cv = np.asarray(line.coords)[:, :2]
            sv = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(cv, axis=0).T))])
            near = shapely.distance(line, P) < tol
            sn = shapely.line_locate_point(line, P[near]) if near.any() else np.zeros(0)
            s = np.unique(np.concatenate([sv[:-1], sn[(sn > 1e-4) & (sn < Lr - 1e-4)]]))
            q = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
            q[np.searchsorted(s, sv[:-1])] = cv[:-1]          # original vertices exactly
            rings.append(np.vstack([q, q[:1]]))
        out.append(shapely.Polygon(rings[0], rings[1:]))
    return shapely.union_all(out) if len(out) > 1 else out[0]

