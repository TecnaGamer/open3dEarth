# WEB-3 design notes: stable-key facade seed (A), privacy-zone core with generic detail (B), city build plan (C) (2026-12-14)

Labels per AGENTS.md. Written BEFORE the code (invariant-first); section 5 holds the measured results.
Owner decisions (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, "after WEB-2"): facades seeded by a stable
external key behind an opt-in builder flag; inside the privacy zone ADD plausible generic detail from public data.

## A. Stable-key facade seed (adapter flag `--facade-stable-seed`, default off)

### A1. Root invariant
The drawn appearance of a building may depend only on (a) the building's own released geometry and public inputs and (b) a
seed that is a function of the building's STABLE identity, never of the release's sequential feature id nor of the region
frame (origin = box centre, so every chunk has its own frame). Then the same building gets the same facade in a single
build, in any chunk grid, and after an unrelated edit renumbers feature ids (community edits).

### A2. Where the facade draws randomness today (DEDUCED from code; the complete list)
1. `facade._rng(fid)`: the building's plan and layout (sha256 "o3e-demo10-facade:" + feature id).
2. `facade._house_rng(key, h)`: per-house draws; key = feature id + the wall plane's (n, d) in the REGION FRAME (d is the
   plane offset from the frame origin, so it changes with the frame).
3. `matlib._h(fid)`: TEX-1 structure choice and the per-building brick tint step (feature id).
Out of scope (not facades): tree crowns (trees.py, tree_policy.py: tree feature id), pollards (street.py). Listed as residual.

### A3. ONE rule (seed key), what it replaces
- `seed key` = "building|" + the sorted external keys of the released feature ("source:key", joined with "|").
  If the feature has no external key, or the same key string belongs to more than one released building, the key gets
  "#" + the feature's ECEF anchor (mean of its integer ECEF quanta, floored to a 1 m grid): frame-free and deterministic.
  The fallback count is reported.
- With the flag: (1) `_rng(seed key)` replaces `_rng(fid)` (property groups keep their group key, as today);
  (2) the house key uses the seed key and the wall's own anchor in ECEF (mean of the wall's released vertices, floored to
  1 m) instead of the region-frame plane (n, d). A first draft used the plane offset n_ecef . p_ecef: rejected before use,
  because a normal that is horizontal in one local frame is tilted by ~dist/R in another and the dot product with a 6,400 km
  ECEF vector moves by hundreds of metres (DEDUCED; the sanity value was nonsense). The vertex mean is the same physical
  point in every frame; editing one wall changes only that wall's key (FAC-FP property kept);
  (3) MaterialLibrary hashes the seed key instead of the feature id.
- Without the flag nothing changes (no new key in the report, same layout text, same draws): flags-off output byte-identical.
- Report: `facades.seed = {"rule": "stable-key@1", "fallback": n}` only when on; layout `source` text says "seeded by the
  building's stable source key" only when on.

