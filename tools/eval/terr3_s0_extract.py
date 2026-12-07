"""TERR-3-S0: extract small deterministic fixtures from existing releases (read-only; no compile; no output change).

Run:  nice -n 19 $PY -I -B tools/eval/terr3_s0_extract.py --out compiler/tests/terr3/fixtures
Sources (LOCAL-MEASURED data, existing releases, untouched):
  REG-3 Bergen   out/reg3/ber/releases/a538dbd8...      (C1 cluster; K_B 'before')
  BRG-4 S2b      out/brg4s2b/ber/releases/88ce3587...   (K_B 'after')
Fixture = triangles of the validator's own Scene (compiler.validate.artifacts.load_scene) whose centroid is inside a plan
disc, with the per-feature class/level/attrs needed by compiler.validate.{continuity,closure}.  Trees, buildings and
street lights are dropped (not read by the checks used).  Coordinates are the release frame (validator local ENU).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from compiler.validate import artifacts as A      # noqa: E402

OUT = Path("/home/tecnagamer/open3dearth-data/out")
RELS = {"reg3": OUT / "reg3/ber/releases/a538dbd844310b8bb38dd601f3a430e38167bbd759b46442c6855a810368488c",
        "s2b": OUT / "brg4s2b/ber/releases/88ce3587b1cc5a9cb26c38605d7a4976f905fcc5504382545436404448492110"}
DROP = ("tree", "building", "streetlight")
C1 = (161.0, 261.0, 80.0)
KB_SITES = {"start": (-70.0, 190.0, 45.0), "connector": (-310.0, -255.0, 30.0), "far": (-288.0, -490.0, 45.0)}


def sel(sc, cx, cy, r, drivable_only):
    c = sc.P.mean(1)[:, :2]
    m = np.hypot(c[:, 0] - cx, c[:, 1] - cy) < r
    cls = sc.cls[sc.S]
    m &= ~np.isin(cls, DROP)
    if drivable_only:
        m &= np.isin(cls, ["road", "tunnel_road", "bridge_structure"])
    return np.flatnonzero(m)


def pack(sc, idx, prefix, d):
    T = sc.T[idx]
    used, inv = np.unique(T.ravel(), return_inverse=True)
    fs, finv = np.unique(sc.S[idx], return_inverse=True)
    d[prefix + "V"] = sc.V[used]
    d[prefix + "T"] = inv.reshape(-1, 3).astype(np.int32)
    d[prefix + "S"] = finv.astype(np.int32)
    meta = [{"fid": sc.fids[i], "cls": str(sc.cls[i]), "level": int(sc.level[i]), "attrs": sc.attrs[i]} for i in fs]
    d[prefix + "meta"] = np.frombuffer(json.dumps(meta, sort_keys=True).encode(), dtype=np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sc = A.load_scene(RELS["reg3"], {}, check_products=False)
    d = {}
    pack(sc, sel(sc, *C1, True), "c1_", d)
    np.savez_compressed(out / "c1_cluster.npz", **d)
    for rn in ("reg3", "s2b"):
        sc = A.load_scene(RELS[rn], {}, check_products=False)
        d = {}
        for sn, (x, y, r) in KB_SITES.items():
            pack(sc, sel(sc, x, y, r, False), f"{sn}_", d)
        np.savez_compressed(out / f"kb_{rn}.npz", **d)
    for p in sorted(out.glob("*.npz")):
        print(p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()[:16])


if __name__ == "__main__":
    main()
