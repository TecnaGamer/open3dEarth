"""BRG-1-compatible record assembly + the BRG-2 validator (DESIGN_BRG2 sections 1-6).

build(...) returns a record that satisfies the BRG-1 contract shape (compiler/tests/test_brg1.check_record) plus a
`brg2` extension. validate_brg2(record) -> list of violations (empty = valid); it never repairs a record.
"""
from __future__ import annotations

from . import clearance as clr
from .density import TYPE_CLAIM
from .facts import RULE_LIC, check_fact, fact, licence_summary, unknown
from .params import PARAMS, PARAMS_VERSION

EXPOSED_TYPES = ("suspension", "cable_stayed", "arch", "truss")
SCHEMA = "brg2-record@1"


def _support_property(sol, licence):
    sup = sol.get("supports", []) if sol else []
    if not sol or sol.get("status") != "solved":
        return unknown("solver status %s" % (sol or {}).get("status"))
    if not sup:
        if sol.get("supports_complete"):
            return fact([], "inferred", "%s: single span (no interior support)" % sol["solver"], licence)
        return unknown("no interior support with evidence; completeness unknown")
    if not sol.get("supports_complete") or any(s["basis"] == "unknown" for s in sup):
        return unknown("%d of %d supports unknown; complete=%s" % (sum(s["basis"] == "unknown" for s in sup), len(sup),
                                                                  sol.get("supports_complete")))
    basis = "measured" if all(s["basis"] == "measured" for s in sup) else "inferred"
    return fact([s["value"] for s in sup], basis, "%s (per-support bases in brg2.supports)" % sol["solver"], licence)


def build(structure_id, carried, decision, density_meas, density_gate, support_solution, clearance_records,
          properties, form="unknown", carries="road", crossed=(), support_licence=None, extra=None):
    props = dict(properties)
    props["support_positions_s_m"] = _support_property(support_solution, support_licence)
    if support_solution and support_solution.get("status") == "solved" and props["support_positions_s_m"]["basis"] != "unknown":
        props["span_lengths_m"] = fact(support_solution["spans_best_m"], "inferred",
                                       "%s best layout" % support_solution["solver"], support_licence)
    else:
        props.setdefault("span_lengths_m", unknown("supports unknown"))
    smin = clr.static_minimum(clearance_records)
    props["clearance_min_m"] = (fact(smin["value_m"], smin["basis"], smin["source"], smin["licence"],
                                     kind=smin["kind"]) if smin else unknown("no static clearance with reference"))
    elements = [{"element_id": "top", "role": "deck_top", "content_class": "PHYSICAL", "collision": True,
                 "basis": "measured" if carried else "unknown"},
                {"element_id": "slab", "role": "slab", "content_class": "PHYSICAL", "collision": True,
                 "basis": "procedural"}]
    level = "L1" if carried else "L0"
    sp = props["support_positions_s_m"]
    if (carried and sp["basis"] in ("measured", "inferred") and support_solution.get("supports_complete")
            and sp["value"]):
        level = "L2"
        elements += [{"element_id": "abut-0", "role": "abutment", "content_class": "PHYSICAL", "collision": True,
                      "basis": "inferred"},
                     {"element_id": "abut-1", "role": "abutment", "content_class": "PHYSICAL", "collision": True,
                      "basis": "inferred"}]
        elements += [{"element_id": "pier-%d" % s["k"], "role": "pier", "content_class": "PHYSICAL",
                      "collision": True, "basis": s["basis"]} for s in support_solution["supports"]]
    conflicts = list(decision.get("conflicts", [])) + list((extra or {}).pop("conflicts", []))
    rec = {"schema": SCHEMA, "structure_id": structure_id,
           "structure_type": decision["structure_type"], "structure_type_basis": decision["structure_type_basis"],
           "structure_type_source": decision.get("structure_type_source"),
           "movable": decision["movable"], "form": form, "carries": carries, "quality_level": level,
           "properties": props, "elements": elements, "carried": list(carried), "crossed": list(crossed),
           "conflicts": conflicts}
    rec["brg2"] = {"params_version": PARAMS_VERSION, "density": density_meas, "density_gate": density_gate,
                   "type_decision": {k: decision.get(k) for k in ("structure_type_evidence", "structure_type_licence",
                                                                 "movable_basis", "movable_source", "movable_licence",
                                                                 "hint", "trace")},
                   "supports": support_solution, "clearance": list(clearance_records)}
    rec["brg2"].update(extra or {})
    facts = [("properties." + k, v) for k, v in props.items()]
    if rec["structure_type_basis"] != "unknown":
        facts.append(("structure_type", {"value": rec["structure_type"], "basis": rec["structure_type_basis"],
                                         "licence": decision.get("structure_type_licence")}))
    if decision.get("movable_basis", "unknown") != "unknown":
        facts.append(("movable", {"value": rec["movable"], "basis": decision["movable_basis"],
                                  "licence": decision.get("movable_licence")}))
    rec["brg2"]["licence_summary"] = licence_summary(facts)
    return rec


