"""PC-1: build the Rotterdam deck-height observation sidecar (adapter-as-data). Run from the repo root:
nice -n 19 <venv python> -I -B tools/eval/pc1_run_rotterdam.py
Writes /home/tecnagamer/open3dearth-data/derived/pointcloud/rotterdam_slice1/deck_fits.json (+ .provenance.json)."""
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from compiler.real import pointcloud as pc  # noqa: E402

DATA = Path("/home/tecnagamer/open3dearth-data")
TILES = [  # (laz, lasinfo min xy, lasinfo max xy, provenance sidecar); extents LOCAL-MEASURED from GeoTiles lasinfo
    (DATA / "cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ", (91980.0, 434980.0), (93019.999, 436269.999),
     DATA / "cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ.provenance.json"),
    (DATA / "cache/pc1/dl-ahn4t-37HN1_09/37HN1_09.LAZ", (92980.0, 434980.0), (94019.999, 436269.999),
     DATA / "cache/pc1/dl-ahn4t-37HN1_09/37HN1_09.LAZ.provenance.json"),
    (DATA / "cache/pc1/dl-ahn4t-37HN1_03/37HN1_03.LAZ", (91980.0, 436230.0), (93019.999, 437519.999),
     DATA / "cache/pc1/dl-ahn4t-37HN1_03/37HN1_03.LAZ.provenance.json"),
]

if __name__ == "__main__":
    t0 = time.time()
    out = DATA / "derived/pointcloud/rotterdam_slice1"
    doc, fits, pts = pc.build_rotterdam(REPO / "compiler/real/regions/rotterdam_slice1.json", DATA, TILES, out)
    print(json.dumps({"seconds": round(time.time() - t0, 1), "points": len(pts), "decks": len(fits),
                      "fitted": sum(f.status == "fitted" for f in fits)}))
    for f in fits:
        st = f.stats
        print(f.group_id, "L", f.level, f.status, f.axis_source[:40], "n", st.get("n_points_deck"),
              "rmse", st.get("rmse_inlier_mm"), "mad", st.get("mad_mm"), "obsLen", st.get("observed_length_m"),
              "/", st.get("polygon_length_m"), "z", st.get("observed_z_range_mm"),
              [(r["end"], r["class"], r["step_mm"]) for r in f.ramps])
