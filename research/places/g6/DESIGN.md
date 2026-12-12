# G6-1 (slice): size-relative footprint tolerance with an exact outline-support check, opt-in

Task G6-1 (this round), designer/implementer Claude. Authority: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md items 21(b), 22. Labels per AGENTS.md. Data root `<data>`. Scratch and scripts: `<data>/build/tmp/g6/r5/` (meas1-4.py, geo.py). Earlier whole-gate designs (compiler/adapters/beamng/DESIGN_G6.md, DESIGN_G6_REGEN.md, four Codex rounds) are NOT built on; this is a narrower, producer-only slice.

## 0. Disclosure
- The population statistics of the 685 shipped shells (section 3.1) were measured first and the constants c and w (section 5) were fixed from them and from the mesher constants. The per-building numbers of the seven refused buildings (section 3.2) were then measured. The acc1 report had already told me that their sd/L is 0.2-0.5 mm/m, so c was not blind to the target; the guard against tuning is (i) c and w come from mesher constants and the shipped population, (ii) the sensitivity table in SCORES.md shows which constants would change the outcome, (iii) the support check, not c, carries the "no invented geometry" duty.
- The planned outcome (section 6) was written after measuring the candidates' triangle counts; the pre-registered bars are about invariants and the exact set of status changes, not about hoping for a count.

## 1. What G6 is (LOCAL, code)
`lidar_shapes.assess`: a candidate shell's plan outline P_s (union of up-facing triangles, `_poly_of_tris`, 0.1 mm grid) must differ from the building's released footprint F (same function on the released up-facing triangles) by `symmetric_difference.area < G6_max_m2 = 0.05 m2`. Failing it adds the reason `G6 footprint changed by x m2`; the record is `kept`, the building stays the released box. The check is on the unrounded V; the file ships V rounded to 4 decimals.

## 2. Invariant G6 protects
The shell replaces the released building in the visual AND collision streams (ShapedRelease; declared exception to I1). Everything else (neighbours, kerbs, sidewalks, ground drape, ownership gate) was built against F. So a shell must stand on F: its outline may differ from F only by float/snap noise, never by a real outline change (a moved wall, an invented bay, a dropped corner). Visible/physical failure prevented: a wall that sticks into the pavement or street, a gap to the neighbour, a shell outline that disagrees with the released collision walls (vehicle clips). Not what G6 protects: roof shape (G3, G4, A1-A3, G8), closure (G5), lane (G7).

## 3. Measured behaviour (LOCAL-MEASURED, level 29d shapes file b77ff030 / release 88c56ad7)
### 3.1 The 685 shipped shells (serialised vertices)
- sd/L (area change per metre of released outline): min 0.103, median 0.201, P90 0.237, P99 0.288, max 0.316 mm/m. sd max 0.046 m2.
- True two-way region containment E (smallest w with S within F+w and F within S+w, float overlay, 64-gon): min 0.4, median 0.65, P99 1.05, max 2.39 mm. Max distance of a shell outline vertex to the released outline: 2.34 mm. Every shell outline edge lies within 4 mm of the released outline (0 m of 685 shells outside).
- Cap: every shell's bottom cap plan has the same sd as its roof plan; one shell has a down-facing triangle 9.9 m above base (an underside; informational).
- A boundary-to-boundary comparison in the F-to-S direction is NOT usable: 127 of the 685 accepted shells have released outline length (up to 72 m) more than 4 mm from the shell outline because the released footprint carries zero-area slits between parts that the shell plan merges (consistent with the older finding that boundary Hausdorff is the wrong measure). The F-to-S direction therefore uses the REGION of the shell (section 5).
### 3.2 The seven buildings refused with a G6 reason (regularised rung; unregularised rung in brackets); keys are the last six digits of the feature id
| key | footprint m2 | outline L m | sd m2 | sd/L mm/m | E mm | other reasons | shell triangles reg (stair) |
|---|---|---|---|---|---|---|---|
| 000043 (Pendry-type) | 4430 | 549 | 0.1105 (0.1105) | 0.201 | 3.46 | none | 2878 (3508) |
| 000124 | 3583 | 348 | 0.0555 (0.0546) | 0.160 | 0.79 | A3 off cells 27->59, G3 | 984 (1532) |
| 000131 | 1628 | 369 | 0.0684 (0.0655) | 0.185 | 0.85 | none (stair: G5 not closed) | 1360 (2078) |
| 000580 | 5186 | 382 | 0.0650 (0.0601) | 0.170 | 0.70 | none | 1450 (2362) |
| 000582 | 3822 | 284 | 0.0547 (0.0516) | 0.193 | 0.81 | G3 gain (box already within 0.5 m) | 992 (1128) |
| 001947 | 2928 | 280 | 0.0508 (0.0490, stair passes G1-G8) | 0.181 | 0.81 | none (stair then refused by the triangle cap, 1656 > 1100) | 966 (1656) |
| 002078 | 2207 | 408 | 0.0799 (0.0769) | 0.196 | 0.78 | none | 1252 (1132) |
(sd/L and E are on the regularised rung, rounded vertices; the numbers use 29d's own inputs re-run by `meas2.py`/`meas4.py`; sd differs from the file's 3-digit value only by the 4-decimal rounding.) All seven have shell vertices within 3.0 mm of the released outline and no down-facing triangle above the base.
- Reading: all seven refusals are footprint-size effects. Their sd/L lies inside the range of the shipped population (0.10-0.32); the absolute 0.05 m2 rule misfires on large outlines because sd scales with L (corr. 0.964 with perimeter in the earlier study against 0.848 with area). A 0.05 m2 bar corresponds to 0.05/L: 0.09 mm/m at L = 549 m but 0.2 mm/m at 250 m; buildings above about 250 m outline with typical noise fail it. It also admits 0.05 m2 of real change on any small building (2.5 mm/m at L = 20 m).
- Triangle cap interplay (important): the per-shell cap of 1,100 triangles (owner item 21(a): keep) refuses the regularised shell of 000043 (2878), 000131 (1360), 000580 (1450) and 002078 (1252) even if G6 passed; only 001947 (966) and the two with other reasons are below it.

