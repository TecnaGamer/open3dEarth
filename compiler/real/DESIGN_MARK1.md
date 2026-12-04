# DESIGN MARK-1: road markings as semantic transportation features (2026-12-04, Claude Opus 5.5)

Labels DEDUCED unless marked. Sources and method table: compiler/real/markings/SOURCES.md. Code: compiler/real/markings/.
compiler/ownership_exact.py and compiler/validate/ are not edited.

## Root invariants
1. A marking exists because of LANE TOPOLOGY, not paint geometry: its role is a function of the two lanes it separates
   (model.boundary_role: opposing directions -> centre_line, same direction -> lane_line / turn / bus / cycle, edge of a
   driving lane -> edge_line, parking/shoulder -> none or bay line). No free-floating decals.
2. ONE authoring frame per road key: (s, t) of its reference line in TRUE metres (release ENU; never projected-grid
   metres: UTM33 scale at Bergen ~1.003 would stretch 3 m dashes and shift edges ~11 mm). Lateral position = lane
   boundary fraction between the carriageway edges tl(s) > tr(s) taken from the FINAL delivered surface (ray-cast to
   the support outline), so a marking cannot be placed outside the road that was actually delivered.
3. Projection = exact drape onto the delivered support triangles: the plan line is split at every support-triangle
   edge, each sub-segment lies inside one planar triangle, z comes from that triangle. The draped line IS on the
   piecewise-linear road surface (curves, slopes, banking, crests, decks, tunnel roads) to float rounding; no chord can
   float or bury. Support = the features carrying the road key (identity), never "topmost surface" (a road under a
   bridge keeps its markings on itself).
4. Dash phase is anchored to s = 0 of the road key's own measure: tiles, feature joints and bridge/approach joints never
   restart a dash; a dash is clipped only where the line ends (junction zone, invalid section, extent).
5. Markings are VISUAL-ONLY, never features in features.arrow (a coplanar paint surface would be a second owner of the
   road area: DOUBLE_OWNERSHIP in the exact gate) and never in collision. Raised/rumble PHYSICAL variants (NVDB 836
   forsterket, profilering) are out of scope; they would be physical features with their own owner.

## Data contract: markings.json (o3e.markings v1, derived, versioned; product.py)
Per marking: marking_id (sha256 of road_key | type | slot | s0 rounded to 1 m: independent of tile, release feature IDs,
file order, draping); type (taxonomy below); geometry_kind line | transverse | area | symbol; road_key; slot (lane
boundary bK:<left lane id>|<right lane id> or lane id); s0/s1 mm; width_mm; pattern {solid | dashed line_mm gap_mm
phase_mm anchor}; colour_class; material_class (paint | thermoplastic | cold_plastic | tape | unknown; retroreflective
separate); content_class VISUAL_ONLY; rule (convention key); separates [direction left, right]; evidence {existence,
type, position, width, pattern, colour, material, speed_class}: OBSERVED | INFERRED | PROCEDURAL | UNKNOWN (+ the
convention basis label); pieces [{s0, s1, clipped, st_mm (authoritative (s, t) mm), runs_q (draped, int offsets from
the frame origin in ECEF quanta 2^-17 m)}]; support_features. Document level: frame record, conventions registry
digest, lane_tables (OpenDRIVE-like: lane_id >0 left / <0 right, type, direction, width share, turn, evidence),
junction_zones (s-intervals per road key + rule), reference_lines (t = 0 polylines, for independent re-projection),
report (support steps, unsupported length). Canonical JSON, integers only: same inputs -> same bytes.
Taxonomy (model.TYPES): centre_line, lane_line, edge_line, warning_line, no_crossing_line, turn_lane_line,
bus_lane_line, cycle_lane_line, block_line (merge/diverge), gore_outline, parking_bay_line, junction_guide_line,
stop_line, give_way_line, give_way_triangles (NL haaientanden), pedestrian_crossing, cycle_crossing, hatch_chevron,
arrow (code from turn:lanes), text, bicycle_symbol, regional_symbol. Product decision: a NEW product rather than the
instances table (instances are point assets with a physical proxy; markings are lines/areas on a surface).

