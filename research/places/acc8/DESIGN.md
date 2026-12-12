# ACC-8: implementation note, shell binding by observation identity (mechanism M2 of research/places/acc7/DESIGN.md)

Task ACC-8, 2026-12-11. Owner decisions (this session): implement ACC-7 M2 exactly; legacy @1-@3 only on their own release; no opt-out flag; binding is the default everywhere; new version `lidar-shapes@5`; the producer is re-run on the consumed release (no remap for shapes); the ACC-5/6 geometric-tolerance code is dropped. Labels per AGENTS.md.

## 1. What is stored (writer)
`produce(..., prm["bind"])` (CLI `lidar_shapes.py run --bind`, opt-in, combinable with `--ladder`) adds to every record with `status: corrected`, and to no other record:
- `external_keys`: the building's `external_keys` list as read from the release the producer consumed, `[[source, key], ...]`, release order (primary observation first, supporting ones sorted by observation id by `products.feature_record`).
- `observations`: the `observations` list of that feature, same order.
The file version is `lidar-shapes@5`. Header `release` (producer release name) is still written, as a label. Default (no `--bind`): the same code path as before, bytes identical (PIER-1 sha 7196a55b reproduced by the identity run). The `params` header of an @5 file contains `"bind": true`.
Source of the strings: `building_identity(rel)` = `rel.features()` (features.arrow via `product_formats.read_features`), lists of strings only; no float, no geometry, no re-derivation.

## 2. The rule (reader)
`load_shapes_doc(path, rel, sha256, strict, report)` (`load_shapes` and `apply` delegate; `render_all` and all consumers go through it):
1. Bytes read once (`spec.read_bytes`), sha pin checked on those bytes, parsed from those bytes; `render_all` uses the returned parsed doc, so there is no read-then-read race.
2. @5: a pre-pass over the WHOLE file. For every corrected record: the id must be a building of the release; `external_keys` must be a non-empty list of 2-element lists of `str` and `observations` a non-empty list of `str` (else ShapeError, whole file); and `(external_keys, observations) == (release keys, release observations)` with Python `==` on lists of strings (exact bytes of the strings, order sensitive, no normalisation, no set semantics). Mismatching ids are collected; if any, ONE ShapeError names all of them (first 50) and nothing loads. Then the unchanged per-record mesh checks (closed, 3 m margin, rung rules).
3. Legacy @1-@3 (records carry no identity): accepted only if header `release` is a string equal to `rel.dir.name`; anything else (other name, missing, null) rejects the whole file with a message to re-run the producer. A warning is printed that the shells carry no per-building identity. Checked even if the file has zero corrected shells.
4. `strict=True` (CLI `--require-bound-shapes`, now in run.py, pavilion.py, roof_elements.py): additionally refuses every legacy version. Rule 2/3 are not switchable: `load_shapes`, `load_shapes_doc` and `apply` have no `require_bound`/opt-out parameter (test `test_binding_cannot_be_turned_off`). "Require-bound is the default" is realised as: the binding always runs; `strict` is the only knob and only tightens it.
5. Unknown versions (including the never-committed scratch `@4`) are rejected (`SHAPE_VERSIONS`).
Observation id correctness: the release producer `feature_record` verifies each observation id against its body (`Observation.verify_id`) when the release is made, so equal id strings mean equal observation content (DEDUCED from compiler/products.py). The loader does not recompute it.

