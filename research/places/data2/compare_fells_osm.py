"""DATA-3: does the merged city OSM file give the generator the same OSM features on the Fells window as the Fells region
OSM file? Path A: the Fells file (raw/osm_fellspoint_north_2026-12-08, PLACE-3) -> load_osm(Fells bbox). Path B: the city file
-> chunks.osm_precrop (one chunk = the Fells box, margin = city osm_margin_m) -> load_osm(Fells bbox), i.e. the city build's
own per-chunk path. Path C (optional, --direct): load_osm on the whole city file with the Fells bbox (checks the precrop is
lossless). Compared per category: element keys, tags, geometry (symmetric-difference area / length, Hausdorff).
Run: python -I compare_fells_osm.py <city_osm.json> <fells_overpass.json> <scratch_dir> [--direct]"""
import json
import resource
import sys
import time
import types
from pathlib import Path

REPO = Path("/home/tecnagamer/Documents/open3dearth")
sys.path.insert(0, str(REPO))

import shapely  # noqa: E402

from compiler.real.sources_no import load_osm  # noqa: E402
from compiler.web import chunks as C  # noqa: E402
from compiler.web import city as CT  # noqa: E402

FELLS_BOX_MM = [362330000, 4349100000, 362830000, 4349850000]
EPSG = 6347


def load(path):
    return load_osm(types.SimpleNamespace(path=Path(path), name=Path(path).name), [v / 1000 for v in FELLS_BOX_MM], EPSG)


def diff(a, b):
    res = {}
    for cat in a:
        da = {r.key: r for r in a[cat]}
        db = {r.key: r for r in b[cat]}
        only_a, only_b = sorted(set(da) - set(db)), sorted(set(db) - set(da))
        both = sorted(set(da) & set(db))
        tag_diff = [k for k in both if da[k].tags != db[k].tags]
        geom_diff = []
        for k in both:
            ga, gb = da[k].geom, db[k].geom
            if ga.equals_exact(gb, 1e-6):
                continue
            sd = shapely.symmetric_difference(ga, gb)
            geom_diff.append({"key": k, "hausdorff_m": round(shapely.hausdorff_distance(ga, gb), 3),
                              "symdiff_area_m2": round(sd.area, 3), "symdiff_len_m": round(sd.length, 3)})
        res[cat] = {"a": len(da), "b": len(db), "only_a": only_a[:30], "n_only_a": len(only_a), "only_b": only_b[:30],
                    "n_only_b": len(only_b), "tags_differ": tag_diff[:30], "n_tags_differ": len(tag_diff),
                    "geom_differ": geom_diff[:30], "n_geom_differ": len(geom_diff),
                    "tag_changes": {k: {t: [da[k].tags.get(t), db[k].tags.get(t)] for t in set(da[k].tags) | set(db[k].tags)
                                        if da[k].tags.get(t) != db[k].tags.get(t)} for k in tag_diff[:15]}}
    return res


def main(city, fells, scratch, *flags):
    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    cfg = CT.load_config()
    t0 = time.time()
    fa, _ = load(fells)
    # the city path: precrop of the whole city file to the one chunk (box = Fells box), then load_osm on the cut document
    root = Path(city).parent
    region = {"crs_epsg": EPSG, "bbox_mm": cfg["frame_box_mm"], "inputs": {"osm": {"path": Path(city).name, "kind": "osm"}}}
    chunk = {"name": "fells_window", "box_mm": FELLS_BOX_MM}
    cut = C.osm_precrop(region, [chunk], root, scratch / "precrop", float(cfg["osm_margin_m"]))
    doc = C.load_osm_doc(cut["fells_window"])
    p = scratch / "fells_window_from_city.json"
    p.write_text(json.dumps(doc))
    fb, _ = load(p)
    out = {"task": "DATA-3", "fells_file": str(fells), "city_file": str(city), "box_mm": FELLS_BOX_MM,
           "precrop_margin_m": cfg["osm_margin_m"], "precrop_elements": len(doc["elements"]),
           "A_fells_vs_B_city_precrop": diff(fa, fb)}
    del doc
    if "--direct" in flags:
        fc, _ = load(city)
        out["B_precrop_vs_C_city_direct"] = diff(fb, fc)
    out["seconds"] = round(time.time() - t0, 1)
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    (scratch / "compare_fells_osm.json").write_text(json.dumps(out, indent=1))
    for k in ("A_fells_vs_B_city_precrop", "B_precrop_vs_C_city_direct"):
        if k in out:
            print(k)
            for cat, v in out[k].items():
                print(" ", cat, {x: v[x] for x in ("a", "b", "n_only_a", "n_only_b", "n_tags_differ", "n_geom_differ")})
    print("peak_rss_mb", out["peak_rss_mb"], "seconds", out["seconds"])


if __name__ == "__main__":
    main(*sys.argv[1:])
