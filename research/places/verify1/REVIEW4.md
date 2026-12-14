# VERIFY-10-REVIEW: fourth independent review of the declared-delta verifier as THE terrain.sculpt gate (HEAD 92a551e, VERIFY-9)

Role: independent code reviewer, read-only. The only repo change is this file. Nothing was committed. Date 2026-12-14.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
Scope: a short re-check, not a full re-review. I read REVIEW3 (and its disposition), FIX_NOTES3 and handoffs/VERIFY-9-final.md. I read the code in
compiler/verify/{laws,delta,compare,ceilings,recipe}.py, ops/sculpt.py (SculptProducer), real/pipeline_real.py (`_sculpt_gate`, `_gc_verify_workspace`),
tests/verify_sites.py, verify_sites.json and test_verify_v9.py. I also checked the writers real/scene_osm.py:425-448 and scene.py:1117-1144.
Runs: toy scripts only, `nice -n 19`, one process at a time, 10 to 40 s each. No pytest suite, no real Fells run.
Scripts (outside the repo): /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/r4/
{mut_trace.py, width_tag.py, probe3.py, probe4.py, owner_set.py, own.py}.

## Verdict

terrain.sculpt gate: **ACCEPT-WITH-RESIDUALS**.
- False ACCEPT: none found in the current code. The H1 and H2 allowances are bounded. Details are in (1).
- False REJECT: one new case (M1 below), from the same class as REVIEW3 H1. It fails closed and is rare in Fells.
- The mechanism inventory is generated from code and works for ordinary functions. But it does not end the "mechanism no test notices" class:
  - It cannot see two kinds of detector (H1).
  - About 10 of its waivers are not "known gaps". Each one hides a working safety mechanism that has no test at all (H2).

Rules port (V6): the design may continue. **The port should not start until H1 and H2 are fixed**, as well as the already known L-OWNGEOM-Z ceiling and L-G.
- The reason: V6 adds mechanisms to exactly the sites the inventory waives today as "rule layer, out of scope" (L-DERIVED-OWN, L-OWNGEOM-Z).
- With the current blind spots, the inventory would waive them again.

## HIGH

H1. The inventory is blind to verdicts computed at class level and to classmethods. Its waiver reasons are therefore wrong for at least 33 sites.
LOCAL-MEASURED.
- Where:
  - verify_sites.py:283-291 (`regenerate`): HITS is cleared before each test, so hits recorded in `setUpClass` are lost.
  - test_verify_v9.py:529-536 (`test_each_site_off_is_noticed_by_a_detector`): the classes are set up BEFORE `site_off`, so a verdict cached in `setUpClass`
    never sees the switch.
  - verify_sites.py:198-207 (`_Swap._copy`): for a class it swaps only attributes that have `__code__`. classmethod, staticmethod and property objects do not,
    so they are skipped silently.
- Measured (a), class-level corpus (mut_trace.py). ToyMutations runs the whole mutation corpus in `setUpClass` (test_verify.py:246-249).
  - Tracing each mutant separately shows that **26 waived sites are executed by that corpus**. Many of their waivers say "No unit test builds that malformed input".
  - Switching each one off and rerunning its mutants, **8 single-site deletions turn a NOT_ACCEPT mutant into ACCEPT**:

    | site | mutant now ACCEPT |
    |---|---|
    | compare.py:270 MANIFEST | manifest.compiler_field |
    | compare.py:263 PRODUCT_SET | release.drop_whole_group |
    | release.py:178 MANIFEST_KEYS:0 | release.unknown_manifest_key |
    | release.py:214 UNKNOWN_FILE:0 | release.unknown_file |
    | release.py:421 parse_glb RELEASE_INVALID:20 | glb.extra_mesh |
    | release.py:432 parse_glb RELEASE_INVALID:24 | glb.extra_accessor_view |
    | release.py:384 parse_glb ROUNDTRIP:0 | glb.noncanonical_json, assets.noncanonical_json |

  - These are completeness guards (unknown keys, files and GLB structure; byte round trip), not "malformed-input guards".
  - In a normal pytest run they are protected: ToyMutations.test_every_mutant_judged_as_expected would fail if one were deleted.
  - So today's safety holds. But the inventory reports them as known gaps with a false reason, and it cannot tell such a site from a truly untested one.
