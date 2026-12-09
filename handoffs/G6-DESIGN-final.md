# G6-DESIGN final (designer, Claude Opus, 2026-12-09)

- Wrote `compiler/adapters/beamng/DESIGN_G6.md` (design only) and `research/g6/REVIEW_BRIEF.md`.
- No code, gate value, test or shared document was changed. Nothing was committed.
- Proposal:
  - G6 = (a) AND (b);
  - (a) local containment both ways within w = UNPINCH_M + GRID_M = 4 mm, the same for every size;
  - (b) `sd < max(0.05, 0.5 mm x outline length)`.
- Key evidence (LOCAL-MEASURED):
  - the footprint change is snapping noise that scales with perimeter (corr 0.964 against 0.848 for area;
    max 3.7e-4 m per metre of outline);
  - if accepted, 7 Fells buildings and Rotterdam 02523 become corrected, subject to G7, which has not run on them;
  - Rotterdam 02534 has a real 66 mm uncovered piece: an area-only relative gate would admit it, and (a) refuses it;
  - no currently corrected shell fails (a).
- Caveats:
  - the data were seen before the values were written; the values are derived from existing constants;
  - the pier passes (a) by 0.29 mm against a construction bound;
  - "not weaker for small" holds for outlines up to 100 m, not for every building under 500 m2;
  - LIDAR_USES.md's suggested 1e-5 x area rule would admit none of the 7 buildings (its owner should correct it).
- Measurements: `<data>/build/tmp/g6/` (scripts and JSON). Scratch copies are in the session scratchpad.
- Next: an independent Codex review per the brief, then the plan in DESIGN_G6.md section 8 (fail-first).
