# DEMO-22 checkpoint 1 (investigation, no code yet)

## Done
- Read AGENTS.md, tester report (sessions 1-5), shots_demo9 cam03/04/06/08 and shots_demo6 aerials, level.py,
  build.py, check.py, run.py, DEMO-19 final handoff (demo19 flags = demo17 set with the demo19 observation file).
- Sibling project BeamNG.Earth (user's own, MIT, read-only) documents TimeOfDay semantics on 0.39.4 (source read)
  and is maintained on 0.40.6: `time` = civil local clock as a day fraction with NOON = 0 (0.5 = midnight);
  core_celestial computes sun/moon/stars from TimeOfDay latitude/longitude/year/month/day/utcOffset; the BeamNG MCP
  tool description "0.5 = noon" is called wrong there. At level start core_environment setState(init_env) and
  "freeroam's start time" change the time within ~20 s (BNE GRACE_S = 20).
- Contradiction: the tester forced 0.5 (meant noon; by BNE convention midnight) and got daylight. Consistent story
  (HYPOTHESIS): the forced value was overwritten by the level-start logic inside the 20 s window; readback 0.85 =
  08:24 local (morning, not dusk). Not verifiable without the game.
- Texture stats (LOCAL-MEASURED, demo19 package): roughness map means asphalt 0.53, grass 0.26, concrete 0.52,
  paving 0.62, soil 0.67, sand 0.67 (times roughnessFactor 0.8-0.95) -> glossy ground; asphalt, concrete, roof_flat
  have no AO map; ScatterSky carries only skyBrightness and sunScale (stock skeleton has gradients, colorize,
  ambientScale, flare, night colours).
- cam08 white "snow" blobs = soil mounds + asphalt washed out by a forward sheen (sun ahead), NOT water (sector query
  on the release: no water triangles there).

## Plan
One flag `--daylight` (module look.py): sky block (TimeOfDay place/date/clock fields, stock-like ScatterSky, fog
haze, black night colours), ground roughness remap + factor 1.0, procedural AO where missing, macro wear detail map.
Build demo22 from `git archive HEAD` + my files (DEMO-20 has uncommitted facade edits). Byte identity: build without
flag at level o3e_rotterdam_demo19 and diff against out/demo19.
