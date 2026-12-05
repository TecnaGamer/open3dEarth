# PERF-1 checkpoint 1 (measurement engineer, Sonnet 5.5)

Done: frozen copy of git HEAD d92a2a9d3647be828548ceb7c3c658c26f46c1f2 `compiler/` at
/home/tecnagamer/open3dearth-data/out/perf1/frozen (code_digest sha256:641ce450...fcca; m3v assets digest sha256:88fc8863...;
refline digest sha256:cb181f76...). Tools in tools/perf/: env.sh, perf_hooks.py (exclusive wall/CPU/RSS per stage),
run_region.py (modes plain|hooks|cprofile|tracemalloc), make_inputs.py (crop/instances configs, 1-changed-input data roots),
run_matrix.sh (sequence). py-spy 0.4.3 is already installed (no installs made). No parallelism exists in the compiler
(grep multiprocessing/threads: none), so scaling = crop series (25/50/100 % area), not threads.
Dev run (Bergen tin, hooks, ~105 s, 1.8 GB RSS): partition_core 28 s, terrain adaptive field+TIN ~30 s, ownership gate 11.6 s,
CAS/fsync build dispatch 6.8 s wall vs 2.2 s CPU, visual glb 4.9 s. cProfile: shapely wrappers (GEOS) dominate.
Running: `tools/perf/run_matrix.sh ber; ... rot` in background, log out/perf1/matrix.log, raw JSON out/perf1/raw/*.json,
spy raw out/perf1/spy/*.raw, pstats out/perf1/prof/*.pstats.
Remaining: wait for the matrix, write tools/perf/analyze.py (spy leaf-lib split, cProfile classification, tables), write
handoffs/PERF-1-final.md. Open: synthetic 4x test not done (crop series only, extrapolation = ESTIMATE).
