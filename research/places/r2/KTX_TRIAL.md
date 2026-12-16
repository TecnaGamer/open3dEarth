# RESEARCH REPORT: KTX2 / Basis Universal GPU-compressed textures, offline trial on the Fells Point reader textures

- Task: R2-KTX   Workstream: R2 reader (texture path)   Author model: Claude Opus 5.5 (MEASUREMENT role)   Date: 2026-12-16
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Inputs: `<data>/instr5/site`, fellspoint build `ee48fd8e8a4d0761` (33 objects). Tool: KTX-Software v4.4.2 prebuilt Linux
  binaries (`ktx create / extract / transcode`, `ktx2check` only). No network, no GPU, no browser. One core (`taskset -c 15`,
  `nice -n 19`, `--threads 1`) on a machine shared with another session (load 8-22 during the runs), so the times are not
  benchmark-grade.
- Files: scripts and tables in `research/places/r2/ktx/` (`ktx_trial.py`, `summarize.py`, `contact.py`, `census.json`,
  `results.csv`, `results_extra.csv`, `summary.json`, `tables.md`, 4 contact sheets). Scratch (KTX2 files, decoded PNGs)
  in `<data>/r2/ktx_trial/`.

## 1. Executive summary
- Recommendation: **NOT-YET**. Reject ETC1S for colour and normal maps. UASTC is the only mode that meets the quality
  bar. It goes into a reader slice only when the owner accepts the contact sheets and the extra download, and after one
  browser measurement on the Windows PC (thresholds in sections 8 and 9).
- LOCAL-MEASURED quality, sample of 45 of the 199 textures, compared with the decoded WebP the reader uploads today:
  - ETC1S q192: median PSNR 37.1 dB, p10 30.8, min 25.7 (soil). 16 of 28 colour maps are below 38 dB.
  - UASTC q2 through the desktop BC7 path: median 49.4 dB, min 37.2. 0 of 28 colour maps are below 38 dB.
  - Normal maps, mean angle error: ETC1S 3.8 deg (max 5.4), UASTC 1.25 deg (max 2.3).
- Download bytes, LOCAL-MEASURED on the sample (ESTIMATE for the whole set): KTX2 is larger than today's lossy WebP.
  - ETC1S q192: 1.26x WebP, about 9.4 MB for the whole set.
  - UASTC with zstd 3: 6.5x, about 48 MB.
  - UASTC with RDO and zstd 18: 5.1x, about 38 MB.
  - Today's WebP set is 7.39 MB.
- GPU memory and upload bytes for all 199 referenced textures, full mip chains (DEDUCED from pixel counts):
  - RGBA8 today: 282 MB.
  - BC7 or ASTC 4x4: 71 MB (-75 %).
  - BC1 / ETC1: 35 MB (-87.5 %).
- Main-thread upload cost for a 1024x1024 texture, LOCAL-MEASURED by the R2-3d microbench on the Windows PC (not this
  task):
  - Today's ImageBitmap path: 1.17 ms main thread, GPU done at 9.3 ms.
  - A pre-compressed 1 B/px upload (DXT5, the same size as BC7): 0.16 ms main thread, GPU done at 2.8 ms.
- The texture set is a fixed library: 199 ambientCG CC0 material textures and tinted variants, with no street photos.
  DEDUCED: this means the extra download is a one-time cost that does not grow with map area.

## 2. Requirements and problem IDs
- Owner directive (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, line 78): "GPU-compressed textures
  (KTX2/Basis): trial on Fells; adopt only if visually identical enough". The owner approved the KTX-Software download
  on 2026-12-16.
- Reader goals (memory notes: reader speed goal, instant LOD streaming). The texture path costs main-thread time and
  GPU memory. In R2-3 this is texQ/texStep, budgeted with the SMS ms per frame.
