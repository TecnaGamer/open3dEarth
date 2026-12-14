"""`python -m compiler release ...`: the standalone released-product verifier.

  verify BASE LAYERED [--delta FILE] [--cache DIR] [--json] [--out FILE] [--time-cap S]
        strict declared-delta comparison. Default output: the human-readable report; --json prints the verdict record.
        Exit codes: 0 ACCEPT, 1 REJECT, 2 usage / invalid Delta, 4 REFUSE (a release could not be decoded strictly).
  verify --recheck LAYERED --baseline BASE --delta FILE [--cache DIR]
        re-run offline and compare with the verification block stored in LAYERED's manifest. Exit 0 OK, 3 any other recheck status.
  attach BASE LAYERED --delta FILE --dest DIR [--cache DIR]
        verify, and on ACCEPT write LAYERED plus its verification block as a new release directory under DIR (prints the path). Exit as verify.
  codes   print the refusal vocabulary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _delta(a):
    from .delta import Delta, DeltaError
    try:
        return Delta.loads(Path(a.delta).read_bytes()) if a.delta else Delta.empty()
    except (DeltaError, OSError) as e:
        print(json.dumps({"status": "REFUSE", "error": "DELTA_INVALID", "detail": str(e)}, sort_keys=True))
        return None


def _exit(verdict) -> int:
    return {"ACCEPT": 0, "REJECT": 1}.get(verdict.status, 2 if any(x.code == "DELTA_INVALID" for x in verdict.violations) else 4)


def main(argv) -> int:
    ap = argparse.ArgumentParser(prog="compiler release")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="compare a layered release against its baseline under a declared Delta")
    v.add_argument("base", nargs="?")
    v.add_argument("layered", nargs="?")
    v.add_argument("--delta", default=None, help="o3e.delta/1 JSON file (default: the empty Delta: the two releases must be bit-equal per owner)")
    v.add_argument("--out", default=None, help="write the verdict JSON here as well")
    v.add_argument("--json", action="store_true", help="print the verdict record as JSON instead of the report")
    v.add_argument("--max-violations", type=int, default=50)
    v.add_argument("--cache", default=None, help="directory of cached decoded releases (trusted local path)")
    v.add_argument("--time-cap", type=float, default=600.0)
    v.add_argument("--layer-ops", default=None, help="the layer's ops file: the verifier recomputes the producer's ceiling from it (required for terrain.sculpt Deltas)")
    v.add_argument("--recheck", default=None, metavar="LAYERED", help="re-check the verification block of LAYERED (needs --baseline and --delta)")
    v.add_argument("--baseline", default=None)
    t = sub.add_parser("attach", help="verify and, on ACCEPT, write the layered release with its verification block")
    t.add_argument("base")
    t.add_argument("layered")
    t.add_argument("--delta", required=True)
    t.add_argument("--dest", required=True)
    t.add_argument("--cache", default=None)
    t.add_argument("--layer-ops", default=None)
    sub.add_parser("codes", help="print the refusal vocabulary")
    a = ap.parse_args(argv)
    from . import compare, record, report
    if a.cmd == "codes":
        for c, k, m, ac in report.vocabulary_rows():
            print(f"{c:18s} {k:7s} {m}. Action: {ac}.")
        return 0
    if a.cmd == "attach":
        d = _delta(a)
        if d is None:
            return 2
        from . import cache as CA, release as R
        try:
            r0 = CA.load(a.base, a.cache) if a.cache else R.load_release(a.base)
            r1 = CA.load(a.layered, a.cache) if a.cache else R.load_release(a.layered)
        except R.ReleaseRefusal as e:
            print(f"REFUSE {e.code}: {e}")
            return 4
        verdict = compare.verify(r0, r1, d, layer_ops=a.layer_ops)
        if verdict.status != "ACCEPT":
            print(report.format_report(verdict.to_record()))
            return _exit(verdict)
        dest = record.attach(a.layered, record.make_block(verdict, d, r0, r1), a.dest)
        print(str(dest))
        return 0
    if a.recheck:
        if not a.baseline or not a.delta:
            print("--recheck needs --baseline and --delta")
            return 2
        d = _delta(a)
        if d is None:
            return 2
        r = record.recheck(a.recheck, a.baseline, d, a.cache, layer_ops=a.layer_ops)
        print(report.format_recheck(r))
        return 0 if r.ok else 3
    if not a.base or not a.layered:
        print("verify needs BASE and LAYERED (or --recheck)")
        return 2
    delta = _delta(a)
    if delta is None:
        return 2
    verdict = compare.verify(a.base, a.layered, delta, time_cap_s=a.time_cap, cache_dir=a.cache, layer_ops=a.layer_ops)
    rec = verdict.to_record()
    if a.out:
        Path(a.out).write_text(json.dumps(rec, sort_keys=True, indent=1))
    if a.json:
        rec["violations"] = rec["violations"][:a.max_violations]
        print(json.dumps(rec, sort_keys=True))
    else:
        print(report.format_report(rec))
    return _exit(verdict)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
