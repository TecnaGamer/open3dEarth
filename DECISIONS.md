# DECISIONS index

Classes: L = reversible local, X = cross-system, F = foundational (needs 2 independent proposals + review + user approval).

## Accepted
None. (ADRs go in `architecture/adr/ADR-NNNN-*.md`.)

## Process decisions recorded (coordinator, reversible)
- 2026-12-03 L: project records live in /home/tecnagamer/Documents/open3dearth (not a git repo yet; see PROJECT_STATE).
- 2026-12-03 L: BNE report copied verbatim to requirements/source/ as frozen input.

## Undecided technologies and assumptions (do not assume)
Production language(s); database/task system; canonical world representation (F); geometry ownership mechanism (F);
coordinate reference/ellipsoid handling and global index (F); spatial index; tile/product format; mesh/texture formats;
compression; renderer/streaming protocol; interchange formats (glTF, 3D Tiles, CityGML, OGC I3S, USD, etc. are candidates only);
determinism contract per subsystem; content-addressing scheme; hosting/CDN; project name and licence; repository host.