- Invariants this report holds to:
  - I1. A texture must look the same to the owner as today (the "visually identical enough" gate is the owner's call;
    the metrics only screen).
  - I2. Colour maps are sampled as sRGB and data maps (normal, roughness, AO) as linear, exactly as `view.js` does
    today: `tex(url, true)` only for `map`.
  - I3. Orientation and UVs do not change. Today the reader uses `createImageBitmap(..., imageOrientation:'flipY')` with
    `texture.flipY = false`.
  - I4. Fallback: any client without a usable compressed format renders exactly as today.
  - I5. Builds stay deterministic (content-addressed `materials/<md5>.<ext>` URLs).

## 3. Existing research and implementations
- Census, LOCAL-MEASURED (`census.json`):
  - The 33 objects (`o/*.o3i.br`) name 202 of the 208 library materials. I found them by scanning the decompressed
    objects for name strings: JSON name arrays, plus the facade FMAT palette, where names are concatenated and split
    by longest library prefix. DEDUCED: this is an upper bound on what is drawn, because the FMAT palette lists
    candidate materials per tile.
  - Those materials reference **199 textures**: 150 colour maps, 20 normal, 20 roughness and 9 AO maps.
    **7,392,728 bytes** of WebP, **52.96 Mpx** at level 0. The `materials/` directory holds 206 files, 7,517,512 bytes.
  - Sizes: 152 at 512², 24 at 256², 10 at 1024², and strips at 256x32, 1024x128 and 512x64. All are powers of two
    with sides divisible by 4, so they are BCn and ETC safe.
  - All 206 WebP files are lossy ('VP8 ' chunk). So today's reference already carries WebP loss, and Basis adds a
    second lossy generation.
- Texture provenance: `credits.json` lists ambientCG assets (CC0-1.0). The 126 `wall_brick_*` colour maps are tinted
  variants that share 3 normal and 3 roughness maps. A per-channel affine fit between variants of the same pattern
  gives median R² 0.91 (min 0.66, 37 pairs), LOCAL-MEASURED. So the tints are close to affine but not exact.
  Mapillary data is used only for facade facts, not as textures. No crop shows a real street or a home, so the
  private-area rule is not touched.
- How the reader loads textures (`compiler/web/static/reader.js` `tex()`, `view.js` `V.material`):
  - fetch, then blob, then `createImageBitmap(flipY)` off the main thread.
  - `texQ`, then `texStep`/`texOne`: `renderer.initTexture`, which uploads RGBA8 and generates mips on the GPU.
  - `RepeatWrapping`, anisotropy up to 8, sRGB encoding only for `map`.
  - Normal maps use DirectX green (`normalScale(1,-1)`).
  - Textures are cached by URL and shared across tiles. The shader warm-up uses a 1x1 placeholder.
- three.js r147 (`<data>/cache/three-0.147.0`, `build/three.min.js`), LOCAL-MEASURED by string search:
  - The build contains `CompressedTexture`, `compressedTexImage2D`/`compressedTexSubImage2D` and `texStorage2D`.
  - It contains the extension names `EXT_texture_compression_bptc` (with `COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT`),
    `WEBGL_compressed_texture_s3tc`, `..._s3tc_srgb`, `..._etc`, `..._etc1`, `..._astc` and `..._pvrtc`.
  - **`KTX2Loader.js` and the Basis transcoder (`basis_transcoder.js` + `.wasm`) are NOT in the cache and NOT vendored**
    (only `three.min.js`, `GLTFLoader.js` and `OrbitControls.js` are there). Using them means a new download with
    provenance. Their exact r147 file names and sizes need a source check.
- Platform support for compressed formats in WebGL:
  - LOCAL-MEASURED, one data point: the R2-3d microbench on the Windows PC (RTX 3060, Chrome 159, ANGLE D3D11)
    reported `s3tc=true` and uploaded DXT1/DXT5 mip chains.
  - BPTC (BC7), ETC2 and ASTC were not queried on any machine.
  - The usual pattern is BC/BPTC on desktop GPUs and ETC2/ASTC on mobile and Apple GPUs. I have this from memory, not
    from a repo source: **needs a source check** (Khronos WebGL extension registry, three.js KTX2Loader format
    priority table).
