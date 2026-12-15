# READER-1 final hand-off (2026-12-15): instant reader architecture over one instruction source

Design only. Full notes with labels: research/places/reader1/DESIGN_NOTES.md.
- Nothing built, run, benchmarked, committed, downloaded or installed.
- The Earth main HOLD was respected: reads, greps and web reading only, load 4-8 from other lanes.
- The BeamNG game folder was read only (Lua files and NOTE_FOR_MODDERS.md). Nothing was copied.

## Result
1. **Budget** (DEDUCED from LOCAL-MEASURED per-tile costs).
   - Driving at 30 m/s needs about 0.22 MB/s of L2, 0.31 MB/s of L1 (GEOM) and 0.13-0.83 cores of JS expansion. At
     82 m/s: 0.6 MB/s L2 and 0.35-2.25 cores.
   - Flight at 250 m/s needs about 3.1 MB/s of L1+L0 today, against about 0.38 MB/s with parametric L1 + an L0 skyline
     raster.
   - Frame rules:
     - browser: <= 2 ms main-thread streaming per frame;
     - BeamNG: 1 shape per frame, no terrain swap near the car, collision ready 6 s x v ahead.
   - Prefetch: one tile on every side + motion prediction. Load at SSE > 12, show at > 24, coarsen at < 16.
   - First pixels: <= 150 ms warm, <= 500 ms cold at 50 Mbit/s.
2. **Architecture**: one Rust reader core.
   - The core owns: container, decode, expansion, direct-to-GPU packing, collision extraction, LOD selection, scheduler
     and pools.
   - Hosts: WASM per worker in the browser (no SharedArrayBuffer, so no COOP/COEP, no wasm-bindgen); a native helper for
     BeamNG; later the generator itself via C ABI.
   - Each engine keeps upload, materials and draw.
   - GPU side: instanced facade elements first, vertex-pulled ribbons second. WebGPU compute and transform feedback are
     not recommended for expansion.
   - LOD-native files: L0 skyline raster, L1 prisms + heightfield, L2a structure / L2b near detail; 1 km block packs
     with per-chunk brotli by byte range.
3. **BeamNG**: in-game facts come from game files.
   - daeExport.lua bakes multi-LOD + Colmesh DAE to a `/temp` cache and places TSStatics.
   - ProceduralMesh `createMesh` cooks collision, 60 k-corner chunks. TerrainBlock setHeight/updateGrid exists.
   - `ffi` is present. Per the BeamNG forum, ffi.load cannot read zips and is "inherently not secure".
   - Ranking, most feasible first:
     - (A) Rust materializer into a disposable digest-keyed shape cache + pure-Lua TSStatic streamer, or (A-BNE) the core
       inside BeamNG.Earth's companion;
     - (A-pre) district pre-expansion;
     - (B) pure-Lua + ProceduralMesh;
     - (C) DLL via ffi.load, last.
   - Experiments E-1..E-8 are listed for the BNE session (section 3.5).
4. **One source**: second sources remain in:
   - the reader.js GLB path;
   - the build.py default;
   - the city stitch;
   - the editor (release + compiled GLB);
   - the BeamNG adapter (reads release products).
   - Collision is NOT in the instruction files: a new COLL class is proposed.
   - End state table in section 4.
5. **Libraries** (all cached offline): brotli-decompressor, ruzstd, sha2, crc32fast, half, bytemuck, libm, glam, rayon,
   wgpu (optional).
   - Download needed: wasm32-unknown-unknown std (about 20-40 MB, ESTIMATE).
   - Optional: binaryen; mingw-w64 for Windows helper builds.
6. **Plan**:
   - P0: JS scheduling + flythrough harness (3-4 days, no format change).
   - P1: Rust/WASM skeleton, gated on measured speed against JS.
   - P2: codec v2 in Rust.
   - P3: INSTR-5 with **L1 parametric first**, then the L0 raster.
   - P4: LOD packs + COLL.
   - P5: facade port + instancing.
   - P6: BeamNG.
   - P7: generator on the Rust core.
   - Acceptance numbers are in section 6.

## Owner questions
1. BeamNG host: (a) the core inside BNE's companion (default); (b) our own helper + Lua streamer; (c) pure-Lua drop-in.
2. Approve `rustup target add wasm32-unknown-unknown`: (a) target only (default); (b) + binaryen; (c) not now.
3. Browser cache of expanded tiles: (a) none, HTTP cache only (default); (b) OPFS/IndexedDB cache.

## Caveats
- No new measurement. The WASM speed-up and all in-game BeamNG costs are unknown until P1 and E-1..E-8.
- City density is assumed to be 0.3-0.6 of Fells.
- R2 header and range behaviour is HYPOTHESIS.
- COLL and the L0 raster need their own invariant notes before code.
