# TERR-3-S1a-2 final (Opus 5.5, 2026-12-06). Not committed. Root-cause redesign after R-TERR3c (CHANGES-REQUIRED on fe325ba)

## Result
- **Suite (LOCAL-MEASURED):** the task command gives 106 tests, OK, 9 expected-fail, 15.5 s at nice 19. Before this task it
  was 71 tests (S1a-1). The 9 expected-fail are the same honest S0 reds (current-path / rule-text assertions).
- **Design:** compiler/real/corridor/DESIGN_VERIFY.md. It covers what is exact, what is conservative and by how much, the
  ownership and fallback rules, the deviations from DESIGN_TERR3, and what is not implemented.
- **Root cause (DEDUCED):** fe325ba checked on sampled or idealised geometry and never defined fallback ownership per face.
  Every check now enumerates candidate extrema over PL surfaces. No sampling, ternary or margin parameter remains, and a test
  enforces that.

## Files
- **New:** compiler/real/corridor/plgeom.py, the exact kernels:
  - PLField with a fixed SW-NE diagonal and NaN = unsupported;
  - PL line profiles and exact arc min/max;
  - closed-form max of linear - m|affine| over a box;
  - clipping, SAT, hull.
- **Rewritten:** envelope.py, displacement.py, width.py.
- **Extended:** xsec.py, with platform_triangles, the delivered TIN that D_g and L0C read, plus platform_polygons and
  end_segments.
- **Tests:** test_s1a2_exact.py is new (37 tests).
- **Converted tests:** test_s1a_envelope.py, test_s1a_xsec_width.py and test_s0_encroach.py (its flipped test). See the next
  section.

## Fail-first (red against fe325ba)
- **The test file was written before the module.** Run inside a `git archive fe325ba` export (plgeom supplied so it imports),
  32/36 tests fail or error. The 4 that pass there are mutation killers and duplicate collapse, which the unmutated old code
  also satisfies.
- **Numeric reproduction on the fe325ba code (LOCAL-MEASURED, harness scratch red_fe325ba.py):**
  - CE1: single 1 m edge jump 0.665 m with no NO_CLOSURE.
  - CE2: facing-away edges reported as a conflict and both declared.
  - CE3: 1 km join missed at 1:10 (margin -1.9e-5, no NO_CLOSURE).
  - CE4: 1 mm cap jump accepted.
  - CE5: L-notch jump 0.40 m; ring reversal changes U by 0.40 m.
  - CE6: no contact reported while H at the midpoint was 1.5.
  - CE7: legacy=True with H 100.33 over B 100.
  - CE8: two singleton components.
  - CE9: 0.09 m segment jump and 0.09 m cap jump.
  - CE10b: V-underside 0.02 m jump, with and without the margin.
  - CE11: 0.2945 SUPPORTED.
  - CE12: outer mitre D_g 0.0, SUPPORTED.
  - CE13: support 0.508, SUPPORTED.
  - CE18: 0.29605 / 0.0155, both SUPPORTED.
  - CE14: order-dependent width.
  - CE15: no register entry.
  - CE16: register entry not station-scoped.
  - CE17: total plus left gave (3, None).
  - The bru record was labelled OBSERVED.
- **All are green now.**
- **Not reproduced as stated:** R-TERR3c's sloped-underside margin case. My dense-sample version was caught by fe325ba, so I
  reproduced the finding with a V-shaped underside instead (CE10b, red).

## Mutation check (LOCAL-MEASURED, in-memory, scratch mutants.py)
- **Survivors from R-TERR3c, now killed:**
  - crossfall ignored in D_g;
  - daylight tolerance 2 mm, and the stricter +2 mm margin;
  - rank-5 exempt;
  - rank-3 bru OBSERVED;
  - strip edge dropped;
  - forced fallback.
- **New mechanisms, killed:** ternary pair margin, offset-line-only seams, cap reach checked only at polygon vertices,
  endpoint-only contacts, overlap test forced true.
