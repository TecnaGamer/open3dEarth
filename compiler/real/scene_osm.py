"""Scene composition for the country-neutral `generic` profile (PLACE-2): OSM + bare-earth DEM + lidar surface raster.
Design: compiler/real/DESIGN_PLACE2.md.

Working space: region CRS (any CRS with a pinned geodesy profile, chosen by (crs_epsg, vertical_epsg)) + the region's
vertical datum. Same SceneFeature / relation contract and the SAME level-0 precedence partition as scene_no (this is a
subclass with no NVDB input: no decks, tunnels or piers), so the identity ledger, terms gate, exact ownership gate and
products are shared unchanged.

Rules (every inferred value labelled by a rule attribute and a registered step):
  * terrain and every drivable surface: the DEM field only (inherited draping; never the lidar surface raster);
  * roads: OSM highway centrelines buffered by a width ladder: OSM width tag -> lanes x lane width (+ tagged parking
    lanes) -> class default (road_width); width_evidence names the rung;
  * buildings: OSM footprints; height ladder: lidar roof (p70 of the surface raster inside the shrunk footprint, cells
    at least roof_min_rise above the DEM, coverage >= roof_cover_permille; lidar_roof) -> OSM height -> OSM
    building:levels x storey -> default by type;
  * water: OSM coastline sea polygon at the region sea level (a measured parameter) + OSM water polygons.
"""
from __future__ import annotations

import re

import numpy as np
import shapely

from ..observations import Kind, meet
from . import crs_evidence, kerb_osm, meshing, shore_surface
from .scene import combine_prov
from .scene_no import PREC, WALK_ROLES, Cand, NorwaySceneBuilder, _num
from . import scene_no
from .sources import load_dtm
from .sources_no import load_osm

SCENE_VERSION = "scene-osm@1"
LINE_CLASSES = scene_no.LINE_CLASSES
STEP_EVIDENCE = dict(scene_no.STEP_EVIDENCE, **{
    "dem-geotiff": "PRESERVES",              # adapter: DEM GeoTIFF read as data
    "lidar-surface-raster": "PRESERVES",     # adapter: derived max-z raster of unclassified returns read as data
    "osm-highway-buffer": "INFERS",          # carriageway footprint = buffer of an OSM centreline (constructed)
    "osm-width-tag": "PRESERVES",            # width value from the OSM width tag (community observation)
    "osm-lanes-width": "INFERS",             # width = lanes x lane width (+ tagged parking lanes)
    "osm-class-width": "INFERS",             # width = default by highway class
    "osm-surface-material": "PRESERVES",     # material from the OSM surface tag
    "default-material": "INFERS",            # material without (or with an unmapped) surface tag
    "lidar-roof-p70": "INFERS",              # roof height = p70 of footprint surface cells (roof/tree separation rule)
    "footprint-clean": "INFERS",             # footprint made disjoint from neighbours and opened (no sub-2T parts)
    "base-to-water-level": "INFERS",         # walls of a building on the shore extended down to the water level
    "kerb-obs-document": "PRESERVES",        # adapter: derived lidar curb-edge document read as data (KERB-1)
}, **kerb_osm.STEP_EVIDENCE)

CAR = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
       "secondary_link", "tertiary_link", "unclassified", "residential", "service", "living_street"}
WALK = {"footway": ("road_walk", "pavement"), "path": ("road_walk", "pavement"), "pedestrian": ("road_walk", "pavement"),
        "steps": ("road_stairs", "pavement"), "cycleway": ("road_cycle", "bike_path")}
SKIP_HIGHWAY = {"construction", "proposed", "platform", "bus_stop", "elevator", "corridor", "raceway", "abandoned"}
# OSM surface -> EXISTING palette entries only (extending the palette would change every region's visual.glb)
SURFACE_MATERIAL = {"asphalt": "asphalt", "sett": "paved", "cobblestone": "paved", "unhewn_cobblestone": "paved",
                    "paving_stones": "paved", "bricks": "paved", "brick": "paved", "concrete": "concrete",
                    "concrete:plates": "concrete", "concrete:lanes": "concrete"}
PARKING_LANE = {"lane", "parallel", "yes", "street_side", "diagonal", "perpendicular", "half_on_kerb"}
OSM_KEEP = ("highway", "name", "surface", "width", "lanes", "oneway", "service", "parking:both", "parking:lane:both",
            "ref")
WIDTH_STEP = {"OSM_TAG": "osm-width-tag@1", "LANES": "osm-lanes-width@1", "CLASS": "osm-class-width@1",
              "LIDAR_KERB": "lidar-kerb-width@1"}

_M = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:m)?\s*$")
_FT_IN = re.compile(r"^\s*(\d+)\s*'\s*(?:(\d+(?:\.\d+)?)\s*\")?\s*$")
_FT = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:ft|feet)\s*$")
WIDTH_RANGE_M = (0.5, 60.0)     # plausibility window of a tagged width (outside -> next rung, counted)


