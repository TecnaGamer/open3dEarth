# RUST-3 final (Sonnet 5.5, implementation). Not committed. Python gate untouched and authoritative; default NOT switched (O3E_NATIVE_GATE off).
Files: native/o3e-core/src/{sweep.rs (new), gate.rs (+classify_full), ffi.rs (+o3e_box_pairs, o3e_gate_classify_full), lib.rs}, examples/rust3vec.rs;
compiler/native_bridge.py (+_Accel, validate_accelerated, env O3E_NATIVE_GATE=accel|shadow; validate() dispatches); compiler/tests/test_rust3.py (13);
tools/native/{rust3_gate,rust3_bench,rust3_variants,make_rust3vec}.py; docs/NATIVE_SWITCHOVER.md (new), docs/NATIVE_STRATEGY.md (RUST-3 section). Not touched: ownership_exact.py, validate/policy.py, pipeline_real.
Data: /home/tecnagamer/open3dearth-data/out/rust3/{raw,*.json,mac.log}. No IPs/usernames written to the repo; remote copies removed.
Results (LOCAL-MEASURED, load 3-4, 1 thread): gate Bergen 10.7->3.8 s, rot_int 35.7->8.2, rot_kerbs 32.7-34.4->7.4-7.8 (2.8x/4.4x/4.4x), RSS 838->817 / 1846->1193 / 1677->1070 MiB,
report == release ownership.json in all runs, shadow 0 mismatches on all 3 (signed-zero-only lo/hi diffs 348/1510/662 accepted+counted). Box sweep alone: 16x Bergen flat (3.3->0.21 s), 9-10x rotterdam; set+order equal.
perf stat: python 218-224k page faults/10.8-11.4 s task-clock vs accel 105-110k/4.9 s; repeat spread <5 %, involuntary ctx switches low: gain is work, not contention.
Attribution: box-only -3.2 s, classify-only -3.6 s (additive). Algorithmic vs native not separable for the sweep (no numpy grid built); skipping f+T for 'up' pairs rejected (changes height_fallbacks stat -> release bytes).
FFI copies Bergen 267 MB in / 56 MB out (rot_int 1.24 GB / 280 MB): the hook interface forces the A/B gather.
Cross-platform: Linux x86_64 + Apple M1 identical FNV b62b632b8956ab0b over 848k pairs + 9 box sets, release/debug/target-cpu=native, 0 mismatches. Windows NOT run.
Tests: cargo 17 pass; test_rust3 13 pass (mutations: class, lo last bit, stats counter, dropped pair all detected; sliver vectors reach reporting-exact path 12.8k rows).
Open: Windows; thread-count proof for classify_full; next native stage = per-piece aggregation loop (~1/3 of accelerated gate, validate() 1.6 of 4.7 s profiled); reviewer of other family needed; no second repair round occurred (one fix: signed-zero tie policy, one test-vector fix).
