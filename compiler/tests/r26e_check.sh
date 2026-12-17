#!/bin/bash
# Run from repository root. All products go to scratch. No installed wasm.
set -euo pipefail
export TMPDIR=/tmp/claude-1000/r26e CARGO_TARGET_DIR=/tmp/claude-1000/r26e/target
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$TMPDIR"
run=(nice -n 19 taskset -c 15)
py="$HOME/open3dearth-data/envs/py/bin/python"
wasm=wasm32-unknown-unknown
runner=$PWD/compiler/instr/js/r2_runner.mjs
reader=(--locked --offline -j1 -p o3e-reader)
case "${1:-all}" in
  all|build)
    "${run[@]}" "$py" -I -B compiler/tests/r25_lint.py
    "${run[@]}" "$py" -I -B compiler/tests/r25c_inputs.py --features
    last=$(mktemp -d "$TMPDIR/baseline.XXXXXX")
    "${run[@]}" git archive 6d75c92 native/{Cargo.toml,Cargo.lock,o3e-core,o3e-reader} | "${run[@]}" tar -x -C "$last"
    # Isolate the same-name cdylib from the head build.
    (cd "$last/native"; "${run[@]}" cargo build "${reader[@]}" --target-dir "$TMPDIR/old-target" --release --lib --target "$wasm")
    cp "$TMPDIR/old-target/$wasm/release/o3e_reader.wasm" "$TMPDIR/previous.wasm"
    (
      cd native
      if RUSTFLAGS='-C target-feature=+fma' "${run[@]}" cargo check "${reader[@]}" --lib > "$TMPDIR/fma.log" 2>&1; then
        echo 'unexpected FMA success' >&2
        exit 1
      fi
      grep '^error: Reader requires unfused scalar arithmetic' "$TMPDIR/fma.log"
      "${run[@]}" cargo test "${reader[@]}"
      "${run[@]}" cargo test "${reader[@]}" --lib --target "$wasm" --config "target.$wasm.runner = [\"node\", \"$runner\"]"
      "${run[@]}" cargo clippy "${reader[@]}" --lib --features harness,r25-harness
      "${run[@]}" cargo build "${reader[@]}" --release --lib --target "$wasm"
      cp "$CARGO_TARGET_DIR/$wasm/release/o3e_reader.wasm" "$TMPDIR/o3e_reader.wasm"
      "${run[@]}" cargo build "${reader[@]}" --release --lib --target "$wasm" --features harness,r25-harness
      cp "$CARGO_TARGET_DIR/$wasm/release/o3e_reader.wasm" "$TMPDIR/harness.wasm"
      "${run[@]}" cargo build "${reader[@]}" --release --bin r25_decode --features r25-harness
    )
    ;;
  check|mutants|rays) ;;
  *) exit 2 ;;
esac
if [[ ${1:-all} == all || $1 == check ]]; then
  if "${run[@]}" node compiler/tests/test_r26e.mjs first > "$TMPDIR/first.log" 2>&1; then exit 1; fi
  grep 'AssertionError .*owners missing FEAT' "$TMPDIR/first.log"
  "${run[@]}" node compiler/tests/test_r26e.mjs all | tee "$TMPDIR/check.log"
  "${run[@]}" node compiler/instr/js/r2_worker_test.mjs "$TMPDIR/harness.wasm" \
    "$HOME/open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b"
fi
if [[ ${1:-all} == all || $1 == mutants ]]; then
  "${run[@]}" "$py" -I -B compiler/tests/r25_mutants.py --slice 6e | tee "$TMPDIR/mutants.txt"
fi
if [[ ${1:-all} == all || $1 == rays ]]; then
  # The existing CPU fixture symlinks a release from the temp target into
  # its own throwaway tree, never the working tree or data site.
  "${run[@]}" "$py" -B -m pytest -p no:cacheprovider --basetemp="$(mktemp -d "$TMPDIR/test.XXXXXX")" \
    -s -q compiler/tests/test_r24c_bake.py::test_bake
fi
"${run[@]}" sha256sum "$TMPDIR"/{previous,harness,o3e_reader}.wasm "$CARGO_TARGET_DIR/release/r25_decode"
