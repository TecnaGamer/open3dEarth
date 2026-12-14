# VERIFY-7 checkpoint 2 (PAUSED at coordinator request; all my heavy processes stopped)

## Done (all uncommitted)
- Part A: S1 registry, S2 seams + MechanismOff (29 mechanisms), M-A/L-A/M-B/M-C/L-B/L-C/L-E/L-F/L6 code and tests (compiler/tests/test_verify_v7.py, 101 tests incl. RealFells).
  Last full verify-suite run before Part B edits: 199 passed (test_verify*). test_verify_v7 -k "retired_gate or t5_ or RealFells" green.
- Part B: SculptProducer (ops/sculpt.py), _sculpt_gate rewritten (real/pipeline_real.py), build.stage_ledger_identity, recipe.build_baseline(+namespace, +layer_text),
  ops/release_diff.py deleted, sculpt.locality_violations/FeatureDelta deleted, support_local moved to sculpt.py.
  test_terrain1/test_terrain3 ported (run_verify/rehash_release/Loc in test_terrain1.py); new v5_* tests and MechanismOffGate in test_terrain3 (pass).
- Real Fells through compile_region (LOCAL-MEASURED, out dirs /home/tecnagamer/open3dearth-data/verify7fells/):
  flata COMMITTED ACCEPT 271 s; flatb COMMITTED ACCEPT 131 s; bump15 REFUSED OPS_TERRAIN_NEIGHBOUR_CHANGED (verdict REJECT, 14 violations) 148 s, no CURRENT.
- Docs: research/places/verify1/IMPLEMENTATION_V5.md written.

## Remaining (heavy runs need coordinator resume)
1. Byte identity flags-off vs git archive HEAD (archive already at /tmp/o3e_v7/head; script /tmp/o3e_v7/ident.py), outputs to verify7fells/ident_*:
   for reg in fellspoint_place3_pier1.json rotterdam_slice1.json; for tree in /home/tecnagamer/Documents/open3dearth /tmp/o3e_v7/head:
     nice python -B /tmp/o3e_v7/ident.py $tree $reg /home/tecnagamer/open3dearth-data/verify7fells/ident_$(basename $tree)_${reg%.json}
   then compare the *.digests.json pairs (manifest code digest may differ; products must not).
2. Fail-first accounting: copy test_verify_v7.py + test_verify_v5.py into the head tree compiler/tests and run V7 there (expect failures/errors; list controls that pass).
3. Docs: research/places/verify1/FIX_NOTES2.md, handoffs/VERIFY-7-final.md (retired item -> replacing test id table; see comments RETIRED in test_terrain1/3).
4. Final: TMPDIR=/tmp nice /home/tecnagamer/open3dearth-data/envs/py/bin/python -m pytest -p no:cacheprovider on the task's test list; report totals; SubagentHandback (<= 8 lines).
