"""Command line interface. Exit codes: 0 OK, 2 input/validation error, 3 STALE, 4 CORRUPT/MISSING."""
from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

from . import fixtures


def _spec_path(args) -> Path:
    if args.fixture_file:
        return Path(args.fixture_file)
    return fixtures.path(args.fixture)


def _add_src(p):
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fixture", choices=fixtures.VALID + fixtures.INVALID)
    g.add_argument("--fixture-file")
    p.add_argument("--out", required=True)
    p.add_argument("--namespace", default="o3e-default")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler", description="open3dearth M0 offline compiler")
    sub = ap.add_subparsers(dest="cmd", required=True)
    _add_src(sub.add_parser("compile", help="compile a fixture to a content-addressed release"))
    _add_src(sub.add_parser("verify", help="check CURRENT release integrity and staleness"))
    fx = sub.add_parser("fixtures", help="write or check fixture JSON files")
    fx.add_argument("--write", action="store_true")
    fr = sub.add_parser("frame", help="print a pinned local frame record for an anchor")
    fr.add_argument("--lat", type=float, required=True)
    fr.add_argument("--lon", type=float, required=True)
    fr.add_argument("--h", type=float, default=0.0)
    args = ap.parse_args(argv)

    if args.cmd == "fixtures":
        if args.write:
            fixtures.write_all()
        bad = [n for n in fixtures.VALID + fixtures.INVALID
               if not fixtures.path(n).exists() or fixtures.path(n).read_bytes() != fixtures.encode(fixtures.build(n))]
        print(json.dumps({"out_of_date": bad}))
        return 2 if bad else 0
    if args.cmd == "frame":
        from .coordinates import frame_from_geodetic
        print(json.dumps(frame_from_geodetic(args.lat, args.lon, args.h).to_record(), indent=1))
        return 0

    from . import pipeline
    from .adapters import AdapterError
    from .canon import CanonicalError, SchemaError
    from .coordinates import FrameError, PrecisionError
    from .identity import IdentityError
    from .observations import ProvenanceError
    from .ownership import OwnershipError
    from .store import StoreError
    if args.cmd == "verify":
        r = pipeline.verify(_spec_path(args), Path(args.out), args.namespace)
        print(json.dumps(r, sort_keys=True))
        return {"OK": 0, "STALE": 3}.get(r["status"], 4)

    t0 = time.perf_counter()
    try:
        r = pipeline.compile_fixture(_spec_path(args), Path(args.out), args.namespace)
    except OwnershipError as e:
        print(json.dumps({"status": "ERROR", "error": "OwnershipError", "detail": str(e),
                          "errors": e.report["errors"]}, sort_keys=True))
        return 2
    except (PrecisionError, ProvenanceError, IdentityError, FrameError, AdapterError, CanonicalError,
            SchemaError, StoreError) as e:
        print(json.dumps({"status": "ERROR", "error": type(e).__name__, "detail": str(e)}, sort_keys=True))
        return 2
    wall = time.perf_counter() - t0
    rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss   # KiB on Linux
    size = sum(p.stat().st_size for p in Path(r["release_dir"]).iterdir())
    r.update({"status": "OK", "wall_s": round(wall, 4), "peak_rss_kib": rss_kib, "release_bytes": size})
    pipeline.write_run_log(Path(args.out), r)
    print(json.dumps(r, sort_keys=True))
    return 0
