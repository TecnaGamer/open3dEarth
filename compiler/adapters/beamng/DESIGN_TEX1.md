# TEX-1: shared CC0 material library, evidence-ordered material and tint per building (opt-in `--material-library ROOT`)

Status: design note written before the code (TEX-1, 2026-12-09). Labels as in AGENTS.md. Owner policy: images are
measurement-only; appearance comes from a SHARED library of CC0 sets chosen per surface from evidence, never from
per-place photos.

## 1. Problem (audit of the ROOF-1 Fells build, LOCAL-MEASURED from its build report)
- Every brick wall, whatever its colour, uses ONE CC0 relief (Bricks051, a modern machine brick) recoloured to a
  palette entry; painted brick carries the same rough brick relief; 23 palette colours, no variation inside a colour,
  so neighbouring houses that draw the same entry are identical.
- Stone trim (sills, lintels, plinths, cornices, marble stoops) is a flat atlas colour cell: no grain, no joints.
- Generated steep roofs all use one dark clay-type tile set; pre-war Fells Point pitched roofs are slate (prior).
- Not gaps of this owner: setts / Belgian block and brick walks are already drawn by road.py (ROAD-1/2); flat roofs
  (the `roof_flat` proxy) are hardly seen from the street; railings are not drawn in this build (0 balconies).

## 2. Mechanism (ONE owner: `matlib.py`; one hook in facade.py)
- `--material-library ROOT` (needs `--facades`): ROOT holds a DEMO-3 format manifest; every set is sha256-checked
  (`level.TextureSets`). The flag fails closed when a set the rule can name is missing or fails its check.
- The rule `MaterialLibrary.choose(fid, palette)` decides, per building and per wall palette entry the facade
  generator already chose, a (structure set, tint) pair. Evidence order:
  1. observed wall fact (material class + rgb, from the observations file the build was given): the tint is the
     observed colour snapped to the nearest point of the tint grid of that palette entry (so it stays inside the
     measured range, item 4);
  2. ortho/lidar colour class: NOT AVAILABLE for walls (an aerial photo does not see walls); recorded as such;
  3. era/region prior: palette entry + a deterministic per-building value step from sha256("o3e-tex1:" + fid).
  Structure set by class: painted brick -> `brick_red_clean` relief under one paint colour (light and shade ^ 0.6;
  changed after the first look: the CC0 painted-brick set's colour map is flat and its joints vanished without
  normal mapping; that set is fetched but not used); render -> `render_plaster`; unpainted brick: built
  before 1940 (observed year, else family `masonry_old`) -> `brick_old_red` (2 of 3) or `brick_red_clean` (1 of 3)
  by the same hash; later -> `brick_red_clean`, modern family -> `brick_mixed`. Concrete and glass: unchanged.
- Tint: target mean colour = palette colour (0.82 brick + 0.18 mortar for brick, DEDUCED from DEMO-12's ~21 %
  mortar) moved in CIELAB by (kL * sL, kb * sb), kL, kb in {-1, 0, 1}; prior uses kb = 0. The texture is the CC0
  colour map scaled per channel so its mean equals the target (keeps per-brick variation, banding and mortar);
  painted and render sets are recoloured by luminance ratio (paint is one colour), times the set's AO map where it
  has one (added after the first look: the painted-brick colour map is flat, its joints were invisible without
  normal mapping). 512 px colour maps per
  (set, palette, kL, kb); normal and roughness maps shared per set.
- Range (sL, sb) is MEASURED at build time: median |dL| and |db| (CIELAB) between observed wall colours and their
  snapped palette entries in the observations given to this build (n >= 20), clipped to [2, 8]; else ESTIMATE
  defaults 4 / 3. Reported in `build_report.json` `facades.material_library`.
- Stone trim: detail-atlas quads/soups whose UV is the centre of a stone cell (`solid_stone_light`,
  `solid_stone_cream`, `solid_stone_dark`, `solid_sandstone_red`) are drawn with `stone_ashlar` recoloured to that
  cell's colour, planar UVs at the set's repeat. Same geometry, same triangles.
- Steep generated roofs (`o3e_v_gen_roof_tile`): pre-1940 or `masonry_old` -> `roof_slate` (no tint); else as before.
- Hook: facade.py gets `matlib=None`; with it, `self.out` is the library's `Out` subclass, told the building
  (`begin(fid, layout, info)`) before its walls are built; it renames materials as triangles are written (walls,
  stone cells, roof), and rescales wall/roof UVs from the palette repeat to the set repeat. Without the flag nothing
  in facade.py runs differently (byte-identical package; tested on Rotterdam demo35).

## 3. Failure cases
- Missing / tampered set -> build refused (fail closed), never a silent flat colour.
- Supplied layout records (no `info`): family unknown -> year from the record's observed facts, else the prior hash.
- Reused building id -> same choice (pure function of id + evidence); no random state; sorted iteration.
- Material count growth: bounded by sets x palette entries x 9 tints; reported; texture px 512 (ESTIMATE adequate:
  about 2 mm per pixel at a 1.1 m repeat).
- Collision unchanged; geometry unchanged (only material names and UVs).

## 4. Acceptance (set before building and rendering)
- A1 default identity: Rotterdam demo35 flag set without the flag, `diff -rq` against a HEAD-code build EMPTY.
- A2 with the flag on Fells: same triangle count per tile as without (geometry unchanged), `check --obstruction`
  pass, collision identical.
- A3 fail-first test: tests fail on HEAD (no module), pass after; invalid fixtures (sha mismatch, missing set)
  refused.
- A4 LOOK (textured close-up renders of the benchmark north front and one rowhouse street, before/after, written
  here before rendering): better if (a) brick reads as old hand-made brick with visible courses and colour
  variation instead of one uniform machine brick; (b) stone trim shows grain instead of a flat colour; (c) adjacent
  same-colour rowhouses differ slightly in value; (d) no house turns an implausible colour (all within the measured
  range of its palette entry). Worse if repeats/tiling become more visible, or colours drift from the BENCH-1
  red-brown/cream reading.
