# DEMO-10 checkpoint 3 (implementer, opus)

## Done since checkpoint 2
- DESIGN.md section 15 written.
- Triangle cuts: balcony doors above floor 1 use the painted-frame cell; walls are emitted as exact band rectangles
  (cut at openings) with the released triangles clipped only where a band is not a full rectangle. Facade-only run on
  the real release (LOCAL-MEASURED): 1 462 661 generated tris for 354 buildings, of which 232 859 are released
  near-vertical roof-step and steep-roof tris re-materialled; vs the released walls replaced, about +1.15 M.
- F2 area invariant test added (wall pieces + openings == released wall area). test_demo10: 20 pass.
- test_demo2/4/6/7/9 pass (run once after wiring).
- Byte identity with the flag off (new code vs HEAD `git archive`, full demo9 command): IDENTICAL, 408 files
  (`<data>/build/demo10_noflag_{new,head}`).
- First renders (`<data>/out/demo10/renders/try1_*.png`): reads as brick/render blocks with windows, shops,
  balconies, awnings, cornices.

## Running
- Real builds `<data>/out/demo10/{mixed,generated}` (logs `*_build.log`), sequential under the heavy lock.

## Remaining
- Renders: compare10.py (photo | current | mixed | generated) for the 4 DEMO-9 views + side views (cams10.json).
- Iterate on looks if needed; re-run identity at the end if build.py changes; final handoff.

## Checkpoint 4 addendum
- Railings lightened ("bars" = light metal on a warm grey) and chosen per building (family default or any).
- F4 gap found and fixed: plinth/string-course/cornice bands were not mass-probed (a course ran along a fully
  blind party wall). Bands now keep only probe-free parts (`_free_spans`). New test forces every optional element on
  and re-checks F3/F4. test_demo10: 21 pass.
- Final builds queued (mixed, generated, then no-flag re-check vs the HEAD build) in one background job.
- Baseline (no flag, no replacements) build queued: `<data>/build/demo10_baseline_norepl` for the exact tri delta.
