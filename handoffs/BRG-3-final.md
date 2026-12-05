# BRG-3 final: reference-line bridge rejections, investigated and re-integrated (Opus 5.5, 2026-12-05)
Nothing committed. Labels: LOCAL-MEASURED (M), DEDUCED (D), HYPOTHESIS (H).

Work dir: /home/tecnagamer/open3dearth-data/out/brg3
- base/: cached base-builder outputs and region configs
- scripts/: diag, discover, probe, compare and valcmp scripts, chain.sh
- diag/: per-site JSON
- frozen/: git archive of HEAD 7ab66d9 plus the BRG-3 files only, because other agents edit pipeline_real.py and other
  files concurrently
- ber0_precover, ber1, ber2, rot1, rot2: builds
- raw/: timing and validate output
- logs/
- orig/: the pre-BRG-3 refline sources

## 1. Answer: algorithm or integration?
Both have weaknesses, but they block different groups. The accepted count is NOT raised by fixing the integration.
- **The algorithm / group model blocks most groups (M).**
  - 8 of 10 rejected Bergen groups are the Nygardstangen interchange, plus V and III, which join IV and Viad V.
  - These NVDB Bru objects abut end to end (the next Bru starts 0.5 m past the deck end, 2..218 mm apart in height)
    and overlap side by side (II V/H 243 m2 at 2 mm, I V/H 167 m2 at 2 mm).
  - One reference line per Bru cannot own merges, diverges or shared decks. That needs a junction / road-link model.
    Accepting one member alone leaves an end step that is not zero by construction (REF-2 trial: 823 / 1435 mm).
  - Erasmus is blocked by building parts under the south ramp (R2-05; 10 DOUBLE_OWNERSHIP in the trial gate).
  - Erasmus and dcd5 are also blocked by cross-section width reconstruction.
- **The integration had real defects (M), now fixed:**
  1. The first rule that fired masked all others: every Bergen rejection read FREE_END.
  2. The prism test was plan-only: NVDB tunnel roads 5-8 m below Floyfjell sor and Viad V counted as contact
     conflicts.
  3. Every truncation counted as a rejected free end, even a conformed level-0 end.
  4. Local contact rejected the whole group: Erasmus over 1.3 m2, Floyfjell approach strips over 4 OSM buildings.
  5. NL sites were manual: dcd5 was "skipped" with a blank wvk.
  6. Latent defect found: REF-2's "nothing removed without an owner" invariant was report-only. With its fit axis,
     dcd5 was ACCEPTED by the REF-2 rule and lost 483 of its 594 m2 of deck (gate OK, because the gate does not
     check coverage).
- **Decision.** Whole-group accept/reject is right for junction complexes and wrong for local, non-physical or
  under-specified conflicts. I implemented per-cell ownership with ONE height-aware prism predicate, a single
  conflict register, and a coverage rule (design: compiler/real/DESIGN_BRG3.md).

