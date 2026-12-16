// INSTR-4: build-time identity check of the geometry objects (research/places/instr4/DESIGN_NOTES.md section 5).
//   node geom_check.mjs <manifest.json>
// manifest: [{file (.o3i.br or .o3i), truth (corner arrays written by compiler/web/geoms.py), lvl, x, y, gpu_budget_mm,
//             meshes: [{mat, nt, nrm, uv}]}]
// Decodes every object with the reader's own code (o3i_read + geom_decode + geom_l0 + gpuMesh) and compares, per mesh in
// order, every triangle corner with the generator's: positions <= 0.5 mm (+1e-6), int8 normals equal, uv equal to 1e-4
// units (<= 0.5e-4 + 1e-9), same material order and triangle count; GPU positions within gpu_budget_mm of the generator's.
// Prints a JSON report; exit 1 when anything fails.
import { readFileSync } from "node:fs";
import zlib from "node:zlib";
import { readO3I } from "./o3i_read.mjs";
import { decodeGeom, decodeNames, gpuMesh } from "./geom_decode.mjs";
import { hgrdDecode } from "./geom_l0.mjs";
import { decodeGeo2 } from "./geo2_decode.mjs";          // INSTR-5: GEOM v2 (GEO2) objects

import {checkFrame,tileFrames} from "./frame_check.mjs";

const man = JSON.parse(readFileSync(process.argv[2], "utf8"));
const KNOWN = new Set(["GEOM", "GEO2", "GMAT", "HGRD"]);
const rep = { pass: true, problems: [], objects: [], totals: { objects: 0, meshes: 0, triangles: 0, max_dP_mm: 0, normals_differing: 0,
  max_dUV: 0, max_gpu_dP_mm: 0, gpu_bytes: 0, ms_decode: 0 } };
const bad = (s) => { rep.pass = false; if (rep.problems.length < 50) rep.problems.push(s); };

