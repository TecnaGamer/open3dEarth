#!/usr/bin/env bash
# RUST-2 measurement matrix: each measurement = one process under the shared heavy lock, nice 19, <= 2 threads.
# usage: rust2_matrix.sh <phase> <reps> <release names...>   (phase: python|decision|full)
O=/home/tecnagamer/open3dearth-data/out; PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python
R=/home/tecnagamer/Documents/open3dearth; OUT=$O/rust2/raw
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONHASHSEED=0
phase=$1; reps=$2; shift 2
for n in "$@"; do
  rel=$(ls -d $O/int1/$n/releases/* | head -1)
  for i in $(seq 1 $reps); do
    flock /tmp/o3e-heavy.lock nice -n 19 $PY -I -B $R/tools/native/rust2_gate.py --release $rel --phase $phase --out $OUT/${n}_${phase}_$i.json >/dev/null 2>$OUT/${n}_${phase}_$i.err
    echo "$n $phase $i rc=$?"
  done
done