### A4. Failure cases
Duplicate or missing external keys (fallback above); float32 vertex noise between frames moves an ECEF plane value by
~1e-5 m, so a rounding flip is rare but possible (measured, section 5); geometry that differs between builds (WEB-2: 2 of
1,179 buildings) legitimately gives a different facade; UV phase (texture offset) still follows the frame (residual: not a
seed, positions match). Wall-segment order is frame-independent (built from the release's own triangle order).

### A5. Acceptance
Fail-first tests: seed key from external keys; duplicate/missing fallback; house key invariant under a frame change and
unchanged (old format) with the flag off; MaterialLibrary hash follows the seed map. Real: Fells 1x1 vs 2x2 with the flag:
per-building facade decision signature (frame-free) equal for >= 99 % of buildings; L2 triangles matching at 1 cm reported
(WEB-2 without flag: 19 %), split by material class, plus a 1 cm per-vertex tolerance match that separates frame jitter.
Flags-off identity: compile products + ledger of fellspoint_place3_pier1 and rotterdam_slice1 identical to a clean
`git archive HEAD` (manifest code digests may differ), and a flags-off adapter build of the Fells release byte-identical.

## B. Privacy-zone core: generic detail from public data

### B1. Root invariants
1. Inside Z (denylist + 45 m, zone.py, unchanged) a published tile holds only (a) public-base geometry or (b) GENERIC
   geometry: triangles produced by a second adapter build of the SAME release (the "generic level") whose inputs carry no
   per-building observed fact of any class. Nothing else may meet Z, not even by 2 mm.
2. The generic level is proven fact-free from its own build report and layouts (fail closed): open-only gate passes; no
   section `facades.observations`, `building_shapes`, `height_facts`, `roof_colour`, `ortho`, `street`, `waterfront`,
   `plaza_paving`; pavilions without facts or order; roof elements by priors only (no observation file); every layout source
   is INVENTED and names no OBSERVED fact. Same release and same frame as the look level.
3. The scanner proves (b) per triangle: a non-base triangle meeting Z must have a generic-level material AND coincide
   (every vertex within 5 mm, any vertex order) with a triangle of the generic level (tile quantisation moves vertices by
   <= 1.1 mm). Independent of how the site was assembled.
4. No revealing marker: every material used by a triangle meeting Z is also used by a triangle far from Z (no material, name,
   suffix or text exists only near the zone); start views keep >= 135 m (unchanged); denylist and public-text rules on every
   tile and text file (unchanged).

### B2. Mechanism (`--zone-core generic --generic-build DIR`; default `massing` = WEB-2, byte-identical)
- EdgePlan unchanged (same Z, same R, same p(d) draw). In generic mode the drawn buildings of the plan (zone buildings and
  band buildings drawn with p(d)) and the ground inside R_zone come from the generic level instead of public-base massing:
  look-level triangles that the plan cuts are removed; generic-level triangles that the SAME cut predicate selects are
  inserted (a partition when both builds triangulate the same; differences measured). No texture fade variants (the core is
  no longer simplified, so a downsampled ring would itself mark the zone). L1/L0 unchanged (massing colours).
- What the generic level contains (Fells): the release massing, INVENTED facades and roof-element priors seeded by the
  stable key (A), CC0 material library, OSM road markings and OSM furniture (public data), trees admitted by the same rule as
  outside (OSM + public lidar evidence, procedural crowns). Left out: facade observations (construction year, property
  groups, floors, houses, wall), lidar building shapes, height facts, observed roof elements, pavilion order/facts.

### B3. Leak analysis plan (DEDUCED, measured in 5)
The core is no longer flat massing (the WEB-2 estimators lose their signal), but generic buildings follow priors while
outside buildings follow observed facts (e.g. construction year drives brick choice), so material statistics can still
differ in Z. Measured with: E1 the WEB-2 estimators; E2 an anomaly estimator (per-cell material histogram distance to the
site-wide histogram); E3 an informed estimator (centroid of the most spatially concentrated material). Scalar errors only.

### B4. Failure cases
Generic level of another release/frame (refused); generic level with facts (refused); generic triangles that the look level
covers differently near the cut boundary (gap/overlap measured); a look triangle with a generic material name (rejected by
the geometry check); a material only used in Z (rejected); tile quantisation (tolerance); denylist text in material names
(existing rule).

## C. City build plan + resumable job table (`compiler/web/chunks.py`, additive)

### C1. Job table invariants
1. One table file per run (`jobs.json`), written atomically (tmp + fsync + rename + dir fsync); one writer at a time (flock
   on `jobs.lock`).
2. States pending -> building -> done | failed; done only after the chunk's owned output is renamed into place and its
   sha256 recorded; on restart, a `building` entry whose owner (host + pid + start time) is not alive returns to pending
   (attempt counted); a done entry whose output is missing or has another sha256 returns to pending.
3. A HOLD signal (hold file or callable) stops new claims; running jobs are not killed by the table (the scheduler's owner
   decides); memory admission: a new job starts only when MemAvailable >= per-job budget + reserve.
4. Intermediates of a chunk are deleted when it is done or failed (outputs only kept).
Tests: fake workers (crash mid-job, restart, stale pid, corrupted output, HOLD, retry limit).

### C2. City build plan (Baltimore City, about 210 km2 land + 28 km2 water). Nothing was started or downloaded.
Measured inputs (LOCAL-MEASURED, Fells, chunk-safe flag set; this PC shared with BeamNG test workers, so the WEB-3 wall times
are inflated by contention: 1x1 compile 204 s vs 84 s uncontended in WEB-2):
| box km2 | compile s | build s | convert s | build peak RSS MB | compile peak RSS MB | intermediates MB |
|---|---|---|---|---|---|---|
| 0.375 (1x1) | 84 (WEB-2) / 204 | 208 (WEB-2) / 296 | 37 / 33 | 3,092 | 824 | 460 |
| 0.192-0.208 (2x2, 4 chunks) | 35-130 | 109-216 | 16-18 | 1,810 / 1,887 / 1,975 / 2,075 | 526-559 | 270-305 |
- Memory model (fit, ESTIMATE beyond the range): build peak RSS = 0.35 GB + 7.3 GB per km2 of box at Fells density.
- Time model (WEB-2 uncontended, fit): about 841 s per km2 of box at Fells density (compile 213 + build 526 + convert 102)
  plus about 20 s fixed per chunk.
- Halo overlap factor f = ((c + 2h) / c)^2 with h = 128 m (WEB-2 proven; a smaller halo is untested): c = 512 m -> 2.25,
  768 m -> 1.78, 1024 m -> 1.56, 2048 m -> 1.27.

Choice (DEDUCED from the two models): the core size is limited by memory, not by halo overhead. A 1024 m core box (1.64 km2)
at Fells density needs about 12.3 GB, far over the 8 GB prlimit. So cores are DENSITY-ADAPTIVE on the 128 m grid:
the largest c in {1024, 768, 512} m with predicted RSS = 0.35 + 7.3 x rho x (c + 256)^2 / 1e6 GB <= 4.5 GB, where rho is
the box's building density relative to Fells (from the footprint layer's count per km2; Fells about 3,150 per km2).
=> dense rowhouse districts (rho about 0.8): 512 m cores (box 0.59 km2, about 3.8 GB); medium (rho about 0.4): 768 m
(box 1.05 km2, about 3.4 GB); sparse, parks, industry (rho about 0.1) and water: 1024 m (about 1.5 GB).

