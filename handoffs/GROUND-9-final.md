# GROUND-9 final (STOPPED at the second repair round; level 24 not built)
Labels per AGENTS.md. Nothing committed. Private zone excluded from all measurement outputs; no address in repo files.

## What exists
- Diagnosis (research/places/ground9/DESIGN.md): our corners are exact polygon-union corners (radius 0); lidar (26 of 189 corners measurable, LOCAL-MEASURED) median radius about 2.8 m (apex 3.7 / circle 2.4, ESTIMATE +-1 m), aerial by eye 2-2.5 m at 3 of 4 corners. Level 23 ramp: rectangular slab, vertical side returns, no flares, same material as the walk, slope 1:12 only at 0.15 m kerb.
- Bars: research/places/ground9/BARS.md (hash 31fa88bb... of the pre-registered text) + AMENDMENT 1 (RB5 flare length = hs/flare slope).
- Code (opt-in, default off): kerb_osm.round_corners / flared_frame / KerbField.ramp_z_for + flare wedge walls, scene_osm hook; tests compiler/tests/test_ground9.py (9 OK); region fellspoint_place3_ground9.json; corner document (sha 5e165e45...) with new terms record us.usgs.3dep-kerb-corners@1 (+snapshot, attribution; test_attr2 18 OK). Default identity vs Fells/Rotterdam NOT re-run (not reached).

## Failure history (2 related rounds, so I stopped)
1. Compile 1 (terms gate): fixed by a new terms record (gate not weakened).
2. Compile 2: OwnershipTransfer (partition) - cause DEDUCED: 5 cm overlap band carried other ways' area into the fillet owner. Repair 1 (exact fillet, 1 mm snap) passed the partition.
3. Compile 3: partition OK, exact ownership gate fails, 50 errors: 47 footway/road 'flat' (walk face coincident within T with a carriageway face), 2 footway/kerb steep, 1 kerb/building steep. DEDUCED: the rounded outline moves the kerb line into where the walk offset field (deficit mode) is under the 51 mm gate distance, and kerb walls/ground piece neighbours at fillet tangent points get sub-gate steps; plus a kerb wall meeting a building where the 0.5 m clearance does not cover the wall. Needs redesign, not a patch (options below). I did not iterate.

## Options for the owner (not decided by me)
A. Make the fillet an owned feature of its own (new role between road_car and walk) with its own height rule and tip handling, instead of merging it into a way polygon.
B. Keep the carriageway union untouched and round the WALK/kerb-line geometry only (cut corner from the walk side, kerb wall follows), i.e. a different owner of the corner area.
C. Drop corner rounding; only ship the flared ramp (not yet built or tested either).

## Bars: none scored (no level 24). Expected CB3 miss (14.5 % sharp offline vs 10 %) stays on record.
## Owner decisions: ramp width 1.5 m (ESTIMATE); default radius 3.0 m; tactile/brick ramp material (library has none); which of A/B/C.
Residuals: no renders, no budget, no identity/determinism runs, no obstruction/zip check.

## Addendum (after owner answers)
- Owner: width 1.5 m kept; radius check: mean of 26 = 3.35 m, median 3.06 m (apex mean 3.59 / median 3.72; circle mean 3.11 / median 2.44) -> 3.0 m kept (AMENDMENT 2 in BARS.md); no new material; CB3 miss accepted.
- Ramp-only compile (corners off, region fellspoint_place3_ground9r.json, out/ground9r): ALSO fails the exact ownership gate with footway/road 'flat' DOUBLE_OWNERSHIP (min |dz| 0 mm), so the flared ramp itself, not only the fillet, produces coincident flat ramp/road surfaces (DEDUCED: ramp faces and carriageway faces within the gate distance over the flush central width beyond shared edges). This is a third failure of the same family; stopped. Needs a design decision (e.g. a minimum central-ramp rise at the carriageway lip, or ramp owned as part of the carriageway class) before any further build.
