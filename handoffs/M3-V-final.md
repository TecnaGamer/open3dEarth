# M3-V final hand-back (2026-12-03) | implementer Claude Opus 5.5 | nothing committed/staged
Design: compiler/real/DESIGN_M3V.md. Checkpoints: handoffs/M3-V-{1,2,3}.md. Labels: numbers are LOCAL-MEASURED unless
marked otherwise.

## What was built
- One authority per instance. Each tree, pole or streetlight is a feature with a stable ledger ID. Its geometry is ONLY
  the PHYSICAL collision proxy: an open 8-gon prism plus top cap in int64 ECEF quanta, 24 triangles. Its attributes carry
  semantics, per-property evidence (`evidence` = 'prop=LABEL;...'), the seed, asset_id and the exact anchor (anchor_qx/y/z).
  Foliage is VISUAL-ONLY and is never in collision.
- Derived products, an optional all-or-none group (build.py OPTIONAL_RELEASE_FILES):
  - instances.arrow (o3e.instances v1, product_formats.py), rebuilt from feature records only.
  - assets.glb, a content-addressed asset store: 6 PROCEDURAL low-poly assets, asset_id = sha256 of the canonical record,
    licence PROCEDURAL / no third-party rights.
  - materials.json (o3e.materials v1): 18 engine-independent materials with PBR metal/rough, physics, permeability,
    drainage and friction CLASSES (coefficients null: not sourced), UV0 world-planar / UV1 reserved / tangent policy, and
    a per-feature assignment with its rule and evidence (DEDUCED or DEFAULT).
- Offline derivation compiler/real/assets/canopy.py writes derived/m3v/<region>/vegetation.json plus a sidecar (pinned
  input kind veg_obs).
  - Rotterdam: AHN4 class-1 max-z 0.5 m minus AHN4 DTM.
  - Bergen: Hoydedata DOM minus DTM; tree existence is INFERRED because a DOM has no classes.
- Compile-time adapter compiler/real/assets/instances.py, a scene wrapper switched by params.instances.
  - It places anchors on the shipped level-0 ground.
  - It drops instances on water, buildings, structures or decks (reported).
  - It relocates trunks off carriageways within min(crown r, 3 m).
  - It types poles near carriageways as streetlights (INFERRED).
  - Bergen gets PROCEDURAL streetlights at 30 m (params.instances_procedural_lamps).
- Release check compiler/real/assets/check.py (read-only).
- Tests: compiler/tests/test_m3v.py, 14/14 OK. Fail-first cases:
  - the flat filter off keeps a structure;
  - a cap 20 mm above the ground makes the exact gate report DOUBLE_OWNERSHIP;
  - a tampered anchor, evidence or kind makes the check FAIL;
  - a partial product group makes the manifest problem appear.

## Hooks in shared files (minimal; each re-read before its edit)
- build.py: OPTIONAL_RELEASE_FILES, admissible_product_sets, the commit loop over manifest products, and the verify set.
- pipeline_real.py: m3v_instances wrap, step effects, key "instances", 3 product actions, and the assert.
- scene.py: SceneBuilder.load skips kind veg_obs.
- sources.py: veg_obs kind (pinned).
- terms/registry.json: record nl.ahn4.canopy. Bergen uses the existing no.hoydedata. prefix. Note: that record's caveat
  says "DOM only as comparison attribute, never terrain". Tree heights are not terrain, but the record owner should
  confirm.
- products_real.py: PALETTE / PHYSICS gain bark and metal.
- product_formats.py: the instances section is appended.
Canonical region files are unchanged. The variants are in out/m3v/regions/ (build/tmp/m3v/mkreg.py).

