# DESIGN_HGT1: observed / lidar-inferred building HEIGHT facts (scope-cut of the parked G6 regeneration)

Task HGT-1, 2026-12-10, Claude Opus (implementer). Owner decision: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md
item 6 (G6-1 regeneration PARKED; do a per-building observed height fact path; do not touch G6 or lidar_shapes.py).
Labels as in AGENTS.md. `<data>` = the data root. Sections 1-4 are pre-registered (sha256 in section 4.9, taken
before any build or render). Results go to section 5 only.

## 1. Diagnosis: how a building's height is chosen today

1.1 Box height (LOCAL-MEASURED, release attributes of the PIER-1 release 342b8ba8...): every Fells building is an
"LoD1-like extrusion of OSM footprint". The compile step sets its roof from lidar: `z_rule lidar_roof_p70+step_lattice`
(the 70th percentile of the lidar roof cells, rounded to a step lattice; attributes `z_source_mm`, `roof_mm`,
`base_mm`). So the box top is already lidar-derived, but as ONE roof percentile over the whole footprint. Some
released buildings are stepped (several roof levels, e.g. 0136, 0254, 2101: vertices at intermediate heights); the
others are single extrusions (one base level, one top level).

1.2 Shell correction (DESIGN.md 17, lidar_shapes.py, untouched): `--building-shapes` replaces a building's visual AND
collision mesh by the lidar shell only when every gate passes: G1 coverage >= 0.70, G2 not built after capture, G3
gain (MAE ratio 0.5 and 0.5 m), G4 P90 tail not worse, G5 closed mesh, G6 plan footprint change < 0.05 m2, G8 top not
above the highest point + 0.5 m and no level below base + 2.5 m, A1/A2 shape against the staircase fit, G7 no lane
hits. A refused building keeps the released box (`status kept`, `reasons`).

1.3 Facades (GEN-1 / FELLS-4 / FELLS-6, facade.py): the storey grid is fitted to the eave read from the building's
own wall geometry (`eave_of`, `fit_floors`, `fit_profile`); a release `floors` attribute, when present, fixes the
count and the storeys spread over that eave; FELLS-6 fits per wall where a wall has its own eave. So the facade
follows whatever wall height the geometry has: no facade change is needed for a new height (DEDUCED from the code).

1.4 The G6-only refusals in the PIER-1 shapes file (`<data>/derived/pier1_2026-12-09/shapes/building_shapes.json`,
LOCAL-MEASURED): 1,179 buildings, 542 corrected, 637 kept. Refused ONLY by G6 (G6 change in m2):
f-o3e-default-0000000043 Pendry (0.113), ...0136 (0.069), ...0254 (0.050), ...0597 (0.072), ...0689 (0.051),
...1969 (0.051), ...2101 (0.081). Two more (0129, 0599) fail G3 and G6. Their shells score well (e.g. Pendry roof
MAE 3.78 -> 0.47 m) but the absolute plan-area gate refuses them; G6 regeneration was the parked fix.

1.5 The Pendry is two buildings under one id (LOCAL-MEASURED, BENCH-1 M3 per-edge lidar wall tops,
`<data>/bench1/work/sides.json`, above the released base 1.547): head house 20.16 m (93.6 m of edges), pier wing
8.09 m (193.4 m), south end 7.81 m (41.0 m), courtyard 12.13 m (155.8 m); all 483.8 m of edges: length-weighted
median 9.66 m, mean 11.70 m. Released box 13.34 m.
CONSEQUENCE (DEDUCED): no single height can fix the head without breaking the wing. A 20.2 m box for the whole
feature would put the 193 m of wing walls about 12 m too high; the length-weighted wall-top error of all edges would
go from 4.28 m (box) to about 8.5 m (ESTIMATE from the per-part numbers). A per-building scalar fact therefore must
refuse buildings whose walls do not share one height; for the Pendry the honest result of this task is a refusal,
and the head-house fix needs a part split (BENCH-1 section 6 item 5: parts from lidar height zones / OSM parts), which
is new mesh authority and out of this scope-cut.