## 4. Why an absolute tolerance misfires
- Large building: the same mm of snap/regularise noise per metre of outline integrates over L; an absolute 0.05 m2 admits at most L = 250 m of typical noise. 5 of 7 refusals have no other reason.
- Small building: 0.05 m2 on a 3 x 3 m building is 4 cm of wall movement, 2.5 mm/m (hand-checkable; fixture S2), which G6 admits. The relative rule would refuse it; section 5 keeps the old admission anyway (no tightening here, section 7).

## 5. The rule (ONE mechanism; replaces nothing in the default path)
Flag `g6_rel` (CLI `lidar_shapes.py run --ladder --g6-rel`; implies the ladder, refused without it). Default off: no code path changes, the file bytes are identical (header params only gain keys when the flag is on).
The new admission `footprint_support(V, T, b, prm)` is evaluated only for a ladder candidate whose reasons are ALL `G6 footprint ...` (every other gate already passed; mesh available). It is a pure function of the ROUNDED shell (V rounded to 4 decimals, as shipped), the released footprint F (Building.footprint, perimeter L = F.length including holes and parts), and the base z0 = b.base. Constants (policy allowances, ESTIMATE):
- c = 1.0 mm per metre of outline (`G6R_c_m` = 0.001). Rationale: the mesher snaps every vertex to GRID_M = 1 mm (max displacement 0.71 mm) and the file rounds to 0.1 mm (0.07 mm); an area change of displacement x length gives at most about 0.78 mm/m, rounded to 1.0 mm; the shipped population needs at most 0.32 mm/m (3.1x margin). It is derived from mesher constants, not from any target building.
- w = 4.0 mm (`G6R_w_m` = 0.004), 4 x GRID_M; the shipped population needs at most 2.4 mm (1.7x margin); the same value the earlier G6 design derived from mesher constants. 25 times below a 10 cm lidar-resolvable feature.
- eps = 1e-9 m2 (float overlay noise floor), dz = 2 mm (cap height tolerance).
Let S = plan of the shell's up-facing triangles, K = plan of its down-facing triangles with max z <= z0 + dz (the base cap), D = number of down-facing triangles above z0 + dz.
Support is exact and has no sampling. All of:
- R1 relative area: area(S sym-diff F) <= c L and area(K sym-diff F) <= c L.
- R2 vertex support (count >= 1): every vertex of the boundary of S (all rings of all parts) has distance <= w to the released outline (it has at least one released outline vertex or edge within w: its support set; support count = number of released outline segments within w, must be >= 1); every released outline vertex has distance <= w to the region S (0 inside).
- R3 edge support (coverage fraction 1.0): the length of the boundary of S outside buffer(F boundary, w) is 0 (to 1e-9 m); the length of F's outline outside buffer(S, w) is 0. Buffers use 16 segments per quarter (inscribed: shrinks w by 0.03 %).
- R4 region containment: area(S minus buffer(F, w)) <= eps and area(F minus buffer(S, w)) <= eps; the same two for K.
- R5 no underside above the base: D = 0.
Why F (the released outline) and not lidar points are the support reference: the shell outline is built on F by the mesher (it never reads lidar for the outline; lidar decides roof heights, G1-G4, G8). A difference at the millimetre scale cannot be seen in a 10 cm-resolution cloud, so lidar cannot support or refuse it; what protects the invariant is that nothing moves away from F. Lidar evidence stays in every gate that is unchanged. [Deviation from the literal wording of the owner request ("supported by lidar evidence"): flagged for the owner, section 11.]
Composition (one decision, produce): for each building the default ladder runs first on the unmodified records. If it yields a shipped shell, nothing else happens (so every currently shipped shell is byte-identical: invariant I-A). Only if it yields the box and the regularised or unregularised rung had only G6 reasons with a mesh: those candidate records are copied, R1-R5 are evaluated, a passing candidate becomes status corrected (reasons empty, record gets `g6_relative` evidence: c, w, L, sd, E-free metrics: max vertex distances, support counts), then the SAME downstream steps run on the copies in the same order: A1/A2 `shape_gates`, `ladder_select` with the cap `cap_tris_shell` and G7 (extras), the aggregate cap, the final G7 pass, binding (`external_keys`/`observations`, lidar-shapes@5). If the result is not a shipped shell, the DEFAULT result is kept unchanged (so a building the cap refuses keeps its `G6` reason and stays eligible for height facts: no new interaction with height_facts.py, whose candidate rule is "all reasons start with G6").
Consumers: build.py/facade/check read the file exactly as before (a flipped shell is an ordinary corrected @5 record); the loader's exact-key binding covers it; the loader does not re-evaluate G6 (unchanged: a hand-edited file with a shifted outline is not caught by G6 today either; mitigation remains the SHA pin; recorded as residual).

