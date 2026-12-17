// INSTR-5: node timing of the reader's per-tile work (research/places/instr5/DESIGN_NOTES.md section 6).
//   node o5_bench.mjs <site base (tiles/<area>/<build>)> <site root> [rounds=3]
// Format 2 (index "objects"): per object: brotli decode, container check + facade expansion + GEO2 decode + GPU layout
// (tile_worker.decodeTileObject). Format 1 (INSTR-4 site): the same work on the f/ and g/ objects of each tile.
// Prints JSON: per level the median ms per tile (best of rounds), served/decoded bytes, GPU bytes of the geometry part.
import { readFileSync } from "node:fs";
import zlib from "node:zlib";
import { loadTables, decodeTileObject } from "./oracle_tile.mjs";
import { decodeTile as geomTile } from "./geom_worker.mjs";
import { facadeMeshes } from "./reader_hook.mjs";
import { readO3I } from "./o3i_read.mjs";

const [base, root, roundsArg] = process.argv.slice(2), rounds = +(roundsArg || 3);
const index = JSON.parse(readFileSync(base + "/index.json", "utf8"));
const fmt2 = !!index.objects;
const tabPath = fmt2 ? index.objects.tables : (index.facades && index.facades.tables);
const tabRaw = tabPath ? new Uint8Array(readFileSync(root + "/" + tabPath)) : null;
const tables = tabRaw ? JSON.parse(new TextDecoder().decode(tabRaw)) : null;
if (fmt2 && tabRaw) await loadTables(tabRaw, index.objects.tables_sha256);
const per = {};
for (const n of index.nodes) {
  const files = fmt2 ? (n.obj ? [n.obj.file] : []) : [n.fac && n.fac.file, n.geo && n.geo.file].filter(Boolean);
  if (!files.length) continue;
  const served = files.map((f) => readFileSync(base + "/" + f));
  let best = Infinity, gpu = 0, decoded = 0;
  for (let r = 0; r < rounds; r++) {
    const t0 = performance.now();
    gpu = 0; decoded = 0;
    for (let i = 0; i < files.length; i++) {
      const b = zlib.brotliDecompressSync(served[i]), u8 = new Uint8Array(b.buffer, b.byteOffset, b.byteLength);
      decoded += u8.length;
      if (fmt2) {
        const m = await decodeTileObject(u8, n.obj.root, n.fac ? n.fac.origin : null);
        if (m.geo) gpu += m.geo.meshes.reduce((s, x) => s + x.bytes, 0);
      } else if (files[i] === (n.geo && n.geo.file)) {
        const m = await geomTile(u8, n.geo.root);
        gpu += m.meshes.reduce((s, x) => s + x.bytes, 0);
      } else {
        const f = await readO3I(u8, new Set(["FACD", "BSHL", "FMAT"]), n.fac.root), by = {};
        for (const e of f.chunks) if (e.known) by[e.type] = e.payload;
        facadeMeshes(by.FACD, by.BSHL, by.FMAT, tables, n.fac.origin);
      }
    }
    best = Math.min(best, performance.now() - t0);
  }
  const p = per[n.lvl] || (per[n.lvl] = { tiles: 0, ms: [], served: 0, decoded: 0, gpu_geo: 0, requests: 0 });
  p.tiles++; p.ms.push(best); p.served += served.reduce((s, b) => s + b.length, 0); p.decoded += decoded; p.gpu_geo += gpu;
  p.requests += files.length;
}
for (const p of Object.values(per)) {
  p.ms.sort((a, b) => a - b);
  p.median_ms = +p.ms[p.ms.length >> 1].toFixed(1); p.max_ms = +p.ms[p.ms.length - 1].toFixed(1);
  p.sum_ms = +p.ms.reduce((s, x) => s + x, 0).toFixed(0); delete p.ms;
}
console.log(JSON.stringify({ format: fmt2 ? 2 : 1, build: index.build, levels: per }));
