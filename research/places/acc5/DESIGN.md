# ACC-5 design note: bind each shell to the footprint it was made from (written before any code)

Task ACC-5, 2026-12-11. Owner decision (requirements item 21f). Input: research/places/acc2/REVIEW.md finding 3 (P1, pre-existing), acc2/DESIGN.md, acc3/DESIGN.md, handoffs/ACC-3-final.md. Evidence labels as in AGENTS.md.

## 1. What is wrong today (read from code)
`load_shapes` (compiler/adapters/beamng/lidar_shapes.py) validates the file kind, frame digest, sha, building id, mesh closure and that the shell lies within FOOTPRINT_MARGIN_M (3 m) of the released building's collision bbox. Nothing ties a shell to the footprint it was measured on. `tools/remap_ids.py` re-keys by external key and never looks at geometry. If a later release reuses a feature id for another building (or a building is edited), a pinned old file replaces its visual AND collision mesh whenever the new building lies within 3 m of the old bbox. DEDUCED from code, not reproduced in a real release.

## 2. Root invariant
A shell applies only to the building footprint it was produced from. The footprint is the shell's identity; the feature id is only a key to find the candidate.

## 3. The ONE mechanism
Each shell record of a `lidar-shapes@4` file carries `footprint` (canonical quantised outline of the RELEASED building the producer replaced, i.e. `Building.footprint`, the union of its up-facing triangles; not the shell outline, so regularised vs raw shell outline is irrelevant) and `footprint_sha256` (hash of that canonical form). `load_shapes` recomputes the footprint of the released building it is about to replace, with the same function, and applies ONE predicate `footprint_matches(stored, current)`; any record failing it makes the whole file fail closed with `ShapeError` naming count, ids (first 10) and the measured difference.
- Canonical form: shapely `set_precision(1 mm)` then `normalize` (exterior and hole orientation, start vertex = lexicographic minimum, polygons and holes sorted), coordinates as integer millimetres, `[[ext, hole...], ...]`. Hash = sha256 of its compact sorted JSON. Vertex order, start point, orientation, multipolygon member order and hole order therefore do not change the form.
- Predicate (tolerance, not exact hash): symmetric-difference area <= 0.01 m2 AND Hausdorff distance <= 0.05 m. WHY not exact: a hash of a quantised outline flips when any vertex sits next to a quantisation boundary; ACC-3 C5 measured 23 of 685 footprints drifting between the PIER-1 and 28b releases (max 0.0016 m2, about 1 mm vertex rounding), so an exact hash would reject legitimate files (a 1 mm drift on a 1 cm grid flips about 10 % per vertex). The hash is kept as a stored identity label and integrity check (loader recomputes it from the stored outline; mismatch = corrupt file) and the loader reports how many bind exactly. Both sides are compared in canonical 1 mm form (first implementation compared the snapped outline with the raw current one and wrongly rejected 364 of 685 real shells: snapping alone moves a long outline by up to perimeter x 0.5 mm, 0.01-0.04 m2; recorded as a design correction made during the run, not a threshold change). Measured on the real 28b release in canonical form: max symmetric difference 0.0023 m2, max Hausdorff 0.0016 m. Tolerance 0.01 m2 is 4x that and 5x below the G6 bar (0.05 m2); Hausdorff 0.05 m catches thin spikes that the area bound would admit.
- The decision lives in one function; the hash is not a second decision path.
What it replaces: nothing is removed; the 3 m bbox margin stays as a cheap sanity bound.

## 4. Versions and compatibility (decision)
`lidar-shapes@4` = ladder-or-not shells with footprint binding; written only with the new producer flag `--bind-footprints`. Default producer and `--ladder` outputs are untouched (identity: sha 7196a55b).
`lidar-shapes@1-3` files STILL LOAD, as "unbound": the Rotterdam demo35 identity (pinned @1/@2 file) and every saved release depend on it, and rejecting them would silently invalidate released packages. The loader prints one hard warning line on stderr (count of unbound shells) and `load_shapes(..., report=dict)` returns `unbound: n`; `build --require-bound-shapes` (default off) turns unbound into a ShapeError. Recommendation to the owner: make every new build use `--require-bound-shapes` and regenerate old files as @4; flip the default after the old pinned files are retired.
@4 records: `rung` allowed (ladder optional); a corrected @4 record without a valid footprint, with a hash that does not match its own outline, or with malformed rings is a ShapeError. Build report gains `building_shapes.binding` ONLY for @4 (so older reports stay byte-identical).

## 5. Owners, readers, writers
Writer: `produce` (+ `write_shapes`). Reader: `load_shapes` (via `apply`) for build.py, pavilion.py, roof_elements.py, height_facts. `remap_ids.py` re-keys the file as text; the footprint fields contain no ids (checked), so remap keeps binding valid and the loader verifies it against the release it is loaded for. Footprint helper `released_footprints(rel)` shares `_poly_of_tris` with `Building` (single source of the footprint definition).

## 6. Failure cases and answers
- Reused id with different footprint: rejected (fixture). Id reused for the same outline: binds (it IS the same footprint; the shell is geometrically valid for it).
- Drift 0.0016 m2: binds (tolerance). Drift above 0.01 m2 or 0.05 m: rejected.
- Vertex order/start/orientation, multipolygon order, holes: canonical form and symmetric difference are insensitive (tests).
- Float quantisation at the boundary: the decision uses geometry difference, not hash equality; hash is exact only as a label.
- Regularised vs raw outline: the stored footprint is the released building's, never the shell's.
- Remap: ids rewritten, footprints untouched; loader verifies in the target release.
- Partial write/crash: unchanged (file + sha file, pinned sha). Missing building footprint in release: ShapeError (already: no collision).
- Cost: `released_footprints` unions up-facing triangles of all buildings once per load (producer already does this for 1179 buildings).
- Size: ~30 vertices x 685 shells, measured in SCORES.

## 7. Acceptance criteria (fixed before running)
B1 identity: default producer still reproduces 7196a55b; unit golden (test_acc2) unchanged; Rotterdam demo35 `diff -rq` empty; Fells default-off release differs only in manifest.json.
B2 binding: an @4 file made on the PIER-1 release loads against the remapped 28b release: 685 of 685 shells bind (report exact/drift counts and max drift).
B3 rejection: a fixture with reused id (footprint of another building, shifted outline, enlarged by 0.05 m2, hole added, multipolygon changed) is rejected; mutated file hash, missing footprint, malformed rings rejected; drift of 1 mm and 5 mm vertex jitter below tolerance binds; vertex order/start/orientation permutations bind.
B4 level 29c (out/acc5, o3e_fellspoint_29c, region fellspoint_place3_acc5r.json, corners OFF): full chain exit 0, second build identical, check --obstruction and --zip pass, exact ownership gate; building count preserved (685 shells, same rungs); geometry equals level 29b (visual and collision files byte-identical except the shapes file/report binding metadata; differences listed).
B5 tests: fail-first, mutation-checked (check removed, tolerance widened, hash unchecked, canonicalisation off, producer not writing footprint, require_bound off).
ONE round. If blocked, stop and report options.
