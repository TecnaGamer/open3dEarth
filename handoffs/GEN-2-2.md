# GEN-2 checkpoint 2 (2026-12-09)

- Fells build `<data>/out/gen2` (o3e_fellspoint_9): build/check/zipcheck exit 0; obstruction 0 hits of 6,488
  candidates, 3 wheel lines 0 gaps 0 steps; facade lane clearance pass; 1,168 of 1,168 domestic layouts identical
  to PIER-1. 13 regression modules OK (`<data>/build/tmp/gen2/tests_regress.txt`).
- Held-out scored once (`score_gen2.py fells` -> `score_fells.json`): H1 FAIL (N 2.06, W head 1.20, W wing 1.26),
  H2 FAIL (pitch err N -1.40, W head -1.23, W wing -1.34), H3 pass (3/3, 3/3, 3 vs 2), H4 pass (3 doors, mirror
  err 0.52 m), H5 FAIL (market hall 1.50, pitch err -1.86), H6 pass (back to the old path: 36, err -0.27).
- Stop rule triggered (primary bars fail): no tuning; root-cause reassessment to be written.
- Pending: rot_ident (no-flag identity) and rot_scale (F1, F2); renders; final docs.
