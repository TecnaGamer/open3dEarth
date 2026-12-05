"""RUST-2 kernel benchmark on a real release: stage-by-stage Python vs native on IDENTICAL inputs (flat pair classes,
steep route), plus the cost of the stages around them (V transform, candidate boxes, gather copies) to rank what a
native gate would still have to own. Single process; CPU time = process_time, RSS = ru_maxrss growth is NOT used here
(use rust2_gate.py for whole-gate RSS).

usage: python -I -B tools/native/rust2_bench.py --release <dir> [--threads 1] [--out file.json]
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compiler import native_bridge as NB, ownership_exact as OX  # noqa: E402
import rust2_gate as G  # noqa: E402


class Clock:
    def __init__(self):
        self.t = {}

    def run(self, name, fn):
        t0, c0 = time.perf_counter(), time.process_time()
        r = fn()
        w, c = time.perf_counter() - t0, time.process_time() - c0
        a = self.t.setdefault(name, [0.0, 0.0])
        a[0] += w
        a[1] += c
        return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args()
    lib, why = NB.load_library()
    assert lib, why
    ck = Clock()
    claims, crossings, frame = G.load(Path(a.release))
    claims = sorted(claims, key=lambda c: c.owner)
    origin = np.asarray(frame.origin_q, np.int64)
    M = OX.frame_matrix(frame)
    pol = OX.DEFAULT_POLICY
    tris, own = [], []
    for k, c in enumerate(claims):
        tris.append(ck.run("to_v", lambda c=c: OX._to_v(c, origin, M)))
        own.append(np.full(len(tris[-1]), k, np.int64))
    T = np.concatenate(tris)
    owner = np.concatenate(own)
    del tris
    st = {}
    num_f, den_f = pol.theta_f_cos2
    flat = ck.run("flat_mask(py filtered)", lambda: OX._filtered(lambda ns, T: OX._expr_flat(ns, T, num_f, den_f),
                                                                  len(T), T, stats=st, key="c")[0] >= 0)
    fi = np.flatnonzero(flat)
    TF = T[fi]
    lo2, hi2 = TF[:, :, :2].min(axis=1).astype(np.float64), TF[:, :, :2].max(axis=1).astype(np.float64)
    pairs = ck.run("box_pairs_flat(STRtree)", lambda: OX._box_pairs(lo2, hi2, owner[fi]))
    TFc, okF = ck.run("ccw_flat(py)", lambda: OX._ccw(TF, st, "c"))
    keep = okF[pairs[:, 0]] & okF[pairs[:, 1]]
    pr = pairs[keep]
    t_v = pol.t_v
    CH = OX._CHUNK
    # Python reference: gather + _classify, chunked exactly like validate
    py_cls = np.empty(len(pr), np.int8)
    for k0 in range(0, len(pr), CH):
        p = pr[k0:k0 + CH]
        A, B = ck.run("gather(py)", lambda: (TFc[p[:, 0]], TFc[p[:, 1]]))
        py_cls[k0:k0 + CH] = ck.run("classify(py)", lambda: OX._classify(A, B, t_v, st)[0])
    # native, same chunking with gather (what the cross-check does)
    nat = np.empty(len(pr), np.int8)
    tot = np.zeros(4, np.uint64)
    for k0 in range(0, len(pr), CH):
        p = pr[k0:k0 + CH]
        A, B = TFc[p[:, 0]], TFc[p[:, 1]]
        nat[k0:k0 + CH], s = ck.run("classify(native, gather, %dt)" % a.threads, lambda: lib.classify(A, B, t_v, a.threads))
        tot += s
    # native, one call over ALL pairs, no gather (indices into the CCW triangle array)
    nat2, s2 = ck.run("classify(native, indexed, one call, %dt)" % a.threads,
                      lambda: lib.classify_idx(np.ascontiguousarray(TFc, np.int64), np.ascontiguousarray(pr), t_v, a.threads))
    # steep stage
    near = ck.run("mixed_phase_mask(py)", lambda: OX.mixed_phase_mask(T, flat, pol, st))
    si = np.flatnonzero(near)
    TS = T[si]
    lo3, hi3 = TS.min(axis=1).astype(np.float64) - t_v, TS.max(axis=1).astype(np.float64) + t_v
    sp = ck.run("box_pairs_mixed(STRtree)", lambda: OX._box_pairs(lo3, hi3, owner[si]))
    sp = sp[~(flat[si[sp[:, 0]]] & flat[si[sp[:, 1]]])]
    num_a, den_a = pol.alpha_sin2
    ok_steep = True
    for k0 in range(0, len(sp), CH):
        p = sp[k0:k0 + CH]
        A0, B0 = TS[p[:, 0]], TS[p[:, 1]]
        g = ck.run("steep_route(py filtered)", lambda: OX._filtered(lambda ns, A, B: OX._expr_pair_steep(ns, A, B, num_a, den_a),
                                                                    len(p), A0, B0, stats=st, key="s"))
        par = (g[0] >= 0) & (g[1] != 0)
        axis_x = np.where(g[1] > 0, g[2] >= 0, g[3] >= 0)
        got, _ = ck.run("steep_route(native, %dt)" % a.threads, lambda: lib.steep(A0, B0, num_a, den_a, a.threads))
        ok_steep &= bool(np.array_equal(got, np.stack([par, g[1], axis_x], 1).astype(np.int8)))
    res = {"release": Path(a.release).parent.parent.name, "threads": a.threads, "triangles": int(len(T)),
           "flat_triangles": int(len(fi)), "flat_pairs": int(len(pr)), "steep_pairs": int(len(sp)),
           "classify_equal": bool(np.array_equal(py_cls, nat) and np.array_equal(py_cls, nat2)),
           "steep_equal": ok_steep, "class_counts": np.bincount(py_cls, minlength=4).tolist(),
           "native_stats_gather": dict(zip(("pairs", "overlapping", "height_exact", "steep_exact"), map(int, tot))),
           "stage_wall_cpu_s": {k: [round(v[0], 3), round(v[1], 3)] for k, v in ck.t.items()},
           "rss_peak_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "load_start": os.getloadavg()[0]}
    s = json.dumps(res, sort_keys=True)
    print(s)
    if a.out:
        Path(a.out).write_text(s + "\n")
    return 0 if res["classify_equal"] and ok_steep else 3


if __name__ == "__main__":
    raise SystemExit(main())