- **Caveat:** the rank-5 mutant first SURVIVED because rank 5 hard-coded "DERIVED". I fixed that by reading the single
  EVIDENCE table; the mutant is killed after the fix.
- **Not run as an isolated mutant:** "cap failure does not remove overlapping segments". test_failed_cap_* asserts legacy and
  H == B at a point only that segment would edit (DEDUCED to kill it).

## Tests replaced (they encoded sampled or half-plane-defect behaviour; exact equivalents now)
- Callable B became PLField/ConstField. S0 fixtures are Z-constant along y, so PL equals bilinear there and the values are
  unchanged.
- Cap z_under lambdas became planes.
- Fixtures with an isolated open edge, whose open ends are real seams, became closed rectangles plus platforms:
  - fill/cut cones;
  - daylight escalation;
  - 3.5.8 counterexample (still closes, and checks that A's east and B's west slopes escalated);
  - the far contributor in the NO_CLOSURE test.
- Random permutation sets became closed rectangles (all 24 permutations of the second rectangle, plus 8 shuffles).
- reach_boundary_samples, ds and lipschitz tests became exact arc tests and arc_minmax vs dense check.
- The curved-road continuity test now adds end rows and platforms and must close with verify() == [].
- The register format became station-scoped dicts.

## Rule decisions (DEDUCED; design edits needed, listed in DESIGN_VERIFY "Deviations")
1. **3.3 width exemption:** DESIGN says rank <= 5 lifts the D_g blocker. The resolver exempts OBSERVED only, which is stricter;
   no criterion is weakened.
2. **D_g:** evaluated on the delivered TIN over supported PL triangles, with per-side support >= 0.5.
3. **Daylight:** exact and strict (EPS 1e-9 m, no z_tol), including the half-plane extension rays.
4. **Fallback:** the component rule with owner/seam_with. The fallback area reads B exactly. A failed cap also removes the
   segments that may meet its reach. A platform with a fallback edge stops being a barrier.
5. **Cap:** U is the inf-convolution, the reach is a polygonal K (conv(D) plus an octagon of circumradius d_max), with
   escalation, otherwise NO_CLOSURE.
6. **Wall-run end continuity (3.5.5) is false at convex corners where slopes differ** under the half-plane stand-in. The seam
   check escalates the neighbour, which can over-escalate.

No counterexample needed a weakened criterion. Region membership is the one item that needs a design or L0C decision rather
than a rule fix; see Open.

## Assumptions and open items (blocking for slice 2 integration unless noted)
- **L0C region membership is not implemented.** The stand-in is the outward half-plane plus platform polygons. Cones still
  reach across platforms, which is conservative but can declare high embankments on roads narrower than d_max.
- **Free edge ends need end rows or barrier polygons,** otherwise they are declared. STRUCTURE, JUNCTION and WATER ends need
  their emitters.
- **Run closing (L_run) is not implemented.**
- **Conservative parts:**
  - Offset lines and arcs are checked against B only.
  - Ray coverage counts only vertex neighbours.
  - Cap vs F_i in the endpoint regimes uses a bound (<= 2 m_f d_max).
  - Pair gating uses outer rectangles.
- **Width transitions between runs:** the delivered TIN rows sit at run ends, but the envelope edges come from reference
  vertices only. Mixed-width edges are not reconciled.
- **Inner-bend fold-over of the platform is not detected.**
- **Performance is untested at region scale** (pure Python loops; no benchmark; synthetic data only).
- **WIDTH_UNSUPPORTED adjacency** follows the same rule but has no fixture.
- **Nothing touched outside scope:** compiler/ownership_exact.py, validate/policy.py and default compile output are unchanged.
  The pipeline does not import the corridor package.

## Continuation
1. Independent review of the S1a-2 diff (different model family).
2. Then the design edits listed above.
3. Then the L0C region membership decision.
