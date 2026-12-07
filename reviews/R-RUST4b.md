<!-- Reviewer: Codex (read-only) via codexq 2026-12-07; extracted verbatim from build/reviews/R-RUST4b.log (4e584e8) -->
71,839
**LOCAL-MEASURED** — Reviewed HEAD `4e584e8` against `R-RUST4.md`. Twenty-one focused tests passed against the existing Linux library. Small read-only probes found two remaining inputs where accel returns `OK` and Python returns `ERROR`.

## Blockers

| Prior blocker | Status | Evidence |
|---|---|---|
| B1 — Masked arrays lose their masks | **RESOLVED** | **LOCAL-MEASURED** — Masked positions and triangles raise `NativeUnsupported` before the native call. [Admission tests](/home/tecnagamer/Documents/open3dearth/compiler/tests/test_rust4.py:364) |
| B2 — A `Policy` subclass overrides the coincidence threshold | **RESOLVED** | **LOCAL-MEASURED** — The 75 mm separation fixture returns Python `ERROR` with the overridden threshold. Accel rejects the subclass before execution. [Policy test](/home/tecnagamer/Documents/open3dearth/compiler/tests/test_rust4.py:383) |
| B3 — The direct wrapper accepts undersized backing buffers | **PARTIAL** | **LOCAL-MEASURED** — The original `uint8` basis is rejected. An exact, aligned, contiguous `float64` view claiming 72 bytes over an 8-byte allocation still passes the wrapper checks. The probe stopped at a call double. This requires bypassing the normal `_marshal` path. [Buffer check](/home/tecnagamer/Documents/open3dearth/compiler/native_bridge.py:238) |

- **LOCAL-MEASURED — A stateful crossings list can hide an invalid crossing.** A same-length list subclass yields a valid crossing on its first iteration and the same crossing with `min_clearance_mm=-1` on later iterations. Accel reads it once and returns `OK`. Python reads it again during validation and returns `INVALID_CROSSING`. Exact checks on the individual `Crossing` records leave the container’s iteration behavior unchecked. [Bridge iteration](/home/tecnagamer/Documents/open3dearth/compiler/native_bridge.py:543) · [Reference validation](/home/tecnagamer/Documents/open3dearth/compiler/ownership_exact.py:655)
- **LOCAL-MEASURED — A frame getter can change the origin after accel copies it.** With one valid triangle at zero origin, a `basis` getter sets the origin array’s x component to `2**31` and returns the identity matrix. Accel already copied the zero origin and returns `OK`. Python retains the array reference and returns `INVALID_CLAIM`. [Bridge frame read](/home/tecnagamer/Documents/open3dearth/compiler/native_bridge.py:514) · [Reference frame read](/home/tecnagamer/Documents/open3dearth/compiler/ownership_exact.py:523)

## Nits and residuals

- **DEDUCED** — The reference digest is captured when the bridge imports. An edit between importing `ownership_exact` and importing the bridge can still pair old Python code with a new on-disk digest. [Reference pin](/home/tecnagamer/Documents/open3dearth/compiler/native_bridge.py:685)
- **DEDUCED** — Running `test_rust4.py` directly reaches `unittest.main()` before the RUST-4b test classes are defined. Module-based discovery includes them. [Test entry point](/home/tecnagamer/Documents/open3dearth/compiler/tests/test_rust4.py:337)

CHANGES-REQUIRED
