"""Binding of op targets to source records (ONE code path for `ops check --region` and the compile).

Pure functions over plain data. Coordinates are region-CRS mm integers (see `to_region_mm`). Statuses:
APPLIED, REBOUND (trees only), SKIPPED (on_conflict warn_skip), and the failure codes OPS_ORPHAN / OPS_AMBIGUOUS /
OPS_STALE (reported as problems; the caller decides fail vs skip per op)."""
from __future__ import annotations

import math

import shapely

from . import schema as S


def to_region_mm(doc: S.Document, epsg: int | None) -> S.Document:
    """Documents written in wgs84_e7 are converted once to region mm through the project's single transformation
    module (geodesy.Wgs84ToRegion); the result is rounded to integer mm (deterministic)."""
    if doc.header["coords"] == "region_mm":
        return doc
    from ..real.geodesy import Wgs84ToRegion
    t = Wgs84ToRegion(int(epsg))

    def conv(p):
        x, y = t([p[0] / 1e7], [p[1] / 1e7])
        return [int(round(float(x[0]) * 1000)), int(round(float(y[0]) * 1000))]

    def ring(r):
        return [conv(p) for p in r]
    ops = []
    for o in doc.ops:
        o = dict(o)
        if "geom" in o:
            g = {"ring": ring(o["geom"]["ring"])}
            if o["geom"].get("holes"):
                g["holes"] = [ring(h) for h in o["geom"]["holes"]]
            o["geom"] = g
        if "at" in o:
            o["at"] = conv(o["at"])
        if "target" in o and "fp" in o["target"]:
            o["target"] = dict(o["target"], fp=conv(o["target"]["fp"]))
        if "area" in o:
            b = o["area"]["bbox"]
            a, c = conv(b[:2]), conv(b[2:])
            o["area"] = {"bbox": [a[0], a[1], c[0], c[1]]}
        ops.append(o)
    hd = dict(doc.header, coords="region_mm")
    return S.Document(hd, ops, doc.problems)


def _problem(code, op, msg, **extra):
    return dict({"code": code, "op": op["id"], "message": msg, "skip": op.get("on_conflict", "fail") == "warn_skip"},
                **extra)


def ring_polygon(geom: dict):
    """{ring, holes?} (region mm integers) -> shapely Polygon in metres (integer mm / 1000)"""
    f = lambda r: [(x / 1000.0, y / 1000.0) for x, y in r]
    return shapely.Polygon(f(geom["ring"]), [f(h) for h in geom.get("holes", [])])


def bind_buildings(ops: list, geoms: dict, key_of=None) -> tuple:
    """ops: building.* ops (region mm). geoms: {key: shapely geometry in METRES}. -> (entries, problems).
    entry = {op, status, key}. A fingerprint more than FP_TOL_MM from the footprint is a warning for set (the only building op in Milestone A) (EDIT-1 6.2); a missing key is ORPHAN (buildings never rebind by distance)."""
    entries, probs = [], []
    for op in ops:
        kind = op["op"]
        if kind == "building.add":                  # EDIT-6: a created building has no target; its key is a content hash
            k = key_of(op)
            if k in geoms:
                probs.append(_problem("OPS_CONFLICT", op, f"created building key {k} already exists in the source records"))
                entries.append({"op": op["id"], "status": "CONFLICT", "key": k})
            else:
                entries.append({"op": op["id"], "status": "APPLIED", "key": k, "created": True})
            continue
        t = op["target"]
        g = geoms.get(t["key"])
        if g is None:
            probs.append(_problem("OPS_ORPHAN", op, f"building {t['key']} is not in the source records"))
            entries.append({"op": op["id"], "status": "ORPHAN", "key": t["key"]})
            continue
        e = {"op": op["id"], "status": "APPLIED", "key": t["key"]}
        if "fp" not in t:
            e["note"] = "unpinned (no fp)"
        else:
            d = shapely.distance(g, shapely.Point(t["fp"][0] / 1000.0, t["fp"][1] / 1000.0)) * 1000.0
            if d > S.FP_TOL_MM:
                if kind == "building.set":
                    e["warning"] = f"fp is {int(d)} mm from the footprint (key reused or footprint moved)"
                else:
                    probs.append(_problem("OPS_STALE", op, f"fp of {t['key']} is {int(d)} mm from the footprint"))
                    e["status"] = "STALE"
        entries.append(e)
    return entries, probs


