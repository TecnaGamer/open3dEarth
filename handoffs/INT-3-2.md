# INT-3 checkpoint 2 (Claude Opus 5.5, 2026-12-04 ~23:45) - nothing committed

Done since INT-3-1:
- compiler/real/bridges/release.py (bridges.json, o3e.bridge_records v1; one record per physical structure, REF-2
  group features are parts of the NVDB Bru record; parts by role with ledger feature IDs); bridges/real.py
  parametrized (nvdb_objects(p), bergen_records(...), rotterdam(dfp, bgtp, garp, use_gar)) - CLI behaviour unchanged.
- compiler/build.py: OPTIONAL_GROUPS (M3-V, markings.json, bridges.json), admissible = base + any union of groups.
- compiler/real/pipeline_real.py: derived_identity(); post-gate actions "markings" / "bridge_records" keyed by feature
  digests, features product, scene digest, options, code digest, derived input records; manifest
  config.derived_products. (RUST-2 also edits this file: native_bridge import + run_ownership; not mine.)
- Validator: compiler/validate/markings.py, bridge_records.py (registered in run.CHECKS); report.py
  OPTIONAL_PRODUCT_ABSENT category + overall.optional_products_absent; artifacts.py meta.scene_digest.
- Region configs compiler/real/regions/{rotterdam,bergen}_slice1_int3.json (INT-1 integrated + derived_products).
- tools/visual: --markings overlay (render-only 4 mm lift + polygonOffset).
- compiler/tests/test_int3.py: 23 tests OK (fail-first fixtures for every new subcheck).
- Dry runs on INT-1 releases (LOCAL-MEASURED): Bergen 1750 markings / 252 of 491 road keys, check fails 3
  (inside_road 1, direction 1, continuity 1), build 86 s; Rotterdam (osm_deduced) 433 markings / 41 of 107 ways,
  inside_road 5, overlap 12 (arrows 680 mm2); bridges Bergen 17 records 55 parts, Rotterdam 5 records 21 parts.
Running: out/int3/chain.sh (REGIONS=bergen) - ber_A_off compile SIGSTOPped at 23:36:12 (pid 1397356) on coordinator
  request (BeamNG game test); resume with kill -CONT 1397356 on "resume". Pause log out/int3/pause.log.
  Frozen code out/int3/frozen = git HEAD + INT-3 files (freeze.sh; RUST-2 hunks dropped); release.py/markings.py
  updated in place after the freeze (A run does not use them).
Next: resume; Rotterdam chain; validate; renders (out/int3/pick_views.py -> views, render_baseline --markings);
  base-product byte identity A vs B; determinism B vs C; full test suite; INT-3-final.md.
