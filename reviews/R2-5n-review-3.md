# R2-5n-review-3 — CHANGES-REQUIRED

TASK R2-5n-review-3 · independent read-only reviewer · Codex (GPT-6) · revision 3, 492 lines

**DEDUCED** — Keep the core-math oracle, four levels and the coordinator's decision in plan §14. The acceptance contract still lets a faulty decoder pass, requires a wrong refusal code, and demands observations that cannot be made at the specified stage. The admitted production domain also overlaps the residual tier.

**LOCAL-MEASURED** — Read the note (N), handoff (H3), both previous reviews, plan (P), and sources. E, D, H and G below are `compiler/instr/js/{facade_expand,o3i_facade,reader_hook,core_glue}.mjs`. A is `compiler/adapters/beamng/facade.py`. Rust locations are in `native/o3e-reader/src/`. Ran only light reads and small in-memory Node probes under `nice -n 19 taskset -c 15` (Node v22.23.5). No builds, browser, suite, corpus replay or identifying data. All source conclusions and required changes below are **DEDUCED**. Numeric probe observations are **LOCAL-MEASURED**. Unrun kills, corpus reach and future implementation behavior are **HYPOTHESIS**.

## Numbered findings

### 1. MAJOR — G3 permits acceptance of the fault set

N:70–74,307–315,324,394–406,446–450 versus P:210,232–235,501–502 and `DESIGN.md:438–441`. The disjunction “blob or a 3xx / 4xx code” covers both sets. A decoder returning success on an invalid count outside the short G2 list passes that wording. Reporting hostile equality does not waive any required refusal. In 5b there is no blob interface yet. The only refusal list also omits the mandatory BSHL segment mismatch (D:157, N:278, 408), unknown cell (E:264–270, N:280, 410) and 6e gap/overlap negatives. A check of a correct run table alone never tests rejection of an incorrect one.

**Required change** — Separate malformed fault cases (expected code family, no successful output) from decodable hostile probes (success or specified refusal). Use the slice's actual interface, then recheck at integration. Preserve no trap, panic, 419, partial output or heap growth throughout. Add segment mismatch with valid palette, a reached cell miss, and explicit run gap/overlap tests with their enforcing owner. Keep container faults at the container layer. Recompute enclosing integrity fields for payload faults and the supplied digest for 403/405, deliberately mismatch it for 404 (N:289). Pin a field and code for each count. `streams.rs:17–28,57–65` admits 2^32−1 through size, rejects count greater than body length with 304, and checks products against target usize. “302 / 304” is no unique expectation. Check an accepted load, failed replacement, then 413 and successful reload in one instance (P:359–360).

### 2. MAJOR — The empty-facade gate expects the wrong code

N:290–293,406 repeats `reviews/R2-5n-review.md:110` and `reviews/R2-5n-review-2.md:92`. A present complete trio with facades enabled sets require_fac (`tile.rs:92–99,150–151`). Zero submitted draws returns MissingFacade (`tile.rs:273–276`), **206** (`error.rs:29–30`, `R2-3_DESIGN.md:131`). Empty = 205 is the absent-content case at `tile.rs:103–105`. H:26 does evaluate the empty fallback for zero buildings, but H:28 never iterates.

**Required change** — Assert 206 on both layouts for consistent zero-layout FACD, BSHL and FMAT, and independently for a nonempty layout yielding zero draws. Changing only FACD against populated peers trips D:133/206 first. Specify these as coordinated tile fixtures. Separate parser, table-state and tile fixtures from the one-record mutation rule at N:394–396.

### 3. MAJOR — 5a requires the tap before it exists, and counts can pass with missing fixtures

N:213–223,246–256,323,425–444 and H3:40–42. E:1087–1101 returns material arrays, rejection count and segments. Unedited E has no part/sub stream. T-5a-6 cannot certify the post-hook census before the hook. The two CSV schemas discard fixture membership on the observation side. Even with a separate in-memory filter, three polygons from one fixture suffice for three intended instances. One oriel window already emits three sub-1 polygons per eligible edge (E:799–810). One pediment emits three polygons (E:731–736). A missing window in another record need never increment rejected. Three hits do not establish a negative branch such as no dentils, a short non-round edge skipping cuts or no transom (E:923,939,799,644–646). The requested rejected fixtures and 0.5 mm gap appear in N:380–382,441,457 without an unambiguous set or construction.

