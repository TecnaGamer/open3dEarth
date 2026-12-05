#!/bin/sh
# RUST-X: run inside the unpacked package dir (contains native/ with vendor/ and xvec.tsv). Usage: rustx_run.sh [+toolchain]
# Offline (vendored crates), -j2, nice. Runs: release tests+vectors, debug tests+vectors (overflow checks), release with
# RUSTFLAGS=-C target-cpu=native (separate target dir). Prints rustc/cargo versions, outputs_digest per run, runtimes.
TC="$1"
cd "$(dirname "$0")" 2>/dev/null || true
cd native || exit 2
export CARGO_NET_OFFLINE=true
rustc $TC -vV | sed -n 1,5p; cargo $TC --version
for mode in release debug cpunative; do
  case $mode in
    release) F="--release"; T=target-rel; RF="" ;;
    debug) F=""; T=target-dbg; RF="" ;;
    cpunative) F="--release"; T=target-cpu; RF="-C target-cpu=native" ;;
  esac
  echo "=== $mode (RUSTFLAGS='$RF')"
  s=$(date +%s)
  CARGO_TARGET_DIR=$T RUSTFLAGS="$RF" nice -n 19 cargo $TC test -j2 $F --offline 2>&1 | grep -E "^test result|panicked|error|FAILED"
  CARGO_TARGET_DIR=$T RUSTFLAGS="$RF" nice -n 19 cargo $TC run -q -j2 $F --offline --example xvec -- ../xvec.tsv 2>&1 | grep -E "mismatches|digest|target|FIRST|expected|got"
  echo "elapsed $(( $(date +%s) - s )) s"
done
