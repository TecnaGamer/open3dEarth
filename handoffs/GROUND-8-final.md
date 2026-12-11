# GROUND-8 final (2026-12-10): inspect the 19 E1 sites, build level o3e_fellspoint_23 (ramp_merge + ramp_end_reach_mm 2500 + deficit)
Implementation + inspection agent, CPU only, software rendering only, nothing committed. `<data>` = data root. Labels per AGENTS.md. Checkpoint GROUND-8-1.

## Honesty statements
- The pre-registered B2b precision bar (0.85) was MISSED (16/19 = 0.842 at 2.5 m, GROUND-7). That stays true. The inspection below is a POST-HOC visual judgement by one agent, on the 3 sites that failed the geometric check; it does not make the bar met and no bar was changed.
- The 0.904 KP recall (GROUND-7, E1 + merge) was seen data (GROUND-6), not blind; it was not re-measured here.
- One of the 19 new sites lies in the private exclusion zone; it was not viewed, rendered or described (it passed the geometric check). Inspection sample = 3 failing + 2 random of the other 18 (seed 8: 1161522603.e0, 1163458190.e0).

## Step 1-2: judgement (script `<data>/build/tmp/ground8/list8.py` from score7.py; renders `<data>/build/tmp/ground8/render2` oblique, `render3` top-down, `render_final`)
Failing B2b sites (way key, e = way end; local coords of the released ramp in the level frame, x/y m):
| site | role | ramp at (x, y) | what the top-down and oblique renders show (software WebGL, DEDUCED by eye) | judgement |
|---|---|---|---|---|
| way/1162558589.e1 | failed B2b | (-101.6, 304.0) | mouth of a side street between two buildings; ramp at the corner of the right-hand sidewalk, at the kerb line, paired with an existing ramp on the other corner (way end e0) | PLAUSIBLE (no marked crosswalk in the model, but an OSM crossing way) |
| way/1163460354.e1 | failed B2b | (80.1, 315.1) | side-street mouth with a marked crosswalk; ramp at the corner next to the crosswalk | PLAUSIBLE (clearest of the three) |
| way/1164771840.e1 | failed B2b | (-237.5, 295.7) | side-street mouth, ramp at the sidewalk corner on the kerb line, other end already had a ramp | PLAUSIBLE (no marked crosswalk) |
| way/1161522603.e0 | random | (-17.4, 327.9) | pedestrian cut at the ends of a raised island between two crosswalks | PLAUSIBLE |
| way/1163458190.e0 | random | (214.2, 339.2) | side-street mouth corner, ramp at kerb line, other end has a ramp | PLAUSIBLE |
Harm check (blocks a doorway or makes a step into a building): none of the 5 ramps touches a wall or door; all sit at the kerb line, 3-4 m from the building facade. 3 of 3 doubtful plausible, 0 harmful. Limits: ramps are faint in the textures, so I judged placement, not slope or flatness; 5 of 19 sites seen (1 withheld for privacy); "implausible by the script" meant mostly "not exactly on the outline boundary / more than 1.5 m from a walkway", which the renders do not show as a visible problem.

## Step 3: build (script `<data>/build/tmp/ground8/run_ground8.sh`, chain.sh)
Region `compiler/real/regions/fellspoint_place3_ground8.json` = ground5 region + `ramp_end_reach_mm: 2500` (ramp_merge true, kerb_raise_mode deficit). Release 4dacff7d4f148782d445ed40bf9791b6ae21be36664f0b8665105aa372d553cf: compile OK, ramps 184 (167 in level 22), merged_sites 142, ramps_osm_tag 194, inferred 61, 0 overlap drops. Id re-keying with the new `tools/remap_ids.py` (copy of the GROUND-5 script, header added, path made repo-relative) from the level 22 documents: shapes 1179, height facts 8, facade observations 3451, tree evidence 787; pavilion and roof observations re-measured. Flags = level 21 set + deficit (as level 22 script), `--level o3e_fellspoint_23`, output `<data>/out/ground8/build/`.
- `check --obstruction` exit 0, pass (route 942.07 m, 0 gaps, 0 steps, max |dz| 0.0213 m). `check --zip` exit 0, level identity ok.
- Zip `<data>/out/ground8/build/o3e_fellspoint_23.zip` 190,945,112 B, sha256 7a5ec7951c8d6f48b8d7373a5ce8195086c7b8ccc3bb6ea4f3ac93195156636e.
- Determinism: rebuild `out/ground8/det`, `diff -rq out/ground8/build out/ground8/det` empty.
- Default-OFF identity (working tree incl. E1 code): COMBO-1 flag build vs `out/combo1` `diff -rq` empty; Rotterdam demo35 flag set vs `out/gen4_ident/rot_base` `diff -rq` empty; Fells pier1 region compile vs stored 342b8ba8 release: every file identical except manifest.json (code identity, same as GROUND-5; note the release directory name differs for that reason).
- Budget (`tiles8.py`, same 25 tiles; LOCAL-MEASURED): vs level 21: visual 2,239,874 -> 2,235,663 (-4,211, -0.19 %), collision 439,062 -> 442,448 (+3,386, +0.77 %), worst tile t_1_m1 +2.83 %, zip -0.87 %. vs level 20: visual -5,082 (-0.23 %), collision +3,520 (+0.80 %), worst tile +3.45 %, zip +10.4 % (tint textures, also in level 21). The worst tile exceeds the 2.5 % bar GROUND-5 used, but is inside the accepted level-19 budget (worst tile +5.59 %).
- 5 renders by eye (not a gate): `render_final/{A,B,C,R2}_topdown.png`, more in render2/render3.

## For the owner to decide
1. Accept level 23 as the ramp variant (ramp_merge + E1 2.5 m): meets the redefined CL bar (0.972, GROUND-7) and KP 0.904 on seen data; the precision bar was missed by one site and the visual check supports it only post hoc and on a sample. Or keep it opt-in, level 22 (merge only) stays the safe default.
2. Whether the worst-tile +2.83 % vs level 21 is acceptable (inside the level-19 allowance).
3. A game test of level 23 (not done: no GPU/game use). Ramp flatness against lidar (M5) remains unmeasured.
New files: compiler/real/regions/fellspoint_place3_ground8.json, tools/remap_ids.py, handoffs/GROUND-8-{1,final}.md. Not committed.
