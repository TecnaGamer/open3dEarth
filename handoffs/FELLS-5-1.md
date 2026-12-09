# FELLS-5 checkpoint 1 (2026-12-08)

Done: waterfront.py (new), road.py overrides + measured colours + varied textures, build.py/run.py `--waterfront`,
test_fells5.py (11 OK; fail-first on HEAD: import error; HEAD + waterfront.py only: 5 failures, 2 errors),
DESIGN_FELLS5.md. Data file: `<data>/derived/fells5_waterfront_2026-12-08/waterfront.json` (PRIVATE). Scripts and
logs: `<data>/build/tmp/fells5/` (run_fells5.sh, s1_spec.py data file, s4_colours.py colours, s5_swatch.py).
Before/after builds `<data>/out/fells5_{before,after}`: exit 0, check --obstruction exit 0 (first after build).
In progress: rebuild after (colours), place3 build, renders, identity pair (HEAD vs mine; fells_head and rot_head
done or running, "mine" side still to run with the final code: `run_fells5.sh ident` re-runs both).
Open: final handoff FELLS-5-final.md.
