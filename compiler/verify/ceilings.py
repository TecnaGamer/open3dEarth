"""VERIFY-5 H2/H3: the checks that tie a Delta to the CAUSAL INPUTS of its producer, recomputed by the verifier (never taken from the Delta file).

A Delta file can only ever say less than its ceiling. The ceiling has two parts:
  1. static (delta.CEILINGS + laws._check_params): laws, classes, selector kinds, entry count, area, attrs a subset of the producer's registered
     height-derived names with their registered bound kind, L-ZONLY region inside its selector polygon;
  2. layer-recomputed (this module, `check`): for a producer whose region is a function of the layer, the verifier recomputes that region from the LAYER OPS
     (bytes whose digest is Delta.layer and the layered build's ops input) and the layered manifest's own config (drape cell, reach, coordinate conversion),
     and every polygon the Delta declares must lie inside it. terrain.sculpt: the support polygon of its strokes buffered by locality_margin_m (the same
     functions the compile uses: ops.sculpt, ops.sculpt.support_local). Producers without a layer-recomputable region (test, rules until V6) only get (1).
Producer-parameter schema (what the verifier needs from a producer): `LAYER_PRODUCERS[name] = fn(layer_text, r1) -> shapely polygon (local ENU metres)`.
`check` returns a list of problem strings; a non-empty list is a DELTA_INVALID refusal."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import shapely

from .. import canon

SLACK_M = 0.02                  # the declared polygon is integer millimetres and the producer's margin is rounded: 2 cm of slack, never more


def layer_digest(layer_bytes: bytes) -> str:
    return "sha256:" + hashlib.sha256(layer_bytes).hexdigest()


def parse_layer(layer_bytes: bytes):
    """-> (header line, [op dict]); strict JSON lines"""
    lines = [ln for ln in layer_bytes.decode("utf-8").splitlines() if ln.strip()]
    if not lines:
        raise ValueError("empty ops document")
    return json.loads(lines[0]), [json.loads(x) for x in lines[1:]]


def _switch_on(P) -> bool:
    from ..real import terrain as T
    return T.sculpt_enabled(P)                   # TERRAIN-ON: the compile's own rule (absent = on), never a copy of it


def sculpt_region(layer_bytes: bytes, r1):
    """terrain.sculpt: the union of the stroke supports buffered by the compile's own locality margin, in the release's local ENU frame (metres)"""
    from ..coordinates import LocalFrame
    from ..ops import sculpt as SC
    from ..real import geodesy, terrain as T
    _, ops = parse_layer(layer_bytes)
    strokes = [o for o in ops if o.get("op") == "terrain.sculpt"]
    cfg = r1.manifest["config"]
    P = cfg["params"]
    if not _switch_on(P):                        # L-E: the compile applies a stroke only under the region switch; without it nothing may move
        return shapely.Polygon()
    cell, extra = int(P["drape_cell_mm"]), T.sculpt_reach_mm(P)
    conv = geodesy.converter_for_region(cfg)                      # the manifest's config is the region projection the compile used (crs, vertical, profile)
    frame = LocalFrame.from_record(r1.frame_record)
    poly = SC.support_local(conv, frame, SC.support_polygon(strokes, cell), SC.locality_margin_m(cell, extra))
    return poly.buffer(SLACK_M)


LAYER_PRODUCERS = {"terrain.sculpt": sculpt_region}


def _poly_m(poly_mm):
    from .delta import geom_m
    return geom_m(poly_mm)


def check(delta, r1, layer_bytes) -> list:
    """problems with the Delta's ceiling that need the layer (empty list = fine)"""
    name = delta.producer["name"]
    probs = []
    if layer_bytes is not None and layer_digest(layer_bytes) != delta.layer:
        probs.append(f"the layer ops given hash to {layer_digest(layer_bytes)}, but Delta.layer is {delta.layer}")
    fn = LAYER_PRODUCERS.get(name)
    if not delta.entries:
        return probs
    if layer_bytes is None:
        if name == "test":                                          # the env-guarded unit-test producer has no layer
            return probs
        probs.append(f"producer {name}: a non-empty Delta needs the layer ops (--layer-ops FILE): its baseline_ops and (where it has one) its region are recomputed from them; "
                     f"a Delta alone cannot set its own region or its own baseline")
        return probs
    if fn is None:                                                  # L-F: no recomputable region, but the baseline binding (binding_violations) still ran on these bytes
        return probs
    try:
        region = fn(layer_bytes, r1)
    except Exception as e:                                          # noqa: BLE001 fail closed
        probs.append(f"producer {name}: the region cannot be recomputed from the layer ({type(e).__name__}: {e})")
        return probs
    for i, e in enumerate(delta.entries):
        polys = []
        if "polygon_mm" in e.selector:
            polys.append(("selector polygon", e.selector["polygon_mm"]))
        if "region_mm" in e.params:
            polys.append(("law region", e.params["region_mm"]))
        for what, p in polys:
            if not shapely.covers(region, _poly_m(p)):
                probs.append(f"entry {i}: the {what} is not inside the region recomputed from the layer ops (support of its strokes + the locality margin)")
    return probs
