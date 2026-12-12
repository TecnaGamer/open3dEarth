# G6-1 scores: size-relative footprint tolerance with an exact outline-support check (level 29e = out/g6, o3e_fellspoint_29e)

All numbers LOCAL-MEASURED unless marked. Design and pre-registered bars: research/places/g6/DESIGN.md (section 8). Region: compiler/real/regions/fellspoint_place3_g6r.json (byte copy of fellspoint_place3_acc8r.json, corners off; the flag is a producer flag `lidar_shapes.py run --ladder --bind --g6-rel`, not a region key). Data: <data>/build/tmp/g6/r5 (scripts, logs, mut.py), <data>/derived/g6_2026-12-12, <data>/out/g6, <data>/out/g6_ident.

## Result in one paragraph
The rule admits what it should and nothing invented: all seven G6-refused buildings pass the new footprint rule at rung level (sd/L 0.16-0.20 mm/m, support distance <= 3.5 mm), every planted invented-geometry fixture is refused, and the 685 shipped shells are byte-identical. But the owner's 1,100-triangle shell cap, not G6, now decides: of the five G6-only buildings exactly ONE (001947, 2,928 m2 footprint, 966 triangles) becomes a shell; Pendry-type 000043 (2,878 triangles) and 000131, 000580, 002078 (1,360 / 1,450 / 1,252) stay boxes and keep their G6 reason. 000124 and 000582 stay boxes for A3/G3. Net gain: one building (roof MAE 1.226 -> 0.294 m).

## Pre-registered acceptance
| bar | result |
|---|---|
| P1 default identity | MET. Default producer on PIER-1 sha 7196a55bcb52760b8110f7fbe229286323fe6bc48ca46b6b1782cb5ed35b991d reproduced; `--ladder --bind` without the flag on the consumed release reproduces the 29d shapes file b77ff03076d65059a03af3f3db58ce4a6258200ecc0a2c9840bb3258627063c2 byte for byte; Rotterdam demo35 build `diff -rq` against the stored baseline: empty (see Identity) |
| P2 zero change to shipped shells | MET. 1179 records compared to the 29d file: exactly one differs (001947 kept -> corrected); all 685 shipped records and meshes byte-identical; header differs only in params (+5 keys) and summary (685 -> 686) |
| P3 rule-level admission and planned flips | MET as pre-registered: rule-level 7 of 7 (>= 6 required; 000124, 000582 pass the footprint rule); shipped flips exactly {001947 regularised rung}; 000043, 000131, 000580, 002078 refused by the 1,100-triangle cap (default records kept, still G6-reasoned), 000124 (A3, G3) and 000582 (G3) refused by their other gates. Note: the plan was written after the triangle counts were known (DESIGN section 0) |
| P4 invented-geometry control | MET. Fixtures F1 5 cm edge, F2 2 cm spike, F3 1 cm notch, F4 dropped/moved reflex vertex, F5 8 mm wall step, F6 floating body joined by a coincident edge, F7 floating shell, F8 small underside above base, F9 cap with an 8 mm step: all refused, F2/F3/F5 pass the area rule R1 and are caught only by the support rules, F8 only by R5, F9 only by R4 on the cap; the mutation list below shows each rule is needed |
| P5 size-relative behaviour | MET. 200 x 120 m with 0.8 mm outset (sd 0.51 m2): admitted; 0.9 mm passes and 1.1 mm fails (R1 only) on both 200 x 120 m and 3 x 3 m; small 3 x 3 m with 1.5 mm outset is refused by the rule but never re-judged (the old gate admitted it, section 7) |
| P6 determinism | MET. Second build `diff -rq out/g6/build out/g6/det` empty; the producer rerun with the flag gave the same sha 08632c7b |
| P7 ownership gate / checks | MET. compile exit 0 (ownership executed), release 88c56ad7 identical to 29d (a compile from the dirty working tree gave a different release 2fbf1024: see residuals); check --obstruction pass; check --zip level_identity_ok true, problems []; binding 686 of 686 bound, 0 legacy |
| P8 mutations | MET after the Codex fix round. 29 mutants (the first 20 rewritten for the exact comparisons, plus the five reviewer mutants and four new ones for the trial/cap logic and binding): 28 detected by a test aimed at the mutated rule, 1 equivalent and then removed. Equivalent: `trial_g7_off` (skipping a second G7 check in the promotion trial): make_extra inside ladder_select already runs the same g7_hits on the identical mesh, so the second check could never change a verdict; the redundant code was deleted. The earlier claim that removing shipment rounding was equivalent was WRONG (a cap at base + 2.04 mm distinguishes it: the cap is selected on triangle z, not on the 0.1 mm gridded plan); it is now detected by test_shipment_rounding_matters_at_the_cap_height. The released-vertex half of R2 is not redundant either: test_released_vertex_rule_is_implied_by_the_reverse_edge_rule detects its removal. |
| P9 package budget (< 0.1 % triangles) | NOT MET on visual: collision 467,093 -> 467,527 (+0.093 %), visual 2,212,615 -> 2,215,260 (+0.120 %). 2,489 of the 2,645 extra visual triangles are facade detail on the new shell (18,496 -> 20,985 triangles on that building; windows 472 -> 556, cornice runs 12 -> 47). The bar was my own estimate; owner item 21(a) already moved judging to the whole-package budget |

