"""M3-V2: registry point objects (BGT plus-objects, OSM nodes) for instances: loading and deterministic matching.

Input kind `furn_obs` (pinned acquisition files, tools/acquire/acquire_m3v2.py). Untrusted JSON, parsed as data only.
  BGT (nl.bgt.*, CC0): current records only (eind_registratie null AND status 'bestaand'); one record per lokaal_id
    (latest tijdstip_registratie, then version). plus_type -> class:
      vegetatieobject_punt boom -> tree; paal lichtmast -> streetlight, vlaggenmast -> pole(flagpole);
      bord * -> sign. NOT emitted (reported): paal portaal (a gantry has two legs, not a point pole),
      straatmeubilair lichtpunt (LOCAL-MEASURED: 4.6 % within 3 m of an AHN pole candidate -> mostly facade or
      catenary mounted lights, no free-standing post), other straatmeubilair (bollards, art, ...: no asset class).
  OSM (org.osm.*, ODbL, LOCAL-ONLY): nodes; precedence tree > street_lamp > bench > traffic_sign > pole.
    highway=traffic_signals|stop|give_way alone are road-way nodes (the stop line), not object positions: skipped.
Matching: global greedy one-to-one on integer-mm distance, ties by (key_a, key_b): independent of input order.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field

import numpy as np

FURNITURE_VERSION = "m3v2-furniture@1"
BGT_MAP = {("vegetatieobject_punt", "boom"): ("tree", "tree"),
           ("paal", "lichtmast"): ("streetlight", "lichtmast"),
           ("paal", "vlaggenmast"): ("pole", "flagpole")}
BGT_SIGN_COLLECTIONS = {"bord"}


@dataclass(frozen=True)
class SrcObj:
    inp: str                 # region input name (furn_bgt_paal, furn_osm, ...)
    source_id: str
    key: str                 # source-scoped external key (BGT lokaal_id, OSM node/<id>)
    cls: str                 # tree | streetlight | pole | sign | bench
    type_class: str          # lichtmast, flagpole, street_lamp, wegwijzer, traffic_sign, bench, tree ...
    x_mm: int
    y_mm: int
    props: tuple = field(default=())   # sorted ((name, str|int), ...) observed attributes

    def prop(self, k, default=None):
        for a, v in self.props:
            if a == k:
                return v
        return default


def _inside(x_mm, y_mm, bb):
    return bb[0] <= x_mm < bb[2] and bb[1] <= y_mm < bb[3]


def _count(rep, k):
    rep[k] = rep.get(k, 0) + 1


def load_bgt(name: str, source_id: str, data: bytes, bbox_mm) -> tuple:
    coll = source_id.split(".")[-1]
    d = json.loads(data)
    rep, best = {}, {}
    for f in d.get("features", []):
        p = f.get("properties") or {}
        g = f.get("geometry") or {}
        if p.get("eind_registratie") is not None or p.get("status") != "bestaand":
            _count(rep, "not_current")
            continue
        if g.get("type") != "Point":
            _count(rep, "not_point")
            continue
        lid = str(p.get("lokaal_id") or "")
        if not lid:
            _count(rep, "no_lokaal_id")
            continue
        rank = (str(p.get("tijdstip_registratie") or ""), str(p.get("version") or ""))
        if lid in best:
            _count(rep, "duplicate_current_lokaal_id")
            if rank <= best[lid][0]:
                continue
        best[lid] = (rank, p, g)
    out = []
    for lid in sorted(best):
        _, p, g = best[lid]
        pt = str(p.get("plus_type") or "")
        if coll in BGT_SIGN_COLLECTIONS:
            cls, typ = "sign", pt or "sign"
        elif (coll, pt) in BGT_MAP:
            cls, typ = BGT_MAP[(coll, pt)]
        else:
            _count(rep, f"not_modelled:{pt or 'none'}")
            continue
        x, y = (int(round(float(c) * 1000)) for c in g["coordinates"][:2])
        if not _inside(x, y, bbox_mm):
            _count(rep, "outside_bbox")
            continue
        props = [("plus_type", pt), ("bgt_version", str(p.get("version") or "")),
                 ("registered", str(p.get("tijdstip_registratie") or ""))]
        out.append(SrcObj(name, source_id, lid, cls, typ, x, y, tuple(sorted(props))))
        _count(rep, "kept:" + cls)
    return out, dict(sorted(rep.items()))


_NUM = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(m)?\s*$")


def _metres(v):
    """OSM length tag -> int mm, or None (only plain metres are accepted; anything else is not guessed)."""
    m = _NUM.fullmatch(str(v)) if v is not None else None
    return int(round(float(m.group(1)) * 1000)) if m else None


def _osm_class(t: dict):
    if t.get("natural") == "tree":
        return "tree", "tree"
    if t.get("highway") == "street_lamp":
        return "streetlight", "street_lamp"
    if t.get("amenity") == "bench":
        return "bench", "bench"
    if "traffic_sign" in t:
        return "sign", "traffic_sign"
    if t.get("man_made") == "flagpole":
        return "pole", "flagpole"
    if t.get("man_made") in ("utility_pole", "mast") or t.get("power") == "pole":
        return "pole", "utility_pole"
    return None, None


def load_osm(name: str, source_id: str, data: bytes, bbox_mm, to_region) -> tuple:
    d = json.loads(data)
    rep, raw = {}, []
    for e in d.get("elements", []):
        if e.get("type") != "node":
            _count(rep, "not_node")
            continue
        t = e.get("tags") or {}
        cls, typ = _osm_class(t)
        if cls is None:
            _count(rep, "skipped_road_node_or_other")
            continue
        raw.append((int(e["id"]), float(e["lon"]), float(e["lat"]), cls, typ, t))
    raw.sort()
    if not raw:
        return [], dict(sorted(rep.items()))
    xs, ys = to_region([r[1] for r in raw], [r[2] for r in raw])
    out = []
    for (nid, _, _, cls, typ, t), x, y in zip(raw, xs, ys):
        x, y = int(round(float(x) * 1000)), int(round(float(y) * 1000))
        if not _inside(x, y, bbox_mm):
            _count(rep, "outside_bbox")
            continue
        props = []
        if cls == "tree":
            for k in ("species", "genus", "species:nl", "leaf_type", "leaf_cycle"):
                if t.get(k):
                    props.append((k, str(t[k])[:80]))
            for k, tag in (("height_mm", "height"), ("circumference_mm", "circumference"),
                           ("crown_diameter_mm", "diameter_crown")):
                v = _metres(t.get(tag))
                if v:
                    props.append((k, v))
        elif cls in ("streetlight", "pole", "sign"):
            v = _metres(t.get("height"))
            if v:
                props.append(("height_mm", v))
            if cls == "sign":
                props.append(("traffic_sign", str(t.get("traffic_sign"))[:40]))
        elif cls == "bench":
            dr = str(t.get("direction", "")).strip()
            if re.fullmatch(r"[0-9]{1,3}(\.[0-9]+)?", dr) and float(dr) < 360:
                props.append(("direction_mdeg", int(round(float(dr) * 1000)) % 360000))
        out.append(SrcObj(name, source_id, f"node/{nid}", cls, typ, x, y, tuple(sorted(props))))
        _count(rep, "kept:" + cls)
    return out, dict(sorted(rep.items()))


def greedy_match(a: list, b: list, radius_mm, rmax_mm: int | None = None) -> list:
    """One-to-one pairs (i, j, d_mm) with d <= radius (int mm, or callable(i, j) -> int mm bounded by rmax_mm),
    accepted in ascending (d_mm, key_a, key_b) order. a, b: lists of (key, x_mm, y_mm). Deterministic and
    input-order independent (keys must be unique within a and within b)."""
    if not a or not b:
        return []
    A = np.array([(x, y) for _, x, y in a], np.int64)
    B = np.array([(x, y) for _, x, y in b], np.int64)
    rmax = radius_mm if not callable(radius_mm) else int(rmax_mm)
    cand = []
    order = np.argsort(B[:, 0], kind="stable")
    bx = B[order, 0]
    for i, (x, y) in enumerate(A):
        lo, hi = np.searchsorted(bx, x - rmax, "left"), np.searchsorted(bx, x + rmax, "right")
        for j in order[lo:hi]:
            d = int(math.isqrt(int((B[j, 0] - x) ** 2 + (B[j, 1] - y) ** 2)))
            r = radius_mm(i, int(j)) if callable(radius_mm) else radius_mm
            if d <= r:
                cand.append((d, a[i][0], b[int(j)][0], i, int(j)))
    cand.sort()
    ua, ub, out = set(), set(), []
    for d, _, _, i, j in cand:
        if i in ua or j in ub:
            continue
        ua.add(i)
        ub.add(j)
        out.append((i, j, d))
    return sorted(out)
