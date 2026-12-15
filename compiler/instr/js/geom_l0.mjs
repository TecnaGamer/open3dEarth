// INSTR-4 HGRD expander (port of compiler/instr/geom_l0.py expand): the L0 16 m ground grid from its parametric record.
// hgrdMeshes(payload) -> GPU meshes [{material, lo, step, pos, nrm: null, uv: null, index, nv, nt, bytes}] (geom_decode.gpuMesh)
// hgrdDecode(payload) -> [{material, nv, nt, P (integer mm, level frame, from the tile origin), N: null, UV: null, T}]
import { GeomError, gpuMesh } from "./geom_decode.mjs";

function readU(b, pos, end) {
  let v = 0, mul = 1, c, n = 0;
  do { if (pos.i >= end) throw new GeomError("varint truncated"); c = b[pos.i++]; n++; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
  if (n > 1 && c === 0) throw new GeomError("non-canonical varint");
  if (n > 8 || v > 2 ** 53 - 1) throw new GeomError("varint too long");
  return v;
}
function streams(b, s, e) {
  const pos = { i: s }, n = readU(b, pos, e), meta = [];
  if (n > 64) throw new GeomError("too many streams");
  for (let k = 0; k < n; k++) meta.push([readU(b, pos, e), readU(b, pos, e), readU(b, pos, e)]);
  const out = [];
  let i = pos.i;
  for (const [t, c, ln] of meta) { if (i + ln > e) throw new GeomError("stream truncated"); out.push({ t, c, s: i, e: i + ln }); i += ln; }
  if (i !== e) throw new GeomError("trailing bytes");
  return out;
}
function uv(b, x, count) { const pos = { i: x.s }, o = new Float64Array(count); for (let k = 0; k < count; k++) o[k] = readU(b, pos, x.e); if (pos.i !== x.e) throw new GeomError("stream length"); return o; }
const unz = (z) => (z % 2 === 0 ? z / 2 : -(z + 1) / 2);

export function hgrdDecode(b) {
  const st = streams(b, 0, b.length);
  if (st.map((x) => x.t).join() !== "1,2,3,4,5") throw new GeomError("HGRD: unexpected streams");
  const [nx, ny, step, nn] = uv(b, st[0], 4), [x0, y0] = Array.from(uv(b, st[1], 2), unz);
  // heights: compiler/instr/grid.py (header [nx, ny, step, runs], mask runs, 2-D difference residuals)
  const g = streams(b, st[2].s, st[2].e);
  if (g.map((x) => x.t).join() !== "1,2,3") throw new GeomError("HGRD: height streams");
  const [gx, gy, gs, nr] = uv(b, g[0], 4);
  if (gx !== nx + 1 || gy !== ny + 1 || gs !== step) throw new GeomError("HGRD: height grid does not match the header");
  const runs = uv(b, g[1], nr), mask = new Uint8Array(gx * gy);
  let p = 0;
  for (let k = 0; k < nr; k++) { if (p + runs[k] > mask.length) throw new GeomError("HGRD: mask runs"); if (k % 2 === 0) mask.fill(1, p, p + runs[k]); p += runs[k]; }
  if (p !== mask.length) throw new GeomError("HGRD: mask runs do not cover the grid");
  const r = Array.from(uv(b, g[2], gx * gy), unz), h = new Float64Array(gx * gy);
  for (let j = 0; j < gy; j++) for (let i = 0; i < gx; i++)       // two cumulative sums (axis 0, then axis 1), as numpy
    h[j * gx + i] = r[j * gx + i] + (j ? h[(j - 1) * gx + i] : 0) + (i ? h[j * gx + i - 1] : 0) - (i && j ? h[(j - 1) * gx + i - 1] : 0);
  const cell = uv(b, st[3], nx * ny);
  const names = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(b.subarray(st[4].s, st[4].e)));
  if (!Array.isArray(names) || names.length !== nn || cell.some((c) => c > nn)) throw new GeomError("HGRD: material index outside the names");
  const out = [];
  names.forEach((name, k) => {
    const P = [], T = [];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      if (cell[j * nx + i] !== k + 1) continue;
      const a = j * gx + i, b2 = a + 1, c = a + gx + 1, d = a + gx;
      if (!(mask[a] && mask[b2] && mask[c] && mask[d])) continue;
      const q = P.length / 3;
      P.push(x0 + i * step, y0 + j * step, h[a], x0 + (i + 1) * step, y0 + j * step, h[b2],
        x0 + (i + 1) * step, y0 + (j + 1) * step, h[c], x0 + i * step, y0 + (j + 1) * step, h[d]);
      T.push(q, q + 1, q + 2, q, q + 2, q + 3);
    }
    if (T.length) out.push({ material: name, nv: P.length / 3, nt: T.length / 3, P: Float64Array.from(P), N: null, UV: null, T: Uint32Array.from(T) });
  });
  return out;
}

export function hgrdMeshes(b) {
  return hgrdDecode(b).map((m) => { const q = gpuMesh(m, 1000, 1); q.material = m.material; return q; });
}
