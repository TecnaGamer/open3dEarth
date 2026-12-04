"""MARK-1 data contract: marking taxonomy, lane table, stable IDs, evidence labels. Pure (no I/O, no randomness).

Coordinates: every marking is authored in the (s, t) frame of ONE lane-carrying reference line (s = arc length from the
road key's origin in metres, t = lateral offset, positive LEFT of +s, OpenDRIVE convention). Plan/3D positions are a
derived projection onto the delivered road surface (drape.py)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

EVIDENCE = ("OBSERVED", "INFERRED", "PROCEDURAL", "UNKNOWN")
# MARK-2 provenance class of a generated feature (DR3). Ordered by strength.
#   observed              paint object seen in an observed marking dataset / imagery (geometry AND existence)
#   source-semantic       the SOURCE states the semantics (lane table, turn:lanes, NVDB code) but not the paint geometry
#   rule-derived          produced by a country convention rule from source-semantic lane data
#   geometrically-inferred depends on a geometric guess (width-share lane positions, junction-zone radius, continuation
#                         across a conflict area, connector)
# Invariant: ONLY `observed` features may confirm topology; inferred paint never confirms inferred topology.
PROVENANCE = ("observed", "source-semantic", "rule-derived", "geometrically-inferred")
MAY_CONFIRM_TOPOLOGY = frozenset({"observed"})
CONTENT_CLASS = "VISUAL_ONLY"

# type -> (geometry kind, semantic note). Geometry kinds: line (longitudinal centreline polyline + width + pattern),
# transverse (line across lanes at one s), area (outline + fill pattern), symbol (anchor + heading + symbol code).
TYPES = {
    "centre_line":        ("line", "separates opposing traffic directions"),
    "lane_line":          ("line", "separates lanes of the same direction"),
    "edge_line":          ("line", "carriageway edge (right or left of a direction group)"),
    "warning_line":       ("line", "long-dash line announcing a solid line / hazard"),
    "no_crossing_line":   ("line", "solid line that may not be crossed (between same or opposing lanes)"),
    "turn_lane_line":     ("line", "boundary of a turn lane"),
    "bus_lane_line":      ("line", "boundary of a bus / psv lane"),
    "cycle_lane_line":    ("line", "boundary of an on-carriageway cycle lane"),
    "block_line":         ("line", "short-dash wide line at merge / diverge / weaving (NL blokmarkering)"),
    "gore_outline":       ("line", "channelising line around an exit / entry gore"),
    "parking_bay_line":   ("line", "parking lane / bay boundary"),
    "junction_guide_line": ("line", "short-dash guide line through a junction"),
    "stop_line":          ("transverse", "stop line across the approach lanes"),
    "give_way_line":      ("transverse", "give-way line (dashed transverse)"),
    "give_way_triangles": ("transverse", "give-way triangles (NL haaientanden)"),
    "pedestrian_crossing": ("area", "zebra / marked pedestrian crossing"),
    "cycle_crossing":     ("area", "marked cycle crossing"),
    "hatch_chevron":      ("area", "hatched / chevron area (gore, median)"),
    "arrow":              ("symbol", "lane direction arrow; code = through|left|right|through_left|...|merge"),
    "text":               ("symbol", "text symbol (BUS, STOP, ...)"),
    "bicycle_symbol":     ("symbol", "bicycle pictogram"),
    "regional_symbol":    ("symbol", "country-specific symbol (code from the conventions registry)"),
}
COLOURS = ("white", "yellow", "red_surface", "green_surface", "blue", "unknown")
MATERIALS = ("paint", "thermoplastic", "cold_plastic", "tape", "unknown")       # semantic; retroreflectivity separate
PATTERN_KINDS = ("solid", "dashed", "double_solid", "solid_dashed", "dashed_solid")

# lane types (OpenDRIVE-like) and directions relative to +s
LANE_TYPES = ("driving", "bus", "bicycle", "turn", "parking", "shoulder", "median", "unknown")
DIRECTIONS = ("forward", "backward", "both", "none")


@dataclass
class Lane:
    lane_id: int                 # OpenDRIVE: > 0 left of the reference line, < 0 right (no 0)
    type: str
    direction: str
    width_frac: float            # share of the carriageway width (equal split INFERRED unless observed)
    evidence: dict = field(default_factory=dict)    # property -> EVIDENCE
    turn: str = ""               # OSM turn:lanes token for this lane (observed) or ""

    def __post_init__(self):
        if self.lane_id == 0 or self.type not in LANE_TYPES or self.direction not in DIRECTIONS:
            raise ValueError(f"bad lane {self}")


@dataclass
class LaneTable:
    """Lanes ordered from LEFT edge to RIGHT edge (t decreasing). Boundaries t_k(s) = tl(s) - cumsum(frac) * w(s)
    where tl / tr are the carriageway edges; there are len(lanes) + 1 boundaries (0 = left edge, n = right edge)."""
    road_key: str
    lanes: list
    country: str
    traffic_side: str = "right"
    source: str = ""
    evidence: dict = field(default_factory=dict)

    def __post_init__(self):
        s = sum(l.width_frac for l in self.lanes)
        if self.lanes and abs(s - 1.0) > 1e-9:
            raise ValueError(f"{self.road_key}: lane fractions sum {s} != 1")
        ids = [l.lane_id for l in self.lanes]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.road_key}: duplicate lane ids {ids}")

    def boundary_fracs(self):
        """[0, f1, f1+f2, ..., 1] measured from the LEFT edge."""
        out, acc = [0.0], 0.0
        for l in self.lanes:
            acc += l.width_frac
            out.append(acc)
        out[-1] = 1.0
        return out

    def sides(self, k):
        """(lane left of boundary k, lane right of boundary k); None at an edge."""
        left = self.lanes[k - 1] if k >= 1 else None
        right = self.lanes[k] if k < len(self.lanes) else None
        return left, right

    def to_record(self):
        return {"road_key": self.road_key, "country": self.country, "traffic_side": self.traffic_side,
                "source": self.source, "evidence": dict(sorted(self.evidence.items())),
                "lanes": [{"lane_id": l.lane_id, "type": l.type, "direction": l.direction,
                           "width_ppm": int(round(l.width_frac * 1e6)), "turn": l.turn,
                           "evidence": dict(sorted(l.evidence.items()))} for l in self.lanes]}


def boundary_role(table: LaneTable, k: int):
    """Semantic role of lane boundary k from lane topology (never from geometry): edge_line | centre_line |
    lane_line | bus_lane_line | cycle_lane_line | parking_bay_line | None (no marking: e.g. both sides none)."""
    left, right = table.sides(k)
    if left is None or right is None:
        lane = right if left is None else left
        if lane.type in ("parking", "shoulder", "median"):
            return None
        return "edge_line"
    types = {left.type, right.type}
    if types == {"bicycle"} and {left.direction, right.direction} == {"forward", "backward"}:
        return "centre_line"          # two-way cycle track: opposing directions
    if "parking" in types:
        return "parking_bay_line"
    if "bicycle" in types:
        return "cycle_lane_line"
    if "bus" in types:
        return "bus_lane_line"
    dl, dr = left.direction, right.direction
    if {dl, dr} == {"forward", "backward"}:
        return "centre_line"
    if "both" in (dl, dr):
        return "centre_line"          # two-way turn lane edges behave as centre lines
    if dl == dr and dl in ("forward", "backward"):
        return "turn_lane_line" if "turn" in types else "lane_line"
    return None


def may_confirm_topology(provenance: str) -> bool:
    if provenance not in PROVENANCE:
        raise ValueError(f"unknown provenance {provenance!r}")
    return provenance in MAY_CONFIRM_TOPOLOGY


def marking_id(road_key: str, mtype: str, slot: str, s0_mm: int) -> str:
    """Stable ID: digest of the semantic identity (road key, type, lane-topology slot, start station rounded to 1 m in
    the road's own measure). Independent of tiles, release feature IDs, source file order and draping."""
    s_m = int(round(s0_mm / 1000.0))
    h = hashlib.sha256(f"o3e.marking/1|{road_key}|{mtype}|{slot}|{s_m}".encode()).hexdigest()
    return "mk-" + h[:20]
