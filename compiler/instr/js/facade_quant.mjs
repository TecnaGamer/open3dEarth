// INSTR-3: quantisation of expanded facade meshes for the GPU (research/places/instr3/DESIGN_NOTES.md section 4).
// Input: reader_hook.facadeMeshes output (Float32 position/normal/uv in the three.js frame relative to the tile origin,
// Uint32 index). Output per mesh (same material order):
//   pos  Uint16 x4 (w = 0)  value = round((p - lo) / step), one UNIFORM step per mesh = max extent / 65535 (the baked
//        tiles' own scheme, gltf.write_tile); mesh.position = origin + lo, mesh.scale = step (uniform: normals stay right)
//   nrm  Int8 x4 normalised (round(n * 127)), as the baked tiles
//   uv   Float16 (HALF_FLOAT) after shifting each connected component by the integer part of its minimum u and v
//        (invisible with repeat wrapping); Float32 for a mesh whose half-float error would exceed the budget, or when
//        half floats are not allowed (WebGL1)
//   index Uint16 when the mesh has <= 65535 vertices, else Uint32
// Vertices are first welded on exact Float32 equality of (position, normal, uv): lossless, the expander emits
// unshared quads. Indices and triangle count are kept (no triangle is dropped, none is added).
// quantise() also measures its own error against the input (max |dP| mm, max normal angle deg, max |dUV| in repeats)
// and the budget check is checkBudget(); the build refuses a site over budget (quant_check.mjs).
export const BUDGET = { dP_mm: 2.0, normal_deg: 1.0, dUV: 1 / 2048 };
export const QMAX = 65535;

const f32 = new Float32Array(1), u32 = new Uint32Array(f32.buffer);
export function toHalf(x) {                      // round to nearest even, IEEE binary16 (finite inputs)
  f32[0] = x;
  const b = u32[0], s = (b >>> 16) & 0x8000, e = (b >>> 23) & 0xff, m = b & 0x7fffff;
  if (e === 0xff) return s | 0x7c00 | (m ? 0x200 : 0);
  let ee = e - 127 + 15;
  if (ee >= 0x1f) return s | 0x7c00;
  if (ee <= 0) {
    if (ee < -10) return s;
    const mm = (m | 0x800000) >>> 0, sh = 14 - ee;
    let h = mm >>> sh;
    const rem = mm & ((1 << sh) - 1), half = 1 << (sh - 1);
    if (rem > half || (rem === half && (h & 1))) h++;
    return s | h;
  }
  let h = (ee << 10) | (m >>> 13);
  const rem = m & 0x1fff;
  if (rem > 0x1000 || (rem === 0x1000 && (h & 1))) h++;
  return s | h;
}
let HALF = null;                                 // decoded value of every binary16 pattern (built once, 512 KB)
export function fromHalf(h) {
  if (HALF === null) { HALF = new Float64Array(65536); for (let i = 0; i < 65536; i++) HALF[i] = fromHalfSlow(i); }
  return HALF[h];
}
function fromHalfSlow(h) {
  const s = h & 0x8000 ? -1 : 1, e = (h >>> 10) & 0x1f, m = h & 0x3ff;
  if (e === 0) return s * m * 2 ** -24;
  if (e === 31) return m ? NaN : s * Infinity;
  return s * (1 + m / 1024) * 2 ** (e - 15);
}

function weld(P, N, UV, I) {                    // exact (bit-equal) duplicates -> one vertex; open addressing on 8 words
  const nv = P.length / 3;
  const pb = new Uint32Array(P.buffer, P.byteOffset, P.length), nb = new Uint32Array(N.buffer, N.byteOffset, N.length),
    ub = new Uint32Array(UV.buffer, UV.byteOffset, UV.length);
  let cap = 1; while (cap < 2 * nv) cap <<= 1;
  const slot = new Int32Array(cap).fill(-1), remap = new Uint32Array(nv), keep = new Uint32Array(nv);
  const w = (i, k) => (k < 3 ? pb[3 * i + k] : k < 6 ? nb[3 * i + k - 3] : ub[2 * i + k - 6]);
  let m = 0;
  for (let i = 0; i < nv; i++) {
    let h = 0x811c9dc5;
    for (let k = 0; k < 8; k++) h = Math.imul(h ^ w(i, k), 0x01000193);
    let s = (h >>> 0) & (cap - 1);
    for (;;) {
      const j = slot[s];
      if (j < 0) { slot[s] = m; keep[m] = i; remap[i] = m; m++; break; }
      const q = keep[j];
      let eq = true;
      for (let k = 0; k < 8; k++) if (w(q, k) !== w(i, k)) { eq = false; break; }
      if (eq) { remap[i] = j; break; }
      s = (s + 1) & (cap - 1);
    }
  }
  const P2 = new Float32Array(3 * m), N2 = new Float32Array(3 * m), U2 = new Float32Array(2 * m), I2 = new Uint32Array(I.length);
  for (let j = 0; j < m; j++) { const i = keep[j]; P2.set(P.subarray(3 * i, 3 * i + 3), 3 * j); N2.set(N.subarray(3 * i, 3 * i + 3), 3 * j); U2.set(UV.subarray(2 * i, 2 * i + 2), 2 * j); }
  for (let k = 0; k < I.length; k++) I2[k] = remap[I[k]];
  return { P: P2, N: N2, UV: U2, I: I2 };
}

