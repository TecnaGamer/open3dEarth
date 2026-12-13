# EDIT-19 findings: the nine EDIT-17 findings on 1dd1241, after the root-cause reassessment (DESIGN.md)

Labels: LOCAL-MEASURED = run on this machine in this task. "Fail-first" = the fixture was run against `git archive HEAD` and failed there.
Tests: `compiler/tests/test_edit19.py` (24 tests). Note on fail-first: 22 of 24 fail at HEAD, but for findings 1 and 2 the
failure at HEAD is partly "the new API does not exist"; so the old BEHAVIOUR was demonstrated separately: the HEAD `check_release`
ACCEPTED a GLB whose nodes carry valid labels but whose vertices were moved 400 m east, and ACCEPTED a manifest with crs_epsg 32618
and vertical_epsg 5702 (scratchpad script, LOCAL-MEASURED). Findings 3 to 9 fail at HEAD on behaviour (HTTP, disk, node run).

| # | Sev | Status | Evidence | Mechanism |
|---|-----|--------|----------|-----------|
| 1 | HIGH | REPRODUCED fail-first; FIXED BY CONSTRUCTION | HEAD accepted shifted geometry with approved labels; `test_f1_approved_label_with_geometry_in_a_denied_zone`, `..._closed_vocabulary_and_no_dark_bytes`, `..._denied_key_anywhere_in_the_glb_text` | R3: every POSITION vertex (read from the bytes) and every `positions_q` vertex must lie inside the window polygon; GLB parsed against a closed vocabulary, views tile the binary, nodes tie 1:1 to the feature table; roof-preview re-typed (`typed_preview`, vertices inside bbox, reason from a fixed list) |
| 2 | HIGH | REPRODUCED fail-first; FIXED BY CONSTRUCTION | HEAD accepted another CRS/vertical; `test_f2_manifest_*`, `test_f2_name_must_be_the_manifest_digest` | R2: manifest region, bbox, crs, vertical, profile, frame digest, conversion record, every input digest and source id are compared with the sealed values (inputs recomputed through `sources.open_input`); the ops input must equal the checked layer sha; manifest bytes must hash to the release name |
| 3 | HIGH | REPRODUCED fail-first (planted link, refused job on disk); FIXED | `test_f3_planted_link_before_the_child_resolves_its_path`, `..._refused_job_leaves_nothing_on_disk`, `..._clone_refuses_a_planted_symlink_and_links_the_inspected_inode` | child started with `fchdir(job dir fd)` and relative paths; release opened with `open_below` (no-follow) and read via `/proc/self/fd`; clone opens each entry O_NOFOLLOW, fstat on the OPEN object, links that descriptor and re-checks dev/ino; any failed or refused job directory is deleted. Residual: the layer input is still read by the compiler through `<data_root>/<relative path>` (contained, no-follow reads in `sources`); a swapped parent makes the compile fail closed (observed), not read foreign data |
| 4 | MED | REPRODUCED fail-first (op id, replaced layer, postimage); FIXED BY CONSTRUCTION | `test_f4_denied_identifier_as_op_id_*`, `test_f4_replaced_layer_*`, `test_f4_egress_scan_*` | R4: ONE denied-token scan over the canonical bytes of the whole layer (ids, keys, text, anything), run on every read, on the POSTIMAGE of every write inside the lock (`api._finalize(gate=)`), and on the compile snapshot; R5: every JSON body leaves through one egress scan. The synthetic `guard(op)`/header and the field walks are gone |
| 5 | MED | REPRODUCED (unfiltered check rebinds to the denied tree); FIXED BY CONSTRUCTION | `test_f5_tree_delete_cannot_rebind_to_a_denied_tree` | `check_region.run(keep=seal.keep)` filters OSM and vegetation records (denied key, outside window) BEFORE binding, so a denied record cannot influence the result or the candidate list. The compile child still reads full sources; its output is accepted only if R2/R3 hold |
| 6 | MED | REPRODUCED fail-first; FIXED | `test_f6_malformed_values_are_coded_errors_through_every_endpoint` (geom.holes:1, 10**400 in at/fp/bbox, set:1, set:[[]], geom:5), `test_f6_check_static_survives_*`, `test_f6_malformed_existing_document_is_a_coded_error` | the layer gate does no arithmetic before `type(c) is int`; the gate runs on the validated postimage; `schema._composable_shape` limits conflict analysis to structurally valid ops (parse already reported the rest). The per-op float distance math that overflowed is deleted (R1 makes it redundant) |
| 7 | MED | FIXED, node-tested (no fail-first browser harness exists; the node test fails on the HEAD file because `mutate` does not exist) | `test_f7_*`, headless drive on toy | one `mutate()` in app.js used by save, undo, append and remove: on 503 / OPS_WRITE_UNCERTAIN / network failure it re-reads the layer and compares with intended and base sha: applied / not-applied / changed / refused, each with its own message; `test_f7_every_write_handler_uses_mutate` greps that no handler calls the write endpoints directly |
| 8 | MED | REPRODUCED by design (legacy path meshes whole blocks from every tag); FIXED by explicit refusal | `test_f8_roof_op_with_building_detail_legacy_is_refused_explicitly`; existing `test_f9_ops_mode_never_remeshes_untargeted_members_of_a_block` (touching block member) still passes | roof ops with `building_detail: osm_roof_shape` -> `OPS_NOT_ENABLED`; the UI reports roof editing disabled for such a region. Preserving baseline meshes was not attempted: block meshing is joint, so the neighbour invariant cannot hold |
| 9 | LOW | REPRODUCED fail-first; FIXED | `test_f9_sha_is_validated_*`, `test_check_button_sends_the_sha` | `api.valid_sha` (64 lower-case hex) used by server, compile job and `api._expect`; Check sends `S.sha` |

