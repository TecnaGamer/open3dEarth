# GROUND-16 final
All four GROUND-15 review findings fixed in one round, design D1c kept. Details and numbers: research/places/ground16/SCORES.md.
Code (uncommitted): compiler/product_formats.py (wedge_signature, wedge_attrs, WEDGE_KEYS), compiler/real/pipeline_real.py (encode_scene: validate input range, remap, sign final block), compiler/adapters/beamng/build.py (wedge_ranges strict, check_wedge, paint_visual, exact rewrite guard), tests compiler/tests/test_ground16.py (+ small edits in test_ground9). Region compiler/real/regions/fellspoint_place3_ground16r.json.
Output: out/ground16 (level o3e_fellspoint_28, zip out/ground16/build/o3e_fellspoint_28.zip); scripts data root build/tmp/ground16 (cmp.py = 28b vs 28 comparison).
Process note: I started a duplicate det build by mistake in the first chain (wrong level id); killed only my own processes.
