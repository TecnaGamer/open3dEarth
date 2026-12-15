# DISK-1: reviewed delete list for /home/tecnagamer/open3dearth-data (READ-ONLY analysis, nothing deleted or moved)

Task DISK-1, read-only analyst, 2026-12-14. Labels: LOCAL-MEASURED (du/stat/grep) or DEDUCED. Sizes are GiB from `nice -n 19 du -sk` (compressed btrfs, zstd:3, so
on-disk). `<data>` = /home/tecnagamer/open3dearth-data. `private/` was not opened (only its name noted): KEEP, never delete.
Reference counts are file counts from a token scan of the repo (excluding .git and repo build/tmp); a handoff/doc mention is a citation, not a dependency.
Dependencies were read by hand for: tests under compiler/tests, compiler/**/*.py, tools/**, region JSONs.

## 1. Totals
| scope | GiB |
|---|---|
| open3dearth-data top-level dirs (du, private/ not measured) | about 231 (owner quoted 237 GB total; /home free 238 GB, 94 % full) |
| out/ (459 entries, 215 dirs) | 174.8 |
| out/ KEEP | 9.0 |
| out/ UNSURE | 5.8 |
| out/ REGENERABLE (Fells chain steps) | 38.8 |
| out/ SAFE-TO-DELETE | 121.3 |
| out/ loose logs/json (about 300 files, ~0 GB) | SAFE, negligible |
| outside out/ (see section 4) | SAFE about 21, UNSURE about 33 (13 of it envs/tools that need a download to rebuild), KEEP the rest |

Approval arithmetic (DEDUCED from the sums): batches A+B (out/ SAFE) = 121 GiB; plus batch C (outside out/, SAFE) about 21 GiB = about 142 GiB.
Adding batch D (out/ REGENERABLE) = about 181 GiB. Free space would go from 238 GB to about 380 GB (A-C) or about 419 GB (A-D), assuming no btrfs snapshot pins the data (section 5).
The 120-230 GB working space is met by A-C alone for the low end of the range; A-D is needed for the upper end.

## 2. How to read the classes
- KEEP: a test, tool, region file, or the current released product reads it, or it is a baseline named in a doc.
- REGENERABLE: rebuilt by a documented command from inputs that stay (raw/, derived/, the cv9 release). Command (LOCAL-MEASURED shape, from `<data>/edit31fells/build.sh`
  and handoffs PIER-1-final, G6-1b-1, ACC-8-1): `$D/envs/py/bin/python -B -m compiler compile-region --region compiler/real/regions/<region>.json --out <dir>/compile --data-root $D`,
  then the per-task chain script in `<data>/build/tmp/<task>/chain*.sh` (adapter build, check, zip). So **do not clear build/tmp/<task> for a task whose out/<task> you may rebuild**.
- SAFE-TO-DELETE: experiment, A/B, determinism or identity side-run; verdict and shas already in handoffs/reports; no test, code or region file reads the path.
- UNSURE: owner decision needed.

## 3. out/ by approval batch

### Batch A: SAFE, A/B / identity / determinism side-runs (52.7 GiB)
Each is a second or third build of a sibling for byte-identity or determinism; the verdict is in the handoff, the sibling stays.

| dir | GB | last mod | purpose | referenced by (T tests, C code/tools, D docs/research, H handoffs: file counts) |
|---|---|---|---|---|
| out/gen3_ident | 2.6 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | C1, H1 |
| out/pier1_ident | 2.1 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/tree1_ident | 2.1 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/fells5_ident | 1.6 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/roof1_ident | 1.6 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/fells6_ident | 1.6 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/furn1_ident | 1.3 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/edit6_ident | 1.3 | 2026-12-13 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/edit3_ident | 1.3 | 2026-12-12 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/ground4_ident | 1.3 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/ground8_ident | 1.1 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/ground5_ident | 1.1 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/ground16_ident | 1.1 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | D1 |
| out/ground15_ident | 1.1 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/ground12_ident | 1.1 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/ground10_ident | 1.1 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/gen1_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | C2, H3 |
| out/tex1_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/pav1_ident | 1.0 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/mark2_ident | 1.0 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/hgt1_ident | 1.0 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/gen4_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | D3, H4 |
| out/gen2_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/fells8_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | C1, H6 |
| out/fells7_ident | 1.0 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/color2_ident | 1.0 | 2026-12-10 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/fells4_ident | 1.0 | 2026-12-08 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/fells2_ident | 1.0 | 2026-12-08 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/fells1_ident | 1.0 | 2026-12-08 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H2 |
| out/tree3_ident | 1.0 | 2026-12-12 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | D1 |
| out/acc8_ident | 0.7 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/acc6_ident | 0.7 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/acc5_ident | 0.7 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/acc3_ident | 0.7 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/acc2_ident | 0.7 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/speed1p | 0.7 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H2 |
| out/g6_ident | 0.5 | 2026-12-12 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | D2 |
| out/mark3_ident | 0.5 | 2026-12-11 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | none |
| out/fact1_ident | 0.5 | 2026-12-09 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | H1 |
| out/cv9_ident | 0.5 | 2026-12-12 | byte-identity A/B comparison output (flags-off vs HEAD); verdict in handoff | D1 |
| out/color2_det | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | none |
| out/cv9_prev_build | 0.5 | 2026-12-12 | determinism/flags-off/baseline side-run of a sibling build | none |
| out/mark3off | 0.5 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | none |
| out/mark3boff | 0.5 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | none |
| out/demo12_open | 0.5 | 2026-12-07 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/combo1_det | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/color2_off | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | none |
| out/hgt1_ref | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/hgt1_noflag | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/hgt1_det | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/furn1_det | 0.5 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/brg4s2 | 0.3 | 2026-12-06 | pipeline milestone / eval experiment output | C1, H4 |
| out/ground4s | 0.3 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | H1 |
| out/pav1_noflag | 0.3 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | none |
| out/pav1_base | 0.3 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | C1, H1 |
| out/furn1_base | 0.3 | 2026-12-10 | determinism/flags-off/baseline side-run of a sibling build | C1, H1 |
| out/tex1_base | 0.3 | 2026-12-09 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/fells5_after | 0.2 | 2026-12-08 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/fells5_before | 0.2 | 2026-12-08 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/fells3test | 0.2 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | H1 |
| out/fells3test_before | 0.2 | 2026-12-08 | determinism/flags-off/baseline side-run of a sibling build | H1 |
| out/speed1c | 0.1 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H1 |
| out/ground10r | 0.1 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | H2 |
| out/ground10c | 0.1 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | H2 |
| out/ground9r | 0.1 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | H2 |
| out/fells5_smoke | 0.1 | 2026-12-08 | determinism/flags-off/baseline side-run of a sibling build | none |


### Batch B: SAFE, older Rotterdam/Bergen/demo experiment outputs (68.6 GiB)
Only handoffs/docs cite these (no test/code reads). Caveat (DEDUCED): demo6..demo33 hold BeamNG zips given to the owner; if the owner has no other copy of a level they still want, say so before approving. Everything is rebuildable from the compiler plus raw/ but slowly.

| dir | GB | last mod | purpose | referenced by (T tests, C code/tools, D docs/research, H handoffs: file counts) |
|---|---|---|---|---|
| out/m3b2 | 4.7 | 2026-12-04 | Rotterdam/Bergen milestone M2/M3 build experiments | D1, H14 |
| out/demo6 | 3.7 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H3 |
| out/demo7 | 3.6 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H5 |
| out/m2c | 3.0 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | C2, D4, H10 |
| out/m3t2 | 2.8 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | C1, H8 |
| out/demo10 | 2.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, H17 |
| out/int3 | 2.6 | 2026-12-05 | pipeline milestone / eval experiment output | C1, D2, H24, T1 |
| out/kerb2 | 2.5 | 2026-12-07 | pipeline milestone / eval experiment output | D1, H3 |
| out/m3b3 | 2.2 | 2026-12-04 | Rotterdam/Bergen milestone M2/M3 build experiments | D2, H4 |
| out/m3v | 2.1 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | C16, D2, H12, T1 |
| out/m3t | 1.9 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | D1, H10 |
| out/m3t3 | 1.8 | 2026-12-04 | Rotterdam/Bergen milestone M2/M3 build experiments | C2, D1, H13 |
| out/m2b | 1.8 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | D4, H5 |
| out/det1 | 1.6 | 2026-12-07 | pipeline milestone / eval experiment output | D2, H1 |
| out/brg3 | 1.6 | 2026-12-05 | pipeline milestone / eval experiment output | C2, D1, H9 |
| out/terr3v3 | 1.4 | 2026-12-07 | pipeline milestone / eval experiment output | H2 |
| out/terr3v2 | 1.4 | 2026-12-07 | pipeline milestone / eval experiment output | H5 |
| out/terr3v1 | 1.4 | 2026-12-07 | pipeline milestone / eval experiment output | C2, H5 |
| out/edge1 | 1.3 | 2026-12-03 | pipeline milestone / eval experiment output | C1, D2, H8 |
| out/demo9 | 1.2 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C2, H6 |
| out/demo8 | 1.2 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H1 |
| out/qual1 | 0.9 | 2026-12-07 | pipeline milestone / eval experiment output | D1, H1 |
| out/m3k | 0.9 | 2026-12-04 | Rotterdam/Bergen milestone M2/M3 build experiments | C1, D3, H5 |
| out/road2 | 0.8 | 2026-12-08 | pipeline milestone / eval experiment output | D1, H1 |
| out/road1 | 0.8 | 2026-12-08 | pipeline milestone / eval experiment output | D1, H5, T1 |
| out/demo5b | 0.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | none |
| out/demo29 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C6, H22 |
| out/demo33 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | D1, H2 |
| out/demo32 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C2, T1 |
| out/demo27 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, H8 |
| out/demo26 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H2 |
| out/demo24 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H1 |
| out/demo23 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C2, D3, H10 |
| out/demo22 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | D3, H4 |
| out/demo13 | 0.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H3 |
| out/demo20 | 0.8 | 2026-12-08 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H16 |
| out/demo19 | 0.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, H25 |
| out/demo17 | 0.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, H15 |
| out/demo15 | 0.8 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | H1 |
| out/demo12 | 0.7 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, H19 |
| out/reg2 | 0.7 | 2026-12-06 | pipeline milestone / eval experiment output | H2 |
| out/m2a | 0.6 | 2026-12-03 | Rotterdam/Bergen milestone M2/M3 build experiments | D2, H3 |
| out/val1 | 0.6 | 2026-12-03 | pipeline milestone / eval experiment output | D1, H3 |
| out/poor1 | 0.6 | 2026-12-08 | pipeline milestone / eval experiment output | none |
| out/bin1 | 0.5 | 2026-12-03 | pipeline milestone / eval experiment output | D1, H2 |
| out/rust2 | 0.5 | 2026-12-04 | pipeline milestone / eval experiment output | C3, D2, H4, T1 |
| out/lidar1 | 0.5 | 2026-12-09 | experiment output | C1, D3, H11 |
| out/rev4 | 0.5 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D2, H6 |
| out/demo5 | 0.5 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | none |
| out/lic3 | 0.4 | 2026-12-07 | pipeline milestone / eval experiment output | H2 |
| out/demo14 | 0.4 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C1, D1, H7 |
| out/demo2 | 0.3 | 2026-12-07 | BeamNG Rotterdam/Fells demo build output (DEMO series) | C2, H6 |
| out/rotterdam_slice1 | 0.3 | 2026-12-03 | experiment output | C35, D32, H25, T7 |
| out/rust3c | 0.3 | 2026-12-07 | pipeline milestone / eval experiment output | H3 |
| out/bergen_slice1 | 0.2 | 2026-12-03 | experiment output | C38, D8, H11, T8 |
| out/rust3 | 0.2 | 2026-12-06 | pipeline milestone / eval experiment output | C1, D1, H6, T1 |
| out/rustx | 0.1 | 2026-12-04 | pipeline milestone / eval experiment output | H1 |
| out/brg4s4 | 0.0 | 2026-12-07 | pipeline milestone / eval experiment output | H1 |
| out/val1fix | 0.0 | 2026-12-07 | pipeline milestone / eval experiment output | D1, H1 |


### Batch D: REGENERABLE, Fells Point chain steps (38.8 GiB)
Each is a step in the PIER-1 -> ACC -> G6 -> TREE-3 -> CV-9 chain. Release 88c56ad7 is content-addressed and the current copy lives in out/cv9 (btrfs du: g6 980 MiB exclusive, cv9 1.64 GiB exclusive, so copies are real, not reflinks; LOCAL-MEASURED). Handoffs record the shas. Rebuild per section 2.

| dir | GB | last mod | purpose | referenced by (T tests, C code/tools, D docs/research, H handoffs: file counts) |
|---|---|---|---|---|
| out/mark2 | 2.3 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | C2, D2, H4 |
| out/kerb1 | 2.3 | 2026-12-09 | pipeline milestone / eval experiment output | C8, D3, H14 |
| out/ground4 | 1.4 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H5 |
| out/ground5 | 1.4 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H5 |
| out/acc2 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D4, H8, T1 |
| out/mark3 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | C2, D2, H4, T1 |
| out/place2 | 1.3 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D3, H10 |
| out/ground10 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D4, H6 |
| out/ground11 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H4 |
| out/ground15 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D3, H3, T1 |
| out/ground12 | 1.3 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | H3 |
| out/ground11c | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H2 |
| out/tree3 | 1.2 | 2026-12-12 | Fells Point chain step build (compile/ + level/zip + checks) | D6, H3 |
| out/ground16 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D8, H4 |
| out/ground13 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H2 |
| out/g6 | 1.2 | 2026-12-12 | Fells Point chain step build (compile/ + level/zip + checks) | C2, D81, H6, T6 |
| out/ground8 | 1.2 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H4 |
| out/acc8 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D6, H5, T1 |
| out/acc6 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D5, H2 |
| out/acc5 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D8, H5 |
| out/acc3 | 1.2 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D9, H6 |
| out/mark3b | 1.1 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D1, H1 |
| out/speed1 | 0.7 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D2, H3 |
| out/color2 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | H3 |
| out/combo1 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | H8 |
| out/tree1 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | C1, H6, T1 |
| out/pav1 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D3, H9 |
| out/hgt1 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D3, H10 |
| out/gen4 | 0.5 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C4, H12 |
| out/furn1 | 0.5 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | C1, H3 |
| out/tex1 | 0.5 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C3, H12 |
| out/roof1 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C3, D2, H13 |
| out/fells8 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C1, D2, H14 |
| out/fells7 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | H5 |
| out/fact1 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | H5 |
| out/gen3 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C1, H3 |
| out/fells6 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C2, D1, H16 |
| out/gen2 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C1, H3 |
| out/gen1 | 0.4 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | C4, D1, H17, T1 |
| out/fells4 | 0.4 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | C1, H12 |
| out/place3 | 0.3 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | C30, D8, H10, T1 |
| out/fells1 | 0.3 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | H9 |
| out/ground6 | 0.3 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | D4, H4 |
| out/fells2 | 0.3 | 2026-12-08 | Fells Point chain step build (compile/ + level/zip + checks) | H5 |
| out/fells5_place3 | 0.3 | 2026-12-09 | Fells Point chain step build (compile/ + level/zip + checks) | H1 |
| out/attr3 | 0.1 | 2026-12-09 | pipeline milestone / eval experiment output | H2 |
| out/ground9 | 0.1 | 2026-12-10 | Fells Point chain step build (compile/ + level/zip + checks) | D4, H3 |
| out/acc4 | 0.0 | 2026-12-11 | Fells Point chain step build (compile/ + level/zip + checks) | D9, H3 |


### Batch E: UNSURE (5.8 GiB), owner decision

| dir | GB | last mod | purpose | referenced by (T tests, C code/tools, D docs/research, H handoffs: file counts) |
|---|---|---|---|---|
| out/m3b | 2.2 | 2026-12-03 | M3B roof work; tools/eval/m3b3_roof_eval.py hard-codes out/m3b/work/*.las (only work/ needed) | C2, D2, H13 |
| out/cv9_r1 | 1.5 | 2026-12-12 | cv9 revision-1 build (1 doc ref); newer than most; check it is not the owner-reviewed one | D1 |
| out/demo35 | 0.8 | 2026-12-08 | Latest Rotterdam BeamNG demo zip (o3e_rotterdam_demo35.zip), 63 handoff refs; may be the copy the owner installed | C15, D47, H63 |
| out/perf1 | 0.6 | 2026-12-04 | PERF-1 captures; tools/perf/env.sh + analyze.py default to it | C2, H4 |
| out/pier1 | 0.6 | 2026-12-09 | PIER-1 Fells release/level: identity reference ("PIER-1 default sha 7196a55b" in 5+ handoffs, shas are recorded), test_validate2 mentions | D31, H46, T1 |
| out/demo4 | 0.2 | 2026-12-07 | Rotterdam appearance output: default --out of appearance_rdam.py, read by run.py/replace.py | C4, H6, T3 |


### KEEP in out/ (9.0 GiB)

| dir | GB | last mod | purpose | referenced by (T tests, C code/tools, D docs/research, H handoffs: file counts) |
|---|---|---|---|---|
| out/cv9 | 1.7 | 2026-12-12 | CURRENT Fells release 88c56ad7 (compile/), input of web1 build_open.sh; test_web1 reads cv9/build/build_report.json | C3, D5, H6, T3 |
| out/perf2 | 1.3 | 2026-12-04 | PERF-2 capture read by test_perf2 | H3, T1 |
| out/ref2 | 1.1 | 2026-12-03 | REF-2 releases read by test_brg1 and bridges/real.py | C2, D2, H8, T2 |
| out/int1 | 0.9 | 2026-12-04 | INT-1 integrated releases/regions; base of bergen_slice1_int3.json; test_rust3 real-data opt-in | C11, D2, H9, T1 |
| out/m3v2 | 0.9 | 2026-12-03 | M3V2 release read by test_rev2; regions read by tools/m3v2, tools/perf/make_inputs | C12, D2, H10, T1 |
| out/reg4 | 0.8 | 2026-12-07 | REG-4 Rotterdam release read by test_demo6 and appearance_rdam default --release-root | C7, D3, H30, T1 |
| out/reg3 | 0.7 | 2026-12-06 | REG-3 Bergen release hard-coded in tools/eval/terr3_s0_extract.py (K_B before) | C2, D2, H6, T1 |
| out/current | 0.7 | 2026-12-03 | Rotterdam/Bergen current builds; VIS-1 baseline source (BASELINE.md); 135 doc refs | C46, D135, H59, T12 |
| out/val2 | 0.6 | 2026-12-03 | VAL-2 legacy Bergen release read by test_product_formats | D2, H3, T1 |
| out/brg4s2b | 0.3 | 2026-12-06 | BRG-4 s2b Bergen release hard-coded in tools/eval/terr3_s0_extract.py | C1, H2 |
| out/baseline | 0.0 | 2026-12-03 | VIS-1 visual/size baseline renders + BASELINE.md | C43, D165, H71, T16 |

## 4. Outside out/ (sizes GiB, mtime 2026-12-03..14)
### Batch C: SAFE (about 21 GiB)
| path | GiB | purpose | references |
|---|---|---|---|
| build/demo22_bytes, demo19_bytes, demo17_bytes, demo13_bytes, demo20_bytes, demo29_bytes | 4.4 | demo byte-compare copies (A/B) | handoffs only |
| build/demo10_noflag_{head,new}, demo9_noflag_{head,new}, demo10_baseline_norepl | 3.9 | flags-off identity A/B builds for DEMO-9/10 | handoffs only (verdicts recorded) |
| build/tmp/{m1fix,m0s2,m0fix,m2a,m0s1} | 4.1 | Dec 3-4 milestone scratch, no scripts inside | 2 handoff mentions each |
| verify7fells, verify9fells | 2.8 | VERIFY-7/9 work dirs (out_a/out_b + .verify) | handoffs only; tests build their own |
| rules5 | 1.1 | RULES-5 head/new/ops work dir | handoffs only |
| terrainon_ident | 0.9 | TERRAIN-ON identity runs, digests recorded in handoffs/TERRAIN-ON-final.md | handoffs. Delete only after the coordinator has read the digests (TERRAIN-ON-2 said digests not yet recorded; TERRAIN-ON-final now exists) |
| tmp/e19_*, tmp/e21_* (8 dirs), tmp/e19toy | 1.7 | EDIT-19/21 head/new identity scratch (Dec 13) | none. Not tmp/tmp5fvq0kmd (modified today 2026-12-14: possibly live) |
| demo12, demo16, sfm1 | 2.3 | old demo work dirs / SfM study | handoffs only |
| demo11 demo19 demo20 demo27 demo29 terrain1toy ui1toy edit11toy edit12fells, withdrawn_gallery_2026-12-06 | about 0.6 | small old work dirs | handoffs/docs only; withdrawn_gallery: owner call (UNSURE) |

### Batch F: UNSURE outside out/ (about 33 GiB)
| path | GiB | note |
|---|---|---|
| build/demo23fix, demo23fix2, demo28, demo30, demo21, tools1, geo1 | 5.5 | recent DEMO fix builds / tool builds; demo30 is the DEMO-30-FIX series, tools1/geo1 may feed cache/tools1 |
| build/tmp (rest, about 6 GiB: ui1 1.2, nat1 0.5, edit3 0.4, m3b2/m3b3/ref2/ground8 ...) | 6 | holds per-task chain scripts and mutation harnesses (mut.py named in test_acc8/g6rel/cv9/mark3 docstrings) and test scratch roots (test_ui1 build/tmp/ui1, test_ops build/tmp/edit3). Deleting loses the regeneration scripts for batch D |
| envs/torch 6.8, envs/opensfm 3.2, tools/mamba-root 3.1, envs/cxxbuild 2.0, envs/demo11 1.5, envs/demo16 0.5, envs/sumo 0.46 (0 refs), tools/pip-cache+opensfm-src 0.5, cache/pixi 2.2 | 20 | tool/ML envs; rebuilding needs downloads, which are not authorised. Leave unless the owner approves re-download. envs/sumo has 0 handoff refs (one tools/eval script) |
| models/owlv2 0.58, raw/demo1-rotterdam-3d 0.83, derived/demo14_shapes 0.76, viewer 0.9 | 3.1 | Rotterdam demo inputs and per-level viewer builds (viewer/ regenerable from out/ levels) |

### KEEP outside out/ (about 20 GiB)
envs/py (the project interpreter, 27 refs), envs/pdal/3dfier/roofer/bin1-eval/pixi; raw/* (3.2, region inputs, re-download needs approval; raw/nvdb, raw/bgt read by tests); derived/* except demo14_shapes (inputs of web1 and Fells chain, test_ops reads derived/fellspoint_2026-12-08); web1 (0.35, current Fells M1 product; build/ 296 MB deletable per WEB-1-final only after owner OK); edit31fells (test_edit31 REAL); terrain1fells, terrain1 (test_verify, test_verify_v7 fixtures; skipif absent); edit32 and terrain1* (current EDIT-32/TERRAIN-ON work); ui1fells (EDIT-30 current editor window); build/rust-target (tests); cache/{tools1,pc1,models,m3v2,proj-data}; models/dinov2-small; logs, acc1, auto1 (test_auto1), bench1, cmp1, aerial1, reg1, model1, toy, nice (small, referenced); **private/ (denylist and private area, never delete)**; tools/gpu_busy.sh.

## 5. btrfs / snapshots
- /home is btrfs (zstd:3, discard=async) on subvol /@home (LOCAL-MEASURED, `mount`).
- `btrfs subvolume list /home` needs root: unknown. `snapper list-configs` shows NO configs, and /home/.snapshots does not exist, so no snapper snapshots of /home (LOCAL-MEASURED). Timeshift not installed. Other snapshot tools or manually created snapshots of /@home cannot be excluded without root: UNKNOWN. First deletion batch should be checked with `df -h /home` before and after (discard=async may delay the freed number a few minutes).
- Reflinks: `btrfs filesystem du` (no root) shows out/g6 981 MiB exclusive of 1.13 GiB and out/cv9 100 % exclusive, so deleting copies frees nearly the full du size (LOCAL-MEASURED on two dirs; others DEDUCED).

## 6. Caveats
- Reference scan is textual (token match) plus hand review of every code/test hit; a path built dynamically (for example bridges/real.py globs `out/*/<region>/build/releases/*`, line 49) could still read an out/ dir that scanned as SAFE if it holds a Rotterdam/Bergen release for that region. Mitigation: run the Rotterdam/Bergen tests (test_brg1, test_m2a, test_brg2) after batch B, or move batch B to a holding dir on the same filesystem first (no space gain until removed).
- Handoff-cited baselines are recorded as shas, so deleting a dir loses the bytes, not the verdict. A future byte-identity check needs a fresh HEAD build anyway (TERRAIN-ON did both sides fresh).
- Not verified: contents of any directory were not opened beyond `ls`; mtimes are dir mtimes.
- Nothing deleted, moved or written outside this file and handoffs/DISK-1-final.md.
