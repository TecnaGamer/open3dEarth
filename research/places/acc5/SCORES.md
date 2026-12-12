# ACC-5 scores: footprint-bound shells (level 29c = out/acc5, o3e_fellspoint_29c; compared with level 29b = out/acc3)

All numbers LOCAL-MEASURED. Design: DESIGN.md (fixed before the code; one design correction during the run, below). Data: <data>/build/tmp/acc5 (scripts, mut.py), <data>/derived/acc5_2026-12-11, <data>/out/acc5. Region file: compiler/real/regions/fellspoint_place3_acc5r.json (copy of acc3r, corners OFF).

## What changed
lidar_shapes.py: `lidar-shapes@4` (written only with `run --bind-footprints`), `released_footprints`, `canonical_footprint`, `footprint_sha256`, ONE predicate `footprint_matches` (symmetric difference <= 0.01 m2 and Hausdorff <= 0.05 m, both sides in canonical 1 mm form), `load_shapes(..., require_bound, report)`, `apply(..., require_bound)` attaching `binding`. build.py/run.py: `--require-bound-shapes` (default off); `building_shapes.binding` in build_report.json only for @4. @1-@3 files still load, as unbound, with a stderr warning.

Design correction made during the run (not a threshold change): the first predicate compared the snapped outline with the raw current outline; on the real release 364 of 685 shells were then rejected (pav step failed closed, as designed) because 1 mm snapping alone moves a long outline by up to 0.04 m2. Both sides are now compared in canonical form; unit test with sub-mm noise added; mutation `compare_raw` detected.

## Acceptance (B1-B5 of DESIGN.md)
| id | result |
|---|---|
| B1 identity | MET. Default producer on the PIER-1 release: sha 7196a55bcb52...b991d (byte-identical). Unit golden (test_acc2) unchanged. Rotterdam demo35 `diff -rq` empty. Fells default-off release differs only in manifest.json. |
| B2 binding | MET. @4 file made on the PIER-1 release, remapped to the 28b release (tools/remap_ids.py unchanged), loads: 685 of 685 bound (662 exact canonical match, 23 drifted, max symmetric difference 0.00234 m2, max Hausdorff 0.0016 m; the 23 equals ACC-3 C5). Tolerance 0.01 m2 is 4x the measured maximum. |
| B3 rejection | MET (test_acc5, 17 tests): reused id with the footprint of each other building, shifted 1 m, enlarged, hole, extra multipolygon member, half outline: all rejected naming ids and measured difference; missing/corrupt/stale-hash/float/2-point/empty footprint rejected; vertex order/start/orientation/multipolygon order permutations bind; 1 mm drift binds, 3 mm on a long edge (0.02 m2) and 0.5 m rejected; @3 file loads unbound with warning and fails with `require_bound`. |
| B4 level 29c | MET. compile, remap, pav, roof, build, check --obstruction (pass true), check --zip (level_identity_ok, problems []), compile `ownership` step all exit 0; second build `diff -rq build det` empty. Compile release id equals 29b (88c56ad7...). Shells 685 (590 regularised, 95 unregularised), meshes and rungs identical record by record to the 29b file; only added fields are footprint and footprint_sha256. Package vs 29b: every geometry file byte-identical (visual and collision); differing files are only name carriers (info.json, items.level.json, main.materials.json persistentId derived from the level name, preview jpg file name; content identical), build_report.json (binding block, shapes sha, level name), check_report.json (level name), README. Zip size identical (190,648,343 bytes). |
| B5 tests / mutations | MET. test_acc5 17 OK; test_acc2 26, test_demo14 21, lidar1 9, hgt1 28, demo23 21, demo22 10, pav1 18, roof1 18 OK. 12 temporary source mutations (check off, area tolerance widened, tolerance zero, Hausdorff off, hash unchecked, normalize off, producer writes wrong footprint, require_bound off, @4 treated as unbound, version leaks into default, @4 not in accepted versions, compare raw) each detected; source restored. |

## Costs
Shapes file 6,040,789 -> 6,504,188 bytes (+7.7 %; median 33 ring vertices per footprint, max 158). Loader adds one pass over the release's building triangles plus one shapely comparison per shell.

## Not covered
Unbound @1-@3 files still load (default), so the hole stays open for them until the owner makes `--require-bound-shapes` the default or retires those files. A reused id whose new building has an outline within 0.01 m2 / 0.05 m of the old one binds, by definition. Not seen in game; no renders.

## Erratum (ACC-6, after review research/places/acc5/REVIEW.md)
The B2/B3 results above stand for the data they measured, but the review found the ACC-5 predicate inconsistent across the 1 mm grid (finding 2, P1), the stored rings not strictly validated (3), `render` bypassing the check (4), a float epsilon at the inclusive limit and collinear points changing the hash (5), `--require-bound-shapes` passing a v1-v3 file without corrected records (6) and missing forwarding/boundary tests (7). Finding 1 (a 1-2 mm change still binds) is rejected: that is the same building at the 1 mm grid, and the tolerance exists because 23 real footprints drift up to 0.0023 m2 between releases. All of 2-7 are fixed in ACC-6; see research/places/acc6/SCORES.md. The "B4 level 29c" build (out/acc5) is superseded by out/acc6 (its @4 file contains collinear vertices that the strict loader now refuses as non-canonical).
