# R2-4-pre step 0.2 (gate): raw V11 / V8 warm units over 2 ms

TASK R2-4pre-win-A, measurement operator, 2026-12-16 about 9:55 AM EST. Source: the original raw JSON on the Windows PC
(results_r23i/r3ip1_street30_stream_v11.json sha256 9dd411b9...b4d017, ..._v8.json sha256 12f2c988...82b1e6), read
row by row (raw stays on the Windows PC; a scratch copy was read on Linux). Tables: step02_v11_v8_units_over2ms.txt
(every unit over 2 ms with its adjacent units, its outside-GL frame row and same-frame unit sum) and
step02_v11_v8_matched.txt (V11 and V8 units matched by tile, meshes and bytes; wrapped = bufMs+drawMs+texMs+mipMs).
Platform: the Windows PC, RTX 3060, ANGLE D3D11, headless Chrome for Testing 159 (R2-3i window).

LOCAL-MEASURED (the Windows PC, R2-3i window):
- V11 (core=1 fix=10,14): 38 units, all warm, 23 over 2 ms, max 7.1 ms; bootPrograms 10 = programs at end 10, so no
  program growth during the run. V8 (fix=14): 38 units, 23 over 2 ms, max 9.6 ms; programs 10 = 10.
- Frame 723, tile 2_0_-1, V11 unit 26: warm, 24 meshes, 0 chunks, nBuf 0, 0 bytes, bufMs 0.0, nVao 24, nAttrPtr 72,
  nDraw 24, drawMs 0.0, nTex 0, texMs 0.0, mipMs 0.0, nDel 0, createBuffer 0, bufferData 0, not multi, 7.1 ms.
  Previous unit (f722, same tile): 96 meshes, 8 chunks, 3,625,230 B, bufMs 0.7, 4.3 ms. Next unit (f726, 2_1_-1):
  96 meshes, 3,633,418 B, 4.5 ms. Outside-GL row of f723: 0.3 ms, 0 tex, 450 draws (unremarkable). It is the only
  unit in frame 723.
- The identical unit in V8 (f724, 2_0_-1, 24 meshes, 0 bytes) took 0.9 ms. The other zero-byte tail units took
  0.2-1.1 ms in V11 (7 units) and 0.9-1.6 ms in V8 (5 units), about 31-100 us per mesh (0.1 ms timer steps).
- The same pattern appears once in V8: f734, 2_1_-2, 96 meshes, 3,421,760 B, 7.4 ms (wrapped 1.4) vs 2.8 ms
  (wrapped 0.9) for the identical unit in V11 (f732).
- First L2 warm of the run (2_0_1, 94 meshes, 3,909,120 B) is high in both: 7.1 ms (V11 f31, wrapped 1.5) and 9.6 ms
  (V8 f33, wrapped 1.1). Regular 90-96-mesh upload units: V11 median 3.3 ms (2.3-7.1, n 13), V8 median 4.2 ms
  (2.7-9.6, n 11); unwrapped residual about 28-33 us per mesh (median).
- Wrapped GL calls explain 0.0-1.5 ms of every unit over 2 ms; nTex/texMs/mipMs are 0 in every warm unit; texture work
  runs outside units (outside rows up to 3.4 ms with 10-22 tex calls).

DEDUCED:
- The 7.1 ms is not a property of the unit's content: the same tile, mesh count and zero bytes cost 0.9 ms in V8 and
  the 2_1_-2 case shows the reverse (V8 high, V11 normal). It is a one-off, non-repeating residual of about 6 ms
  outside every wrapped GL call (createVertexArray and vertexAttribPointer are counted but not timed; bindBuffer,
  uniforms, useProgram and JS are not wrapped). performance.now() resolution in this page is 0.1 ms, so wrapped sums
  of many short calls are quantised.
- The repeatable cost is the first L2 warm unit of the run (7.1 / 9.6 ms) and about 30 us per mesh of unwrapped work
  in regular units.

**Cannot be named from the rows.** HYPOTHESIS candidates, none tested: GC pause, OS preemption or a driver/ANGLE stall
(e.g. deferred vertex-format conversion or a flush) inside unwrapped calls. The residual stays OPEN for a main-thread
trace (CPU profile with GC events) in a later window. The gate (rows read and recorded) is satisfied; no GPU result is
claimed here.
