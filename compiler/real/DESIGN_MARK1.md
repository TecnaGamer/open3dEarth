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

## Hooks (proposed, NOT applied: they need build.py / pipeline_real.py edits, which M3-B2 and M3-T3 are editing and compiling now, plus a full compile to prove the exact gate unchanged; markings.json is outside features/collision, so it is gate-neutral by construction)
build.py OPTIONAL_RELEASE_FILES += markings.json; pipeline_real wrapper (like instances) after the scene builder, using
the refline Road objects directly (no re-derivation); terms registry: markings derived from OSM tags inherit ODbL;
validator hand-over of check.py to compiler/validate/ (owner M3-T3); materials.py already has road_marking (yellow
factor) - add o3e.mat.marking_white / marking_yellow when markings ship.

## Results (LOCAL-MEASURED 2026-12-04; detail handoffs/MARK-1-final.md, out/mark1/*/summary.json)
- Unit tests compiler/tests/test_mark1.py: 18/18 OK, incl. 9 invalid fixtures that each FAIL their check and a naive
  vertex-only drape over a crest that fails on_surface (the real drape passes).
- Bergen Nonnekloppen (REF-2 release dea34006): NVDB typeVeg = Sykkelveg, feltoversikt 1S,2S (a two-way CYCLE road, not a
  motor road): 1 centre_line (yellow, 1/3 m; colour/pattern ESTIMATE for a cycle track), 45 dashes, 44.5 m paint,
  continuous over approach -> deck -> approach (3 support features, 0 support steps). Checker OK (439 surface samples,
  max |dz| <= 2 mm). Product 19.8 KB; 0.54 s total (draping 0.02 s).
- Rotterdam Vasteland (OSM way 130303188, primary S100, oneway, lanes=2, turn:lanes; M3-V2 release 13d317f6): 3
  lane_line markings (corridor valid 78 %), 2 arrows; checker OK. Product 20.9 KB; 4.5 s (dominated by the carriageway union).
- Aerial check (ONE PDOK Actueel_orthoHR 8 cm crop, 2208 x 1180 px, served as JPEG, 320 KB, sha256 8c50d6ba...): paint is
  clearly visible (lane dashes, arrows, zebras, solid edge lines). Measured along the generated lane line: dash p50 1.12
  m, gap p50 2.76 m (32 runs) => the road has a ~1-3 pattern, so the 3-9 ESTIMATE was wrong; NL le50 lane lines now
  use 1-3 labelled LOCAL-MEASURED (one road, not a convention). Paint contrast p50 80/255; FWHM p50 0.24 m (a 0.10-0.15
  m line blurred by JPEG/resampling: width NOT measurable). Lateral offset detected - generated: p50 +0.14 m, p10/p90
  -0.80/+0.70 m (includes false peaks; overlay shows ~0.3-0.5 m offset on part of the road). Solid edge lines are
  visible, which contradicts the 'no edge lines on NL urban roads' default. Dash phase is not observable from lane
  tables (phase match 0.81 here is coincidence, not evidence).
- Known residuals: a lane addition (turn bay) is approximated by width shares (an end hook is visible); edges come from
  BGT outline + OSM centreline (OSM about 1 m off-centre); NL conventions unverified; no stop/give-way lines
  (no control nodes on disk); markings.json is not yet a release product (hooks not applied).

# MARK-2 (2026-12-04, Claude Sonnet 5.5): conventions rebuilt, provenance, validators, junction rule

Supersedes the MARK-1 conventions text above (basis labels PUBLISHED-DRAFT / SECONDARY are gone). Labels DEDUCED unless
marked. Inputs: MARK-DR1/DR2/DR3 (user-run Deep Research, same model family, citations unresolvable: INPUTS, not
authority) and research/notes/VERIFY-1.md (web-verified primary sources). I did no new web access: a value is
VERIFIED-PRIMARY only where VERIFY-1 records seeing the primary text; everything else from DR1 is REPORTED-UNVERIFIED.

