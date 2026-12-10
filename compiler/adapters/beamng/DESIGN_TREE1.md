# DESIGN_TREE1: credible lidar street trees (opt-in `--tree-policy admit-credible`)

TREE-1, 2026-12-10. Adds to DESIGN.md section 13 (trees) and DESIGN_FELLS1.md invariant 5 (left-out trees); nothing
there is replaced. Labels as in AGENTS.md. Sections 1-4 are the pre-registration: their sha256 is recorded in
handoffs/TREE-1-1.md BEFORE any credibility number by attribute, any build or any render, and re-verified at the end.
Results go in section 5 only.

## 1. Audit: why Fells builds have no trees

### 1.1 How a tree object is produced (DEDUCED from code, LOCAL-MEASURED counts)
1. Detection (PLACE-2, `canopy@2+place2-derive@1`, <data>/derived/fellspoint_2026-12-08/place3/vegetation.json):
   CHM = lidar class-1 max z on a 1 m grid minus the USGS 1 m DEM; local maxima >= 3 m (`min_tree_mm`), crown grown to
   40 % of the peak with a 2 m floor, flat roofs rejected by roughness. The flight is leaf-off (December 2024) and
   there is no building class in the point cloud, so a "tree" is any isolated tall non-flat bump: real crowns, but
   also roof parts, chimneys, masts, box trucks, awnings. 3,214 candidates in the region (LOCAL-MEASURED).
   Per candidate: position (peak cell), height, crown diameter/area, roughness, centroid. No confidence field.
2. Compile (compiler/real/assets/instances.py, m3v-instances@2): a candidate over a building/structure footprint, too
   close to one (`CLEAR_MM` 0.3 m trunk clearance), at the region edge or not relocatable off a carriageway is not
   released; a treetop over a carriageway or near a kerb is relocated to a nearby legal trunk site (`relocated_mm`).
   787 released tree features (LOCAL-MEASURED, release 342b8ba8..., frame sha256:35a8f2ce...), every one
   `existence=INFERRED`, `height=OBSERVED`, `crown_diameter=OBSERVED`, `trunk_diameter=INFERRED` (allometric).
   Anchor z = the shipped level-0 ground surface at the trunk (step `instance-ground`).
3. Geometry: ONE feature per tree whose geometry is its PHYSICAL trunk proxy (open 6/8-sided prism + top cap, in
   collision.o3col, `collision: feature-proxy`); the visual is an instance of a released asset (`tree_broadleaf_*`:
   6-sided trunk prism 18 triangles + 1x subdivided icosphere crown 80 triangles, one `o3e.mat.foliage` material).
   Optional `--trees` (DEMO-7, trees.py) replaces the visual with a procedural trunk/branches/leaf-card tree; collision
   is never touched by any visual path (invariant I1).
4. Drop (FELLS-1, tree_evidence.py): ONE id set; a left-out tree loses its instance, its procedural tree and its
   trunk-proxy collision triangles. `--drop-trees all` drops everything; `unconfirmed` keeps the ids named in an
   `o3e-tree-evidence@1` file (OSM natural=tree node within 3 m, tools/beamng/place_evidence.py trees).

