#!/bin/sh
# restart the toy editor server on a fresh layer and drive it (EDIT-11). Needs $D/edit11toy (see HOWTO in DESIGN_NOTES.md).
D=$HOME/open3dearth-data; PY=$D/envs/py/bin/python; R=$HOME/Documents/open3dearth; cd $R
[ -f $D/edit11toy/serve.pid ] && kill $(cat $D/edit11toy/serve.pid) 2>/dev/null; sleep 1
rm -rf $D/edit11toy/my.ops.jsonl $D/edit11toy/out/_ui_compile research/places/edit11/toy
nohup nice $PY -B -m compiler ops serve --region $D/edit11toy/toy/o3e_toy.region.json --layer $D/edit11toy/my.ops.jsonl --out $D/edit11toy/out --data-root $D/edit11toy --denylist $D/private/denylist.json --three-dir $D/cache/three-0.147.0 --author tester > $D/edit11toy/serve.log 2>&1 &
echo $! > $D/edit11toy/serve.pid; sleep 4
URL=$(head -1 $D/edit11toy/serve.log | sed 's/.*: //')
timeout 500 nice node research/places/edit11/drive.mjs "$URL" research/places/edit11/toy toy 9334 > /tmp/o11toy.json 2>&1
kill $(cat $D/edit11toy/serve.pid) 2>/dev/null
