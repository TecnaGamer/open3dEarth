# Default flag set for new Fells builds, decision 2026-12-10 (coordinator)

Evidence: game tests of levels 13, 19, 20, 21, 22 (Earth main, 2026-12-10): same fps/RSS within noise; VRAM +~1.7 GB over idle desktop for all; the lime lettering on level 22 was the game's texture-cooking placeholder (confirmed by a re-shoot after the cooker finished).
Decision: the working default for new Fells builds is the level 21 flag set (GEN-4 base + the five committed feature flags + --brick-tint-bounds) plus GROUND-4 `kerb_raise_mode` deficit (the level 20 setting, accepted residual). `ramp_merge` (level 22) stays OPT-IN: overlap drops fixed but recall only 0.585 -> 0.618 against a 0.90 bar, and it needs the id re-keying step.
Budget: level 19 budget accepted (tris +1.44 %, worst tile +5.59 %, zip +3.95 % vs level 13), owner said "game-test it, then decide": game data shows no fps/RSS cost.
