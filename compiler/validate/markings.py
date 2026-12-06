"""MARKINGS (INT-3): judges the delivered markings.json of a release (compiler/real/DESIGN_INT3.md).

Product absent: if the manifest config does not enable derived_products.markings, the ONE subcheck markings_product is
NOT_CHECKED and classified OPTIONAL_PRODUCT_ABSENT (report.py: a distinct list; it neither fails nor makes the run
incomplete). Enabled but absent, or present but not enabled: FAIL.

Geometry subchecks reuse the independent MARK-1/MARK-2 checker (compiler/real/markings/check.py: own grid-hash surface
locator over the DELIVERED features, own re-projection on the product's published reference lines); tolerances are
check.TOL, never tuned here:
  on_surface (|dz| <= 2 mm at every draped vertex + midpoint), inside_road (<= 2000 mm2 per run outside the carrying
  surface union closed by 5 mm), direction, overlap (<= 100 mm2; z-aware: stacked surfaces >= 100 mm apart are not an
  overlap), continuity, zones, phase_joins, boundary_state, provenance.
Release-integration subchecks (this module):
  binding       product frame == manifest frame; product inputs['features.arrow'] == the manifest features digest
  attachment    every marking names >= 1 carrier; carriers exist in features.arrow and have a road-surface class;
                every run's surface features are carriers; surface_keys are the carriers' external keys
  gate_neutral  no marking ID is a feature ID or a collision surface; no feature of a marking class exists
  value_labels  M3-R-05 verified-values rule: no value field (width, pattern, colour, edge_offset, length) of a
                non-observed marking claims OBSERVED; every value label is '<evidence>/<flag>' with a known flag;
                value_status == parsed labels; values_verified iff every flag is VERIFIED-PRIMARY; evidence_class
                observed iff provenance observed."""
from __future__ import annotations

import collections
import json
from pathlib import Path

from .. import product_formats as pf
from ..real.markings import conventions as C
from ..real.markings.check import run as markings_check
from ..real.markings.product import MarkingsFormatError, decode as markings_decode
from .report import FAIL, NOT_CHECKED, PASS, finding, sub

CHECK_ID = "markings"
CHECK_VERSION = "o3e-validate-markings@1"
POLICY_FIELDS = ()
PRODUCT = "markings.json"
CONFIG_KEY = "markings"
CARRIER_CLASSES = frozenset({"road", "footway", "bridge_structure", "tunnel_road", "deck_surface"})
VALUE_FIELDS = ("width", "pattern", "colour", "edge_offset", "length")
FLAGS = frozenset({"VERIFIED-PRIMARY", "REPORTED-UNVERIFIED", "DEDUCED-DEFAULT", "MEASURED-ONE-ROAD", "UNKNOWN"})
GEOMETRY = ("on_surface", "inside_road", "direction", "overlap", "continuity", "zones", "phase_joins",
            "boundary_state", "provenance")


def product_state(scene, product, config_key):
    """(enabled, present, subcheck-or-None). The subcheck is returned when nothing else can be judged."""
    digests = scene.meta.get("digests") or {}
    cfg = (scene.meta.get("config") or {}).get("derived_products") or {}
    enabled, present = config_key in cfg, product in digests
    sid = f"{CHECK_ID if product == PRODUCT else 'bridge_records'}_product"
    if not enabled and not present:
        return enabled, present, sub(sid, NOT_CHECKED, reason=f"optional product {product} not enabled in this "
                                                              f"release (manifest config.derived_products)")
    if enabled and not present:
        return enabled, present, sub(sid, FAIL, findings=[finding([], problem=f"{product} enabled but not delivered")])
    if present and not enabled:
        return enabled, present, sub(sid, FAIL, findings=[finding([], problem=f"{product} delivered but not enabled "
                                                                              "(no identity in manifest config)")])
    return enabled, present, None


def _labels(ev):
    out = {}
    for f in VALUE_FIELDS:
        if f in ev and ev[f]:
            out[f] = sorted(str(ev[f]).split("+"))
    return out


INFERRED_PROVENANCE = frozenset({"rule-derived", "geometrically-inferred"})   # what THIS generator may emit


def _required_fields(m):
    """Value fields a marking EMITS (each needs a label). width and colour are always emitted; pattern with a pattern
    object; edge_offset by edge lines; length by arrows."""
    req = ["width", "colour"]
    if "pattern" in m:
        req.append("pattern")
    if m["type"] == "edge_line":
        req.append("edge_offset")
    if m["type"] == "arrow":
        req.append("length")
    return req


