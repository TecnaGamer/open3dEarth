# R2-3d WebGL2 upload microbenchmark

A standalone page (`index.html` + `bench.js`) that times WebGL2 buffer, VAO, index and texture uploads on the JS main
thread. It also measures when the GPU process and the GPU have finished. It imports nothing from the repo and uses no
network beyond its own 127.0.0.1 page server. There is no npm and no puppeteer.

## Files
- `index.html`, `bench.js`: the benchmark. Query parameters are `rounds` (default 40), `warm` (discarded warm-up rounds,
  default 3), `seed` (shuffle seed), `tag` (result name) and `only` (a regex over cell names).
- `run_win.mjs`: the Windows driver (Node 22, built-in WebSocket and CDP). It serves this folder with COOP/COEP headers, so
  `crossOriginIsolated` is true and `performance.now()` resolves to 5 us. It starts ONE headless Chrome at BelowNormal
  priority and creates a throwaway WebGL context first: the very first context of a fresh headless Chrome was lost once
  in a probe. It rejects SwiftShader and other software renderers, checks for a BeamNG process every 20 s (a `STOP` file
  also stops it), takes the result by `POST /result`, kills only the Chrome pid it started, and deletes its profile.
- `analyse.mjs`: turns result JSON into the markdown tables (`results_microbench/tables.md`).
- `split_m1_units.mjs`: a side analysis of the R2-3 M1 profiler rows (warm-unit time split into timed GL calls and the rest).

## Run (on the Windows PC, from the project folder that holds `app\`)
```
app\node-v22.24.0-win-x64\node.exe microbench\run_win.mjs --chrome <abs>\app\chrome-win64\chrome.exe --out <abs>\results_mb --rounds 60 --warm 3 --seed 1 --tag run1
node analyse.mjs tables.md mb_run1.json mb_run2.json
```
The page also runs in any desktop Chrome if this folder is served with the same headers. Without COOP/COEP the timer is
coarsened to about 100 us.

## Method
- Every sample starts from an idle pipeline: `gl.finish()` plus a 1 px `readPixels` just before t0. Resource creation and
  data generation happen outside the timed region. Resources from the previous sample are deleted before the idle sync.
- Every round runs each cell once, in a seeded random order (interleaved). Warm-up rounds are discarded.
- Segments recorded per sample (ms): `up` (the upload calls), `vao` (createVertexArray + vertexAttribPointer; in texture
  cells this column holds generateMipmap), `draw` (first draw), `ret` = up+vao+draw (what the main thread pays), `fin`
  (t0 to the return of gl.finish), `rp` (t0 to the return of a 1 px readPixels after that), `rd` / `rdfin` (a second,
  warm draw of the same data: main-thread time, and time to a readPixels sync), `maxcall` (the longest single upload
  call), and `calls`, `tilemax` and `prep` where they apply.
- **`gl.finish()` does not block in this Chrome** (fin ~= ret in every cell). `rp` is therefore the "GPU process + GPU
  done" time. `rp - ret` is how long a synchronous GL query issued right after the work would block the main thread.
- Draws use shaders that collapse every vertex to a point near 0. Every vertex is fetched and shaded, with almost no raster
  work. Texture draws are a 512x512 fullscreen triangle that samples the texture.

## Cells
| group | cells | meaning |
|---|---|---|
| null | `null/sync` | readPixels round-trip floor from idle |
| (1) fresh | `buf/fresh/STATIC/<size>/{up,draw}` | createBuffer + bufferData(ARRAY_BUFFER) of 16K..3.6M, alone or followed by VAO setup and one drawArrays over the whole buffer |
| (2) pooled | `buf/pool/DYNAMIC/<size>/{up,draw}` | bufferSubData into a 64 MiB pool allocated once (DYNAMIC_DRAW), at a 256-aligned ring offset |
| (3) hints | `buf/fresh/{DYNAMIC,STREAM}/<size>/draw`, `buf/pool/STATIC/{256K,1M,3.6M}/draw` | usage hint for fresh buffers, and a STATIC_DRAW pool |
| (4) VAO | `vao/{shared,pergeo}/{1,10,30,100}` | create N VAOs (3 attributes, q16 format, 1000 vertices each) and draw each once. The buffers are uploaded and drawn beforehand, so only VAO creation and first draw through the new VAO are timed. `shared` = one vertex and one index buffer at offsets; `pergeo` = 4 buffers per geometry |
| (5) index | `idx/{u16,u32}/{256K,1M,3.6M}/draw` | ELEMENT_ARRAY bufferData of the same bytes plus the first drawElements over all of them |
| (6) tile | `tile/<variant>/<fmt>` | simulated L2 tile: 98 meshes, 3.28 MB in q16, 156,434 vertices, 1.5 indices per vertex (Uint16), lognormal mesh sizes (seed 7). Variants: `sep` (one buffer per attribute and index, 430 calls), `chunk` (20 chunks x vertex blob + index blob, 40 calls), `giant` (1 vertex + 1 index bufferData; WebGL forbids one buffer for both targets), `pool2` / `pool40` / `pool256` (bufferSubData into DYNAMIC pools: 2 calls, 40 calls, or <=256 KiB pieces). Each variant creates 98 VAOs and issues 98 drawElements |
| (6) formats | `tile/chunk/{q16,q20,pf20,f32,h3}` | q16 = today's reader format (pos u16x4, nrm i8x4 normalised, uv half2; 16 B/v). q20 = float uv. pf20 = float3 position. f32 = all float (32 B/v). h3 = float3 pos + half3 normal (6 B, not 4-aligned) + half2 uv |
| (6b) bursts | `tile/<v>/q16/burst{4,8}`, `tex/<k>/burst4` | N tiles or textures issued back to back with no sync, to test back-pressure |
| (7) textures | `tex/{rgba,rgba_mip,store_mip,bmp_mip,bmp_store_mip,dxt1,dxt5}` | 1024x1024: texImage2D RGBA8 from a Uint8Array, with or without generateMipmap; texStorage2D(11) + texSubImage2D + generateMipmap; the same two from an ImageBitmap (createImageBitmap(jpegBlob, flipY); `bmp_store_mip` is the reader's path); S3TC DXT1 / DXT5 full mip chain via texStorage2D + compressedTexSubImage2D |

## Modelling assumptions (state them when quoting numbers)
- The 430 buffers per tile are 98 meshes x (pos, nrm, uv, idx) plus 38 meshes with an extra float uv2. This matches the
  R2-3 JS arm (about 404-430 bufferData per L2 tile). The mesh sizes are synthetic.
- The data is synthetic (patterns), and draws produce almost no fragments. Real tiles also carry material, program and
  uniform work in three.js, which this page does not model.
- The measurements are headless Chrome for Testing 159 on ANGLE D3D11, from one machine.
