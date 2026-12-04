# REF-2 checkpoint 1 | implementer Claude Opus 5.5 | 2026-12-03 ~22:20 | nothing committed

## Done
- Design note: compiler/real/DESIGN_REF2.md (root invariant, ONE mechanism, conflicts declared, acceptance).
- New code (no edits to scene.py / scene_no.py / compiler/validate / ownership_exact.py):
  - compiler/real/refline/integrate.py: SurfaceIndex, mesh_group (shared grid, clearance slab, contact region C,
    conform segments, transition rows), truncate_approaches, conflicts register, two-pass level-0 cut
    (cut_pass1 / corner_points / Canon / cut_pass2 with conformance), insert_on_boundary (T-junction removal in the
    refline top), group_features (deck/approach tops, slab, abutment walls), replan_pier (EDGE-1 bearing), integrate.
  - compiler/real/refline/scene_sites.py: no_sites (NVDB, auto over all Bru), nl_sites (NWB + PC-1), lane tables,
    integer property stats.
  - compiler/real/scene_refline.py: STEP_EVIDENCE, refline_code_digest, apply(), wrap(base_cls, data_root).
  - compiler/real/regions/{bergen,rotterdam}_slice1_refline.json (copies + params.refline_decks/refline_sites).
- Base scenes cached: /home/tecnagamer/open3dearth-data/build/tmp/ref2/base_*.pkl; runner iter.py (apply + exact
  gate on all claims), dbg.py.

## Evidence so far (LOCAL-MEASURED, Bergen, cached base scene of 21:43)
- auto over 11 Bru: 3 accepted (272321214 Nygardstangen V, 272321377 III, 703759791 Nonnekloppen), 8 rejected with
  declared conflicts (DECK_DECK_OVERLAP 0-10 mm separation in the Nygardstangen complex: needs a road-link model;
  CONTACT_OVER_LEVEL0_PRISM: OSM buildings / tunnel roads at Floyfjell, Viad H/V).
- Gate errors: 24 -> 3 after canonical corners + boundary insertion. Remaining: 2 quantum slivers (level-0/level-0
  and terrain/refline approach), 1 slab underside touching steep terrain between clearance samples.

## Next
1. Clearance over each slab cell must include level-0 vertices inside the cell (not only samples).
2. Per-site exact gate on the window inside apply(): reject the site (declared) if the gate fails.
3. Rotterdam sites; pipeline hook (pipeline_real: builder selection + refline digest + STEP_EVIDENCE when switched on).
4. Full compiles to out/ref2/<region>/build (+build2), validate, baseline append, renders, tests, BNE_REUSE append.
