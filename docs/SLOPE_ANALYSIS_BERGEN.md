# SLOPE_ANALYSIS_BERGEN: decomposition of the validator's drivable-slope result (TERR-3a)

Task TERR-3a (measurement/diagnosis only; nothing clamped, no compiler or policy change). Releases: Bergen `a538dbd8...` and Rotterdam `4bdb5d50...` under `/home/tecnagamer/open3dearth-data/out/reg3/`. Script: `tools/eval/terr3a_slope_analysis.py` (run with `nice -n 19 $PY -I -B`, one thread, about 5 s per region; reads release files through the validator's own `load_scene`; Bergen `--source` adds a cross-check against the digest-bound raw NVDB centreline Z and the 1 m Hoydedata DTM). Raw outputs: `/home/tecnagamer/open3dearth-data/out/terr3a/terr3a_{ber,rot}.json` and `_tables.md`. Labels: LOCAL-MEASURED (computed here from the files named), PUBLISHED (the NVDB/DTM source values themselves), DEDUCED, HYPOTHESIS.

## 1. What the validator measures (LOCAL-MEASURED, from `compiler/validate/connectivity.py` and `policy.py`)

- Drivable = feature class in `road`, `tunnel_road`, `bridge_structure` (`policy.DRIVABLE`). Footways, kerbs, verges, terrain are not drivable.
- Population = up-facing triangles (normal z > 0) that are not vertical (|n_z|/|n| >= sin 1 deg). Down-facing triangles (deck undersides) and near-vertical walls are excluded before the test (Bergen: 9363 down-facing and 3502 vertical drivable-class triangles excluded).
- Per triangle: plane z = a x + b y + c; **grade g = hypot(a, b) = |grad z| = tan(theta)**; **angle theta = atan(g)**. It is the full surface slope (longitudinal and crossfall combined, no direction used; the validator note says so). Limit `drivable_grade_max` = 0.15 (provisional policy value, untouched).
- The headline percentage is **by plan (x,y) projected area** (`area_xy`), not by length, not by triangle count: 18.55 % of 129 106 m2.
- Conversion: g 0.05 = 2.86 deg; 0.10 = 5.71 deg; **0.15 = 8.53 deg**; 0.25 = 14.0 deg; 0.50 = 26.6 deg; **1.0 = 45 deg**; 2.0 = 63.4 deg; 5.0 = 78.7 deg; the largest value measured, 9.52 = 84.0 deg (the vertical cut-off is 89 deg, g = 57.3).
- The same population in different units (Bergen): over 0.15 is **18.55 % of plan area, 22.04 % of 3D area, 37.5 % of triangles**; over 45 deg (g > 1) is **3.45 % of plan area, 6.09 % of 3D area, 10.2 % of triangles**. The VAL-2 / register figure "6 % over 45 deg" is the 3D-area share, the "22 %" is also the 3D-area share (reported against the 18.55 % plan-area share the register table gives); both are real, they use different weights. This report uses plan area unless stated. Rotterdam: 0.73 % plan, 0.79 % 3D, 3.1 % triangles over 0.15; 0.02 % plan over 45 deg.

## 2. Headline decomposition (Bergen, plan area; all LOCAL-MEASURED unless marked)

| quantity | Bergen | Rotterdam |
|---|---|---|
| drivable up-facing area | 129 106 m2 | 90 708 m2 |
| over 0.15 (8.53 deg) | 23 948 m2 (18.55 %) | 662 m2 (0.73 %) |
| over 1.0 (45 deg) | 4 452 m2 (3.45 %) | 20.5 m2 (0.02 %) |
| area-weighted median / p99 grade | 0.049 / 1.64 | 0.023 / 0.126 |
| max grade | 9.52 (84.0 deg) | 8.64 (83.4 deg) |
| share of over-limit area in class `road` | 99.0 % (23 708 m2) | 99.9 % |
| over-limit in `bridge_structure` / `tunnel_road` | 240 m2 / 0 m2 | 0.8 m2 / - |

By road class and type (Bergen): `road` / NVDB "Enkel bilveg" (single carriageway) / z-rule `dtm_field`: 88 379 m2, **22 641 m2 over (25.6 %)**, 4 433 m2 over 45 deg = **94.5 % of all over-limit area and 99.6 % of the over-45-deg area**. "Rampe" 8 034 m2 / 802 over (10 %); "Kanalisert veg" 9 681 / 28 (0.3 %); `refline_profile` features (Nonnekloppen) 840 / 236 and the bridge deck of the same site 400 / 125; Nygardstangen viaduct decks (z-rule NVDB centreline Z + flat crossfall) 14 482 m2 / 115 m2 (0.8 %); tunnel roads 0. **Not a general road problem: a DTM-draped 6.5 m strip on Bergen hillsides.** Width rule: `lanes(2)x3250mm` (2-lane default width = 6.5 m, NOT a surveyed width) carries 22 675 of the 23 948 m2 over-limit (28.9 % of that group); `lanes(1)x3250mm` 3.8 %.

Concentration: 208 features exceed; the top 10 features hold 36.8 % and the top 50 hold 79.7 % of the over-limit area.

## 3. Longitudinal grade vs crossfall vs local slope (the core finding)

Source cross-check used the road's own NVDB segment (feature `external_keys` -> `veglenkesekvenser_segmentert.json`, digest-bound to the release inputs): the centreline gives a true travel direction, which the validator lacks. Windows are 20 m at 2 m steps. 439 road features have a source segment (22.3 km).

| centreline measure | features | centreline length |
|---|---|---|
| NVDB Z (PUBLISHED values, 20 m window max) > 0.15 | 16 | 2.08 km (9.3 %) |
| DTM along centreline (PUBLISHED raster, LOCAL-MEASURED) > 0.15 | 27 | 3.33 km |
| delivered mesh along centreline > 0.15 | 18 | 2.50 km |
| delivered mesh **crossfall** p95 > 0.15 (at +-2 m from centreline) | 63 | **8.60 km** |
| DTM **crossfall** p95 > 0.15 (same offsets) | 67 | 7.62 km |

- **The longitudinal grade of the delivered mesh follows NVDB-Z and DTM** (per-street maxima agree to 0.01-0.02 where the segment is on ground, e.g. Fjellveien 0.24 / 0.25 / 0.25; Forskjønnelsen 0.17 / 0.17 / 0.17). Genuine steep streets exist (up to ~0.25 on 20 m windows, 14 deg) but are a small part of the problem: over-limit area on features whose NVDB-Z window exceeds 0.15 is 6 061 m2 (26 % of the over-limit area that has a source value); on features whose DTM window does, 6 501 m2. These are upper bounds for "genuine steep" because those same features also carry crossfall area.
- **The delivered crossfall equals the DTM crossfall** (the two columns in the street table agree), so the mesh is not distorting the DTM; it is faithfully draping a **wider strip than the carriageway** across hillside terrain. Over-limit and over-45-deg area sit at the strip edge:

| plan offset from NVDB centreline | road area | over 0.15 | % | over 45 deg | % |
|---|---|---|---|---|---|
| 0-1 m | 45 194 m2 | 3 663 | 8.1 | 56 | 0.1 |
| 1-2 m | 32 436 | 6 483 | 20.0 | 761 | 2.3 |
| 2-3 m | 22 249 | 11 616 | **52.2** | 3 021 | **13.6** |
| 3-4 m | 3 758 | 1 701 | 45.3 | 615 | 16.4 |
| >= 4 m | 2 457 | 8 | 0.3 | 0 | 0 |

  Components along / across the centreline tangent (over-limit road area, 23.3 k m2): lateral only 12 250 m2 (**52 %**); both 6 730 (29 %); longitudinal only 3 129 (**13 %**); neither alone 1 363 (6 %). Of the area over 45 deg only 30 m2 is longitudinal-only; 1 968 m2 is lateral-only and 2 454 m2 has both. (The PCA-axis variant that needs no source gives the same ordering: lateral only 9 052, longitudinal only 2 611, both 7 437, axis unreliable 3 564 m2.)
- Interpretation (DEDUCED, strongly supported by the offset bands and by DTM = mesh crossfall): the NVDB-centred 6.5 m default-width polygon includes cut slopes, embankments, retaining-wall faces and road verge terraces that are present in the 1 m ground DTM beside a narrower real carriageway. Those triangles are "road" by ownership but are not driving surface. Unverified: the true carriageway width and whether the NVDB centreline is offset from the true road axis (NVDB horizontal accuracy field not examined; DTM-only crossfall at +-2 m is up to 0.6 on the worst streets, which no carriageway has). A finer sensitivity (e.g. cross-section profiles of the DTM at a street) is a TERR-3b input, not done here.

## 4. Local maximum slope, noise, degenerate triangles, structural faces

Exclusive taxonomy of over-limit triangles (priority top to bottom; defined in the script; "macro" = area-weighted mean gradient per feature and 6 m cell):

| category | Bergen m2 | % of over-limit | Rotterdam m2 | % |
|---|---|---|---|---|
| S structure-adjacent (within 6 m of bridge/tunnel/pier/abutment, or class bridge_structure/tunnel_road) | 2 794 | 11.7 | 65 | 9.9 |
| Q poorly conditioned (aspect > 20 or 3D area < 0.005 m2) | 76 | **0.3** | 33 | 5.0 |
| N micro-relief: triangle > 0.15 but 6 m mean <= 0.15 | 2 917 | 12.2 | 426 | **64.4** |
| L steep longitudinal (macro > 0.15, longitudinal macro > 0.15) | 5 359 | 22.4 | 32 | 4.8 |
| X cross-slope (macro > 0.15, lateral) | 9 680 | **40.4** | 70 | 10.5 |
| M steep, feature axis undetermined (elongation < 2) | 3 122 | 13.0 | 36 | 5.4 |

- **Degenerate or poorly conditioned triangles are not a driver in Bergen** (76 m2 = 0.3 %; the median aspect of over-limit triangles is 2.5, plan area 0.2-0.3 m2, versus 4.4 for in-limit ones). Poor triangles are 21.5 % of in-limit triangles by count but 1.2 % by area (flat slivers). Rotterdam is different: median road triangle is 0.023 m2, 76 % are poor by count (aspect median 44.7), and 64 % of its small over-limit area is micro relief with a flat macro slope (sliver/noise-like, DEDUCED, plus the 20.5 m2 over 45 deg at the Erasmusbrug approaches and one 8.64 grade triangle at (77, -400)).
- Grade distribution (plan area): 50.9 % below 0.05; 22.1 % 0.05-0.10; 8.5 % 0.10-0.15; 5.2 % 0.15-0.25; 5.0 % 0.25-0.5; 4.9 % 0.5-1; 3.0 % 1-2; 0.5 % 2-5; 0.015 % above 5. Over-limit triangles are not spikes: they are a continuous population with median grade 0.5 and macro grade 0.31 (0.67 for those over 45 deg), i.e. real slopes of the draped terrain, not noise.
- Non-drivable structural faces wrongly counted: **(a)** `bridge_structure` over-limit is 240 m2 (1.6 % of that class, none over 45 deg area-wise): Nonnekloppen refline deck 125 m2 (median grade 0.10, max 0.42, no NVDB segment so no source Z, ramp could be genuine, HYPOTHESIS) and the Nygardstangen decks 115 m2 spread over deck edges and landings (max grades 1.3-5.96 occur as single tiny up-facing triangles at deck ends, DEDUCED landing/blend triangles). **(b)** Road-class triangles within 6 m of `tunnel_bore` carry 1 431 m2 over-limit (13.6 % of the road area there; 314 m2 over 45 deg) and within 6 m of bridge structures 1 375 m2 (7.1 %); these are portal cuts and viaduct approaches. Vertical bank_wall/portal faces are already excluded by the vertical test (my adjacency uses non-vertical structure triangles only, so wall-adjacent area is a lower bound). (c) The decks and tunnel floors themselves are clean (0 of 7 082 m2 tunnel road).

## 5. Clusters, locations and root-cause labels (Bergen; coordinates are the release region frame, E/N metres from the frame origin; 46 spatial clusters at 15 m cells, the worst listed in the appendix)

| cluster (streets) | location E/N m (centroid; bbox) | over m2 (>45 deg) | root-cause label | evidence |
|---|---|---|---|---|
| C1 hillside strip edges, Kalfarlien district: Forskjønnelsen 4 177, Fjellveien 3 846, Øvre Kalfarlien 2 812 (cluster #1: 75 features, ids e.g. ...3517, 3596, 3509, 3557, 3523) | (161, 261); E -200..519, N -104..512 | 16 643 (3 643) | **lateral: default-width road strip draped on hillside embankment/cut (not driving surface)**; a minority genuine steep longitudinal (NVDB-Z 0.17-0.25) | LOCAL-MEASURED: mesh crossfall p95 0.6-0.8 = DTM crossfall; 52 % of over-limit area at 2-4 m offset; width_rule lanes(2)x3250. DEDUCED: cause = polygon wider than carriageway. Genuine part: Fjellveien 0.24 NVDB-Z (PUBLISHED) |
| C2 Byfjellene (features ...3634, 3635; 2 features) | (337, 483); E 221..430, N 422..563 | 2 560 (436) | lateral hillside, **axis undetermined** (elongation 1.8, wide feature); NVDB-Z/DTM/mesh 0.16 | worst single feature (2 507 m2 over, 67 %) |
| C3 Kalfarveien / Seiersbjerget (24 features) | (455, -192) | 1 809 (188) | mixed cross-slope + micro-relief; NVDB-Z 0.17 | taxonomy X 42 %, N 27 %, L 18 % |
| C4 Sotraveien / Fjøsangerveien / Åsaneveien under and beside the Nygårdstangen viaducts | (-269, -435); E -291..-241, N -485..-382 | 628 (13); also #8 (-250,-325) 242; #9 (-311,-260) 213 | **NVDB-Z vs DTM mismatch at the structure complex: road on `dtm_field` follows the DTM (window 0.31-0.37) where NVDB-Z says 0.06-0.07**; S category 63-93 % | LOCAL-MEASURED: NVDB-Z 0.07 vs DTM 0.37 vs mesh 0.34 (Sotraveien), 93 % of area within 6 m of a structure. DEDUCED: DTM ground under/next to elevated deck or cut beside bridge piers (no NVDB-Z conform for at-grade segments near structures) |
| C5 Nonnekloppen (refline_profile road + deck) | (-110, -361); E -194..-91, N -438..-313 | 457 (6) | refline ramp, no source Z; structure-adjacent 38 % | NVDB-Z 0.06, mesh 0.10; HYPOTHESIS: genuine ramp slope plus DTM-draped neighbours |
| C6 Nygårdsgaten / portal Nygårdtunnelen øst | (-351, -389) / (-373, -516) | 169 (75) / 293 (11) | portal cut / hillside DTM at tunnel mouth; L 48 % | grades up to 4.05; near tunnel_bore 25 %; NVDB-Z 0.11, DTM 0.17 (DEDUCED cause) |
| C7 Ole Irgens' vei, Beiteveien, Endregården, Gamle Kalvedalsveien, Lungegårdsbakken (smaller) | (263, 388), (303, 309), (-26, 466), (447, -1), (-263, 352) | 1 455 / 781 / 425 / 485 / 160 | same hillside-strip mechanism; Lungegårdsbakken (0.16-0.17 on all three sources) is a **genuine steep street** with small over-limit (0.22 p95) | mesh crossfall p95 0.4-0.8 except Lungegårdsbakken 0.09 |
| N micro relief | everywhere; Rotterdam 64 % | Bergen 2 917; Rotterdam 426 | local gradient above 6 m mean; sliver/noise-like (clusters #10, #13, #14: Seiersbjerget, Jernbanebakken) | LOCAL-MEASURED roughness 0.21 vs 0.01 for in-limit |

## 6. What each cluster implies for TERR-3b (requirements, not a design)

1. A road polygon's vertical surface must come from a **road profile with an explicit travel direction** (longitudinal profile from source centreline Z, plus a crossfall law), not a free drape of the whole width on the terrain TIN. Required for C1, C2, C3, C7. Acceptance must be measurable per feature: longitudinal grade <= source NVDB-Z grade + tolerance; crossfall <= a declared policy value; both reported separately from the combined grade.
2. The terrain next to a road must be **conformed to the road (cut/fill shoulder transition)**, and that transition must be a non-drivable class (or vertical/embankment faces with their own semantic), not triangles of `road`. The over-45-deg area (4 452 m2, 94 % at 2-4 m offset) is where this applies. Requires a width source: today it is the default `lanes(n)x3250mm`; a surveyed or inferred width (or a core-width rule) must be recorded per feature with its provenance.
3. The mechanism must **not clamp the crossfall or grade per triangle**; the longitudinal profile of genuine steep streets (Fjellveien 0.24, Lungegårdsbakken 0.16-0.17, Kalfarveien 0.18 on 20 m windows) must survive (acceptance: reproduces NVDB-Z windows).
4. **Structure complexes (C4, C5, C6):** at-grade road near bridges/tunnel portals must take elevation from the same profile (NVDB-Z conformed to the structure landing) rather than from the DTM under or beside the structure; the contract must treat the road, the structure and neighbouring terrain together (BRG-4: a bridge must not repair itself at the expense of neighbours). Nonnekloppen (no source Z) needs a stated rule.
5. A **shared contract for source-Z vs DTM disagreement**: report max |NVDB-Z - DTM| per segment, a declared tolerance, and which source wins by class (the evidence here: they agree on ground segments to ~0.01 in grade and disagree by 0.25-0.3 near structures).
6. The **validator needs a direction-aware split** (longitudinal vs crossfall) and a population that excludes non-driving shoulder triangles once they have their own class; until then the current single combined figure will remain dominated by edge triangles. Report the same result by plan area, 3D area and length in one place, grade = tan, angle = atan (this report's tables are the template).
7. Micro-relief (N, 12 % Bergen, 64 % Rotterdam) needs a smoothness/roughness bound on the road surface (not done by the current check); degenerate triangles are not a Bergen issue (0.3 %) but are in Rotterdam (5 % of over-limit area, 76 % of triangles by count): conditioning limit can be added without affecting the slope criterion.
8. Acceptance for the mechanism should be re-measured with `tools/eval/terr3a_slope_analysis.py` on Bergen and Rotterdam (no-regression on Rotterdam 0.73 %).

## 7. Caveats and not measured

- Over-limit assignment to "genuine" is an area upper bound; no field survey. NVDB Z accuracy values (kvalitet) were stored per feature but not analysed. NVDB Z is NN2000 (PUBLISHED srid 5973), the delivered z is ENU; only differences/gradients are compared.
- The ENU mapping for DTM sampling uses a fitted affine UTM33 to ENU (max residual 2.6 mm over the region, LOCAL-MEASURED) for plan position only.
- Road features that are `Vegtrase` alignment-only, refline features and the 4 portal-cut roads have no NVDB match for lengths (Nonnekloppen shows `nan`).
- Rotterdam: stage A only (no NWB/AHN Z cross-check). Rotterdam by-road-class lengths are not available (no centreline Z source stage written).
- The cluster list is spatial (15 m cell connectivity) so cluster 1 is a merged district; street-level groups are in the appendix table.
- Single run, deterministic (no random, sorted ties), `python -I -B`, one thread; no compile; no signals.

## Appendix: generated tables (Bergen, then Rotterdam), verbatim from the script


### BERGEN: Validator definition and reproduction

```
{
 "area_over_45deg_m2": 4452.444382737141,
 "area_over_limit_m2": 23947.580292618073,
 "drivable_area_m2": 129106.26373355312,
 "excluded_down_facing": 9363,
 "excluded_vertical": 3502,
 "features_over_limit": 208,
 "max_angle_deg": 84.00359872945063,
 "max_grade": 9.520116429944803,
 "p50_grade_area_weighted": 0.04915381164630904,
 "p99_grade_area_weighted": 1.638944393588801,
 "population_up_nonvertical": 153204,
 "share_over_45deg_by_3d_area": 0.06092802715599268,
 "share_over_45deg_by_plan_area": 0.03448666434903581,
 "share_over_45deg_by_triangle_count": 0.10241246964831205,
 "share_over_45deg_of_over_limit_area": 0.1859246040030868,
 "share_over_limit_by_3d_area": 0.22041522265338556,
 "share_over_limit_by_plan_area": 0.18548736211622235,
 "share_over_limit_by_triangle_count": 0.37515991749562677,
 "triangles_drivable_all": 166069
}
```

### grade_histogram

| grade (tan) | angle (deg, atan) | triangles | plan area m2 | % plan area | % 3D area | % triangles |
|---|---|---|---|---|---|---|
| 0 - 0.05 | 0.0 - 2.9 | 60637 | 65734 | 50.9 | 48.7 | 39.6 |
| 0.05 - 0.1 | 2.9 - 5.7 | 24983 | 28508 | 22.1 | 21.2 | 16.3 |
| 0.1 - 0.15 | 5.7 - 8.5 | 10108 | 10916 | 8.5 | 8.1 | 6.6 |
| 0.15 - 0.25 | 8.5 - 14.0 | 9734 | 6725 | 5.2 | 5.1 | 6.4 |
| 0.25 - 0.5 | 14.0 - 26.6 | 14163 | 6397 | 5.0 | 5.0 | 9.2 |
| 0.5 - 1 | 26.6 - 45.0 | 17889 | 6373 | 4.9 | 5.8 | 11.7 |
| 1 - 2 | 45.0 - 63.4 | 12984 | 3849 | 3.0 | 4.8 | 8.5 |
| 2 - 5 | 63.4 - 78.7 | 2618 | 584 | 0.5 | 1.2 | 1.7 |
| >= 5 | 78.7 - 90 | 88 | 19 | 0.0 | 0.1 | 0.1 |

### by_class

| class | triangles | area m2 | over 0.15 m2 | % of class | >45deg m2 | % of class | % of all over-limit |
|---|---|---|---|---|---|---|---|
| road | 134100 | 107143 | 23708 | 22.1 | 4452 | 4.16 | 99.0 |
| tunnel_road | 8644 | 7082 | 0 | 0.0 | 0 | 0.00 | 0.0 |
| bridge_structure | 10460 | 14882 | 240 | 1.6 | 0 | 0.00 | 1.0 |

### by_class_type_zrule

| class | NVDB type_veg | z_rule | features | area m2 | over 0.15 m2 | % of group | >45deg m2 |
|---|---|---|---|---|---|---|---|
| road | Enkel bilveg | dtm_field | 265 | 88379 | 22641 | 25.6 | 4433 |
| road | Rampe | dtm_field | 30 | 8034 | 802 | 10.0 | 13 |
| road | - | refline_profile | 2 | 840 | 236 | 28.1 | 0 |
| bridge_structure | - | refline_profile | 1 | 400 | 125 | 31.3 | 0 |
| bridge_structure | - | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | 7 | 10128 | 115 | 1.1 | 0 |
| road | Kanalisert veg | dtm_field | 144 | 9681 | 28 | 0.3 | 7 |
| road | - | nvdb_centreline_z_in_portal_cut | 4 | 208 | 0 | 0.0 | 0 |
| tunnel_road | - | nvdb_centreline_z_flat_crossfall | 4 | 7082 | 0 | 0.0 | 0 |
| bridge_structure | - | nvdb_centreline_z_flat_crossfall | 3 | 4354 | 0 | 0.0 | 0 |

### taxonomy

| exclusive category (priority top to bottom) | triangles | area m2 | % of over-limit | % of drivable area | >45deg m2 | median grade |
|---|---|---|---|---|---|---|
| S_structure_adjacent_or_own | 9226 | 2794 | 11.7 | 2.16 | 407 | 0.38 |
| Q_poorly_conditioned | 4282 | 76 | 0.3 | 0.06 | 14 | 0.32 |
| N_micro_relief_macro_flat | 6170 | 2917 | 12.2 | 2.26 | 60 | 0.21 |
| L_steep_longitudinal | 11309 | 5359 | 22.4 | 4.15 | 1461 | 0.56 |
| X_cross_slope | 20754 | 9680 | 40.4 | 7.50 | 1915 | 0.52 |
| M_steep_axis_undetermined | 5735 | 3122 | 13.0 | 2.42 | 596 | 0.50 |

### long_lat

| over-limit triangle component (feature PCA axis; per-triangle gradient) | area m2 |
|---|---|
| longitudinal only (|g_l|>0.15, |g_t|<=0.15) | 2611 |
| lateral only | 9052 |
| both components > 0.15 | 7437 |
| axis unreliable (feature elongation < 2) | 3564 |

### quality

| population | triangles | median plan area m2 | median 3D area m2 | median aspect | p95 aspect | % poor (count) | % poor (area) | median roughness |g - g_6m| | median macro grade |
|---|---|---|---|---|---|---|---|---|---|
| g <= 0.15 | 95728 | 0.317 | 0.318 | 4.4 | 60.7 | 21.5 | 1.2 | 0.01 | 0.035 |
| 0.15 < g <= 1 | 41786 | 0.324 | 0.368 | 2.5 | 24.4 | 9.9 | 0.4 | 0.22 | 0.314 |
| g > 1 (45 deg) | 15690 | 0.204 | 0.385 | 2.5 | 19.6 | 8.0 | 0.3 | 0.80 | 0.669 |
| over-limit & macro(6 m) <= 0.15 | 8540 | 0.153 | 0.171 | 3.4 | 36.5 | 15.0 | 0.7 | 0.21 | 0.104 |

### near_structure_classes

| within 6 m (plan) of class | drivable area m2 | over-limit m2 | % over | >45deg m2 | over-limit m2 on class=road |
|---|---|---|---|---|---|
| tunnel_bore | 10506 | 1431 | 13.6 | 314 | 1431 |
| bridge_structure | 19483 | 1375 | 7.1 | 101 | 1135 |
| bridge_pier | 4454 | 21 | 0.5 | 3 | 19 |

### by_width_rule

| class | width_rule | features | area m2 | over m2 | % over | >45deg m2 |
|---|---|---|---|---|---|---|
| road | lanes(2)x3250mm | 210 | 78583 | 22675 | 28.9 | 4424 |
| road | lanes(1)x3250mm | 205 | 19560 | 752 | 3.8 | 28 |
| bridge_structure | nvdb_bredde | 11 | 14882 | 240 | 1.6 | 0 |
| road | nvdb_bredde | 4 | 975 | 236 | 24.2 | 0 |
| road | lanes(3)x3250mm | 12 | 3226 | 30 | 0.9 | 0 |
| road | lanes(4)x3250mm | 9 | 2470 | 16 | 0.6 | 0 |
| tunnel_road | nvdb_tunnelprofil_width | 2 | 6003 | 0 | 0.0 | 0 |
| tunnel_road | nvdb_bredde | 2 | 1078 | 0 | 0.0 | 0 |
| road | nvdb_tunnelprofil_width | 2 | 73 | 0 | 0.0 | 0 |
| road | lanes(5)x3250mm | 3 | 2255 | 0 | 0.0 | 0 |

### bridge_structure_over_limit

| feature | area m2 | over m2 | median grade | max grade | z_rule | name |
|---|---|---|---|---|---|---|
| f-o3e-default-0000003133 | 400 | 125 | 0.102 | 0.42 | refline_profile | Nonnekloppen |
| f-o3e-default-0000003104 | 1459 | 46 | 0.014 | 5.96 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen III |
| f-o3e-default-0000003112 | 1298 | 25 | 0.015 | 1.30 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen IV |
| f-o3e-default-0000003119 | 666 | 22 | 0.037 | 0.32 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen II Venstre |
| f-o3e-default-0000003127 | 718 | 20 | 0.033 | 0.55 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen I høyre |
| f-o3e-default-0000003079 | 414 | 2 | 0.010 | 0.74 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen V |
| f-o3e-default-0000003084 | 4201 | 0 | 0.025 | 4.95 | nvdb_centreline_z_flat_crossfall | Nygårdstangen Viad H |
| f-o3e-default-0000003093 | 5100 | 0 | 0.025 | 0.53 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen viad V |
| f-o3e-default-0000003123 | 473 | 0 | 0.031 | 0.24 | nvdb_centreline_z_flat_crossfall+landing_blend_clamp | Nygårdstangen II Høyre |

### offset_bands (class=road features with a source NVDB segment)

| plan offset from NVDB centreline m | road area m2 | over 0.15 m2 | % over | >45deg m2 | % >45deg | median grade |
|---|---|---|---|---|---|---|
| 0 - 1 | 45194 | 3663 | 8.1 | 56 | 0.1 | 0.052 |
| 1 - 2 | 32436 | 6483 | 20.0 | 761 | 2.3 | 0.057 |
| 2 - 3 | 22249 | 11616 | 52.2 | 3021 | 13.6 | 0.167 |
| 3 - 4 | 3758 | 1701 | 45.3 | 615 | 16.4 | 0.086 |
| >= 4 | 2457 | 8 | 0.3 | 0 | 0.0 | 0.039 |

### long_lat_centreline

| over-limit road area, components along / across the NVDB centreline tangent | area m2 | % of over-limit | >45deg m2 |
|---|---|---|---|
| longitudinal only | 3129 | 13.3 | 30 |
| lateral (cross) only | 12250 | 52.2 | 1968 |
| both > 0.15 | 6730 | 28.7 | 2454 |
| neither component > 0.15 (|g| > 0.15 from combination) | 1363 | 5.8 | 0 |

### taxonomy_vs_centreline_components

| taxonomy (PCA axis) | area m2 | centreline: long only | lat only | both |
|---|---|---|---|---|
| L_steep_longitudinal | 5306 | 1133 | 2033 | 1984 |
| X_cross_slope | 9581 | 759 | 5819 | 2566 |
| M_steep_axis_undetermined | 3122 | 454 | 1570 | 932 |
| N_micro_relief_macro_flat | 2875 | 488 | 1610 | 309 |

### streets (aggregated by NVDB adresse, worst by over-limit area)

| street (NVDB adresse) | feat | road area m2 | over m2 | % over | >45deg m2 | over-area centroid (E, N) | centreline m | max NVDB-Z win | max DTM win | max mesh win | max mesh crossfall p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Forskjønnelsen | 13 | 7163 | 4177 | 58.3 | 956 | (4, 294) | 1124 | 0.17 | 0.17 | 0.17 | 0.60 |
| Fjellveien | 11 | 7010 | 3846 | 54.9 | 683 | (205, 300) | 1294 | 0.24 | 0.25 | 0.25 | 0.57 |
| Øvre Kalfarlien | 9 | 5562 | 2812 | 50.6 | 936 | (325, 136) | 895 | 0.17 | 0.17 | 0.17 | 0.59 |
| Byfjellene | 2 | 3840 | 2560 | 66.7 | 436 | (337, 483) | 1032 | 0.16 | 0.16 | 0.16 | 0.48 |
| Kalfarveien | 57 | 13775 | 2382 | 17.3 | 330 | (292, -87) | 2433 | 0.18 | 0.33 | 0.34 | 0.58 |
| Ole Irgens' vei | 9 | 4848 | 1455 | 30.0 | 231 | (263, 388) | 993 | 0.16 | 0.15 | 0.16 | 0.39 |
| Kalfarlien | 5 | 3385 | 944 | 27.9 | 150 | (152, 183) | 537 | 0.11 | 0.10 | 0.10 | 0.18 |
| Beiteveien | 3 | 1703 | 781 | 45.9 | 160 | (303, 309) | 284 | 0.13 | 0.11 | 0.12 | 0.53 |
| Seiersbjerget | 11 | 3949 | 752 | 19.0 | 83 | (286, -82) | 612 | 0.14 | 0.13 | 0.13 | 0.25 |
| Sotraveien | 23 | 6554 | 499 | 7.6 | 18 | (-274, -426) | 1989 | 0.07 | 0.37 | 0.13 | 0.88 |
| Gamle Kalvedalsveien | 3 | 898 | 485 | 54.0 | 65 | (447, -1) | 335 | 0.16 | 0.16 | 0.16 | 0.81 |
| Endregården | 1 | 712 | 425 | 59.7 | 110 | (-26, 466) | 111 | 0.11 | 0.10 | 0.10 | 0.59 |
| Nygårdsgaten | 24 | 4409 | 420 | 9.5 | 77 | (-368, -472) | 1017 | 0.17 | 0.18 | 0.18 | 0.11 |
| Fjøsangerveien | 51 | 6780 | 401 | 5.9 | 1 | (-273, -325) | 1558 | 0.07 | 0.35 | 0.34 | 0.56 |
| Nonnekloppen | 3 | 1240 | 361 | 29.1 | 0 | (-104, -356) | 0 | nan | nan | nan | nan |
| Endregårdsveien | 3 | 667 | 307 | 46.0 | 69 | (-73, 483) | 199 | 0.16 | 0.13 | 0.14 | 0.26 |
| Leitet | 1 | 908 | 275 | 30.3 | 13 | (-153, 435) | 213 | 0.06 | 0.03 | 0.03 | 0.16 |
| Åsaneveien | 17 | 3705 | 233 | 6.3 | 44 | (-199, -106) | 1803 | 0.06 | 0.36 | 0.24 | 0.30 |
| Lungegårdsbakken | 2 | 394 | 160 | 40.7 | 0 | (-263, 352) | 58 | 0.16 | 0.16 | 0.17 | 0.09 |
| Lungegårdskaien | 64 | 8028 | 123 | 1.5 | 6 | (-182, -307) | 1691 | 0.12 | 0.10 | 0.10 | 0.17 |

### source_support_table

| feature-level evidence | over-limit area with value m2 | feature value > 0.15 m2 | <= 0.15 m2 | > 0.30 m2 |
|---|---|---|---|---|
| Forskjønnelsen | 13 | 7163 | 4177 | 58.3 | 956 | (4, 294) | 1124 | 0.17 | 0.17 | 0.17 | 0.60 |
| Fjellveien | 11 | 7010 | 3846 | 54.9 | 683 | (205, 300) | 1294 | 0.24 | 0.25 | 0.25 | 0.57 |
| Øvre Kalfarlien | 9 | 5562 | 2812 | 50.6 | 936 | (325, 136) | 895 | 0.17 | 0.17 | 0.17 | 0.59 |
| Byfjellene | 2 | 3840 | 2560 | 66.7 | 436 | (337, 483) | 1032 | 0.16 | 0.16 | 0.16 | 0.48 |
| Kalfarveien | 57 | 13775 | 2382 | 17.3 | 330 | (292, -87) | 2433 | 0.18 | 0.33 | 0.34 | 0.58 |
| Ole Irgens' vei | 9 | 4848 | 1455 | 30.0 | 231 | (263, 388) | 993 | 0.16 | 0.15 | 0.16 | 0.39 |
| Kalfarlien | 5 | 3385 | 944 | 27.9 | 150 | (152, 183) | 537 | 0.11 | 0.10 | 0.10 | 0.18 |
| Beiteveien | 3 | 1703 | 781 | 45.9 | 160 | (303, 309) | 284 | 0.13 | 0.11 | 0.12 | 0.53 |
| Seiersbjerget | 11 | 3949 | 752 | 19.0 | 83 | (286, -82) | 612 | 0.14 | 0.13 | 0.13 | 0.25 |
| Sotraveien | 23 | 6554 | 499 | 7.6 | 18 | (-274, -426) | 1989 | 0.07 | 0.37 | 0.13 | 0.88 |
| Gamle Kalvedalsveien | 3 | 898 | 485 | 54.0 | 65 | (447, -1) | 335 | 0.16 | 0.16 | 0.16 | 0.81 |
| Endregården | 1 | 712 | 425 | 59.7 | 110 | (-26, 466) | 111 | 0.11 | 0.10 | 0.10 | 0.59 |
| Nygårdsgaten | 24 | 4409 | 420 | 9.5 | 77 | (-368, -472) | 1017 | 0.17 | 0.18 | 0.18 | 0.11 |
| Fjøsangerveien | 51 | 6780 | 401 | 5.9 | 1 | (-273, -325) | 1558 | 0.07 | 0.35 | 0.34 | 0.56 |
| Nonnekloppen | 3 | 1240 | 361 | 29.1 | 0 | (-104, -356) | 0 | nan | nan | nan | nan |
| Endregårdsveien | 3 | 667 | 307 | 46.0 | 69 | (-73, 483) | 199 | 0.16 | 0.13 | 0.14 | 0.26 |
| Leitet | 1 | 908 | 275 | 30.3 | 13 | (-153, 435) | 213 | 0.06 | 0.03 | 0.03 | 0.16 |
| Åsaneveien | 17 | 3705 | 233 | 6.3 | 44 | (-199, -106) | 1803 | 0.06 | 0.36 | 0.24 | 0.30 |
| Lungegårdsbakken | 2 | 394 | 160 | 40.7 | 0 | (-263, 352) | 58 | 0.16 | 0.16 | 0.17 | 0.09 |
| Lungegårdskaien | 64 | 8028 | 123 | 1.5 | 6 | (-182, -307) | 1691 | 0.12 | 0.10 | 0.10 | 0.17 |

### tax_vs_source

| taxonomy | area m2 | NVDB-Z window > 0.15 | DTM window > 0.15 | mesh window > 0.15 | mesh crossfall p95 > 0.15 |
|---|---|---|---|---|---|
| L_steep_longitudinal | 5359 | 1857 | 1963 | 1962 | 4389 |
| X_cross_slope | 9680 | 804 | 1141 | 1141 | 7870 |
| N_micro_relief_macro_flat | 2917 | 449 | 414 | 414 | 1381 |
| Q_poorly_conditioned | 76 | 22 | 21 | 21 | 48 |
| S_structure_adjacent_or_own | 2794 | 196 | 456 | 311 | 2230 |
| M_steep_axis_undetermined | 3122 | 2732 | 2506 | 2506 | 2972 |

### lengths_table

| centreline length measure (20 m windows, 2 m step; crossfall at +-min(2 m, 0.35 w)) | features | centreline m |
|---|---|---|
| road features with a source NVDB segment | 439 | 22329 |
| NVDB-Z window max > 0.15 | 16 | 2077 |
| DTM window max > 0.15 | 27 | 3334 |
| delivered mesh window max > 0.15 | 18 | 2500 |
| delivered mesh crossfall p95 > 0.15 | 63 | 8603 |
| DTM crossfall p95 (at +-off) > 0.15 | 67 | 7619 |

### clusters (15 m cell 8-connected components of over-limit triangles; 46 total; top 15)

| # | centroid (E, N) m | bbox E / N m | over m2 | >45deg m2 | feat | grade p50/p95/max | taxonomy share | streets (m2) | top fids (last 5) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | (161, 261) | -200..519 / -104..512 | 16643 | 3643 | 75 | 0.51/1.76/9.52 | X:51%, L:28%, S:10%, N:10%, M:1%, Q:0% | Forskjønnelsen 4177; Fjellveien 3846; Øvre Kalfarlien 2812 | 03517, 03596, 03509, 03557 |
| 2 | (337, 483) | 221..430 / 422..563 | 2560 | 436 | 2 | 0.51/1.59/3.40 | M:93%, N:5%, X:1%, L:1%, Q:0% | Byfjellene 2560 | 03634, 03635 |
| 3 | (455, -192) | 286..545 / -301..-80 | 1809 | 188 | 24 | 0.29/1.40/2.69 | X:42%, N:27%, L:18%, M:11%, Q:1% | Kalfarveien 1522; Seiersbjerget 287 | 03180, 03192, 03177, 03183 |
| 4 | (-269, -435) | -291..-241 / -485..-382 | 628 | 13 | 19 | 0.33/0.83/1.85 | S:93%, M:4%, L:1%, X:1%, N:1%, Q:0% | Sotraveien 413; Fjøsangerveien 106; Åsaneveien 42 | 03693, 03700, 03704, 03686 |
| 5 | (-110, -361) | -194..-91 / -438..-313 | 457 | 6 | 6 | 0.27/0.49/1.57 | S:38%, X:35%, N:15%, L:12%, Q:0% | Nonnekloppen 361; Lungegårdskaien 84; Sotraveien 10 | 03132, 03133, 03238, 03695 |
| 6 | (-373, -516) | -417..-301 / -541..-485 | 293 | 11 | 4 | 0.20/0.89/1.81 | N:40%, M:40%, X:18%, L:1%, Q:1% | Nygårdsgaten 275; Sotraveien 18 | 03619, 03222, 03221, 03692 |
| 7 | (292, -60) | 211..321 / -77..-18 | 289 | 35 | 5 | 0.24/1.37/1.96 | M:71%, N:25%, X:2%, L:1%, Q:0% | Seiersbjerget 272; Kalfarveien 17 | 03609, 03501, 03492, 03184 |
| 8 | (-250, -325) | -269..-233 / -351..-261 | 242 | 0 | 6 | 0.31/0.41/0.46 | S:63%, L:29%, N:8% | Fjøsangerveien 211; Nygårdstangen II Venstre 22; Sotraveien 9 | 03691, 03703, 03119, 03695 |
| 9 | (-311, -260) | -352..-290 / -300..-240 | 213 | 5 | 11 | 0.25/0.81/5.96 | S:64%, L:17%, N:12%, X:5%, M:2%, Q:0% | Åsaneveien 93; Fjøsangerveien 70; Nygårdstangen III 24 | 03681, 03683, 03104, 03732 |
| 10 | (177, -19) | 143..268 / -101..70 | 205 | 27 | 10 | 0.33/1.41/3.15 | N:64%, L:22%, X:13%, Q:1%, M:0% | Seiersbjerget 193; Kalfarveien 12; Kalvedalsveien 0 | 03568, 03567, 03746, 03566 |
| 11 | (-351, -389) | -374..-326 / -433..-328 | 169 | 75 | 9 | 0.86/3.12/4.05 | L:48%, S:25%, N:14%, X:13%, Q:0% | Nygårdsgaten 145; Sotraveien 24; Nygårdtunnelen øst 0 | 03622, 03620, 03822, 03732 |
| 12 | (-263, 352) | -284..-250 / 331..366 | 160 | 0 | 1 | 0.18/0.22/0.56 | L:60%, N:26%, X:13%, Q:0% | Lungegårdsbakken 160 | 03537 |
| 13 | (-315, 393) | -346..-260 / 364..438 | 80 | 6 | 5 | 0.24/1.11/1.81 | N:64%, X:35%, Q:1%, L:0% | Jernbanebakken 46; Kong Oscars gate 34 | 03527, 03733, 03752, 03613 |
| 14 | (-442, 297) | -472..-412 / 271..329 | 40 | 2 | 3 | 0.22/1.06/1.12 | N:58%, X:42%, Q:0% | Valborg Platous plass 25; Kaigaten 15 | 03491, 03569, 03574 |
| 15 | (-439, -408) | -445..-422 / -413..-395 | 29 | 0 | 2 | 0.38/0.49/0.62 | L:53%, X:33%, N:12%, Q:1% | Jahnebakken 29 | 03223, 03601 |

### cluster source evidence (max over member features of the 20 m window grade)

| # | NVDB-Z | DTM | mesh | mesh crossfall p95 | DTM crossfall p95 | member centreline m | median macro grade | % area poor tri | % area near structure |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.24 | 0.36 | 0.34 | 0.81 | 0.78 | 7901 | 0.38 | 0 | 10 |
| 2 | 0.16 | 0.16 | 0.16 | 0.48 | 0.47 | 1032 | 0.42 | 0 | 0 |
| 3 | 0.17 | 0.17 | 0.17 | 0.58 | 0.57 | 1263 | 0.21 | 1 | 0 |
| 4 | 0.07 | 0.37 | 0.34 | 0.88 | 0.69 | 1212 | 0.30 | 1 | 93 |
| 5 | 0.06 | 0.31 | 0.10 | 0.19 | 0.25 | 419 | 0.26 | 0 | 38 |
| 6 | 0.17 | 0.18 | 0.18 | 0.10 | 0.08 | 402 | 0.17 | 1 | 0 |
| 7 | 0.12 | 0.13 | 0.13 | 0.25 | 0.25 | 263 | 0.24 | 0 | 0 |
| 8 | 0.07 | 0.31 | 0.10 | 0.34 | 0.33 | 387 | 0.29 | 1 | 63 |
| 9 | 0.06 | 0.30 | 0.24 | 0.15 | 0.31 | 850 | 0.17 | 1 | 64 |
| 10 | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 | 491 | 0.09 | 1 | 0 |
| 11 | 0.11 | 0.17 | 0.11 | 0.11 | 0.45 | 451 | 0.33 | 0 | 25 |
| 12 | 0.16 | 0.16 | 0.17 | 0.09 | 0.10 | 55 | 0.17 | 0 | 0 |
| 13 | 0.12 | 0.12 | 0.12 | 0.13 | 0.12 | 224 | 0.13 | 1 | 0 |
| 14 | 0.06 | 0.08 | 0.07 | 0.04 | 0.03 | 170 | 0.14 | 0 | 0 |
| 15 | 0.10 | 0.02 | 0.02 | 0.09 | 0.01 | 142 | 0.20 | 1 | 0 |

### worst features by over-limit area

| feature id | class | type_veg | name/address | area m2 | over m2 | % over | >45deg m2 | max g | median g | elong | NVDB-Z win | DTM win | mesh win | mesh cross p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f-o3e-default-0000003634 | road | Enkel bilveg | Byfjellene | 3749 | 2507 | 67 | 417 | 3.40 | 0.25 | 1.8 | 0.16 | 0.16 | 0.16 | 0.48 |
| f-o3e-default-0000003517 | road | Enkel bilveg | Forskjønnelsen | 1998 | 1266 | 63 | 279 | 3.35 | 0.24 | 4.0 | 0.14 | 0.14 | 0.14 | 0.55 |
| f-o3e-default-0000003596 | road | Enkel bilveg | Fjellveien | 902 | 826 | 92 | 109 | 1.95 | 0.34 | 6.5 | 0.24 | 0.25 | 0.25 | 0.44 |
| f-o3e-default-0000003509 | road | Enkel bilveg | Fjellveien | 1284 | 661 | 51 | 150 | 2.46 | 0.17 | 14.2 | 0.04 | 0.04 | 0.04 | 0.31 |
| f-o3e-default-0000003557 | road | Enkel bilveg | Øvre Kalfarlien | 1199 | 659 | 55 | 230 | 3.54 | 0.24 | 7.8 | 0.10 | 0.11 | 0.11 | 0.59 |
| f-o3e-default-0000003523 | road | Enkel bilveg | Forskjønnelsen | 1059 | 649 | 61 | 247 | 4.19 | 0.28 | 10.6 | 0.10 | 0.10 | 0.10 | 0.56 |
| f-o3e-default-0000003508 | road | Enkel bilveg | Fjellveien | 1235 | 634 | 51 | 152 | 2.84 | 0.17 | 14.8 | 0.14 | 0.09 | 0.09 | 0.34 |
| f-o3e-default-0000003535 | road | Enkel bilveg | Kalfarlien | 1861 | 587 | 32 | 142 | 3.68 | 0.08 | 12.3 | 0.08 | 0.08 | 0.08 | 0.18 |
| f-o3e-default-0000003561 | road | Enkel bilveg | Øvre Kalfarlien | 1195 | 522 | 44 | 168 | 3.47 | 0.13 | 5.9 | 0.13 | 0.11 | 0.11 | 0.33 |
| f-o3e-default-0000003519 | road | Enkel bilveg | Forskjønnelsen | 858 | 504 | 59 | 117 | 4.19 | 0.20 | 3.9 | 0.12 | 0.12 | 0.13 | 0.30 |
| f-o3e-default-0000003558 | road | Enkel bilveg | Øvre Kalfarlien | 992 | 439 | 44 | 159 | 3.86 | 0.09 | 12.5 | 0.05 | 0.05 | 0.05 | 0.53 |
| f-o3e-default-0000003503 | road | Enkel bilveg | Endregården | 712 | 425 | 60 | 110 | 3.15 | 0.26 | 11.0 | 0.11 | 0.10 | 0.10 | 0.59 |
| f-o3e-default-0000003564 | road | Enkel bilveg | Beiteveien | 798 | 418 | 52 | 89 | 2.18 | 0.16 | 15.3 | 0.13 | 0.11 | 0.12 | 0.48 |
| f-o3e-default-0000003623 | road | Enkel bilveg | Ole Irgens' vei | 780 | 384 | 49 | 47 | 2.69 | 0.15 | 9.8 | 0.14 | 0.13 | 0.14 | 0.39 |
| f-o3e-default-0000003591 | road | Enkel bilveg | Beiteveien | 834 | 364 | 44 | 71 | 2.30 | 0.12 | 10.3 | 0.07 | 0.08 | 0.08 | 0.53 |

stage B: UTM33->ENU affine max residual over the region 0.0026 m (plan mapping only; DTM sampled in UTM; mesh sampled in ENU)

## Appendix B: Rotterdam (stage A only)

### ROT: Validator definition and reproduction

```
{
 "area_over_45deg_m2": 20.509468926708834,
 "area_over_limit_m2": 661.8463106418117,
 "drivable_area_m2": 90708.45169316941,
 "excluded_down_facing": 18682,
 "excluded_vertical": 12732,
 "features_over_limit": 142,
 "max_angle_deg": 83.39438680686759,
 "max_grade": 8.635337789904094,
 "p50_grade_area_weighted": 0.022849659872801204,
 "p99_grade_area_weighted": 0.12553534640166297,
 "population_up_nonvertical": 149704,
 "share_over_45deg_by_3d_area": 0.0004902428407689189,
 "share_over_45deg_by_plan_area": 0.0002261031749950292,
 "share_over_45deg_by_triangle_count": 0.002351306578314541,
 "share_over_45deg_of_over_limit_area": 0.03098826509559327,
 "share_over_limit_by_3d_area": 0.007931258634253471,
 "share_over_limit_by_plan_area": 0.0072964128290997,
 "share_over_limit_by_triangle_count": 0.030727301875701385,
 "triangles_drivable_all": 181118
}
```

### grade_histogram

| grade (tan) | angle (deg, atan) | triangles | plan area m2 | % plan area | % 3D area | % triangles |
|---|---|---|---|---|---|---|
| 0 - 0.05 | 0.0 - 2.9 | 130085 | 84702 | 93.4 | 93.3 | 86.9 |
| 0.05 - 0.1 | 2.9 - 5.7 | 12699 | 4714 | 5.2 | 5.2 | 8.5 |
| 0.1 - 0.15 | 5.7 - 8.5 | 2320 | 631 | 0.7 | 0.7 | 1.5 |
| 0.15 - 0.25 | 8.5 - 14.0 | 1630 | 400 | 0.4 | 0.4 | 1.1 |
| 0.25 - 0.5 | 14.0 - 26.6 | 1914 | 174 | 0.2 | 0.2 | 1.3 |
| 0.5 - 1 | 26.6 - 45.0 | 704 | 67 | 0.1 | 0.1 | 0.5 |
| 1 - 2 | 45.0 - 63.4 | 242 | 15 | 0.0 | 0.0 | 0.2 |
| 2 - 5 | 63.4 - 78.7 | 79 | 4 | 0.0 | 0.0 | 0.1 |
| >= 5 | 78.7 - 90 | 31 | 1 | 0.0 | 0.0 | 0.0 |

### by_class

| class | triangles | area m2 | over 0.15 m2 | % of class | >45deg m2 | % of class | % of all over-limit |
|---|---|---|---|---|---|---|---|
| road | 149298 | 90645 | 661 | 0.7 | 21 | 0.02 | 99.9 |
| bridge_structure | 406 | 63 | 1 | 1.3 | 0 | 0.00 | 0.1 |

### by_class_type_zrule

| class | NVDB type_veg | z_rule | features | area m2 | over 0.15 m2 | % of group | >45deg m2 |
|---|---|---|---|---|---|---|---|
| road | - | dtm_field_graded | 418 | 74160 | 658 | 0.9 | 20 |
| road | - | deck_fit_blend_rule_clamp | 7 | 16485 | 3 | 0.0 | 0 |
| bridge_structure | - | deck_fit_blend_rule_clamp | 1 | 63 | 1 | 1.3 | 0 |

### taxonomy

| exclusive category (priority top to bottom) | triangles | area m2 | % of over-limit | % of drivable area | >45deg m2 | median grade |
|---|---|---|---|---|---|---|
| S_structure_adjacent_or_own | 418 | 65 | 9.9 | 0.07 | 3 | 0.45 |
| Q_poorly_conditioned | 1722 | 33 | 5.0 | 0.04 | 0 | 0.22 |
| N_micro_relief_macro_flat | 1859 | 426 | 64.4 | 0.47 | 5 | 0.20 |
| L_steep_longitudinal | 128 | 32 | 4.8 | 0.03 | 2 | 0.44 |
| X_cross_slope | 349 | 70 | 10.5 | 0.08 | 1 | 0.23 |
| M_steep_axis_undetermined | 124 | 36 | 5.4 | 0.04 | 9 | 0.68 |

### long_lat

| over-limit triangle component (feature PCA axis; per-triangle gradient) | area m2 |
|---|---|
| longitudinal only (|g_l|>0.15, |g_t|<=0.15) | 82 |
| lateral only | 334 |
| both components > 0.15 | 66 |
| axis unreliable (feature elongation < 2) | 104 |

### quality

| population | triangles | median plan area m2 | median 3D area m2 | median aspect | p95 aspect | % poor (count) | % poor (area) | median roughness |g - g_6m| | median macro grade |
|---|---|---|---|---|---|---|---|---|---|
| g <= 0.15 | 145104 | 0.023 | 0.023 | 44.7 | 629.8 | 75.8 | 6.7 | 0.01 | 0.024 |
| 0.15 < g <= 1 | 4248 | 0.019 | 0.021 | 7.7 | 154.5 | 41.0 | 5.3 | 0.24 | 0.071 |
| g > 1 (45 deg) | 352 | 0.033 | 0.072 | 3.3 | 32.1 | 17.3 | 1.5 | 1.30 | 0.236 |
| over-limit & macro(6 m) <= 0.15 | 3222 | 0.019 | 0.022 | 7.7 | 159.9 | 41.2 | 6.1 | 0.26 | 0.050 |

### near_structure_classes

| within 6 m (plan) of class | drivable area m2 | over-limit m2 | % over | >45deg m2 | over-limit m2 on class=road |
|---|---|---|---|---|---|
| bridge_structure | 13953 | 65 | 0.5 | 3 | 64 |
| bridge_pier | 2287 | 0 | 0.0 | 0 | 0 |

### by_width_rule

| class | width_rule | features | area m2 | over m2 | % over | >45deg m2 |
|---|---|---|---|---|---|---|
| road | None | 425 | 90645 | 661 | 0.7 | 21 |
| bridge_structure | None | 1 | 63 | 1 | 1.3 | 0 |

### bridge_structure_over_limit

| feature | area m2 | over m2 | median grade | max grade | z_rule | name |
|---|---|---|---|---|---|---|
| f-o3e-default-0000001779 | 63 | 1 | 0.020 | 0.68 | deck_fit_blend_rule_clamp | - |

### clusters (15 m cell 8-connected components of over-limit triangles; 54 total; top 15)

| # | centroid (E, N) m | bbox E / N m | over m2 | >45deg m2 | feat | grade p50/p95/max | taxonomy share | streets (m2) | top fids (last 5) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | (-443, 323) | -504..-281 / 173..371 | 169 | 1 | 28 | 0.19/0.44/1.57 | N:98%, Q:1%, X:0%, L:0% | - 169 | 04400, 04395, 03613, 04628 |
| 2 | (-494, 447) | -506..-451 / 410..489 | 110 | 6 | 4 | 0.32/1.24/4.09 | N:52%, L:27%, X:19%, Q:2% | - 110 | 04225, 04224, 04097, 03771 |
| 3 | (-388, 440) | -447..-286 / 408..495 | 97 | 0 | 10 | 0.24/0.46/1.77 | N:75%, X:22%, Q:3% | - 97 | 04100, 04261, 03643, 03771 |
| 4 | (-74, 361) | -82..-69 / 352..368 | 63 | 3 | 1 | 0.45/0.91/3.63 | S:100%, N:0% | - 63 | 04242 |
| 5 | (-113, 420) | -117..-111 / 406..431 | 40 | 1 | 3 | 0.22/0.66/1.79 | N:74%, X:25%, Q:1% | - 40 | 03610, 03611, 03588 |
| 6 | (-175, 485) | -221..-147 / 460..498 | 39 | 0 | 4 | 0.18/0.38/1.11 | N:53%, X:36%, Q:11% | - 39 | 03786, 03643, 04701, 03569 |
| 7 | (77, -400) | 71..84 / -404..-396 | 36 | 9 | 1 | 0.68/4.32/8.64 | M:99%, Q:1% | - 36 | 04356 |
| 8 | (-89, 275) | -125..-67 / 201..332 | 25 | 0 | 5 | 0.29/0.60/1.29 | N:70%, Q:17%, L:7%, X:6% | - 25 | 04564, 04129, 04103, 04553 |
| 9 | (-357, 63) | -402..-326 / 31..90 | 20 | 0 | 2 | 0.21/0.48/0.67 | N:64%, Q:33%, X:1%, L:1% | - 20 | 04067, 04066 |
| 10 | (-207, 183) | -224..-181 / 172..196 | 6 | 0 | 3 | 0.21/0.25/0.36 | N:96%, Q:3%, X:1% | - 6 | 04337, 03745, 04615 |
| 11 | (406, -237) | 400..412 / -239..-222 | 5 | 0 | 2 | 0.15/0.15/0.20 | N:84%, Q:14%, X:2% | - 5 | 04568, 04427 |
| 12 | (-303, 493) | -314..-301 / 484..496 | 5 | 0 | 2 | 0.19/0.33/0.33 | N:100%, Q:0% | - 5 | 04248, 04541 |
| 13 | (-463, -21) | -500..-422 / -38..-0 | 4 | 0 | 9 | 0.18/0.24/0.71 | N:90%, Q:10% | - 4 | 03704, 03702, 03703, 03668 |
| 14 | (-207, 298) | -252..-185 / 280..307 | 4 | 0 | 5 | 0.19/0.36/0.83 | N:76%, Q:24% | - 4 | 04140, 04598, 04679, 04550 |
| 15 | (400, 316) | 379..412 / 285..333 | 4 | 0 | 4 | 0.21/0.25/0.25 | N:73%, Q:27% | - 4 | 04166, 04146, 04247, 04151 |

### worst features by over-limit area

| feature id | class | type_veg | name/address | area m2 | over m2 | % over | >45deg m2 | max g | median g | elong | NVDB-Z win | DTM win | mesh win | mesh cross p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f-o3e-default-0000004400 | road |  |  | 282 | 94 | 33 | 0 | 1.57 | 0.04 | 10.3 | nan | nan | nan | nan |
| f-o3e-default-0000004242 | road |  |  | 128 | 63 | 50 | 3 | 3.63 | 0.14 | 1.9 | nan | nan | nan | nan |
| f-o3e-default-0000004225 | road |  |  | 86 | 56 | 65 | 6 | 4.09 | 0.23 | 3.3 | nan | nan | nan | nan |
| f-o3e-default-0000004100 | road |  |  | 268 | 54 | 20 | 0 | 1.07 | 0.08 | 20.8 | nan | nan | nan | nan |
| f-o3e-default-0000004224 | road |  |  | 789 | 45 | 6 | 1 | 1.50 | 0.02 | 3.6 | nan | nan | nan | nan |
| f-o3e-default-0000004395 | road |  |  | 282 | 44 | 16 | 0 | 1.19 | 0.03 | 4.4 | nan | nan | nan | nan |
| f-o3e-default-0000003786 | road |  |  | 338 | 38 | 11 | 0 | 1.11 | 0.02 | 2.0 | nan | nan | nan | nan |
| f-o3e-default-0000004356 | road |  |  | 381 | 36 | 9 | 9 | 8.64 | 0.02 | 1.6 | nan | nan | nan | nan |
| f-o3e-default-0000004261 | road |  |  | 457 | 27 | 6 | 0 | 1.77 | 0.06 | 5.8 | nan | nan | nan | nan |
| f-o3e-default-0000003610 | road |  |  | 434 | 26 | 6 | 1 | 1.79 | 0.03 | 2.8 | nan | nan | nan | nan |
| f-o3e-default-0000004067 | road |  |  | 711 | 17 | 2 | 0 | 0.67 | 0.02 | 7.3 | nan | nan | nan | nan |
| f-o3e-default-0000003611 | road |  |  | 41 | 15 | 36 | 0 | 1.31 | 0.13 | 14.1 | nan | nan | nan | nan |
| f-o3e-default-0000003613 | road |  |  | 495 | 12 | 2 | 0 | 0.66 | 0.01 | 17.1 | nan | nan | nan | nan |
| f-o3e-default-0000004564 | road |  |  | 620 | 10 | 2 | 0 | 1.29 | 0.01 | 6.7 | nan | nan | nan | nan |
| f-o3e-default-0000004097 | road |  |  | 443 | 7 | 2 | 0 | 1.41 | 0.04 | 7.6 | nan | nan | nan | nan |
