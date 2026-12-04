# BRG-1 hand-off 3 (final) | Claude Opus 5.5 | 2026-12-04 | nothing committed or staged

## Files
New:
- compiler/real/DESIGN_BRG1.md (taxonomy, L0-L4 contract, composition with REF-1/2 and MARK-1, corpus status)
- research/BRG1_SOURCES.md (source survey, 11-section template)
- research/prompts/BRG-DR1_bridge_structure_from_lidar.md
- research/prompts/BRG-DR2_open_bridge_inventories.md
- compiler/tests/test_brg1.py
- compiler/tests/fixtures_brg1/make_fixtures.py, plus 16 *.json fixtures:
  - 13 synthetic;
  - 3 real-derived: NVDB NLOD 2.0; NWB / AHN-PC-1 CC0; OSM tag facts only, ODbL. No OSM geometry.
  - 160 KB total.
- handoffs/BRG-1-{1,2,3}.md

Edited:
- research/BNE_REUSE.md: BRG-1 section appended with Edit.

NOT edited: scene*.py, refline/, buildings/terrain modules, compiler/validate/, shared authoritative docs.

## Evidence (LOCAL-MEASURED)
Last full run of test_brg1: nice 19, 1 thread, 5.3 s.
- 24 tests: 12 passed, 11 expected failures, 1 failure.
- The failure was the ramp-merge invalid variant: compiler/validate does not see a cross-feature same-level overlap.
  This is a validator gap, now a separate expectedFailure (test_validate_sees_same_level_deck_overlap). The integrity
  test uses the in-test plan-overlap measure for that one case.
- The edit after that run is syntax-checked only. The coordinator froze test runs during a timing measurement. Re-run
  command:
  `cd <repo> && O3E_TEST_TMP=/home/tecnagamer/open3dearth-data/build/tmp OMP_NUM_THREADS=1 nice -n 19
  /home/tecnagamer/open3dearth-data/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_brg1.py`
  Expected result: 25 tests, OK, 12 expected failures.
  RE-RUN DONE 2026-12-04 (normal load allowed again): Ran 25 tests in 5.5 s, OK (expected failures=12). No fix needed.

Audit (scratch audit.py):
- Every expectedFailure fails on an AssertionError, not on an error.
- Every invalid geometry variant is detected by compiler/validate (except the merge; see above).
- Measured values:
  - curved deck: truth p95 7.5 mm;
  - width deck: truth p95 8.1 mm;
  - grade break: max 23.8 mm;
  - sparse-observation rail clearance: 4.57 m vs 5.5 m required;
  - DEM fill: robust fit error 6.26 m;
  - load path: bridge_support (FAIL, 180 m span) is identical with and without members.

## Open / caveats
1. The type-specific load-path xfails also FAIL at baseline, because no support is recognised for the slab cluster
   even with abutments at level 0. Not investigated (light-load constraint).
2. Licences: most primary pages failed. PDOK ortho CC BY 4.0, the AHN point-cloud licence, the NVDB type list, FKB
   and the Hoydedata classes are UNVERIFIED (BRG1_SOURCES s10).
3. Willemsbrug, De Hef and Puddefjordsbroen are outside the slices. No railway bridges are in either slice, so the
   rail cases are synthetic.
4. The ownership_exact gate was not run on the fixtures. It is the authority for DOUBLE_OWNERSHIP.
5. The capability tests read the REF-2 release manifests under out/ref2. When a newer release supersedes them,
   repoint REF2_REL.

## Continuation
1. Re-run test_brg1 when allowed.
2. BRG-2: inequality-constrained profile; class-level rejection; load-path-aware bridge_support; culvert class.
3. REF-3: junction/road-link model.
