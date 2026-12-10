# PAV-1 design note: pavilion class (opt-in `--pavilion-order`) and plaza paving evidence (opt-in `--plaza-paving`)

Task PAV-1 (implementer, Claude Opus), 2026-12-10. Sections 1-5 are the pre-registration (hashed before any code,
build or render; hash in handoffs/PAV-1-2.md). Labels as in AGENTS.md. Every number not marked LOCAL-MEASURED is an
ESTIMATE fixed here. Context: owner feedback 2026-12-10 and research/places/bench1/BENCH1.md Addendum 3 (pavilion at
the south end of Broadway Square; the square and its sidewalks are red brick). Owner reference views stay in the
private data dir (measurement only; never textures, never in the repo).

## 1. Diagnosis (LOCAL-MEASURED on the GEN-4 build `<data>/out/gen4` and its inputs)
### 1.1 Pavilion
- OSM way/336297032 has only `building=kiosk`; release feature f-o3e-default-0000001190, an INFERRED "LoD1-like
  extrusion of OSM footprint" (61 m2, base z 2.10, top 7.39 = lidar p70 + step lattice). The lidar shape rung keeps
  the extrusion ("G1 coverage 0.66 < 0.7"; 116 points outside the footprint flagged as overhang/eave).
- facade.py treats it like any small building: scale class `domestic` ("footprint 61 m2 < 800 m2"), family
  `masonry_old`, `brick_red` walls, 1 tall storey, domestic windows, 2 doors, a cornice band; the released FLAT roof
  stays on the normal path. ROOF-1 adds an OBSERVED `plant_box` (it is the cupola) and a `parapet` (it is the eave
  edge read as a band). Result: a red brick box with a box on top. Nothing in the generator knows hip roofs,
  overhanging eaves, brackets or cupolas, and nothing draws a pitched roof on an LoD1-kept building.
- Lidar (LIDAR-1 building rule, `derived/lidar1_2026-12-08/work/frame.npz`, 0.75 m cell medians): one clean
  pyramid-like hip roof, eave about z 6.4 (about 4.2 m above the plaza at z 2.2), apex cells 7.7 (the true apex is
  under the cupola), cupola cells 9.3-9.4 near the roof centre, roof plan about 9 x 9 m against an 8 x 8 m footprint.
  The lidar roof centre lies about 2 m north of the released footprint centre (the footprint's south 2 m has no roof
  returns): an OSM/lidar registration offset for this building. The release footprint stays the authority (walls,
  collision); the lidar gives the roof FORM (heights, pitch, overhang, cupola relative to the roof centre).
