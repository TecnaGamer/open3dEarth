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
    rc = sub.add_parser("recover", help="without a selection: roll forward to the newest verifiable commit; with "
                                         "--release/--commit: select an older generation (later serials are burnt, "
                                         "abandoned IDs tombstoned, a new generation is published)")
    rc.add_argument("--out", required=True)
    rc.add_argument("--release", default=None, help="release directory name under <out>/releases")
    rc.add_argument("--commit", default=None, help="commit object digest (sha256:...)")
    rc.add_argument("--namespace", default="o3e-default")
    fx = sub.add_parser("fixtures", help="write or check fixture JSON files")
    fx.add_argument("--write", action="store_true")
    fr = sub.add_parser("frame", help="print a pinned local frame record for an anchor")
    fr.add_argument("--lat", type=float, required=True)
    fr.add_argument("--lon", type=float, required=True)
    fr.add_argument("--h", type=float, default=0.0)
    for name, hlp in (("compile-region", "compile a real region (M1) to a content-addressed release"),
                      ("verify-region", "check a region release's integrity and staleness"),
                      ("view-region", "build the static HTML viewer for a region release (optionally screenshots)")):
        rp = sub.add_parser(name, help=hlp)
        rp.add_argument("--region", required=True, help="region config JSON (e.g. compiler/real/regions/rotterdam_slice1.json)")
        rp.add_argument("--out", required=True)
        rp.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
        rp.add_argument("--namespace", default="o3e-default")
        if name == "view-region":
            rp.add_argument("--viewer-dir", required=True)
            rp.add_argument("--three-dir", default="/home/tecnagamer/open3dearth-data/cache/three-0.147.0")
            rp.add_argument("--screens", default="", help="directory for headless-chromium PNG screenshots")
    va = sub.add_parser("validate", help="run delivered-artifact validators on a release (VAL-1); exit 0 PASS, "
                                         "1 FAIL, 2 usage, 4 integrity")
    va.add_argument("--release", required=True, help="release dir (manifest.json) or build dir (CURRENT)")
    va.add_argument("--checks", default="", help="comma/space list (default: all)")
    va.add_argument("--out", required=True, help="report JSON path")
    va.add_argument("--summary", default="", help="optional human summary path (also printed)")
    va.add_argument("--cache-dir", default="", help="verdict cache (default: <out dir>/validate-cache)")
    va.add_argument("--no-cache", action="store_true")
    va.add_argument("--release-kind", choices=("standard", "publication"), default="standard",
                    help="publication makes the source checks (source_fidelity, landing_crosscheck) mandatory")
    va.add_argument("--allow-incomplete", action="store_true",
                    help="exit 0 for INCOMPLETE / PASS_WITH_OPTIONAL_UNAVAILABLE (the report still records the state)")
    pk = sub.add_parser("package", help="BIN-1 delivery: zstd-compress a release's manifest-bound files (verified "
                                        "against the manifest digests); --unpack reverses and re-verifies")
    pk.add_argument("--release", required=True, help="release dir (or a delivery package dir with --unpack)")
    pk.add_argument("--out", required=True)
    pk.add_argument("--level", type=int, default=19)
    pk.add_argument("--unpack", action="store_true")
    at = sub.add_parser("attribution", help="ATTR-1: write the attribution/licensing manifest of a region release "
                                            "(outside the release; distribution status stays BLOCKED)")
    at.add_argument("--release", required=True, help="release dir (manifest.json)")
    at.add_argument("--region", required=True, help="region config JSON the release was compiled from")
    at.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
    at.add_argument("--out", required=True)
    at.add_argument("--build-report", default=None, help="ATTR-2: adapter build report; its material sets "
                                                         "(texture_sets_used) are credited through their terms records")
    at.add_argument("--distributable", action="store_true", help="ATTR-4: refuse when any content (e.g. PRIVATE "
                                                                 "facade facts) is not distributable")
    sub.add_parser("ops", help="EDIT-3: o3e.ops/1 op layers: new|fmt|check|diff|pin|apply|review-mark (see `ops -h`)")
    sub.add_parser("registry", help="EDIT-18 knob registry: check|list|explain|pin|harvest (see `registry -h`)")
    sub.add_parser("release", help="VERIFY-2: released-product model; `release verify BASE LAYERED [--delta FILE]` (see `release -h`)")
    av = sys.argv[1:] if argv is None else list(argv)
    if av and av[0] == "ops":
        from .ops import cli as ops_cli
        return ops_cli.main(av[1:])
    if av and av[0] == "release":
        from .verify import cli as verify_cli
        return verify_cli.main(av[1:])
    if av and av[0] == "registry":
        from .rules import cli as rules_cli
        return rules_cli.main(av[1:])
    args = ap.parse_args(argv)
    if args.cmd == "attribution":
        from . import attribution
        try:
            doc = attribution.write(args.release, args.region, args.data_root, args.out,
                                   build_report=args.build_report, distributable=args.distributable)
        except attribution.AttributionError as e:
            print(json.dumps({"status": "ERROR", "error": "AttributionError", "detail": str(e)}, sort_keys=True))
            return 2
        print(json.dumps({"status": "OK", "distribution_status": doc["distribution_status"],
                          "unresolved": [u["id"] for u in doc["unresolved"]]}, sort_keys=True))
        return 0
    if args.cmd == "package":
        from . import delivery
        if args.unpack:
            delivery.unpack(args.release, args.out)
            print(json.dumps({"status": "OK", "unpacked": args.out}))
        else:
            print(json.dumps({"status": "OK", "delivery": delivery.package(args.release, args.out, args.level)}))
        return 0
    if args.cmd == "validate":
        from .validate.run import main_cli
        return main_cli(args)
    if args.cmd in ("compile-region", "verify-region", "view-region"):
        return _region_cmd(args)

    if args.cmd == "recover":
        from .identity import IdentityError
        from .store import StoreError
        from .workspace import recover
        try:
            r = recover(Path(args.out), args.release, args.namespace, commit=args.commit)
        except (StoreError, IdentityError) as e:
            print(json.dumps({"status": "ERROR", "error": type(e).__name__, "detail": str(e)}, sort_keys=True))
            return 2
        print(json.dumps(r, sort_keys=True))
        return 0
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
    from .ownership_exact import OwnershipError
    from .store import StoreError
    if args.cmd == "verify":
        r = pipeline.verify(_spec_path(args), Path(args.out), args.namespace)
        print(json.dumps(r, sort_keys=True))
        return {"OK": 0, "STALE": 3}.get(r["status"], 4)

    t0 = time.perf_counter()

    def finish(r):                      # runs inside the output lock, right after the commit
        rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss   # KiB on Linux
        size = sum(p.stat().st_size for p in Path(r["release_dir"]).iterdir())
        r.update({"status": "OK", "wall_s": round(time.perf_counter() - t0, 4), "peak_rss_kib": rss_kib,
                  "release_bytes": size})
        pipeline.write_run_log(Path(args.out), r)
    try:
        r = pipeline.compile_fixture(_spec_path(args), Path(args.out), args.namespace, on_commit=finish)
    except OwnershipError as e:
        print(json.dumps({"status": "ERROR", "error": "OwnershipError", "detail": str(e),
                          "errors": e.report["errors"]}, sort_keys=True))
        return 2
    except (PrecisionError, ProvenanceError, IdentityError, FrameError, AdapterError, CanonicalError,
            SchemaError, StoreError) as e:
        print(json.dumps({"status": "ERROR", "error": type(e).__name__, "detail": str(e)}, sort_keys=True))
        return 2
    print(json.dumps(r, sort_keys=True))
    return 0