def validate_brg2(rec):
    v = []
    b = rec.get("brg2") or {}
    for k, f in (rec.get("properties") or {}).items():
        v += check_fact(f, "properties." + k)
    # B2 type
    t, tb = rec.get("structure_type"), rec.get("structure_type_basis")
    td = b.get("type_decision") or {}
    if (t == "unknown") != (tb == "unknown"):
        v.append("B2 type/basis mismatch (%s/%s)" % (t, tb))
    if tb == "procedural":
        v.append("B2 procedural structure type")
    if tb not in (None, "unknown"):
        if not rec.get("structure_type_source"):
            v.append("B2 type without source")
        if td.get("structure_type_evidence") == "lidar_signature":
            if t not in EXPOSED_TYPES:
                v.append("B2 %s inferred from a LiDAR signature (only exposed systems may be)" % t)
            if (b.get("density_gate") or {}).get("gate") != TYPE_CLAIM:
                v.append("B3 LiDAR type claimed below the type-claim density gate")
        elif td.get("structure_type_evidence") == "inventory":
            if not td.get("structure_type_licence"):
                v.append("B5 inventory type without licence metadata")
        else:
            v.append("B2 type evidence %r unknown" % td.get("structure_type_evidence"))
    # B3 density reported
    g = b.get("density_gate")
    if not g or "gate" not in g:
        v.append("B3 density gate missing")
    elif g.get("effective_pts_m2") is not None and (b.get("density") or {}).get("effective_pts_m2") != g["effective_pts_m2"]:
        v.append("B3 density gate does not match the measured density")
    # B4 supports
    sol = b.get("supports") or {}
    sp = (rec.get("properties") or {}).get("support_positions_s_m", {})
    fb = [tuple(x[:2]) for x in (sol.get("inputs") or {}).get("forbidden", [])]
    Mb = (sol.get("inputs") or {}).get("longest_span_band_m")
    for s in sol.get("supports", []):
        w = "support k=%s" % s.get("k")
        if s["basis"] not in ("measured", "inferred", "unknown"):
            v.append("B4 %s basis %r (supports are never procedural)" % (w, s["basis"]))
        if (s["basis"] == "unknown") != (s.get("value") is None):
            v.append("B4 %s unknown <=> null violated" % w)
        if s["basis"] == "measured" and not str(s.get("source", "")).startswith("stable vertical return"):
            v.append("B4 %s measured without a stable vertical return" % w)
        if s["basis"] == "inferred":
            lo, hi = s["interval"]
            if hi - lo > PARAMS["inferred_max_width_m"] + 1e-9 or not (lo - 1e-9 <= s["value"] <= hi + 1e-9):
                v.append("B4 %s inferred with a wide interval or value outside it" % w)
        x = s.get("value")
        if x is not None and any(a - 1e-9 <= x <= c + 1e-9 for a, c in fb):
            v.append("B4 %s inside a forbidden interval" % w)
    if sol.get("status") == "solved" and Mb and sol.get("spans_best_m"):
        if max(sol["spans_best_m"]) > Mb[1] + 1e-6:
            v.append("B4 best layout has a span above the longest-span band")
    if sp.get("basis") in ("measured", "inferred") and sp.get("value"):
        if not sol.get("supports_complete") or any(s["basis"] == "unknown" for s in sol.get("supports", [])):
            v.append("B4 support_positions claimed while supports are incomplete or unknown")
    # R2b level
    if rec.get("quality_level") in ("L2", "L3", "L4") and not sol.get("supports_complete"):
        v.append("R2b %s claimed without complete supports" % rec.get("quality_level"))
    # B6 clearance
    for i, c in enumerate(b.get("clearance", [])):
        v += clr.check(c, "clearance[%d]" % i)
    cm = (rec.get("properties") or {}).get("clearance_min_m", {})
    if cm.get("basis", "unknown") != "unknown":
        sm = clr.static_minimum(b.get("clearance", []))
        if sm is None or sm["value_m"] != cm.get("value"):
            v.append("B6 clearance_min_m is not the static minimum of valid clearance records")
    # B7 licence summary
    ls = b.get("licence_summary")
    if not ls:
        v.append("B7 licence summary missing")
    return v


__all__ = ["build", "validate_brg2", "RULE_LIC"]
