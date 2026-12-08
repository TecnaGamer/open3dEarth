# DEMO-29-2 checkpoint

Done: design note DEMO-29-1; test_demo29.py (19 tests) fail-first on HEAD (18 errors, the bad-value test passes on
HEAD because HEAD refuses unknown facts; log `<data>/build/demo29_bytes/logs/failfirst_head.log`); facade.py
implementation (arches, oriels, balcony bays middle/door + run + round + light slab, frame by name, ground band);
all 19 pass. Fixture renders `<data>/demo29/work/fixture_{canted,round}.png` look right (arches, spandrels, oriels).
HEAD baseline build with demo27 inputs done: `<data>/build/demo29_bytes/head/out` (+ head.log, rc 0, ~6.5 min).

Remaining: regression tests 10/12/19/20/23/28; new-code A/B build with demo27 obs (byte identity); DESIGN.md 15.4;
demo29 observation file (make_obs.py in `<data>/demo29/scripts`); demo29 build + check; renders beside photos;
final handoff.

Build helper: session scratchpad `demo29_build.sh <src> <out> <obs> <log> [--no-zip]` (flock, nice 19, 2 threads,
prlimit 8 GB, demo27 flag set + --daylight, level o3e_rotterdam_demo29).
