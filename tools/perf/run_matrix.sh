#!/usr/bin/env bash
# PERF-1 measurement matrix (sequential, niced, flock-serialised). Re-runnable: tags are overwritten.
# usage: run_matrix.sh <rot|ber> [stage ...]   stages: cold1 cold2 reb hooks cprof spy tm val pkg variants
source /home/tecnagamer/Documents/open3dearth/tools/perf/env.sh
cd /home/tecnagamer/Documents/open3dearth
R=$1; shift; STAGES=${*:-"cold1 reb hooks val pkg cold2 cprof spy tm variants"}
if [ $R = rot ]; then N=rotterdam; else N=bergen; fi
REG=compiler/real/regions/${N}_slice1_tin.json
B=$O/builds; mkdir -p $B $O/spy $O/prof
for s in $STAGES; do
 echo "== $R $s $(date +%T) load $(cut -d' ' -f1-3 /proc/loadavg)"
 case $s in
  cold1) rm -rf $B/${R}_cold; heavy --cmd compile --mode plain --tag ${R}_cold_plain1 --region $REG --out $B/${R}_cold;;
  cold2) rm -rf $B/${R}_cold2; heavy --cmd compile --mode plain --tag ${R}_cold_plain2 --region $REG --out $B/${R}_cold2; rm -rf $B/${R}_cold2;;
  reb)
    heavy --cmd compile --mode plain --tag ${R}_rebuild0 --region $REG --out $B/${R}_cold
    heavy --cmd verify --mode plain --tag ${R}_verify_region --region $REG --out $B/${R}_cold
    heavy --cmd compile --mode hooks --tag ${R}_rebuild0_hooks --region $REG --out $B/${R}_cold
    rm -rf $B/${R}_r1; cp -a $B/${R}_cold $B/${R}_r1
    heavy --cmd compile --mode hooks --tag ${R}_rebuild1_drop_hooks --region $REG --out $B/${R}_r1 --data-root $O/data_mod_$R
    rm -rf $B/${R}_r1; cp -a $B/${R}_cold $B/${R}_r1
    heavy --cmd compile --mode plain --tag ${R}_rebuild1_touch --region $REG --out $B/${R}_r1 --data-root $O/data_mod_${R}_touch
    rm -rf $B/${R}_r1;;
  hooks) rm -rf $B/${R}_h; heavy --cmd compile --mode hooks --tag ${R}_cold_hooks --region $REG --out $B/${R}_h; rm -rf $B/${R}_h;;
  cprof) rm -rf $B/${R}_c; heavy --cmd compile --mode cprofile --tag ${R}_cold_cprofile --region $REG --out $B/${R}_c --prof-dir $O/prof; rm -rf $B/${R}_c;;
  spy) rm -rf $B/${R}_s; flock /tmp/o3e-heavy.lock nice -n 19 env PYTHONPATH=$FROZEN py-spy record -r 100 --native -f raw -o $O/spy/${R}_cold.raw -- $PY -B tools/perf/run_region.py --code $FROZEN --raw $RAW --cmd compile --mode plain --tag ${R}_cold_spy --region $REG --out $B/${R}_s; rm -rf $B/${R}_s;;
  tm) rm -rf $B/${R}_t; heavy --cmd compile --mode tracemalloc --tag ${R}_cold_tracemalloc --region $REG --out $B/${R}_t; rm -rf $B/${R}_t;;
  val)
    heavy --cmd validate --mode plain --tag ${R}_validate --release $(ls -d $B/${R}_cold/releases/* | head -1)
    heavy --cmd validate --mode cprofile --tag ${R}_validate_cprofile --release $(ls -d $B/${R}_cold/releases/* | head -1) --prof-dir $O/prof;;
  pkg)
    for L in 3 19; do rm -rf $B/${R}_pkg$L; heavy --cmd package --mode plain --tag ${R}_package_L$L --release $(ls -d $B/${R}_cold/releases/* | head -1) --out $B/${R}_pkg$L --level $L; done
    rm -rf $B/${R}_unpk; heavy --cmd unpack --mode plain --tag ${R}_unpack_L19 --release $B/${R}_pkg19 --out $B/${R}_unpk; rm -rf $B/${R}_unpk
    du -sb $B/${R}_cold/releases/* $B/${R}_pkg3 $B/${R}_pkg19 > $RAW/${R}_package_sizes.txt 2>&1;;
  variants)
    case $R in rot) RL=compiler/real/regions/rotterdam_slice1_refline.json;; ber) RL=compiler/real/regions/bergen_slice1_refline.json;; esac
    for v in a25 a50 inst; do rm -rf $B/${R}_v; DR=/home/tecnagamer/open3dearth-data; [ $v != inst ] && DR=$O/regions/data_crop_${N}_$v
      heavy --cmd compile --mode hooks --tag ${R}_var_$v --region $O/regions/${N}_tin_$v.json --out $B/${R}_v --data-root $DR; rm -rf $B/${R}_v; done
    rm -rf $B/${R}_v; heavy --cmd compile --mode hooks --tag ${R}_var_refline --region $RL --out $B/${R}_v; rm -rf $B/${R}_v;;
 esac
done
echo "== $R done $(date +%T)"
