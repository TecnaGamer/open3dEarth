# GROUND-15 review record

Round 1 (comprehensive, Codex, read-only, 2026-12-11): CHANGES-REQUIRED, four findings, all LOCAL-MEASURED fixtures, all introduced by the change.
1. P1: a shuffled wall range (ordinary and wedge blocks swapped) stays in bounds with vertical normals, so split_wedge accepts it and paints the ordinary faces (build.py split_wedge; rewrite guard accepts same-length changes). Disposition: accepted; blocks. Level 28 vs 27 comparison showed the real output is correct, but the build must reject it by itself.
2. P2: a degenerate-triangle drop can hide an overrunning original range (pipeline_real.py encode_scene slicing clips). Accepted.
3. P2: partial range metadata (wedge_tri_from without count) silently disables the swap (wedge_ranges returns {}). Accepted.
4. P2: tests check counts, not which triangles get which material, and bypass the build() dispatch (dropping wedge=wr still passes). Accepted.
Deduced OK: valid ranges survive degenerate drops before/inside/after; features without wedge attrs keep identical bytes; row order preserved scene -> GLB -> Release; zero-wedge features omit both attrs.
Note: the reviewer could not establish full release byte identity against HEAD from old baselines; the A/B diff -rq runs (demo35, COMBO-1, Fells release manifest-only) recorded in SCORES.md are the identity evidence.
Disposition: one fix round (GROUND-16), then targeted verification (max two rounds).

Fix round (GROUND-16) and verification round 1 (Codex, read-only): ACCEPT. All four findings fixed (shuffled block rejected via wedge_tri_sig; range validated before the degenerate drop; partial metadata raises; tests assert per-material triangles through build()). 39 requested tests pass; features without wedge attrs byte-identical to HEAD; repeat build identical; edge cases (start, end, whole-feature, all-degenerate wedge) build. Not rerun by the reviewer: the exact-gate result (recorded level 28b run, GROUND-16 SCORES.md). Review budget used: 1 comprehensive + 1 verification. No blocking findings remain.
