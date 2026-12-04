"""M3-B3 spike metric of delivered roofs (offline planner output, RD plan metres + NAP heights).

Per building, over its up-facing roof triangles (n_z > sin 1 deg):
  * dev: |mesh z - Z*| at each triangle centroid inside the union of the 3D BAG faces, where Z* is the physical ramp target computed from the 3D BAG
    evidence alone (independent of the mesher's internals): the smallest SLOPE_MAX-Lipschitz function above the
    evidence surface (each 3D BAG roof face's plane inside its polygon, segment cones of its boundary outside it).
    A triangle with dev > 1 m is a SPIKE triangle (raised fin / flood above the ramp, or a cut below the evidence).
  * steep sliver: min plan angle < 10 deg and gradient > tan 60 deg (the gate's S class), area-weighted.
  * over-steep: gradient > 1.05 x SLOPE_MAX.
  SPIKY ROOF (fixed before measuring): spike area >= 2 m2 or steep-sliver area >= 1 m2.
Construction raises (ground / owner-pair rules) are not evidence and count as deviation in both releases alike.

usage: python -I -B tools/eval/m3b3_spike.py <plan dump.pkl> <out_a.pkl> [<out_b.pkl>] --json <out.json>
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import shapely

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from compiler.real import buildings_detail as bd  # noqa: E402

SIN1 = 0.0174524
DEV_M = 1.0
SPIKE_AREA_M2 = 2.0
SLIVER_AREA_M2 = 1.0


def evidence_field(model, P):
    """Z* at plan points P (m) from a 3D BAG RoofModel; NaN when the model has no faces."""
    out = np.full(len(P), -np.inf)
    pts = shapely.points(P)
    for f in model.faces:
        a, b, c = f.plane
        inside = shapely.contains_xy(f.poly, P[:, 0], P[:, 1])
        z = a * P[:, 0] + b * P[:, 1] + c
        if model.clamp is not None:
            z = np.clip(z, model.clamp[0], model.clamp[1])
        out = np.where(inside, np.maximum(out, z), out)
        for ring in [f.poly.exterior, *f.poly.interiors] if f.poly.geom_type == "Polygon" else \
                [r for g in f.poly.geoms for r in [g.exterior, *g.interiors]]:
            C = np.asarray(ring.coords)[:, :2]
            A, B = C[:-1], C[1:]
            zA, zB = a * A[:, 0] + b * A[:, 1] + c, a * B[:, 0] + b * B[:, 1] + c
            if model.clamp is not None:
                zA, zB = np.clip(zA, *model.clamp), np.clip(zB, *model.clamp)
            for k in range(len(A)):
                v = bd.seg_cone(P, np.repeat(A[k:k + 1], len(P), 0), np.repeat(B[k:k + 1], len(P), 0),
                                np.full(len(P), zA[k]), np.full(len(P), zB[k]))
                out = np.maximum(out, v)
    del pts
    return out


def tri_metrics(V, T, model):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    nn = np.linalg.norm(n, axis=1)
    up = n[:, 2] > SIN1 * nn
    a, b, c, n = a[up], b[up], c[up], n[up]
    area = 0.5 * n[:, 2]
    grad = np.hypot(n[:, 0], n[:, 1]) / n[:, 2]
    e = [np.hypot(*(q - p)[:, :2].T) for p, q in ((a, b), (b, c), (c, a))]
    E = np.stack(e, 1)
    # min plan angle from the law of sines: sin(theta_min) = 2 area / (product of the two longer edges)
    Es = np.sort(E, 1)
    smin = np.clip(2 * area / np.maximum(Es[:, 1] * Es[:, 2], 1e-18), 0, 1)
    theta = np.degrees(np.arcsin(smin))
    sliver = (theta < 10.0) & (grad > np.sqrt(3.0))
    over = grad > 1.05 * bd.SLOPE_MAX
    res = {"roof_tris": int(up.sum()), "roof_area_m2": float(area.sum()),
           "steep_sliver_n": int(sliver.sum()), "steep_sliver_m2": float(area[sliver].sum()),
           "over_steep_n": int(over.sum()), "over_steep_m2": float(area[over].sum()),
           "max_grad": float(grad.max()) if len(grad) else 0.0}
    if model is not None and model.source == "3dbag_lod22":
        cen = (a + b + c) / 3.0
        zs = evidence_field(model, cen[:, :2])
        dev = np.abs(cen[:, 2] - zs)
        # only where evidence exists: centroids inside the union of the 3D BAG roof faces (the mesher extends the
        # nearest face over uncovered footprint parts, a documented construction that is not judged here)
        cov = shapely.contains_xy(shapely.union_all([f.poly for f in model.faces]), cen[:, 0], cen[:, 1])
        dev = np.where(cov, dev, 0.0)
        sp = dev > DEV_M
        res.update(spike_n=int(sp.sum()), spike_m2=float(area[sp].sum()),
                   dev_area_mean_m=float((dev * area).sum() / max(area.sum(), 1e-12)))
    res["spiky"] = bool(res.get("spike_m2", 0.0) >= SPIKE_AREA_M2 or res["steep_sliver_m2"] >= SLIVER_AREA_M2)
    return res


def run(dump, outp):
    pieces, pl, *_r, st = pickle.load(open(dump, "rb"))
    bag = {p.rec.key: p.rec.props.get("bag_pnd", "") for p in pieces if p.inp == "bgt_pand"}
    models = bd.load_3dbag_lod22(st["bag"])
    O = pickle.load(open(outp, "rb"))
    per = {}
    for key, (V, T, stats, lod22, why) in sorted(O["meshes"].items()):
        m = models.get(bag.get(key, ""))
        r = tri_metrics(V, T, m if lod22 else None)
        r["lod22"] = bool(lod22)
        r["why"] = why
        per[key] = r
    return per


def summary(per):
    L = [r for r in per.values() if r["lod22"]]
    return {"buildings": len(per), "lod22": len(L), "roof_tris_all": sum(r["roof_tris"] for r in per.values()),
            "spiky_lod22": sum(r["spiky"] for r in L),
            "spike_m2_lod22": round(sum(r.get("spike_m2", 0) for r in L), 1),
            "spike_tris_lod22": sum(r.get("spike_n", 0) for r in L),
            "steep_sliver_m2_lod22": round(sum(r["steep_sliver_m2"] for r in L), 2),
            "steep_sliver_n_lod22": sum(r["steep_sliver_n"] for r in L),
            "steep_sliver_area_share_lod22": sum(r["steep_sliver_m2"] for r in L) / max(sum(r["roof_area_m2"] for r in L), 1e-9),
            "over_steep_n_lod22": sum(r["over_steep_n"] for r in L),
            "max_grad_p99_lod22": float(np.percentile([r["max_grad"] for r in L], 99)) if L else 0.0}


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    js = None
    if "--json" in a:
        k = a.index("--json")
        js = a[k + 1]
        del a[k:k + 2]
    dump, outs = a[0], a[1:]
    res = {}
    for o in outs:
        per = run(dump, o)
        res[o] = {"summary": summary(per), "per_building": per}
        print(o, json.dumps(res[o]["summary"]))
    if js:
        Path(js).write_text(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
