# DEMO-7 final: procedural leaf-card trees in the BeamNG adapter (implementer, opus)

## Done
- `compiler/adapters/beamng/trees.py` (new): per released tree, a tapered 8-sided trunk, 3-7 four-sided branches
  (+ forks on crowns >= 1.5 m radius) and 16-100 alpha-tested leaf cards. Every card is written with both windings, and
  its normals point out of the crown ellipsoid. Per-tree randomness comes from sha256(feature_id). The leaf atlas is a
  2048 px RGBA `.color.png` (two sunlit sprays, one darker interior spray, one needle spray) composed from the CC0
  LeafSet024 leaf sprites (colour + opacity sha256-checked against the manifest), else procedural leaves.
- Kept from the release (I11): anchor, yaw, per-axis scale, crown bounds (foliage part), trunk bottom and radius
  (bark part), crown class from the asset name. Collision is untouched (I12).
- `build.py` `trees=False` / `run.py --trees`; `level.py` `material_json(alpha_ref=)` and
  `TextureSets.extra_files`; README section "Trees (DEMO-7, opt-in --trees): INVENTED APPEARANCE";
  `build_report.json` `trees`. DESIGN.md section 13.
- `compiler/tests/test_demo7.py` (12 tests). They check the following:
  - The default path never calls trees.py (module made to raise, package bytes equal).
  - Collision nodes are identical with and without `--trees`.
  - Builds are deterministic, and the tree id drives the seed.
  - Trunk base sits at the anchor; crown top and radius are kept.
  - Every leaf triangle has an opposite-facing twin; front and back winding are checked per class.
  - The material sets alphaTest and alphaRef and has no doubleSided; the atlas is a power-of-two RGBA PNG with
    binary alpha, and the opacity map equals that alpha.
  - A foliage sha mismatch, or no texture set at all, gives procedural leaves.
  - A tree whose asset has no crown keeps its released parts.
  - README and report say INVENTED.

## Evidence (LOCAL-MEASURED, reg4 Rotterdam release da5521ef..., `--materials --replacements --ortho`)
- Without the flag the output is byte-identical: HEAD code (git archive of 64cee10) and the new code each built
  `--level o3e_rotterdam_demo7` without `--trees`, giving 430 files with equal sha256 lists
  (`<data>/out/demo7/{head_noflag,noflag}.sha256`). The later columnar density tweak only touches trees.py, which the
  default path never calls (tested).
- With `--trees` (`<data>/out/demo7`, 226 s): 1444 trees (832 round, 455 columnar, 157 spreading, 0 kept as
  released). 126 461 cards. Tree triangles: 505 844 leaf + 135 976 wood = 641 820 (444 per tree, max 528). They replace
  about 141 k released tree triangles. Visual total goes from 1 167 155 to 1 667 463 (+43%); collision stays at
  921 529. The check passes (references_ok, route pass). The zip grows from 553 MB to 565 MB. ESTIMATE: 5-10 k trees
  would add 2.2-4.4 M triangles. There are no LODs, so that scale needs LODs/imposters.
- Tests: test_demo2 (14), test_demo4 (12), test_demo6 (13) and test_demo7 (12) all pass.
- Renders (numpy z-buffer with back-face culling, mip-level alpha test and Lambert lighting; an approximation, not
  the game) in `<data>/out/demo7/renders/`:
  - `street_cam03.png` and `street_cam06.png`: left is no flag, right is `--trees`.
  - `lineup_v3.png`: six released trees, with their proxies behind.
  - `render.py` and `lineup.py` are kept next to them.
  - The crowns read as leafy trees with visible trunks and branches. Narrow columnar crowns stay somewhat tufted.

## HYPOTHESES / caveats (unverified in game; the game folder was not read)
- Material-level `alphaTest: true` and `alphaRef: 110` (0..255), alpha taken from the baseColorMap alpha, the extra
  `opacityMap` stage field, and the cooked PNG keeping its alpha. If these fail, the crowns show as square cards.
- Mip alpha erosion at distance (trees thinning or vanishing far away) is not controllable from the package.
- Two-sided geometry avoids relying on `doubleSided` and on back-face lighting, at a cost of 4 triangles per card.
- Conifer style is implemented and unit-tested only: the release has no conifer instances.

## Remaining / for coordinator
In-game test of the `<data>/out/demo7` package (alpha test, look, frame rate at cam03/cam06). Nothing is committed.
The package README carries the INVENTED label and the leaf licence (CC0 ambientCG LeafSet024).
