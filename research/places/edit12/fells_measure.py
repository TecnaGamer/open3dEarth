"""EDIT-12 Fells public-window measurement (heavy parts under the heavy lock, one compile at a time).
Usage: PY -B research/places/edit12/fells_measure.py <step>
  prep      : write the roof-mode window regions + ops layers under $D/edit12fells (no compile)
  report    : read the compiled releases and print JSON: counts by reason, shell checks, preview-vs-compile fidelity
Compile commands are printed by `prep` (run them with flock -w 3000 /tmp/o3e-heavy.lock nice -n 19)."""
import json
import os
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
D = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
W = D / "edit12fells"
SRC = D / "ui1fells" / "fellspoint_ui1_window.region.json"
SHAPES = {"gable": {"shape": "gable"}, "hip": {"shape": "hip"}, "pyramidal": {"shape": "pyramidal"}, "shed": {"shape": "shed"}}


def prep():
    from compiler.ops import api, cli
    W.mkdir(parents=True, exist_ok=True)
    base = json.loads(SRC.read_text())
    (W / "w0.region.json").write_text(json.dumps(base, sort_keys=True, indent=1))      # flag off (identity + timing baseline)
    r = json.loads(json.dumps(base))
    r["params"]["roof_shapes"] = "ops"
    (W / "w_ops.region.json").write_text(json.dumps(r, sort_keys=True, indent=1))
    rel = sorted((D / "ui1fells" / "out" / "releases").iterdir(), key=lambda p: p.stat().st_mtime)[-1]
    feats = api.list_features(rel, base, D)["features"]
    keys = sorted(f["key"] for f in feats if f["class"] == "building")
    for name, roof in SHAPES.items():
        lay = W / f"{name}.ops.jsonl"
        if lay.exists():
            lay.unlink()
        api.new_layer(lay, name, base["name"], "2026-12-13", ["tester"])
        A = {"author": "tester", "author_class": "owner", "confidence": "inferred", "intent": "enrich"}
        ops = [dict(A, id=f"r{i:04d}", op="building.set", target={"key": k}, set={"roof": roof}) for i, k in enumerate(keys)]
        api.append_ops(lay, ops, None, None, r)
        new, side, _ = cli.pin_region(r, lay, D)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        (W / f"w_{name}.region.json").write_text(json.dumps(new, sort_keys=True))
    print(json.dumps({"buildings": len(keys), "release_used_for_keys": rel.name}))


def _rel(out):
    from compiler.build import current_release
    return current_release(Path(out))


def _load(rel):
    from compiler import product_formats as pf
    from compiler.real import roof_check as RC
    recs = pf.read_features_arrow((rel / "features.arrow").read_bytes())["features"]
    M = {k: {"V": v, "T": t} for k, (v, t) in RC.collision_meshes(rel).items()}      # exact quanta, not the float32 GLB
    return {r["external_keys"][0][1]: (dict(r["attributes"]), M[r["feature_id"]]) for r in recs if r["class"] == "building"}


def shell_rel(a, m):
    """check_shell on a compiled GLB mesh. The GLB is a local ENU frame, region heights are projected: they differ by a smooth
    offset (earth curvature, <= ~1.5 cm over this window), so base/ridge/eave are shifted by the building's own offset"""
    from compiler.real import roof_check as RC
    off = float(m["V"][:, 2].min()) - a["base_mm"] / 1000
    return RC.check_shell(m["V"], m["T"], a["base_mm"] / 1000 + off, a["roof_mm"] / 1000 + off,
                          a["roof_eave_mm"] / 1000 + off if a.get("roof_eave_mm") else None, tol=0.01)


def report():
    """one JSON object: per shape counts / reasons / shell checks / timing from <W>/<name>.log; fidelity on the gable and hip runs"""
    from compiler.ops import api, roof_preview
    from compiler.real import roof_check as RC
    base = json.loads((W / "w_ops.region.json").read_text())
    out = {}
    f0 = {f["key"]: f for f in api.list_features(_rel(W / "out_w0"), base, D)["features"] if f["class"] == "building"}
    for name in ["w0", "gable", "hip_x", "pyramidal", "shed"]:
        rel = _rel(W / f"out_{name}")
        B = _load(rel)
        rep = {"buildings": len(B), "roofed": 0, "flat": 0, "fallback": {}, "shell_fail": [], "shell_fail_kinds": {}, "tri_mean": 0, "needle_lt_1e-6_m2": 0}
        tris = []
        for k, (a, m) in sorted(B.items()):
            tris.append(len(m["T"]))
            if a.get("roof_template"):
                rep["roofed"] += 1
                r = shell_rel(a, m)
                cr = np.cross(m["V"][m["T"][:, 1]] - m["V"][m["T"][:, 0]], m["V"][m["T"][:, 2]] - m["V"][m["T"][:, 0]])
                rep["needle_lt_1e-6_m2"] += int((np.linalg.norm(cr, axis=1) / 2 < 1e-6).any())
                if not r["ok"]:
                    rep["shell_fail"].append([k, r["problems"][:3]])
                    for q in r["problems"]:
                        kk = q.split(":")[0].split(" z")[0]
                        rep["shell_fail_kinds"][kk] = rep["shell_fail_kinds"].get(kk, 0) + 1
            else:
                rep["flat"] += 1
                fb = a.get("roof_fallback", "no_roof_requested" if name == "w0" else "other_flat_or_demoted")
                rep["fallback"][fb] = rep["fallback"].get(fb, 0) + 1
        rep["tri_mean"] = round(float(np.mean(tris)), 1)
        lg = W / f"{name}.log"
        if lg.exists():
            for ln in lg.read_text().splitlines():
                if ln.startswith("{") and '"wall_s"' in ln:
                    rep["wall_s"] = json.loads(ln)["wall_s"]
        out[name] = rep
        if name != "w0":
            fid = []
            for k, (a, m) in sorted(B.items()):
                if not a.get("roof_template"):
                    continue
                p = roof_preview.preview(f0[k], SHAPES[name.replace("_x", "")], None, None, base["params"])
                row = {"key": k, "preview": p["status"]}
                if p["status"] == "roof":
                    V, T = np.array(p["V"], float) / 1000, np.array(p["T"])
                    rp = RC.check_shell(V, T, 0.0, p["ridge_mm"] / 1000, p["eave_mm"] / 1000)
                    rc = shell_rel(a, m)
                    row.update(d_eave_mm=p["eave_mm"] - (a["roof_eave_mm"] - a["base_mm"]), d_ridge_mm=p["ridge_mm"] - (a["roof_mm"] - a["base_mm"]),
                               vol_rel=round(abs(rp["volume"] - rc["volume"]) / max(rc["volume"], 1e-9), 5), shell_preview_ok=rp["ok"])
                fid.append(row)
            ok = [r for r in fid if r["preview"] == "roof"]
            out[name]["fidelity"] = {"n": len(fid), "preview_roof": len(ok), "max_abs_d_eave_mm": max([abs(r["d_eave_mm"]) for r in ok], default=None),
                                     "max_abs_d_ridge_mm": max([abs(r["d_ridge_mm"]) for r in ok], default=None),
                                     "max_vol_rel": max([r["vol_rel"] for r in ok], default=None),
                                     "preview_flat_but_compile_roofed": [r["key"] for r in fid if r["preview"] != "roof"][:10],
                                     "rows_first20": fid[:20]}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    {"prep": prep, "report": report}[sys.argv[1]]()
