# ROOF-1 final: roof-owned elements (parapets, chimneys, dormers, plant boxes, pediments), 2026-12-09

Role: designer+implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU; nothing in ~/bnge-tests.
`<data>` = the data root. Labels as in AGENTS.md. Design note (written before the code):
compiler/adapters/beamng/DESIGN_ROOF1.md (section 6 records the changes made after the first look); pointer
DESIGN.md 22. Checkpoints ROOF-1-1, ROOF-1-2. facade.py, facade_tex.py, lidar_shapes.assess, ownership_exact.py and
validate/policy.py untouched. Private local build (FELLS-6 PRIVATE photo facts in the level); nothing private in the repo.

## 1. Mechanism (opt-in `--roof-elements [ROOF_OBS_JSON]`)
- ONE owner, new `compiler/adapters/beamng/roof_elements.py`; one hook in build.py (after facades; visual only,
  added to `added_visual`, so the package obstruction check covers it; `changes_geometry` includes it); run.py flag
  (without a file: priors only).
- Producer `roof_elements.py measure` (offline, like lidar_shapes): building points (class 6, or the LIDAR-1 rule)
  against the DRAWN roof (corrected shell or released mesh). Clusters >= 0.5 m above it, > 0.6 m inside the outline,
  >= 4 points. Refused when:
  - the local ring offset is > 0.5 m (drawn roof is not the lidar roof there);
  - < 50 % of points are single returns (trees, wires);
  - the rise above the LOCAL roof is < 0.5 m;
  - size or rise is outside element bounds (massing).
  Kinds by padded-hull area, rise and drawn slope: chimney, dormer, plant box. Parapets per exterior, flat outline
  edge from the band rise (party walls excluded). The file pins release, frame, shapes sha and a sha256 of every
  drawn roof; the build refuses any mismatch.
- Evidence order (R3): a building the lidar can see (density >= 2/m2, coverage >= 0.7) gets ONLY observed elements.
  INFERRED priors (era, class, use) apply only where it cannot. Pediments are prior-only: civic class, front = merged
  facade walls with a door (facade layout, read only), set back to the first face inside the roof.
- R4: every element lies inside its own footprint and outside every other one, else it is refused and counted.
  Collision is unchanged. No random draws.

## 2. Fells level (LOCAL-MEASURED) `<data>/out/roof1/`
- `o3e_fellspoint_10.zip` sha256 538028da9dc308dc1fa29c69f1e1b12abc2899d365c953f21eb3138d56ab10bb. Inputs: PIER-1
  release 342b8ba8..., PIER-1 shapes 7196a55b..., FELLS-6 facts, PIER-1/FELLS-8 flags (no --facade-scale),
  `--roof-elements <data>/derived/roof1_2026-12-09/fells_roof_obs_all.json` (sha256 ba9ac430...15ab).
- 25 tiles, 2,296,801 visual / 438,320 collision tris (PIER-1: 2,280,651 / 438,320; collision equal).
- `check --obstruction`: exit 0, pass. Route obstruction: pass, 6,488 candidates. 3 wheel lines: 0 gaps, 0 steps,
  max |dz| 0.0213 m. `check --zip`: ok.
- Elements built: chimney 689 OBSERVED + 8 INFERRED; dormer 134; parapet edges 364; plant box 364; pediment 4
  INFERRED. Buildings: 1,161 observed, 18 prior.
- Refused, counted:
  - "no height above the drawn roof": chimney 96, plant box 44, dormer 1. HYPOTHESIS: the shell's 1 m cells already
    carry the bump, or a higher shell level sits under the box.
  - "outside its own roof": plant box 66, dormer 31, parapet 27, chimney 10, pediment 2.
- Measure summary (all points): 1,161 of 1,179 observable. Objects: chimney 792, dormer 166, plant box 474; 391
  parapet edges. Refused: roof offset 180, massing 119, multi-return 16, below local rise 31.

## 3. Acceptance (bars fixed in DESIGN_ROOF1.md 5 before scoring; not lowered)
- A1 identity without the flag (one snapshot of the working tree; base = HEAD build.py/run.py, no roof_elements.py;
  facade.py identical in both, GEN-2 is editing it): Rotterdam demo35 flag set `diff -rq` EMPTY
  (`ident_rot.txt`); Fells flag set `diff -rq` EMPTY (`ident_fells.txt`). Met.
- A2 held-out placement: even-index points place, odd-index points are the reference (same rule), match within 1 m
  (chimney) / 2 m (plant box, dormer).

  | Set | Buildings | Precision | Recall | Bar | Chimney P / R | Plant box P / R | Dormer P / R |
  |---|---|---|---|---|---|---|---|
  | Fells | 1,158 | 0.759 | 0.768 | 0.75 / 0.65: met (precision only just) | 0.691 / 0.703 | 0.838 / 0.845 | 0.841 / 0.790 |
  | Rotterdam (AHN5 class 6) | 257 | 0.757 | 0.778 | met | 0.740 / 0.769 | 0.791 / 0.792 | 0.780 / 0.845 |

  Precision and recall are for chimneys + plant boxes. This measures stability against held-out returns, NOT truth
  from an independent source (no photo check of individual chimneys). At half density, small chimneys are found less
  often: 466 per half vs 792 with all points.
