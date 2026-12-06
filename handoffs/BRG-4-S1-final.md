# BRG-4-S1 final (Sonnet 5.5, 2026-12-06). Stage S1 ONLY (INV-6 + INV-7). Not committed. No compile, no full suite.
Labels: LM = LOCAL-MEASURED, D = DEDUCED, H = HYPOTHESIS.

## Changed
- compiler/real/refline/integrate.py (only source file): Params gains conform_ownership (True), coincide_m (= ownership_exact.Policy().coincide_mm/1000,
  no new constant), pier_support_rule (True); new TriSet/_stack_state/conform_conflicts; underside_min/_plane_z; replan_pier(f, under, gap, C, exact);
  integrate(): collects cut results, runs conform_conflicts after the level-0 cut and BEFORE the gate (reject, M2-c kept); RULES gains
  CONFORM_INTO_FOREIGN, CONFORM_COLLAPSES_STACK.
- compiler/tests/test_brg4.py (new): 8 INV-6 + 7 INV-7 tests. No gate/policy file touched (ownership_exact.py, validate/policy.py untouched).

## Mechanism
INV-6 (all groups, every cut level-0 feature, conformed vertex = edit): for each triangle incident to a conformed vertex the feature's surface is compared with every
OTHER surface (original scene "before", emitted scene "after", own new group features excluded) over positive-area plan overlap (shared corner/edge = adjacent, not
competing). Conflict iff after the edit it is within T of, or crosses, a foreign surface it was not within T of / did not cross before the edit (pre-existing
coincidence is not caused by conformance and stays the gate's business). Code: CONFORM_COLLAPSES_STACK if the foreign surface is itself a conformed level-0 feature,
else CONFORM_INTO_FOREIGN. Register entry: code, feature, with, vertices, edit_max_mm; stable sort. Whole group rejected (INV-1 spirit), before the exact gate.
INV-7: after the old NaN check (pier_no_refline_underside unchanged), an INFERRED pier in site.piers whose exact top polygon (hull of top vertices) overlaps the
contact region C with area > 1e-9 m2 is withdrawn: report piers.dropped["pier_under_contact"]. Bearing = min underside over the exact footprint (polygon x underside
triangle pieces, vertices) combined with the old 5 samples, so head can only get lower or equal. OBSERVED piers and piers not in site.piers are not touched.

## Fail-first evidence (LM)
Tests written first, run on unmodified integrate.py: 15 tests, 13 red (6 FAIL on missing rejection/withdrawal: INV-6 #1,2,3,7 and INV-7 #1,3; 7 ERROR on the not yet
existing switches conform_ownership / coincide_m / pier_support_rule: INV-6 #4,5,6,8, INV-7 #2,5,7), 2 green by design (INV-7 #4 touch-only edge, #6 invalid
foreign/observed pier: pins). After the change: test_brg4 15/15 OK, test_brg3 26/26 OK, test_ref2 8/8 OK (python -I -B discover, nice 19, 1 thread, ~15 s total).
Note: old comparator in tests = Params(conform_ownership=False) / Params(pier_support_rule=False); every rejected fixture is shown ACCEPTED by it (and the gate stub reached),
and rejected by the new rule with the gate stub never called. The exact ownership gate itself is NOT run on synthetic fixtures (needs a region frame): "the old
code would fail the gate with DOUBLE_OWNERSHIP" is DEDUCED from S0/diag, not re-measured here.

## Byte-identity (Nonnekloppen, single-road groups) - NOT yet measured (H)
Expected unchanged: accepted groups with no conformed vertex near a foreign surface produce no conflict; scene products identical. Known things that WILL differ even
when behaviour is identical: refline code digest (new code) -> manifest/bridges/markings derived digests; rejected-group `rules` lists gain the two new codes.
Real possible product change: INV-7 exact bearing lowers a pier head if the true min underside lies between the 5 samples (correctness fix; would change assets/collision
for that bridge). Baseline hash: NOT computed by S0/me. It exists in effect: out/reg2/ber (REG-2 Bergen release at HEAD 30f848c, 931b0e35f8ae..., per-file sha256 of
assets.glb, collision.o3col, features.arrow, instances.arrow, ledger, materials, ownership, provenance, visual.glb identical to int3 7b87edd8; REG-2-1.md). Need: compile
the S1 tree with the SAME region (bergen_slice1_int3.json) and compare per-file sha256 against out/reg2/ber release with out/reg2/cmp.py. Expect the 9 base files
identical; if assets/collision differ, read report.refline.groups[].piers (replanned head shifts) and conform_conflicts before judging.

## Coordinator compile commands (heavy lock; I did not run them). Copy out/reg2/chain.sh, set O to a new dir (e.g. out/brg4s1) and FROZEN to a
git-archive of the working tree (S1 uncommitted: archive after commit, or rsync the tree), then per region:
  heavy --cmd compile --tag ber_brg4s1 --region $R/bergen_slice1_int3.json --out $O/ber      (Bergen: 11 groups, 1 accepted before)
  heavy --cmd compile --tag rot_brg4s1 --region $R/rotterdam_slice1_int3.json --out $O/rot   (Rotterdam: 2 groups dcd5/Erasmus, 0 accepted before)
  heavy --cmd validate --tag <tag>_validate --release <find_release path>
Measure (python, no code change): (1) per-file sha256 vs out/reg2/{ber,rot} releases (cmp.py); (2) manifest report.refline: groups[] count, rejected[].conflict_codes - look
for CONFORM_INTO_FOREIGN / CONFORM_COLLAPSES_STACK (expected on 374 portal, 386/381 if still separate Sites, 376 vs 804742) and groups[].piers.dropped.pier_under_contact
(expected 379 #3/#7); (3) validator failing subcheck set (was 26 Bergen) both directions. Expect: no new accepted group by S1 alone (declares, does not repair; K_B needs S2).
Wall time of the new check on real data is unmeasured (synthetic: +0.05 s).

## Caveats
- Conformance conflict is group-wide reject; a conflict caused by a coincident-by-construction neighbour that the gate would tolerate (opposite-facing flat coincidence is ALLOWED only
  for steep in the gate) could reject a group the gate accepts today: H, only a real compile shows it (this is why the Bergen/Rotterdam accepted-group count must be compared).
- test_brg3 now 26 tests (design text said 24).
- INV-6 test fixtures: foreign plates are 0.05 mm..50 mm off the edge by construction; T boundary pinned with Params(coincide_m=0.02).
- Not implemented: S2-S4, units(), K_B chain, 804742 lateral-neighbour handling (S0 flagged S2 scope bigger).
