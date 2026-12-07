# BACKLOG (implementation; coordinator-maintained; updated 2026-12-03)

Order = priority. Status: TODO / RUNNING / DONE / BLOCKED(reason). Derived from requirements/USER_DIRECTIVE_2026-12-03_implementation.md.
Refine after research/external/SYNTHESIS.md lands.

| ID | Item | Status | Notes |
|---|---|---|---|
| M0 | Compiler skeleton: contracts (identity, coords, observations, provenance, ownership), manifest + incremental rebuild, one glTF + collision output, synthetic fixtures, tests | RUNNING (opus implementer) | stdlib+numpy only; compiler/ |
| M0-R | Independent review of M0 contracts (Codex), proportionate E1 | TODO | after M0 hand-back |
| RES | Resource envelope | DONE (approved 2026-12-03) | RESOURCE_REQUEST.md; venv installed |
| SYN | One actionable synthesis of EXT-01..07 + Codex EXT-001/002/006 | RUNNING (2 readers, then merge) | research/external/SYNTHESIS.md |
| DATA-1 | Verify Rotterdam + Bergen source coverage, licences, vintages, sizes for 0.25-1 km2 slice (no download) | TODO | feeds M1; read-only web fetch |
| M1-a | Ingestion adapters: DEM/LiDAR raster, vector roads/buildings/water | TODO (unblocked) | rasterio/pyproj/shapely/laspy/pyarrow installed; PDAL pending |
| M1-b | Bare-earth terrain, roads, buildings, water, materials, visual+collision products, viewer | TODO | needs M0 + data |
| M1-c | Viewer: existing tool (glTF viewer) | TODO | no custom renderer |
| EXP-1 | Geometry-kernel shootout (GEOS/Manifold/CGAL) on 20-50 pathological road/terrain/portal fixtures | TODO (GEOS+Manifold installed; CGAL later) | EXT-07 top experiment |
| EXP-2 | Compile-domain seam experiment (structure spanning 4 domains, shuffled job order) | TODO | can run on M0 synthetic fixtures |
| EXP-3 | Persistent identity experiment (two vintages) | TODO | needs real data |
| EXP-4 | Storage density: unique vs instanced vs semantic (bytes/km2) | TODO | after M1 |
| M2 | Physically coherent transportation (bridges/tunnels/grading/portals/clearance/lanes) | TODO | evaluate 3dfier, OpenDRIVE/Lanelet2 first |
| M3 | Showcase appearance | TODO | |
| M4 | Second region + delivery metrics | TODO | |
| M5 | Public technical preview | TODO | publication needs separate approval |
| LIC | Licence register for chosen dependencies and datasets (GPL/AGPL/ODbL/CC BY-SA) | TODO | counsel posture still open |
| OPEN | Four contract owners (decision function, identity registry, observation store, interface owner) | TODO | M0 implements provisional owners; revisit |

## Reprioritisation 2026-12-03 (user, after M1 scenes)
Order: (1) GEO-1 official datum transforms + grids (prereq for accuracy measurement); (2) separate validators: ownership / geometry validity / coverage /
continuity / clearance / connectivity / drivability, added incrementally on DELIVERED artifacts, verdicts cached by artifact digest + validator version, profile before
optimising; (3) bridge-end steps -> continuous transport surfaces; PC-1 AHN point-cloud deck elevations + Bergen equivalents (reuse PDAL etc.); (4) property-level provenance
(per-property evidence, no loosening of rules); (5) TOOLS-1 evaluate PDAL/3dfier/City4CFD/Roofer/CGAL etc. with reuse/reject/defer evidence; (6) compact binary products,
sizes measured separately (geometry/collision/metadata/visual); authority independent of delivery compression; no custom planetary format; (7) VIS-1 visual baseline
(aerial, ground, bridge approach, portal, wireframe, collision, observed-vs-inferred); (8) M2 then M3. M1-fix (review findings) runs in parallel. No publication.
Baseline (LOCAL-MEASURED, exact-gate code): Rotterdam 104.7 s / 1.94 GB / 136.4 MB; Bergen 33.3 s / 1.22 GB / 79.8 MB.

