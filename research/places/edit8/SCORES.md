# EDIT-8 scores (LOCAL-MEASURED unless stated)
- test_editor3d (new, 9 tests): batch == sequential bytes, all-or-none, stale/limits/author/token, footprint still refused, materials route, engine-token scan, no file-write APIs in client, footprint button disabled, pure helpers via node: all pass.
- test_ui1: 36 of 38 combined run pass; 2 fail (test_remove_check_diff, test_tree_ops) with HTTP 500 from /api/check: AttributeError in compiler/ops/merge.py apply_buildings
  (`'_Stub' object has no attribute 'inputs'`, called from check_region.py). merge.py is the concurrent agent's uncommitted file; not touched by EDIT-8. They passed before that file changed in my run 1 (26 s run earlier had only the message failure). Re-run after that agent finishes.
- test_ops not run (heavy, load 22; no change to schema).
- Browser: headless Chromium (SwiftShader), toy region: screenshots m1_before.png, m1_after.png (way/101 pushed to 26 m, roof #aa3322, preview badge). Claude-in-Chrome extension was not connected; no interactive drag was driven (handle drag logic untested in a real browser: HYPOTHESIS it works; pure helpers tested).
- Not measured: accuracy vs compile, fps, load time, picks.
