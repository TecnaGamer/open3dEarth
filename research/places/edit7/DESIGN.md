# EDIT-7 design: a direct-manipulation 3D art editor (browser three.js, engine-neutral)

- Task EDIT-7, role DESIGN (no code in compiler/, no commit). Author model Sonnet 5.5. Date 2026-12-13.
- Status: DESIGN ONLY. Every choice is provisional and reversible (AGENTS.md rule 5). Nothing here is a decision.
- Basis: owner items 20, 28 and 29 of requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md; research/places/edit5/DESIGN.md (Part 1,
  section 10); edit6/DESIGN_ADDENDUM.md; ui1/{DESIGN,HOWTO}.md; code compiler/ops/{api,schema,cli,merge,certify}.py, compiler/ops/ui/.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. No place coordinates appear in this file.
- Mockup: research/places/edit7/SKETCH.html (static, open in any browser).

## 0. Summary
1. The editor is a thin tool layer over the existing viewer. Each manipulation becomes one or more `o3e.ops/1` ops written through
   `compiler/ops/api.py` (the ONE write path; the generator uses the same library). The browser never writes anything else.
2. Two looks of the same edit: an INSTANT approximate preview computed in the browser from the ops (display only, never saved), and an
   AUTHORITATIVE re-compile of the touched area (EDIT-6 recompute-and-certify). The page always says which one it is showing.
3. The "final look" is defined by an engine-neutral appearance description (owner item 29): glTF metallic-roughness materials with
   stable `o3e.mat.*` ids, a neutral sun/sky/tonemapping profile. BeamNG (and any other engine) is an adapter plus a "how it will differ" note.
4. Order: buildings first (M1), then materials and features (M2, M3), terrain last (M5), because buildings are the only family whose ops
   and certificate already exist (EDIT-6), and terrain needs the unbuilt DTM overlay and a global-dependency proof.
5. Measured now (section 3.4): the full Fells window compiles in 20.6 s, the toy in 1.3 s. A touched-area re-compile is NOT yet possible
   as a smaller job: the pipeline compiles the whole region. Sections 3.4 and 8 treat this as the central performance risk.
6. Finding (LOCAL-MEASURED, blocks M1): `ops apply` of a single `building.set` on the Fells window fails after the compile with
   `TERMS_LICENCE_MISMATCH` (observation licence `...3DEP-Terms AND ODbL-1.0 AND ODbL-1.0` vs terms `...3DEP-Terms AND ODbL-1.0`). The toy
   applies fine (2.0 s). Cause not diagnosed (design agent, no code edits); it looks like a duplicated licence term in the pinned region of the
   window path. See unknown U1.

## 1. The experience (what an artist does)
Principles. One screen: viewport (about 80 percent), a narrow tool strip at the left, an inspector at the right, a bar at the bottom with
undo, redo, change count, "Re-compile area" and "Save changes". The viewport shows the final look all the time (no "wireframe mode first").
Hidden by default: ids and source keys, provenance, op JSON, intent/why/confidence (they get defaults: intent "style", author from the
launch arguments), units other than metres, the grid, the raw op list. One click away: "Details" in the inspector (ids, source, provenance),
"Op list" (the log, with remove), "Before / After" in the top bar, "Look" switch (neutral, BeamNG, glTF), "Help" (one-page cheat sheet).
First-time design: the tool strip shows only 7 tools with letter keys; hovering a handle names it; every drag shows a number tag next to
the cursor (for example "height 9.0 m to 11.4 m"); Esc cancels any drag; Ctrl+Z always works; nothing is written until Save, and Save
is a plain "Save changes" (it appends ops, then offers the re-compile).

Eight walk-throughs (T1 to T8). Each says what the ops are (section 2.3 has the shapes).
- T1 Drag a building corner or edge. Click the building: it gets white handles on every footprint vertex and edge midpoints (edge drag moves
  the edge parallel). Dragging snaps to: other building vertices and edges (so neighbours stay touching or apart), road and footway edges,
  a 0.5 m grid (toggle in the strip), and right angles from the neighbouring edges (angle snap marker). Alt disables snapping. During
  the drag the footprint and walls follow instantly (preview). Release: a "Footprint ok" badge appears, or a red "overlaps a neighbour:
  allow?" with a one-click "Allow touching" (sets `neighbours: allow`). Ops: ONE `building.replace` per finished drag (not per mouse move).
- T2 Push-pull height. With a building selected, the top face has an up arrow. Dragging it changes the height with the number tag; double-click
  the tag to type a value; a small "storeys" stepper sits in the inspector. Snaps to whole storeys (storey height from the profile) unless
  Alt is held. Ops: `building.set {height_mm}` (or `levels`).
