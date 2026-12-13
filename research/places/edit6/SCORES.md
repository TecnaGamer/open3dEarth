# EDIT-6 scores (after review round 3)

All LOCAL-MEASURED unless noted. Scratch (outside the repo, no coordinates): <data>/build/tmp/edit6/.

## Tests
- test_footprint + test_ops + test_ui1: 188 tests (test_footprint 86 including 14 new in round 3, test_ops 73, test_ui1 29), all pass (heavy fixtures on the toy region).
- Round 3 fixtures: distinct sources with one class and key; repeated full identity (unit and planted in a build); a same-key record of another source in BOTH scenes
  (the reviewer's probe, planted); targets exempt by full identity only; relation endpoints by identity (decoy first in order, unplaceable endpoint fails closed);
  class change; pure reorder of far polyline vertices and the same with an admissible local change; mesh: far triangle swap alone and with a local Z change, vertex
  array permuted with remapped indices, two all-local bridging triangles swapped, coincident-vertex index swap, terrain tile; zero-length edge and repeated vertex
  (the reviewer's probe, plus a zero-length edge lying on another polygon's edge); clipped multipolygon plus line collection read like the builder; NaN, infinities and
  oversize values in X, Y, Z (targets and identical input arrays included) and in a source or candidate polygon at plan and build time; no GEOS distance, buffer,
  predicate or STRtree predicate decides anything.

## Gate mutants (68, one-line change to a copy of compiler/, footprint tests run fail-first)
First pass: 61 killed, 7 survived (N48 relation endpoints by bare key: the decoy came second in my fixture; N52 far triangle rows not pinned (only ordinals):
needed two all-local bridging triangles; N56 zero-length edge not skipped: the edge had to lie on another edge; N66 plan-time source domain error not coded; N67 class
change not flagged; N68 order check skipped for terrain; N62 grid index tolerance removed). A test was added for each of the first six and all six were re-run and
killed. N62 SURVIVES and is equivalent to the original by argument (DEDUCED): float rounding is monotone and the grid boundaries are exactly representable, so the
floor of the float quotient is wrong only when the quotient lands exactly on an integer, and every such entry is resolved in rationals with or without the wider
tolerance (an 800k-sample fuzz found no case where the tolerance mattered). The wider tolerance is defence in depth, not a tested behaviour.
Final: 67 killed, 1 survivor (N62, equivalent). N01-N44 comparator, geometry, kernel, policy, schema (re-targeted to the round-3 code where the pattern moved);
N45-N68 identity, duplicates, exact targets, relation endpoints, order, domain, zero-length edges, collections, GEOS decisions, merge wiring. Limit: toy-sized fixtures.

## P0 re-validated with the implemented gate (41 real-window builds, public area only; recounted from the per-case log)
Default policy accepts 36 (free 6, tile edge 4, concave 3, near building 4, near road 3, delete 10, move 6): all R=0. Needing `neighbours: allow`: over building 2
(R=0 and R=1), over road 3 (one R=0, two NEVER certify up to R=4: footway ramps hundreds of metres away, plus a centreline). Totals R=0 38, R=1 1, never 2 (=41).
The earlier "37 at R=0" was a miscount. No C5-order violation in any real build. R_CELLS=2 keeps a margin of one cell. One window, small sample; the gate is the safety.

## Identity (clean git archive of HEAD versus HEAD plus my files)
- Re-run in round 3 after the final code change. Fells region compile (fellspoint_place3_pier1.json): the release directories are byte-identical (diff empty, manifest.json included).
- Rotterdam demo35 BeamNG build: diff -rq of the two output trees is empty.
- Toy no-ops build: byte-identical (test_ops determinism).

## EDIT-7 finding (TERMS_LICENCE_MISMATCH)
Reproduced on the Fells window with one building.set on an HEAD archive: "LicenseRef-USGS-3DEP-Terms AND ODbL-1.0 AND ODbL-1.0 != ...ODbL-1.0"; with the fix the same
apply compiles (exit 0). Root cause is compiler/real/scene.py combine_prov (reported, not changed there); the ops side normalises the licence set.

## Round 4 (index-free comparator)
Tests 194 pass. Mutants R01-R12: R01 R03 R05 R07-R12 killed; R02 killed after one added test; R04 and R06 survive, argued redundant (not proven).
P0 re-run, 41 builds: R=0 38, R=1 1, never 2, relations equal in all 41, no C5. Identity: see handoffs/EDIT-6-final.md.
