# RULES-1 final (designer+implementer; NOTHING COMMITTED)
Design: research/places/rules1/DESIGN.md (scope, invariants, registry schema, failure cases, acceptance, residuals, evidence).
Changed: compiler/rules/{resolve.py NEW, registry.py, registry.json, registry.pin}; compiler/ops/{schema,api,merge,check_region}.py; compiler/real/scene_osm.py (accessor `OsmSceneBuilder.rule` + 2 read sites);
tests compiler/tests/test_rules1.py (28 tests); checkpoint handoffs/RULES-1-1.md.
Evidence: suites (test_ops ui1 ui_contract editor3d edit9..12 15 19 21 25 27 29 30 31 terrain1 terrain3 rules_coverage rules1): 472 passed, 488 s.
Fells pier1 with one zone + one rule: 1 of 2947 features changed (the one inside the zone). Flags-off: pier1 (10 files) and rotterdam_slice1 (7) byte-identical to git-archive HEAD except manifest.json adapter.version.code (source hash).
Fail-first: on HEAD test_rules1.py errors at collection (no resolve module / registry fields); a v3 header with zone.set on HEAD gives OPS_BAD_HEADER + OPS_UNKNOWN_OP. Coverage mutants (planted raw read, stale reader, bad zone schema, pin) are in the file. Per-test fail-first on HEAD was NOT run test by test (honest limit).
Residuals: R-1 warm-cache compile does not re-test zones against a denylist added later (needs a hook in pipeline_real, like _sculpt_private_gate); R-2 privacy.check_layer (ui) does not test zones against denied polygons at write time (compile/check does);
R-3 two knobs scoped (default_heights_mm[type], roof_allowance_mm); storey_height_mm and min_roof_above_ground_mm have a second reader in buildings_detail (refused as OPS_NOT_SCOPABLE).
R2+ needs: class/zone_class/region scope, composable scales, expression nodes (32b), constants as targets, road/kerb/terrain knobs with declared reach (generalised locality gate), rule `rev` pinning, EXPLAIN UI, private-gate hook in compile_region, editor UI, more scoped readers via buildings_detail.
