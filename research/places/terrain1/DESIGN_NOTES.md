# TERRAIN-1: terrain.sculpt, milestones T0 + T1 + the T2 locality gate (implementer notes; nothing committed)

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Design of record: research/places/edit14/DESIGN.md (EDIT-14).
Owner defaults adopted (from the task): 2 m sculpt grid (the compile's `drape_cell_mm`), roads/buildings/trees follow the ground, refuse
sculpting near bridges and corridors, absolute level heights, fail closed with no override. Region scale and an AUTHORED label on sculpted
terrain are LATER (items 31/32): nothing here writes a label.

## Invariants and the one mechanism
1. ONE ground authority: `Field` node heights. The op log (`terrain.sculpt` strokes) is the truth; the height delta is DERIVED by ONE
   evaluator (`compiler/ops/sculpt.py: evaluate`) and added to a COPY of the Field by ONE factory (`terrain.finish_field`). The DEM raster, every
   source and the pinned inputs are never written (test: DEM sha before/after).
2. Pointwise height => XY topology of every draped surface is unchanged (design F1/F4). Ground classes may only move in z (checked on released bytes).
3. Locality L: any feature changed by the sculpt lies in the allowed set (support + `sqrt(2)*cell + 1 m`; buildings add one lattice hop). Observed
   from RELEASED artefacts, never derived (design O2). Fail closed: no override, a false refusal is allowed, a false accept is not.
4. Flag off => the code path is not entered: `finish_field(field, None)` returns the same object; ops without the flag are OPS_NOT_ENABLED.

## Owners / readers / writers
| thing | owner | readers |
|---|---|---|
| `terrain.sculpt` op fields + limits | `ops/sculpt.py` (`check_op`), registered in `schema.V2_OPS` (o3e.ops/2) | schema, merge, tests |
| delta evaluation | `sculpt.evaluate` (int64 mm / ppm; IEEE +,-,*,/,sqrt only) | `terrain.finish_field`, `merge.Ctx.apply_terrain` (dry run on zeros: out-of-region / budget before any build) |
| the Field becomes final | `terrain.finish_field` | `scene_no.build_ground`, `shore_surface.apply` (the second `build_field` REPLACES `b.field`; both finish through the factory). `scene.py` (profile nl) is exempt: ops are refused there |
| region switches | `params.terrain_sculpt: "ops"`, `params.terrain_sculpt_clear_mm` (default 20000) | `terrain.sculpt_enabled`, `sculpt_clear_mm`; knob registry entries curated, pin written |
| refusals | `sculpt.refusals` (structures within clearance, private hook), `Ctx.apply_terrain` (flag, terrain_mode, corridor_v1) | compile plan |
| locality verdict | `sculpt.locality_violations` (shared) | scene-level twin `Ctx._collect_sculpt` (inside the compile) and `release_diff.verify` (authority, released bytes) |

## Failure cases covered (each a fail-first test in compiler/tests/test_terrain1.py)
flag off with ops; /1 header; unknown/unsupported terrain ops (`terrain.set` still OPS_UNSUPPORTED_TERRAIN); float / out-of-range / too many points,
radius, dz, passes, height; ramp with 3 or equal points; stroke leaving the region (static, pin time, and node-grid dry run); >2000 strokes;
adaptive terrain mode; corridor_v1; bridge/tunnel/covered/layer!=0 highway within clearance (and warn_skip drops the op); private-zone hook (generic
message); two strokes never conflict (order = ascending id); path sample count independent; zero delta bit-identical; factory refuses a Field subclass;
static scan for any Field built outside the factory (+ planted mutant); locality gate with planted far changes in features / glb / collision /
instances (each killed by its artefact AND missed when that artefact is skipped), 1-quantum far shift, topology change and horizontal move in a ground
class, presence mismatch, margin 0, byte-level patches of collision.o3col and visual.glb in a copy of B1, decoder failure (fails closed), evaluator
mutant that also lifts ground 100 m away (the compile refuses, naming the stroke), determinism of the release.

## Decisions and stated limits
- Evaluation is float-free except IEEE-exact operations on integers; bit-identical on any IEEE platform (DEDUCED; one platform available: HYPOTHESIS for
  cross-platform equality). No JS port or parity vectors yet (editor is out of scope): T3.
- Sculpted nodes are marked `inferred` on the Field (the existing mechanism that makes vertex height assertions INFERRED); the extra
  `z_rule: dtm_field+sculpt` attribute and sculpt provenance step of design 1.2 are NOT written yet (NOT DONE).
- Bounds are schema limits in `ops/sculpt.py` (not region params): path 64 points, radius 1..100 m, |dz| 50 m, heights -500..9000 m, passes 8, 2000 strokes,
  4e6 touched nodes, 2e7 evaluations. `compiler/ops` is outside the registry's scan dirs (as `schema.MAX_RADIUS_MM`); the one TUNABLE, the clearance
  around structures, is the registered region param.
- Bridge/tunnel knowledge in the generic profile comes only from OSM highway ways tagged bridge/tunnel/covered/layer/location (those roads are not
  drawn: `classify`). `man_made=bridge` and railways are not loaded by `load_osm`, so they are NOT detected (limit). corridor_v1 regions refuse every stroke
  (zone geometry exists only after planning; conservative).
- Private-zone refusal: `sculpt.refusals(private=...)` and `Ctx.private` are the hooks; the editor's `Seal`/`check_layer` (compiler/ops/ui/privacy.py) does
  not yet look at `path` points (not edited here by instruction). NOT WIRED: it must yield the generic message and pass `Window.bbox_denied`.
- Preview-vs-compile (design 2.5), the editor tool, and the JS port are T3; not done.
