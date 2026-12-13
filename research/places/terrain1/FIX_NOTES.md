# TERRAIN-3 fix notes (implementer; nothing committed). Answers REVIEW.md (TERRAIN-2, Codex, 7 findings). Labels: DEDUCED / LOCAL-MEASURED.

## Root cause (one, not seven)
TERRAIN-1 built the locality verdict as a function (`release_diff.verify`) that nobody had to call, over a decoder that compared whatever it could
key by (class, key), and let each caller supply the policy numbers (reach, required products). The findings are the same defect seen from seven
sides: the verdict was not part of the commit path, it did not own an exhaustive identity map, and its policy was caller-supplied. Repairs
therefore changed the mechanism, not the cases:

1. ONE authority, in the commit path: `pipeline_real._sculpt_gate` runs inside `compile_region` after the manifest is assembled and BEFORE the ops
   report and `commit_generation`. Sculpted side = the staged products (bytes of the content-addressed store, written to a private directory with
   the manifest's frame and product list). Baseline = a compile of the SAME region without its ops input into a private temporary output.
   `release_diff.verify(baseline_release_dir, staged_dir, conv, strokes, params)` decides; a violation or any decoder failure raises
   `OPS_TERRAIN_NEIGHBOUR_CHANGED` and nothing is published (test: failed verdict leaves CURRENT unset).
   Cell size and the reach of ground readers come from the compile's pinned `params` inside `verify` (no `extra_mm` argument any more).
   Required product set = features, glb, collision, plus instances iff either build's manifest lists `instances.arrow`; unequal product sets are a violation.
2. Mixed layers: DECISION = REFUSE (typed `OPS_TERRAIN_REFUSED`, text says to put strokes in their own layer). Holding other accepted ops fixed in the
   baseline would need a second plan/skip fixpoint over building/tree/material ops and their exemptions; refusing keeps the baseline exactly the
   layer-free build and removes the `target_keys` exemptions from the sculpt path. Only `terrain.sculpt`, `note`, `review-mark` are allowed beside strokes.

## Finding by finding
- F1 (CURRENT can advance): the gate above. Fail-first: `test_f1_a_failed_verdict_prevents_current_from_advancing` (far collision byte change the scene
  level cannot see), `..._mixed_layer...`, `..._required_products_come_from_the_build_config`, `..._product_set_mismatch...`.
- F2 (records can escape): `release_diff.Release` maps EVERY record to one feature `(class, source key)` through its own build's id table (the feature_id is
  never compared: each build has its own ledger history). Duplicates and orphans are refused at decode (features, GLB nodes, collision surfaces, instance rows);
  GLB structure is validated (one scene listing every node once, flat, only name/mesh/extras + the four transform fields, one mesh per node, no sparse
  accessors/extensions/children) and node transform, extras, material, mode, every attribute array and index buffer are compared; collision surface metadata
  (class, kind, physics_material) and header, instance rows without the id, asset index and frame, and the frame of every product against the manifest's
  are compared; the collision presence rule (surfaces == features with triangles) is checked per build.
  Height-derived fields (assertion kinds, `z_*` attributes) follow moved vertices (they are attributable only when a vertex moved); every other field difference
  makes the whole feature the changed set.
- F3 (near masks far): localisation per artefact with BOTH endpoints of every moved vertex (features, glb per vertex incl. attributes, collision per changed
  triangle, instance anchor), union over artefacts; z-only now checked in features, glb (0.5 mm float32 tolerance) and collision; tile seams that were closed
  in the baseline must still be closed (`seam_violations`). Fail-first: `test_f3_far_glb_...`, `test_f3_far_collision_...` (vertex used by one tile only), seam unit test.
- F4 (structures, private zones): `sources_no.structure_survey` is the ONE query (unclipped geometry; bridge/tunnel/covered/layer/location, man_made bridge or
  tunnel, rail and waterway included; structural elements without geometry are counted and refuse everything). Coverage = the region box: a stroke whose
  support + margin + clearance leaves it is refused ("survey does not cover"), so structures clipped outside the region cannot be missed. Private zones: the
  compile and `ops check --region` load `data_root/private/denylist.json` (absent = no zones; present but unloadable = refuse all) and test the integer, outward-rounded
  box `sculpt.private_box_mm` (capsule bbox + radius + passes + margin rounded up); the editor `Seal.check_layer` (privacy.py only) checks sculpt paths and the same
  box (a malformed stroke is a generic refusal). Message is the generic text; tests check it through the real compile, not an injected callback.
- F5 (numerics): see sculpt.py header. Extent bound 2^25 mm, radius <= 2^17: every product < 2^53 and int64-safe. Distance is the exact integer floor in micrometres
  (float estimate corrected with Python integers where the estimate is within 1e-6 of an integer), weights are pure int64 from that, the ramp height is an exact
  round-half-up division. `plan_windows` computes every window and the aggregate budget (strokes, grid size, touched nodes, evaluations) in Python integers before any array
  exists; the compile no longer does per-stroke dry evaluations on a zero grid. Smoothing reads window + 1-node halo only. A non-string/unhashable mode is `OPS_BAD_VALUE`.
- F6 (allowed set): reach from pinned params inside verify; the support polygon used for ALLOWED sets is inscribed (quad_segs 16) and shrunk by 1 cm (a vertex on the
  boundary is refused); refusal zones use circumscribed polygons plus 1 mm; buildings couple only through a wall (a horizontal triangle edge shared in the BASELINE),
  not a rounded shared point. Non-ground features keep the stated dependency policy (nearest vertex within margin): the design's rule, now documented as policy, not proof.
- F7 (tests): fresh compiles with read-only pinned inputs (hash bracket around a fresh compile), on-disk mutations of COPIES of the sculpted release through the real verify
  for each format (GLB transform/duplicate/orphan/children/extension, collision physics_material/duplicate/orphan/frame, instances metadata/row/duplicate, features
  one-quantum/duplicate/neutral rewrite, manifest frame, product set), a control per file; static scan now AST-based with aliases, getattr strings and the
  `T = ctor(); ...; T = finish_field(T)` same-function rule (no file-level exemption for scene_no.py).

## Not done / residual (see SCORES.md)
JS/other-platform determinism unverified; shore and tile-corner: tile corner is tested on the toy; shore_surface and kerbs are not exercised in the toy (its params remove them) -
the Fells window is the only measured case; non-ground dependency policy is not a proof; `release_diff` is Python-only; a layer must be sculpt-only.
