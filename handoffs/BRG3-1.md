# BRG-3 checkpoint 1 | Opus 5.5 | 2026-12-04 | nothing committed, no repo source edited yet

## Done
- Read directive A, DESIGN_REF2, INT-1-final, REF-2-3, scene_refline.py, refline/integrate.py, scene_sites.py, core.py.
- INT-1 release reports (scene.report.refline, CAS manifests) parsed: Bergen 1 accepted / 10 rejected, ALL with
  FREE_END_AT_FOREIGN_STRUCTURE (the truncation rule runs first and masks every later rule); Rotterdam erasmus
  CONTACT_OVER_LEVEL0_PRISM (BGT pand G0599.16fd0172..., 1.33 m2), dcd5 skipped (config has wvk '').
- Work dir /home/tecnagamer/open3dearth-data/out/brg3: base/ (INT-1 region configs copied, base builder pickles),
  scripts/cache_base.py, scripts/diag.py (per site: A production, B truncation blockers by identity, C full conflict
  register with free ends allowed, D conflicts ignored -> exact window gate), diag/bergen_diag.{json,log}.
- Bergen base builder output: 54 s, 1443 features (HEAD code; PERF-2 claims byte-identical scene).

## Evidence (LOCAL-MEASURED, diag/bergen_diag.json)
- 9 of 10 rejected Bergen groups are the Nygardstangen interchange: NVDB Bru objects abut end-to-end (blocker 0.5 m
  past the deck end, dz 2..218 mm = the next Bru of the same road) and overlap side by side (381/386 243 m2 at 2 mm,
  420/383 167 m2 at 2 mm). Group unit (one Bru = one line) != physical structure.
- Tunnel: 285, 374, 376 approaches run into NVDB tunnel roads (coincident DOUBLE_OWNERSHIP in trial gate).
- 285 Floyfjell sor also hits OSM buildings 13 m above the road (11 m / 44 m from the deck ends).
- With free ends allowed AND conflicts ignored, the window gate passes for 214, 285, 377 (+703 accepted); REF-2
  measured 823 / 1435 mm end steps for 214/377 when accepted (foreign neighbour deck).
- Gate failures in trials also show implementation defects: 376 two vegnett roads made coincident by the cut
  (canonical corner), 386 terrain conformed onto a foreign deck, 379 refline deck vs its own piers 3/7.

## Next
Rotterdam base (running), diag with auto-discovered NWB sites for every deck_fit_group; root-cause table; decide.
