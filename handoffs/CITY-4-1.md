# TASK CITY-4 | checkpoint 1 | 2026-12-17

LOCAL-MEASURED. Design first in CITY-4-design.md. Stage-1 boundary valid, 238.0283475 km²,
one ring. Producer map digest 32ac779f614e852ce6100288e495ec04ccdf096a0d095c8cef3e54e1ef1cfb6a
matched checkout before edits. Both new tests failed as intended against HEAD (stale
production plan and missing parent OSM). Applied F4 alone, 25 tests passed with
-k 'not precut' before changing chunks.py. F3 now shares the temporary unfiltered
cut. No registration, data-root writes, review or commits. Sandbox blocked git info
exclude, verified scratch self-ignore. Two failed shell helper setups were quoting
errors before execution.

LOCAL-MEASURED. Scratch snap.py ran the real DATA-3 planner and snap_edges with
staged OSM, 824 rows, peak 3,392,100 KiB. probe.py found 693 intersecting work boxes
by EPSG 6347 ring, one DEM-empty c+48-48 also lacking lidar. ESTIMATE before void
classification 52.3 core hours, peak 4.39 GiB and zero over. Precuts in progress.
DEDUCED. Check remaining OSM/shore observations before declaring void. Await scope
answer regarding outside halo ownership. No authorized sign-off is available.

DEDUCED continuation. From repo root, D=$HOME/open3dearth-data, P=$D/envs/py/bin/python,
TMPDIR=$PWD/.scratch-city4/tmp, PROJ_NETWORK=OFF, GDAL_NUM_THREADS, OPENBLAS_NUM_THREADS
and OMP_NUM_THREADS all 1. Run serially under nice -n 19 taskset -c 14 prlimit --as=3900000000
with "$P" -IB .scratch-city4/test.py compiler/tests/test_city3.py, verify Fells bytes.
Use .scratch-city4/snapped.json and precuts for harbour and private real-crop checks.
Next fail-first remaining registration and coverage cases, implement, run focused
suites, check public text, report measurements, launch gates and exact commands.