## Addendum: content classes (user 2026-12-03)
Every authored element declares a content class: PHYSICAL (authoritative surface/structure, collision-relevant), VISUAL-ONLY (geometry that does not affect physics or
collision), MATERIAL-LEVEL (detail carried by material/texture/normal maps, no geometry). Collision is derived from PHYSICAL only. Viewer work limited to
inspection/debug (wireframe, collision, evidence colouring, x-ray); no lighting/shadow/post-processing features. M3 scope = terrain breaklines, curbs/sidewalks/markings,
building roofs/facade detail, vegetation/street furniture as instanced reusable assets, PBR material library (CC0), UV/normal conventions, semantic attributes.

## Long-term: living world (user 2026-12-03; see directive addendum)
Design rule now: property-level provenance + content classes + stable IDs + procedural seeds must allow later dynamic layers (state keyed by stable feature ID, never baked
into geometry). Contract checks when touching vegetation/materials/buildings/infrastructure: (a) every surface carries material id + physical-property reference (permeability,
drainage class) not just colour; (b) vegetation = instances with species-class, dimensions, seasonal-trait reference, seed; (c) buildings carry usage, floors, window/emissive
region metadata; (d) lights/signals as positioned, typed, connected features; (e) water features carry classification and reference level vs tide/level state held outside the
world product. Research per system when relevant (LIV-1 seasons/vegetation, LIV-2 surface wetness/friction/snow, LIV-3 lighting/emissive, LIV-4 water level/tide,
LIV-5 traffic/signals, LIV-6 audio, LIV-7 optional reference env-sim library). Not before M2 geometry/continuity unless a data-contract decision forces it.

## Foundational: planetary continuity (user 2026-12-03; see directive addendum)
PLN-1 (small, next free slot): regression fixtures for planetary-compat behaviour in existing contracts: antimeridian-crossing feature and bounds, polar-region frame (local ENU
undefined at poles: explicit policy), quantisation range/precision at ECEF radius (2^-17 m quantum, int64 range margin), local-frame round-trip error bound vs distance from
frame origin, bounds that wrap or enclose a pole, feature identity unchanged when delivery bounds/LOD change, manifests carry bounds+geometric-error fields (null allowed) and
an LOD/hierarchy slot without semantics yet. PLN-2 (deferred): global low-res layer, hierarchical LOD generation, horizon/visibility culling reference, predictive streaming
reference library. Rule: LOD/tile choices never change feature IDs or collision-required geometry.
PLN-1 result (2026-12-03): 27 pass / 5 expected-fail. Gaps: (G1) quantisation domain 2^23 m (~2010 km altitude max): ACCEPTABLE for authored features (surface/near-surface);
orbital viewpoints are consumer state, not features; revisit only if orbital-altitude features are needed. (G2) no local frame within ~100 km of a pole: need a polar frame policy
(e.g. alternative frame/grid basis) before any polar showcase. (G3-G5) manifest lacks bounds, geometric_error, LOD/hierarchy slot: add as additive optional fields at the next
manifest contract change (spherical-cap/bounding-volume type that handles antimeridian wrap and pole enclosure). Separate ledgers give different IDs for one real feature:
cross-region agreement needs shared ledger or authority registry (OPEN since M0-RCA).

## BNE reference policy (user 2026-12-03; see directive addendum)
BNE-REF: when a major subsystem starts, add a row to research/BNE_REUSE.md (subsystem | BNE implementation | classification from the 9-way list | evidence | licence/notice note).
REG-1 [SEEDED 2026-12-04: requirements/regression/REG-1_cases.md; BNE report stored research/external/dr2/REG-DR1_*.md; resolve bboxes from open data, add cases gradually]: regression corpus from BNE issue history/hard-list (needs the user-supplied BNE report / hard-list; internal docs may already list cases) -> locations + expected properties,
added incrementally next to Rotterdam/Bergen. FOCUS-assess before: bridge reconstruction (PC-1 running), terrain breaklines/retaining walls, building reconstruction, vegetation.
Deep-Research prompts to the user only for consequential gaps (none pending). Baselines per subsystem: BNE vs previous compiler vs third-party vs reference data.

