# COLOR-1 design note: ground colour, anti-repetition, roof colour, brick tint (design only, no measurement run)

- Task: COLOR-1 (design agent). Date 2026-12-10. Labels as in AGENTS.md. A game-test pause is in force: this note is
  from reading only. Every number below is either a code constant (quoted with file:line), a value copied from an
  earlier measured file (named), or a pre-registered bar (ESTIMATE). Measurements are listed as PENDING CPU steps.
- Inputs read: research/places/cmp1/REPORT.md (5.3, 5.4, 5.9), handoffs/GAME-12-result.md, DESIGN_TEX1.md,
  DESIGN_FELLS5.md, DESIGN_ROOF1.md, DESIGN_PAV1.md, research/places/LIDAR_USES.md (6.7), matlib.py, road.py,
  look.py, level.py, facade.py, facade_tex.py. Google imagery is a comparison aid only and is never a colour source
  or texture source (CMP-1 rule kept). Owner photos: measurement only (a number per class), never texture.
- Not touched: PAV-1 (plaza brick extent and paving override, paving.py). COLOR-1 only changes what colour and
  pattern a surface class is drawn with, never which surface a place has.

## 0. The one root invariant
A surface's drawn colour is a pure function of (surface class, evidence record, stable id), decided in ONE module,
with an explicit evidence order and a label. Today there are four independent places that invent a colour
(road.py constants, FELLS-5 data file override, facade_tex palette + matlib steps, roof_flat proxy), so a fix in one
leaves the others inconsistent. The design adds one table and one resolver; existing owners call it, nobody else
holds a colour constant for these classes.

## 1. Ground colours

### 1.1 Current albedos (all DEDUCED by reading; sRGB column = linear^(1/2.2), rounded)
| class | where defined | current albedo (linear) | about sRGB | label in code |
|---|---|---|---|---|
| sett (granite) | road.py:51 `SETT["albedo"]` used by sett_maps road.py:1877 | 0.20 x per-stone 0.88-1.12 | 123 | ESTIMATE |
| sett, "varied" | road.py:1973 varied_maps, mean forced to measured colour via `_match_mean` road.py:1943 | only when a data file carries `surface_colours.sett` | file value | LOCAL-MEASURED (photo patches) |
| brick paver | road.py:1891 brick_maps / road.py:2043 varied: CC0 `paving_brick_red` colour map as shipped | whatever the CC0 map is (not read here: PENDING P1) | unknown | CC0 set |
| concrete sidewalk | road.py:1909, SIDEWALK["albedo"] road.py:116 | 0.36 | 160 | ESTIMATE |
| kerb granite | road.py:STYLES granite_curb 0.22; concrete 0.30-0.32 | 0.22-0.32 | 128-155 | ESTIMATE |
| boards | road.py BOARDS albedo | 0.16 | 112 | ESTIMATE |
| asphalt, paving_block, open_paving, grass, soil | released CC0 sets via look.py:55-64 GROUND (macro N=4, amp 0.04-0.12) | set maps | n/a | CC0 |
| flat roof | level.py:25 `facade_generic` up -> `roof_flat` = Asphalt010 proxy (research/demo-3-assets.md:46) | dark asphalt | n/a | proxy |

- The only measured ground numbers in the repo are the FELLS-5 photo patches (data root `build/tmp/fells5/colours.json`,
  copy of the private waterfront file): sett lin 0.0802/0.0742/0.0762 (luminance 0.0756, p10-p90 0.023-0.125),
  concrete 0.153/0.138/0.144 (0.142), kerb 0.1195/0.1119/0.107 (0.113). LOCAL-MEASURED as photo patch medians,
  ESTIMATE as albedo (exposure unknown). Against the code constants: sett constant is 2.6x the measured luminance,
  sidewalk constant 2.5x, kerb constant about 2x. This agrees in direction with CMP-1 ("setts too light"). DEDUCED:
  the CMP-1 and GAME-12 levels were built WITHOUT the waterfront colour file for the carriageway (otherwise the sett
  would already be 0.0756). Check first (PENDING P2: read the build reports of fellspoint_12/14/16 for
  `surface_colours`).
