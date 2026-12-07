"""RUST-5: cost of the ONE input snapshot (native_bridge.snapshot) on a compiled release, and report equality of the
snapshot-fed engines with the release's ownership.json. One measurement per process (ru_maxrss is a process peak).
usage: python -I -B tools/native/rust5_snapshot.py --release <dir> --phase snapshot|off|accel|shadow [--reps N] [--out f]
  snapshot: time snapshot() + reference_args() alone, N repetitions (no gate run)
  off|accel|shadow: one Engine.run (the call the pipeline makes) + the snapshot share of it; bytes vs ownership.json
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compiler import canon, native_bridge as NB, ownership_exact as OX  # noqa: E402
import rust2_gate as G  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--phase", choices=["snapshot", "off", "accel", "shadow"], required=True)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out")
    a = ap.parse_args()
    rel = Path(a.release)
    claims, crossings, frame = G.load(rel)
    ref = (rel / "ownership.json").read_bytes()
    nbytes = sum(c.positions_q.nbytes + c.triangles.nbytes for c in claims)
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    load0 = os.getloadavg()[0]
    out = {"release": rel.parent.parent.name, "phase": a.phase, "claims": len(claims), "crossings": len(crossings),
           "triangles": sum(len(c.triangles) for c in claims), "array_mib": round(nbytes / 2 ** 20, 1)}
    if a.phase == "snapshot":
        snap, args = [], []
        for _ in range(a.reps):
            t0 = time.perf_counter()
            s = NB.snapshot(claims, crossings, frame, OX.DEFAULT_POLICY)
            t1 = time.perf_counter()
            s.reference_args()
            t2 = time.perf_counter()
            snap.append(round(t1 - t0, 4))
            args.append(round(t2 - t1, 4))
            del s
        out.update(snapshot_s=snap, reference_args_s=args)
    else:
        t0, c0 = time.perf_counter(), os.times()
        report, rec = NB.engine(mode=a.phase).run(claims, crossings, frame)
        wall, c1 = time.perf_counter() - t0, os.times()
        out.update(wall_s=round(wall, 3), user_s=round(c1.user - c0.user, 3), sys_s=round(c1.system - c0.system, 3),
                   report_equals_release=canon.canonical_bytes(report) == ref, status=report["status"],
                   check={k: rec.get(k) for k in ("snapshot_s", "marshal_s", "native_s", "ref_s", "mismatches")})
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out.update(rss_start_mib=round(rss0 / 1024, 1), rss_peak_mib=round(ru.ru_maxrss / 1024, 1), load_start=load0,
               load_end=os.getloadavg()[0])
    s = json.dumps(out, sort_keys=True)
    print(s)
    if a.out:
        Path(a.out).write_text(s + "\n")
    return 0 if out.get("report_equals_release", True) else 3


if __name__ == "__main__":
    raise SystemExit(main())
