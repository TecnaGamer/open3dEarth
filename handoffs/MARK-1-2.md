# MARK-1 checkpoint 2 (2026-12-04)

Mode: coordinator asked (a) light load, then (b) NO test runs / data scripts for ~20 min (timing measurement). Code
written but NOT yet executed.

## Done since checkpoint 1
- Research verifier (sonnet) returned; key facts (PUBLISHED unless marked) recorded in compiler/real/markings/SOURCES.md
  (to write) and conventions.py: NVDB ids 99 Vegoppmerking langsgaende / 519 tverrgaende / 616 Feltstrekning / 953
  Sykkelfelt / 174 Gangfelt; feltkode rule (spec 616 s4.2.4); N302 2015 hearing-draft figures (in-force 2025 edition
  unread); PDOK luchtfoto Actueel_orthoHR 8 cm, licence CC BY 4.0 per snippets only (NOT CC0), capabilities say
  "open data cc-by"; Norge i bilder = Norge digitalt-lisens, WMS refused anonymous; Mapillary images CC BY-SA, derived
  detections not clearly open; CROW paid; RVV page bot-blocked; BGT IMGeo weginrichtingselement plus_type wegmarkering
  exists (optional); WEGGEG wegvak_rijstroken (rijkswegen only, CC0); Lanelet2 BSD-3, SUMO EPL-2.0, CARLA MIT/CC-BY,
  OpenDRIVE 1.8 free download; SkyScapes registration + likely NC.
- Written (untested): compiler/real/markings/{__init__,model,conventions,lanes,generate,drape,product,check,proto}.py

## Key design decisions (DEDUCED)
- Author in TRUE metres (release ENU) not UTM: UTM33 grid scale at Bergen ~1.003 would make 3 m dashes 3.01 m and edges
  ~11 mm off. Edges = ray-cast to the DELIVERED support union (final surface), for both regions.
- Draping splits at every support-triangle edge; each sub-segment lies in ONE triangle; a non-conforming support edge
  (> 1 mm step) breaks the run and is reported (support_steps_mm); checker accepts breaks only at declared steps.
- Product markings.json (o3e.markings v1) carries reference_lines (t = 0 polylines) so the checker re-projects
  independently.

## Exact continuation (when allowed)
1. `cd /home/tecnagamer/Documents/open3dearth && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 19
   /home/tecnagamer/open3dearth-data/envs/py/bin/python -I -B -m compiler.real.markings.proto bergen --release
   /home/tecnagamer/open3dearth-data/out/ref2/bergen/build --out /home/tecnagamer/open3dearth-data/out/mark1/bergen`
2. same with `rotterdam --release /home/tecnagamer/open3dearth-data/out/m3v2/rotterdam/build --out .../out/mark1/rotterdam`
3. compiler/tests/test_mark1.py (written next) -> run with unittest.
4. Docs: DESIGN_MARK1.md, markings/SOURCES.md, research/prompts/MARK-1-*.md, BNE_REUSE append; renders when allowed.
