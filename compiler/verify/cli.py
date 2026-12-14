"""`python -m compiler release verify BASE LAYERED [--delta FILE] [--out FILE]`: strict declared-delta comparison of two released builds.
Exit codes: 0 ACCEPT, 1 REJECT (violations), 2 usage / invalid Delta, 4 REFUSE (a release could not be decoded strictly). Prints the verdict as JSON."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv) -> int:
    ap = argparse.ArgumentParser(prog="compiler release")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="compare a layered release against its baseline under a declared Delta")
    v.add_argument("base")
    v.add_argument("layered")
    v.add_argument("--delta", default=None, help="o3e.delta/1 JSON file (default: the empty Delta: the two releases must be bit-equal per owner)")
    v.add_argument("--out", default=None, help="write the verdict JSON here as well")
    v.add_argument("--max-violations", type=int, default=50)
    a = ap.parse_args(argv)
    from . import compare
    from .delta import Delta, DeltaError
    try:
        delta = Delta.loads(Path(a.delta).read_bytes()) if a.delta else Delta.empty()
    except (DeltaError, OSError) as e:
        print(json.dumps({"status": "REFUSE", "error": "DELTA_INVALID", "detail": str(e)}, sort_keys=True))
        return 2
    verdict = compare.verify(a.base, a.layered, delta)
    rec = verdict.to_record()
    rec["violations"] = rec["violations"][:a.max_violations]
    if a.out:
        Path(a.out).write_text(json.dumps(verdict.to_record(), sort_keys=True, indent=1))
    print(json.dumps(rec, sort_keys=True))
    return {"ACCEPT": 0, "REJECT": 1}.get(verdict.status, 2 if any(x.code == "DELTA_INVALID" for x in verdict.violations) else 4)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
