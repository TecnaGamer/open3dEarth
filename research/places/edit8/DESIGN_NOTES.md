# EDIT-8 design notes (3D editor M0 + M1, implementer, 2026-12-13)
Labels: LOCAL-MEASURED / DEDUCED / HYPOTHESIS. Nothing committed. Basis: edit7/DESIGN.md sections 2, 4, 6, 7; owner item 30.

## Decisions taken (reversible)
- Thin tool layer (O3) on the UI-1 viewer: new `compiler/ops/ui/static/editor3d.js` (served at /editor3d.js), small hooks in app.js.
- VENDORING: TransformControls and three-mesh-bvh are NOT in the cached release (LOCAL-MEASURED: `data/cache/three-0.147.0` holds only
  build/three.min.js, OrbitControls.js, GLTFLoader.js; no other copy on disk). No downloads allowed, so the gizmo is hand-written: one cone handle
  dragged on a camera-facing vertical plane (the design's fallback). Picking stays plain raycasting (no BVH); fine for the toy, to be measured on the window.
- ONE write path kept: new `api.append_ops(path, ops, expected_sha, guard, region)` (all-or-none, one lock, one stale check = E6) and
  POST `/api/batch` (<=50 ops; each op built by the same `build_op` gates as /api/append: author from session, denylist guard, footprint ops refused).
  GET `/api/materials` serves the release's neutral palette (materials.json minus per-feature assignments); not used by the UI yet (M2).
- o3e.ops/2: NOT needed for M0/M1 (only building.set, an /1 op). No schema change.
- Engine neutrality: static scan test (no engine names in editor files).
## What works (M1 subset)
Select a building in 3D (UI-1 picking), push-pull handle (10 cm snap, Shift 1 m), +/-1 m, storey stepper (levels, exclusive with height), roof colour,
undo/redo (one gesture = one entry), Before/After, Drop edit, Save (one batch), Compile and certify (= existing `ops check`), sun azimuth/elevation/exposure
(preview only), shadows, ACES tone mapping, sRGB output. Badge always says "APPROXIMATE preview, not certified" or "BEFORE".
Preview rule: building meshes scaled in Y about the wall base from release height (roof_mm-base_mm) to the new height; roof colour tints the whole building
(compile paints the roof only; HYPOTHESIS: acceptable as approximate).
## Not done / blocked
- Vertex/edge drag with snapping: needs footprint ops, still refused by the UI server (owner: footprint button stays disabled).
- Preview-vs-compile 5 cm accuracy, window load time, 60 fps, 50 scripted picks: NOT measured (toy only; machine load average was 22).
- Authoritative window re-compile with certificate display: "Compile and certify" runs the existing `ops check` only; no touched-area compile.
- M0 items not done: tile slice route, instanced trees, look profile file, BVH, materials.json into MeshStandardMaterial (GLB materials are already standard).
## Fixed UI-1 staleness
Server DEFERRED text and the form note no longer cite "wait for the EDIT-6 footprint mechanism"; the page clears the error box on load; button label "not available yet".
The code word OPS_FOOTPRINT_DEFERRED and the word "deferred" remain in the server message because test_ui1 asserts them (kept unchanged).
## Failure cases
Stale base_sha -> 409, nothing written, pending edits stay in the page. Refused op in a batch -> whole batch refused, pending kept. Reload loses pending (not in the log) by design.
