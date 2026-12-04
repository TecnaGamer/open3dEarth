# MARK-1 checkpoint 3 (2026-12-04 11:08)

Still under the coordinator's "no test runs / no data scripts" window (timing measurement). Only parse-checked.

## Written since checkpoint 2
- compiler/tests/test_mark1.py (lane tables, roles, dash tile invariance, stable IDs, determinism, fail-closed decode,
  invalid fixtures: floating, outside road, reversed run, semantic direction, overlap, discontinuity, dash phase,
  zone, naive vertex-only drape over a crest).
- compiler/real/DESIGN_MARK1.md, compiler/real/markings/SOURCES.md, compiler/real/markings/render.py (PIL top/low views).
- research/prompts/MARK-1-DR{1,2,3}-*.md; research/BNE_REUSE.md appended (MARK-1 section, Edit only).
- proto.py: service ways do not create junction zones; NL maxspeed <= 30 (EHK ETW) -> no longitudinal lines; candidate
  ways prefer > 30 km/h. check.py: end-of-line tangent fix; draped start must equal authored s0 (phase position).

## Exact continuation
1. Tests: `cd /home/tecnagamer/Documents/open3dearth && O3E_TEST_TMP=/home/tecnagamer/open3dearth-data/build/tmp
   OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/tecnagamer/open3dearth-data/envs/py/bin/python -I -B -m
   unittest compiler.tests.test_mark1`
2. Prototypes: see handoffs/MARK-1-2.md steps 1-2 (out/mark1/{bergen,rotterdam}).
3. Renders (only when renders are allowed): `python -I -B -m compiler.real.markings.render --release <build>
   --markings out/mark1/<r>/markings.json --out out/mark1/<r>/render`; copy 4 best <= 400 KB to docs/screens/mark1/.
4. Fill results into DESIGN_MARK1.md acceptance + handoffs/MARK-1-final.md; hand back <= 8 lines.
