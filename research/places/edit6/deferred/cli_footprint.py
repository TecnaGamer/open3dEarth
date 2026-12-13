"""Footprint ops (EDIT-6): op builders, a source-side influence preview and the `ops building` command line.

The module is importable by `compiler/ops/api.py` (the UI and generator write path). It holds no geometry code: it builds
and validates op dicts (schema.py is the only authority on the shape), appends them to a layer through the same atomic
canonical write as every other command, and previews the INFLUENCE SET of the layer on the region's source records without
compiling (certify.influence on S0/S1: footprints, contact cluster, cells, tiles; candidates are only known after a build).

Public functions (all pure except `append_op` and `preview`, which read files):
  ring_from_text("x,y;x,y;..") -> ring of integer mm
  add_op / replace_op / delete_op(...) -> op dict (not yet validated against a document)
  validate_op(doc, op) -> list of schema problems for the document with the op added
  append_op(file, op) -> number of ops (raises OpsError on any problem; the file is never half written)
  preview(layer_bytes, region, data_root) -> dict {cells, tiles, cluster, edit_polys, ...} (source side only)

CLI (also reachable as `python -B -m compiler.ops.cli_footprint ...`): `building-add`, `building-replace`,
`building-delete` with FILE --id --author --author-class [--intent] [--neighbours report|allow] [--on-conflict]; the
polygon is `--ring "x,y;x,y;..."` in the layer's coordinate unit (region mm or 1e-7 degrees, as the layer header says).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import schema as S


def ring_from_text(text: str) -> list:
    """'x,y;x,y;...' -> [[x, y], ...] integers (no floats: a decimal point is refused)"""
    out = []
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        xy = part.split(",")
        if len(xy) != 2 or not all(c.strip().lstrip("-").isdigit() for c in xy):
            raise S.OpsError("OPS_BAD_GEOMETRY", f"ring point {part!r} must be 'x,y' with integers")
        out.append([int(xy[0]), int(xy[1])])
    return out


def _common(op_id, author, author_class, intent, why, on_conflict, neighbours, confidence) -> dict:
    d = {"id": op_id, "author": author, "author_class": author_class}
    for k, v in (("intent", intent), ("why", why), ("on_conflict", on_conflict), ("neighbours", neighbours),
                 ("confidence", confidence)):
        if v is not None:
            d[k] = v
    return d


def _geom(ring, holes=None) -> dict:
    g = {"ring": [list(p) for p in ring]}
    if holes:
        g["holes"] = [[list(p) for p in h] for h in holes]
    return g


def add_op(op_id, ring, ekey, author, author_class, holes=None, set=None, intent=None, why=None, on_conflict=None,
           neighbours=None, confidence=None) -> dict:
    """a created building; `ekey` is mandatory (the feature key is a content hash of it, stable ids wait for item 16b)"""
    d = _common(op_id, author, author_class, intent, why, on_conflict, neighbours, confidence)
    d.update(op="building.add", geom=_geom(ring, holes), ekey=ekey)
    if set:
        d["set"] = dict(set)
    return d


def replace_op(op_id, key, ring, author, author_class, holes=None, fp=None, set=None, intent=None, why=None,
               on_conflict=None, neighbours=None, confidence=None) -> dict:
    """a new footprint for an existing source building (a MOVE is a replace); `fp` = a point inside the old footprint"""
    d = _common(op_id, author, author_class, intent, why, on_conflict, neighbours, confidence)
    d.update(op="building.replace", target=dict({"key": key}, **({"fp": list(fp)} if fp else {})), geom=_geom(ring, holes))
    if set:
        d["set"] = dict(set)
    return d


def delete_op(op_id, key, author, author_class, fp=None, intent=None, why=None, on_conflict=None, neighbours=None,
              confidence=None) -> dict:
    d = _common(op_id, author, author_class, intent, why, on_conflict, neighbours, confidence)
    d.update(op="building.delete", target=dict({"key": key}, **({"fp": list(fp)} if fp else {})))
    return d


def validate_op(doc: S.Document, op: dict, bbox_mm=None, region_name=None) -> list:
    """schema problems of `doc` with `op` added (all of them, as check_static reports)"""
    return S.check_static(_with(doc, op), bbox_mm, region_name)


def _with(doc: S.Document, op: dict) -> S.Document:
    ops = list(doc.ops) + [op]
    problems = []
    for o in ops:
        try:
            S._check_op(o, problems)
        except (TypeError, ValueError, KeyError, AttributeError, UnicodeError) as e:
            S._p(problems, "OPS_BAD_VALUE", f"malformed op ({type(e).__name__})", o.get("id"))
    S._check_header(doc.header, problems)
    ids = [o.get("id") for o in ops]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        S._p(problems, "OPS_DUPLICATE_ID", f"id {i!r} is used by more than one op", i)
    return S.Document(doc.header, sorted(ops, key=S.SORT), problems)


def append_op(path, op: dict, bbox_mm=None, region_name=None) -> int:
    """the one write path is api.append_op (lock, canonical bytes, atomic write); this only adds the footprint validation as its
    guard: the layer with the op added is checked in full (schema, geometry, duplicate ekeys) before anything is written"""
    from . import api

    def guard(o):
        doc = S.parse(S.read_file(path))
        if doc.problems:
            S.raise_if(doc.problems)
        new = _with(doc, o)
        S.raise_if(S.check_static(new, bbox_mm if doc.header.get("coords") == "region_mm" else None, region_name))
    return api.append_op(path, op, None, guard, None)["ops"]


def preview(layer_bytes: bytes, region: dict, data_root) -> dict:
    """Source-side influence preview of a layer (no compile): E, the contact cluster, the influence cells and tiles, the
    ops that conflict or overlap (their codes), computed on the region's OSM records with the same Ctx plan code as the
    build. Candidates (roads, water) are only known to a build, so `candidates` is not part of the preview."""
    from ..real import sources
    from ..real.sources_no import load_osm
    from . import certify, check_region
    from .merge import Ctx
    if region.get("profile") != "generic":
        raise S.OpsError("OPS_PROFILE_UNSUPPORTED", "ops layers need the generic profile")
    doc = S.parse(layer_bytes)
    ctx = Ctx(region, check_region._Inp(layer_bytes, doc.source_id), "ops")
    spec = region["inputs"]
    osm_name = next((n for n, s in sorted(spec.items()) if s.get("kind") == "osm"), None)
    stub = type("Stub", (), {})()
    osm_inp = sources.open_input(osm_name, spec[osm_name], Path(data_root))
    stub.inputs = {"osm": osm_inp}
    stub.osm, _ = load_osm(osm_inp, tuple(v / 1000.0 for v in region["bbox_mm"]), int(region["crs_epsg"]))
    ctx.apply_buildings(stub)
    if not ctx.fp_ops:
        return {"status": "OK", "footprint_ops": 0}
    infl = certify.influence(ctx.fp_polys, ctx.geoms0, ctx.geoms1, region["bbox_mm"], region["params"], building_source=ctx.bsrc)
    nz = [[int(i), int(j)] for i, j in zip(*infl.C.nonzero())]
    return {"status": "OK", "footprint_ops": len(ctx.fp_ops), "summary": infl.summary(), "cluster": sorted(infl.K),
            "tiles": sorted(infl.T), "cells": nz, "cell_mm": int(region["params"]["drape_cell_mm"]),
            "cell_origin_mm": [region["bbox_mm"][0], region["bbox_mm"][1]],
            "skipped": [ctx.skipped[k]["code"] for k in sorted(ctx.skipped)]}


# ---- command line ---------------------------------------------------------------------------------------------------
def _out(obj, code=0):
    print(json.dumps(obj, sort_keys=True))
    return code


def _add_common(p):
    p.add_argument("file")
    p.add_argument("--id", required=True)
    p.add_argument("--author", required=True)
    p.add_argument("--author-class", required=True, choices=S.AUTHOR_CLASSES)
    p.add_argument("--intent", choices=S.INTENT)
    p.add_argument("--why")
    p.add_argument("--on-conflict", choices=S.ON_CONFLICT)
    p.add_argument("--neighbours", choices=S.NEIGHBOURS)
    p.add_argument("--region", help="region JSON: also checks the footprint lies inside the region bbox")


def _holes(a):
    return [ring_from_text(h) for h in (a.hole or [])]


def _run(a, op):
    bbox = name = None
    if getattr(a, "region", None):
        r = json.loads(Path(a.region).read_bytes())
        bbox, name = r["bbox_mm"], r["name"]
    try:
        n = append_op(a.file, op, bbox, name)
    except S.OpsError as e:
        return _out({"status": "ERROR", "code": e.code, "problems": e.problems}, 2)
    return _out({"status": "OK", "ops": n})


def cmd_add(a):
    return _run(a, add_op(a.id, ring_from_text(a.ring), a.ekey, a.author, a.author_class, _holes(a),
                          _set(a), a.intent, a.why, a.on_conflict, a.neighbours))


def cmd_replace(a):
    fp = ring_from_text(a.fp)[0] if a.fp else None
    return _run(a, replace_op(a.id, a.key, ring_from_text(a.ring), a.author, a.author_class, _holes(a), fp,
                              _set(a), a.intent, a.why, a.on_conflict, a.neighbours))


def cmd_delete(a):
    fp = ring_from_text(a.fp)[0] if a.fp else None
    return _run(a, delete_op(a.id, a.key, a.author, a.author_class, fp, a.intent, a.why, a.on_conflict, a.neighbours))


def _set(a):
    s = {}
    if getattr(a, "height_mm", None) is not None:
        s["height_mm"] = a.height_mm
    if getattr(a, "levels", None) is not None:
        s["levels"] = a.levels
    if getattr(a, "roof_colour", None):
        s["roof_colour"] = a.roof_colour
    return s or None


def register(sub):
    """add the three commands to an argparse sub-parser group (compiler/ops/cli.py may call this; the module also has its own main)"""
    for name, fn, hlp in (("building-add", cmd_add, "append building.add (created building, explicit --ekey)"),
                          ("building-replace", cmd_replace, "append building.replace (new footprint of a source building; a move)"),
                          ("building-delete", cmd_delete, "append building.delete")):
        p = sub.add_parser(name, help=hlp)
        _add_common(p)
        if name != "building-delete":
            p.add_argument("--ring", required=True, help="'x,y;x,y;...' open ring, integer mm (or 1e-7 degrees)")
            p.add_argument("--hole", action="append", help="a hole ring, same format (repeat)")
            p.add_argument("--height-mm", type=int)
            p.add_argument("--levels", type=int)
            p.add_argument("--roof-colour")
        if name == "building-add":
            p.add_argument("--ekey", required=True, help="explicit stable key (the feature key is a hash of layer + ekey)")
        else:
            p.add_argument("--key", required=True, help="source key of the building (way/N)")
            p.add_argument("--fp", help="'x,y' a point inside the old footprint (stale-key check)")
        p.set_defaults(fn=fn)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler.ops.cli_footprint", description="footprint ops of o3e.ops/1 (EDIT-6)")
    register(ap.add_subparsers(dest="cmd", required=True))
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
