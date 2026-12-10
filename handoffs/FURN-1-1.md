# FURN-1 checkpoint 1 (2026-12-10), implementer, Claude Opus

## Done
- Audit + design + pre-registration: compiler/adapters/beamng/DESIGN_FURN1.md. Sections 1-4 (everything above the
  line `## 5. Results`) sha256 = 1e1ef44075cbe6bde3aad894a3dd30e7ae181164c7da871ae2d8f502bbedaefd, hashed BEFORE
  any Fells build or render. Command: `sed -n '1,/^## 5. Results/p' DESIGN_FURN1.md | head -n -1 | sha256sum`.
- New module compiler/adapters/beamng/osm_furniture.py (flag `--osm-furniture SPEC`, kind o3e-osm-furniture@1).
- Hooks (minimal): build.py (import, `osm_furniture=None` param, construct after `fu`, build after waterfront with
  `OF.other_claims(...)`, changes_geometry term, readme lines), run.py (argument + kwarg). My hook diff:
  <data>/build/tmp/furn1/furn1_hooks.patch (pre-edit copies in <data>/build/tmp/furn1/pre/).
- Tests compiler/tests/test_furn1.py: 13 tests OK on the working tree (invalid fixtures: inside footprint, on
  carriageway, duplicate node, ramp keep-clear, plan off the footway, same key as DEMO-13, 1 m from DEMO-13's bin).
- Fells spec: <data>/derived/furn1_2026-12-10/osm_furniture.json -> raw/osm_fellspoint_north_2026-12-08/overpass.json.

## Key findings
- FELLS-5 waterfront already owns OSM street_lamp / bollard / bench inside its scope (Thames St front + Broadway
  Square) in the Fells build; FURN-1 is the lowest rung and refuses those keys (owned_by_waterfront).
- Fells release has only tree instances (no release furniture owner).

## Remaining
Snapshots (base = new tree with my hook patch reversed and osm_furniture.py removed), fail-first on HEAD, Fells base
+ flagged builds (x2), Rotterdam identity, Fells identity, check --obstruction/--zip, eval script, renders, one fix
round, DESIGN section 5, handoffs/FURN-1-final.md.
