# GROUND-4-1 checkpoint (implementation agent, 2026-12-10)
- Done: design read; sections 1-4 sha256 of DESIGN.md verified unchanged (f778cfda...469fff). M1 run: kerb-off (place3 release fb6b5cc0) walk
  median -0.007 m (n 14181 1-m cells, walk cells = kerb-on footway/kerb classes, lidar odd class-2), kerb-on (pier1 342b8ba8) +0.0998 m,
  share |e|>0.10 m: 0.023 vs 0.50. CONFIRMS the double raise (LOCAL-MEASURED, same-flight caveat). Scripts in <data>/build/tmp/ground4/.
- Code: kerb_osm.py `kerb_raise_mode` ("add" default | "deficit") in KerbField.offset (z_ref = ground_z at nearest point of nearest kerb line);
  region fellspoint_place3_ground4.json (= pier1 + param); compiler/tests/test_ground4.py (8 tests, fail-first on HEAD archive: 2 FAIL 1 ERROR).
- Deviation noted: design says z_ref at nearest kerb SEGMENT MIDPOINT; used the nearest POINT on the segment (so o = h exactly at a kerb vertex, the
  design's own K2 claim; a midpoint breaks it on sloping streets).
- Remaining: compile ground4 release, bars A2.1-A2.5, default-identity diffs, level o3e_fellspoint_20, checks, renders, final handoff.
