# VERIFY-9 final (implementer; nothing committed)

Details: research/places/verify1/FIX_NOTES3.md (mechanism table, justified items, results). Labels: all numbers LOCAL-MEASURED.

## Fixes
H1 class_aspects (road_centerline: footprint/height/surface, ceiling-bound, tied kinds); H2 one multipolygon L-ZONLY entry per stroke set (512 parts, 4 km2 ceilings); M1 typed refusals for every producer/verifier/cache failure; L1-L7 fixed or justified (L4, L6 justified; L2 direction check added); M2 inventory generated from code (verify_sites.py/json) + S2 harness extended (law.horizontal_direction added); M3 `.verify` GC (current pair + 2 baseline generations, stage dirs purged). GC_KEEP_BASELINES lives in compiler/verify/recipe.py (the rules coverage scan flags constants in pipeline_real).

## Results
- Fells via compile_region: flata ACCEPT 45.4 s; flatb ACCEPT 21.5 s (baseline cached) / 48.1 s (rebuilt); bump15 REFUSED OPS_TERRAIN_NEIGHBOUR_CHANGED (xweld, 13 violations), no CURRENT. DESIGN 9 budget (cold <= 73 s, warm <= 44 s) met; no revision proposed. `.verify` 122 MB, stable.
- Flags-off byte identity pier1 and rotterdam_slice1 vs git archive of 6bf5a4c: identical.
- Fail-first (HEAD archive): test_verify_v9 non-Inventory 34 FAIL / 65 pass (controls) / 5 Inventory deselected.
- Inventory: 245 sites, 72 detectors, 173 waived. Waiver reasons: decoder guards on malformed release bytes 97; static Delta/param validation 32; verifier defensive refusals (time cap, owner/product/frame mismatch) 19; rule-layer law branches 16; recipe/record/admission/gate guards 9. (143 at first; +30 sites that tests execute but none asserts.)
- Full pytest list totals: see the report / below.

## Residuals
173 waivers (known gaps, all fail closed); L4 (gate skipped when no stroke applied) and L6 (recheck needs the gate's own baseline) justified; L2 direction check validated only by 1 km pyproj tests + real flata/flatb; 4 km2 area and 512-part limits; budget baseline (28.7 s) measured on another day.

Full test totals (coordinator run after the last edit, nice, single process, in groups): test_verify* 303 passed, 116 subtests; test_ops + terrain1/3 + rules1/3/5/7 + rules_coverage 272 passed; test_edit15/19/21/25/27/29/31 + test_ui1 + test_ui_contract 165 passed. 0 failed.
