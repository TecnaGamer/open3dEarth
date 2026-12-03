# ADR-reassessment: root-cause reassessment after two repair rounds (TASK M0-RCA, 2026-12-03)

Status: PROPOSED design note. **Steps (1) and (2) IMPLEMENTED by TASK M0-S1 (2026-12-03, not committed; see
handoffs/M0-S1-2.md).** Implementation deviations from the text of sections 2 and 3, all DEDUCED and recorded here:
(i) generation = max generation claimed by any commit object + 1 (not parent + 1), so an explicit recovery never
reuses an abandoned generation number; FORK_DETECTED = two verified commits with one generation. (ii) The ledger and
manifest CAS copies are written after the release directory is published, so a crash before publication leaves no
evidence and the restart equals a clean run. (iii) Default `recover` is a ref write to the newest verifiable commit;
the next compile's RESERVE raises allocation to the HWM. Explicit `--release`/`--commit` appends RECOVER and
publishes a new generation (same products, new ledger). (iv) A warm compile that would commit exactly the current
release + ledger writes nothing. (v) HWM claims are counted even when unverified (a claim can only burn serials).
(vi) ENU contract: tolerance 1e-9 per basis component, supported origins |h| <= 15 km and >= 100 km from the polar
axis (polar frames fail closed). (vii) NOT done in step 2: the adapter decoder precision contract for float32
relative raster heights (lives in compiler/real/, owned by M1-b at the time); verify checks the commit + manifest
binding but does not replay the ledger (the ledger bytes are bound through the manifest digest).
**Steps (3)-(7) IMPLEMENTED by TASK M0-S2 (2026-12-03, not committed; see handoffs/M0-S2-2.md).** Deviations and
decisions, DEDUCED unless marked: (viii) exact arithmetic = float64 filter with a rigorous running error bound (class
FE) and re-evaluation of every uncertified row with Python integers from the same expression code (not Shewchuk's
expansion arithmetic); the mutation test disables the fallback and must change a verdict. (ix) S x S / S x F pairs are
compared along the x or y axis dominant in the facing-corrected normal sum (symmetric in the pair), with T measured
along that axis. (x) Undeclared stacks must have ONE exact sign per owner pair (all pieces), not per connected piece;
mixed order is INCONSISTENT_STACK_ORDER. (xi) Relation clearance is checked exactly on every piece (sign of dz - C at
each piece vertex); report separations are float approximations labelled `_approx` and never decide. (xii) Evidence:
assertion vectors {footprint, height, surface} / {order, clearance}; graded (road-smoothed) DTM nodes and shore-raised
vertices downgrade the height assertion like void fill; Bergen `tile-minus-level0` is INFERS (remainder footprint after
inferred road buffers). (xiii) Construction rules found by the experiment gate, all in compiler/real/ (no validator
tolerance): one snap-rounded (1 mm) noded arrangement per level incl. the field grid and tunnel floor layer
(meshing.conform_partition); outward wall orientation; wall columns split at every neighbour's levels; flat tops on a
2T lattice and > T above their ring ground (`step-lattice`, INFERS); ground vertices shared with sea/river water raised
to wl + T + 1 mm (`shore rule`), ponds set below their ring ground - T; deck_ceiling exact over emitted deck meshes.
Root cause of the last three (DEDUCED, LOCAL-MEASURED on both regions): V-up differs from the construction vertical
by up to ~2e-4 rad (M rounding + Earth curvature), so any shared edge whose step fades from 0 to > 0, or stays in
(0, T], projects to a um-wide positive-area wedge with |dz| <= T, which the exact gate correctly rejects.
Defaults chosen here (REVERSIBLE, recorded in ownership_exact.Policy and every report): T = 50 mm; theta_F = 60 deg
(cos^2 = 1/4); alpha = asin(1/32) ~ 1.79 deg (sin^2 = 1/1024); back-to-back opposite-facing contact ALLOWED (counted;
Policy(back_to_back="ERROR") available). Coverage obligations deferred: every report has `coverage: NOT_CHECKED`.
**M1-fix (2026-12-03, reviews/M1-review.md; not committed; see handoffs/M1-fix-2.md).** Root-cause check (DEDUCED):
the reviewer confirmed the exact predicates judge the shipped integers; the findings are one non-conservative
broad-phase filter (R01), report-only extrema (R08), domain checks (R09), and missing source-fidelity / derivation
checks outside the gate (R02-R07). Repairs, each with ONE mechanism: (xiv) mixed-phase exclusion is an exact integer
predicate (cos^2 tilt > cos^2(theta_F - alpha), angle between normal lines is a metric) instead of a float tilt;
brute mode includes every triangle (all-pairs reference). (xv) Report extrema are FE quotients with a bound, recomputed
from exact rationals when the bound exceeds ~30 um; never decide. (xvi) Domain: |p|, |o| < 2^62 before int64
subtraction; T and clearances in [0, 1e6] mm (INVALID_CROSSING); ratio denominators <= 2^24. (xvii) Partition
membership = lowest rank covering > 1/2 of a face's area (raw source), not a representative point; then a fail-closed
owner-preservation check against the precedence-resolved source with a declared bound OWNER_EPS_MM = 2 mm (coverage;
face within buffer(owner, eps); no face inside erode(higher-precedence, eps)), main level and tunnel layer. A first
attempt (snapped-polygon point membership) failed this check on Bergen (3 wedge faces up to 2.4 mm outside their
owner): kept as evidence that the check is live on real data. (xviii) Ownership cache key = implementation identity
(VALIDATOR_VERSION + module sha256 + numpy/shapely/GEOS) + effective claim rule; scene key += native library identities
(GEOS, PROJ, GDAL). (xix) Elevation edits recorded per feature (z_source_mm, z_edits, z_displacement_mm,
z_shore_lift_max_mm, pond_below_*_ring_mm, report.displacement); declared bound: lattice rounding <= T; ground lift,
caps and clamps are named rules (unbounded, height INFERRED); level0_upper includes emitted shore heights. (xx) Bore
runs with any uncovered floor vertex are rejected whole and reported (no partial cull). (xxi) Assertion vectors must
name every assertion (legacy empty vector normalized); footprint OBSERVED only if emitted == source within 2 mm both
ways; NVDB pair order INFERRED; BGT order against the derived remainder INFERRED.
Original status: no code changed. Inputs: reviews/M0-review.md, reviews/M0-review-2.md, DESIGN_M0.md,
ADR-identity.md, real/DESIGN_M1.md, handoffs/M0-fix-3.md, ownership.py, real/ownership_scaled.py, real/pipeline_real.py,
real/scene.py, workspace.py, build.py, identity.py, coordinates.py. Labels: DEDUCED unless marked ESTIMATE or PUBLISHED.
Decisions marked OPEN need the coordinator or the user.

