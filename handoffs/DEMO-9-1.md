# DEMO-9 checkpoint 1 (implementer, opus)

## Done
- Read adapter DESIGN.md, build.py, run.py, trees.py, ortho.py (RDMap / release_forward = RD -> level ENU authority).
- Looked at Mapillary photos along the route (2020 flat: s 58, 287, 354, 421, 489, 613; 2025 panos: s 400, 440, 520, 560;
  image ids recorded in the observation file, written later in the data root, not here).
- Local open data inventory (data root raw/): BGT spoor (tram track centrelines, 69 current), BGT paal (lichtmast),
  BGT straatmeubilair (bolder, lichtpunt, fietsenkluis), OSM furniture (benches, trees). Release already has
  streetlights 622, benches 98, poles 87, signs 30, trees 1444.
- Fetched one small Overpass extract (route corridor bbox) into its own new dir raw/osm_demo9_street_2026-12-07/
  (query.txt + overpass.json, 101 941 B, sha256 6a6585f1...; ODbL). Result: 24 tram ways, all
  electrified=contact_line gauge=1435 voltage=600; 8 waste_basket, 3 bicycle_parking, 229 trees; NO catenary masts,
  NO bollards, NO street lamps mapped in the corridor.

## Evidence / findings
- BGT spoor lines are track centrelines (neighbour spacing peaks 3-3.5 m; DEDUCED). Must filter eind_registratie is None.
- Tracks run under the route lane s 77-469 (Westplein -> Willemskade); rails must be visual only (collision unchanged).
- BGT has no bollards within 130 m of the lane; no catenary-pole class. Lichtmast at lateral -3.0 m, 2.7 m from a
  track every ~21 m at s 198-262 (candidate combined poles; HYPOTHESIS).
- Photos: pollarded planes on the quay (route right side) roughly s 330-425; tall unpruned trees s < 320.
  2020 photos at s 285-421 face AGAINST the route direction.

## Plan
Opt-in `--street <observation json>`; new module street.py: rails (2 per track, gauge 1435, visual, lifted like
markings), contact wire per track (height ESTIMATE), cantilever arms only at data masts within reach, pollard style
for photo-observed trees, bins from OSM; obstruction check in check.py; test_demo9.py.
