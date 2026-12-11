# SPEED-1 checkpoint 1 (paused by coordinator before any compute)
Done: read AGENTS.md, ROADMAP Phase 2; found chain (data root build/tmp/ground11/run11.sh, chain.sh); wrote harness
<data root>/build/tmp/speed1/chain.py (cold chain into out/speed1: compile, remap, pav, roof, build, check --obstruction, check --zip;
per-stage wall/user/sys/peak RSS via wait4; optional `spy` mode = py-spy record 50 Hz, raw folded output per stage). All caches live inside the out dir (out/<name>/compile/cache), derived outputs redirected to out/<name>/derived, so cold and isolated; read-only inputs shared (lidar frame.npz, DEM crops, ground8 release, materials).
Region area: bbox 500 m x 750 m = 0.375 km2 (DEDUCED from region json).
Not started: no compute processes were launched (no pids to stop). Machine at pause: load ~1.7, /home 340 GB free.
Remaining: (A) flock -w 1800 /tmp/o3e-heavy.lock env OPENBLAS_NUM_THREADS=2 python3 chain.py speed1 ; (B) same with name speed1p and arg spy; harness is untested (check remap/roof arg order against run11.sh); (C) analyse, write research/places/speed1/REPORT.md and handoffs/SPEED-1-final.md; python3 tools/check_public_text.py.
Note: acquire/derive (LAZ to DEM/lidar_surface/frame.npz) is not in the chain; inputs are pre-derived. The det second build is excluded.