- Existing project notes:
  - `research/external/EXT-05.md` cites Basis Universal (Apache-2.0). It gives PUBLISHED ranges of ETC1S ~0.3-1.25
    bpp and UASTC ~4-6 bpp after RDO+LZ, and proposes a "KTX2 material-library benchmark".
  - `research/places/reader1/DESIGN_NOTES.md` notes `basis-universal` 0.3.1 in the cargo cache (licence not read,
    not evaluated).
  - `research/places/r2/results_microbench/tables.md` section 7 has the upload costs quoted in section 1.
- Tool licence and third-party status:
  - KTX-Software 4.4.2, prebuilt Linux tarball in `<data>/tools/ktx-4.4.2/dl/` (sha1 c6b08c81...).
  - Its bundled `share/doc/KTX-Software/html/license.html` (read locally) says: files unique to the repository are
    "generally Apache 2.0", many other open-source licences are listed under LICENSES/ (REUSE-compliant), and **special
    case: `lib/etcdec.cxx` is not open source (Ericsson licence)**.
  - It is a build-time tool, run on our own inputs only. It is not vendored in the repo.
  - THIRD_PARTY.md pattern: tools that are invoked but not included are listed with their licence (as for 3dfier,
    PDAL and SUMO). If KTX encoding enters the compiler, a line like "KTX-Software (Apache-2.0 with other component
    licences; etcdec.cxx Ericsson licence) invoked, not included" would be needed. Any vendored browser transcoder
    would need its own notice. I have not edited THIRD_PARTY.md (shared doc). Licence readings are not legal advice.

## 4. Candidate approaches
- A. **ETC1S (BasisLZ)** at q128, q192 and q255, plus q255 with clevel 5. Smallest files, transcodes to BC7, BC1, ETC1
  and others.
- B. **UASTC** q2 with zstd 3. Highest quality, transcodes almost losslessly to BC7 and ASTC. Large files.
- C. **UASTC + RDO** with zstd 18 (lambda 1) and with zstd 22 (lambda 3). Trades UASTC quality for smaller files.
- D. **Keep WebP/RGBA8** (today). Plus, independently: cut texture count, for example by shader-tinting the 126 brick
  variants down to a few base maps. That is a HYPOTHESIS: the tints are only approximately affine (R² 0.91), and it
  needs a tint table and a shader patch.
- E. Hybrid per role. UASTC for colour and normal maps; ETC1S, or plain R8/RG8, for roughness and AO and for
  near-uniform maps (concrete, render, water). The data supports this per texture, but it adds a format per role.
- Not tried: a client-side BCn encoder in WASM fed from the WebP download (SPECULATION: CPU cost unknown); ASTC
  direct encoding (`--format ASTC_*`).

## 5. Comparative evaluation
LOCAL-MEASURED. 45-texture sample:
- every non-brick colour map (20);
- 8 of the 126 brick maps (every 16th);
- 8 normal, 5 roughness and 4 AO maps;
- all sizes are represented.

Encodes used `--generate-mipmap --mipmap-wrap wrap`, with `R8G8B8_SRGB` for colour maps and `R8G8B8_UNORM` with an
assigned linear transfer for data maps. Metrics are on level 0, 8-bit RGB, against the decoded WebP:
- PSNR.
- SSIM: 11x11 Gaussian, wrap-around, mean of R, G and B.
- Blockiness: luma gradient on 4-px seams divided by gradient off the seams, encoded over reference. Flat references
  are excluded.
- Normal maps also get the angle error.

"BC7 / BC1" means: transcoded with `ktx extract --transcode bc7|bc1 --raw`, then decoded by Pillow's BCn decoder. That
is the desktop GPU path. Full tables are in `ktx/tables.md`.

