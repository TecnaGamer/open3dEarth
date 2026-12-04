"""MARK-1 country conventions registry (o3e.marking-conventions v1). Every number carries a basis label; nothing is
presented as a standard that was not read in a primary document (sources: compiler/real/markings/SOURCES.md).

Basis labels:
  PUBLISHED-DRAFT  read in an official primary document that is NOT the edition in force (NO: Statens vegvesen N302
                   hearing draft, January 2015, table 3.1 pp. 22-23; the in-force N302:2025 is a web viewer, unread)
  PUBLISHED-ENUM   an allowed-value list read in an official data catalogue (NVDB type 99 Bredde enkeltlinje 0.10 ..
                   0.35 m) - says which values exist, not which applies
  SECONDARY        recorded by BeamNG.Earth docs/research/2026-10-28-road-markings-standards.md (labelled secondary by
                   BNE itself; CROW RBBV not read by us: CROW ASVV/RBBV paywalled; RVV 1990 page bot-blocked)
  ESTIMATE         engineering placeholder, no source; must be replaced by an observation or a primary source
Values are integer millimetres. A consumer must read `basis` before treating a value as authoritative."""
from __future__ import annotations

from ... import canon as _canon

VERSION = "o3e-marking-conventions@1"


def _v(value, basis, ref):
    return {"value": value, "basis": basis, "ref": ref}


_N302 = "N302 hearing draft 2015, table 3.1 pp.22-23 (vegvesen.no); in-force N302:2025 unread"
_BNE_NL = "BNE research doc s3.3 (secondary; CROW RBBV not read)"

REGISTRY = {
    "NO": {
        "traffic_side": "right",
        "colour": {
            "centre_line": _v("yellow", "PUBLISHED-DRAFT", _N302 + ": yellow separates opposing directions"),
            "left_edge_one_way": _v("yellow", "PUBLISHED-DRAFT", _N302 + ": yellow left edge on one-way ramps/streets"),
            "default": _v("white", "PUBLISHED-DRAFT", _N302),
        },
        "width_mm": {
            "line_le50": _v(100, "PUBLISHED-DRAFT", _N302 + ": 0.10 m midtlinje/delelinje/kantlinje"),
            "line_ge60_wide": _v(150, "PUBLISHED-DRAFT", _N302 + ": 0.15 m at >= 60 km/h, lane >= 3.25 m, paved >= 7.5 m"),
            "edge_motorway_ge90": _v(300, "PUBLISHED-DRAFT", _N302),
            "stop_line": _v(500, "ESTIMATE", "N302 says 'bred heltrukken linje'; width not extracted"),
        },
        # (line_mm, gap_mm)
        "pattern_mm": {
            "lane_line_le50": _v([1000, 3000], "PUBLISHED-DRAFT", _N302 + ": kjorefeltlinje 1000 <= 50 km/h"),
            "lane_line_60_80": _v([3000, 9000], "PUBLISHED-DRAFT", _N302 + ": kjorefeltlinje 1000 60-80 km/h"),
            "lane_line_ge90": _v([3000, 9000], "PUBLISHED-DRAFT", _N302),
            "warning_le50": _v([3000, 1000], "PUBLISHED-DRAFT", _N302 + ": varsellinje 1002 (footnote 0.75/0.25 unresolved)"),
            "warning_60_80": _v([9000, 3000], "PUBLISHED-DRAFT", _N302),
            "edge_dashed": _v([3000, 3000], "PUBLISHED-DRAFT", _N302 + ": kantlinje stiplet 1012.2"),
            "edge_dashed_junction": _v([2000, 2000], "PUBLISHED-DRAFT", _N302),
        },
        "edge_offset_mm": _v(0, "ESTIMATE", "line outer edge at the paved edge; N302 placement not read"),
        "min_centre_width_mm": _v(5500, "ESTIMATE", "no primary threshold read for NO"),
        "nvdb_types": {"99": "Vegoppmerking, langsgaende", "519": "Vegoppmerking, tverrgaende", "616": "Feltstrekning",
                       "953": "Sykkelfelt", "174": "Gangfelt", "836": "Vegoppmerking, forsterket"},
    },
    "NL": {
        "traffic_side": "right",
        "colour": {"default": _v("white", "SECONDARY", _BNE_NL + "; RVV 1990 Bijlage 1 L-series not read (bot check)")},
        "width_mm": {
            "line_municipal": _v(100, "SECONDARY", _BNE_NL + ": 0.10 m municipal roads"),
            "line_rural": _v(150, "SECONDARY", _BNE_NL + ": 0.15 m rural / motorway"),
            "stop_line": _v(300, "ESTIMATE", "not read"),
        },
        "pattern_mm": {
            "lane_line_rural": _v([3000, 9000], "SECONDARY", _BNE_NL + ": deelstreep 3-9"),
            "warning": _v([9000, 3000], "SECONDARY", _BNE_NL + ": 9-3"),
            "block": _v([1000, 3000], "SECONDARY", _BNE_NL + ": blokmarkering 1-3, 0.30-0.45 m wide"),
            "junction_guide": _v([1000, 1000], "SECONDARY", _BNE_NL + ": 1-1 through junctions"),
            "edge_dashed": _v([3000, 3000], "SECONDARY", _BNE_NL + ": 3-3 broken edge line 60/80 km/h"),
            "centre_urban": _v([3000, 9000], "ESTIMATE", "urban centre line pattern not read; rural 3-9 reused"),
            "lane_line_urban": _v([1000, 3000], "LOCAL-MEASURED",
                                  "ONE road (Vasteland S100, 50 km/h) on PDOK Actueel_orthoHR 8 cm: dash p50 1.12 m, gap "
                                  "p50 2.72 m (MARK-1 ortho_eval); not a convention source"),
        },
        "edge_offset_mm": _v(0, "ESTIMATE", "not read"),
        "min_centre_width_mm": _v(5500, "ESTIMATE", "not read"),
        "ehk_note": _v("GOW80: double solid centre, broken edges; ETW60: no centre, broken edges", "SECONDARY", _BNE_NL),
    },
}


def get(country: str, *path):
    """Value record {value, basis, ref} at REGISTRY[country][path...]; KeyError if absent (no silent default)."""
    node = REGISTRY[country]
    for p in path:
        node = node[p]
    if not (isinstance(node, dict) and "basis" in node):
        raise KeyError(f"{country}/{'/'.join(path)} is not a value record")
    return node


def digest() -> str:
    return _canon.digest_obj({"version": VERSION, "registry": REGISTRY})


def to_record() -> dict:
    return {"version": VERSION, "digest": digest(), "registry": REGISTRY}
