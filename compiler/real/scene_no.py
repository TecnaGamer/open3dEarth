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

import numpy as np
import shapely

from ..observations import Kind, Provenance, Relation, meet
from . import meshing
from .scene import STEP_EVIDENCE as NL_STEP_EVIDENCE
from .scene import SceneBuilder, SceneFeature, _footprint, combine_prov  # noqa: F401
from ..ownership_exact import DEFAULT_POLICY
from .sources import load_dtm, open_input
from .sources_no import load_nvdb_objects, load_nvdb_segments, load_osm, refs_overlap, sea_polygon
from .terrain import TERRAIN_VERSION, build_field

SCENE_VERSION = "scene-no@1"
LINE_CLASSES = ("road_centerline",)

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
PREC = {"tunnel_cut": 0, "building": 1, "road_car": 2, "road_lane": 3, "road_cycle": 4, "road_walk": 4,
        "road_sidewalk": 5, "road_stairs": 6, "water": 7}
CAR = {"Enkel bilveg", "Kanalisert veg", "Rampe"}
WALK = {"Gangveg": ("road_walk", "pavement"), "Gågate": ("road_walk", "pavement"),
        "Fortau": ("road_sidewalk", "pavement"), "Trapp": ("road_stairs", "pavement"),
        "Gang- og sykkelveg": ("road_cycle", "bike_path"), "Sykkelveg": ("road_cycle", "bike_path")}
