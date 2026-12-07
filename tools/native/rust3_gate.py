"""RUST-3/RUST-4: run the exact ownership gate on a compiled release in one of three modes (accel/shadow = the RUST-4
DIRECT native gate since RUST-4) and compare with the release's
ownership.json byte-for-byte. One measurement per process (ru_maxrss is a process peak).
usage: python -I -B tools/native/rust3_gate.py --release <dir> --phase python|accel|shadow [--threads N] [--out f.json]
Reports SEPARATELY: correctness (report equals release ownership.json; native mismatches), wall, user/sys CPU
(os.times), peak RSS, bytes crossing the FFI, load before/after. 'shadow' costs python+native by construction.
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
    ap.add_argument("--phase", choices=["python", "accel", "shadow"], default="python")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args()
    os.environ["O3E_NATIVE_THREADS"] = str(a.threads)
    rel = Path(a.release)
    claims, crossings, frame = G.load(rel)
    ref = (rel / "ownership.json").read_bytes()
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    load0 = os.getloadavg()[0]
    t0, c0 = time.perf_counter(), os.times()
    rec, err = {}, None
    try:
        if a.phase == "python":
            report = OX.validate(claims, crossings, frame)
        else:
            report, rec = NB.validate_accelerated(claims, crossings, frame, mode=a.phase)
    except NB.NativeDisagreement as e:
        report, rec, err = None, e.record, str(e)
    wall, c1 = time.perf_counter() - t0, os.times()
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out = {"release": rel.parent.parent.name, "phase": a.phase, "threads": a.threads, "wall_s": round(wall, 3),
           "user_s": round(c1.user - c0.user, 3), "sys_s": round(c1.system - c0.system, 3),
           "minor_faults": ru.ru_minflt, "major_faults": ru.ru_majflt, "vol_ctx_switches": ru.ru_nvcsw,
           "invol_ctx_switches": ru.ru_nivcsw,
           "rss_start_mib": round(rss0 / 1024, 1), "rss_peak_mib": round(ru.ru_maxrss / 1024, 1),
           "load_start": load0, "load_end": os.getloadavg()[0], "triangles": sum(len(c.triangles) for c in claims),
           "report_equals_release": None if report is None else canon.canonical_bytes(report) == ref,
           "status": None if report is None else report["status"], "error": err, "check": rec}
    s = json.dumps(out, sort_keys=True)
    print(s)
    if a.out:
        Path(a.out).write_text(s + "\n")
    return 0 if err is None and out["report_equals_release"] in (True, None) else 3


if __name__ == "__main__":
    raise SystemExit(main())
