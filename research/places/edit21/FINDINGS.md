# EDIT-21 findings: the six EDIT-20 findings on de66465 (design: DESIGN.md in this directory)

Labels: LOCAL-MEASURED unless stated. Fail-first = the fixture in `compiler/tests/test_edit21.py` was run against a clean
`git archive HEAD` (de66465) and failed there (15 of 16 fail at HEAD; the one that passes is noted).

| # | Sev | Status | Evidence | Mechanism (one owner each) |
|---|-----|--------|----------|----------------------------|
| 1 | HIGH | REPRODUCED fail-first end to end; FIXED | at HEAD a real compile of `tree.delete` by exact key of an out-of-window tree whose key is on no list finishes `done` (absent key: `failed`); fixture `test_f1_private_tree_by_exact_key_...` (check AND compile), `..._compile_endpoint_requires_a_passing_check...`, `..._nothing_but_the_gated_package_is_retained...` | R7 `merge._Scope`: the child binds only records inside the window whose key is not denied (before `bind`, so no existence oracle, no `generated`/report entry for such a record); R11 `/api/compile` runs the check first; R8 the whole job store (ops report, `generated`, ledger) is deleted after the package check, only the verified GLB bytes stay in memory |
| 2 | HIGH | REPRODUCED fail-first (bounds, bijection, escaped metadata); Arrow-only vertex shift was ALREADY refused at HEAD (fixture added, passes at HEAD: NOT-REPRODUCED) | `test_f2_*` | R8 package = `manifest.json`, `features.arrow`, `visual.glb`; accessor min/max must equal the vertex bytes (non-POSITION accessors carry none); node ids == ids of rows with geometry (both directions); manifest text and every feature row scanned decoded; the unused `materials.json` read of the release was removed (the editor serves the repo palette) |
| 3 | MED | REPRODUCED fail-first | `TestScanner` (`ref/way/N`, `/way/N/x`, escaped `way`, full-width, zero-width splits) | R10 `Denylist.text_denied/obj_denied`: NFKC + control/format strip + case fold, boundary = not inside a longer identifier run; scans the decoded keys and values of the layer (header+ops), every response body, the GLB JSON, the manifest and each feature row |
| 4 | MED | REPRODUCED fail-first | `TestStartup` | `api.new_layer(gate=)` gates the header before the locked write (author handle = denied key creates nothing); startup errors are fixed text (code only, never a parser message); `schema._members` no longer quotes the member name |
| 5 | MED | REPRODUCED fail-first | `test_f5_*`, `test_f1_nothing_but_...` (seal digest constant across a job) | R9: duplicate input names refused; `config.derived_products` compared (options + input name/source/digest, not builder code); manifest `frame.record` compared; the startup release's ops input must equal the layer the session starts with; `Seal.bind_startup` once, each compile returns its own `Verified` (`check_job` also compares the ops sidecar digest, which carries the window scope) |
| 6 | LOW | REPRODUCED fail-first (node harness on the real `mutate`) | `TestBrowser` | R12 `validOps` gates the reconciliation read (and `reloadOps`); an error/invalid body leaves `S.ops`/`S.sha` untouched and the state is `unknown`; Undo-last-save keeps its record while the outcome is unknown |

## What is NOT done (and why)
- Physical cutting of the source FILES (option D): blocked by product-scoped terms (the Fells vegetation is covered by digest in
  compiler/terms/registry.json `us.usgs.3dep` products; a cut derivative would fail `check_product`). Registering derivatives is an owner
  licence decision. The child still READS full vegetation/OSM files; it BINDS ops only against the window scope (R7). Non-keyed sources reach
  the output only as geometry, which R3 verifies. This is the residual Codex rejected as "full-source compilation"; the owner may want the
  registry decision to close it.
- `tests/test_edit11.py::TestSchema::test_v1_files_and_v1_ops_unchanged` fails because TERRAIN-1 added `terrain.sculpt` to `S.V2_OPS`
  (not this task; their file).

## Identity and release hash
See the "Identity run" section appended below.

## Identity run (LOCAL-MEASURED), flags off, tree vs clean `git archive HEAD` (de66465)
Fells pier1 and rotterdam_slice1: every product file byte-identical (assets, collision, features, instances, ledger, materials, ownership, provenance, visual; the
rotterdam product list is in the run log). Only `manifest.json` differs, and for pier1 only at `/adapter/version/code`: the release hash MOVES, caused by
TERRAIN-1's uncommitted edits in compiler/real (scene_no.py, shore_surface.py, terrain.py) that were in the tree at the time; this task changed no file
under compiler/real. Regions that declare an ops input also get a new hash from `ops_merge.code_digest` (all compiler/ops/*.py changed).
Final suites: test_ops, ui1, editor3d, edit9-12, edit15, edit19, edit21, rules_coverage: 263 passed, 1 failed (TERRAIN-1's terrain.sculpt in V2_OPS).