def parse_width(s) -> float | None:
    """OSM width value -> metres: '7.5', '7.5 m', '24 ft', 21'8\" (feet and inches). None if unparseable or outside
    WIDTH_RANGE_M (never guessed)."""
    s = "" if s is None else str(s)
    m = _M.match(s)
    if m:
        w = float(m.group(1))
    else:
        m = _FT_IN.match(s)
        if m:
            w = (int(m.group(1)) * 12 + float(m.group(2) or 0.0)) * 0.0254
        else:
            m = _FT.match(s)
            if not m:
                return None
            w = float(m.group(1)) * 0.3048
    return w if WIDTH_RANGE_M[0] <= w <= WIDTH_RANGE_M[1] else None


def _parking_sides(tags: dict) -> int:
    both = tags.get("parking:both", tags.get("parking:lane:both", ""))
    if both in PARKING_LANE:
        return 2
    n = 0
    for side in ("left", "right"):
        v = tags.get(f"parking:{side}", tags.get(f"parking:lane:{side}", ""))
        n += v in PARKING_LANE
    return n


def road_width(tags: dict, P: dict) -> tuple:
    """-> (width m, width_rule, width_evidence) by the ladder: OSM width tag (OSM_TAG) -> lanes x lane width + tagged
    parking lanes (INFERRED) -> class default (INFERRED). Walk/cycle ways never take a car lane count."""
    hw = tags.get("highway", "")
    w = parse_width(tags.get("width"))
    if w is not None:
        return w, "osm_width_tag", "OSM_TAG"
    if hw in CAR:
        lanes = _num(tags.get("lanes", ""))
        if lanes is not None and lanes >= 1 and float(lanes).is_integer():
            lw = P["lane_width_mm"]
            ps = _parking_sides(tags)
            pw = P.get("parking_lane_width_mm", 0) if ps else 0
            w_mm = int(lanes) * lw + ps * pw
            rule = f"osm_lanes({int(lanes)})x{lw}mm" + (f"+parking({ps})x{pw}mm" if ps else "")
            return w_mm / 1000.0, rule, "INFERRED"
    tab = P["highway_widths_mm"]
    k = hw if hw in tab else "*"
    return tab[k] / 1000.0, f"class_default({k})", "INFERRED"


def _width_step(rule: str) -> str:
    return WIDTH_STEP["OSM_TAG" if rule == "osm_width_tag" else "LANES" if rule.startswith("osm_lanes") else
                      "LIDAR_KERB" if rule.startswith("lidar_kerb") else "CLASS"]