| variant | PSNR median / p10 / min dB | SSIM median / min | BC7 path PSNR median / min | KTX2 bytes vs WebP (sample sum) | encode CPU s, 45 tex |
|---|---|---|---|---|---|
| ETC1S q128 | 35.7 / 29.3 / 24.4 | 0.938 / 0.743 | - | 0.96x | 18 |
| ETC1S q192 | 37.1 / 30.8 / 25.7 | 0.953 / 0.820 | 37.0 / 25.8 (BC1: 36.9 / 25.7) | 1.26x | 21 |
| ETC1S q255 | 37.7 / 31.5 / 26.6 | 0.961 / 0.853 | - | 1.46x | 26 |
| ETC1S q255 clevel 5 | 37.8 / 31.8 / 27.2 | 0.962 / 0.875 | - | 1.47x | 213 |
| UASTC q2, zstd 3 | 51.1 / 41.3 / 37.3 | 0.998 / 0.966 | 49.4 / 37.2 | 6.46x | 41 |
| UASTC q2 RDO(1), zstd 18 | 45.4 / 38.6 / 37.2 | 0.992 / 0.965 | - | 5.09x | 171 |
| UASTC q2 RDO(3), zstd 22 | 40.4 / 34.9 / 32.5 | 0.975 / 0.934 | - | 4.57x | 136 |

Per role, median PSNR in dB (min in brackets):

| role | n | ETC1S q192 | UASTC z3 | UASTC RDO(1) z18 | normal mean angle error, median (max) |
|---|---|---|---|---|---|
| colour (`map`) | 28 | 36.8 (25.7) | 50.9 (41.2) | 45.3 (39.0) | |
| normal | 8 | 32.3 (28.6) | 41.1 (37.3) | 39.6 (37.2) | ETC1S 3.78 (5.42) deg / UASTC 1.25 (2.33) deg |
| roughness | 5 | 42.8 (37.1) | 56.0 (51.0) | 49.1 (45.0) | |
| AO | 4 | 42.2 (31.4) | 54.5 (43.9) | 49.4 (38.3) | |

Other measurements, LOCAL-MEASURED:
- Detail matters, not size class. ETC1S is weakest on high-frequency photo textures:
  - soil 25.8 dB (BC7 path), bark 30.8, asphalt 33.1, road brick 33.1, sett 33.6, paving 33.5.
  - It reaches at least 40 dB only on 14 of 45 textures, all smooth or near-uniform (concrete 46.4, render 42.7,
    water 40.9, roughness maps).
  - UASTC on the same textures: soil 40.6, bark 42.1, asphalt 47.8.
- Bytes for the 1024² colour maps (WebP / ETC1S q192 / UASTC z3):
  - soil 405 / 239 / 1348 KB; asphalt 257 / 209 / 1068 KB.
  - For smooth maps ETC1S is larger than the WebP: concrete 37 / 124 / 724 KB, boards 12 / 55 / 272 KB. WebP
    compresses smooth content much better than block formats plus LZ.
- Transcode loss:
  - UASTC to BC7 costs a median 1.05 dB against UASTC decoded straight to RGBA8. It is still at least 37.2 dB on
    every texture.
  - ETC1S to BC7 costs 0.11 dB; ETC1S to BC1 is about the same as BC7 (36.9 vs 37.0 dB median). So ETC1S quality is
    limited by ETC1S itself, not by the target format.
- Mip level 2 against the same mip filter on uncompressed data: ETC1S q192 38.1 dB, UASTC 51.2 dB (median). Mips do
  not hide the ETC1S loss.
- Blockiness (seam/off-seam gradient ratio, encoded over reference, median / max): ETC1S q128 1.40 / 2.50, q192 1.25 / 2.27; UASTC z3 1.01 / 1.08, RDO(1) 1.05 / 1.44, RDO(3) 1.11 / 1.65. Above 1 means 4x4 block
  edges are amplified.
- Encode time: median 1.3 s (ETC1S q192) and 2.6 s (UASTC z3) per 1024² texture on one throttled core. RDO is 4x
  slower than plain UASTC.
  - ESTIMATE for the whole 199-texture library: about 2-4 min (ETC1S or UASTC) and about 13 min (UASTC RDO) on one
    core. This is a one-time cost per library change.
- Native CLI transcode to BC7: 0.03-0.08 s per texture including process start. That is not a browser number; WASM
  transcode time in a worker needs measuring.
- Determinism: two encodes with `--threads 1` gave identical sha256 for ETC1S q192 and for UASTC RDO z18 (1 texture
  each).