**Required change** — First freeze hand-written targets, decoded input predicates, independent Python acceptance and unedited output. Then prove neutrality and run the tap assertions before 5a passes. Keep the aggregate census, but check by fixture and target with expected positive counts or bounds, explicit zeroes and a positive parent witness. Require three distinct numeric fixtures per target. Check exact material order **and** emptiness. Define rejection cases separately (no candidate at E:445 versus chosen segment failing E:456 with foreign candidate at E:448). Test by disabling one sub-branch on one fixture while its siblings still emit.

### 4. MAJOR — Two S_valid targets are unreachable as specified

* N:363,457 (M5c-8). Every zone boundary is inserted before adjacent bands are formed (E:956–959,991–997). At ordinary building magnitudes the midpoint of a surviving band lies strictly inside it. E:459 can see an element midpoint on the edge, but 5c discards that argument. A band element also ignores wall type at E:531. Clipped centroids and fill means are different sites (E:984–985,1030–1035).
* N:432–433. With or without zones, E:425–427,458–459,313–319 passes a material name to E:517. A:1112,1143–1154 requires names and A:4345–4346 passes the fallback. No valid no-zone portal gets null. A:1056 requires the mullion centre strictly inside. Only an **edge** of the bar can be outside.

**Required change** — Gate the boundary mutation in 6a on a flat opening with v=[0,2], adjacent distinct unaliased zones meeting at 1 and emitting reveals. Alternatively use a proved fill-mean witness in 5c. Require non-null portal fallback, and use an inside centre within half a bar width of the jamb for sub 2. Treat direct null dispatch as a separate unit if needed.

### 5. MAJOR — M-EXEC cannot attribute all 22 results to one tested change

N:307–315,332–355,361,372–382. M5b-4 and M6d-2 each combine two independent defects. Either masks a survivor. N:378 also relegates the null-default case to residual. A float pair cannot describe a decoder refusing early, a boolean, different length, order, index or ownership error. A test failing to load is no kill. Several substitutions conflict with O5 (N:195–208,356,361). A copy of only `native/` cannot exercise 5a JS fail-first edits. A replacement input allowed only in the hostile set (N:343) contradicts N:347 and can leave production tests insensitive. Three more F mutations are placed under hostile residuals (N:315,382 versus P:222–230).

**Required change** — Keep 22 tracking rows if desired, with separately applied and scored subcases. Bind test, exact fixture, target, built artifact and expected failure class. Use the same clean control, freeze the reference math, require a reached site and a semantic assertion difference, and report typed discrepancies. Treat infrastructure failures, skipped tests, traps and unexpected lint failures separately. Isolate intentional lint exceptions from the clean gate. Name the JS procedure. A hostile-only kill does not discharge a valid-input gate. Require scoped equivalence evidence or an explicit coordinator disposition for survivors and F demotions.

### 6. MAJOR — The production identity boundary is too narrow

N:28–29,70–74,141,307–317,376–382,425–452,459–463 versus P:469,502. The cut is sound for demonstrated non-generator inputs. The claim that all residual cases are outside production is unsupported.