def bind_trees(ops: list, trees: list) -> tuple:
    """ops: tree.delete / tree.set ops. trees: veg detections (dicts with key, class, x_mm, y_mm). -> (entries,
    problems). Key present and fp within radius: APPLIED; key present, fp farther: STALE; key absent: same-class
    candidates within radius of fp: one = REBOUND, none = ORPHAN, several = AMBIGUOUS (sorted keys listed)."""
    by_key = {t["key"]: t for t in trees}
    entries, probs = [], []
    for op in ops:
        t = op["target"]
        rad = t.get("radius_mm", S.DEFAULT_RADIUS_MM)
        fp = t.get("fp")
        hit = by_key.get(t["key"])
        if hit is not None and hit.get("class") != "tree":
            hit = None
            probs.append(_problem("OPS_ORPHAN", op, f"{t['key']} is not a tree detection"))
            entries.append({"op": op["id"], "status": "ORPHAN", "key": t["key"]})
            continue
        if hit is not None:
            if fp is not None and math.hypot(hit["x_mm"] - fp[0], hit["y_mm"] - fp[1]) > rad:
                probs.append(_problem("OPS_STALE", op, f"tree {t['key']} is {int(math.hypot(hit['x_mm'] - fp[0], hit['y_mm'] - fp[1]))} mm "
                                                       f"from fp (radius {rad})"))
                entries.append({"op": op["id"], "status": "STALE", "key": t["key"]})
            else:
                entries.append({"op": op["id"], "status": "APPLIED", "key": t["key"]})
            continue
        if fp is None:
            probs.append(_problem("OPS_ORPHAN", op, f"tree {t['key']} is absent and the target has no fp to rebind by"))
            entries.append({"op": op["id"], "status": "ORPHAN", "key": t["key"]})
            continue
        cand = sorted((d["key"] for d in trees if d.get("class") == "tree"
                       and math.hypot(d["x_mm"] - fp[0], d["y_mm"] - fp[1]) <= rad))
        if len(cand) == 1:
            d = by_key[cand[0]]
            entries.append({"op": op["id"], "status": "REBOUND", "key": cand[0], "old_key": t["key"],
                            "distance_mm": int(round(math.hypot(d["x_mm"] - fp[0], d["y_mm"] - fp[1])))})
        elif not cand:
            probs.append(_problem("OPS_ORPHAN", op, f"tree {t['key']} is absent and no tree lies within {rad} mm of fp"))
            entries.append({"op": op["id"], "status": "ORPHAN", "key": t["key"]})
        else:
            probs.append(_problem("OPS_AMBIGUOUS", op, f"tree {t['key']} is absent; {len(cand)} trees within {rad} mm: {cand}"))
            entries.append({"op": op["id"], "status": "AMBIGUOUS", "key": t["key"], "candidates": cand})
    return entries, probs


def tree_conflicts(entries: list, ops_by_id: dict) -> list:
    """After rebinding two ops may target one tree (check_static only saw their authored keys)."""
    seen, probs = {}, []
    for e in entries:
        if e["status"] in ("APPLIED", "REBOUND"):
            k = e["key"]
            if k in seen:
                o1, o2 = ops_by_id[seen[k]], ops_by_id[e["op"]]
                both_set = o1["op"] == "tree.set" == o2["op"]
                if not both_set or set(o1["set"]) & set(o2["set"]):          # disjoint field sets compose; anything else is ambiguous
                    probs.append(_problem("OPS_CONFLICT", o2, f"ops {seen[k]} and {e['op']} both resolve to tree {k}"))
            seen[k] = e["op"]
    return probs