## Bridges and markings (user addendum 2026-12-04; see requirements directive)
- BRG-1: bridge taxonomy + quality-level contract + regression corpus + source survey (LiDAR/NVDB/BGT/OSM/imagery legality). REF-3 (after M3-B2): reference-line deck on Erasmusbrug, Nygardstangen links, foreign-deck endings. BRG-2..: abutments, girders/trusses/arches/cable structures, railings, expansion joints, pedestrian/bike facilities, clearance.
- MARK-1: lane topology + marking semantics contract (engine-independent), conforming to final road surface; sources: authoritative road DBs (NWB/NVDB/OSM lanes, BGT road parts), aerial imagery extraction (legality check), country conventions (NL/NO). MARK-2: junction/connectivity-aware generation + validators (overlap, direction, floating, outside-road).
| PERF-1 | Profile compiler on Rotterdam/Bergen (+larger workload): CPU by subsystem, wall, RSS, interpreter vs native-library time, allocation, (de)serialization, copies, validation, incremental, parallel scaling; rank components for native port | RUNNING 2026-12-04 | decision S |
| RUST-1 | Minimal Rust workspace (pinned, local): coordinates/quantization, canonical digest, identity; differential tests vs Python; determinism contract; migration strategy doc | RUNNING 2026-12-04 | decision S; then port top PERF-1 hotspots |
| REV-1 | Validation tri-state (complete/incomplete/optional/fail) + exit codes; cache-identity audit with regression tests; grow synthetic CI | TODO (after M3-K slot frees) | decision T; verify each finding on local branch |
| ARCH-1 | Shared reconstruction vs per-country scene builders: extract before 3rd country; adjacent-region identity fixtures | TODO | decision T |
| BRG-3 | Root-cause every rejected refline bridge (Rotterdam 1, Bergen 10/11), algorithm vs integration, redesign integration if needed, regression bridge set | RUNNING 2026-12-04 | decision U |
| VAL-2 | Validation failure register for integrated releases: severity, affected features, extent, measured error, root cause, simulation impact | RUNNING 2026-12-04 | decision U |
| RUST-2 | Rust ownership predicates wired as opt-in cross-check in compile/validate; correctness, CPU, RSS vs Python; native geometry buffers; next components | RUNNING 2026-12-04 | decisions S, U |
| INT-3 | Markings + bridge structure records into the compiled release (products, provenance, validators) | RUNNING 2026-12-04 | decision U; DESIGN_MARK1 hooks, DESIGN_BRG2 |
| KERB-2 | Kerb regressions root cause; decide default | TODO | after BRG-3 (shared scene code) |
| DETAIL-1 | Detail-ready contracts (sub-feature identity, surface-attached detail, material layers) introduced with first real feature: manholes/drains or pothole fixture | TODO | decision V |
| TERR-3 | Drivable slope: Bergen 22% of drivable area >0.15 grade, 6% >45 deg (VAL-2 rank 1, no owner): road-profile conform / terrain breaklines | TODO | docs/VALIDATION_REGISTER_INT1.md |
| BRG-4 | Junction/road-link model: Nygardstangen interchange (9 NVDB Bru) as one all-or-nothing group; first fix ground conformed onto foreign deck/tunnel floor, roads made coincident by cut, piers under contact cells | TODO | handoffs/BRG-3-final.md |
| BRG-4b | Root-cause reassessment (2026-12-06, after S2 and S2b): K_B chained unit exact-gate OK but unit-cut neighbour roads conform only boundary vertices to NVDB-Z while interior stays on DTM drape, leaving 0.85-3 m steps/cliffs (road_road_steps 14->24, void_edges 5->14). Same root as TERR-3: no single authoritative road-vs-terrain height mechanism. Do NOT add a third patch; solve as shared mechanism (neighbour conform taper / road-profile + terrain breaklines) under TERR-3 first, then S4 markings consumer, then K_A (S3). K_B stays experimental opt-in (bergen_slice1_brg4b.json) | DEFERRED | handoffs/BRG-4-S2b-final.md |
| TERR-3a | Slope validation: decompose Bergen drivable-slope distribution (longitudinal/crossfall/local/structural/genuine/artifact/degenerate), classes, area, length, locations; consistent units | RUNNING 2026-12-06 | decision W |
| TERR-3b | Shared road/terrain corridor mechanism design (reference line as general corridor?) | TODO after TERR-3a | decision W |
| RUST-3 | Native box sweep + classify; switchover path (Python reference only); separate CPU/wall/RSS/copies/correctness | RUNNING 2026-12-06 | decision W |
| DETAIL-1 | manhole + synthetic pothole experiment | RUNNING 2026-12-06 | decision W, V |
| LIC-1 | Licensing decision summary: ODbL, Norwegian height data, AHN5 | RUNNING 2026-12-06 | decision W |
| LIC-2 | Narrow ODbL questions from public docs: 4.6 method-of-alterations offer using reproducible compiler/pins/config/manifests; Collective Database guideline cross-references; Produced Work guideline for our products; Kartverket terms + exact Hoydedata products | RUNNING 2026-12-06 | decision X |
| ATTR-1 | Auto-generate attribution + licensing manifests from compiler provenance records; mandatory Kartverket/AHN5 attribution enforcement in release | TODO | decision X; compiler/terms/registry.json |
| LIC-3 | OSM-free demonstration region (alternative publication path, not a replacement) | TODO | decision X |
| GAL-1 | Replace withdrawn gallery with synthetic-fixture or verified-compliant renders | TODO | docs/GALLERY_WITHDRAWN.md |
| TERR-3-W | Observed carriageway width for Bergen: query NVDB Les API (types 583 'Vegbredde, historisk' attr 5556 and 838 'Vegbredde, beregnet'; kommune 4601, public NLOD 2.0, small download, record URL/date/sha256) and measure municipal coverage vs default 6.5 m; FKB-Veg/Bergen point cloud licences block redistribution (DR-1) | TODO (feeds TERR-3 S0) | research/reports/DR-1-norwegian-road-priors-and-width-sources.md |

