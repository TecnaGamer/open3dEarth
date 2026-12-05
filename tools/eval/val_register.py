#!/usr/bin/env python
"""VAL-2 (register): regenerate docs/VALIDATION_REGISTER_INT1.md from validate reports.  Read-only on everything but --out.

    PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python
    $PY -I -B tools/eval/val_register.py [--out docs/VALIDATION_REGISTER_INT1.md] \
        [--current tag=path ...] [--baseline tag=path ...] [--bbox-json FILE]
    $PY -I -B tools/eval/val_register.py --make-bbox FILE --release tag=RELEASE_DIR [--release ...]

Deterministic (no clock, no randomness, sorted iteration): same reports -> byte-identical output. It never touches
validators or policy; thresholds are read from each report's own `policy` record. Severity (S1..S4) is a triage
RUBRIC of this register (not policy, not a pass/fail criterion): it ranks FAILs, it never turns one into a pass.

Everything under "<!-- MANUAL-BELOW -->" in an existing --out file is preserved verbatim on regeneration (hand-written
analysis, LOCAL-MEASURED confirmations). `--make-bbox` is the only mode that imports compiler code (read-only
validator loader) to write per-feature plan bounding boxes (local metres) used for named extents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, OrderedDict
from pathlib import Path

DATA = Path("/home/tecnagamer/open3dearth-data/out")
REPO = Path(__file__).resolve().parents[2]
DEFAULT_CURRENT = OrderedDict([
    ("rot_int", DATA / "int1/raw/rot_int_validate.validate_report.json"),
    ("ber_int", DATA / "int1/raw/ber_int_validate.validate_report.json"),
    ("rot_kerbs", DATA / "int1/raw/rot_kerbs_validate.validate_report.json"),
])
DEFAULT_BASELINE = OrderedDict([
    ("rot_m3t3", DATA / "m3t3/reports/rotterdam_build.json"),
    ("ber_m3t3", DATA / "m3t3/reports/bergen_build.json"),
])
# which baseline each current release is compared with ("rot_kerbs" is also compared with the integrated build)
BASE_OF = {"rot_int": ["rot_m3t3"], "ber_int": ["ber_m3t3"], "rot_kerbs": ["rot_m3t3", "rot_int"]}
DEFAULT_BBOX = DATA / "val2reg/feature_bbox.json"
MARKER = "<!-- MANUAL-BELOW -->"

# --------------------------------------------------------------------------------------------------------------------
# Severity rubric (triage ranking only; ESTIMATE; thresholds quoted from the report's own policy where they exist)
# --------------------------------------------------------------------------------------------------------------------
RUBRIC = [
    ("S1", "blocks or corrupts physical simulation on a travel route",
     "a step >= walk_step_max_m (0.25 m) at a traversable joint; a hole/void/ clearance < passage height on a travel "
     "surface; drivable surface steeper than 45 degrees (grade > 1) over a material share of the drivable area; a "
     "route-breaking disconnection"),
    ("S2", "degrades physical fidelity on travel surfaces",
     "step between step_max_m (0.05 m) and walk_step_max_m; grade over the policy limit but < 45 degrees on a small "
     "share; open edges / missing support under travel surfaces; footprint-sized holes away from buildings"),
    ("S3", "local or non-travel geometry defect; small effect on collision",
     "sub-step discontinuities, grade breaks without a step, slivers below a foot-sized hole, building embedding, "
     "mesh-topology defects of a handful of edges, records missing but surfaces present"),
    ("S4", "source-fidelity or bookkeeping finding with no direct physical effect",
     "border slivers < 1 m2, missing footprints already declared out of scope, informational counts"),
]
SEV_ORDER = {"S1": 1, "S2": 2, "S3": 3, "S4": 4, "-": 9}


def _pol(rep, k, d=None):
    return (rep.get("policy") or {}).get(k, d)


# --------------------------------------------------------------------------------------------------------------------
# Headline metrics per subcheck: (label, unit, getter(measured, sub) -> number|None)
# --------------------------------------------------------------------------------------------------------------------
def _k(*path):
    def g(m, s=None):
        x = m
        for p in path:
            if not isinstance(x, dict) or p not in x:
                return None
            x = x[p]
        return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None
    return g


def _share(num, den):
    def g(m, s=None):
        a, b = _k(num)(m), _k(den)(m)
        return None if a is None or not b else 100.0 * a / b
    return g


def _fmax(key):
    def g(m, s):
        v = [f[key] for f in s.get("findings", []) if isinstance(f.get(key), (int, float))]
        return max(v) if v else None
    return g


def _fmin(key):
    def g(m, s):
        v = [f[key] for f in s.get("findings", []) if isinstance(f.get(key), (int, float))]
        return min(v) if v else None
    return g


METRICS = {
    "manifold_edges": [("nonmanifold edges", "edges", _k("nonmanifold_edges"))],
    "orientation_consistency": [("inconsistent edges", "edges", _k("inconsistent_edges"))],
    "ground_holes": [("holes", "n", _k("holes")), ("no-surface area", "m2", _k("holes_no_surface_m2")),
                     ("largest no-surface hole", "m2", _k("largest_no_surface_m2")),
                     ("holes below 1 cm2 floor", "n", _k("holes_below_floor")),
                     ("rings covered by another owner (at grade)", "m2", _k("covered_at_grade_m2"))],
    "ground_under_elevated": [("elevated-only cover", "m2", _k("elevated_only_m2")), ("largest ring", "m2", _k("largest_m2")),
                              ("max cover height", "m", _k("max_height_m"))],
    "road_surface_holes": [("uncovered holes", "n", _k("holes_uncovered")), ("uncovered area", "m2", _k("uncovered_total_m2")),
                           ("holes filled by other owner", "n", _k("holes_filled_by_other_owner"))],
    "bridge_end_steps": [("joints over step", "n", _k("joints_over_step")), ("joints total", "n", _k("joints")),
                         ("joints >= passage clearance", "n", _k("joints_ge_passage_clearance")),
                         ("max step", "m", _k("max_step_m")), ("max grade break", "ratio", _k("max_grade_break"))],
    "road_road_steps": [("joints over grade break", "n", _k("joints_over_grade_break")), ("joints", "n", _k("joints")),
                        ("max step", "m", _k("max_step_m")), ("max grade break", "ratio", _k("max_grade_break"))],
    "elevated_internal_steps": [("joints over step", "n", _k("joints_over_step")),
                                ("joints over grade break", "n", _k("joints_over_grade_break")), ("joints", "n", _k("joints")),
                                ("max step", "m", _k("max_step_m")), ("max grade break", "ratio", _k("max_grade_break"))],
    "elevated_edge_steps": [("joints (measured only)", "n", _k("joints")), ("max step", "m", _k("max_step_m"))],
    "portal_cut_edge_steps": [("joints (measured only)", "n", _k("joints")), ("max step", "m", _k("max_step_m"))],
    "bridge_ends": [("elevated clusters", "n", _k("elevated_clusters")), ("clusters failing", "n", _k("clusters_failing")),
                    ("clusters with gap", "n", _k("clusters_with_gap")), ("floating clusters", "n", _k("floating_clusters")),
                    ("clusters with landing step", "n", _k("clusters_with_landing_step")),
                    ("max end step", "m", _k("max_end_step_m"))],
    "centreline_profile": [("lines failing", "n", _k("lines_failing")), ("lines", "n", _k("centrelines")),
                           ("lines with offset over limit", "n", _k("lines_offset_over_limit")),
                           ("lines with samples off surface", "n", _k("lines_with_samples_off_surface")),
                           ("max offset (listed)", "m", _fmax("max_offset_m")), ("max grade", "ratio", _k("max_grade"))],
    "road_headroom": [("crossings below headroom", "n", _k("below_headroom")), ("crossings", "n", _k("road_crossings")),
                      ("min clearance", "m", _k("min_clearance_m"))],
    "bridge_support": [("bridges", "n", _k("bridges")), ("failing (structural)", "n", _k("failing")),
                       ("max unsupported span", "m", _k("max_unsupported_span_m"))],
    "bridge_support_observation_gap": [("bridges over observed span limit without positions", "n",
                                        _k("bridges_over_observed_span_limit_without_positions"))],
    "bridge_carried_road": [("bridges", "n", _k("bridges")), ("failing", "n", _k("failing"))],
    "buildings_ground": [("checked", "n", _k("checked")), ("sunk", "n", _k("sunk")),
                         ("embed depth p50 (info)", "m", _k("embed_depth_m_info", "p50")),
                         ("embed depth p90 (info)", "m", _k("embed_depth_m_info", "p90")),
                         ("embed depth max (info)", "m", _k("embed_depth_m_info", "max")),
                         ("max sink (listed)", "m", _fmax("sink_m"))],
    "drivable_graph": [("components", "n", _k("components")), ("isolated elevated", "n", _k("isolated_elevated_components")),
                       ("largest component share", "ratio", _k("largest_component_area_share"))],
    "elevated_dead_ends": [("clusters", "n", _k("elevated_clusters")), ("with < 2 exits", "n", _k("with_lt2_exits"))],
    "drivable_slope": [("features over limit", "n", _k("features_over_limit")), ("area over limit", "m2", _k("area_over_limit_m2")),
                       ("share of drivable area over limit", "%", _share("area_over_limit_m2", "drivable_area_m2")),
                       ("max grade", "ratio", _k("max_grade")), ("p99 grade (area weighted)", "ratio", _k("p99_grade_area_weighted"))],
    "elevated_edge_closure": [("features", "n", _k("features")), ("edge needing closure", "m", _k("needs_closure_m")),
                              ("unclosed (failing classes)", "m", _k("unclosed_m")), ("unclosed all classes", "m", _k("unclosed_all_m")),
                              ("max uncovered height", "m", _k("max_uncovered_m"))],
    "overhang_edge_closure": [("features", "n", _k("features")), ("edge needing closure", "m", _k("needs_closure_m")),
                              ("unclosed", "m", _k("unclosed_m")), ("max uncovered height", "m", _k("max_uncovered_m"))],
    "bank_closure": [("features", "n", _k("features")), ("edge needing closure", "m", _k("needs_closure_m")),
                     ("unclosed", "m", _k("unclosed_m")), ("max uncovered height", "m", _k("max_uncovered_m"))],
    "step_edge_closure": [("features", "n", _k("features")), ("edge needing closure", "m", _k("needs_closure_m")),
                          ("unclosed", "m", _k("unclosed_m")), ("max uncovered height", "m", _k("max_uncovered_m"))],
    "void_edges": [("features", "n", _k("features")), ("void length", "m", _k("void_m"))],
    "road_vs_source": [("centreline cover", "ratio", _k("covered_share_total")), ("segments below cover min", "n", _k("segments_below_cover_min")),
                       ("uncovered centreline", "m", _k("uncovered_centreline_m")), ("road beyond reach", "m2", _k("road_area_beyond_reach_m2")),
                       ("class IoU", "ratio", _k("class_iou"))],
    "building_vs_source": [("class IoU", "ratio", _k("class_iou")), ("missing footprints", "n", _k("missing")),
                           ("missing area", "m2", _k("missing_m2")), ("centroid shift max", "m", _k("centroid_shift_untrimmed_m", "max"))],
    "pier_vs_source": [("class IoU", "ratio", _k("class_iou")), ("missing footprints", "n", _k("missing")), ("missing area", "m2", _k("missing_m2"))],
    "water_vs_source": [("class IoU", "ratio", _k("class_iou"))],
    "domain_coverage": [("border slivers", "n", _k("pieces")), ("border uncovered", "m2", _k("border_uncovered_m2"))],
    "landing_steps": [("expected ends", "n", _k("expected_ends")), ("failing ends", "n", _k("failing_ends")),
                      ("unresolved ends", "n", _k("unresolved_ends")), ("max end step", "mm", _k("ends_max_abs_step_mm", "max_mm")),
                      ("max contact step", "mm", _k("max_abs_step_mm")), ("undeclared crossing contacts", "n", _k("undeclared_crossing_contacts")),
                      ("contact length over limit", "m", _k("all_contacts_over_limit_length_m"))],
}
# the single number used for the baseline comparison (worse = larger); None -> compare n_findings
PRIMARY = {
    "ground_holes": "holes_no_surface_m2", "drivable_slope": "area_over_limit_m2", "road_headroom": "min_clearance_m_inv",
    "road_vs_source": "uncovered_centreline_m", "building_vs_source": "missing_m2", "pier_vs_source": "missing_m2",
}
LOWER_IS_WORSE = {"road_headroom"}

# --------------------------------------------------------------------------------------------------------------------
# Catalogue: cause / simulation impact / related known issue / backlog item.  Every claim carries its evidence label.
# Written by VAL-2 (register) 2026-12-04 from the three reports, VALIDATION_BASELINE.md, INT-1-final.md and read-only
# queries of the three release files (the LOCAL-MEASURED ones are quoted with their numbers in the manual section).
# --------------------------------------------------------------------------------------------------------------------
CAT = {
    "manifold_edges": dict(
        rank=14, sim="unknown", sim_why="5 edges on 2 features (a building roof-part mesh and one pier); a physics mesh cooker may weld or ignore them, effect not measured",
        cause="DEDUCED: stacked roof-part/ detail meshes (building) and a pier cap meshed on a shared edge; the baseline m3t3 release already had 1 such edge, so not new in kind",
        related="roof detail (M3-B3 lod22 parts), piers", backlog="none assigned (roof/pier mesh builders); BRG-2 for the pier"),
    "orientation_consistency": dict(
        rank=12, sim="unknown", sim_why="one inconsistent edge on the Erasmusbrug bridge_structure deck: a flipped face on a deck is single-sided in most physics engines and could be non-collidable; not measured",
        cause="LOCAL-MEASURED: the same single edge existed in VAL-1 (VALIDATION_BASELINE) before any M3 work; DEDUCED: deck/ramp triangulation seam of the bridge_structure feature",
        related="refline decks not integrated (the old deck mesh is still delivered)", backlog="BRG-3 / REF-3 (replace the deck by a reference-line deck); otherwise unassigned"),
    "ground_holes": dict(
        rank=9, sim="mostly no (small possible)", sim_why="LOCAL-MEASURED: total no-surface area ~10 m2 in 499 slivers (Rotterdam), 6 m2 in 1109 (Bergen), largest 1.7 m2 enclosed by a building (Rotterdam), 0.37 m2 (Bergen); 7 listed Rotterdam holes >= 0.25 m2 are not building-enclosed (foot/wheel sized); only the listed 200 of 499/1109 were inspected",
        cause="DEDUCED: slivers where building / terrain / road / footway polygons meet (neighbour_classes in findings); half are below the 1 cm2 floor. Kerb build: LOCAL-MEASURED 6867 below-floor rings vs 273 (kerb strips re-triangulate every footway/road edge)",
        related="kerbs (more slivers), terrain TIN", backlog="KERB-2 for the kerb increase; sliver closure unassigned"),
    "ground_under_elevated": dict(
        rank=8, sim="yes (local)", sim_why="ground under a deck is missing: a pedestrian or vehicle below the deck at the north approach (6.3 m cover, 23 m2 ring at (13,482)) has nothing to stand on until the next surface",
        cause="DEDUCED: level-0 terrain is cut where an elevated surface overlies it and the deck-clamp ramp owns the plan; refline decks (which would own the corridor consistently) are not integrated",
        related="refline decks not integrated; deck_clamp", backlog="BRG-3 / REF-3; INT-3 for structure records"),
    "road_surface_holes": dict(
        rank=10, sim="yes (small)", sim_why="uncovered holes in road features: 72 holes, 0.30 m2 in total (largest listed in findings); a tyre or foot-sized hole is possible but not measured per hole",
        cause="LOCAL-MEASURED: identical count (72) in the m3t3 release, so inherited; DEDUCED: BGT wegdeel polygons carved by neighbouring owners leave slivers",
        related="polygon ownership slivers", backlog="unassigned"),
    "bridge_end_steps": dict(
        rank=2, sim="yes", sim_why="a step at a deck end (up to 4.8 m Rotterdam, 6.3 m Bergen, limits 0.05 m / walk 0.25 m) is a wall or a drop for a vehicle or pedestrian: the bridge cannot be driven or walked onto from the ground road at those joints",
        cause="DEDUCED: deck-clamp ramps keep the approach >= level0 + 0.3 m (VALIDATION_BASELINE) and the reference-line decks that would conform ground and deck are rejected/skipped (INT-1: Rotterdam 0 groups, Bergen 1 of 11)",
        related="refline decks not integrated (REF-2: CONTACT_OVER_LEVEL0_PRISM, FREE_END_AT_FOREIGN_STRUCTURE, skipped site); region edge cut", backlog="BRG-3 (root-cause the rejections), REF-3, BRG-2 (abutments)"),
    "bridge_ends": dict(
        rank=3, sim="yes", sim_why="floating / gap / landing-step clusters have no traversable end joint: a route over the bridge is not continuous",
        cause="DEDUCED: same as bridge_end_steps; clusters cut by the region edge are counted but cannot be fixed by the compiler",
        related="refline decks not integrated; region edge", backlog="BRG-3, REF-3"),
    "road_road_steps": dict(
        rank=13, sim="minor", sim_why="no step (Rotterdam 0.04 mm, Bergen 8 mm); only grade breaks > 5 %; Bergen up to 29 % at (427,283) on steep terrain causes a bump or nose-in, not a wall",
        cause="DEDUCED: independent TIN triangles on both sides of a road-road seam on sloping terrain; kerb build reduces Rotterdam 4 -> 1",
        related="terrain steepness (Bergen); kerbs (improves)", backlog="unassigned (road-surface conform); KERB-2 for the kerb build"),
    "elevated_internal_steps": dict(
        rank=4, sim="yes (Bergen)", sim_why="Bergen deck-to-deck steps up to 0.93 m (> walk_step_max 0.25 m) on the Nygardstangen viaducts; Rotterdam has 0.019 m steps but grade breaks up to 14.7 (kerb-like faces at footway/verge on deck level 3, DEDUCED)",
        cause="DEDUCED: adjacent NVDB deck segments carry different slab z (observed z of each NVDB feature) and are not conformed; refline decks (continuous profile) would fix this where accepted",
        related="refline decks not integrated; kerbs", backlog="BRG-3 / REF-3"),
    "elevated_edge_steps": dict(
        rank=20, sim="n/a (measured only)", sim_why="NOT_CHECKED by design: steps along the side of an elevated surface against terrain are walls or drop-offs; decided by wall_closure",
        cause="measured only; see wall_closure.elevated_edge_closure", related="-", backlog="-"),
    "portal_cut_edge_steps": dict(
        rank=21, sim="n/a (measured only)", sim_why="NOT_CHECKED by design (steps along portal cut sides are walls); decided by wall_closure.portal_cut_closure",
        cause="measured only", related="tunnel portals", backlog="-"),
    "centreline_profile": dict(
        rank=11, sim="no for collision (traffic/AI/markings: yes)", sim_why="road_centerline features are not collision surfaces; they matter for lane following, traffic and MARK-* (lines hover or leave the surface)",
        cause="DEDUCED: NWB centrelines are draped on a different surface than the delivered road mesh (offsets to 1.0 m, grade breaks 0.2-0.36); kerb build 54 -> 65",
        related="markings need conformed lines; kerbs (worse)", backlog="INT-3 / MARK-2 (conform lines to the final surface); KERB-2"),
    "road_headroom": dict(
        rank=5, sim="yes", sim_why="a travel surface passes under a deck with clearance below passage height (2 m): Bergen min 0.36 m under the Nygardstangen viaduct slabs, Rotterdam 0.72 m (footway under the north approach)",
        cause="DEDUCED: the compiler declares these over/under crossings with a minimum separation of only 0.15 m (finding.declared_min_m; declared_crossings PASS), so physical headroom is not constructed, only non-intersection; slab z (NVDB / deck clamp) vs ground road z disagree; refline decks would set both",
        related="refline decks not integrated; deck_clamp", backlog="BRG-3 / REF-3, BRG-2"),
    "bridge_support": dict(
        rank=15, sim="indirect", sim_why="deck collision does not depend on the support records; support/ pier geometry matters for under-bridge collision and plausibility",
        cause="LOCAL-MEASURED: findings with cause observation_unavailable are counted in bridge_support_observation_gap; the one structural defect is Floyfjell sor (15.5 m unsupported, no piers); NVDB Bru has no pier positions (VAL-2 reader)",
        related="bridge records not in the compile (INT-3)", backlog="BRG-2 (supports solver), INT-3"),
    "bridge_support_observation_gap": dict(
        rank=16, sim="indirect", sim_why="6 viaducts span more than the observed longest span with no source support positions (inferred candidates blocked by roads/buildings)",
        cause="LOCAL-MEASURED: cause observation_unavailable; candidates_not_placed blocked_by_road_building_or_cut",
        related="no observed pier positions", backlog="BRG-2; data (observation) limited"),
    "bridge_carried_road": dict(
        rank=17, sim="partly", sim_why="the slab surface itself is a drivable bridge_structure; no road surface class/markings on it, so friction/material and lane data are missing, collision exists",
        cause="DEDUCED: NVDB slabs delivered as bridge_structure without a carried road polygon on top (unchanged scope since M2-b)",
        related="bridge records not in the compile", backlog="INT-3 (bridge structure records), BRG-2"),
    "buildings_ground": dict(
        rank=18, sim="no", sim_why="walls extend below the terrain; 0.8-1.0 m deeper than the lowest adjacent ground is invisible to walkers/vehicles; embedding p50 0.4 m (Rot)",
        cause="DEDUCED: footprint base z taken from a low ground sample; TIN terrain rises around the footprint (4 Rotterdam, 1 Bergen; 1 more in the kerb build)",
        related="terrain TIN; roof demotion irrelevant here", backlog="unassigned"),
    "drivable_graph": dict(
        rank=7, sim="yes", sim_why="14 drivable components in Bergen (largest 83 %), 1 isolated elevated component: routes are broken",
        cause="DEDUCED: bridges that do not connect (bridge_end_steps/bridge_ends) and region-edge cuts",
        related="refline decks not integrated", backlog="BRG-3, REF-3"),
    "elevated_dead_ends": dict(
        rank=19, sim="yes (routing)", sim_why="3 Bergen elevated clusters have < 2 exits: dead-end viaducts",
        cause="DEDUCED: same as bridge_ends", related="refline decks not integrated", backlog="BRG-3"),
    "drivable_slope": dict(
        rank=1, sim="yes", sim_why="LOCAL-MEASURED: Bergen 22 % of the drivable up-facing area has grade > 0.15 and 6 % grade > 1 (> 45 degrees); vehicles cannot drive such triangles; Rotterdam 0.7 % (kerb build 0.2 %)",
        cause="LOCAL-MEASURED: over-limit road triangles are many small triangles (Bergen p50 0.37 m2) draped on steep terrain / cut faces; DEDUCED: roads follow the terrain TIN without a separate longitudinal road profile; slope metric includes cross-fall",
        related="terrain steepness; kerb config improves Rotterdam 142 -> 49 features (not only kerbs differ)", backlog="unassigned (propose: road-surface profile conform / terrain breaklines); KERB-2 for Rotterdam delta"),
    "elevated_edge_closure": dict(
        rank=6, sim="yes (edges)", sim_why="open vertical edges of elevated surfaces without fascia or underside (Rotterdam 1.4 km of failing classes, Bergen up to 8.3 m uncovered): wheels/feet can pass beside a thin deck edge, no wall",
        cause="LOCAL-MEASURED: Rotterdam semantic split: invalid_open_declaration 776 m, uncarried_travel_surface 441 m, open_surface_low_edge 190 m; DEDUCED: thin level-1 BGT structure surfaces and deck sides have no structure solid",
        related="bridge records not in the compile (INT-3); refline decks", backlog="INT-3 / BRG-2 (structural solids), BRG-3"),
    "overhang_edge_closure": dict(
        rank=7.5, sim="yes (local)", sim_why="edges under a ceiling/deck with nothing below (Bergen 119 m unclosed, up to 2.0 m uncovered; Rotterdam 76 m, 1.8 m): a gap at the foot of a wall under a deck",
        cause="DEDUCED: terrain/roads under deck ends meet the deck edge without a wall; sampled every 0.5 m", related="refline decks; deck clamp", backlog="BRG-2 / BRG-3"),
    "bank_closure": dict(
        rank=9.5, sim="yes (small)", sim_why="Bergen quay/bank edges, 11.8 m unclosed of 1300 m needing closure, up to 5.4 m uncovered: a drop at a quay",
        cause="DEDUCED: coastline/water edge vs terrain height mismatch", related="-", backlog="unassigned"),
    "step_edge_closure": dict(
        rank=9.7, sim="minor", sim_why="small steps beside surfaces (Rotterdam <= 0.7 m uncovered, 17 m; Bergen 13 m, up to 5.0 m): possible vertical gaps at curbs/walls",
        cause="DEDUCED: neighbouring surfaces at different heights without a wall; kerb build +3 features (kerb edges)", related="kerbs", backlog="KERB-2"),
    "void_edges": dict(
        rank=9.2, sim="yes (tiny)", sim_why="edge with nothing below next to it: Rotterdam 1 mm, Bergen 8 cm of void; a wheel could not enter",
        cause="DEDUCED: sub-centimetre polygon gaps", related="slivers", backlog="unassigned"),
    "road_vs_source": dict(
        rank=22, sim="low", sim_why="Bergen centreline cover 98.1 %; 607 m of 32.8 km uncovered (Gangfelt crossings 57 %); the gap is filled by other classes (terrain), so collision exists but the road class is missing",
        cause="LOCAL-MEASURED: by_type_veg shows Gangfelt (pedestrian crossings) 57 % covered, others >= 96 %; Rotterdam: 4 features lose polygon area without declared trims (kerb/ owner carving)",
        related="markings/crossings (MARK-2)", backlog="MARK-2 / INT-3"),
    "building_vs_source": dict(
        rank=23, sim="no", sim_why="one 29 m2 BGT pand missing (declared out of scope: relatieveHoogteligging 2); IoU 0.995",
        cause="LOCAL-MEASURED: missing_m2 29.0, not covered by other delivered buildings; was 5597 m2 before M2-c", related="elevated pand", backlog="unassigned (policy decision)"),
    "pier_vs_source": dict(
        rank=24, sim="no", sim_why="one pier footprint (1.66 m2) is missing: the declared pier_no_headroom",
        cause="LOCAL-MEASURED: same as the VAL-2 baseline note (declared)", related="piers", backlog="BRG-2"),
    "water_vs_source": dict(rank=25, sim="no", sim_why="water footprint small deviation", cause="DEDUCED: coastline clipping", related="-", backlog="-"),
    "domain_coverage": dict(
        rank=26, sim="no", sim_why="~1 m2 of border slivers at the region edge in all three releases",
        cause="LOCAL-MEASURED: 30 reported of 33-35 slivers; same in the m3t3 release", related="region box vs estimated domain", backlog="-"),
    "landing_steps": dict(
        rank=2.5, sim="yes (Bergen, kerb build)", sim_why="Bergen: 7 of 11 ends fail, up to 1.28 m; Rotterdam kerbs: 1 of 14 ends 67 mm and 142 m of contact over limit; the integrated Rotterdam build passes",
        cause="DEDUCED: Bergen decks not refline-conformed (10 of 11 rejected); the kerb build re-meshes deck/road contacts (undeclared crossing contacts 2)",
        related="refline decks not integrated; kerbs", backlog="BRG-3 / REF-3 (Bergen); KERB-2"),
}


# --------------------------------------------------------------------------------------------------------------------
# Severity per release row (rubric; data-driven where the report has the numbers)
# --------------------------------------------------------------------------------------------------------------------
def severity(sid, rep, sub):
    m = sub.get("measured") or {}
    pol = rep.get("policy") or {}
    walk = pol.get("walk_step_max_m", 0.25)
    step = pol.get("step_max_m", 0.05)
    passage = pol.get("passage_clearance_m", 2.0)
    F = sub.get("findings", [])
    if sub["status"] == "NOT_CHECKED":
        return "-", "not certified / measured only"
    if sid in ("bridge_end_steps", "elevated_internal_steps"):
        mx = m.get("max_step_m") or 0
        if mx >= walk:
            return "S1", f"max step {mx:.2f} m >= walk_step_max {walk} m"
        return ("S2", f"max step {mx:.3f} m > step_max {step} m") if mx > step else ("S3", f"grade breaks only (max step {mx:.3f} m)")
    if sid == "road_road_steps":
        mx = m.get("max_step_m") or 0
        return ("S2", "step over limit") if mx > step else ("S3", f"grade breaks only (max step {mx*1000:.2f} mm)")
    if sid == "bridge_ends":
        return ("S1", f"{m.get('floating_clusters', 0)} floating, {m.get('clusters_with_gap', 0)} gap clusters; max end step "
                      f"{m.get('max_end_step_m') or 0:.1f} m")
    if sid == "landing_steps":
        mx = (m.get("ends_max_abs_step_mm") or {}).get("max_mm") or 0
        if mx >= walk * 1000:
            return "S1", f"end step {mx:.0f} mm >= {walk*1000:.0f} mm"
        return ("S2", f"end step {mx:.0f} mm > {step*1000:.0f} mm") if mx > step * 1000 else ("S3", "end steps within limit; contact samples over")
    if sid == "road_headroom":
        mn = m.get("min_clearance_m")
        return ("S1", f"min clearance {mn:.2f} m < passage {passage} m on a travel surface") if mn is not None and mn < passage else ("S3", "")
    if sid == "drivable_slope":
        sh = 100.0 * (m.get("area_over_limit_m2") or 0) / (m.get("drivable_area_m2") or 1)
        if sh >= 5:
            return "S1", f"{sh:.1f} % of drivable area over limit (>= 5 %)"
        return ("S2", f"{sh:.2f} % of drivable area over limit") if sh >= 0.5 else ("S3", f"{sh:.2f} % of drivable area over limit")
    if sid == "drivable_graph":
        return "S1", f"{m.get('components')} components, largest {100*(m.get('largest_component_area_share') or 0):.0f} %"
    if sid == "elevated_dead_ends":
        return "S2", f"{m.get('with_lt2_exits')} clusters with < 2 exits"
    if sid == "ground_holes":
        big = [f for f in F if (f.get("no_surface_m2") or 0) >= 0.25 and set(f.get("neighbour_classes") or []) != {"building"}]
        return ("S2", f"{len(big)} listed holes >= 0.25 m2 not enclosed by a building") if big else \
               ("S3", f"slivers: largest {m.get('largest_no_surface_m2', 0):.2f} m2, total {m.get('holes_no_surface_m2', 0):.1f} m2")
    if sid == "ground_under_elevated":
        mx = m.get("largest_m2") or 0
        return ("S2", f"largest ring {mx:.1f} m2 under a deck up to {m.get('max_height_m', 0):.1f} m") if mx >= 10 else ("S3", f"largest ring {mx:.2f} m2")
    if sid == "road_surface_holes":
        return "S3", f"{m.get('holes_uncovered')} holes, {m.get('uncovered_total_m2', 0):.2f} m2 in total"
    if sid in ("elevated_edge_closure", "overhang_edge_closure", "bank_closure", "step_edge_closure"):
        mu = m.get("max_uncovered_m") or 0
        un = m.get("unclosed_m") or 0
        if sid == "step_edge_closure":
            return ("S2" if mu > step * 5 else "S3"), f"unclosed {un:.1f} m, max uncovered {mu:.2f} m"
        return ("S2" if mu >= 0.25 and un >= 5 else "S3"), f"unclosed {un:.1f} m, max uncovered {mu:.2f} m"
    if sid == "void_edges":
        return "S3", f"void {m.get('void_m', 0)*1000:.1f} mm"
    if sid in ("bridge_support", "bridge_support_observation_gap", "bridge_carried_road"):
        return "S2", "support/road records missing (surfaces collide)"
    if sid in ("manifold_edges", "orientation_consistency", "buildings_ground", "centreline_profile"):
        return "S3", ""
    if sid in ("road_vs_source", "building_vs_source", "pier_vs_source", "domain_coverage", "water_vs_source"):
        return "S4" if sid != "road_vs_source" else "S3", ""
    return "S3", "unclassified category: default"


# --------------------------------------------------------------------------------------------------------------------
# Loading and extraction
# --------------------------------------------------------------------------------------------------------------------
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(tag, path):
    p = Path(path)
    rep = json.loads(p.read_bytes())
    subs = OrderedDict()
    for c in rep.get("checks", []):
        for s in c.get("subchecks", []):
            subs[(c["check"], s["id"])] = s
    ov = rep.get("overall") or {}
    return {"tag": tag, "path": str(p), "sha": sha(p), "rep": rep, "subs": subs,
            "manifest": (rep.get("artifacts") or {}).get("manifest.json", "?"),
            "state": rep.get("overall_state") or ("FAIL" if rep.get("status") == "FAIL" else rep.get("status", "?")),
            "not_certified": set(ov.get("not_certified") or []), "optional_unavailable": ov.get("optional_unavailable") or [],
            "mandatory_not_run": ov.get("mandatory_not_run") or [], "has_overall": "overall" in rep}


def failing_findings(sid, s):
    out = []
    for f in s.get("findings", []):
        if f.get("ok") is True or f.get("status") == "PASS":
            continue
        if sid == "bridge_support" and f.get("cause") == "observation_unavailable":
            continue
        out.append(f)
    return out


def xy(f):
    a = f.get("at")
    if isinstance(a, (list, tuple)) and len(a) >= 2 and all(isinstance(v, (int, float)) for v in a[:2]):
        return float(a[0]), float(a[1])
    return None


def bbox_of(points):
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


ZONES_ROT = [  # DEDUCED from finding coordinates and bridge-class feature bounding boxes (see manual section)
    ("Erasmusbrug NW approach/ramps", (-110, 230, 40, 510)),
    ("Erasmusbrug SE end", (380, -70, 510, 120)),
    ("Erasmusbrug main span over the river", (200, -10, 420, 110)),
]


def zone_of(tag, p, bridges):
    if p is None:
        return "no location"
    best = None
    for name, (x0, y0, x1, y1) in bridges.get(tag, {}).items():
        if x0 - 10 <= p[0] <= x1 + 10 and y0 - 10 <= p[1] <= y1 + 10:
            area = (x1 - x0) * (y1 - y0)
            if best is None or area < best[0]:
                best = (area, name)
    if best:
        return best[1]
    if tag.startswith("rot"):
        for name, (x0, y0, x1, y1) in ZONES_ROT:
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
                return name
        return "elsewhere (street grid)"
    return "elsewhere (street grid / terrain)"


def fmt(v, unit):
    if v is None:
        return "-"
    if unit == "n" or (isinstance(v, int) and unit in ("edges",)):
        return f"{int(v)}"
    if unit == "%":
        return f"{v:.2f} %"
    if unit == "mm":
        return f"{v:.1f} mm"
    if unit == "ratio":
        return f"{v:.3g}"
    if unit == "m2":
        return f"{v:.3g} m2"
    return f"{v:.3g} {unit}" if unit else f"{v:.3g}"


def metrics_text(sid, s, unit_sep="; "):
    m = s.get("measured") or {}
    spec = METRICS.get(sid)
    if spec is None:
        items = [(k, v) for k, v in sorted(m.items()) if isinstance(v, (int, float)) and not isinstance(v, bool)][:6]
        return unit_sep.join(f"{k}={v:.4g}" for k, v in items) or "-"
    out = []
    for label, unit, g in spec:
        v = g(m, s)
        if v is not None:
            out.append(f"{label} {fmt(v, unit)}")
    return unit_sep.join(out) or "-"


def percentiles(vals):
    v = sorted(vals)
    if not v:
        return None
    def q(p):
        i = (len(v) - 1) * p
        lo = int(i)
        hi = min(lo + 1, len(v) - 1)
        return v[lo] + (v[hi] - v[lo]) * (i - lo)
    return q(0.5), q(0.95), v[-1]


ERR_KEYS = {  # per-finding error column used for max/p50/p95 over the LISTED findings (the report lists only part when capped)
    "bridge_end_steps": ("max_step_m", "m"), "road_road_steps": ("max_grade_break", "ratio"),
    "elevated_internal_steps": ("max_step_m", "m"), "centreline_profile": ("max_offset_m", "m"),
    "road_headroom": ("min_clearance_m", "m, SMALLER is worse"), "drivable_slope": ("max_grade", "ratio"),
    "buildings_ground": ("sink_m", "m"), "ground_holes": ("no_surface_m2", "m2 without any surface"), "ground_under_elevated": ("area_m2", "m2"),
    "elevated_edge_closure": ("max_uncovered_m", "m"), "overhang_edge_closure": ("max_uncovered_m", "m"),
    "bank_closure": ("max_uncovered_m", "m"), "step_edge_closure": ("max_uncovered_m", "m"),
    "void_edges": ("void_length_m", "m"), "road_surface_holes": ("hole_m2", "m2"),
    "domain_coverage": ("area_m2", "m2"), "road_vs_source": ("uncovered_m", "m"),
}


def row(rel, key, bboxes, bridges):
    sid = key[1]
    s = rel["subs"].get(key)
    if s is None:
        return None
    ff = failing_findings(sid, s)
    pts = [xy(f) for f in ff]
    pts = [p for p in pts if p]
    ids = sorted({i for f in ff for i in f.get("feature_ids", [])})
    bb = bbox_of(pts)
    fbb = None
    bm = bboxes.get(rel["tag"], {})
    got = [bm[i] for i in ids if i in bm]
    if got:
        fbb = (min(b[0] for b in got), min(b[1] for b in got), max(b[2] for b in got), max(b[3] for b in got))
    zones = Counter(zone_of(rel["tag"], p, bridges) for p in pts)
    cls = Counter()
    for f in ff:
        for c in ([f["cls"]] if "cls" in f else f.get("classes", [])):
            cls[c] += 1
    err = None
    if sid in ERR_KEYS:
        k, u = ERR_KEYS[sid]
        vals = [f[k] for f in ff if isinstance(f.get(k), (int, float))]
        pc = percentiles(vals)
        if pc:
            err = (k, u, len(vals), pc)
    sev, why = severity(sid, rel["rep"], s) if s["status"] != "PASS" else ("-", "")
    mt = metrics_text(sid, s)
    if sid in STEP_SIDS:
        a, b, c = step_counts(s)
        mt += f"; listed joints >= 0.25 m: {a} ({b:.0f} m of joint), >= 1 m: {c}"
    return dict(sub=s, status=s["status"], n=s.get("n_findings", 0), listed=len(s.get("findings", [])), failing_listed=len(ff),
                nfeat=len(ids), bbox=bb, fbbox=fbb, zones=zones, cls=cls, err=err, sev=sev, sev_why=why, metrics=mt)


def bridge_zones(rels, bboxes):
    """Named bridge boxes from bridge_support / bridge_carried_road findings (name + feature_ids + sidecar bboxes)."""
    out = {}
    for rel in rels:
        bm = bboxes.get(rel["tag"], {})
        for sid in ("bridge_support", "bridge_carried_road"):
            s = rel["subs"].get(("clearance", sid))
            for f in (s or {}).get("findings", []):
                nm = f.get("name")
                got = [bm[i] for i in f.get("feature_ids", []) if i in bm]
                if nm and got:
                    out.setdefault(rel["tag"], {})[nm] = (min(b[0] for b in got), min(b[1] for b in got),
                                                          max(b[2] for b in got), max(b[3] for b in got))
    return out


# --------------------------------------------------------------------------------------------------------------------
# Baseline comparison
# --------------------------------------------------------------------------------------------------------------------
STEP_SIDS = ("bridge_end_steps", "elevated_internal_steps")


def step_counts(s, walk=0.25):
    """(listed joints with max step >= walk, their joint length m, listed joints >= 1 m)."""
    F = [f for f in s.get("findings", []) if isinstance(f.get("max_step_m"), (int, float))]
    big = [f for f in F if f["max_step_m"] >= walk]
    return len(big), sum(f.get("length_m") or 0 for f in big), sum(1 for f in F if f["max_step_m"] >= 1.0)


def prim(sid, s):
    m = s.get("measured") or {}
    if sid in STEP_SIDS:
        return float(step_counts(s)[0])
    k = PRIMARY.get(sid)
    if k == "min_clearance_m_inv":
        v = m.get("min_clearance_m")
        return None if v is None else -v
    if k:
        v = m.get(k)
        if isinstance(v, (int, float)):
            return float(v)
    return float(s.get("n_findings", 0))


def compare(sid, cur, base):
    """-> (verdict, text).  verdict: REGRESSION | IMPROVED | SAME | NEW-FAIL | FIXED | n/a"""
    if base is None:
        return "n/a", "absent in baseline"
    cs, bs = cur["status"], base["status"]
    cn, bn = cur.get("n_findings", 0), base.get("n_findings", 0)
    if bs == "PASS" and cs == "FAIL":
        return "REGRESSION", f"PASS -> FAIL ({cn} findings)"
    if bs == "FAIL" and cs == "PASS":
        return "IMPROVED", f"FAIL ({bn}) -> PASS"
    cp, bp = prim(sid, cur), prim(sid, base)
    txt = f"findings {bn} -> {cn}"
    if sid in STEP_SIDS:
        a, b = step_counts(base), step_counts(cur)
        txt += f"; joints >= 0.25 m: {a[0]} -> {b[0]} ({a[1]:.0f} -> {b[1]:.0f} m of joint); joints >= 1 m: {a[2]} -> {b[2]}"
    if cp is not None and bp is not None and PRIMARY.get(sid):
        txt += f"; {PRIMARY[sid].replace('_inv', '')} {abs(bp):.4g} -> {abs(cp):.4g}"
    if cp is None or bp is None:
        return "SAME", txt
    tol = 0.1 * max(abs(bp), 1e-12)
    if cp > bp + tol and (cp - bp) >= (1 if not (PRIMARY.get(sid) or sid in STEP_SIDS) else 0):
        return "REGRESSION", txt
    if cp < bp - tol:
        return "IMPROVED", txt
    return "SAME", txt


# --------------------------------------------------------------------------------------------------------------------
# Report writer
# --------------------------------------------------------------------------------------------------------------------
LABEL = {"rot_int": "Rotterdam integrated", "ber_int": "Bergen integrated", "rot_kerbs": "Rotterdam kerbs (EXPERIMENTAL)",
         "rot_m3t3": "Rotterdam m3t3 (baseline)", "ber_m3t3": "Bergen m3t3 (baseline)"}


def box(b):
    return "-" if not b else f"x {b[0]:.0f}..{b[2]:.0f}, y {b[1]:.0f}..{b[3]:.0f}"


def md_cell(x):
    return str(x).replace("|", "/").replace("\n", " ")


def build(cur, base, bboxes):
    bridges = bridge_zones(cur, bboxes)
    L = []
    w = L.append
    w("# VALIDATION REGISTER INT-1 (generated by tools/eval/val_register.py)")
    w("")
    w("Task VAL-2 (register), 2026-12-04. Subject: the three integrated releases of INT-1 and their validate reports; compared with the "
      "m3t3 baseline releases. Labels: LOCAL-MEASURED = read from the reports or from read-only queries of the release files; DEDUCED = "
      "reasoned from code/data, not measured; severity is this register's triage rubric (ESTIMATE), not policy. Nothing here changes a "
      "validator or a threshold; thresholds quoted are the reports' own `policy` (val-policy@5, provisional values are not tuned).")
    w("")
    w("Regenerate: `PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python; $PY -I -B tools/eval/val_register.py` (defaults = the INT-1 "
      "paths; `--current tag=path`, `--baseline tag=path` for later builds). Text below the marker at the end is hand-written and preserved.")
    w("")
    w("## 1. Inputs")
    w("")
    w("| tag | role | region | release manifest digest | validator_code | policy | overall_state | report sha256 (first 16) |")
    w("|---|---|---|---|---|---|---|---|")
    for r in cur + base:
        rep = r["rep"]
        w(f"| {r['tag']} | {'current' if r in cur else 'baseline'} | {rep.get('region')} | {r['manifest'][7:23]}... | "
          f"{str(rep.get('validator_code'))[7:15]} | {(rep.get('policy') or {}).get('version')} | {r['state']}"
          f"{'' if r['has_overall'] else ' (legacy schema: per-check status only)'} | {r['sha'][:16]} |")
    w("")
    w("Tri-state vocabulary (REV-1, `report.overall`): COMPLETE_PASS / FAIL / INCOMPLETE (a mandatory check did not run or a NOT_CHECKED "
      "subcheck is unclassified) / PASS_WITH_OPTIONAL_UNAVAILABLE (only the source checks could not run). Per subcheck: PASS, FAIL, "
      "NOT_CHECKED = KNOWN_GAP (documented non-certification, `overall.not_certified`) or NOT_APPLICABLE (no such population).")
    w("")
    for r in cur:
        w(f"- {r['tag']}: overall {r['state']}; mandatory_not_run {r['mandatory_not_run'] or 'none'}; optional_unavailable "
          f"{r['optional_unavailable'] or 'none'}; failed checks {', '.join((r['rep'].get('overall') or {}).get('failed_checks', [])) or '-'}.")
    w("- INCOMPLETE and optional-unavailable: none occurs in any of the three current reports (all source checks ran against the raw "
      "sources; every NOT_CHECKED subcheck is a classified KNOWN_GAP or NOT_APPLICABLE). The register therefore contains FAIL rows and "
      "KNOWN_GAP rows only; a later build that loses a source would appear under section 5.")
    w("")
    w("## 2. Severity rubric (triage ranking, ESTIMATE)")
    w("")
    w("| level | meaning | typical trigger |")
    w("|---|---|---|")
    for lv, mean, trig in RUBRIC:
        w(f"| {lv} | {mean} | {trig} |")
    w("")
    w("Per-row severity is computed from the report numbers by the rules in `severity()` of the script (e.g. step >= walk_step_max_m -> S1; "
      "drivable_slope share >= 5 % -> S1). It orders work; it never converts a FAIL into a pass and is not used to relax any threshold.")
    w("")

    keys = []
    seen = set()
    for r in cur:
        for k, s in r["subs"].items():
            if k not in seen and s["status"] in ("FAIL",):
                seen.add(k)
                keys.append(k)
    keys.sort(key=lambda k: (CAT.get(k[1], {}).get("rank", 99), k))
    ordered_by_check = sorted(keys, key=lambda k: k)

    # overview
    w("## 3. Overview: every FAIL subcheck in any current release")
    w("")
    hdr = "| check.subcheck | " + " | ".join(f"{r['tag']} (state, sev, findings)" for r in cur) + " | sim affected | backlog |"
    w(hdr)
    w("|---|" + "---|" * len(cur) + "---|---|")
    rows = {}
    for k in ordered_by_check:
        cells = []
        for r in cur:
            x = row(r, k, bboxes, bridges)
            rows[(r["tag"], k)] = x
            if x is None:
                cells.append("absent")
            else:
                cells.append(f"{x['status']}, {x['sev']}, {x['n']}" if x["status"] != "PASS" else "PASS")
        c = CAT.get(k[1], {})
        w(f"| {k[0]}.{k[1]} | " + " | ".join(cells) + f" | {md_cell(c.get('sim', 'unknown'))} | {md_cell(c.get('backlog', '-'))} |")
    w("")
    for r in cur:
        nfail = sum(1 for k in r["subs"] if r["subs"][k]["status"] == "FAIL")
        w(f"- {r['tag']}: {nfail} FAIL subchecks; severities: " + ", ".join(
            f"{lv} x{sum(1 for k in ordered_by_check if rows.get((r['tag'], k)) and rows[(r['tag'], k)]['sev'] == lv)}"
            for lv in ("S1", "S2", "S3", "S4")))
    w("")

    # detail
    w("## 4. Register (one block per failed category; findings counts are the report's n_findings, lists may be capped)")
    w("")
    w("Extent: `at` bbox = bounding box (local ENU metres, x east, y north, origin = region centre) of the listed failing findings' "
      "`at` points; feature bbox = plan bbox of all affected features (from the release collision, sidecar `--bbox-json`, if given). "
      "Error columns are over the LISTED findings (the report caps some lists at 200; n_findings is the full count).")
    w("")
    for k in keys:
        sid = k[1]
        c = CAT.get(sid, {})
        w(f"### {k[0]}.{sid}")
        w("")
        w("| release | state | sev | findings (total/listed/failing listed) | affected features (listed) | extent | where | measured |")
        w("|---|---|---|---|---|---|---|---|")
        for r in cur:
            x = rows.get((r["tag"], k))
            if x is None:
                w(f"| {r['tag']} | absent | - | - | - | - | - | - |")
                continue
            zs = ", ".join(f"{n} x{c_}" for n, c_ in sorted(x["zones"].items(), key=lambda t: (-t[1], t[0]))[:4]) or "-"
            ext = box(x["bbox"]) + (f"; features {box(x['fbbox'])}" if x["fbbox"] else "")
            w(f"| {r['tag']} | {x['status']} | {x['sev']} | {x['n']}/{x['listed']}/{x['failing_listed']} | {x['nfeat']} | {ext} | "
              f"{md_cell(zs)} | {md_cell(x['metrics'])} |")
        w("")
        errs = []
        for r in cur:
            x = rows.get((r["tag"], k))
            if x and x["err"]:
                kk, u, n, (p50, p95, mx) = x["err"]
                if "SMALLER" in u:
                    vals = sorted(f[kk] for f in failing_findings(sid, rows[(r['tag'], k)]['sub']) if isinstance(f.get(kk), (int, float)))
                    errs.append(f"{r['tag']}: {kk} ({u}) over {n} listed: min {vals[0]:.4g}, p50 {p50:.4g}, p95 {p95:.4g}, max {mx:.4g}")
                else:
                    errs.append(f"{r['tag']}: {kk} ({u}) over {n} listed: p50 {p50:.4g}, p95 {p95:.4g}, max {mx:.4g}")
        if errs:
            w("- Error distribution (LOCAL-MEASURED, listed findings): " + " | ".join(errs))
        sevs = [f"{r['tag']} {rows[(r['tag'], k)]['sev']}: {rows[(r['tag'], k)]['sev_why']}" for r in cur
                if rows.get((r['tag'], k)) and rows[(r['tag'], k)]["status"] != "PASS" and rows[(r['tag'], k)]["sev_why"]]
        if sevs:
            w("- Severity basis: " + " | ".join(sevs))
        cl = [f"{r['tag']}: " + ", ".join(f"{a} {b}" for a, b in sorted(rows[(r['tag'], k)]['cls'].items())) for r in cur
              if rows.get((r['tag'], k)) and rows[(r['tag'], k)]["cls"]]
        if cl:
            w("- Feature classes (listed findings): " + " | ".join(cl))
        w(f"- Root cause: {c.get('cause', 'not yet analysed (add to CAT)')}")
        w(f"- Physical simulation affected: **{c.get('sim', 'unknown')}**: {c.get('sim_why', 'not yet analysed')}")
        w(f"- Related known issue: {c.get('related', '-')}. Backlog: {c.get('backlog', '-')}.")
        comp = []
        for r in cur:
            for bt in BASE_OF.get(r["tag"], []):
                b = next((q for q in base + cur if q["tag"] == bt), None)
                if b is None or rows.get((r["tag"], k)) is None:
                    continue
                v, t = compare(sid, rows[(r["tag"], k)]["sub"], b["subs"].get(k))
                comp.append(f"{r['tag']} vs {bt}: **{v}** ({t})")
        if comp:
            w("- Baseline comparison: " + " | ".join(comp))
        w("")

    # known gaps / not certified
    w("## 5. NOT_CHECKED subchecks (KNOWN_GAP / NOT_APPLICABLE) and unavailable checks")
    w("")
    w("| subcheck | " + " | ".join(r["tag"] for r in cur) + " | meaning |")
    w("|---|" + "---|" * len(cur) + "---|")
    nk = sorted({k for r in cur for k, s in r["subs"].items() if s["status"] == "NOT_CHECKED"})
    for k in nk:
        cells = []
        reason = ""
        for r in cur:
            s = r["subs"].get(k)
            if s is None:
                cells.append("absent")
                continue
            if s["status"] != "NOT_CHECKED":
                cells.append(s["status"])
                continue
            cls = "KNOWN_GAP" if f"{k[0]}.{k[1]}" in r["not_certified"] else "NOT_APPLICABLE"
            extra = f", {s.get('n_findings')} measured findings" if s.get("n_findings") else ""
            cells.append(cls + extra)
            reason = reason or s.get("reason", "")[:110]
        w(f"| {k[0]}.{k[1]} | " + " | ".join(cells) + f" | {md_cell(reason)} |")
    w("")
    w("A KNOWN_GAP is not a pass: these properties are not certified (watertight solids, solid self-intersection, navigational clearance, "
      "lane drivability, network topology, border coverage, source road coverage, centreline vs source; elevated_edge_steps and "
      "portal_cut_edge_steps are measured only and decided by wall_closure).")
    w("")

    # baseline comparison
    w("## 6. Comparison with the baselines: regressions and improvements per subcheck")
    w("")
    w("Verdict compares status first, then the primary number of the category (area / min clearance / uncovered length where defined, "
      "else n_findings; +-10 % tolerance). Counts compare n_findings (full counts). Legacy baseline reports lack `overall`; validator code "
      "differs between baseline and current (REV-1 report changes; the same policy version, so subcheck verdicts are comparable).")
    w("")
    allk = sorted({k for r in cur + base for k, s in r["subs"].items() if s["status"] != "NOT_CHECKED" and (s["status"] == "FAIL" or any(
        q["subs"].get(k, {}).get("status") == "FAIL" for q in cur + base))})
    for r in cur:
        for bt in BASE_OF.get(r["tag"], []):
            b = next((q for q in base + cur if q["tag"] == bt), None)
            if b is None:
                continue
            w(f"### {r['tag']} vs {bt}")
            w("")
            reg, imp, same = [], [], []
            for k in allk:
                cs, bs = r["subs"].get(k), b["subs"].get(k)
                if cs is None or bs is None:
                    continue
                v, t = compare(k[1], cs, bs)
                line = f"{k[0]}.{k[1]}: {t}"
                (reg if v == "REGRESSION" else imp if v == "IMPROVED" else same).append(line)
            nf = lambda q: sum(1 for s in q["subs"].values() if s["status"] == "FAIL")
            w(f"FAIL subchecks: {bt} {nf(b)} -> {r['tag']} {nf(r)}.")
            w("")
            w("- REGRESSIONS: " + ("; ".join(reg) if reg else "none"))
            w("- IMPROVEMENTS: " + ("; ".join(imp) if imp else "none"))
            w("- Unchanged (+-10 %): " + ("; ".join(same) if same else "none"))
            w("")

    # ranking
    w("## 7. Ranked categories for physical simulation (collision / driving / walking)")
    w("")
    w("Order = catalogue rank (VAL-2 judgement, see manual section for the reasoning), restricted to categories that FAIL in at least one "
      "current release; the severity columns are computed.")
    w("")
    w("| rank | category | " + " | ".join(f"{r['tag']} sev" for r in cur) + " | sim | backlog |")
    w("|---|---|" + "---|" * len(cur) + "---|---|")
    for i, k in enumerate(keys, 1):
        c = CAT.get(k[1], {})
        w(f"| {i} | {k[0]}.{k[1]} | " + " | ".join((rows[(r['tag'], k)]['sev'] if rows.get((r['tag'], k)) and rows[(r['tag'], k)]['status'] != 'PASS' else '-') for r in cur)
          + f" | {md_cell(c.get('sim', 'unknown'))} | {md_cell(c.get('backlog', '-'))} |")
    w("")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------------------------------
def make_bbox(out, rels):
    """Write {tag: {feature_id: [xmin, ymin, xmax, ymax, class, level]}} from the release collision (read-only validator loader)."""
    sys.path.insert(0, str(REPO))
    import numpy as np
    from compiler.validate.artifacts import artifact_digests, load_scene, resolve_release
    res = {}
    for spec in rels:
        tag, _, path = spec.partition("=")
        rel = resolve_release(path)
        sc = load_scene(rel, artifact_digests(rel), check_products=False)
        sc = sc[0] if isinstance(sc, tuple) else sc
        P = sc.V[sc.T]
        d = {}
        for i, fid in enumerate(sc.fids):
            m = sc.S == i
            if m.any():
                p = P[m].reshape(-1, 3)
                d[fid] = [round(float(p[:, 0].min()), 2), round(float(p[:, 1].min()), 2), round(float(p[:, 0].max()), 2),
                          round(float(p[:, 1].max()), 2), str(sc.cls[i]), int(sc.level[i])]
        res[tag] = d
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(res, sort_keys=True, separators=(",", ":")))
    print(f"wrote {out}: " + ", ".join(f"{t} {len(v)} features" for t, v in sorted(res.items())))


def parse_kv(items, default):
    if not items:
        return OrderedDict((k, Path(v)) for k, v in default.items())
    out = OrderedDict()
    for it in items:
        k, _, v = it.partition("=")
        out[k] = Path(v)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(REPO / "docs/VALIDATION_REGISTER_INT1.md"))
    ap.add_argument("--current", action="append")
    ap.add_argument("--baseline", action="append")
    ap.add_argument("--bbox-json", default=str(DEFAULT_BBOX))
    ap.add_argument("--make-bbox")
    ap.add_argument("--release", action="append")
    a = ap.parse_args(argv)
    if a.make_bbox:
        make_bbox(a.make_bbox, a.release or [])
        return 0
    cur = [load(t, p) for t, p in parse_kv(a.current, DEFAULT_CURRENT).items()]
    base = [load(t, p) for t, p in parse_kv(a.baseline, DEFAULT_BASELINE).items()]
    bboxes = {}
    try:
        bboxes = json.loads(Path(a.bbox_json).read_bytes())
    except (OSError, ValueError):
        pass
    text = build(cur, base, bboxes)
    out = Path(a.out)
    manual = ""
    if out.exists():
        old = out.read_text()
        if MARKER in old:
            manual = old[old.index(MARKER):]
    if not manual:
        manual = MARKER + "\n\n(no manual analysis yet)\n"
    out.write_text(text + "\n" + manual)
    print(f"wrote {out} ({len(text)} bytes generated + {len(manual)} bytes manual); bbox sidecar {'used' if bboxes else 'absent'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
