"""PC-1 Bergen: deck-height evidence for the NVDB Bru objects (NVDB centreline Z + vegnett height quality) cross-checked
against the Hoydedata DOM/DTM (1 m WCS rasters already in raw/). Writes
/home/tecnagamer/open3dearth-data/derived/pointcloud/bergen_slice1/nvdb_deck_evidence.json (+ .provenance.json).
Run: nice -n 19 <venv python> -I -B tools/eval/pc1_bergen.py"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from compiler.real import pointcloud as pc  # noqa: E402

DATA = Path("/home/tecnagamer/open3dearth-data")
RAW = {"bru": "raw/nvdb/bergen_slice1/vegobjekter_60_bru.json",
       "vegnett": "raw/nvdb/bergen_slice1/veglenkesekvenser_segmentert.json",
       "dom": "raw/hoydedata-dom/bergen_slice1/dom_1m.tif", "dtm": "raw/hoydedata-dtm/bergen_slice1/dtm_1m.tif"}


class R:
    def __init__(self, path):
        import rasterio
        with rasterio.open(path) as ds:
            if ds.crs.to_epsg() != 25833:
                raise SystemExit(f"{path}: CRS {ds.crs}")
            t = ds.transform
            self.z = ds.read(1).astype(np.float64)
            self.x0, self.y1, self.res = t.c, t.f, t.a
        self.z[(self.z < -100) | (self.z > 3000)] = np.nan


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


if __name__ == "__main__":
    bru = json.loads((DATA / RAW["bru"]).read_bytes())
    veg = json.loads((DATA / RAW["vegnett"]).read_bytes())
    ev = pc.nvdb_bridge_evidence(bru, veg, R(DATA / RAW["dom"]), R(DATA / RAW["dtm"]))
    out = DATA / "derived/pointcloud/bergen_slice1"
    out.mkdir(parents=True, exist_ok=True)
    doc = {"schema": "o3e.nvdb_deck_evidence", "schema_version": 1, "producer": pc.PC_VERSION,
           "code_digest": pc.code_digest(),
           "inputs": {k: {"path": v, "sha256": sha(DATA / v)} for k, v in sorted(RAW.items())},
           "vertical_datum": "NN2000 (NVDB srid 5973; DOM/DTM assumed NN2000, HYPOTHESIS per DATA-3)",
           "datum_transform": "pending: NN2000 -> ellipsoidal is owned by GEO-1 (compiler/real/geodesy.py); not applied",
           "point_cloud": ("NOT OBTAINED: hoydedata.no LaserInnsyn2 export needs an e-mail address (open projects) or a "
                           "Norge Digitalt (BAAT) login (restricted ones); both are registration/outward contact, not "
                           "authorized. LOCAL-MEASURED from the public app bundle strings, 2026-12-03."),
           "property_evidence": {"height": "OBSERVED: NVDB centreline Z (road geometry; quality per linked vegnett segment)",
                                 "cross_check": "OBSERVED: Hoydedata DOM 1 m (median within 1.5 m of the centreline)"},
           "bridges": ev}
    body = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    (out / "nvdb_deck_evidence.json").write_bytes(body)
    side = {"file": "nvdb_deck_evidence.json", "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
            "task": "PC-1", "licence_id": "NLOD-2.0 AND CC-BY-4.0",
            "attribution": "NVDB, Statens vegvesen (NLOD 2.0); Hoydedata, Kartverket (CC BY 4.0)", "inputs": doc["inputs"]}
    (out / "nvdb_deck_evidence.json.provenance.json").write_text(json.dumps(side, sort_keys=True, indent=1))
    for b in ev:
        print(b["nvdb_id"], (b["name"] or "")[:24], b["category"], "L", b["length_m"], "z", b["nvdb_z_range_mm"],
              "DOM-NVDB med", b["dom_minus_nvdb_median_mm"], "sd", b["dom_minus_nvdb_robust_sd_mm"], "p10/90",
              b["dom_minus_nvdb_p10_p90_mm"], "in0.5", b["share_within_0p5m_permille"], "NVDB-DTM max",
              b["nvdb_minus_dtm_max_mm"], "q", [(q["datafangstmetodeHoyde"], q["noyaktighetHoyde_cm"]) for q in b["segment_height_quality"]],
              "vert", b["vertical_properties_present"])
