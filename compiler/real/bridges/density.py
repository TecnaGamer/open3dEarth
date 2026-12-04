"""Point density on the deck and the claim gate (DESIGN_BRG2 I2 / section 5)."""
from __future__ import annotations

import numpy as np
import shapely

from .params import PARAMS

L1_ONLY, L1_DEFAULT, TYPE_CLAIM = "L1_ONLY", "L1_DEFAULT_HINT_ONLY", "COARSE_EXPOSED_TYPE_ALLOWED"


def measure(points_xy, polygon, cell_m=None):
    """Density of `points_xy` (n,2) inside `polygon` (shapely). Effective density = median over the cells whose centre
    lies inside the polygon of (points in cell / cell area); empty cells count. Deterministic (no randomness)."""
    cell = float(cell_m or PARAMS["density_cell_m"])
    P = np.asarray(points_xy, dtype=np.float64).reshape(-1, 2)
    area = float(polygon.area)
    inside = shapely.contains_xy(polygon, P[:, 0], P[:, 1]) if len(P) else np.zeros(0, bool)
    P = P[inside]
    x0, y0, x1, y1 = polygon.bounds
    nx, ny = max(1, int(np.ceil((x1 - x0) / cell))), max(1, int(np.ceil((y1 - y0) / cell)))
    cx = x0 + (np.arange(nx) + 0.5) * cell
    cy = y0 + (np.arange(ny) + 0.5) * cell
    CX, CY = np.meshgrid(cx, cy, indexing="ij")
    cin = shapely.contains_xy(polygon, CX.ravel(), CY.ravel()).reshape(nx, ny)
    cnt = np.zeros((nx, ny), np.int64)
    if len(P):
        i = np.clip(((P[:, 0] - x0) // cell).astype(np.int64), 0, nx - 1)
        j = np.clip(((P[:, 1] - y0) // cell).astype(np.int64), 0, ny - 1)
        np.add.at(cnt, (i, j), 1)
    per = cnt[cin] / (cell * cell)
    return {"n_points": int(len(P)), "area_m2": round(area, 3),
            "mean_pts_m2": round(len(P) / area, 3) if area > 0 else None,
            "cells": int(cin.sum()),
            "effective_pts_m2": round(float(np.median(per)), 3) if len(per) else None,
            "p10_cell_pts_m2": round(float(np.percentile(per, 10)), 3) if len(per) else None,
            "method": f"median_cell_{cell:g}m", "cell_m": cell}


def from_counts(n_points, area_m2, method="count_over_area"):
    """When only a count and an area are available (e.g. PC-1 deck_fits stats)."""
    d = round(n_points / area_m2, 3) if area_m2 and area_m2 > 0 else None
    return {"n_points": int(n_points), "area_m2": area_m2, "mean_pts_m2": d, "effective_pts_m2": d, "method": method}


def gate(density):
    """density: a measure()/from_counts() dict or None (no point cloud). -> {gate, effective_pts_m2, reason}."""
    if density is None or density.get("effective_pts_m2") is None:
        return {"gate": L1_ONLY, "effective_pts_m2": None, "reason": "no_point_cloud"}
    d = float(density["effective_pts_m2"])
    if d < PARAMS["density_l1_only_below"]:
        return {"gate": L1_ONLY, "effective_pts_m2": d, "reason": "density_below_%g" % PARAMS["density_l1_only_below"]}
    if d < PARAMS["density_type_claim_min"]:
        return {"gate": L1_DEFAULT, "effective_pts_m2": d,
                "reason": "density_%g_to_%g_hint_only" % (PARAMS["density_l1_only_below"], PARAMS["density_type_claim_min"])}
    return {"gate": TYPE_CLAIM, "effective_pts_m2": d, "reason": "density_at_least_%g" % PARAMS["density_type_claim_min"]}
