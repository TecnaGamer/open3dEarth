# DEMO-9 final: street details in the BeamNG adapter (implementer, opus)

## Result
- New opt-in flag `run.py build --street <spec.json>` (owner `compiler/adapters/beamng/street.py`, DESIGN.md
  section 14). It adds tram rails, overhead contact wires, cantilever arms and pollarded quay trees. Everything it
  adds is visual only, and collision is never touched.
- Build (`<data>/out/demo9`, level `o3e_rotterdam_demo9`, the coordinator's command plus `--street
  <data>/derived/demo9_street_2026-12-07/street_details.json`):
  - references OK; route pass: 0 gaps, 0 steps, max |dz| 8-11 mm per wheel line (the same as without the flag);
  - new lane clearance check: pass (0 hits; 23 094 candidate triangles);
  - 57 current BGT tram tracks, of which 10 runs (950.7 m of track) lie within 70 m of the route; every rail sample
    found the floor;
  - 950.6 m of contact wire; 15 cantilever arms (4 reach two tracks); 1 streetlight was too low to carry an arm;
  - 14 of 14 observed pollarded trees matched and drawn; the other 1430 trees are the DEMO-7 style.
- Byte identity (LOCAL-MEASURED): with the flag off, the output of the new code and of HEAD code (exported with
  `git archive`) is identical: 407 files, `diff -rq` clean, in `<data>/build/demo9_noflag_{new,head}`.
- Tests (all pass): test_demo2 (14), test_demo4 (12), test_demo6 (14), test_demo7 (12), new test_demo9 (18).
  test_demo9 covers:
  - the default path is byte-identical, with Street and route_obstruction made to raise;
  - collision is identical with and without the flag;
  - the build is deterministic;
  - rail offsets match the gauge and the profile widths; historic, elevated and train lines draw nothing; rails sit
    exactly at the lift height and face up;
  - wire height, arm and too-low-mast counts;
  - the pollard replaces only the observed tree and stays inside the released crown; with `--trees` it gets leaves
    and is not drawn a second time;
  - failure cases: a sha256 mismatch and an unknown gauge are both refused;
  - the clearance check detects a bollard, a wall across the lane and a low beam, and ignores a side pole, a kerb
    and a wire.

## What a driver sees that the level lacked (photos reviewed along the route)
Photos: 2020 flat images at s 58, 287, 354, 421, 489 and 613 m (several of them face against the route); 2025 360-degree
images at s 400-560 m.
1. Tram rails in the asphalt at Westplein/Westerstraat and in a paved strip along Willemskade. DONE.
2. Contact wires over the tracks, and span wires across Westplein. Contact wires DONE. Span wires NOT done (no data).
3. Catenary poles with cantilever arms on the quay side. PARTLY: arms are hung on released streetlights within reach.
   That these lamp posts carry the wire is a HYPOTHESIS. Dedicated poles are absent because no open data places
   them: OSM has no `catenary_mast` and BGT has no such class in the corridor.
4. Pollarded plane trees on the quay, double row, route s 328-418. DONE (PHOTO OBSERVATION).
   - The released heights support this independently: 7-8.5 m here against 15-18 m for the unpruned rows west of it.
5. Benches: already in the release.
6. Bollards: NOT done. BGT `bolder` has no point within 130 m of the route; OSM has none in the corridor.
7. Litter bins and bike racks: NOT done (lower priority). OSM has only 8 bins and 3 bike-parking points.
8. BGT `fietsenkluis` (bike lockers, 3 points 4-6 m from the lane): NOT done; the point data has no orientation.

## Data (data root only, never in the repo)
- Spec / observation file: `derived/demo9_street_2026-12-07/street_details.json`. It declares the sources with sha256
  and licence, and lists the 14 pollarded trees by RD position plus release feature id, with the Mapillary image ids
  and capture dates they were observed in.
- One new download, made in its own new directory: `raw/osm_demo9_street_2026-12-07/`.
  - Contents: `query.txt`, `overpass.json` (101 941 B, sha256 6a6585f1...) and `manifest.json`.
  - Source: Overpass API, route-corridor bbox, fetched 2026-12-07 21:48 UTC. Licence ODbL.
- BGT `spoor` was already local (CC0), so no new BGT download was needed.
- No Mapillary pixels are used in the package. Photos appear only in the comparison renders.

## Labels
- PUBLISHED: gauge 1435 mm, `electrified=contact_line` and 600 V, from OSM tags on all 24 tram ways.
- DEDUCED: BGT spoor lines are track centrelines (spacing between neighbouring lines peaks at 3-3.5 m).
- ESTIMATE: rail head 55 mm, groove 40 mm, lip 15 mm; wire height 5.9 m; drawn wire radius 1 cm.
- HYPOTHESIS: streetlights 1.4-4.5 m from a wired track carry the contact wire.
- INVENTED: the shapes of the arms, droppers and pollard framework; leaf clusters on the pollards.

## Renders (`<data>/out/demo9/renders/`)
- `v1_westplein.png`, `v2_willemskade_w.png`, `v3_willemskade_mid.png`, `v4_quay_2025.png`. Each shows the photo,
  the build without the flag, and the build with `--street`.
- `detail_pollard_rails.png`: close-ups.
- `render.py` (copied from DEMO-7), `compare.py`, `detail.py` and `cams.json` are kept alongside.
- The renderer is a numpy approximation, not the game. It drops ground triangles that cross the near plane (blue
  patches near the camera) and loses sub-pixel lines at 640 px.
- What the renders show:
  - The quay view (v4) shows both tracks and the wires clearly.
  - In the close-up, the rails read as grooved rails flush in the road.
  - The pollards were revised once after the first renders, because they looked like Y-forked young trees.
- Unresolved: in June 2025 the real pollards carry fuller leafy crowns than drawn, and in April 2020 they are bare.
  The drawn version is in between.

## Open / next
- In-game check is needed: do the thin wires flicker or alias, and do the rails z-fight with the asphalt? The lift is
  2.5 cm, above the 2 cm markings.
- Catenary poles and span wires need a data source. Options are a municipal or RET dataset, or a Mapillary
  map-features layer, which needs an account and was not used.
- Bins and bike lockers: optional follow-up.
- Nothing is committed. Files changed or added:
  - `compiler/adapters/beamng/{street.py (new), build.py, check.py, run.py, trees.py, DESIGN.md}`;
  - `compiler/tests/test_demo9.py`;
  - `handoffs/DEMO-9-*.md`.
