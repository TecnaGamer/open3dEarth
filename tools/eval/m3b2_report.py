"""M3-B2 release comparison: building detail coverage with per-building reasons, triangles, sizes and the
building-relevant validator subchecks of two releases (an independent read of the shipped features.arrow and the
compiler/validate JSON reports; nothing from the compiler's scene objects).

usage: python -I -B tools/eval/m3b2_report.py --base <release dir> --base-report <json> --new <release dir>
       --new-report <json> --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

CHECKS = {"geometry": None, "coverage": ["ground_holes"], "ground_contact": ["buildings_ground"],
          "source_fidelity": ["building_vs_source"], "wall_closure": ["step_edge_closure", "void_edges"]}


def buildings(rel: Path) -> dict:
    import pyarrow.ipc as ipc
    t = ipc.open_file(str(rel / "features.arrow")).read_all()
    cls = t.column("class").to_pylist()
    out = {}
    for i in [k for k, c in enumerate(cls) if c == "building"]:
        row = t.slice(i, 1).to_pylist()[0]
        attrs = {a["key"]: json.loads(a["value_json"]) for a in row["attributes"]}
        h = hashlib.sha256(np.asarray(row["positions"], np.int64).tobytes() +
                           np.asarray(row["triangles"], np.int64).tobytes()).hexdigest()[:16]
        out[row["feature_id"]] = {"tris": len(row["triangles"]) // (3 if np.ndim(row["triangles"]) == 1 else 1),
                                  "geom": h, "attrs": attrs}
    return out


def klass(a: dict) -> str:
    lod = str(a.get("lod", ""))
    if lod.startswith("LoD2.2") or lod.startswith("LoD2-like"):
        return "lod22" if lod.startswith("LoD2.2") else "template"
    if "demoted" in lod:
        return "flat_demoted"
    if "no 3D BAG" in lod:
        return "flat_no_match"
    if "detail_version" in a:
        return "flat_in_block"
    return "lod1_path"


def subchecks(rep: dict) -> dict:
    out = {}
    for c in rep.get("checks", []):
        want = CHECKS.get(c.get("check"), "skip")
        if want == "skip":
            continue
        for s in c.get("subchecks", []):
            if want is None or s.get("id") in want:
                out[f"{c.get('check')}.{s.get('id')}"] = {"status": s.get("status"), "measured": s.get("measured"),
                                                         "findings": [f.get("feature_id") or f.get("id") for f in
                                                                      s.get("findings", [])][:50]}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    for k in ("base", "base-report", "new", "new-report", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args(argv)
    res = {}
    for tag, rel, rp in (("base", a.base, a.base_report), ("new", a.new, a.new_report)):
        rel = Path(rel)
        rel = sorted((rel / "releases").iterdir())[-1] if (rel / "releases").is_dir() else rel
        b = buildings(rel)
        cnt, reasons = {}, {}
        for fid, d in b.items():
            k = klass(d["attrs"])
            cnt[k] = cnt.get(k, 0) + 1
            if k != "lod22":
                reasons[fid] = {"class": k, "lod": d["attrs"].get("lod"), "z_rule": d["attrs"].get("z_rule")}
        size = sum(p.stat().st_size for p in rel.iterdir() if p.is_file())
        res[tag] = {"release": str(rel), "buildings": len(b), "classes": cnt,
                    "building_tris": int(sum(d["tris"] for d in b.values())), "release_bytes": size,
                    "subchecks": subchecks(json.loads(Path(rp).read_text())), "non_lod22": reasons,
                    "_geom": {k: d["geom"] for k, d in b.items()}}
    gb, gn = res["base"].pop("_geom"), res["new"].pop("_geom")
    res["geometry_changed_buildings"] = sum(1 for k in gb if gn.get(k) != gb[k])
    res["status_changes"] = {k: [res["base"]["subchecks"].get(k, {}).get("status"), v["status"]]
                             for k, v in res["new"]["subchecks"].items()
                             if res["base"]["subchecks"].get(k, {}).get("status") != v["status"]}
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({k: res[k] for k in ("geometry_changed_buildings", "status_changes")}),
          {t: {k: res[t][k] for k in ("buildings", "classes", "building_tris", "release_bytes")} for t in ("base", "new")})


if __name__ == "__main__":
    main()
