# HGT-1 checkpoint 2 (2026-12-10)

- Design note compiler/adapters/beamng/DESIGN_HGT1.md sections 1-4 written and pre-registered BEFORE any code, build
  or render: sha256 of the text up to "## 5. Results" =
  67636a5c9a924f8bdb72c9769c2d7d3bc3bbe9ce3544b3f1fb4209856a117862 (copy `<data>/build/tmp/hgt1/prereg_s1-4.txt`,
  hashed 2026-12-10T05:56:12Z).
- Additional diagnosis: the released box top is already lidar-derived (z_rule lidar_roof_p70+step_lattice); 0136,
  0254, 2101 are stepped releases (intermediate vertex levels) -> refused by rule HGT_RELEASE_NOT_SINGLE_EXTRUSION.
- Prediction recorded in the note: B1 (Pendry head 20.2 m) MISSED by design (HGT_MULTI_PART).
- Next: implement height_facts.py, hook build.py/run.py, test_hgt1.py, producer run, builds REF/NOFLAG/HGT/HGT2,
  Rotterdam identity, checks, renders, results.
