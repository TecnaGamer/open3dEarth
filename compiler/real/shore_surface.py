"""PIER-1: walkable quay edges and pier decks from lidar for the generic (OSM + DEM) profile.
Design: compiler/real/DESIGN_PIER1.md (invariants S1-S6). Opt-in by region param `shore_surface`; the optional derived
input `shore_obs` (compiler/real/places/shore_measure.py) carries measured deck and quay-band cell heights.

ONE owner (S1): the corrected DEM array built by `corrected_dtm` is the only place a deck or quay height is written;
the unchanged block mean (terrain.build_field) turns it into the ONE ground field, and every draped surface reads it
through ground_z. Rules, applied to 1 m DEM cells by their centre:
  W  cells in the compiler's water (sea + OSM water, minus accepted piers) are excluded (NaN) from the block mean;
  P  cells in an accepted pier polygon take the measured deck surface, else NaN;
  Q  other land cells within shore_band of the water take the class-2 cell median, else NaN.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import shapely

from ..adapters import AdapterError

SHORE_SURFACE_VERSION = "shore-surface@1"
OBS_SCHEMA = ("o3e.shore_obs", 1)
STEP_EVIDENCE = {
    "shore-surface": "INFERS",            # ground field from land cells only; measured quay band and pier deck cells
    "shore-obs-document": "PRESERVES",    # adapter: derived lidar deck / quay document read as data
}
DEFAULTS = {"shore_band_mm": 3000}
PROFILES = ("generic",)


def enabled(P: dict) -> bool:
    return bool(P.get("shore_surface"))


def param(P: dict, k: str):
    return P.get(k, DEFAULTS[k])


# ---- OSM piers (one definition, shared by the measurement tool and the compiler) --------------------------------------
def osm_piers(osm_path, bbox, epsg: int) -> list:
    """OSM man_made=pier elements -> [(key, polygon or None, tags, rule)] sorted by key, clipped to the box.
    rule: 'area' (closed way or multipolygon; area=no excluded), 'width_tag' (open way buffered by its width tag),
    or the reason it has no polygon ('line_without_width', 'outside_box', 'unassembled')."""
    from .scene_osm import parse_width
    from .sources_no import LonLatToRegion, _multipolygon, _ring_poly
    doc = json.loads(Path(osm_path).read_bytes())
    conv = LonLatToRegion(epsg)
    box = shapely.box(*bbox)
    out = []
    for e in doc["elements"]:
        tg = {k: "" if v is None else str(v) for k, v in (e.get("tags") or {}).items()}
        if tg.get("man_made") != "pier":
            continue
        key = f"{e['type']}/{e['id']}"
        g, rule = None, "unassembled"
        if e["type"] == "way" and len(e.get("geometry") or []) >= 2:
            xy = conv(e["geometry"])
            closed = len(xy) >= 4 and np.allclose(xy[0], xy[-1])
            if closed and tg.get("area") != "no":
                g, rule = _ring_poly(xy), "area"
            else:
                w = parse_width(tg.get("width"))
                if w is not None:
                    g, rule = shapely.buffer(shapely.linestrings(xy), w / 2.0, cap_style="flat"), "width_tag"
                else:
                    rule = "line_without_width"
        elif e["type"] == "relation" and tg.get("type") == "multipolygon":
            g, rule = _multipolygon(e.get("members") or [], conv), "area"
        if g is not None:
            g = shapely.intersection(g, box)
            if g.is_empty or g.area <= 0:
                g, rule = None, "outside_box"
        out.append([key, g, tg, rule])
    return [tuple(r) for r in sorted(out, key=lambda r: r[0])]


def osm_bridges(osm_path, epsg: int, clear_m: float):
    """Plan area of OSM bridge ways (bridge=* not 'no') and man_made=bridge ways, buffered by half their width tag (2 m
    without one) + clear_m. Returns there may be a bridge or gangway deck: the measurement skips these cells."""
    from .scene_osm import parse_width
    from .sources_no import LonLatToRegion
    doc = json.loads(Path(osm_path).read_bytes())
    conv = LonLatToRegion(epsg)
    out = []
    for e in doc["elements"]:
        tg = {k: "" if v is None else str(v) for k, v in (e.get("tags") or {}).items()}
        if (tg.get("bridge", "no") not in ("no", "") or tg.get("man_made") == "bridge") and e["type"] == "way" \
                and len(e.get("geometry") or []) >= 2:
            w = parse_width(tg.get("width")) or 2.0
            out.append(shapely.buffer(shapely.linestrings(conv(e["geometry"])), w / 2.0 + clear_m))
    return shapely.union_all(out) if out else shapely.Polygon()


# ---- the derived document ---------------------------------------------------------------------------------------------
def load_obs(inp) -> dict:
    doc = json.loads(inp.path.read_bytes())
    if (doc.get("schema"), doc.get("schema_version")) != OBS_SCHEMA:
        raise AdapterError(f"input {inp.name}: not an o3e.shore_obs v1 document")
    return doc


def grid_record(dtm) -> dict:
    rows, cols = dtm.z.shape
    return {"x0_mm": int(round(dtm.x0 * 1000)), "y1_mm": int(round(dtm.y1 * 1000)), "res_mm": int(round(dtm.res * 1000)),
            "cols": int(cols), "rows": int(rows)}


def cell_centres(dtm):
    rows, cols = dtm.z.shape
    xs = dtm.x0 + (np.arange(cols) + 0.5) * dtm.res
    ys = dtm.y1 - (np.arange(rows) + 0.5) * dtm.res
    return np.meshgrid(xs, ys)


def water_geometry(sea, water_geoms, piers):
    """The compiler's water after S3: sea + OSM water polygons, minus accepted pier polygons."""
    parts = [g for g in [sea] + list(water_geoms) if g is not None and not g.is_empty]
    w = shapely.union_all(parts) if parts else shapely.Polygon()
    return shapely.difference(w, piers) if piers is not None and not piers.is_empty else w


