# CV-8 pre-registration: pinned per-building roof colour and per-road pavement colour facts sampled from clean aerial pixels

Written and hashed BEFORE any ortho pixel is turned into a colour fact (the hash is in `PREREG.sha256`). Owner decision 2026-12-11 (item 19b of
`requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md`): try BeamNG.Earth's deterministic method (`~/bnge-tests/open3d-handoff/EARTH-COLOUR-ANSWER.md`,
PUBLISHED by the owner's collaborator, not re-verified): roads = mean of clean pavement pixels near the road (markings, shadow, greenery, saturated pixels, cars rejected);
roofs = median photo colour inside the footprint inset 1 m, vegetation and deep shadow dropped, min 6 px, quantised to 0.02 steps; NAIP green-cast limiter.
Amendments are appended as `PREREG_AMEND<n>.md`, labelled and hashed; failed bars stay on record; no second repair round on a failed finding (stop and report options).
Labels per AGENTS.md. Photos are measurement-only: ONLY quantised integer colour facts leave the tool. Attribution if a fact ships: "Contains data from the State of Maryland
(MD iMAP three-inch imagery)"; NAIP (USDA-FSA-APFO 2023-05-25) is public domain; PDOK: "Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0".

## 0. Privacy
Every sample, statistic, crop and render excludes the CV-2 private mask (`<data>/build/tmp/cv2/private_mask_utm.wkt`, 40 m) plus 20 m (60 m total) (same as CV-5). Features whose
geometry intersects the zone get NO fact. No image of the Fells area is viewed in this task except in section 7 renders, and those exclude the zone. No addresses in repo files.

## 1. Data (all local, nothing fetched)
- Fells A: MD iMAP 3-inch 2025 mosaic (leaf-off), `raw/ortho_fellspoint_2026-12-08`, origin (362310, 4350160) top-left, 0.08 m, 25 tiles; working cell 0.4 m (5x5 mean, as CV-5).
- Fells B: NAIP 2023-05-25 0.3 m (leaf-on, green cast), `raw/naip_fellspoint_2026-12-11/naip_fells_utm18.tif` (EPSG:26918, origin 362309.915, 4349860, 0.30004 m; read as 8-bit RGB with PIL; the
  fourth band is NOT used). Cast limiter: G' = G - 4 (PUBLISHED by BeamNG.Earth as "G over R by 4-5"; a fixed constant, not fitted here) for every NAIP pixel before any feature or colour.
- Rotterdam replicate: PDOK 2025 8 cm RGB `raw/ortho_rotterdam` (RD, origin 92300, 436400), working cell 0.4 m; geometry = BAG pand (status in use / rebuild) and BGT wegdeel
  (rijbaan, voetpad; relative height 0; current, status bestaand), the same selection as CV-5. Transfer WITHOUT refit: no parameter below is changed per place.
- Geometry Fells = OSM (`raw/osm_fellspoint_2026-12-08` + `_north`) converted with `compiler.real.sources_no.LonLatToRegion(6347)` as CV-5 (compiled artefacts are not stored locally;
  OSM footprints are what the compiler builds from, DEDUCED). Building key `way/<id>`; road key `way/<id>`.
- Independent references: lidar `derived/lidar1_2026-12-08/work/crop.npz` via CV-5 `cache_fells.npz` (n_high: returns >= 2.5 m above ground per 2 m cell, ortho frame, overlap x 362320-362840 y 4349560-4349860);
  OSM `surface=*` on ways (footway: concrete 95, paving_stones 45, asphalt 31, sett 15; carriageway asphalt vs concrete 9 primary concrete / 7 primary asphalt etc., counted before this
  PREREG, tags only, no pixels). OSM has NO roof:colour tag in the area (0) and 2 building:colour tags: roof colour has no tag truth (stated, not hidden).

## 2. Sampler (fixed; parameters are ESTIMATES taken from the BeamNG.Earth description and NOT tuned on any data)
Cell features: Y = 0.299R+0.587G+0.114B, gi = G - max(R,B), ch = max(R,G,B) - min(R,G,B); all on the cast-limited cell colour (8-bit sRGB means; no gamma handling).
Cell centres inside a polygon (centre-sample rasterisation). Colour = per-channel median (integer rounding half up) of kept cells. Quantisation q = round(v / 255 / 0.02) in 0..50 (integer steps of 0.02).
- ROOF (per building): polygon = footprint inset 1.0 m (primary), 2.0 m (variant, informational); keep a cell if Y >= 40 (deep shadow), gi < 8 (vegetation); clean area >= 6 m2 (cell count * cell^2) else NO fact.
  Eligible buildings: footprint area >= 25 m2, outside the exclusion zone, inside the raster.
- ROAD (per carriageway way / BGT rijbaan polygon): Fells mask = way line buffered by half width (primary 6, secondary 5, tertiary 4, residential 3.5, unclassified 3.5 m; as CV-4/CV-5) eroded by 1.0 m,
  minus buildings buffered 3 m, minus sidewalk/footway buffers. SIDEWALK (per footway way, `highway=footway|path|cycleway|pedestrian`, any `footway=*` incl. sidewalk): line buffer 0.9 m, minus carriageway
  full buffers, minus buildings buffered 1.0 m. Rotterdam: BGT polygon eroded 1.0 m. Pass 1 keeps a cell if Y >= 30, gi < 8, ch <= 45 (saturated: cars, paint, vegetation). Pass 2 on the pass-1 set: keep cells
  with 0.6 * median(Y) <= Y <= 1.5 * median(Y) (shadow below, markings above). Fact = per-channel median of pass 2. Clean area >= 6 m2 else NO fact. Eligible roads: length >= 15 m (carriageway) or >= 10 m (sidewalk).
