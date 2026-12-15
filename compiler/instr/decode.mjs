// INSTR-1 prototype reader in JS (node 22; browser-portable except the zlib/crypto calls).
// Usage: node decode.mjs <file.o3i> [chunks_l2.bin chunks_l2.json]
// Validates the O3I container exactly like compiler/instr/container.py, decodes every stored-mesh chunk to
// GPU-ready typed arrays (Float32 positions in metres from the tile origin, Uint32 indices, flat normals) and
// times each stage. With the chunk dump it also measures brotli / zstd / deflate size and decode speed per chunk.
import { readFileSync } from "node:fs";
import zlib from "node:zlib";
import { createHash } from "node:crypto";

const MAGIC = [0x89, 0x4f, 0x33, 0x49, 0x0d, 0x0a, 0x1a, 0x0a];
class InstrError extends Error { constructor(m) { super(m); this.name = "InstrError"; } }

const CRC = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(parts) {
  let c = 0xffffffff;
  for (const p of parts) for (let i = 0; i < p.length; i++) c = CRC[(c ^ p[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export function readTable(buf, known) {
  if (buf.length < 64) throw new InstrError("truncated header");
  for (let i = 0; i < 8; i++) if (buf[i] !== MAGIC[i]) throw new InstrError("bad magic");
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const major = dv.getUint16(8, true), minor = dv.getUint16(10, true), flags = dv.getUint32(12, true);
  const n = dv.getUint32(16, true), crc = dv.getUint32(20, true), flen = Number(dv.getBigUint64(24, true));
  if (major !== 0) throw new InstrError("unknown major version " + major);
  if (flags) throw new InstrError("unknown header flags");
  if (flen !== buf.length) throw new InstrError("file length mismatch (truncated)");
  const endTab = 64 + 64 * n;
  if (endTab > buf.length) throw new InstrError("chunk table truncated");
  if (crc32([buf.subarray(0, 20), buf.subarray(24, 64), buf.subarray(64, endTab)]) !== crc) throw new InstrError("header/table CRC mismatch");
  const chunks = [], rootTab = new Uint8Array(64 * n);
  let prevEnd = endTab, prevKey = null;
  for (let k = 0; k < n; k++) {
    const o = 64 + 64 * k;
    const type = String.fromCharCode(...buf.subarray(o, o + 4));
    const e = { type, flags: dv.getUint16(o + 4, true), codec: buf[o + 6], dict: buf[o + 7], level: buf[o + 8],
      x: dv.getInt32(o + 12, true), y: dv.getInt32(o + 16, true), offset: Number(dv.getBigUint64(o + 24, true)),
      stored: Number(dv.getBigUint64(o + 32, true)), raw: Number(dv.getBigUint64(o + 40, true)),
      digest: buf.subarray(o + 48, o + 64) };
    e.scrc = dv.getUint32(o + 20, true);
    if (buf[o + 9] | buf[o + 10] | buf[o + 11]) throw new InstrError("reserved bytes");
    if (e.flags & ~1) throw new InstrError("unknown chunk flags");
    if (e.offset % 8 || e.offset < prevEnd || e.offset - prevEnd >= 8 || e.offset + e.stored > buf.length) throw new InstrError("bad chunk offset");
    for (let i = prevEnd; i < e.offset; i++) if (buf[i]) throw new InstrError("non-zero padding");
    const key = [e.level, e.y, e.x, type];
    if (prevKey && !(cmp(prevKey, key) < 0)) throw new InstrError("table not sorted");
    prevKey = key;
    prevEnd = e.offset + e.stored;
    e.known = known.has(type);
    if (!e.known && e.flags & 1) throw new InstrError("unknown critical chunk " + type);
    const r = rootTab.subarray(64 * k, 64 * k + 64);
    r.set(buf.subarray(o, o + 64));
    r[6] = 0; r[7] = 0; r.fill(0, 20, 40);
    chunks.push(e);
  }
  if (prevEnd !== buf.length) throw new InstrError("trailing bytes");
  const root = createHash("sha256").update(rootTab).digest();
  if (Buffer.compare(root, buf.subarray(32, 64)) !== 0) throw new InstrError("root digest mismatch");
  return { minor, chunks };
}
function cmp(a, b) {
  for (let i = 0; i < 3; i++) if (a[i] !== b[i]) return a[i] - b[i];
  return a[3] < b[3] ? -1 : a[3] > b[3] ? 1 : 0;
}

export function payload(buf, e) {
  const data = buf.subarray(e.offset, e.offset + e.stored);
  if (crc32([data]) !== e.scrc) throw new InstrError("stored-bytes CRC mismatch");
  let raw;
  try {
    if (e.codec === 0) raw = data;
    else if (e.codec === 1) raw = zlib.inflateRawSync(data);
    else if (e.codec === 2) raw = zlib.zstdDecompressSync(data);
    else if (e.codec === 3) raw = zlib.brotliDecompressSync(data);
    else throw new InstrError("unknown codec");
  } catch (x) {
    if (x instanceof InstrError) throw x;
    throw new InstrError("entropy decode failed");
  }
  if (raw.length !== e.raw) throw new InstrError("raw length mismatch");
  const d = createHash("sha256").update(raw).digest().subarray(0, 16);
  if (Buffer.compare(d, Buffer.from(e.digest)) !== 0) throw new InstrError("chunk digest mismatch");
  return raw;
}

// ---- varints and stream sets ----
function uvarints(b, start, end, count) {
  const out = new Float64Array(count);
  let i = start, k = 0;
  while (k < count) {
    let v = 0, mul = 1, c;
    do {
      if (i >= end) throw new InstrError("varint truncated");
      c = b[i++];
      v += (c & 0x7f) * mul;
      mul *= 128;
    } while (c & 0x80);
    out[k++] = v;
  }
  if (i !== end) throw new InstrError("varint stream length");
  return out;
}
function readU(b, pos) {
  let v = 0, mul = 1, c;
  do { if (pos.i >= b.length) throw new InstrError("truncated"); c = b[pos.i++]; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
  return v;
}
function streams(b) {
  const pos = { i: 0 };
  const n = readU(b, pos), meta = [];
  for (let k = 0; k < n; k++) meta.push([readU(b, pos), readU(b, pos), readU(b, pos)]);
  const out = [];
  let i = pos.i;
  for (const [t, c, ln] of meta) { if (i + ln > b.length) throw new InstrError("stream truncated"); out.push({ t, c, s: i, e: i + ln }); i += ln; }
  if (i !== b.length) throw new InstrError("trailing bytes");
  return out;
}

// stored mesh -> {pos Float32Array (metres from the tile origin), idx Uint32Array, nrm Int8Array per face}
export function decodeMesh(b) {
  const st = streams(b);
  if (st.length < 5 || st[0].t !== 1) throw new InstrError("mesh streams");
  const [nv, nt] = uvarints(b, st[0].s, st[0].e, 3);
  const code = uvarints(b, st[1].s, st[1].e, 3 * nt);
  const idx = new Uint32Array(3 * nt);
  let hwm = 0;
  for (let k = 0; k < code.length; k++) {
    const c = code[k];
    const v = hwm - c;
    if (v < 0) throw new InstrError("index code");
    idx[k] = v;
    if (c === 0) hwm++;
  }
  if (hwm !== nv) throw new InstrError("vertex count");
  const pos = new Float32Array(3 * nv);
  for (let a = 0; a < 3; a++) {
    const s = st[2 + a];
    let i = s.s, acc = 0;
    for (let k = 0; k < nv; k++) {
      let v = 0, mul = 1, c;
      do { c = b[i++]; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
      acc += v % 2 ? -(v + 1) / 2 : v / 2;
      pos[3 * k + a] = acc / 1000;
    }
    if (i !== s.e) throw new InstrError("position stream length");
  }
  // flat face normals (the reader's rule; nothing is stored)
  const nrm = new Int8Array(3 * nt);
  for (let t = 0; t < nt; t++) {
    const a = 3 * idx[3 * t], b2 = 3 * idx[3 * t + 1], c = 3 * idx[3 * t + 2];
    const ux = pos[b2] - pos[a], uy = pos[b2 + 1] - pos[a + 1], uz = pos[b2 + 2] - pos[a + 2];
    const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = Math.hypot(nx, ny, nz) || 1;
    nrm[3 * t] = Math.round((127 * nx) / l); nrm[3 * t + 1] = Math.round((127 * ny) / l); nrm[3 * t + 2] = Math.round((127 * nz) / l);
  }
  return { pos, idx, nrm, nv, nt };
}

function meshChunk(p) {
  const pos = { i: 0 };
  const n = readU(p, pos), head = [];
  for (let k = 0; k < 2 * n; k++) head.push(readU(p, pos));
  let i = pos.i, nv = 0, nt = 0;
  for (let k = 0; k < n; k++) {
    const m = decodeMesh(p.subarray(i, i + head[2 * k + 1]));
    nv += m.nv; nt += m.nt;
    i += head[2 * k + 1];
  }
  if (i !== p.length) throw new InstrError("mesh chunk length");
  return [nv, nt];
}

const ms = (t) => Number(process.hrtime.bigint() - t) / 1e6;

function main() {
  const [file, dumpBin, dumpJson] = process.argv.slice(2);
  const buf = new Uint8Array(readFileSync(file));
  const known = new Set(["META", "ATTR", "FACD", "BLDG", "MROF", "MRDL", "MGRD", "MMRK", "MBSB", "MBAS", "MTRE", "MFUR", "MPAV", "MWAT"]);
  const res = { file_bytes: buf.length };
  let best = null;
  for (let rep = 0; rep < 5; rep++) {
    const t0 = process.hrtime.bigint();
    const tab = readTable(buf, known);
    const t1 = process.hrtime.bigint();
    let raw = 0, meshRaw = 0, nv = 0, nt = 0, tm = 0n;
    for (const e of tab.chunks) {
      const p = payload(buf, e);
      raw += p.length;
      if (e.type[0] === "M" && e.type !== "META") {
        const s = process.hrtime.bigint();
        const [a, b] = meshChunk(p);
        tm += process.hrtime.bigint() - s;
        nv += a; nt += b; meshRaw += p.length;
      }
    }
    const total = ms(t0);
    const r = { table_ms: ms(t0) - ms(t1) < 0 ? 0 : Number(t1 - t0) / 1e6, total_ms: total, mesh_decode_ms: Number(tm) / 1e6,
      raw_bytes: raw, mesh_raw_bytes: meshRaw, vertices: nv, triangles: nt };
    if (!best || r.total_ms < best.total_ms) best = r;
  }
  res.v0_best_of_5 = best;
  res.v0_stored_MB_per_s = +(buf.length / 1e6 / (best.total_ms / 1000)).toFixed(1);
  res.v0_mesh_raw_MB_per_s = +(best.mesh_raw_bytes / 1e6 / (best.mesh_decode_ms / 1000)).toFixed(1);
  if (dumpBin) {
    const blob = readFileSync(dumpBin), idx = JSON.parse(readFileSync(dumpJson, "utf8"));
    const by = {}, tot = { raw: 0, br11: 0, br9: 0, zstd19: 0, deflate9: 0, dec_br11_ms: 0, dec_zstd19_ms: 0, dec_deflate9_ms: 0 };
    for (const c of idx.chunks) {
      const raw = blob.subarray(c.off, c.off + c.len);
      const br11 = zlib.brotliCompressSync(raw, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11, [zlib.constants.BROTLI_PARAM_LGWIN]: 24, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: raw.length } });
      const br9 = zlib.brotliCompressSync(raw, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 9 } });
      const zs = zlib.zstdCompressSync(raw, { params: { [zlib.constants.ZSTD_c_compressionLevel]: 19 } });
      const df = zlib.deflateRawSync(raw, { level: 9 });
      const g = (by[c.group] ||= { raw: 0, br11: 0, br9: 0, zstd19: 0, deflate9: 0 });
      for (const [k, v] of [["raw", raw.length], ["br11", br11.length], ["br9", br9.length], ["zstd19", zs.length], ["deflate9", df.length]]) { g[k] += v; tot[k] += v; }
      let t = process.hrtime.bigint(); zlib.brotliDecompressSync(br11); tot.dec_br11_ms += ms(t);
      t = process.hrtime.bigint(); zlib.zstdDecompressSync(zs); tot.dec_zstd19_ms += ms(t);
      t = process.hrtime.bigint(); zlib.inflateRawSync(df); tot.dec_deflate9_ms += ms(t);
    }
    for (const k of ["dec_br11_ms", "dec_zstd19_ms", "dec_deflate9_ms"]) tot[k] = +tot[k].toFixed(1);
    res.l2_chunks = { by_group: by, total: tot, raw_MB_per_s: {
      br11: +(tot.raw / 1e6 / (tot.dec_br11_ms / 1000)).toFixed(0), zstd19: +(tot.raw / 1e6 / (tot.dec_zstd19_ms / 1000)).toFixed(0),
      deflate9: +(tot.raw / 1e6 / (tot.dec_deflate9_ms / 1000)).toFixed(0) } };
  }
  console.log(JSON.stringify(res, null, 1));
}

if (import.meta.url === `file://${process.argv[1]}`) main();
