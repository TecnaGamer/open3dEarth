# DEMO-30-FIX final (implementer, opus). Nothing committed.

Scope: the six findings of `reviews/DEMO-REV2-codex.md`. This is the second repair round, so each finding was
traced to a rule that had been applied per call site, and replaced by one mechanism. The design note (written
before the code) and checkpoints are in `handoffs/DEMO-30-FIX-1.md`. The rules are recorded in adapter `DESIGN.md`
section 20.

## Findings: all six are real (checked in the code; the fail-first run below measures them)
| # | Finding | Evidence | Root rule now |
|---|---|---|---|
| 1 | OPEN fact citing a PRIVATE source | `ids` (`city:...`) were never tied to the class | `facade.fact_class`: the most restrictive of the fact's class, its licence text and every cited source (`ids` `<key>:`; `wall:` is the release). An undeclared key or a text without positive evidence of an open licence is not OPEN. The effective class goes into the report, layouts and credits; open-only keeps OPEN only. |
| 2 | Lane distance measured to samples | 0.25 m lane samples; triangles sampled on a 0.1 m grid; furniture used the same | `check.LaneEnvelope`: exact planar distance to the lane **polyline**. Each triangle is tested exactly: edges clipped to the height band, the cross-sections at the band levels, and the interior. The height band per segment is [min floor + lo, max floor + hi]. This is a superset of the old region; the old end-sample exclusion is gone. Used by `route_obstruction` (package check, build, furniture gate, lidar G7), the facade `LaneGuard` (same margins, on emitted triangles) and furniture `lane_d`. |
| 3 | Band storeys ignore oriels | oriel exclusion was an argument only some paths passed | Wall state: the oriels admitted on a wall (`_ori`, `_behind_oriel`) are seen by punched windows, band cells and balcony runs. The bodies admitted on a wall (`_occ`) are checked inside `_admit`. |
| 4 | Narrow, deep canted oriel self-intersects | layout clamps the depth; `check_layout` did not | One layout schema: a canted oriel's front (width - 2 x depth) must be >= 0.6 m, the same rule as at layout time. |
| 5 | Non-string `source` crashes credits | `not f.get("source")` was truthiness only | One observation schema (`_check_fact_record`): known keys only, source non-empty text, label text, ids a list of text, licence and attribution text, source records text or objects. One layout schema (`check_layout`/`_check_element`): the type and range of every field the builder reads. Generated records are validated too. |
| 6 | Rounding after the headroom check | `_layout` rounded after every decision | One decision, `Facades._admit`, for every protruding element (oriel, balcony, awning, band except the plinth). It runs on the **rounded** record and on the triangles the builder's own `_emit` makes from it, in this order: exact headroom per emitted triangle, occupancy, F4 probes, lane. z0 is taken as stored. A lifted drawn awning is stored at the 0.1 mm value that passes. Supplied layouts (`generate(layouts=...)`) go through the same decision in the builder, which closes the DEMO-23-FIX residual. |

Nothing was weakened: thresholds and existing checks are unchanged. I did not edit `ownership_exact.py` or
`validate/policy.py`.

Two notes on where the new rules are looser or tighter than the old proxies:
- **Lane guard.** It now tests the element's actual triangles. Two kinds of old sample point were not on the
  geometry: the box corners of a canted or round oriel, and the rail corner 3 cm off the slab end. A canted oriel
  can therefore now pass where only its bounding-box corner came within 1.25 m of the lane.
- **Headroom.** The old proxies were wider or lower than the geometry:
  - French balconies were judged 8 cm below their real slab.
  - Round shapes were judged over their bounding rectangle.
  - The valance was judged over a 5 cm strip.

  Decisions are now taken on the real geometry, with the same 2.5 m.

## Tests (LOCAL-MEASURED)
- **`test_demo30.py`: 13 tests.**
  - On HEAD (git archive of `compiler/` in `<data>/build/demo30_head`): 11 failures and 1 error
    (`<data>/build/demo30_logs/failfirst_head.log`).
  - The control that passes on HEAD is the dense-sampling property test on random triangles.
  - Whole-invariant tests cover several fact combinations, checked on the builder's emitted extents:
    - headroom on a 5 cm grid;
    - no two bodies of one wall overlap;
    - no opening behind an oriel.
  - On HEAD these tests also found a case the review did not name: a balcony run on the storey above an oriel cut
    through the oriel cap.
