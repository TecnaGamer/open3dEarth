#!/usr/bin/env bash
# Run from repository root with exclusive use of the target directory.
set -euo pipefail
: "${1:?pass C-4a Fells site(s)}"
export TMPDIR=/tmp/claude-1000/r28
export CARGO_TARGET_DIR="$TMPDIR/target"
mkdir -p "$TMPDIR"
run=(nice -n 19 taskset -c 15)
py=("${run[@]}" python -I -B)
tests=native/o3e-reader-host/tests
out="$CARGO_TARGET_DIR/release"
args=(--manifest-path native/Cargo.toml --offline --locked --release -j1 -p o3e-reader -p o3e-reader-host)
uptime
df -h /home /tmp
"${py[@]}" compiler/tests/r25_lint.py
"${run[@]}" cargo test "${args[@]}" -- --test-threads=1
"${run[@]}" cargo clippy "${args[@]}" -- -D warnings
"${run[@]}" cargo build "${args[@]}"
"${py[@]}" "$tests/swap.py" "$out/libo3e_reader.so" "$1"
"${py[@]}" "$tests/faults.py" "$out/o3e-reader-host" "$1"
"${py[@]}" "$tests/mutants.py" "$1"
"${run[@]}" cargo build "${args[@]}"
"${py[@]}" "$tests/fells.py" "$out/o3e-reader-host" "$@"