Parallel schedule (this PC: 8 cores / 16 threads, 62 GB RAM, BeamNG tests take 10-25 GB and several cores at times):
6 workers by default (8 only when the BeamNG test machine is idle), `run_jobs` admission MemAvailable >= 4.5 GB per job
+ 6 GB reserve, slot locks `/tmp/o3e-heavy-web.<k>.lock` instead of the global heavy lock, nice 19, prlimit 8 GB per
step. HOLD: the coordinator turns a BeamNG HOLD message into a hold file (`--hold`); "soft" = no new chunk, "hard" = the
running steps' own sessions are terminated and their jobs return to pending without counting an attempt (tested).
Job table: <work>/jobs.json (states pending/building/done/failed, atomic tmp + fsync + rename, flock, owner = host + pid +
process start time; restart = rerun the same command: stale building -> pending, done with missing/changed output ->
pending; 2 attempts, then failed; `retry_failed`). Implemented and tested (test_web3_jobs, fake workers).

Wall-time ESTIMATE (assumed area mix: 25 % dense rho 0.8, 45 % medium rho 0.4, 30 % sparse rho 0.1, plus water):
core time = sum(area x f x rho x 14 min) = 1,323 + 942 + 138 + about 12 = about 2,400 core-min, plus about 450 chunks x
20 s = 2.5 core-h -> about 43 core-hours (rho mean 0.42, inside the PLAN range 0.3-0.6; at 0.3 about 31, at 0.6 about
60 core-hours). 6 workers at 85 % efficiency: about 8.5 h; with today's measured contention factor (about 1.4) about 12 h.
Range: 6-17 h -> plan two overnight runs, resumable.
Disk peak ESTIMATE (315 GB free): intermediates 1.2 GB per km2 of box at Fells density, deleted per chunk -> about 5 GB with
6 workers; raster crops about 23 MB per km2 of box (about 9 GB; delete per chunk after done, not yet implemented); owned
outputs as today (pickled float64) 0.9 GB per km2 of core at Fells density -> about 80 GB for the city (float32 + zlib
ESTIMATE about 20 GB); site 67-70 MB per km2 Fells density -> about 6 GB of tiles, stored twice (files + packs) -> 12 GB.
Peak about 46 GB with compaction, about 105 GB without.

