# EDIT-10 design notes: painted materials in the visual export + /api/compile + Before/After from the compiled GLB

## Root invariants
1. Default output is byte-identical. The painting is a region switch `visual.paint_materials` (absent = off). With it off the exporter code path, the stage action key and the product bytes are those of HEAD (LOCAL-MEASURED, SCORES.md).
2. Appearance stays engine-neutral. The visual GLB carries the neutral palette factors (base colour x tint, metallic, roughness) from the ONE palette file `compiler/ops/palette/materials.json` (same table the op schema validates against). No engine material name is written. A BeamNG mapping of `o3e.mat.*` ids exists already in `compiler/adapters/beamng/level.py`; the adapter was NOT changed (it reads node extras, not the painted primitive materials, so a painted GLB does not alter a BeamNG build; see "not done").
3. "compiled" = an ORDINARY compile of the saved edited source succeeded and its visual output is what is shown. It is not "certified that nothing else changed" (footprint certification is shelved). Wording in the UI and the job result says so.

## One mechanism per concern
- Painting: `products_real.visual_glb(features, frame, paint=False)`. A building feature with any of `material_walls, material_roof, tint_walls_srgb, tint_roof_srgb, roof_colour` (attributes written by the ops compile hook, only for targeted buildings) gets two primitives sharing the same POSITION/NORMAL accessors: faces whose normal points up (n_y > 0.5, the preview's rule) = roof, the rest = walls. Colour = palette factors (else the building's own class colour) x tint, linear light (same as `E.paletteColour`); legacy `roof_colour` is a flat roof colour when no material/tint is set for the roof (same precedence as the preview). Painted materials are appended after the palette materials and named `paint|<part>|<material>|<tint>|<roof_colour>|<base>`.
- Cache key: only when on, the visual stage key gets the per-feature painted attributes, the palette digest and a `+paint` builder version.
- Job: `Session.start_compile` (compiler/ops/ui/server.py). One job at a time (409 while running), run as a child process `python -m compiler compile-region` under `nice 10`, so the HTTP server never waits on it. It snapshots the layer bytes under the write lock (hash == compiled bytes), writes ONLY `<out>/_ui_compile/<sha16>/{snapshot.ops.jsonl, .provenance.json, compile.region.json}` plus the ordinary compile output in `<out>`. This needs `--out` inside `--data-root` (the compiler reads inputs relative to the data root); otherwise the route reports "not enabled". The compiled release passes `verify_release` and the same denylist gate as the served release before its GLB is offered.
- Routes (all behind token/Host/Origin gates; fixed table): `POST /api/compile {}` start; `GET /api/compile` status poll; `GET /api/compiled-glb`.
- UI: "Compile edits" (button id `ed-cert`) = ops check, start job, poll, fetch GLB, load as a second root. State `compiled` only when compiled layer sha == current layer sha. After shows the compiled GLB when it is current and nothing is pending, else the approximate preview; Before shows the original release GLB. The badge names which one you see.

## Failure cases
- Failed compile (bad input, privacy gate): job status `failed` with the last lines of the error; next compile may start. Test: broken input.
- Crash of the server mid-job: the child finishes (a normal compile, content addressed, CURRENT advances atomically); the next session starts from the CURRENT release in `--out` (so Before after a restart is that newest release: caveat).
- Edit after compile: sha differs, state returns to `saved`, After falls back to the preview.
- Concurrency: second POST while running = 409; layer appends during a compile are allowed and just make the result stale.
- Writes: nothing outside `--out` (test lists the data root before and after).

## Honest limits
Wall/roof split by normal is a heuristic (sloped roofs above 60 degrees from horizontal count as walls). Per-face texturing and `material.define` are not done. BeamNG sees none of this.
