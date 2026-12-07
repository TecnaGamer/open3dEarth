# TERR-3-S1a-3 final (Opus 5.5, 2026-12-07). Not committed. Root-cause rework after R-TERR3d (CHANGES-REQUIRED on 3120e3b)

## Result
- **Suite (LOCAL-MEASURED):** the task command gives 136 tests, OK, 9 expected-fail, 213 s (coordinator run 2026-12-07 ~8:03 AM EST, nice 19). Before this task: 106 tests, OK, 9 expected-fail,
  about 15 s. The 9 expected-fail are the same honest S0 reds.
- **One mechanism:** compiler/real/corridor/kernel.py.
  - Snap once to the 2^-17 m lattice (compiler.coordinates.Q_EXP).
  - Exact integer / Fraction predicates.
  - The surd field Q(sqrt s, sqrt t) with exact signs by repeated squaring.
  - Exact "linear - m|affine| > 0" deciders.
  - An exact baseline view.
- **Shared geometry:** compiler/real/corridor/platform.py is the ONE snapped platform (rows, triangles, face ring, edge
  contributors, fold/overlap checks). envelope.solve/verify and displacement.decide read the same ints.
- **No epsilon** remains in any decision path. plgeom keeps only float evaluation and reporting helpers; its EPS and float
  polygon predicates were removed.
- **Design:** compiler/real/corridor/DESIGN_KERNEL.md covers what is exact, the snapping bound (<= 2^-18 m per coordinate;
  derived <= 1.1e-4 m at slope 10, more than 450x below 50 mm), the incidence contract, the rule changes and what remains.
  DESIGN_VERIFY.md now points to it.

## Red first (3120e3b; harness scratch red_3120e3b.py run in a `git archive 3120e3b` export; LOCAL-MEASURED)
- **d1:** overlapping collinear edges: verify() == [], jump 0.665 m at x = -0.5.
- **d2:** near-end crossing dropped (bad=False, expected True).
- **d3:** 10 km D_g 0.30000000000063665 against the true 0.3000000000005.
- **d5:** 2 cm L-ring at (500000, 6700000): area 0.00195 vs 0.0 when reversed; the canonical rings differ.
- **d7:** contact depth 23.7 m reported while the clearance inside the reach is >= 9.7 m.
- **d8:** deep-notch hull: H = 20.1 under B = 100, accepted.
- **d9:** overlapping failed caps gave owners NC:a and NC:b.
- **d10:** 1 m bend folded (signed areas -3.656) and returned SUPPORTED.
- **d11:** support 0.499999999627471 (inexact).
- **d12:** platform 0.12344897 vs envelope 0.1234.
- **d13:** id conflict registered over 0-10.
- **d14:** half width -0.0005.
- **d15:** '0.0' vs '-0.0'.
- **d16:** width-neutral split changed the TIN (2 vs 4 triangles).
- **d17:** a 60 % run split into SUPPORTED + WIDTH_UNSUPPORTED.
- **d18:** symmetric split labelled OBSERVED; a 0.5 m displacement was SUPPORTED.
- **New test file on 3120e3b:** test_s1a3_kernel.py (29 tests) run there with only kernel.py and platform.py supplied:
  23 red (8 FAIL, 15 ERROR).
  - The 6 that pass there are the kernel-primitive tests (3), the hairpin overlap test (Platform only) and the mutation
    killers m3/m4, which the unmutated old code also satisfies.
- **All green now.**

## Mutation check (LOCAL-MEASURED; in memory; scratch mutants.py)
- **Killed:**
  - M1: constant owner and empty seam_with (R-TERR3d survivor).
  - M2: upper-triangle support mask copied from the lower one (R-TERR3d survivor).
    - It first SURVIVED: an interior void node loses 3 m^2 under either mask.
    - The fixture moved the node to the strip edge (1.5 m^2 exact); the mutant is killed now.
  - M3: osm/Bru bypass in decide (R-TERR3d survivor).
  - M4: cap-only 2 mm tolerance (R-TERR3d survivor). The new fixture sits 1 mm above or below the TRUE octagonal reach
    minimum, 1.5 + 0.67 x 8 cos(pi/8).
  - M5: cover by a collinear neighbour.
  - M6: no footprint-overlap union.
  - M7: contact on the full edge.
  - M8: footprint check disabled.
  - M9: symmetric split OBSERVED.
  - M10: support per run instead of per unit.
  - M11: open-only barrier exemption.
    - It first SURVIVED because the straight-platform fixture sat at ground level.
    - The fixture is now a 0.5 m embankment; the mutant is killed.
  - M12: overlap rejection disabled.