def _emitted(m, field):
    """The value the marking emits for a field, in the registry's value shape (None: not value-bound)."""
    if field == "width":
        return m["width_mm"]
    if field == "colour":
        return m["colour_class"]
    if field == "pattern":
        p = m.get("pattern") or {}
        return [p.get("line_mm"), p.get("gap_mm")] if p.get("kind") == "dashed" else p.get("kind")
    return None


def value_label_problems(m):
    """INT-3b F1 (M3-R-05), ONE rule set for one marking row. Provenance is judged against records the release
    identifies (the conventions registry, digest-bound in markings_binding), not against fields of the same row:
      - this generator emits INFERRED paint only: provenance in rule-derived|geometrically-inferred, evidence_class
        inferred, confirms_topology false;
      - every emitted value field has a label; every non-ESTIMATE item is a label of a registry record, and a single
        item for width/colour/pattern is the label of a record whose value EQUALS the emitted value;
      - value_status == parsed labels; values_verified iff every item is VERIFIED-PRIMARY; no OBSERVED value."""
    out = []
    ev = m.get("evidence") or {}
    st = _labels(ev)
    if m.get("provenance") not in INFERRED_PROVENANCE:
        out.append(f"provenance {m.get('provenance')!r}: generated paint must be rule-derived|geometrically-inferred")
    if m.get("evidence_class") != "inferred":
        out.append(f"evidence_class {m.get('evidence_class')!r}: generated paint is inferred")
    if m.get("confirms_topology") is not False:
        out.append("confirms_topology must be false for inferred paint")
    if m.get("value_status") != st:
        out.append("value_status != evidence labels")
    for f in _required_fields(m):
        if f not in st:
            out.append(f"emitted value {f} has no evidence label")
    items = [it for v in st.values() for it in v]
    for f, v in st.items():
        for it in v:
            evc, flag, path = C.parse_label(it)
            if evc.startswith("OBSERVED"):
                out.append(f"{f}: value claims OBSERVED on non-observed paint")
            elif evc == "ESTIMATE":
                if path is not None:
                    out.append(f"{f}: ESTIMATE item {it!r} names a registry record")
            elif evc not in ("PUBLISHED", "MEASURED") or flag not in FLAGS:
                out.append(f"{f}: unknown value label {it!r}")
            else:
                rec = C.resolve(path) if path else None
                if rec is None:
                    out.append(f"{f}: label {it!r} names no record of the conventions registry")
                elif (rec["evidence"], rec["verified"]) != (evc, flag):
                    out.append(f"{f}: label {it!r} disagrees with its registry record "
                               f"({rec['evidence']}/{rec['verified']})")
                elif len(v) == 1 and _emitted(m, f) is not None and rec["value"] != _emitted(m, f):
                    out.append(f"{f}: registry record {path} holds {rec['value']!r}, marking emits {_emitted(m, f)!r}")
    want = bool(items) and all(C.parse_label(it)[1] == "VERIFIED-PRIMARY" for it in items)
    if bool(m.get("values_verified")) != want:
        out.append("values_verified inconsistent with labels")
    return out


