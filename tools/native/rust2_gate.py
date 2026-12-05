"""RUST-2: run the exact ownership gate on a compiled release (real Rotterdam / Bergen data) with the native
cross-check, and compare its report byte-for-byte with the release's own ownership.json.

usage: PYTHONPATH=<repo> python -I -B tools/native/rust2_gate.py --release <release dir> --phase python|decision|full
           [--threads N] [--out result.json]
One measurement per process (ru_maxrss is a process peak). Claims are rebuilt exactly like pipeline_real.run_ownership:
every feature with triangles; crossings from provenance.json relations; frame from manifest.json.
Prints one JSON line: wall/cpu seconds, peak RSS, report equality vs ownership.json, cross-check record.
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
from compiler import canon, native_bridge as NB, ownership_exact as OX, product_formats as pf  # noqa: E402
from compiler.coordinates import LocalFrame  # noqa: E402


def load(rel: Path):
    man = json.loads((rel / "manifest.json").read_bytes())
    frame = LocalFrame.from_record(man["frame"]["record"])
    feats = pf.find_features(rel)[1]["features"]
    claims = [OX.Claim(f["feature_id"], f["class"], np.asarray(f["positions_q"], np.int64).reshape(-1, 3),
                       np.asarray(f["triangles"], np.int64).reshape(-1, 3))
              for f in feats if len(f["triangles"])]
    rels = json.loads((rel / "provenance.json").read_bytes()).get("relations", [])
    rels = sorted(rels, key=lambda r: r["relation_id"])
    crossings = [OX.Crossing(r["over"], r["under"], r["min_clearance_mm"], r["relation_id"]) for r in rels]
    return claims, crossings, frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--phase", choices=["python", "decision", "full"], default="python")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args()
    os.environ["O3E_NATIVE_THREADS"] = str(a.threads)
    rel = Path(a.release)
    claims, crossings, frame = load(rel)
    ref = (rel / "ownership.json").read_bytes()
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t0, c0 = time.perf_counter(), time.process_time()
    rec, err = {}, None
    try:
        if a.phase == "python":
            report = OX.validate(claims, crossings, frame)
        else:
            report, rec = NB.validate_crosschecked(claims, crossings, frame, level=a.phase)
    except NB.NativeDisagreement as e:
        report, rec, err = None, e.record, str(e)
    wall, cpu = time.perf_counter() - t0, time.process_time() - c0
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out = {"release": rel.parent.parent.name, "phase": a.phase, "threads": a.threads, "wall_s": round(wall, 3),
           "cpu_s": round(cpu, 3), "rss_start_mib": round(rss0 / 1024, 1), "rss_peak_mib": round(ru.ru_maxrss / 1024, 1),
           "load_start": os.getloadavg()[0], "triangles": sum(len(c.triangles) for c in claims),
           "report_equals_release": None if report is None else canon.canonical_bytes(report) == ref,
           "status": None if report is None else report["status"], "error": err, "check": rec}
    s = json.dumps(out, sort_keys=True)
    print(s)
    if a.out:
        Path(a.out).write_text(s + "\n")
    return 0 if err is None else 3


if __name__ == "__main__":
    raise SystemExit(main())
