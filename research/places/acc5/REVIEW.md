# ACC-5 review record

Round 1 (comprehensive, Codex, read-only, 2026-12-11): CHANGES-REQUIRED (the first invocation failed on a wording problem and was re-sent unchanged in substance).

| # | Sev | Finding | Disposition |
|---|-----|---------|-------------|
| 1 | P1 (pre-existing hole persists) | A reused id for a footprint translated 1 mm, or with a 2 mm strip added or removed, still binds (0.008 m2, 0.001 m Hausdorff). | REJECTED as a defect with reasoning: a 1-2 mm difference IS the same building at the project's 1 mm grid; the tolerance exists because 23 real footprints drift up to 0.0023 m2 across releases. The hole the owner asked to close (an id reused for a DIFFERENT building) is closed for any footprint differing beyond the tolerance. Residual stays documented. |
| 2 | P1 introduced | Grid-snapping makes the comparison threshold-dependent: a 0.0004->0.0005 m edge move (0.002 m2) is rejected at 0.020 m2 after snapping; a 0.0005->0.0014 m move (0.018 m2) binds as exact. | Accepted (false reject fails the whole file; false accept is within the 1 mm grid but the rule is inconsistent). Fix: define the tolerance on snapped-vs-snapped with an explicit quantisation allowance (document it), add boundary fixtures. |
| 3 | P2 introduced | A self-touching stored ring (square plus a 2 cm out-and-back spike) passes structural validation and binds; an unpinned file can carry the current outline with a stale mesh (digest authenticates neither provenance nor mesh-to-footprint association). | Accepted for the ring validity; the provenance point is inherent to unpinned files (the SHA pin is the provenance control) and is recorded, not changed. |
| 4 | P2 pre-existing bypass | `lidar_shapes render` reads shell triangles directly and can show an "after" for a stale file. | Accepted (cheap): route render through the same check. |
| 5 | P3 introduced | Float epsilon at the inclusive 0.01 m2 limit rejects an exact 1 mm move of a 10 m edge; a collinear midpoint changes the hash. | Accepted: epsilon-safe comparison (integer/area-in-mm2 arithmetic); canonicalise collinear points. |
| 6 | P3 introduced | A v1-v3 file with zero corrected records passes --require-bound-shapes. | Accepted. |
| 7 | P3 test gap | CLI-to-build-to-LS.apply forwarding of require_bound_shapes untested; no grid-crossing or inclusive-boundary fixtures. | Accepted. |

Verified by the reviewer (deduced): start point, orientation, hole order and multipolygon order normalised; remap preserves the payload and regenerates the digest; missing fields and stale hashes reject v4 corrected records; legacy files with corrected records warn by default and reject in strict mode; production serialisation path unchanged; no package cache bypass (visual and collision both go through LS.apply). Reviewer could run 12 tests (three class setups blocked by the sandbox temp dir); PIER-1 sha, demo35 identity, determinism and the +7.7 percent size are from the agent's recorded scores.

Plan: one fix round on findings 2-7 (finding 1 rejected with reasoning), then one targeted verification (budget 1 comprehensive + 2 verification).

## Fix round ACC-6 and verification round 1 (Codex, 2026-12-11): CHANGES-REQUIRED
- P1 introduced by the fix: the perimeter-scaled allowance (area bound 0.01 m2 + perimeter x 1 mm) admits a stale shell across a building split: two 10 x 30 m wings 50 mm apart, previously joined by twelve 50 x 100 mm ties, still load the old connected shell (difference 0.060 m2, Hausdorff 25 mm; new limit 0.1688 m2 versus the old 0.010 m2). Measured.
- P1 pre-existing: grid phase still decides whether a valid file loads (45 degree strip: e from 0.4 to 0.6 mm rejects, 0.2 to 0.4 mm binds; both true symmetric difference 0.0096 m2).
- P2 pre-existing: render validates one read and draws from a second (race). P3: collinear points can still change the hash (snapping precedes simplification). P3 introduced: the forwarding test writes o.build_timing.json into the working directory.
Verified: 51 tests pass (with file I/O redirected), 8 mutations caught, named edge moves pass across 11 phases, malformed rings reject the whole file, strict mode rejects v1-v3 through the CLI path, default-off producer sha 7196a55b reproduced, ACC-6 builds byte-identical, all 685 shells bind.

Coordinator decision (AGENTS.md: a second substantive repair round on related findings means stop patching and reassess the root cause): no third patch. The two P1s are one design problem: a similarity tolerance on geometry cannot separate legitimate drift from a topological change (the tolerance is fundamentally a grid-phase-sensitive area comparison). An independent root-cause and design investigation is dispatched (TASK ACC-7). ACC-5/6 code stays UNCOMMITTED until a design is chosen; the review budget (1 + 2 verification) is spent.
