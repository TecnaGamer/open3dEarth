#!/bin/bash
# Run from the project root. Requires the installed offline toolchain.
set -eu
case "${1-}" in
    "") export TMPDIR=/tmp/claude-1000/r25c ;;
    --rect) export TMPDIR=/tmp/claude-1000/r26a ;;
    --arch) export TMPDIR=/tmp/claude-1000/r26b ;;
    --proj) export TMPDIR=/tmp/claude-1000/r26c ;;
    *) exit 2 ;;
esac
export CARGO_TARGET_DIR="${TMPDIR}-target"
mkdir -p "$TMPDIR"
P=/home/tecnagamer/open3dearth-data/envs/py/bin/python
nice -n 19 taskset -c 15 "$P" -I -B compiler/tests/r25_lint.py
nice -n 19 taskset -c 15 "$P" -I -B compiler/tests/r25c_inputs.py "$@"
nice -n 19 taskset -c 15 node compiler/instr/js/facade_check.mjs "$TMPDIR" --rounds 1
runner=$PWD/compiler/instr/js/r2_runner.mjs
(
    cd native
    if RUSTFLAGS='-C target-feature=+fma' nice -n 19 taskset -c 15 cargo check --locked -p o3e-reader --lib --offline -j1 > "$TMPDIR/fma.log" 2>&1; then
        echo "unexpected FMA success" >&2
        exit 1
    fi
    grep '^error: Reader requires unfused scalar arithmetic' "$TMPDIR/fma.log"
    nice -n 19 taskset -c 15 cargo test --locked -p o3e-reader --offline -j1
    nice -n 19 taskset -c 15 cargo test --locked -p o3e-reader --lib --target wasm32-unknown-unknown --config "target.wasm32-unknown-unknown.runner = [\"node\", \"$runner\"]" --offline -j1
    nice -n 19 taskset -c 15 cargo clippy --locked -p o3e-reader --lib --features r25-harness --offline -j1
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features harness --bin r2_blob --offline -j1
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features r25-harness --bin r25_decode --offline -j1
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features r25-harness --lib --target wasm32-unknown-unknown --offline -j1
)
for pass in 1 2; do
    nice -n 19 taskset -c 15 node compiler/tests/test_r25c_walls.mjs all "$@" > "$TMPDIR/run-$pass.log"
done
cmp "$TMPDIR/run-1.log" "$TMPDIR/run-2.log"
sed -n '/^corpus,buildings,/,/^etype,part,/p' "$TMPDIR/run-1.log" | sed '$d' > "$TMPDIR/digests.csv"
if [[ -n ${1-} ]]; then
    sed -n '/^etype,part,/,$p' "$TMPDIR/run-1.log" | sed '$d' > "$TMPDIR/census.csv"
fi
sed '/^corpus,buildings,/,$d' "$TMPDIR/run-1.log"
tail -1 "$TMPDIR/run-1.log"
