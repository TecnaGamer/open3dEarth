# M3-V2 final hand-back (2026-12-04) | implementer Claude Opus 5.5 | nothing committed or staged by me (code is in WIP 261d930)
Design: compiler/real/DESIGN_M3V2.md. Checkpoints: handoffs/M3-V2-{1,2,3}.md.
Numbers are LOCAL-MEASURED unless marked otherwise. All compiles used the frozen snapshot
open3dearth-data/build/tmp/m3v2/tree (taken when the chain started). Validation used the same snapshot, both for the
M3-V2 builds and for the re-validated M3-V baselines.

## Downloads (approved envelope; each in its own empty dir; sidecars hold URL, time, sha256 and licence)
- (a) BGT, PDOK OGC, 3.4 MB, CC0. Files in raw/bgt-m3v2/rotterdam_slice1/: vegetatieobject_{punt,vlak,lijn}, paal,
  straatmeubilair, bord, mast.
  - The service also returns superseded versions. Only current records are used (eind_registratie null, status bestaand).
- (b) OSM nodes, Overpass, 0.49 MB, ODbL, local-only. Files: raw/osm-m3v2/{rotterdam,bergen}_slice1/furniture_nodes.json.
  - (a) + (b) total 3.78 MB.
  - Script: tools/acquire/acquire_m3v2.py. Log: logs/acquire_m3v2_*.json.
- (c) AHN4 GeoTiles 37HN1_04. HEAD reported 336,647,829 bytes (under 400 MB), so it was downloaded.
  - Location: cache/m3v2/dl-ahn4t-37HN1_04/ (sha256 2424408...).
  - The Rotterdam NE gap is closed: no_tile_core_cells 0.
- (d) Hoydedata DOM licence. Primary source: Geonorge record "Hoyde DOM1", uuid 35e66707-942c-4aa2-9945-d769c2aeba35.
  - It states CC BY 4.0, "Apne data", no use limitation, intended use "visualisering og analyse av overflatemodell".
    PUBLISHED.
  - So the Bergen canopy heights are licensed.
  - "Never terrain" is a project data-quality rule from DATA-3 (DOM/DTM mosaic mismatch), not a licence term.
  - compiler/terms/registry.json no.hoydedata: caveat corrected and evidence added. Version kept at 1 because
    references are terms_id@version and the licence is unchanged.
  - Mapping the WCS coverage to the DOM1 record is DEDUCED.

## Mechanism (DESIGN_M3V2.md)
- New pinned input kind `furn_obs` (raw BGT/OSM files). Loaders and the deterministic greedy matcher are in
  compiler/real/assets/furniture.py.
- Merging happens in compiler/real/assets/instances.py.
- Identity: one feature per object. Canonical key precedence is BGT lokaal_id > OSM node > AHN key.
  - Supporting keys go in the `sources` attribute. Contributing terms go in the provenance, so OSM-touched features
    carry org.osm@1 (separable).
  - Feature IDs come from the ledger, so they do not depend on the source key or the position.
- Height precedence:
  1. AHN/DOM detection;
  2. OSM height tag;
  3. vegetation_obs v2 `chm_grid` (canopy@2: 1 m MAX CHM from AHN/DOM only);
  4. tree with CHM < 1.5 m: clamped to 1.5 m, INFERRED;
  5. otherwise a PROCEDURAL default.
- PHYSICAL proxies exist only for trunks, poles and lamps. Benches and signs are VISUAL-ONLY 2-vertex line features
  (LINE_CLASSES += bench, sign).
- New root invariant: exclusive ownership BETWEEN instances. A clear gap of at least 100 mm is enforced at emit time;
  registry objects come first.
  - The first Rotterdam compile failed the exact gate with 17 DOUBLE_OWNERSHIP pairs: BGT wegwijzer signs on lamp posts,
    and trees overlapping lamps.
  - The rule is now in place, and the gate passes.

## Results (out/m3v2/<r>/build)
Releases: Rotterdam 13d317f6..., Bergen 115a83c2....
| | Rotterdam | Bergen |
|---|---|---|
| exact ownership gate / M3-V check | OK / PASS | OK / PASS |
| instances (M3-V) | 1444 trees (1214), 624 streetlights (82), 85 poles (73), 98 benches (0), 30 signs (0) | 3277 trees (3070), 82 lamps (107), 3 poles, 56 benches |
| trees: existence OBSERVED (registry) / detection-only | 805 / 639 | 296 / 2981 (DOM, existence INFERRED) |
| tree height evidence | 1371 OBSERVED, 73 INFERRED (clamped), 0 PROCEDURAL | 3189 OBSERVED, 88 INFERRED |
| species_class OBSERVED (OSM tags) | 84 | 15 |
| streetlights: height OBSERVED / PROCEDURAL | 457 / 167 (no CHM >= 3 m at the post) | 1 / 81 (77 are the PROCEDURAL spacing rule) |
| detection recall vs registry (3 m trees, 2 m poles; independent read) | trees 0.71 (BGT 0.74, OSM-only 0.52); poles 0.226 | trees 0.338 |
| detection precision, LOWER BOUND (registries are incomplete) | trees 0.40, poles 0.52 | trees 0.023 |
| tree height vs independent CHM (MAE / RMSE / p95, m) | 0.224 / 0.77 / 1.21 | 0.13 / 0.68 / 0.87 |
| streetlight INFERRED height MAE | 0.63 m | n=1 |
| features carrying ODbL terms | 933 | 360 |
| products MB: base -> M3-V -> M3-V2 | 86.56 -> 95.67 -> 103.05 | 52.18 -> 73.44 -> 75.24 |
| compile wall s (M3-V -> M3-V2; machine shared) | 218.8 -> 247.8 | 68.5 -> 74.7 |
Further measurements:
- Rotterdam size growth comes mainly from provenance.json +3.6 MB, features +1.6 MB, visual +1.1 MB and
  collision +0.5 MB. Multi-source provenance per feature is the cost.
