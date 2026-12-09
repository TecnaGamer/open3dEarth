# RESEARCH REPORT: automatic building facts from street photos, with regional priors

- Task: AUTO-1   Workstream: places / appearance   Author model: claude-opus-5-5   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Companion files:
  - [SCALING.md](SCALING.md): audit of what is general and what was made by hand.
  - [auto2/claude-r1.md](auto2/claude-r1.md): model survey, the Claude half of the AUTO-2 dual review.
  - Checkpoint and pre-registration: `handoffs/AUTO-1-1.md`. Final: `handoffs/AUTO-1-final.md`.
- Private-data note:
  - Photos are Mapillary CC BY-SA 4.0. Crops, per-building outputs and scores stay under `<data>/auto1/`
    (PRIVATE class).
  - This file has aggregate numbers only, and no notes about any building.

## 1. Executive summary
1. Built a general pipeline:
   - **Steps:** posed photo, view selection with occlusion, wall-plane rectification, readability gate, extraction,
     fusion with abstention.
   - **Two extractors:** classical (colour, floors, bays, shopfront from profiles) and SigLIP zero-shot (Apache-2.0,
     CPU).
   - **Harness:** compares the output with the 31 buildings read by eye in FELLS-3/4, using a fixed hold-out split.
2. **Result (LOCAL-MEASURED; test split n = 10, dev n = 21): no extractor reaches a pre-registered bar on any
   fact.** No extractor beats a leave-one-out (LOO) regional prior, which is the street's typical building computed
   from the other buildings' readings.
3. Wall colour:
   - classical extractor: CIEDE2000 median 27 over all buildings, at 45 % coverage;
   - regional prior: 12 at 100 % coverage.
4. Floors:
   - geometry-only prior (eave height, ESTIMATE storey sizes): 0.64 exact;
   - classical extractor: 0.22 at 29 % coverage.
5. Shopfront: calibrated SigLIP reached precision 1.0 and recall 0.75 at 88 % coverage. That is still below the
   0.92 majority baseline: nearly every building in the set has a shop.
6. **The bottleneck is associating a photo with a building, not extraction.**
   - Of 100 candidate views, 71 fail the readability gate because the wall's projected top lies in the sky. The
     published poses and the assumed camera height do not put the released wall on the photographed wall.
   - On a synthetic panorama with a correct pose, the classical extractor recovers colour, 3 floors, 2.0 m bays and
     the shopfront (tests).
7. Recommendation:
   - First do registration: optimise each photo's pose against a render of the released walls (S0 in claude-r1
     3.5).
   - Then rerun this harness.
   - Meanwhile, derive regional priors from measured facts (section 4.3) instead of hand-written style sets. On this
     street they are the strongest predictor measured.

## 2. Requirements and problem
- The project must work for every place on Earth.
- Facts per building today come from registers (general readers per register) and from photos read by eye (FELLS-3/4:
  133 facts on 25 buildings, plus further neighbours).
- Style sets and palettes are hand-written per region (SCALING.md 2).
- Invariants this design keeps:
  - **Facts only change plan parameters.** The facade builder's F1-F6 invariants are untouched (DESIGN.md 15.1).
  - **Abstention over invention.** A fact is emitted only from a view that passes the gate. Otherwise the prior
    stands, labelled INFERRED.
  - **Determinism.** Same photos, poses and weights give the same facts: fixed seeds, no sampling.
  - **Licence class per fact.** Facts derived from CC BY-SA photos stay PRIVATE until share-alike reach is resolved
    (FELLS-3 residual).

## 3. Existing work
- **Inside the project:**
  - DEMO-11 (window layouts from city-model textures; OWLv2 P 0.80 R 0.28).
  - DEMO-16 (offline SfM re-posing; did not reach the corner bar).
  - FELLS-3/4 (facts read by eye).
- **Outside:** model families, licences, literature (inverse procedural modelling, synthetic training) are in
  auto2/claude-r1.md sections 1-2.

