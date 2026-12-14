# RULES-1 checkpoint 1 (designer+implementer; nothing committed)
Done: research/places/rules1/DESIGN.md; compiler/rules/{resolve.py (new), registry.py (+zone schema, scoped-reader check, `.rule(` scan), registry.json (default_heights_mm, roof_allowance_mm zone-scopable), registry.pin};
compiler/ops/{schema.py (o3e.ops/3, zone.set, rule.set, OPS_NOT_SCOPABLE), api.py (_finalize picks v3), merge.py (Ctx.apply_rules, collect exemption, report, _add label/provenance), check_region.py};
compiler/real/scene_osm.py (OsmSceneBuilder.rule accessor + 2 read sites); compiler/tests/test_rules1.py (28 tests pass, ~30 s).
Remaining: flags-off byte identity (HEAD archive at scratchpad/head, compiles in scratchpad/runall.sh), Fells pier1 zone-rule demo, listed suites, fail-first on HEAD, final handoff RULES-1-final.md.
