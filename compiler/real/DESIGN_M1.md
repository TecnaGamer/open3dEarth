# DESIGN_M1 (TASK M1-a): first real geographic scene, Rotterdam slice 1

All choices are PROVISIONAL defaults (DECISIONS.md "Undecided" governs). Labels: DEDUCED unless stated.
Builds on DESIGN_M0. M0-fix (2026-12-03): identity via IdentityLedger + one-commit generation (ADR-identity.md);
inputs carry resolvable terms (terms/registry.json) and every processing step has a registered evidence effect
(scene.STEP_EVIDENCE); crossing relations carry the BGT source provenance (order evidence), not the inferred deck
chain; degenerate triangles (<= 1.5e-6 m^2 after quantization) are dropped in encode_scene (step drop-degenerate-tris);
ownership-scaled@2 shares the M0 v2 gates.

## Data path
inputs (sha256-checked against acquisition sidecars) -> adapters (sources.py) -> scene composition (scene.py, RD New/NAP
working space) -> ONE cached `scene` action blob (int64 ECEF quanta via rd.py) -> Observations -> identity.Registry ->
per-feature records -> ownership gate (ownership_scaled.py) -> visual.glb / collision.o3col (products_real.py, independent)
-> provenance.json / features.json (M0 builders) -> manifest -> atomic release (M0 build/store).

## One authority per concern
| Concern | Authority | Replaces |
|---|---|---|
| Feature lifecycle | sources.is_current_bgt: eind_registratie AND termination_date null AND status 'bestaand'; >1 current version of a lokaal_id = AdapterError | mixed history (DATA-2: 1492/2665 wegdeel ended) |
| Ground Z | terrain.Field (2 m nodes, mean of valid 0.5 m AHN cells; pull-push void fill flagged INFERRED; box grading under wegdeel). Every level-0 surface samples it, so shared edges match | per-feature height guesses |
| Surface ownership | per BGT relatieveHoogteligging level, planar partition by explicit PRECEDENCE (scene.py); each piece has one owner; trimmed area recorded | draping everything on terrain / overlapping decals |
| Stacked Z (decks) | deck rule: plateau g_ref + 4 m x level, ramps (5%) from landings (same-functie road continuity; elevated->elevated only for carriageways), water clearance cone, clamp >= level0_upper + 0.3 m. level0_upper = dilated per-cell field max: every draped triangle lies in one grid cell, so the clamp is rigorous for triangles, not just vertices | collapsing bridges onto the DTM (DTM is void under bridges) |
| Licence/attribution | combine_prov: primary source_id (identity key) + SPDX 'AND' of every contributing licence + joined attributions | single-source provenance that would drop 3D BAG CC-BY-4.0 |
| Cache correctness | scene action key includes input digests, params, frame, versions AND a digest of compiler/real/*.py (viewer excluded) | version-string discipline (failed once in development: stale scene served) |

## Failure cases
Partial write/crash/concurrency/stale/tamper: inherited from M0 (atomic CAS, release rename, CURRENT last, flock, verify).
Input drift: sidecar sha256 mismatch -> AdapterError; changed input -> STALE in verify-region. Missing 3D BAG match ->
default height, kind INFERRED. Building under a deck -> roof clamped below the underside (INFERRED) or dropped if no
headroom (counted). Pier without headroom -> dropped (counted). Coincident/crossing surfaces from different owners ->
release blocked (DOUBLE_OWNERSHIP etc.), never auto-repaired. Features that disappear between compiles are NOT retired in
the ledger (no retire-on-absence policy yet; they remain active without a release record).

## Acceptance (tests: compiler/tests/test_real.py, 10 tests; plus 36 M0 tests)
Ended/planned/duplicate-current filtering; sidecar mismatch rejected; DTM voids filled and flagged; scaled validator gives
M0's verdicts on all M0 ownership fixtures; two clean compiles byte-identical; warm rerun 0 actions; verify OK; provenance
complete on every feature (3D BAG heights carry CC-BY-4.0); no ended BGT id in the scene; every declared crossing has the
bridge above with >= 150 mm; Erasmusbrug deck >= 5 m above the river; flattening the deck onto the river fails the gate
(COLLAPSED_STACKED_CROSSING); inferred labelling rules hold.

## Known approximations (explicit)
Horizontal RD->ETRS89 by Helmert (0.25 m per EPSG via PROJ), no RDNAPTRANS2018; vertical NAP + constant 43 m (ESTIMATE,
no NLGEO2018); water level fixed NAP+0.0 (tidal river); deck heights are a rule, not measured (BGT has order only; the
139 m pylon and cables are absent); landing detection heuristic; no curbs, cross-fall, abutments, retaining walls,
tunnels (BGT tunneldeel / level -1 skipped and counted), riverbed, roofs beyond LoD1 (3D BAG LoD1.2/2.2 solids unused);
scaled validator samples heights (can miss conflicts narrower than sample spacing); features.json/collision are large
(JSON int quanta, un-welded f64) and need a compact format before larger regions.
