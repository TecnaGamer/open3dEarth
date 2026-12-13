# EDIT-11 design notes: features milestone (trees in 3D, surface materials, editor UX)

Labels: LOCAL-MEASURED (measured here), DEDUCED, DESIGN (a decision recorded here; reversible unless stated).
Scope: owner order buildings, materials, FEATURES, roofs, terrain last. This task is FEATURES. Nothing committed.

## Invariants (root, not symptoms)
I1 The op log stays the only truth. The page never writes a file; every edit is an op written through the ONE library
   (`compiler/ops/api.py`, routes `/api/batch` and `/api/append`). No new route was added.
I2 `o3e.ops/2` is a strict superset of `/1`: a /1 file parses unchanged, a file is written as /2 only when it holds a /2 op
   (`api._finalize`, unchanged rule), `S.OPS` (the /1 table) is untouched. New names are engine-neutral.
I3 A feature is addressed by its SOURCE key plus a fingerprint, never by a release feature id. Stale or missing targets are refused
   with the existing codes (OPS_STALE, OPS_ORPHAN, OPS_AMBIGUOUS, OPS_NOT_REALISED), never silently applied.
I4 Appearance ops never change geometry. A surface `material.set` carries attributes only; the neighbour invariant of
   `merge.Ctx.collect` (every feature no op targets is geometrically identical to the layer-free baseline) is kept and now also covers the
   targeted surface itself (its geometry is compared too, because only its attributes may differ: checked in tests).
I5 Default off means byte-identical: no `/2` op, or `visual.paint_materials` off, gives the same product bytes as before
   (`identity.sh`, SCORES.md).

## The one mechanism per concern (and what it replaces)
| concern | mechanism | replaces |
|---|---|---|
| move a tree | op `tree.move {target{key,fp}, at}` (`at` = NEW position in the same frame as `tree.add`; `fp` = where the editor saw it). The key, and so the seed (yaw, asset choice), is unchanged. | "delete + add" (new key, new yaw) |
| resize a tree | existing `tree.set {height_mm, crown_diameter_mm}` | nothing (already existed) |
| delete a tree | existing `tree.delete` | nothing |
| species class | NOT an op field. The model has position, height, crown only; the asset form is derived from height and crown by the generator. Refused by absence (no op exists), explained in the UI. | - |
| paint a road, footway, water body or ground tile | `material.set` with new optional field `kind` in {building (default, omitted), road, footway, water, terrain}; part must be `all`; material must be in `S.SURFACE_MATERIALS[kind]`; tint free | nothing; buildings unchanged |
| refuse geometry edits of source-driven features | code `OPS_NOT_EDITABLE` for any op named `road.* water.* footway.* kerb.* bank_wall.* road_centerline.*`; `terrain.*` keeps `OPS_UNSUPPORTED_TERRAIN` | `OPS_UNKNOWN_OP` (less helpful) |
| painting in the export | the existing region switch `visual.paint_materials` (EDIT-10) now also paints classes road/footway/water/terrain from `material_surface` / `tint_surface_srgb` | - |

Conflict rule for a tree (one table, `schema.check_static` and `bind.tree_conflicts` agree): `tree.set` and `tree.move` on the same tree
COMPOSE when their field sets are disjoint (a move is the field "position"); two moves, a move and a delete, overlapping sets conflict.

## What is NOT editable, and how it is refused
Roads (centre line, width, kerb, markings), footway geometry, kerbs, bank walls, water boundaries and terrain shape come from source data
and generator rules; editing them would change the footprint-style invariants that failed review in EDIT-6. Refusals are clean and in
three places: (1) schema: `OPS_NOT_EDITABLE` with the reason per class (`S.NOT_EDITABLE`); (2) server: `session.not_editable` and
`session.surface_materials`; (3) UI: hovering a non-editable node says why in the status line, Delete on a non-tree says why, the Height and
Move-tree tools say what they work on. Their APPEARANCE is editable (material, tint). Tree species and leaf type are not editable.

## Binding of surface ops (honest limits)
Roads and footways whose key is an OSM way are bound against the source records at `ops check --region` time (missing key: OPS_ORPHAN;
fp farther than 3 m from the way: warning). Water bodies (derived from the coastline), ground tiles (`terrain-tile:E..N..`) and derived
footways have no source record to check against: their key is verified against the BUILT SCENE during the compile
(`Ctx.collect`, OPS_NOT_REALISED when the (class, key) pair is not a feature). So `ops check` says APPLIED with a note, and a wrong key or a
wrong kind fails at compile with a named op. This is stated in the check entry (`note`). DEDUCED limit: a stale fingerprint on a ground tile
or water body cannot be detected (no fp tolerance for them).

## Editor UX
Tool palette (4 tools, one active, only its section shown): Select (V), Height (H), Move tree (T), Material (M).
- Selected header (sticky, top of the right panel): `SELECTED: TREE r30c60 - edited, not saved` or the nothing-selected prompt.
- Status line (under the 3D view): active tool, what is under the pointer (or the tool's hint), shortcuts.
- Hover highlight: translucent copy of the hovered feature's own meshes (yellow); selection highlight (orange). Overlays carry
  `raycast = noop`, so they are never picked.
- Keys: Esc (cancel drag, else deselect, else Select tool), Del / Backspace (delete the selected tree; for anything else a message says why not),
  Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y (pending edits), V H T M (tools). Keys are ignored while typing in a text field.
- Move tree: drag the selected tree; ground point from a raycast against the release's terrain tiles; steps of 10 cm; clamped 1 m inside the
  region bbox. The preview lifts the tree to the terrain under the new position (display only; the compile decides the real height).
- World to region frame: the GLB frame is local ENU in metres (x east, z minus north); region mm is projected (UTM) with grid convergence and
  scale. The page fits a similarity (rotation, scale, shift) by least squares from the release's buildings and trees (`E.fitFrame`), so a
  drag distance maps to the right `at` delta; the fit residual is reported (SCORES.md). DESIGN: fitted, not assumed.
- Size: height and crown buttons in 1 m steps (`tree.set`), clamped to the schema range.
- Surfaces: Material tool; part selector hidden (one surface); the palette shows only the kind's allowed materials.

## Failure cases considered
partial writes: batch is all-or-none (unchanged). Crash/restart: pending edits are page-only; saved ops live in the op log. Race: compare-and-set
`base_sha` (unchanged). Reused ids/stale versions: key + fp; `tree.move` with an fp that no longer matches gives OPS_STALE; a deleted source tree
is rebound by distance once (REBOUND) or refused (ORPHAN/AMBIGUOUS). A move into a private zone: the server guard checks BOTH `target.fp` and
`at` (previously only one of them). A moved tree that lands on a building or kerb is handled by the existing site rules (relocated or dropped:
OPS_NOT_REALISED names the op). Cross-platform: integers only, no floats in ops.

## Not done (deliberate)
Rotation and scale gizmos, `tree.set yaw_mdeg`, street objects (`object.*`, catalogue), terrain-following preview of a moved tree beyond a vertical
lift, species classes, polygon-level ground cover (the scene has terrain TILES only, no land-use polygons: "ground cover" = ground tile
material), BeamNG adapter mapping for painted surfaces, performance milestone (per-tile slices, BVH).