Prerequisites before a city run (not done here, each a separate task): (1) streaming stitch: `chunks.stitch` loads every
owned pickle into memory (about 80 GB for the city: impossible); it must assemble per 1 km pack block from the chunks
whose cores touch the block; (2) owned-output compaction (float32 + zlib); (3) the terms rule for window crops (WEB-2
owner question 1; still LOCAL-PROOF records in a scratch registry); (4) city acquisition (sizes first, owner approval);
(5) scheduler signal handling: killing the scheduler itself leaves its running steps (own sessions) alive; the table
recovers the job, but the step must be stopped too (found while stopping a WEB-3 run; the orphan was stopped by session).

## 5. Measured (LOCAL-MEASURED 2026-12-14 unless marked)

### B. Fells site with the generic zone core (<data>/web3/site, build 8a0941139ad21e71)
- Look level <data>/web3/build_open: the WEB-1 open-only flag set + `--facade-stable-seed` (1,160 buildings with OPEN
  observed facts). Generic level <data>/web3/build_generic: chunk-safe set + route fells4 + roof-element priors + OSM
  furniture + tree policy (OSM + public lidar evidence) + stable seed; `scan.generic_problems` = [] (roof elements 1,179
  prior / 0 observed; no observations, shapes, height facts, pavilions); the WEB-1 open level is refused by the same gate.
- Site: 401 buildings drawn from the generic level (326 meeting Z + 75 band buildings by the unchanged p(d) draw),
  692,758 generic triangles, no texture-fade variants, no public-base massing at L2; 33 tiles (L2 25), scans clean
  (every tile: denylist, public text, closed subset, zone rule with the generic proof; marker check; pack = files).
- Two defects found by the scanner while building (both fixed, both were the scanner doing its job):
  1. 10 generic triangles lying < 1 mm outside Z were moved inside by tile quantisation and were missing from the proof
     set -> the proof set is now the generic triangles meeting Z grown by the 5 cm quantisation margin.
  2. "material used only near the zone": generic priors chose 10 wall tints / colours that no building far from Z uses
     (a real revealing marker: a tint seen only around the zone). Fix: `generic_alias` draws such a generic triangle with
     the nearest far-used look material with the same texture files (only the tint factor differs); fallback within the
     wall family by nearest colour; no candidate -> the site is refused. The scanner accepts a remapped triangle only
     through the explicit alias table (kept outside the site: <data>/web3/site.generic_alias.json). Residual: 2 fallbacks
     cross texture (render_plaster cream -> brick_mixed brown; brick_grey/orange -> brick_brown), plausible but not
     the generic draw.
- Browser (Chrome via claude-in-chrome, serve.py with ranges on a fresh port = cold origin, visible focused tab, same
  window 2648x1363 CSS px at DPR 1.45 as WEB-1/2): first view "Overview east" 16.53 MB body / 16.58 MB transferred,
  177 requests, pack path; first frame 76 ms after reader start (start 102 ms after navigation), view complete 282 ms;
  `?bench=10` orbit 225.4 fps overview, 234.0 fps Street 1. (A first load in a background tab gave 3.97 s: throttled
  animation frames, as in WEB-2.) Shots research/places/web3/shots/01_overview_east.jpg (target moved 15 m so the frame
  is clear), 02_street1.jpg, 03_street3.jpg: 0 of 20,634 zone + band sample points (Z grown by 90 m, 5 m grid, 3 heights)
  in each frustum; the zone itself was not looked at or saved.

### B3. Leak analysis (estimators over the published L2 tiles, scalar errors only; DEDUCED interpretation)
| estimator | WEB-2 hard | WEB-2 blend | WEB-3 generic core |
|---|---|---|---|
| know-nothing baseline: site centroid / random building cell | 264 / 332 m | 267 / 332 m | 255 / 322 m |
| E1 base-massing dominance (WEB-2 estimator), threshold / soft | 32 / 32 m | 49 / 48 m | no signal (no base massing at L2) |
| E2 window material-histogram anomaly, top 5 % | 11 m | 434 m | 512 m |
| E3 most deviating single material share, top 1 % | 185 m | 440 m | 146 m |
| E4 histogram anomaly, soft | 224 m | 248 m | 311 m |
| E5 informed: lowest share of old brick (observed years drive it), bottom 2 % | - | 521 m | 485 m |
- Every simple estimator now does no better than guessing (E3 146 m is about half the know-nothing distance: the zone
  might sit somewhere in a 300 m wide part of the site, not more).