def run(scene, policy):
    enabled, present, early = product_state(scene, PRODUCT, CONFIG_KEY)
    if early is not None:
        return [early]
    rel = Path(scene.meta["release_dir"])
    subs = [sub("markings_product", PASS, measured={"bytes": (rel / PRODUCT).stat().st_size})]
    try:
        doc = markings_decode((rel / PRODUCT).read_bytes())
    except (MarkingsFormatError, ValueError, KeyError, TypeError, AttributeError) as e:
        return subs + [sub("markings_schema", FAIL, findings=[finding([], problem=str(e))])]
    if doc["schema_version"] < 2:
        return subs + [sub("markings_schema", FAIL, findings=[finding([], problem="release markings must be v2")])]
    subs.append(sub("markings_schema", PASS, measured={"schema_version": doc["schema_version"],
                                                       "markings": len(doc["markings"])}))
    # ---- binding
    bf = []
    if doc["frame"] != scene.meta.get("frame_digest"):
        bf.append(finding([], problem="frame differs from manifest", product=doc["frame"]))
    if doc["frame_record"] != scene.meta.get("frame_record"):          # geometry decodes with THIS record
        bf.append(finding([], problem="frame_record differs from the manifest frame record"))
    if doc["conventions"].get("digest") != C.digest() or doc["conventions"].get("version") != C.VERSION:
        bf.append(finding([], problem="conventions registry differs from the one this validator identifies",
                          product=doc["conventions"].get("digest")))
    feat_name = scene.meta.get("feature_product", "features.arrow")
    if doc["inputs"].get("features.arrow") != (scene.meta.get("digests") or {}).get(feat_name):
        bf.append(finding([], problem="markings derived from another features product",
                          product=doc["inputs"].get("features.arrow")))
    subs.append(sub("markings_binding", FAIL if bf else PASS, findings=bf,
                    measured={"conventions": doc.get("conventions", {}).get("version")}))
    # ---- attachment + gate neutrality (against the delivered features / collision of THIS release)
    fid_idx = {f: i for i, f in enumerate(scene.fids)}
    af, carriers = [], set()
    for m in doc["markings"]:
        sup = m["support_features"]
        if not sup:
            af.append(finding([], marking=m["marking_id"], problem="no carrier"))
            continue
        keys = set()
        for f in sup:
            i = fid_idx.get(f)
            if i is None:
                af.append(finding([f], marking=m["marking_id"], problem="carrier not in features.arrow"))
                continue
            if scene.cls[i] not in CARRIER_CLASSES:
                af.append(finding([f], marking=m["marking_id"], problem=f"carrier class {scene.cls[i]}"))
            keys |= {tuple(k) for k in scene.ext[i]}
            carriers.add(f)
        for p in m["pieces"]:
            for q, rs in zip(p["runs_q"], p["run_surface_features"]):
                if q and not rs:                                  # INT-3b F4: every nonempty run has a carrier
                    af.append(finding([], marking=m["marking_id"], problem="nonempty run without a carrier",
                                      piece=p["part_id"]))
                if not set(rs) <= set(sup):
                    af.append(finding(rs, marking=m["marking_id"], problem="run surface is not a declared carrier"))
        if not {tuple(k) for k in m["surface_keys"]} <= keys:
            af.append(finding(sup, marking=m["marking_id"], problem="surface_keys not carried by the carriers"))
    subs.append(sub("markings_attachment", FAIL if af else PASS, findings=af,
                    measured={"carriers": len(carriers), "markings": len(doc["markings"])}))
    mids = {m["marking_id"] for m in doc["markings"]}
    gf = [finding([f], problem="feature id collides with a marking id") for f in scene.fids if f in mids]
    gf += [finding([f], problem=f"feature of marking class {c}") for f, c in zip(scene.fids, scene.cls)
           if "marking" in str(c)]
    subs.append(sub("markings_gate_neutral", FAIL if gf else PASS, findings=gf,
                    measured={"content_class": doc.get("content_class")}))
    # ---- M3-R-05 value labels (rules: value_label_problems)
    vf, flags = [], collections.Counter()
    for m in doc["markings"]:
        for pr in value_label_problems(m):
            vf.append(finding([], marking=m["marking_id"], problem=pr))
        for v in _labels(m.get("evidence") or {}).values():
            for it in v:
                fl = C.parse_label(it)[1]
                flags[fl if fl in FLAGS else "ESTIMATE"] += 1
    subs.append(sub("markings_value_labels", FAIL if vf else PASS, findings=vf,
                    measured={"value_label_flags": dict(sorted(flags.items())),
                              "markings_values_verified": sum(1 for m in doc["markings"] if m.get("values_verified"))}))
    # ---- geometry (independent checker on the delivered features)
    try:
        chk = markings_check(doc, delivered_features(rel))
    except Exception as e:                       # noqa: BLE001 - fail closed: a product the checker cannot judge FAILs
        return subs + [sub("markings_geometry", FAIL, findings=[finding([], problem=f"checker aborted on the product: "
                                                                                    f"{type(e).__name__}: {e}")])]
    for name in GEOMETRY:
        r = chk[name]
        meas = {"checked": r["checked"], "fail": r["fail"]}
        if "stacked_pairs" in r:
            meas["stacked_pairs_not_overlap"] = r["stacked_pairs"]
        subs.append(sub(f"markings_{name}", FAIL if r["fail"] else (PASS if r["checked"] else NOT_CHECKED),
                        measured=meas, findings=[finding([], marking=w[0], problem=w[1], value=_j(w[2]))
                                                 for w in r["worst"]],
                        policy={k: v for k, v in chk["tolerances"].items()}))
    subs[-1]["measured"]["report_only"] = _j(chk.get("measurements", {}))
    return subs


def delivered_features(rel):
    """Decoded features of the release (the product the markings must sit on)."""
    _, fdec = pf.find_features(rel)
    return fdec["features"]


def _j(v):
    return json.loads(json.dumps(v, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
