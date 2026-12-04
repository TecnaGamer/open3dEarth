# BNE reuse register (BACKLOG BNE-REF; 9-way classification from requirements/USER_DIRECTIVE_2026-12-03_implementation.md)

> **INCIDENT (REF-1, 2026-12-03 ~21:36):** TASK M3-T created this file at about 21:28 with an M3-T (terrain)
> section. REF-1 then overwrote the whole file by mistake: at 21:11 a check had shown the file absent, and REF-1
> wrote it without re-checking. No copy of the M3-T section survives: the file was untracked and there is no backup.
> **M3-T must re-add its section.** REF-1 did not reconstruct it, so as not to fabricate content. Other tasks
> (e.g. M3-B) should append, not rewrite.

Classes: reuse directly | reuse with refinement | extract and adapt | algorithmic reference | performance/quality
baseline | regression reference | replace with better established method | new method | leave behind (engine-specific).

BNE checkout: /home/tecnagamer/Documents/BeamNG.Earth (read-only; nothing modified, built or run).
- Licence: LICENSE is MIT, "Copyright (c) 2026 TecnaGamer". Keep that notice and the permission text if any code is
  adapted.
- roadsys/Cargo.toml has no licence field. No per-file SPDX lines were found.
- Clarabel 0.11.1 (Apache-2.0, CREDITS.md:183) is used by earthfast profile_qp.rs. It carries its own notice if the
  crate is redistributed.

Evidence: a read-only survey by a sub-agent (TASK REF-1, Sonnet), file:line references below. Labels: PUBLISHED (the
BNE source as read) and DEDUCED (the classification).

## Subsystem: bridge deck / carried-road geometry (REF-1, 2026-12-03)
| BNE implementation | what it does | classification | evidence / note |
|---|---|---|---|
| roadsys/src/prof.rs | per-carriageway vertical profile, ground + structure together. Weighted LSQ with a z'' smoothing term on 5 m knots, banded LDL^T. Grade/comfort limits by penalty/active set (grade 5-10 % by class, A_MAX 0.3 m/s^2) | algorithmic reference | prof.rs:45-60, :309-325. No crossfall(s) ("flat across", deck.rs:909). REF-1's joint a/b/c fit covers the same role and adds crossfall and shape |
| earthfast/roadshape/profile_qp.rs | coupled profiles as a sparse QP with hard bounds (Clarabel). MAX_CURVATURE 0.0025 1/m | reuse with refinement (as a method) | profile_qp.rs:4-30. Hard grade/curvature bounds are the right next step for REF-1, but the venv has no QP solver and installs are not authorized |
| earthfast/roadshape/profile.rs | joint profile through the abutments, approach members, C0/C1 joins | algorithmic reference | profile.rs:78-96, :241, :1867. PyO3-bound |
| roadsys/src/endmatch.rs | deck-end lift/drop linear in s, harmonic joint blending | algorithmic reference | endmatch.rs:15-16. Superseded in REF-1 by shared rows (step 0 by construction) |
| roadsys/src/handover.rs, earthfast/roadshape/pins.rs | deck/ground hand-over on the terrain lattice; pushing the profile into the graded terrain | leave behind (engine-specific) | terrain-heightmap grading (handover.rs:29-41). Constants kept only as reference |
| earthfast/roadshape/decks.rs, roadsys/src/skew.rs | deck line from the road line, cubic Hermite end blend, skewed end lines (100 m span limit, 15 deg minimum crossing angle) | extract and adapt | skew.rs:19-24. Needed for REF-1 deck-end lines (skew is not prototyped) |
| roadsys/src/net.rs, earthfast/roadshape/lanes.rs | lane slots with width functions w_k(s), events and tapers; boundaries t_k(s) = anchor - cumsum(w) | reuse with refinement (algorithmic) | the same structure as OpenDRIVE lanes. REF-1 lanes are equal fractions (NVDB feltoversikt count) |
| roadsys/src/xsec.rs | cross-section strip template from OSM tags (LANE_MIN 2.5 / MAX 4.6 m) | reuse with refinement | xsec.rs:42-47. Tags, not a (t, z) function; no superelevation |
| roadsys/src/part.rs, earthfast/roadshape/surface.rs | strip meshing of a planar partition on canonical rows; shared row vertices | algorithmic reference | the same principle as the REF-1 shared station set. Tile clipping (tile.rs) is engine-specific |
| roadsys/src/deck.rs | deck, slab and parapets from surface faces | algorithmic reference | deck.rs:32-64 |
| earthfast/roadshape/sheet.rs, forks.rs | ramp + carriageway merged into one deck sheet; gore geometry | algorithmic reference | needed for the junction/ramp step (not prototyped) |
| earthfast/src/roadsmooth.rs | polyline corners replaced by tangent arcs (no clothoid) | replace with better established method | curvature-continuous smoothing / clothoid fit. REF-1 uses a C2 smoothing spline; NWB junction kinks remain |
| roadsys/src/geom.rs | deterministic 2D helpers (integer-mm predicates) | reuse directly (trivial) | geom.rs |
| tools/bridge_profiles.py, tools/roadsys_heights.py | deck heights of 24 named bridges vs published heights; determinism compare | regression reference / quality baseline | depends on BNE server modules |
| tools/build_de_decks.py | DOM/DGM sampling across bridge width (DE) | performance/quality baseline | acquisition only, no fit |
| superelevation / crossfall(s) / z(s,t) deck fit | not found in BNE | new method (REF-1 / PC-1) | REF-1 b(s), c(s) from PC-1 observations |
