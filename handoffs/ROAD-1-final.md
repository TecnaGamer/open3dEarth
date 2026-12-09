# ROAD-1 final: road and ground look (kerb, gutter, paving direction, lane arrows), 2026-12-08

## Flag and build command
Flag (opt-in): `run.py build ... --road-look [STYLE]`.
- STYLE `auto` (the default when no value is given) picks the style from the release's lane-table country.
- Or name one of `concrete_kerb`, `concrete_curb_gutter`, `granite_curb`.
- An unknown name refuses the build.

Exact build (demo33 flag set + `--road-look`; D = the data root; release dir name = the release digest):
```
cd <repo>; OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 flock -w 900 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 \
 prlimit --as=8000000000 $D/envs/py/bin/python -I -B compiler/adapters/beamng/run.py build \
 --release $D/out/reg4/rot/releases/da5521efed7f205b3ba5b58923efa64b93d6ce9bab78e12fb4266069e2b69b55 \
 --out $D/out/road1 --materials $D/raw/materials --ortho $D/raw/ortho_rotterdam --ortho-roofs-only --trees \
 --street $D/derived/demo9_street_2026-12-07/street_details.json --facades temperate_brick \
 --facade-observations $D/derived/demo29_facade_obs_2026-12-08/facade_observations.json \
 --facade-observations-open-only --furniture $D/derived/demo13_street_2026-12-07/furniture.json \
 --building-shapes $D/derived/demo14b_shapes_2026-12-07/building_shapes.json \
 --building-shapes-sha256 4744a5d9c323e162244c95ca8c3039b90411cebd1521f426c4d8e7a9e1f01118 \
 --daylight --road-look --level o3e_rotterdam_road1
```
- The demo33 flag set was reconstructed from its build_report.json. Spec sha256 values match, and the ortho report
  says ground [] (that is, --ortho-roofs-only).
- The build used the facade.py in the working tree at the time. The facade agent was editing it concurrently.
- Result: exit 0, about 25 min under load.

## What was judged worst (evidence in docs/ROAD_LOOK.md section 1, LOCAL-MEASURED)
- No kerb anywhere. The release is flush at road and footway edges: median 2 mm across 2545 m near the route, and
  0.4 m2 of kerb face in total.
- Paving UVs run on world axes.
- Plain asphalt edges.
- The adapter dropped all 39 released arrow symbols.
- Missing markings along the route are the release's decision ("unknown-convention" / EHK "none"), not changed.
- Asphalt albedo is plausible (0.17 against paving 0.33) and is left alone.

## Done
- `compiler/adapters/beamng/road.py` (new) is the one owner. It does:
  - boundary edges of the released `road` surface;
  - neighbour classification (`NEIGHBOUR_RULES`);
  - kerb band, kerb face (only where the release has a 3-30 cm step) and gutter band;
  - a style table chosen by country;
  - paving UV rotation per feature;
  - ear-clipped arrow symbols;
  - procedural textures from the CC0 kerb_stone (Concrete046), asphalt and concrete sets, with fallbacks.
  Nothing was downloaded.
- Hooks:
  - `build.py`: `road_look=None`; every new path is guarded. `changes_geometry` includes the flag, so the lane check
    is on.
  - `run.py`: `--road-look`.
  - `release.py`: `marking_symbols()`.
- Docs:
  - `docs/ROAD_LOOK.md`: the design note and results.
  - `DESIGN.md` section 21: a pointer, appended only.
- `compiler/tests/test_road1.py`: 12 tests, all pass. They fail without the change: import of beamng.road,
  build(road_look=...). Existing test_demo2/9/13/22/23 still pass.

## Evidence (LOCAL-MEASURED)
- Byte identity without the flag: a fixture release was built with a HEAD copy of the adapter (build.py, run.py and
  release.py from `git show HEAD`, no road.py) and with the new adapter. Plain, --daylight and --daylight --trees:
  `diff -rq` empty, zip included. The test also builds with road.py patched to raise.
- Real build `out/road1`:
  - 9429 m kerb, 9429 m gutter, 8.9 m face, 279 paving features turned, 39 arrows.
  - Route floor lines are identical to demo33 (0 gaps, 0 steps).
  - Obstruction passes (0 hits) in the build's own package check. For the separate `run.py check --obstruction`, see
    the last line of this file.
- Top-down renders of the package DAEs (cam01, cam07) and the textures as PNG were inspected. They are in the session
  scratchpad, not the repo.

## Residuals / open
- Not seen in game. Things to check:
  - does the flush band read as a kerb at 1.2 m eye height;
  - z-fighting at 0.8 / 1.2 cm lifts;
  - a faint line where the gutter meets the road's macro brightness field (plus or minus 10 %);
  - seams between adjoining paving features turned differently.
- HYPOTHESIS: the visual road surface equals the collision floor, so the 8-12 mm lifts suffice. The bands are draped
  on the collision.
- Real kerb steps need the compiler to model kerb heights in collision (a compiler task, not the adapter).
- Wheel-track wear is not done. It needs a second UV set or a detail map, both unverified in game.
- Fells Point: `auto` gives `concrete_curb_gutter` for US. `--road-look granite_curb` gives the granite look the user
  describes. A gutter band is skipped automatically on a patterned (Belgian-block) carriageway.
- Styles, widths and albedos are ESTIMATES. Grime, tint and speckle are INVENTED.
- `run.py check --package out/road1/package --route out/road1/route.json --obstruction`: exit 0, references OK, route pass (0 gaps, 0 steps), overall pass (LOCAL-MEASURED).