- Brick "pale salmon" ground (CMP-1 5.3): the ground brick is the CC0 paver colour map; the salmon reading can come
  from the map itself, from `_match_mean` (road.py:1943, forces the measured mean per channel and can push saturation),
  or from sRGB/linear mixup (TEX-1 flags sRGB handling a HYPOTHESIS). Not decidable by reading. PENDING P1.

### 1.2 What legal measurement can fix a colour
| source | usable? | terms | what it gives | limit |
|---|---|---|---|---|
| OSM `surface=sett|cobblestone|bricks|paving_stones|concrete|asphalt` | yes (already read: road.py:50 SURFACE_LOOKS) | ODbL | class, not colour | no colour tag on ways; OSM `colour=*` on surfaces is rare (HYPOTHESIS, count PENDING P3) |
| OSM `roof:colour`, `roof:material`, `building:colour`, `building:material` | yes | ODbL | wall and roof colour where tagged | roof coverage about 0.4 % (task statement, ESTIMATE; recount PENDING P3) |
| USGS 3DEP lidar intensity (held tile, public domain; LIDAR_USES.md 6.7) | yes, legal | public domain | relative NIR reflectance per class: ground median sett 13,287, asphalt 12,602, concrete 17,842, paving stones 15,938 (LOCAL-MEASURED, 16-bit units) | NIR at 1064 nm, uncalibrated, range/angle dependent, ground 2.8 pts/m2; gives an ORDERING and a ratio between classes (concrete about 1.34x asphalt, sett about 1.05x asphalt), not an sRGB albedo. It says the sett is NOT darker than asphalt in NIR, so it cannot support "darker setts" on its own (DEDUCED). Use only as a sanity ordering. |
| owner-provided photos, or CC BY-SA street photos as in FELLS-5 | measurement only | photo-derived facts stay PRIVATE (FELLS-5 W7) | patch median colour per class | exposure and white balance unknown; n small; the numbers are derived facts, never pixels. Whether a derived number may sit in a PUBLIC rule table is a licence question for the owner (Q1 below). |
| MD iMAP orthophoto 2023 | EXCLUDED (FACT-1) | restricted | none | not used |
| Google Earth / Street View | NO | not a truth or texture source | comparison only | not used as input |
| Published albedo literature (heat-island albedo tables for aged concrete, brick, granite, asphalt) | possible PUBLISHED prior | to be read | class albedo ranges | NOT READ in this task: insufficient evidence now; PENDING P4 must cite real sources before any value is labelled PUBLISHED |

### 1.3 ONE rule (proposed): `surface_colour(class, region, evidence)`
New module `compiler/adapters/beamng/surface_colour.py`, opt-in `--surface-colour-rules`. Evidence order, first hit wins, each result carries a label:
1. OBSERVED colour from a data file (existing FELLS-5 `surface_colours`, lin_rgb 0.01-0.9): unchanged, takes
   priority (label as in file).
2. OSM `colour=*` on the feature, if present (class-bounded: the colour must lie within the class's allowed CIELAB
   box of rule 3, else refused and counted).
3. Region/class prior table `ground_priors.json` (version, region key "US-mid-atlantic"), one row per class:
   `lin_rgb` mean, allowed dL* spread, patch amplitude. Label INFERRED. Initial values come from the FELLS-5 measured
   patches (classes sett, concrete, kerb) after the licence question Q1 is answered, and for classes without a
   measurement (brick paver, boards, asphalt, paving_block) from PUBLISHED sources PENDING P4. Without that, only the
   three measured classes change and the rest stay as they are (no invented numbers).
4. Else the current constant (unchanged behaviour).
Per-instance variation: a deterministic step from sha256("o3e-color1:" + stable id) within the allowed spread (same
construction as matlib `_h`, matlib.py:~63), so adjacent features of one class differ a little and the result is
reproducible across restarts and platforms.
Colour consumers: `road.varied_maps` is already the sink (road.py:1973, `_match_mean`). Change: when the rule returns
a colour, the look is drawn "varied" (this also delivers section 2 for free: the same call). The set tints (`SET_TINTS`,
waterfront.py:54) stay as they are.

