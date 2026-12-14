# VERIFY-6-REVIEW: second independent review of compiler/verify at HEAD 5175114 (VERIFY-5)

Role: independent code reviewer, read-only. Nothing under the repo was edited except this file; nothing was committed. Date 2026-12-14.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
Read: AGENTS.md; research/places/verify1/{DESIGN, IMPLEMENTATION_V1V2, IMPLEMENTATION_V3V4, FIX_NOTES1, SCORES, REVIEW1 (with disposition)}.md;
handoffs/VERIFY-5-final.md; compiler/verify/{delta, ceilings, laws, compare, release, recipe, record, cache}.py; compiler/tests/test_verify{,_v3,_v5}.py;
the writers products.py (provenance_doc), observations.py (Observation.body), real/products_real.py (visual_glb), ops/sculpt.py, ops/merge.py.
Evidence: probe scripts under /tmp/v6r (not in the repo). setup.py builds a fresh toy b0 (flags off) and b1 (`fstroke` sculpt) exactly as ToyBase does.
probes_a.py (provenance and assertions, with a FULLY CONSISTENT re-hash: observation id = hash(body), features.arrow ids, manifest observations and
identity.assignment), probes_m2.py, probe_bowtie.py, probe_layer.py, inspect4-6.py (horizontal tolerance), real_sculpt.py (real Fells under the real
producer), testmut.py / testmut2.py (weaken one mechanism, rerun the committed tests). Every mutant is a VALID release (manifest re-hashed). Unless stated
otherwise, verdicts are under the REAL `terrain.sculpt` ceiling with `--layer-ops`. Control: genuine sculpt ACCEPT, 4 covered changes (LOCAL-MEASURED).

## Verdict: ACCEPT-WITH-RESIDUALS (terrain.sculpt gate); NOT READY for rules (L-OWNGEOM-Z)

The geometry guarantee now holds for every probe I could build. These are z only, inside the region, the seams, collision/GLB/features agreement,
tolerance/region/attribute ceilings, the layer and recipe binding, and the baseline free of the experiment. REVIEW1 H1-H3, M1, M3, M4 and L1-L10 are closed in code.
I re-tested the bypass variants (another form of the same input, another product, another owner, another law). Two classes are still open:
(1) A field a law frees is still not bound to the record it derives from. The geometry observation's `positions_q` digest and the assertion kinds are freed, and any value is accepted.
This is the REVIEW1 H1/M2 class, second round.
(2) Tests that cannot fail for the mechanism they name. The M2 and H1 tests stay green with that mechanism switched off.
This is the REVIEW1 L8 class, second round.
There is also one new false-REJECT class. The constant 500 um horizontal tolerance is the wrong model: a z-only move along the vertical shifts x,y by about dz * r / R.
None of these lets a geometry change escape. M-A is a released-metadata lie. M-B fails safe. M-C is test debt.
So the tool can gate terrain.sculpt now, if M-A and M-C are fixed in the V5 port round. Rules cannot use it yet (see the residual table).

## Re-check of REVIEW1 findings

| REVIEW1 | State | Evidence |
|---|---|---|
| H1 provenance laundering | CLOSED for licence, attribution, source, terms, processing, role, external key and non-declared attrs (`obs.<i>.rest`, `attr:*`). The variant the committed tests do not cover is a CONSISTENT re-hash. It is REJECTED: A1 `LAW_FIELD obs.0.rest`, A1b `LAW_FIELD obs.0.attr:material` (LOCAL-MEASURED). | Two gaps remain, see M-A and L-A |
| H2 parameter ceilings | CLOSED. `tol_um` <= 500 for every law (laws.py:44), attrs come from the registry with the registered kind (laws.py:54-58), the L-ZONLY region lies inside the selector (laws.py:358-363), and every selector and region polygon lies inside the region recomputed from the layer (ceilings.py:78-86). Substituting a wider `--layer-ops` file is REFUSED DELTA_INVALID (probe_layer.py, LOCAL-MEASURED). The real Fells flata sculpt under the REAL producer: ACCEPT, sculpt_region on real data works (real_sculpt.py, LOCAL-MEASURED). | The bow-tie bypasses the static area cap only (L-B). The tolerance model is wrong (M-B) |
| H3 binding | CLOSED. All 7 H3 tests fail when `binding_violations` is disabled (testmut2.py, LOCAL-MEASURED). | `baseline_ops` is checked against the recipe only when layer bytes are given (L-F) |
| M1 order | CLOSED for every list that has a strict writer key; lists with no writer rule are order-digested. | Tied keys (L-C) |
| M2 cross product | Mechanism CLOSED for collision and GLB positions. A features-only z move INSIDE the region gives REJECT CROSS_PRODUCT, and ACCEPT once `consistency` is disabled (probes_m2.py, LOCAL-MEASURED). | The committed M2 tests do not exercise it (M-C). Provenance positions are not bound (M-A) |
| M3 L-OWNGEOM-Z | Law tightened and unit-tested; removed from the `rules` ceiling. | Residual for rules (see the residual table) |
| M4 types | CLOSED (`type() is int`, duplicate names refused, canonical-digest comparisons). | - |
| L1, L2, L3, L4, L5, L7, L10 | CLOSED (read and tested). | - |
| L6 time cap | PARTIAL. compare.py:158-164 `_load` calls `cache.load` WITHOUT the deadline. A single product decode, `_resolve`, and the post/cross loops are not interruptible (DEDUCED). | L-D |
| L8 vacuous tests | The named test was replaced, but the class came back (M-C). | M-C |
| L9 | Documented. | - |

