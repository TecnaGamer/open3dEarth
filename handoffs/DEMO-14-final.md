# DEMO-14 final: lidar-checked building shapes (implementer, opus)

## Result
- New standalone producer `compiler/adapters/beamng/lidar_shapes.py`, plus `compiler/tests/test_demo14.py` (18 tests,
  all pass). No edits to build.py, run.py, facade*.py or DESIGN.md.
- Point cloud: AHN5, downloaded with approval: 2 GeoTiles, 443 MB, in `<data>/raw/ahn5-laz_demo14_2026-12-07/`
  with MANIFEST.json and sha256.
  - Capture: 2022-12-18 to 2023-02-13 (DEDUCED from LAS adjusted GPS time; median 2022-12-18).
  - This is the same epoch the 3D BAG used for 310 of 342 panden in this slice. So the lidar and the release are not
    independent; we fix compiler and representation errors against the same survey.
  - The local AHN4 tiles (2020) were not used.
- Output: `<data>/derived/demo14_shapes_2026-12-07/building_shapes.json`, kind `o3e-building-shapes@1`.
  - sha256 2520a19d47cc54b92738a446a8516d0e67af21e73b701106a03deb8a0d7200b5, also in `building_shapes.json.sha256`.
  - Ranked table: `work/table.txt`; run log: `work/run.log`.
  - Renders: `<data>/out/demo14/renders/`. 18 buildings, each with a street view (driver's eye, lane point about
    50 m away) and an aerial view. Released on the left, corrected on the right, lidar points coloured by height.
- Of the 77 buildings within 60 m of the lane: 14 corrected, 63 kept as released (reason recorded per building).
- Global fail-closed checks: D1 lidar ground minus released ground, median +0.009 m (240 035 samples). D2 best
  horizontal shift (0, 0); 93.5 % of building points fall inside the footprints. LOCAL-MEASURED.

## What disagrees, ranked by visibility (LOCAL-MEASURED)
Details for all 77 are in `work/table.txt`. Visibility is the visible solid angle summed over lane samples every
10 m, with horizon occlusion.

**Wrong height / flat tops.**
- 13 of 14 buildings that the compiler drew as flat tops (demoted from 3D BAG) carry large errors. Examples
  (rank: building, released vs lidar, MAE in the scoring cells):
  - rank 1, 02469: flat at 100.6 m. The lidar shows two towers on a podium of about 20 m. MAE 23.6 m.
  - rank 3, 02679: flat at 92.3 m over a podium. MAE 33.2 m.
  - rank 8, 02673: the 190.7 m block. Lidar top 207 m (99.5th percentile); most of the footprint is a podium
    around 20 m. MAE 94.6 m.
  - rank 2, 02551: MAE 6.4 m.
- 13 buildings show more lidar roof levels than released levels: their setbacks are missing.

**Spikes.**
- Released roof more than 3 m above every lidar point in a cell, by area:
  - largest on the demoted blocks (02673: 1 275 m2);
  - on LoD2.2 roofs: 02614 22 m2, 02480 30 m2, 02477 25 m2.

**Overhangs and protrusions** (measured only, not built):
- building points 0.5-4 m outside the footprint near roof height: strongest at 02349 (rank 9, about 70 m2);
- at mid height (balcony stacks or bays): 02352 (4 095 points), 02679, 02551, 02614.
- Arcades cannot be seen by aerial lidar. Ground points inside a footprint: 24 at 02469, 1 334 at 02534 (a
  passage or courtyard; no measurement of an arcade was attempted).

## Correction method and gates
The gates were fixed before results (handoffs/DEMO-14-1.md) and no gate value was changed.

Method:
- Terrace shell (LoD1.3-like) on the released footprint:
  - 1 m cells, median of building-class (ASPRS 6) points;
  - 4-neighbour region growing, with small and near-equal levels merged;
  - coverage-simplified outlines, one exact noding;
  - flat roofs (CDT, checked to cover each face exactly), vertical walls split at every incident height, a bottom
    cap.
