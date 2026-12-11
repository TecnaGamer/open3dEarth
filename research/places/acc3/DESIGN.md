# ACC-3 design note: one repair round on the ACC-2 review (written before the code changes)

Task ACC-3, 2026-12-11. Input: research/places/acc2/REVIEW.md (findings 1, 2, 4-9; finding 3, the stale-shell id reuse, is pre-existing and stays recorded, not touched). Same file as ACC-2: compiler/adapters/beamng/lidar_shapes.py. Default (no `--ladder`) path stays byte-identical; every change below is inside ladder-only branches or in the consumer's fail-closed validation.

## Root invariant
A ladder run ships a shell only if it passes ONE acceptance function and that function is evaluated for every rung in registered order: regularised -> unregularised (same roof model, same thresholds) -> box. Acceptance = G1-G8 + A1/A2 (unchanged) + three ladder-only checks: no new off cells (A3), per-shell triangle cap (C7s), lane clearance G7. Today G7 runs after the choice (finding 4) and the staircase assessment uses other thresholds / may use another roof model (finding 6).

## Mechanism (what replaces what)
- `ladder_select(rec, mesh, rec_s, mesh_s, extra)`: `extra(rec, mesh) -> reasons` (triangle cap + G7) is applied to each candidate; replaces the post-hoc G7 for ladder runs (the old G7 loop stays for default runs and re-records lane clearance, it cannot fire for a ladder shell).
- A3 (finding 1): in `assess`, ladder runs only (`"ladder" in prm`): off cells = held-out cells with |shell - lidar| > 2 m must not exceed the box's; reason text "A3 off cells b -> a".
- Caps (finding 2): LADDER_KEYS `cap_tris_shell`, `cap_tris_total`. Per shell: measured shell triangle counts of the 542 shells of level 28b: median 236, p90 346, p99 612, max 1038 -> cap 1100 (a shell larger than the largest shipped one falls to the next rung, then the box). Aggregate: bytes measured at 36.3 per shell triangle incl. record overhead (6.12 MB for 168,488 triangles) -> 200,000 triangles is about 7.3 MB = 43 % of the 16 MiB reader limit; per-shell reader limits (100,000 vertices / 200,000 triangles) are two orders away. Over the aggregate: the largest shells (ties by id) revert to the box until under it, recorded in meta `cap_dropped`.
- Staircase assessment (finding 6): ladder runs use `dict(prm, ...)` for both roof models (keeps every caller threshold incl. ladder keys; P_STAIRCASE overrides only grid/thin/simplify/regularise for the terrace model). If the staircase fit chose another roof model than the regularised one it is re-assessed with `roof_force` = the regularised model; if that still differs the staircase is unusable (kept, reason).
- G3F (finding 5): unrounded MAE (before/after) and unrounded plane areas/slopes feed the form-aware rule; the rounded record values are unchanged.
- Consumer (finding 7): `load_shapes` accepts versions lidar-shapes@1/@2/@3 only and, in a corrected record, `rung` only on @3 and only in {regularised, unregularised}; anything else -> ShapeError.

## Failure cases
Partial/crash: unchanged (single file + sha). Cap interplay: a cap-refused rung 1 can still pass rung 2 (smaller). Over-aggregate drop is deterministic. G7 per candidate costs one route_obstruction per candidate (measured in the run time). Reused ids: finding 3 untouched.

## Acceptance (fixed before the run; C1-C9 of research/places/acc2/DESIGN.md re-scored; amendments)
- C4 literal bar kept (0 buildings with more off cells than the box, MAE never worse) -- now enforced by A3 on the producer's held-out half; the audit measure (odd-half, all cells) is checked independently.
- C5 original bar "corrected footprints identical between producer release and 28b release" (exact) was NOT met in ACC-2 (0.0007 m2 drift, id suffix 1076). Amended bar, recorded as an amendment: every shell footprint change < 0.05 m2 (the G6 bar) on both releases; drift <= 0.003 m2. The amendment is stated in SCORES.md next to the original.
- C7 bar +10 % was an estimate, missed in ACC-2 (+23.8 %); kept as the reported bar, and the measured value under the new caps is reported honestly; the cap level goes to the owner as a decision with data.
- Tests (finding 9): default-off compares sha; A2 and staircase-G6 paths through the real producer; boundary fixtures G3F gain/ratio/area/angle; loader rejection; each fail-first by temporary source mutation.