* A:2021–2028,2533,928–939,2576–2579 derives ground height from a base or median, then rounds to four decimal places. A:1124 permits a finite z0 of 0.0025. At q=0.001, **LOCAL-MEASURED** Node gives 2.5 then 3, whereas half-even yields 2. The delta base in `compiler/instr/shell.py:69–70` and reconstruction in D:158–160 can differ by one millimetre. A Rust half-even mutant could pass ordinary inputs and match Python while violating JS identity. F-I1 tolerance does not exclude a tie. P:469 still requires a real tie scan in 5b.
* A:109,990,1037–1040,3545–3564 provides a generator path and schema for balcony kind glass. Round is a shape. E:837–862 shares the non-French path, but an enum rejecting glass passes the listed cases. F has no balconies per N:413. A:3606–3615 may emit more than two oriel windows. A:2813–2824 permits empty portal lists. F counts alone cannot exercise these variants. Arrival order, a rejected opening cutting another segment, material aliases, overlapping coplanar candidates and a shell with a narrow gap are geometry or composition questions, not intrinsically malformed bytes.
* A:1041–1045 admits faces in reversed order and A:1094–1102 admits equal-sill windows. These are schema-admissible even if their automatic generation is unproved. Conversely A:1097 checks ALL_WALLS but A:4779, `compiler/instr/facade_tables.py:34–35` and E:783–784 use a smaller oriel table (**LOCAL-MEASURED** 15 names in the difference). Schema acceptance alone cannot guarantee successful emission. A:1028–1033 places no width limit on cornices, so the 4,096 cap is no schema consequence either.

**Required change** — Add a Python-encoded tie with a nonempty z palette to T-5b-1 and gate its rounding mutant there. Keep the Python discrepancy separately reported and execute P:469. This is a possible generator value, with no claim that it occurs on F. Add glass and the missing composition cases or demonstrate their exclusion. Classify by generator, validator, emitter and wire reach separately. For new production corpora compare the actual encoded tiles against the retained offline oracle before accepting a build, or bound the identity evidence explicitly to tested corpora. A census rerun and `facade_check.mjs:158–188` (detail positions and wall area) cannot detect general bit differences.

### 7. MAJOR — The identity tests lack a comparison rule across slices

N:86–93,217–223,258–261,323–328,372. L-B is grouped by material, with no part boundaries, and T-6x asks for L-B per part in parallel slices. E:344–374,459–466,585–590 interleave several parts in one entry. A tap cannot reconstruct actual indices or empty entries. Independent part digests can also miss cross-part order. T-6d-1 names only 24 tiles despite G1 and M6d-2 requiring synthetic input. No explicit unfiltered full-emitter L-A/L-B test closes the gap. H:19,29–39 drops empty materials and rounds to f32, so L-C cannot recover it.

**Required change** — Specify a shared slice filter before output writes on both sides, keeping holes and fills, and compare real whole-building arrays for that selection. Run a fully enabled L-A through L-D comparison on F and S_valid at integration, including both layouts and native/wasm. State how partial slices handle unimplemented calls. For M6d-2 use a dedicated tile with a unique empty material. For M5c-5 require full span coverage of the gap with different materials from the base, no alias, no other base geometry. E:960 already inserts the base. E:997 in the gap merely finds it again.

### 8. MAJOR — The 6e mutation needs a triangle ownership oracle

N:328,373,406 versus P:214,220,235,355–356. `pack.rs:315–357,479–503` partitions connected components and preserves relative triangle order within each output. `out.rs:167–168` sorts draws again. Even a swapped owner sequence can cover every index exactly once and leave the building table unchanged. 874 float draws (`R2-4a_NOTES.md:38–41`) cannot establish mixed owners, an order change, or a seeded pick hitting it.

**Required change** — Carry independent expected owner per source triangle through stable partition and final draw ordering. Compare every decoded run to that sequence. Force one material shared by different owners with float first and half second. Retain the one-triangle shift, missing/corrupt ancillary data and shifted-row checks from the plan.

### 9. MINOR — Complete the 6d interface contract

N:95–111,327,406,492. Mask and parser flags are correct for facade-bearing tiles (`out.rs:187–191,251–275`, G:188–198,282–288). The API version also occurs at G:70,102 and `abi.rs:25–27,230–243`. G:110–131 currently requires the callback. `core_worker.mjs:55–69` receives the origin used at H:34. Current reserved options must be zero. F-I6 covers measured draws, not every future pack input. A non-facade tile already has bit 3 clear.

**Required change** — Specify the ABI-4 handshake and source of origin (pass it or validate derivation from tile coordinates against `compiler/web/facades.py:174–175`). Define rules-version encoding and assertions for tiles without facade draws. If wire ABI remains unchanged, exercise actual old/new parser discrimination using the version/flag fields. Keep direct L-D comparison.

