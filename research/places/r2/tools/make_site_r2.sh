#!/bin/sh
# One argument stages a metadata fixture. Both facade transports require the ABI 4 module.
set -eu
[ "$#" -eq 1 ] || [ "$#" -eq 2 ] || { echo "usage: $0 NEW_SITE [WASM]" >&2; exit 2; }
out=${1:?}
if [ "$#" -eq 2 ]; then
    wasm=$(realpath -e -- "$2")
    [ -f "$wasm" ] || { echo "not a file: $wasm" >&2; exit 2; }
fi
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../../../.." && pwd)
data=${O3E_DATA_ROOT:-"$HOME/open3dearth-data"}
src=$data/instr5/site
root=$data/r2
case "$out" in
    "$root"/*) name=${out#"$root"/} ;;
    *) echo "expected a direct child of $root" >&2; exit 2 ;;
esac
case "$name" in ''|.|..|*/*|run.log) exit 2 ;; esac
[ ! -L "$root" ] && [ ! -L "$root/run.log" ] || exit 2
mkdir -p -- "$root"
cd -P -- "$root"
[ "$PWD" = "$(realpath -- "$data")/r2" ] || exit 2
out=./$name
mkdir -- "$out"  # exclusive, including dangling symlinks
trap 'rm -rf -- "$out"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$out/instr"
link() {
    [ -e "$1" ] || { echo "missing $1" >&2; exit 1; }
    ln -s "$1" "$2"
}
for f in tiles materials vendor credits credits.json LICENSE.txt reader.css index.html; do link "$src/$f" "$out/$f"; done
for f in reader.js view.js fly.js; do link "$repo/compiler/web/static/$f" "$out/$f"; done
# Do not inherit obsolete modules from the reference site.
for f in tile_worker.mjs o3i_read.mjs geo2_decode.mjs geom_decode.mjs geom_l0.mjs \
         core_worker.mjs core_glue.mjs classic.mjs facade_tables.json; do
    link "$repo/compiler/instr/js/$f" "$out/instr/$f"
done
if [ "$#" -eq 2 ]; then
    link "$wasm" "$out/instr/o3e_reader.wasm"
fi
link "$repo/research/places/r0/tools/suite.html" "$out/suite.html"
mkdir -p "$data/r0/plans"
link "$data/r0/plans" "$out/plans"
(
    cd "$repo"
    date -u '+%FT%TZ site setup'
    git rev-parse HEAD
    git status --short
    sha256sum compiler/web/static/reader.js compiler/web/static/fly.js compiler/instr/js/tile_worker.mjs
    if [ "$#" -eq 2 ]; then sha256sum compiler/instr/js/core_glue.mjs compiler/instr/js/core_worker.mjs "$wasm"; fi
) >> run.log
trap - EXIT HUP INT TERM
echo "R2 site $root/$name"