- T3 Change roof shape. Roof section in the inspector: a picker of 5 pictures (flat, gable, hip, shed, mansard-lite is a later stage), a
  ridge-direction handle in the viewport and a pitch handle. The preview shows the shape at once. Today the pipeline emits
  "LoD1-like extrusion" (flat roofs only, from the building attribute dump), so the authoritative result needs a roof-shape generator in the
  compiler (unbuilt; milestone M4, until then the picker is greyed with "needs roof model"). Op: `building.set {roof_shape, roof_pitch_mdeg,
  roof_ridge_mdeg}` (section 2.3).
- T4 Paint materials. A palette of material swatches (brick, plaster, stone, clay tile, slate, metal, glass, grass, asphalt, paving, with
  names plus colour chips; the list comes from the release `materials.json`, engine-neutral `o3e.mat.*` ids). Click a swatch then click a face
  group (walls, roof) or a whole feature; shift-click paints all selected. A colour picker on a swatch sets a tint. The brush is
  face-group based, not per-triangle (triangles are regenerated by the compiler; per-face selection would not be stable). Ops:
  `building.set {roof_colour}` today; `material.set {target, part, material, tint}` later (2.3).
- T5 Move, rotate, scale a tree or object. Click: a three-axis gizmo (move on the ground plane by default, vertical axis on a handle),
  a ring for rotation, a corner handle for size (height and crown for trees). Objects snap to the ground by default (ground height
  read from the terrain mesh by raycast). Ops: `tree.set` (existing fields), new `object.*` ops for street objects (2.3). Moving a tree
  today is `tree.delete` plus `tree.add` (no "move" exists); the editor should show it as one step and the op set should get `tree.move` (v2).
- T6 Sculpt terrain with a brush. Terrain tool: brush circle follows the cursor on the ground with a radius handle (mouse wheel), modes raise,
  lower, smooth, flatten-to-height (the "pad"), strength slider; a stroke is shown instantly as a height change in the preview mesh (client
  side displacement of the loaded terrain tiles). A stroke does not write an op per mouse event: on release the stroke is fitted to a
  `terrain.patch` (a polygon area with mode and falloff, as EDIT-5 section 10) or, for freehand strokes, to a SMALL sparse height overlay op
  (2.3). Buildings and roads on the patch show a "ground changed here" outline; they re-compile on save.
- T7 Place a street object. Place tool: the palette becomes a small catalogue (lamp, bench, bollard, sign, hydrant, tree species); click
  on ground to place, drag to rotate as you place. Objects are catalogued assets (asset ids), not freehand meshes, so every engine maps them
  to its own instance. Ops: `object.add {asset, at, yaw_mdeg, scale_ppm}`.
- T8 Undo, redo, compare, save. Undo and redo operate on the session's op list (a stack of op batches: one drag = one batch); undo of a
  saved batch is an op removal in the layer through `api.remove_op` for ops added this session; ops from earlier sessions are never silently
  removed (an explicit "revert" op is offered, intent "revert"). "Before / After" toggles between the baseline release and the edited
  view (preview or re-compiled build) with a swipe slider. "Save changes" appends the session ops (compare-and-set by `base_sha`, as UI-1),
  then runs "Re-compile area"; the bar shows state: preview only, re-compiling, certified, or refused (with the certify finding verbatim
  in plain words).
Everything an artist does is reversible before Save; after Save it is reversible by revert ops. This is the "forgiving" rule.

## 2. Architecture invariants

### 2.1 Root invariants
E1 ONE write path. Every byte of a layer is written by `compiler/ops/api.py`. The editor, CLI, UI server and generator agents call it.
   Replaces: any editor-side writer. Static scan test (exists, UI-1) must cover the new editor files. (EDIT-6 `cli_footprint.py` still
   calls `S.write_atomic` directly; UI-1 listed it in PENDING_MIGRATION. It must migrate before M1 closes.)
E2 The op log is the source of truth, the compiled package is a derived artifact. The editor holds no geometry that is not either derived
   from the release or an op. Reload plus ops always reproduces the scene.
E3 Preview is not authority. The client preview may be wrong; the compile is right. The UI must never present the preview as certified
   and must show "approximate" until the authoritative compile of the same op-set hash returns.
E4 The browser sends only op bodies and feature selections; the server picks all paths, authors, dates, ids (I2, I5 of UI-1 stay).
E5 Engine neutrality (item 29, section 6). No op, no layer file, no editor state names an engine, an engine material, a collision rule or a
   package layout. Engine specifics live in adapters (section 6.3).