LOWER_CLASSES = ("road", "terrain", "water")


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
        self.sea, votes = sea_polygon(self.osm["coastline"], self.bbox)
        self.report["sea"] = {"area_m2": int(round(self.sea.area)), **votes}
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
        t = self.P["deck_thickness_mm"] / 1000.0
        gap = self.P["min_gap_mm"] / 1000.0
        f = self.field
        box = shapely.box(*self.bbox)
        decks, skipped = [], []
        for b in self.bridges:
            name = b.props.get("name", "")
            w = b.props.get("bredde_mm", 0) / 1000.0
            width_rule = "nvdb_bredde"
            if w <= 0:
                w, width_rule = self.P["default_deck_width_mm"] / 1000.0, "default_deck_width"
            zf = CentrelineZ(b.line)
            fp = shapely.intersection(shapely.buffer(zf.line, w / 2.0, cap_style="flat"), box)
            if fp.is_empty or fp.area < 1.0:
                skipped.append([b.key, name, "outside"])
                continue
            # elevated mask on field cells (each draped triangle lies inside one cell)
            full, cut = meshing.grid_pieces(fp, f.x0, f.y0, f.cell)
            cells = np.concatenate([full, cut]) if len(cut) else full
            if not len(cells):
                skipped.append([b.key, name, "no_cells"])
                continue
            bx = shapely.bounds(cells)
            cx = np.stack([bx[:, 0], bx[:, 2], bx[:, 2], bx[:, 0], (bx[:, 0] + bx[:, 2]) / 2], axis=1)
            cy = np.stack([bx[:, 1], bx[:, 1], bx[:, 3], bx[:, 3], (bx[:, 1] + bx[:, 3]) / 2], axis=1)
            ztop = zf(cx.ravel(), cy.ravel()).reshape(cx.shape).min(axis=1)
            # cell-local bound (deck grid pieces and every level-0 surface lie inside one field cell); M1 used the 3x3
            # neighbourhood max, which on Bergen slopes ended decks metres above the local road
            ci = np.floor((bx[:, 0] + 1e-9 - f.x0) / f.cell).astype(np.int64)
            cj = np.floor((bx[:, 1] + 1e-9 - f.y0) / f.cell).astype(np.int64)
            up = self.level0_cell_max(ci, cj)
            # M2-a (deck mask fixed at the source): the deck TOP extends to every cell where the top clears the emitted
            # ground by min_gap; the slab underside (thickness) is drawn only where top - thickness clears it too
            # (_deck). M1 required top - thickness - gap here, so the walkable deck ended ~thickness + gap (1.5 m)
            # above the approach road.
            ok = ztop - gap - 0.05 >= up
            if not ok.any():
                skipped.append([b.key, name, "never_clears_ground (%s)" % b.props.get("bru_kategori", "")])
                continue
            boxes = shapely.box(np.floor((bx[ok, 0] - f.x0) / f.cell) * f.cell + f.x0,
                                np.floor((bx[ok, 1] - f.y0) / f.cell) * f.cell + f.y0,
                                np.floor((bx[ok, 0] - f.x0) / f.cell) * f.cell + f.x0 + f.cell,
                                np.floor((bx[ok, 1] - f.y0) / f.cell) * f.cell + f.y0 + f.cell)
            e = shapely.intersection(shapely.union_all(boxes), fp)
            parts = [p for p in shapely.get_parts(shapely.make_valid(e)) if p.geom_type == "Polygon"
                     and p.area >= self.P["min_deck_area_mm2"] / 1e6]
            if not parts:
                skipped.append([b.key, name, "elevated_part_too_small (%s)" % b.props.get("bru_kategori", "")])
                continue
            decks.append({"rec": b, "zfn": zf, "geom": shapely.union_all(parts), "w": w, "width_rule": width_rule,
                          "level": 1, "trimmed_m2": 0.0})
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
                c["geom"] = shapely.make_valid(shapely.difference(c["geom"], shapely.buffer(a["geom"], 0.01)))
                c["geom"] = shapely.union_all([p for p in shapely.get_parts(c["geom"]) if p.geom_type == "Polygon"
                                               and p.area >= self.P["min_deck_area_mm2"] / 1e6] or [shapely.Polygon()])
                c["trimmed_m2"] += before - c["geom"].area
        self.comps = [d for d in decks if not d["geom"].is_empty]
        self.report["structures"]["bridges_emitted"] = [[d["rec"].key, d["rec"].props.get("name", ""),
                                                         int(round(d["geom"].area))] for d in self.comps]
        self.report["structures"]["bridges_not_emitted"] = skipped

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
                                                         "removed": removed}), g))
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
    def compose(self):
        self.features, self.relations = [], []
        cands = self.cut_cands + self.building_cands() + self.road_cands + self.water_cands()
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
        self.L0 = self._partition(cands, layers=[[r[5] for r in self._bore_runs]])
        self._bore_faces = self._layer_faces[0] if self._layer_faces else []
        self._tunnel_wall_levels()
        self.water_union = shapely.union_all(np.array([p.geom for p in self.L0 if p.inp == "water"], dtype=object)) \
            if any(p.inp == "water" for p in self.L0) else shapely.Polygon()
        self.set_shore([p for p in self.L0 if p.inp == "water" and p.rec.data == "sea"],
                       [p for p in self.L0 if p.inp not in ("water", "building", "tunnel_cut")], self.wl)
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
        for p in self.L0:
            attrs = {"level": 0, "trimmed_mm2": int(round(p.trimmed_m2 * 1e6))}
            if p.inp == "tunnel_cut":
                self._portal(p, attrs)
            elif p.inp == "building":
                if id(p) in plans:
                    self._building_no(p, attrs, plans[id(p)])
            elif p.inp == "water":
                self._water(p, attrs)
            else:
                self._road(p, attrs, cell_step)
        self._terrain_tiles(cell_step)
        for e in self.tun:
            self._bore(e)
        self._relations_no()

    def _road(self, p, attrs, cell_step):
        d = p.rec.data
        sg = d["seg"]
        v, t = meshing.drape_faces(p.faces, self.ground_z)
        kind, pm = self.z_kind(v, shore=True)
        attrs.update({f"src_{k}": val for k, val in sg.props.items() if val not in ("", 0)})
        attrs.update(material=d["mat"], z_rule="dtm_field", width_rule=d["wrule"], width_mm=int(round(d["w"] * 1000)),
                     z_inferred_permille=pm, removed_on_structures=",".join(d["removed"]),
                     z_shore_lift_max_mm=self.shore_lift_mm(v))
        self._add(None, sg.key, "road", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov("nvdb_vegnett", sg), [self.dtm_prov], ("road-buffer-width@1", cell_step)),
                  fp=p.geom, assertions=(("footprint", Kind.INFERRED), ("height", kind), ("surface", Kind.OBSERVED)))

    def _water(self, p, attrs):
        steps = ("water-flat@1",)
        if p.rec.data == "sea":
            wl, rule = self.wl, "sea_level_config"
            base = self.osm_prov(("coastline-sea@1",) + steps)
            key = p.rec.key
            attrs["coastline_ways"] = ",".join(c.key for c in self.osm["coastline"])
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
        shore = shapely.difference(shapely.boundary(p.geom), bbox_ring.buffer(0.01))
        wv, wt = meshing.walls(None, self.ground_z, lambda x, y: np.full(np.shape(x), wl),
                               max_seg=self.field.cell, rings=meshing.lines_of(shore))
        if len(wt):
            self._add(None, key + "#bank", "bank_wall", Kind.INFERRED, wv, wt,
                      {"material": "quay", "z_rule": "water_level_to_ground_field", "level": 0},
                      combine_prov(base, [self.dtm_prov], ("bank-wall@1",)))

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
        reps = shapely.get_coordinates(shapely.point_on_surface(faces)) if len(faces) else np.zeros((0, 2))
        ti = np.floor((reps[:, 0] - x0) / tile).astype(np.int64) if len(faces) else np.zeros(0, np.int64)
        tj = np.floor((reps[:, 1] - y0) / tile).astype(np.int64) if len(faces) else np.zeros(0, np.int64)
        contrib = [self.osm_prov(), self.inputs["nvdb_vegnett"].provenance(), self.inputs["nvdb_tunnellop"].provenance()]
        nt = 0
        for j, ty in enumerate(np.arange(y0, y1 - 1e-6, tile)):
            for i, tx in enumerate(np.arange(x0, x1 - 1e-6, tile)):
                fi = np.flatnonzero((ti == i) & (tj == j))
                if not len(fi):
                    continue
                g = shapely.coverage_union_all(faces[fi])
                polys = list(shapely.get_parts(g))
                v, t = meshing.drape_faces(faces[fi], self.ground_z)
                kind, pm = self.z_kind(v, shore=True)
                key = f"terrain-tile:E{int(round(tx))}N{int(round(ty))}"
                self._add(None, key, "terrain", Kind.INFERRED, v, t,
                          {"material": "ground", "z_rule": "dtm_field", "z_inferred_permille": pm, "level": 0,
                           "z_shore_lift_max_mm": self.shore_lift_mm(v),
                           "parts": len(polys), "class_note": "DTM ground not owned by another level-0 feature"},
                          combine_prov(self.dtm_prov, contrib, ("tile-minus-level0@1", cell_step)), fp=g,
                          assertions=(("footprint", Kind.INFERRED), ("height", kind), ("surface", Kind.OBSERVED)))
                nt += 1
        self.report["terrain_tiles"] = nt

    def _deck(self, d):
        b, zf = d["rec"], d["zfn"]
        tk = self.P["deck_thickness_mm"] / 1000.0
        g = d["geom"]
        gap = self.P["min_gap_mm"] / 1000.0
        tv, tt = meshing.drape(g, self.field, zf)
        uv, ut = meshing.drape(g, self.field, lambda x, y: zf(x, y) - tk)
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
        attrs = {"level": 1, "material": "concrete", "z_rule": "nvdb_centreline_z_flat_crossfall",
                 "width_rule": d["width_rule"], "width_mm": int(round(d["w"] * 1000)),
                 "deck_thickness_mm": self.P["deck_thickness_mm"], "elevated_area_mm2": int(round(g.area * 1e6)),
                 "underside_triangles": int(len(ut)),
                 "trimmed_mm2": int(round(d["trimmed_m2"] * 1e6))}
        attrs.update({f"nvdb_{k}": val for k, val in sorted(b.props.items()) if val not in ("", 0)})
        # M2-a property-level provenance: horizontal = buffer of the NVDB centreline (constructed: INFERRED), width =
        # NVDB Bredde (OBSERVED) or default (INFERRED), height = NVDB centreline Z (OBSERVED; DOM-corroborated, PC-1),
        # surface = slab with ESTIMATE thickness and flat crossfall (INFERRED). Feature kind = meet (INFERRED).
        asr = (("footprint", Kind.INFERRED),
               ("width", Kind.OBSERVED if d["width_rule"] == "nvdb_bredde" else Kind.INFERRED),
               ("height", Kind.OBSERVED), ("surface", Kind.INFERRED))
        self._add(None, b.key, "bridge_structure", Kind.INFERRED, v, t, attrs,
                  combine_prov(self.prov("nvdb_bru", b), [self.dtm_prov], ("deck-nvdb-z@1", "deck-underside@1")), fp=g,
                  assertions=asr)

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
        self.compose()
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