### 1.4 Owners, readers, writers
- Writer of constants today: road.py:51,116 (and kerb styles road.py:~100); level/look sets (look.py GROUND);
  waterfront.py:105-112 validates the FELLS-5 colours and returns them (waterfront.py:299-303); road.py:480
  `self.colours` stores them; road.py:1475-1481 `write_maps` consumes them.
- Readers: the package materials only. Collision, geometry and UVs are unaffected (visual only).
- New: one resolver; road.py:480 gets `colours` from `overrides` OR the resolver (resolver wins only if the flag is
  set and no OBSERVED colour exists).
- PAV-1 (paving.py) decides WHICH triangles are brick; it must call the same resolver for the brick look so the plaza
  and the sidewalks share one brick colour (coordinate; do not duplicate).

### 1.5 Failure cases
- No flag: old path, byte-identical (acceptance G0). Flag with a missing/invalid table: refuse the build (fail closed).
- Feature id reused between releases: same colour (hash of id), acceptable; document.
- An OSM colour that is a wild value (blue sett): refused by the class box, counted.
- Measured value from a private file in a public table: licence gate Q1 before shipping.
- Linear/sRGB confusion (look.py `material_info` uses `(c/255)^2.2` while roads store linear): the resolver takes
  LINEAR in, converts once, and the test checks a known swatch round trip.
- Two features that meet at an edge but have different hash steps: step is per FEATURE, so a seam can appear inside
  one continuous surface that the release split in several features. Mitigation: bound the step to +-6 % luminance
  (below), and use one id per connected surface where the release provides it.

## 2. Anti-repetition at distance

### 2.1 What exists and what the writer can express
- Sett without a measured colour: 1 tile of 1024 px per `SETT["period_m"]` = 2.0 m (road.py:51, :1844), i.e. the
  regular repeat the game test saw. Brick: 1.6 m (road.py:52). Sidewalk: 2 x 1.524 m (road.py:118).
- With a measured colour: "varied" 2048 px tile covering VARIED_SCALE = 4 base periods per axis (sett 8 m, brick
  6.4 m, sidewalk 6.1 m; road.py:122, :1973) with low-frequency patches (`patches`, road.py:1980) that are periodic
  over the tile. So the existing code already helps, but only behind the data file and still repeats every 6-8 m.
- Daylight GROUND sets (asphalt, concrete, paving_block, grass): macro N = 4 tiles x 2048 px with a periodic
  macro_field (look.py:25-37, GROUND table look.py:55-64): visible repeat is 4 x the set repeat.
- Material JSON writer `level.material_json` (level.py:138-156) emits ONLY `Stages[0]` with baseColorFactor, base,
  normal, roughness, AO maps, `groundType`, `doubleSided`, alpha test. It cannot express a detail map, a macro/mask
  second texture, UV rotation, or vertex colours. The v1.5 `detailMap` was deliberately NOT used because its colour
  space and centring are unverified (DESIGN.md:708, handoffs/DEMO-22-final.md:106). Triplanar is not a Material field
  here at all. Vertex colour needs a COLOR_0 channel in the DAE writer (not present, DEDUCED from dae.py use of
  P/N/UV/T only; PENDING P5: confirm). So the only expressible tools are (a) bigger baked textures, (b) more
  materials, (c) per-triangle UV transforms by the builder.

### 2.2 Options compared (ONE chosen)
| option | effect | cost | risk |
|---|---|---|---|
| A. bigger single tile (e.g. 4096 px over 16 m) | period doubles | 4x texture memory (64 MB RGBA each at 4096) per look | GPU memory; game RSS max was 2.26 GB; diminishing |
| B. detailMap macro layer | cleanest | none in writer yet | colour space unverified: needs an in-game test; blocked now |
| C. per-FEATURE UV offset + rotation (90 deg steps, mirror) | decorrelates features | tiny | joints misalign at feature seams where the release split one surface; world-anchored UV today was chosen on purpose (FELLS-5: "UVs are world-anchored per feature") |
| D. K material variants per look, chosen per 8 m world cell by hash, cell edges on kerb/feature borders only | decorrelates large areas, effective period about K x period | K x textures (K = 3: 3 x 16 MB RGBA at 2048 px) and K x draw calls per tile for that look | variant seams inside one continuous street; mean colour and low-frequency amplitude must match within tolerance |
| E. macro tone baked into variants (tone steps per cell, +-4 % luminance) | breaks the "fabric" look | zero extra | tone steps visible if > 6 % |
Chosen: **A + D, K = 3, no UV rotation**: bake 3 variants of each ground texture with independent seeds (same colour
mean, same period), assign a variant per triangle from a hash of (look, 8 m cell index). Seams between variants
fall on irregular sett/brick joints, where a phase jump is not visible; low-frequency patches of the three variants
are generated with the same amplitude and the SAME mean (enforced and tested). Rejected: B (unverified, cannot ship;
keep a pending in-game experiment E1), C (seam risk), E alone (does not break the joint pattern repeat). Combined
effective period for the sett: about 3 x 8 m cells staggered by the hash, so no lag shorter than the world cell grid
shows a coherent repeat. Opt-in: `--ground-variants K` (K = 1 is today).