## 2. Per-bridge table (root cause classes from the task list; M unless marked)
| id | name | INT-1 result | all-rules register (BRG-3) | key numbers | root cause class(es) | BRG-3 result |
|---|---|---|---|---|---|---|
| bru703759791 | Nonnekloppen | ACCEPT | none | 180 m, gate OK, conform max 5.1 m | n/a | ACCEPT, products byte-identical |
| bru272321285 | Floyfjell sor | REJ FREE_END (level0_prism) | CONTACT_OVER_LEVEL0_PRISM with OSM way/375966018 on a DECK contact row, 7.55 m2 | deck 61.0-89.9 m has slab_runs 0 (no clearance anywhere); approach width = NVDB Bredde 28.4 m for 60 m. Tunnel roads 82297272/82299002 are 5-8 m below (false conflict removed). 346 approach cells (362 m2, 4 OSM buildings) carved; that carve passes the exact window gate in trial D | cross-section reconstruction (INFERRED constant approach width); integration (FREE_END, 2D prism test, fixed); source data (H: an NVDB "bru" with no clearance could be a portal/lid structure; the OSM building overlaps the 28.4 m deck) | REJ (real reason only) |
| bru272321214 | Nygardstangen V | REJ FREE_END | FREE_END non_group_elevated (IV) | blocker 0.5 m past the deck end, dz 218 mm; trial gate OK; REF-2 trial end step 823 mm | approach continuity (junction); algorithm | REJ |
| bru272321377 | Nygardstangen III | REJ FREE_END | FREE_END (viad V, 22 m from the deck, dz 606 mm) | trial gate OK; REF-2 trial step 1435 mm | approach continuity (junction) | REJ |
| bru272321374 | Viad H | REJ FREE_END | FREE_END + DECK_DECK_OVERLAP (IV, 277 mm separation) | the approach ran into tunnel 82299002 (coincident road/bore in the trial gate); now truncated at the portal. Trial gate: terrain vs portal floor after conformance, plus IV | junction; approach continuity (tunnel); implementation defect (conform onto the portal floor) | REJ |
| bru272321376 | Viad V | REJ FREE_END | FREE_END (III, 22 m) | trial gate: two vegnett roads made coincident by the cut | junction; implementation defect (canonical corner / conform between two level-0 roads) | REJ |
| bru272321379 | Nygardstangen IV | REJ FREE_END | 2 FREE_END + 3 DECK_DECK_OVERLAP (214 at 191 mm, 374 at 2 mm, 386 at 160 mm) | trial gate: refline deck vs its own piers 3/7 (pier on a contact cell), INCONSISTENT_STACK_ORDER | junction; implementation defect (pier replan under contact cells) | REJ |
| bru272321381 | II Venstre | REJ FREE_END | 2 FREE_END + DECK_DECK_OVERLAP (386, 10 mm) | ends at 386 (953 mm) and 420 | junction / shared deck | REJ |
| bru272321383 | I Venstre | REJ FREE_END | 2 FREE_END + 2 DECK_DECK_OVERLAP (379 9.6 m2 at 11 mm, 420 28.3 m2 at 13 mm) | | junction | REJ |
| bru272321386 | II Hoyre | REJ FREE_END | FREE_END + 2 DECK_DECK_OVERLAP (381: 243 m2 at 2 mm) | trial gate: terrain conformed onto foreign deck 381 | junction / shared deck; implementation defect (conformance ignores foreign decks); cross-section (H: Bredde vs a shared deck) | REJ |
| bru272321420 | I hoyre | REJ FREE_END | FREE_END + DECK_DECK_OVERLAP (383: 167 m2 at 2 mm) | width 17.25 m | junction / shared deck | REJ |
| erasmus (710e) | Erasmusbrug | REJ CONTACT pand 16fd01722ad2 1.3 m2 | CONTACT (deck row, not carvable) + DECK_FOOTPRINT_NOT_OWNED (732 of 28,673 m2 = 2.55 % of the M2-c deck outside the refline strip) | the pand is a 55 m tower at t = 30.6-30.8 m, s = 748-756. Deck width 30.8 m = ray-cast clipped at wmax 30 m plus spline overshoot. Behind it (trial D): 10 DOUBLE_OWNERSHIP, banded pand parts 16fd017228dc / 16fd01722b03 under the south ramp (s 596-711) and pand under the refline deck | cross-section reconstruction (width overshoot); ownership conflict / scene-builder integration (R2-05 building lineage under decks) | REJ |
| dcd5 | (NWB 600676461) | SKIPPED (blank wvk) | DECK_FOOTPRINT_NOT_OWNED | rijbaan width: 6 m strip, ray-cast coverage 0, 483 of 594 m2 deck uncovered (REF-2 rule ACCEPTS this). Deck-outline width trial: 18.0 m2 (3.0 %) uncovered, gate OK | scene-builder integration (config, fixed); cross-section reconstruction (NWB carries one carriageway of a ~27 m deck) | REJ (was a silent-loss accept under REF-2) |
| e4d8, 7bbdb, 599f + 7 BGT 'structure' groups | Rotterdam small decks | not configured | n/a | e4d8 (footway beside Erasmus) and 599f only cross an NWB line (599f folds at kappa 0.88/m); 7bbdb is 13.7 m2; 7 groups have no NWB line at all (BGT-only 'structure' decks) | source data limitation (no own centreline; not road decks per BGT) | not candidates |
Alignment fitting was NOT a cause anywhere. Plan deviation is <= 116 mm in Bergen and 171 mm for the Erasmus NWB
junction kink. Elevation observed 667-1000 permille.

## 3. Design note
compiler/real/DESIGN_BRG3.md. Summary:
- one prism predicate `occupies` (z_prism >= z_ref - gap);
- per-cell carve of occupied approach cells, owned by the prism and declared;
- centreline occupation truncates;
- a free end rejects only at a foreign ELEVATED surface;
- one register with every rule evaluated;
- coverage rule DECK_FOOTPRINT_NOT_OWNED (> 2 % of the replaced elevated footprint not re-owned);
- a blank NL wvk resolves to the deck fit's axis_source;
- Params.cell_ownership=False reproduces REF-2 for fail-first tests.
Preserved unchanged: z(s,t), shared node grid, landing step 0, conform/cut/canonical corners, per-group exact window
gate (reject-only).