def lidar_roof(surface, dtm, geom, P) -> dict | None:
    """Roof height of one footprint from the lidar surface raster (no building class in the cloud).
    Cells: surface-raster cells whose centre lies in the footprint shrunk by roof_shrink (walls, eaves, neighbours).
    Roof cells: finite and >= roof_min_rise above the DEM below them. Accepted iff roof cells / cells >=
    roof_cover_permille; roof z = roof_percentile of the roof cells (3D BAG LoD1.2 convention: 70). None -> next rung."""
    g = shapely.buffer(geom, -P["roof_shrink_mm"] / 1000.0)
    if g.is_empty:
        return None
    res = surface.res
    x0, y0, x1, y1 = g.bounds
    xs = surface.x0 + (np.arange(np.floor((x0 - surface.x0) / res), np.ceil((x1 - surface.x0) / res)) + 0.5) * res
    ys = surface.y1 - (np.arange(np.floor((surface.y1 - y1) / res), np.ceil((surface.y1 - y0) / res)) + 0.5) * res
    if not len(xs) or not len(ys):
        return None
    X, Y = np.meshgrid(xs, ys)
    X, Y = X.ravel(), Y.ravel()
    m = shapely.contains_xy(g, X, Y)
    if m.sum() < 4:
        return None
    X, Y = X[m], Y[m]
    c = np.floor((X - surface.x0) / res).astype(np.int64)
    r = np.floor((surface.y1 - Y) / res).astype(np.int64)
    ok = (c >= 0) & (r >= 0) & (c < surface.z.shape[1]) & (r < surface.z.shape[0])
    z = np.full(len(X), np.nan)
    z[ok] = surface.z[r[ok], c[ok]]
    dc = np.floor((X - dtm.x0) / dtm.res).astype(np.int64)
    dr = np.floor((dtm.y1 - Y) / dtm.res).astype(np.int64)
    dok = (dc >= 0) & (dr >= 0) & (dc < dtm.z.shape[1]) & (dr < dtm.z.shape[0])
    gz = np.full(len(X), np.nan)
    gz[dok] = dtm.z[dr[dok], dc[dok]]
    roof = np.isfinite(z) & np.isfinite(gz) & (z - gz >= P["roof_min_rise_mm"] / 1000.0)
    cover = int(roof.sum() * 1000 // len(X))
    if cover < P["roof_cover_permille"] or roof.sum() < 4:
        return None
    zr = z[roof]
    return {"roof_m": float(np.percentile(zr, P["roof_percentile"])), "cover_permille": cover, "cells": int(len(X)),
            "p10_m": float(np.percentile(zr, 10)), "p90_m": float(np.percentile(zr, 90))}


FOOTPRINT_NOISE_M2 = 1e-6          # area difference below this is float noise of the buffer round trip


def clean_footprints(items: list, eps: float) -> tuple:
    """[(key, polygon)] -> ([polygon or None], {key: max move mm}). Disjoint building footprints without parts thinner
    than 2 eps: in key order, piece = opening(polygon - union(earlier pieces), eps) (mitre joins keep square corners).
    OSM rowhouses mapped a few cm apart otherwise leave slivers and wedges thinner than the exact gate's coincidence
    distance T, whose walls coincide with a neighbour's wall facing the same way (DOUBLE_OWNERSHIP, LOCAL-MEASURED on
    the first Fells Point compile). The removed slivers stay unowned (terrain). A modified footprint is INFERRED."""
    geoms = [g for _, g in items]
    tree = shapely.STRtree(geoms)
    done, new, moved = set(), [None] * len(items), {}
    for i in sorted(range(len(items)), key=lambda i: items[i][0]):
        g = geoms[i]
        nb = [new[j] for j in sorted(int(j) for j in tree.query(g)) if j in done and new[j] is not None]
        p = shapely.difference(g, shapely.union_all(nb)) if nb else g
        p = shapely.buffer(shapely.buffer(p, -eps, join_style="mitre"), eps, join_style="mitre")
        p = shapely.make_valid(shapely.intersection(p, g))
        p = shapely.union_all([q for q in shapely.get_parts(p) if q.geom_type == "Polygon" and q.area > 0])
        if not p.is_empty:
            d = float(shapely.hausdorff_distance(p, g))
            # The vertex distance alone misses a removed thin strip (a neck over a courtyard notch leaves every vertex
            # on the other outline: PLACE-3, DOUBLE_OWNERSHIP), so the removed area decides too.
            lost = d <= 0.001 and shapely.symmetric_difference(p, g).area > FOOTPRINT_NOISE_M2
            if lost:
                d = float(shapely.hausdorff_distance(shapely.segmentize(p, 0.02), shapely.segmentize(g, 0.02)))
            if d > 0.001 or lost:
                new[i] = p
                moved[items[i][0]] = int(round(d * 1000))
            else:
                new[i] = g                         # unchanged up to float noise: keep the source polygon exactly
        else:
            moved[items[i][0]] = -1
        done.add(i)
    return new, moved


class OsmSceneBuilder(NorwaySceneBuilder):
    """scene_no without NVDB: OSM roads and buildings, DEM terrain, lidar roof heights."""

    def load(self):
        from .geodesy import Wgs84ToRegion
        I, R = self.inputs, self.region
        # the one CRS / datum / survey rule, checked on the very file the builder reads
        evid = {n: crs_evidence.verify_input(R, n, I[n]) for n in crs_evidence.ELEVATION_INPUTS if n in I}
        dtm_epsg = int(R["inputs"]["dtm"]["declaration"].get("file_crs_epsg", self.epsg))
        self.dtm = load_dtm(I["dtm"], self.bbox, dtm_epsg)
        self.report["inputs"]["dtm"] = {"nodata_share_permille": self.dtm.nodata_share_permille}
        self.report["input_evidence"] = evid
        if dtm_epsg != self.epsg:
            self.report["notes"].append(f"DTM states EPSG:{dtm_epsg}, used as region EPSG:{self.epsg} by declaration: "
                                        f"{R['inputs']['dtm']['declaration']['basis']}")
        self.dom = None
        self.surface = None
        if "lidar_surface" in I:
            self.surface = load_dtm(I["lidar_surface"], self.bbox, self.epsg)
            self.report["inputs"]["lidar_surface"] = {
                "nodata_share_permille": self.surface.nodata_share_permille,
                "use": "building roof heights only (never terrain or road surface)"}
        self.bridges, self.tunnels, self.segments = [], [], []
        self.osm, r = load_osm(I["osm"], self.bbox, self.epsg)
        rec = r.to_record()
        label = Wgs84ToRegion(self.epsg).record["label"]
        rec["notes"] = [n.replace("(WGS 84 treated as ETRS89; sub-metre ESTIMATE)", f"({label})") for n in rec["notes"]]
        self.report["inputs"]["osm"] = rec
        self.osm_vintage = I["osm"].sidecar.get("source_version", "unknown")
        self.report["width_rungs"], self.report["height_rungs"] = {}, {}
        self.kerb_obs = kerb_osm.load_obs(I["kerb_obs"]) if "kerb_obs" in I else None     # KERB-1 (opt-in input)
        self._kerb = None
        self._kerb_stations = (kerb_osm.load_stations(I["kerb_obs"]) if "kerb_obs" in I and
                               self.P.get("kerb_raise_mode") == "station" else None)   # GROUND-4 escalation (opt-in)

    _rules = None                                  # RULES-1: resolve.RuleSet, installed by the ops wrapper only when the layer holds zone.set / rule.set

    def rule(self, knob, geom, key):
        """THE zone-aware read of a registered SCALAR parameter at a feature (RULES-1, compiler/rules/resolve.py). Without zone rules this is exactly
        `self.P[knob]` (same object, same KeyError); with them the resolver decides from the integer locator of the footprint's bounding box."""
        from ..rules import resolve
        base = resolve.base_value(self.P, knob)
        if self._rules is None:
            return base
        return self._rules.value(knob, key, resolve.locator(geom.bounds), base)

    def rule_item(self, knob, geom, key, index, fallback):
        """the zone-aware read of ONE entry of a registered TABLE parameter: `tab.get(index, tab[fallback])` (RULES-3: the entry the feature selects, so a rule
        for another entry is never a hit)"""
        from ..rules import resolve
        base = resolve.base_value(self.P, knob)
        if self._rules is None:
            return base.get(index, base[fallback])
        return self._rules.item(knob, key, resolve.locator(geom.bounds), base, index, fallback)

    def _count(self, what, k):
        d = self.report[what]
        d[k] = d.get(k, 0) + 1

    def _terrain_contrib(self):
        return [self.osm_prov()]

    # ---- PIER-1: quay edges and pier decks (opt-in: param shore_surface; DESIGN_PIER1.md) ----------------------------
    def build_ground(self):
        super().build_ground()
        if shore_surface.enabled(self.P):
            shore_surface.apply(self)

    def water_cands(self):
        out = super().water_cands()
        pu = getattr(self, "_shore_piers", None)
        if pu is None or pu.is_empty:
            return out
        res = []
        for c in out:
            if c[2].data == "sea":
                res.append(c)                       # self.sea already lost the accepted piers (shore_surface.apply)
                continue
            g = shapely.difference(c[3], pu)
            if not g.is_empty and g.area > 0:
                res.append((c[0], c[1], c[2], g))
        return res

    # ---- footprints and shore ----------------------------------------------------------------------------------------
    def building_cands(self):
        """OSM footprints cleaned by clean_footprints (param footprint_min_half_width_mm)."""
        out = self._building_cands_clean()
        self._kerb_building_cands = out                   # KERB-1: ramp sites avoid buildings
        return out

    def _building_cands_clean(self):
        out = super().building_cands()
        eps = self.P.get("footprint_min_half_width_mm", 0) / 1000.0
        self._snapped = {}
        if eps <= 0 or not out:
            return out
        new, self._snapped = clean_footprints([(c[2].key, c[3]) for c in out], eps)
        gone = sorted(k for k, v in self._snapped.items() if v < 0)
        for k in gone:
            self._drop("building_footprint_thinner_than_2eps")
        self.report["footprint_clean"] = {"half_width_mm": int(round(eps * 1000)), "modified": len(self._snapped) - len(gone),
                                          "removed": len(gone),
                                          "max_move_mm": max((v for v in self._snapped.values()), default=0)}
        return [(pr, inp, c, new[i]) for i, (pr, inp, c, _) in enumerate(out) if new[i] is not None]

    def _bank_shore(self, shore):
        """No bank wall where a building piece owns the shore line: that building's walls reach the water level
        (base-to-water-level), so the two walls never coincide (DOUBLE_OWNERSHIP bank_wall x building, LOCAL-MEASURED)."""
        fps = [q.geom for q in self.L0 if q.inp == "building"]
        if not fps or shore.is_empty:
            return shore
        return shapely.difference(shore, shapely.buffer(shapely.union_all(fps), 0.02))

    # ---- roads -----------------------------------------------------------------------------------------------------
    @staticmethod
    def classify(tags: dict):
        """-> (role, material, material step, material rule) or (None, reason)."""
        hw = tags.get("highway", "")
        if hw in SKIP_HIGHWAY:
            return None, f"highway_type({hw})"
        if tags.get("area") == "yes":
            return None, "highway_area"
        for k in ("bridge", "tunnel", "covered"):
            if tags.get(k, "no") not in ("no", ""):
                return None, f"structure({k}={tags[k]})"
        if tags.get("layer", "0") not in ("0", ""):
            return None, f"layer({tags['layer']})"
        if tags.get("location") in ("underground", "indoor") or tags.get("indoor") not in (None, "", "no"):
            return None, "indoor_or_underground"
        if hw in WALK:
            role, mat = WALK[hw]
            return (role, mat, "default-material@1", f"walk_default({mat})"), None
        if hw in CAR:
            s = tags.get("surface", "")
            if s in SURFACE_MATERIAL:
                return ("road_car", SURFACE_MATERIAL[s], "osm-surface-material@1", f"osm_surface({s})"), None
            return ("road_car", "asphalt", "default-material@1",
                    f"unmapped_surface({s})->asphalt" if s else "no_surface_tag->asphalt"), None
        return None, f"highway_type({hw or 'none'})"

    def build_roads(self):
        box = shapely.box(*self.bbox)
        out = []
        self._kerb_h = {}
        for h in self.osm["highway"]:
            c, why = self.classify(h.tags)
            if c is None:
                self._drop(why)
                continue
            role, mat, mstep, mrule = c
            w, wrule, wev = road_width(h.tags, self.P)
            if h.tags.get("width") and wev != "OSM_TAG":
                self._drop(f"width_tag_unparsed_fell_through({h.tags['width']})")
            parts = [g for g in shapely.get_parts(h.geom) if g.geom_type == "LineString" and g.length >= 0.5]
            if not parts:
                self._drop("highway_too_short_in_box")
                continue
            cap = "round" if role == "road_car" else "flat"
            lid, m = None, None
            if getattr(self, "kerb_obs", None) is not None and role == "road_car":          # KERB-1 rung 0: lidar curb edges
                m = self.kerb_obs.get(h.key)
                lid = kerb_osm.lidar_width(m, self.P)
                if lid is None:
                    self._count("width_rungs", "lidar_kerb_absent_or_implausible")
            if lid is not None:
                l_, r_, unc = lid
                w, wev = l_ + r_, "LIDAR_KERB"
                wrule = f"lidar_kerb(l={int(round(l_ * 1000))}mm,r={int(round(r_ * 1000))}mm,unc={unc}mm)"
                g = kerb_osm.lidar_buffer(parts, l_, r_, box)
            else:
                g = shapely.intersection(shapely.buffer(shapely.multilinestrings(parts), w / 2.0, cap_style=cap), box)
            if kerb_osm.enabled(self.P) and role == "road_car":
                self._kerb_h[h.key] = kerb_osm.kerb_height(m if m is not None else
                                                           (getattr(self, "kerb_obs", None) or {}).get(h.key), self.P)
            if g.is_empty or g.area <= 0:
                continue
            self._count("width_rungs", wrule.split("(")[0])
            out.append((PREC[role], role, Cand(h.key, {"osm": h, "w": w, "wrule": wrule, "wev": wev, "mat": mat,
                                                       "mstep": mstep, "mrule": mrule, "parts": parts}), g))
        self.road_cands = out

    def _road(self, p, attrs, cell_step):
        if p.inp == kerb_osm.RAMP_ROLE:
            return self._kerb_ramp(p, attrs, cell_step)
        d = p.rec.data
        h = d["osm"]
        walk_raised = getattr(self, "_kerb", None) is not None and p.inp in WALK_ROLES
        v, t = meshing.drape_faces(p.faces, self.rest_ground_z if walk_raised else self.ground_z)
        kind, pm = self.z_kind(v, shore=True)
        attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(h.tags.items()) if k in OSM_KEEP})
        attrs.update(material=d["mat"], material_rule=d["mrule"], z_rule="dtm_field", width_rule=d["wrule"],
                     width_evidence=d["wev"], width_mm=int(round(d["w"] * 1000)), z_inferred_permille=pm,
                     z_shore_lift_max_mm=self.shore_lift_mm(v))
        cls = "footway" if self.P.get("walkable_class") and p.inp in WALK_ROLES else "road"
        extra = [self.dtm_prov] + ([self.inputs["kerb_obs"].provenance()] if d["wev"] == "LIDAR_KERB" else [])
        prov = combine_prov(self.osm_prov(), extra,
                            ("osm-highway-buffer@1", _width_step(d["wrule"]), d["mstep"], cell_step))
        if walk_raised:
            prov = self._kerb_raise(v, attrs, prov)
        elif getattr(self, "_kerb", None) is not None and p.inp == "road_car":
            hk = self._kerb_h.get(h.key)
            attrs.update(kerb_h_mm=int(round(hk[0] * 1000)), kerb_h_rule=hk[1])
        surface = Kind.OBSERVED if d["mstep"] == "osm-surface-material@1" else Kind.INFERRED    # defaulted material
        self._add(None, h.key, cls, Kind.INFERRED, v, t, attrs, prov, fp=p.geom,
                  assertions=(("footprint", Kind.INFERRED), ("height", kind), ("surface", surface)))

    def compose(self):
        super().compose()
        self._osm_centrelines()
        if getattr(self, "_kerb", None) is not None:
            self._kerb_emit()

    def _osm_centrelines(self):
        """Road centreline LINE features (no surface claim; excluded from the ownership gate as in scene.py) of every
        OSM car way that produced a road surface, clipped to that way's emitted surface and draped on the same ground
        function. They let a
        consumer pick a route by OSM way id (key way/<id>#cl[<part>])."""
        built = {}
        for q in self.L0:
            if q.inp == "road_car":
                built[q.rec.key] = shapely.union(built[q.rec.key], q.geom) if q.rec.key in built else q.geom
        n = 0
        for _, role, c, _g in self.road_cands:
            if role != "road_car" or c.key not in built:
                continue
            h = c.data["osm"]
            # only where this way's own surface was emitted (buildings and higher-precedence roads trim it)
            on = shapely.intersection(shapely.multilinestrings(c.data["parts"]), shapely.buffer(built[c.key], 0.01))
            parts = [g for g in shapely.get_parts(shapely.line_merge(on)) if g.geom_type == "LineString"
                     and g.length >= 0.5] if not on.is_empty else []
            wex = [self.inputs["kerb_obs"].provenance()] if c.data["wev"] == "LIDAR_KERB" else []
            for k, line in enumerate(parts):
                pts = shapely.get_coordinates(shapely.segmentize(line, self.field.cell))
                v = np.column_stack([pts, self.ground_z(pts[:, 0], pts[:, 1])])
                attrs = {f"osm_{a.replace(':', '_')}": val for a, val in sorted(h.tags.items()) if a in OSM_KEEP}
                attrs.update(material="centerline", z_rule="dtm_field", part=k, width_mm=int(round(c.data["w"] * 1000)),
                             width_rule=c.data["wrule"], width_evidence=c.data["wev"])
                # the line carries width_mm, so a lanes or class-default width makes it INFERRED
                wk = Kind.OBSERVED if c.data["wev"] == "OSM_TAG" else Kind.INFERRED
                zk = self.z_kind(v)[0]
                asr = (("footprint", zk), ("height", zk), ("surface", zk), ("width", wk))
                self._add(None, f"{h.key}#cl" + ("" if k == 0 else str(k)), "road_centerline",
                          meet(x for _, x in asr), v, np.zeros((0, 3), np.int64), attrs,
                          combine_prov(self.osm_prov(), [self.dtm_prov] + wex,
                                       ("drape-line@1", _width_step(c.data["wrule"]))),
                          lines=True, assertions=asr)
                n += 1
        self.report["road_centerlines"] = n

    # ---- buildings -------------------------------------------------------------------------------------------------
    def _plan_building_no(self, p):
        b = p.rec.data
        tg = b.tags
        ring = np.concatenate(meshing.rings_of(p.geom))
        gz = self.field.sample(ring[:, 0], ring[:, 1])
        base, gmax = float(gz.min()), self.ring_ground_max(p.geom)
        steps, kind, lid = ["extrude-lod1@1"], Kind.INFERRED, None
        if self.surface is not None:
            lid = lidar_roof(self.surface, self.dtm, p.geom, self.P)
        if lid is not None:
            roof, rule = lid["roof_m"], "lidar_roof_p%d" % self.P["roof_percentile"]
            steps.append("lidar-roof-p70@1")
        else:
            h = _num(tg.get("height", ""))
            if h is not None and h > 0:
                rule, kind = "osm_height_tag", Kind.OBSERVED
                steps.append("osm-height-tag@1")
            else:
                lv = _num(tg.get("building:levels", ""))
                if lv is not None and lv > 0:
                    h = lv * self.P["storey_height_mm"] / 1000.0 + self.rule("roof_allowance_mm", p.geom, p.rec.key) / 1000.0
                    rule = "osm_levels_x_storey"
                    steps.append("osm-levels-height@1")
                else:
                    bt = tg.get("building", "yes")
                    h = self.rule_item("default_heights_mm", p.geom, p.rec.key, bt, "*") / 1000.0
                    rule = f"default_height({bt})"
                    steps.append("default-height@1")
            roof = base + h
        self._count("height_rungs", rule.split("(")[0])
        if not self.water_union.is_empty and shapely.distance(p.geom, self.water_union) < 0.02 and self.wl < base:
            base = self.wl                         # shore building: walls down to the water (see _bank_shore)
            steps.append("base-to-water-level@1")
        if p.rec.key in getattr(self, "_snapped", {}):
            steps.append("footprint-clean@1")
        src, ed = roof, {"z": roof, "edits": []}
        min_above = self.P["min_roof_above_ground_mm"] / 1000.0
        if roof < gmax + min_above:
            roof = self.record_edit(ed, "slope_raise", gmax + min_above)
            rule, kind = rule + "+slope_raise", Kind.INFERRED
            steps.append("roof-slope-raise@1")
        res = self.step_level_rule(roof, gmax, cap=None)
        if res is None:
            self._drop("building_no_admissible_top")
            return None
        top = self.record_edit(ed, res[1], res[0])
        if top != roof:
            rule, kind = rule + "+step_lattice", Kind.INFERRED
            steps.append("step-lattice@1")
        return {"base": base, "roof": top, "rule": rule, "kind": kind, "steps": steps, "edit": self.edit_attrs(src, ed),
                "lidar": lid}

    def _building_no(self, p, attrs, plan):
        b = p.rec.data
        tg = b.tags
        base, roof, rule, kind, steps = plan["base"], plan["roof"], plan["rule"], plan["kind"], plan["steps"]
        extra = [self.dtm_prov]
        lid = plan.get("lidar")
        if lid is not None:
            extra.append(self.inputs["lidar_surface"].provenance())
            attrs.update(lidar_roof_cover_permille=lid["cover_permille"], lidar_cells=lid["cells"],
                         lidar_roof_p10_mm=int(round(lid["p10_m"] * 1000)),
                         lidar_roof_p90_mm=int(round(lid["p90_m"] * 1000)))
        rv, rt = meshing.flat(p.geom, roof)
        wv, wt = meshing.walls(p.geom, lambda x, y: np.full(np.shape(x), roof), lambda x, y: np.full(np.shape(x), base),
                               levels=self._wall_levels)
        v, t = meshing.merge((rv, rt), (wv, wt))
        attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(tg.items())
                      if k in ("building", "height", "building:levels", "name", "roof:shape", "addr:housenumber",
                               "addr:street")})
        attrs.update(material="building", z_rule=rule, base_mm=int(round(base * 1000)), roof_mm=int(round(roof * 1000)),
                     lod="LoD1-like extrusion of OSM footprint", **plan["edit"])
        snap = getattr(self, "_snapped", {}).get(b.key)
        if snap is not None:
            attrs["footprint_clean_move_mm"] = snap
        if "base-to-water-level@1" in steps:
            attrs["base_rule"] = "water_level(shore building)"
        fpk = Kind.INFERRED if snap is not None else self.footprint_kind(p)
        asr = (("footprint", fpk), ("height", kind), ("surface", Kind.INFERRED))
        self._add(None, b.key, "building", meet(k for _, k in asr), v, t, attrs,
                  combine_prov(self.osm_prov(), extra, tuple(steps)), assertions=asr)

    # ---- KERB-1: raised walks, kerb walls, crossing ramps (opt-in: param kerbs_osm; DESIGN_KERB1.md) ----------------
    def level0_setup(self):
        if kerb_osm.corners_enabled(self.P) and not getattr(self, "_corners_done", False):      # GROUND-9 (i), once
            self._corners_done = True
            obs = kerb_osm.load_corners(self.inputs["kerb_obs"]) if "kerb_obs" in self.inputs else []
            self.road_cands = kerb_osm.round_corners(self.road_cands, [b.geom for b in self.osm["building"]], obs, self.P,
                                                     shapely.box(*self.bbox), self.report)
        cands = super().level0_setup()
        if not kerb_osm.enabled(self.P):
            return cands
        rc, lines, cnt = kerb_osm.plan_ramps(self, self.road_cands, self.P)
        self.report["kerbs_osm"] = {"version": kerb_osm.KERB_OSM_VERSION, "crossings": cnt}
        self._l0_lines = self._l0_lines + lines
        return cands + rc

    def _level0_ready(self):
        if not kerb_osm.enabled(self.P):
            return
        car = [q.geom for q in self.L0 if q.inp == "road_car"]
        self._kerb_c_union = shapely.union_all(car) if car else shapely.Polygon()
        shapely.prepare(self._kerb_c_union)
        self._kerb = kerb_osm.KerbField(self, self.P)
        hs = [v for v in self._kerb_h.values()]
        self.report["kerbs_osm"].update(self._kerb.stats, heights={
            r: sum(1 for v in hs if v[1] == r) for r in sorted({v[1] for v in hs})})

    def rest_ground_z(self, x, y):
        return self.ground_z(x, y) if getattr(self, "_kerb", None) is None else self._kerb.rest_z(x, y)

    def _bank_wall_mesh(self, shore, wl):
        """Bank wall top follows the land side (K1): carriageway shore runs -> ground_z, other runs -> raised ground."""
        if getattr(self, "_kerb", None) is None:
            return super()._bank_wall_mesh(shore, wl)
        lines = meshing.lines_of(shore)
        cb = shapely.boundary(self._kerb_c_union)
        bot = lambda x, y: np.full(np.shape(x), wl)          # noqa: E731
        runs = {True: [], False: []}
        for ln in lines:
            ln = np.asarray(shapely.segmentize(shapely.linestrings(ln), self.field.cell).coords)[:, :2]
            mid = (ln[:-1] + ln[1:]) / 2
            onc = shapely.dwithin(shapely.points(mid), cb, 0.002) & \
                shapely.dwithin(shapely.points(mid), self._kerb_c_union, 0.0)
            s = 0
            for i in range(1, len(onc) + 1):
                if i == len(onc) or onc[i] != onc[s]:
                    runs[bool(onc[s])].append(ln[s:i + 1])
                    s = i
        vc, tc = meshing.walls(None, self.ground_z, bot, rings=runs[True]) if runs[True] else (np.zeros((0, 3)),
                                                                                               np.zeros((0, 3), np.int64))
        vr, tr = meshing.walls(None, self.rest_ground_z, bot, rings=runs[False]) if runs[False] else \
            (np.zeros((0, 3)), np.zeros((0, 3), np.int64))
        return meshing.merge((vc, tc), (vr, tr))

    def _kerb_raise(self, v, attrs, prov):
        """Attributes + provenance step of a draped non-carriageway surface whose vertices the kerb band raised."""
        if not len(v):
            return prov
        dz = v[:, 2] - self.ground_z(v[:, 0], v[:, 1])
        if not (dz > 0).any():
            return prov
        attrs.update(kerb_raise_max_mm=int(round(float(dz.max()) * 1000)),
                     kerb_raised_vertex_permille=int(round(1000.0 * float((dz > 0).mean()))))
        ex = [self.inputs["kerb_obs"].provenance()] if "kerb_obs" in self.inputs else []
        return kerb_osm.extend_prov(prov, ex, ("kerb-raise@1",))

    def _add(self, source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None, assertions=()):
        if getattr(self, "_kerb", None) is not None and cls == "terrain" and not lines:
            prov = self._kerb_raise(np.asarray(v, np.float64), attrs, prov)
        if getattr(self, "_shore_field0", None) is not None and cls != "water":       # PIER-1 S6
            dz = shore_surface.field_dz(self, v)
            if dz > 0.0005:
                attrs["shore_surface_max_mm"] = int(round(dz * 1000))
                ex = [self.inputs["shore_obs"].provenance()] if "shore_obs" in self.inputs else []
                prov = kerb_osm.extend_prov(prov, ex, (shore_surface.SHORE_SURFACE_VERSION,))
        return super()._add(source, key, cls, kind, v, t, attrs, prov, lines=lines, fp=fp, assertions=assertions)

    def _kerb_ramp(self, p, attrs, cell_step):
        """A curb ramp piece (one owner, K2): ramp faces rise from flush at the carriageway, margin faces are the
        raised walk; the returned faces between them are emitted with the walls (_kerb_emit)."""
        K = self._kerb
        site = p.rec.data["site"]
        multi = p.rec.data.get("sites")                      # GROUND-5 ramp_merge cluster: evidence over all sites
        sel = K.piece_ramp_mask[id(p)]
        fsel = K.piece_flare_mask[id(p)] if K.flared else np.zeros(len(sel), bool)   # GROUND-10: flare group, own height function
        vr, tr = meshing.drape_faces(p.faces[sel], K.ramp_z_for(p))
        vm, tm = meshing.drape_faces(p.faces[~sel & ~fsel], K.rest_z)
        if fsel.any():
            vf, tf = meshing.drape_faces(p.faces[fsel], K.flare_z_for(p))
            v, t = meshing.merge((vr, tr), (vm, tm), (vf, tf))
        else:
            v, t = meshing.merge((vr, tr), (vm, tm))
        kind, pm = self.z_kind(v, shore=True)
        attrs.update(material="paved", z_rule="kerb_ramp+dtm_field", z_inferred_permille=pm,
                     ramp_evidence=site[4], osm_kerb=site[5], ramp_width_mm=kerb_osm.param(self.P, "ramp_width_mm"),
                     ramp_run_mm=kerb_osm.param(self.P, "ramp_run_mm"))
        if multi:
            attrs.update(ramp_evidence="+".join(sorted({s[4] for s in multi})),
                         osm_kerb="+".join(sorted({s[5] for s in multi if s[5]})), ramp_sites=len(multi))
        ex = [self.dtm_prov] + ([self.inputs["kerb_obs"].provenance()] if "kerb_obs" in self.inputs else [])
        prov = combine_prov(self.osm_prov(), ex, ("kerb-ramp@1", "kerb-raise@1", cell_step))
        cls = "footway" if self.P.get("walkable_class") else "road"
        self._add(None, p.rec.key, cls, Kind.INFERRED, v, t, attrs, prov, fp=p.geom,
                  assertions=(("footprint", Kind.INFERRED), ("height", Kind.INFERRED), ("surface", Kind.INFERRED)))

    def _kerb_emit(self):
        """Kerb walls (class kerb, one feature per carriageway way) and ramp returned faces (K4)."""
        K = self._kerb
        blds = [q.geom for q in self.L0 if q.inp == "building"]
        walls, ret = K.walls(blds)
        asr = (("footprint", Kind.INFERRED), ("height", Kind.INFERRED), ("surface", Kind.INFERRED))
        ex = [self.dtm_prov] + ([self.inputs["kerb_obs"].provenance()] if "kerb_obs" in self.inputs else [])
        n, L = 0, 0.0
        for key in sorted(walls):
            v, t, length, h50 = walls[key]
            hk = self._kerb_h[key]
            attrs = {"level": 0, "material": "kerb_stone", "collision": "physical", "z_rule": "kerb_wall",
                     "kerb_rule": kerb_osm.KERB_OSM_VERSION, "kerb_h_mm": int(round(hk[0] * 1000)),
                     "kerb_h_rule": hk[1], "kerb_h_p50_mm": h50, "kerb_length_mm": int(round(length * 1000))}
            if key in K.wedge_range:                      # GROUND-15 (D1c): the build paints this trailing triangle block in the walk material
                attrs["wedge_tri_from"], attrs["wedge_tri_count"] = (int(x) for x in K.wedge_range[key])
            self._add(None, key + "#kerb", "kerb", Kind.INFERRED, v, t, attrs,
                      combine_prov(self.osm_prov(), ex, ("kerb-wall@1", hk[2])), assertions=asr)
            n, L = n + 1, L + length
        for key in sorted(ret):
            v, t, length = ret[key]
            # GROUND-11 (owner decision: ramps use the walk's materials): the returned walls of a FLARED ramp are walk material, not kerb stone
            attrs = {"level": 0, "material": "paved" if self._kerb.flared else "kerb_stone", "collision": "physical", "z_rule": "kerb_ramp_return",
                     "kerb_rule": kerb_osm.KERB_OSM_VERSION, "kerb_length_mm": int(round(length * 1000))}
            self._add(None, key + "#kerb", "kerb", Kind.INFERRED, v, t, attrs,
                      combine_prov(self.osm_prov(), ex, ("kerb-wall@1", "kerb-ramp@1")), assertions=asr)
        self.report["kerbs_osm"].update(wall_features=n, wall_length_mm=int(round(L * 1000)), ramp_return_features=len(ret),
                                        **{k: v for k, v in K.stats.items() if k not in self.report["kerbs_osm"]})