- Measured (b), classmethods (probe3.py A):
  - `trace_all` records no hit for `Delta.from_record`.
  - `site_off("delta.py:Delta.from_record:X:DeltaError:0")` is a no-op: DeltaError is still raised.
  - The 7 sites of `Delta.from_record` and `Delta.loads` are waived as "no test builds that malformed Delta". test_verify.py:70-93 builds exactly those Deltas.
- Scenario: a future mechanism that is tested only at class level, or that lives in a classmethod or property, shows as "not executed". It is then waived with a
  plausible reason. Waived sites may stay silent in the switch-off test.
- Minimal fix:
  1. Trace and switch across `setUpClass`: run `setUpClass` inside `trace_all`, attribute its hits to every test of the class, and for a class-level detector
     set the class up again INSIDE `site_off`.
  2. Unwrap classmethod, staticmethod and property in `_copy` (`__func__`, `fget`) and refuse (fail the test) any site whose function could not be swapped.
     Today that is silent.
  3. Assert that every waived site is NOT executed by any test, or else that its waiver is of a tested "fail closed" kind (see H2 fix).

H2. Safety mechanisms with no test are hidden behind wrong waiver reasons. This is the M-C/L8 class, a fourth round, now inside the structure meant to end it.
LOCAL-MEASURED at law/check level (own.py, probe3.py). DEDUCED end to end.
For each site below, deleting it alone lets an out-of-delta change through, and nothing else checks that record:
- **L-DERIVED-OWN is part of the SCULPT Delta** (sculpt.py:441, `Entry({"report": "ownership.json"}, (), "L-DERIVED-OWN", {})`), yet its sites are waived as
  "rule-layer law, out of VERIFY-9 scope". `cross` returns [] (laws.py:717-718), so these branches are the only judge of every covered ownership.json record:
  - laws.py:734 LAW_FIELD:0 (a non-freed field of a stacked record changes): on -> LAW_FIELD, off -> nothing.
  - laws.py:738 LAW_DERIVED:0 (stacked change with no moved owner): off -> nothing.
  - laws.py:752 LAW_DERIVED:2 (separation bound): separation 5 -> 5000 mm with a 3 mm move. On -> LAW_DERIVED, off -> nothing.
  - laws.py:758 LAW_DERIVED:3 ("the triangle count may never change"): 100 -> 999. Off -> nothing.
  - laws.py:763 LAW_DERIVED:4 (stats with no moved owner): same shape (DEDUCED).
- laws.py:430 Law.check LAW_DERIVED:0 (a derived attribute that is not an integer), waived as "verifier defensive":
  - `z_shore_lift_max_mm` 5 -> 5.0e9 (float) on a moved owner: on -> LAW_DERIVED, off -> nothing.
  - The `continue` skips the bound, and D_FEAT_ATTR_BOUND is still marked as run.
- ceilings.py:87 problem:2 (the region cannot be recomputed from the layer), waived as a "gate guard":
  - Off, `check` returns [] and a declared 100 km2 polygon is never compared with the support (probe3.py D).
  - Reachable only if `sculpt_region` raises, so the trigger is narrow, but the deleted check is THE ceiling.
