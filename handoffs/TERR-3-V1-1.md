# TERR-3-V1 checkpoint 1 (~27 tool calls, Opus 5.5, 2026-12-07)
Done: read directives, scene_no road/terrain/compose path, ground_z, TIN field, width resolver, validator subchecks
(out/reg4/raw/ber_reg4_validate.validate_report.json), wrote compiler/real/DESIGN_TERR3_V1.md.
Mechanism: override ground_z in NorwaySceneBuilder inside corridor zones (platform plane fit + side ring + taper); add
zone lines as extra arrangement lines; opt-in params.corridor_v1; width via corridor/width.resolve_width.
Assumptions: NVDB segment geometry runs in increasing position; width objects are whole-road (lane lists empty, TERR-3-W).
Overlap: QUAL-1 has uncommitted edits in compiler/real/scene.py -> compile from a frozen tree (git archive HEAD + my files)
under out/terr3v1/, run baseline int3 + opt-in there.
Remaining: corridor_v1.py, scene_no hooks, pipeline_real step effects/digest, width input sidecars (copies under
open3dearth-data/raw/nvdb/bergen_slice1_width/), region file bergen_slice1_terr3v1.json, tests, compiles, comparison.
