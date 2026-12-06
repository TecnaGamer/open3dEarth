"""MARK-2 country conventions registry (o3e.marking-conventions v2), rebuilt from MARK-DR1/DR3 (user-run Deep
Research, inputs not authority; same-family outputs) + VERIFY-1 (web-verified primary sources, 2026-12-04).

Every value is a record {value, source, verified, evidence}:
  value     integer millimetres / string / list / None. None = UNKNOWN: no primary value recovered; consumers must not
            substitute a guess (the generator emits nothing and reports the boundary state 'unknown-convention').
  source    document + table/clause (N302:2025, BABW, CROW 2024 section, our aerial test, ...)
  verified  VERIFIED-PRIMARY   primary text for THIS value was seen by VERIFY-1 (or by us); the reader can find it
            REPORTED-UNVERIFIED  stated by MARK-DR1/DR3 (inline citations unresolvable) and not seen at the primary
                                 source by anyone on this project -> must be re-read before it is called a standard
            UNKNOWN              value is None
  evidence  PUBLISHED  stated by an official/publisher document (whether or not WE verified it: see `verified`)
            MEASURED   measured by us on local data (one site: NOT a convention)
            ESTIMATE   engineering placeholder without source
Registry v1 (2015-draft N302, BNE secondary figures) is REPLACED, not extended: no 2015-draft value remains.
Agreement between DR1 and VERIFY-1 is not independent where both cite the same pages (AGENTS.md rule 4)."""
from __future__ import annotations

from ... import canon as _canon

VERSION = "o3e-marking-conventions@2"
VP, RU, UNK = "VERIFIED-PRIMARY", "REPORTED-UNVERIFIED", "UNKNOWN"
PUB, MEAS, EST = "PUBLISHED", "MEASURED", "ESTIMATE"
PROVENANCE = ("observed", "source-semantic", "rule-derived", "geometrically-inferred")


def _v(value, source, verified, evidence=PUB):
    if value is None:
        verified = UNK
    return {"value": value, "source": source, "verified": verified, "evidence": evidence}


def _m(value, source):
    """Measured on local data at ONE site (not a convention)."""
    return {"value": value, "source": source, "verified": "MEASURED-ONE-ROAD", "evidence": MEAS}


def _u(source):
    """UNKNOWN value: nothing recovered; never guessed."""
    return _v(None, source, UNK, EST)


_PATHS = {}


def record_path(rec):
    """'NO/pattern_mm/1000/le50' for a record OBJECT of REGISTRY (None for a record that is not part of it)."""
    if not _PATHS:
        for path, r in walk():
            _PATHS[id(r)] = "/".join(path)
    return _PATHS.get(id(rec))


def label(rec):
    """Compact '<evidence>/<verified>@<registry path>' string stored in generated markings' evidence fields: the claim
    names the registry record it rests on (INT-3b F1), so a validator can resolve it and compare."""
    base = f"{rec['evidence']}/{rec['verified']}"
    path = record_path(rec)
    return base if path is None else f"{base}@{path}"


def parse_label(item: str):
    """-> (evidence, verified, registry path | None) of one label item."""
    head, _, path = item.partition("@")
    ev, _, ver = head.partition("/")
    return ev, ver, (path or None)


def resolve(path: str):
    """Registry value record at a label's path, or None."""
    node = REGISTRY
    for p in path.split("/"):
        if not isinstance(node, dict) or p not in node:
            return None
        node = node[p]
    return node if isinstance(node, dict) and "verified" in node and "evidence" in node else None


_N = "N302:2025 (Statens vegvesen, in force 2025-02-21)"
_T31 = _N + " Table 3.1-1 pp.20-21"
_DR1 = "MARK-DR1"
_CROW = "CROW Richtlijnen bebakening en markering van wegen 2024"
_BABW = "Uitvoeringsvoorschriften BABW ch.IV (Stcrt 1997-239)"
SPEED_BANDS = {"le50": [0, 50], "60_80": [60, 80], "ge90": [90, None]}


def _p(l, g, src, ver=VP):
    return _v([l, g], src, ver)


