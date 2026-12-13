# TERRAIN-1 final (implementer; nothing committed)
See research/places/terrain1/{DESIGN_NOTES,SCORES}.md. Files: compiler/ops/sculpt.py, compiler/ops/release_diff.py (new); edits in compiler/ops/{schema,bind,merge,check_region}.py,
compiler/real/{terrain,scene_no,shore_surface}.py, compiler/rules/registry.{json,pin} (terrain_sculpt, terrain_sculpt_clear_mm), compiler/tests/test_edit11.py (V2_OPS pin),
compiler/tests/test_terrain1.py (37 tests), research/places/terrain1/{drive.py,fells_measure.py,identity.sh}. Untouched: compiler/ops/ui, editor JS.
Open for the next step: wire release_diff.verify after Save (UI/CLI), private-zone hook into the editor Seal, JS port + parity vectors, provenance z_rule, AUTHORED label, fidelity numbers.