## 4. Pipeline design
### 4.1 Stages and owners (one mechanism each)
| Stage | Owner | Inputs | Output | Status |
|---|---|---|---|---|
| Poses into the release frame | `<data>/auto1/scripts/a0_geom.py` (same transform as FELLS-4) | photo manifest (published pose), release frame | photo table `{xy, heading, pano, date}` | done |
| Wall table | FELLS-4 `s1_geom.py` (released visual building triangles grouped into planes) | release | `{n, d, u, z, len}` per wall | done |
| View selection | `facade_facts.view_candidates` | wall, photos, other walls | views ranked by cos x pixels per metre. Rules: 4-40 m, cos >= 0.5, 2D occlusion >= 80 % rays clear, flat photos must contain the whole wall | done |
| Heading refinement | `facade_facts.refine_heading` | photo, nearby walls | heading offset maximising the horizontal gradient at projected building corners (+-20 deg). Accepted only when the peak is >= 1.15 x the median. | done; does not fix the vertical error |
| Rectification | `facade_facts.rectify` | photo, pose, wall | metric wall image (20 px/m), columns left to right seen from outside | done |
| Readability gate | `facade_facts.gate` | crop | pass if >= 90 % inside the image, sky <= 15 %, vegetation <= 25 % | done |
| Extraction, classical | `facade_facts.extract_view` | crop | wall rgb (largest k-means cluster), opening bands (floors), column autocorrelation (bay spacing), ground versus upper opening share (shop), light-trim share (frame), top band (cornice) | done |
| Extraction, model | `facade_facts_model.ZeroShot` (SigLIP) | crops | per-fact prompt logits, averaged over views | done |
| Fusion | `facade_facts.fuse`, `facade_facts_model.decide` | per-view results | facts with confidence; absent = abstain | done |
| Facts file | `facade_facts.observation_facts` | predictions | `o3e-facade-observations@1` facts (source, label MEASURED-AUTO, ids, licence class, confidence) | written, not used: no fact passed a bar |
| Measurement | `tools/eval/auto1_facts.py` | facts file, predictions | per-fact scores, dev/test split | done; tests in `compiler/tests/test_auto1.py` |

### 4.2 Building association (the open problem; design for the next step)
Published Mapillary poses are wrong in two ways:
- **Heading:** up to about 18 deg (FELLS-3).
- **Position:** metres (DEMO-16).
- **Vertical (new finding):** the gate statistics show the projected wall top above the real roofline on most
  views (LOCAL-MEASURED: 71 of 100 views over 15 % sky). The cause is unresolved (HYPOTHESIS). The candidates are:
  - the camera height above the wall base (wall bases may sit below street level);
  - pano pitch or roll;
  - a position error toward the wall.
- **Proposed one mechanism:** a per-photo 6-DoF pose refinement. The photo is aligned to a render of the released
  scene (building-id, depth and sky mask) at that pose, using three terms:
  - the sky line (classical sky mask, or a segmenter: claude-r1 2.3);
  - vertical building corners (the current heading term);
  - a GNSS prior with a limit on how far it may move.
- **One wrong photo must not move a whole sequence:**
  - Panoramas of one sequence share a mount, so the pitch, roll and height offsets are solved per sequence.
  - Position and heading are solved per photo.
- **Acceptance (set before running):**
  - the DEMO-16 corner bar: median <= 6 px, p90 <= 12 px, at least 8 points on at least 3 buildings;
  - a gate pass rate >= 0.7 on two streets.

### 4.3 Regional priors learned from data (replacing hand-written style sets)
**Unit:** one building's fact vector:
- colour in CIELAB;
- material class;
- floors and storey height;
- bay spacing;
- shop flag;
- frame lightness, cornice kind, shutters, awning.

Each fact carries its confidence and source.

**Grouping keys, all available worldwide:**
- a region cell (for example an H3-like hexagon of a few km, or the OSM `place`/suburb polygon);
- the era band from a register year, where one exists;
- OSM tags `building`, `building:use`, `building:material`, `roof:shape`;
- footprint width and depth, and height from lidar or OSM.