## MEDIUM

M-A. The geometry observation's `positions_q` digest (and every supporting observation's free fields) is freed with no binding to the released geometry. LOCAL-MEASURED false ACCEPT.
SAME CLASS as REVIEW1 H1/M2.
- Where: laws.py:151 and laws.py:167 free `obs.<i>.positions_q`, `obs.<i>.assertions` and `obs.<i>.attr:<declared>` for EVERY index i. laws.py:215-224 (`consistency`)
  checks only `observation_id == hash(body)` and the declared attrs of obs[0]. The writer makes `body.positions_q = canon.array_digest(positions_q)`
  (observations.py:193), and products.py:156-157 says this exists "so the geometry observation can be checked against features.json". In the toy it is equal
  in both builds (inspect1.py, LOCAL-MEASURED).
- Scenario: in the layered toy build, set obs[0].body.positions_q to the BASELINE digest (A2: the provenance claims the unsculpted geometry), or to an arbitrary
  `sha256:abab...` (A2b). Re-hash the id and propagate it to features.arrow, manifest.observations and identity.assignment. Both mutants: **ACCEPT**, 4 covered.
  For supporting observations (i >= 1) a sculpt never changes the body, yet their positions, assertions and declared attrs are freed with no bound (DEDUCED; the toy has none).
- Minimal fix: in `consistency`, require `obs[0].body.positions_q == canon.array_digest(features.positions_q)` (triangles and n_* are already in `rest`).
  Free the `obs.<i>.*` fields only for i == 0 (role "geometry"). Add A2/A2b as tests with a consistent re-hash.
- Structural change that ends the class: freeing a field must not mean "skip the comparison". It should mean "recompute from the one source and compare".
  Each law registers, for every field pattern it frees, a derivation (features.arrow record -> expected value in that artefact). A registry test enumerates
  the freed patterns and fails if any has no derivation. Assertion kinds (L-A) and supporting observations would then be refused by construction, not by review.

M-B. The horizontal tolerance is a constant (500 um, delta.py:61; laws.py:306-319). A legitimate z-only move shifts x,y in the release frame by about
dz * r / R (r = distance from the frame origin), so legitimate sculpts get a false LAW_XY REJECT. LOCAL-MEASURED model, end-to-end DEDUCED. NEW class (R8 is wrong in kind, not just unmeasured).
- Evidence: the genuine toy sculpt (dz 1.0 m, about 100 m from the origin) shows at most 21.9 um horizontal (inspect3.py). Moving a point along the ellipsoid normal
  (pyproj, the release frame, 2^-17 m quanta) gives 21 um for the same case, so the model matches. Per-axis maximum, the quantity LAW_XY tests (inspect6.py, LOCAL-MEASURED):

  | r from origin | dz 1 m | dz 5 m | dz 20 m |
  |---|---|---|---|
  | 1 km | 115 um | 554 um | 2222 um |
  | 2 km | 222 um | 1112 um | 4444 um |
  | 4 km | 442 um | 2222 um | 8891 um |

  The frame allows `max_extent_mm` 8.192 km, and ops allow |dz| up to 50 m (sculpt.MAX_DZ_MM). A 5 m stroke 1 km from the origin is rejected. GLB float32
  rounding adds up to half an ulp per endpoint (about 120 um at 4 km, DEDUCED).
- Minimal fix: make the allowed horizontal displacement a function of the vertex: tol = 2 quanta + |dz| * hypot(e, n) / 6.35e6 * (1 + 1e-3), plus
  float32 ulp for GLB. Better: check that B1 equals the B0 vertex moved along its own ellipsoid normal, within quantum tolerance, through the frame and converter
  the release records. Either way R8 disappears, because nothing is "chosen". Add a far-from-origin positive control.

