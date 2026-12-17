#!/bin/bash
# From repository root. The ABI 3 control comes from the last pre-integration
# source. No site writes. Keep release and instrumented wasm separate.
set -euo pipefail
export TMPDIR=/tmp/claude-1000/r26d CARGO_TARGET_DIR=/tmp/claude-1000/r26d-target
mkdir -p "$TMPDIR"
run=(nice -n 19 taskset -c 15)
py=/home/tecnagamer/open3dearth-data/envs/py/bin/python
wasm=$CARGO_TARGET_DIR/wasm32-unknown-unknown/release/o3e_reader.wasm
runner=$PWD/compiler/instr/js/r2_runner.mjs
case "${1:-all}" in
  control|all)
    control=$(mktemp -d "$TMPDIR/control.XXXXXX")
    git archive cb39927 native/Cargo.toml native/Cargo.lock native/o3e-reader native/o3e-core | tar -x -C "$control"
    # Cargo can reuse an equal-name workspace cdylib across source trees.
    # Distinguish the archived control in the shared target's fingerprint.
    (cd "$control/native"; RUSTFLAGS="--cfg r26d_control" nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --lib --target wasm32-unknown-unknown --offline -j1)
    cp "$wasm" "$TMPDIR/abi3.wasm"
    ;;
  build|check|mutants|timing) ;;
  *) exit 2 ;;
esac
if [[ ${1:-all} == control ]]; then exit; fi
if [[ ${1:-all} == timing ]]; then
  "${run[@]}" node compiler/tests/test_r25c_walls.mjs timing --integrated
  exit
fi
"${run[@]}" "$py" -I -B compiler/tests/r25_lint.py
if [[ ${1:-all} != check ]]; then
  (
    cd native
    if RUSTFLAGS='-C target-feature=+fma' nice -n 19 taskset -c 15 cargo check --locked -p o3e-reader --lib --offline -j1 > "$TMPDIR/fma.log" 2>&1; then
      echo 'unexpected FMA success' >&2
      exit 1
    fi
    grep '^error: Reader requires unfused scalar arithmetic' "$TMPDIR/fma.log"
    nice -n 19 taskset -c 15 cargo test --locked -p o3e-reader --offline -j1
    nice -n 19 taskset -c 15 cargo test --locked -p o3e-reader --lib --target wasm32-unknown-unknown --config "target.wasm32-unknown-unknown.runner = [\"node\", \"$runner\"]" --offline -j1
    nice -n 19 taskset -c 15 cargo clippy --locked -p o3e-reader --lib --features harness,r25-harness --offline -j1
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --lib --target wasm32-unknown-unknown --offline -j1
    cp "$wasm" "$TMPDIR/o3e_reader.wasm"
    "${run[@]}" node -e 'if(new WebAssembly.Instance(new WebAssembly.Module(require("fs").readFileSync(process.argv[1]))).exports.o3e_abi_version()!==4)process.exit(1)' "$TMPDIR/o3e_reader.wasm"
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features harness,r25-harness --lib --target wasm32-unknown-unknown --offline -j1
    nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features harness,r25-harness --bin r25_decode --bin r2_blob --offline -j1
  )
fi
if [[ ${1:-all} == build ]]; then exit; fi
"${run[@]}" "$py" -I -B compiler/tests/r25c_inputs.py --integrated
"${run[@]}" node compiler/instr/js/facade_check.mjs "$TMPDIR" --rounds 1
if [[ ${1:-all} != check ]]; then
  "${run[@]}" "$py" -I -B compiler/tests/r25_mutants.py --slice 6d | tee "$TMPDIR/mutants.txt"
  (cd native; nice -n 19 taskset -c 15 cargo build --locked --release -p o3e-reader --features harness,r25-harness --bin r25_decode --bin r2_blob --offline -j1)
fi
if [[ ${1:-all} != mutants ]]; then
  "${run[@]}" node compiler/tests/test_r25c_walls.mjs all --integrated | tee "$TMPDIR/check.log"
  sed -n '/^corpus,buildings,/,/^F\/24,/p' "$TMPDIR/check.log" > "$TMPDIR/digests.csv"
fi
sha256sum "$TMPDIR"/{abi3,o3e_reader}.wasm "$wasm" "$CARGO_TARGET_DIR/release/r25_decode"