- A3 prior skill (descriptive, no bar; `eval_prior_fells.json`): priors forced on all 1,161 observable Fells roofs.
  - Chimney position: precision 0.024, recall 0.03.
  - Building level: a prior chimney on 993 roofs; 342 of them have an observed chimney; 92 observed-chimney roofs
    get no prior.
  - Plant-box prior: fires on 15 roofs; lidar shows plant-box-sized bumps on 302 roofs (roof decks and stair
    housings on rowhouses, HYPOTHESIS).
  - Priors are weak here, which is why observation wins.
- A4 mesh cost: 16,150 tris / 1,179 buildings = 13.7 per building (13,700 per 1,000; bar 60 per building, met).
  Extra geometries 668 -> 768 = 4 per tile (bar 5, met), about 85 per 1,000 buildings. Visual +0.71 %.
- A5: met (above).
- A6 looked at: flat-colour software renders, NOT the game, `<data>/build/tmp/roof1/pair_*.png` (PIER-1 above, ROOF-1
  below) and `render_roof1_ped/`. What I saw:
  - rowhouse roofs now carry brick chimney stacks, grey plant boxes and gabled slate dormers, and pale coping lines
    on flat edges;
  - the benchmark head house has a pediment on its north front at the LoD1 wall top. It is off-centre: the merged
    door walls span only part of the front. The head house is still 13.3 m vs about 20 m real (G6, not mine).
  - on building 0543 the pediment stands on a long street side and reads edge-on as a fin (prior artefact);
  - one tall brick "chimney" (about 4 m, building 1207) is probably a stair or lift housing (kind by size only).

## 4. Tests
- compiler/tests/test_roof1.py: 18 OK (`<data>/build/tmp/roof1/tests_roof1.txt`).
- Fail-first on a HEAD archive: import error (`failfirst_head.txt`).
- Invalid fixtures are refused: stale roof digest, other shapes sha, other frame, an element over the party wall,
  a multi-return cluster.
- Also OK: test_demo2, demo10, demo14, lidar1, fells8, pier1 (`tests_related.txt`; run before the last
  roof_elements edits; build.py unchanged since and the no-flag path does not enter roof_elements code, DEDUCED).
- Full suite not run.
- `tools/check_public_text.py`: exit 0 on every repo file I wrote or edited.

## 5. Still wrong / not done
1. Not seen in the game. Flat colours, no textures: brick chimneys do not match the textured facades exactly.
2. Kinds are by size only: lift/stair housings can become "chimneys" or plant boxes; roof decks with rails become
   plant boxes (a solid box where the real thing is open).
3. Pediments are prior-only, centred on the door-wall span (not the whole front), and can land on a side street wall.
   Lidar parapet measurement does not resolve pediments; no monitors, glazed roofs or roof terraces.
4. Elements whose padded hull crosses the outline are refused rather than clipped (134 observed objects).
5. Priors were not tuned and score poorly (A3); a held-out tuning set would be needed before relying on them in
   cities without lidar.
6. The first build (before the observed-top and pediment set-back fixes, DESIGN_ROOF1.md 6) is kept as
   `<data>/build/tmp/roof1/build_report_first.json`.

## 6. Commands (repo root; D=<data>; PY=$D/envs/py/bin/python; heavy steps under flock/nice 19/prlimit/2 threads in script)
```
$D/build/tmp/roof1/run_roof1.sh measure                        # Fells, all points -> $D/derived/roof1_2026-12-09
SUB=even $D/build/tmp/roof1/run_roof1.sh measure; SUB=odd $D/build/tmp/roof1/run_roof1.sh measure
$D/build/tmp/roof1/run_roof1.sh rot_measure; SUB=even ... rot_measure; SUB=odd ... rot_measure
$D/build/tmp/roof1/run_roof1.sh build check zipcheck           # -> $D/out/roof1, logs $D/out/roof1.{build,check,zipcheck}.log
$D/build/tmp/roof1/run_roof1.sh snap ident_rot ident_fells     # identity without the flag (outputs $D/out/roof1_ident, deletable)
$PY -I -B $D/build/tmp/roof1/eval_roof1.py heldout <even.json> <odd.json> <out.json>
$PY -I -B $D/build/tmp/roof1/eval_roof1.py prior <all.json> <release> <shapes> <sha> $D/out/pier1/beamng/facade_layouts.json <out.json>
$PY -I -B tools/beamng/render_package.py --out $D/out/roof1 --dest $D/build/tmp/roof1/render_roof1 --cams "" \
  --extra "$(cat $D/build/tmp/roof1/views_roof1.json)"
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_roof1.py
```

## 7. Files (uncommitted)
- New: compiler/adapters/beamng/roof_elements.py, DESIGN_ROOF1.md; compiler/tests/test_roof1.py;
  handoffs/ROOF-1-1.md, ROOF-1-2.md, this file.
- Modified: compiler/adapters/beamng/build.py (hook), run.py (flag), DESIGN.md (section 22 pointer, appended).
