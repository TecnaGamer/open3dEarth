# DEMO-9 checkpoint 2

## Done since checkpoint 1
- New `compiler/adapters/beamng/street.py` (rails, contact wires, cantilever arms at released streetlights, pollard
  framework), wired into build.py behind `street=None` / run.py `--street <spec.json>`.
- check.py: `route_obstruction` + `check_package(..., obstruction=False)`; run.py `check --obstruction`. Opt-in so
  default reports are unchanged. Baseline demo8 package: 0 hits over 23 094 candidate triangles (pass).
- trees.tree_meshes gained `skip=frozenset()` (default unchanged).
- Spec/observation file (data root): derived/demo9_street_2026-12-07/street_details.json (14 pollarded trees
  matched by RD position; Mapillary image ids recorded there, not in the repo).
- OSM fetch manifest: raw/osm_demo9_street_2026-12-07/manifest.json.
- compiler/tests/test_demo9.py: 18 tests pass.

## Running
Builds (background, flock): out/demo9 (street), build/demo9_noflag_new and build/demo9_noflag_head (HEAD code via
git archive into the scratchpad) for the byte-identity proof.

## Remaining
Byte-identity diff; check results; renders vs photos in out/demo9/renders; run test_demo2/4/6/7; DESIGN.md 14;
handoffs/DEMO-9-final.md.
