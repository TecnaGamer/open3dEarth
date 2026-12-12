#!/usr/bin/env python3
"""CV-9: measure roof colour facts for the RELEASED buildings (o3e-roof-colour-facts@1; reader: compiler/adapters/beamng/roof_colour.py).

Method = tools/colour_facts.py (CV-8, pre-registered): median of clean aerial cells inside the footprint inset 1 m, footprints
of at least 25 m2 that the image fully covers, at least 6 m2 of clean cells. Differences from CV-8, both required by the CV-9
review: (1) the footprint is the RELEASED footprint (integer-mm up-facing triangles of the compiled mesh), and its sha256 is
stored per building so the reader can refuse a colour measured on a different footprint; (2) NO privacy mask takes part: every
eligible building is measured, so the file does not encode where the private zone is. The file therefore holds colour numbers
for the private zone too: it stays in the data root (this tool refuses an output path inside the repository) and the owner's
denylist is applied only when the build consumes it. No pixel leaves this tool.

  roof_colour_measure.py --release R --source md --out <data>/derived/.../roof_colour_facts.json
Run with the project python (numpy, PIL, shapely): <data>/envs/py/bin/python -I -B.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters"), str(HERE)]

import shapely  # noqa: E402

import colour_facts as CF  # noqa: E402
from beamng import roof_colour as RC  # noqa: E402


def measure(rel, raster, src):
    """-> (document, stats). No mask, denylist or exclusion parameter exists by design. src: a CF.SOURCES entry."""
    out, eligible, n_col = {}, 0, 0
    geo = RC.building_geometry(rel)
    for f in sorted(rel.features()["features"], key=lambda f: f["feature_id"]):
        if f["class"] != "building":
            continue
        tris = geo[f["feature_id"]][1]
        rec = {"external_keys": [list(e) for e in f["external_keys"]], "observations": list(f["observations"]),
               "footprint_sha256": RC.footprint_digest(tris)}
        pg = RC.footprint_polygon(tris) if len(tris) else None
        if pg is not None and not pg.is_empty and pg.area >= CF.P["roof_min_building_m2"] and raster.covers(pg):
            eligible += 1
            r = CF.sample(raster, shapely.buffer(pg, -CF.P["roof_inset_m"]), "roof")
            if r:
                rec["colour"] = CF.quant(r[0]) + [int(round(r[1]))]
                n_col += 1
        out[f["feature_id"]] = rec
    doc = {"kind": RC.KIND, "frame": rel.frame_digest, "quant_step": RC.STEP,
           "source": {"id": raster.name, "date": src["date"], "licence": src["licence"], "acknowledgement": src["acknowledgement"],
                      "method_sha256": hashlib.sha256((HERE / "colour_facts.py").read_bytes()).hexdigest(),
                      "note": "tools/roof_colour_measure.py on the released footprints, tools/colour_facts.py sample(); "
                              + RC.OVERRIDE_TEXT},
           "buildings": out}
    return doc, {"buildings": len(out), "eligible": eligible, "with_colour": n_col}


def main(argv=None):
    from beamng.release import Release
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--source", required=True, choices=["md", "naip"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    RC.refuse_inside_repo(Path(a.out).parent, "the output directory")      # early: before the image is read
    rel = Release(a.release)
    src = CF.SOURCES[a.source]
    doc, st = measure(rel, src["load"](), src)
    data = RC.canonical(doc)
    sha = hashlib.sha256(data).hexdigest()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    RC.write_new(a.out, data)
    try:
        RC.write_new(str(a.out) + ".sha256", f"{sha}  {Path(a.out).name}\n".encode())
    except RC.RoofColourError:
        Path(a.out).unlink()                       # no facts file without its sidecar
        raise
    print(a.out, sha)          # no counts on purpose: a total here minus the build's applied count would give the denied count

if __name__ == "__main__":
    main()
