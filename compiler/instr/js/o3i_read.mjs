// INSTR-3: browser-portable O3I v0.1 container reader (no node imports): the same checks as compiler/instr/container.py
// read_table + payload, for files whose chunks are stored raw (codec 0). Used by the reader's facade worker; the facade
// object is ONE HTTP object brotli-encoded as a whole (Content-Encoding: br), so the chunks inside are not compressed again.
//   await readO3I(u8, known, expectRootHex?) -> {minor, root (hex), chunks: [{type, flags, level, x, y, raw, payload?}]}
// Checks: magic, major 0, flags 0, file length, header/table CRC, reserved bytes, chunk flags, 8-aligned offsets with zero
// padding, strict table order, no trailing bytes, unknown CRITICAL chunk refused (unknown ancillary skipped), stored-bytes
// CRC, raw sha256[:16] per known chunk, root digest (sha256 over the table with codec/offset/stored zeroed) against the
// header AND against the digest the site index names. Any failure throws O3IError: nothing is partially applied.
export class O3IError extends Error { constructor(m) { super(m); this.name = "O3IError"; } }
const MAGIC = [0x89, 0x4f, 0x33, 0x49, 0x0d, 0x0a, 0x1a, 0x0a];
const CRC = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
export function crc32(parts) {
  let c = 0xffffffff;
  for (const p of parts) for (let i = 0; i < p.length; i++) c = CRC[(c ^ p[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
const hex = (u8) => Array.from(u8, (b) => b.toString(16).padStart(2, "0")).join("");
async function sha256(u8) { return new Uint8Array(await globalThis.crypto.subtle.digest("SHA-256", u8)); }
export function isO3I(u8) { if (u8.length < 8) return false; for (let i = 0; i < 8; i++) if (u8[i] !== MAGIC[i]) return false; return true; }

export async function readO3I(buf, known, expectRootHex = null) {
  if (buf.length < 64) throw new O3IError("truncated header");
  if (!isO3I(buf)) throw new O3IError("bad magic");
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const major = dv.getUint16(8, true), minor = dv.getUint16(10, true), flags = dv.getUint32(12, true);
  const n = dv.getUint32(16, true), crc = dv.getUint32(20, true), flen = Number(dv.getBigUint64(24, true));
  if (major !== 0) throw new O3IError("unknown major version " + major);
  if (flags) throw new O3IError("unknown header flags");
  if (flen !== buf.length) throw new O3IError("file length mismatch (truncated or padded)");
  const endTab = 64 + 64 * n;
  if (n > 1 << 24 || endTab > buf.length) throw new O3IError("chunk table truncated");
  if (crc32([buf.subarray(0, 20), buf.subarray(24, 64), buf.subarray(64, endTab)]) !== crc) throw new O3IError("header/table CRC mismatch");
  const chunks = [], rootTab = new Uint8Array(64 * n);
  let prevEnd = endTab, prev = null;
  for (let k = 0; k < n; k++) {
    const o = 64 + 64 * k;
    const e = { type: String.fromCharCode(...buf.subarray(o, o + 4)), flags: dv.getUint16(o + 4, true), codec: buf[o + 6],
      dict: buf[o + 7], level: buf[o + 8], x: dv.getInt32(o + 12, true), y: dv.getInt32(o + 16, true), scrc: dv.getUint32(o + 20, true),
      offset: Number(dv.getBigUint64(o + 24, true)), stored: Number(dv.getBigUint64(o + 32, true)), raw: Number(dv.getBigUint64(o + 40, true)),
      digest: buf.subarray(o + 48, o + 64) };
    if (buf[o + 9] | buf[o + 10] | buf[o + 11]) throw new O3IError("non-zero reserved bytes in chunk entry");
    if (e.flags & ~1) throw new O3IError("unknown chunk flags");
    if (e.offset % 8 || e.offset < prevEnd || e.offset - prevEnd >= 8 || e.offset + e.stored > buf.length) throw new O3IError("chunk offset out of order, misaligned or outside the file");
    for (let i = prevEnd; i < e.offset; i++) if (buf[i]) throw new O3IError("non-zero padding");
    const key = [e.level, e.y, e.x, e.type];
    if (prev && !(prev[0] < key[0] || (prev[0] === key[0] && (prev[1] < key[1] || (prev[1] === key[1] && (prev[2] < key[2] || (prev[2] === key[2] && prev[3] < key[3])))))))
      throw new O3IError("chunk table not strictly sorted");
    prev = key;
    prevEnd = e.offset + e.stored;
    e.known = known.has(e.type);
    if (!e.known && e.flags & 1) throw new O3IError("unknown critical chunk " + e.type);
    const r = rootTab.subarray(64 * k, 64 * k + 64);
    r.set(buf.subarray(o, o + 64));
    r[6] = 0; r[7] = 0; r.fill(0, 20, 40);
    chunks.push(e);
  }
  if (prevEnd !== buf.length) throw new O3IError("trailing bytes after the last chunk");
  const root = await sha256(rootTab);
  for (let i = 0; i < 32; i++) if (root[i] !== buf[32 + i]) throw new O3IError("root digest mismatch");
  const rootHex = hex(root);
  if (expectRootHex !== null && rootHex !== expectRootHex) throw new O3IError("facade object is not the one the index names");
  for (const e of chunks) {
    if (!e.known) continue;
    const data = buf.subarray(e.offset, e.offset + e.stored);
    if (crc32([data]) !== e.scrc) throw new O3IError(`chunk ${e.type} stored-bytes CRC mismatch`);
    if (e.codec !== 0 || e.dict) throw new O3IError(`chunk ${e.type}: only raw chunks inside a brotli object`);
    if (e.raw !== e.stored) throw new O3IError(`chunk ${e.type}: raw length mismatch`);
    const d = await sha256(data);
    for (let i = 0; i < 16; i++) if (d[i] !== e.digest[i]) throw new O3IError(`chunk ${e.type} digest mismatch`);
    e.payload = data;
  }
  return { minor, root: rootHex, chunks };
}
