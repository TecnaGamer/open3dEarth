"""DATA-2: building density of Baltimore City from the merged OSM extract, in the `plan` density-file format, and the check of
the DATA-1 area-equivalent proxy (acceptance recorded by DATA-1: accept the proxy if the OSM rho on the dense superblocks is
within +-30%, else use the OSM density directly).
A building is what the generator loads as one (compiler/real/sources_no.load_osm): a closed way tagged building (>= 4 points)
or a building multipolygon relation; building NODES are not buildings to the generator and are not counted. Position = the
footprint centroid (relation: centroid of its outer member points). Same rule as the DATA-1 Fells reference count (1,144).
Run: python -I density_osm.py <city_osm.json> <proxy_density.json> <out_dir>   (OSM is untrusted data: parsed as JSON only)"""
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path("/home/tecnagamer/Documents/open3dearth")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "research/places/data1"))

import numpy as np  # noqa: E402
import shapely  # noqa: E402

import analyze_stage1 as AS  # noqa: E402
from compiler.web import chunks as C  # noqa: E402
from compiler.web import city as CT  # noqa: E402

TOL = 0.30


def main(osm, proxy, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = CT.load_config()
    A, b = C.utm_affine(CT.frame_region(cfg), tol=0.5)
    ref = float(cfg["density_reference_buildings_per_km2"])
    S = float(cfg["superblock_m"])
    doc = json.loads(Path(osm).read_bytes())
    pts, kinds, skipped = [], Counter(), Counter()
    tags_c = Counter()
    for e in doc["elements"]:
        t = e.get("tags") or {}
        if "building" not in t:
            continue
        if e["type"] == "way":
            g = e.get("geometry") or []
            p = np.array([[q["lon"], q["lat"]] for q in g], float) if g else np.zeros((0, 2))
            if len(p) < 4 or not np.allclose(p[0], p[-1]):
                skipped["way_unclosed_or_short"] += 1
                continue
            poly = shapely.Polygon(p)
            pts.append(list(poly.centroid.coords[0]) if poly.is_valid and poly.area > 0 else p[:-1].mean(axis=0).tolist())
            kinds["way"] += 1
        elif e["type"] == "relation" and t.get("type") == "multipolygon":
            q = [[g["lon"], g["lat"]] for m in e.get("members") or [] if m.get("role") == "outer"
                 for g in (m.get("geometry") or [])]
            if not q:
                skipped["relation_no_outer_geometry"] += 1
                continue
            pts.append(np.mean(np.array(q), axis=0).tolist())
            kinds["relation"] += 1
        else:
            skipped[f"{e['type']}_not_a_generator_building"] += 1
            continue
        for k in ("height", "building:levels", "start_date", "roof:shape", "roof:levels"):
            if k in t:
                tags_c[k] += 1
    pts = np.array(pts)
    loc, utm = AS.to_local(pts, A, b)
    dens = AS.counts_file(loc)
    dens["note"] = ("DATA-2 LOCAL-MEASURED: OSM buildings (closed ways + multipolygon relations, the generator's building "
                    "set) per 128 m region-local cell, centroid cell; source downloads/city-stage1/osm/city_osm.json")
    (out / "density_osm.json").write_text(json.dumps(dens))
    fells = int(AS.in_box(utm, AS.FELLS_BOX_MM).sum())
    in_frame = int(AS.in_box(utm, cfg["frame_box_mm"]).sum())
    g_osm = CT.DensityGrid(dens["cell_m"], {tuple(k): v for k, v in dens["counts"]}, ref)
    g_px = CT.DensityGrid.from_file(proxy, ref)
    # per superblock, the frame's superblocks
    fb = np.asarray(cfg["frame_box_mm"], float) / 1000
    corners = np.array([[fb[0], fb[1]], [fb[2], fb[3]]]) @ A.T + b
    sbs = []
    for sy in range(int(np.floor(corners[0, 1] / S)), int(np.floor(corners[1, 1] / S)) + 1):
        for sx in range(int(np.floor(corners[0, 0] / S)), int(np.floor(corners[1, 0] / S)) + 1):
            box = (sx * S, sy * S, (sx + 1) * S, (sy + 1) * S)
            ro, rp = g_osm(*box), g_px(*box)
            sbs.append({"superblock": [sx, sy], "rho_osm": round(ro, 3), "rho_proxy": round(rp, 3),
                        "ratio_osm_over_proxy": round(ro / rp, 3) if rp > 0 else None,
                        "core_m_osm": CT.core_size(cfg, ro), "core_m_proxy": CT.core_size(cfg, rp)})
    dense = [s for s in sbs if s["rho_proxy"] >= 0.25 or s["rho_osm"] >= 0.25]
    very = [s for s in sbs if s["rho_proxy"] >= 0.6 or s["rho_osm"] >= 0.6]
    within = [s for s in dense if s["ratio_osm_over_proxy"] is not None and abs(s["ratio_osm_over_proxy"] - 1) <= TOL]
    # local peaks: 512 m boxes (the 512 m core's work box is 768 m) on a 128 m step
    peak = {}
    for w in (512, 768):
        best = (0.0, None)
        x0, y0 = corners[0]
        for yy in np.arange(np.floor(y0 / 128) * 128, corners[1, 1], 128.0):
            for xx in np.arange(np.floor(x0 / 128) * 128, corners[1, 0], 128.0):
                n = g_osm.box_count(xx, yy, xx + w, yy + w)
                if n > best[0]:
                    best = (n, [float(xx), float(yy)])
        peak[f"{w}m"] = {"buildings": round(best[0], 1), "rho": round(best[0] / (w * w / 1e6) / ref, 3), "at_local_xy": best[1]}
    res = {"task": "DATA-2", "label": "LOCAL-MEASURED", "osm": str(osm), "osm3s": doc.get("osm3s"),
           "buildings": int(len(pts)), "by_kind": dict(kinds), "skipped": dict(skipped), "building_tags": dict(tags_c),
           "in_frame": in_frame, "fells_region_count": fells,
           "fells_region_rho": round(fells / 0.375 / ref, 3),
           "fells_reference": "DATA-1 counted 1,144 in the held Fells file (2026-12-08); the 3,150/km2 reference",
           "superblocks": sbs,
           "dense_rule": "superblocks with proxy or OSM rho >= 0.25",
           "dense_count": len(dense), "dense_within_30pct": len(within),
           "very_dense": very,
           "proxy_accepted": bool(dense) and len(within) == len(dense),
           "acceptance": f"accept area_eq if OSM rho on every dense superblock is within +-{int(TOL * 100)}% (DATA-1)",
           "local_peaks_osm": peak,
           "totals": {"osm_buildings_in_frame": in_frame, "proxy_equivalent_total": round(g_px.total, 0)}}
    (out / "density_compare.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "superblocks"}, indent=1))
    for s in sorted(dense, key=lambda s: -max(s["rho_osm"], s["rho_proxy"])):
        print(s)


if __name__ == "__main__":
    main(*sys.argv[1:])
