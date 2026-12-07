# TERR-3-V2 final (Opus 5.5, 2026-12-07). Not committed.

Scope: (A) fix the R-TERR3V1 blockers (coordinator addition, done first); (B) an OPT-IN experiment with INFERRED widths.
No default changed. The user has NOT approved inferred widths; this note informs that decision and recommends nothing
beyond the evidence. All numbers LOCAL-MEASURED on Bergen unless labelled otherwise.

- Data: /home/tecnagamer/open3dearth-data/out/terr3v2/.
  - frozen = git archive HEAD 4066811 + my files.
  - raw/ holds the run stats and validator reports.
  - eval/<tag>/terr3v2_compare.json holds the comparisons.
  - sweep/ holds the planning-only sweeps.
- Checkpoints: handoffs/TERR-3-V2-{1,2,3}.md.

## A. R-TERR3V1 blockers: fixed, with fail-first tests
All four new tests in compiler/tests/test_terr3v1.py failed on the old code: a bend jump of 12.4 mm per mm, a
restored-road overlap of 300 m2, a 0.18 m step at a clipped edge, and the missing `touching` method. Status now:
test_terr3v1 23 OK, test_terr3v2 8 OK.

1. **Height jumps.**
   - Cause: nearest-point projection.
   - Fix: replaced by `CoreMap`, continuous (s, t) coordinates. The strips are cut at vertex angle bisectors. t is the
     distance to the segment's line; s is interpolated between bisectors.
   - The zone and platform outlines are now MITRED buffers, which equal the contours |t| = r.
   - New rejections: `strip_fold` (strips overlapping within the zone) and `region_edge` (cores keep hw + rw_max + 1 m
     from the box). Zones are never clipped.
   - Random multi-bend check: max |dz|/d 1.24 (the bank slope); boundary residual <= 6e-5 m.
2. **Recheck missed restored roads.**
   - Final footprints are recomputed after every restore and the index is rebuilt from them.
   - The check loops until no stretch is removed.
3. **Receiving surfaces.**
   - Terrain tiles and untreated roads/footways with a vertex in a zone now ship z_rule `dtm_field+corridor_v1_ring`,
     attr `corridor_v1`, and the corridor steps.
   - They also get the NVDB width inputs when an OBSERVED stretch is involved.
   - Audit on the shipped V1 mesh: 10/10 such features labelled, 0 labelled features outside a zone.
   - Residual: 3 trees in zones keep their height via the existing `instance-ground@1` step, which reads the delivered
     ground. Not changed.
4. **Reporting.** `width_record_ids` is now in the stretch report; for example 805748-96-11 uses 583:82237632#0 and
   583:82237633#0. DESIGN_TERR3_V1.md now calls the fitted a/b INFERRED and calls the ring rule a prior.

**Re-verification:**
- **Default (int3):** all 11 product files byte-identical to reg4; the manifest differs only in adapter.version.code.
  The validator shows 0 deltas over 80 subchecks.
- **V1 acceptance re-met (ber_v1f):**
  - Gate PASS. Every status and n_findings equals reg4.
  - area_over_limit 23947.58 -> 23946.22; largest_component_area_share 0.83403 -> 0.83412.
  - Treated 109.3 m. Platform crossfall p95 0.043 -> 0.023; area > 0.15: 1.38 -> 0.13 m2.
  - Markings 1750 -> 1752.

## B. INFERRED-width experiment (region files bergen_slice1_terr3v2_{lanes,w50,w40}.json)
**Rule:**
- Applies only to car parts whose NVDB width says `no_observed_width`.
- Width = lanes x 3.25 m, or fixed 5.0 / 4.0 m. It is capped at the legacy width and never widens a footprint.
- Accepted per stretch only if D_g = max |platform - delivered ground| over the WHOLE platform <= 0.30 m. The platform
  includes its edges, sampled at 0.25 m, with no taper weighting, so the check is stricter than the delivered surface.
- Provenance: width_evidence INFERRED, step `corridor-v2-width-inferred@1`, no NVDB width input. It is never OBSERVED.
- When narrower than legacy, the road owns only the platform on the full-weight core. The ring reaches the legacy edge,
  and the strip between becomes terrain/footway.
- V1 stretches are planned first and are unchanged in every variant.

**Compiled results.** All gates PASS. Comparisons are against reg4; the new validator reports are under the same
validator as reg4 (ber_base shows 0 deltas).

| | lanes (= legacy 6.5) | 5.0 m | 4.0 m |
|---|---|---|---|
| INFERRED treated (stretches) | 315 m (9) | 552 m (15) | 679 m (19) |
| share of 16 414 m K/P car parts | 1.9 % | 3.4 % | 4.1 % |
| drivable over 0.15, city (reg4 23 947.6) | 23 930.5 | 23 864.6 | 23 770.7 |
| drivable area (reg4 129 106) | 129 175 | 128 481 | 127 927 |
| ALL up-facing classes over 0.15 (reg4 265 512.9) | 265 493.6 | 265 479.7 | 265 480.2 |
| validator vs reg4 | no status / n_findings / failing measure worse | largest_component_area_share 0.8340 -> 0.8332; ground_holes holes_below_floor 433 -> 436 | drivable_slope n 208 -> 209 (Zander Kaaes gate, treated, 0.40 m2 at grade 0.152); share -> 0.8325; holes_below_floor -> 435 |
| treated zone, drivable over 0.15 | 78.9 -> 62.8 m2 | 170.4 -> 88.4 | 326.5 -> 149.0 |
| treated zone, all classes over 0.15 | 176.1 -> 167.6 | 232.8 -> 236.7 | 411.1 -> 420.8 |
| treated platform crossfall area over 0.15 | (see json) | 25.8 -> 2.2 | 30.3 -> 6.5 |
| treated platform longitudinal area over 0.15 | | 60.2 -> 54.3 | 61.2 -> 47.9 (profile kept) |