**Estimator** (DEDUCED as the simplest sound choice; HYPOTHESIS that it suffices):
- **The prior is an empirical distribution, not a single value.** For each (cell, era, building-type) group,
  record the empirical distribution of each fact: a colour mixture in Lab, a histogram for categories, a median
  and IQR for numbers.
- **Partial pooling with a minimum support.** A group with fewer than n_min observed buildings borrows from its
  parent, in this order:
  1. the neighbouring cells;
  2. the region;
  3. the country;
  4. the global prior.
- **Pooling weight.** Use counts n / (n + k), with k set on held-out buildings.
- **Generator interface.** The generator draws from the group's distribution with its per-building seed. This
  replaces `STYLE_SETS` family weights and per-place palette entries.
- **Labels.** Every drawn value is INFERRED, with the support count in the report.

**Clustering.** Clustering the fact vectors inside a cell (k-means in standardised space, k by held-out
likelihood) would find sub-styles, for example painted rows and bare brick rows. It is worth adding only if it
beats the plain group distribution on held-out buildings.

**Validation.** Predict held-out buildings from their neighbours, and from other cells, with the same harness.
- The LOO prior in section 5 is the degenerate one-cell case.
- Its strength here (colour median 12) is partly because the street is homogeneous. The cross-region test in
  claude-r1 section 5 is what would falsify it.

**Where no photo or register exists:** the parent prior, then a global prior from all measured places. A region
with no observations at all stays on a generic default, labelled INVENTED as today.

### 4.4 What counts as "automatable" (bars pre-registered in AUTO-1-1)
Each bar is on the held-out split:
- Binary facts: accuracy >= 0.8 at coverage >= 0.6, and >= the majority baseline + 0.1.
- Floors: exact >= 0.8.
- Colour: CIEDE2000 median <= 10 and p90 <= 20.
- Bay spacing: median error <= 0.3 m.

## 5. Comparative evaluation (LOCAL-MEASURED unless marked)
**Ground truth:**
- `<data>/derived/fells4_2026-12-08/facade_observations.json`, photo facts only: 31 buildings.
- One reader, by eye, so the labels have unknown error.
- Split: sha256(feature id) mod 3: test 10, dev 21.

**Run conditions:**
- 2 threads, nice 19, flock.
- Extraction 12-18 s for all 31 buildings. SigLIP about 20 s including a 4-5 s load.

**Methods:**
- **Classical extractor, four variants:**
  - `classical-v1` is the pre-registered rules, plus one bug fix made before any scoring: near-white pixels were
    being dropped as sky.
  - `classical-v2` is post-hoc: centre half of the wall and trimmed sky rows. It was designed after viewing a sheet
    of 6 crops, 2 of them from test buildings.
  - `A` uses the published pose; `B` adds the heading refinement.
- **SigLIP:**
  - `siglip-A/B`: prompts written before scoring.
  - `siglip-calibrated-A/B`: one threshold per fact, fitted on dev. This protocol is post-hoc.