## Results (releases: Rotterdam f485b801..., Bergen 9bb753c9...; out/m3v/<region>/build[2])
| | Rotterdam | Bergen |
|---|---|---|
| detected (vegetation.json) | 1472 trees + 318 pole candidates | 4536 maxima (61 flat structures rejected) |
| emitted | 1214 trees, 82 streetlights (INFERRED from AHN poles), 73 poles (type unknown) | 3070 trees, 107 streetlights (PROCEDURAL) |
| main drops | 117 poles on carriageway, 100 trees on carriageway with no site, 58 trees on water, 52 at bbox edge | 1173 on/near buildings (DOM roofs), 160 near bridges, 82 at bbox edge |
| relocated off carriageway | 78 | 167 |
| tree height vs independent CHM (MAE / RMSE / p95 / max, m) | 0.106 / 0.57 / 0.35 / 17.3 | 0.057 / 0.32 / 0.26 / 5.2 |
| pole / streetlight height error | 0.04 / 0.05 MAE | +7.35 m mean (PROCEDURAL 9 m lamps are not at real objects; expected) |
| canopy cover vs CHM >= 3 m (precision / recall) | 0.97 / 0.37 | 0.80 / 0.17 (reference includes buildings) |
| products MB base -> M3-V | 86.56 -> 95.93 (+9.38) | 52.18 -> 73.44 (+21.26) |
| largest deltas | provenance.json +3.65, features +2.20, visual +1.67, collision +0.84, instances.arrow 0.28 | provenance +8.43, features +5.19, visual +3.90 |
| compile wall (base -> M3-V; machine loaded) | 231.7 -> 218.8 s (noise) | 50.4 -> 68.5 s |
| exact ownership gate | OK | OK |
| M3-V check | PASS | PASS |
Further measurements:
- Derivation time: Rotterdam 41-92 s (PDAL, 3 tiles), Bergen 9 s.
- Determinism:
  - Two fresh Bergen compiles produced the identical release 9bb753c9.
  - Re-deriving Rotterdam vegetation.json gave the identical sha f53e67b8.
- Storage finding: about 6.8 KB per instance in total, of which only about 0.2 KB is the instance table. Per-feature
  provenance (about 2.7 KB per instance) dominates. Shared provenance records by reference would be the next storage
  win (not done).
Measure: tools/m3v/measure.py (python -I, independent: pyarrow / pyproj / rasterio / PDAL writers.gdal, no compiler
import). Reports are in out/m3v/reports/.

## Validator (compiler/validate, not modified)
- No verdict changes vs the base builds in either region; the FAILs that remain were already present in the base.
- Suspected validator issue (HYPOTHESIS): the validator treats instance proxy caps as level-0 floor or closure surfaces.
  Evidence:
  - coverage.ground_holes: holes_below_floor and level0_interior_rings rise by 34 (Rotterdam) and 32 (Bergen) while
    holes and uncovered area stay unchanged;
  - step_edge_closure needs_closure_m rises 21 -> 923 m (Rotterdam) with unclosed unchanged;
  - in Bergen, unclosed rises 9.88 -> 10.52 m, and the new findings are on road, bridge and terrain features, not on
    instance features.
  The validator should know the PHYSICAL instance classes (tree / pole / streetlight) or content_class.

## Regression tests
- test_product_formats, test_crash, test_compile, test_m3v: OK (40 tests).
- On the live repo, test_real and test_bergen determinism FAILED. Release digests differed between two compiles about
  10 minutes apart while other agents were editing compiler/real (the code digest is in the manifest).
- Re-run on the frozen snapshot (build/tmp/m3v/tree, M3-V code included): test_real + the Bergen determinism test,
  12/12 OK (518 s). So those failures were caused by concurrent edits, not by M3-V.

## Renders / screens
- out/m3v/render/{bergen,rotterdam}/ has aerial, street, furniture and collision views (tools/m3v/compose.py makes a
  render-only composite with glTF node instancing; tools/m3v/pick_views.py picks the views).
- docs/screens/m3v/: bergen_trees_aerial.jpg, rotterdam_trees_street.jpg, rotterdam_collision_proxies.jpg,
  rotterdam_trees_aerial.jpg (all <= 150 KB).

## Residuals / caveats
1. There is no truth on disk for detection precision or recall: no BGT vegetatieobject or paal, no OSM tree or lamp
   nodes. Thresholds are ESTIMATEs. Bergen trees likely include unmapped structures. Download request with size
   estimates (coordinator decides):
   - BGT vegetatieobject + paal + straatmeubilair for the Rotterdam bbox (< 10 MB ESTIMATE);
   - OSM nodes natural=tree / highway=street_lamp / amenity=bench for both bboxes (< 2 MB ESTIMATE).
2. AHN tile 37HN1_04 is missing, so the Rotterdam NE corner (300 x 150 m) has no canopy data. The AHN4 DTM 0.5 m is
   only 28 % valid; the CHM uses a bounded 10 m void fill.
3. Benches and signs: the contract classes exist, but nothing is emitted (no source). There is no species or seasonal
   data (unknown, by design).
4. Trees with a treetop over water (Rotterdam 58) are dropped rather than relocated. Rotterdam has 117 pole candidates
   on carriageways (likely tram / catenary poles or traffic lights); these are dropped.
5. visual.glb also draws the proxy prisms (bark or metal), because validate requires glb topology == feature topology.
   The instanced trunk overlaps them.
6. No third-party CC0 assets are on disk and none were downloaded; the assets are PROCEDURAL placeholders.
7. research/BNE_REUSE.md: M3-V section appended with Edit.
