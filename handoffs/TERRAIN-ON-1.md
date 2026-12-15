# TERRAIN-ON checkpoint 1 (PAUSE from coordinator, Earth gate)

## Done
Mechanism chosen: (b) a code default. Reason (DEDUCED from code): region params enter the manifest verbatim
(`pipeline_real.py:325,345` `"params": region["params"]`), so (a) adding `terrain_sculpt: "ops"` to a region json would change the
Fells manifest/scene key; a code default leaves every region file and every zero-stroke compile unchanged.

ONE rule: `compiler/real/terrain.py sculpt_enabled(P)` = `P.get("terrain_sculpt", "ops") == "ops"` (absent or "ops" = on; any other value, documented "off", = refused).
Callers: ops/merge.py (compile, OPS_NOT_ENABLED), ops/ui/server.py (editor, OPS_TERRAIN_NOT_ENABLED / SCULPT_OFF),
verify/ceilings.py `_switch_on` now calls it (was a copy `== "ops"`; leaving it would make the verifier's layer region empty for a
sculpted region without the param -> every default-on stroke refused). Recipe (verify/recipe.py) NOT changed: the baseline still removes
the switch; the baseline layer has no terrain.sculpt op (assert_baseline), so the default never reaches B0 output; recipe digest unchanged.

Files changed (uncommitted): compiler/real/terrain.py, compiler/verify/ceilings.py, compiler/ops/merge.py (message), compiler/ops/ui/server.py
(message/comment), compiler/ops/ui/static/core/terrain.js (SCULPT_OFF text), compiler/ops/ui/static/core/refusals.js (OPS_TERRAIN_NOT_ENABLED body),
compiler/rules/registry.json (terrain_sculpt default "ops" + doc), compiler/rules/registry.pin (re-pinned; `registry check` 0 violations),
tests: compiler/tests/test_terrain1.py (test_b uses explicit "off"; test_d "off"; new test_d2), compiler/tests/test_edit32.py (region_plain /
region_off="off"; new test_region_without_the_switch_accepts_the_stroke; renamed off test), compiler/tests/test_verify_v7.py (test_le: "off" empty, absent == on).

## Evidence
- Fail-first (before code change): 3 new tests FAILED (test_d2, test_le..., test_region_without_the_switch...), explicit-off tests passed.
- After change: test_terrain1 test_terrain3 test_edit32 test_ui_contract test_ui1 test_ops test_verify_v7: 327 passed, 48 subtests passed (463 s).

## Interrupted
- test_rules5 + test_verify_v9 + test_verify_v11 run (pid 1868034, mine) killed on PAUSE; not yet run to completion.

## Remaining steps (exact continuation)
1. Re-run: `TMPDIR=/tmp nice -n 19 .../envs/py/bin/python -m pytest -p no:cacheprovider -q compiler/tests/test_rules5.py compiler/tests/test_verify_v9.py compiler/tests/test_verify_v11.py`.
2. Byte identity: clean archive of HEAD already at /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/head;
   script scratchpad/ident.py `<tree> <region.json> <out>` (records sha256 of products, ledger, manifest + copy of manifest). Run sequentially, niced,
   for fellspoint_place3_pier1.json and rotterdam_slice1.json, tree = head and tree = repo, outputs under /home/tecnagamer/open3dearth-data/terrainon_ident/;
   compare digests (products + ledger must be equal; manifest may differ only in code digests: diff the two manifest copies).
3. Write handoffs/TERRAIN-ON-final.md; report <= 8 lines.

## Open questions / residuals
- No UI/docs outside history dirs called terrain "experimental"; only the editor texts (terrain.js, refusals.js) said "on when the region file sets terrain_sculpt to ops"; reworded.
- verify/ceilings.py was touched (one-line delegation) beyond the recipe: needed for verifier/compile agreement; flag to coordinator.