E6 Op batches are atomic: one gesture = one batch = either all ops appended or none (api append of a list under one flock, one base_sha check).
   Missing today: `api.append_op` takes one op. Needs `append_ops(path, ops, expected_sha)` (small; reversible).
E7 Stable ids: edits target features by the existing `target {key, fp}` form (key from the source, fp = fingerprint), never by release feature id
   (changes per release). New objects use `ekey` (author key, content hash feature key). A selection in the viewer maps feature id to key
   through `api.list_features`, as UI-1 does.
E8 Determinism: same layer + same sources => same release bytes (already an invariant of the pipeline). The client preview is deterministic
   too (same ops => same displayed geometry), so tests can compare it with the compiled result within a stated tolerance.

### 2.2 Live preview versus authoritative compile
Preview (client, instant, approximate): the page loads the baseline `visual.glb`, keeps for each feature the original ring/mesh, and applies ops to
display copies: building = extrude the edited ring from the base height to `height_mm` (same LoD1 rule the compiler uses: flat roof, wall top
from `roof_mm`), tree = replace instance, terrain = displace vertices of loaded tile meshes. It does NOT re-triangulate terrain around buildings,
re-drape roads, re-merge footways or clean overlapping buildings. Accuracy statement (HYPOTHESIS, to be measured in M1): for building ops the
preview wall and roof planes are within 5 cm of the compiled ones; terrain under a footprint and the neighbour clean-up differ and are
flagged in the UI by a hatched "will be recomputed" outline around the influence set (the certify influence E+K+C+T of EDIT-6, which
the server can return WITHOUT compiling: `certify` computes it from the footprint; it needs an `api.influence(ops)` read function).
Authoritative (server, seconds): "Re-compile area" runs the EDIT-6 pipeline: pin layer, compile B1 (and use or create B0), certify. Result: a
new release directory (content addressed), the certificate, and a patch to display: the changed features only (diff of B0 and B1 by feature
content hash), loaded over the baseline scene. Features outside the influence set are bit-equal by the certificate and are not reloaded.
Failure: a refused op-set (OPS_LOCALITY_VIOLATION, OPS_FOOTPRINT_OVERLAP and so on) keeps the preview but marks it red, names the feature,
and leaves the layer valid (ops are appended only after the server-side `validate_op`; a compile refusal is reported, not written over).
Honest limit (LOCAL-MEASURED, 3.4): today the "authoritative re-compile" is the WHOLE region compile (20 s on the window), not a touched
area. The touched-area re-compile that item 28 asked for needs incremental compile (3.3) or sub-region compile; until then the editor
does "compile the whole small region" and the region should be small (window or user-chosen work area) during editing.

### 2.3 Ops: existing, missing, proposed shapes
Existing in schema.py (o3e.ops/1): `building.set {height_mm, levels, roof_colour}`, `building.add/replace/delete` (EDIT-6, integer mm
polygons, `neighbours`), `tree.add/set/delete` (`height_mm`, `crown_diameter_mm`), `review-mark`, `note`. Common fields: id, op, why, source,
author, author_class, date, confidence, on_conflict, intent, ekey.
Gap analysis (DEDUCED from schema.py):
| editor need | covered today? | proposal |
|---|---|---|
| drag corner/edge | yes: `building.replace {target, geom}` | none; gesture batching only (editor sends ONE replace per drag) |
| push-pull height | yes: `building.set height_mm` | none |
| roof colour | partly: `roof_colour` hex only | material ops below |
| roof shape | no | `building.set` new keys `roof_shape` (enum), `roof_pitch_mdeg`, `roof_ridge_mdeg`; needs compiler roof generator (M4) |
| paint material | no | `material.set` |
| move tree | no (delete + add) | `tree.move {target, at}` |
| rotate/scale object | no | `tree.set` gets `yaw_mdeg`; objects: `object.add/set/move/delete` |
| terrain brush | no | `terrain.patch` (area mode) and `terrain.overlay` (sparse cells) |
| vertex-level reshape of non-building features | no | NOT proposed; roads, water, kerb stay source-driven (owner decision Q5) |
Proposed shapes (all integer, mm or ppm or millidegrees, engine-neutral):
```
{"op":"material.set","target":{"key":K,"fp":..},"part":"walls"|"roof"|"all","set":{"material":"o3e.mat.brick","tint_srgb":"#b9876c"}}
{"op":"building.set","target":{..},"set":{"roof_shape":"gable","roof_pitch_mdeg":35000,"roof_ridge_mdeg":90000}}
{"op":"tree.move","target":{..},"at":{"x_mm":..,"y_mm":..}}            # same coord frame as tree.add
{"op":"object.add","ekey":"...","asset":"o3e.asset.street_lamp","at":{x_mm,y_mm},"yaw_mdeg":0,"scale_ppm":1000000}
{"op":"object.set"|"object.move"|"object.delete","target":{..},...}
{"op":"terrain.patch","area":{"ring":[[x,y],..]},"mode":"offset"|"set"|"plane"|"smooth","dz_mm"|"z_mm"|...,"falloff_mm":N,"cliff":false}
{"op":"terrain.overlay","cells_mm":{"origin":[x,y],"step_mm":2000,"w":N,"h":M,"dz_mm":[...] }}   # freehand strokes; capped size
```
Schema versions. `o3e.ops/1` already has a closed op table (unknown ops are refused). Adding ops to the table that old readers refuse is
a MAJOR change for old readers: recommended path is `o3e.ops/2` that is a strict superset of /1 (every /1 file parses unchanged as /2;
a /2 file with only /1 ops is written with schema_version 1 so old readers still read it; a file that uses a new op is written as version 2).
`building.set` new keys and `tree.set yaw_mdeg` would also need /2 (the BUILDING_SET dict is closed). `material.set`, `tree.move`,
`object.*`, `terrain.*` need /2. Roof ops additionally need the compiler to produce roofs. `terrain.*` additionally needs the DTM overlay
read path (`dtm_with_overlay`) and the global-dependency refusals of EDIT-5 T3. Nothing in the existing /1 files changes; merge order stays
terrain, then footprints, then attributes (EDIT-5 T5).
Materials in ops are neutral ids (`o3e.mat.*`) from the release material table (section 6.1); the op never names an engine material.

