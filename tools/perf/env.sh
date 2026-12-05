# PERF-1 common environment (source me). Frozen copy of HEAD compiler/, 2 threads max, niced, serialised by the heavy lock.
export O=/home/tecnagamer/open3dearth-data/out/perf1
export PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python
export FROZEN=$O/frozen RAW=$O/raw
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 GDAL_NUM_THREADS=2 PYTHONHASHSEED=0
# usage: heavy <args to run_region.py>
heavy() { flock /tmp/o3e-heavy.lock nice -n 19 env PYTHONPATH=$FROZEN $PY -B /home/tecnagamer/Documents/open3dearth/tools/perf/run_region.py --code $FROZEN --raw $RAW "$@"; }
