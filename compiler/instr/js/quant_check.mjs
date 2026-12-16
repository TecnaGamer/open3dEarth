// INSTR-3: the quantisation budget check over facade objects, with the reader's own code (node 22).
//   node quant_check.mjs <obj.o3i(.br)> ... [--json out.json] [--step-scale k] [--uv-half-force] [--no-weld] [--no-half]
// For every object: container check (o3i_read.mjs, root digest), expansion (reader_hook.facadeMeshes, tile origin =
// SW corner of its 128 m cell), quantisation (facade_quant.mjs) and its error against the unquantised arrays.
// Prints JSON: per object {file, x, y, buildings, triangles, bytes_f32, bytes, err, bbox_gl (absolute, glTF/three frame),
// ms_expand, ms_quant}, totals and "over_budget". Exit 1 when any mesh is over the budget (fail closed).
// --step-scale / --uv-half-force exist ONLY for the fail-first tests (a coarser quantum must be refused).
import { readFileSync, writeFileSync } from "node:fs";
import zlib from "node:zlib";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { readO3I } from "./o3i_read.mjs";
import { facadeMeshes } from "./reader_hook.mjs";
import { quantise, checkBudget, BUDGET } from "./facade_quant.mjs";

import {checkFrame,tileFrames} from "./frame_check.mjs";
import {decodeGeo2} from "./geo2_decode.mjs";
import {hgrdDecode} from "./geom_l0.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2), files = [], opt = {};
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === "--json" || a === "--step-scale" || a === "--tables") opt[a] = args[++i];
  else if (a.startsWith("--")) opt[a] = true;
  else files.push(a);
}
const tables = JSON.parse(readFileSync(opt["--tables"] || join(HERE, "facade_tables.json"), "utf8"));
const TILE = 128.0;
const out = [], tot = { objects: 0, buildings: 0, triangles: 0, vertices_in: 0, vertices: 0, bytes_f32: 0, bytes: 0,
  max_dP_mm: 0, max_normal_deg: 0, max_dUV: 0, uv_f32_meshes: 0, u32_index_meshes: 0, meshes: 0, zero_normals: 0, ms_expand: 0, ms_quant: 0 };
for (const f of files) {
  let b = readFileSync(f);
  if (f.endsWith(".br")) b = zlib.brotliDecompressSync(b);
  const o = await readO3I(new Uint8Array(b.buffer, b.byteOffset, b.byteLength), new Set(["FACD", "BSHL", "FMAT","GEO2","GMAT","HGRD"]));
  const by = {};
  let x = null, y = null;
  for (const e of o.chunks) if (e.known) { by[e.type] = e.payload; x = e.x; y = e.y; }
  const frames = [], level = o.chunks.find(e=>e.known)?.level;
  if (by.GEO2) {
    const g = decodeGeo2(by.GEO2);
    frames.push(checkFrame(0,level,g.meshes,{qUm:g.qUm,uvUnits:g.uvUnits}).report);
  }
  if (by.HGRD) {
    const grid = hgrdDecode(by.HGRD);
    if (grid.length) frames.push(checkFrame(1,level,grid).report);
  }
  if (!by.FACD && !by.BSHL && !by.FMAT && (by.GEO2 || by.HGRD)) {
    out.push({file:f.split("/").pop(),x,y,root:o.root,...tileFrames(frames)});
    tot.objects++;
    continue;
  }
  const origin = [x * TILE, y * TILE, 0];
  const t0 = performance.now();
  const r = facadeMeshes(by.FACD, by.BSHL, by.FMAT, tables, origin);
  const t1 = performance.now();
  const q = quantise(r.meshes, { half: !opt["--no-half"], weld: !opt["--no-weld"], stepScale: Number(opt["--step-scale"] || 1),
    uvHalfForce: !!opt["--uv-half-force"] });
  if (r.meshes.length) frames.push(checkFrame(2,level,r.meshes).report);
  const t2 = performance.now();
  // absolute bbox in the glTF/three frame (x east, y up, z -north): origin -> (E, U, -N)
  const og = [origin[0], origin[2], -origin[1]], lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const m of q.meshes) {
    const ext = [0, 0, 0], p = m.pos;
    for (let i = 0; i < p.length; i += 4) { if (p[i] > ext[0]) ext[0] = p[i]; if (p[i + 1] > ext[1]) ext[1] = p[i + 1]; if (p[i + 2] > ext[2]) ext[2] = p[i + 2]; }
    for (let a = 0; a < 3; a++) ext[a] *= m.step;
    for (let a = 0; a < 3; a++) { lo[a] = Math.min(lo[a], og[a] + m.lo[a]); hi[a] = Math.max(hi[a], og[a] + m.lo[a] + ext[a]); }
  }
  const t = q.totals;
  out.push({ ...tileFrames(frames), file: f.split("/").pop(), x, y, root: o.root, buildings: r.buildings, triangles: r.triangles, meshes: t.meshes,
    vertices_in: t.vertices_in, vertices: t.vertices, bytes_f32: t.bytes_f32, bytes: t.bytes,
    err: { dP_mm: t.max_dP_mm, normal_deg: t.max_normal_deg, dUV: t.max_dUV }, uv_f32_meshes: t.uv_f32_meshes,
    bbox_gl: [...lo, ...hi].map((v) => Math.round(v * 100) / 100), ms_expand: +(t1 - t0).toFixed(1), ms_quant: +(t2 - t1).toFixed(1) });
  tot.objects++; tot.buildings += r.buildings; tot.triangles += r.triangles;
  for (const k of ["vertices_in", "vertices", "bytes_f32", "bytes", "uv_f32_meshes", "u32_index_meshes", "meshes", "zero_normals", "vertices_uv_f32"]) tot[k] = (tot[k] || 0) + (t[k] || 0);
  tot.max_dP_mm = Math.max(tot.max_dP_mm, t.max_dP_mm); tot.max_normal_deg = Math.max(tot.max_normal_deg, t.max_normal_deg);
  tot.max_dUV = Math.max(tot.max_dUV, t.max_dUV); tot.ms_expand += t1 - t0; tot.ms_quant += t2 - t1;
}
const over = checkBudget(tot);
const rep = { budget: BUDGET, totals: tot, over_budget: over, objects: out, node: process.version };
const s = JSON.stringify(rep);
if (opt["--json"]) writeFileSync(opt["--json"], JSON.stringify(rep, null, 1) + "\n");
console.log(s);
process.exit(over.length ? 1 : 0);
