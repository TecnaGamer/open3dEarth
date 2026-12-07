# TERR-3-V1 checkpoint 2 (~45 tool calls)
Done: compiler/real/corridor_v1.py (plan, width via corridor/width.resolve_width, trim, plane fit, ring, CorridorField);
scene_no.py hooks (Cand parts, compose plan + extra lines, ground_z/shore_lift_mm override, _road labels/provenance);
pipeline_real.py (step effects when opt-in; code digest + corridor/width.py, kernel.py); region
compiler/real/regions/bergen_slice1_terr3v1.json; width inputs copied with sidecars to
open3dearth-data/raw/nvdb-width/bergen_slice1/ (sha256 verified vs acquisition provenance.json).
Tests: compiler/tests/test_terr3v1.py 15 OK. Fail-first: ImportError before module; then the first ring formula
((1-u) Z_edge + u G) failed test_continuous_across_every_zone_boundary (5.7 cm jump at the end cap, w = 0) -> ring changed
to displacement form G + (1-u)(Z_edge - G_edge).
Dry run (LOCAL-MEASURED): 76 car segments with one observed width; treated 109.6 m in 3 stretches (FV585 Kalfarveien /
Kalvedalsveien); rejected m: no_observed_width 16414, junction 1684, width_varies 336, width_partial 252, building 242,
nvdb_z_sentinel 204, width_disagreement 124, short_after_trim 54, structure 28.
Running: out/terr3v1/chain.sh (background, bounded flock 1800 s + timeout 1500 s per step): compile ber_v1, ber_base
(frozen = git archive HEAD a8d678c + my files; QUAL-1's uncommitted scene.py NOT included), validate both. Log chain.log.
Next: tools/eval/terr3v1_compare.py (written) on both releases + reg4; product-file compare base vs reg4; widen if green.