- Not-modelled counts are reported in the manifest under scene.report.instances.furniture:
  - BGT lichtpunt 262 (facade/catenary lights), portaal 3, bollards 107.
  - OSM road-node signals 43.
- Proxy conflicts dropped:
  - Rotterdam: 19 detection-only trees next to lamps (likely lamps detected as trees) and 2 poles.
  - Bergen: none.
- Determinism (frozen snapshot):
  - Bergen build and build2 gave the identical release 115a83c2.
  - Re-deriving Rotterdam vegetation gave the identical sha 9e750a90.
- Measurement tool: tools/m3v2/measure.py (python -I, no compiler import, own parser and matcher). Reports are in
  out/m3v2/reports/{rotterdam,bergen}_measure.json and *_build_check.json.

## Validator (compiler/validate not edited; owned by M3-T3). FOR THE COORDINATOR (suspected validator issues)
Diffs: out/m3v2/reports/{rotterdam,bergen}_validate_diff.txt. No verdict flips except those listed below.
1. continuity.centreline_profile treats EVERY zero-triangle feature as a centreline (`scene.lines`), whatever its class.
   - Bergen: NOT_CHECKED -> FAIL, centrelines=56 (all of them bench lines).
   - Rotterdam: centrelines 247 -> 375 (+98 benches, +30 signs). Failing lines are unchanged (38).
   - Fix belongs in validate: select centrelines by class (policy LINE_CLASSES road_centerline), not by zero triangles.
2. Instance proxy caps are counted as floor / step surfaces.
   - Rotterdam: step_edge_closure needs_closure_m 923 -> 1341 m, with unclosed unchanged.
   - Bergen: needs_closure_m 2142 -> 2223 m; ground_holes below_floor +4 and level0 rings +4.
   - The validator should know the PHYSICAL instance classes or content_class.
3. Real residual (not a validator issue): Bergen tunnel_mouth_closure PASS -> FAIL, 0.09 m. One OSM tree
   (node/3975810599) has its proxy at a tunnel mouth. A tunnel-mouth clearance rule for instances is not implemented.

## Tests
- compiler/tests/test_m3v2.py, 9 tests, fail-first fixtures:
  - superseded or duplicate BGT versions; unparseable OSM tags;
  - matcher order independence and nearest-pair conflict; CHM-grid no-data;
  - dropped OSM terms -> licence mismatch; PROCEDURAL default labelled INFERRED -> rejected;
  - bench with triangles, PHYSICAL bench or sign, wrong bench kind -> check FAIL.
- test_m3v fixture updated to the v2 contract (leaf_type, explicit content_class).
- 49/49 OK with test_product_formats, test_crash and test_compile (live repo, 2026-12-04).

## Renders / screens
- out/m3v2/render/{rotterdam,bergen}/: 7 views each plus a contact sheet. Views 01-05 match M3-V; 06/07 show the
  registry-furniture cell.
  - Tooling: tools/m3v/compose.py, tools/m3v2/views.py, tools/visual/render_baseline.py.
- docs/screens/m3v2/ (all 400 KB or less):
  - rotterdam_trees_aerial.jpg
  - rotterdam_registry_furniture_aerial.jpg
  - rotterdam_registry_furniture_street.jpg
  - bergen_osm_bench_street.jpg

## Residuals / caveats
1. Identity: the ledger binds one alias per feature without operator decisions. If an object's canonical key changes
   (for example, an AHN-only tree later gets a BGT record), it gets a new ID unless a MOVE_ALIAS decision is recorded.
   The m3v2 workspaces are fresh.
2. Rotterdam has 167 registry lamps with a PROCEDURAL 8 m height: the CHM shows nothing >= 3 m at the post (185
   below the minimum, 53 no data). AHN DTM voids (47 % valid after fill) and class-1 coverage limit pole recall (0.23).
3. Bergen: OSM maps only 293 trees in the bbox, and DOM recall of them is 0.34 (median offset 1.67 m; dense crowns
   merge). The DOM includes buildings, so CHM sampling near facades can read roofs (trees within the 0.3 m building
   clearance are already dropped).
4. Signs and benches have no collision: sign posts that are not on a lamp lose collision. Benches use the metal line
   material in visual.glb. Assets are PROCEDURAL placeholders.
5. ODbL: 933 Rotterdam and 360 Bergen features carry org.osm terms, so publishing needs the open ODbL decision.
   Removing the furn_osm input removes them.
6. Height of benches and signs vs the CHM is not meaningful: line at the ground, reference picks neighbours.
   Reported for completeness only.

## Files
New:
- tools/acquire/acquire_m3v2.py
- compiler/real/assets/furniture.py
- compiler/real/DESIGN_M3V2.md
- compiler/tests/test_m3v2.py
- tools/m3v2/measure.py
- tools/m3v2/views.py
- docs/screens/m3v2/*.jpg (4)
- handoffs/M3-V2-{1,2,3,final}.md

Changed:
- compiler/real/assets/{instances,canopy,library,check}.py
- compiler/real/materials.py
- compiler/tests/test_m3v.py

Shared hooks:
- compiler/real/sources.py (furn_obs)
- compiler/real/scene.py (furn_obs skip, LINE_CLASSES)
- compiler/real/scene_no.py (LINE_CLASSES)
- compiler/terms/registry.json (no.hoydedata caveat/evidence)
- research/BNE_REUSE.md (appended)

Data:
- raw/{bgt-m3v2,osm-m3v2,m3v2-probe}/
- cache/m3v2/
- derived/m3v2/
- out/m3v2/
- build/tmp/m3v2/
