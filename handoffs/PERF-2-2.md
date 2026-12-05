# PERF-2 checkpoint 2: INCOMPLETE. Heavy work paused by the coordinator; hand-back forced before 'resume'

## Status
- The code change is done and its unit tests pass. No end-to-end check has run yet: the Rotterdam/Bergen
  byte-identity, the before/after timings and the crop diagnosis are all still open.
- Do NOT treat the change as accepted until the release comparison is ACCEPT.

## Done (since PERF-2-1.md)
- `compiler/real/indexed.py` (new): `PolygonalDistance` and `intersects_pairs`. The module doc has the equality argument.
- Wiring:
  - scene.py: zrule water distance goes through `SceneBuilder._polygonal_distance`, cached per geometry object.
  - meshing.py: `_membership` and `check_owner_preservation` use `intersects_pairs`. The failure path re-runs the
    original query, so error messages stay the same.
  - meshing.py: the `conform_partition` extra_lines clip is now one vectorised call.
- `compiler/tests/test_perf2.py`: 14 tests, OK. 2 are skipped until the capture exists. They cover:
  - random polygons with holes;
  - touching multipolygons and an island inside a hole;
  - ties between rings (the brute-force fallback is asserted to fire on exactly the 2 tie points);
  - repeated vertices, Z coordinates, NaN/inf, 2-D input shapes, empty input/geometry, invalid geometry (falls back),
    sub-mm polygons;
  - chunk sizes 1..10000;
  - a check that the comparator catches a 1-ulp perturbation;
  - intersects_pairs on random, touching, invalid and empty inputs;
  - `_membership` against a reference copy;
  - the vectorised extra_lines clip against the old loop, WKB-identical.
- Synthetic speed (LOCAL-MEASURED): 20k points against a 50k-vertex polygon took 12.1 s brute force and 0.25 s indexed,
  bit-identical.
- Frozen copies:
  - out/perf2/frozen_pre: `git archive HEAD compiler`.
  - out/perf2/frozen_post: HEAD plus the PERF-2 changes (git status shows only my files in compiler/).
- Scripts in /home/tecnagamer/open3dearth-data/out/perf2/scripts/:
  - capture.py: records real zrule distance and membership inputs/outputs.
  - crop_diag.py: crop compile that keeps the full error list and the offending owners' local bounds.
  - compare_releases.py: per-file sha256.
  - run_all.sh: stages capture | crop | rot | ber, each flock + nice 19.
- My queued capture job (PID 445652, still waiting on the lock, no child started) was terminated at the pause.
  None of my processes are running.

## Remaining (exact continuation, after the coordinator says resume)
1. `bash /home/tecnagamer/open3dearth-data/out/perf2/scripts/run_all.sh capture crop rot ber > /home/tecnagamer/open3dearth-data/out/perf2/run_all.log 2>&1`
   - Total about 20 min plus lock wait.
   - 'rot' and 'ber' each run pre then post back to back in hooks mode; output goes to out/perf2/raw/*.json.
2. Run the captured-data tests:
   `PYTHONPATH=. python -B -m unittest compiler.tests.test_perf2`
3. Compare releases:
   - `python -I -B scripts/compare_releases.py builds/rot_pre/releases/* builds/rot_post/releases/* raw/cmp_rot.json`
   - the same for ber, and for rot_capture against rot_post.
   - Expected: every product file identical. manifest.json and ledger.json may differ only through the code digest;
     verify that by diffing the JSON.
   - ownership.json must be identical: that is the exact-gate result.
4. If anything differs: STOP. Revert the wiring of the offending site, keep the others, and report.
5. Crop diagnosis: from raw/crop_a25.json and crop_a50.json, take the owners and local bounds of each DOUBLE_OWNERSHIP
   error and decide which case applies:
   - (a) pieces clipped at the crop bbox meet a feature whose deck fit, pointcloud or derived input was computed for
     the full slice and is not cropped. Only rasters are cropped; vectors are bbox-filtered; derived deck fits are
     probably not. That would be a crop artefact.
   - (b) a real compiler boundary bug (clip and partition at the region ring producing coincident claims). That matters
     for adjacent regions.
   - Write the diagnosis only; do not fix it.
6. Write handoffs/PERF-2-final.md: design note, equality evidence, timing table, residuals.

## Not done / residuals
- run_correction distance (8 s) is left unchanged: its inverse-distance weighting needs every run's distance, so there
  is no exact pruning.
- `_box_pairs` (9 s) is in ownership_exact.py, which this task may not edit.
- Partition union_all/polygonize are GEOS-bound and left unchanged.