### 2.4 Showing the FINAL LOOK in three.js
What the package gives today (LOCAL-MEASURED, release of the Fells window): `visual.glb` has 12 materials with glTF metallic-roughness FACTORS
only (base colour, metallic 0, roughness 0.9 for asphalt and so on), NO textures and NO images, 1059 nodes (one mesh per feature) with
`extras {class, feature_id, key, material}`; `materials.json` lists 20 neutral materials with `pbr` factors in ppm/permille, `srgb`,
`uv_tile_mm` (world planar UV, "tile = uv_tile_mm; computed by consumer"), semantic and physics classes. No sun, sky or tonemapping is in
the package. So "compiled package materials and lighting" (item 28 answer) means: materials from the package, lighting from an editor
look profile (section 6.2) because the package carries none today.
How the editor renders it: load the GLB (already done in UI-1), replace each glTF material with a MeshStandardMaterial built from
`materials.json` (factors, plus procedural or later real texture maps from `uv_tile_mm` triplanar), directional sun with PCF soft shadows
(shadow camera fitted to the visible area), hemisphere sky light, physically-based exposure and ACES or a neutral tonemapping selected by
the look profile (sRGB output). Sky: gradient dome. No fog beyond a distance. The look profile is one small JSON, versioned, owned by the
editor, not the package.
What three.js cannot match from BeamNG (PUBLISHED knowledge of both engines, DEDUCED to the project; UNVERIFIED against this project's
BeamNG scene): different PBR conventions and shader (BeamNG uses its own material system with detail/macro maps, specular rather than a
strict metal-rough workflow, reflection probes); terrain materials and blending (BeamNG blends terrain material layers by a layer map,
three.js here draws the terrain as one mesh with vertex or planar texture); vegetation (BeamNG forest instancing, wind and billboard LOD vs
simple instanced low-poly crowns); shadow quality and cascades (BeamNG cascaded shadow maps, three.js one fitted map); post effects
(bloom, SSAO, exposure adaptation, atmospheric scattering, water shader). So the editor's look is "faithful on colour, roughness and
form, approximate on light and nature". This is shown in the UI as a one-line per-target note (6.3), never hidden.
Because the look must stay predictable, the neutral look is tuned once against the toy using the glTF sample viewer conventions
(UNVERIFIED), and later calibrated against BeamNG screenshots only as an adapter note.

## 3. Performance plan on real regions

### 3.1 Streaming, LOD, picking
Today UI-1 loads the whole `visual.glb` (4.6 MB, 1059 meshes for the window; the full Fells region is larger, size unknown, ESTIMATE
tens of MB). Plan: (a) the server serves per-tile GLB slices (terrain tiles already exist as features; buildings grouped by tile id) from
the release, never raw files; (b) the page loads tiles in view radius, with a LOD ladder: far = merged footprints (extruded flat), near =
full meshes; trees as THREE.InstancedMesh from `instances.arrow`; (c) picking by raycasting on a BVH of only the loaded near tiles
(three-mesh-bvh, section 4, UNVERIFIED) with a fallback of per-feature bounding boxes then triangle test; (d) edited features are
re-uploaded alone; a hit test returns `userData.feature_id`. Budget (ESTIMATE): 60 fps for 100k triangles near plus instanced trees on a
mid-range GPU; HYPOTHESIS to be measured in M0 on the window.