- **All requested suites pass on the final tree:** 2, 6, 7, 9, 10, 12, 13, 14, 19, 20, 22, 23, 28, 29, 30.
  - Logs: `all1.log`, then `r5.log` for 9, 13, 14 and 30 after the last code change.
- **Test fixture edits (not weakenings).** In `test_demo23.py`:
  - Materials `"x"`, `fascia_x` and drawn `awning_white` became real atlas cells. The builder could never emit those
    names, and decisions now use emitted geometry.
  - `f._occ = []` was added between two placements on the same fake wall: the first balcony occupies the cell.

## demo30 build and diff against demo29 (LOCAL-MEASURED)
**Build.**
- Output: `<data>/build/demo30`, exit 0, with the demo29 flags. The command is in
  `<data>/build/demo30_logs/scripts/build30.sh`.
- Level name kept as `o3e_rotterdam_demo29` so the diff is about content only.
- References OK; route pass.

**The stricter lane check reports no hits:**
- package obstruction: 0 hits;
- facades: 0 hits;
- furniture: 0 hits.

**Licence counts on the demo29 observation file are identical on HEAD and on the final tree:**
- open-only: 482 OPEN kept, 110 dropped, sources bag/mapillary/osm;
- not open-only: 482 OPEN + 110 PRIVATE.

**Package:** 179 files each. 13 tile DAEs differ (the tiles holding the changed facades); every other file is
byte-identical.

**Facade layouts:** 21 of 354 buildings differ. Every difference:
- **Drawn awnings, 101 changed in height on 20 buildings:**
  - Change range: -3.4 mm to +0.1 mm.
  - Cause: the lift is now computed on the emitted sheet and valance, not the conservative model, and is stored at
    the passing 0.1 mm value.
  - Independent check (1 cm grid on the emitted underside, not using `_headroom`):
    - **demo29 had 10 awnings at 2.49995-2.49999 m.** This is finding 6 in real data.
    - demo30: 0 elements below 2.5 m; minimum 2.50000.
- **+1 awning on 02502** (u -66.12..-64.52). It now needs a lift of 0.2 m or less, so it is raised, not dropped.
  Clearance 2.50008 m.
- **+1 French balcony with its balcony door on 02421, storey 1** (one window becomes a balcony door). Its real slab
  is 2.569 m clear (independent check). The old rule judged a slab 8 cm lower and dropped it.

**Reports:**
- Counts that follow from the layout changes: balconies 6417->6418, balcony_doors +1, windows -1, awnings
  316->317, skipped awning_low -1, awning_raised +1, balcony_low -1, facade triangles +34 (also visual_tris and the
  README count lines).
- `candidates` now counts every triangle in the lane corridor, all tested exactly:
  - package check 23186 -> 25187;
  - facade gate 70 -> 2821;
  - furniture 609, unchanged.
- One furniture `lane_dist_m` is 0.01 m smaller (distance to the polyline). No furniture placement changed.
- Unchanged: `route.json`, `cameras.json` and every other report value.

Logs and the comparison: `<data>/build/demo30_logs/{diff_rq.txt, cmp.txt, indep.txt}`, scripts in `.../scripts/`.

## Caveats and open points
- Occupancy is per wall, using wall-frame boxes. Bodies on two different walls meeting at an inner corner are not
  tested against each other (F4 mass probes partly cover this).
- Box overlap equals true contact only because every occupying body starts at the wall (DEDUCED).
- `fact_class` treats an `ids` prefix as a source citation. A citation written only in free text is not parsed, and
  an id without `:` is not treated as a citation.
- The new schemas refuse unknown fact keys, element fields and building-record keys (fail closed). The current
  demo29 file passes.
- I did not measure the facade generation time separately; the build finished normally.
- No in-game check. No independent review of this round yet; the reviewer family should differ.

**Files.**
- Repo (uncommitted):
  - `compiler/adapters/beamng/{check.py, facade.py, furniture.py, DESIGN.md}`;
  - `compiler/tests/test_demo30.py` (new), `compiler/tests/test_demo23.py` (fixtures);
  - `handoffs/DEMO-30-FIX-{1,final}.md`.
- Data:
  - `<data>/build/demo30` (800 MB);
  - `<data>/build/demo30_head` (5 MB);
  - `<data>/build/demo30_logs`.

**Shared PC.** nice 19, 2 threads, prlimit 8 GB, heavy steps under the flock with a timeout. Only my own processes
were touched.
