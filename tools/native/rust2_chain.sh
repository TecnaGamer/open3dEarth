#!/usr/bin/env bash
# RUST-2 queue (all steps under the shared heavy lock; one process each)
R=/home/tecnagamer/Documents/open3dearth/tools/native
O=/home/tecnagamer/open3dearth-data/out; PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 GDAL_NUM_THREADS=2 PYTHONHASHSEED=0
for rel in ber_int rot_kerbs rot_int; do
  $R/rust2_matrix.sh python 2 $rel
  $R/rust2_matrix.sh decision 2 $rel
done
$R/rust2_matrix.sh full 1 ber_int rot_kerbs rot_int
echo GATE_DONE
# profile of the integrated compiler (hooks mode, frozen int1 code, fresh out dir, cold)
F=$O/int1/frozen; PR=$O/rust2/prof; mkdir -p $PR
for n in ber rot; do
  rm -rf $PR/${n}_out
  flock /tmp/o3e-heavy.lock nice -n 19 env PYTHONPATH=$F $PY -B $F/tools/perf/run_region.py --code $F --raw $PR --cmd compile --mode hooks --tag ${n}_int_hooks \
     --region $O/int1/regions/$( [ $n = ber ] && echo bergen || echo rotterdam )_slice1_integrated.json --out $PR/${n}_out > $PR/${n}.log 2>&1
  echo "prof $n rc=$?"
done
echo ALLDONE