function components(nv, I) {                    // union-find over triangle edges -> component id per vertex
  const p = new Int32Array(nv);
  for (let i = 0; i < nv; i++) p[i] = i;
  const f = (x) => { while (p[x] !== x) { p[x] = p[p[x]]; x = p[x]; } return x; };
  for (let k = 0; k < I.length; k += 3) {
    const a = f(I[k]), b = f(I[k + 1]), c = f(I[k + 2]);
    if (a !== b) p[b] = a;
    const a2 = f(a), c2 = f(c);
    if (a2 !== c2) p[c2] = a2;
  }
  for (let i = 0; i < nv; i++) p[i] = f(i);
  return p;
}

function part(P, N, SH, E, I, tris, half, stepScale, frame) {
  // one sub-mesh: the triangles `tris` (indices into I / 3), compacted vertices, quantised attributes
  const nvAll = P.length / 3, map = new Int32Array(nvAll).fill(-1), vsAll = new Uint32Array(nvAll);
  const idx = new Uint32Array(3 * tris.length);
  let k = 0, nv = 0;
  for (const t of tris) for (let j = 0; j < 3; j++) { const v = I[3 * t + j]; if (map[v] < 0) { map[v] = nv; vsAll[nv++] = v; } idx[k++] = map[v]; }
  const vs = vsAll.subarray(0, nv);
  const lo = frame?.lo ?? [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  if (!frame) for (const v of vs) for (let a = 0; a < 3; a++) { const x = P[3 * v + a]; if (x < lo[a]) lo[a] = x; if (x > hi[a]) hi[a] = x; }
  const step = (frame?.step ?? Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 1e-3) / QMAX) * stepScale;
  const source = frame ? new Float32Array(3 * nv) : null;
  const pos = new Uint16Array(4 * nv), nrm = new Int8Array(4 * nv), uv = half ? new Uint16Array(2 * nv) : new Float32Array(2 * nv);
  let dP = 0, cmin = 1, zeroN = 0, dU = 0;
  for (let i = 0; i < nv; i++) {
    const v = vs[i];
    for (let a = 0; a < 3; a++) {
      if (source) source[3*i+a] = P[3*v+a];
      const q = Math.min(QMAX, Math.max(0, Math.round((P[3 * v + a] - lo[a]) / step)));
      pos[4 * i + a] = q;
      dP = Math.max(dP, Math.abs(Math.fround(q * step + lo[a]) - P[3 * v + a]));
    }
    const x = N[3 * v], y = N[3 * v + 1], z = N[3 * v + 2], l = Math.hypot(x, y, z);
    if (!(l > 1e-9)) { nrm[4 * i + 1] = 127; zeroN++; }      // no direction (degenerate face): up, as gltf.write_tile
    else {
      const a = Math.max(-127, Math.min(127, Math.round(x / l * 127))), b = Math.max(-127, Math.min(127, Math.round(y / l * 127))),
        c = Math.max(-127, Math.min(127, Math.round(z / l * 127)));
      nrm[4 * i] = a; nrm[4 * i + 1] = b; nrm[4 * i + 2] = c;
      cmin = Math.min(cmin, (x * a + y * b + z * c) / (l * (Math.hypot(a, b, c) || 1)));
    }
    for (let j = 0; j < 2; j++) {
      const s = SH[2 * v + j];
      uv[2 * i + j] = half ? toHalf(s) : s;
      dU = Math.max(dU, E[2 * v + j]);
    }
  }
  const index = nv <= QMAX ? Uint16Array.from(idx) : idx;
  return { source, lo, step, pos, nrm, uv, uvHalf: half, index, nv, nt: tris.length, dP, nDeg: Math.acos(Math.min(1, cmin)) * 180 / Math.PI, zeroN, dU,
    bytes: pos.byteLength + nrm.byteLength + uv.byteLength + index.byteLength };
}

