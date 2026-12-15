// INSTR-2: decode an O3I file with the reader's code and expand every facade record (node).
//   node expand_file.mjs <file.o3i>            -> stdout: per building [u32 len][JSON {x,y,i,fid,ntri}][ntri*3*2 f64 xy]
//   node expand_file.mjs <file.o3i> --time     -> stdout: JSON timing / counts only
// Used by facade_file.scan_file (the read-time privacy check runs on exactly what the reader draws).
import { readFileSync, writeSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { readTable, payload } from "../decode.mjs";
import { expandTile } from "./o3i_facade.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const tables = JSON.parse(readFileSync(join(HERE, "facade_tables.json"), "utf8"));
const path = process.argv[2], timeOnly = process.argv.includes("--time");
const t0 = performance.now();
const buf = readFileSync(path);
const KNOWN = new Set(["FACD", "BSHL", "FMAT", "META", "ATTR", "MRDL", "MROF", "MGRD", "MMRK", "MBSB", "MBAS", "MTRE", "MFUR", "MPAV", "MWAT", "BLDG"]);
const tab = readTable(buf, KNOWN);
const tiles = new Map();
let tPay = 0;
for (const e of tab.chunks) {
  if (!["FACD", "BSHL", "FMAT"].includes(e.type)) continue;
  const s = performance.now();
  const raw = payload(buf, e);
  tPay += performance.now() - s;
  const k = `${e.x},${e.y}`;
  if (!tiles.has(k)) tiles.set(k, { x: e.x, y: e.y });
  tiles.get(k)[e.type] = raw;
}
let nb = 0, nt = 0, tExp = 0;
const perTile = [];
for (const t of tiles.values()) {
  if (!t.FACD || !t.BSHL || !t.FMAT) throw new Error(`tile ${t.x},${t.y}: FACD, BSHL and FMAT must come together`);
  const s = performance.now();
  const res = expandTile(t.FACD, t.BSHL, t.FMAT, tables);
  tExp += performance.now() - s;
  perTile.push(+(performance.now() - s).toFixed(1));
  res.forEach((r, i) => {
    let ntri = 0;
    for (const d of r.mats.values()) ntri += d.T.length / 3;
    nb++; nt += ntri;
    if (timeOnly) return;
    const xy = new Float64Array(6 * ntri);
    let k = 0;
    for (const d of r.mats.values()) for (const v of d.T) { xy[k++] = d.P[3 * v]; xy[k++] = d.P[3 * v + 1]; }
    const head = Buffer.from(JSON.stringify({ x: t.x, y: t.y, i, fid: r.fid, ntri }));
    const len = Buffer.alloc(4); len.writeUInt32LE(head.length);
    writeSync(1, len); writeSync(1, head); writeSync(1, Buffer.from(xy.buffer));
  });
}
if (timeOnly) console.log(JSON.stringify({ tiles: tiles.size, buildings: nb, triangles: nt, ms_payload: +tPay.toFixed(1),
  ms_expand: +tExp.toFixed(1), ms_total: +(performance.now() - t0).toFixed(1),
  ms_per_tile_max: Math.max(...perTile), ms_per_tile_median: perTile.slice().sort((a, b) => a - b)[perTile.length >> 1], heap_mb: +(process.memoryUsage().heapUsed / 1e6).toFixed(0) }));