## Conventions registry v2 (conventions.py, o3e-marking-conventions@2)
Every value = {value, source (document + table/clause), verified, evidence}. verified: VERIFIED-PRIMARY | REPORTED-
UNVERIFIED | UNKNOWN (value None) | DEDUCED-DEFAULT | MEASURED-ONE-ROAD. evidence: PUBLISHED | MEASURED | ESTIMATE.
`conventions.unverified_report()` lists the paths per flag; tests assert None => UNKNOWN and VERIFIED => PUBLISHED.
- NO (N302:2025): Table 3.1-1 three speed bands (<=50, 60-80, >=90); 1000 1/3 and 3/9, 1002 3/1 and 9/3, 1012.2 3/3
  (+ 2/2 past larger accesses) VERIFIED-PRIMARY (VERIFY-1 saw Table 3.1-1 dash/gap); width 0.10 base / 0.15 where >= 60
  km/h and lane >= 3.25 m and paved >= 7.5 m, >=90 0.15, 1008/1010/1006.x, centre line only if paved >= 6.0 m, edge-line
  CENTRE >= 0.25 m from asphalt edge, yellow = opposing flows else white, arrows 5.0 / 7.5 m: REPORTED-UNVERIFIED (DR1
  only). 2015-draft values removed (stop line 500 mm, min centre width 5500, edge offset 0, left-edge yellow).
- NL (CROW 2024 + BABW): table by road category (stroomweg, gebiedsontsluitingsweg outside/built_up, erftoegangsweg
  I/II). BABW minima (line 0.10, stop line 0.20, B7 stop 0.30, zebra >= 4 m, stripes 0.4-0.6 m, continuous line >= 20 m)
  and "solid outside edges on stroomwegen" VERIFIED-PRIMARY; GOW 0.15 / 3-3 edge / 3-9 lane / solid centre, ETW 0.10,
  ETW I edge only, ETW II none, shark teeth 0.50 base / 0.50 built-up 0.70 outside, zebra stripes 0.50/0.50, arrows 5.0
  / 7.5 m, block 1-3 0.30 / 0.45: REPORTED-UNVERIFIED. The blanket "no edge lines on Dutch urban roads" is REMOVED; the
  Vasteland aerial test (solid edge lines, 1.12 / 2.76 m dash) lives in `measured_one_road` (MEASURED-ONE-ROAD, never a
  convention) and is only used when the caller passes nl_mode="measured_one_road".
- UNKNOWN (None, nothing emitted, boundary state `unknown-convention`): N302 Table 3.3-1 stop line / give-way triangle /
  zebra widths, N302 1012.2 at >= 90, NL edge-line offset, NL centre-line min paved width, NL built-up GOW centre/edge/
  lane pattern+width, ETW lane/edge details, stroomweg edge width.

## Invariants added
1. ONE state per lane boundary: report.boundary_states[road_key][k] in marked | none:<why> | suppressed:<why> |
   unknown-convention:<why>; markings on a boundary never overlap in s (check boundary_state). Replaces the silent drop.
2. Provenance class on every generated feature: observed | source-semantic | rule-derived | geometrically-inferred
   (model.PROVENANCE). Edge boundaries on the delivered outline = rule-derived; interior boundaries (width-share guess),
   guide lines, junction-zone continuations = geometrically-inferred; arrows = rule-derived. `confirms_topology` is
   false on every generated row and only `observed` may be true (model.may_confirm_topology; check `provenance`): inferred
   paint never confirms inferred topology (no circular evidence).
3. Dash phase is global road-key s (generate.dash_intervals anchors at s = 0 of the road key; drape.py never resets a
   phase, it only clips geometry). Checked, not assumed: check `phase_joins` (consecutive unclipped dashes of one road
   key + slot keep phase within 50 mm, across tiles / features / bridge joints / separate markings); measured jump = 0 on
   both prototypes. CONDITION (documented, not fixable here): the road key's s = 0 must be a stable identity origin; if
   a pipeline re-chains a road (as the prototype does with ext_m) the origin moves and phase moves with it -> the hook
   must pass the road's own stable origin (see hooks).
4. Junction rule: longitudinal lane lines stop at the conflict-area boundary (zones; unchanged). Optional SEPARATE
   `junction_guide_line` feature through each zone (generate.lines(guide_lines=True)): NO 1010 1/1 (width by the same
   width rule), NL 1-1 (width placeholder = BABW 0.10 minimum, flagged ESTIMATE); provenance geometrically-inferred;
   position = boundary interpolated from the valid flanks; check `zones` requires a guide line to lie inside a zone and
   lane lines outside. Real connectors need lane connectivity (NVDB 616 / OSM turn:lanes / SUMO-style), still MARK-3.
