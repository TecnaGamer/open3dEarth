# COMBO-1 final (2026-12-10): all finished opt-in Fells Point features in one level, o3e_fellspoint_19

Role: build/verification. CPU only, software render only. Nothing committed. Labels as in AGENTS.md. `<data>` = data root.
Private local build (FELLS-6 PRIVATE photo facts are in the level, as in GEN-4). Built from git HEAD 3d01977 (tree clean).

## Command (script `<data>/build/tmp/combo1/run_combo1.sh build|det|check|zipcheck`; flock -w 3000, nice 19, prlimit 8 GB, 2 threads)
GEN-4 flag set (`--facades midatlantic_rowhouse --facade-observations --facade-scale --road-look granite_curb --daylight
--waterfront --building-shapes(+sha) --roof-elements <hgt1 re-measured roof obs> --material-library --facade-order`), plus
`--height-facts --height-facts-sha256`, `--pavilion-order --pavilion-facts --plaza-paving` (tag_learning off),
`--us-markings <osm overpass.json>`, `--osm-furniture`, `--tree-policy admit-credible --tree-evidence` (no `--drop-trees`),
`--level o3e_fellspoint_19`. Roof obs: the HGT-1 fix-round file (measured on the heighted release; the original one fails
closed on ROOF-1 R2). Release 342b8ba8... Output `<data>/out/combo1/`.

## Results (LOCAL-MEASURED)
- Build: 253.6 s wall, 252.2 s CPU. Second identical build: `diff -rq combo1 combo1_det` empty, same zip sha256 (determinism holds).
- `check --obstruction` exit 0, pass: 0 gaps, 0 steps, obstruction hits 0 in 6,488 candidates. `check --zip` exit 0, level identity ok.
- Zip `<data>/out/combo1/o3e_fellspoint_19.zip` 173,173,803 B, sha256 cd4b2bbdbbed4e1105ef479a1572232c1f64d1956a37ca1cb52fc97e283efee0.
- Triangles vs plain GEN-4 level 13 (zip sha d146094e...; same 25 tiles): visual 2,208,156 -> 2,239,874 (+31,718, **+1.436 %**),
  collision 438,320 -> 439,062 (+742), zip +3.95 %. Worst tile t_0_m2 **+5.59 %**, then t_m2_0 +3.65, t_0_m1 +2.32, t_m1_0 +2.24.
  **Budget bars exceeded** (level +<=1 %, worst tile <=+2.5 %). Sum of the separate features (markings alone were +0.94 % / 2.24 %)
  explains it; the Broadway Square tiles take pavilion, paving, markings, furniture and trees together. The user decides whether to accept.
- Interactions (`<data>/build/tmp/combo1/interact.py`, interact.json): 18 admitted trees, 31 furniture objects, 2 pavilions, 20,662 paint tris.
  Tree-furniture min 2.75 m (0 pairs < 2 m); furniture-furniture min 1.05 m; tree-tree min 3.0 m; paint-furniture min 1.12 m (none within 0.3 m);
  paint-tree min 0.94 m (1 tree within 1 m of paint, kerb side, no overlap); pavilion f-...1190 (Thames St front) nearest tree 8.4 m,
  nearest furniture 17.7 m, nearest paint 3.4 m. The other pavilion (f-...1039) is far north of the route (147 m+ from any furniture).
  The route obstruction check covers lane clearance for all of them. No overlaps found. Not tested: object-vs-facade-relief and tree crowns vs pavilion roof beyond the distances above.
- Renders (software WebGL via web_view.py, NOT the game; Chromium could not run under the 8 GB prlimit, so that step ran without it):
  `<data>/build/tmp/combo1/render/` 00 Broadway Square from above, 01 square at street level, 02 Thames front, 03 Broadway south,
  04 mid-block, 05 pier (eye inside the pier hall: viewer shows single-sided walls, which is not a level change). No view near the private area.
- Staged: the open3d-handoff folder under bnge-tests: o3e_fellspoint_19.zip (sha256 as above) and `o3e_fellspoint_19_COMBO-1.txt`.
