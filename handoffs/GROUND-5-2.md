# GROUND-5 checkpoint 2
Done: default-OFF identity (Fells release content except manifest: empty; COMBO-1 flag build `diff -rq out/combo1` empty; Rotterdam demo35 `diff -rq` empty).
Merged release 6f04c6e2...: 167 ramp features (98 single + 69 pair), 0 overlap/cap/water-edge drops, but feature set differs from HEAD (35 fewer walk/kerb features, 138 renamed `~2`), so sequential feature ids shift:
id-keyed docs (building shapes, height facts, facade observations, tree evidence) re-keyed through external key by `<data>/build/tmp/ground5/remap_ids.py` into `<data>/derived/ground5_2026-12-10/ids/`.
Recall A3.2 measured offline (recall.py): HEAD 141/241 = 0.585, merge 149/241 = 0.618 (bar 0.90 MISSED; 92 lowered nodes are >1.5 m from any site-ramp, not a P3 matter).
Running: chain2.sh (pav roof build check zipcheck det) -> chain2.log. Then render.sh, budget vs level 20, final doc.