- Validation of the pipeline itself:
  - Uncompressed KTX2 round trip is bit-exact on 45/45 textures.
  - Deliberately invalid fixture (decode compared against a vertically flipped reference): PSNR falls by at least
    3 dB on 43/45. The 2 that do not are near-uniform (boards, water), as expected. So orientation errors are caught.
  - `ktx2check` accepts every KTX2 file written (0 failures).

GPU memory and upload bytes for the whole referenced set (DEDUCED from dimensions; full mip chains; BCn counts whole
4x4 blocks):

| | bytes | vs today |
|---|---|---|
| RGBA8 + mips (today: three uploads the ImageBitmap as RGBA8 and generates mips) | 282,460,100 | 1.00 |
| BC7 or ASTC 4x4 + mips (UASTC target on desktop / mobile; ETC1S to BC7) | 70,621,168 | 0.25 |
| BC1 / ETC1 + mips (ETC1S target without BPTC) | 35,310,584 | 0.125 |
| download: WebP today | 7,392,728 | |
| download: ETC1S q192 (ESTIMATE, sample ratio per role) | ~9.4 MB | 1.27x WebP |
| download: UASTC z3 (ESTIMATE) | ~48.2 MB | 6.5x |
| download: UASTC RDO(1) z18 (ESTIMATE) | ~37.8 MB | 5.1x |
| download: UASTC RDO(3) z22 (ESTIMATE) | ~34.0 MB | 4.6x |

Visual check, the owner's decision. Contact sheets in `research/places/r2/ktx/`. Each row is a 96x96 texel crop at the
window with the largest ETC1S error, shown at 2x nearest-neighbour. Columns: original | ETC1S q192 to BC7 | UASTC q2
to BC7 | ETC1S error x8 | UASTC error x8.
- `sheet_worst6.png`: the 6 worst by ETC1S PSNR (soil, roof slate normal, sett AO, soil normal, bark, sandstone normal).
- `sheet_ground.png`: asphalt, paving, road brick, sett, sidewalk, soil.
- `sheet_smooth.png`: concrete, two renders, curb strip, boards, water (banding check).
- `sheet_data_maps.png`: 3 normal, 2 roughness, 1 AO.
- Sizes 0.19-0.71 MB each, 2.06 MB in total.

