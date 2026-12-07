# DEMO-2 checkpoint 2 (code + synthetic tests green; real build next)

## Done
- Design note: compiler/adapters/beamng/DESIGN.md.
- Code: compiler/adapters/beamng/{__init__,release,mesh,dae,level,route,check,replace,build,run}.py,
  routes/rotterdam_demo2.json (NWB wegvak IDs only; 12 segments Veerkade..Zalmhaven, ~745 m, legal one-way directions).
- Tests: compiler/tests/test_demo2.py, 13 tests OK (LOCAL-MEASURED 1.1 s). Run with
  `-m unittest discover -s compiler/tests -t . -p test_demo2.py` (`-I` drops cwd, so dotted names fail).
- Import note: `compiler/adapters.py` owns `compiler.adapters`; no `compiler/adapters/__init__.py` is created (it
  would shadow the module); package is imported as top-level `beamng` with compiler/adapters on sys.path.
- Coordinator notes handled in code: README next to package (target 0.40.6), demo4 replacement hook (replace.py,
  `--replacements <out>/demo4/index.json`), not used for the first package.

## Next (exact continuation)
1. Build: `cd <repo>; O3E_... nice -n 19 timeout 3600 flock /tmp/o3e-heavy.lock <py> -I -B compiler/adapters/beamng/run.py build
   --release <reg4 rot release> --out /home/tecnagamer/open3dearth-data/out/demo2 --materials <data>/raw/materials`
2. Inspect check_report.json; report gaps/steps as route defects (do not fix geometry).
3. DESIGN.md: add section 10 (replacement contract) + import note; final handoff DEMO-2-final.md.
