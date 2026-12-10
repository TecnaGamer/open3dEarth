# GROUND-5 checkpoint 3: lime lettering on level 22 corner walks (coordinator, read-only checks, 2026-12-10)

Source: game screenshot cam03 on level 22 vs level 19 (owner-side test, files outside the repo).
Observed (LOCAL-MEASURED by eye): on level 22 the corner walk surfaces at cam03 are darker grey than level 19 and carry
bright lime outlined lettering (a word fragment, "IMPORT..."), absent on level 19. Looks like an engine placeholder
texture, not an intended mark.
Static checks on the level 22 zip (no builds run):
- Every material used by the 25 tile meshes (201) is defined in main.materials.json; none undefined.
- Every texture path referenced by the materials exists in the zip (0 missing).
- The sidewalk and concrete material definitions are identical to level 19 after the level-name substitution.
- Materials new in 22 vs 19 are only brick-tint variants (--brick-tint-bounds).
So the lettering is not an undefined material or a missing file. HYPOTHESES (open): a UV or mesh problem on the merged
ramp or mitre-closed polygons; a wrong material on merged features whose id was renamed (suffix ~2); an engine
fallback for a degenerate polygon. Needs a render at the cam03 bookmark (cameras_fellspoint12.json) of level 22 vs
the ramp_merge-off build once the PC pause is lifted.
Safe pair for testing meanwhile: level 20 (no ramp_merge, no tint) and level 21 (tint only).
