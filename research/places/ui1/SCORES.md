# UI-1 scores (LOCAL-MEASURED unless stated; synthetic toy region only, 2026-12-12)

| Criterion (DESIGN section 7) | Result | Evidence |
|---|---|---|
| 1. test_ops unchanged | PASS: 73 tests OK, twice (after the cli routing and after api validation was added) | `<data>/build/tmp/ui1` logs; test_ops.py itself was modified by EDIT-6 meanwhile, still 73 OK |
| 1. test_ui1 | PASS: 28 tests, about 15 s | `python -B -m unittest compiler.tests.test_ui1` |
| 2. CLI = api = HTTP bytes | PASS (review-mark, same id and fields, three layers byte-equal) | `TestApi.test_cli_and_api_and_http_write_identical_bytes` |
| 3. one op-writing path | PASS with ONE KNOWN VIOLATION: static scan finds no layer writer outside api.py except EDIT-6's `compiler/ops/cli_footprint.py` (`PENDING_MIGRATION`, reported) | `TestApi.test_only_api_writes_layers` |
| 4. negative tests | PASS: traversal (21 raw-socket variants) 404/400; missing/wrong token 403 on every route; token in POST query 403; bad Host (6 variants + none) 421; bad Origin / Sec-Fetch-Site 403; wrong content type 415; 70 KB body 413; bad JSON / duplicate member 400; PUT/OPTIONS 405; no CORS header; browser author refused; footprint op refused (OPS_FOOTPRINT_DEFERRED); stale base_sha 409 with file unchanged; same-base race: exactly one 200 and one 409; 12 unbased writers all land; CLI/api and HTTP writers interleave: 12 of 12 ops, canonical; symlink swapped in at the layer path: refused, victim file byte-identical | `TestGates`, `TestWrites` |
| 4. private fixture | PASS: zone on a toy building, a zone 134 m from the window, a polygon zone, a denied key, a wrong CRS, missing/unpinned/empty/mis-pinned/duplicate-member/symlinked/in-repo denylist: every one refuses to start with a message that contains no coordinate or key; a zone 136 m away serves, and no response (page, JS, session, features, ops, diff) contains the zone's numbers, the denied key or the word denylist; write guard refuses denied key / position / box with one generic message and no file change | `TestPrivacy` |
| 5. mutation checks | 20 of 21 killed. The survivor is intended: removing only `is_symlink()` from the denylist loader leaves `O_NOFOLLOW` as the second layer (removing both is killed) | `research/places/ui1/mutation.json`, `mutate.py` |
| 6. identity: toy | PASS: a clean `git archive HEAD` tree versus HEAD plus only my files: the whole toy workspace (`out/`) is byte-identical (`diff -r` empty) | `<data>/build/tmp/ui1/ident/toy_*` |
| 6. identity: Rotterdam demo35 / Fells | Rotterdam demo35 byte-identical, diff empty (LOCAL-MEASURED); Fells window compile failed (DEM origin mismatch), not demonstrated | PASS / open |
| 7. screenshots (toy) | DONE: plan with selection, ops and a review box; 3D preview (software WebGL) | `research/places/ui1/screens/plan_selected.png`, `preview_3d.png` |

## What was NOT measured or built (honest)
- The page JS was exercised only by loading it headless (it loads, lists features, draws the plan and the GLB, shows ops). The click paths (form submit,
  box drag, tree placement, remove button, check button) were NOT driven in a browser; the server endpoints they call are tested over HTTP. HYPOTHESIS: they work; the owner's first session is the real test.
- UI-2 build preview (apply into a scratch dir, before/after toggle) is not implemented.
- Real-region size/load time of the GLB in the browser (edit5 unknown 1): not measured; the GLB is streamed as a file, which removes the base64 cost.
- Picking in the 3D view relies on `userData.feature_id` from the release GLB; checked only that the page loads it.
- The server reads source records (OSM, vegetation) through the same loaders as `ops check`; a very large real region will make start-up slower (not measured).
- Concurrency across machines or NFS (flock semantics) is not covered.
