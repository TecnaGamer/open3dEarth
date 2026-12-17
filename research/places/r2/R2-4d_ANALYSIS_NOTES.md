# R2-4d analysis

## Design before editing

DEDUCED — Keep D, its pins and its raw inputs immutable. D2 alone owns the amended reduction. Use the existing plan, inventory, ID and load checks and same-speed, same-rep classic join. Gate every stream on zero late frames and inclusive classic + 16.7 ms, keeping oracle diagnostic. Separate per-arm validity from pair measurements and from treatment decisions. Repeat is shared, grouping belongs to bake, warm equality belongs to upload. Check triangle parity for participants against classic. Calls are informational. Preserve timing decisions through visual failures. Reject incomplete or stale timing campaigns.

DEDUCED — Test the copied implementation first with boundary, wrong-rep, late, corrupted-control and isolated arm faults. Verify raw hashes, strip BOM when reading D, compare all unaffected report fields and pin the sibling. Generate complete JSON before replacing output to avoid partial writes. Single writer, no mutable cache across retries. Distinguish missing geometry from counter reset by summing verified blob groups, checking non-tile draws and tracing the pinned renderer through the actual camera sequence.

## Reduction and checks

LOCAL-MEASURED — Verified 108 raw hashes, 273 installed site pins, the old and sibling reducer pins and D SHA-256 580e71cb900851c5b1f1a9f76b297a32416b0548535fdc838767e708d02e23cd. Ran analyse_r24d2.mjs reduce on the original inventory. Parsed D after removing its UTF-8 BOM. Node strict deep equality passed after excluding visual, flyPass, newly added aboveClassic flags at 13.9 and 30, and downstream eligibility/disposition fields. This includes every timing number, the existing 82 flags, all run details and all first-view values. Final replay reproduced report-D2.json byte for byte (SHA-256 e43b9a65115a97286d8eb96076342d52719bc251fe73dd0579dfff92ec202c45).

LOCAL-MEASURED — Two new tests failed on the untouched copy at the inclusive limit and upload isolation. A third failed because binary64 gives 33.4 + 16.7 < 50.1. Comparing in tenths without rounding fixes that boundary and rejects 50.100001. All 19 test functions passed via isolated Python runpy invoking each test directly (pytest unavailable). Faults include short RGBA, bad core, changed alpha, triangle mismatch, late frames and excess dt at each speed. No browser or Windows rerun.

DEDUCED — Plan, identity and retry checks still reject invalid campaigns. Within pixels, pair status describes decoded pixels only. Independent validation errors remain visible and hold affected treatments. Exact repeat and classic triangle parity apply to each treatment and its control. Cross-layout differences and call counts are informational. Histogram keys are observed per-pixel maximum absolute RGBA deltas including zero when present, matching test_r24c_bake.py pixel_report.

LOCAL-MEASURED — All 27 streams passed D1. Bake at 13.9 rep 1 reached 66.7 against 50.0. Classic is the control. Bake has VISUAL OK and REVIEW BOUNDS (2.62 ms point, high 3.1). Upload has HOLD VISUAL solely for unculled triangles and timing FAIL despite 1.91 ms. The original formula check fails for all arms and upload also fails Pendry first frame (277 vs 214 ms). Repeat, grouping and warm pairs match exactly. All three classic-to-layout-2 pairs change 1,230 / 4,262 / 16,150 pixels with maxima 71 / 67 / 98.

## Accounting for 948

LOCAL-MEASURED — In r24d_pixel_{bake,upload}.json the only core differences are warmup and compileMs. Both have 33 layout-2 tiles, 221 chunks and objects, 2,251 draws and groups, 36 oversize, no fallback, demotion or GL error. All 33 ID plus 32-byte blob hashes match by ID. Pixel records lack per-warm and per-submission traces. In each arm's nine measured streams the balanced per-tile parts account for 221 warmed objects, 842 uploads and 80,507,314 bytes. Bake has 2,251 warm draws and upload 221. These are distinct profiled runs with fix 14 enabled.

LOCAL-MEASURED — Replayed the installed worker using r24d_uv.mjs initialization and layout 2 decode. SHA-256 of every regenerated blob matched upload. For every chunk the sum of its draw idxCount values equals ni. Across the 33 tiles the 2,251 groups sum to 2,567,485 triangles. No draw, chunk or tile has 948 or 949 triangles (the latter would lose 948 if narrowed to one). The pinned Three r147 SphereGeometry(4000,32,16) yields 960 triangles. Its PMREMGenerator.fromCubemap on six 16-square faces with a recording renderer issued one CubemapToCubeUV and twelve SphericalGaussianBlur renders, each one 36-vertex mesh. This checks nested geometry and sequence offline without GL.

DEDUCED — No tile accounts for the gap. In reader.js 615–631 and 684–696 warm hides the sky. Bake uses real materials. Upload substitutes a cheap ShaderMaterial and three indices, restoring material and range in finally. The pixel query lacks fix 14, so pixel.js 1276–1282 skips bootCompile. In view.js 23–42 and 52 the sky has renderOrder −1 and a custom shader, the environment is a 16-square cube texture and tiles use MeshStandardMaterial. Bake already generated the filtered environment during warm. Upload first needs it at the first standard tile material, after sky submission in checks[0].

DEDUCED — In vendor/three.min.js the opaque comparator orders by renderOrder before material within equal group order. Standard material environment lookup on a cache miss enters fromCubemap, _fromTexture, _applyPMREM and _halfBlur. Nested renderer.render calls reset info after shadows when autoReset is true. The last blur leaves one call and 12 triangles in place of one sky call and 960 triangles. Remaining tile calls accumulate normally. Indexed and array renderers update info from submitted counts after drawElements or drawArrays, independent of VAO creation. Thus both totals are 2,252 calls. Bake counts 2,567,485 + 960 = 2,568,445 and upload counts 2,567,485 + 12 = 2,567,497. This is a counter reset, with no inferred missing draw. The raw check has no direct nested trace. One confirming measurement would record info.reset and draw counts with render depth around the first unculled render. D2 retains the requested hold on the recorded inequality.

## Camera cross-check

LOCAL-MEASURED — pixel.js 1287–1342 owns checks. observed.js supplies fly profiling. The first check makes every level visible and disables frustum culling. The three captures then select only L2. For each raw camera, formed projection times inverse world and tested every L2 chunk sphere using the pinned Three Frustum. Applied reader.js chunkBuild box midpoint and sqrt(rad2x4)/2, frame step and lo, converted geo/fac origin and optional facade parent matrix. Adding the sky once reproduces both arms exactly.

| LOCAL-MEASURED view | Calls | Triangles including sky |
|---|---:|---:|
| Overview | 2,190 | 2,145,186 |
| East | 1,521 | 1,454,539 |
| Marking | 419 | 461,865 |

DEDUCED — All three views submit the full camera-centred, uncullable sky. The 12 blur triangles render offscreen and the cached environment needs no new conversion. There is no set of 948 missing world triangles to project. Submission does not imply visible fragments behind opaque surfaces. Pixel equality alone could not exclude omissions outside L2 or behind other geometry.
