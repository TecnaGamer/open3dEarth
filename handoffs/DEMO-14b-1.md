# DEMO-14b checkpoint 1: regularised lidar shapes, acceptance fixed before results

Task (coordinator): make the corrected shapes usable with `--facades`.
1. Regularise the outlines into straight walls, with acceptance fixed first.
2. Then integrate (`--building-shapes`, DESIGN.md section 17), build demo17, render and look.

## Hand-drawn expectation (written before any regularised result)
- Made from nadir maps of class-6 lidar heights with the released footprint outline only
  (`<data>/out/demo14/annot/*_nadir.png`). No staircase or regularised outline was drawn on them.
- E = straight vertical wall runs of at least about 2 m that an ideal shell would have:
  - footprint edges (counted on the outline; small notches counted);
  - step walls between roof levels that are visibly distinct (at least about 15 m2, at least about 1.5 m apart).

| Building | Footprint edges | Step walls | E | What the map shows |
|---|---|---|---|---|
| 02469 | ~6 | ~8 | 14 | two towers on a podium, each tower about 4 sides, some flush with the outline |
| 02673 | ~20 | ~8 | 28 | many small notches; square tower (4) plus crown (4) |
| 02679 | ~8 | ~8 | 16 | tower polygon of about 6 sides; 2 podium steps |
| 02551 | ~6 | ~5 | 11 | lower strip (1 long wall); rooftop box (4) |
| 02349 | ~10 | ~4 | 14 | main block, lower block, strip |
| 02480 | ~7 | ~3 | 10 | |

## Acceptance (per corrected building unless stated; none of these may be loosened after results)
- A1 wall planes:
  - N = the number of `facade.wall_segments` of the shell's vertical triangles with length >= 1 m (the
    generator's own wall unit);
  - for the 6 annotated buildings: 0.5 E <= N <= 1.5 E + 4;
  - for the others: N_reg <= N_staircase (never more).
- A2 shape error not materially worse:
  - MAE_reg <= max(1.2 x MAE_staircase, MAE_staircase + 0.15 m), on the same B-half scoring cells;
  - plus the unchanged DEMO-14 gates G1-G8 against the released shape (G3/G4 included).
- A3 facades restored. On the corrected buildings, summed, from the build report against the demo15 build (the
  released shapes, same flags):
  - openings (windows + balcony_doors + doors + shopfronts) per 100 m2 of shell wall area >= 0.8 x the released
    density;
  - balconies per 100 m2 >= 0.8 x the released density.
  - Raw counts reported too. Wall area falls legitimately where a podium replaces a 190 m wall.
- A4:
  - every shell closed (G5); footprint change < 0.05 m2 (G6); 0 lane hits (G7);
  - demo17 package check and lane obstruction pass;
  - route floor unchanged.
- A5: without `--building-shapes`, the build is byte-identical to HEAD.
  - Same flag set; `diff -rq` of the two outputs.
