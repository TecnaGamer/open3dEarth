# TERR-3b checkpoint 1 (Opus 5.5, design agent, 2026-12-06)
Done (read): directive 2026-12-06 TERR-3, TERR-3a final + docs/SLOPE_ANALYSIS_BERGEN.md, BRG-4-S2b final, REG-3 final,
DESIGN_REF1/REF2/BRG3/BRG4 (+S2/S2b), DETAIL1; code: refline/core.py (Road z(s,t), stations, grid, strip),
refline/integrate.py (Conformer: boundary-vertex-only conform = cluster B root), scene_no.build_roads/_road
(lanes(n)x3250 buffer, dtm_field drape), terrain.build_field (NL box-smoothed grading inside road footprints),
kerbs.py header (G_C/G_R TINs), validate/policy.py (DRIVABLE, drivable_grade_max 0.15, grade_break_max 0.05,
road_verge class exists), ownership_exact.py header (T 50 mm, theta_F 60 deg, alpha 1.79 deg), fidelity road_vs_source
(Bergen: centreline cover 0.95; NL: BGT class IoU 0.98).
Key design facts so far (DEDUCED): (1) narrowing only INFERRED-default widths keeps road_vs_source safe in both
regions; (2) the non-drivable side-slope class must come with an additive carriageway-coverage check so the slope
population cannot be gamed; (3) the corridor transition band (edge -> daylight line) is the missing second mechanism
for BRG-4 cluster B; (4) only vegnett/bru/tunnellop are in raw/nvdb/bergen_slice1 (no Vegbredde object): width source gap.
Remaining: optional cheap DTM cross-section probe at Forskjonnelsen/Fjellveien (scratch out/terr3b), write
compiler/real/DESIGN_TERR3.md, handoffs/TERR-3b-final.md, hand back.
Continuation: if interrupted, write the design from the facts above; probe is optional evidence (label HYPOTHESIS if skipped).
