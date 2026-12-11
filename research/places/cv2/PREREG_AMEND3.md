# CV-2 PREREG AMENDMENT 3 (global-shift gate; owner decision 2026-12-10)

Written after the original building-edge gate, AMEND1 (E1 ground gate) and AMEND2 (E2 gate) had all FAILED the
median-of-magnitudes test; all three failures stay on record (REPORT.md, REPORT_ADDENDUM.md). The values of AMEND1 and AMEND2
were known to me when this amendment was written, so it is a post-failure change, and it is WEAKER than the original gate:
it tests only the global (systematic) shift, not the per-block scatter. It was ordered by the owner on a direct question.
- Gate 3: |median shift vector| <= 0.5 m, where the vector is the component-wise median over used blocks of the per-block
  best shift (dx, dy) of AMEND1 (E1, MD ortho, 60 m blocks, >= 10 blocks) or of AMEND2 (E2, PDOK, 100 m blocks, >= 10 blocks).
  The injected-shift fixtures of the same amendment must be recovered (within 0.25 m). Same code, same blocks; no new pixels needed
  to apply it (computed from reg_ground_result.json and reg_e2_result.json).
- Also reported (not gated): p90 and share of blocks within 0.5 m (scatter), blocks at the search boundary.
- The original building-edge vector (0.20 m, 34 components, fixtures not run) is shown for information only; it is not
  eligible, because it is not the ground gate and had no fixtures.
- New input rule for E1 and E2 (owner): per-polygon classification inputs avoid a 1 m margin around polygon edges: image
  pixels and DINOv2 patch tokens are taken only where the distance to the polygon boundary is >= 1.0 m (replaces the 0.3 m and
  0.15 m erosions in PREREG.md). A polygon with no such pixel (under 400 px for E1, under 200 px for E2) is dropped and counted,
  in train and test alike. Everything else in PREREG.md is unchanged.
- Pass -> run that experiment as pre-registered. Fail or inconclusive -> stop and report.
