# TERR-3-V3 final (Opus 5.5, 2026-12-07). Wound down at the coordinator's request (terrain parked). Not committed.

The coordinator asked me to wind down: only the verification already running was finished, and no new experiments
were started. Data is in /home/tecnagamer/open3dearth-data/out/terr3v3/:
- `frozen` = git archive HEAD f7ca926 + my files.
- `headtest` = HEAD + test_terr3v3.py.
- Run outputs: `raw/` (run stats and validator reports), `eval/<tag>/terr3v3_compare.json`, `chain*.log`, `diag_v1.log`.

Checkpoints: handoffs/TERR-3-V3-{1,2,3}.md.

## Done
**1. Root-cause reassessment written before the code.** It is in compiler/real/DESIGN_TERR3_V1.md section 7.
- The coordinator hypothesis is CONFIRMED for findings 3, 4 and 5. The planner accepted zones from predictions:
  - the sampled D_g;
  - surviving vertices;
  - a numeric width cap.
- REJECTED as the cause of finding 1. That was a different root cause: an incomplete precondition. Only neighbouring
  strips were checked, so non-adjacent strips could overlap.
- Finding 2 was handled by cutting scope (join_continuations removed). Finding 6 is about how the result is reported.

**2. ONE authoritative step: `corridor_v1.judge`.**
- The compile partitions level 0 through the scene's own `_partition` twice:
  - legacy: the unmodified candidates, which is exactly the default arrangement;
  - corridor: the planned candidates plus the zone outlines.
- `judge` compares the two delivered arrangements item by item. From that single comparison it decides:
  - **Acceptance:** for an INFERRED stretch, the maximum of |Z-G| over the delivered vertices in its zone must be
    <= 300 mm.
  - **Rejections:**
    - `feature_set_change` (I3): a level-0 piece is created or deleted;
    - `nonlocal_change` (I2): a change outside every zone;
    - `inferred_widens` (I6);
    - `dg_exceeds_limit`.
  - **Re-composition:** rejected stretches are removed, the footprint recheck runs again, and the arrangement is
    re-partitioned and judged again, until a round rejects nothing.
  - **Provenance:** the receivers are every changed surface, including surfaces that only shrank. `_road` and
    `_terrain_tiles` read this map.
- The adopted arrangement is reused, so there is no third partition.
- Evidence of late rejections is reported in `report.corridor_v1.judge_rejections`.

**3. Other changes.**
- **Height single-valuedness (I1):**
  - New `CoreMap.single_valued`: the strip cells must be proper quadrilaterals, their interiors must be pairwise
    disjoint, and their union must equal the zone.
  - Otherwise the stretch is rejected as `strip_overlap`. This replaces `folds()`.
- **Footprints and options:**
  - An INFERRED platform is cut to its legacy candidate.
  - `join_continuations`, `dg_step_mm` and `dg_report_mm` are refused with a ValueError.
  - `displacement()`, `touching()` and `_units` were removed.
- **Scene (scene_no):**
  - new `level0_setup`, `partition_l0` (no side effects) and `_adopt_l0`;
  - a shared `_tile_ij` helper.
- **Refinement after Bergen V1 run 1 (LOCAL-MEASURED):**
  - What happened: a 24.8 m stretch was rejected as `nonlocal_change`. The cause was a TIN face straddling the tile
    line N6733900. A zone outline split it, and 0.243 m2 was re-binned into the neighbouring tile.
  - Fix: the unowned remainder is now judged as ONE surface. Tiles whose extent changed are receivers. Test:
    RemainderRebinning.
- **Evaluation tool:** tools/eval/terr3v3_compare.py reports the ALL-CLASS area over grade 0.15 as the headline. It
  gives drivable area as secondary and reports reclassification separately.

**4. Tests.**
- compiler/tests/test_terr3v3.py has 10 tests.
- On HEAD, all 7 reproductions FAIL with the values from R-TERR3V2:
  - spiral: 68.74 mm;
  - delivered vertex 360 mm against a register value of 295;
  - +0.0013 m2;
  - owner A at x=80;
  - no footway receiver;
  - no headline tool.
- RemainderRebinning errors on HEAD (no receivers). The controls pass.
- On the final code: test_terr3v1, test_terr3v2 and test_terr3v3 pass, 41/41. The V1/V2 fake builders now use the real
  partition (test_terr3v3.partition_fn). Tests that used removed APIs were rewritten to test the delivered mechanism.

## Bergen results (LOCAL-MEASURED)
All runs use the final code and the current validator, after VAL-1. The baseline is ber_base. "Before" means the saved
HEAD-code V2 releases from out/terr3v2, re-validated with the same validator.

**Default build (ber_base, final code):**
- All 11 product files are byte-identical to out/reg4.
- The manifest differs only in two code digests:
  - the adapter code digest;
  - the markings code digest and its `action_key`. These come from DET-1 6fb1b18 in HEAD, not from this task.
