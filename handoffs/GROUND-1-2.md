# GROUND-1 checkpoint 2 (2026-12-10)

## Done since checkpoint 1
- Lidar strip measurement at KERB-1 accepted station sides (scratch g1_lidar.py / g1_lidar.json): class-2 density
  road p50 5.0 /m2, walk 6.0; class-1 ground-level adds ~1.5-1.75 /m2; robust vertical sigma 1.3 cm (both);
  road cross-fall p50 -2.2 % (towards kerb); walk cross-slope p50 +4.4 % (83 % > 2.08 %; contamination caveat);
  0.5 m sub-cells |median resid| >= 3 cm: 0.35 % vs noise-null 0.30 % (no pothole signal); crossing intensity:
  marked (lines 19.5k, ladder 15.6k) vs unmarked 12.7k, road strips 12.7k (population-level only).
- OSM counts in region box (g1_osm.py, g1_osm2.py): 121 sidewalk ways 7.4 km, 106 crossing ways, 127 crossing
  nodes, kerb=lowered 241 / raised 9 nodes, barrier=kerb 172, tactile_paving yes 55, crossing:markings
  no 74 / lines 18 / ladder 6 / yes 8 (nodes), lanes on 67 of 77 car ways, no sidewalk width tags, 2 humps,
  no manhole tags, no area:highway.
- Mapillary: 3 manifests, 3837 records / 3072 unique ids, NO detection fields.
- City GIS: EoP 155 polygons (RDPVD 73, PRKNG 35, RDINT 32, DWPVD 14, ALYPVD 1), no sidewalk subtype.
- Owner scope addition: Broadway Square. Viewed the two private refs (not copied). OSM: place=square 2468 m2
  (no highway=pedestrian area), 20 trees, 10 benches, 18 lamps, 11 bollards, kiosk, 2 steps ways, 3 parking
  polygons (one surface=sett), no water feature tag, sidewalks inside mostly untagged surface (-> US concrete look).
  FELLS-5 overrides brick only on way/277743010 inside the square. Lidar: square c2 6.0 /m2; N-S profile 2.0 -> 2.53 m;
  raised ~0.3 m sparse-return element at the pool location (HYPOTHESIS); steps total ~0.25 m drop, risers not resolved.

## Remaining
Write research/places/ground1/AUDIT.md; run tools/check_public_text.py; hand back.
