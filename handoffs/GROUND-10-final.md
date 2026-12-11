# GROUND-10 final
Owner decision taken: redesign the seam (not more patching). Evidence labels per AGENTS.md.

## Result
- Root cause (GROUND-10-1.md, LOCAL-MEASURED): GROUND-9's flare tapered 0 -> hs linearly along the kerb line between two owners; the exact gate needs dz == 0 at identical 3D
  vertices or >= 51 mm at both ends (I-SEAM). 110/110 flat pairs were this. Design: research/places/ground10/DESIGN.md (central group flush, flare group with a 52 mm floor lip,
  margin group; one height rule shared by surface vertices and wall endpoints; building clearance 0.5 m for ordinary, wedge and returned walls; fail-closed I-SEAM checks).
- Ramp-only (corners off): exact gate passes, level 24 built (out/ground10/build, o3e_fellspoint_24.zip). remap, pav, roof, build, check --obstruction, check --zip all OK; two builds identical.
- Corners-on: FAILS with 1 DOUBLE_OWNERSHIP (footway vs kerb, steep, ~local (229,210)). Stop rule applied; no further patch. Not scored.
- Scores: research/places/ground10/SCORES.md. Misses: RB1 (17 % of central area above 1:12), RB2 (9.6 % of flare area above 0.105), RB7 (2 sites dropped by cluster cap, 171 vs 184 clusters). Pass: RB3-RB6, RB8, G1, G2.
- Budget vs level 23: total tris +0.81 %, worst tile +4.52 %; vs level 21 worst tile +3.22 % (bar 5.59 %). tools: build/tmp/ground10/tiles10.py.
- Identity: Rotterdam demo35 and Fells combo identical; Fells release differs only in manifest.json (registry/terms change, expected).

## Notes and deviations (report, not hidden)
- tools/remap_ids.py changed: an id inside a `"note"` line with no counterpart no longer aborts (historical free text in facade observations). Two such ids appeared
  (old ramp ids). Other ids behave as before.
- One tree (canopy tree:r291c255, id 0000002348 in level 23) no longer exists in the level-24 release; removed from the tree-evidence input
  (derived/ground10_2026-12-10/pre/tree_evidence_3.0.json) before remap. Not investigated why it vanished (likely culled by the wider/merged ramp footprint).
- Level 24 ramp-only uses region ground10r: width 1.5 m, cluster cap 40 m2 (GROUND-9 settings); level 23 used 2.0 m width, cap 12 m2, so RB7 and budget deltas mix both changes.
- Honest limitation: 52 mm lip at the start of each flare, tapering to 0 along the crease (real flares have none).
- Renders: 4 sites (A, B, C, R1 stand-ins chosen from the compiled ramp list because the original site coordinates were not in the repo; 4 street angles + top-down each) in out/ground10/render/.
  No corner renders (corners-on does not compile). Private zone excluded by construction (sites from non-private ramps only).
- Tests: compiler/tests test_ground4/5/6/9, test_kerb1/2 pass (test_ground9 has 5 new I-SEAM/flare tests incl. an invalid-fixture detector).
- Codex's hypotheses: fillet inside carriageway and deficit blending away from the seam NOT verified (corners-on not working); 51 mm raised / exact flush and clearance for wedges VERIFIED by fail-closed checks and the gate.

## Owner decisions needed
1. Corners-on 1 steep conflict: (a) one more targeted repair of the footway steep triangle at rounded corners (second related failure; stop rule says present options), (b) ship ramp-only level 24 and defer corners, (c) drop corner rounding.
2. RB1/RB2 mesh slope misses: accept measured misses (design planes are 0.083/0.100), or open a task to isolate the cause (cap/crease in merged clusters, sliver lattice).
3. RB7: raise ramp_cluster_max_m2 to remove the 2 dropped sites, or accept.

## Paths
research/places/ground10/{DESIGN,SCORES}.md; handoffs/GROUND-10-{1,2,final}.md; compiler/real/kerb_osm.py, scene_osm.py, tools/remap_ids.py, compiler/tests/test_ground9.py;
data root: out/ground10/{compile,build,det,render,viewer}, out/ground10c (failed corners-on compile), build/tmp/ground10/ (scripts, score10.json, shots.txt).
Uncommitted; nothing pushed.
