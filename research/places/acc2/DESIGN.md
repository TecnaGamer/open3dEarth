# ACC-2 design note: shape fallback ladder and form-aware G3 (written before any code or result of this task)

Task ACC-2, 2026-12-11. Source recommendation: research/places/acc1/REPORT.md section 5.1 and section 9 task B. Evidence labels as in AGENTS.md.
Producer-only change in `compiler/adapters/beamng/lidar_shapes.py`. The consumer (`load_shapes`, `ShapedRelease`, build.py, ownership gate) is untouched. G6 is NOT touched (parked, owner decision pending).

## 1. What was read
The producer `lidar_shapes.produce/assess/shape_gates`, DEMO-14/14b/LIDAR-1/HGT-1/PIER-1 handoffs, tools/remap_ids.py, the ground16 chain scripts (build/tmp/ground16/run16.sh), the ACC-1b scripts and per-building rows (<data>/build/tmp/acc1). Facts that shape the design (LOCAL-MEASURED, from the 28b shapes file): 542 corrected / 637 kept; kept by gate: G3 379 (+ combinations), A1 67 (+ combinations), G8 56, G1 36, A2 5 (+ combinations), G6 7+2. `produce` already computes the unregularised ("staircase") assessment `rec_s, mesh_s` for every building that has a regularised mesh, and then DISCARDS it when A1/A2 refuse the regularised one. Shapes records carry no footprint; the file is pinned to the release frame digest only.

## 2. Root invariant
A building ships the best shape that passes the same gates, never a box when a gate-passing shell exists. The gate set (G1-G8, G7 lane clearance) is unchanged; A1/A2 become a RANKING between the regularised and the unregularised shell (a refusal of the regularised rung is not a refusal of the building).

## 3. The ONE decision mechanism
`ladder_select(rec_reg, mesh_reg, rec_stair, mesh_stair)` in lidar_shapes.py, called once per building in `produce` after A1/A2 (only when `prm["ladder"]` is true):
1. rung 1 regularised shell: status corrected after G-gates and A1/A2 -> ship it (unchanged result);
2. else rung 2 unregularised shell of the same roof model: its own assess() status is corrected (G1-G8, same thresholds) -> ship it; its record replaces the building's record (fields `rung: "unregularised"`, `ladder: {regularised_reasons, wall_planes, ...}`);
3. else rung 3: the released box (kept, reasons from rung 1 plus rung 2).
Form-aware G3 (in assess, only when `prm["G3F_*"]` keys exist): the absolute gain bar (0.5 m) is replaced by `G3F_abs_m` (0.2 m) when the released building is a flat extrusion (lod starts with LoD1) AND the shell is pitched (> 30 % of its roof area on planes steeper than 15 deg, both from the fit half) AND ratio MAE_after <= 0.5 x MAE_before (the ratio bar of G3 is kept) AND G4 still holds. Nothing else in G3 changes.
What it replaces: the current `produce` rule "A1/A2 failure => kept". Nothing else is replaced; no second decision site exists (assess gates are reused verbatim).
Opt-in: CLI `lidar_shapes.py run --ladder` (produces KIND o3e-building-shapes@1 unchanged, VERSION lidar-shapes@3, params gain the ladder keys only when set). Default producer output stays byte-identical (checked: baseline reproduces PIER-1 sha 7196a55b). The build selects it only through the existing `--building-shapes FILE --building-shapes-sha256 SHA`; no build.py change.

## 4. Owners, readers, writers
Writer: `produce` only. Readers: build.py `LS.apply` (visual + collision), facades (wall segments), roof_elements/pavilion measure (re-run in the chain, `pav` and `roof` steps), HGT-1 height facts (key off G6-only refusals; re-keyed unchanged), check/obstruction, remap_ids (re-keys the file), scorecard. A newly shelled building passes through the same readers as the existing 542 shells.

