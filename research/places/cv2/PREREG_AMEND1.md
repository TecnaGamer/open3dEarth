# CV-2 PREREG AMENDMENT 1 (E1 registration gate on ground features)

Written AFTER the first registration gate (building edges, PREREG.md s1) failed: median |offset| 1.81 m against the bar of
0.5 m, 34 components, 13 of 34 at the +-2.0 m search boundary, 12 of 34 within 0.5 m. That failure stays recorded as FAILED
and PREREG.md / REPORT.md are not edited. Reason for the amendment: the E1 objects are ground surfaces, and roof edges in a
three-inch ortho that is not shown to be a true ortho lean by metres, so building edges are the wrong registration
object for them (DEDUCED, not shown). The amendment was authorised by the coordinator. This text is hashed before any pixel
of the new gate is read. The bar is not weakened: median offset <= 0.5 m.

## A1. Ground-edge registration gate (replaces the building-edge gate for E1; E1 bar and everything else in PREREG.md s2 unchanged)
- Lidar ground edges: class-2 returns of `derived/lidar1_2026-12-08/work/crop.npz`, median z per 0.5 m cell (cells with no
  class-2 point are invalid). An edge sample is the midpoint between two 4-neighbour valid cells whose z differ by 0.08 to
  0.40 m (kerb-like steps). Drop samples within 4 m of any cell with a building-rule point (class 1, last return, >= 2 m
  above ground), samples inside the private mask (40 m buffer, applied first), and samples outside the lidar crop or ortho
  mosaic by less than 3 m.
- Units: 60 m x 60 m blocks on the grid anchored at the ortho origin (362310, 4349560). A block is used when it holds
  >= 200 edge samples.
- Per block: shifts +-2.0 m step 0.08 m; score = mean ortho gradient magnitude (luminance, Gaussian sigma 3 px, central
  differences, nearest pixel) at sample + shift; offset = argmax (first in row-major order).
- Gate: >= 10 used blocks AND median over blocks of |offset| <= 0.5 m. Also reported: median vector, p90, the number of
  blocks at the search boundary, the original building-edge numbers.
- Validity fixtures (the gate method must detect deliberate errors): the same computation with the ortho sampled at an
  injected shift of (+1.5, -1.0) m and of (-0.8, +1.2) m must return a median offset vector within 0.25 m of the injected
  shift for each; otherwise the gate method is declared invalid and the result is "gate inconclusive", not a pass.
- Fail -> stop and report. Pass -> E1 proceeds exactly as PREREG.md s2.