// opts: {half: allow Float16 uv (WebGL2), weld: true, stepScale: 1 (tests only: >1 makes the position quantum coarser),
//        uvHalfForce: false (tests only: Float16 even over the budget), budget: BUDGET}
// A mesh is split in at most two draw meshes of the same material: the connected components whose half-float uvs stay
// within the budget (Float16) and the rest (Float32). Both keep every triangle.
export function quantise(meshes, opts = {}) {
  const half = opts.half !== false, doWeld = opts.weld !== false, stepScale = opts.stepScale || 1, budget = opts.budget || BUDGET;
  const out = [];
  const tot = { meshes: 0, vertices_in: 0, vertices: 0, triangles: 0, bytes_f32: 0, bytes: 0, uv_f32_meshes: 0, u32_index_meshes: 0,
    max_dP_mm: 0, max_normal_deg: 0, max_dUV: 0, zero_normals: 0, vertices_uv_f32: 0 };
  for (const m of meshes) {
    tot.vertices_in += m.position.length / 3;
    tot.bytes_f32 += m.position.byteLength + m.normal.byteLength + m.uv.byteLength + m.index.byteLength;
    const { P, N, UV, I } = doWeld ? weld(m.position, m.normal, m.uv, m.index) : { P: m.position, N: m.normal, UV: m.uv, I: m.index };
    const nv = P.length / 3, nt = I.length / 3;
    // uv: integer shift per connected component (invisible with repeat wrapping); class per component
    const comp = components(nv, I), mu = new Float64Array(2 * nv).fill(Infinity);   // component id = a vertex index
    for (let i = 0; i < nv; i++) {
      const c = comp[i];
      if (UV[2 * i] < mu[2 * c]) mu[2 * c] = UV[2 * i];
      if (UV[2 * i + 1] < mu[2 * c + 1]) mu[2 * c + 1] = UV[2 * i + 1];
    }
    // per value: EF = error of the shifted float32 value, EH = EF + the half-float rounding (both against the input uv)
    const SH = new Float32Array(2 * nv), EF = new Float64Array(2 * nv), EH = new Float64Array(2 * nv), bad = new Uint8Array(nv);
    for (let i = 0; i < nv; i++) {
      for (let j = 0; j < 2; j++) {
        const f = Math.floor(mu[2 * comp[i] + j]), k = 2 * i + j;
        SH[k] = UV[k] - f;
        EF[k] = Math.abs(Math.fround(SH[k] + f) - UV[k]);
        EH[k] = Math.abs(fromHalf(toHalf(SH[k])) + f - UV[k]);
        if (half && !opts.uvHalfForce && EH[k] > budget.dUV) bad[comp[i]] = 1;
      }
    }
    const tH = [], tF = [];
    for (let t = 0; t < nt; t++) ((!half || bad[comp[I[3 * t]]]) ? tF : tH).push(t);
    for (const [tris, h] of [[tH, true], [tF, false]]) {
      if (!tris.length) continue;
      const q = part(P, N, SH, h ? EH : EF, I, tris, h, stepScale, opts.frame);
      const dUV = q.dU;
      out.push({ ...(opts.frame && {source:q.source}), material: m.material, lo: q.lo, step: q.step, pos: q.pos, nrm: q.nrm, uv: q.uv, uvHalf: h, index: q.index,
        nv: q.nv, nt: q.nt, bytes: q.bytes, err: { ...(opts.frame && {dP_m:q.dP}), dP_mm: q.dP * 1000, normal_deg: q.nDeg, dUV } });
      tot.meshes++; tot.vertices += q.nv; tot.triangles += q.nt; tot.bytes += q.bytes; tot.zero_normals += q.zeroN;
      if (!h) { tot.uv_f32_meshes++; tot.vertices_uv_f32 += q.nv; }
      if (!(q.index instanceof Uint16Array)) tot.u32_index_meshes++;
      tot.max_dP_mm = Math.max(tot.max_dP_mm, q.dP * 1000); tot.max_normal_deg = Math.max(tot.max_normal_deg, q.nDeg);
      tot.max_dUV = Math.max(tot.max_dUV, dUV);
    }
  }
  return { meshes: out, totals: tot };
}

export function checkBudget(totals, budget = BUDGET) {
  const over = [];
  if (!(totals.max_dP_mm <= budget.dP_mm)) over.push(`position error ${totals.max_dP_mm.toFixed(3)} mm > ${budget.dP_mm} mm`);
  if (!(totals.max_normal_deg <= budget.normal_deg)) over.push(`normal error ${totals.max_normal_deg.toFixed(3)} deg > ${budget.normal_deg} deg`);
  if (!(totals.max_dUV <= budget.dUV)) over.push(`uv error ${totals.max_dUV.toExponential(3)} > ${budget.dUV.toExponential(3)} repeats`);
  return over;
}
