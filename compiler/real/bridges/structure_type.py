"""The only place a structure type / movable flag is decided (DESIGN_BRG2 I1, section 4).

classify(inventory=[...], signatures=..., density_gate=...) -> decision dict:
  structure_type, structure_type_basis, structure_type_source, movable (+basis/source), hint, conflicts, trace.
Inventory items: {"system": "nvdb"|"osm"|"rws_gar", "field": ..., "value": raw string, "record_id": ...,
                  "licence": facts.lic(...), "scope": "whole"|"part", "coverage": 0..1 (parts only)}.
Signatures (summary of above-deck evidence; produced by a future point-cloud stage or synthesized in tests):
  {"towers": [{"height_above_deck_m", "n_points", "residual_m"}],
   "catenaries": [{"n_points", "residual_m", "continues_beyond_deck_m", "terminates_at_tower", "both_sides"}],
   "stay_families": [{"n_lines", "n_points", "converge_to_tower", "continues_beyond_deck_m", "both_sides"}],
   "ribs": [{"rise_m", "length_m", "n_points", "residual_m", "height_above_deck_m"}],
   "lattice": {"panels", "diagonals", "chords", "continues_beyond_deck_m"} | None}
"""
from __future__ import annotations

from .density import L1_DEFAULT, L1_ONLY, TYPE_CLAIM
from .params import PARAMS

TYPES = ("slab", "girder", "box_girder", "truss", "arch", "cable_stayed", "suspension", "cantilever", "culvert",
         "portal_lid", "retaining", "unknown")
MOVABLE = ("none", "bascule", "lift", "swing", "other", "unknown")

# exact code-list matches only (anything else -> no claim). NVDB: name before " (code)".
NVDB_BYGGVERKSTYPE = {"Kassebru": "box_girder", "Platebru": "slab", "Bjelkebru": "girder", "Kulvert": "culvert",
                      "Tunnelportal": "portal_lid", "Støttemur": "retaining", "Stottemur": "retaining"}
OSM_STRUCTURE = {"beam": "girder", "arch": "arch", "truss": "truss", "suspension": "suspension",
                 "cable-stayed": "cable_stayed", "humpback": "slab", "clapper": "slab"}
OSM_MOVABLE = {"bascule": "bascule", "lift": "lift", "swing": "swing", "drawbridge": "other",
               "transporter": "other", "retractable": "other", "submersible": "other", "tilt": "other",
               "no": "none"}
GAR_TYPE = {"Duiker": "culvert"}                       # Vaste brug / Brug / Viaduct / Loopbrug: no load path
GAR_MOVABLE = {"Vaste brug": "none", "Ophaalbrug": "bascule", "Basculebrug": "bascule", "Hefbrug": "lift",
               "Draaibrug": "swing", "Beweegbare brug": "other"}
BGT_MOVABLE = {"false": "none", "true": "other"}      # overbrugging_is_beweegbaar (IMGeo boolean)
PRECEDENCE = {"nvdb": 0, "rws_gar": 0, "bgt": 0, "osm": 1, "lidar": 2}     # lower wins; equal-rank disagreement -> unknown


def map_inventory(item):
    """-> (structure_type or None, movable or None) from one inventory item, by exact code-list match."""
    sysm, field, raw = item["system"], item["field"], str(item.get("value") or "").strip()
    if sysm == "nvdb" and field == "Byggverkstype":
        return NVDB_BYGGVERKSTYPE.get(raw.split(" (")[0].strip()), None
    if sysm == "osm" and field == "bridge:structure":
        return OSM_STRUCTURE.get(raw), None
    if sysm == "osm" and field == "bridge:movable":
        return None, OSM_MOVABLE.get(raw)
    if sysm == "rws_gar" and field == "type":
        return GAR_TYPE.get(raw), GAR_MOVABLE.get(raw)
    if sysm == "bgt" and field == "overbrugging_is_beweegbaar":
        return None, BGT_MOVABLE.get(raw.lower())
    return None, None


def _line_ok(x, why, P):
    if x.get("continues_beyond_deck_m", 0.0) > P["powerline_max_continuation_m"]:
        why.append("rejected: continues %.1f m beyond the deck (power-line look-alike)" % x["continues_beyond_deck_m"])
        return False
    if not x.get("terminates_at_tower", x.get("converge_to_tower", False)):
        why.append("rejected: does not terminate at a tower")
        return False
    if not x.get("both_sides", False):
        why.append("rejected: one-sided (no cross-bridge consistency)")
        return False
    if x.get("n_points", 0) < P["sig_min_points"]:
        why.append("rejected: %d < %d support points" % (x.get("n_points", 0), P["sig_min_points"]))
        return False
    if x.get("residual_m", 0.0) > P["sig_max_residual_m"]:
        why.append("rejected: residual %.2f m" % x["residual_m"])
        return False
    return True