- **Equivalence found and adopted (DEDUCED):** a ray or offset-line piece lying ON a live barrier edge has barrier on one
  side, so it is never an envelope-envelope seam. The closed-region exemption is therefore the rule. My first, stricter
  side-dependent rule was dropped.

## Files
- **New:**
  - kernel.py
  - platform.py
  - DESIGN_KERNEL.md
  - compiler/tests/terr3/test_s1a3_kernel.py
- **Rewritten:** envelope.py (Face records, explicit incidence, exact seams/caps/contacts, footprint-closed components,
  fallback_owner) and displacement.py (exact D_g/support on Platform units; FOOTPRINT_INVALID).
- **Patched:**
  - width.py: lattice widths; derived side < 0 rejected; symmetric split INFERRED; id conflicts per record interval;
    disagreement on the source class.
  - xsec.py: the float platform helpers were removed.
  - plgeom.py: the float predicates and EPS were removed.
- **Untouched:** compiler/ownership_exact.py, validate/policy.py and the default compile output. The pipeline does not
  import the corridor package.

## Tests changed (they encoded superseded contracts; each is marked S1a-3 in place)
- **Explicit incidence:**
  - rect() returns a Face and every edge names it;
  - `platforms=` became `faces=`;
  - lone-edge fixtures became closed platforms, or edges with declared end faces.
  - The free-end test now asserts both the free_end and the declared-end/daylight outcomes.
- **Ridge fixtures:** the field was enlarged so it covers the closed platform's southern reach. Unsupported ground is a
  violation by rule.
- **test_derived_and_rank5 and test_order_nvdb...:** these records now give explicit sides. A total-only record is a
  symmetric split, so its placement is INFERRED; that is tested in test_s1a3_kernel d18.
- **Tolerances for non-dyadic fixture values** (2.3 m, -0.325 m) became delta 2^-17 / 2^-18, which is the stated snapping
  bound. Exact values are asserted wherever the fixture is dyadic (d3, d11, m2, d17).
- **TestRandomClosure** uses random closed platform pairs (random lone segments are free ends) and must close at least one.
- **test_permutation_through_caps** uses closed platforms with 6 segment orders x 2 cap orders. It was 4 lone-edge
  permutations.

## Performance (LOCAL-MEASURED, synthetic; see DESIGN_KERNEL section 11)
1 km synthetic corridor, 200 rows, 10,080 baseline triangles (agent run ~02:06, loaded machine): platform build 0.01 s,
footprint checks 0.35 s, D_g 4.15 s (SUPPORTED, 0.107 m), envelope solve 528 s for 402 segments. The solve escalated all
402 segments and ended as ONE no_closure component, i.e. this gentle synthetic corridor falls back entirely (cause not
diagnosed). A second benchmark run did not finish after 5 h 40 min and was stopped by the coordinator.

## Rule changes needed in DESIGN_TERR3 (named; DESIGN_KERNEL section 9; no criterion weakened)
1. **3.5.3:** mm / 0.1 mm snaps become the 2^-17 m lattice.
2. **3.5.3:** "active iff on the boundary of R" becomes explicit Face/Segment incidence, the vertex rule (one same-face
   neighbour or a declared end face, else free_end) and the boundary_overlap / boundary_crossing rejection. R itself stays
   global (conservative).
3. **3.3:** D_g and support are decided per side per constant-width unit.
   - D_g: stricter.
   - Support: the invariance rule, [E]. It can promote a sub-run that has less than 1/2 support on its own; this is
     flagged for the reviewer and user.
4. **3.3:** a symmetric-split side is INFERRED.
5. **3.5.5:** the cap footprint must be convex unless reach='hull' is declared, and the reach is conv(D) (+) a lattice
   octagon.
6. **New outcome:** FOOTPRINT_INVALID.
7. **Fallback:** components are closed under footprint overlap, with one owner each.

## Open (blocking slice 2 unless noted)
- Per-region membership R and the junction partition. STRUCTURE / JUNCTION / WATER emitters (their faces can already be
  barrier Face records). Run closing.
- An exact evaluator at L0C lattice vertices. evaluate() is float, for reporting and tests.
- **Performance:** about 0.1-0.3 s per segment per round on a 1 m PL field in pure Python Fractions. Regional use needs a
  float filter with a rigorous error bound, plus an exact fallback (ownership_exact FE pattern).
- **Conservative parts:**
  - pair gate hulls;
  - cap vs F_i bounds (relative 2^-40);
  - cover by the chain neighbour's interior/vertex regime only;
  - seams checked against B only, ignoring other contributors.
- Real-data run (none; compiled-data distribution stays blocked).

## Continuation
1. Independent review of this diff, by a different model family (Codex).
2. Then the DESIGN_TERR3 edits listed above, by the coordinator or a design task.
3. Then the float filter for performance, then slice 2.