### 3.2 Gesture latency
Drag preview must update in under 16 ms per frame: only the dragged feature's mesh is rebuilt (ring extrude, a few hundred vertices; ESTIMATE
< 1 ms). Snapping uses a uniform-grid index of vertices and edges of the loaded tiles (ESTIMATE < 1 ms per query).

### 3.3 Touched-area re-compile
Today (DEDUCED + LOCAL-MEASURED): `compile_region` compiles the whole region every time; the content-addressed cache in the build directory
helps only identical stages. The EDIT-6 gate compares B0 and B1 whole builds. Options for a touched-area compile: (A) region windowing: compile a
small window region around the work area (the way `ui1/make_window.py` made the Fells window); cost scales with area; seams at the window
edge are an issue for merging back (the final "authoritative" result for the real region would still be a whole compile, run in the
background after Save). (B) Stage caching by tile: the pipeline caches per stage; making building features depend only on their cluster would
allow reuse of untouched feature meshes; this is the EDIT-2/EDIT-5 influence set (E+K+C+T) used as a compile plan; needs a real pipeline
change, ESTIMATE 3 to 5 days plus equivalence proof against the whole compile. (C) Accept whole-window compile of 20 s for editing windows
(ESTIMATE 40 s with certify, which compiles B0 and B1). Recommendation: A for M1 (work in a window), B as the performance milestone (M6).

### 3.4 Measurements taken now (LOCAL-MEASURED, load average under 1, 16 cores, `nice -n 19`, heavy lock held)
| run | wall | peak RSS | note |
|---|---|---|---|
| toy region, compile-region, cold output dir | 1.3 s (1.5 s with start-up) | 248 MB | 5 buildings, 5 trees, 21 features |
| toy region, `ops apply` with one building.set | 2.0 to 2.2 s | not taken | includes pin and compile; second run into an empty dir: 2.2 s |
| Fells window (191 m x 750 m), compile-region, cold output dir | 20.6 s (existing log 19.9 s) | 441 MB | 424 buildings, 276 trees, 1059 features, release 16.2 MB |
| Fells window, `ops apply` with one building.set | FAILED after about 22 s with TERMS_LICENCE_MISMATCH | | compile phase about the same as the plain compile; the failing check is in the observation/terms stage |
So: a full re-compile of the editing window is about 20 s (about 15 times the toy); a whole-window apply+certify is ESTIMATE 40 to 45 s
(B0 and B1). Per-feature compile cost ESTIMATE about 20 ms at this scale (20.6 s / 1059). A touched-area compile of one building cluster
(ESTIMATE 3 to 20 features, K cluster) would be ESTIMATE 0.1 to 1 s if per-feature stages could be cached; not measured, not possible today.
Interaction design implication: save is "instant to disk, certified a moment later"; the artist keeps working in the preview while the
compile runs in a background job and gets a toast when certified. A second Save while compiling queues (latest wins; both validated).