## Before/after of the seven G6-refused buildings (regularised rung; keys = last six digits)
| key | footprint m2 | sd m2 | sd/L mm/m | E mm | rule-level | decided by | after |
|---|---|---|---|---|---|---|---|
| 000043 Pendry-type | 4430 | 0.1105 | 0.201 | 3.46 | admit | cap: 2878 > 1100 | box (G6 reason kept) |
| 000124 | 3583 | 0.0555 | 0.160 | 0.79 | admit | A3 off cells 27 -> 59, G3 | box |
| 000131 | 1628 | 0.0684 | 0.185 | 0.85 | admit | cap: 1360 > 1100 | box (G6 kept) |
| 000580 | 5186 | 0.0650 | 0.170 | 0.70 | admit | cap: 1450 > 1100 | box (G6 kept; keeps its height fact) |
| 000582 | 3822 | 0.0547 | 0.193 | 0.81 | admit | G3 (box already within 0.5 m) | box |
| 001947 | 2928 | 0.0508 | 0.181 | 0.81 | admit | passes everything (966 triangles, G7 0 hits) | SHELL, rung regularised, roof MAE 1.226 -> 0.294 m |
| 002078 | 2207 | 0.0799 | 0.196 | 0.78 | admit | cap: 1252 > 1100 (stair 1132) | box (G6 kept) |
Evidence recorded on 001947: sd 0.0508 m2 against allowance 0.280 m2 (c L), max shell vertex distance to the released outline 0.80 mm, max released vertex distance to the shell 0.71 mm, 0 m of unsupported edge in either direction, region residuals 0, no underside above base.
Image (software render, not sent): <data>/build/tmp/g6/r5/render/f-o3e-default-0000001947_aerial.png and _street.png (released box left, shell right with lidar points). Building not in the private zone (centroid test, boolean only).

## Calibration and sensitivity (ESTIMATE of how much the constants matter)
- Shipped 685 shells (the calibration population): sd/L 0.10-0.32 mm/m, E <= 2.39 mm; 0 exceed c L at c = 1 mm; 0 have E above 2.5 mm.
- Rule-level admission of the 7 (regularised rung) over c in {0.25 ... 2.0} mm and w in {3.5 ... 5} mm is 7 of 7; c = 0.15 mm admits 0; c >= 0.2 mm admits 6 (000043 needs E 3.46 mm <= w); w = 2.5 mm admits 6 (000043 out). So the 7-of-7 depends on w >= 3.5 mm for the Pendry-type building (E 3.46 mm, 0.54 mm below w = 4 mm).
- Triangle-cap sensitivity (not changed here): a per-shell cap of 1,300 would also ship 002078; 1,500 would also ship 000131 and 000580; about 2,900 would be needed for 000043. Aggregate headroom: 164,268 triangles of the 200,000 cap before this change.

