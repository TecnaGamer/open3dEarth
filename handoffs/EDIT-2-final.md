# EDIT-2 final (design only)
Deliverable: research/places/edit2/DESIGN.md (12 sections). No code, no existing file changed; tools/check_public_text.py passed.
Recommendation: one op language o3e.ops/1 (EDIT-1 edits = L0; L1 parametric modules; L2 solids and terrain stack). Generator stays native; each stage is cut at its decision boundary (decide -> ops -> realise), default-off, byte-identical; order facade layouts, trees, buildings, kerb/ramp sites. Level-0 partition, TIN, conform stay native.
Language: JSON op trees + integer-only total expression language + CGA-style split/repeat nodes, bounded, no recursion (Python sandbox rejected).
Terrain: one ground function = DEM + integer delta stack at the DEM load boundary; min feather 1 m (TERRAIN_SEAM), GROUND_UNDER_BUILDING rule; gate unchanged. Solids lower to existing classes/materials; 3D CSG limited to 2D polygon booleans, extrusion stacks, convex clipping; mesh import only as pinned input with terms record.
LOCAL-MEASURED: facade layouts 14.07 MB/354 buildings, only 54% of floats on mm grid (facade migration must carry records verbatim). Compile `scene` is ONE whole-region step, so R1/R2 incremental apply depends on phase-2 tile sharding.
Caveats: CGA/Starlark/GEOS claims cited from memory, HYPOTHESIS; speed/size targets are ESTIMATES; ledger handling of op-path ids unverified.
Owner decisions: DESIGN.md section 11 (9 items).