## 4. Architecture options for the 3D editor core
Licensing is not a criterion beyond "allowed to use" (project non-commercial). Nothing downloaded. Candidates are from knowledge, marked
PUBLISHED (known documentation) or UNVERIFIED (not checked now, versions and licences to be confirmed before any use).
| option | what it is | for | against |
|---|---|---|---|
| O1 Extend the existing UI-1 three.js viewer (r147 vendored) into the editor | grow `compiler/ops/ui/static` | already wired to the token server, privacy gates, GLB streaming, picking; no new dependency; keeps CSP `default-src 'self'` simple | r147 has no module build vendored, TransformControls and BVH need adding (vendored files, MIT, three.js examples, UNVERIFIED for r147 file names); hand-written UI code grows; app.js is 176 lines of plain JS: needs structure |
| O2 Adopt the three.js editor (PUBLISHED: an example app in the three.js repository, a scene graph editor with transform gizmos, undo and a script panel, MIT) | fork its UI and commands | ready gizmos, outliner, undo stack, inspector pattern | built around generic scene editing, not around ops and features; its undo stack edits scene objects, not op batches; code is not meant as a library (UNVERIFIED stability); coupling cost to our server and CSP; much of the UI is unneeded |
| O3 Thin custom tool layer on three.js with vendored helpers (TransformControls, OrbitControls, three-mesh-bvh; UNVERIFIED) | a small module set: `scene` (load tiles), `tools/*` (select, shape, push-pull, paint, place, terrain), `history` (op batches), `preview` (ops to meshes), `inspector` | each tool maps to ops by construction; fits E1 to E8; small dependency set | we write tools ourselves; effort larger than O1 alone |
| O4 Vector/CAD editing libraries (UNVERIFIED): e.g. a 2D vector editing canvas library, or a CAD kernel in WASM such as OpenCascade.js (PUBLISHED: exists, LGPL) | for footprint drawing or boolean modelling | exact polygon booleans (our rings are integer mm; the compiler uses its own geometry) | WASM size, build tooling, wrong data model (BRep vs rings), would add a second geometry authority; we need polygons and heights only |
| O5 Game-engine in browser (Babylon.js editor, PlayCanvas editor, PUBLISHED names; UNVERIFIED details) | complete editors | rich material and gizmo support, PlayCanvas/Babylon have their own PBR and shadows | different scene format; replaces three.js (owner chose three.js); heavy; our CSP and local-only rules need review |
Recommendation (reversible): O3 on top of O1, i.e. keep the existing viewer and server, restructure the client into small modules, and vendor
only TransformControls (three.js examples) and optionally three-mesh-bvh (UNVERIFIED). Reason: the tools are few, each one is a mapping from
gesture to op, and the existing server gates are the most valuable part. O2 is attractive for gizmos but its data model fights the invariant
that the op log is the truth. Decision for the owner is only whether to allow vendoring helpers; downloads wait for explicit approval
(no downloads now). Fallback if three.js gizmos prove insufficient: write them (a 3-axis arrow and a ring are about 150 lines).

## 5. Privacy and safety
- Local only: `127.0.0.1`, per-launch random token, Host/Origin/Sec-Fetch checks, CSP `default-src 'self'` (so no CDN, no outward request, no
  telemetry), no accounts. Unchanged from UI-1 (ui1/DESIGN section 4). The editor adds only static files and routes in a fixed table.
- Private zone: the page only receives data from releases proved to be public-window releases (denylist at `<data>/private/denylist.json`, same
  loader, same start check and write guard as UI-1; refusal messages stay generic and carry no coordinates). New routes (tile slices,
  influence, compile status) are served only through the same gate; tile slices are cut from the proved release so private geometry
  cannot appear. Terrain patches and objects have their POSITION checked by the write guard like tree and building ops (zone + 45 m).
- File safety: all writes go through `safeio` (fd-based, O_NOFOLLOW, temp + fsync + rename, flock on the layer directory), 8 MiB layer cap,
  64 KiB request cap (raised to a stated value only for `terrain.overlay`, capped by a cell count, and for a batch endpoint).
- The recompile job: runs server-side as a child process started by the server (PID tracked), under `nice` and the heavy lock, output to a
  scratch build dir chosen by the server; never reads paths from the browser; killed only by PID the server started.
- Authorship: author and author_class come from the launch arguments (I5); `generator_agent` ops through the same API carry that class.
- Untrusted data: material names and catalogue text are shown with `textContent`; GLB bytes come only from the proved release.

## 6. Engine neutrality (owner item 29, folded in)
Item 29: the project serves any game or software that wants a full 3D Earth. Consequences for the editor:
### 6.1 Neutral appearance description = the editor's source of truth
- One neutral material table, already shaped like this in the package (`materials.json`, schema `o3e` materials: stable `o3e.mat.*` id,
  glTF 2.0 metallic-roughness factors, sRGB colour, `uv_tile_mm`, semantic, physics and friction classes; DEDUCED from the file read). The
  editor's palette is this table. A user-defined material is an op-level record (`material.define` in /2: id in a user namespace, factors,
  tint, `uv_tile_mm`, optional texture reference by asset id and sha256); never a path.
- Appearance of an object = (feature class, `material.set` assignments by part, tint). Appearance of a scene = a neutral look profile:
  sun direction (azimuth, elevation) or date/time plus latitude, sky model parameters, exposure, tonemapping name from a small closed set. The
  look profile is a small versioned JSON next to the layer (`*.look.json`), written only through `api`; it describes the PREVIEW, and a release
  may also carry it as an optional neutral metadata block so any consumer can use it as a hint.
- Collision/physics classes in the package are neutral semantic classes (asphalt, friction class). The editor shows them as read-only hints
  and offers no BeamNG-named collision editing.