- Honest score: fit on even-index points, score both shapes on odd-index points.
- Gates G1-G8:
  - G1 coverage >= 0.70;
  - G2 not stale: construction year <= capture year when known;
  - G3 MAE_after <= 0.5 x MAE_before and gain >= 0.5 m;
  - G4 P90 not worse;
  - G5 closed mesh;
  - G6 footprint change < 0.05 m2;
  - G7 no hit in the lane envelope (`check.route_obstruction`);
  - G8 no invented height.

Corrected, by visibility rank (MAE before -> after, m):

| Rank | Building | MAE before -> after | Note |
|---|---|---|---|
| 1 | 02469 | 23.6 -> 0.52 | |
| 2 | 02551 | 6.40 -> 0.62 | |
| 3 | 02679 | 33.2 -> 1.31 | |
| 8 | 02673 | 94.6 -> 3.25 | |
| 9 | 02349 | 7.97 -> 0.27 | |
| 10 | 02479 | 5.71 -> 0.09 | |
| 11 | 02480 | 1.16 -> 0.23 | LoD2.2 spikes |
| 12 | 02477 | 1.07 -> 0.20 | LoD2.2 spikes |
| 14 | 02481 | 2.71 -> 0.21 | |
| 25 | 02354 | 7.28 -> 0.32 | |
| 28 | 02482 | 1.02 -> 0.41 | |
| 33 | 02615 | 3.73 -> 0.72 | |
| 62 | 02353 | 7.29 -> 0.31 | |
| 65 | 02584 | 4.31 -> 0.17 | |

- Lane check: 0 hits on all 14 (13 lane candidates checked in total).

Wrong corrections rejected (real data):
- G3 rejected 54 buildings and G4 rejected 45 (overlapping), almost all LoD2.2 roofs that a terrace would make
  worse. Example: 02516, MAE 0.26 -> 1.15.
- G1 rejected 7: no class-6 lidar, either recent or small buildings.
- G6 rejected 5: un-pinching moved the outline by 0.055-0.109 m2. These include 02523 (rank 29, a demoted flat top
  with MAE 5.6 -> 0.33). It stays as released.
- G8 rejected 2; G5 rejected 1 (02577: an unresolved pinch).

In tests (synthetic): a gable is not flattened; stale lidar is refused; sparse lidar is refused; a cloud shifted
1.5 m aborts the whole file; a lane hit is refused; an open or inverted mesh is refused; the loader fails closed.

## Defects found and fixed during the run (my code, recorded honestly)
1. Mesher. The first real run closed only about 20 of 72 shells. Causes:
   - two precision grids were mixed;
   - wall sides were found by point location;
   - rings touched at a point (non-manifold vertical edges).
   - Now: one 1 mm grid, directed-edge face adjacency, levels grouped by height and un-pinched (3 mm). 71 of 72
     shells are closed.
2. Holdout split. Strip parity is meaningless for AHN5: point_source_id marks flight blocks, and one tower's roof
   was split between the halves, which gave a false G1 coverage of 0.50. Now: index parity. Both fixes were made
   without changing a gate value.

## Limitations
- The terrace outline follows 1 m cells. Upper walls of towers are ribbed (staircases of up to about 1 m), and a
  tower outline can sit up to about 1 m inside the real facade.
  - Visible in the renders of 02469 and 02673; the residual MAE of 3.25 m on 02673 is from edge cells.
  - The ribs give the facade generator many short wall segments.
  - Next step: regularise level outlines to the footprint's dominant directions.
- Sloped roofs are never improved; only flat terraces exist. Plane-fitted levels would be the next rung.
- The lidar and the 3D BAG share the AHN5 epoch, so this is not independent evidence of the real building.
- G2 has no construction-year input in this run (the release carries no year). BAG oorspronkelijkbouwjaar could be
  passed as `built_years`.