- TERR-3 (2026-12-06 9:30 PM EST): R-TERR3b = CHANGES-REQUIRED, all six prior findings PARTIAL (second round on related findings -> root-cause reassessment, no further paper patching of DESIGN_TERR3 rev 2). Reviewer allows S0 (measurement + fail-first fixtures). Findings become S1a fixture/pass-condition inputs (reviews/R-TERR3b.md); design is revised only from fixture evidence, one mechanism at a time (L0C height law -> junction warp -> portal/kerb ends), each with a Codex re-review of that slice only.

- TERR-3 S1a-1 (2026-12-06 11:20 PM EST): R-TERR3c = CHANGES-REQUIRED. Root cause across R-TERR3b/c (third round on envelope/daylight/displacement): checks are SAMPLED or analytic-on-idealised-geometry (half-plane region, ternary search, 5 cm samples, normal rows) so extrema between samples/at endpoints are missed. Reassessment (stop patching samplers): S1a-2 replaces every sampled check by an exact/conservative evaluation over the delivered piecewise-linear geometry (candidate extrema only at vertices, edge intersections, triangle-plane intersections), with the envelope evaluated per delivered face; width resolver gets deterministic identity/direction/partial-side rules. Review: reviews/R-TERR3c.md.

- TERR-3 S1a-2 (2026-12-07 1:20 AM EST): R-TERR3d = CHANGES-REQUIRED (mostly PARTIAL; pair extrema RESOLVED). Remaining defects cluster at: float robustness (fixed eps, 10 km offsets), no shared snapped geometry between platform/envelope/gate, no fold rejection, no authoritative region/barrier incidence, partition-dependent TIN, overlapping fallback owners. Root cause: standalone float geometry with per-module tolerances. Reassessment: S1a-3 = shared exact integer-quantised (project 2^-17 m) L0C geometry kernel used by platform, envelope, gate and junction partition; then junction partition on it. Standalone-module re-reviews stop; next Codex review is of the integrated kernel.

