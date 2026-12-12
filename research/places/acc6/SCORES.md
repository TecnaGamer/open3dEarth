# ACC-6 scores: one fix round on the ACC-5 review (level 29c-fixed = out/acc6, o3e_fellspoint_29c_fixed)

All numbers LOCAL-MEASURED. Review input: research/places/acc5/REVIEW.md. Design basis: research/places/acc5/DESIGN.md (the predicate and canonical form below supersede its section 3 text). Region file compiler/real/regions/fellspoint_place3_acc6r.json (copy of acc5r, corners OFF). Data: <data>/build/tmp/acc6, <data>/derived/acc6_2026-12-11, <data>/out/acc6. Marking producers untouched.

## Fixes (code: compiler/adapters/beamng/lidar_shapes.py, build.py/run.py unchanged by this round, tests compiler/tests/test_acc5.py)
| finding | fix |
|---|---|
| 2 grid consistency | `footprint_matches` snaps BOTH outlines to the 1 mm grid and compares snapped-vs-snapped in integer-mm units with an explicit quantisation allowance of one grid step along the boundary: symdiff <= 0.01 m2 + perimeter x 1 mm, Hausdorff <= 0.05 m + 1 mm. Any true drift inside the documented tolerance binds at every grid phase (a snapped edge moves by at most 1 mm for a sub-mm true move). The allowance enlarges the area bound by 0.03 m2 for a 30 m outline (measured real max 0.0024 m2); the purpose of the tolerance (same building vs a different one) is unchanged. Fixtures: 0.0004->0.0005 and 0.0005->0.0014 moves bind at 11 phases each; a true 2 cm move (0.2 m2) is rejected at 11 phases; the 364 real shells that failed the first ACC-5 predicate bind (685/685); every different-building fixture is still rejected. |
| 3 ring validity | `_canon_ok` rebuilds the stored rings without repair and requires: integer bounded rings, `is_valid` (no self-touch, spike, bowtie, overlapping members), positive area, and the stored form equals its own canonical form (start vertex, orientation, collinear points). Any failing record rejects the whole file. The producer asserts the same on what it writes. Provenance limit (documented residual, not changed): an UNPINNED file can carry the current outline with a stale mesh; the SHA pin (`--building-shapes-sha256`) is the provenance control and the digest authenticates neither provenance nor the mesh-to-footprint association. |
| 4 render | `render_all` calls `load_shapes` (same validation and binding) before drawing. |
| 5 epsilon, collinear | integer-mm limits (`_SD_MM2`, `_HD_MM`) with a 1e-3 mm2/mm noise term; inclusive limit fixture (10 m edge moved 4 mm binds, 5 mm rejects); collinear vertices removed in the canonical form (hash equal with and without a midpoint). |
| 6 strict mode | `require_bound` rejects any file whose version is not lidar-shapes@4, before counting shells (fixture: v3 with zero corrected records). |
| 7 tests | Forwarding test CLI (`run.py build --require-bound-shapes`) -> `build.build(require_bound_shapes=)` -> `LS.apply(..., require_bound)`, default False; grid-phase, inclusive-limit, Hausdorff-limit, spike, bowtie, overlapping, non-canonical, collinear fixtures; render fixture. |

## Tests and mutations
test_acc5 25 OK (was 17); test_acc2 26, demo14, lidar1, hgt1, demo23, demo22, pav1, roof1 all OK. 13 temporary source mutations, each reverted: strict validity off, canonical-idempotence off, area allowance off, Hausdorff allowance off, simplify off, strict mode needing shells, render check off, tolerance widened, whole check off, hash unchecked, default-version leak, build.py forwarding off: all DETECTED. One SURVIVED: removing the 1e-3 epsilon (`no_eps`): with integer coordinates the overlay area is exact on every fixture I could construct, so the epsilon is a defensive term with no reproducing fixture.

## Level 29c-fixed and identity
| check | result |
|---|---|
| chain | compile (incl. ownership gate), remap, pav, roof, build, check --obstruction (pass), check --zip (level_identity_ok, problems []) all exit 0; second build `diff -rq build det` empty |
| binding | 685 of 685 bound (662 exact, 23 drifted, max symdiff 0.00242 m2, max Hausdorff 0.0016 m) |
| geometry vs 29b / 29c | release identical to 29b; shell meshes and rungs identical record by record (590 regularised, 95 unregularised); package files identical to 29b and 29c except name carriers (info.json, items.level.json, main.materials.json persistentId, preview jpg file name with identical bytes), build_report.json (binding block, shapes sha, level name), check_report.json, README; zip 190,651,375 bytes (level name is longer) |
| shapes file | 6,473,820 bytes (ACC-5: 6,504,188, collinear points removed) |
| identity | see below |
Identity (all MET): default producer sha 7196a55bcb52...b991d reproduced; Rotterdam demo35 `diff -rq` empty; Fells default-off release differs only in manifest.json.

## Residuals
A reused id whose new outline lies within tolerance (+ grid allowance) still binds (finding 1, rejected, by design). Unpinned files have no provenance control beyond the SHA pin. Unbound @1-@3 files still load by default (warning). Not seen in game; no renders.
