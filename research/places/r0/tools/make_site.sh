#!/bin/sh
# R0-hitch: a test site that serves the INSTR-5 format-2 Fells tiles with the reader files of THIS checkout (symlinks, so
# an edit in compiler/web/static or compiler/instr/js is live). $1 = new site dir (must not exist).
set -e
SRC=/home/tecnagamer/open3dearth-data/instr5/site
REPO=/home/tecnagamer/Documents/open3dearth
OUT=$1
test -n "$OUT" && test ! -e "$OUT"
mkdir -p "$OUT/instr"
for f in tiles materials vendor credits credits.json LICENSE.txt reader.css index.html; do ln -s "$SRC/$f" "$OUT/$f"; done
for f in reader.js view.js fly.js; do ln -s "$REPO/compiler/web/static/$f" "$OUT/$f"; done
for f in "$SRC"/instr/*; do b=$(basename "$f"); ln -s "$REPO/compiler/instr/js/$b" "$OUT/instr/$b"; done
ln -s "$REPO/research/places/r0/tools/suite.html" "$OUT/suite.html"
mkdir -p /home/tecnagamer/open3dearth-data/r0/plans; ln -s /home/tecnagamer/open3dearth-data/r0/plans "$OUT/plans"
echo "site $OUT"
