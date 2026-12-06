"""RUST-3: candidate-generation (box sweep) benchmark + equality on a real release: Python `_box_pairs` (STRtree) vs the
native sweep (`o3e_box_pairs`) on the IDENTICAL boxes the gate builds (flat 2-D boxes, mixed 3-D boxes padded by T).
Separately reports: correctness (set+order equality), wall, process CPU (user, sys), peak RSS (ru_maxrss), FFI bytes.
One measurement per process. usage: python -I -B tools/native/rust3_bench.py --release <dir> [--reps 2] [--out f.json]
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


def timed(fn):
    t0, r0, w0 = time.perf_counter(), os.times(), None
    out = fn()
    r1 = os.times()
    return out, {"wall": time.perf_counter() - t0, "user": r1.user - r0.user, "sys": r1.system - r0.system}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--out")
    a = ap.parse_args()
    lib, why = NB.load_library()
    assert lib, why
    claims, _, frame = G.load(Path(a.release))
    claims = sorted(claims, key=lambda c: c.owner)
    origin = np.asarray(frame.origin_q, np.int64)
    M = OX.frame_matrix(frame)
    T = np.concatenate([OX._to_v(c, origin, M) for c in claims])
    owner = np.concatenate([np.full(len(c.triangles), k, np.int64) for k, c in enumerate(claims)])
    pol, st = OX.DEFAULT_POLICY, {}
    flat = OX._filtered(lambda ns, T: OX._expr_flat(ns, T, *pol.theta_f_cos2), len(T), T, stats=st, key="c")[0] >= 0
    fi = np.flatnonzero(flat)
    TF = T[fi]
    sets = {"flat2d": (TF[:, :, :2].min(1).astype(np.float64), TF[:, :, :2].max(1).astype(np.float64), owner[fi])}
    near = OX.mixed_phase_mask(T, flat, pol, st)
    TS = T[np.flatnonzero(near)]
    sets["mixed3d"] = (TS.min(1).astype(np.float64) - pol.t_v, TS.max(1).astype(np.float64) + pol.t_v,
                       owner[np.flatnonzero(near)])
    res = {"release": Path(a.release).parent.parent.name, "triangles": int(len(T)), "sets": {},
           "load_start": os.getloadavg()[0]}
    ok = True
    for name, (lo, hi, ow) in sets.items():
        py = [timed(lambda: OX._box_pairs(lo, hi, ow)) for _ in range(a.reps)]
        nat = [timed(lambda: lib.box_pairs(lo, hi, ow)) for _ in range(a.reps)]
        eq = bool(np.array_equal(py[0][0], nat[0][0]))
        ok &= eq
        res["sets"][name] = {"boxes": int(len(lo)), "pairs": int(len(py[0][0])), "equal_set_and_order": eq,
                             "python": [{k: round(v, 3) for k, v in t.items()} for _, t in py],
                             "native": [{k: round(v, 3) for k, v in t.items()} for _, t in nat],
                             "ffi_bytes_in": int(lo.nbytes + hi.nbytes + ow.nbytes),
                             "ffi_bytes_out": int(nat[0][0].nbytes)}
    res["rss_peak_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    res["load_end"] = os.getloadavg()[0]
    s = json.dumps(res, sort_keys=True)
    print(s)
    if a.out:
        Path(a.out).write_text(s + "\n")
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
