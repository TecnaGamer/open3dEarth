# INT-1 final: integrated build + screenshots (integration/measurement engineer, Sonnet 5.5, 2026-12-04)
Nothing committed. All numbers LOCAL-MEASURED unless marked DEDUCED. Subject: git HEAD 7c4350ddd52032de9fc8d78b2ce0a5330b505f5d (frozen copy out/int1/frozen, working tree/PERF-2 edits excluded).
Code digest of ALL three releases (manifest "code"): sha256:18fd7a4c11ce1971fba1c079051ac8dd6578cf7f3ce038995b1b18fc23855a91.

## Builds (out/int1/{rot_int,ber_int,rot_kerbs}; 2 threads, nice 19, flock; stack as PERF-1)
No committed region file enables everything, so I derived configs (out/int1/regions/, NOT committed): `<r>_slice1_integrated.json` = `<r>_slice1_tin.json` (TIN eps 100 mm, walkable_class, deck_clamp_ref cell, kerbs off) + `refline_*` params of `<r>_slice1_refline.json` + M3-V2 inputs/params from out/m3v2/regions/<r>_slice1.json (veg_obs, furn_obs, instances, instances_furniture; Bergen lamps procedural) + `building_detail` (Rotterdam `lod22` = M3-B3 roof parts, buildings-detail@3; Bergen `osm_roof_shape`, @2). Kerb build: `compiler/real/regions/rotterdam_slice1_tin_kerbs.json` unchanged (kerbs=dtm; it has NO refline/instances/roof detail).
| build | commit digest | release digest | compile wall / CPU | peak RSS | release size | validate |
|---|---|---|---|---|---|---|
| Rotterdam integrated | 76b48ad666819bd2... | 500fce039b9456923be600fabd0d3a70adb96decb3f7d0fec291184baeae51f6 | wall 4727 s INVALID (SIGSTOPped twice by coordinator's pauses, 20:00-20:58 and 21:03-21:1x, plus load 5-23); CPU 939 s is the usable figure (not re-timed) | 2.72 GB | 119.6 MB (build dir 370 MB) | overall_state FAIL, exit 1 |
| Bergen integrated | 79af598473e2acbd... | 13a7374dd32441818aed9ea66a892629fb918714ea4eae4384e1a5df187b2d08 | 137 s / 116 s CPU (load 6-8) | 1.76 GB | 79.4 MB (240 MB) | FAIL, exit 1 |
| Rotterdam kerbs (EXPERIMENTAL) | b7c1ab90921aa7d1... | 5e72243155b86fb53b1c27114ac965d9ecaf1163ca9bd4400cab56104f3091b8 | 412 s / 368 s CPU (load 9-17, noisy) | 2.96 GB | 90.0 MB (291 MB) | FAIL, exit 1 |
All three compiles: status OK (exact ownership gate passed). Validate (REV-1/REV-2 semantics): the failures are genuine check FAILs (rc 1, not integrity rc 4). Previous releases: m3t3 Rotterdam fd4a2159b4ae... (79.5 MB, 346 s PERF-1), Bergen c689edb5865c... (55.0 MB, 94.5 s PERF-1 tin).
Validator comparison against the PERF-1 tin releases (same validator, HEAD code; Rot 40de75eb, Ber 06776fe2): failing subchecks Rotterdam 20 vs 20, Bergen 23 vs 23, finding counts identical or within +-3 (e.g. Rot ground_holes 500 -> 499, drivable_slope 142 = 142; Ber void_edges 3 -> 5, ground_holes 1106 -> 1109). DEDUCED: roofs/instances added no new validator failure class; none of the old failures were fixed either. Kerbs build vs integrated: 21 vs 20 failing subchecks (+landing_crosscheck 16); drivable_slope 142 -> 49, road_road_steps 4 -> 1, but ground_holes 499 -> 525, centreline_profile 54 -> 65, step_edge_closure 11 -> 14, void_edges 1 -> 2, manifold_edges 2 -> 3, buildings_ground 4 -> 5 (kerb opt-in regressions; the kerb config differs from the integrated one in more than kerbs, so the comparison is indicative).

## Measured change vs previous baseline releases (collision-product triangles, features)
| | Rot m3t3 | Rot integrated | Ber m3t3 | Ber integrated |
|---|---|---|---|---|
| triangles total | 878,607 | 1,367,207 | 686,885 | 767,264 |
| building tri | 94,302 | 531,230 | 99,191 | 99,259 |
| tree / streetlight / pole tri | 0 | 34,656 / 14,928 / 2,088 | 0 | 78,672 / 1,416 / 72 |
| features (trees, lights, poles, benches, signs) | 0 | 1444, 622, 87, 98, 30 | 0 | 3278, 59, 3, 56, 0 |
| terrain / road / footway tri | 131,795 / 149,298 / 280,399 | unchanged | 362,756 / 133,303 / 26,982 | 362,533 / 134,100 / 26,559 |
| deck_surface, bridge_structure tri | 2,744, 31,820 | unchanged | - , 23,307 | 23,325 (+6 tri abutment) |
| release / build size | 79.5 / 253 MB | 119.6 / 370 MB | 55.0 / 175 MB | 79.4 / 241 MB |
Rotterdam buildings: 354; 346 with detail (buildings-detail@3); 314 got roof parts (lod22, 85 blocks), 32 flat, 26 of the 346 demoted to flat (near-vertical roof tri 11, needle tri 12, steep same-facing 3) = roofs demoted fail-closed. Bergen: only 8 of 585 buildings detailed (6 OSM roof:shape templates). Kerb build: 241 kerb features, 104,778 kerb tri, 7,878 m total kerb length (5,310 m with observed height support; 39 groups observed, 49 groups, 10 flush), median observed kerb height 108 mm, 84 components.
Trees (Rotterdam 1444 features, Bergen 3278) and poles are visible in the renders only as PHYSICAL trunk/pole proxies (brown cylinders; crowns are in assets.glb which the baseline renderer does not load, DEDUCED from the images; the browser viewers show the same visual.glb).

## Reference-line decks (REF-2) in the integrated compile: effectively NOT integrated
Rotterdam: the Erasmus group was REJECTED (CONTACT_OVER_LEVEL0_PRISM against a BGT pand, 1.3 m2) and site dcd5 skipped ("NWB wegvak or deck fit group missing") -> 0 groups; bridge/deck triangle counts equal the m3t3 release, i.e. decks unchanged. Bergen: 1 group accepted (bru703759791, 180 m, max conform edit 5.1 m, 22 edits > 0.5 m), 10 rejected (FREE_END_AT_FOREIGN_STRUCTURE). So claims of improved bridge decks are NOT supported by these builds.

## Screenshots (docs/screens/int1/*.jpg, 17 files, each < 400 KB; originals 1600x1000 PNG in out/int1/render/)
Label burnt into every image = region | commit digest | release | date | view. Rotterdam integrated (release 500fce039b..., commit 76b48ad666..., code 18fd7a4c...): rot_01_top, rot_02_oblique_SW, rot_04_street_A, rot_07_bridge_deck_walk, rot_09_bridge_closeup_NW_end (baseline camera set, tools/visual/views/rotterdam_slice1.json), rot_g01_street_trees, rot_g02_street_furniture, rot_g05_bridge_underside (from water level), rot_g06_roof_facade_closeup, rot_g07_tower_roofs (tools/visual/views/rotterdam_slice1_ground.json). Rotterdam kerbs (5e72243155..., commit b7c1ab9092...): rotkerbs_g03_kerb_footway_closeup (magenta = kerb class, uncoloured material). Bergen integrated (13a7374dd3..., commit 79af598473..., code 18fd7a4c...): ber_01_top, ber_02_oblique_SE, ber_07_bridge_deck_walk (baseline cameras), ber_g02_terrain_slope_trees, ber_g05_bridge_underside, ber_g07_building_roofs_close (bergen_slice1_ground.json). Full sets in out/int1/render/{rot_int_base,rot_int_ground,ber_int_base,ber_int_ground,rot_kerbs_ground}/ (contact_sheet.png each). Other ground views rendered but not curated: rot g03/g04/g08/g09/g10 (collision street), Bergen g01/g03/g04/g06/g08.
Baseline view 06_street_C_quay (Rotterdam) CANNOT be rendered: no walkable surface under (436,-125); the same holds for the previous m3t3 release (checked), so it is a stale camera, not a regression. Baseline view files untouched. Eye heights 1.7 m above the highest collision walkable surface; g03 kerb 0.9 m; underside views from the lower layer (Bergen max_z 9, Rotterdam over water, eye_abs). Rotterdam g05 only shows the Erasmus approach from the water, not a close underside. Bergen underside was tuned (4 candidates) before curation.

## Browser viewers (out of git): /home/tecnagamer/open3dearth-data/viewer/
Rebuilt with build_viewer from the frozen code: rotterdam (fd4a2159b4...), bergen (c689edb586...), rotterdam_m3b2 (8f338a7e...), bergen_m3b2 (64bbdf35...), and new rotterdam_int1, bergen_int1, rotterdam_int1_kerbs. index.html links all seven with release digests. The viewer is visual.glb only (no assets.glb).

## KNOWN LIMITATIONS
- Bridge deck gaps remain (Rotterdam deck walk ends at the water edge from the approach; validator continuity.bridge_end_steps 54 / bridge_ends 6 FAIL; Bergen landing_crosscheck 12, bridge_carried_road 11, bridge_support 11 FAIL); refline decks rejected for Rotterdam as above.
- Bergen: bridge caps/landings unchanged; only 8 buildings with roof templates; drivable_slope 208 failing (terrain steepness).
- Rotterdam roofs: 26 of 346 buildings demoted to flat; roof-part geometry is INFERRED from 3D BAG, validator building_vs_source still FAIL 1, buildings_ground FAIL 4.
- Markings (MARK-*) and bridge records (BRG-*) are NOT part of the compile and appear in no image/release here.
- Kerbs stay opt-in: regressions listed above; kerb-config lacks the other features.
- Rotterdam compile wall time not valid (pauses); re-time cheaply only with an idle machine. All timings under load, +-10 % noise at best.
- Licence: ODbL (OSM-derived furniture/roof templates, org.osm@1) blocks publication of these releases and images (docs/DATA_LICENSING.md); local use only. DOM/DTM Bergen canopy CC BY 4.0, BGT CC0.
- Frozen-copy caveat: PERF-2 working-tree edits (meshing.py, scene.py, indexed.py) are not in these builds.

## Reproduce
`source`-less: out/int1/chain.sh (compiles+validate), out/int1/render.sh (renders), out/int1/viewers.py, out/int1/stats.py (stats.json); raw timing JSON in out/int1/raw/, validate reports raw/*_validate.validate_report.json, pause log out/int1/pause.log.
