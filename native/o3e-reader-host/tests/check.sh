#!/usr/bin/env bash
# Exclusive scratch Cargo target. No writes to the archive or input sites.
# With --synthetic no archive is needed: the made-up site replaces Fells, and
# only the frozen Fells digests and the ABI probe are left out.
set -euo pipefail
tests=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$tests/../../.." && pwd)
scratch=$(mktemp -d -t o3e-host.XXXXXXXX)
scratch=$(cd "$scratch" && pwd)
trap 'rm -rf -- "$scratch"' EXIT
export TMPDIR="$scratch"
CARGO_TARGET_DIR=$(realpath -m "${CARGO_TARGET_DIR:-$scratch/target}")
export CARGO_TARGET_DIR
run=(nice -n 19 taskset -c "${O3E_TEST_CPU:-15}")
py=("${run[@]}" "${PYTHON:-python3}" -I -B)
uptime
df -h /home "$scratch"
for kind in level chunk; do
    mkdir "$scratch/$kind"
    flags=()
    if [[ $kind == chunk ]]; then flags=(--chunk-frame); fi
    "${py[@]}" "$repo/compiler/tests/synthetic_site.py" "$scratch/$kind/site" \
        --truth "$scratch/$kind/truth.json" "${flags[@]}"
done
export O3E_SYNTHETIC="$scratch/level:$scratch/chunk"
synthetic=0
if [[ ${1-} == --synthetic ]]; then
    synthetic=1
    set -- "$scratch/level/site"
elif (( $# == 0 )); then
    archive=${O3E_FELLS_ARCHIVE:-${O3E_DATA_ROOT:-$HOME/open3dearth-data}/instr5/site_r24c2}
    "${py[@]}" "$tests/fixtures.py" "$archive" "$scratch"
    set -- "$scratch/district" "$scratch/streamed"
fi
out="$CARGO_TARGET_DIR/release"
args=(--manifest-path "$repo/native/Cargo.toml" --offline --locked --release -j1 -p o3e-reader -p o3e-reader-host)
"${py[@]}" "$repo/compiler/tests/r25_lint.py"
"${run[@]}" cargo test "${args[@]}" -- --test-threads=1
"${run[@]}" cargo clippy "${args[@]}" -- -D warnings
"${run[@]}" cargo build "${args[@]}"
(( synthetic )) || "${py[@]}" "$tests/swap.py" "$out/libo3e_reader.so" "$1"
"${py[@]}" "$tests/faults.py" "$out/o3e-reader-host" "$1"
"${py[@]}" "$tests/mutants.py" "$1"
(( synthetic )) || "${py[@]}" "$tests/fells.py" "$out/o3e-reader-host" "$@"
