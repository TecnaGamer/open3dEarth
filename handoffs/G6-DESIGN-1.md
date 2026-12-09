# G6-DESIGN checkpoint 1 (designer, Claude Opus, 2026-12-09)

## Done
- Read AGENTS.md, USER_DIRECTIVE_2026-12-09_decisions item 3, DECISIONS AA item 2, DESIGN_LIDAR1.md, LIDAR-1-final,
  FELLS-6-final, DEMO-14-1/final, DEMO-14b-final, LIDAR_USES.md, ownership_exact.py, validate/policy.py (read-only).
- G6 lives in `compiler/adapters/beamng/lidar_shapes.py` `assess` (`P["G6_max_m2"]` 0.05), NOT in ownership_exact.py
  or policy.py.
- Read-only measurements (scratch scripts outside the repo, `python -I`, nice, under the heavy lock):
  - Fells LIDAR-1 file, 1,143 scored: footprint change scales with perimeter (corr 0.964) more than area (0.848);
    sd/perimeter median 2.0e-4 m, max 3.7e-4 m; almost all of it is pre-fit footprint cleaning (1 mm snap in the
    rotated frame, sliver drop, unpinch): fit contribution median 0.0008 m2, max 0.0047 m2.
  - 9 G6 failures, 7 G6-only; all perimeter >= 142 m.
  - Hausdorff of boundaries is not usable: the refused pier shell has interior hairline plan cracks (0.1 mm wide,
    up to 10 m from the outline).

## Running / remaining
- Refit of the 9 refused buildings + thickness (max inscribed circle) of every symmetric-difference piece.
- Same on Rotterdam DEMO-14b file (second data set).
- Write compiler/adapters/beamng/DESIGN_G6.md and research/g6/REVIEW_BRIEF.md; run tools/check_public_text.py.