### 1.2 The credibility measurement behind "not credible enough"
- FELLS-1 (526 released): 26 OSM-confirmed; 8/26 (0.31) vs 166/526 (0.32) within 3 m of a city street-tree record.
- FELLS-6 (787 released, this release): 8/26 (0.31) vs 167/787 (0.21). LIDAR-1 street zone: 0.40-0.45 precision.
- Decision then: `--drop-trees all` (787 out, 18,888 trunk-proxy collision triangles removed).
- Weaknesses of that measurement (DEDUCED from the layer's field values; aggregate counts only, no record copied):
  (a) the truth used all 551 city records, but 115 have SPACE_TYPE "Potential Well/Pit" (an empty planting site)
      and 166 have TREE_HT 0: a candidate near an empty pit was scored correct, a candidate far from any record was
      scored wrong even where the inventory does not look (LOC_TYPE is "Street" for all 551: yard, park and plaza
      trees are absent from the truth by construction);
  (b) no coverage scope: candidates in back yards, on piers and outside the inventory's neighbourhood boundary were
      scored as false positives;
  (c) one global number; no attribute was examined, so "no subset is credible" was never tested.
  So the old numbers are a LOWER bound on precision for street trees, not a measurement of it.

### 1.3 Evidence ladder (strongest last)
L0 lidar candidate (existence INFERRED) -> L1 lidar candidate passing a frozen attribute rule measured on held-out
truth (existence INFERRED, credibility LOCAL-MEASURED) -> L2 OSM natural=tree node within 3 m (existence OBSERVED by a
mapper, ODbL) -> L3 city inventory record (owner-only terms: evaluation truth ONLY, never a build input, never copied).

## 2. Measurement protocol (pre-registered; the city layer is read offline only)
Script: <data>/build/tmp/tree1/measure_tree1.py (outside the repo: it reads the owner-only layer). Output numbers are
aggregate counts only; no record, coordinate or attribute of the city layer is written anywhere.
- M1 Truth T: city records with SPACE_TYPE != "Potential Well/Pit" and not (TREE_HT == 0 and DBH in (0, null)) and
  COMMON/SPP not containing "vacant" or "stump" (case-insensitive). Counts of excluded records reported.
- M2 Scope E (evaluation only): candidates whose lidar position lies inside the convex hull of ALL city records
  buffered by 10 m. Candidates outside E are "unscored" (counted, never called correct). Inside E, additionally
  reported for the street zone Z (<= 15 m from a released road centreline) and outside Z (yards; the street-only
  truth cannot confirm these, so they are reported but they are not admissible by any rule, see R0).
- M3 Match: a candidate is correct when a T record lies within 3.0 m (horizontal; same as FELLS-1/-6). Recall:
  greedy one-to-one matching (closest pairs first, <= 3.0 m) of admitted candidates to T records inside E and Z,
  divided by the T records inside E and Z.
- M4 Split: 100 m checkerboard in the region CRS: development = (floor(x/100) + floor(y/100)) even, held-out = odd.
  The rule is chosen on development candidates ONLY, written to a frozen rule file whose sha256 is recorded in a
  checkpoint BEFORE the held-out numbers are computed; the held-out run reads only that file. No re-fit after it.
- M5 Rule family (fixed in advance; the search is a grid over these thresholds only, conjunctions):
  R0 (always): street zone Z (<= 15 m from a released road centreline), not relocated by more than 3 m.
  Thresholds on: height (m), crown diameter (m), roughness (m), distance to the nearest released building footprint
  (m), row support (number of other released candidates 4-15 m away whose bearing is within 20 deg of the local
  centreline direction), OSM confirmation (OSM natural=tree node within 3 m, as a separate class / boost).
  Confidence classes reported: A = OSM-confirmed; B = row support >= 1 in Z; C = other Z; D = outside Z.
  Precision, recall and counts are also reported by height band (3-6, 6-10, 10-15, > 15 m) and nearest-neighbour
  spacing band (< 4, 4-8, 8-15, > 15 m) for the development half.
  Choice rule on development data: among conjunctions with dev precision >= 0.90 and >= 25 dev candidates admitted,
  take the one with the most dev matches; ties -> fewer conditions, then higher thresholds. If none: no rule.
- M6 Verdict: a rule EXISTS when, on the held-out half, admitted candidates >= 15 and precision >= 0.85 (the Wilson
  95 % lower bound is reported, not a bar). Otherwise the verdict is INSUFFICIENT EVIDENCE for lidar-only admission
  and the build admits only the fallback class (section 3.2), whose precision is reported with the same M1-M3 on all
  of E (it is not fitted, so it has no split).

## 3. Mechanism

### 3.1 One authority
New module compiler/adapters/beamng/tree_policy.py owns the admission decision. It returns the SAME structure as
tree_evidence.dropped_trees ({"ids": left-out ids, "report"}), so the existing FELLS-1 id set keeps being the one
mechanism that removes instance, procedural tree and trunk collision. `--tree-policy` and `--drop-trees` are mutually
exclusive (refused together). Inputs at build time: the release only (tree feature attributes, released building
footprints, released road centrelines and carriageway surfaces) plus, optionally, an `o3e-tree-evidence@1` file for
the OSM boost (same fail-closed loader as FELLS-1). No city record is read at build time; the module has no path,
option or constant derived from a city record other than the frozen thresholds of section 2.
Admitted trees are drawn by tree_policy (section 3.3) unless `--trees` already drew them; nothing else changes.

### 3.2 Admission rule
Branch A (M6 rule exists): admit = R0 and the frozen rule (thresholds from the rule file, copied as constants).
Branch B (insufficient evidence): admit = R0 and OSM-confirmed (L2) only; lidar supplies height and crown.
Either branch also refuses (fail-safe, independent of credibility): a trunk inside or within 0.3 m of a released
building footprint; a trunk on a released carriageway surface (road/asphalt classes) or within 1.0 m of the driven
route lane polygon; a candidate below the admitted class. These are tested with deliberately invalid fixtures.

### 3.3 Appearance (PROCEDURAL; no species claim)
Generic deciduous leaf-on crown regardless of the leaf-off flight: trunk = released anchor, 6-sided tapered prism to
45 % of height; crown = 3 overlapping 1x-subdivided icospheres (80 triangles each) sized from the released height and
crown diameter, offsets from sha256(feature_id). Crown colour from a 4-entry table of summer greens chosen by
sha256(feature_id); trunk uses the existing bark material. Visual only; collision stays the released trunk proxy.

## 4. Pre-registered bars (Fells build o3e_fellspoint_18 = GEN-4 flags + `--tree-policy admit-credible`)
- P1 credibility: the admitted set's precision against T (M1-M3, scope E) >= 0.85 per admitted class (held-out half
  for branch A; all of E for branch B), with >= 15 scored admitted trees per class. Reported with Wilson bounds.
