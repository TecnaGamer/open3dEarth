# GEN-1 checkpoint 1 (2026-12-09)

Done: read BENCH-1 report/handoff, DESIGN.md 15-15.8, facade.py plan/layout/fit code, PIER-1 and FELLS-6 handoffs.
Design note written: compiler/adapters/beamng/DESIGN_GEN1.md (opt-in `--facade-scale`; class, profile, bay grid).
Evidence tables (LOCAL-MEASURED): `<data>/build/tmp/gen1/evidence.py` -> `ev_fells.json`, `ev_rot.json` (footprint
area from released up-facing triangles, height, year, use, osm_building, bay_m, floors facts).
Key facts found:
- Benchmark building has an observed floors 2 (FELLS-3 photo reading) that fit_floors refuses (storey > 4.2 m).
- Fells: no use facts; release keeps `osm_building` (mostly "yes"). Rotterdam: use facts (BAG, OPEN) and release
  `facade_storey_mm` on 346 buildings; PRIVATE `bay_m` facts on 110 (held-out reference for bays; old large
  assembly buildings 1897-1900 measure 2.4-3.0 m with 3.1-3.4 m storeys).
Remaining: implement (facade.py, build.py, run.py), tests (fail-first), Rotterdam identity, Fells build
o3e_fellspoint_7 into `<data>/out/gen1`, check, BENCH-1 metrics, held-out hand checks, render, final handoff.
Continuation: implement per DESIGN_GEN1.md sections 3-5.
