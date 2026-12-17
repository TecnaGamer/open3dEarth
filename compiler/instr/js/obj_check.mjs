// INSTR-5: build-time check of the merged tile objects (research/places/instr5/DESIGN_NOTES.md section 2).
//   node obj_check.mjs <manifest.json>
// manifest: {tables: path of facade_tables.json | null, tables_sha256, objects: [{file (merged .o3i.br), root,
//            fac: {file (the checked INSTR-3 object, .o3i.br), origin} | null, geo: {file (the checked geometry object)} | null}]}
// The merged object, decoded by the reader's own tile worker code (decodeTileObject), must give byte-identical meshes to
// the separate objects that the facade and geometry identity checks already accepted (decoded by the same expanders).
// Prints a JSON report; exit 1 on any difference.
import { readFileSync } from "node:fs";
import zlib from "node:zlib";
import { readO3I } from "./o3i_read.mjs";
import { facadeMeshes } from "./reader_hook.mjs";
import { decodeGeo2 } from "./geo2_decode.mjs";
import { decodeNames, gpuMesh } from "./geom_decode.mjs";
import { hgrdMeshes } from "./geom_l0.mjs";
import { loadTables, decodeTileObject } from "./oracle_tile.mjs";

const man = JSON.parse(readFileSync(process.argv[2], "utf8"));
const rep = { pass: true, problems: [], totals: { objects: 0, fac_meshes: 0, geo_meshes: 0, ms_merged: 0 } };
const bad = (s) => { rep.pass = false; if (rep.problems.length < 50) rep.problems.push(s); };
const rd = (f) => { let b = readFileSync(f); if (f.endsWith(".br")) b = zlib.brotliDecompressSync(b); return new Uint8Array(b.buffer, b.byteOffset, b.byteLength); };
let tables = null;
if (man.tables) { const raw = new Uint8Array(readFileSync(man.tables)); await loadTables(raw, man.tables_sha256); tables = JSON.parse(new TextDecoder().decode(raw)); }

function same(a, b) {
  if (!a || !b) return a === b || (!a && !b);
  if (a.byteLength !== b.byteLength) return false;
  const x = new Uint8Array(a.buffer, a.byteOffset, a.byteLength), y = new Uint8Array(b.buffer, b.byteOffset, b.byteLength);
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return false;
  return true;
}
async function chunks(u8, known) {
  const f = await readO3I(u8, known, null), by = {};
  for (const e of f.chunks) if (e.known) by[e.type] = e;
  return by;
}

for (const o of man.objects) {
  const t0 = performance.now();
  let m;
  try { m = await decodeTileObject(rd(o.file), o.root, o.fac ? o.fac.origin : null); }
  catch (e) { bad(`${o.file}: ${e.message}`); continue; }
  rep.totals.ms_merged += performance.now() - t0;
  if (!!m.fac !== !!o.fac || !!m.geo !== !!o.geo) { bad(`${o.file}: parts differ from the manifest`); continue; }
  if (o.fac) {
    const by = await chunks(rd(o.fac.file), new Set(["FACD", "BSHL", "FMAT"]));
    const r = facadeMeshes(by.FACD.payload, by.BSHL.payload, by.FMAT.payload, tables, o.fac.origin);
    if (r.meshes.length !== m.fac.meshes.length) bad(`${o.file}: facade mesh count`);
    r.meshes.forEach((a, k) => {
      const b = m.fac.meshes[k];
      if (!b || a.material !== b.material || !same(a.position, b.position) || !same(a.normal, b.normal) || !same(a.uv, b.uv) || !same(a.index, b.index))
        bad(`${o.file}: facade mesh ${k} differs`);
    });
    rep.totals.fac_meshes += r.meshes.length;
  }
  if (o.geo) {
    const by = await chunks(rd(o.geo.file), new Set(["GEO2", "GMAT", "HGRD"])), ref = [];
    if (by.GEO2) { const names = decodeNames(by.GMAT.payload), g = decodeGeo2(by.GEO2.payload);
      g.meshes.forEach((x, k) => { const q = gpuMesh(x, g.qUm, g.uvUnits); q.material = names[k]; ref.push(q); }); }
    if (by.HGRD) for (const q of hgrdMeshes(by.HGRD.payload, by.HGRD)) ref.push(q);
    if (ref.length !== m.geo.meshes.length) bad(`${o.file}: geometry mesh count`);
    ref.forEach((a, k) => {
      const b = m.geo.meshes[k];
      if (!b || a.material !== b.material || a.step !== b.step || a.lo.join() !== b.lo.join() || !same(a.pos, b.pos) || !same(a.nrm, b.nrm) || !same(a.uv, b.uv) || !same(a.index, b.index))
        bad(`${o.file}: geometry mesh ${k} differs`);
    });
    rep.totals.geo_meshes += ref.length;
  }
  rep.totals.objects++;
}
console.log(JSON.stringify(rep));
process.exit(rep.pass ? 0 : 1);