## 0. Common root cause
Both clusters make the same mistake: **the gate checks a proxy for the published thing, not the published thing.**
Ownership checks filtered meshes, sampled points and area-significant subsets. Evidence checks thresholded fractions
and cached sidecars. The identity gate trusts a pointer, a marker and a "releases exist" heuristic. Each repair round
closed one gap between the proxy and the real thing, and the reviewer found the next one. DEDUCED: this cannot
converge while the proxies remain, because each proxy is defined by a threshold or a side channel, so any adversary
(or real data) can build input just past it. The fix is to remove the proxies.

## 1a. Ownership gate (R03; review-2 B, C, D)
**Root invariant, never stated precisely.** For the exact, final, shipped integer geometry of two claims with
different owners: (i) no point lies inside both surfaces under the declared coincidence policy, unless they are
back-to-back opposite-facing contact; and (ii) wherever their projections along "up" overlap with positive area, the
vertical order is defined and matches every declared relation at every point. Every term is pointwise. No term uses
area, width, percentage, sample density or "significance".

**Why tolerance patching cannot converge.** Thresholds on measures do not compose with the union of pieces.
1e-3 m² and 1% of the claim area are beaten by scaling (B: a 1 m × 4 mm strip; a 30 mm patch beside a 1 m² stack).
The 5 mm width is beaten by retriangulation into thin cells (B: 1 cm cells). Sampling is beaten by a defect between
samples or inside the shrunk border (C: a 4 cm band). The pre-validation drop at 1.5e-6 m² removes real surface
before the gate sees it (D). STEEP_NZ splits the domain so that the steep/flat boundary is compared by neither path
(C). Two implementations of these approximations (ownership.py and ownership_scaled.py) disagree by construction.
Lowering a constant moves the counterexample. It does not remove it.

