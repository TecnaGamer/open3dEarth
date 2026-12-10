# PAV-1 final: pavilion class (`--pavilion-order`) and plaza paving evidence (`--plaza-paving`), 2026-12-10

Role: implementer (Claude Opus), CPU only. Nothing is committed and nothing was copied to the game folder. `<data>` is
the data root; labels are as in AGENTS.md. Design and pre-registration: compiler/adapters/beamng/DESIGN_PAV1.md.
Sections 1-5 were hashed before any code: e1cd51318615c070611eef30913bf4cf3412580c653a0dfa3c90bfdf1be42d2a. Section 6
holds the amendments and the results. Checkpoints: PAV-1-1 to PAV-1-5.

## 1. Diagnosis (DESIGN_PAV1.md 1)
- The kiosk is OSM way/336297032 `building=kiosk`, release feature f-o3e-default-0000001190. It came out as a box
  for these reasons:
  - It is an LoD1 extrusion (the shape rung kept it).
  - facade.py classed it as a domestic brick box.
  - The flat released roof stayed.
  - ROOF-1 read the cupola as a plant box and the eave as a parapet.
- Lidar sees a clean pyramid roof (26.3 deg, eave z 6.40) with a cupola (top 9.57). The lidar roof sits 2.3 m north
  of the OSM footprint and is no larger than it, so the footprint was traced from the roof outline.
- Paving: Broadway Square is `place=square` with no surface tag and is not a released feature. Its untagged walks get
  US concrete, and its ground pockets continue the neighbouring walks. Brick share before: 2.6 %.

## 2. Mechanism
- `pavilion.py` has two parts.
  - Producer `measure`: fits a hip/pyramid roof to lidar points and writes o3e-pavilion-observations@1.
  - Builder `Pavilions`: the class rule (hip/pyramid verdict, not a residential tag, small, rectangular, free
    standing, on the ground, eave <= 6 m). It draws everything: plinth, cream base, posts, frieze, transoms,
    shutters, fascia/soffit, curved brackets, a standing-seam hip roof at the lidar eave and pitch, a cupola only
    where the lidar sees one, and a stone apron.
  - facade.py and roof_elements.py skip these buildings. Visual only.
  - Optional OBSERVED facts: o3e-pavilion-facts@1.
- `paving.py` hands road.py overrides with this evidence:
  - E1: OBSERVED facts by OSM way or area. An area fact covers the ground inside it and the walks that are mostly
    inside it.
  - E2: OBSERVED surface tags on pedestrian areas.
  - E3: INFERRED material for `paving_stones` walks. Owner decision: OFF by default; on only if the spec sets
    `rules.tag_learning` true.
- The only facts added are the owner's, kept in `<data>/derived/pav1_2026-12-10/`: `paving_spec.json` and
  `pavilion_facts.json`, both labelled OBSERVED (owner reference views).
- Amendments made before any build, after the first producer run:
  - A1: fix for the roof-plan extent, which could only shrink between passes.
  - A2: when the footprint is the roof outline, the walls stand inside it by the class prior of 0.8 m (INFERRED).
  - A3: the base must be on the lidar ground and the eave <= 6 m above it.
- Fix round: a stone apron fills the 0.8 m ring under the inset walls (sky showed through it).

## 3. Results (final level, E3 off; DESIGN_PAV1.md 6.3-6.4)
- Bars met:
  - V1: 4 planes, 26.35 vs lidar 26.09-26.71 deg.
  - V3: eave within 0.04 m.
  - V4: only by the INFERRED 0.8 m prior.
  - V5: cupola 0.06 m from the ridge.
  - V6: 12 brackets.
  - V7: colour classes.
  - V8: transoms.
  - P1: brick 90.7 %.
  - P2.
  - T1: +0.094 %; the benchmark pavilion has 1,400 triangles.
  - T2: collision equal per tile.
  - I1: 0 other layouts differ.
  - I2 / I3: Rotterdam demo35 and Fells `diff -rq` empty.
  - C1: obstruction pass, zip ok.
  - D1, F1.
- Bar missed: V2. The apex is 8.314 vs a lidar ridge of 7.743 (0.571 > 0.5); the cupola hides the true apex.
- Tests: test_pav1 18 OK. It fails on HEAD with an import error. gen4, gen1, tex1, roof1, demo29, fells5, fells8 OK.
- Still wrong:
  - Thin sky slivers at the apron corners.
  - Flat-colour materials and faint seams.
  - The wall inset is a prior.
  - The second pavilion (f-...1039, a hip hut on a raised deck) could not be judged: the camera was blocked.
  - About 9 % of the square is still sett.
  - E3 (18 walks / 2,954 m2, including the promenade) needs aerial confirmation before it is turned on.
- Level: `<data>/out/pav1/o3e_fellspoint_14.zip`, sha256
  8bcbfcb4b119e427bd05e1b47a23380d9c3db1a24c82f6b11b283369bf86695a. Compile 244.8 s wall (round 1 251.9, fix 282.7).

## 4. Commands (`<data>/build/tmp/pav1/`; heavy steps under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19`)
`run_pav1.sh snap failfirst tests base noflag ident_fells build zipcheck ident_rot`; `final_steps.sh` (final build,
checks, `eval_pav1.py`, `eval_plaza.py`, gen4 `collision_check.py`); `render_pav1.sh`; `pairs.py` (renders in
`final/`). Producer: `python -I -B compiler/adapters/beamng/pavilion.py measure --release REL --points
frame.npz --building-shapes SH --building-shapes-sha256 SHA --building-classes 1 --out fells_pav_obs.json`.

## 5. Files (uncommitted)
- New: compiler/adapters/beamng/{pavilion.py, paving.py, DESIGN_PAV1.md}, compiler/tests/test_pav1.py,
  handoffs/PAV-1-{1..5,final}.md.
- Modified: build.py, run.py, roof_elements.py, applied with `<data>/build/tmp/pav1/pav1_patch.py`. HGT-1 has
  uncommitted edits in the same build.py/run.py. Also DESIGN.md section 26.
