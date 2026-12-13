"""EDIT-12: roof preview for the local editor. NOT a second roof generator: it calls the compile's own functions
(buildings_detail.osm_eave_ridge / osm_roof_model / mesh_block_ladder) on ONE building with the tags the ops merge would write
(merge.roof_tags), so a preview and a compile differ only by what the compile knows and the preview does not: neighbouring
buildings of the block (party-wall admissibility) and the sloped ground (the preview takes a flat ground at the wall base).
Pure function of its arguments (no I/O, no clock)."""
from __future__ import annotations

import numpy as np
import shapely

from ..real import buildings_detail as BD
from . import merge as M
from . import schema as S


def edit_tags(tags: dict, roof: dict | None, height_mm: int | None, levels: int | None) -> dict:
    """the OSM tags of a building after the ops merge (same rules as merge._simulate)"""
    t = dict(tags)
    if height_mm is not None:
        t["height"] = f"{height_mm / 1000.0:.3f}"
    elif levels is not None:
        t["building:levels"] = str(levels)
        t.pop("height", None)
    if roof is not None:
        new = M.roof_tags(roof)
        t.update(new)
        for k in [k for k in t if k.startswith("roof:") and k not in new]:
            del t[k]
    return t


def preview(feature: dict, roof: dict, height_mm: int | None, levels: int | None, params: dict) -> dict:
    """feature: an entry of api.list_features (building). -> {"status": "roof"|"flat"|"error", "reason", "eave_mm", "ridge_mm",
    "V": [[x_mm, y_mm, dz_mm above the wall base]], "T": [[i, j, k]]}"""
    problems = []
    S._check_roof(roof, problems, None)
    if problems:
        return {"status": "error", "reason": problems[0]["message"]}
    g = feature.get("geom")
    a = feature.get("attributes", {})
    if not g or "base_mm" not in a or "roof_mm" not in a:
        return {"status": "error", "reason": "the feature has no footprint or height record"}
    poly = shapely.Polygon([(x / 1000.0, y / 1000.0) for x, y in g["ring"]])
    if not poly.is_valid or poly.area <= 0:
        return {"status": "flat", "reason": "invalid_footprint"}
    base = a["base_mm"] / 1000.0
    tags = edit_tags(feature.get("tags", {}), roof, height_mm, levels)
    plan = {"roof": a["roof_mm"] / 1000.0, "rule": str(a.get("z_rule", ""))}
    eave, ridge, rule = BD.osm_eave_ridge(tags, base, poly, plan, params, True)
    model = BD.osm_roof_model(poly, tags, eave, ridge, True)
    if model is None:
        why = "shape_flat" if roof["shape"] == "flat" else ("rise_below_0.3m" if ridge - eave < 0.3 else "footprint_not_rectangular_enough")
        return {"status": "flat", "reason": why, "ridge_mm": int(round((ridge - base) * 1000))}
    item = BD.Item(feature["key"], poly, base, model, lambda x, y: np.full(np.shape(x), base))
    res, dem, rung, why = BD.mesh_block_ladder([item], [model], [plan["roof"]], ("blend", "blend_m3b"))
    if res is None or dem:
        return {"status": "flat", "reason": "shell_check_failed: " + (why or "demoted")[:120]}
    bm = res[0]
    V = np.column_stack([np.rint(bm.verts[:, 0] * 1000), np.rint(bm.verts[:, 1] * 1000), np.rint((bm.verts[:, 2] - base) * 1000)])
    return {"status": "roof", "rule": rule, "eave_mm": int(round((eave - base) * 1000)), "ridge_mm": int(round((ridge - base) * 1000)),
            "template": model.attrs.get("roof_template"), "V": V.astype(np.int64).tolist(), "T": bm.tris.astype(np.int64).tolist()}
