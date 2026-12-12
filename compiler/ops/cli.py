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


def _doc(path, region=None, canonical=False):
    raw = S.read_file(path)
    doc = S.parse(raw)
    bbox = region["bbox_mm"] if region else None
    probs = S.check_static(doc, bbox if doc.header.get("coords") == "region_mm" else None,
                           region["name"] if region else None)
    if canonical and not probs and S.canonical_bytes(doc) != raw:
        probs.append({"code": "OPS_NOT_CANONICAL", "op": None, "message": "run `ops fmt`"})
    return raw, doc, probs


def cmd_new(a):
    h = {"schema": S.OPS_SCHEMA, "schema_version": S.OPS_SCHEMA_VERSION, "layer": a.layer, "region": a.region_name,
         "coords": a.coords, "created": a.created, "terms": S.TERMS_REF, "authors": sorted(set(a.author))}
    doc = S.Document(h, [])
    probs = S.check_static(doc)
    if probs:
        return _out({"status": "ERROR", "problems": probs}, 2)
    if Path(a.file).exists():
        return _out({"status": "ERROR", "problems": [{"code": "OPS_BAD_VALUE", "message": "file exists"}]}, 2)
    S.write_atomic(a.file, S.canonical_bytes(doc))
    return _out({"status": "OK", "sha256": canon.digest_bytes(S.canonical_bytes(doc))})


def cmd_fmt(a):
    try:
        raw, doc, probs = _doc(a.file)
    except S.OpsError as e:
        return _fail(e)
    if probs:
        return _out({"status": "ERROR", "problems": probs}, 2)
    new = S.canonical_bytes(doc)
    changed = new != raw
    if changed and not a.check:
        S.write_atomic(a.file, new)
    return _out({"status": "OK" if not (changed and a.check) else "NOT_CANONICAL", "changed": changed,
                 "sha256": canon.digest_bytes(new)}, 0 if not (changed and a.check) else 2)


def _load_region(a):
    return json.loads(Path(a.region).read_bytes()) if getattr(a, "region", None) else None


def cmd_check(a):
    region = _load_region(a)
    try:
        raw, doc, probs = _doc(a.file, region, canonical=True)
    except S.OpsError as e:
        return _fail(e)
    if probs:
        return _out({"status": "ERROR", "problems": probs}, 2)
    res = {"status": "OK", "layer": doc.layer, "ops": len(doc.ops), "sha256": canon.digest_bytes(raw)}
    if region is None:
        return _out(res)
    from . import check_region
    try:
        rep = check_region.run(doc, raw, region, Path(a.data_root))
    except S.OpsError as e:
        return _fail(e)
    return _out(dict(res, binding=rep))


def cmd_diff(a):
    try:
        _, da, pa = _doc(a.a)
        _, db, pb = _doc(a.b)
    except S.OpsError as e:
        return _fail(e)
    A, B = {o["id"]: o for o in da.ops}, {o["id"]: o for o in db.ops}
    out = {"status": "OK", "added": sorted(set(B) - set(A)), "removed": sorted(set(A) - set(B)),
           "changed": sorted(i for i in set(A) & set(B) if A[i] != B[i]),
           "header_changed": da.header != db.header}
    return _out(out, 0)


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
        raw, doc, probs = _doc(a.file)
    except S.OpsError as e:
        return _fail(e)
    op = {"id": a.id, "op": "review-mark", "area": {"bbox": [int(v) for v in a.bbox]}, "author": a.author,
          "author_class": a.author_class}
    if a.intent:
        op["intent"] = a.intent
    doc.ops.append(op)
    probs = S.check_static(S.Document(doc.header, doc.ops, S.parse(raw).problems))
    if probs:
        return _out({"status": "ERROR", "problems": probs}, 2)
    S.write_atomic(a.file, S.canonical_bytes(S.Document(doc.header, doc.ops)))
    return _out({"status": "OK", "ops": len(doc.ops)})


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
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