## Reach and sensitivity of all 22 rows

**LOCAL-MEASURED** — In-memory copies of E, D and H, engine math, tiny synthetic inputs. E probes used a two-triangle vertical wall 4 wide from z=−1 to 4 unless noted. Stub runs return immediately at E:470. Compared arrays with Object.is, including signed zero. Differences below are witnesses at the indicated output, never Rust kills. Synthetic inputs test JS paths without certifying Python validation. **DEDUCED** — Site and test implications follow from the cited source. **HYPOTHESIS** — All F-specific kills await execution, including those with synthetic witnesses.

| N row | Reach and named test |
|---|---|
| 352 M5b-1 | D:77,89–91,116, T-5b-1. Decoded one decimal token, d=3, n=9. Division gave 0.009, reciprocal multiplication 0.009000000000000001. Reproduced 671/4,999. F must actually use a differing pair. |
| 353 M5b-2 | `records.py:27–34,61–65`, D:63–64,101. Raw −0 decoded with sign. Adding zero lost it. T-5b-1 distinguishes if the reported 15 values are present. |
| 354 M5b-3 | D:11–25,74–79,120–121. Increasing the numeric stream count by one on that token threw “varint truncated”. T-5b-1 must fail on refusal of a clean record. Specify count versus exponent. |
| 355 M5b-4 | E:26–32,475,615. Zero and both empty containers were present but false under truthy. Own null with default true returned null. T-5b-5 needs both assertions in separate runs. |
| 356 M5c-1 | E:1057–1075,1095–1099. Collinear corners with y=1,2,3 gave three changed U values, y all zero gave none. Degeneracy alone does not prove T-5c-1 fails. |
| 357 M5c-2 | E:174–198,236–260,972,1081–1085. Actual Segment frames on the 4×3 rectangle gave phases [0,4,−3,0] versus [0,4,11,0], four U changes visible to T-5c-1. Different local origins explain H3's different absolute phases. |
| 358 M5c-3 | E:974, **not** E:374 in stub mode. Changing the diagonal of one wall quad changed two T entries. Use base-relative indices and restrict to four vertices. T-5c-1b sees them. |
| 359 M5c-4 | E:335–349,960,1095–1099. Plain wall then roof reversed when sorted. T-5c-1b sees this. Renaming and first use determine actual F order. |
| 360 M5c-5 | E:960,985–988,995–997. Two distinct zones over [−1,1] and [2,4], two distinct spans [0,2],[2,4] yielded nv=[0,8,4,4,8]. Reusing the base in span one yielded [4,8,4,8]. Lazy insertion loses or reorders entries only under the right conditions. T-5c-1b is the right level. |
| 361 M5c-6 | E:283–288,462,1029–1035 reaches arc for accepted arches. N:413–414 sums to 213 including portals. A platform sine must differ from libm at a used angle and survive scaling and addition. No such F evidence for T-5c-1. Compare on the affected target with a fixed clean oracle (`abi.rs:130–144`). |
| 362 M5c-7 | E:460–462,956–959,972. Opening u=[1,3], v=[−0,2] gave six signed UV differences when preserving −0. T-5c-1 sees them. A generic non-opening never inserts that v. |
| 363 M5c-8 | E:314,459,995. Adjacent zones at 1, opening v=[0,2], zero P/N/UV/T differences stubbed. With reveals enabled, 40 P and 40 UV array positions differed across material groups. A separate arch fill mean at 1.6622346320453218 did change stub output. That is a different fixture. See finding 4. |
| 364 M6a-1 | E:378–382,531. Swapping front and top on a default band changed eight P and sixteen N scalars. T-6x-1 needs both faces present and an accepted band. |
| 365 M6a-2 | E:201,356,534–535. Back-face normal subtraction changed twelve signed normal components on one awning, visible at L-A. |
| 366 M6a-3 | E:869–871,905–910. Engine hypot versus direct square root changed 88 N scalars on a louvred shutter (width 0.6, height 2, depth 0.06), 16 on a jack arch (height 0.17, splay 0.06). Core math still needs its own T-6x-1 run. |
| 367 M6b-1 | E:273–280,478–479. For u=[0,0.86], rise=0.43, v0=0.2 and v1=2, quotient 6 and 13 points both ways. At v1=3, quotient 6.000000000000004 and 13 versus 15 points. Pin all four inputs and core math. The shared helper is already needed by 5c, so test part 3 there too. |
| 368 M6b-2 | E:280,624–632. A modelled window u=[1,3], v=[0,2], rise 0.4 changed 59 P, 36 N and 21 UV scalars. Rise 0.5 changed none. The window count alone proves no T-6x-1 kill. |
| 369 M6c-1 | E:33–38,774–778. u=[1,2.25], spacing 0.5, gave 104 versus 108 detail vertices. T-6x-2 sees one extra front quad. |
| 370 M6c-2 | E:787–807. Upper-first intervals [1.1,1.8],[0.1,0.8], box depth 0.4, width 2 changed output, width 0.6 changed nothing. Require round or a surviving edge at least 0.7 long. |
| 371 M6d-1 | H:29–35. x=1024.001, origin x=1024 gave 0.0010000000474974513 versus 0.0009765625. T-6d-1 requires a nonzero relevant origin and lost precision. |
| 372 M6d-2 | H:15–28,42. Gap probe changed three name positions under sorting. Keeping empty entries separately produced five meshes instead of four. T-6d-1 must include this synthetic tile. |
| 373 M6e-1 | `facade_quant.mjs:156–170` on two disconnected triangles with U ranges [0,4.001] then [0,1] produced half then float, reversing the two source owners while keeping one triangle per draw. Coverage alone can pass. See finding 8. |

