# R2-CITY-PREREQ-1 (final checkpoint)

TASK: R2-CITY-PREREQ | DESIGNER | Fable 5.2 | 2026-12-17, about 2:40 AM EST

## Done
- Design note written: research/places/r2/R2-CITY_PREREQ_NOTE.md (399 lines). No code, no commit, nothing else edited.
- Read: R2-56_PLAN sections 7-15, reviews/O3E-BNG-01.md (all), compiler/web/stream.py (all), build.py:960-1340,
  chunks.py:48-62, 173-251, 358-372, 738-1050, 1216-1494, 1553-1613, city/__init__.py:280-341, city/baltimore.json,
  __main__.py:100-175, objects5.py, geoms.py, store.py, scan.py:584-596, instr/container.py:1-60,
  instr/js/tile_worker.mjs:55-110, reader.js (lines cited in the note), native/o3e-reader/src/tile.rs:40-110 (read only).

## Evidence
- Reviewer claims confirmed by source read: city writer still GLB + packs + INSTR-3 framed files; disk admission
  4,000 + 60,000 MiB with no in-flight reservation and no stitch guard; build id does not cover node bounds, children,
  origins or frames; worker and core take no expected x, y; reader failures terminal.
- Reviewer claims NOT rerun by me: the file + root swap replay, the 33/33 shared objects, the triangle inventory.
- LOCAL-MEASURED here: /home free 469,181,407,232 B (2:00 AM EST); ops replay (toy log passes full window, two
  OPS_OUTSIDE_REGION on the east half), run at nice 19 on core 15.
- New findings (not in the review): (1) no single-tile writer exists on the Fells path, it is three batch passes;
  (2) version_lock puts HEAD and all compiler/web, static JS and instr file digests in the plan digest, so any commit
  during the city build makes resume refuse the job table; (3) when disk admission fails run_jobs waits forever
  instead of stopping; (4) chunk stores are format-neutral, the format is chosen at stitch time.

## Assumptions
- Frames stay as manifest placement data (option b), not rewritten into records. Fallback named in the note.
- Layout-2 bake stays valid under a rigid frame: HYPOTHESIS, to be shown by the fixture.
- Numeric limits (2 GB stitch RSS, reservation factor 1.5, guard band, retry timings) are ESTIMATE/HYPOTHESIS.

## Open questions
- Owner: floor unit (100 GB or 100 GiB); does the 250 GB data-root cap still apply; is reader retry part of
  "reader ready" (O1); may the chunk phase start before the stitch-side slices are done.
- Coordinator: is a second pinned checkout for the city run acceptable; does R2-6e (FEAT) need data the chunk stores
  do not hold (if so stores built earlier are incomplete); who owns the reader.js queue after R2-6d.

## Failed attempts
- None. First reader.js line cites were off by about 30 lines; corrected by grep before hand-back.

## Remaining steps
- Independent review of the note (different model family), then dispatch C-0 and C-2a first.

## Exact continuation
- Start with note section 10 (slice table) and section 11 (order). C-0 and C-2a touch only compiler/web/city,
  chunks.py run_jobs/build_run and a new diskbudget.py; they do not conflict with track P files.