- TERR-3 PARKED (2026-12-07 8:07 AM EST, per decision Y): R-TERR3e = CHANGES-REQUIRED, kernel 48adb9c unfit even for one simple road (gentle curved 20 m road loses all segments: end-row/side-edge cover cascade at near-square corners; 1 km: 528 s, all NO_CLOSURE). Module stays unwired; default compile unaffected. Resume with the user: reconsider the ray/cone-cover formulation itself (candidate: build and check the envelope on an explicit triangulated offset mesh) before any more hardening. Switched to BRG / KERB / RUST / ATTR.

- KERB-2 DONE (2026-12-07 ~10:00 AM EST): kerbs stay opt-in. RC1 fixed (instance proxies vs kerb walls, exact gate now OK). RC2 open: two-domain kerb ground is a second global terrain model; redesign = kerbs as a local edit of the one default ground (belongs with TERR-3, parked).

- RUST-3c (queued behind REG-4; second round, root-cause view per R-RUST3b): invariants: (1) one immutable engine snapshot is the ONLY source of mode/threads/library for keying and execution; (2) any native/Python disagreement observed in ANY mode (incl. accel fallback rows) fails closed and is never cached; (3) FFI buffer sizes derived from one source on both sides. Plus: native suites in CI. Note: "release id changes" finding is the code digest (any compiler commit changes it); product files are what must stay identical.

- RUST native gate PARKED at c9af2d8 (opt-in; Python authoritative). R-RUST3c residuals: variant() returns a mutable capability list; library path rebinding can key a new digest with the old handle; shadow skips the height-counter compare when no rows overlap; quotient-rounding term not in the reporting bound. Third round: do not patch the hook design further; next step is the direct native entry point (pre-S3), which removes the hooking.
- QUAL-1 (2026-12-07): triage every failing validator subcheck (Bergen 26, Rotterdam 22) by root cause; fix the highest-value ones that do not depend on TERR-3.

- LIC-3 (concretised 2026-12-07, decision Z): OSM-free Rotterdam compile profile from Dutch national datasets (BGT, NWB, AHN, 3DBAG); normal profile unchanged. Purposes: simpler path to a distributable showcase; test reconstruction without OSM.
- ATTR-2 (later): from provenance generate attribution + licensing manifests, required data-access offers and distribution eligibility reports; keep the needed fields/contracts now, no legal automation.

- VAL-1 (after TERR-3-V1 reports): fix two validator measurement errors found by QUAL-1 (docs/VALIDATOR_TRIAGE.md): (a) plumb walls lean d/R in the ENU frame, counted as ground/road holes; (b) road_vs_source does not mask NVDB z=-999999. Thresholds unchanged; fail-first tests must show real holes are still caught; Codex review before accepting.
- DET-1: Bergen markings.json differs with thread count (868 values off by 1 quantum, 1 vs 2 threads); determinism bug.

- DET-2 DONE (2026-12-07 ~1:30 PM EST): compile_region runs under the DET-1 BLAS pin (2 threads). >=3 threads and other BLAS builds remain out of scope.
- RUST-6 (precondition for native default, S3): gate input as canonical immutable bytes decoded by both engines. RUST-5 object snapshot reverted after R-RUST5 CHANGES-REQUIRED (scope cut, 2026-12-07). Not started.
- DEMO (decision AA, 2026-12-07): DEMO-1 Rotterdam textured model check; DEMO-2 BeamNG export adapter + 400-800 m route; DEMO-3 CC0 materials + aerial photo for the slice; then trees, facades, drive test with fixed street cameras. PARKED: TERR-3 (V3 wound down), RUST-6, BRG-4/junctions, DETAIL.
