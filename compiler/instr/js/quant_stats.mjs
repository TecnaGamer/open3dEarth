// INSTR-3 analysis (node): where the GPU bytes of the expanded facades go, to choose the quantisation.
//   node quant_stats.mjs <obj.o3i.br> ...   -> JSON: uv component spans, vertices needing f32 uv at the budget,
//   vertices whose normal differs from its face normal (smooth shading), duplicate vertices without normals.
import { readFileSync } from "node:fs";
import zlib from "node:zlib";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { readO3I } from "./o3i_read.mjs";
import { facadeMeshes } from "./reader_hook.mjs";
import { toHalf, fromHalf, BUDGET } from "./facade_quant.mjs";
const HERE = dirname(fileURLToPath(import.meta.url));
const tables = JSON.parse(readFileSync(join(HERE, "facade_tables.json"), "utf8"));
const spanHist = {}, st = { v: 0, v_uv_half_ok: 0, v_uv_half_ok_1024: 0, v_smooth: 0, tris: 0, comps: 0, v_noN_unique: 0, v_unique: 0 };
for (const f of process.argv.slice(2)) {
  const b = zlib.brotliDecompressSync(readFileSync(f));
  const o = await readO3I(new Uint8Array(b.buffer, b.byteOffset, b.byteLength), new Set(["FACD", "BSHL", "FMAT"]));
  const by = {}; let x, y;
  for (const e of o.chunks) if (e.known) { by[e.type] = e.payload; x = e.x; y = e.y; }
  const r = facadeMeshes(by.FACD, by.BSHL, by.FMAT, tables, [x * 128, y * 128, 0]);
  for (const m of r.meshes) {
    const P = m.position, N = m.normal, U = m.uv, I = m.index, nv = P.length / 3;
    st.v += nv; st.tris += I.length / 3;
    // components
    const p = new Int32Array(nv).map((_, i) => i);
    const fnd = (a) => { while (p[a] !== a) { p[a] = p[p[a]]; a = p[a]; } return a; };
    for (let k = 0; k < I.length; k += 3) { const a = fnd(I[k]); p[fnd(I[k + 1])] = a; p[fnd(I[k + 2])] = fnd(a); }
    const cmin = new Map(), cmax = new Map();
    for (let i = 0; i < nv; i++) { const c = fnd(i); const a = cmin.get(c) || [Infinity, Infinity], z = cmax.get(c) || [-Infinity, -Infinity];
      a[0] = Math.min(a[0], U[2 * i]); a[1] = Math.min(a[1], U[2 * i + 1]); z[0] = Math.max(z[0], U[2 * i]); z[1] = Math.max(z[1], U[2 * i + 1]); cmin.set(c, a); cmax.set(c, z); }
    st.comps += cmin.size;
    for (const [c, a] of cmin) { const z = cmax.get(c); const s = Math.max(z[0] - Math.floor(a[0]), z[1] - Math.floor(a[1])); const k = s <= 1 ? "<=1" : s <= 2 ? "<=2" : s <= 4 ? "<=4" : s <= 8 ? "<=8" : s <= 16 ? "<=16" : ">16"; spanHist[k] = (spanHist[k] || 0) + 1; }
    for (let i = 0; i < nv; i++) { const a = cmin.get(fnd(i)); let e = 0; for (let j = 0; j < 2; j++) { const v = Math.fround(U[2 * i + j] - Math.floor(a[j])); e = Math.max(e, Math.abs(fromHalf(toHalf(v)) - v)); }
      if (e <= BUDGET.dUV) st.v_uv_half_ok++; if (e <= 1 / 1024) st.v_uv_half_ok_1024++; }
    // smooth normals: vertex normal vs face normal of each triangle using it
    const smooth = new Uint8Array(nv);
    for (let k = 0; k < I.length; k += 3) {
      const A = 3 * I[k], B = 3 * I[k + 1], C = 3 * I[k + 2];
      const ux = P[B] - P[A], uy = P[B + 1] - P[A + 1], uz = P[B + 2] - P[A + 2], vx = P[C] - P[A], vy = P[C + 1] - P[A + 1], vz = P[C + 2] - P[A + 2];
      let fx = uy * vz - uz * vy, fy = uz * vx - ux * vz, fz = ux * vy - uy * vx; const l = Math.hypot(fx, fy, fz); if (l < 1e-12) continue; fx /= l; fy /= l; fz /= l;
      for (const V of [I[k], I[k + 1], I[k + 2]]) { const d = fx * N[3 * V] + fy * N[3 * V + 1] + fz * N[3 * V + 2]; if (d < Math.cos(Math.PI / 180)) smooth[V] = 1; }
    }
    for (let i = 0; i < nv; i++) st.v_smooth += smooth[i];
    const s1 = new Set(), s2 = new Set();
    for (let i = 0; i < nv; i++) { const kp = P[3 * i] + "," + P[3 * i + 1] + "," + P[3 * i + 2] + "," + U[2 * i] + "," + U[2 * i + 1]; s1.add(kp); s2.add(kp + "," + N[3 * i] + "," + N[3 * i + 1] + "," + N[3 * i + 2]); }
    st.v_noN_unique += s1.size; st.v_unique += s2.size;
  }
}
console.log(JSON.stringify({ ...st, spanHist }));
