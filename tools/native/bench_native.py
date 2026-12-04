"""RUST-1 throughput/RSS benchmark: native (Rust via ctypes) vs Python reference, same inputs, one op per subprocess.
LOCAL-MEASURED on a shared machine: report as indicative. Usage: PYTHONPATH=. python -B tools/native/bench_native.py
Each child prints JSON {op, impl, n, best_s, extra_peak_rss_mib}; RSS = ru_maxrss growth during the op (inputs excluded).
"""
from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import time

N_PTS = 1_000_000
OPS = ["quantize_ecef", "dequantize_ecef", "local_to_ecef_q", "ecef_q_to_local", "array_digest_1e6x3",
       "digest_obj_100k_records", "orient_1e6_tris", "classify_100k_pairs"]


def child(op: str, impl: str):
    import _common as H  # noqa: F401  (sys.path)
    import numpy as np

    from compiler import canon
    from compiler import coordinates as C
    from compiler import ownership_exact as OX
    import o3e_native as N
    rng = np.random.default_rng(1)
    fr = C.frame_from_geodetic(60.39, 5.32, 50.0)
    if op == "quantize_ecef":
        x = rng.uniform(-6.4e6, 6.4e6, size=(N_PTS, 3))
        f = (lambda: C.quantize_ecef(x)) if impl == "py" else (lambda: N.quantize_ecef(x))
    elif op == "dequantize_ecef":
        k = rng.integers(-2 ** 39, 2 ** 39, size=(N_PTS, 3))
        f = (lambda: C.dequantize_ecef(k)) if impl == "py" else (lambda: N.dequantize_ecef(k))
    elif op == "local_to_ecef_q":
        loc = rng.uniform(-8000, 8000, size=(N_PTS, 3))
        f = (lambda: fr.local_to_ecef_q(loc)) if impl == "py" else (lambda: N.local_to_ecef_q(fr, loc))
    elif op == "ecef_q_to_local":
        k = fr.local_to_ecef_q(rng.uniform(-8000, 8000, size=(N_PTS, 3)))
        f = (lambda: fr.ecef_q_to_local(k)) if impl == "py" else (lambda: N.ecef_q_to_local(fr, k))
    elif op == "array_digest_1e6x3":
        k = rng.integers(-2 ** 39, 2 ** 39, size=(N_PTS, 3))
        f = (lambda: canon.array_digest(k)) if impl == "py" else (lambda: N.array_digest(k))
    elif op == "digest_obj_100k_records":
        recs = [{"type": "CREATE", "fid": f"f-o3e-default-{i:010d}", "serial": i, "aliases": [["src", f"k{i}"]],
                 "reuse_released": [], "reason": "auto: unmatched source key", "seq": i, "prev": "sha256:" + "0" * 64}
                for i in range(100_000)]
        if impl == "py":
            f = lambda: [canon.digest_obj(r) for r in recs]  # noqa: E731
        else:
            # the native contract takes bytes; serialization of Python objects is part of the cost and is included
            f = lambda: N.canonicalize_batch([json.dumps(r).encode() for r in recs])  # noqa: E731
    elif op == "orient_1e6_tris":
        T = rng.integers(-2 ** 40, 2 ** 40, size=(N_PTS, 3, 3))
        fn = lambda ns, T: [OX._orient(ns, T[:, 0], T[:, 1], T[:, 2])]  # noqa: E731
        f = (lambda: OX._filtered(fn, len(T), T)) if impl == "py" else (lambda: N.pred_signs("orient", T))
    elif op == "classify_100k_pairs":
        base = rng.integers(-2 ** 40, 2 ** 40, size=(100_000, 1, 3))
        A = base + rng.integers(-2 ** 28, 2 ** 28, size=(100_000, 3, 3))
        B = base + rng.integers(-2 ** 28, 2 ** 28, size=(100_000, 3, 3))
        t_v = OX.DEFAULT_POLICY.t_v

        def f():
            if impl == "rs":
                return N.classify(A, B, t_v)
            st = {}
            TA, oa = OX._ccw(A, st, "c")
            TB, ob = OX._ccw(B, st, "c")
            ok = oa & ob
            return OX._classify(TA[ok], TB[ok], t_v, st)[0]
    else:
        raise SystemExit(f"unknown op {op}")
    base = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        f()
        times.append(time.perf_counter() - t0)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps({"op": op, "impl": impl, "best_s": min(times), "all_s": times,
                      "extra_peak_rss_mib": round((peak - base) / 1024, 1), "rss_peak_mib": round(peak / 1024, 1)}))


def main():
    rows = []
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    for op in OPS:
        res = {}
        for impl in ("py", "rs"):
            out = subprocess.run([sys.executable, "-B", __file__, "--child", op, impl], capture_output=True, text=True,
                                 env=env, check=True).stdout
            res[impl] = json.loads(out.strip().splitlines()[-1])
        rows.append({"op": op, "py_s": round(res["py"]["best_s"], 4), "rs_s": round(res["rs"]["best_s"], 4),
                     "speedup": round(res["py"]["best_s"] / res["rs"]["best_s"], 1),
                     "py_extra_rss_mib": res["py"]["extra_peak_rss_mib"],
                     "rs_extra_rss_mib": res["rs"]["extra_peak_rss_mib"]})
        print(json.dumps(rows[-1]), flush=True)
    print("load average:", os.getloadavg())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        child(sys.argv[2], sys.argv[3])
    else:
        main()
