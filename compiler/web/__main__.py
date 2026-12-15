"""WEB-1 CLI (run from the repository root; -I drops the working directory from sys.path, hence the -c form):

  W='import sys; sys.path.insert(0, "."); from compiler.web.__main__ import main; sys.exit(main(sys.argv[1:]))'
  <venv python> -I -B -c "$W" build --build <adapter build out dir> --release <release dir> --region <region json>
        --out <site dir> [--denylist <data root>/private/denylist.json] [--three <three-0.147.0 dir>] [--data-root DIR]
        [--photo-sections waterfront,pavilions.facts,plaza_paving|none] [--section-spec NAME=<input file> ...]
        [--photo-fact-sources mapillary|none]
        [--privacy-zone off|on [--zone-edge blend|hard] [--zone-core massing|generic --generic-build DIR]]
  <venv python> -I -B -c "$W" scan-site --site <site dir> --region <region json> --frame <sha256:...>
        [--denylist ...] [--privacy-zone off|on]
WEB-4 defaults: no privacy zone (the denylist text rule and check_public_text are the privacy gate); the waterfront section
accepted with its credits (needs --section-spec waterfront=<the waterfront spec the level was built with>).
WEB-5 defaults: also pavilions.facts and plaza_paving (owner reference observations; --section-spec for each section the
report holds) and the Mapillary facade facts (fact-source key mapillary, credits + logo; research/places/web5/DESIGN_NOTES.md).
Serve the site with any static file server, e.g. `python3 -m http.server 8000 --directory <site dir>`."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
PHOTO_SECTIONS_DEFAULT = ("waterfront", "pavilions.facts", "plaza_paving")   # = build.PHOTO_SECTIONS (a test pins equality)
PHOTO_FACT_SOURCES_DEFAULT = ("mapillary",)       # = build.PHOTO_FACT_SOURCES (WEB-5; a test pins equality)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="compiler.web")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--build", required=True)
    b.add_argument("--release", required=True)
    b.add_argument("--region", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--denylist", default=str(DATA / "private" / "denylist.json"))
    b.add_argument("--three", default=str(DATA / "cache" / "three-0.147.0"))
    b.add_argument("--data-root", default=str(DATA))
    b.add_argument("--area", default="fellspoint")
    b.add_argument("--privacy-zone", choices=("off", "on"), default="off",
                   help="WEB-4: off (default, no zone geometry) or on (the WEB-1/2/3 zone; zone options need it)")
    b.add_argument("--photo-sections", default=",".join(PHOTO_SECTIONS_DEFAULT),
                   help="WEB-4: report sections accepted with credits (comma list; 'none' = strict open-only)")
    b.add_argument("--photo-fact-sources", default=",".join(PHOTO_FACT_SOURCES_DEFAULT),
                   help="WEB-5: facade fact-source keys accepted with credits (comma list; 'none' = strict open-only)")
    b.add_argument("--section-spec", action="append", default=[],
                   help="WEB-4: NAME=PATH, the input file of an accepted section (pinned by the report digest)")
    b.add_argument("--zone-edge", choices=("blend", "hard"), default="blend",
                   help="WEB-2: blended zone edge (default) or the WEB-1 hard flat patch")
    b.add_argument("--zone-core", choices=("massing", "generic"), default="massing",
                   help="WEB-3: zone core as public-base massing (default) or generic detail from --generic-build")
    b.add_argument("--facade-truth", default=None,
                   help="INSTR-3 (opt-in): facade truth dump of this level; facades become one brotli instruction object per L2 tile")
    b.add_argument("--generic-build", default=None,
                   help="WEB-3: fact-free adapter level of the same release (needed by --zone-core generic)")
    s = sub.add_parser("scan-site")
    s.add_argument("--site", required=True)
    s.add_argument("--region", required=True)
    s.add_argument("--frame", required=True)
    s.add_argument("--denylist", default=str(DATA / "private" / "denylist.json"))
    s.add_argument("--privacy-zone", choices=("off", "on"), default="off", help="WEB-4: zone rule off (default) or on")
    s.add_argument("--generic-build", default=None, help="WEB-3: the generic level a generic-core site was built with")
    s.add_argument("--generic-alias", default=None,
                   help="WEB-3: JSON {generic material: drawn material} (the build result's generic_alias; kept outside the site)")
    c = sub.add_parser("chunk-build", help="WEB-2: build a region as a grid of chunks (existing pipeline, one at a time)")
    c.add_argument("--region", required=True)
    c.add_argument("--grid", default="2x2")
    c.add_argument("--halo", type=float, default=128.0)
    c.add_argument("--work", required=True)
    c.add_argument("--data-root", default=str(DATA))
    c.add_argument("--python", default=sys.executable)
    c.add_argument("--keep", action="store_true")
    c.add_argument("--stable-seed", action="store_true", help="WEB-3: adapter --facade-stable-seed (grid-independent facades)")
    c.add_argument("--overlay-dirty", action="store_true",
                   help="WEB-3: copy modified tracked files under compiler/adapters and compiler/web over the HEAD archive")
    c.add_argument("--workers", type=int, default=1, help="WEB-3: chunks built at once (job table, resumable)")
    c.add_argument("--hold", action="append", default=[],
                   help="WEB-3: hold file(s); while one exists no chunk starts (content 'hard': running chunks stop)")
    t = sub.add_parser("chunk-stitch")
    t.add_argument("--work", required=True)
    t.add_argument("--region", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--denylist", default=str(DATA / "private" / "denylist.json"))
    t.add_argument("--three", default=str(DATA / "cache" / "three-0.147.0"))
    t.add_argument("--zone-edge", choices=("blend", "hard"), default="blend")
    t.add_argument("--privacy-zone", choices=("off", "on"), default="off")
    m = sub.add_parser("chunk-compare")
    m.add_argument("--single", required=True)
    m.add_argument("--chunked", required=True)
    a = ap.parse_args(argv)
    if a.cmd.startswith("chunk-"):
        from . import chunks as C
        if a.cmd == "chunk-build":
            nx, ny = (int(v) for v in a.grid.lower().split("x"))
            r = C.build_run(a.region, nx, ny, a.halo, a.work, a.data_root, a.python,
                            C.chunk_safe_flags(a.data_root, stable_seed=a.stable_seed), keep=a.keep,
                            overlay=C.dirty_overlay() if a.overlay_dirty else (), workers=a.workers, hold_paths=a.hold)
        elif a.cmd == "chunk-stitch":
            r = C.stitch(a.work, a.region, a.out, a.denylist, a.three, zone_edge=a.zone_edge,
                         privacy_zone=a.privacy_zone)
        else:
            r = C.compare(a.single, a.chunked)
        print(json.dumps(r, indent=1, default=str))
        return 0
    from . import build as B, scan as S
    from .zone import Zone
    from ..ops.ui.privacy import PrivacyError
    from ..attribution import AttributionError
    try:
        if a.cmd == "build":
            secs = () if a.photo_sections.strip().lower() == "none" else \
                tuple(x.strip() for x in a.photo_sections.split(",") if x.strip())
            specs = {}
            for kv in a.section_spec:
                k, sep, v = kv.partition("=")
                if not sep or not k or not v or k in specs:
                    raise B.BuildError("--section-spec needs NAME=PATH, once per section")
                specs[k] = v
            r = B.build_site(a.build, a.release, a.region, a.out, a.denylist, a.three, a.data_root, a.area,
                             zone_edge=a.zone_edge, zone_core=a.zone_core, generic_build=a.generic_build,
                             privacy_zone=a.privacy_zone, photo_sections=secs, section_specs=specs,
                             photo_fact_sources=() if a.photo_fact_sources.strip().lower() == "none" else
                             tuple(x.strip() for x in a.photo_fact_sources.split(",") if x.strip()),
                             **({"facade_truth": a.facade_truth} if a.facade_truth else {}))
        else:
            zone, deny = Zone.load(a.denylist, json.loads(Path(a.region).read_text()), a.frame)
            if a.privacy_zone == "off":
                if a.generic_build:
                    raise B.BuildError("--generic-build needs --privacy-zone on")
                zone = Zone(None)
            gref = None
            if a.generic_build:
                rep = json.loads((Path(a.generic_build) / "build_report.json").read_text())
                if rep.get("frame") != a.frame:
                    raise B.BuildError("the generic level is not built in this frame")
                gref = B.load_generic(a.generic_build, rep["release"], rep, zone)["ref"]
                for g, m in (json.loads(Path(a.generic_alias).read_text()) if a.generic_alias else {}).items():
                    gref.alias.setdefault(m, set()).add(g)
            r = {"status": "OK", "scan": S.scan_site(Path(a.site), zone, deny, generic=gref)}
    except (B.BuildError, S.ScanError, PrivacyError, AttributionError) as e:
        print(json.dumps({"status": "REFUSED", "reason": str(e)}))
        return 1
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