## 6. Failure cases and handling
- Coincident edge / floating second body (Codex round 4): R4 and R3 are also applied to the cap K, so a raised body that borrows a base only through an edge is refused because K (grounded) lacks its plan (test F6). R5 refuses an underside above the base.
- Local defect on a huge building (a 2 cm spike has tiny area, passes R1): R2/R3/R4 refuse (test F2, F3).
- Dropped corner / notch: F vertex outside S by more than w (R2 second half; R4).
- Wholly shifted outline by 5 cm: sd/L = 50 mm/m fails R1 and E fails R4 (test F1).
- Missing mesh, non-finite V, empty S or K: refused (no exception escapes: fail closed to the default result).
- Partial writes/crash: unchanged (single file + sha).
- Reused ids, stale versions: unchanged (exact-key binding on every corrected record, including flipped ones; stale kept-record residual untouched and not worsened: flipped buildings become corrected and bound; unflipped kept records keep today's bytes).
- GEOS/NumPy version: float overlays; decisions have margin >= 0.54 mm (measured candidate E 3.46 mm vs w 4 mm) but no cross-version bound is claimed; the shipped file is pinned by sha, the loader runs no overlay.
- Cross-platform: producer only, offline.

## 7. Scope cut (honest)
- The relative rule only ADDS admissions (a candidate failing the old absolute test is re-judged). Small buildings that the absolute rule admits (sd between c L and 0.05 m2) stay admitted; making G6 stricter for them would change shipped shells (violating I-A) and is not done. A count of how many shipped shells exceed c L is reported (expected 0 from section 3.1).
- Cap (1,100 / 200,000), A1/A2/A3, G3, G7, G8 unchanged. Loader unchanged. height_facts.py unchanged.

## 8. Pre-registered acceptance (written before the g6 run; scored in SCORES.md)
- P1 default identity: default producer on PIER-1 reproduces sha 7196a55b; a `--ladder --bind` run WITHOUT `--g6-rel` on the consumed release reproduces the 29d shapes file b77ff030 byte for byte; Rotterdam demo35 and the 29d package are unchanged (`diff -rq`) when the flag is not used.
- P2 zero change to shipped shells: with the flag on, all 685 currently shipped shells are byte-identical records and meshes; 0 shell status/rung changes among the other 1179 - 685 - 1 records except the intended flips below.
- P3 rule-level admission (R1-R5 on the seven G6-refused regularised candidates): at least 6 of 7 pass (000124 and 000582 pass the footprint rule although other gates refuse them). Planned shipped flips, from the gates already run: exactly 000001947 (regularised rung) flips to a shell; 000043, 000131, 000580, 000002078 stay boxes because of the 1,100-triangle cap and keep their G6 reasons; 000124, 000582 stay boxes (A3/G3). A different set of flips (more or fewer) is reported as a miss, not tuned away.
- P4 invented-geometry control: every planted fixture (F1 5 cm shifted edge, F2 2 cm spike on a large building, F3 notch, F4 dropped vertex, F5 8 mm outset wall, F6 floating body joined by a coincident edge, F7 raised underside) is REFUSED, and each fixture is accepted by a looser mutated rule (fail-first: tests demonstrate the guard is what refuses).
- P5 size-relative behaviour (synthetic, tests): 200 x 120 m building with a uniform 0.8 mm outset (sd 0.51 m2, refused by the absolute 0.05) -> admitted; the same relative bar scales per metre: a 0.9 mm outset passes and a 1.1 mm outset fails on both a 200 x 120 m and a 3 x 3 m building (only R1 fires); a 3 x 3 m building with 1.5 mm outset (sd 0.018 m2: the old gate admits it) is judged refused by the rule but is never re-judged by the producer (section 7).
- P6 determinism: two producer runs and the second build are byte-identical (`diff -rq`).
- P7 ownership gate / check: compile exit 0 (ownership gate), obstruction pass, zip level_identity_ok with problems [], binding: every corrected record bound (686 of 686 expected), package differs from 29d only in the flipped building's tile(s) and reports.
- P8 mutations: at least 8 temporary source mutations of the rule (each of R1-R5 off, c x 100, w x 100, default leak, flag ignored, promotion applied before default ladder, cap bypass) all detected by the tests.
- P9 package budget: visual and collision triangles change by less than 0.1 % (one building; an estimate made without knowing that the facade generator adds wall detail to a new shell).
Stop rule: if P2 fails the implementation is wrong, not the bar. If rule-level admission is 0, report "relative tolerance admits nothing safely".

## 9. Owners, readers, writers
Writer: `lidar_shapes.produce` (new function `footprint_support`, promotion helper, CLI flag). Readers: unchanged (load_shapes_doc, build, check, facade, pavilion, roof_elements, height_facts). Test file: compiler/tests/test_g6rel.py (new; the uncommitted editor files are untouched).

## 10. Identity of `--g6-rel` with the exact-key binding
Version written: lidar-shapes@5 with `--bind` (the real run). Without `--bind` the writer version follows the existing flags (ladder -> @3). No new version number: the new records are ordinary corrected records plus an extra `g6_relative` evidence field that no reader consumes. The loader never reads it (tested).

## 11. Owner decisions to raise
1. Literal "lidar-supported" support is not meaningful at the millimetre scale; this slice supports every vertex and edge against the released outline (what the mesher builds on). Accept?
2. Four of the five G6-only buildings (Pendry-type 000043, 000131, 000580, 000002078) stay boxes under the owner's 1,100-triangle cap; raising the per-shell cap would be the lever (sensitivity in SCORES.md; not changed here).

## 12. Fix round after the Codex review (supersedes the composition detail of section 5)
- Promotion is a trial. The default ladder, the aggregate cap and the final G7 pass run exactly as without the flag. Afterwards, G6-only refused candidates whose promoted rung shell already passed the per-shell cap and G7 (inside ladder_select) are taken in id order and committed only while the default shipped triangle total plus the promotion stays within `cap_tris_total`. Otherwise the original refusal record stays unchanged (no `g6_relative`, no C7 text), so the HGT-1 height-fact eligibility is untouched.
- Every comparison is exact: areas as integer nm2 (shoelace), limits as Fractions of the decimal parameters; evidence is rounded for display only.
- The flag requires --ladder and --bind.
