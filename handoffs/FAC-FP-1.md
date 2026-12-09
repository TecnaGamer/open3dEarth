# FAC-FP checkpoint 1 (design, before code)

Done: read AGENTS.md, docs/places/FELLS_POINT.md, DESIGN 15/19/20, facade.py, facade_tex.py. Saved the originals and
a byte-identity script in the session scratchpad (`ident.py`; synthetic + real Rotterdam release da5521ef with the
demo29 and use1 observation files).

Design (one mechanism):
- Style set `midatlantic_rowhouse` (opt-in by `--facades`), plus facts `houses`, `stoop`, `cornice`, `shutters`,
  `lintels`, `door_transom` that work with any style set. No fact and an old style set = old code path, no new draw.
- Per-house variation uses its own seeded rng; record field `walls[].spans` carries per-house wall material.
- New element types `stoop`, `shutter`, `cornice`; all go through `Facades._admit`. Ground-standing ones skip headroom
  and instead must stand on the ground, stay off the road surface and outside a floor-to-roof lane envelope.
- New wall colours in `FT.STYLE_WALL_TYPES` and new atlas cells in `FT.EXTRA_SOLIDS`, painted only when used, so
  palette snapping and the atlas of existing builds do not change.
- Not planned: dormers, chimneys (need roof geometry), Formstone, Flemish bond.

Remaining: implement, compiler/tests/test_facfp.py, render PNG and look, identity run, test_demo*/test_use1,
DESIGN section, handoffs/FAC-FP-final.md.
