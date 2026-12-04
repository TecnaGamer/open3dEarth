"""Declared validation policy (VAL-1). Every threshold a check compares against lives here, is recorded in every
result, and is reversible. Values marked provisional have no cited source; they are semantic choices for the M2
baseline, not tuned to pass (docs/VALIDATION_BASELINE.md). Changing any value changes every cache key."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

# Class semantics (DEDUCED from compiler/real/scene*.py emission rules; recorded in every result).
WALKABLE = ("road", "road_verge", "deck_surface", "terrain", "structure", "ground_unclassified", "tunnel_road",
            "bridge_structure", "footway")         # M3-T3 / decision P: footway = walkable-only (not drivable)
DRIVABLE = ("road", "tunnel_road", "bridge_structure")
TRAVEL = ("road", "road_verge", "deck_surface", "bridge_structure", "tunnel_road", "footway")   # surfaces a bridge/ramp carries
UP_FACING = ("road", "road_verge", "deck_surface", "terrain", "structure", "ground_unclassified", "tunnel_road",
             "water", "footway")                       # open surfaces that must face up (bridge/bore/prisms have undersides)
PRISMS = ("building", "bridge_pier")        # extruded solids, open at the base by construction
ELEVATED_CLASSES = ("bridge_structure", "deck_surface")
KERB_CLASSES = ("kerb",)                    # M3-T3: vertical physical kerb faces between a drivable and a walkable side
LINE_CLASSES = ("road_centerline",)        # centreline profile population: by semantic class, never by geometry shape
INSTANCE_CLASSES = ("tree", "pole", "streetlight", "sign", "bench")    # M3-V2 PHYSICAL instance proxies (open prism +
                                            # cap) or VISUAL-ONLY lines: obstacles judged like prisms, never floors


@dataclass(frozen=True)
class Policy:
    version: str = "val-policy@5"
    # geometry
    vertical_sin: float = 0.0174524                 # |n_z| / |n| below sin(1 deg): vertical (wall) triangle
    tiny_area_m2: float = 1e-6                      # reported count only (exact-zero area is the FAIL criterion)
    visual_max_error_m: float = 0.001               # glb float32 vs features.json (declared by the exporter)
    prism_base_tol_m: float = 0.010                 # boundary edge "at the base" if both h <= base + this (h = z +
                                                    # r^2/2R; residual geoid slope ~1e-5 over a footprint)
    t_junction_tol_m: float = 0.0001                # boundary edge on another boundary edge (quanta 7.6 um + snap)
    self_overlap_floor_m2: float = 1e-6             # GEOS float overlay noise floor for 2.5D self-overlap
    # coverage
    hole_floor_m2: float = 1e-4                     # holes below are COUNTED separately (never dropped)
    # continuity
    joint_eps_m: float = 0.02                       # plan distance for "coincident boundary" (adjacency search)
    joint_occlusion_m: float = 0.001                # M3-T3: a partner boundary more than this beyond the nearest
                                                    # same-level partner boundary is separated by that feature's face
                                                    # (= the 1 mm partition snap rounding), not adjacent
    gap_radius_m: float = 1.0                       # free-edge gap search radius in plan
    gap_dz_m: float = 1.0                           # ... with |dz| below this
    step_max_m: float = 0.05                        # drivable joint step (provisional)
    passage_clearance_m: float = 2.0                # plan-abutting step >= this may be an overpass edge (decided per
                                                    # cluster); below it nothing passes under: a landing step (provisional)
    walk_step_max_m: float = 0.25                   # kerb-like step between walkable non-road surfaces (provisional)
    grade_break_max: float = 0.05                   # |grade change| across a joint without a vertical curve (provisional)
    centreline_offset_max_m: float = 0.30           # centreline vs drivable surface below/above it (provisional)
    # clearance
    road_headroom_min_m: float = 4.0                # under-class road below a bridge (provisional)
    tunnel_cover_min_m: float = 0.5                 # ground above a bore ceiling (provisional)
    carried_road_min_share: float = 0.5             # share of a bridge footprint carrying an elevated road (provisional)
    # ground contact
    probe_eps_m: float = 0.005                      # ground triangles within this (plan) of an outline probe
    probe_spacing_m: float = 1.0
    float_gap_max_m: float = 0.05                   # base above the lowest adjacent ground
    sunk_max_m: float = 0.50                        # base below the lowest adjacent ground (sunk all around)
    pier_top_gap_max_m: float = 0.10                # pier top below the deck underside
    # wall closure (VAL-2)
    edge_adjacent_m: float = 0.001                  # M3-T3: boundary edges this close in plan (opposite sides) are
                                                    # adjacent (1 mm partition snap rounding); closure joins them exactly
    closure_probe_m: float = 0.05                   # plan offset of the outward/inward probes (> joint_eps, > deck joint)
    closure_spacing_m: float = 0.5                  # edge sample spacing (sampled: a gap shorter than this can be missed)
    wall_eps_m: float = 0.02                        # a vertical face closes an edge if its plan trace is within this
    closure_tol_m: float = 0.05                     # uncovered vertical extent tolerated per sample (provisional)
    tunnel_mouth_reach_m: float = 10.0              # report label only: a tunnel ceiling below an edge near a portal
    # source fidelity (VAL-2)
    src_iou_min: float = 0.98                       # class-level plan IoU, delivered vs source (provisional)
    src_outside_tol_m: float = 0.05                 # delivered footprint may lie this far outside its source polygon
    src_outside_max_m2: float = 1.0                 # ... and this much area outside it per feature (provisional)
    src_min_area_m2: float = 0.5                    # source polygons below this are not expected (compiler min_area)
    src_centreline_cover_min: float = 0.95          # share of at-grade NVDB centreline length over a road surface
    src_road_reach_m: float = 12.0                  # spurious road = road area farther than this from any centreline
    # landing cross-check (VAL-2)
    landing_station_r_m: float = 0.6                # joint samples within this of a declared landing station
    # landing contacts (EDGE-1): INTERIM development tolerance, NOT the goal. The final road-quality goal is shared
    # continuous boundaries with no avoidable step (0 mm by construction); 50 mm is a declared stop-gap so that
    # releases can be compared while the reference-line deck model (REF-1) is prototyped.
    landing_step_interim_m: float = 0.050
    landing_step_status: str = "INTERIM development tolerance; goal = shared continuous boundary, no avoidable step"
    landing_crossing_r_m: float = 0.5               # centreline within this (plan) of a deck/road joint sample: crossing
    discontinuity_r_m: float = 0.10                 # joint sample within this of a declared discontinuity segment
    # wall closure semantics (EDGE-1): classes that may declare surface_model=open_surface (thin top-only surface whose
    # free edges are physical: jetty / pontoon decks over water); travel surfaces may never declare open edges
    open_surface_classes: tuple = ("structure",)
    # connectivity
    drivable_grade_max: float = 0.15                # per drivable triangle (provisional)
    boundary_m: float = 2.0                         # "cut by the region boundary" if within this of the extent
    provisional: tuple = field(default=("step_max_m", "grade_break_max", "centreline_offset_max_m",
                                        "road_headroom_min_m", "tunnel_cover_min_m", "walk_step_max_m", "carried_road_min_share", "passage_clearance_m", "float_gap_max_m", "sunk_max_m",
                                        "pier_top_gap_max_m", "drivable_grade_max", "wall_eps_m", "closure_tol_m",
                                        "src_iou_min", "src_outside_tol_m", "src_outside_max_m2",
                                        "src_centreline_cover_min", "src_road_reach_m", "landing_step_interim_m",
                                        "landing_crossing_r_m", "discontinuity_r_m"))
    interim: tuple = field(default=("landing_step_interim_m",))       # stop-gap values with a stricter declared goal

    def to_record(self) -> dict:
        r = asdict(self)
        r["provisional"] = list(self.provisional)
        r["interim"] = list(self.interim)
        r["open_surface_classes"] = list(self.open_surface_classes)
        r["classes"] = {"walkable": list(WALKABLE), "drivable": list(DRIVABLE), "travel": list(TRAVEL), "up_facing": list(UP_FACING),
                        "prisms": list(PRISMS), "elevated": list(ELEVATED_CLASSES) + ["level>=1"],
                        "lines": list(LINE_CLASSES), "instances": list(INSTANCE_CLASSES)}
        return r

    def subset(self, *names) -> dict:
        r = self.to_record()
        return {n: r[n] for n in names}


DEFAULT_POLICY = Policy()
