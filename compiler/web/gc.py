"""Local format-2 GC. Run python -m compiler.web.gc --site PATH [--apply].

All retained releases in every area are roots. Repeat --pin SHA256 to
require specific full manifest digests as well. Never retire a release here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import diskbudget, manifest, object_store, scan, stitch_cache


def collect(site, *, pins=(), apply=False):
    site = Path(site).absolute()
    budget = diskbudget.DiskBudget(site)
    with stitch_cache.publisher(site):
        object_store.check_journals(site)
        objects = {}
        for p in object_store.regular_files(site):
            if p.is_relative_to(site / "objects"):
                objects[object_store.check_address(site, p)] = p
        # Fail before deleting anything, including on a stale full pin, a
        # damaged dependency, a broken historical release or a partial file.
        scan.scan_site(site, None, None, budget=budget)
        releases, live = set(), set()
        for _, index, _, _ in scan.release_indexes(site):
            if "manifest" not in index or "objects" not in index:
                raise ValueError("expected a format-2 site")
            releases.add(manifest.pointer(index)["manifest_sha256"])
            live.update(n["obj"]["sha256"] for n in index["nodes"] if "obj" in n)
        if not releases or not set(pins) <= releases or not live <= objects.keys():
            raise ValueError("missing release pin or object")
        dead = [objects[sha] for sha in sorted(objects.keys() - live)]
        report = {"dry_run": not apply, "releases": len(releases), "live": len(live),
                  "candidates": [p.relative_to(site).as_posix() for p in dead],
                  "bytes": sum(p.stat().st_size for p in dead)}
        if apply:
            for p in dead:
                budget.check(0, path=p.parent)
                p.unlink()
                stitch_cache._sync(p.parent)
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--pin", action="append", default=[], metavar="SHA256")
    parser.add_argument("--apply", action="store_true", help="delete verified unreferenced objects")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(collect(args.site, pins=args.pin, apply=args.apply)))
    except (ValueError, KeyError, TypeError, OSError, diskbudget.DiskFloor) as exc:
        print(f"GC stopped: {exc}", file=sys.stderr)
        return 3 if diskbudget.disk_error(exc) else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