### 1.2 Paving
- road.py (ROAD-1/FELLS-2/5/7/8) is the one owner of drawn surfaces. Walk ways: `surface=paving_stones` ->
  `o3e.mat.paving_block` (grey concrete block; OSM's value does not say the material), untagged walk -> US concrete
  `sidewalk` look; unclassified ground continues the walk surface bordering its pocket.
- Broadway Square is OSM way/221350779 `place=square` without a surface tag; the release has no feature for it. Inside
  it: untagged sidewalk ways (-> concrete) and ground pockets (-> concrete / paving block / sett). Its bordering
  sidewalks are `paving_stones`; some have OBSERVED brick facts in the FELLS-7 waterfront file, the square has none.
- Baseline brick share of the drawn ground inside the square polygon (kiosk removed): 2.6 % (concrete sidewalk look
  83 %, sett 9 %) (`<data>/build/tmp/pav1/plaza_gen4.json`).

## 2. Root invariants
- V1 One owner per decision: `pavilion.py` decides which buildings are pavilions and draws ALL their visual geometry
  (walls, trim, eaves, brackets, roof, cupola); facade.py and roof_elements.py do not draw those buildings (one skip
  set handed to both, nothing else in them changes). `paving.py` owns the paving EVIDENCE (facts, tags, inference)
  and hands decisions to road.py as overrides (road.py stays the owner of the drawn surface, as for FELLS-5).
- V2 Opt-in and identity: without the new flags no new code path runs (byte-identical output; Rotterdam demo35
  `diff -rq`, Fells GEN-4 flag set `diff -rq`). With the flags, every other building's facade layout record and roof
  elements are byte-equal to the build without them.
- V3 Visual only: collision is untouched (released box stays; the pavilion is added visual geometry and goes through
  the package obstruction check like ROOF-1 elements). Paving is a material swap plus exact polygon cuts.
- V4 Evidence order and labels: geometry of the pavilion roof is OBSERVED (lidar fit); element set and materials are
  an INFERRED class prior unless an OBSERVED fact (owner/observation) sets them; every paving decision carries
  OBSERVED (fact / tag) or INFERRED (rule, with its inputs). Facts fail closed on load.
- V5 Deterministic: no random draws; sorted iteration; producer outputs rounded; two runs byte-equal.
- V6 Not touched: G6 design, lidar_shapes.py (read-only use of its helpers), facade layouts of other buildings.

## 3. Mechanism
### 3.1 Pavilion producer (`pavilion.py measure`, offline, like ROOF-1; build only loads the file)
- Candidates: drawn buildings with footprint <= 150 m2, rectangular (area / minimum rotated rectangle >= 0.92), free
  standing (no other footprint within 1.5 m). Frame: the rectangle's axes (u long, v short), centre, half sizes.
- Points: LIDAR-1 building points within 3.0 m of the footprint, not inside another footprint (the roof may overhang
  and may be offset by registration). Model: z = z_e + s * min(A - |u - cu|, B - |v - cv|) (hip with equal pitch;
  pyramid when A = B); (cu, cv, A, B) from the p1/p99 extents of the points along each axis; z_e, s by least squares;
  3 passes dropping points > 0.35 m from the model (cupola, trees, wall tops).
- Facets: points labelled by nearest eave side; a plane per facet: slope, downslope direction, rms, n.
- Hip accepted when: >= 40 roof points; 4 facets with >= 6 points each; every facet slope 10-45 deg and its downslope
  direction within 30 deg of its outward axis; model rms <= 0.25 m; plan sizes within [footprint - 0.5 m,
  footprint + 4 m] per axis; plan centre within 3 m of the footprint centre. Else refused with the reason.
- Overhang = mean over the two axes of (plan half size - footprint half size), recorded raw; ridge length 2|A - B|.
- Cupola: points > 0.5 m above the model, clustered on 0.75 m cells (8-neighbour), the largest cluster with >= 4
  points whose centre is within 1.0 m (plan) of the ridge segment and >= 50 % single returns; size = padded extent,
  top = p95 z, offset relative to the lidar roof centre. None found: `cupola: null` (absence observed).
- File `o3e-pavilion-observations@1`: kind, version, frame, release, shapes, params, labels, summary, buildings
  {fid: {roof_sha256 (ROOF-1 digest of the drawn mesh), candidate, verdict hip|pyramid|refused, why, frame, plan,
  z_eave, slope_deg, z_apex, facets, rms, points, overhang_m, registration_m, cupola}}.
### 3.2 Pavilion class rule and builder (`Pavilions`, one hook in build.py behind `--pavilion-order OBS`)
- Needs `--facade-order` (so facades, scale and the GEN-4 vocabulary exist) and `--roof-elements` (the roof-element
  owner hands over these buildings). Loads the file fail closed (kind, frame, release, shapes sha, roof digests).
- A building is a pavilion when its record verdict is hip or pyramid AND its OSM building tag is not residential
  (house, detached, residential, apartments, terrace, semidetached_house, garage, garages, shed, hut, cabin,
  bungalow, carport, farm, dormitory). The rule is general; no id or place is named in code.
- Element set (class prior, INFERRED; an OBSERVED fact `pavilion` per OSM key may set each): roof covering
  standing-seam metal; white painted trim and upper walls; cream brick base course; dark stone plinth; a transom band
  of small-paned windows; shuttered service openings; curved brackets under the eave when overhang >= 0.45 m; cupola
  only where the lidar saw one (a fact may switch it off, never on without lidar).
- Geometry on the released footprint rectangle (walls on its 4 sides), heights from the base z: plinth 0-0.35 m
  (0.05 proud), cream brick base 0.35-1.0 m (0.03 proud), counter ledge at 1.0 m, white wall body to the soffit
  z_s = z_e - 0.28; posts at the corners and between nb = max(1, round(L / 2.6)) bays; frieze 0.30 m under the
  soffit; transom row 0.65 m under the frieze (one window per bay, 3 x 2 panes); shuttered opening per bay between
  the counter and the transom rail (4 leaves). Eave: roof outline = footprint rectangle + overhang (lidar, clipped
  0.3-1.5 m); fascia z_s..z_e; flat soffit at z_s; roof facets from the outline at z_e with the lidar pitch to the
  ridge/apex (heights from the lidar fit, so the apex z = z_e + s * (B_fp + overhang)); standing seams every 0.45 m
  (raised ribs) and hip caps. Brackets (one per post per wall face: nb + 1 per wall): curved knee profile from 0.9 m
  under the frieze to the soffit, 0.10 m thick, reaching overhang - 0.10 m. Cupola: square body (lidar size clipped
  1.0-2.2 m) on the roof at the lidar offset from the roof centre, louvre panel per face, cornice, pyramid cap to the
  lidar top. Flat-colour materials `o3e_v_pav_*` (white, cream brick, dark stone, metal roof, glass, louvre).
- Collision unchanged; geometry appended to build.py `added_visual` (obstruction check). Report per pavilion: inputs,
  labels, element counts, triangles.
### 3.3 Paving evidence (`paving.py`, behind `--plaza-paving SPEC`, needs `--road-look`)
- SPEC kind `o3e-paving-spec@1`: licence_class, sources (OSM overpass json, sha256-checked), rules
  {area_tags: bool, tag_learning: bool}, facts [{osm | osm_area | polygon_lonlat, look, label starting OBSERVED or
  PUBLISHED, source, note}]. Fail closed on any malformed item.
- Evidence order (earlier wins; an existing waterfront-file decision is never replaced, conflicts counted):
  E1 OBSERVED facts: a way fact -> that walk feature; an area fact -> unclassified ground inside it (exact polygon
  cut, as FELLS-7) AND every walk feature with >= 50 % of its drawn area inside it.
  E2 OBSERVED area tag: a pedestrian area (place=square, highway=pedestrian + area=yes, area:highway=*) with a surface
  tag road.py knows (bricks/brick -> brick, sett/cobblestone -> sett) is applied like an area fact.
  E3 INFERRED tag learning: a walk feature tagged surface=paving_stones (material unknown) takes the look that the
  OBSERVED decisions (E1, waterfront file) give to paving_stones-tagged walk features within 150 m, when >= 3 such
  features exist and >= 80 % agree; label INFERRED with the counts.
- Owner fact (the only fact this task adds; data dir, not committed): Broadway Square area and its bordering
  sidewalks are red brick, label "OBSERVED (owner reference views 2026-12-10)".

## 4. Failure cases
Footprint not rectangular or not free standing (no pavilion); lidar roof absent, sparse, flat, offset > 3 m, facets
pointing inward (refused, reason counted); trees over the roof (residual cut, single-return test on the cupola);
stale observation file (refused); residential tag (no pavilion); fact on a non-pavilion (not applied, counted);
paving fact on a non-walk feature or unknown key (refused / counted); polygon overlapping waterfront polygons
(waterfront first); ambiguous tag learning (< 3 or < 80 %: no decision); determinism (sorted, rounded).

## 5. Pre-registered bars (fixed before any build or render; not lowered afterwards)
Level o3e_fellspoint_14 in `<data>/out/pav1`: GEN-4 flag set + `--pavilion-order OBS --pavilion-facts FACTS
--plaza-paving SPEC`. Base = HEAD code, GEN-4 flag set, same level id (`<data>/out/pav1_base`).
- V1 hip planes: the benchmark pavilion's generated roof has 4 sloped planes; each within 5 deg of its lidar facet
  slope; slopes 10-45 deg.
- V2 ridge: generated apex/ridge z within 0.5 m of the lidar ridge z (p99 of the building's lidar roof points that
  are within 0.35 m of the fitted model, i.e. not cupola).
- V3 eave: generated eave z within 0.3 m of the lidar eave z (p10 of roof points in the outer 1.0 m of the lidar plan).
- V4 eave overhang of the generated roof >= 0.6 m.
- V5 cupola: present, centre within 0.5 m (plan) of the generated ridge segment, top within 0.5 m of the lidar top.
- V6 brackets >= 4.
- V7 colour classes (CIELAB of the material sRGB): base course cream (L* >= 60, b* >= 12), plinth dark (L* <= 40),
  trim white (L* >= 85, |a*| <= 8, |b*| <= 10).
- V8 transom band: >= 1 transom window per bay on each of the 4 walls.
- V9 look (one reader, textured software renders, not the game): reads as a hipped pavilion with cupola, brackets,
  white trim and a cream base, not a box; anything absurd on other pavilion-class buildings reported as worse.
- P1 plaza: brick >= 90 % of the drawn ground (up-facing triangles, z < 3.2, centroid inside the square polygon minus
  the kiosk buffered 0.5 m; furniture `o3e_v_wf_*`/`o3e_v_furn_*` and kerb strips `o3e_v_road_edge_*`/
  `o3e_v_road_kerb_*` excluded from the denominator) (`eval_plaza.py`).
- P2 sidewalks: the walk features of the bordering sidewalks named in the owner fact are drawn brick (report).
- P3 labels: every new paving decision and pavilion element carries OBSERVED or INFERRED with its source.
- T1 triangles: level total <= +0.5 % vs base; benchmark pavilion <= 6,000 triangles.
- T2 collision: equal per tile to base (dae.read_dae).
- I1 every facade layout record except the pavilions' byte-equal to base; ROOF-1 elements equal except on pavilions.
- I2 Rotterdam demo35 without the flags: `diff -rq` empty (HEAD tree vs working tree). I3 Fells GEN-4 flag set
  without the new flags: `diff -rq` empty against base.
- C1 `check --obstruction` exit 0 and pass; `check --zip` ok.
- D1 determinism: producer run twice -> same sha256; test builds the pavilion twice -> equal arrays.
- F1 fail-first: test_pav1 fails on HEAD (no module), passes after; regressions gen4, gen1, tex1, roof1, demo29,
  fells5 (waterfront), fells8 OK.
Stop rule: one build-look-fix round decided by these bars; no calibration loops; missed bars are reported.

## 6. Amendments and results
(added after the hash; sections 1-5 unchanged, sha256 e1cd5131...42d2a. LOCAL-MEASURED unless labelled.)

### 6.1 Amendments made BEFORE any build or render (after the first producer run on Fells; bars unchanged)
These were not blind: they followed the producer output for the benchmark.
- A1 (implementation defect): the first fit dropped points outside the current plan, so the plan could only shrink
  from pass to pass. The keep test now uses the model extended past the eave, with a plan cut at -1.5 m. The
  benchmark plan did not change (A 3.68, B 3.70 m).
- A2: the lidar roof plan of the benchmark is no larger than its footprint (overhang -0.21 m), so the OSM footprint
  was traced from the roof outline. When the measured overhang is >= 0.3 m, the footprint is the wall line and the
  overhang is OBSERVED. Otherwise the roof outline is the footprint and the walls stand the class prior 0.8 m inside
  it (INFERRED, ESTIMATE); the walls keep a half size of at least 1.5 m. Section 3.2 said "roof outline = footprint
  + overhang (lidar, clipped 0.3-1.5 m)"; that rule is replaced by A2.
- A3 (class guards): the base must lie within 1.0 m of the lidar ground (median of class 2 within 3 m), and the eave
  must be <= 6.0 m above that ground. This excluded a 2-storey hip house (eave 7.0 m) and huts without ground around
  them.
### 6.2 One build-look-fix round
- Round 1 look: sky showed through the 0.8 m ring between the inset walls and the footprint, because released
  footprints have no ground under them. Fix: a dark stone apron ring at max(base, lidar ground) + 0.01 m. Nothing
  else changed; no threshold was touched.
- Owner decision after the fix round (2026-12-10): E3 tag learning is OFF by default and is off in the Fells spec.
  The round-1 and fix-round builds had it on: 18 `paving_stones` walks (2,954 m2), including the Waterfront
  Promenade, were drawn brick on INFERRED evidence only. The final level was rebuilt with it off (6.4).
### 6.3 Results, fix-round build (`<data>/out/pav1`; scores `<data>/build/tmp/pav1/eval2.json`, round 1 in `round1/`)
| Bar | Result |
|---|---|
| V1 hip planes | met: 4 planes, generated 26.35 deg vs lidar facets 26.09-26.71 (max diff 0.36) |
| V2 ridge | NOT met: apex 8.314 vs lidar ridge 7.743 (0.571 > 0.5). The cupola hides the true apex, so the p99 of the non-cupola points sits below the model apex |
| V3 eave | met: 6.401 vs 6.443 |
| V4 overhang >= 0.6 | met only by the INFERRED class prior 0.8 m (A2); the lidar cannot see the wall line |
| V5 cupola | met: 0.06 m from the ridge, top 9.57 = lidar 9.57 |
| V6 brackets | met: 12 |
| V7 colours | met: cream Lab (77.7, -0.4, 21.0); plinth L* 37.8; trim (90.3, -0.7, 3.4) |
| V8 transoms | met: 2 per wall = bays, 4 walls |
| P1 plaza brick | met: 90.7 % (round 1 and fix round; base 2.6 %); the rest is sett (221 m2) inside the polygon |
| P2 sidewalks | met: the 4 named sidewalks are brick (1 by this fact, 3 already by the FELLS-7 file) |
| P3 labels | met: OBSERVED (owner) facts; E3 decisions were INFERRED with counts (now off) |
| T1 triangles | met: level +0.088 % (2,208,156 -> 2,210,089), benchmark 1,400 |
| T2 collision | met: equal per tile (25 tiles, 438,320) |
| I1 other buildings | met: 0 facade layouts differ, roof elements equal except the 2 pavilions |
| I2 / I3 identity | met: Rotterdam demo35 and Fells GEN-4 flag set `diff -rq` empty |
| C1 checks | met: obstruction pass (3 lines, 0 gaps, 0 steps), zip ok |
| D1 determinism | met in tests (producer twice equal, builder arrays twice equal) |
| F1 fail-first | met: HEAD import error; test_pav1 OK; gen4, gen1, tex1, roof1, demo29, fells5, fells8 OK |
| V9 look | reads as a hipped pavilion: standing-seam roof, louvred cupola, curved brackets, transom band, white posts and frieze, cream base, dark plinth, shutters. Still wrong: thin sky slivers at the apron corners; flat colours; faint seams; walls inset 0.8 m by prior. The second pavilion (f-...1039, a hip hut on a raised deck) was not evaluable: the camera was blocked |
### 6.4 Final level (E3 off; `<data>/build/tmp/pav1/eval3.json`, `plaza_final.json`)
Rebuilt with `rules.tag_learning` false: 0 walls learned. P1 brick 90.7 % (2,173 of 2,395 m2). Collision is
equal per tile (25 tiles, 438,320). Level triangles +0.094 % (2,210,222). V1-V8, I1 and C1 are as in 6.3 (V2 is
still missed). `<data>/out/pav1/o3e_fellspoint_14.zip` sha256 8bcbfcb4b119e427bd05e1b47a23380d9c3db1a24c82f6b11b283369bf86695a,
compile 244.8 s wall.