1.6 Why a height fact must not weaken any gate: the gates protect against wrong geometry entering the level. The
height fact keeps the released footprint exactly (G6's concern does not arise: no plan geometry changes) but it
still changes geometry, so (a) everything the gates measure that a taller/lower box can get wrong is re-checked for
the box (coverage G1-like, top not above the lidar top G8-like, minimum wall 2.5 m G8-like, lane G7), (b) a building
the shell owns never gets a height fact (one geometry authority per building), (c) G1-G8/A1/A2, their parameters
and lidar_shapes.py stay byte-unchanged; the fact is a separate, opt-in path.

## 2. Mechanism (ONE authority)

2.1 Owner: new module `compiler/adapters/beamng/height_facts.py`. It owns (a) the reduction of lidar to a wall-top
height (producer, offline, like `lidar_shapes.py run`), (b) the fact file check (loader), (c) the re-extrusion
(`HeightedRelease`, the analogue of `ShapedRelease`). build.py calls `HF.apply(rel, ...)` once, right after
`LS.apply`, so every reader (visual, collision, facades, roof elements, drape, checks) sees the same heights. Nothing
it replaces: without `--height-facts` the path does not run (byte-identical output).

2.2 Fact: the existing `o3e-facade-observations@1` record schema (facade.FACT_KEYS, licence classes, `ids` citing a
declared source key, `fact_class` = most restrictive class), in its own file, with ONE fact name `height`:
`value` = wall-top (eave / parapet) height in metres above the released building base (min z of the released mesh,
the same base as the shapes file `base_z` and BENCH-1), `label` starting with OBSERVED (hand/owner fact) or
INFERRED (lidar reduction), `method` (text) and `note` (measurement summary). Any other fact name in the file is an
error (a height file is not a facade file; facade.py still rejects `height` in a facade file: unknown fact).

2.3 Producer `height_facts.py run` (deterministic, any place with a lidar cloud and a shapes file):
- Inputs: release, frame-checked point cloud (`Cloud.load`), the shapes file pinned by sha256 (its `params` give the
  building-point rule L1, so the same points as the shell gates), the route (lane), optional overrides file
  (`o3e-facade-observations@1`, `height` facts, OBSERVED, hand-entered).
- Reduction R (BENCH-1 M3, generalised): footprint = plan outline of the released up-facing triangles
  (`lidar_shapes.Building`), simplified 0.15 m; every outline edge (outer and inner rings) >= 3.0 m; band polygon
  0.75-2.5 m inward over 10-90 % of the edge; edge top = median z of the building points (rule L1) in the band,
  when >= 10 points. Building statistics: measured length share (of edges >= 3 m), length-weighted median wall top
  `m` (above base), homogeneity share = length share of measured edges with |top - m| <= 1.0 m.
- Auto (INFERRED) fact for building b iff: shapes status `kept` with a non-empty reason list whose reasons ALL start
  with `G6` (refused only by G6); measured share >= 0.70; homogeneity share >= 0.80; 2.5 <= m <= 400 m;
  m <= lidar top (shapes `measure.lidar_top_z` - base) + 0.5; |m - box height| > 1.0 m (else no gain); released
  mesh is a single extrusion (two z clusters, 0.05 m tolerance, visual and collision agree); the re-extruded box has
  no lane hit (G7 check as lidar_shapes produce). Value = m rounded to 0.05 m.
- Override (OBSERVED) fact for b: same checks except the G6-only eligibility (any building the shell does not own),
  plus agreement |value - m| <= 1.0 m. A building with an override gets the override, not the auto fact.
- Every refusal has ONE reason code (first failing check, in this order): HGT_SHELL_OWNS, HGT_NOT_ELIGIBLE,
  HGT_RELEASE_NOT_SINGLE_EXTRUSION, HGT_NO_MEASUREMENT, HGT_MULTI_PART, HGT_DISAGREES_LIDAR, HGT_RANGE,
  HGT_ABOVE_LIDAR_TOP, HGT_NO_GAIN, HGT_LANE. Refusals and measurements are written to the file's top-level
  `measure` table (ignored by the loader, read by people).
- Source: the cloud's source record (USGS 3DEP, Public Domain, credit U.S. Geological Survey) is declared under key
  `usgs_3dep` with licence_class OPEN; each INFERRED fact cites `usgs_3dep:<tile>`. Overrides keep their own class.
2.4 Loader (build time, fail closed for the whole file): sha256 pin required (`--height-facts-sha256`), size limit
and strict JSON (spec.py), duplicate JSON keys refused, kind, release frame, building record keys {facts}, fact names
{height}, facade record schema and credit fields, label prefix OBSERVED/INFERRED, value a finite number in
[2.5, 400], ids cite declared sources, every id a released building, no id corrected by `--building-shapes`,
released mesh a single extrusion, new top not below base + 2.5 m. `--height-facts` needs `--facades` (the credit
path) and is refused with `--facade-observations-open-only` unless every fact is OPEN (PRIVATE facts are dropped
there, as facade facts are).
2.5 Re-extrusion: for a fact building, Δ = (base + value) - top; every vertex of its top cluster (z >= top - 0.05)
moves by Δ in z, in its visual primitives and in the collision soup (vertex arrays copied, triangle order and
topology unchanged, vertices shared with another feature duplicated first). XY never changes.
2.6 Credit and distribution: each applied fact is written to `report.facades.buildings[fid].observed.height` and
counted in `report.facades.observations.credits` / `.sources` (the ATTR-4 path: attribution.facts_from_report reads
exactly these; PRIVATE facts block distribution there; an uncited or unmapped source key fails closed there).
Report section `height_facts` lists applied and refused with values and reason codes. README gets a credit line.
2.7 Why this cannot reintroduce the round-4 hollow / coincident-edge defect (G6-1 reviews): that defect came from a
new partition of the footprint into shell parts whose shared edges did not weld. Here no polygon, edge or triangle is
created or removed: the released, already-closed extrusion keeps its exact topology and XY; only the z of its top
ring moves by one scalar. A closed mesh stays closed under a vertex-z shift; walls stay non-degenerate because the
new top is >= base + 2.5 m. The footprint is the released one, not a shell outline, so G6 has nothing to measure.

## 3. Failure cases
Partial write: the producer writes to a temp file, fsyncs and renames, then writes the .sha256. Crash/restart: rerun
is deterministic (sorted ids, fixed parameters, lower median, no random). Missing data: no points / coverage ->
HGT_NO_MEASUREMENT. Reused / unknown ids, wrong frame, stale file (other release): loader error. Stale shapes file:
pinned sha256 in the producer; at build time a corrected building with a fact is an error. Duplicate keys: error.
Stepped release (several roof levels): refused (scaling steps would invent heights). Fact lowering a box: allowed if
the lidar says so (same checks). Facts plus `--facade-observations-open-only`: PRIVATE dropped. Cross-platform: the
reduction uses shapely `contains_xy` and NumPy medians on float64; values are rounded to 0.05 m; a rounding-edge
difference between machines can move a value by 0.05 m (ESTIMATE), only the producer is affected (the build reads
the pinned file).

## 4. Pre-registered acceptance bars (measured on the HGT-1 build; not changed after any build or render)
Builds (same flags as GEN-4 `fells_build` + `--material-library` + `--facade-order`, level o3e_fellspoint_15):
REF = HEAD tree without the flag; NOFLAG = working tree without the flag; HGT = working tree with `--height-facts`;
HGT2 = HGT repeated. Rotterdam demo35 flag set: HEAD tree vs working tree, no flag.
- B1 (coordinator bar) Pendry head front median wall top (AC2-7 sampling: north-facing outer walls within 15 m of
  the footprint's northern extent, every 0.5 m) within 1.0 m of 20.2 m above base. PREDICTION recorded now: MISSED,
  because rule 2.3 refuses the Pendry (HGT_MULTI_PART, section 1.5); reported as missed, not worked around.
- B2 Whole-building invariant, every changed building: length-weighted mean |package wall top - lidar edge top| over
  its measured edges is lower than for the box, and the length share of edges whose error grows by more than 1.0 m
  is <= 0.20.
- B3 Each changed building's package top within 0.05 m of base + fact value (visual and collision).
- B4 Only fact buildings change: every other building's facade layout record value-equal HGT vs NOFLAG, and every
  collision tile without a fact building byte-equal; collision triangle count per tile equal in all tiles.
- B5 Default identity: NOFLAG vs REF `diff -rq` empty (package, reports, zip); Rotterdam working tree vs HEAD
  `diff -rq` empty.
- B6 Determinism: HGT vs HGT2 `diff -rq` empty.
- B7 `check --obstruction` exit 0 and pass on HGT; `check --zip` ok.
- B8 Triangles: level visual triangles HGT vs NOFLAG within +1.0 %; max tile growth <= 2.0 %.
- B9 Tests (compiler/tests/test_hgt1.py): loader rejects out-of-range, duplicate keys, unknown id, wrong frame, wrong
  kind, a non-height fact, a corrected-shell building, a stepped release, a bad label, an uncited source; producer
  refuses multi-part, disagreeing override, no-gain, not-G6-only; tests fail on HEAD (fail-first) and pass on the
  working tree; GEN-4 / FELLS-6 / GEN-1 / ROOF-1 / DEMO-14 shape tests still pass.
- B10 No gate weakened: `git diff --stat` shows lidar_shapes.py unchanged; a test asserts the G-gate parameters and
  that `LS.apply` output is unchanged by the module; a fact on a corrected building is an error.
- B11 Credit: every applied fact appears in report.facades.buildings[].observed.height with licence class and ids,
  and in the README credits; attribution.facts_from_report lists it.
- B12 Build wall time (compile step) recorded; no bar (machine load varies).

4.9 Pre-registration hash: see handoffs/HGT-1-2.md (sha256 of this file's text up to the line "## 5. Results").

## 5. Results
These are LOCAL-MEASURED unless labelled otherwise. The pre-registration hash
67636a5c9a924f8bdb72c9769c2d7d3bc3bbe9ce3544b3f1fb4209856a117862 was re-verified unchanged after the results.
Evaluation: `<data>/build/tmp/hgt1/eval_hgt1.py` -> `eval.json`. The HGT and HGT2 evaluations are byte-equal.

5.1 Producer. `<data>/derived/hgt1_2026-12-10/height_facts.json` (sha256 fee45330...a47b2) was produced in 3 s,
using reduction R with the building points of the shapes file (1,688,813 points). The table lists the 7 G6-only
candidates. Heights are in metres above the released base. "homog" is the length share within 1.0 m of the median.

| id | box | lidar wall-top median | measured | homog | result |
|---|---|---|---|---|---|
| 0043 Pendry | 13.34 | 11.70 | 1.00 | 0.338 | HGT_MULTI_PART |
| 0136 | 20.80 | 17.63 | 1.00 | 0.365 | HGT_RELEASE_NOT_SINGLE_EXTRUSION |
| 0254 | 15.67 | 15.38 | 0.80 | 0.525 | HGT_RELEASE_NOT_SINGLE_EXTRUSION |
| 0597 | 10.56 | 8.08 | 1.00 | 0.957 | fact 8.10 (INFERRED) |
| 0689 | 10.92 | 10.78 | 1.00 | 0.707 | HGT_MULTI_PART |
| 1969 | 24.22 | 19.98 | 1.00 | 0.790 | HGT_MULTI_PART (0.01 under the bar; not retuned) |
| 2101 | 17.64 | 17.63 | 1.00 | 0.820 | HGT_RELEASE_NOT_SINGLE_EXTRUSION |

Pendry edges (R): the head edges measure 18.8-22.0 m and the wing edges 7.8-8.1 m. These agree with BENCH-1 M3.

5.2 Build-look-fix (the one round).
- Round 1: REF and NOFLAG built. The HGT build failed closed in ROOF-1 `load_observations` with
  `0597 roof digest differs`: the R2 staleness gate worked. This note had missed that reader (section 2 lists the
  geometry readers, but ROOF-1 observations are also bound to the drawn roof's digest).
- Fix (no code change): the ROOF-1 roof observations were re-measured with the unchanged `roof_elements.measure` on
  the release the HGT build draws (shapes + height facts). Output: `<data>/derived/hgt1_2026-12-10/fells_roof_obs_all_hgt1.json`
  (sha256 e91f886c...601d6e). Only 0597's record differs from the ROOF-1 file. 0597 now has 23 roof objects
  instead of 13, plus 3 massing refusals: lidar returns from the higher inner roof parts now stand above the lowered
  roof.
- Builds HGT and HGT2 use that file. The code fix that is still open: `roof_elements.py measure` should take
  `--height-facts`, so that a height-fact build can be measured without a scratch driver.

5.3 Bars
- B1: MISSED, as predicted. The Pendry head front median wall top is 13.34 m against 20.2 m (90 samples, all
  present), because the Pendry is refused with HGT_MULTI_PART.
- B2: met (0597). The length-weighted wall-top error goes from 2.45 m (box) to 0.44 m (fact). The share of edges
  worse by more than 1 m is 0.0.
- B3: met. 0597's collision and visual roof sits at z 10.244/10.245 against a target of 10.245. It was 12.703
  without the flag.
- B4: met.
  - Facade layouts: of 1,179 records, only 0597 changed. It still has 2 storeys; the profile went from 5.55 + 4.27 m
    to 4.16 + 3.20 m, and the eave from 10.12 m to 7.66 m.
  - Collision: 4 of 25 tiles differ, all of them tiles that 0597 touches. Collision triangle counts are equal in
    every tile (438,320).
- B5: met. NOFLAG vs REF `diff -rq` is empty, and so is Rotterdam demo35 working tree vs HEAD.
- B6: met. HGT vs HGT2 `diff -rq` is empty.
- B7: met.
  - `check --obstruction` exits 0 with pass: 0 hits of 6,488 candidates; 3 wheel lines with 0 gaps and 0 steps.
  - `check --zip` reports level identity ok.
- B8: met. Level visual triangles went from 2,208,156 to 2,210,768 (+0.118 %); the largest tile growth is +1.41 %.
- B9: met.
  - test_hgt1: 28 OK.
  - Fail-first on HEAD: ImportError, because there is no height_facts module.
  - On the working-tree snapshot: gen4 16, fells6 10, gen1 14, roof1 18, demo14 21, lidar1 9 and attr4 10, all OK.
- B10: met. lidar_shapes.py is unchanged in the git diff, and the tests pin the G parameters and `LS.apply`.
- B11: met.
  - The fact is in `facades.buildings[0597].observed.height` (OPEN, ids usgs_3dep:...), in the credits and sources,
    and in the README section.
  - The test shows that `attribution.facts_from_report` lists it.
  - However, compiler/terms/attribution.json has no `usgs_3dep` fact_sources mapping, so the ATTR-4 attribution
    step on this level would fail closed with FACT_SOURCE_UNKNOWN until a reviewed mapping exists. Not added here:
    it is a reviewed terms file.
- B12: the compile step took 243.4 s (HGT) and 248.4 s (HGT2), against 267.2 s (NOFLAG) and 272 s (REF).
  The first HGT attempt timed out during the coordinator's SIGSTOP pause; that timing is invalid.

5.4 Disclosed, not a bar: 0597's roof-surface MAE against the lidar 1 m cell medians went from 2.29 to 1.63 m
(4,977 cells; cell medians P10/P50/P90 are 5.8/8.1/11.8 m above base). Lowering the box did not worsen the roof fit.

5.5 Renders (software, NOT the game; `<data>/build/tmp/hgt1/render_{hgt,noflag}`, pair_i_ne_high.png):
- The Pendry front is byte-identical to NOFLAG: the head is still about 13.3 m.
- 0597 reads lower with the same 2 window rows. Its roof boxes changed.

5.6 What is still wrong:
- The benchmark Pendry is unchanged. A scalar height cannot fix a two-part building; this needs a part split from
  lidar height zones (new mesh authority, BENCH-1 item 5).
- Only 1 of 7 G6-only buildings changes. 3 are stepped releases, and the scalar path cannot handle them.
- The USGS fact-source mapping for ATTR-4 is missing.
- The roof measure CLI has no `--height-facts` option.