- P2 recall vs `--drop-trees all` (recall 0): reported, no bar. P3 counts admitted / dropped reported.
- P4 triangles: per admitted tree <= 300 visual triangles; whole-level visual triangle growth <= +5 % against the same
  build without the flag (GEN-4 o3e_fellspoint_13 level: 2,208,156 -> bound 2,318,564) and <= 300 x admitted.
- P5 collision: per admitted tree exactly its released trunk proxy (collision triangles = released proxy count);
  `run.py check --obstruction` exit 0 and pass, honestly (no route or lane change); 0 admitted trunks on a released
  carriageway surface or within 1.0 m of the route lane.
- P6 ground: every admitted anchor within 0.10 m of the delivered ground collision under the trunk (ray down,
  tree proxies excluded); worst value reported.
- P7 determinism: two builds of o3e_fellspoint_18 byte-identical (`diff -rq` empty).
- P8 identity: without the new flag the Fells build (GEN-4 flags) and Rotterdam demo35 are byte-identical between
  HEAD and HEAD + TREE-1 files (`diff -rq` empty), built from snapshots so parallel tasks' edits are excluded.
- P9 tests: compiler/tests/test_tree1.py fails first on HEAD (no module / no flag) and passes after; includes invalid
  fixtures: candidate inside a building, on the carriageway, below the admitted class (all refused), and mutual
  exclusion with --drop-trees.
- One build-look-fix round only. A fix may not change any section-2 threshold or the admission rule.

## 5. Results
Pre-registration (sections 1-4) sha256 054b3802910273af991eff35e55f6e6a1bdabf8c40cf5bd03f7a6ed64421e245, recorded in
handoffs/TREE-1-1.md before any per-attribute number, build or render. All numbers LOCAL-MEASURED unless labelled.

### 5.1 Credibility of the 787 released candidates (offline truth, never a build input)
- Truth T: 346 live records of 551 (115 empty pits, 90 vacant/stump records excluded); all inside scope E.
  Released: 488 in E (299 unscored: outside the inventory hull), 380 in E and the street zone Z.
- Development half: E 0.276 (69/250); E and Z 0.342 (69/202); yards (E, not Z) 0.00 (0/48).
  Classes (dev, E and Z): A OSM-confirmed 0.50 (5/10); B row support 0.35 (45/127); C other 0.29 (19/65).
  Height 3-6 m 0.18, 6-10 m 0.39, 10-15 m 0.41, > 15 m 0.07; crown < 4 m 0.25 ... >= 8 m 0.42; building distance
  2-4 m 0.51, >= 4 m 0.23; nearest-neighbour spacing 8-15 m 0.41, < 8 m 0.26. Centreline distance 5-8 m (the sidewalk
  band) 0.53 (reported band, not in the search family).