## Threat-model verdicts (see DESIGN.md section 1)
- Reachable without local write compromise and fixed: 1, 2, 4, 5, 6 (a layer or release from an agent/other `--out`).
- Integrity hardening with a local-race precondition (needs write access to `<out>`): 3 (fixed anyway, cheap).
- Out of threat model (reason): someone who can write the denylist and its pin, or replace the interpreter, can read the denylist
  directly; no UI design changes that.
- Not done: option D (cut the source files per window, a `make_window` tool): needs a provenance decision for derived sources; the
  compile is bounded by the window rule and verified at its output instead (measured overhang 0.4 mm toy, 1.5 mm Fells).

## Identity and residuals
- Opt-in byte identity (flags off) vs `git archive HEAD`: see the line appended below by the identity run.
- This change touches only compiler/ops (schema, api, check_region, merge refusal, safeio, ui/*) and the static JS; no compiler/real or
  adapter file, no new region parameter or tunable constant (`WINDOW_TOL_M` is a UI-gate constant outside the registry's scope;
  `test_rules_coverage.py` run with the final suites).
- Seal check cost: input digests are computed once at start; a compile job re-checks release identity only (no re-hash of inputs).
- Residual: free text typed by the owner is the owner's disclosure; the token scan knows only denylist keys.
- Residual: the compile child still reads the full source files (option D not built).
- Residual: float32 vertex tolerance 1 m outside the bbox (zone buffer 135 m).

## Identity run (LOCAL-MEASURED)
Fells pier1, flags off, this tree vs `git archive HEAD`: `diff -r` of the whole out dir differs only in runs/last_run.json (timing record); releases incl. manifest.json byte-identical, so the release hash does not move (digested compile files are untouched; only compiler/ops and static JS changed). rotterdam_slice1: the HEAD-side compile had not finished when this report was written (NOT verified; same code path, no compiler/real change). Final suites: test_ops, ui1, editor3d (test adapted: writes now only via H.mutate), edit9-12, edit15, edit19, rules_coverage: 248 tests, all pass after that one test edit.