### 6.2 What stays out of the core
Op shapes, layer files, the editor state and `materials.json` contain no engine name, engine material name, engine shader parameter, file
path, collision rule or package layout. Rule enforced by a test: a scan of op schema, editor static files and materials table for a deny list of engine
tokens (the list lives in the adapter, so the test reads it from there) must be clean.
### 6.3 Adapters and the per-target "how it will differ" note
An adapter is a module with three things: (1) `map_materials(neutral table) -> engine material set` (for BeamNG the existing exporter, whose
names are DEDUCED to live outside the core; verify), (2) `preview_profile()` = how the neutral look is tuned to look like the target in
three.js (sun, exposure, saturation), (3) `differences()` = a short list of text lines shown in the editor under "Look" ("BeamNG: terrain blends
by layer map; trees are instanced forest items; shadows are cascaded; water and sky shaders differ"). Selecting a target changes (2) only
and shows (3); it never changes ops. Another engine (for example a glTF consumer such as another game engine or a GIS viewer) plugs in
as: map_materials = identity (glTF metallic-roughness is already the neutral form; KHR_materials extensions only for tint or clearcoat if needed),
preview_profile = neutral, differences = "engine dependent: textures, shadows, tonemapping, LOD, vegetation". Package rules (BeamNG level folder, glTF
scene layout, tiling for other engines) are adapter output built from the same release, never from the ops.
### 6.4 Scope impact
This does not change the editor's tool set. It adds: the neutral look profile (small), the material table as palette, the adapter hook (three small
functions), the per-target note, the deny-list test. A user-defined material and a texture asset pipeline are NEW scope (M2 stretch) and
are an owner decision (Q6): the package has no textures today, so "real textures" in the final look do not exist yet.

## 7. Staged plan (ESTIMATES in focused agent-days, one implementer plus reviewer; not commitments)
Gates for every milestone: invariant note first, fixtures on the toy (synthetic) and the public Fells window, fail-first mutants for new gates
(token, base_sha, denylist, batch atomicity, certify), default compiler output byte-identical, a reviewer of a different model family,
test_ops and test_ui1 pass unchanged, screenshots on the toy only (never the private area).
- M0 Foundation (3 to 4 days). Restructure client into modules; vendor TransformControls (needs owner approval to add a file, section 4); tile
  slice route; look profile + materials from `materials.json` into MeshStandardMaterial; sun + shadow; instanced trees; picking by BVH;
  `append_ops`, `api.influence`; fix U1 (apply on window) or document its cause. Acceptance: window loads in under 3 s to first frame
  (ESTIMATE target), 60 fps near view on the dev GPU, picks the right feature in 100 percent of 50 scripted clicks, look differs from UI-1
  flat colours, no op written by the viewer alone.
- M1 Buildings (6 to 8 days). Select, vertex and edge drag with snapping, push-pull height, storey stepper, roof colour with final materials,
  undo/redo (batches), Save writes ops, authoritative re-compile (window) with certificate display, overlap messages, Before/After.
  Acceptance: scripted gestures (headless browser, if available locally; else API-level replay) produce byte-identical layers as the same ops by CLI;
  preview vs compile within 5 cm on 30 random edits on the window (HYPOTHESIS check); 100 percent of footprint-fixture refusals shown in words;
  planted-violation mutants of the certificate still fail the build; whole-window save to certified result in under 60 s (ESTIMATE bound).
- M2 Materials and neutral look (4 to 5 days). Palette from release table, face-group paint (walls/roof/all), tint, `material.set` and `material.define`
  (schema /2), Look switch with per-target notes (neutral, BeamNG note, glTF note), adapter hook, deny-list test. Acceptance: /1 files unchanged
  and still parse; /2 files with only /1 ops written as /1; merge applies material ops deterministically; compiled GLB shows the material; engine-token
  scan clean.
- M3 Features: trees and street objects (4 to 5 days). Move/rotate/scale gizmo, `tree.move`, `yaw`, catalogue, `object.*` ops, asset ids.
  Acceptance: ground snap exact within one terrain cell; ops replay in the pipeline; instances in `instances.arrow`.
- M4 Roof shapes (5 to 8 days, mostly compiler work, RISK). Roof generator for flat, gable, hip, shed from the footprint; picker and handles.
  Acceptance: closed meshes on 100 percent of fixture footprints including concave ones, ownership gate passes, no change to buildings without roof ops.
- M5 Terrain sculpt (7 to 10 days, after EDIT-5 section 10 is accepted; heaviest RISK). `terrain.patch`, `terrain.overlay`, brush UI, DTM overlay read path,
  global-dependency refusals, influence for terrain. Acceptance: bit-identical outside Infl_terrain (exact raster compare), certificate in global mode on voids,
  no NaN, buildings and roads on a patch re-compile, brush stroke fitted to ops with error below 5 cm (ESTIMATE bound).