### 2.3 Failure cases
- Variant seam on a straight kerb line: tolerated (a kerb is a real boundary); acceptance checks no seam lies INSIDE a
  single released feature more often than once per 8 m cell, by construction.
- Draw calls: +2 materials per look per tile. Count and cap in the report; bar below.
- Determinism: variant index = sha256 of (look, cell ix, cell iy) mod K; no RNG state.
- Collision: untouched (visual only); `check --obstruction` unchanged.
- Colour mismatch between variants (visible stripes): test T3 below.

## 3. Flat-roof membranes and roof colour

### 3.1 Current state (DEDUCED by reading)
- Every up-facing face (n_z >= 0.7, level.py:ROOF_NZ, build.py:104) of a release building with material
  `o3e.mat.facade_generic` is drawn with the `roof_flat` set = Asphalt010 (level.py:25; look.py:61 roughness 0.88, no macro).
  So flat AND sloped lidar roofs are one dark grey. (CMP-1: monotone aerial.)
- Facade-generator steep roofs: `o3e_v_gen_roof_tile` (facade.py:268, :2435) -> matlib.roof() renames to `roof_slate` for
  pre-1940/masonry_old (matlib.py roof(), no tint) else the dark clay tile set.
- ROOF-1 elements: flat-colour materials (roof_elements.py:48-52: brick 0.36/0.17/0.13, stone, metal, slate 0.20, render).
- OSM roof tags: `roof:material` is read into `roof_material_class` only as OBSERVED/UNKNOWN (compiler/real/buildings_detail.py:2032-2040) and
  does not reach colour. `roof:colour` is not read anywhere (grep: no match, DEDUCED). Coverage about 0.4 % (task statement,
  ESTIMATE; recount PENDING P3).

### 3.2 Evidence order and fallback per roof class (ONE rule, inside the same resolver, class `roof`)
Roof class from geometry (lidar-derived shapes if `--building-shapes`, else the release): flat if every drawn up face is
< 10 deg (DEDUCED threshold, ESTIMATE), pitched otherwise; and from year/use/area as already computed in facade layout records.
1. OBSERVED: OSM `roof:colour` (parse names/hex, class box check) or `roof:material` (metal -> light-grey metal, roof_tiles -> terracotta,
   slate -> slate, tar_paper / gravel / concrete -> mid grey), owner fact in a data file.
2. Lidar-derived relative brightness class (HYPOTHESIS, pending test): per-roof median 1064 nm intensity relative to the tile's building-roof median,
   bright/dark tercile. USGS data, legal. Uncalibrated: used only to choose between "light membrane" and "dark membrane"
   within a flat roof, never to set a colour. Accepted only if P6 (below) shows it separates OSM-tagged roofs better than chance.
3. Class prior, INFERRED (CMP-1 reading of the real Fells roofs: mostly light membranes, black slate rows):
   - flat, footprint >= 250 m2 or non-residential use: light membrane (sRGB about 170-190 grey-white, rough 0.85);
   - flat, small rowhouse (< 250 m2, residential, pre-1940 class): dark built-up/mod-bit (sRGB about 70-90 grey) with a hash step;
   - pitched, pre-1940 (matlib already): slate dark (exists); pitched, later: asphalt shingle mid grey-brown (sRGB about 95-110);
   - metal standing-seam where use=civic and OSM says so only.
   Values are INVENTED-within-ESTIMATE and carry the INFERRED label in the report; they get replaced when P3/P4 return measured/published numbers.
