# Deep Research prompt MARK-1-DR3: junction-aware lane topology and marking generation, and their validation

Context: an offline compiler represents roads as reference lines with lane tables (OpenDRIVE-like: lanes with type,
direction, width, turn semantics) and derives markings from lane topology: centre lines between opposing lanes, lane
lines between same-direction lanes, edge lines, stop/give-way lines, arrows, merge/diverge block markings, gore
chevrons. Sources: OSM (lanes, turn:lanes, change:lanes, placement, destination:lanes, junction nodes,
highway=stop/give_way/traffic_signals, crossing=*), national road databases (Norway NVDB Feltstrekning 616 with lane
codes 1, 2, 1H1, 2V1, K, S, R; Netherlands NWB centrelines without lanes; BGT carriageway polygons). Give citations;
distinguish standards, peer-reviewed methods, and open-source practice; give licences.

Questions:
1. Methods to build lane-level junction topology (lane connectivity, internal connector lanes, conflict areas) from
   OSM tags and/or carriageway polygons: SUMO netconvert, Lanelet2 converters, OpenDRIVE generators, published
   lane-graph inference; their known failure modes and accuracy versus surveyed data.
2. Rules for where longitudinal markings stop at junctions (conflict-area definition), stop/give-way line placement
   relative to crossings and the intersecting carriageway edge, arrow placement before stop lines, solid lane-line
   length before signals, merge/diverge (taper) marking geometry, gore chevrons: as specified in OpenDRIVE/ASAM,
   Lanelet2 conventions, and national manuals (NL, NO, DE as cross-check).
3. Validation practice for generated markings and lane graphs: overlap, wrong-direction, floating/z-fighting,
   outside-road, discontinuity at tile or segment joins, dash-phase continuity, topology consistency (every lane
   boundary typed; each lane connected), and metrics against observed inventories.
4. How simulators and HD-map formats separate VISUAL paint geometry from semantic lane boundaries and from physical
   features (raised pavement markers, rumble strips), and how markings are carried across bridges and tunnels.
Output: a decision table of rule -> source -> parameters -> applicability (NL/NO), a list of algorithms with licences,
and recommended validators with thresholds and their justification.