**Options evaluated (DEDUCED from installed versions: shapely 2.2.0 / GEOS 3.14.1 and manifold3d 3.5.5 are in
requirements.lock; CGAL is not installed and installs are not authorized).**
| Option | Verdict |
|---|---|
| GEOS float overlay on footprints (current scaled path) | Rejected as the authority. Its topology is exact only up to floating construction, it handles footprints but not heights, and it needs sampling for Z. |
| GEOS OverlayNG with `grid_size` (snap rounding) | Rejected as the authority. Snapping changes the geometry being judged. It stays as an **independent test oracle** for projected overlap area on integer inputs. |
| Rasterized "interval per column" ordering | Rejected. It is sampling under another name (C again). |
| Manifold / CGAL exact 3D booleans | Not applicable or not available. Manifold needs closed manifold solids, but claims are open surfaces. CGAL is not installed. |
| **Own exact predicates on the shipped integers (adaptive float filter plus exact integer fallback, Shewchuk 1997 technique, PUBLISHED)** | **Chosen.** The code is small, it is vectorizable in numpy, and it judges exactly what ships. |

**ONE authoritative mechanism: `ownership_exact.validate`.**
1. *Validation coordinates = an exact integer re-coordinatization of the shipped quanta, never a rounded image.*
   V = M·(p − o), where p is the int64 ECEF quanta from features.json, o is the frame origin, and M is the integer
   matrix round(2^12 · pinned ENU basis), versioned and recorded in the report. |p − o| < 2^31 (extent 8.192 km at
   q = 2^-17) and |M| ≤ 2^12, so V < 2^45. V is exact in int64 and float64, and no rounding happens anywhere. "Up" is
   the third axis of V, within about 2^-12 rad of the ENU up direction. A linear injective map preserves incidence,
   containment and orientation exactly.
2. *Predicates.* Exact non-degeneracy: an integer cross product ≠ 0, with no area floor. Exact orient2d/orient3d
   use a float filter with a Python-int fallback. Triangle classes come from an exact integer comparison of the
   normal against a policy angle θ_F: F is flat-ish, S is steep.
   - F×F pairs: exact open-interior projected overlap. dz is affine on each convex overlap piece, so its exact
     min/max sit at the piece vertices (rational, compared exactly). The result is complete, with no sampling. If
     [min dz, max dz] meets [−T, T] or changes sign, the pair is DOUBLE_OWNERSHIP (coincident or crossing).
     Otherwise it is a stacked piece with a sign.
   - S×S and S×F pairs (this closes C's gap): an exact near-parallel test (policy angle α), a plane distance ≤ T, and
     overlap in the projection onto the axis plane dominant in A's normal (integer, no rotation). Same-facing (exact
     sign of the normal dot product) is DOUBLE_OWNERSHIP. Opposite-facing is recorded as back-to-back contact.
     Transversal pairs are line contact, which is not an ownership question (interpenetration remains a residual).
   - Relations: every declared crossing must hold on **every** stacked piece of its pair, both order and clearance
     (min over pieces, exact). Any piece in the opposite order is an error, with no area discount. This fixes B's
     masking.
   - T, α and θ_F are the only parameters. They are declared **semantic policy** in integer V units, are recorded in
     the report, and are applied pointwise. All significance constants are deleted: AREA_TOL, REL_AREA_TOL,
     AREA_FLOOR, CONTACT_WIDTH, DEGENERATE_AREA, EDGE_SHRINK and the sample counts.