M-C. Tests that cannot fail for the mechanism they name. LOCAL-MEASURED (testmut.py, testmut2.py, probes_m2.py). SAME CLASS as REVIEW1 L8.
- test_verify_v5.py:376-413 (all three M2 tests) stay green with `laws.consistency` replaced by `return []`. They move vertex 1300 of the terrain tile (features), or
  the first collision corner / first mid-y GLB row. These are not among the 177 vertices the sculpt moved, so LAW_REGION rejects them. The same 4 mm move on a
  moved vertex inside the region is REJECT CROSS_PRODUCT live, and ACCEPT with consistency disabled. FIX_NOTES1 also does not list the M2 negatives as fail-first.
- test_verify_v5.py:121-161 (the five H1 tests) stay green when (a) every `obs.*` field is freed, or (b) the id==hash check is removed, or (c) the declared-attr
  equality check is removed. Their mutants never re-hash the id, so the id/features.arrow check (MANIFEST_DERIVED) or the other mechanism catches them. Under (a),
  A1 (licence laundering with a consistent id) is **ACCEPT** while the suite stays green (probe_a1patch.py).
- The layer-bytes digest check (ceilings.py:64-65) has no test of its own: disabling it fails exactly the tests that disabling the whole region check fails.
- The real-data test test_verify.py:328 (real_run.py:35) runs with the `test` producer, so `ceilings.sculpt_region` / closure / layer binding are never run on real data in
  CI. I ran it under `terrain.sculpt`: ACCEPT, so the gap is coverage, not behaviour.
- Minimal fix: every negative test asserts the specific code (CROSS_PRODUCT, LAW_FIELD on `obs.0.rest`, DELTA_INVALID with the layer-digest message). Mutants are
  placed on vertices the sculpt moved, and provenance mutants use a consistent re-hash (probes_a.rehash). Add a `--layer-ops` substitution test, and run the real Fells test under `terrain.sculpt`.
- Structural change: commit a mechanism-mutation check like testmut.py. Each named check gets a switch-off patch, and at least one test must fail per patch.
  This is the only thing that ends the class: review cannot see which mechanism caught a mutant.

## LOW

L-A. Assertion kinds are freed for EVERY aspect, and features.arrow assertions are never compared with the geometry observation's. LOCAL-MEASURED ACCEPT.
laws.py:159, laws.py:270-274 (only names are checked); laws.py:151. The genuine sculpt changes only `height` (OBSERVED -> INFERRED; inspect2.py). A3 (footprint
INFERRED->OBSERVED, surface OBSERVED->INFERRED in observation and feature): ACCEPT. A3c (features.arrow assertions differ from the observation's): ACCEPT.
DESIGN 3.2 permits "assertion kinds of a ground feature that owns a moved vertex", so this is design-wide, not a code bug. Fix: the producer declares the
aspect names (sculpt: `height`); consistency requires feature assertions == obs[0] assertions. M-A class.

L-B. The static area ceiling uses the shoelace formula on unvalidated rings (delta.py:47-53, 251; laws.py:356). A self-intersecting 50 km bow-tie has area 0 m2,
and a Delta with it constructs under both `test` and `terrain.sculpt` (probe_bowtie.py, LOCAL-MEASURED). For terrain.sculpt the layer-region check still bounds
it; only the `test` producer (env-guarded) is unbounded. Fix: `shapely.is_valid` and simple rings required, area from shapely.

L-C. Ties in a writer sort key are not ordered (release.py:706-709 checks `keys == sorted(keys)`, and such a list gets no `#order` record). ownership `stacked` is keyed
by (min, max) of the pair, so (a, b) and (b, a) records tie and can be swapped invisibly (DEDUCED; benign set semantics). Fix: require strictly increasing keys,
or fall back to the `#order` digest when keys tie.

L-D. Time cap (rest of L6): the cache path ignores the deadline (compare.py:162-163), and a single product decode, `_resolve` and the per-owner `cross`/`post` loops are
not interruptible (DEDUCED). Fix: pass the deadline to `cache.load`, and check it inside `post`/`cross`.

L-E. The layer region over-approximates the compile. ceilings.py:42 takes every `terrain.sculpt` line, including ops merge skips (`self.skipped`, merge.py:360), and does not
look at the switch. The region is bound to the manifest's CLAIM of its ops input (digest only; the input's size, provenance and sidecar are free). Under DESIGN 10
(honest compiler) this widens the region only where a stroke was written (DEDUCED). Optional hardening, not required by DESIGN 12.1: a |dz| ceiling recomputed from the layer
(sum of |dz_mm| x passes over strokes covering the vertex), which would also narrow R6.

L-F. `Delta.baseline_ops` is checked against the recipe only when layer bytes are given (compare.py:119-125). For `rules` and `none` (no LAYER_PRODUCERS entry) a
baseline that holds part of the experiment is bound only to whatever Delta.baseline_ops says (DEDUCED). Not reachable for sculpt. Close it before V6 by requiring
layer bytes for every non-empty Delta.