- Grid search (M5 family, 960 conjunctions; roughness is not a released attribute and was not searched): no
  conjunction reaches 0.90 with >= 25 admitted on the development half; best (diagnostic only) 0.56 (14/25).
  => no rule; RULE = None; the held-out half was not needed (nothing to test). **Verdict: INSUFFICIENT EVIDENCE for
  lidar-only admission.** Branch B built.
- Why (DEDUCED from diagnostics): only 161 of 346 live street trees have ANY of the 3,214 lidar candidates within
  3 m (median 3.26 m; released 146/346): the leaf-off canopy peaks miss or displace street-tree crowns, and roof parts,
  masts and vehicles pass the same tests. The OSM nodes themselves agree with the inventory for 12 of 24.

### 5.2 Bars (round 1 = before the one fix round; final = after it)
- P1 MISSED: admitted (branch B, class osm) 7/18 = 0.389 against T in E, Wilson [0.20, 0.61]; bar 0.85, n >= 15 met.
- P2: one-to-one recall 7/346 = 0.020 (`--drop-trees all`: 0).
- P3: 787 released -> 18 kept (class osm), 769 left out (767 below the admitted class, 2 OSM-confirmed refused on the
  carriageway). 18,456 trunk-proxy collision triangles removed.
- P4 MET: 252 visual triangles per tree (cap 300); level +4,536 visual triangles (+0.205 %) against GEN-4's level 13
  build with the same flags (2,208,156); bound +5 % and 300 x 18 = 5,400.
- P5: collision growth +432 = 18 x 24 released proxy triangles (exact); in-build `check` with obstruction: pass, 0 hits
  of 6,488 candidates, 0 gaps, 0 steps; refusals put every kept trunk >= 2.1 m from the lane path and off released
  road surfaces. Standalone `run.py check --obstruction`: see 5.3.
- P6 MET (weak test): every kept anchor is 0.000 m from the delivered ground under it (released collision minus tree
  proxies). The anchor z was set from that ground by the compiler, so this confirms no drift, not ground accuracy.
- P7, P8: see 5.3. P9 MET: test_tree1 8 tests OK; fail-first on HEAD: module import error.

### 5.3 Final build, fix round, identity
- Round 1 (before the fix): zip sha256 32d81018...6e6f, compile 344.8 s wall; renders <data>/build/tmp/tree1/r1.
  Look: the Broadway median reads as two tree rows; crowns pastel, smooth balls; the Thames St rowhouse view has no
  tree (none admitted there); Broadway north shows 2.
- The ONE fix round (owner pause lifted 2026-12-10 12:30, owner decision: keep the 18 OSM-confirmed trees, no weaker
  lidar rule, no city input): darker greens table, per-vertex lobe jitter 0.85-1.12, report text "development bar".
  No admission or threshold change: the admitted 18 ids are identical before and after.
- Final level: <data>/out/tree1/o3e_fellspoint_18.zip sha256
  4294dcc3c4fd791e1c4270130758adcbc29d804e30f8e776b8d28e9847ddb20b; compile 244.3 s wall, 242.6 s CPU. Renders r2:
  crowns darker and ragged, still low-poly blobs.
- P4/P5/P6 re-measured against the exact same build without the flag (`--drop-trees all`): visual +4,536 (+0.205 %),
  collision +432 = 18 x 24 proxies, ground 0.000 m. P1 0.389 (7/18) unchanged: MISSED.
- P5 standalone `run.py check --obstruction`: exit 0, pass (the obstruction result gates `pass`; 0 gaps, 0 steps on
  3 wheel lines). `check --zip` exit 0.
- P7 MET: a second build of o3e_fellspoint_18 `diff -rq` empty. P8 MET: Fells (GEN-4 flags + `--drop-trees all`) and
  Rotterdam demo35 built from HEAD e342d92 and HEAD + TREE-1 snapshots: `diff -rq` empty for both.