3. *Scale* is only conservative candidate generation (an STRtree or grid over expanded triangle boxes). It never
   decides a verdict. Exactly one validator exists, and fixture size does not select a different one.
4. *Mesh cleanup and simplification ordering rule.* Validation runs on the final shipped geometry, after every
   geometry transformation. encode_scene may drop only triangles that are **exactly** degenerate in the shipped
   integer quanta, which loses nothing, so PRESERVES is then true. Any future simplification or LOD step either runs
   before the authoritative geometry is fixed (so it is validated like any other construction step) or produces only
   non-authoritative derived products. It is never applied to authoritative geometry after the gate. Its evidence
   effect is TRANSFORMS, never PRESERVES.
5. *Construction obligation (consequence, DEDUCED).* With exact semantics, T-junctions across owner boundaries and
   per-vertex rounding leave µm-scale real overlaps that the 5 mm rule used to hide (handoff M0-fix-3: the
   Rotterdam deck/roof sliver). The fix belongs in scene construction, not in the validator. Level partitions must
   be a valid coverage before triangulation (`shapely.coverage_is_valid` in the RD working space), and meshing must
   be conforming, with shared boundary vertices inserted on both sides. A failure is a construction defect to
   repair. It is never a reason to tolerate.

**Replaces:** ownership.validate (v2), ownership_scaled.validate, all significance and contact constants,
`aggregate`/`_sig`, sampling, the area-threshold drop in encode_scene, and float64 local-frame claims.

**Acceptance (whole invariant; the review counterexamples become permanent fixtures in tests/fixtures_rca/).**
- Fixtures must fail: R03 identical coplanar 2 cm squares; coincident vertical same-facing walls; two disjoint
  opposite-order overlaps; R2-B 1 m × 4 mm coincident strip; coincident 1 m² squares with one in 1 cm cells; 5 m
  stack plus a disjoint 30 mm coincident patch; R2-C 10 m square with a 4 cm × 10 m coincident band; R2-D surface
  of mixed triangle sizes where a 1.28e-6 m² triangle carries the conflict; a steep/flat pair straddling θ_F; a
  T-junction sliver of width 1 quantum.
- Fixtures must pass: exact shared-edge contact, back-to-back party walls, and a correct declared deck.
- Property tests (randomized, seeded): retriangulation invariance (random refinement of either claim gives the
  same verdict and the same exact overlap area); invariance under owner and claim permutation and under integer
  translation; detection at 1-quantum overlap width; the candidate index gives a verdict identical to brute-force
  all pairs; projected overlap area equals the GEOS integer-input oracle (a different implementation family).
- Adversarial and mutation tests: near-degenerate inputs that only the exact fallback decides correctly (removing
  the fallback must fail a test); a static test that no measure-based constant exists in the ownership module.
- Experiment gate (LOCAL-MEASURED before construction work): run the exact validator read-only on the existing
  Rotterdam features and record conflict count, fallback rate, time and RSS.

