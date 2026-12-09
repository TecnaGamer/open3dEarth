# PLACE-3 final: larger Fells Point release, north past Eastern Avenue

Date 2026-12-08. Role: implementer (data and compile). Nothing committed. `<data>` = the data root.
Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED, ESTIMATE.

## 1. Result (LOCAL-MEASURED)
- Release: `<data>/out/place3/run1/releases/fb6b5cc0e93470e3ff7e9b8bbc6677e74f8a9fd8f943d81867aadd6499d8e069`
- Region `compiler/real/regions/fellspoint_place3.json`: x 362330..362830, y 4349100..4349850 (EPSG:6347). The old
  region and releases are untouched. Only name, box, input paths and pins, and viewer centre differ.
- 2,577 features: building 1,179, tree 817, road 375, road_centerline 164, terrain 40, water 1, bank_wall 1.
- Exact ownership gate OK (no errors, 2,844 stacked pairs). verify-region OK. Two fresh builds identical (same release
  id, 10 of 10 files; `<data>/out/place3/determinism.txt`). The BeamNG `Release()` reader loads it.
- `ownership_exact.py`, `validate/policy.py` and adapter code not touched.
- VAL validator suite (not the compile gate): FAIL, same check names as PLACE-2 section 6 (17 down-facing roof
  triangles, 4 self-overlaps, 11 road grade breaks, 24 centreline profiles, 3 sunk buildings, 528 m2 over slope limit,
  bank 91 m unclosed, one step edge). Report `<data>/out/place3/validate.{json,txt}`.

## 2. Generator defect found and fixed
- First compile failed the gate: 2 DOUBLE_OWNERSHIP building x building (way/336287371 x 336287397,
  way/336288260 x 336288264).
- Cause: `scene_osm.clean_footprints` judged "unchanged" by vertex-only Hausdorff distance. Removing a 4 cm strip
  that closes a courtyard notch moves no vertex off the other outline, so the uncleaned source polygon was kept.
- Fix: removed area above 1e-6 m2 also counts as a change (footprint then INFERRED, move measured on densified
  outlines). Test `test_thin_strip_over_notch_removed` fails on HEAD code and passes now.
- The old region's 695 cleaned footprints are identical before and after the fix.
- Tests run: test_place2 (23), test_rev4 (29), test_attr1 (25), test_evidence (7): OK. Full suite not run.

## 3. Terms
- `us.usgs.3dep@2` -> `@3`: the same three products plus the three new derived crops, each bound to its sha256, same
  PUBLISHED / DEDUCED labels (`terms/registry.json`, `attribution.json`, one line in DESIGN_PLACE2.md).
- The registry digest changed, so `attribution` refuses releases built before this.
- Pre-existing gap: `compiler attribution` fails on the Fells Point release with `LICENCE_UNKNOWN`
  (`LicenseRef-USGS-3DEP-Terms`). HEAD code does the same on the REV4-FIX release. Not fixed here.
- New box derivation: DEM minus lidar ground median -1 mm; water-class median +70 mm (sea level unchanged); OSM
  alignment score 0.982 at zero shift.

## 4. New data (public sources, queried by bounding box -76.5964, 39.2803, -76.5903, 39.2873 or by street polyline)
Manifests in each directory record URL, time, licence and sha256.
- `<data>/raw/osm_fellspoint_north_2026-12-08` (Overpass, ODbL 1.0).
- `<data>/raw/city_gis_fellspoint_north_2026-12-08` (city real_property, item licence CC BY 3.0 as recorded by
  PLACE-1; no owner, mailing, sale or value fields). Evaluation only, not a release input.
- `<data>/raw/mapillary_fellspoint_north_2026-12-08` (CC BY-SA 4.0): 1,207 photos found, 982 downloaded (317 MB),
  Eastern Avenue within 60 m and South Broadway north of y 4349600 within 30 m. No panoramas. The first run hit its
  timeout before writing a manifest; it was resumed over an empty stub manifest, reusing the images.
- DEM and lidar tiles reused; derived crops in `<data>/derived/fellspoint_2026-12-08/place3`.
- Data root 120 GB of the 150 GB cap.

## 5. Priority building check
- A requested building near the new Eastern Avenue frontage was located from local data and has enough street photos
  facing it. Details are kept with the private data, not in this repository.

## 6. Commands
As PLACE-2-final section 4 with the place3 region, derive `--out <data>/derived/fellspoint_2026-12-08/place3`, osm
from the new raw directory, compile `--out <data>/out/place3/run1` (and `run2`). `<data>/out/place3/fells_a` is the
failed first compile and can be deleted.

## 7. Residuals
- Buildings are clipped at the box edge (x 362830 is 63 m east of the priority building).
- Adapter route and level for the north part are not made (adapter code belongs to others).
- ODbL distribution decision still open.