My reading of the sheets (not the owner's verdict):
- UASTC error images are near black on every row.
- ETC1S errors are structured: whole-texture noise on soil and asphalt, ringing on brick and stone edges and on
  normal-map mortar lines, and blocky chroma patches on the boards and water rows.
- I see no smooth-gradient banding in either mode in these crops. The smooth maps have little gradient to band.

## 6. Failure modes and limitations
- The reference is the decoded lossy WebP, not the ambientCG master. Errors against the master would be higher for
  every variant. Encoding Basis from the masters would be the right production input; the compiler holds them, but I
  did not check where.
- PSNR/SSIM screen; they do not decide. "Visually identical enough" is the owner's judgement from the sheets, and the
  sheets are crops at 2x, not in-scene views under lighting, mips and anisotropy. Normal and roughness errors show up
  only when lit.
- Sample: 45 of 199 textures, and only 8 of 126 brick colour maps. The whole-set download numbers are ESTIMATE
  (per-role ratio). The census material list is an upper bound (FMAT candidate palette).
- Times come from a shared, throttled core (load 8-22); treat them as order of magnitude.
- No browser, no GPU:
  - BPTC availability on the target PCs is unmeasured.
  - WASM transcode time and worker memory are unmeasured.
  - The real `compressedTexImage2D` cost of BC7 is assumed equal to the measured DXT5 (both 1 B/px).
- ETC1S to ETC1 has no sRGB variant. On ETC-only clients sRGB decode would need ETC2 or shader-side handling (needs a
  source check of the KTX2Loader behaviour).
- Orientation: compressed textures cannot be flipped at upload (UNPACK_FLIP_Y does not apply to compressed formats;
  needs a source check). The reader today flips via `imageOrientation:'flipY'`. KTX2 files would have to be encoded
  already flipped, for example with `--convert-texcoord-origin bottom-left` (HYPOTHESIS, untested in a browser), or the
  UVs changed. A mistake here is caught by the flipped-reference test above, but only offline.
- `--normal-mode` (X in RGB, Y in alpha) was not tried: it needs a shader change in three r147.
- The Ericsson-licensed `etcdec.cxx` is inside the tool binary. That does not matter for running it locally, but it
  matters if the tool or library were ever redistributed (not legal advice).

## 7. Cross-system dependencies
- Compiler: the material library writer (`materials/<md5>.webp` plus `materials.json` `maps`) would also emit
  `materials/<md5>.ktx2` and a per-map alternative URL. The schema change touches the web export and `credits.json`
  (unchanged licences: same CC0 assets).
- Reader (R2, JS today):
  - `tex()` / `texQ` / `texOne`: the R1 streaming budget unit is "one texture", so per-texture cost accounting
    changes.
  - The memory budget (`out.facade/tiles/geo`, LRU) would count compressed bytes.
  - R2-4x / A3 (texture arrays, `R2-4_DESIGN.md`) would need one compressed format per array. KTX2 and texture arrays
    should be designed together if A3 ever proceeds.
- Vendoring: three r147 `examples/js/loaders/KTX2Loader.js` plus the Basis transcoder JS and WASM. That is a new
  download (owner approval, provenance JSON like `cache/three-0.147.0/PROVENANCE.json`, THIRD_PARTY.md line). The
  transcoder needs a Worker, and the reader already uses a tile worker. Cross-origin isolation is unaffected
  (DEDUCED).
- BeamNG adapter (engine-agnostic product): BeamNG uses DDS (BCn), as far as I know (needs a source check). Basis to
  BC7 could serve both readers from one KTX2 master (HYPOTHESIS).

## 8. Recommended experiments and acceptance criteria
Set before the runs: the dispatch's examples (median PSNR at least 38 dB, no visible banding on ground textures,
normal maps stay UASTC or RGBA8). I added the others after seeing the first texture's numbers and before the summary.
None was loosened afterwards.
- Q1, colour maps on the BC7 path: median PSNR at least 38 dB, p10 at least 35 dB, min at least 32 dB, min SSIM at
  least 0.95.
  - ETC1S q192: FAIL (36.6 / 30.8 / 25.8; 14 maps with SSIM under 0.95).
  - UASTC: PASS (49.2 / 42.1 / 40.6; SSIM at least 0.986).
- Q2, normal maps: mean angle error at most 2 deg on every map.
  - ETC1S: FAIL (median 3.8).
  - UASTC: FAIL on 1 of 8 maps (soil: 2.33 deg decoded to RGBA8, 2.36 deg on the BC7 path; median 1.25). Normals
    therefore stay UASTC only if the owner accepts them lit in-scene. Otherwise they stay RGBA8.
- Q3, data maps (roughness and AO): PSNR at least 38 dB.
  - ETC1S: FAIL on 2 of 9 (sett roughness 37.0, sett AO 30.6, BC7 path).
  - UASTC: PASS (min 42.8).
- Q4: no visible banding or blocking in the ground and smooth sheets (owner).
- Q5, size: the whole-set download is at most 2x WebP (my proposal; the owner may set another budget).
  - ETC1S: PASS (1.27x).
  - UASTC: FAIL (5-6.5x).
- Q6 (next, needs a browser on the Windows PC), for the slice to stay:
  - KTX2 path main thread per 1024² texture at most 0.5 ms, against 1.17 ms today.
  - Worker transcode at most 30 ms per 1024² texture.
  - 0 late frames added on the Street82 route.
  - GPU memory per `renderer.info` and the R2 counters falls by at least 60 % for the texture share.
  - BPTC availability recorded per test machine.
- Q7: in-scene A/B screenshots (same camera, today vs KTX2) of 3 views, shown to the owner.