## 1b. Evidence gate (R07; review-2 E, J, K)
**Root invariant.** The evidence class of each authoritative assertion is the **meet** (the weakest) of every input
value and step that determines it. Every byte that determines a release, provenance included, is covered by the
action key and is checked in the form in which it is consumed.
**Why patching fails.** A threshold such as "inferred weight > 0.5" or "≤ 50 permille" is a vote, not a meet: one
void-filled vertex passes (E). Steps registered as PRESERVES while they construct geometry (extrude, clearance
policy) make the label untrue by declaration. Provenance missing from the scene key and mutable ndarray metadata
are further proxies (J, K).
**Mechanism.** (a) kind = meet over all contributions, with no thresholds. An assertion vector per feature
{footprint, height, surface shape} and per relation {order, clearance}, each with its own kind. For example, a BGT
order is OBSERVED and a policy clearance is INFERRED. (b) Honest STEP_EVIDENCE: extrude-lod1, roof and base are
INFERS. Any void-fill weight > 0 is INFERS. drop-degenerate PRESERVES only under the exact-zero rule. (c) Adapter
output = (payload digest, normalized provenance record digest, step versions). The scene key covers all three plus
the terms registry digest. (d) Observation payloads are held as `bytes`, with fresh read-only views on access, and
the observation ID is recomputed at consumption.
**Replaces:** z_kind thresholds, observed_z_max_inferred_permille, PRESERVES entries for constructing steps, and
payload-only scene keys.
**Acceptance:** one inferred contribution flips the kind (property test over random contributor sets); fixtures
for E (one void-filled vertex out of 20, an extruded building, a crossing with policy clearance); provenance-only
change → scene rebuilt and verify STALE, clean and warm (J); metadata or shape mutation → ID mismatch at consumption (K).
ESTIMATE: Rotterdam's OBSERVED count drops substantially. This is the honest result, not a regression.

## 2. State and identity commit (R01/R05; review-2 A, F, I, G)
**Root invariant, never stated precisely.** (S1) Exactly one durable fact defines committed state: an immutable
commit object. Releases, ledgers and CAS blobs are content-addressed data reachable from it, and anything else is
garbage. (S2) The allocation high-water mark is **monotone across every transition**: compile, crash, loss of any
subset of files, and recovery. No serial that appears in any surviving commit, manifest or ledger is ever reissued.
**Why patching fails.** Today CURRENT, state/workspace.json, "releases exist", the manifest's ledger digest and the
selected release's ledger are separately trusted. Each pair has a window or a mismatch. F is the window between
CURRENT and the marker. I is a CURRENT that disagrees with the manifest. A is recovery to any verified release,
which lowers the high-water mark. Adding a check per pair grows quadratically and leaves the recovery semantics
undefined.
**Options.** (i) Keep CURRENT and the marker and add cross-checks: rejected for the reasons above. (ii) SQLite from
the stdlib, with the ledger and commits in one transaction: viable and mature, but a DB is still an undecided
choice (DECISIONS.md), so it is recorded as the alternative to revisit when ledger compaction is needed (850 KB and
linear growth). (iii) **Content-addressed commit objects plus one ref (the git model): chosen**, because it reuses
the existing CAS and atomic replace.
**ONE mechanism.** A commit object (CAS, immutable, canonical) = {schema o3e.commit/1, authority, generation =
parent + 1, parent commit digest, release manifest digest, ledger digest, ledger head, next_serial}. Write order:
release dir → commit object (fsync, plus an entry in a `commits/` index) → CURRENT = {commit digest}, a ref and the
single switch. Startup, used by both compile and verify, through one function: CURRENT → commit object (rehash) →
manifest.identity.ledger == commit.ledger → replay the ledger, whose head and next_serial must equal the commit's.
Every mismatch fails closed, which closes I. **HWM rule:** HWM_global = the maximum next_serial over every commit
object, release manifest and ledger blob present. Allocation always starts at max(ledger.next_serial, HWM_global),
recorded as an explicit RESERVE ledger event. Interrupted commits therefore cost serials and never reuse them.
"Initialized" ⟺ any commit, manifest or ledger evidence exists, and the marker is deleted (this closes F). Missing
or invalid CURRENT with evidence present → refuse. `recover` defaults to **roll forward** to the
highest-generation verifiable commit. An older generation can be selected only explicitly, and that appends a
RECOVER event that raises next_serial to HWM_global and tombstones the abandoned branch's IDs, keeping their lineage
where those ledgers survive (this closes A). A deliberate rollback that keeps old IDs reusable is a **new
authority** (a fork), never the same one. Two commits with the same generation → FORK_DETECTED. G is handled by
deep-copying replay state and type-checking decisions in the transition function.
**Replaces:** state/workspace.json, the o3e.current/1 three-field pointer, the LEDGER_LOST heuristics and
`recover`'s release-only selection.
**Acceptance:** a model-based randomized test (seeded) of sequences of {compile(random inputs), SIGKILL at each of
the 3 write boundaries, delete a random subset of CURRENT / releases / CAS ledger blobs / commit objects, recover}.
After every step: (a) no fid is ever bound to a different CREATE alias set, (b) HWM never decreases, and (c)
startup either fails closed or yields a state equal to some commit object. Permanent fixtures: A (recover an old
release, then compile a different key: b's serial is never reissued); F (kill after the ref switch, delete CURRENT,
compile → refuse; recover → HWM preserved); I (a forged ref to a commit whose ledger ≠ manifest → refuse in both
compile and verify); a fork, and deletion of all commit objects with manifests kept. **OPEN:** authority
uniqueness across workspaces. The default "o3e-default" lets two workspaces issue the same IDs. Proposal: genesis
records an operator-assigned authority, and the default is refused for real regions.