REGISTRY = {
    "NO": {
        "traffic_side": "right",
        "speed_bands_kmh": _v(SPEED_BANDS, _T31 + " (three bands <=50, 60-80, >=90)", RU),
        # dash/gap (line_mm, gap_mm). 1000/1002/1012.2 dash+gap seen by VERIFY-1 in Table 3.1-1 (VERIFIED-PRIMARY);
        # 1008/1010 and 1006.x from DR1 only.
        "pattern_mm": {
            "1000": {"le50": _p(1000, 3000, _T31 + " code 1000 (1:3)"), "60_80": _p(3000, 9000, _T31 + " code 1000"),
                     "ge90": _p(3000, 9000, _T31 + " code 1000")},
            "1002": {"le50": _p(3000, 1000, _T31 + " code 1002 (3:1); cycle form 0.75/0.25 not used"),
                     "60_80": _p(9000, 3000, _T31 + " code 1002"), "ge90": _p(9000, 3000, _T31 + " code 1002")},
            "1008": {"le50": _p(2000, 2000, _DR1 + " on " + _T31 + " code 1008 (1/1 cycle-lane variant not used)", RU),
                     "60_80": _p(3000, 9000, _DR1 + " on " + _T31 + " code 1008", RU),
                     "ge90": _p(3000, 9000, _DR1 + " on " + _T31 + " code 1008", RU)},
            "1010": {b: _p(1000, 1000, _DR1 + " on " + _T31 + " code 1010 (1/1); Krav 7.5-6 p.67", RU)
                     for b in SPEED_BANDS},
            "1012.2": {"le50": _p(3000, 3000, _T31 + " code 1012.2 (3/3)"),
                       "60_80": _p(3000, 3000, _T31 + " code 1012.2 (3/3)"),
                       "ge90": _u(_T31 + " code 1012.2: >=90 value not recovered")},
            "1012.2_past_junction": _p(2000, 2000, _N + " s5.2 (2 m/2 m past larger accesses) and Table 3.1-1 fn g"),
            "1012.1_past_junction": _p(2000, 2000, _DR1 + " (priority-junction edge line derived from 1012.1: 2/2)", RU),
            "1014_boundary_if_crossable": _p(1000, 1000, _DR1 + " N302 s3.2 pp.21-22", RU),
            "warning_approach_intersection": _p(3000, 1000, _N + " s7.3.2 req. 3_1_1 (3 m/1 m, speed independent)"),
        },
        "solid_codes": {"1012.1": _v("solid", _DR1 + " on " + _T31 + " code 1012.1 (solid edge line, roads with centre "
                                    "marking)", RU),
                        "1004": _v("solid", _T31 + " code 1004 sperrelinje (solid)", RU)},
        "width_mm": {
            "base": _v(100, _T31 + " (general rule 0.10 m centre/lane/edge)", RU),
            "wide": _v(150, _T31 + " (0.15 m where >=60 km/h, lane >= 3.25 m, paved >= 7.5 m; from DR1)", RU),
            "wide_rule": _v({"min_speed_kmh": 60, "min_lane_mm": 3250, "min_paved_mm": 7500},
                            _T31 + " general rule (DR1; condition text, not re-read)", RU),
            "ge90_line": _v(150, _T31 + " (>=90 km/h lines 0.15 m)", RU),
            "ge90_edge_motorway": _v(300, _T31 + " motorway edge 0.30 m (DR1)", RU),
            "skillelinje_le50": _v(200, _T31 + " code 1008 (0.20 m at <=50)", RU),
            "stop_line_1020": _u(_N + " Table 3.3-1 p.23 (graphical; number not recovered)"),
            "give_way_1022_triangle": _u(_N + " Table 3.3-1 p.23 (graphical; number not recovered)"),
            "zebra_1024_stripe_cycle_road": _v(250, _N + " s8.1 pp.79-80 (cycle road only)", RU),
            "zebra_1024_stripe_carriageway": _u(_N + " Table 3.3-1 (graphical)"),
        },
        "centre_line_min_paved_mm": _v(6000, _N + " (DR1; paved < 6.0 m marked as one-lane road, no centre line; fig. "
                                       "5.5 m line centres + 2 x 0.25 m)", RU),
        "edge_line_centre_from_asphalt_mm": _v(250, _N + " Krav 5.5-2_1 p.42 (DR1: multi-lane roads, line CENTRE >= 0.25 m "
                                                "from asphalt edge/kerb)", RU),
        "colour": {"opposing_flows": _v("yellow", "skiltforskriften s21 (DR1; Lovdata)", RU),
                   "other": _v("white", "skiltforskriften s21 (DR1; Lovdata)", RU)},
        "stop_line_before_crossing_mm": _v(2000, _N + " Krav 7.5-8 p.68 (stop line >= 2.0 m before pedestrian crossing, "
                                           "signals)", RU),
        "stop_line_before_edge_line_mm": _v(1000, _N + " Krav 7.3.2-8 p.62 (about 1 m before the priority road's dashed "
                                            "edge line)", RU),
        "arrow_length_mm": {"le60": _v(5000, _N + " Fig. 3.4-1 pp.25-26 (DR1)", RU),
                            "ge70": _v(7500, _N + " Fig. 3.4-1 pp.25-26 (DR1)", RU)},
        "arrow_spacing_mm": _v([20000, 30000], _N + " Krav 7.3.2-4/5 p.62 (min two arrows in a turning lane)", RU),
        "structure_rules": {
            "default": _v("continue", "DEDUCED: N302 gives no generic bridge/tunnel change; paint continues", "DEDUCED-DEFAULT", EST),
            "narrow_bridge": _v("follow N302 s5.4 narrowing transition", _N + " s5.4 (DR1)", RU),
            "tunnel_two_way": _v("1000 not allowed as centre line; replacement code not resolved",
                                 _N + " (DR1: tunnels)", RU),
        },
        "junction": {"guide_line_code": _v("1010", _N + " Krav 7.5-6 p.67 (lane separators end at the stop line; "
                                           "1010 through the conflict area if guidance needed; yellow if it "
                                           "continues a centre line)", RU),
                     "lane_lines_continue_through_conflict_area": _v(False, _N + " Krav 7.5-6 (DR1/DR3)", RU)},
        "nvdb_types": {"99": "Vegoppmerking, langsgaende", "519": "Vegoppmerking, tverrgaende", "616": "Feltstrekning",
                       "953": "Sykkelfelt", "174": "Gangfelt", "836": "Vegoppmerking, forsterket"},
        "nvdb_99_width_enum_mm": _v([100, 350], "NVDB type 99 'Bredde enkeltlinje' allowed values 0.10..0.35 m "
                                    "(data catalogue; says which values exist, not which applies)", RU),
    },
    "NL": {
        "traffic_side": "right",
        "colour": {"default": _v("white", "RVV 1990 / CROW (DR1: white unless a yellow parking-restriction marking)", RU),
                   "parking_restriction": _v("yellow", _BABW + " s2(2) (yellow dashed restriction patterns)", VP)},
        # legal minima actually seen by VERIFY-1
        "width_floor_mm": _v(100, _BABW + " s1(2): general line minimum 0.10 m", VP),
        "stop_line_min_width_mm": _v(200, _BABW + " s1(2) minimum 0.20 m (also CROW 2.2.2)", VP),
        "stop_line_min_width_at_B7_mm": _v(300, _BABW + " s2(6) minimum 0.30 m at B7", VP),
        "continuous_line_min_length_mm": _v(20000, _BABW + " s2(4)", VP),
        # road categories (CROW 2024 s2.1/3.1 + Handboek wegontwerp buiten de bebouwde kom tab.18.2, via DR1).
        # style(role) = {width_mm, line_mm/gap_mm | solid, ...}
        "category": {
            "stroomweg": {
                "lane_line": {"width_mm": _v(150, _CROW + " s2.1.1 (DR1: 0.15 m on stroomwegen)", RU),
                              "pattern": _p(3000, 9000, _CROW + " s1.6/6.4.1 (3-9, 0.15 m; ramp example)", RU)},
                "centre_line": {"width_mm": _v(150, _CROW + " s2.1.1", RU), "pattern": _u("stroomweg centre: n/a")},
                "edge_line": {"width_mm": _u(_CROW + " s3.1: stroomweg edge width not separately recovered"),
                              "pattern": _v("solid", _CROW + " s3.1 (VERIFY-1 read the guest page: solid outside edges "
                                            "on stroomwegen)", VP)},
            },
            "gebiedsontsluitingsweg": {
                "outside": {
                    "centre_line": {"width_mm": _v(150, _CROW + " s3.1; Handboek tab.18.2 (0.15 m continuous)", RU),
                                    "pattern": _v("solid", _CROW + " s3.1; Handboek tab.18.2", RU)},
                    "edge_line": {"width_mm": _v(150, _CROW + " s3.1; Handboek tab.18.2 (0.15 m, 3-3)", RU),
                                  "pattern": _p(3000, 3000, _CROW + " s3.1 (dashed outside edges on rural GOW seen "
                                                "by VERIFY-1; 3-3 / 0.15 m from DR1)", RU)},
                    "lane_line": {"width_mm": _v(150, _CROW + " s3.1; Handboek tab.18.2 (2x2 roads)", RU),
                                  "pattern": _p(3000, 9000, _CROW + " s3.1; Handboek tab.18.2 (3-9)", RU)},
                    "block_line": {"width_mm": _v(450, _CROW + " s6.1.1 (exit lanes outside built-up)", RU),
                                   "pattern": _p(1000, 3000, _CROW + " s6.1.1 (1-3)", RU)},
                },
                "built_up": {
                    "centre_line": {"width_mm": _u("built-up GOW centre: not recovered"),
                                    "pattern": _u("built-up GOW centre: not recovered")},
                    "edge_line": {"width_mm": _u("built-up GOW edge width: not recovered"),
                                  "pattern": _u("built-up GOW edge pattern: not recovered by DR1/VERIFY-1")},
                    "lane_line": {"width_mm": _u("built-up GOW lane line width: not recovered (1-3 approach 0.10 m "
                                                 "is for approach lanes only)"),
                                  "pattern": _u("built-up GOW lane line pattern: not recovered")},
                    "block_line": {"width_mm": _v(300, _CROW + " s6.1.1 (exit lanes inside built-up)", RU),
                                   "pattern": _p(1000, 3000, _CROW + " s6.1.1 (1-3)", RU)},
                },
            },
            "erftoegangsweg_I": {
                "lane_line": {"width_mm": _v(100, _CROW + " s2.1.1 (0.10 m on erftoegangswegen)", RU),
                              "pattern": _u("ETW lane line pattern not recovered")},
                "centre_line": {"width_mm": _v(100, _CROW + " s2.1.1", RU),
                                "pattern": _v("none", _CROW + " EHK (outside built-up: type I edge only, normally no "
                                              "centre marking)", RU)},
                "edge_line": {"width_mm": _v(100, _CROW + " s2.1.1 (width class 0.10 m)", RU),
                              "pattern": _u("ETW I edge pattern (solid vs dashed) not recovered")},
            },
            "erftoegangsweg_II": {
                "lane_line": {"width_mm": _u("n/a"), "pattern": _v("none", _CROW + " EHK (type II: neither edge nor "
                                                                  "centre line)", RU)},
                "centre_line": {"width_mm": _u("n/a"), "pattern": _v("none", _CROW + " EHK type II", RU)},
                "edge_line": {"width_mm": _u("n/a"), "pattern": _v("none", _CROW + " EHK type II", RU)},
            },
        },
        "edge_line_offset_mm": _u("CROW/RVV: no nationwide edge-line offset recovered (DR1: insufficient evidence)"),
        "centre_line_min_paved_mm": _u("no Dutch geometric threshold; EHK category decides (DR1)"),
        "approach_lane_line": {   # lane separation on junction approaches (CROW s2.1.2 / signal-junction examples)
            "pattern": _p(1000, 3000, _CROW + " s2.1.2 (DR1: 1-3 near junctions)", RU),
            "width_built_up_mm": _v(100, _CROW + " signal-junction example (1-3, 0.10 m built-up)", RU),
            "width_outside_mm": _v(150, _CROW + " (0.15 m outside built-up)", RU),
            "continuous_length_mm": {"le50": _v(10000, _CROW + " s2.1.2 (10 m at 50 km/h)", RU),
                                     "gt50": _v(15000, _CROW + " s2.1.2 (15 m above 50 km/h)", RU)},
        },
        # separate MEASURED entry: ONE road, not a convention. verified = MEASURED-ONE-ROAD (we saw the pixels)
        "measured_one_road": {
            "vasteland_s100_50kmh_lane_line": _m([1120, 2760], "PDOK Actueel_orthoHR 8 cm crop, Vasteland S100 "
                                                 "(Rotterdam), 32 runs, dash p50 / gap p50 (MARK-1 ortho_eval; "
                                                 "handoffs/MARK-1-final.md)"),
            "vasteland_edge_lines": _m("solid", "same crop: solid edge lines visible (presence/pattern only; width "
                                       "NOT measurable, FWHM 0.24 m)"),
            "grid_equivalent_lane_pattern_mm": _m([1000, 3000], "nearest convention-grid pattern (CROW 1-3) to the "
                                                  "measurement; NOT confirmed as the rule for this road"),
        },
        "shark_teeth": {"base_mm": _v(500, _CROW + " s2.2.1", RU),
                        "height_built_up_mm": _v(500, _CROW + " s2.2.1", RU),
                        "height_outside_mm": _v(700, _CROW + " s2.2.1", RU),
                        "gap_mm": _v(500, _CROW + " s2.2.1 (in principle about equal to the base)", RU),
                        "cycle_size_mm": _v([300, 300], _CROW + " s2.2.1", RU)},
        "zebra": {"min_width_mm": _v(4000, _BABW + " s2(9) at least 4 m wide", VP),
                  "stripe_mm": _v(500, _CROW + " s10.1 (0.50 m; BABW s2(9) allows 0.4-0.6 m, VERIFIED-PRIMARY range)", RU),
                  "gap_mm": _v(500, _CROW + " s10.1", RU),
                  "stripe_range_mm": _v([400, 600], _BABW + " s2(9)", VP)},
        "arrow_length_mm": {"le60": _v(5000, _CROW + " s7.3.2.1.2", RU), "ge70": _v(7500, _CROW + " s7.3.2.1.2", RU),
                            "cycle_lane": _v(2500, _CROW + " s7.3.2.1.2", RU),
                            "per_approach_lane": _v(3, "DR1/CROW: 3 arrows per approach lane", RU)},
        "arrow_spacing_mm": {"len5": _v([15000, 30000], _CROW + " s7.3.2.1.2", RU),
                             "len7_5": _v([20000, 30000], _CROW + " s7.3.2.1.2", RU)},
        "junction": {"guide_line_pattern": _p(1000, 1000, _CROW + " signal-junction guidance (1-1)", RU),
                     "lane_lines_continue_through_conflict_area": _v(False, _CROW + " (main-road longitudinal lines "
                                                                     "interrupted at crossing areas; DR1)", RU)},
        "structure_rules": {"default": _v("continue", "DEDUCED: no Dutch generic bridge/tunnel rule recovered "
                                          "(DR1: insufficient evidence); paint continues", "DEDUCED-DEFAULT", EST)},
        "ehk_note": _v("GOW: centre solid, broken edges outside built-up; ETW I edge only; ETW II none",
                       _CROW + " EHK (DR1)", RU),
    },
}

def get(country: str, *path):
    """Value record at REGISTRY[country][path...]; KeyError if absent (no silent default)."""
    node = REGISTRY[country]
    for p in path:
        node = node[p]
    if not (isinstance(node, dict) and "verified" in node and "evidence" in node):
        raise KeyError(f"{country}/{'/'.join(map(str, path))} is not a value record")
    return node


def walk(node=None, prefix=()):
    """Yield (path, record) for every value record (for audits and tests)."""
    node = REGISTRY if node is None else node
    if isinstance(node, dict) and "verified" in node and "evidence" in node:
        yield prefix, node
        return
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, dict):
                yield from walk(v, prefix + (k,))


def unverified_report():
    """{verified-flag: [path, ...]} over the whole registry (hand-back list of what is still unverified)."""
    out = {}
    for path, r in walk():
        out.setdefault(r["verified"], []).append("/".join(path))
    return out


def digest() -> str:
    return _canon.digest_obj({"version": VERSION, "registry": REGISTRY})


def to_record() -> dict:
    return {"version": VERSION, "digest": digest(), "registry": REGISTRY}