def band_mask(water, inside_water, X, Y, band_m):
    if water.is_empty:
        return np.zeros(X.shape, bool)
    ring = shapely.difference(shapely.buffer(water, band_m), water)
    shapely.prepare(ring)
    return shapely.contains_xy(ring, X, Y) & ~inside_water


def corrected_dtm(dtm, water, piers, obs: dict | None, band_m: float):
    """-> (DTM copy with rules W, P, Q applied, stats). `piers` = union of the ACCEPTED pier polygons (S3); `obs` the
    shore_obs document (None: rule W only). The input array is never modified."""
    from .sources import DTM
    a = dtm.z.copy()
    X, Y = cell_centres(dtm)
    shapely.prepare(water)
    inw = shapely.contains_xy(water, X, Y) if not water.is_empty else np.zeros(a.shape, bool)
    inp = np.zeros(a.shape, bool)
    if piers is not None and not piers.is_empty:
        shapely.prepare(piers)
        inp = shapely.contains_xy(piers, X, Y) & ~inw
    band = band_mask(water, inw, X, Y, band_m) & ~inp
    st = {"water_cells_excluded": int((inw & np.isfinite(a)).sum()), "pier_cells": int(inp.sum()),
          "band_cells": int(band.sum()), "band_mm": int(round(band_m * 1000))}
    a[inw] = np.nan                                                          # W
    a[inp] = np.nan
    a[band] = np.nan
    if obs is not None:
        if obs.get("grid") != grid_record(dtm):
            raise AdapterError("shore_obs grid differs from the region DEM grid")
        acc = {p["key"] for p in obs["piers"] if p.get("accepted")}
        dc = np.array([c for p in obs["piers"] if p["key"] in acc for c in p["cells"]], np.int64).reshape(-1, 4)
        if len(dc):
            r, c, z = dc[:, 1], dc[:, 0], dc[:, 2] / 1000.0
            m = inp[r, c]
            a[r[m], c[m]] = z[m]                                             # P
            st["pier_cells_measured"] = int(m.sum())
            st["pier_cells_filled"] = int((dc[m, 3] == 1).sum())
            st["pier_cells_median"] = int((dc[m, 3] == 2).sum())
        bc = np.array(obs["band"]["cells"], np.int64).reshape(-1, 4)
        if len(bc):
            r, c, z = bc[:, 1], bc[:, 0], bc[:, 2] / 1000.0
            m = band[r, c]
            a[r[m], c[m]] = z[m]                                             # Q
            st["band_cells_measured"] = int(m.sum())
            ch = m & np.isfinite(dtm.z[r, c])
            if ch.any():
                d = z[ch] - dtm.z[r[ch], c[ch]]
                st["band_minus_dem_mm"] = {"p10": int(round(np.percentile(d, 10) * 1000)),
                                           "p50": int(round(np.percentile(d, 50) * 1000)),
                                           "p90": int(round(np.percentile(d, 90) * 1000))}
    st["cells_excluded"] = int(np.isnan(a).sum() - np.isnan(dtm.z).sum())
    return DTM(a, dtm.x0, dtm.y1, dtm.res, dtm.nodata_share_permille), st


