#!/bin/sh
# EDIT-11 identity check: flag/ops off (and an /1-only ops layer) -> product files byte-identical to a clean `git archive HEAD` copy.
# usage: sh identity.sh <scratch dir>   (compiles the toy twice per case; under nice; one at a time)
set -e
T=$1; D=$HOME/open3dearth-data; PY=$D/envs/py/bin/python; R=$HOME/Documents/open3dearth
rm -rf "$T"; mkdir -p "$T/head"; cd "$R"; git archive HEAD | tar -x -C "$T/head"
REG=$D/edit11toy/toy/o3e_toy.region.json
for who in head new; do
  [ $who = head ] && CWD=$T/head || CWD=$R
  cd "$CWD"
  nice $PY -B -m compiler compile-region --region $REG --out $T/out_${who}_plain --data-root $D/edit11toy > $T/${who}_plain.log 2>&1
  # an o3e.ops/1 layer (toy edit set) pinned into the region, flag off
  nice $PY -B -c "
import json,sys
from pathlib import Path
from compiler.ops import cli, toy
f=Path('$T/${who}.ops.jsonl'); f.write_bytes(toy.toy_ops())
region,side,_=cli.pin_region(json.loads(Path('$REG').read_bytes()), f, Path('$D/edit11toy'))
Path(str(f)+'.provenance.json').write_text(json.dumps(side,sort_keys=True))
Path('$T/${who}.region.json').write_text(json.dumps(region,sort_keys=True))
"
  nice $PY -B -m compiler compile-region --region $T/${who}.region.json --out $T/out_${who}_ops --data-root $D/edit11toy > $T/${who}_ops.log 2>&1
done
cd "$R"
for c in plain ops; do
  A=$(ls -d $T/out_head_$c/releases/*); B=$(ls -d $T/out_new_$c/releases/*)
  echo "case $c: head release $(basename $A | cut -c1-16) new release $(basename $B | cut -c1-16)"
  for f in $(ls $A); do
    if [ -f "$A/$f" ]; then if cmp -s "$A/$f" "$B/$f"; then echo "  same     $f"; else echo "  DIFFERS  $f"; fi; fi
  done
done