## 5. Failure cases and answers
- Partial write / crash: write_shapes writes one file then the sha file; the chain pins sha256; `load_shapes` fails closed on mismatch, wrong frame, unknown id, open mesh, > 3 m outside.
- Reused ids / stale version: ids are release-specific. Producer is run on the PIER-1 release (the release the 28b shapes were made on) and re-keyed to the 28b release by `tools/remap_ids.py` (fails on any id without counterpart). Check added: footprints of all corrected buildings identical between the two releases (producer-release footprint vs 28b-release footprint, exact), because the shapes file does not pin footprints.
- Footprint outline mismatch: G6 predicate (< 0.05 m2 symmetric difference) is applied to the rung 2 shell by its own assess(); a rung-2 shell that changes the outline stays refused, so Pendry-type G6-only buildings are NOT helped here (expected; G6 parked).
- Ownership gate: shells are visual+collision replacements of the building only; footprints are as released within 0.05 m2; checked by the exact ownership gate in the chain.
- Triangle/wall-plane explosion of a staircase shell: measured (acceptance C7). No per-building cap is invented; the aggregate bound is the acceptance bar.
- G8 invented heights stay refused because rung 2 runs the same G8.
- Bad regularisation hidden by the ladder: a rung-2 shell must pass G3 against the released box on the held-out half, so it can never be worse than the box by MAE (fit half selected, held-out scored).
- Cross-platform: pure numpy/shapely deterministic; second build diff -rq.

## 6. Acceptance criteria (fixed now, before any run; none is changed after looking)
Baseline = level 28b audit (ACC-1b): 37 off buildings, 22 head/wing candidates (A1 13, G8 4, G6 2, A2 1, G1 1, G5 1), shell roof MAE median 0.17 m (524 shells), 115/318 boxes pitched in lidar. Audit metrics re-run with research/places/acc1/scripts, private zone (45 m) excluded.
- C1 identity: producer without `--ladder` on the PIER-1 release reproduces sha256 7196a55b...; Rotterdam demo35 and Fells release default-off `diff -rq` as in handoffs/GROUND-12-final.md (Fells release differs only in manifest.json).
- C2 coverage: of the 22 head/wing candidates, the 14 refused by A1 or A2 (13 + 1): at least 10 are rendered as a stepped shell. Of the 37 off buildings, those refused by A1/A2 (18): at least 12 become shells. Whatever the gates decide; counts reported honestly, no gate or parameter is tuned.
- C3 accuracy: median held-out MAE (audit measure, odd half) of the newly shelled buildings <= 0.20 m (existing shell median 0.17 + 0.03); no newly shelled building has held-out MAE above its own box.
- C4 never worse than the box: for every building that changes box -> shell: off_cells (|err| > 2 m) after <= before, and MAE after <= before. Violations: 0. Total off buildings after <= 25 (the ACC-1 target of <= 20 is unreachable without G6: 5 buildings, 73 % of the off area).
- C5 footprints: every new shell has footprint_change < 0.05 m2 (producer); footprints of the corrected buildings are identical between the PIER-1 release and the 28b release; all non-building features unchanged (features compare against level 28b: same ids, 0 differing outside buildings and their dependents' known readers).
- C6 gates: compile, remap, pav, roof, build, `check --obstruction`, `check --zip` exit 0; exact ownership gate passes; lane obstruction hits 0; second build `diff -rq` empty.
- C7 budget: total shell triangles in the shapes file <= +10 % vs the 28b file; package triangles reported.
- C8 G3F: every building accepted by the form-aware rule: box flat, shell pitched, ratio <= 0.5 and held-out MAE_after <= MAE_box; count reported (expected about 12 from the existing records, ESTIMATE; the audit's 17 / 37 used a different pitched test).
- C9 tests: fail-first tests in compiler/tests/test_acc2.py (ladder takes the stair shell when regularised refused by A1/A2, still refuses when the stair fails a gate, G6-failing shell stays refused, G3F accepted only for flat box + pitched shell, default producer bytes unchanged, a deliberately bad fixture stays refused); test_demo14, test_lidar1, test_hgt1 unchanged-green.
One repair round only; if a gate fails, stop and report options.

## 7. Out of scope
G6 (parked), tower scope cut of DEMO-14b (G8/A1-expected hand counts stay), tree and marking tasks, game test.
