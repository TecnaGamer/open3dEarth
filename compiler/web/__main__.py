"""WEB-1 CLI (run from the repository root; -I drops the working directory from sys.path, hence the -c form):

  W='import sys; sys.path.insert(0, "."); from compiler.web.__main__ import main; sys.exit(main(sys.argv[1:]))'
  <venv python> -I -B -c "$W" build --build <adapter build out dir> --release <release dir> --region <region json>
        --out <site dir> [--denylist <data root>/private/denylist.json] [--three <three-0.147.0 dir>] [--data-root DIR]
  <venv python> -I -B -c "$W" scan-site --site <site dir> --region <region json> --frame <sha256:...>
        [--denylist ...]
Serve the site with any static file server, e.g. `python3 -m http.server 8000 --directory <site dir>`."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")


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
    s = sub.add_parser("scan-site")
    s.add_argument("--site", required=True)
    s.add_argument("--region", required=True)
    s.add_argument("--frame", required=True)
    s.add_argument("--denylist", default=str(DATA / "private" / "denylist.json"))
    a = ap.parse_args(argv)
    from . import build as B, scan as S
    from .zone import Zone
    from ..ops.ui.privacy import PrivacyError
    from ..attribution import AttributionError
    try:
        if a.cmd == "build":
            r = B.build_site(a.build, a.release, a.region, a.out, a.denylist, a.three, a.data_root, a.area)
        else:
            zone, deny = Zone.load(a.denylist, json.loads(Path(a.region).read_text()), a.frame)
            r = {"status": "OK", "scan": S.scan_site(Path(a.site), zone, deny)}
    except (B.BuildError, S.ScanError, PrivacyError, AttributionError) as e:
        print(json.dumps({"status": "REFUSED", "reason": str(e)}))
        return 1
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
