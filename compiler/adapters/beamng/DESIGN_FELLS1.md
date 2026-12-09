# DESIGN_FELLS1: a place-independent adapter path (OSM routes, place texts, left-out trees)

FELLS-1, 2026-12-08. Adds to DESIGN.md (section 3 route, section 13 trees); nothing there is replaced.

## Invariants
1. **Route by source keys only.** A route file lists centreline source keys; coordinates come from the release at
   build time. Key families: NWB wegvak ids (`nl.nwb.wegvakken`) and OSM way keys as released by the `generic`
   profile (`org.osm.*`, `way/<id>#cl[<part>]`). No CRS, country or style is assumed: the frame is the release's.
2. **Legal direction.** An OSM segment tagged one-way (`oneway=yes|true|1` forward, `-1|reverse` backward) is driven
   only in that direction; the resolver refuses otherwise. Two-way segments drive the right lane (`lane_offset_m`),
   one-way the centre line (as for NWB). NWB legality is NOT checked (unchanged: DEMO-21 drives a segment whose NWB
   direction is unconfirmed).
3. **Junction cuts.** The compiler clips an OSM centreline where another way's surface owns the junction, so
   consecutive OSM segments may not touch. A route file may allow joins up to `junction_gap_m` (bounded at 25 m) for
   OSM-to-OSM joins only; NWB joins keep the 1 m tolerance. A bridged gap is a straight line, recorded per segment
   (`bridged_gap_m`) in route.json. Whether the wheels stay on delivered collision over it is decided by the one
   package check (gaps, steps, obstruction), never assumed.
4. **Place texts.** README and info.json texts that named Rotterdam come from the route file's optional `place`
   block (`title` required; `area`, `look_at`, `water`, `extent`). Without the block the bytes are as before.
5. **Left-out trees (opt-in `--drop-trees all|unconfirmed`).** One id set decides: a left-out released tree loses
   its visual instance, its procedural tree (with `--trees`) and its trunk-proxy collision. `unconfirmed` keeps only
   trees named in an `o3e-tree-evidence@1` file for this frame (fail closed on another frame, unknown ids, wrong
   kind). The option counts as geometry-changing (lane check on).

## Owners
route.py (keys, joins, legality, place validation), build.py (drop set applied to instances, procedural trees and
collision; place texts), tree_evidence.py (drop set), run.py (flags). tools/beamng/place_evidence.py writes the
evidence and facade-observation files; tools/beamng/render_package.py renders a package for inspection.

## Failure cases considered
Missing segment key (refused), gap over tolerance (refused), tolerance out of range (refused), NWB with a wide
tolerance (still 1 m), one-way driven backwards (refused), place block with unknown or empty fields (refused),
evidence for another frame or naming non-tree features (refused), evidence without the drop mode and vice versa
(refused). Concurrent edits: the build output is still written atomically by the existing temp-dir swap.

## Acceptance
compiler/tests/test_fells1.py (fail-first: 8 of 10 fail on the HEAD adapter); the NWB DEMO-2 fixture builds
byte-identically with the HEAD and FELLS-1 versions of build.py, route.py and run.py; a real Rotterdam build with the
demo35 flags is compared file by file (handoffs/FELLS-1-final.md).
