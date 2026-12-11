# GROUND-13 review record (automated code review protocol)

Subject: uncommitted wedge-wall change in compiler/real/kerb_osm.py (uncovered_pieces, _trim_touching, walls()) and four WedgeOverlap tests in compiler/tests/test_ground9.py, level 28 (region fellspoint_place3_ground13r). Owner decision: option A (drop the wedge wall where an ordinary wall covers its line, otherwise emit once in walk material).

Round 1 (comprehensive, Codex, read-only, 2026-12-11): verdict CHANGES-REQUIRED.

| # | Sev | Finding (all LOCAL-MEASURED unless noted; introduced by the change) | Coordinator disposition |
|---|-----|------|------|
| 1 | P1 | Overlapping same-facing walls on parallel lines 10 mm apart: the 2 mm coverage filter keeps the whole wedge; exact gate reports DOUBLE_OWNERSHIP (gate sees steep faces within 50 mm, the filter only 2 mm). | Accepted as substantiated (measured fixture). Blocks. |
| 2 | P1 | Clipping a directed carriageway edge (x 0-2 m to 1.001-2 m) flips `_left_of` from +1 to -1; the wedge faces away from the carriageway. Surviving piece must inherit the source edge facing. | Accepted. Blocks. |
| 3 | P2 | A short crossing ordinary wall (49,-2)->(51,2) mm passes the collinearity checks and removes 2 mm of wedge. | Accepted. |
| 4 | P2 | A fully uncovered 1 mm wedge survives or vanishes depending on unrelated walls; a 2 mm wedge touching walls at both ends loses its span to the two pull-backs; float-subtraction sensitivity at the 1 mm cutoff. | Accepted. |
| 5 | P2 (DEDUCED) | Clipped edge with a nonlinear height profile: resampled endpoint height can leave the wall top off the straight mesh edge, bypassing the 51 mm check. | Accepted as plausible, unmeasured. |
| 6 | P2 (DEDUCED) | Tests fail on HEAD only because the helper is absent; a regression routing wedges back to kerb_stone or reversing clipped faces still passes. No fixture through walls() + emission + the real gate. | Accepted. |

Also recorded: default-off path inspection found only an unused local allocation (byte comparison still pending, resume-gated); determinism looks sound (sorted intervals, ordered emission); 2,451 surviving features shift serial ids (stable keys support remap; a structured reference to the retired key way/1451448533#kerb makes remap_ids exit); 22 requested tests pass; level 28 builds match under diff -rq. Pre-existing: 52 residual unwalled steps (level 27).

Decision under AGENTS.md and the review protocol: this is the second substantive repair round on related findings (round 1 was the end pull-back to clear 53 DOUBLE_OWNERSHIP pairs), and two P1s block. No further patching. An independent root-cause and design investigation is dispatched (TASK GROUND-14: why a separately clipped wall in a second feature keeps colliding with the exact gate, and whether to emit the wedge in the same feature as the ordinary wall with a per-face material instead). Level 28 is NOT offered for game test until this is resolved. Level 25 remains the shipped ramp-only candidate; level 27 is optional.