## Section 10 audit against review 2

**DEDUCED** — Checked `reviews/R2-5n-review-2.md:13–56,64–103` and the first review's findings and missed traps. The six repeated “new defects” map to 1, 2.1–2.3, 3.2 and 5.2 respectively.

| N disposition | Verification |
|---|---|
| 480 / 1 | Partial. N:401–406 now puts decoding and FMAT in 5b, driver and fills in 5c (E:443–466), band and stoop in 6a (E:531,875–877), portal and surround in 6b (E:518,722), spacing in 6c (E:774–775). K2/K3/N3/L1 are explicit. 410 and mandatory negatives still missing. For 409, use a reached window without spans. **LOCAL-MEASURED** — Stubbed run with rise zero yielded zero rejections, 18 non-finite position components and 12 non-finite UV components. NaN area does not satisfy the small-area skip at E:965. |
| 481 / 2.1 | Fixed at N:155,357,388. E:244–257 and both probes distinguish four-wall traversal. |
| 482 / 2.2 | Fixed at N:158,387. E:953–960 initializes the no-zone/no-cut path, E:977,985–988,996–997,1033–1034 supply the other paths. Keep eager get. |
| 483 / 2.3 | Arithmetic fixed at N:144,380,388, E:923–926. Use exactly width 0.2, bracket width 0.3, spacing −0.00001. A smaller positive bracket-width excess need not overflow the cap. N:144 requires acceptance while G3 permits refusal. Distinguish that residual from a required acceptance. |
| 484 / 3.1 | Fixed at N:102–104 against G:282,288. See finding 9 for the separate API. |
| 485 / 3.2 | Fixed for the specified refusal at N:126,170,401–402. E:313–324,985,995–997 use fallback on a gap. The JS throw claim needs a reached invalid material in a non-skipped band or fill. A zone wholly outside the wall need never throw. |
| 486 / 4 | Partial at N:246–256,435–444. Positive sub values line up with E:645–649,682–692,731–736,807–810,985. Counts, timing and valid target predicates remain defective (findings 3–4). |
| 487 / 5.1 | Specified gaps addressed at N:195–208. All named map/set types and integer cast tokens are covered by the proposed text. `lib.rs:1–8` contains the existing denies only. Lint execution remains open. |
| 488 / 5.2 | Fixed at N:197,384–390. Only a lint assertion remains for the square. |
| 489 | The duplicate list introduces no additional fix. Review 2's own M9 verification is false (finding 2). |

