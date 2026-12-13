# TERRAIN-3 checkpoint 1 (implementer; nothing committed)
Done: sculpt.py (integer-exact distance/ramp, plan_windows budgets before allocation, window+halo smooth, mode guard, outer/inner support polygons, private_box_mm, refusals with coverage, wall_pairs);
release_diff.py rewritten (exhaustive identity per product, GLB/collision/instances decoders, per-artefact both-endpoint localisation, z-only in 3 artefacts, seam check, verify(params)); sources_no.structure_survey;
merge.apply_terrain (mixed-layer refusal, survey, private hook, plan_windows), finalize adds sculpt_ops; pipeline_real._sculpt_gate before commit (baseline = same region minus ops input, staged CAS bytes);
privacy.py check_layer sculpt deny; check_region passes data_root/inputs. test_terrain1 updated (34 pass).
Remaining: compiler/tests/test_terrain3.py (fail-first vs HEAD archive), static-scan hardening, flag-off identity, full suite, Fells re-measure, FIX_NOTES/SCORES/final handoff.