- Not proven: an observer with ground truth (street photos, or per-building knowledge of which buildings carry observed
  facts) can still classify buildings as generic vs observed; the generic buildings form Z plus a p(d)-fading band, so
  such an observer finds the centre (DEDUCED). In the Fells site 1,160 of 1,179 buildings carry OPEN observed facts, so
  generic buildings stand out to that observer. City-wide this vanishes: the chunk-safe (city) flag set IS generic, so
  the zone core uses the same rules as everything around it (DEDUCED).
- The geometry outline of Z is no longer drawn by public-base ground (the zone ground is the generic level's ground).

### A. Stable-key facade seed (`--facade-stable-seed`)
- Flags-off identity (LOCAL-MEASURED, working tree vs clean `git archive` of b6a7153; HEAD later moved to d405edb with
  no change under compiler/adapters, compiler/real or compiler/web): compile of fellspoint_place3_pier1 (9 products +
  ledger + manifest) and rotterdam_slice1 (6 + ledger + manifest) identical, manifests identical too; flags-off adapter
  build of the cv9 Fells release (generic flag set, route fells4): 221 of 221 files byte-identical.
- First real build found a defect the unit tests missed: the seed frame attribute `self._frame` shadowed the method
  `Facades._frame`, so every facade build failed, flags off included. Renamed (`_seed_frame`) before any result was
  used; an AST test now refuses any instance attribute named like a Facades method.
- Fells 1x1 vs 2x2, both with the flag (same engine, halo 128 m; <data>/web3/chunks/s1x1v2, s2x2v2):
| metric | WEB-2, no flag | WEB-3, flag on |
|---|---|---|
| L2 triangles matching on the 1 cm grid (of the single build) | 19.2 % | 89.4 % |
| L2 triangles of the chunked build with a single-build triangle within 1 cm | 23.7 % | 94.3 % |
| building + facade + other look triangles, 1 cm grid / within 1 cm | 7.2 % / 12.7 % | 88.9 % / 97.6 % |
| ground triangles, 1 cm grid / within 1 cm | 92.2 % / 77.6 % | 92.2 % / 77.6 % (unchanged: per-box triangulation) |
| trees, 1 cm grid / within 1 cm | 95.4 % / 99.4 % | 95.4 % / 99.4 % |
| facade layouts identical (frame-free signature, 1,179 buildings) | not recorded | 73.1 % (71.4 % incl. numbers to 1 cm) |
| L2 triangles kept by two chunks | 0 | 105 |
- Acceptance A5 (>= 99 % identical layouts) NOT met. Diagnosis from the stored layouts: the 317 differing buildings have
  the same seeds but different element counts on some walls (first difference: a wall with 0 vs 1 element in 82 cases,
  1 vs 2 / 2 vs 1 in 20, a frame material in 7). Not correlated with the per-chunk route (27 % within 40 m of a route way
  for both groups). HYPOTHESIS: placement tests that are sensitive to the frame (float32 vertices in each chunk's own
  frame; `rect_inside` tolerance 1e-7) or to chunk-local context (mass and ground probes). Making the facade fully
  grid-independent needs either one global frame for all chunks or frame-free placement tests (an adapter redesign
  item; not done). The test records the unmet criterion as an expected failure; the triangle-level guard (>= 95 %) passes.
- 105 identical L2 triangles kept by two chunks (new; 0 in WEB-2 because halo copies used to differ): HYPOTHESIS a
  facade element more than 3 m from its footprint, drawn identically by the owner and the halo copy, with its centroid
  on a seam within float jitter. Residual for the stitch (deduplicate exact repeats across chunks).

## WEB-4 update (2026-12-14)
Owner clarified the privacy scope: only the street address stays out of public text; the house is a normal building. The zone
machinery described here is OFF by default since WEB-4 (`--privacy-zone on` restores it as opt-in tooling); the denylist text
rule and tools/check_public_text.py are the privacy gate. The waterfront section is accepted with its credits by default
(owner decision); see research/places/web4/DESIGN_NOTES.md.