for (const o of man) {
  let buf = readFileSync(o.file);
  if (o.file.endsWith(".br")) buf = zlib.brotliDecompressSync(buf);
  const u8 = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
  const t0 = performance.now();
  const f = await readO3I(u8, KNOWN, null);
  const by = {};
  for (const e of f.chunks) {
    if (!e.known) { bad(`${o.file}: unknown chunk ${e.type}`); continue; }
    if (e.level !== o.lvl || e.x !== o.x || e.y !== o.y) bad(`${o.file}: chunk ${e.type} keyed to another tile`);
    if (by[e.type]) bad(`${o.file}: two ${e.type} chunks`);
    by[e.type] = e;
  }
  const dec = [];                         // [{material, m (decoder mesh), qUm, uvUnits}]
  if (by.GEOM && by.GEO2) bad(`${o.file}: GEOM and GEO2 in one object`);
  if (by.GEOM || by.GEO2) {
    const names = decodeNames(by.GMAT.payload), g = by.GEO2 ? decodeGeo2(by.GEO2.payload) : decodeGeom(by.GEOM.payload);
    if (names.length !== g.meshes.length) bad(`${o.file}: GMAT/GEOM counts`);
    g.meshes.forEach((m, k) => dec.push({ cls: 0, material: names[k], m, qUm: g.qUm, uvUnits: g.uvUnits }));
  }
  if (by.HGRD) for (const m of hgrdDecode(by.HGRD.payload)) dec.push({ cls: 1, material: m.material, m, qUm: 1000, uvUnits: 1 });
  const frames = [];
  if (by.GEO2 || by.HGRD) {
    for (const cls of by.GEO2 ? [0,1] : [1]) {
      const rows = dec.filter(d=>d.cls===cls);
      if (!rows.length) continue;
      frames.push(checkFrame(cls,o.lvl,rows.map(d=>d.m),{qUm:rows[0].qUm,uvUnits:rows[0].uvUnits}).report);
    }
  }
  rep.totals.ms_decode += performance.now() - t0;
  const truth = readFileSync(o.truth);
  const T64 = new Float64Array(truth.buffer.slice(truth.byteOffset, truth.byteOffset + truth.byteLength));
  let off = 0, gpu = 0;
  if (dec.length !== o.meshes.length) bad(`${o.file}: ${dec.length} meshes decoded, ${o.meshes.length} in the level`);
  o.meshes.forEach((w, k) => {
    const d = dec[k];
    const nc = 3 * w.nt, P = T64.subarray(off, off + 3 * nc);
    off += 3 * nc;
    const N = w.nrm ? T64.subarray(off, off + 3 * nc) : null;
    if (w.nrm) off += 3 * nc;
    const UV = w.uv ? T64.subarray(off, off + 2 * nc) : null;
    if (w.uv) off += 2 * nc;
    if (!d) return;
    if (d.material !== w.mat) { bad(`${o.file}: mesh ${k} is ${d.material}, the level has ${w.mat}`); return; }
    const m = d.m;
    if (m.nt !== w.nt) { bad(`${o.file} ${w.mat}: ${m.nt} triangles, the level has ${w.nt}`); return; }
    if (!!m.N !== w.nrm || !!m.UV !== w.uv) { bad(`${o.file} ${w.mat}: attributes differ`); return; }
    const s = d.qUm / 1e6, g = gpuMesh(m, d.qUm, d.uvUnits);
    gpu += g.bytes;
    let dP = 0, nd = 0, dU = 0, gP = 0;
    for (let c = 0; c < nc; c++) {
      const v = m.T[c];
      for (let a = 0; a < 3; a++) dP = Math.max(dP, Math.abs(m.P[3 * v + a] * s - P[3 * c + a]));
      // GPU value in the three frame: (east, up, -north)
      const tq = [P[3 * c], P[3 * c + 2], -P[3 * c + 1]];
      for (let a = 0; a < 3; a++) gP = Math.max(gP, Math.abs(Math.fround(g.pos[4 * v + a] * g.step + g.lo[a]) - tq[a]));
      if (N && (m.N[3 * v] !== N[3 * c] || m.N[3 * v + 1] !== N[3 * c + 1] || m.N[3 * v + 2] !== N[3 * c + 2])) nd++;
      if (UV) for (let a = 0; a < 2; a++) dU = Math.max(dU, Math.abs(m.UV[2 * v + a] / d.uvUnits - UV[2 * c + a]));
    }
    const t = rep.totals;
    t.meshes++; t.triangles += m.nt; t.max_dP_mm = Math.max(t.max_dP_mm, dP * 1000); t.normals_differing += nd;
    t.max_dUV = Math.max(t.max_dUV, dU); t.max_gpu_dP_mm = Math.max(t.max_gpu_dP_mm, gP * 1000);
    if (dP > 0.0005 + 1e-6) bad(`${o.file} ${w.mat}: position error ${(dP * 1000).toFixed(3)} mm > 0.5 mm`);
    if (nd) bad(`${o.file} ${w.mat}: ${nd} corner normals differ from the baked int8 normals`);
    if (dU > 0.5e-4 + 1e-9) bad(`${o.file} ${w.mat}: uv error ${dU.toExponential(3)} > 5e-5`);
    if (gP * 1000 > o.gpu_budget_mm) bad(`${o.file} ${w.mat}: GPU position error ${(gP * 1000).toFixed(3)} mm > ${o.gpu_budget_mm.toFixed(3)} mm`);
  });
  if (off !== T64.length) bad(`${o.file}: truth not consumed`);
  rep.totals.objects++; rep.totals.gpu_bytes += gpu;
  rep.objects.push({ ...tileFrames(frames), lvl: o.lvl, x: o.x, y: o.y, gpu_bytes: gpu });
}
console.log(JSON.stringify(rep));
process.exit(rep.pass ? 0 : 1);