- **Baselines:**
  - `geometry-prior` (floors from eave height);
  - `regional-prior-LOO` (median and majority of the other buildings' readings).

### 5.1 Association and gate (variant B; A in brackets)
- 3 of 31 buildings have no candidate view.
- 100 candidate views were tried; 29 passed the gate (A: 28).
- 12 buildings had no passing view (A: 13).
- Gate failures:
  - 69 views had more than 15 % sky in the wall area (A: 71);
  - 12 views were less than 90 % inside the image (A: 1).
- Panoramas are 68 % of the views tried and 86 % of the views that passed.
- Heading refinement on panoramas:
  - median |offset| 7 deg; 37 % of offsets >= 10 deg;
  - only 5 peaks reached 1.5 x the median score. The corner signal is weak.

### 5.2 Scores, all 31 buildings (test split in brackets where it differs in kind)
| Fact (n) | classical-v1-B | classical-v2-B | siglip-B | siglip-cal-B | geometry prior | regional prior (LOO) |
|---|---|---|---|---|---|---|
| floors exact (31) | 0.22, cov 0.29 | 0.25, cov 0.26 | 0.11, cov 0.90 | n/a | **0.64**, cov 0.90 (test 0.75) | 0.71, cov 1.0 |
| floors within 1 | 0.89 | 1.00 | 0.68 | n/a | 0.93 | 0.94 |
| wall colour CIEDE2000 median / p90 (22) | 26.6 / 60.9, cov 0.45 (test 34.1) | 27.4 / 63.1, cov 0.45 (test 36.5) | n/a | n/a | n/a | **11.6 / 37.7**, cov 1.0 (test 22.7) |
| material accuracy (24, 21 brick as written) | 0.27, cov 0.46 | 0.27 | 0.81, cov 0.88 | 0.62 | n/a | 0.88 |
| shop acc / P / R (26, 24 true) | 0.60 / 1.0 / 0.17, cov 0.38 | same | 0.17 / 1.0 / 0.08 | **0.87 / 1.0 / 0.75**, cov 0.88 (test 0.88 / 1.0 / 0.67) | n/a | 0.92 (majority) |
| frame light acc (19) | 0.25, cov 0.42 | 0.38 | 0.44 | 0.62 (cal-A 0.75) | n/a | 0.84 (majority) |
| cornice present acc (12) | 0.50, cov 0.33 | 0.75 | 0.11 | 0.78 | n/a | 0.92 (majority) |
| awning acc (7) | n/a | n/a | 0.75, cov 0.57 | 1.00, cov 0.57 | n/a | 0.86 |
| shutters acc (8) | n/a | n/a | 0.60, cov 0.62 | not calibrated (no dev negatives) | n/a | 0.75 |
| bay spacing median error, m (17) | 0.71, cov 0.41 | 0.63 | n/a | n/a | n/a | **0.22** |

Full tables per split: `<data>/auto1/work/table_{dev,test,all}.txt` and `scores.json`.

### 5.3 Reading the numbers
- **No bar is met.** Test n = 10, so any single test number has a wide interval (one building = 0.1).
- **Ground-truth material is inconsistent.** FELLS-3 had no `painted` class, so painted brick was written as
  `brick` with a non-brick rgb. Material accuracy is ill-posed; colour is the meaningful measure.
- **Calibration did not transfer.** Calibrated thresholds came from dev groups with one or three negatives. For
  material and frame they did not transfer to test (cal-B material 0.57 on dev, 0.71 on test; frame worse than
  majority).
- **What the extractors can do on clean input:** the synthetic tests show the classical extractor recovers colour
  (within 6 sRGB levels), 3 floors, 2.0 m bays and the shop when the pose is right (`compiler/tests/test_auto1.py`).
  The real-photo failure is therefore mostly association (DEDUCED from the gate numbers and 6 crops viewed). It is
  not proven to be only association.

### 5.4 Which facts are automatable now, which need a model, which need a human (from this evidence)
- **Automatable now, without photos:**
  - floors from the eave height (geometry prior; general; 0.64-0.75 exact here);
  - regional priors from any measured sample (colour, shop rate, bay spacing).
- **Automatable after registration (HYPOTHESIS until S0 passes):**
  - wall colour (classical);
  - floors and bays from opening profiles, or detector boxes (OWLv2 seed);
  - shopfront (calibrated SigLIP showed precision 1.0 at recall 0.75, but n is small).
- **Need a model, and more labels to calibrate:** cornice presence and kind, shutters, awning, frame colour, arches.
  The signal is there, but these are below majority today.
- **Need a human today:**
  - landmark massing (giant arches, colonnades), shopfront paint schemes, hoods, stoops, dormers;
  - anything the schema cannot express (FELLS-3 section 4);
  - a second reader of another model family, to make the ground truth itself trustworthy.

## 6. Failure modes and limitations
- One reader's labels; 31 buildings on two streets of one neighbourhood; heavy class imbalance (shop 24 of 26).
- Post-hoc steps:
  - `classical-v2` and the SigLIP calibration were designed after dev results;
  - a 6-crop sheet viewed before v2 included 2 test buildings.
  The v1 and uncalibrated SigLIP rows are the clean ones.
- **The gate is the only guard against reading the wrong building.** A view that passes but is shifted by one
  house reads the neighbour. This is not measured; it needs registration ground truth.
- Colours from uncalibrated photos mix exposure, white balance and paint. The ground truth has the same problem.
- Flat photos assume a 66 deg field of view, pitch 0 and roll 0 (ESTIMATE). Panoramas assume a level camera at
  2.3 m above the wall base (ESTIMATE).
- The SigLIP prompts are English and one set. Prompt choice changes results (prompt bias seen: uncalibrated SigLIP
  rarely said "shop").

## 7. Cross-system dependencies
- **Facade generator** (`compiler/adapters/beamng/facade.py`, not edited):
  - It takes facts unchanged.
  - Learned priors would replace `STYLE_SETS` and palette growth (SCALING.md 4). Proposal for the adapter owner.
- **DEMO-16** `photo_poses.py`: the S0 registration should reuse its rig and ICP code, adding the sky-line and
  corner terms.
- **Licence workstream:** share-alike reach of CC BY-SA photo facts decides whether automatic facts can be OPEN.

## 8. Experiments and acceptance criteria (set before running)
- **E1 registration (S0):** 6-DoF per photo plus per-sequence offsets against rendered released walls.
  Pass: DEMO-16 corner bar, and gate pass rate >= 0.7 on two streets.
- **E2:** rerun the harness after E1. Pass: the bars in 4.4 on the held-out split, against the LOO prior.
- **E3:** OWLv2 boxes for floors and bays on registered crops. Pass: floors exact >= 0.8, bays exact >= 0.7.
- **E4:** a second annotator (different model family) on the 31 buildings. Report the agreement per fact. The bars
  are only meaningful up to that agreement.
- **E5:** cross-region prior test on a second place's readings.

## 9. Recommendations
1. Do not ship automatic photo facts yet. None passed (LOCAL-MEASURED).
2. Next: E1 registration. It is the measured bottleneck and needs no new model.
3. Adopt data-derived regional priors (4.3) as the replacement for hand-written style sets. Start from register
   facts and any photo facts; validate cross-region (E5).
4. Keep the classical extractor and the calibrated SigLIP behind the gate. Re-measure after E1.
5. For a custom model, follow claude-r1 section 3: generator-rendered synthetic facades with free labels, and a
   frozen DINOv2-small head.

## 10. Unresolved questions
- The cause of the vertical misregistration: camera height, pitch, position or released heights.
- Whether share-alike reaches facts or priors derived from CC BY-SA photos.
- Whether a prior learned from one street generalises to its neighbourhood, and to other places.
- The licence texts of the models listed as "verify" in claude-r1.

## 11. References
- Project files: compiler/adapters/beamng/DESIGN.md 15-15.7; handoffs/FELLS-3-final.md, FELLS-4-final.md,
  DEMO-11-final.md, DEMO-16-final.md; research/demo-11-facade-layout.md;
  research/direction-review-2026-12-07/SYNTHESIS.md.
- SigLIP card and API: https://huggingface.co/google/siglip-base-patch16-224 (revision
  7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed, `license: apache-2.0`, accessed 2026-12-09). Zhai et al., "Sigmoid Loss
  for Language Image Pre-Training", arXiv:2303.15343.
- CIEDE2000: Sharma, Wu, Dalal, "The CIEDE2000 color-difference formula: implementation notes, supplementary test
  data, and mathematical observations", Color Research and Application 30(1), 2005 (test pairs 1, 7 and 17 used in
  tests).
- Further model and literature references: auto2/claude-r1.md (licence rows read from the Hugging Face and GitHub
  APIs on 2026-12-09).
