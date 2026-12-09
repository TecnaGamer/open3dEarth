# ACC-1 design note: one accuracy scorecard for built BeamNG packages

Status: written before the code (AGENTS.md invariant-first). Owner: ACC-1. Tool: `tools/eval/scorecard.py`.
User doc: `docs/ACCURACY.md`. Labels as in AGENTS.md.

## 1. Question and root invariant
"How accurate is the generator to real life?" had scattered answers (LIDAR-1 held-out MAE, KERB-1 widths, PIER-1
decks, BENCH-1 M1-M12, GEN-1 side tables, AUTO-1 fact scores, FELLS-6 game test), each from its own script in session
scratch, each on one build. Root invariant this tool owns:

**I-ACC: every accuracy number is (a) computed by one tool from the built package plus named reference files, (b)
carries its evidence label, sample size n, uncertainty (or "n too small"), the reference's licence class and
independence, and a one-line "what would raise confidence", and (c) is reproducible byte-for-byte from the same
inputs.** The scorecard reports; it never gates, never changes a threshold, and never writes into a build.

## 2. Owners, readers, writers
- Reads (never writes): the package (`<out>/package`, tile DAE Colmesh nodes = what the game collides with),
  `<out>/build_report.json`, `<out>/check_report.json`, `<out>/facade_layouts.json`, the release the build names
  (`collision.o3col`, `features.arrow`, `visual.glb`, manifest), the shapes file the build names (sha checked).
- Reference files, named in a per-place config (`o3e-scorecard-config@1`), each with `licence_class`
  (OPEN | PRIVATE | EVALUATION-ONLY), `evidence` and `independence`:
  lidar frame points (USGS 3DEP, OPEN), kerb_obs, shore_obs (lidar documents that are also build inputs),
  Edge-of-Pavement polygons (city layer, no licence: EVALUATION-ONLY), facade observation facts (PRIVATE photo
  facts, also build inputs), hand-read facade labels (one reader), transcribed game reports.
- Writes: one JSON + one Markdown per run, to paths given on the command line (outside the repo for real data).
- No other tool reads its output as a build input (see 4, leak check).

## 3. One mechanism per question (what it replaces)
- Top surface = a z-buffer of the package collision triangles at 0.25 m (max z per cell centre = a raycast from
  above). Replaces eval_level.py's per-point bins, b1_pkg.py's visual-triangle medians.
- Building/ground comparisons use 1 m cells: package = median of its 16 sub-cells; lidar = median z of the
  **odd-index** returns (LIDAR-1 `halves`: index parity; the shells were fitted on the even half), so lidar shells
  are scored held-out and LoD1 boxes (never fitted to lidar) independently.
- Per building (released footprints, interior cells >= 0.75 m inside): bias = median(gen - lidar); roof MAE;
  shape error = MAE after removing the bias; eave error = median(gen - lidar) over cells 0.5-1.5 m inside the
  outline; roof form = pitched when > 30 % of interior cells slope > 15 deg (both sides same rule).
- Footprints: plan occupancy rasters. Released buildings vs lidar "building" cells (class 1, last-or-only, >= 2 m
  above the class-2 surface: LIDAR-1 rule L1) inside a 3 m zone around released buildings; package building cells
  (top collision triangle with a building physics material) vs released footprints.
- Ownership: package top surface vs the expected surface (release collision + the declared replacements: shapes
  file shells, dropped trees, water surfaces left out). Share of cells within 2 cm; mismatches by release class.
- Ground: 1 m cells outside buildings, release top class in {road, footway/kerb, other ground}, vs odd-half
  class-2 medians.
- Kerb: at kerb_obs stations, package step = largest rise between adjacent 0.25 m samples within +-1.5 m of the
  lidar edge on the profile normal; vs lidar h. Kerb edge offset = distance of that rise from the lidar edge.
- Street width: cross-section at every kerb_obs station (+-15 m along the normal) through the released carriageway
  (road class collision, plan union) and through the EoP union; per-way medians of (released - EoP).
- Quay/pier: shore_obs band cells and accepted pier deck cells (all returns; the PIER-1 build used them) vs the
  package top surface.
- Facades vs labels: per side (outward normal binned to N/E/S/W, optional plan box for building parts) openings,
  window rows, bay pitch of the top row on the longest wall (GEN-1 eval_layouts rule) vs hand-read labels.
- Facts/colour: canonical photo facts (AUTO-1 `canonical_truth`) vs the build report (floors, use/shop, wall
  colour as the palette sRGB of the drawn wall, CIEDE2000; material class).
- Coverage: release assertions (footprint/height/surface OBSERVED vs INFERRED), lidar shells, facade field sources.
- Drive: check_report numbers; game reports only when their recorded zip sha256 equals the build's zip.

## 4. Failure cases
- Wrong release / frame: the build report's release hash and frame must equal the release dir and the lidar frame;
  else that metric group is refused (reported as `refused` with the reason), never silently scored.
- Shapes file named by the build but missing or sha mismatch: ownership refused.
- Missing reference: metric reported with value null and reason "no reference" (not dropped).
- n out of range (negative, non-integer, larger than the population, or a value with n = 0): the record validator
  raises; the tool exits non-zero. n below 5: uncertainty `n_too_small`.
- Evaluation-only leakage: the sha256 of each EVALUATION-ONLY file must not appear in the release manifest,
  provenance, build report or package text members; a hit is reported as a failed assertion in the output.
- Spatially correlated cells: uncertainties for cell metrics use a block bootstrap (16 m blocks), not iid cells.
- Determinism: fixed bootstrap seed, sorted keys, fixed rounding, no timestamps; data section hash recorded.
- Private data: outputs aggregate only (no ids of PRIVATE facts, no addresses); per-building detail goes to the
  JSON `detail` section, which stays under `<data>`.

## 5. Compare
`compare A.json B.json`: per metric delta (B - A) in the metric's own direction (`lower_abs`, `lower`, `higher`);
`worse` = strictly worse beyond float noise (1e-9), never with a tolerance; `beyond_uncertainty` when both 95 %
intervals exist and do not overlap. Metrics present in only one side are listed, not dropped.

## 6. Acceptance
- Runs on FELLS-6, FELLS-8, PIER-1, GEN-1 and Rotterdam demo35 (metrics without a reference say so).
- Two runs on the same inputs give byte-identical JSON.
- Tests (`compiler/tests/test_acc1.py`) with deliberately invalid fixtures: a wrong (shifted) footprint is seen as an
  IoU drop and flagged worse; a building raised 1 m is seen as +1.0 m bias; an out-of-range n is refused; an
  evaluation-only metric without the mark is refused; a leaked evaluation-only sha is reported.