L-G (rules only). With paint on, the writer gives walls and roof primitives the SAME POSITION/NORMAL accessor (products_real.py:183). parse_glb refuses any
accessor used twice (release.py:420-424), so a paint-enabled release with painted buildings is REFUSED (DEDUCED from code, not run). This fails closed, but it blocks
rules on painted regions.

## Residuals R1-R8 against the two gates

| Residual | terrain.sculpt (ground z-only, L-ZONLY) | rules (L-OWNGEOM-Z) |
|---|---|---|
| R1 unfinished mutants | Not blocking (kerb and seam-drift mutants are not the binding gap; seams are bit-exact). | BLOCKING: the law is not registered for `rules`. The declared `base` needs only the lowest vertex, so a producer could declare base = [lowest] and free the other foot vertices. It needs the producer-recomputed base ceiling planned for V6. |
| R2 pier1 sampled | Not blocking. | Not blocking. |
| R3 speed | Not blocking (real flata verify of preloaded releases 0.2 s; cold numbers in SCORES). | Not blocking. |
| R4 pickle cache | Not blocking (opt-in, trusted path per DESIGN 10). | Same. |
| R5 cross product | Not blocking for geometry. Crease shading (NORMAL) exists only in adaptive mode (terrain_adaptive.py:308-319), and sculpt requires `terrain_mode grid` (merge.py:369), so the crease and NORMAL cases cannot occur under sculpt. Painted ground stays one primitive. Uncovered owners are bit-equal; B0 self-consistency is DESIGN R2. Provenance positions ARE open: fix M-A. | BLOCKING together with L-G (painted buildings), and the GLB/NORMAL of buildings is unverified. |
| R6 consistent fabrication in the cap | Accepted (DESIGN 12.1); L-E shows how to narrow it. | Same. |
| R7 provenance reorder | Conservative (false REJECT only). | Same. |
| R8 500 um ceiling | Wrong model (M-B): false REJECT for dz >= ~5 m at 1 km from the frame origin. Small Fells sculpts pass (flata ACCEPT). Fix before large or far sculpts. | Same issue for tall upper-vertex moves far from the origin. |

Net: terrain.sculpt can use the verifier as its gate (ACCEPT-WITH-RESIDUALS). M-A (a few lines in `consistency`) and M-C (tests) should land in the V5 port round. M-B
is a fail-safe residual that limits large or far sculpts. Rules cannot use it yet (R1, R5/L-G, L-F), as the VERIFY-5 notes themselves say.

## Whether these findings repeat REVIEW1 classes (AGENTS.md second-round rule)
- M-A and L-A: SAME class as REVIEW1 H1/M2 (a freed field with no binding). This is the second round, so the per-field patching should stop. The structural change is
  in M-A: free means "recompute from features.arrow and compare", with a registry test that refuses a freed field pattern that has no derivation.
- M-C: SAME class as REVIEW1 L8 (tests that cannot fail). The structural change is a committed mechanism-mutation check (one switch-off patch per named check,
  at least one test must fail).
- M-B, L-B, L-C, L-D, L-E, L-F, L-G: new or minor, local fixes.

## Test run (reviewer, nice, TMPDIR=/tmp, load average about 10 from other work)
`python -m pytest -p no:cacheprovider compiler/tests/test_verify.py compiler/tests/test_verify_v3.py compiler/tests/test_verify_v5.py`: 104 passed, 76 subtests
passed in 95.8 s (LOCAL-MEASURED). The suite is green. Probes A2, A2b, A3 and A3c are ACCEPTED, and the mechanism switch-offs in testmut.py leave every M2/H1 test green.

## Coordinator disposition (VERIFY-6-REVIEW, independent Opus reviewer; Codex not used, see REVIEW1)
ACCEPT-WITH-RESIDUALS for the terrain.sculpt gate; NOT READY for rules. Second round shows the same classes as REVIEW1 (a freed field not re-derived; tests that stay green with the mechanism off), so the reviewer's structural change is adopted instead of more patching: (S1) a freed-field registry: any field a law frees must name a derivation recomputed from features.arrow and compared, and a registry test refuses a freed field without one; (S2) a committed 'mechanism-off' test that switches off each verifier mechanism one at a time and requires at least one test to fail. Fix M-A, M-B (tolerance as function of dz and distance), M-C, L-B, L-C, L-E, L-F in the sculpt port round (VERIFY-7). Rules port (V6) waits: R1/L-OWNGEOM-Z ceiling computed from the producer, L-G painted buildings, L-F. If REVIEW3 finds the same class again after S1/S2, stop and ask the owner.