## Provenance precedence (per property)
OBSERVED marking objects (NVDB 99/519, IMGeo wegmarkering, OSM crossing/stop nodes; imagery only after a licence +
accuracy gate) > INFERRED from observed lane tables (NVDB feltoversikt/616, OSM lanes/turn:lanes) + country convention
> PROCEDURAL default (convention only) > UNKNOWN (emit nothing; e.g. stop lines without an observed control). Every
convention number carries basis PUBLISHED-DRAFT | PUBLISHED-ENUM | SECONDARY | ESTIMATE (conventions.py); NL figures
are SECONDARY/ESTIMATE until DR1 (research/prompts/MARK-1-DR1-conventions-NL-NO.md) reads primary documents.

## Rules against the failure classes (generator) and their independent checks (markings/check.py)
| failure | generator rule | check (tolerance, provisional) |
|---|---|---|
| floating / buried | exact drape (inv. 3); run breaks at a non-conforming support edge (> 1 mm step), reported | on_surface: every vertex + midpoint within 2 mm of the support surface (own grid-hash locator) |
| outside road | edges from the delivered outline; valid only where width in [2.5, 30] m and within 25 % of the median | inside_road: footprint minus support union (closed by 5 mm: REF-2 declares 2.5 mm joint gaps) <= 2000 mm2 |
| wrong direction | roles from lane topology; pieces authored +s; arrows from lane direction | direction: s increasing on re-projection, t within 30 mm of authored, centre separates opposite, lane_line same, arrow tip downstream |
| overlap | one marking per boundary slot | overlap: footprints of different markings <= 100 mm2 |
| discontinuity / tile seams | phase anchored at s = 0 (inv. 4); lines span support joints without splitting | continuity: one run per solid piece unless at a declared step; draped span = authored span; dash start = phase mod period, length = pattern |
| through conflict areas | no longitudinal line inside a junction zone | zones: no piece intersects a zone interval |
Bridges / approaches: the line is authored once along the road key and draped over approach and deck features; a
joint step (none on REF-2 groups: bit-identical rows) would break the run and be reported, never smoothed. Tunnels:
same, support = tunnel_road features. Junctions: zones at OSM nodes shared with other vehicle ways (radius = crossing
lanes x 3.0 m / 2 + 2 m, ESTIMATE) plus the width-validity rule (junction mouths and bays fail it); stop/give-way
lines only from observed controls (none on disk: OSM query was ways-only) -> UNKNOWN, not fabricated. MARK-2 owns
lane connectivity through junctions (connector lanes, guide lines, stop lines at the conflict-area boundary).

## Failure cases handled
Missing lane data (no table -> no markings, declared); lane_markings=no (observed absence); odd two-way OSM counts
(forward-heavy, INFERRED); NVDB link vs reference-line direction (DEDUCED from geometry); support gaps (unsupported
length cut out and reported); non-conforming joints (run break + report); repeated build (no randomness, sorted
outputs, integer mm dash arithmetic); reused IDs (duplicate marking_id refused at encode and decode); stale or unknown
product versions (decode fails closed); planetary: positions in the release frame's ECEF quanta, s/t local to a road key.

## Hooks (proposed, NOT applied: light-load period, no compile allowed)
build.py OPTIONAL_RELEASE_FILES += markings.json; pipeline_real wrapper (like instances) after the scene builder, using
the refline Road objects directly (no re-derivation); terms registry: markings derived from OSM tags inherit ODbL;
validator hand-over of check.py to compiler/validate/ (owner M3-T3); materials.py already has road_marking (yellow
factor) - add o3e.mat.marking_white / marking_yellow when markings ship.

## Acceptance (measured; results in handoffs/MARK-1-final.md)
Unit tests compiler/tests/test_mark1.py (lane tables, roles, phase/tile invariance, IDs, determinism, fail-closed
decode, 9 invalid fixtures incl. a naive vertex-only drape that must fail on_surface); prototypes on Bergen
Nonnekloppen (REF-2 release) and one Rotterdam OSM road with turn:lanes (M3-V2 release): checker OK, counts, bytes,
time.
