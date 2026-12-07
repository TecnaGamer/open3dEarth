# DET-1 final (Sonnet 5.5, 2026-12-07). Nothing committed.

## Root cause (LOCAL-MEASURED)
`Spline1D.fit` (compiler/real/refline/core.py:103) calls `np.linalg.solve` (LAPACK dgesv, numpy's bundled OpenBLAS
0.3.34). From about 100 unknowns the LU runs in parallel, and its rounding depends on the thread count. The RefLine
systems are ill-conditioned (large smoothing weights), so the difference (up to about 1e-7 m in coefficients) reaches
the 2^-17 m output quantum. Bergen markings solves go up to n = 803. 1, 2, 3, 4, 8 and 16 threads each differ from the
2-thread result, so a compile without OPENBLAS_NUM_THREADS used a further, machine-dependent variant.
Observed Bergen diff, 1 vs 2 threads: 868 values, in two road keys only (805617-9-14, 805616-26-12): reference_lines
plus 9 runs_q.

## Fix (compiler/real/markings only)
- New `blas.py`: `pinned()` sets the OpenBLAS thread count to 2 through ctypes and restores it. If the BLAS cannot be
  controlled it warns and does not pin.
- `release.build` runs generation and encoding inside `pinned()`.
- New compiler/tests/test_det1.py (5 tests).
2 is a compatibility choice: it reproduces REG-3/REG-4. Pinning 1 or replacing the solver would change released bytes.
Checked: ambient 1 pinned to 2 reproduces the captured 2-thread solves (1050 solves x 5, mismatch 0), also with CPU
affinity restricted to one core.

## Bytes vs REG-4
- markings.json: no change in either region.
- Bergen full compile at 1 thread (HEAD ef34423 + fix): all product files identical to REG-4 except manifest.json
  (3 fields: adapter code digest, markings code digest, markings action_key).
- Rotterdam full compile at 1 thread: identical to the QUAL-1 release (1 thread) except manifest.json (markings code
  digest and action_key). Its differences from REG-4 are the committed QUAL-1 pier fix, which this task did not cause.
  The Rotterdam markings replay on REG-4 features is byte-identical to REG-4 at 1 and 2 threads.

## Tests
- Fail-first: with the old release.py, `test_build_is_independent_of_ambient_threads` FAILS (coefficients differ
  between ambient 1 and 2). With the fix, 5/5 pass.
- Real data: old code at 1 thread gives markings sha a05240e2; new code at 1 and 2 threads gives 7a7e4d4f (= REG-4).
- test_mark1 (18), test_mark2 (28), test_int3 (47), test_ref1 (6), test_brg4_s4 (9) pass. Full suite not run.
- All run from the frozen copy out/det1/frozen (git archive HEAD + the three files).

## Other products, same class: NOT fixed (outside markings; needs a decision)
- The scene stage solves large systems too: refline/core.py:103 and refline/build.py:131 (n up to 378 Bergen, 531
  Rotterdam). Replayed, they differ bitwise between 1, 2, 4 and 8 threads (build.py about 1e-11).
- Product bytes of features, collision, visual and bridges were identical at 1 vs 2 threads in both regions
  (Bergen: this run vs REG-4; Rotterdam: this run and QUAL-1 at 1 thread, with REG-4 comparison per QUAL-1). That is
  luck of quantisation, not a guarantee. No full compile at 3 or more threads was run (2-thread limit).
- Proposed (HYPOTHESIS that it keeps REG-4 bytes; true for 2-thread builds by construction): move blas.py to compiler/
  and wrap the whole compile in pipeline_real in `pinned()`. pipeline_real.py is being edited by another agent, so it
  was not touched. Until then, run release builds with OPENBLAS_NUM_THREADS=2.
- pointcloud.py:412 (`solve`, size grows with knot count) is the same class; neither int3 compile executed it.
  The 3x3 solves (scene.py, buildings_detail.py) are below the parallel threshold. No `lstsq` call ran in either
  compile.

## Residual scope
- A different BLAS build or CPU kernel (OpenBLAS DYNAMIC_ARCH) can still round differently: cross-machine identity of
  these solves is not established. The durable cure is an in-repo fixed-order banded solver, which would change
  released bytes (not measured).
- macOS Accelerate builds of numpy are not pinned (warning). Not tested on Windows or macOS.
- The setting is process-global; release.build must not run concurrently with other BLAS work in the same process.

## Deviation
The diagnostic solve replays briefly used OpenBLAS thread counts up to 16 (later 8 on 2 CPUs, under the heavy lock),
above the 2-thread limit of the task. The first replay was not under the lock.

Scripts, captures and logs: /home/tecnagamer/open3dearth-data/out/det1/ (run.sh, compiles.log, scripts/).
