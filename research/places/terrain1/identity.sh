#!/bin/sh
# TERRAIN-1/5 identity: flag off (no ops, no terrain_sculpt) -> product files byte-identical to a clean `git archive HEAD` copy.
# usage: sh identity.sh <scratch dir>; compiles Fells pier1 and rotterdam_slice1 twice (HEAD copy, working tree); one at a time, nice.
set -e
T=$1; D=$HOME/open3dearth-data; PY=$D/envs/py/bin/python; R=$HOME/Documents/open3dearth
rm -rf "$T"; mkdir -p "$T/head"; cd "$R"; git archive HEAD | tar -x -C "$T/head"
for reg in fellspoint_place3_pier1 rotterdam_slice1; do
  for who in head new; do
    [ $who = head ] && CWD=$T/head || CWD=$R
    cd "$CWD"
    nice $PY -B -m compiler compile-region --region compiler/real/regions/$reg.json --out $T/out_${who}_$reg --data-root $D > $T/${who}_$reg.log 2>&1
  done
  A=$(ls -d $T/out_head_$reg/releases/*); B=$(ls -d $T/out_new_$reg/releases/*)
  echo "case $reg: head release $(basename $A | cut -c1-16) new release $(basename $B | cut -c1-16)"
  # TERRAIN-5: the file SETS are compared both ways (a product that exists only in the new release is a difference, not silence)
  (cd "$A" && find . -type f | sort) > $T/files_head_$reg.txt; (cd "$B" && find . -type f | sort) > $T/files_new_$reg.txt
  if cmp -s $T/files_head_$reg.txt $T/files_new_$reg.txt; then echo "  file sets equal ($(wc -l < $T/files_head_$reg.txt) files)"; else echo "  FILE SETS DIFFER:"; diff $T/files_head_$reg.txt $T/files_new_$reg.txt | sed 's/^/    /'; fi
  for f in $(cat $T/files_head_$reg.txt $T/files_new_$reg.txt | sort -u); do
    if [ -f "$A/$f" ] && [ -f "$B/$f" ]; then if cmp -s "$A/$f" "$B/$f"; then echo "  same     $f"; else echo "  DIFFERS  $f"; fi; else echo "  ONLY-IN-ONE $f"; fi
  done
done