def _region_cmd(args) -> int:
    from .adapters import AdapterError
    from .canon import CanonicalError, SchemaError
    from .coordinates import FrameError, PrecisionError
    from .identity import IdentityError
    from .observations import ProvenanceError
    from .ownership_exact import OwnershipError
    from .real import pipeline_real
    from .store import StoreError
    if args.cmd == "verify-region":
        r = pipeline_real.verify_region(args.region, Path(args.out), Path(args.data_root), args.namespace)
        print(json.dumps(r, sort_keys=True))
        return {"OK": 0, "STALE": 3}.get(r["status"], 4)
    if args.cmd == "view-region":
        from .real import viewer
        r = viewer.build_viewer(Path(args.out), Path(args.viewer_dir), Path(args.three_dir),
                                Path(args.screens) if args.screens else None, pipeline_real.viewer_views(args.region))
        print(json.dumps(r, sort_keys=True))
        return 0 if r.get("status") == "OK" else 2
    t0 = time.perf_counter()

    def finish(r):                      # runs inside the output lock, right after the commit
        rel = Path(r["release_dir"])
        sizes = {p.name: p.stat().st_size for p in sorted(rel.iterdir())}
        r.update({"status": "OK", "wall_s": round(time.perf_counter() - t0, 3),
                  "peak_rss_kib_self": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "peak_rss_kib_children": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                  "release_bytes": sum(sizes.values()), "file_bytes": sizes})
        pipeline_real.write_run_log(Path(args.out), r)
    from .ops.schema import OpsError
    try:
        r = pipeline_real.compile_region(args.region, Path(args.out), Path(args.data_root), args.namespace,
                                         on_commit=finish)
    except OpsError as e:               # EDIT-32: a refused op layer is a result, not a crash: one JSON line with the stable code (the edit UI reads `code` only)
        print(json.dumps({"status": "ERROR", "error": "OpsError", "code": e.code, "detail": str(e)[:2000],
                          "problems": [str(p.get("code")) for p in (e.problems or [])[:50] if isinstance(p, dict)]}, sort_keys=True))
        return 2
    except OwnershipError as e:
        errs = e.report["errors"]
        print(json.dumps({"status": "ERROR", "error": "OwnershipError", "detail": str(e), "n_errors": len(errs),
                          "errors": errs[:50]}, sort_keys=True))
        return 2
    except (PrecisionError, ProvenanceError, IdentityError, FrameError, AdapterError, CanonicalError,
            SchemaError, StoreError) as e:
        print(json.dumps({"status": "ERROR", "error": type(e).__name__, "detail": str(e)}, sort_keys=True))
        return 2
    print(json.dumps(r, sort_keys=True))
    return 0