- Overhangs, balconies and arcades are measured, not built.
  - `upper_area_m2_est` is meaningless for buildings with almost no class-6 points (02535, 02537); it divides by
    the density.
- Flat roofs are drawn as real collision. Bottom caps sit at the released base (down-facing, not a floor).

## Integration (to apply by the build.py owner; NOT applied)
build.py: one import, two arguments, one line right after `rel = Release(rel_dir)`, and one guard and report line.

```python
from . import lidar_shapes as LS
def build(..., facade_obs_open_only=False, building_shapes=None, building_shapes_sha256=None) -> dict:
    ...
    rel = Release(rel_dir)
    rel = LS.apply(rel, building_shapes, building_shapes_sha256)   # DEMO-14: lidar-corrected shells (visual AND collision)
    ...
    repl = {f for fids, _ in groups for f in fids}
    if building_shapes and repl & set(rel.shapes):
        raise ReleaseError("a building is both replaced (photo mesh) and lidar-corrected")
    ...
    report["building_shapes"] = None if building_shapes is None else \
        {"file": str(building_shapes), "sha256": building_shapes_sha256, "corrected": sorted(rel.shapes)}
```

run.py:
```python
b.add_argument("--building-shapes", default=None, metavar="SHAPES_JSON",
               help="opt-in (DEMO-14): lidar-corrected building shells, o3e-building-shapes@1")
b.add_argument("--building-shapes-sha256", default=None)
# and pass building_shapes=a.building_shapes, building_shapes_sha256=a.building_shapes_sha256 to B.build
```

- Without the flag, `LS.apply(rel, None)` returns `rel` itself, so the path is untouched (tested by `assertIs`).
- `ShapedRelease` swaps the building in `visual_meshes()` and `collision_soup()`. So every reader sees the shell:
  Facades, the ortho drape, furniture, street, trees and check.
- DESIGN.md needs a section 17: this is a declared I1 exception like section 10, for listed buildings only.

## Integration build (LOCAL-MEASURED)
Built through a driver script that wraps `beamng.build.Release` with `LS.apply`: the same effect as the diff above,
with no repo edit.
- Output: `<data>/out/demo14/build`, level `o3e_rotterdam_demo14`.
- Flags: the materials root plus trees, street, facades with observations, and furniture. No ortho.

Checks:
- references OK; package check passes;
- route: 0 gaps, 0 steps; max |dz| 8.3 / 8.4 / 11.1 mm per wheel line, identical to DEMO-13;
- lane obstruction check passes: 23 089 candidates, 0 hits;
- the facade generator ran on all 354 buildings, with 0 rejected elements.

Regression to fix before using this with `--facades`. The ribbed walls give fewer generated elements on corrected
buildings (DEMO-13 -> DEMO-14):

| Building | Windows | Balconies |
|---|---|---|
| 02469 | 1 171 -> 1 021 | 1 023 -> 0 |
| 02673 | 2 666 -> 1 111 | (not compared) |
| 02679 | 621 -> 302 | (not compared) |
| 02480 | 23 -> 2 | (not compared) |

Recommendation: regularise the level outlines first (see Limitations), or use the shapes without `--facades`.
Not seen in game.

## Files
- Code: `compiler/adapters/beamng/lidar_shapes.py`.
- Tests: `compiler/tests/test_demo14.py`. Run:
  `O3E_TEST_TMP=<data>/build/tmp nice -n 19 <data>/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_demo14.py`.
- Data root:
  - `raw/ahn5-laz_demo14_2026-12-07/`;
  - `derived/demo14_shapes_2026-12-07/` (shapes, sha, `work/` crop npz 408 MB plus the frame npz, logs, table);
  - `out/demo14/renders/`;
  - `out/demo14/build/` (integration build).
- Reproduce:
  1. `crop` (envs/demo11, which has laspy and lazrs);
  2. `frame`, `run`, `render` (envs/py).
  - Commands are in the CLI docstring; the bbox is RD 92250 435650 93010 436530.
- Nothing committed. No /home paths or derived geodata in repo files.