def signature_types(sig, P=PARAMS):
    """-> (set of whitelisted types supported by the signature summary, trace list). Never returns slab/girder/box."""
    if not sig:
        return set(), ["no above-deck signature"]
    trace, out = [], set()
    towers = [t for t in sig.get("towers", []) if t.get("height_above_deck_m", 0) >= P["tower_min_height_m"]
              and t.get("n_points", 0) >= P["sig_min_points"]]
    trace.append("towers accepted: %d" % len(towers))
    cats = [c for c in sig.get("catenaries", []) if _line_ok(c, trace, P)]
    stays = [s for s in sig.get("stay_families", []) if s.get("n_lines", 0) >= P["stay_min_lines"] and _line_ok(s, trace, P)]
    ribs = [r for r in sig.get("ribs", []) if r.get("rise_m", 0) >= P["rib_min_rise_m"]
            and r.get("length_m", 0) >= P["rib_min_length_m"] and r.get("n_points", 0) >= P["sig_min_points"]
            and r.get("residual_m", 1e9) <= P["sig_max_residual_m"]
            and r.get("height_above_deck_m", 0) >= P["sig_min_height_above_deck_m"]]
    lat = sig.get("lattice") or {}
    if towers and cats:
        out.add("suspension")
    if towers and len(stays) >= P["stay_min_families"]:
        out.add("cable_stayed")
    if ribs:
        out.add("arch")
    if lat:
        if lat.get("continues_beyond_deck_m", 0) > P["powerline_max_continuation_m"]:
            trace.append("lattice rejected: continues beyond the deck")
        elif lat.get("panels", 0) >= P["truss_min_panels"] and lat.get("diagonals") and lat.get("chords", 0) >= 2:
            out.add("truss")
        else:
            trace.append("lattice rejected: needs >= %d panels with diagonals and 2 chords" % P["truss_min_panels"])
    trace.append("catenaries %d, stay families %d, ribs %d accepted" % (len(cats), len(stays), len(ribs)))
    return out, trace


def classify(inventory=(), signatures=None, density_gate=None, signature_source="lidar-signature@1"):
    gate = (density_gate or {"gate": L1_ONLY, "reason": "no_point_cloud"})
    trace, conflicts = [], []
    claims_t, claims_m = [], []          # (rank, system, value, item)
    for it in sorted(inventory, key=lambda i: (PRECEDENCE[i["system"]], i["system"], i["field"], str(i.get("record_id")))):
        t, m = map_inventory(it)
        trace.append("inventory %s.%s=%r -> type %s, movable %s" % (it["system"], it["field"], it.get("value"), t, m))
        if t:
            claims_t.append((PRECEDENCE[it["system"]], it["system"], t, it))
        if m:
            if it.get("scope", "whole") == "part" and it.get("coverage", 0.0) < PARAMS["movable_min_coverage"]:
                trace.append("movable %r from part polygons covers %.0f %% < %.0f %%: not promoted" % (
                    m, 100 * it.get("coverage", 0.0), 100 * PARAMS["movable_min_coverage"]))
            else:
                claims_m.append((PRECEDENCE[it["system"]], it["system"], m, it))
    sig_types, sig_trace = signature_types(signatures)
    trace += ["signature: " + s for s in sig_trace]
    hint = None
    if sig_types:
        if gate["gate"] == L1_ONLY:
            trace.append("signature ignored: gate %s (%s)" % (gate["gate"], gate.get("reason")))
        elif len(sig_types) > 1:
            hint = {"types": sorted(sig_types), "status": "hybrid_or_ambiguous"}
            trace.append("signature hybrid %s -> unknown" % sorted(sig_types))
        elif gate["gate"] == L1_DEFAULT:
            hint = {"types": sorted(sig_types), "status": "hint_only_below_type_claim_density"}
        elif gate["gate"] == TYPE_CLAIM:
            claims_t.append((PRECEDENCE["lidar"], "lidar", next(iter(sig_types)), {"record_id": signature_source}))
    out = {"structure_type": "unknown", "structure_type_basis": "unknown", "structure_type_source": None,
           "movable": "unknown", "movable_basis": "unknown", "movable_source": None, "hint": hint,
           "density_gate": gate, "conflicts": conflicts, "trace": trace}
    for key, claims in (("structure_type", claims_t), ("movable", claims_m)):
        vals = sorted({c[2] for c in claims})
        if len(vals) > 1:
            conflicts.append({"property": key, "sources": sorted("%s:%s=%s" % (c[1], c[3].get("record_id"), c[2])
                                                                  for c in claims),
                              "resolution": None})
        if not claims:
            continue
        best_rank = min(c[0] for c in claims)
        top = sorted({c[2] for c in claims if c[0] == best_rank})
        if len(top) > 1:
            conflicts[-1]["resolution"] = "equal-precedence sources disagree -> unknown"
            continue
        win = next(c for c in claims if c[0] == best_rank)
        if len(vals) > 1:
            conflicts[-1]["resolution"] = "precedence %s (national inventory > OSM > LiDAR signature)" % win[1]
        src = "%s:%s %s=%r" % (win[1], win[3].get("record_id"), win[3].get("field", "signature"), win[3].get("value", win[2]))
        out[key] = win[2]
        out[key + "_basis"] = "inferred" if win[1] == "lidar" else "measured"
        out[key + "_source"] = src
        out[key + "_licence"] = win[3].get("licence")
        out[key + "_evidence"] = "lidar_signature" if win[1] == "lidar" else "inventory"
    return out
