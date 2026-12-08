"""CLI: build (and check) the DEMO-2 BeamNG package, or check an existing one.

  <venv python> -I -B compiler/adapters/beamng/run.py build --release <release dir> --out <data>/out/demo2 \
      [--route compiler/adapters/beamng/routes/rotterdam_demo2.json] [--materials <data>/raw/materials] \
      [--replacements <data>/out/demo4/index.json] [--ortho <data>/raw/ortho_rotterdam] [--trees] [--street <spec.json>]
      [--facades [STYLE_SET]] [--no-zip]
  <venv python> -I -B compiler/adapters/beamng/run.py check --package <out>/package --route <out>/route.json
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent)]      # repo root (compiler.*) and compiler/adapters (beamng)

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--release", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--route", default=str(HERE / "routes" / "rotterdam_demo2.json"))
    b.add_argument("--materials", default=None)
    b.add_argument("--replacements", default=None)
    b.add_argument("--ortho", default=None, help="opt-in (DEMO-6): aerial photo root with manifest.json + tiles")
    b.add_argument("--ortho-roofs-only", action="store_true", help="with --ortho: no photo on the ground (blurry from a car)")
    b.add_argument("--trees", action="store_true",
                   help="opt-in (DEMO-7): procedural leaf-card trees (INVENTED appearance) at the released trees")
    b.add_argument("--street", default=None, metavar="SPEC_JSON",
                   help="opt-in (DEMO-9): tram rails, contact wires, pollarded trees from the open-data/observation "
                        "spec file (kind o3e-street-details@1)")
    b.add_argument("--facades", nargs="?", const="temperate_brick", default=None, metavar="STYLE_SET",
                   help="opt-in (DEMO-10): generated facades (INVENTED appearance) on buildings without a photo "
                        "mesh; optional style set (temperate_brick, rendered)")
    b.add_argument("--level", default="o3e_rotterdam_demo2")
    b.add_argument("--no-zip", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--package", required=True)
    c.add_argument("--route", default=None)
    c.add_argument("--obstruction", action="store_true", help="also gate on the DEMO-9 lane clearance check")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        rep = B.build(a.release, a.out, a.route, a.materials, a.replacements, a.level, write_zip=not a.no_zip,
                      ortho_root=a.ortho, ortho_ground=not a.ortho_roofs_only, trees=a.trees,
                      street=a.street, facades=a.facades)
        return 0 if rep["check"]["references_ok"] else 2
    rep = CK.check_package(a.package, a.route, obstruction=a.obstruction)
    print(json.dumps({k: v for k, v in rep.items() if k != "route"}, indent=1, default=str))
    if "route" in rep:
        r = rep["route"]
        print(json.dumps({k: r[k] for k in ("length_m", "lines", "gap_runs", "pass")}, indent=1)[:4000])
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