## Root cause and claims still requiring execution

**DEDUCED** — N:14–41 correctly identifies unexecuted witnesses and duplicated specifications. The previous cornice recommendation is documented in `reviews/R2-5n-review.md:104–110` and recanted in review 2. “Same error rate” has no common measured denominator. Reading can disprove reachability. The additional cause is failure to trace from a permitted input through the enforcing slice to an observable assertion. A runner cannot resolve an impossible precondition or a comparator that omits the changed value. Require that trace with each fixture. N:317,461,491 and H3:28–29 are superseded by P:499–502. Only hostile equality was cut.

**HYPOTHESIS / evidence limits** — Beyond the per-row qualifications above, keep these assertions conditional.

* N:55–60,83–84,258–259,410–423,463. Treat reported counts as the designer's measurements of decoded records. Actual accepted dispatch, surviving branches, negative-zero influence, zero strict-domain refusals and no real tie need the relevant run. F-I1 does not prove these. H3:30 and N:348,456 count three partial arithmetic or helper probes. Zero of the 22 has M-EXEC evidence here.
* N:95–111,145–147,180–194,209,215,323–327. Existing parity samples cannot establish every new pack result, target contraction behavior, hook neutrality, zero overhead, engine-versus-core differences after stubbing, native/wasm digests or future flags. Use target-specific checks. A positive engine-math mismatch in 5c is an expectation to demonstrate, not a deduction from the 5a count.
* N:284–293,307–310,394–406,425–444,460. Parent acceptance, exact errors, no stale tables or partial blob, no trap or 419 and heap recovery await execution. Tests establish observations on the exercised inputs. Require bounded allocation before expansion as well as checked arithmetic (`DESIGN.md:327–333`, `streams.rs:7–28`, `tile.rs:245–257`). A loop cap alone does not bound aggregate emission or cloned back-references. N:153,384–390 should distinguish proof from absence of a witness, especially for implementation-dependent unstable sorts.

## Handoff script output

**LOCAL-MEASURED** — Ran H3:46–92 unmodified through Node module stdin. The “open chain of 4” at H3:75 is a three-edge chain and an isolated segment. H3:85–92 stops at arc points. The stubbed fill probe above independently covers the next step.

```text
3 at one corner (rev 2 fixture) | stack [0,4,4] | queue [0,4,4] | SAME (dead)
closed ring of 3 | stack [0,4,-3] | queue [0,4,-3] | SAME (dead)
closed ring of 4 (rect 4x3) | stack [0,4,-7,-3] | queue [0,4,7,-3] | DIFFERENT (live)
closed ring of 5 | stack [0,4,-8.414213562373096,-7,-3] | queue [0,4,6.23606797749979,-7,-3] | DIFFERENT (live)
open chain of 4 | stack [0,4,7,0] | queue [0,4,7,0] | SAME (dead)
cornice c-a 0.3 bw 0.3 spacing 0 -> n NaN | JS loop runs: false | hoisted count(n+1) > 4096: false
cornice c-a 0.2 bw 0.3 spacing 0 -> n 1 | JS loop runs: false | hoisted count(n+1) > 4096: false
cornice c-a 0.2 bw 0.3 spacing -0 -> n Infinity | JS loop runs: false | hoisted count(n+1) > 4096: true
cornice c-a 0.2 bw 0.3 spacing -0.00001 -> n 10000 | JS loop runs: false | hoisted count(n+1) > 4096: true
cornice c-a 0.2 bw 0.3 spacing 0.00001 -> n 1 | JS loop runs: false | hoisted count(n+1) > 4096: false
cornice c-a 0.3 bw 0.3 spacing -0.00001 -> n 1 | JS loop runs: false | hoisted count(n+1) > 4096: false
arch rise 0: R Infinity points 5 non-finite coords 10 [null,null]
```