- compare.py:325 LAW_ERROR:0 (and :333, :341): if a law raises, the exception is swallowed with no violation, and the owner is unjudged (DEDUCED).
- Not sure, needs a switch-off test: laws.py:298 d_obs_ids CROSS_PRODUCT:1 (provenance ids differ from the feature's observation list on a covered owner).
  - compare.py:305 OWNER_SET: in my two toys the decoder caught a features-only add or drop first (ORPHAN_RECORD / decoder OWNER_SET). A consistent add or drop
    across all products was not built.
- Sound waivers that I sampled (the reason is true, and deletion stays fail closed or cannot be reached):
  - compare.py DECODER_ERROR, DELTA_INVALID:0/:2 and every TIME_CAP site: each is followed by `return done("REFUSE")`, so deleting the Violation still
    refuses (status is set apart from the list).
  - `_resolve` TimeCap: deleting it only makes the run slower.
  - geom_mm:0 (MAX_PARTS_HARD, lower ceiling 512 applies).
  - validate:8 (unknown law: KeyError crash, fails closed).
  - validate:17/18 (repeated in LZonly.validate_params, which has detectors).
  - validate:10 (extra products are then LAW_FIELD).
  - validate:12/15 and LZonly.check LAW_CLASS:0, LZonly.validate_params:4: each is redundant with the other, and for sculpt the law classes equal the selector
    classes. A deletion of BOTH would pass, and the single-site harness cannot see that.
  - Law.check LAW_FIELD:1 (decoder schema makes it unreachable).
  - LOwnDerived LAW_CLASS:0 and LAW_FIELD:1 (the report selector makes them unreachable).
  - The LOwnGeomZ sites (rules are not registered in any ceiling).
  - recipe/record guards: build_baseline StaleBaseline, record.attach FileExistsError.
  - validate:9 (law not in the producer's ceiling) is a ceiling-binding check with no test of its own. Deleting it lets a buggy producer declare L-OWNGEOM-Z.
    Put it with H2.
- Sample size: 42 waived sites judged across the five reasons.
  - decoder: 21 by run, 5 of them false-ACCEPT on deletion.
  - verifier defensive: 12.
  - static validation: 12.
  - rule layer: 10 (5 are sculpt-path mechanisms).
  - recipe/record/gate: 4.
- Minimal fix:
  - Give each H2 site a switch-off test: a toy record or stub case asserting the code. The own.py and probe3.py cases can be lifted as they are.
  - Re-classify the L-DERIVED-OWN waivers.
  - Make "fail closed" a checked claim, not prose. A waiver kind `fail_closed` is allowed only when the Inventory test shows, with the site off, that the
    verdict on a fixture reaching the site is still not ACCEPT. Otherwise the site needs a detector.
- Structural end of the class (DEDUCED): the inventory covers EMISSIONS. Weakening a predicate (`freed_match`, `_resolve` coverage, `_outside_region`, the
  tolerance formulas, `a.digest() == b.digest()`) is not modelled, by construction. An emission inventory plus checked waivers ends "an emission no test
  notices". For the predicates, keep the named MechanismOff layer, and add a condition-mutation pass: flip each comparison operator in compiler/verify; a
  surviving mutant is a finding.

## MEDIUM

M1. New false REJECT: a stroke across an OSM car road that carries a `width` tag is refused. This is the same class as REVIEW3 H1 (an allowance tested on one
fixture shape). LOCAL-MEASURED (toy, through compile_region, width_tag.py).
- Where:
  - scene_osm.py:441-445: `wk = OBSERVED` if `wev == "OSM_TAG"`, and the feature `kind` = meet(footprint, height, surface, width) = zk when width is OBSERVED.
  - The verifier does not free `kind` (FREED, laws.py:175-190).
- Measured:
  - The toy with `width=7` on way/900 and the same road stroke as Gate.test_h1 is REFUSED `OPS_TERRAIN_NEIGHBOUR_CHANGED` (REJECT, 4 violations):
    features.arrow `kind`, provenance.json `kind` and `obs.0.rest`, visual.glb `extras`.
  - B0 assertions: all four OBSERVED.
  - Control: the untagged road COMMITS. Width stays INFERRED, so the feature kind is already INFERRED in B0.
- Fells: 3 of 130 car-type ways carry `width` (LOCAL-MEASURED, my own highway filter, which approximates the compiler's road_car role).
- Minimal fix: free `kind` in features.arrow, provenance.json (feature kind and the obs.0 kind inside `rest`) and the GLB extras kind, under a RECOMPUTED
  derivation `D_KIND_MEET`: kind == meet(assertion kinds) of the layered record. This is the writer's invariant; scene.py:1352 already raises when it is broken.
  Do not add a bare permission.
  Positive control: a width-tagged road stroke must COMMIT. Negative: `kind` flipped without the assertions must REJECT.
- What ends this class: the positive-control corpus must come from the writer branches, not from one toy. Every `_add` call site in the generic profile whose
  kind or assertions depend on `z_kind` (centreline with and without a width tag, footway, kerb ramp, raised walk, terrain) gets one committed stroke case.
  REVIEW3's corpus items that are still missing: a stroke far from the origin, kerbs on, and a stroke across a tile corner.

M2. A waiver can silently move to a different site. DEDUCED (code reading).
- Where: verify_sites.py:110-112 (id = `<file>:<func>:<kind>:<code>:<ordinal>`) and :296 (`regenerate` keeps every old waiver whose id still exists).
- Scenario:
  - A new `Violation("LAW_FIELD", ...)` is added at the top of `Law.check`. It becomes LAW_FIELD:0, and the old LAW_FIELD:0 ("does not free field",
    the central rule) becomes :1.
  - :1 carries the old waiver ("position array missing"), so the central rule is now waived and may go silent.
- Minimal fix: key waivers by a digest of the site's source text (`ast.unparse` of the emission plus the enclosing function name), and store the line text.
  `regenerate` must drop, not carry, a waiver whose text changed.

M3. Hidden emission forms (DEDUCED):
- Strings appended to lists not named `probs` are not sites:
  - `registry_problems` (laws.py:217-223, the S1 registry check);
  - admission.py:74-112 `problems.append`.
- Modules outside SOURCES:
  - ops/sculpt.py (the producer's own refusals, which are fail closed);
  - verify/cli.py (recheck exit codes);
  - the gate's run condition and wiring in `compile_region` (pipeline_real.py:661-662; only the whole-gate switch in MechanismOffGate covers it).
- Minimal fix:
  - Treat any `<name>.append(<str or f-string>)` in a function whose result is returned to a refusal as a P site.
  - Add `registry_problems` and `check` in admission to the scan.

## LOW

- L1. The positive control Gate.test_h1 (test_verify_v9.py:333-342) asserts only that height is INFERRED. It does not check that footprint and surface flipped,
  so it would still pass if the toy road stopped exercising the class allowance. Assert all three.
- L2. Directional horizontal check (laws.py:525-537): the model is sound. Measured spread: radial direction to within (N-M)/R about 0.7% < DIRECTION_SPREAD 2%
  (DEDUCED). Validated by the 8 km `_normal_move` test and the real flata/flatb ACCEPT (implementer). No far-from-origin compile_region control exists (M1 corpus).
- L3. `max_entries` 8 is still per Delta while `max_parts`/`max_area_m2` are per entry. Several multipolygon entries could total 8 x 4 km2. This does not affect
  safety, because each polygon must lie inside the layer-recomputed support (`ceilings.check` covers). Bound the total, or document it.

## (1) REVIEW3 items re-checked

| item | state | evidence |
|---|---|---|
| H1 centreline LAW_FIELD | FIXED for untagged roads; residual M1 (width-tagged) | Gate.test_h1 commits. `_aspect_violations` (laws.py:372-396): allowed = assertion_aspects ∪ class_aspects[class]; class_aspects is ceiling-bound (laws.py:48-54, delta.py:126) and refused for any other class or aspect (AspectRule tests, detectors noticed when switched off). A changed kind must become INFERRED (L3). Tied kinds must be equal in B1 (recomputed writer rule). Assertion changes still need a moved owner (LAW_NOMOVE). No false ACCEPT path: the allowance relaxes only kind metadata, not geometry. |
| H2 disjoint strokes | FIXED | One multipolygon entry. geom_mm refuses the bad cases I built: zero-area hole, hole == exterior, hole outside, shared edge, duplicate, overlapping parts, bow-tie. It accepts point-touching parts and a hole touching the exterior at a point (valid OGC, honest area) (probe3.py C). Holes only shrink a region. `_outside_region` (intersects_xy) treats hole interiors as outside (Zonly.test_r3). The hard bound is unchanged: every polygon is `covers`-checked against the support recomputed from the layer (ceilings.py:89-97). Seam post runs once over all owners (laws.py:619-646), so it does not depend on the entry count. |
| M1 untyped | FIXED | pipeline_real.py:453-477: producer, verifier and record/cache failures each give OpsError(SCULPT_CODE). Gate tests cover each one. |
| M3 .verify growth | FIXED | `_gc_verify_workspace`: current pair of universes, newest 2 baselines, stage-* purged at start (tests read; 122 MB stable is implementer-measured). |
| L1 law-kind self-mark | FIXED | marks after the check (laws.py:727-766); detectors noticed (probe4). |
| L2 direction | FIXED | see L2 above. |
| L3 direction of kind | FIXED | laws.py:386-389. |
| L4 run condition | JUSTIFIED residual | unchanged; agreed as a residual. |
| L5 re-reads | FIXED (snapshot root, atomic writes); region TOCTOU justified | the "test" for atomicity is a source grep (test_verify_v9.py:464-467): weak but harmless. |
| L6 recheck baseline | JUSTIFIED residual | documented. |
| L7 docstring | FIXED | ceilings.py:9. |

## (2) The inventory

- It is generated: an AST scan of 10 modules (245 sites). A new plain-function or plain-method Violation, refuse, raise or `probs.append` that is not registered
  fails test_every_emission_site_is_registered.
- The switch is real for ordinary functions and methods: it swaps the code object of the production function in place (shared by every importer).
  - I hand-ran 12 detector sites with `site_off` (probe4.py), with only the cheap registered tests (AspectRule, Geom, Units, Zonly, V5, V7):
    _aspect_violations LAW_FIELD:2/:3, _check_params:5, geom_mm:1/:2, _horizontal_ok LAW_XY:1, LZonly.positions LAW_REGION, Law.check LAW_DERIVED:2 (kerb pair),
    LAW_NOMOVE, LOwnDerived LAW_DERIVED:6, ceilings problem:3, d_prov_positions.
  - **12 of 12 noticed** (at least one detector fails with the site off and passes with it on). LOCAL-MEASURED.
- Ways a site can be hidden:
  - class-level verdicts and classmethods (H1, measured);
  - a waiver moving to another site after renumbering (M2);
  - lists not named `probs` and modules outside SOURCES (M3);
  - weakened predicates, which are out of reach by design (H2, structural end).
  - Dynamic Violation codes are scanned as `dyn` and still count. f-string messages do not matter. getattr or alias calls of `refuse` would escape, but none
    exist today (grep).
- Waivers: 42 sampled across all five reasons (see H2). The reason holds for about 25 of them. 8 are wrong but covered by the class-level corpus (H1). About 9
  hide a mechanism with no test, where deletion is a false ACCEPT (H2). The 97 / 32 / 19 / 16 / 9 grouping is therefore not a trustworthy gap list.

## (3) New false ACCEPT or false REJECT since REVIEW3

- False ACCEPT: none found in the current code (DEDUCED from code, plus the probes above).
- False REJECT: M1 (width-tagged car roads). I found nothing else. The DIRECTION_SPREAD tightening passed the real flata/flatb runs (implementer); there is no
  far-from-origin control.

## Same class as earlier rounds?

- "Mechanism no test notices" (REVIEW1 L8, REVIEW2 M-C, REVIEW3 M2): **yes, a fourth round**, now partly hidden by the inventory's waivers (H1, H2).
  The generated inventory is the right structure. What ends the class:
  - trace and switch class-level detectors and classmethods;
  - waivers keyed by content;
  - "fail closed" waivers proven by a switch-off run, not by prose;
  - a condition-mutation pass for predicates.
- "Allowance tested on one fixture shape" (REVIEW3 new class): **yes, a second round** (M1). What ends it:
  - a positive-control corpus enumerated from the writer branches whose kinds or assertions depend on z;
  - a freed field always comes with a recomputed writer invariant (kind = meet(assertions)), never a bare permission.
- "Freed field without a derivation": not repeated. The M1 fix must keep it that way: D_KIND_MEET, recomputed.

## Not done

- No full pytest run, so the Inventory switch-off test was not run as a whole. No real Fells run and no timing.
- OWNER_SET with a consistent add or drop across all products was not built.
- L-DERIVED-OWN and Law.check LAW_DERIVED:0 were shown at law level (stubs), not through compile_region.

## Coordinator disposition (VERIFY-10-REVIEW, independent Opus reviewer; Codex not used)
ACCEPT-WITH-RESIDUALS as the terrain.sculpt gate: no false ACCEPT found, 12 of 12 hand-checked detector sites are noticed by their tests, REVIEW3 H1/H2/M1/M3/L1-L7 fixed. Two classes recur: M1 (allowance tested on one fixture shape: road with a width tag still refused) and H1/H2 (waivers wrong or hiding ~9 untested mechanisms: L-DERIVED-OWN, Law.check, ceilings, LAW_ERROR). Per the standing rule these repeat classes go to the owner. Proposed bounded close-out round (VERIFY-11): recomputed D_KIND_MEET for roads with width tags; give the ~9 hidden mechanisms real switch-off tests; correct the waiver reasons; key waivers by content; no further full reviews on this class afterwards. V6 rules port waits for that round plus L-OWNGEOM-Z and L-G.
