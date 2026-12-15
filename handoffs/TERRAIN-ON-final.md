# TERRAIN-ON final: ground sculpting on by default (nothing committed)

## Decision
Mechanism (b), a code default. Option (a) was rejected. Region params go into the manifest unchanged (`pipeline_real.py:325,345`), so adding
`terrain_sculpt:"ops"` to a region file would change the Fells manifest and scene key (DEDUCED).
ONE rule: `compiler/real/terrain.py sculpt_enabled(P)` = `P.get("terrain_sculpt", "ops") == "ops"`. A missing value or "ops" means on. Any other value
(the documented one is "off") means refused. Three places call it:
- merge.py: the compile refuses with OPS_NOT_ENABLED.
- ui/server.py: the editor refuses with OPS_TERRAIN_NOT_ENABLED and shows SCULPT_OFF.
- verify/ceilings.py: `_switch_on` used its own copy of the old rule. It now calls `sculpt_enabled`.

The ceilings.py change was required. Without it, the verifier's layer region would be empty for a region that never sets the switch, so every stroke
there would be refused (test_le pins this).
verify/recipe.py is unchanged and so is its digest. The baseline still removes the switch, and `assert_baseline` guarantees the baseline layer has no
terrain.sculpt op, so the default never reaches B0's output.
Rules stay experimental: zone.set and rule.set are still refused in the editor (untouched).

## Files (uncommitted)
compiler/real/terrain.py, compiler/verify/ceilings.py, compiler/ops/merge.py (message), compiler/ops/ui/server.py (message, comment),
compiler/ops/ui/static/core/terrain.js (SCULPT_OFF text), compiler/ops/ui/static/core/refusals.js (OPS_TERRAIN_NOT_ENABLED body),
compiler/rules/registry.json (terrain_sculpt default "ops", doc), compiler/rules/registry.pin (re-pinned; `registry check` 0 violations),
compiler/tests/test_terrain1.py, compiler/tests/test_edit32.py, compiler/tests/test_verify_v7.py; handoffs/TERRAIN-ON-{1,2,final}.md.
compiler/real/regions/fellspoint_place3_ground13r.json was not touched.

## Evidence (LOCAL-MEASURED)
- Fail-first: before the code change, 3 new or changed tests FAILED:
  - test_terrain1 test_d2: a region without the param plans the stroke.
  - test_edit32 test_region_without_the_switch_accepts_the_stroke: the session reports enabled, and validate and append return 200.
  - test_verify_v7 test_le: a missing param gives the same layer region as "ops"; "off" gives an empty region.
  The explicit-"off" refusal tests already passed (controls): test_terrain1 test_b and test_d, and test_edit32 test_region_that_switched_sculpting_off.
- After the change: test_terrain1, test_terrain3, test_edit32, test_ui_contract, test_ui1, test_ops and test_verify_v7 gave 327 passed and 48 subtests passed.
  test_rules5, test_verify_v9 (including the Inventory tests) and test_verify_v11 gave 163 passed and 51 subtests passed.
- Byte identity against a clean `git archive HEAD` (1434322), one compile at a time under nice 19:
  - fellspoint_place3_pier1: all 9 products and the ledger are identical.
  - rotterdam_slice1: all 6 products and the ledger are identical.
  - In both manifests the only differing key is `adapter.version.code`.
  Script and outputs: /home/tecnagamer/open3dearth-data/terrainon_ident/ and the scratchpad ident.py.

## Residuals
- Wording: no product doc outside handoffs/, research/ and requirements/ called terrain experimental. The only opt-in wording was the two editor texts,
  which are now reworded. History docs are left as written: research REVIEW3, the 12-09 directive (item 34b) and PROJECT_STATE (shared doc, not mine
  to edit). The coordinator may want to record the owner decision there.
- Any value other than "ops" switches sculpting off, so a typo such as "on" turns it off. The registry type is str, with no enum check.
- No real Fells sculpt compile was run under the new default. Only the toy compile and the plan or session level were exercised on a region without the param.
- The registry re-pin changes the rules snapshot digest. That digest reaches only the ops code identity of layered builds, never the flags-off output
  (byte identity above).
