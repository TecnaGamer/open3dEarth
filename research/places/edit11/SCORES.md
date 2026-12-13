# EDIT-11 scores (LOCAL-MEASURED, 2026-12-13)

- Tests: test_ops, test_ui1, test_edit9, test_edit10, test_editor3d, test_edit11 = 156 passed in 136 s (22 new in test_edit11: schema, bind incl. conflicts and stale targets, toy compile with surface paint, server guard, node helpers).
- Toy drive (real mouse/key events, headless Chromium, screenshots in toy/): hover, select, T shortcut, drag, resize, Ctrl+Z, save, Del, Esc, non-deletable building message, road material + tint, compile 3.5 s wall. World-to-region frame fit rms 0.00003 m (8 of 9 pairs).
- Fells public window drive (fells/): 660 of 700 pairs used, fit rms 0.063 m; move+size+delete+road material saved and compiled OK in 40.8 s.
- Finding: a long drag put a tree on a road/water; compile refused with OPS_NOT_REALISED (site rules drop it). Correct refusal, but the preview does not predict it (not done).
- Identity (identity.sh vs git archive HEAD, toy, flag off): plain compile and /1 ops layer: every product file byte-identical (visual.glb, features, instances, ledger, ...) EXCEPT manifest.json, which embeds the code digest. Release hash moves (4f47aaa2947e vs 077e46e0a727 plain) because products_real.py and merge.py are digested.
- Not run: mutant check.