4. Else the current `roof_flat` (unchanged).
Per-building step: sha256("o3e-color1:roof:" + fid) -> +-6 % luminance, +-2 chroma (CIELAB), reuse of matlib tint grid style (matlib.py:114-130 kL/kb idea).
Mechanism: a new roof class material `o3e_v_roof_<class>_<step>` made as `roof_flat` map recoloured by luminance ratio in matlib's "luma" mode
(matlib.py:write_maps), so grain, normals and roughness stay. Bounded material count: classes (4) x steps (3) = 12.
Owner: `surface_colour.py` decides, `build.py:85-104` (release-building naming) calls it per building id; `matlib.roof()` calls it for generated steep roofs. Needs a read
of build.py:85-110 by the implementer to put the per-building call exactly where roof faces get a material (PENDING P7).

### 3.3 Failure cases
- Building mixed flat and pitched parts: decided per building by the largest up-facing area share.
- Reused fid: same result; restart/platform: pure hash.
- Wrong membrane colour (a real dark roof drawn light): bounded because the class prior is a coin by footprint; accepted, labelled INFERRED.
- Lidar intensity misleads (wet roof, angle): used only inside a flat roof, gated by P6; otherwise ignored.
- Rooftop elements (ROOF-1) keep their own materials; must not be recoloured by this rule.
- Collision unchanged (visual only).

## 4. Facade saturation and too-dark brick

### 4.1 How the brick tint distribution is chosen now (file:line)
1. Palette entry per building: `_pick(rng, walls)` weighted, rng seeded from the facade group or fid (facade.py:2416, :649-663, :1998);
   Fells weights `_ROW_WALLS` (facade.py:133): brick_red 6, redbrown 4, salmon 3, orange 1, brown 2, painted x7 (white 2, cream, grey, blue, green, yellow, red 1 each).
   Observed wall facts bypass the draw: `nearest_wall` in CIELAB (facade.py:480, :2096).
2. Palette colours (sRGB): brick_red (150,62,42), brick_orange (170,86,50), brick_salmon (172,98,72), brick_dark (66,46,40), brick_purple (92,54,54),
   painted: vermilion (200,82,58), coral (214,118,96), teal, turquoise (92,172,170), pink, sky, mustard (facade_tex.py:23-72).
3. TEX-1 library, per building and palette entry: structure set by era (matlib.py `_structure`), target mean = 0.82 colour + 0.18 mortar moved in CIELAB by
   (kL*sL, kb*sb), kL from `_h(fid)[1] % 3 - 1` in {-1,0,+1}, kb = 0 for the prior (matlib.py `wall()`), sL/sb default 4/3 or measured median clipped to [2, 8]
   (matlib.py attach, DEFAULT_RANGE). Texture: CC0 colour map scaled per channel so its MEAN equals the target ("gain" mode, matlib.py write_maps),
   mortar and per-brick variation kept; AO map multiplied only for paint/stone, not for gain mode.
4. Facade shading elsewhere: face shading and AO are the engine's; no per-building exposure control.

### 4.2 Deduced causes (HYPOTHESES, each testable from the written PNGs without a game run)
- Over-saturated: (a) the palette includes high-chroma entries with weight (brick_orange, brick_salmon, painted vermilion/coral/turquoise/mustard);
  (b) per-channel gain scaling keeps the CC0 map's own chroma while moving the mean, and clipping at 255 hits highlight channels (R first)
  for light entries; (c) painted mode multiplies one flat colour by luminance so chroma is exactly the palette's.
- Too dark: (a) kL = -1 on an already dark entry (brick_dark/purple/brown) gives about -4 L*; (b) gain mode of a dark target against a
  map with dark mortar and AO can push below visibility; (c) the 2.2-gamma vs sRGB mismatch (matlib.material_info uses c^2.2, maps are sRGB):
  matters only for the flat fallback, not the PNG; (d) engine exposure at the shot (not our code). (b) and (d) are not distinguishable by reading.

