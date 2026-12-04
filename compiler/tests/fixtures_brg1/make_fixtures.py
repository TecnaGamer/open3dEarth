"""BRG-1 regression corpus generator (deterministic). Writes one small JSON fixture per case next to this file.

Synthetic fixtures are parametric (design truth + observations). Real-derived fixtures are small extracts of on-disk
open data (NVDB NLOD 2.0, NWB / AHN-derived PC-1 CC0 1.0, OSM ODbL 1.0 tag facts only, no OSM geometry), shifted to a
local origin stated in the fixture. Run (only to regenerate; the JSON is committed):
    <venv python> -I -B compiler/tests/fixtures_brg1/make_fixtures.py [--real]
--real needs /home/tecnagamer/open3dearth-data/{raw,derived}; without it only synthetic fixtures are rewritten.
Schema: brg1-fixture@1 (compiler/real/DESIGN_BRG1.md section 5). Units: metres, local ENU unless a frame is stated.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path("/home/tecnagamer/open3dearth-data")
R3 = lambda v: round(float(v), 3)          # noqa: E731  (mm)


def P(value, basis, source=None):
    """One property with provenance. basis: measured | inferred | procedural | unknown."""
    d = {"value": value, "basis": basis}
    if source:
        d["source"] = source
    return d


def E(eid, role, content_class, basis, collision=None, source=None):
    if collision is None:
        collision = content_class == "PHYSICAL"
    d = {"element_id": eid, "role": role, "content_class": content_class, "collision": collision, "basis": basis}
    if source:
        d["source"] = source
    return d


def arc(R, a0, a1, n, cx=0.0, cy=0.0):
    return [[R3(cx + R * math.sin(a)), R3(cy + R * (1 - math.cos(a)))] for a in
            [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]]


def line(x0, y0, x1, y1, n):
    return [[R3(x0 + (x1 - x0) * i / (n - 1)), R3(y0 + (y1 - y0) * i / (n - 1))] for i in range(n)]


def samples(f, s0, s1, ds):
    n = int(round((s1 - s0) / ds))
    s = [s0 + i * ds for i in range(n + 1)]
    return {"s": [R3(x) for x in s], "v": [R3(f(x)) for x in s]}


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def base_record(fid, stype, level, props, elements, carried, crossed, conflicts=(), movable="none", form="single_span",
                carries="road"):
    return {"structure_id": "brg1:" + fid, "structure_type": stype, "movable": movable, "form": form,
            "carries": carries, "quality_level": level, "properties": props, "elements": elements,
            "carried": carried, "crossed": crossed, "conflicts": list(conflicts)}


def common_props(width, clearance, spans=None, supports=None, rail="unknown", joints=None, ped=None, basis_sp="unknown"):
    return {
        "deck_width_m": P(width, "inferred", "fixture design") if width is not None else P(None, "unknown"),
        "clearance_min_m": clearance,
        "span_lengths_m": P(spans, basis_sp if spans else "unknown", "fixture design" if spans else None),
        "support_positions_s_m": P(supports, basis_sp if supports else "unknown", "fixture design" if supports else None),
        "railing_type": P(None if rail == "unknown" else rail, "unknown" if rail == "unknown" else "procedural",
                          None if rail == "unknown" else "country default (procedural)"),
        "expansion_joints_s_m": P(joints, "procedural" if joints else "unknown", "rule: deck ends" if joints else None),
        "pedestrian_facilities": P(ped, "inferred" if ped else "unknown", "fixture design" if ped else None),
    }


L1_ELEMENTS = [E("top", "deck_top", "PHYSICAL", "inferred"), E("slab", "slab", "PHYSICAL", "inferred"),
               E("surf", "surface_material", "MATERIAL_LEVEL", "procedural", collision=False)]


def road(rid, plan, profile, xfall, wl, wr, sections, cls="road", obs=None, slab_max=1.0):
    d = {"road_id": rid, "class": cls, "plan": plan, "profile": profile, "crossfall": xfall, "wl": wl, "wr": wr,
         "sections": sections, "slab_max_m": slab_max}
    if obs is not None:
        d["obs"] = obs
    return d


def bump(L, z0, h, w):
    return lambda s: z0 + h * math.exp(-((s - L / 2) / w) ** 2)


def synthetic():
    out = {}
    # 1 curved + banked deck (solved by REF-1 mechanism)
    R, L = 180.0, 180.0
    f = bump(L, 2.0, 6.0, 50.0)
    out["curved_banked_deck"] = {
        "title": "curved (R 180 m) deck with crest and varying superelevation; approaches on both ends",
        "roads": [road("main", arc(R, 0, L / R, 60), samples(f, 0, L, 2.0),
                       samples(lambda s: 0.04 * math.sin(s / L * math.pi), 0, L, 5.0),
                       samples(lambda s: 4.0, 0, L, 30.0), samples(lambda s: 3.5, 0, L, 30.0),
                       [[0, 40, "approach", 0], [40, 140, "deck", 1], [140, L, "approach", 0]],
                       obs={"ds": 1.5, "noise_m": 0.01, "t": [-3.0, 0.0, 3.5]})],
        "under": [], "elements": [],
        "expect": {"joint_step_max_m": 0.0, "truth_residual_p95_max_m": 0.010, "crossfall_err_max": 0.003},
        "capability": {"status": "solved", "reason": "REF-1/REF-2 shared-row reference-line deck (DESIGN_REF1.md)"},
        "bne_ref": ["I80_BANKING_FIX.md (banking)", "CHANGELOG 1.5.x step where a road meets a bridge"],
        "record": base_record("curved_banked_deck", "box_girder", "L1",
                              common_props(7.5, P(None, "unknown")), L1_ELEMENTS,
                              [{"road_id": "main", "s_range": [40, 140], "level": 1}], []),
        "invalid": [{"id": "shifted_deck_row", "op": "shift_row", "args": {"road": "main", "s": 40, "dz": 0.08},
                     "detected_by": "landing.deck_road_samples"},
                    {"id": "independent_deck_profile", "op": "independent_profile", "args": {"road": "main", "dz": 0.15},
                     "detected_by": "landing.deck_road_samples"},
                    {"id": "record_measured_without_source", "op": "record", "args": {"set": ["properties", "deck_width_m",
                     {"value": 7.5, "basis": "measured"}]}, "detected_by": "contract R1"}]}
    # 2 varying width deck (ramp lane gain on the structure)
    L = 160.0
    out["varying_width_deck"] = {
        "title": "straight deck whose left width grows 3.5 -> 7.0 m over the structure (lane gain), crossfall constant",
        "roads": [road("main", line(0, 0, L, 0, 9), samples(bump(L, 1.0, 5.5, 45.0), 0, L, 2.0),
                       samples(lambda s: -0.025, 0, L, 40.0),
                       samples(lambda s: 3.5 + 3.5 / (1 + math.exp(-(s - 80) / 12.0)), 0, L, 4.0),
                       samples(lambda s: 3.5, 0, L, 40.0),
                       [[0, 30, "approach", 0], [30, 130, "deck", 1], [130, L, "approach", 0]],
                       obs={"ds": 1.5, "noise_m": 0.01, "t": [-3.0, 0.0, 3.0], "width_ds": 4.0})],
        "under": [], "elements": [],
        "expect": {"joint_step_max_m": 0.0, "width_err_max_m": 0.05, "truth_residual_p95_max_m": 0.010},
        "capability": {"status": "solved", "reason": "Road.wl(s)/wr(s) on fixed lateral fractions (REF-1)"},
        "bne_ref": ["CHANGELOG: 'Smoother bridge edges at ramps' (deck widens on the ramp side)",
                    "CHANGELOG: 'Smoother width changes' where a road meets its bridge at another width"],
        "record": base_record("varying_width_deck", "girder", "L1", common_props(None, P(None, "unknown")),
                              L1_ELEMENTS, [{"road_id": "main", "s_range": [30, 130], "level": 1}], []),
        "invalid": [{"id": "deck_crossfall_from_other_source", "op": "deck_crossfall",
                     "args": {"road": "main", "dv": 0.05}, "detected_by": "landing.deck_road_samples (edge steps)"}]}
    # 3 interchange ramp merge on a structure (unsolved: no junction / road-link model)
    out["ramp_merge_on_deck"] = {
        "title": "on-ramp deck merging into a mainline deck (gore on the structure); both elevated",
        "roads": [road("main", line(0, 0, 200, 0, 9), samples(lambda s: 8.0, 0, 200, 10.0),
                       samples(lambda s: -0.02, 0, 200, 50.0), samples(lambda s: 3.5, 0, 200, 50.0),
                       samples(lambda s: 3.5, 0, 200, 50.0), [[0, 200, "deck", 1]]),
                  road("ramp", [[R3(x), R3(-11.0 + 11.0 * (x / 120.0) ** 2)] for x in range(0, 121, 10)] +
                       [[R3(x), 0.0] for x in range(130, 161, 10)], samples(lambda s: 8.0, 0, 161.9, 10.0),
                       samples(lambda s: -0.02, 0, 161.9, 40.0), samples(lambda s: 3.5, 0, 161.9, 40.0),
                       samples(lambda s: 3.5, 0, 161.9, 40.0), [[0, 161.9, "deck", 1]])],
        "under": [], "elements": [],
        "expect": {"same_level_plan_overlap_max_m2": 0.0, "gore_joint_step_max_m": 0.05},
        "capability": {"status": "unsolved", "reason": "no road-link / junction model: two references overlap at the "
                       "same level (REF-2 DECK_DECK_OVERLAP, 6 Nygardstangen groups rejected)"},
        "bne_ref": ["docs/BRIDGE_JUNCTION_VALIDATION.md (Swiss fork, overlap spread 0.36 m)",
                    "CHANGELOG: overlapping road surfaces where a short bridge branch forks off another (PR #720)",
                    "earthfast/roadshape/sheet.rs, forks.rs (BNE_REUSE: algorithmic reference)"],
        "record": base_record("ramp_merge_on_deck", "box_girder", "L1", common_props(None, P(None, "unknown")),
                              L1_ELEMENTS, [{"road_id": "main", "s_range": [0, 200], "level": 1},
                                            {"road_id": "ramp", "s_range": [0, 161.9], "level": 1}], [],
                              form="ramp"),
        "invalid": [{"id": "ramp_deck_offset_at_gore", "op": "road_dz", "args": {"road": "ramp", "dz": 0.3},
                     "detected_by": "continuity elevated_internal / road_road steps"}]}
    # 4 approach with a grade break (short vertical curve) next to the abutment
    L = 220.0
    def zgb(s):     # 6 % ramp joining a level deck through a 12 m parabolic vertical curve centred at s = 110
        a, b = 104.0, 116.0
        if s <= a:
            return 1.0 + max(0.0, 0.06 * (s - 50.0)) if s > 50 else 1.0
        if s >= b:
            return 1.0 + 0.06 * (110.0 - 50.0)
        u = s - a
        return 1.0 + 0.06 * (a - 50.0) + 0.06 * u - 0.06 * u * u / (2 * (b - a))
    out["approach_grade_break"] = {
        "title": "6 % approach meeting a level deck through a 12 m vertical curve at the abutment",
        "roads": [road("main", line(0, 0, L, 0, 12), samples(zgb, 0, L, 1.0), samples(lambda s: -0.025, 0, L, 55.0),
                       samples(lambda s: 3.5, 0, L, 55.0), samples(lambda s: 3.5, 0, L, 55.0),
                       [[0, 110, "approach", 0], [110, L, "deck", 1]],
                       obs={"ds": 1.0, "noise_m": 0.005, "t": [-3.0, 0.0, 3.0]})],
        "under": [], "elements": [],
        "expect": {"joint_step_max_m": 0.0, "truth_residual_p95_max_m": 0.010, "truth_residual_max_m": 0.03},
        "capability": {"status": "solved", "reason": "LOCAL-MEASURED: production fit (h 5 m, default penalties) keeps a "
                       "12 m vertical curve within 0.03 m of truth from 1 m / 5 mm observations"},
        "bne_ref": ["CHANGELOG 1.5.x: 'driving into the ground at the end of a bridge', 'dip and a step where a bridge "
                    "meets its road' (D1 Presov)", "roadsys/src/prof.rs grade/comfort limits (A_MAX 0.3 m/s^2)"],
        "record": base_record("approach_grade_break", "slab", "L1", common_props(7.0, P(None, "unknown")),
                              L1_ELEMENTS, [{"road_id": "main", "s_range": [110, L], "level": 1}], []),
        "invalid": [{"id": "kink_at_abutment", "op": "kink", "args": {"road": "main", "s": 110, "slope": 0.12},
                     "detected_by": "continuity grade break (max_grade_break > grade_break_max)"}]}
    # 5 road deck over a railway; observations missing over the track (LiDAR shadow / no deck points)
    L = 200.0
    zr = bump(L, 0.5, 7.4, 38.0)
    out["road_over_rail_sparse_obs"] = {
        "title": "road deck over a 2-track railway; deck observations missing over the middle 70 m",
        "roads": [road("main", line(0, 0, L, 0, 9), samples(zr, 0, L, 2.0), samples(lambda s: -0.025, 0, L, 50.0),
                       samples(lambda s: 3.5, 0, L, 50.0), samples(lambda s: 3.5, 0, L, 50.0),
                       [[0, 55, "approach", 0], [55, 145, "deck", 1], [145, L, "approach", 0]],
                       obs={"ds": 1.5, "noise_m": 0.01, "t": [-3.0, 0.0, 3.0], "gap": [65, 135]})],
        "under": [{"id": "rail", "class": "rail", "poly": rect(92, -20, 108, 20), "z": 0.5,
                   "required_clearance": P(5.5, "procedural", "fixture policy value (ESTIMATE, not a standard)")}],
        "elements": [],
        "expect": {"clearance_rel": "rail", "slab_from_record": True},
        "capability": {"status": "unsolved", "reason": "profile fit has no hard clearance constraint; unobserved span "
                       "is penalty-interpolated (QP with bounds = BNE profile_qp.rs, solver install gated)"},
        "bne_ref": ["docs/BRIDGE_CLEARANCE.md (6 m target, logs instead of forcing)",
                    "CHANGELOG #324 Vitebsk: road bridge lying on the tracks it crosses",
                    "CHANGELOG #311/#345/#364: railway across the road under a rail bridge"],
        "record": base_record("road_over_rail_sparse_obs", "girder", "L1",
                              common_props(7.0, P(5.5, "procedural", "fixture policy value")), L1_ELEMENTS,
                              [{"road_id": "main", "s_range": [55, 145], "level": 1}],
                              [{"id": "rail", "class": "rail",
                                "required_clearance_m": P(5.5, "procedural", "fixture policy value")}]),
        "invalid": [{"id": "deck_sags_onto_rail_envelope", "op": "road_dz_window",
                     "args": {"road": "main", "s0": 85, "s1": 115, "dz": -2.5},
                     "detected_by": "clearance.declared_crossings"}]}
    # 6 rail deck over a road (railway overpass)
    out["rail_over_road"] = {
        "title": "railway viaduct (rail grade <= 1.25 %) over an at-grade road",
        "roads": [road("rail", line(0, 0, 400, 0, 9), samples(lambda s: 7.0, 0, 400, 10.0),
                       samples(lambda s: 0.0, 0, 400, 100.0), samples(lambda s: 2.5, 0, 400, 100.0),
                       samples(lambda s: 2.5, 0, 400, 100.0), [[0, 400, "deck", 1]], cls="rail")],
        "under": [{"id": "road_below", "class": "road", "poly": rect(190, -30, 210, 30), "z": 0.0,
                   "required_clearance": P(4.0, "procedural", "validate.policy road_headroom_min_m (provisional)")}],
        "elements": [],
        "expect": {"clearance_rel": "road_below", "rail_grade_max": 0.0125},
        "capability": {"status": "unsolved", "reason": "no rail reference-line owner in the compiler (BGT spoor are "
                       "polygons; OSM railway lines unused for decks) and no rail grade policy in validate.policy"},
        "bne_ref": ["CHANGELOG #949: rail viaduct decks spike up", "CHANGELOG #1024: road under a rail bridge keeps "
                    "the track's level", "CHANGELOG #370: roads dip under rail bridges"],
        "record": base_record("rail_over_road", "box_girder", "L1",
                              common_props(5.0, P(4.0, "procedural", "validate.policy road_headroom_min_m")),
                              L1_ELEMENTS, [{"road_id": "rail", "s_range": [0, 400], "level": 1}],
                              [{"id": "road_below", "class": "road",
                                "required_clearance_m": P(4.0, "procedural", "validate.policy")}],
                              form="multi_span_viaduct", carries="rail"),
        "invalid": [{"id": "rail_deck_on_road", "op": "road_dz", "args": {"road": "rail", "dz": -6.0},
                     "detected_by": "clearance.declared_crossings"}]}
    # 7 bridge over navigable water
    L = 300.0
    out["bridge_over_water"] = {
        "title": "deck over a navigable channel; navigation clearance above design water level",
        "roads": [road("main", line(0, 0, L, 0, 9), samples(bump(L, 2.0, 12.0, 70.0), 0, L, 2.0),
                       samples(lambda s: -0.02, 0, L, 75.0), samples(lambda s: 5.0, 0, L, 75.0),
                       samples(lambda s: 5.0, 0, L, 75.0), [[0, 40, "approach", 0], [40, 260, "deck", 1],
                                                            [260, L, "approach", 0]])],
        "under": [{"id": "channel", "class": "water", "poly": rect(110, -40, 190, 40), "z": 0.0,
                   "required_clearance": P(9.1, "procedural", "fixture value (ESTIMATE; real values come from a "
                                           "fairway source, UNVERIFIED)")}],
        "elements": [],
        "expect": {"clearance_rel": "channel", "navigational_clearance_status": "PASS"},
        "capability": {"status": "unsolved", "reason": "validate/clearance.py navigational_clearance is NOT_CHECKED "
                       "(no policy, no water-level / fairway source wired)"},
        "bne_ref": ["CHANGELOG PR #409: river bridges hold their real clearance over the water"],
        "record": base_record("bridge_over_water", "box_girder", "L1",
                              common_props(10.0, P(9.1, "procedural", "fixture value")), L1_ELEMENTS,
                              [{"road_id": "main", "s_range": [40, 260], "level": 1}],
                              [{"id": "channel", "class": "water",
                                "required_clearance_m": P(9.1, "procedural", "fixture value")}]),
        "invalid": [{"id": "deck_too_low_over_channel", "op": "road_dz_window",
                     "args": {"road": "main", "s0": 100, "s1": 200, "dz": -6.0},
                     "detected_by": "clearance.declared_crossings"}]}
    # 8-10 type-specific structures (L3 element sets; envelope intrusion is the physical invariant)
    for key, stype, roles, el_polys in (
            ("cable_stayed_pylon", "cable_stayed", ["pylon", "stay"],
             [("pylon_a", "pylon", rect(148, 5.6, 152, 7.6), 0.0, 60.0),
              ("pylon_b", "pylon", rect(148, -7.6, 152, -5.6), 0.0, 60.0)]),
            ("tied_arch", "arch", ["arch_rib", "hanger"],
             [("rib_l", "arch_rib", rect(60, 5.6, 240, 6.4), 9.0, 30.0),
              ("rib_r", "arch_rib", rect(60, -6.4, 240, -5.6), 9.0, 30.0)]),
            ("through_truss", "truss", ["truss_chord", "truss_diagonal"],
             [("chord_l", "truss_chord", rect(60, 5.6, 240, 6.2), 8.0, 16.0),
              ("chord_r", "truss_chord", rect(60, -6.2, 240, -5.6), 8.0, 16.0)])):
        L = 300.0
        out[key] = {
            "title": "%s: structural members beside the carriageway envelope (5.0 m each side)" % stype,
            "roads": [road("main", line(0, 0, L, 0, 9), samples(lambda s: 9.0, 0, L, 50.0),
                           samples(lambda s: -0.02, 0, L, 75.0), samples(lambda s: 5.0, 0, L, 75.0),
                           samples(lambda s: 5.0, 0, L, 75.0), [[0, 60, "approach", 0], [60, 240, "deck", 1],
                                                                [240, L, "approach", 0]])],
            "under": [],
            "elements": [{"id": i, "role": r, "poly": p, "z0": z0, "z1": z1} for i, r, p, z0, z1 in el_polys],
            "expect": {"envelope_free": True, "envelope_height_m": 4.5},
            "capability": {"status": "unsolved", "reason": "no type-specific structure generator (BRG-2) and "
                           "validate.clearance bridge_support counts only bearing piers + abutments (no load path "
                           "through %s)" % "/".join(roles)},
            "bne_ref": ["CHANGELOG: tower leg standing in the lanes of the other direction",
                        "CHANGELOG #65: Port Mann drawn as the arch bridge it replaced (source currency)",
                        "CHANGELOG 1.5.0: real bridge types from FHWA NBI + Wikidata"],
            "record": base_record(key, stype, "L3",
                                  common_props(10.0, P(None, "unknown"), spans=[60, 180, 60],
                                               supports=[60, 240], rail="steel_parapet", joints=[0, 300],
                                               basis_sp="inferred"),
                                  L1_ELEMENTS + [E("abut", "abutment", "PHYSICAL", "inferred"),
                                                 E("pier", "pier", "PHYSICAL", "inferred"),
                                                 E("par", "parapet", "PHYSICAL", "procedural"),
                                                 E("jt", "expansion_joint", "MATERIAL_LEVEL", "procedural",
                                                   collision=False)] +
                                  [E(r, r, "PHYSICAL" if r in ("pylon", "arch_rib", "truss_chord") else "VISUAL_ONLY",
                                     "procedural") for r in roles],
                                  [{"road_id": "main", "s_range": [60, 240], "level": 1}], []),
            "invalid": [{"id": "member_in_lanes", "op": "move_element", "args": {"element": el_polys[0][0], "dy": -4.0},
                         "detected_by": "clearance.min_separation (member above deck inside the envelope)"},
                        {"id": "record_type_without_members", "op": "record_drop_roles", "args": {"roles": roles},
                         "detected_by": "contract R5"}]}
    # 11 culvert under a road on fill (NVDB 'Bru i fylling' / Kulvert)
    out["culvert_under_fill"] = {
        "title": "4.6 m culvert under a road on fill: the road stays one at-grade surface (no deck, no slab)",
        "roads": [road("main", line(0, 0, 80, 0, 5), samples(lambda s: 2.7, 0, 80, 20.0),
                       samples(lambda s: -0.025, 0, 80, 40.0), samples(lambda s: 3.0, 0, 80, 40.0),
                       samples(lambda s: 3.0, 0, 80, 40.0), [[0, 80, "approach", 0]])],
        "under": [{"id": "barrel", "class": "culvert", "poly": rect(37.7, -8, 42.3, 8), "z": 0.4,
                   "crown_z": 1.9}],
        "elements": [],
        "expect": {"no_elevated_surface": True, "cover_min_m": 0.3},
        "capability": {"status": "partial", "reason": "Bergen release keeps the road at grade (report "
                       "bridges_not_emitted 'never_clears_ground (Bru i fylling)'), but no culvert feature or "
                       "passage is represented (L0 only)"},
        "bne_ref": ["CHANGELOG #138/#142: bridges sitting on the road they cross (short bridge filled in the DEM)"],
        "record": base_record("culvert_under_fill", "culvert", "L0",
                              {"deck_width_m": P(4.3, "measured", "NVDB-like Bredde (fixture)"),
                               "span_lengths_m": P([4.6], "measured", "NVDB-like Lengde (fixture)")},
                              [E("barrel", "culvert_barrel", "PHYSICAL", "inferred")], [], [],
                              carries="road"),
        "invalid": [{"id": "culvert_as_deck", "op": "make_deck", "args": {"road": "main", "s0": 37.7, "s1": 42.3},
                     "detected_by": "BRG-1 rule: culvert carries no elevated surface"}]}
    # 12 deck-over-deck stack: one ramp whose level changes along s (BNE Taiwan #866)
    out["stacked_levels_along_ramp"] = {
        "title": "ramp crossing two mainlines; mapped level 3 then 2 then 1 along s (one road, per-s levels)",
        "roads": [road("ramp", line(0, 0, 300, 0, 13), samples(lambda s: 17.0 - 0.04 * max(0.0, s - 90.0), 0, 300, 2.0),
                       samples(lambda s: -0.02, 0, 300, 75.0), samples(lambda s: 3.5, 0, 300, 75.0),
                       samples(lambda s: 3.5, 0, 300, 75.0),
                       [[0, 120, "deck", 3], [120, 250, "deck", 2], [250, 300, "deck", 1]]),
                  road("ml_a", line(90, -60, 90, 60, 7), samples(lambda s: 9.0, 0, 120, 20.0),
                       samples(lambda s: -0.02, 0, 120, 60.0), samples(lambda s: 5.0, 0, 120, 60.0),
                       samples(lambda s: 5.0, 0, 120, 60.0), [[0, 120, "deck", 2]]),
                  road("ml_b", line(200, -60, 200, 60, 7), samples(lambda s: 6.0, 0, 120, 20.0),
                       samples(lambda s: -0.02, 0, 120, 60.0), samples(lambda s: 5.0, 0, 120, 60.0),
                       samples(lambda s: 5.0, 0, 120, 60.0), [[0, 120, "deck", 1]])],
        "under": [], "elements": [],
        "expect": {"crossings": [["ramp", "ml_a", 4.5], ["ramp", "ml_b", 4.5]]},
        "capability": {"status": "solved", "reason": "per-section levels on ONE reference line (REF-1 sections); "
                       "residual: REF-2 does not yet declare crossings for refline slabs (REF-2-3 residual 4)"},
        "bne_ref": ["docs/TAIWAN_BRIDGE_LEVELS.md (#866, Changhua interchange: whole ramp promoted to level 3)"],
        "record": base_record("stacked_levels_along_ramp", "box_girder", "L1",
                              common_props(7.0, P(4.5, "procedural", "fixture policy")), L1_ELEMENTS,
                              [{"road_id": "ramp", "s_range": [0, 300], "level": 3}],
                              [{"id": "ml_a", "class": "deck", "required_clearance_m": P(4.5, "procedural", "fixture")},
                               {"id": "ml_b", "class": "deck", "required_clearance_m": P(4.5, "procedural", "fixture")}],
                              form="stacked"),
        "invalid": [{"id": "promote_whole_ramp", "op": "flatten_ramp_to", "args": {"road": "ramp", "s0": 150,
                     "s1": 250, "z": 6.3}, "detected_by": "clearance.declared_crossings (ramp vs ml_b)"}]}
    # 13 under-road with DEM contaminated by a filled short bridge (robust rejection)
    out["dem_filled_underpass"] = {
        "title": "at-grade road under a 14 m bridge; every under-road observation inside the bridge footprint is a deck height (DEM fill)",
        "roads": [road("under", line(0, 0, 120, 0, 7), samples(lambda s: 1.0, 0, 120, 20.0),
                       samples(lambda s: -0.025, 0, 120, 60.0), samples(lambda s: 3.0, 0, 120, 60.0),
                       samples(lambda s: 3.0, 0, 120, 60.0), [[0, 120, "approach", 0]],
                       obs={"ds": 1.0, "noise_m": 0.02, "t": [-2.5, 0.0, 2.5], "contaminate": [53, 67, 7.2]})],
        "under": [], "elements": [{"id": "overpass", "role": "deck_top", "poly": rect(53, -12, 67, 12), "z0": 6.0,
                                   "z1": 7.2}],
        "expect": {"under_truth_residual_max_m": 0.10, "headroom_min_m": 4.0},
        "capability": {"status": "unsolved", "reason": "LOCAL-MEASURED: the robust (Tukey IRLS, 8 rounds) single-source "
                       "fit follows a contiguous 14 m contaminated block (max error 6.26 m); needs class-level "
                       "rejection (AHN class 26 vs 2) or deck-footprint masking before the fit"},
        "bne_ref": ["CHANGELOG #138/#142: short bridge filled in at deck height, road under it dips",
                    "CHANGELOG #271: humps in roads that pass under a bridge"],
        "record": base_record("dem_filled_underpass", "slab", "L1",
                              common_props(24.0, P(4.0, "procedural", "validate.policy road_headroom_min_m")),
                              L1_ELEMENTS, [{"road_id": "overpass", "s_range": [0, 24], "level": 1}],
                              [{"id": "under", "class": "road",
                                                 "required_clearance_m": P(4.0, "procedural", "validate.policy")}]),
        "invalid": [{"id": "fit_follows_contamination", "op": "use_raw_obs", "args": {"road": "under"},
                     "detected_by": "truth residual / clearance.min_separation"}]}
    return out


# ---------------------------------------------------------------------------------------------------------------- real
def _nvdb(objs, oid):
    o = next(q for q in objs if q["id"] == oid)
    ev = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", []) if "eometri" not in e["navn"]}
    wkt = o["geometri"]["wkt"]
    xyz = [[float(c) for c in p.split()] for p in wkt[wkt.index("(") + 1:wkt.rindex(")")].split(",")]
    return ev, xyz


def real():
    out = {}
    raw = DATA / "raw"
    bru = json.loads((raw / "nvdb/bergen_slice1/vegobjekter_60_bru.json").read_text())["objekter"]
    tun = json.loads((raw / "nvdb/bergen_slice1/vegobjekter_67_tunnellop.json").read_text())["objekter"]
    ev_doc = json.loads((DATA / "derived/pointcloud/bergen_slice1/nvdb_deck_evidence.json").read_text())
    evid = {b["nvdb_id"]: b for b in ev_doc["bridges"]}
    lic_nvdb = {"licence_id": "NLOD-2.0", "attribution": "Contains data from NVDB, Statens vegvesen (NLOD 2.0)",
                "file": "raw/nvdb/bergen_slice1/vegobjekter_60_bru.json (DATA-3, sha256 in its provenance.json)"}
    ox, oy = -31300.0, 6733500.0
    frame = {"crs": "EPSG:25833 (NVDB srid 5973 = UTM33 + NN2000)", "origin": [ox, oy], "z": "NN2000 metres"}

    def loc(xyz):
        return [[R3(x - ox), R3(y - oy), R3(z)] for x, y, z in xyz]
    stype = {"Kassebru": "box_girder", "Platebru": "slab", "Kulvert": "culvert", "Tunnelportal": "portal_lid",
             "Støttemur": "retaining"}

    def map_type(bt):
        return next((v for k, v in stype.items() if bt.startswith(k)), "unknown")
    # Nonnekloppen (accepted by REF-2) -------------------------------------------------------------------------------
    ev, xyz = _nvdb(bru, 703759791)
    e = evid[703759791]
    out["real_bergen_nonnekloppen"] = {
        "title": "Nonnekloppen G/S-bru (NVDB 703759791), steel box, 79.5 m; REF-2 accepted group",
        "kind": "real-derived", "frame": frame, "licence": lic_nvdb,
        "nvdb": {"id": 703759791, "attrs": {k: ev.get(k) for k in ("Navn", "Byggverkstype", "Brukategori",
                                                                    "Materialtype", "Lengde", "Bredde", "Byggeår",
                                                                    "Lengste spenn")},
                 "centreline_xyz": loc(xyz)},
        "evidence": {k: e[k] for k in ("dom_minus_nvdb_median_mm", "dom_minus_nvdb_robust_sd_mm",
                                       "nvdb_minus_dtm_median_mm", "nvdb_z_range_mm", "n_samples")},
        "capability": {"status": "solved", "reason": "REF-2 release: landing 24.8 -> 0.0 mm (handoffs/REF-2-3.md)"},
        "record": base_record("real_bergen_nonnekloppen", map_type(ev["Byggverkstype"]), "L1",
                              {"deck_width_m": P(ev.get("Bredde"), "measured", "no.nvdb.bru:703759791 Bredde"),
                               "span_lengths_m": P(None, "unknown"),
                               "support_positions_s_m": P(None, "unknown"),
                               "clearance_min_m": P(None, "unknown"),
                               "material": P(ev.get("Materialtype"), "measured", "no.nvdb.bru:703759791 Materialtype"),
                               "built_year": P(ev.get("Byggeår"), "measured", "no.nvdb.bru:703759791 Byggeår"),
                               "pedestrian_facilities": P("footway_cycleway", "measured",
                                                          "no.nvdb.bru:703759791 Brukategori G/S-bru"),
                               "railing_type": P(None, "unknown"), "expansion_joints_s_m": P(None, "unknown")},
                              L1_ELEMENTS + [E("abut", "abutment", "PHYSICAL", "inferred")],
                              [{"road_id": "nvdb:703759791", "s_range": [0, R3(ev["Lengde"])], "level": 1}], [],
                              carries="footway")}
    out["real_bergen_nonnekloppen"]["record"]["structure_type_source"] = "no.nvdb.bru:703759791 Byggverkstype " + \
        ev["Byggverkstype"]
    # Nygardstangen viad V next to the Floyfjell sor portal lid and the Floyfjellstunnelen N bore ----------------------
    ev_v, xyz_v = _nvdb(bru, 272321376)
    ev_p, xyz_p = _nvdb(bru, 272321285)
    t = next(q for q in tun if q["id"] == 82299002)
    wkt = t["geometri"]["wkt"]
    txyz = [[float(c) for c in p.split()] for p in wkt[wkt.index("(") + 1:wkt.rindex(")")].split(",")][:6]
    out["real_bergen_viaduct_portal"] = {
        "title": "Nygardstangen viad V (box, 486 m) ending ~50 m from the Floyfjell sor portal lid over the "
                 "Floyfjellstunnelen N mouth",
        "kind": "real-derived", "frame": frame, "licence": lic_nvdb,
        "nvdb": {"viaduct": {"id": 272321376, "type": ev_v["Byggverkstype"], "length": ev_v["Lengde"],
                             "width": ev_v.get("Bredde"), "xyz_first8": loc(xyz_v[:8])},
                 "portal_lid": {"id": 272321285, "type": ev_p["Byggverkstype"], "width": ev_p.get("Bredde"),
                                "xyz": loc(xyz_p)},
                 "tunnel": {"id": 82299002, "name": "Fløyfjellstunnelen N", "xyz_first6": loc(txyz)}},
        "evidence": {"viaduct": {k: evid[272321376][k] for k in ("dom_minus_nvdb_median_mm", "nvdb_minus_dtm_median_mm",
                                                                 "nvdb_z_end_mm")},
                     "portal_lid": {k: evid[272321285][k] for k in ("dom_minus_nvdb_median_mm",
                                                                    "nvdb_minus_dtm_median_mm", "nvdb_z_end_mm")}},
        "expect": {"lid_over_bore_cover_min_m": 0.5},
        "capability": {"status": "unsolved", "reason": "REF-2 rejects approaches into tunnels / at foreign structures "
                       "(CONTACT_OVER_LEVEL0_PRISM, FREE_END_AT_FOREIGN_STRUCTURE; handoffs/REF-2-3.md); no "
                       "bridge/tunnel boundary owner"},
        "record": base_record("real_bergen_viaduct_portal", map_type(ev_v["Byggverkstype"]), "L1",
                              {"deck_width_m": P(ev_v.get("Bredde"), "measured", "no.nvdb.bru:272321376 Bredde"),
                               "span_lengths_m": P(None, "unknown"), "support_positions_s_m": P(None, "unknown"),
                               "clearance_min_m": P(None, "unknown")},
                              L1_ELEMENTS, [{"road_id": "nvdb:272321376", "s_range": [0, ev_v["Lengde"]], "level": 1}],
                              [], form="multi_span_viaduct")}
    # Erasmusbrug: PC-1 profile on the NWB axis; structure type NOT observed by any on-disk source ---------------------
    fits = json.loads((DATA / "derived/pointcloud/rotterdam_slice1/deck_fits.json").read_text())
    g = next(d for d in fits["decks"] if d["group_id"] == "deckgrp-710e805d5ce2c018")
    rx, ry = 92300.0, 435400.0
    out["real_rotterdam_erasmusbrug"] = {
        "title": "Erasmusbrug carriageway group (PC-1 deckgrp-710e805d, NWB 601435887 axis); structure type and "
                 "movable span not tagged in any on-disk source",
        "kind": "real-derived",
        "frame": {"crs": "EPSG:28992 RD + NAP", "origin": [rx, ry], "z": "NAP metres"},
        "licence": {"licence_id": "CC0-1.0", "attribution": "NWB Wegen (Rijkswaterstaat) and AHN4 (CC0 1.0) via PDOK; "
                    "PC-1 deck fit derived locally", "osm_facts": "(c) OpenStreetMap contributors, ODbL 1.0 "
                    "(tag facts of 1 way only, no geometry)"},
        "pc1": {"axis_xy": [[R3(x / 1000 - rx), R3(y / 1000 - ry)] for x, y in g["axis_mm"]], "s0": g["s0_mm"] / 1000,
                "h": g["h_mm"] / 1000, "a_m": [R3(a / 1000) for a in g["a_mm"]],
                "crossfall": [R3(b / 1e6) for b in g["b_um_per_m"]], "seg_code": g["seg_code"],
                "codes": fits["codes"]},
        "osm_facts": {"way": 45662382, "tags": {"bridge": "yes", "layer": "2", "highway": "secondary", "lanes": "2"},
                      "bridge:structure": None, "bridge:movable": None, "man_made=bridge outline": None},
        "capability": {"status": "unsolved", "reason": "REF-2 GATE_WINDOW rejection (R2-05 banded building parts "
                       "under the south ramp); type/movable span unobserved (L0/L1 record only)"},
        "record": base_record("real_rotterdam_erasmusbrug", "unknown", "L1",
                              {"deck_width_m": P(None, "unknown"), "span_lengths_m": P(None, "unknown"),
                               "support_positions_s_m": P(None, "unknown"),
                               "clearance_min_m": P(None, "unknown"),
                               "lanes": P(2, "measured", "osm:way/45662382 lanes (ODbL)")},
                              L1_ELEMENTS, [{"road_id": "nwb:601435887", "s_range": [55.0, 55.0 + 5.0 * 161],
                                             "level": 3}], [], movable="unknown",
                              conflicts=[]),
        "invalid": [{"id": "type_claimed_measured_without_source", "op": "record",
                     "args": {"set": ["structure_type", "cable_stayed"], "basis_key": "structure_type_basis",
                              "basis": "measured"}, "detected_by": "contract R4"}]}
    out["real_rotterdam_erasmusbrug"]["record"]["structure_type_basis"] = "unknown"
    return out


def main():
    cases = synthetic()
    for k, v in cases.items():
        v.setdefault("kind", "synthetic")
    if "--real" in sys.argv:
        cases.update(real())
    for k, v in sorted(cases.items()):
        v = dict({"schema": "brg1-fixture@1", "id": k}, **v)
        (HERE / (k + ".json")).write_text(json.dumps(v, ensure_ascii=False, indent=1, sort_keys=False) + "\n")
    print(len(cases), "fixtures written to", HERE)


if __name__ == "__main__":
    main()
