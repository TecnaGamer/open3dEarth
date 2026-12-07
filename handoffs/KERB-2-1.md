# KERB-2 checkpoint 1 (2026-12-07 08:30, opus)

## Done
- Read BACKLOG (KERB-2 row), DESIGN_M3T3 (sections 2, M3-K, results), handoffs M3-K-final/-3, INT-1-final, VAL-2-final,
  REG-2-1, REG-3-final; kerbs.py, KerbTinField (terrain_adaptive.py), scene.py ground/compose/landing/_nwb hooks.
- Work dir (not in repo): /home/tecnagamer/open3dearth-data/out/kerb2/
  - frozen/ = git archive HEAD 7351bc1; frozen_flush/ = same + one diagnostic line in kerbs.py (all groups flush).
  - regions/rotterdam_slice1_int3_kerbs.json = committed rotterdam_slice1_int3.json + kerbs=dtm, kerb_blend_mm 750,
    kerb_band_mm 250 (= the M3-K kerbs parameters) -> like-for-like with the current integrated default.
  - chain.sh (flock + timeout 1800/900, nice 19, 2 threads), valcmp.py (subcheck + spatial finding diff),
    cl_diag.py (centreline grade-break locations), probe.py (ground_z vs emitted drape invariant probe),
    gate_diag.py (copy of build/tmp/m3k/gate_diag.py pointed at frozen/).
- Base for comparison: REG-3 Rotterdam int3 release 4bdb5d50... + out/reg3/raw/rot_reg3_validate.validate_report.json
  (commits since 966d6a8 do not touch the default path; DEDUCED from git diff --stat).

## Evidence so far
- LOCAL-MEASURED: kerbs on the INTEGRATED config FAIL the exact ownership gate: rot_k compile rc 2,
  OwnershipError DOUBLE_OWNERSHIP, n_errors 3 (wall 908 s, CPU 888 s, RSS 2.84 GB). M3-K only ever passed the gate on
  rotterdam_slice1_tin_kerbs.json (no refline decks, no lod22 roofs, no instances).
- INT-1 comparison (configs NOT like-for-like) lists: holes_below_floor 273 -> 6867 (level0_interior_rings 772 -> 7392),
  landing_steps 0 -> 1 failing end (67 mm), centreline 54 -> 65, ground_under_elevated 30 -> 54 m2, sunk buildings 4 -> 5.

## Hypotheses (not yet tested)
- H1 (DEDUCED from code): sb.ground_z = KerbTinField.sample chooses G_C by membership in the carriageway SOURCE union
  (cdom), not by the surface emitted there; readers (deck landings, centreline z, buildings, abutment/bank bottoms) can
  disagree with the emitted rest drape (z_r) inside cdom (pand-released / unowned / overlapped faces) and on kerb edges.
- H2: two-domain ground (separate grading of C, footways, ungraded rest) changes ground everywhere, not only at kerbs.
- H3: holes_below_floor rise is a 2D-union artefact of the denser arrangement (G_C edges noded in the band).

## Running (owned PIDs; queued on /tmp/o3e-heavy.lock)
- rot_flush compile (frozen_flush, chain PID 106343), then rot_k validate (will fail fast: no release), then probe
  (PID 109396, out kerb2/rot_probe, writes raw/rot_probe.probe.json).

## Next
1. gate_diag --full on the rot_k / rot_probe scene blob -> which pairs fail.  2. probe results (H1).
3. flush validate vs base (H2).  4. root-cause fix + fail-first tests; default bytes must stay identical.
