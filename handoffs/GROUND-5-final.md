# GROUND-5 final (2026-12-10): P3 corner-ramp merge, opt-in `ramp_merge`, level o3e_fellspoint_22

Implementation agent (Claude Sonnet 5.5). CPU only, no GPU, nothing committed. `<data>` = data root. Labels as AGENTS.md.
DESIGN.md sections 1-4 sha256 re-verified unchanged: f778cfda7bb7c1384364b067bfbdc669dc721483058b2ca3afc67f5058469fff
(`awk '/^## 5\./{exit} {print}' research/places/ground3/DESIGN.md | sha256sum`). Checkpoints GROUND-5-1, GROUND-5-2.

## M4 (before code; LOCAL-MEASURED, `<data>/build/tmp/ground5/m4.sh`, dump_sites.py, m4_analyze.py)
HEAD site list from a compile of the GROUND-4 region: 243 crossing points, 7 raised, 236 sites, 175 OSM-tag / 61 inferred. Greedy HEAD rule keeps
167, drops 69 (0 water/edge drops). Union-find clusters: 98 singles + 69 pairs, no 3- or 4-site cluster. Pair ramp-union area 6.4 / 8.6 / 10.4 m2
(min/median/max), cap 12 m2 never reached. Union zones all single polygons.

## Mechanism (ONE; replaces the `overlap` drop only when `ramp_merge` is true)
`compiler/real/kerb_osm.py`: params `ramp_merge` (default false) and `ramp_cluster_max_m2` (12); `_plan_ramps_merged`: water/edge drops as before, then
union-find over `Z_i intersects Z_j` on key-sorted sites; one `kerb_ramp` candidate per cluster (zone = union Z, ramp = union R, key = first key, `~<n>`
suffix when n>1, `data["sites"]`); clusters above the cap fall back to the old greedy single ramps (counted `dropped_cluster_cap`). Report keys
(only when on): dropped_overlap 0, merged_sites, clusters, dropped_cluster_cap. `scene_osm.py::_kerb_ramp`: evidence attrs over the cluster's sites.
Two repairs found by the first compile (DOUBLE_OWNERSHIP, footway vs kerb return): (a) `_close` (0.06 m mitre closing of the union, ramp clipped to zone)
removes pinch necks from barely overlapping rectangles; (b) in `KerbField.walls`, return-wall end heights under 1 mm are snapped to 0 (a 3 um end
height made a near-degenerate sloped sliver the exact gate class as flat and coincident). Both only when `ramp_merge` is on. Region file
`compiler/real/regions/fellspoint_place3_ground5.json` = ground4 (deficit ON) + `ramp_merge: true`; release `6f04c6e20b54ad9be673ae48eacf35724e116d872c3e96cc566ac6661a71a517`.

## Bars (A3.*, unchanged)
| bar | result | verdict |
|---|---|---|
| A3.1 0 overlap drops; ramps + merged = sites | dropped_overlap 0, cap 0, water/edge 0; 167 ramp features (98 + 69 clusters), merged_sites 138, total sites 236 | MET |
| A3.2 recall of 241 `kerb=lowered` nodes with a released ramp within 1.5 m >= 0.90 | HEAD 141/241 = 0.585, merged 149/241 = 0.618 (offline from the same sites, `recall.py`) | MISSED |
| A3.2 precision >= 0.85 | OSM-tag/lowered-flush: 175 of 236 sites carry a lowered/flush kerb tag (0.74); 170/236 have a lowered node within 1.5 m (0.72); lidar-flush part (M5) NOT run | NOT MEASURED (proxy below bar) |
| A3.3 ramp flush step vs lidar (M5) | not run (no lidar step measurement written) | NOT MEASURED |
| A3.4 exact gate OK, fail-closed edge check silent, 0 clusters above cap | compile status OK, no AdapterError, 0 over cap; slope rule at the ramp axis not re-measured (unchanged ramp_z) | MET (gate, cap); slope not measured |
| A3.5 triangles +-1 % | visual -0.75 % (see below) | MET |
Why recall stays low (LOCAL-MEASURED): of the 92 lowered nodes without a ramp within 1.5 m, 15 are 1.5-3 m, 54 are 3-6 m, 23 > 6 m from any ramp. The
"upper bound about 236" counts sites, not nodes: about 2 nodes per site and many lowered nodes sit where no crossing site exists (no crossing way / node
on the carriageway outline). P3 cannot close this; a site-generation change (nodes as sites) would be a new problem. No bar was changed.