# ---- compiler hook (scene_osm.OsmSceneBuilder.build_ground) ------------------------------------------------------------
def apply(b):
    """Rebuild b.field from the corrected array (S1-S4); subtract accepted piers from b.sea (S3). Keeps the uncorrected
    field as b._shore_field0 for the provenance rule (S6)."""
    from .terrain import build_field, finish_field
    P = b.P
    if b.region.get("profile") not in PROFILES or P.get("terrain_mode", "grid") != "grid":
        raise AdapterError("shore_surface: only the generic profile with terrain_mode grid is supported")
    obs = load_obs(b.inputs["shore_obs"]) if "shore_obs" in b.inputs else None
    if obs is not None and obs.get("region") != b.region["name"]:
        raise AdapterError(f"shore_obs was measured for region {obs.get('region')!r}, not {b.region['name']!r}")
    piers = osm_piers(b.inputs["osm"].path, b.bbox, b.epsg)
    by_key = {k: (g, tg, rule) for k, g, tg, rule in piers}
    acc_keys = sorted(p["key"] for p in obs["piers"] if p.get("accepted")) if obs is not None else []
    for k in acc_keys:
        if k not in by_key or by_key[k][0] is None:
            raise AdapterError(f"shore_obs accepts pier {k}, which the region's OSM input has no polygon for (stale)")
    pu = shapely.union_all([by_key[k][0] for k in acc_keys]) if acc_keys else shapely.Polygon()
    if not pu.is_empty:
        b.sea = shapely.difference(b.sea, pu)
        b.water_union = b.sea
        shapely.prepare(b.water_union)
    b._shore_piers = pu
    water = water_geometry(b.sea, [w.geom for w in b.osm["water"]], pu)
    dtm2, st = corrected_dtm(b.dtm, water, pu, obs, param(P, "shore_band_mm") / 1000.0)
    b._shore_field0 = b.field
    b.field = finish_field(build_field(dtm2, b.bbox, P["drape_cell_mm"] / 1000.0, None, 1), getattr(b, "sculpt_ops", None))   # TERRAIN-1
    dz = b.field.z - b._shore_field0.z
    rules = {}
    for _, _, _, rule in piers:
        rules[rule] = rules.get(rule, 0) + 1
    st.update(version=SHORE_SURFACE_VERSION, piers_osm=rules, piers_accepted=acc_keys,
              piers_rejected={p["key"]: p.get("reason", "") for p in (obs or {}).get("piers", []) if not p.get("accepted")},
              field_nodes_changed=int((np.abs(dz) > 0.0005).sum()),
              field_dz_mm={"min": int(round(float(dz.min()) * 1000)), "max": int(round(float(dz.max()) * 1000))},
              field_inferred_nodes=int(b.field.inferred.sum()))
    b.report["shore_surface"] = st
    b.report["ground"]["field_inferred_nodes"] = int(b.field.inferred.sum())


def field_dz(b, v) -> float:
    """Largest |corrected - uncorrected field| at the plan positions of v (S6); 0 when the rule is off."""
    f0 = getattr(b, "_shore_field0", None)
    if f0 is None or not len(v):
        return 0.0
    v = np.asarray(v, np.float64)
    return float(np.abs(b.field.sample(v[:, 0], v[:, 1]) - f0.sample(v[:, 0], v[:, 1])).max())
