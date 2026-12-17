# TASK CITY-4 | designer + implementer | checkpoint 4

LOCAL-MEASURED. See CITY-4-verification.md for the updated commands and
full table. Initial real smoke succeeded, 18 sections, 124.75 s from
compile to store, peak 1,511,084 KiB. Full partition measured 131 outside,
0 void, 3 water_only, 690 active. The third qualifying box c+48-56 had
6,773 raw samples. Two additional straddlers c+56-56 and c+56-48 have
zero usable terrain. Each confirmed by actual chunk precut, shore cells,
OSM readers and corrected_dtm. Notified coordinator. WEB-2 10 passes.

DEDUCED. The remaining conflicts have the same terrain prerequisite,
not a regression to patch. Per current authority neither straddler can
be excluded. One has highways, a pier and uncovered area. Do not change
the eligibility rule as a side effect of diagnosing the build. The named
preflight must refuse. No new sign-off, data-root writes or commits.

LOCAL-MEASURED. First expanded CITY-3 rerun had 46 passes and six
fixture errors passing None as config. Corrected the tests to use
city.DEFAULT. Added stale pin, gap, hole and restoration cases plus
a new tools/city_smoke.py diagnostic. DEDUCED continuation. Finish
WEB-3 and reader process first. Serially run .scratch-city4/edge-inside.py
and final-smoke.py with data root and a fresh diagnostic subdirectory
name for the latter. This rechecks the adapter and store with the final
ownership rows. Run fells_adapter.py, fells.py, release and city/web
suites, scratch site suites. Recheck text, diff, verification note and
open blockers. Keep the scratch crop registry clearly unreviewed.

LOCAL-MEASURED. Final smoke passed with 690 active owners, 131 outside,
129.37 s, 1,510,972 KiB peak, 18 verified sections. All 22 files in
the separate Fells adapter comparison were byte-identical. Final suites
465 passed, one skipped, one expected failure. Both straddlers have
full water within the city intersection. See CITY-4-verification.md
for the full evidence and commands. No further rule change assumed.
