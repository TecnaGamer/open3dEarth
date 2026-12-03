# DESIGN_VAL2: VAL-2 validators (TASK VAL-2, 2026-12-03)

Labels: DEDUCED unless marked. Extends DESIGN_VAL1.md (same ONE mechanism: run.validate_release, per-check cache,
judged geometry = collision.o3col proven equal to features.json/glb). Not committed.

## Root invariants
1. Ground (decision O): every plan point of the region has an owned surface; a level-0 interior ring is a hole only
   where NO owned surface (any level) covers it. A ring covered only by surfaces >= passage_clearance_m above the rim
   ground is ground missing under an overpass (separate subcheck, provisional).
2. Closure: every free vertical edge of an open surface is closed by vertical faces over the required interval, or
   lies on the declared open boundary (delivered extent). Required interval: [stop, z_top] for a high edge (stop =
   highest lower top, raised to an underside/ceiling between), [z_top, ceiling] for an enclosed/overhang edge.
3. Source fidelity: the release's footprints equal the RAW sources (per feature via external_keys, per class via
   IoU), read by code that shares nothing with the adapters, from bytes proven equal to manifest.inputs digests.
4. Claims: numbers a construction task reports about the delivered geometry (M2-b landing steps) must be reproducible
   from the delivered collision at the population the release declares (manifest scene.report).
5. Provenance of supports: an OBSERVED pier footprint/position needs a source that has pier geometry.

## Mechanisms and what they replace
- coverage@2 replaces VAL-1's "level-0 ring = hole" rule (decision O).
- wall_closure@1 decides what continuity left NOT_CHECKED (elevated_edge_steps, portal_cut_edge_steps).
- source_fidelity@1 decides coverage.road_source_coverage (still NOT_CHECKED there, pointing here) and makes the
  region domain exact (declared box transformed), replacing the estimated-domain border measure for judgement.
- landing_crosscheck@1: independent re-measurement; claims are recorded data (CLAIMS), not policy.
- ground_contact@2: pier tops compared with both the physical policy and the declared construction gap; pier_evidence.

## Failure cases
Raw file changed after the build / missing / region without a reader -> source_fidelity NOT_CHECKED with reason.
CRS: PROJ operation recorded; OSM lat/lon read as ETRS89 (HYPOTHESIS, ~0.8 m if wrong). Overlapping source polygons
(OSM outlines around parts): missing keys whose area other delivered features cover are reported, not failed.
Sampling: wall_closure samples every 0.5 m (labelled); steps/clearances elsewhere stay vertex-exact.
Cross-platform: pure numpy/shapely/pyproj; GEOS/PROJ versions in every cache key (library identity).

## Acceptance (met; compiler/tests/test_validate2.py + test_validate.py, 38 tests)
Each defect fixture flagged, each clean control passing; mutations M1-M6 (probe z, enclosed rule, undersides, sea
side, VAL-1 hole semantics, landing midpoints only) each fail the suite.