**What the numbers mean (DEDUCED):**
- With narrowing (5.0 / 4.0 m), most of the drivable reduction is strip area that changes class to terrain/footway.
  - The slope is still there: all-class over-limit falls only 33 m2 city-wide, and rises inside the treated zones.
  - Only the lanes variant changes the surface without a class change. Its gain is small: -17 m2 city-wide.
- On the treated platforms the measured crossfall drops strongly; the longitudinal grade is kept (no clamp).

**The ground-displacement threshold is not the binding constraint.** V1's eligibility trims remove most length before
D_g is evaluated:
- junction trim (reach hw + 2 rw_max + 2 m): about 12 km of the 16.4 km;
- buildings: 2.7-3.2 km;
- structures: 1.2-1.4 km.
Only 0.86-1.42 km of cores reach the check.

**Planning-only sensitivity** (sweep/sweep.json; same code, not compiled). INFERRED metres accepted, by D_g limit:

| width | 0.15 m | 0.30 m | 0.50 m |
|---|---|---|---|
| lanes | 230 | 316 | 340 |
| 6.5 | 300 | 385 | 409 |
| 5.0 | 508 | 554 | 601 |
| 4.5 | 513 | 583 | 702 |
| 4.0 | 575 | 681 | 801 |
| 3.5 | 663 | 822 | 881 |

- With ring_max 2 m instead of 4 m (this shrinks the junction reach), the 0.30 m result becomes lanes 874 / 5.0 m 1136 /
  4.0 m 1482 m. Planning only; it also changes the V1 cores.
- The 4.0 / 5.0 m priors are ESTIMATEs. DR-1 found no current N100 width figures, so no norm value is encoded. Their
  only support is S0's 4.0 m terrace reference and the D_g outcome.

**Worst clusters** (reg4 15 m clusters; drivable over 0.15, reg4 -> lanes / 5.0 / 4.0):

| cluster | reg4 | lanes | 5.0 m | 4.0 m |
|---|---|---|---|---|
| C1 Kalfarlien district | 16 643 | 16 646 | 16 623 | 16 517 |
| C3 Kalfarveien / Seiersbjerget | 1 809 | 1 798 | 1 762 | 1 780 |
| top-15 total | 23 817 | 23 805 | 23 739 | 23 644 |

- In C1, the 4.0 m variant treats 160 m and its gain is 0.8 %.
- C2 Byfjellene, C4/C5/C8/C9/C11 (structure complexes, S category), C12 Lungegårdsbakken, C13 and C15: unchanged.

**Why the worst streets are not fixable this way:**

| street | 4.0 m variant |
|---|---|
| Forskjønnelsen | 0 m treated: junction 835 m, structure 226 m, one core D_g 0.45 |
| Øvre Kalfarlien | 0 m treated: building 336 m, junction 382 m, three cores D_g 0.57-1.33 |
| Byfjellene | 0 m treated: tight_bend 165 m, cores D_g 0.34-1.01 (1.5-2.9 at 6.5 m) |
| Fjellveien | 51 m treated of 4 cores |
| Kalfarlien | 34 m treated |

- By construction the mechanism cannot address:
  - genuine steep longitudinal grade (C1 L = 4 600 m2, not clamped);
  - structure-adjacent area (S, excluded by margins);
  - micro-relief (N);
  - junction areas.
- Many accepted stretches are flat downtown streets and quays (Lars Hilles gate, Nygårdsgaten, Kaigaten,
  Lungegårdskaien), where there was little to fix.

## Residuals / caveats
- **5.0 and 4.0 m are NOT green under the V1 acceptance rule.** The causes are the narrowed drivable area (component
  share), 2-3 new small level-0 hole rings below the hole floor, and one near-threshold treated triangle. The lanes
  variant is green but tiny.
- **Cluster accounting** uses triangle centroids in reg4 cells; zones are mapped to ENU via the 0.25 m segmentised
  affine transform.
- **The D_g register uses the 1 m DTM.** S0 already showed that blur alone gives about 0.25 m at a 4.0 m edge, so the
  0.30 margin is thin. Inferred widths stay unvalidated without an independent footprint.
- **Not run:** Rotterdam (no NVDB widths), and compiled 0.15 / 0.5 m variants (planning only).
- **Overlap:** others hold uncommitted edits in native/*, markings, validate/* and tests; none are in my frozen tree. My
  tracked edits:
  - compiler/real/corridor_v1.py, scene_no.py, pipeline_real.py (step_effects -> corridor_v1.step_evidence);
  - DESIGN_TERR3_V1.md;
  - compiler/tests/test_terr3v1.py.
- **New files:**
  - compiler/tests/test_terr3v2.py;
  - compiler/real/regions/bergen_slice1_terr3v2_*.json;
  - tools/eval/terr3v2_compare.py.