## 9. Recommendations supported by evidence
- **NOT-YET for adoption; REJECT ETC1S for colour and normal maps** at the tested settings (q128-q255; q255 with clevel 5 reaches only
  37.8 dB median, with 16 of 28 colour maps below 38 dB, at 10x the encode time). Evidence: Q1 and Q2 fail, and errors are visible in the x8 diffs.
- **UASTC is the only candidate.** It passes Q1 and Q3, and Q2 for most maps. It costs 5-6.5x the WebP download
  (about 38-48 MB once, instead of 7.4 MB; the library does not grow with area) and buys about 211 MB less GPU memory
  and about 1 ms less main-thread time per 1024² upload (measured for DXT5).
- Decision for the owner, after the sheets:
  - (a) accept the UASTC download (RDO lambda 1, zstd 18; lambda 3 saves only 10 % more bytes and puts 9 of 28
    colour maps below 38 dB, with normal maps at 2.4-2.6 deg), then run Q6/Q7 in a reader slice; or
  - (b) keep WebP and attack GPU memory another way, for example the brick-variant tinting (hypothesis D, about
    126 maps of 1.4 MB each to a few) or lower resolution for distant LODs.
- If (a), the R2 slice (ESTIMATE about 150-250 JS lines in the reader, 60-120 Python lines in the compiler, plus 3
  vendored files and tests):
  1. Compiler: emit `materials/<md5>.ktx2` (UASTC, mips, sRGB/linear by role, pre-flipped), with `ktx2check` in the
     build and both URLs in `materials.json`.
  2. Reader: at start, `KTX2Loader.detectSupport(renderer)` and the transcoder in its own worker. `tex()` uses KTX2
     when the lib entry has it and a BC7/ASTC/ETC2 target exists, otherwise today's WebP path.
  3. Upload stays in `texQ`/`texOne` (`renderer.initTexture` on a `CompressedTexture`, three's `compressedTexImage2D`
     path; no `generateMipmap`).
  4. Budget unit by bytes.
  5. Tests: decode-orientation fixture, fallback forced via a query flag, one Windows run for Q6.
- Risks:
  - Orientation and sRGB mistakes, which are silent visually wrong output. Mitigated by fixtures.
  - The transcoder's WASM size and start-up time, not yet known.
  - BPTC missing on some clients. UASTC then goes to ASTC/ETC2, or to an uncompressed RGBA8 decode, which loses the
    memory gain but stays correct.
  - Doubled asset storage, because both formats are kept for the fallback.

## 10. Unresolved questions
- Does the owner see any difference in the sheets? Does the owner accept a ~38-48 MB one-time texture download?
- BPTC, ETC2 and ASTC availability on the owner's machines and target browsers (query in the next browser run).
- Exact three r147 KTX2Loader behaviour: format priority, sRGB on ETC1, flipY. Transcoder file sizes. Needs a source
  check when the download is approved.
- Basis quality when encoding from the ambientCG masters instead of the WebP (expected better; not measured).
- Would shader tinting of brick variants pass the same Q1 bar? It needs a fit per variant (R² 0.91 says not exactly).

## 11. Primary-source references
- KTX-Software 4.4.2 licence page, read locally from the downloaded tarball:
  `<data>/tools/ktx-4.4.2/x/KTX-Software-4.4.2-Linux-x86_64/share/doc/KTX-Software/html/license.html` (accessed
  2026-12-16). Tool help text: `ktx create|extract|transcode --help`, v4.4.2.
- three.js r147 build: `<data>/cache/three-0.147.0/build/three.min.js`, sha256 f34446bf..., MIT. Provenance in
  `PROVENANCE.json`.
- Project sources:
  - `research/places/r2/results_microbench/tables.md` (R2-3d, section 7 and the meta line `s3tc`).
  - `research/external/EXT-05.md` (Basis Universal, Apache-2.0, PUBLISHED bitrate ranges as cited there; I have not
    re-verified them).
  - `requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md`.
  - `<data>/instr5/site/credits.json` (ambientCG CC0 assets).
- Not consulted (no network): the Khronos KTX2 and WebGL extension registries, the three.js KTX2Loader source, and
  the Basis Universal README. Every platform-support statement above that cites none of these is marked "needs a
  source check".
