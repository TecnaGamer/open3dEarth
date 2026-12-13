# How to test the edit UI (owner), local only

All paths: `D=$HOME/open3dearth-data`, run from `$HOME/Documents/open3dearth`, `PY=$D/envs/py/bin/python -B`.
1. Toy region (synthetic, already built once at `$D/ui1toy`; to rebuild: `$PY -c "from compiler.ops import toy; toy.make_toy('$D/ui1toy')"` then
   `$PY -m compiler compile-region --region $D/ui1toy/toy/o3e_toy.region.json --out $D/ui1toy/out --data-root $D/ui1toy`).
2. Start it: `$PY -m compiler ops serve --region $D/ui1toy/toy/o3e_toy.region.json --layer $D/ui1toy/my.ops.jsonl --out $D/ui1toy/out --data-root $D/ui1toy --denylist $D/private/denylist.json --three-dir $D/cache/three-0.147.0 --author YOURHANDLE`
3. Open the printed `http://127.0.0.1:PORT/?t=TOKEN` in a browser on this machine (only this machine can reach it; Ctrl-C stops it).
4. Click a building (plan) or switch to "3D preview" and click it; set height/levels/roof colour, pick an intent, "Add building.set op".
   "Draw review box" drags a rectangle; "Add tree" places a tree; the Op log lists every op with "remove"; "Check" runs `ops check --region`;
   "Diff vs session start" shows what this session changed. Errors appear verbatim in the red box. The footprint button is disabled (deferred).
5. Same file from the CLI: `$PY -m compiler ops check $D/ui1toy/my.ops.jsonl --region $D/ui1toy/toy/o3e_toy.region.json --data-root $D/ui1toy`.
6. Public-window Fells release (the owner area is excluded, so the full Fells region is REFUSED by design). VERIFIED 2026-12-13 (compile 20 s, 424 buildings, 276 trees, 191 m x 750 m window):
   `$PY research/places/ui1/make_window.py compiler/real/regions/fellspoint_place3_ground13r.json $D/private/denylist.json $D/ui1fells/fellspoint_ui1_window.region.json fellspoint_place3`
   (prints only the window size; keeps the region name and the top-left corner because the DEM adapter needs the raster origin there; drops shore_obs and shore_surface, which are measured for the whole region),
   then compile (heavy, under the lock): `sh $D/ui1fells/build.sh` (log `$D/ui1fells/build.log`), then
   `$PY -m compiler ops serve --region $D/ui1fells/fellspoint_ui1_window.region.json --layer $D/ui1fells/my.ops.jsonl --out $D/ui1fells/out --data-root $D --denylist $D/private/denylist.json --three-dir $D/cache/three-0.147.0 --author YOURHANDLE --author-class owner`
7. Tests: `$PY -m unittest compiler.tests.test_ui1` (about 15 s) and `$PY -m unittest compiler.tests.test_ops` (about 100 s).