- Class facts: median over per-feature facts (by highway class for carriageways; by OSM surface tag for sidewalks; by BGT functie for Rotterdam), integer.
- Output: canonical JSON (sorted keys, separators (",",":"), ints only, area_m2 integer) + sha256 pin. Feature key order irrelevant (sorted). Two runs byte-identical.
The sampler contains no learned part and no random state. Any threshold change = amendment with a new run label.

## 3. Bars (a fact type passes only if EVERY bar listed for it passes; each place/source scored separately; metric dE = CIE76 on sRGB->Lab D65, unquantised medians)
Roof facts (Fells A = MD, Rotterdam; Fells B = NAIP informational on RC):
- RC coverage: >= 0.85 of eligible buildings have a fact (NAIP informational: >= 0.70).
- RS split-half: halves = parity of floor(cx/1 m)+floor(cy/1 m) of cell centres (a 1 m checkerboard, same polygon, both halves >= 3 m2 clean); per building dE(half A, half B): median <= 3.0, p90 <= 8.0, AND share with
  quantised triples within 1 step per channel >= 0.85.
- RI identification / shuffle control: AUC = P[dE(A_i, B_i) < dE(A_i, B_j)] over all ordered pairs j != i of buildings with both halves, >= 0.75; AND the median dE(fact_i, fact_j) for a seeded random j != i (seed 8) >= 2.5 x the
  split-half median (sampling at a wrong building must differ; if roofs are so homogeneous that this fails, a per-building fact carries no more than a region constant, and that is the result).
- RT shift: footprint translated by 1 m and by 2 m in each of +x, -x, +y, -y (inset 1 m kept): per building dE to the unshifted fact (all directions pooled): 1 m median <= 3.0, p90 <= 10; 2 m median <= 5.0, p90 <= 15.
- RX cross sensor (Fells only, buildings with facts in A and B): colour of B is mapped by per-channel ratio median(A roofs)/median(B roofs) (normalisation for sensor and date), then dE to A: median <= 8, p90 <= 18;
  AND Spearman rho of luma(A) vs luma(B) >= 0.6. Different dates (2025 leaf-off vs 2023 leaf-on) and sensors are acknowledged: this is a plausibility bar, not agreement.
- RK reference: OSM roof colour tags: not testable (0 tags). Stated.
Road facts (carriageway and sidewalk scored separately):
- PC coverage: carriageways >= 0.80 of eligible ways have a fact; sidewalks >= 0.60 (NAIP informational).
- PS split-half: same parity halves, both >= 3 m2 clean; dE median <= 3.0, p90 <= 8.0; AND Spearman rho across features of luma(half A) vs luma(half B) >= 0.6 (per-feature information beyond class).
- PK contamination (Fells A, lidar-independent): share of KEPT cells lying in 2 m lidar cells with n_high >= 3 is <= 0.03 and <= 0.5 x the same share for the unfiltered mask (second condition untestable and waived if the unfiltered share < 0.06).
- PT shift: centreline/line translated by 1 m in the four axis directions (mask rebuilt, exclusions unshifted): dE to unshifted fact pooled, carriageway median <= 3.0 p90 <= 8; sidewalk median <= 5.0 p90 <= 12.
- PX cross sensor (Fells, features with facts in both): B mapped by per-class median ratio (A/B per channel, over all features of that kind), dE median <= 8, p90 <= 18, Spearman luma >= 0.5.
- PO OSM surface reference (Fells A): footway `surface=concrete` (n >= 20) vs `surface=asphalt` (n >= 20 with facts): AUC (concrete lighter) on luma >= 0.70; owner-observed red brick: ways tagged `paving_stones` or `sett` vs `concrete`:
  AUC on (R - B) >= 0.65 AND at least one sidewalk/footway fact has R - B >= 15 with R > G (existence of reddish pavement). Carriageway asphalt vs concrete (n >= 5 each): informational AUC.
Common (every produced fact document):
- D determinism: two runs byte-identical, sha256 equal.
- F fixtures: synthetic rasters with known roof colour + green patch + shadow strip + saturated blob + marking stripe: sampled colour within 1 integer level of the known colour per channel, contaminants excluded;
  a fact document with values permuted across buildings fails RI (AUC < 0.6): shows the gate detects an invalid document; a polygon with < 6 m2 clean gets NO fact.
- V privacy: no fact whose geometry intersects the 60 m zone; no pixel/array in the document (only integers, <= 12 ints per feature).
- Rotterdam transfer: RC, RS, RI, RT, PC, PS, PT (no lidar, no NAIP, no PO) with the same parameters.
Verdicts: ROOF-FACTS pass = RC,RS,RI,RT on Fells A and on Rotterdam, RX on Fells, D,F,V. ROAD-FACTS pass = PC,PS,PK,PT,PO,PX on Fells A and PC,PS,PT on Rotterdam, D,F,V. Wiring (compiler consumption) is attempted only if a type passes AND the
change does not touch `compiler/real/kerb_osm.py`, `compiler/real/scene_osm.py`, `compiler/adapters/beamng/build.py` (the latter is expected to be needed for a flag; if so only a spec is delivered).

## 4. Non-claims
A pass shows that a deterministic sampler is stable, shift-tolerant, not contaminated and discriminating; it does not show that the colour is the TRUE roof colour (no ground-truth colour exists here) or that
it looks better in BeamNG. Looks are an owner judgement on a before/after render, which is produced only if the wiring is done.
