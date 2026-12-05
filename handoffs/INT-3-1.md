# INT-3 checkpoint 1 (Claude Opus 5.5, 2026-12-04) - nothing committed

Done:
- Design note compiler/real/DESIGN_INT3.md (invariants, products, attachment, failure cases, acceptance A1-A6).
- compiler/real/markings/generate.py: Corridor.origin_mm / anchor -> source-anchored dash phase (default 0 = old behaviour).
- compiler/real/markings/product.py: schema v2 (release) + v1 decode; v2 row keys evidence_class, value_status,
  values_verified, surface_keys, attachment_rule; piece part_id, run_surface_features; encode(extra=..., schema_version=2);
  declared support_features merged with run fids.
- compiler/real/markings/check.py: overlap is z-aware (stack_sep_mm 100: paint on a deck over a road is not an overlap).
- compiler/real/markings/release.py (new): in-compile generator for all road keys (NO: NVDB segments; NL: OSM ways).
  Generator rules added after dry runs on the INT-1 releases: offset fold limit |t|k<0.5, support-inset sampling,
  midline cut vs other ways (NL) / segments sharing a carrier (NO), self-cut (hairpins), break-driven regeneration,
  adaptive published reference polyline (re-projection error ~3 mm).
Evidence (LOCAL-MEASURED, dry run on out/int1/ber_int, before the last two rules): 1726 markings on 252 of 491 NVDB road
  keys; check: on_surface 231k samples 0 fail; overlap 2 (hairpin), inside_road 8, continuity 29, direction 17.
Remaining: bridges release adapter; build.py optional groups; pipeline_real hook + manifest config; validator checks
  (compiler/validate/markings.py, bridge_records.py, report.py classification); renderer overlay; region configs
  compiler/real/regions/*_int3.json; tests compiler/tests/test_int3.py; compiles into out/int3 (frozen copy from git HEAD +
  my files); renders; final handoff.
Scratch driver: scratchpad int3/mk.py (dry run on INT-1 releases), int3/ov.py (failure inspection).
