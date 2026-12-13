"""`python -I compiler ops <cmd>`: author, validate, canonicalise, diff, pin and apply o3e.ops/1 layers.

Exit codes: 0 OK, 2 invalid / failed (JSON on stdout: {"status": "ERROR", "problems": [...]}), 3 usage.
Every command prints ONE JSON object as its last stdout line. Files are written atomically (temp + rename)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from .. import canon
from . import api
from . import schema as S

DEFAULT_ROOT = str(Path.home() / "open3dearth-data")


def _out(obj, code=0):
    print(json.dumps(obj, sort_keys=True))
    return code


def _same(a, b) -> bool:
    """two paths denote the same file (resolved, symlinks followed, existing or not)"""
    a, b = Path(a), Path(b)
    if a.resolve() == b.resolve():
        return True
    return a.exists() and b.exists() and os.path.samefile(a, b)


def _no_alias(outputs: dict, inputs: dict):
    """An output may never alias an input (the original region JSON, the layer file, its sidecar)."""
    for on, o in outputs.items():
        for inn, i in inputs.items():
            if _same(o, i):
                raise S.OpsError("OPS_BAD_VALUE", f"output {on} ({o}) is the same file as input {inn}")


def _fail(e: S.OpsError):
    return _out({"status": "ERROR", "code": e.code, "problems": e.problems}, 2)


_doc = api.read_doc                                  # the one reader lives in api.py


def _invalid(e: S.OpsError):
    """validation problems print without a top-level code (as before); anything else is a coded failure"""
    return _out({"status": "ERROR", "problems": e.problems}, 2) if isinstance(e, api.InvalidOps) else _fail(e)


def cmd_new(a):
    try:
        sha = api.new_layer(a.file, a.layer, a.region_name, a.created, a.author, a.coords)
    except S.OpsError as e:
        return _invalid(e)
    return _out({"status": "OK", "sha256": sha})


def cmd_fmt(a):
    try:
        r = api.fmt_layer(a.file, a.check)
    except S.OpsError as e:
        return _invalid(e)
    return _out({"status": "OK" if r["canonical"] else "NOT_CANONICAL", "changed": r["changed"], "sha256": r["sha256"]},
                0 if r["canonical"] else 2)


def _load_region(a):
    return json.loads(Path(a.region).read_bytes()) if getattr(a, "region", None) else None


def cmd_check(a):
    region = _load_region(a)
    try:
        return _out(api.check_layer(a.file, region, a.data_root))
    except S.OpsError as e:
        return _invalid(e)


def cmd_diff(a):
    try:
        return _out(api.diff_files(a.a, a.b), 0)
    except S.OpsError as e:
        return _fail(e)


def sidecar_for(path: Path, doc: S.Document, raw: bytes) -> dict:
    return {"licence_id": "ODbL-1.0", "attribution": "Local edit layer contributors (handles in the layer file), ODbL 1.0 style",
            "sha256": hashlib.sha256(raw).hexdigest(), "retrieval_time_utc": doc.header["created"] + "T00:00:00Z",
            "source_version": "ops-" + doc.layer,
            "url": f"https://local.invalid/o3e-ops/{doc.layer}"}      # not resolvable on purpose: a local layer has no host


def pin_region(region: dict, path: Path, data_root: Path, name: str = "ops"):
    """-> (new region dict, sidecar dict, relative path). Pure of side effects."""
    raw, doc, probs = _doc(path, region, canonical=True)
    S.raise_if(probs)
    rel = os.path.relpath(Path(path).resolve(), Path(data_root).resolve())
    if rel.startswith(".."):
        raise S.OpsError("OPS_BAD_VALUE", f"the ops file must live under the data root ({data_root})")
    new = json.loads(json.dumps(region))
    new["inputs"][name] = {"path": rel, "source_id": doc.source_id, "kind": "ops", "sha256": "sha256:" + hashlib.sha256(raw).hexdigest()}
    return new, sidecar_for(path, doc, raw), rel


def cmd_pin(a):
    region = _load_region(a)
    try:
        _no_alias({"--out": a.out, "layer sidecar (written)": str(a.file) + ".provenance.json"},
                  {"layer file": a.file, "region": a.region, "region sidecar": str(a.region) + ".provenance.json"})
        _no_alias({"--out": a.out}, {"layer sidecar (written)": str(a.file) + ".provenance.json"})
        new, side, rel = pin_region(region, Path(a.file), Path(a.data_root), a.name)
    except S.OpsError as e:
        return _fail(e)
    ins = {"layer file": a.file, "region": a.region, "region sidecar": str(a.region) + ".provenance.json"}
    try:
        S.write_atomic(str(a.file) + ".provenance.json", (json.dumps(side, sort_keys=True, indent=1) + "\n").encode(), ins)
        S.write_atomic(a.out, (json.dumps(new, sort_keys=True, indent=1) + "\n").encode(),
                       dict(ins, **{"layer sidecar (written)": str(a.file) + ".provenance.json"}))
    except S.OpsError as e:
        return _fail(e)
    return _out({"status": "OK", "region_out": str(a.out), "input": new["inputs"][a.name]})


def cmd_apply(a):
    region = _load_region(a)
    rp = Path(a.region_out) if a.region_out else Path(str(a.file) + ".region.json")
    try:
        ins = {"layer file": a.file, "region": a.region, "region sidecar": str(a.region) + ".provenance.json"}
        _no_alias({"--region-out": rp, "layer sidecar (written)": str(a.file) + ".provenance.json"}, ins)
        _no_alias({"--region-out": rp}, {"layer sidecar (written)": str(a.file) + ".provenance.json"})
        ins["layer sidecar (written)"] = str(a.file) + ".provenance.json"
        for n, i in ins.items():                    # the build workspace may not contain an input either
            if Path(i).resolve().is_relative_to(Path(a.out).resolve()) or _same(a.out, i):
                raise S.OpsError("OPS_BAD_VALUE", f"--out ({a.out}) contains or is the {n}")
        new, side, rel = pin_region(region, Path(a.file), Path(a.data_root), a.name)
    except S.OpsError as e:
        return _fail(e)
    try:
        S.write_atomic(str(a.file) + ".provenance.json", (json.dumps(side, sort_keys=True, indent=1) + "\n").encode(),
                       {k: v for k, v in ins.items() if k != "layer sidecar (written)"})
        S.write_atomic(rp, (json.dumps(new, sort_keys=True, indent=1) + "\n").encode(), ins)
    except S.OpsError as e:
        return _fail(e)
    from ..real import pipeline_real as PR
    from ..ownership_exact import OwnershipError
    try:
        r = PR.compile_region(rp, a.out, Path(a.data_root))
    except S.OpsError as e:
        return _fail(e)
    except OwnershipError as e:
        return _out({"status": "ERROR", "code": getattr(e, "code", "OWNERSHIP"), "message": str(e),
                     "attribution": getattr(e, "attribution", [])}, 2)
    rep = json.loads(Path(r["ops_report"]).read_bytes())
    return _out({"status": "OK", "release": r["release"], "release_dir": r["release_dir"], "features": r["features"],
                 "feature_counts": r["feature_counts"], "ops": rep["counts"], "ops_report": r["ops_report"], "region_out": str(rp)})


def cmd_review_mark(a):
    try:
        r = api.review_mark(a.file, a.id, a.bbox, a.author, a.author_class, a.intent)
    except S.OpsError as e:
        return _invalid(e)
    return _out({"status": "OK", "ops": r["ops"]})


def cmd_export(a):
    """EDIT-25/27: build the closed shareable package (pinned manifest, public-projection features.arrow, regenerated visual.glb) of the CURRENT
    release. Guarantee and its limits: research/places/edit27/GUARANTEE.md (no independence of geometry from private inputs is claimed)"""
    from . import export_package as EP
    from .ui import privacy
    try:
        r = EP.export(a.region, a.out, a.package, a.data_root, a.denylist)
    except EP.PublishedUncertain as e:                   # the verified package IS in place; only the directory fsync failed
        return _out({"status": "ERROR", "problems": [{"code": "EXPORT_PUBLISHED_UNCERTAIN", "op": None, "message": str(e)}]}, 3)
    except privacy.PrivacyError as e:                    # fixed texts only: never a key, path or value
        return _out({"status": "ERROR", "problems": [{"code": "EXPORT_REFUSED", "op": None, "message": str(e)}]}, 2)
    except (OSError, ValueError, KeyError) as e:
        return _out({"status": "ERROR", "problems": [{"code": "EXPORT_FAILED", "op": None, "message": type(e).__name__}]}, 2)
    return _out({"status": "OK", **r})


def cmd_serve(a):
    """local edit UI (UI-1): 127.0.0.1 only, token per launch, writes only the layer through api.py"""
    from .ui import server
    try:
        sess = server.Session(a.region, a.layer, a.out, a.data_root, a.author, a.author_class, a.denylist, a.three_dir,
                              a.layer_name, a.port)
    except server.StartError as e:
        return _out({"status": "ERROR", "problems": [{"code": "UI_REFUSED", "op": None, "message": str(e)}]}, 2)
    server.serve(sess)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler ops", description="o3e.ops/1 op layers (EDIT-3)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="write an empty canonical layer")
    p.add_argument("file")
    p.add_argument("--layer", required=True)
    p.add_argument("--region-name", required=True)
    p.add_argument("--coords", default="region_mm", choices=S.COORDS)
    p.add_argument("--created", required=True, help="YYYY-MM-DD (carried data)")
    p.add_argument("--author", action="append", default=[], help="handle (repeat)")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("fmt", help="canonicalise in place (idempotent); --check only reports")
    p.add_argument("file")
    p.add_argument("--check", action="store_true")
    p.set_defaults(fn=cmd_fmt)
    p = sub.add_parser("check", help="validate; with --region also bind targets against the region's sources")
    p.add_argument("file")
    p.add_argument("--region")
    p.add_argument("--data-root", default=DEFAULT_ROOT)
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("diff", help="ops added/removed/changed by id")
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(fn=cmd_diff)
    for nm, fn, hlp in (("pin", cmd_pin, "write the sidecar and a NEW region JSON that pins the layer"),
                        ("apply", cmd_apply, "pin, then compile the region with the layer (the release is a normal release)")):
        p = sub.add_parser(nm, help=hlp)
        p.add_argument("file")
        p.add_argument("--region", required=True)
        p.add_argument("--data-root", default=DEFAULT_ROOT)
        p.add_argument("--name", default="ops", help="input name in the region (default ops)")
        if nm == "pin":
            p.add_argument("--out", required=True, help="new region JSON")
        else:
            p.add_argument("--out", required=True, help="build workspace (as compile-region --out)")
            p.add_argument("--region-out", default=None, help="where to write the pinned region JSON")
        p.set_defaults(fn=fn)
    p = sub.add_parser("review-mark", help="append a geometry-neutral reviewed-area mark")
    p.add_argument("file")
    p.add_argument("--id", required=True)
    p.add_argument("--bbox", nargs=4, required=True, type=int, metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--author", required=True)
    p.add_argument("--author-class", required=True, choices=S.AUTHOR_CLASSES)
    p.add_argument("--intent", choices=S.INTENT)
    p.set_defaults(fn=cmd_review_mark)
    p = sub.add_parser("serve", help="local edit UI on 127.0.0.1 (token printed at start; public-window releases only)")
    p.add_argument("--region", required=True)
    p.add_argument("--layer", required=True, help="the layer file the UI edits (created empty if absent)")
    p.add_argument("--out", required=True, help="build dir holding the CURRENT release to show (as compile-region --out)")
    p.add_argument("--data-root", default=DEFAULT_ROOT)
    p.add_argument("--author", required=True)
    p.add_argument("--author-class", default="owner", choices=S.AUTHOR_CLASSES)
    p.add_argument("--denylist", default=None, help="default <data-root>/private/denylist.json")
    p.add_argument("--three-dir", default=None, help="default <data-root>/cache/three-0.147.0")
    p.add_argument("--layer-name", default="ui")
    p.add_argument("--port", type=int, default=0)
    p.set_defaults(fn=cmd_serve)
    _EXPORT_GUARANTEE = ("EDIT-25/27: build the closed shareable package (3 files) of the CURRENT release; only the package is scanned. "
                         "PROMISES: no denied identifier and no private record's content in any package byte; input digests are PUBLIC-PROJECTION "
                         "digests of the package's own features (not digests of the source files); observation ids are derived after projection. "
                         "DOES NOT PROMISE: independence of the geometry from private inputs. A road, bridge or terrain feature that passes near or "
                         "through a private zone, or that was fitted from a source line extending beyond the window (e.g. NVDB whole-line retention), "
                         "is exported and its shape may depend on records that are not in the package; feature ids are opaque serials allocated by "
                         "the compile ledger. See research/places/edit27/GUARANTEE.md")
    p = sub.add_parser("export", help="EDIT-25/27: build the closed shareable package of the CURRENT release (see --help for the guarantee)",
                       description=_EXPORT_GUARANTEE)
    p.add_argument("--region", required=True)
    p.add_argument("--out", required=True, help="build dir holding the CURRENT release to export (as compile-region --out)")
    p.add_argument("--package", required=True, help="NEW directory for the package (must not exist)")
    p.add_argument("--data-root", default=DEFAULT_ROOT)
    p.add_argument("--denylist", default=None, help="default <data-root>/private/denylist.json")
    p.set_defaults(fn=cmd_export)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