## Level o3e_fellspoint_22 (script `<data>/build/tmp/ground5/run_ground5.sh compile|pav|roof|build|det|check|zipcheck`, chain2.sh)
GEN-4 + COMBO-1 flag set + `--brick-tint-bounds` (level 20 was built without the tint flag, so level 22 differs from 20 by ramp_merge AND tint bounds; triangle counts are unaffected by tint, the zip is). First build/check ran without the tint flag (zip c9c20bcf...), then rebuilt with it; all numbers below are the final tint build. Output `<data>/out/ground5/build/`. Deficit mode ON (region).
Sequential feature ids shift in the merged release (35 walk/kerb features vanish, 138 renamed `~2`), so id-keyed documents were re-keyed through the
external key by `<data>/build/tmp/ground5/remap_ids.py` (shapes 1179 refs, height facts 8, facade observations 3451, tree evidence 787; outputs
`<data>/derived/ground5_2026-12-10/ids/` with new sha256 files; pavilion and roof observations re-measured with the unchanged tools). Consequence for any
future use of `ramp_merge`: every id-keyed derived document needs this step.
- `check --obstruction` exit 0, pass (route 942.07 m, 0 gaps, 0 steps, max |dz| 0.0213 m); `check --zip` exit 0, level identity ok.
- Zip 191,045,565 B, sha256 d96a0a934663a8adce73f7f5e7719a3469d600785cc61e735f56f2c604e3742a (zip +10.4 % vs level 20, from the tint-bounds textures; without the flag it was 172,425,879 B, c9c20bcf..., -0.34 %). Determinism rebuild (`out/ground5/det`): `diff -rq` empty, same zip sha.
- Budget vs level 20 (`tiles_cmp.py`, same 25 tiles): visual 2,240,745 -> 2,223,977 (-16,768, -0.748 %), collision 438,928 -> 441,172 (+2,244, +0.51 %),
  zip +10.4 % (tint). Worst tile t_m2_1 +2.392 % (bar +2.5 %: met), then t_1_0 +1.82, t_0_m2 +1.58, t_m2_m1 +1.13.
- Renders (software, `render.sh`, web_view.py) `<data>/build/tmp/ground5/render/`: 00 Thames St corner at Broadway, 01 Fleet St corner (a merged cluster), 02 mid-block
  crossing on Fleet St, 03 plaza corner. Opened 00 and 01 only; ramps visible, no obvious defect (not a gate; ramp flatness not judged visually). None near the private area.

## Default OFF identity (LOCAL-MEASURED)
Fells: working-tree compile of the pier1 region equals the stored 342b8ba8 release in every file except manifest.json (adapter/config/terms differ, code identity;
`<data>/out/ground5_ident/`). COMBO-1 flag build from the stored release: `diff -rq out/combo1` empty. Rotterdam demo35 flag set: `diff -rq` vs `out/gen4_ident/rot_base` empty.

## Tests
`compiler/tests/test_ground5.py` 7 OK (corner pair -> one cluster; default drop control; disjoint not merged; single cluster identical; chain over cap split and counted;
water/edge still dropped; shuffled input identical). Fail-first on a HEAD archive: 2 FAIL + 2 ERROR (missing new report keys) of 7, the other 3 are controls
(`<data>/build/tmp/ground5/failfirst.txt`). test_ground4 + test_kerb1 + test_ground5: 32 OK. Full suite not run. No unit test of the 1 mm tip snap or `_close` on their own.

## Files (uncommitted)
New: compiler/tests/test_ground5.py, compiler/real/regions/fellspoint_place3_ground5.json, handoffs/GROUND-5-{1,2,final}.md. Modified: compiler/real/kerb_osm.py, compiler/real/scene_osm.py.
Caveats: A3.2 recall missed, precision/M5 not measured; level is private (FELLS-6 facts); check/zip/det repeated on the final tint build (pass, empty diff).
