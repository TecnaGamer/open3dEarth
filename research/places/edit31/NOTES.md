# EDIT-31: the editor could not open the real Fells public window

## Reproduced (LOCAL-MEASURED)
- (b) Real visual.glb node extras. Scanning every node string of 74 real releases (Fells ui1/edit12/terrain1, rotterdam_slice1, others): the ONLY
  value refused by the EDIT-30 flat `TEXT_RE` is `z_rule`. 75 distinct z_rule strings, most carry `(` `)` (`default_height(yes)+step_lattice`,
  `default_height(house)+slope_raise+step_lattice`) and one has `>` `%` (`on_deck(>50% length over elevated BGT)`). Not a length problem
  (max 59 chars). material (24), paint (2), kind, class, source, generator, material names: all pass. The `asset.extras` frame strings are
  not text-scanned (they are compared to the window frame).
  Fells pier1 window: 424 buildings, `default_height(yes)+step_lattice` (scene_osm.py:459 `f"default_height({bt})"`).
- (a) "built from other inputs than this window pins": all five pinned inputs (dtm, kerb_obs, lidar_surface, osm, veg_obs) match in both
  releases of the old `ui1fells/out`. The refusal comes from the `extra` rule: CURRENT there (`cfb911d7`) was built from a region that was
  pinned to an ops layer (manifest input `ops`, written at 13:42 by EDIT-30's own pinned compile into the served out dir), while the served
  region file declares no `kind: ops` input, so no ops input is allowed. This is the seal working as designed (a restart must serve a release of THIS window
  plus at most THIS layer); it is not a pin-logic bug. The editor's compile jobs build in `_ui_compile` and never move CURRENT; verified:
  after a save+compile, restart on the same out dir starts normally.
  Fix: no code change; rebuilt the window per HOWTO into a fresh out dir (`open3dearth-data/edit31fells`, 24 s, same 424/276/1059 features) and served that.

## Fix (b): `privacy.zrule_ok`
z_rule is parsed as a label, not text: at most 8 `+` tokens, each `[A-Za-z0-9_]{1,48}`, no 6-digit run (OSM-id shape), total <= 120. The only
parametrised token is `default_height(<v>)` where v is in a closed list of OSM `building=*` values; the one constant `on_deck(...)` label is
listed. Unknown parameters, free text, spaces, ids, nested parentheses are refused with the same fixed message. Denylist raw/decoded scans of
the GLB and `key_hit` on every node key are untouched. Residual: a building value outside the list (a legal but unusual OSM value) makes the compile refuse
(fail closed) until it is added to `ZRULE_PARAM`.

## Evidence
- compiler/tests/test_edit31.py: 75 real z_rule strings (fixtures_edit31/real_node_strings.json) accepted; negatives refused; a drift guard over
  the literals the compiler writes; the real window release passes the seal (skipped if not built).
- Browser: research/places/edit31/drive.mjs on the real window, headless Chromium: Tab to building relation/4756661, 4x Shift+Up (18.0 m),
  Ctrl+S, auto-compile, "Final. Compiled world 42071cd". Shots in shots/ (0..4).