- M6 Performance and polish (5 to 7 days). Touched-area compile (option B of 3.3), background save queue, first-run help, shortcuts, accessibility basics, owner
  usability test with the toy. Acceptance: touched-cluster re-compile under 3 s on the window (ESTIMATE, to be measured), first-time user finishes T1,
  T2, T4, T8 within 10 minutes without help text (owner test).
Total ESTIMATE 34 to 47 agent-days plus reviews (about 20 percent). Ordering rationale: buildings first because their ops, certificate and merge exist
(EDIT-6) and they are the owner's most visible art; materials next because they are cheap, mostly schema + palette, and make every later tool look
right; features third (the existing tree ops + small new ops); roofs after because they need compiler work and do not block others; terrain last
because the gate for it is not built and its global dependencies (void fill, g_ref, adaptive TIN) are unproven. Alternative ordering (terrain
second because the owner listed it second) is possible if EDIT-5 section 10 is accepted first; the cost is a longer time with a buildings-only editor
that has no sculpting; ask Q2.

## 8. Failure cases
partial write on Save (atomic; batch); crash mid-compile (child killed, layer already valid, release directory content addressed so no half release is
used); two editor tabs (base_sha compare-and-set, second gets 409 and a Reload prompt); stale preview after external CLI edit (poll sha, banner);
reused feature id (editor uses key+fp; fp mismatch gives OPS_STALE); op accepted but compile refuses (appended ops remain; the bar shows "refused: reason";
"Revert last batch" button; the editor never auto-deletes); preview/compile mismatch beyond tolerance (the editor shows the compiled geometry and
logs the delta in the details); GPU lost context (re-load scene, ops are on disk); huge region (tile streaming, window selection); private zone (refused at
start, generic text); cross-platform (Windows file locking differs from flock: the layer lock is POSIX-only today, note for any non-Linux user); a brush stroke
over a void or a bridge deck (refused with explanation); engine adapter missing (editor falls back to the neutral look and says so).

## 9. Unknowns and owner decisions
Unknowns: U1 the TERMS_LICENCE_MISMATCH on the window apply (cause; may be only the window region path, not the generic apply; blocks M1 until fixed);
U2 whether touched-cluster compile can reuse cached stages (needs the pipeline cache design read in full; not measured); U3 BeamNG look match (no BeamNG
scene was compared in this task; the differences list is from general knowledge, UNVERIFIED); U4 three.js r147 vs a newer vendored version for helpers
(r147 is the last release with non-module examples; a newer build means ES modules and an import map under a strict CSP: workable but needs a test); U5 real
region size and tile counts of the full Fells region and the GLB streaming cost; U6 per-triangle vs per-face-group paint (face groups chosen here);
U7 how to run a browser test locally without installing anything (the existing UI-1 screenshot tool may suffice: ui1/screenshots.py).
Owner decisions (question, recommended default):
Q1 Core approach: O3 on O1 (restructure the existing viewer, vendor TransformControls and maybe BVH)? Default: yes; approve vendoring of two named MIT files from the already-cached three.js release when the time comes.
Q2 Order of tool families: buildings, materials, features, roofs, terrain? Default: yes (terrain last). Alternative: terrain second.
Q3 Editing window: edit inside a chosen window region (about 200 m x 750 m, 20 s compile) and run the whole-region compile in the background after Save? Default: yes for M1.
Q4 Schema: introduce `o3e.ops/2` as a superset, with /1-only files kept as version 1? Default: yes.
Q5 Scope of vertex reshaping: buildings only; roads, water and kerbs remain source-driven (no free drag)? Default: yes.
Q6 Materials: allow user-defined materials and texture assets (new asset pipeline), or only the 20 neutral palette materials plus tints for now? Default: palette plus tint now; textures later.
Q7 Engine neutrality (item 29): neutral look is the source of truth; BeamNG and glTF are adapters with a per-target note; accept the added look-profile file and adapter hook (small scope increase)? Default: yes.
Q8 Undo of saved ops: keep append-only history (revert ops) rather than deleting ops from earlier sessions? Default: yes.
Q9 Is an approximate preview acceptable for terrain brushes (no re-triangulation until Save), with a visible "approximate" badge? Default: yes.
Q10 Roof shapes: accept a compiler roof generator as part of the editor scope (largest hidden cost)? Default: yes, after M3, with flat/gable/hip/shed only.
