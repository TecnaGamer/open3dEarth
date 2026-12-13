# EDIT-16: the editor as powerful as code (rule layer, region-scale terrain) - design only

Role: designer. Date 2026-12-13. Nothing in compiler/ changed, nothing committed. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Inputs read: AGENTS.md; USER_DIRECTIVE_2026-12-09 items 15/16/20/28-31; edit7/DESIGN.md; edit14/DESIGN.md (terrain.sculpt, recompile-and-diff, F1-F5);
code: compiler/ops/schema.py, compiler/real/{terrain,scene,scene_no,pipeline_real,materials,kerb_osm,shore_surface,buildings_detail,corridor_v1}.py,
compiler/real/assets/instances.py, compiler/adapters/beamng/*, 43 region JSON files in compiler/real/regions/.
Scratch measurement script (not in the repo): scratchpad bench2.py (numpy only, nice 19, load average 3.5 on 16 cores).

## 0. Summary and decisions

D1 (DEDUCED) "As powerful as code" cannot mean Turing-complete data. It can mean: NO generator capability that a developer can change is reachable only by
   editing code. Every knob, rule table and site rule is DECLARED in one registry, has a typed value, bounds, units and a scope, and is changed by an op.
   New algorithms still need code, but must ship registered (rule 3 below), so a human gets their parameters the day they exist.
D2 Rules are OPS. One log (`o3e.ops/3`, strict superset of /2), one id order, one author library (`compiler/ops/api.py`), one pin, one undo. New op families:
   `zone.set` (named polygon), `rule.set` (knob + scope + value), and the extended `terrain.sculpt` (polygon/zone shapes, masks, procedural modes). The
   generator agents use the same ops (item 20). This REPLACES: scattered `P.get(name, in_code_default)` reads, module constants that tune behaviour, and
   the idea of a second "rules file" evaluator.
D3 ONE precedence rule (section 2.4): registry default < region file params < rule.set by scope specificity (region < class < zone < zone+class < feature)
   < ops that target a feature (building.set, tree.*, material.set, which ARE feature-scope rules). Ties: zone.order, then op id bytewise.
D4 Of the three families: (a) declarative rules with zone masks = the FOUNDATION (all knobs); (b) a typed modifier STACK for terrain and scatter = a second
   op shape on the same machinery, linear (ordered list with masks), not a free node graph yet; (c) embedded scripting = NO (reasons 2.6). A pure,
   bounded EXPRESSION node (formula over x, y, height, slope, noise) is the controlled substitute.
D5 Region scale is bounded by compile time, not by the editor: a whole-region compile is about 15 s per 0.375 km2 (LOCAL-MEASURED, EDIT-14) so about 40 s per km2
   (ESTIMATE, linear). Edits over more than about 1 km2 need the incremental/tile compile (EDIT-7 3.3 option B) to stay interactive; until then they run
   as background compiles with approximate preview.
D6 Honesty (HYPOTHESIS to confirm with owner Q5): procedural terrain (noise, terraces) is AUTHORED, not observed. It carries provenance step
   `terrain-sculpt@2` with height assertion `AUTHORED` (new, weaker than INFERRED for validation) and is excluded from lidar-based validation scores.

## 1. CAPABILITY INVENTORY (evidence from the code)

Method: (i) region JSON params of all 43 region files (LOCAL-MEASURED: 88 distinct `params` keys; every region file has `param_notes`, mostly empty);
(ii) regex scan of compiler/ (non-test) for `P.get`/`params[...]` style reads: 138 distinct keys (crude: misses 15 keys read through other variable names,
e.g. the kerb corner and ramp keys; an AST scan is needed, section 2.7); 66 keys are READ IN CODE BUT NAMED IN NO REGION FILE (defaults live in code, e.g.
`roof_shapes`, `zones`, `grid_m`, `shopfront`, `wall_layout`, `w_*` weights, `sig_*` thresholds); (iii) module-level numeric/table constants matching
`^[A-Z][A-Z0-9_]{3,} = <number|tuple|dict|list>`: 295 in compiler/real (non-places) and 478 in compiler/adapters/beamng (LOCAL-MEASURED, includes non-tuning
constants such as version strings' neighbours; an upper bound on tuning knobs; the biggest: facade.py 119, road.py 58, assets/instances.py 31,
buildings_detail.py 30, ortho.py 22, furniture.py 21, street.py 20, facade_tex.py 20).
Classes: OP = already an op; PARAM = region parameter (data, but whole-region only, edited by hand in JSON); CODE = hard-coded (code-only).

| area | knob / rule (evidence) | class today | gap to "no code-only" |
|---|---|---|---|
| building height, levels, roof colour | `building.set` (schema.BUILDING_SET: height_mm 0.5..500 m, levels 1..200, roof_colour, roof) | OP (per feature) | no class/zone defaults |
| building defaults | `default_heights_mm` (by building tag), `storey_height_mm`, `roof_allowance_mm`, `min_building_height_mm`, `skip_building_types`, `min_area_mm2` | PARAM | whole-region; table is a JSON dict; no zone |
| roof generator | `roof_shapes` (tags/ops), `building_detail` (lod22/osm_roof_shape); consts `ROOF_PITCH_DEG` 30 (ESTIMATE), `RECT_MIN` 0.80, `OSM_SHAPES`, `RING_CLEAR_M`, `BLEND_*`, `SLOPE_MAX` 12, `REFINE_*` | roof shape/pitch: OP (EDIT-12); mode: PARAM (opt-in, not in region files: read in code); the rest CODE | pitch default, template eligibility, blend widths |
| roof evidence (lidar) | `roof_min_rise_mm`, `roof_cover_permille`, `roof_shrink_mm`, `roof_percentile`, `footprint_min_half_width_mm` | PARAM | whole-region only |
| roads | `highway_widths_mm` (table by highway class), `lane_width_mm`, `parking_lane_width_mm`, `path_widths_mm`, `road_underground_mm`, `road_on_structure_mm`, `road_grading_window_cells` | PARAM | road GEOMETRY is NOT_EDITABLE in schema (source-driven); rules can change width/grading rules by class and zone |
| kerbs, ramps | `kerb_{default,min,max,band,blend,wall_clear}_mm`, `kerb_raise_mode`, `kerb_corner_*`, `ramp_*` (kerb_osm.DEFAULTS); consts `GATE_T_MM` 50, `FLARE_FLOOR_M`, `CLOSE_M`, `TIE_M` | PARAM (gate constants CODE, must stay: ownership gate invariants) | zone/class scope |
| sidewalks/footways | `walkable_class`, `kerbs_osm`, footway widths in `highway_widths_mm`, `SURFACE_MATERIALS` | PARAM; materials OP (`material.set kind=footway`) | |
| facades (BeamNG adapter) | facade.py 119 constants (bays, windows, shopfront, cornice, awning...), `FACADE_BAY_MM` 2400 (ESTIMATE) in core | CODE | biggest block; adapter-namespaced knobs |
| materials | neutral palette of 20 (`o3e.materials`), `FROM_SCENE`, `CLASS_DEFAULT` (materials.py); `material.set` per feature + tint | table CODE; per-feature OP | class default and zone default materials |
| terrain field | `drape_cell_mm` 2000, `terrain_tile_mm` 100000, `terrain_mode` grid/adaptive/tin, `terrain_*` (fine cell, max error, crease), `sea_level_mm`, `road_grading_window_cells`, `shore_surface`, `shore_band_mm` | PARAM | no sculpt (EDIT-14 designed, not built); no area shaping |
| terrain materials | `material.set kind=terrain` | OP | per-zone ground material rule |
| trees | `tree.add/move/set/delete` (height 1..60 m, crown 0.5..40 m); site rules in assets/instances.py: `TREE_MATCH_MM`, `DEFAULT_TREE_MM` (6 m, 4 m), `CLEAR_MM` 300, `SINK_MM` 500, `EDGE_MARGIN_MM` 2000, `RELOC_MAX_MM`/`RELOC_STEP_MM`; opt-in canopy policy (tree_policy.py) | per tree OP; site rules CODE; policy opt-in PARAM | forest density/scatter rules by zone do not exist as data |
| street furniture | `instances`, `instances_procedural_lamps`, `instances_furniture` flags; `LAMP_SPACING_MM` 30000, `LAMP_MIN_SEP_MM`, `LAMP_OFFSET_MM`, `LAMP_HEIGHT_MM`, `LIGHT_*`, `POLE_*`, `BENCH_*`, `SIGN_*` | flags PARAM; rest CODE | spacing/density by zone |
| water / piers | `shore_surface`, `shore_band_mm`, `water_level_nap_mm`, `pier_len_mm`, `pier_width_permille`, `pier_top_gap_mm`; bank walls derived | PARAM; water geometry NOT_EDITABLE | |
| bridges/decks | `deck_*` (10 keys), `min_gap_mm`, `default_deck_width_mm`, `default_tunnel_*`, `bore_pillar_mm`, `abutment_*`, `sig_*`, `w_*` | PARAM / CODE | safety invariants: stay region-scope, expert tier |
| markings | `us_markings.py` 9 constants, markings/model.py, product.py | CODE | adapter/region-profile knobs |
| LOD / lattice | `RATIO visual 4 / collision 4` (detail/build.py), `drape_cell_mm`, `terrain_tile_mm` | CODE / PARAM | grid params are STRUCTURAL (change topology), region scope only |
| visual flags | `visual.paint_materials` (region `visual` object), `viewer.views` | PARAM (set by compile_job.py when edits exist) | |

Counting rule for the headline (LOCAL-MEASURED where stated, rest DEDUCED): of about 138 param keys read, 88 are named in region files (PARAM, data but
whole-region and hand-edited JSON); 66 live only in code defaults; about 770 module constants are an upper bound of CODE-only tuning values. Only the
EDIT ops (building.set, tree.*, material.set, review-mark, note) are OP today; terrain.sculpt and the roof pitch are the latest additions.
Other facts that shape the design: (a) the build cache key already digests `region["params"]` (pipeline_real.py lines 322, 342), so anything moving into the
rule layer MUST enter the same key (else stale reuse); (b) `scene.py` reads params as `self.P.get(name, default)` with the default inline (e.g.
`terrain_mode` read 3 times, scene.py 305/318/357) - the shape of the single choke point to replace; (c) NOT_EDITABLE (schema) already names what the op
model refuses: road/footway/kerb/water geometry derives from sources; the rule layer edits the RULES that derive them, not the geometry.

## 2. THE "NO CAPABILITY IS CODE-ONLY" ARCHITECTURE

### 2.1 Root invariants
I1 One declaration of every tunable (the registry); the compiler cannot read a tunable that is not registered (runtime `Rules.get` raises).
I2 One resolution function `effective(knob, ctx)`; all consumers call it; nothing else reads a region param or a tuning constant.
I3 Deterministic: pure function of (registry, region file, op layer, source digests). No wall clock, no randomness except seeds in ops, integer arithmetic where it
   feeds geometry (EDIT-14 evaluator style).
I4 Sources never mutated; rules/ops are an overlay pinned like any input (`local.ops.<layer>` with sha; the registry digest is part of the build key).
I5 Engine neutrality: core knobs carry no engine/material-engine names; adapter knobs are namespaced `adapter.<name>.*`, live in the adapter's registry file, and are shown only when
   that adapter is selected. The compiled neutral products never depend on an adapter knob.
I6 Fail closed: unknown knob, out-of-bounds value, stale knob revision, scope the knob does not allow, privacy denylist hit -> refusal naming the op, never a clip.
I7 Locality is observed, not modelled (EDIT-14 O2): every rule/terrain edit is verified by recompiling and diffing released bytes against the layer-free build.

### 2.2 The registry (data, versioned, hash-pinned)
File `compiler/rules/registry.json` (to create; ONE file per core, one per adapter), canonical JSON, digest recorded in every build record. Entry:
```
{"knob":"kerb.default_mm","rev":1,"type":"int","unit":"mm","min":0,"max":600,"default":150,
 "scopes":["region","zone","class"],"class_key":"highway","grain":"feature",    # grain: global | class | feature | node
 "reach_mm":2500,                      # declared influence distance for the locality gate (observed, checked by O2)
 "tier":"common|expert|structural",    # structural (grid size, topology modes) region-scope only, hidden behind "expert"
 "owner":"compiler/real/kerb_osm.py","evidence":"LOCAL-MEASURED|ESTIMATE|PUBLISHED","doc":"one line","legacy_param":"kerb_default_mm"}
```
Table knobs (e.g. `highway_widths_mm`, `default_heights_mm`, `FROM_SCENE`) are INDEXED families `road.width_mm[residential]`: the table key is the class scope,
so class scope needs no second mechanism. Enum and bool types exist; no free strings except enumerated. `rev` bumps when semantics change; a rule pins the
rev it was authored against; a mismatch is OPS_STALE (never silently reinterpreted, like the DEM re-pin row in EDIT-14).
Registry is generated for the first time by a HARVEST script (M-R0) from the 88 region keys + AST scan, then maintained by hand; every entry has an `owner`.

### 2.3 Rule and zone ops (o3e.ops/3)
```
{"op":"zone.set","id":"z0001","name":"Fells waterfront","ring":[[x_mm,y_mm],...],"order":10}           # simple polygon, 3..256 vertices, inside the region
{"op":"rule.set","id":"r0007","knob":"kerb.default_mm","scope":{"kind":"zone","zone":"z0001"},"value":200,"rev":1}
{"op":"rule.set","id":"r0008","knob":"road.width_mm","scope":{"kind":"class","key":"residential"},"value":6500,"rev":1}
{"op":"rule.set","id":"r0009","knob":"building.default_height_mm","scope":{"kind":"zone_class","zone":"z0001","key":"house"},"value":8000,"rev":1}
```
Scope kinds: region, class (table key), zone, zone_class, feature (existing `target` object; this is how building.set/tree.set already work). Values replace
(`set`). A relative form (`scale_permille`) is allowed only for knobs flagged composable and is applied after all `set` values in id order (stated, so
reordering the file never changes the result). Zones are DATA objects, not rules: a zone can carry rules, terrain ops and materials (reuse by id).
Bounds (ESTIMATE): zones <= 512, ring <= 256 vertices, rules <= 5000 per layer; overlap of zones is allowed and resolved by `order` then id.
Evaluation granularity (`grain`): global/class knobs are resolved once; feature-grain knobs resolve at the feature's representative point (deterministic
point-on-surface in region mm) so a road crossing a zone border takes ONE value and is never split (stated rule; splitting a source way would change geometry,
which NOT_EDITABLE forbids); node-grain knobs (terrain) resolve per Field node. Non-integer or NaN values are schema errors.

### 2.4 ONE authoritative precedence/merge rule (replaces: inline defaults, hand-edited region params as the only editor surface, per-feature ad hoc merges)
```
effective(knob, ctx) = last winner of, in this total order (lowest to highest):
  0 registry default
  1 region file params[legacy_param]            (kept; becomes "layer 1", still the place for structural/expert values)
  2 rule.set scope region
  3 rule.set scope class
  4 rule.set scope zone            (all zones containing the point, by zone.order then zone id; later wins)
  5 rule.set scope zone_class
  6 feature-scope ops (building.set, tree.set, material.set, rule.set scope feature)    <- the EDIT-3 conflict/neighbour gates still apply
 within one rank: ascending op id (bytewise, the existing SORT). Composable scales after sets.
```
Properties tested: (P1) the layer is order-independent as a file (sorted canonically); (P2) removing a rule restores the lower rank value exactly (undo =
byte-identical release); (P3) a layer with 0 rules gives a release equal to no layer (identity, like EDIT-14 A1); (P4) the registry default equals today's in-code
default for every migrated knob (a test replays the existing releases, byte-identical, flag off). An EXPLAIN function returns the full candidate list per
(knob, point/feature) for the editor and for agents ("why is this 150 mm?").
Where it lives: `compiler/rules/resolve.py` (pure), called through ONE accessor `Rules.get(knob, ctx)` handed to scene builders in place of `self.P`. The old `P`
becomes a read-only view that is the resolved layer-1 so un-migrated code keeps working during migration (the ratchet counts un-migrated reads).

### 2.5 Validation, preview, compile
- Static (`check_static`): knob known, scope allowed by the registry, type/bounds/units, rev pinned, zone exists, ring simple and inside the region, counts within bounds,
  privacy denylist (EDIT-14 sec. 4: zone or terrain support meeting a denied polygon is refused with the GENERIC message).
- Compile: layer is pinned in the region (as ops are today). `rule_digest` joins the build key. Flag-off path not entered (as EDIT-11/12): region param `rules: "ops"`.
- Locality: generalised `release_diff` (EDIT-14 2.4): allowed set Al = features whose extent lies within `max(reach_mm of the touched knobs)` of the rule's scope
  (zone ring / class = whole region / region = whole region). For class and region scope the gate degenerates to "report only" (everything may change); the
  checks that remain are: determinism (build twice equal), ground classes z-only when no terrain/ground knob was touched, and identity P3. Honest limit, stated in the UI.
- Preview: knobs with a pure client formula (colour, tint, material, height of a building, tree size, terrain delta) are previewed live and marked APPROXIMATE
  (hatch); everything else (kerb shape, widths, scatter) shows "compile needed" and runs the background compile of the chosen window (about 15 s per 0.375 km2, the roof route).
  The compiled result is the only thing labelled FINAL, with the op-set hash shown.

### 2.6 Options compared
| criterion | (a) declarative rules + zone masks | (b) node-graph / modifier stack (Houdini, Blender geometry nodes style) | (c) embedded sandboxed script |
|---|---|---|---|
| covers parameter/table knobs (the 88+66 keys, ~770 constants) | yes, directly | awkward (a graph for one number) | yes |
| covers terrain shaping, scatter, masks | partly (sculpt ops) | yes, natural | yes |
| determinism, hash pin | trivial (data) | good if nodes are pure and integer | hard: sandbox escapes, float/library drift, time limits |
| engine neutral | yes | yes | only if API is restricted; scripts tend to reach engine specifics |
| validation (schema, bounds, privacy, locality) | static, complete | static per node; graph cycles need rules | undecidable in general; needs run-time budgets |
| human ease | forms + paint (easy) | powerful but steep; wiring UI is a big build | needs coding = what owner wants to avoid |
| agent authorship | trivial | OK (JSON) | risk of arbitrary code, review burden |
| security | none | none | untrusted-code surface (AGENTS rule 7 spirit) |
| build cost (ESTIMATE) | 20-25 d core | 15-20 d for a linear stack; DAG UI +15 d | 10 d engine + permanent review/maintenance |
Recommendation: (a) FOUNDATION for everything; (b) as a LINEAR modifier stack for terrain and scatter only (ordered ops with masks; the stack IS the sorted op list), a DAG
editor later only if owners hit its limit; (c) NO. Reasons: (1) the owner goal is to avoid hand-written code, and a script layer reintroduces it with fewer tools; (2) deterministic
hash-pinned releases (I3, I4) are the project's core value and sandboxed general code threatens them (float libraries, iteration order, resource limits; HYPOTHESIS
that Starlark-like hermetic languages would be adequate, PUBLISHED as a language design goal but not verified here); (3) the capability gap script would fill is "new algorithm",
which is exactly the case where code review should happen; (4) an EXPRESSION node (math over x, y, z, slope, aspect, seeded noise; total, no loops, cost bounded by node count)
gives users formula-level control without a language. Revisit (c) only if owners show concrete needs the stack plus expressions cannot meet.

### 2.7 Rule 3: new generator capabilities must be exposed (enforced)
Rule: from M-R0 on, no code may tune behaviour by (i) reading a param not in the registry or (ii) adding a module-level numeric/table constant outside
`compiler/rules/internal_constants.json` (an allowlist with a reason code: `invariant` (gate distances, units), `format` (file layout), `math` (epsilon), `legacy-pending`).
Test `test_rules_coverage.py` (feasible, DEDUCED from the scan already done):
 1. AST scan of compiler/real and compiler/adapters (not tests): collect string keys passed to `P.get`, `params[...]`, `region["params"]...`, plus UPPER_CASE module constants with
    numeric/tuple/dict values. Every one must be in the registry, or the allowlist (exact `file:name`).
 2. Runtime trace: a toy compile with `Rules.get` recording; unregistered access raises; the trace also proves each registered knob is read by something (no dead knobs).
 3. Ratchet: the `legacy-pending` count may only decrease (stored count in the repo; CI fails on increase).
 4. Mutants: add a constant, add a `P.get("new")`, delete a registry entry -> all must fail.
Baseline measured now: 66 undeclared param keys; 295 + 478 constants (upper bound) -> the first run will list them; the burn-down is the long tail (M-R6).
The harvest of the 138 keys is cheap; the 773 constants need triage (most `invariant|format|math`; ESTIMATE 150 to 250 true tuning knobs).

## 3. REGION-SCALE TERRAIN

### 3.1 Extension of terrain.sculpt (ONE op family, one evaluator; no sibling evaluator)
EDIT-14 fixes: integer evaluator on the 2 m Field node grid, ascending id order, delta int32 applied to the Field copy, materialised on touched nodes, hook
`terrain.finish_field`, flag `terrain_sculpt: "ops"`. This design adds, without changing that contract:
```
shape:  {"kind":"path","path":[...],"radius_mm":...}               # EDIT-14 brush (unchanged)
        {"kind":"polygon","ring":[...],"feather_mm":20000}           # area; feather = distance falloff, smoothstep, inside the ring weight 1
        {"kind":"zone","zone":"z0001","feather_mm":...}              # a zone polygon
mask:   [ {"kind":"slope","min_deg":..,"max_deg":..,"soft_deg":..}, {"kind":"height","min_mm":..,"max_mm":..,"soft_mm":..},
          {"kind":"noise","seed":..,"scale_mm":..,"threshold_ppm":..}, {"kind":"zone","zone":"..","invert":false} ]   # multiplied; <= 4 entries
modes:  offset, level, smooth, ramp (EDIT-14)  +  plane {z_mm, slope_ppm, azimuth_mdeg}  |  terrace {step_mm, offset_mm, sharpness_ppm}  |
        noise {seed, scale_mm, octaves<=6, gain_ppm, amp_mm}  |  thermal {talus_ppm, passes<=64}  |  scale {pivot_z_mm, factor_ppm}  |
        patch {input:"<id of a declared raster input>", blend:"replace|add|max|min", edge_feather_mm}
```
- `thermal` = bounded Jacobi thermal relaxation (move height to neighbours when slope exceeds talus): an erosion-like smoothing that is order-defined and integer; hydraulic
  (particle) erosion is NOT offered (order-dependent, expensive, hard to make bit-identical across JS and Python) (HYPOTHESIS: thermal covers the visual need).
- `noise` = integer lattice value noise: hash(seed, ix, iy) with 32-bit integer mixing (Math.imul in JS), integer smoothstep, octaves summed in fixed order; no sin/cos/exp.
  Same seed = same terrain on every platform (parity test with vectors). A seed is data in the op; re-rolling = new op.
- `patch`: a heightmap import is a new INPUT, not op payload: the raster is declared in the region `inputs` with sha256, CRS, vertical datum and licence terms exactly like
  the DEM (ingest into the data root, own empty directory, never executed), and the op references it by id. The source stays untouched; the patch is read, resampled by the
  Field's bilinear rule to nodes, blended by weight. A licence/terms record is mandatory (item 21 'allowed to use' criterion, project non-commercial).
- Materialised delta is still sparse int32 over bounding windows; mask evaluation reads the BASE field plus earlier ops (slope/height masks therefore depend on op order, defined).
- Blend into surroundings: every area op has `feather_mm` (default = max(10 m, 4 cells)); evaluator property tests: delta == 0 outside polygon+feather; |gradient of delta| <= bound
  (reported, warn above a stated slope) so an unfeathered cliff is visible in the report (cliffs inside one cell are still not offered, EDIT-14).
- Heights stay absolute integer mm in the region vertical datum; level/plane/terrace use absolute z (EDIT-14 Q4).
- Limits (ESTIMATE; replace EDIT-14 caps for area ops only): area ops <= 256 per layer, touched nodes <= 8e6 per layer (2 m grid: 32 km2), polygon <= 256 vertices, thermal passes <= 64,
  node-evaluations <= 2e8. Support must lie inside the region (OPS_OUT_OF_REGION, as EDIT-14). Brush caps of EDIT-14 stay for `path` shapes.
- Refusals unchanged: bridge/tunnel/corridor zones (EDIT-14 Q3 default), adaptive/TIN terrain mode, privacy denylist. Region scale makes these refusals COMMON (a 2 km zone will often
  cross a bridge or the denylist); the UI must show the blocker as a polygon on the map so the human can cut the shape around it, never a bare error.

### 3.2 Cost at region scale (LOCAL-MEASURED, numpy float64 on a regular grid, nice 19; INDICATIVE only: the real evaluator is integer and will be slower, ESTIMATE 2 to 3 x)
| window | Field nodes (2 m) | polygon mask + edge distance | 8 thermal-like 5-point passes | 4-octave value noise | delta array (int32) |
|---|---|---|---|---|---|
| Fells 500 x 750 m | 94,376 | 4 ms | 4 ms | 3 ms | 0.4 MB |
| 2 x 2 km | 1,002,001 | 31 ms | 36 ms | 20 ms | 4 MB |
| 5 x 5 km | 6,255,001 | 236 ms | 383 ms | 116 ms | 25 MB |
Reading (DEDUCED): evaluating the overlay is NOT the bottleneck at any plausible scale (about 1 s for a 25 km2 stack of ten ops, ESTIMATE). The bottleneck is the compile of everything the ground
moves: roads, buildings, trees, kerbs follow the ground (EDIT-14 F3), so features per km2 scale the compile; at about 40 s per km2 (ESTIMATE) a 25 km2 edit would be about 17 min as a
whole-region recompile, twice for the diff (B0 cached; B1 new). Peak RSS of the Fells compile was 441 MB (EDIT-14); the overlay arrays add under 100 MB at 25 km2 (DEDUCED).
Not measured: a real compile beyond the Fells window (the repo's only cheap, public, single-window region); a 2 km compile was NOT run here (heavy; one job at a time).

### 3.3 Large support versus the EDIT-14 recompile-and-diff gate
Behaviour (DEDUCED): the gate remains SOUND (a changed feature outside Al is seen in released bytes) but gets WEAKER INFORMATION: with S large, Al covers most features, so Invariant L
only guards the border band. Keep it as is, and add two checks that do not model the compiler:
 1. Evaluator properties (cheap, pre-compile): delta is exactly zero outside shape + feather; integer overflow impossible within bounds; max gradient reported.
 2. Z-only for ground classes over ALL of S (EDIT-14 2.4 item 4): vertex count and indices equal, |dx|,|dz| <= 0.1 mm where y unchanged. This still catches a re-mesh at any scale.
Add a REPORT (not a gate) listing counts of changed buildings/trees/roads inside S, so a human sees "ground changed under 412 buildings".
Tile-level locality at region scale (DEDUCED from F1/F4): 100 m terrain tiles outside S+margin are bit-identical (pointwise, seamless; measured 15,750 coincident vertices with 0 mismatches
in EDIT-14), so a TILE fast path is safe for the terrain class: recompile only tiles intersecting S + neighbour buildings; verification still O2 on the released bytes. The fast path is the
EDIT-7 3.3 option B work (ESTIMATE 3 to 5 d) and is REQUIRED for areas over about 1 km2.
Adaptive/TIN modes (12 of 43 region files use `terrain_mode`) change topology with z, so the z-only check would fail legitimately: terrain_mode != grid stays REFUSED (EDIT-14), and a
region-scale design for adaptive terrain is a separate milestone (ESTIMATE 3 d, needs its own measurement).

### 3.4 Preview LOD (client)
- Coarse delta preview: evaluate the overlay on a decimated grid (cell 8 to 16 m for areas over 1 km2, 2 m inside the camera window) and displace the loaded baseline GLB terrain/road vertices by
  bilinear lookup (EDIT-14 2.5 formula). Marked APPROXIMATE with the hatch; buildings/trees/kerbs shown with their EDIT-14 measured error class (approximate).
- The stack (section 4) re-evaluates only ops after the edited one (prefix cache by op index) so dragging a slider is O(touched nodes) in a worker (WebWorker, ESTIMATE <= 100 ms per 1e6 nodes in JS typed arrays, HYPOTHESIS, to be measured in M-R2).
- Background compile: after Save, the window or whole-region compile runs through the existing `/api/compile` queue (latest wins); status preview-only -> compiling -> verified | refused.

## 4. UX: how a human drives all of this in 3D

Panels (extend editor3d.js; new tools; keys to be assigned in the milestone so they do not clash with v h t m g):
1. Zones tool (key `z`): paint a zone with a soft brush on the ground (discs unioned), or click a polygon, or pick an existing feature outline (a district, a park, a block). Paint is rasterised to a
   4 m mask while dragging and CONVERTED to a simple polygon (marching squares plus Douglas-Peucker, tolerance 1 cell, stated rule applied BEFORE preview so shown = saved) on release; stored as
   `zone.set`. Zones are named, coloured, lockable; list in a side panel; a zone shows as a tinted patch with an outline.
2. Look panel (selected zone, or whole region): a form generated FROM THE REGISTRY (group, label, unit, slider with bounds, "default / region / this zone" provenance chip). No hand-built form per knob: a
   new knob appears automatically, which is the user-visible side of Rule 3. Expert/structural knobs are folded, with a warning that structural values recompile everything.
3. Terrain panel: brush tools (EDIT-14) plus Area tools: Level, Plane, Terrace, Noise, Smooth, Relax (thermal), Scale, Patch; each takes shape = Zone / drawn polygon / brush; mask chips (slope range, height
   range, noise threshold, zone); sliders with live readout in metres. Slope-heat overlay and contour lines are shown while shaping (a display layer, not data).
4. Stack panel: the ordered list of terrain/scatter ops of the layer (name, shape, mode, mask thumbnail, eye toggle, seed with "reroll", drag to reorder = new ids, never mutating old ids), "solo", "revert to
   here". Disabling = an explicit revert op in later sessions (as EDIT-7 T8), no hidden state.
5. Inspector "Why?": click any point or feature -> EXPLAIN list: each knob that affected it, the winning rule, its zone/class, author, intent, and the lower-rank values it overrode.
6. Status bar: `preview (approximate)`, `compiling (x of N tiles)`, `verified (release id, op-set hash)` or `refused (<named feature/zone>)`. Before/After uses the compiled GLB (EDIT-9/10 route).
Generator as user (item 20): agents call `api.append_ops` with the same `zone.set`/`rule.set`/`terrain.sculpt` ops (author_class generator_agent, `intent` field, `why`); a "recipe" is just an op layer; recipes compose
by layer name. Human edits to rules feed the EDIT-4 tuning records (a rule edit is a correction signal naming knob, zone, direction). Item 29: neutral registry; adapter panels (facade, markings) appear only for the
selected adapter, and the neutral look description is shown first.
Privacy: the UI serves only the public-window release (UI-1 I4); the denylist gate applies to zone rings and terrain support (generic message); owner's home area stays out of fixtures and screenshots.

## 5. FAILURE CASES (each becomes a fixture)
| case | expected |
|---|---|
| unknown knob / scope not allowed / value out of bounds / wrong type | schema error naming op (OPS_BAD_VALUE, OPS_UNKNOWN_FIELD); never clipped |
| rule pinned to an old knob `rev` after semantics changed | OPS_STALE, layer refused until re-confirmed |
| registry and layer disagree on digest | OPS_STALE; build refuses |
| zone ring self-intersecting, duplicate, outside region, overlaps denylist | OPS_BAD_GEOMETRY / OPS_OUTSIDE_REGION / generic privacy refusal |
| two zones overlap with a conflicting rule | defined by `order` then id; EXPLAIN shows the loser; a warning lists overlapping pairs with differing values |
| feature straddles a zone border | one value at the representative point; documented; EXPLAIN says "decided at point P" |
| rule changes structural knob (grid, terrain_mode) | region scope only, expert tier, whole-region compile, locality gate off, banner |
| rule touches a knob that changes the ownership gate invariants (`GATE_T_MM`) | not registered as a knob (allowlist `invariant`); cannot be edited |
| area terrain op crosses bridge/tunnel/corridor/denied polygon | refused with a drawn blocker polygon; human re-cuts the shape |
| polygon op over the node budget | schema error with the node count; suggestion to split |
| noise on platforms: float/hash differences | integer hash and ppm arithmetic; parity vectors Python vs JS; release id equal (one platform available: HYPOTHESIS) |
| patch raster missing, changed sha, wrong CRS/datum, no licence record | refused at ingest/merge (existing pin check); stale -> OPS_STALE |
| partial write / crash during Save | atomic append (E6); compile runs from the pinned layer; incomplete release is never CURRENT |
| concurrent authors | compare-and-set `base_sha` (UI-1), ordered by id |
| big edit while compile queue busy | latest wins; progress shown |
| the diff gate reports changes outside Al | OPS_TERRAIN_NEIGHBOUR_CHANGED / OPS_NEIGHBOUR_CHANGED; fail closed, investigate, never widen Al |
| rule.set referencing a knob only an adapter reads, adapter not selected | stored, inert, listed as "adapter-only"; never changes neutral outputs |
| new code adds an unregistered tunable | CI fails (coverage test, ratchet) |

## 6. ACCEPTANCE CRITERIA (measurable; not to be relaxed to pass)
R-A1 Identity: layer with 0 rules/zones and `rules` flag on -> release id equals flag off; flag off -> bytes identical to `git archive HEAD` outputs (as EDIT-11 identity.sh). Registry defaults reproduce today's
     toy and Fells releases byte-for-byte (migration test per migrated knob).
R-A2 Precedence tests: property tests over random layers: order-independence of the file, P1-P4 of 2.4, EXPLAIN equals the actual resolved value for 1000 random (knob, point) pairs.
R-A3 Coverage test (2.7) passes with mutants killed; `legacy-pending` count recorded and non-increasing.
R-A4 Terrain evaluator: Python vs JS identical int32 deltas on 200 random ops over all modes incl. noise seeds; delta 0 outside shape+feather; two builds equal; thermal passes monotone-bounded.
R-A5 On the Fells window: 6 area ops (level pad, plane, terrace, noise, thermal, patch) in 2 places incl. one touching the window edge band and one near the shore: ground classes z-only, 0 seam mismatches, Invariant L
     holds, deterministic; zone-scoped `rule.set` (kerb height, building default height, tree size) changes only features within reach (Ch subset Al), else refused.
R-A6 Source immutability: sha256 of every pinned input (incl. imported patch) unchanged; overlay only in layer and release.
R-A7 UI: one drag = one batch; undo restores a byte-identical layer; Look panel built from the registry (adding a knob in a test registry adds a control with no JS edit); privacy refusal generic.
R-A8 Performance (ESTIMATE targets): evaluate 10-op stack over 1e6 nodes <= 3 s Python / <= 1 s JS worker; whole-window (0.375 km2) save-to-verified <= 60 s; a >1 km2 edit runs only after the tile fast path with
     verified result <= 5 min per km2-equivalent (to be MEASURED, not promised).
R-A9 Honesty: authored heights labelled AUTHORED in the ledger and excluded from the lidar validation; no AUTHORED height can appear as OBSERVED.
Review plan: reviewer from a different model family; give it the coverage test mutants, the precedence property tests and the differ mutants FIRST (EDIT-6 lesson); invariant-first design note stays before code.

## 7. MILESTONES (ESTIMATE, working days, one implementer plus review; EDIT-14 T0-T4 about 10.5 d is a PREREQUISITE for 3.x and is not repeated)
| M | content | days |
|---|---|---|
| R0 | registry file + harvest script (88 region keys + AST scan), `Rules.get` accessor with runtime trace, coverage test + ratchet, allowlist triage of the first 100 constants | 4 |
| R1 | `o3e.ops/3`: `zone.set`, `rule.set`, resolver + EXPLAIN, pin and build-key digest, identity tests; migrate ~30 high-value knobs (kerb, road widths, building defaults/heights, tree defaults and site rules, shore, ramp) | 6 |
| R2 | terrain.sculpt extension: polygon/zone shapes, masks, plane/terrace/noise/thermal/scale modes, JS parity, bounds (on top of EDIT-14 T0/T1) | 5 |
| R3 | differ generalisation: declared `reach_mm`, rule-scope Al, class/region degenerate report, z-only over S, mutation tests | 3 |
| R4 | editor: zones tool, Look panel from registry, Stack panel, Why? inspector, area tools, blocker polygon display | 8 |
| R5 | scale: tile fast path (incremental compile) + coarse-grid LOD preview + worker evaluator; `patch` import with ingest and licence record; measure a 2 km window | 8 |
| R6 | long tail: migrate remaining knobs (about 150 to 250 true knobs at 0.25 to 0.5 d each, parallelisable; adapter registry for facade/markings first) | 40 to 100, incremental, ratchet-driven |
| total to the "no new code-only knobs, area terrain, zone rules" milestone (R0-R5) | | about 34 (range 26 to 46) plus EDIT-14 10.5 |
Order proposal: R0 first (stops the leak immediately), R1 and EDIT-14 in parallel, R2, R3, R4, R5; R6 continuously.

## 8. OPEN OWNER QUESTIONS (max 5; default = recommended; AskUserQuestion-ready)
Q1 Rules as ops: put zones and rules in the SAME op log (`o3e.ops/3`) as the building/tree/terrain edits, or in a separate "rules file"? Options: one log (default: one authority, one undo, one author library) / separate file.
Q2 Scripting: allow an embedded script layer as an escape hatch? Options: No, use data rules, the modifier stack and bounded formula nodes (default) / yes, a sandboxed language later / yes now.
Q3 Enforcement: from now on every new tunable must be registered and a CI test fails on a new code-only knob; the existing ones (about 66 undeclared params, up to about 770 constants) are burned down by a ratchet. Accept the small extra cost to every future generator change? Default yes.
Q4 Scale: first target region-scale tools for windows of about 2 x 2 km (about 1 million ground nodes, needs the tile fast path) or the whole region at once? Default: 2 x 2 km first; whole region only after a measured incremental compile.
Q5 Authored terrain: procedural shapes (noise, terraces, imported heightmaps) are artistic, not measured. May they enter the compiled world, labelled AUTHORED in the ledger and excluded from the lidar-based accuracy checks? Default yes, labelled, with a warning chip in the editor.
(Settled by item 31 and EDIT-14 defaults, not asked again: engine-neutral, deterministic, sources untouched, terrain fail closed with no override, refuse near bridges/corridors, level to absolute heights, generator uses the same mechanism.)