## 3. Coordinate boundary (review-2 H)
Root: a container's dtype cannot show the precision of values that were promoted before the check. Mechanism: the
single ingress accepts only ndarray float64/int64. Lists, nested sequences and object arrays are rejected. Adapters
declare a decoder precision contract: float32 is allowed only as a relative value with a declared magnitude bound,
carried as vertical uncertainty. The frame basis is checked against an independently computed ENU for the origin
(det = +1 and an axis-wise match), not orthonormality alone. Tests: the float32-row-in-a-list fixture, plus
reflected and swapped bases.

## 4. Implementation order, effort, scope
ESTIMATE in agent-days: (1) state commit objects, HWM and the model-based test, 1–1.5; (2) H, 0.5; (3) evidence
meet, key closure and immutability, 1; (4) ownership_exact plus the permanent fixtures and property tests on
synthetic data, 2–3; (5) **experiment gate**: run the exact validator read-only on the current Rotterdam release
(LOCAL-MEASURED conflict count, fallback rate and time); (6) construction conformance in scene/meshing (coverage
validity, no T-junctions, honest step effects), 2–4, the highest uncertainty; (7) delete the old validators and
constants. Total about 7–10 agent-days. Steps (4)–(7) touch compiler/real/, which M1-b is editing now: sequence
them after M1-b or have the coordinator assign file ownership.
**Recommended scope cut (honest).** M1 certifies (a) the exact coincidence and crossing test on all pairs, (b)
declared relations on every piece, and (c) a uniform exact sign for undeclared stacks. Those are reported as
"order observed, not certified", and mixed order is an error. **Deferred to M2 with an explicit report field
`coverage: NOT_CHECKED`:** coverage obligations within a declared domain, missing-patch detection, the requirement
that every stack be declared, steep interpenetration, and retire-on-absence. If step (5) shows that the conformance
work exceeds about 4 agent-days, cut M1 further to the exact validator on level-0 surfaces plus the declared bridge
stacks, and list the remaining features as UNVALIDATED (failing closed for publication). Never reinstate a
significance tolerance.
**OPEN policy for the user:** the values of T (50 mm today), α and θ_F; whether back-to-back opposite-facing
contact is allowed; whether undeclared stacks become errors in M2. **M0-S2 defaults (reversible):** T = 50 mm,
θ_F = 60°, α = asin(1/32), back-to-back allowed; undeclared stacks reported as OBSERVED_NOT_CERTIFIED.