## 4. Evidence
- **Diagnostics (M).**
  - Base-builder outputs (HEAD scene code) are cached in base/. scripts/diag.py runs per site:
    - A: production;
    - B: truncation blockers by identity;
    - C: the full register with free ends allowed;
    - D: conflicts ignored, then the exact window gate.
  - Output: diag/bergen_diag.json, diag/rot_diag.json (REF-2 code), diag/*_new.json (BRG-3 code), diag/rot_groups.json
    (all 12 Rotterdam deck groups), diag/rot_dcd5trial*.json.
- **Tests.** compiler/tests/test_brg3.py, 16 tests, OK, together with test_ref2 (8 OK).
  - Fail-first in-suite: each fixture is first run through the REF-2 rule (Params(cell_ownership=False)).
  - REF-2 rejects these, the cell rule accepts them:
    - a tunnel 6 m below (REF-2: CONTACT);
    - an edge sliver building (REF-2: FREE_END). Carved, no top over the building, building untouched, one connected
      strip, terrain cut with area conserved and conformed on the carve edge, deterministic;
    - a centreline building (REF-2: FREE_END). Truncated at s >= 26 m, accepted.
  - The cell rule rejects these:
    - a replaced 24 m deck under an 8 m strip. REF-2 accepts it with > 1000 m2 uncovered; the cell rule rejects it
      with DECK_FOOTPRINT_NOT_OWNED.
  - Rejected by both rules (regression guard):
    - junction end (FREE_END non_group_elevated);
    - building through the deck (CONTACT).
  - Register: lists every code.
  - With no prism present, the output is byte-identical to the REF-2 rule.
- **Real-data regression set** (defined before implementing; outcome = expected?):
  - Nonnekloppen ACCEPT, byte-identical (yes).
  - Floyfjell: expected ACCEPT with carve. Actual: REJ for a deck-row OSM building that the old rule had masked. The
    carve itself passes the window gate in trial D. The expectation was wrong; the real cause is now visible.
  - Nygardstangen V REJ junction (yes).
  - I Venstre REJ overlap (yes).
  - Viad H REJ junction plus tunnel (yes; the approach is now truncated at the portal).
  - Erasmus: REJ with its real causes listed (CONTACT on a deck row; R2-05 behind it).
  - dcd5: expected ACCEPT. Actual: REJ DECK_FOOTPRINT_NOT_OWNED. The REF-2 rule's accept was a silent 81 % deck loss.
  - ge4d8: excluded (not its own centreline).
- **Accepted groups, before -> after (M):**
  - Bergen 1 -> 1 of 11.
  - Rotterdam 0 -> 0 of 2 configured. dcd5 is now evaluated instead of skipped.
  - Total 1 -> 1. No group was accepted by weakening a rule; the tolerance 0.02 was NOT raised for dcd5 (3.0 %).
- **Bergen compile ber1** (frozen code, INT-1 config unchanged):
  - rc 0, so the exact ownership gate passed.
  - 114 s wall / 102 s CPU / 1.79 GB peak RSS (load ~3-6).
  - Release fb70f79dcf28....
  - Every product file is byte-identical to INT-1 Bergen 13a7374dd324...: assets.glb, collision.o3col,
    features.arrow, instances.arrow, ledger, materials, ownership, provenance, visual.glb.
  - manifest.json differs: the refline register and the code digest.
  - Validator: identical in every subcheck (23 failing -> 23, no finding count changed). No category delta in either
    direction.
- **Rotterdam compile rot1** (frozen code, INT-1 config unchanged):
  - rc 0, so the exact gate passed.
  - 794 s CPU, 2.74 GB peak RSS. Wall time INVALID: the job was SIGSTOPped through the coordinator's game-test pauses.
  - Release 47c1765127c8....
  - Every product file is byte-identical to INT-1 Rotterdam 500fce039b94... except manifest.json.
  - Validator: identical in every subcheck (20 failing -> 20). No category delta in either direction.
  - Register:
    - dcd5 is now evaluated (wvk_basis = deck fit axis_source) and rejected with DECK_FOOTPRINT_NOT_OWNED (483 / 594 m2).
    - Erasmus is rejected with CONTACT plus DECK_FOOTPRINT_NOT_OWNED (2.55 %).
- **No regression in other products (M).** In both regions all non-manifest artifacts are byte-identical to INT-1.
  BRG-3 changes only which groups the refline mechanism evaluates and why it rejects them. This matches the
  accepted count being unchanged.
- **Determinism (M).**
  - Bergen ber1 vs ber2: the release digest is identical (fb70f79dcf28...) and all 10 files are byte-identical,
    manifest included. ber2: 130 s wall / 113 s CPU.
  - Rotterdam rot1 vs rot2: the release digest is identical (47c1765127c8...) and all 10 files are byte-identical.
    rot2: 840 s wall / 817 s CPU / 2.73 GB, load around 3, alongside the INT-3 compile.
- **Tests:** test_brg3 + test_ref2, 24 tests OK, run once in frozen/ (the exact compiled code). The full suite was
  NOT run: the coordinator schedule limited long jobs, and the change is confined to refline/integrate.py and
  scene_sites.py.

## 5. Files
- New:
  - compiler/real/DESIGN_BRG3.md
  - compiler/tests/test_brg3.py
  - handoffs/BRG3-{1..4}.md, handoffs/BRG-3-final.md
- Edited:
  - compiler/real/refline/integrate.py:
    - occupies, prism_index;
    - carve_cells, carve_owners;
    - cell_ownership and deck_cover_tol params;
    - truncation / conflicts / mesh / emit changes;
    - one register.
  - compiler/real/refline/scene_sites.py: blank wvk -> deck fit axis_source, wvk_basis.
- NOT edited: ownership_exact.py, validate/, scene.py, scene_no.py, scene_refline.py, the region files.
- Originals are in out/brg3/orig/.

## 6. Residuals (honest)
- 0 additional groups accepted. The mechanism is validated on fixtures, and on real data only through trial D:
  - the Floyfjell carve (362 m2) passes the exact window gate;
  - no carved group ships, because Floyfjell is rejected for its deck-row building.
- The prism predicate is conservative: the triangle's max z against the cell's min z. It may over-carve on steep
  approaches.
- Thresholds are declared, not evidence-based:
  - deck_cover_tol 0.02 (Erasmus 2.55 %, dcd5 deck-outline variant 3.0 %);
  - prism_overlap 0.5 m2 (REF-2).
- Implementation defects seen only in trial gates of groups that stay rejected:
  - conformance onto a foreign deck or tunnel portal floor (386, 374);
  - two vegnett roads made coincident by the cut (376);
  - a pier on contact cells (379).
- Approach widths are INFERRED: Bergen uses the constant NVDB Bredde for 60 m; Erasmus has a 30 m wmax spline
  overshoot.

## 7. Recommendation / continuation
1. Next bridge step: the junction / road-link model for the Nygardstangen connected component (9 Bru: 214, 374, 376,
   377, 379, 381, 383, 386, 420; edges from the register: end-to-end abutments and shared decks).
   - Benefit: up to 9 of the 13 candidates. Every Bergen M2-c landing step and deck-deck overlap in the complex sits
     there (validator landing_crosscheck 12, bridge_carried_road 11).
   - Cost: large, a new model, about 2-3 implementation rounds:
     - chain consecutive Bru with compatible headings into one reference line;
     - for diverges/merges, add junction surfaces (gore polygons) whose boundary rows are shared with each line;
     - treat the component as one ownership unit: all or nothing, which is the correct use of whole-unit rejection.
   - Fix first, because the complex will hit them: the 3 trial-gate defects above (conform onto foreign elevated or
     portal floor, the 376 cut coincidence, the pier on contact cells).
2. Cheaper alternatives, lower benefit:
   - Observed approach widths (NVDB vegbredde / DTM road edges): reduces Floyfjell carving but does not fix its deck
     conflict.
   - Erasmus: R2-05 building-under-deck lineage redesign, plus clamping the deck-width spline to the observed
     ray-cast.
   - dcd5: a multi-carriageway cross-section (several NWB lines), then re-check coverage.
3. Exact continuation:
   - configs: base/*_integrated.json;
   - re-run: scripts/chain.sh (frozen/ = HEAD 7ab66d9 + the BRG-3 files);
   - diagnostics: scripts/diag.py <region> <base pkl> <out> [sites]; refresh the base pkl with
     scripts/cache_base.py when scene code changes.
