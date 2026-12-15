# INSTR-4 final hand-off (2026-12-15): every tile class out of the baked GLB into instruction objects

Design, every number and residual: research/places/instr4/DESIGN_NOTES.md (labels per AGENTS.md; sections 0-5 written
before the code, 6-7 results, coverage and continuation). Nothing committed or published; no download. Own processes
(serve.py x 14, capture helper) stopped; browser tab closed.

## Done (code; additive, opt-in)
- compiler/instr/inventory4.py (new): tile inventory by level/class/material with bytes and derivability probes.
- compiler/instr/geom.py (new): GEOM codec (integer-only, predictive: parallelogram positions at 1 mm, int8 normals as
  residuals of the face normal, uv at 1e-4 as residuals of a barycentric extrapolation; triangles kept in order).
- compiler/instr/geom_l0.py (new): HGRD, the L0 16 m ground grid as a parametric heightfield record.
- compiler/instr/js (new): geom_decode.mjs, geom_l0.mjs, geom_worker.mjs (browser), geom_check.mjs (build identity check).
- compiler/web/geoms.py (new): the build step: per-class switch, one brotli-11 O3I object per tile g/<lvl>_<x>_<y>.o3i.br
  (GMAT + GEOM, HGRD on L0), text rule, identity + GPU budget check on the published bytes.
- compiler/web/build.py: `build_site(..., instr_classes=None)`; object-only nodes (no GLB, no pack); ground_grid split
  into ground_grid_raw + quads (identical output); index `geoms` block + requirement `o3e-geom-o3i@1`; objects in the
  build id. compiler/web/__main__.py: `--instr-classes all|<classes>` (classes: compiler/web/geoms.TOKENS).
- compiler/web/scan.py: scan_geoms; object-only nodes accepted only with an object and 0 GLB bytes; the facade
  requirement check tolerates the geometry requirement.
- compiler/web/static/reader.js: geometry worker pool (facade + geometry workers <= 4 in all), GLB-less tiles, S.geo,
  S.gpu().geo.
- compiler/tests/test_instr4.py (new). Data scripts: <data>/instr4/{site.sh, tests.sh}.
- Not touched: compiler/real, verify, rules registry, export_package, compiler/web/city, test_data2_plan.py, adapter.

## Evidence (LOCAL-MEASURED)
- Fells all classes (build 1232a65527d6716b): 0 GLB tiles; served 13.78 MB vs INSTR-3 20.62 MB (-33 %); geometry
  12.07 MB -> 5.21 MB (facades 1.14 parametric, HGRD 2.4 KB parametric, GEOM 4.06 MB). Identity on 929,250 triangles:
  0.5 mm, 0 normal differences, uv exact; GPU within budget. Flags-off: build ids bbc79b6e81c2217f (INSTR-3) and
  0f8838ac77c1fd03 (WEB-5) unchanged, only reader.js differs.
- Browser (5 views, research/places/instr4/shots/01-15): <= 0.057 % pixels > 24, PSNR 44-56 dB; net bytes -22 to -47 %;
  GPU -5 to -25 %; first frame 72-101 ms (GLB 67-93); view complete +3 to +16 % on street views, +22-66 % on the
  0.15-0.25 s overview views.
- Test run (<data>/instr4/tests.log): test_instr4 24 OK (incl. the real all-classes rebuild, same build id, and the
  kerbs-only switch); test_web1 19, test_web2_edge 13, test_web2_chunks 10, test_web3_jobs 18, test_web3_seed 12 (1 expected
  failure), test_web3_zone 21, test_web4 16, test_web5 17, test_instr1 20, test_instr2 14, test_instr3 20, test_city1 25,
  test_attr4 10: OK; test_rules_coverage 22 passed. check_public_text clean on the new files.
- Data: <data>/instr4/site_all (14 MB), shots_raw (35 MB PNG behind the pixel statistics), inventory/size/browser JSON;
  intermediates (flags-off sites, codec experiments) deleted.

## Coverage (owner gate)
Baked GLB 0 %. Instruction bytes: 22.0 % parametric (facades, L0 grid), 78.0 % compact geometry (GEOM: the generator's
triangles stored predictively: roads_surface 0.96 MB, kerbs 0.85, L1 1.29, roofs 0.54, markings 0.13, waterfront 0.10,
L0 prisms 0.07, water/trees/soil/furniture/pavilions 0.12). Exact list and order: DESIGN_NOTES 7.1.

## Continuation
1. Owner answer to Q1 below. 2. GEOM codec v2 (position-topology context + index code; DESIGN_NOTES 6.2). 3. Parametric
ports in byte order (DESIGN_NOTES 7.1): road look rules -> kerbs -> L1 prisms/heightfield -> roofs -> markings -> rest.
4. One object per tile (merge f/ and g/). 5. chunks.stitch (city) wiring. Rebuild: `sh <data>/instr4/site.sh <out>
--instr-classes all`; tests: `bash <data>/instr4/tests.sh test_instr4 ...`.

## Owner questions
1. Does compact stored geometry inside the instruction objects (GEOM: no GLB, the generator's triangles at 1 mm) count
   toward the hosting gate "instruction files replace 100 % of the baked geometry", or must every class be rules +
   parameters first? (default: GEOM counts for the demo; parametric ports continue in byte order)
2. Keep uv lossless at 1e-4 (identical look) or allow a coarser uv quantum within the 1/2048 budget for a few % more?
   (default: lossless)