### 4.3 Bounded fix (opt-in `--brick-tint-bounds`)
- Clamp, in CIELAB, the final per-material brick target to an envelope E: L* in [Lmin, Lmax], chroma C* <= Cmax, for unpainted brick classes only;
  painted entries use their own envelope (C* <= Cmax_paint, L* >= Lmin_paint). Applied inside matlib.wall() after the tint step; nothing else changes.
- Values (ESTIMATE, to be pre-registered after P8 measures the current distribution; defaults until then, none shipped): Lmin 28, Lmax 62, Cmax 38 for unpainted brick.
- Weights: lower brick_salmon and brick_orange in `_ROW_WALLS` only via a style-set variant selected by flag (facade.py:133 unchanged by default).
- Per-house value variation (CMP-1 5.9) is already provided by kL (3 steps); widen to 5 steps (-2..+2 x 2 L*) under the same flag so
  the spread stays but extremes are bounded by the envelope.
- Failure cases: clamp changes the colour of an OBSERVED wall (an owner fact says dark brown): observed colours are NOT clamped (evidence wins), only priors and steps;
  reused fid -> same; materials whose target is already inside E must produce identical PNG bytes (test T6).

## 5. Pre-registered measurable bars (ESTIMATE; written before any measurement; all PENDING)
Common: runs on CPU only after the coordinator lifts the pause; one timing-sensitive job at a time; `nice`. Tool is a new `tools/eval/color1_check.py` reading generated PNGs only.
- G0 default identity: no new flag -> `diff -rq` against a HEAD-code build EMPTY (Fells fellspoint_12 inputs and Rotterdam demo35).
- C1 colour distance (ground): for each class with a rule, mean CIELAB of the generated colour map vs the class rule target: dE76 <= 3 and the
  spread (p10-p90 luminance) within the rule's allowed band. For the three measured classes also vs the FELLS-5 patch values: dE76 <= 6 (exposure unknown,
  so a sanity bound only).
- C2 ordering: mean L* of sett < sidewalk concrete < paving block (the same ordering as the measured patches 0.0756 < 0.142 for sett < concrete).
- R1 repeat metric (world patch 64 m x 64 m, 1 px = 5 cm, luminance high-passed with sigma 1 m; normalised 2-D autocorrelation; mask the central lobe radius 0.5 m;
  R = max autocorrelation over lags 1.0-16 m): baseline (current, no flag) measured first; bars: R_new <= 0.5 * R_baseline AND R_new <= 0.25 for sett, brick, sidewalk. A
  null control: white noise must score R < 0.1; a deliberately tiled copy of one base tile must score R > 0.6 (validates the metric on invalid fixtures).
- R2 variant match: the K variants of a look have mean luminance within 2 % and mean chroma within 1 dE of each other (no stripes).
- R3 cost: extra materials per tile <= 2 per look; package size increase reported; game RSS delta (later, in-game) < 150 MB.
- A1 roofs: the flat roofs' mean L* distribution has at least 3 distinct classes present (not one grey); the share of light-membrane roofs among flat roofs with
  footprint >= 250 m2 is 100 % by rule (a consistency test, not a truth claim). Truth bar (only with measured evidence P3/P6): on OSM-tagged roofs,
  class agreement >= 70 % or the rule is not enabled (HYPOTHESIS gate).
- A2 roof elements untouched: ROOF-1 element materials byte-identical.
- B1 brick envelope: after the fix, 100 % of prior-derived unpainted brick targets satisfy E; observed ones unchanged (hash equal).
- B2 saturation: the 95th percentile C* of unpainted brick targets <= Cmax; clipped pixels (any channel = 255 or 0) in each brick colour map <= 0.5 %.
- B3 darkness: mean L* of every brick colour map >= Lmin + 2 (mortar and AO included).
- Review gate for the look: after the game test pause, one close brick shot, one aerial of flat roofs, one sett street at 60 m, before/after, judged by the owner (not a bar).

## 6. Fail-first test plan (compiler/tests/test_color1.py, written before the implementation)
All tests are pure and CPU-light (tiny tile sizes via parameters).
- T0 default identity: build maps with no flag; compare with the committed golden bytes (fails on HEAD only if someone changes the default).
- T1 resolver: given classes sett/concrete/brick/roof and evidence (observed, OSM colour, prior, none): the evidence order holds; a bad OSM colour is refused; the table fails closed if invalid
  (missing class, lin_rgb out of 0.01-0.9, unknown region). Fails on HEAD (module missing).