## Tests
compiler/tests/test_g6rel.py 41 OK (20 rule tests incl. all fixtures, 21 producer-level tests (adds cap-zero flag-on equals flag-off byte for byte, headroom exactly fitting / one short, no eviction, A1/A2 retry kept, flag needs binding): flag-on without G6 refusals changes nothing but the header, forced G6-only refusal flips with evidence and exact-key binding and loads, stale flipped record rejected by the loader, planted 5 cm east wall stays box with the default record, downstream refusal (cap) leaves the default record untouched, other reasons never overridden, flag needs ladder (producer and CLI), determinism, mesh equals the unpromoted mesh). Also OK: test_acc2 26, test_acc8 30, test_demo14 21, test_lidar1 9, test_hgt1 28. Mutations: <data>/build/tmp/g6/r5/mut.py (list in P8); caveat: a mutant can also be detected by a crash, the failing test names were recorded (each mutant was caught by a test aimed at its rule).

## Identity
- Default producer on PIER-1: sha 7196a55b... reproduced (g6_ident/pier).
- Fells `--ladder --bind` WITHOUT `--g6-rel` on the consumed release 88c56ad7: sha b77ff030... = the 29d shapes file (g6_ident/noflag). Since the build code is unchanged and its input file is byte-identical, level 29d is unchanged by construction; a full 29d package rebuild was not repeated.
- Rotterdam demo35 (pinned @2 shapes, release da5521ef): `diff -rq` against out/gen4_ident/rot_base EMPTY (ident_rot.txt, 0 bytes).
- Producer rerun with the flag: sha 08632c7b2ce4c941cef868ed607644fd94deefc8e8e5e11ad122f49f756e5816 twice (chain and g6_ident/twice); second build of the package `diff -rq` empty.
- Level 29e vs 29d package: differs only in level-name carriers (info.json, items.level.json, main.materials.json, preview), 2 of 25 tile .dae files (t_m1_m3, t_m2_m3: the tiles of the one flipped building), build/check reports, README, facade layouts, zip.

## Residuals
- Fix round (Codex G6-1 review): promotions are now trials decided after every default shipment, using only the remaining total-cap headroom, in id order; a failed trial leaves the original G6 refusal record byte for byte. All verdict comparisons are exact (integer nm2 areas, Fractions of the decimal parameters) with no rounding before the compare; the evidence fields stay rounded for display only. The flag now requires --ladder and --bind. The visual package-budget bar (P9) remains MISSED.
- The loader does not re-evaluate G6 on any file; a hand-edited @5 file with a shifted outline still passes (unchanged from today; protection is the SHA pin). The new `g6_relative` evidence field is informational, no reader consumes it.
- A compile from the working tree as it stands (uncommitted EDIT-3 changes in compiler/real/) produces release 2fbf1024 instead of 88c56ad7; the g6 chain was therefore run from a clean `git archive HEAD` copy plus only my files (<data>/build/tmp/g6/r5/cleanrepo). Whoever commits the editor work must expect the release digest to move.
- The stale kept-record binding residual is untouched and not worsened: unflipped kept records are byte-identical to 29d; the one flipped record is corrected and bound.
- Float overlays (shapely/GEOS): the decisions have >= 0.54 mm margin on the measured cases but no cross-GEOS-version bound is claimed.
- Not seen in game; no Codex review yet (owner item 21(b) asks for one).
- Handoff names: handoffs/G6-1-*.md belong to the older G6 regen design; this round is handoffs/G6-1b-*.