## 3. Failure cases and answers
| case | result |
|---|---|
| id reuse (serial given to another building) | key and observation lists differ: whole file rejected |
| two ids swapped | rejected, both ids listed |
| split (one way becomes two, or same key edited) | new keys or observation: rejected |
| merge | longer or different lists: rejected |
| edited geometry under the same way id | observation id differs: rejected |
| Codex counterexample (a): two 10 x 30 m wings 50 mm apart reusing the id of the old connected building | wing has its own observation: rejected (fixture) |
| Codex counterexample (b): 45 degree strip, 0.0096 m2 true difference, 11 grid phases | observation differs at every phase: rejected (fixture) |
| missing, null, wrong-typed, empty, partial fields | whole-file ShapeError (fixtures: 14 variants + empty release observations) |
| release feature with no observation (fixture releases only) | cannot bind: rejected (no proof is not a match) |
| ordering | list order is the release's order; reversing or duplicating either list rejects; set comparison would be a mutant caught by tests |
| canonical string form | the strings as stored in features.arrow; JSON round trip of ASCII strings is exact; tampering with case or trailing space rejects |
| multipolygon relation | one external key `relation/N` and one observation: no special case (nothing geometric is compared) |
| partial write / truncated file | unchanged: sha pin mismatch or JSON parse error; `write_shapes` writes the bytes in one call |
| stale version / other release | rejected through the observation lists if any corrected building changed; a legacy file is rejected by the header rule; unchanged buildings keep their shell |
| non-building or unknown id | rejected |
| determinism and platform | no float and no geometry in the decision: same inputs, same verdict on any platform |
| default-off identity | the identity fields are added only inside `if prm.get("bind")`; default producer bytes unchanged |

## 4. remap_ids and the pipeline today (LOCAL-MEASURED, from tools/remap_ids.py and the run scripts)
`tools/remap_ids.py` rewrites every `f-o3e-default-NNNNNNNNNN` occurrence in the listed documents through (class, external key). It is NOT used for shapes any more: shapes are produced on the consumed release (so no id in them needs re-keying), and an old @5 file run through remap would still be checked per building afterwards. It keeps being used for height_facts, facade_observations and tree_evidence (not changed here). If someone remaps a legacy or an @5 file anyway: the legacy header `release` still names the producer release (rejects on the new release); @5 identity strings are untouched by remap (keys and observation ids contain no feature id), so remap makes the ids correct and the identity check then verifies each shell against the new release: a verified re-key, not a blind one.

## 5. Replaces / removed
Removed with the ACC-5/6 working tree (diff kept in research/places/acc5/rejected_acc5_acc6_tolerance.patch, including MARK-3 hunks of build.py/run.py that were uncommitted at that time; those hunks are still in the tree, owned by MARK-3): footprint and footprint hash fields, canonical form, `footprint_matches`, `released_footprints`, `FP_*`, `_canon_ok`, `lidar-shapes@4`, the exact/drifted counters, `report=` tolerance numbers, the opt-in producer flag `--bind-footprints` (now `--bind`), tests/test_acc5.py (replaced by compiler/tests/test_acc8.py). Kept: strict mode and its CLI flag, render through the loader (and now a single read), whole-file reject, `apply` attaching a binding report (`sr.binding`), forwarding tests, mutation harness.

## 6. Tests (compiler/tests/test_acc8.py) and mutations
27 tests: producer identity, default bytes, geometry unchanged by binding, the failure table above, legacy-by-release (match, other, empty, none, case, missing header, zero shells), strict, no opt-out parameter, render single read and rejection, apply report; forwarding CLI -> build -> apply (strict on/off), pavilion and roof_elements forwarding of strict, and the default path (no flag) rejecting a stale @5 file in build, pavilion and roof_elements. The forwarding tests run with a temp out dir and assert nothing appears in the working directory (the old test wrote o.build_timing.json there). Fail-first: the old tree has no `load_shapes_doc`, `building_identity`, `bind` or version @5, so every test of this file errors on it. Mutation harness <data>/build/tmp/acc8/mut.py: 21 temporary source mutations in a copy of the tree, results in SCORES.md. Existing tests that wrote hand-made legacy files without a header `release` (test_demo23 fixture) now carry it.

## 7. Acceptance (from ACC-7 A1-A9; results in SCORES.md)
A1 685/685 bind on the re-produced file, build twice identical; A2/A3/A4/A6 fixtures above; A5 PIER-1 shapes after remap loaded against the consumed release reject exactly 23 ids, regenerated file binds 685; A7 identity (PIER-1 sha, demo35, Fells default-off release); A8 mutations; A9 render. No threshold exists.