5. Structures: paint continues across bridges/tunnels (registry structure_rules.default = continue, DEDUCED-DEFAULT, no
   NL generic rule found). NO exceptions are flagged, not applied: two-way tunnel (1000 not allowed as centre line,
   replacement code unresolved) -> rep.warnings + row.structure_exception; narrow bridge N302 s5.4 -> UNRESOLVED.

## Checker (check.py) additions
New pass/fail: phase_joins, boundary_state, provenance, and zones extended to guide lines. New REPORT-ONLY
`measurements` (never gates): dash phase jump p50/max, painted length by type, markings by provenance, boundary state
counts, undeclared empty boundaries. DR3's 0.10 / 0.25 / 0.50 m buffer precision/recall needs reference paint
(NVDB 99 / imagery): not implemented, no reference on disk. Fail-first: compiler/tests/test_mark2.py (28 tests, each
validator FAILS a deliberately invalid fixture; the retired defaults are asserted gone); test_mark1 18/18 still OK.

## Results (LOCAL-MEASURED 2026-12-04; /home/tecnagamer/open3dearth-data/out/mark2/*/summary.json)
| prototype | MARK-1 | MARK-2 | note |
|---|---|---|---|
| Bergen Nonnekloppen (cycle track, NO) | 1 centre_line, 45 pieces, 44.5 m, 19 826 B | identical geometry, 20 000 B (+174 B: provenance, code, label fields) | checks incl. phase_joins 43/0, boundary_state 3/0, provenance 1/0 OK |
| Rotterdam Vasteland (NL GOW built-up, measured_one_road) | 3 lane_line + 2 arrow, 32 pieces, 29.5 m, 20 852 B | 3 lane_line + 6 edge_line + 2 arrow, 38 pieces, 264.5 m, 66 224 B | edge lines now emitted (category rule, placeholders flagged); all checks OK |
| Rotterdam with --guide | - | + 3 junction_guide_line (12.1 m), 14 markings, 276.6 m, 72 084 B | zones check OK |
Findings from running: (a) the NL edge lines first FAILED inside_road (up to 68 cm2 over a 79 m line: zero clearance at
the delivered outline) -> unknown-offset edge lines now carry a flagged 10 mm clearance (EDGE_CLEAR_MM, ESTIMATE, not a
rule); (b) guide-line pieces were 1 mm outside the product zone (round vs int truncation) -> guide uses the zone's
integer-mm truncation. The Rotterdam category (GOW, built-up) is DEDUCED from OSM highway class + maxspeed, not sourced;
its lane/edge cell is UNKNOWN in the registry, so those lines exist only through the one-road MEASURED fallback with a
0.10 m width placeholder (BABW minimum, ESTIMATE; aerial width is not measurable).

## MARK-2 hooks (proposed, NOT applied; build.py / pipeline_real.py are being edited by others and need a full compile)
1. build.py: OPTIONAL_RELEASE_FILES += "markings.json" (derived product, outside features/collision: gate-neutral).
2. pipeline_real.py, after the scene builder, per road key with a lane table: build `G.Ctx(country, speed_class,
   speed_kmh, road_category, built_up, structure)` from SOURCE data: NO speed from NVDB 105 fartsgrense (fallback OSM
   maxspeed, flagged), structure from the refline Road kind (bridge/tunnel); NL category from NWB wegtype/ WEGGEG
   (category must be sourced, never defaulted: missing category => `unknown-convention`, nothing painted) and built_up
   from BGT/CBS bebouwde kom. Call `G.lines(table, cor, ..., ctx=ctx, guide_lines=cfg.markings_guide_lines)` then
   `drape_all`, `PR.encode` with report["boundary_states"] = {road_key: {str(k): state}}. Keep nl_mode="crow" in the
   pipeline; "measured_one_road" is a prototype switch, not a release default.
3. Phase origin: pass the road key's STABLE identity origin as s = 0 (the refline origin of the whole road key, not a
   tile/feature start or a prototype ext_m chain); add a phase_joins check to the release validator run.
4. Validator hand-over (M3-T3 owner): register check.run as a release check; treat provenance, boundary_state,
   phase_joins, zones, on_surface, inside_road as gates; keep `measurements` informational. Failing release on a
   REPORTED-UNVERIFIED convention is NOT proposed; instead export conventions.unverified_report() into the release
   report so consumers see which values rest on unread primary text.
5. Terms registry: markings derived from OSM tags inherit ODbL (unchanged from MARK-1); NVDB 99/519/616 are NLOD.
