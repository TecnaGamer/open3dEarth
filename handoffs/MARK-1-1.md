# MARK-1 checkpoint 1 (2026-12-04, Claude Opus 5.5)

Mode: LIGHT PC LOAD (coordinator): reading/design/survey/small single-thread scripts only; no compiles, no renders.

## Done (reading + local survey, LOCAL-MEASURED unless marked)
- Read DESIGN_REF2, refline/core.py (Road: z(s,t), lanes = boundary fractions), refline/sites.bergen_road (lanes = NVDB
  feltoversikt count OBSERVED, equal widths INFERRED), DESIGN_M3T2, DECISIONS P, handoffs/M3-T3-4, DESIGN_M3V, materials.py.
- Refline release: out/ref2/bergen/build (release dea34006...). Nonnekloppen = bru703759791; features carry refline_kind,
  refline_lane_count=2, s_range_mm; the reference line itself is NOT stored in the release (only its meshes).
- OSM on disk (ways only, `out body geom`, no nodes => no crossing/stop-line nodes): Rotterdam 529 highway ways, lanes 111,
  turn:lanes 33, lane_markings 28, cycleway:* ~70, crossing:markings 3 (ways); Bergen 1332 ways, lanes 137, turn:lanes 41,
  lane_markings 83, crossing:markings 40, destination/psv:lanes.
- NWB wegvakken (249): no lane count, no marking attribute (rijrichtng present). BGT wegdeel functie: voetpad 1433, rijbaan
  lokale weg 535, parkeervlak 434, fietspad 172, OV-baan 15; ondersteunend: berm 96, verkeersgeleider-like 'verkeerseiland' 88.
  No marking object in BGT files on disk.
- NVDB vegnett feltoversikt on 922 segments: '1,2' 437, '' 318, '1S,2S' 25, '1,2,3S,4S' 10, '1,2,3,4,5,5H1,6' 6, '1K,...'.
  No Vegoppmerking objects on disk.
- BNE has a full markings system (server/markings.py: country Style table incl. NL/NO; lane_plan from OSM tags; dash phase
  from road start; stop/give-way lines; gores; arrows; groundpaint.rs dash_pieces; tools/probes/markprobe.py overlay dz
  probe; docs/research/2026-10-28-road-markings-standards.md, NL section labelled secondary by BNE itself).
- Research verifier agent (sonnet, read-only web) dispatched for licences/primary docs (PDOK, Norge i bilder, Mapillary,
  NVDB feltkode + marking object ids, N302, RVV/CROW, NDW, Lanelet2/SUMO/CARLA/OpenDRIVE).

## Decisions so far (DEDUCED, reversible)
- Markings are NOT features in features.arrow: coplanar surfaces on roads would be double ownership in the exact gate.
  New derived versioned product `markings.json` (o3e.markings v1), keyed to road feature IDs, VISUAL-ONLY.
- Geometry authored in (s, t) of a lane-carrying reference line, draped onto the DELIVERED road triangles.

## Remaining
DESIGN_MARK1.md; compiler/real/markings/{__init__,conventions,lanes,generate,drape,product,check}.py; tests with invalid
fixtures; prototype on Nonnekloppen + one Rotterdam road (read-only releases); prompts; BNE_REUSE append; renders deferred
until load allows.