- Compile time: 157 s.

**Compiled profiles:** every compile passed the exact gate (rc 0).

| profile | treated before -> after | judge | compile |
|---|---|---|---|
| V1 | 109.3 -> 109.6 m OBS (3 stretches) | 1 round | 191 s |
| lanes | INF 315.8 -> 315.8 m + OBS 109.6 | 2 rounds | 206 s |
| w50 | INF 553.6 -> 540.0 m | 2 rounds | 204 s |
| w40 | INF 681.3 -> 621.0 m | 2 rounds | 208 s |

- **V1:** features, collision, provenance, ownership, markings and the glb files are byte-identical to the HEAD-code V1
  release. bridges.json differs only in its `/inputs/scene` hash.
- **Compile cost:** the base compile is 157-172 s, so the opt-in judge adds about 20-50 s.

**Validator vs base: after equals before for V1 and lanes.**
- V1 and lanes: only `drivable_graph` share 0.83403 -> 0.83412 and the `drivable_slope` area.
- w50 after:
  - no status or n_findings is worse;
  - share 0.83352 (before 0.83322);
  - holes_below_floor is unchanged (before was 9998).
- w40 after:
  - drivable_slope n 208 -> 209, the same as before;
  - holes_below_floor 10007 -> 10012 (before 10010);
  - share 0.83292 (before 0.83250).
- So w40 is still not green.

**Headline (all classes over 0.15, city-wide, vs reg4), before -> after:**

| profile | all-class | drivable over 0.15 | reclassified |
|---|---|---|---|
| V1 | -12.5 -> -12.5 | | |
| lanes | -19.3 -> -19.6 | | |
| w50 | -33.2 -> -60.5 | -83 -> -155 | 50 -> 95 |
| w40 | -32.7 -> -33.6 | -177 -> -197 | 144 -> 163 |

- In the w40 INFERRED zones, all-class area over 0.15 **rises** by 13.0 m2. Narrowing is still mostly reclassification.

**Where the delivered judgement differed from HEAD, per core:**
- w40 755456-4-3: HEAD accepted it at a sampled 279 mm. The delivered maximum is 302 mm, so it is now rejected. This is
  finding 4 on real data.
- Three cores HEAD rejected by sampling are accepted on delivered vertices (595->271, 361->151, 313->193 mm). The
  sampler applied the full-weight platform inside the tapers.
- 2-3 cores per profile that HEAD rejected by D_g are now rejected earlier, as `strip_overlap` or
  `needs_retaining_wall`.

**Provenance audit (vertex in zone):**
- 0 features are labelled outside a zone.
- The only unlabelled in-zone features are trees and one streetlight. These are instances placed by
  `instance-ground@1`, a known residual.

## NOT done / not verified (caveats)
- **OPEN DEFECT: false-positive I1 rejection.**
  - In w50/w40, core 805410-16-7 (70.6 / 71.6 m, accepted by HEAD) is rejected as `strip_overlap`.
  - The diagnosis shows cell overlap of 2e-13 m2 and no bad cells. The only failure is union-vs-zone at 1.26e-5 m2,
    above the 1.7e-6 tolerance.
  - The sym-difference is empty after a 0.5 mm erosion. It is the GEOS mitre buffer differing from the exact cells by
    sub-mm slivers.
  - Proposed fix (not applied): judge the union-vs-zone clause with the same 1 mm erosion as SNAP_ERODE, or build the
    zone as the union of the cells. The overlap clause should stay strict.
  - So the w50/w40 INFERRED lengths above are about 71 m low.
- **I4 measures delivered vertices only.** Inside a triangle the mesh is linear while G is bilinear/TIN. The legacy mesh
  has the same draping deviation (DEDUCED).
- **Effects that run after the judgement are not compared.** Shore raise, at-grade deck drop and landing refinement are
  assumed not to act inside zones, because of the margins (DEDUCED).
- **Tests and regions not run:**
  - the full compiler test suite (only test_terr3v*);
  - Rotterdam;
  - a check that RemainderRebinning fails on the pre-remainder judge (DEDUCED from the Bergen V1 run 1).
- **Run order:** the w50/w40 compiles ran after the final judge change. The first lanes/V1/base runs did not, and were
  recompiled; the numbers above are from the final code.
- **Shared tree:** RUST-5 has uncommitted edits in native_bridge.py, native/ and test_rust4/5. None of them are in my
  frozen tree.
- **My edits:**
  - compiler/real/corridor_v1.py, scene_no.py, DESIGN_TERR3_V1.md;
  - compiler/tests/test_terr3v1.py, test_terr3v2.py, test_terr3v3.py (new);
  - tools/eval/terr3v3_compare.py (new);
  - handoffs/TERR-3-V3-*.md.
- Inferred widths remain opt-in and unapproved.
