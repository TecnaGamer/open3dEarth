# SFM-1 checkpoint 3: run A scored (held-out once): fails every bar; run B pending

Claude Opus, 2026-12-09. Nothing committed. `<data>` = private data root. Labels as in AGENTS.md.

## Since checkpoint 2
- Dev split of A scored for the convention check: S0/S1 median 780/786 px. Label-free cause: OpenSfM left
  components 0 and 2 upside down and 1 on its side (in its own frame; above-horizon observations never above the
  camera). Collinear street tracks leave roll free under GPS alignment; the `horizontal` prior allows a 180 deg flip.
  Addendum 3 (sha256 6561ed33...0833): gravity levelling per component. After it: yaw within ~2 deg of Mapillary,
  tilt within ~2 deg, 488 wall associations on component 0, held-out wall residual 0.60 m (S0).
- Dev re-scored once to confirm: still 242/234 px. Label-free cause: this sequence's raw device GPS (the
  pre-registered prior) sits ~11 m east of Mapillary's computed positions, along the street (median computed-raw
  dx -11.1 m, |d| 13.9 m; other sequences 0.5-9.6 m). The S1 wall fit cannot correct along-street offset (facades
  parallel to the street; 3 m prior to S0). Not a convention error: no further fix (prereg).
- **Held-out, scored once (run A, 5/5 panoramas in component 0):** S0 median 199.5 px [CI 152.7-216.9], p90 251.6,
  0/16 pairs, assoc 0/10; S1 196.4 [147.9-218.3], p90 252.1, 0/16, 0/10. R0 84.4 (0/16), R5 62.8 (3/16).
  Fails C? no (5/5); B1 fails; B2 fails.
- A post-hoc exploratory arm (anchor to Mapillary computed positions) was denied by the permission system as
  beyond-scope iteration; not run. Listed as a next step only.
- Secondary (A): S1 vs Mapillary computed: position 13.2 m median [11.3-14.7], yaw 2.5 deg [2.3-2.7]; S1 vs R5:
  12.7 m, 6.4 deg, dz -1.4 m. Skyline residual median on 18 common panoramas: R0 55.6, R5 12.8 (fitted to it),
  S0 34.1, S1 26.6 px.

## Next
B masks (sky mask for 892 images, slow) -> B pipeline -> align -> primary per prereg -> held-out once -> s4 ->
SFM1.md, SFM-1-final.md.