- T2 determinism: same id -> same step across two processes and a different `PYTHONHASHSEED`; sorted-iteration independent.
- T3 repeat metric: noise < 0.1, tiled copy > 0.6 (validates the metric); generated K = 1 sett tile scores above the bar; K = 3 scores below; fails on HEAD (no K).
- T4 variants: K variants have equal mean luminance within 2 %; variant index depends only on (look, cell).
- T5 roof classes: flat small, flat large, pitched pre-1940, pitched later, observed `roof:colour`: each gets its class and bounded step; roof elements not recoloured.
- T6 brick envelope: priors outside E are clamped, inside E byte-identical, observed unchanged; clipped-pixel and mean-L* bounds hold on the actual PNGs.
- T7 invalid fixtures: table with swapped sett and concrete values must fail C2; table with a negative dL spread must be refused.
- T8 linear/sRGB round trip against a known swatch.

## 7. Cost, order, dependencies
| step | work | CPU after pause | risk | order |
|---|---|---|---|---|
| S1 brick tint bounds (section 4) | matlib.wall clamp, small | minutes (write PNGs only) | low | 1 (cheapest, directly addresses GAME-12 dark/saturated) |
| S2 ground colour resolver + sett/concrete/kerb priors from measured (section 1) | one module + table + call at road.py:480 | minutes | licence gate Q1 | 2 |
| S3 variants K = 3 (section 2) | road.py maps and triangle->variant hash in the paving UV path | tens of minutes (2048 px x 3 x looks) | seams, draw calls | 3 |
| S4 roof classes (section 3) | resolver class + build.py hook + matlib luma recolour | minutes | hook location unread (P7); truth unknown | 4 |
| S5 brick paver colour (CC0 map + `_match_mean`) | needs P1 | minutes | coordinate with PAV-1 | with S2 |
Why this order: S1 is local and bounded; S2 reuses the existing measured path and fixes the largest visible error (sett too light) with no new texture work;
S3 needs S2's colour to exist; S4 needs the roof class machinery and a measurement; S5 waits for PAV-1 to land.
Estimate: S1 0.5 day, S2 1 day, S3 1.5 days, S4 1.5 days (ESTIMATE).

## 8. Pending CPU/measurement steps (not run)
- P1 read mean linear colour and chroma of the CC0 `paving_brick_red` colour map and of the written brick PNGs of fellspoint_12/14 (salmon cause).
- P2 read build reports of fellspoint_12/14/16: is `surface_colours` present? which `lin_rgb` applied to the carriageway sett?
- P3 count OSM `roof:colour`, `roof:material`, `building:colour`, `colour` on ground ways, in the box.
- P4 find and READ (cite real) published albedo ranges for aged brick pavers, granite setts, weathered concrete, asphalt shingle, TPO/EPDM membranes; until then no value is labelled PUBLISHED.
- P5 confirm no COLOR_0/vertex colours in the DAE writer (dae.py) and that in-game detailMap is still unverified (experiment E1, needs a game test, not now).
- P6 lidar intensity per roof vs OSM-tagged roofs: does it separate light/dark? (the HYPOTHESIS gate for roof step 2).
- P7 read build.py:85-110 and place the per-building roof material hook.
- P8 current distribution of brick targets (L*, C*) for the Fells build: percentiles, share clipped, to set E.
- P9 baseline R1 on the current textures.
Pre-registration hash: sha256 of this file is recorded in handoffs/COLOR-1-1.md at write time, before any P-step result is written.

## 9. Open questions for the coordinator and owner
- Q1 may numbers derived from private CC BY-SA photo patches (FELLS-5) appear in a public prior table? (Else priors wait for P4.)
- Q2 are the measured sett luminance (0.0756) and the others acceptable as albedo targets despite unknown exposure (ESTIMATE)?
- Q3 flag names, and whether `--ground-variants` and `--surface-colour-rules` may become default for Fells only after owner approval.
- Q4 coordinate S5 with PAV-1 so the plaza brick and sidewalk brick share one resolver call.
