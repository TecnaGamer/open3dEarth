// INSTR-2 "O3A": a small structure-aware adaptive binary range coder for O3I chunk payloads (entropy codec 4).
//
// It reproduces the raw payload bytes exactly, so the chunk's raw digest and the file's root digest (codec-independent)
// are unchanged. It knows the O3I payload grammars: a stream set (uvarint n, n x (tag, count, nbytes), stream bytes)
// and a mesh list (uvarint n, n x (material id, nbytes), n stream sets). A stream whose bytes are exactly `count`
// canonical varints is coded value by value; any other stream (strings, raw floats) byte by byte (order-1 context).
// A value v is coded as its bit length L (6-bit binary tree, context: chunk family, stream slot, previous value in the
// stream, the value at the same index in the previous stream of the set when the counts are equal: x -> y -> z), then
// its 2 bits under the leading one (adaptive), the middle bits (direct, uniform) and the lowest bit (adaptive: the sign
// of a zigzag delta). Probabilities: two 16-bit estimates at rates 1/16 and 1/128, averaged. Grammar choice: first
// coded symbol (0 bytes, 1 stream set, 2 mesh list). Every chunk starts from the same initial state (independent
// range fetches). Deterministic integer arithmetic only: the decoder is a few hundred lines, no tables to ship.
// Labels: design DEDUCED; sizes and speeds are LOCAL-MEASURED by o3a_bench.mjs.

const SLOTS = 32, ACL = 24, BCL = 8, LBITS = 6;
const FAMILY = (type) => (type[0] === "M" ? 0 : type === "FACD" ? 1 : type === "BSHL" ? 2 : 3);

class Model {
  constructor() {
    const nL = SLOTS * ACL * BCL * 64;
    this.La = new Uint16Array(nL).fill(32768); this.Lb = new Uint16Array(nL).fill(32768);
    const nM = SLOTS * 64 * 4;
    this.Ma = new Uint16Array(nM).fill(32768); this.Mb = new Uint16Array(nM).fill(32768);
    const nS = SLOTS * 2 * 2;
    this.Sa = new Uint16Array(nS).fill(32768); this.Sb = new Uint16Array(nS).fill(32768);
    const nH = 64 * 64;                                // header values: their own small tree set
    this.Ha = new Uint16Array(nH).fill(32768); this.Hb = new Uint16Array(nH).fill(32768);
    const nB = 256 * 256;
    this.Ba = new Uint16Array(nB).fill(32768); this.Bb = new Uint16Array(nB).fill(32768);
    this.Ga = new Uint16Array(16).fill(32768); this.Gb = new Uint16Array(16).fill(32768);
  }
}

// ---- range coder (LZMA-style carry-less, 32-bit range; probabilities = P(bit = 0) in 1/65536) -------------------------
class Enc {
  constructor() { this.low = 0; this.range = 0xFFFFFFFF; this.cache = 0; this.csize = 1; this.out = []; }
  shiftLow() {
    if (this.low < 0xFF000000 || this.low >= 0x100000000) {
      const carry = this.low >= 0x100000000 ? 1 : 0;
      let t = this.cache;
      do { this.out.push((t + carry) & 0xFF); t = 0xFF; } while (--this.csize !== 0);
      this.cache = Math.floor(this.low / 16777216) & 0xFF;
    }
    this.csize++;
    this.low = (this.low % 16777216) * 256;
  }
  bit(A, B, i, b) {
    const p = (A[i] + B[i]) >>> 1;
    const bound = (this.range >>> 16) * p;
    if (b === 0) { this.range = bound; A[i] += (65536 - A[i]) >> 4; B[i] += (65536 - B[i]) >> 7; }
    else { this.low += bound; this.range -= bound; A[i] -= A[i] >> 4; B[i] -= B[i] >> 7; }
    while (this.range < 16777216) { this.range = (this.range * 256) >>> 0; this.shiftLow(); }
  }
  direct(v, n) {                                    // n uniform bits, most significant first, n <= 16 per call
    this.range = Math.floor(this.range / (1 << n)) >>> 0;
    this.low += this.range * v;
    while (this.range < 16777216) { this.range = (this.range * 256) >>> 0; this.shiftLow(); }
  }
  finish() { for (let i = 0; i < 5; i++) this.shiftLow(); return Uint8Array.from(this.out); }
}
class Dec {
  constructor(buf) {
    this.buf = buf; this.pos = 1; this.range = 0xFFFFFFFF; this.code = 0;
    if (buf[0] !== 0) throw new Error("O3A: bad stream start");
    for (let i = 0; i < 4; i++) this.code = ((this.code * 256) + this.next()) >>> 0;
  }
  next() { return this.pos < this.buf.length ? this.buf[this.pos++] : (this.pos++, 0); }
  bit(A, B, i) {
    const p = (A[i] + B[i]) >>> 1;
    const bound = (this.range >>> 16) * p;
    let b;
    if (this.code < bound) { this.range = bound; A[i] += (65536 - A[i]) >> 4; B[i] += (65536 - B[i]) >> 7; b = 0; }
    else { this.code -= bound; this.range -= bound; A[i] -= A[i] >> 4; B[i] -= B[i] >> 7; b = 1; }
    while (this.range < 16777216) { this.range = (this.range * 256) >>> 0; this.code = ((this.code * 256) + this.next()) >>> 0; }
    return b;
  }
  direct(n) {
    this.range = Math.floor(this.range / (1 << n)) >>> 0;
    const v = Math.floor(this.code / this.range);
    if (v >= (1 << n)) throw new Error("O3A: corrupt direct bits");
    this.code -= v * this.range;
    while (this.range < 16777216) { this.range = (this.range * 256) >>> 0; this.code = ((this.code * 256) + this.next()) >>> 0; }
    return v;
  }
}

const bitlen = (v) => (v === 0 ? 0 : v < 4294967296 ? 32 - Math.clz32(v) : 32 + (32 - Math.clz32(Math.floor(v / 4294967296))));
const aclass = (v) => (v < 12 ? v : 12 + Math.min(bitlen(v), 11));
const bclass = (s) => (s < 0 ? 0 : 1 + Math.min(bitlen(s) >> 1, 6));

// ---- value coding (shared shape for encoder and decoder) --------------------------------------------------------------
function encValue(E, m, slot, prev, sib, v) {
  const ctx = ((slot * ACL + aclass(prev)) * BCL + bclass(sib)) * 64;
  const L = bitlen(v);
  let node = 1;
  for (let i = LBITS - 1; i >= 0; i--) { const b = (L >> i) & 1; E.bit(m.La, m.Lb, ctx + node, b); node = 2 * node + b; }
  if (L < 2) return;
  const nb = L - 1, top = Math.min(nb, 2);
  const mant = v - 2 ** (L - 1);
  let mctx = (slot * 64 + L) * 4, mn = 1;
  for (let i = 0; i < top; i++) { const b = Math.floor(mant / 2 ** (nb - 1 - i)) % 2; E.bit(m.Ma, m.Mb, mctx + mn, b); mn = 2 * mn + b; }
  let rest = nb - top;
  if (rest === 0) return;
  const lsb = mant % 2;
  let mid = rest - 1, midv = Math.floor((mant % 2 ** rest) / 2);
  while (mid > 0) { const k = Math.min(mid, 16); const part = Math.floor(midv / 2 ** (mid - k)) % (1 << k); E.direct(part, k); mid -= k; }
  E.bit(m.Sa, m.Sb, (slot * 2 + (prev % 2)) * 2 + (L > 8 ? 1 : 0), lsb);
}
function decValue(D, m, slot, prev, sib) {
  const ctx = ((slot * ACL + aclass(prev)) * BCL + bclass(sib)) * 64;
  let node = 1;
  for (let i = 0; i < LBITS; i++) node = 2 * node + D.bit(m.La, m.Lb, ctx + node);
  const L = node - 64;
  if (L < 2) return L;
  const nb = L - 1, top = Math.min(nb, 2);
  let mctx = (slot * 64 + L) * 4, mn = 1;
  for (let i = 0; i < top; i++) mn = 2 * mn + D.bit(m.Ma, m.Mb, mctx + mn);
  let v = mn;                                       // leading one + top bits
  let rest = nb - top;
  if (rest === 0) return v;
  let mid = rest - 1;
  while (mid > 0) { const k = Math.min(mid, 16); v = v * (1 << k) + D.direct(k); mid -= k; }
  return v * 2 + D.bit(m.Sa, m.Sb, (slot * 2 + (prev % 2)) * 2 + (L > 8 ? 1 : 0));
}
function encHead(E, m, k, v) {                       // header values: tree over the bit length, then all bits direct
  const L = bitlen(v), base = Math.min(k, 63) * 64;
  let node = 1;
  for (let i = LBITS - 1; i >= 0; i--) { const b = (L >> i) & 1; E.bit(m.Ha, m.Hb, base + node, b); node = 2 * node + b; }
  if (L < 2) return;
  let n = L - 1, r = v - 2 ** (L - 1);
  while (n > 0) { const k2 = Math.min(n, 16); E.direct(Math.floor(r / 2 ** (n - k2)) % (1 << k2), k2); n -= k2; }
}
function decHead(D, m, k) {
  const base = Math.min(k, 63) * 64;
  let node = 1;
  for (let i = 0; i < LBITS; i++) node = 2 * node + D.bit(m.Ha, m.Hb, base + node);
  const L = node - 64;
  if (L < 2) return L;
  let v = 1, n = L - 1;
  while (n > 0) { const k2 = Math.min(n, 16); v = v * (1 << k2) + D.direct(k2); n -= k2; }
  return v;
}

// ---- varint helpers ---------------------------------------------------------------------------------------------------
function readVarints(b, s, e, count) {               // -> array or null (not exactly `count` canonical varints)
  const out = new Array(count);
  let i = s;
  for (let k = 0; k < count; k++) {
    let v = 0, mul = 1, c, n = 0;
    do { if (i >= e) return null; c = b[i++]; n++; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
    if ((n > 1 && c === 0) || n > 8) return null;
    out[k] = v;
  }
  return i === e ? out : null;
}
function readU(b, pos, end) {
  let v = 0, mul = 1, c, n = 0;
  do { if (pos.i >= end) return null; c = b[pos.i++]; n++; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
  if ((n > 1 && c === 0) || n > 8) return null;
  return v;
}
class Out {
  constructor(n) { this.b = new Uint8Array(n); this.i = 0; }
  u(v) { while (v >= 128) { this.put((v % 128) | 0x80); v = Math.floor(v / 128); } this.put(v); }
  put(x) { if (this.i >= this.b.length) throw new Error("O3A: output overrun"); this.b[this.i++] = x; }
}

// grammar parse: stream set at [s, e) -> {n, meta: [[tag, count, nbytes]], dataStart} or null
function parseSet(b, s, e) {
  const pos = { i: s };
  const n = readU(b, pos, e);
  if (n === null || n > 4096) return null;
  const meta = [];
  for (let k = 0; k < n; k++) {
    const t = readU(b, pos, e), c = readU(b, pos, e), l = readU(b, pos, e);
    if (t === null || c === null || l === null) return null;
    meta.push([t, c, l]);
  }
  let tot = pos.i;
  for (const x of meta) tot += x[2];
  return tot === e ? { n, meta, data: pos.i } : null;
}
function parseMeshList(b, s, e) {
  const pos = { i: s };
  const n = readU(b, pos, e);
  if (n === null || n > 4096 || n === 0) return null;
  const head = [];
  for (let k = 0; k < 2 * n; k++) { const v = readU(b, pos, e); if (v === null) return null; head.push(v); }
  let i = pos.i;
  const sets = [];
  for (let k = 0; k < n; k++) {
    const l = head[2 * k + 1];
    if (i + l > e) return null;
    const ps = parseSet(b, i, i + l);
    if (!ps) return null;
    sets.push([i, i + l, ps]);
    i += l;
  }
  return i === e ? { n, head, sets } : null;
}

// ---- encoder ----------------------------------------------------------------------------------------------------------
function encSet(E, m, b, s, e, ps) {
  encHead(E, m, 0, ps.n);
  ps.meta.forEach(([t, c, l], k) => { encHead(E, m, 1, t); encHead(E, m, 2, c); encHead(E, m, 3, l); });
  let i = ps.data, prevVals = null, prevCount = -1;
  ps.meta.forEach(([t, c, l], k) => {
    const vals = readVarints(b, i, i + l, c);
    E.bit(m.Ga, m.Gb, 1, vals ? 0 : 1);
    const slot = Math.min(k, SLOTS - 1);
    if (vals) {
      const sibs = prevCount === c ? prevVals : null;
      let prev = 0;
      for (let j = 0; j < c; j++) { encValue(E, m, slot, prev, sibs ? sibs[j] : -1, vals[j]); prev = vals[j]; }
      prevVals = vals; prevCount = c;
    } else {
      let p = 0;
      for (let j = i; j < i + l; j++) { encByte(E, m, p, b[j]); p = b[j]; }
      prevVals = null; prevCount = -1;
    }
    i += l;
  });
}
function encByte(E, m, ctx, x) {
  let node = 1;
  for (let i = 7; i >= 0; i--) { const bt = (x >> i) & 1; E.bit(m.Ba, m.Bb, ctx * 256 + node, bt); node = 2 * node + bt; }
}
function decByte(D, m, ctx) {
  let node = 1;
  for (let i = 0; i < 8; i++) node = 2 * node + D.bit(m.Ba, m.Bb, ctx * 256 + node);
  return node - 256;
}

export function encode(type, b) {
  const m = new Model(), E = new Enc();
  const ml = type[0] === "M" ? parseMeshList(b, 0, b.length) : null;
  const ps = ml ? null : parseSet(b, 0, b.length);
  const g = ml ? 2 : ps ? 1 : 0;
  E.bit(m.Ga, m.Gb, 0, g >> 1); E.bit(m.Ga, m.Gb, 2 + (g >> 1), g & 1);
  if (g === 2) {
    encHead(E, m, 4, ml.n);
    for (const v of ml.head) encHead(E, m, 5, v);
    for (const [s, e, p] of ml.sets) encSet(E, m, b, s, e, p);
  } else if (g === 1) encSet(E, m, b, 0, b.length, ps);
  else { let p = 0; for (const x of b) { encByte(E, m, p, x); p = x; } }
  return E.finish();
}

// ---- decoder ----------------------------------------------------------------------------------------------------------
function decSet(D, m, out, end) {
  const n = decHead(D, m, 0);
  if (n > 4096) throw new Error("O3A: corrupt stream set");
  const meta = [];
  for (let k = 0; k < n; k++) meta.push([decHead(D, m, 1), decHead(D, m, 2), decHead(D, m, 3)]);
  out.u(n);
  for (const [t, c, l] of meta) { out.u(t); out.u(c); out.u(l); }
  let prevVals = null, prevCount = -1;
  meta.forEach(([t, c, l], k) => {
    const start = out.i;
    const isVar = D.bit(m.Ga, m.Gb, 1) === 0;
    const slot = Math.min(k, SLOTS - 1);
    if (isVar) {
      const sibs = prevCount === c ? prevVals : null;
      const vals = new Array(c);
      let prev = 0;
      for (let j = 0; j < c; j++) { const v = decValue(D, m, slot, prev, sibs ? sibs[j] : -1); vals[j] = v; out.u(v); prev = v; }
      prevVals = vals; prevCount = c;
    } else {
      let p = 0;
      for (let j = 0; j < l; j++) { const x = decByte(D, m, p); out.put(x); p = x; }
      prevVals = null; prevCount = -1;
    }
    if (out.i - start !== l) throw new Error("O3A: stream length mismatch");
  });
  if (end !== undefined && out.i !== end) throw new Error("O3A: stream set length mismatch");
}

export function decode(type, coded, rawLen) {
  const m = new Model(), D = new Dec(coded), out = new Out(rawLen);
  const g = (D.bit(m.Ga, m.Gb, 0) << 1) | 0;
  const g2 = g | D.bit(m.Ga, m.Gb, 2 + (g >> 1));
  if (g2 === 2) {
    const n = decHead(D, m, 4), head = [];
    if (n > 4096) throw new Error("O3A: corrupt mesh list");
    for (let k = 0; k < 2 * n; k++) head.push(decHead(D, m, 5));
    out.u(n);
    for (const v of head) out.u(v);
    for (let k = 0; k < n; k++) decSet(D, m, out, out.i + head[2 * k + 1]);
  } else if (g2 === 1) decSet(D, m, out, rawLen);
  else if (g2 === 0) { let p = 0; for (let j = 0; j < rawLen; j++) { const x = decByte(D, m, p); out.put(x); p = x; } }
  else throw new Error("O3A: unknown grammar");
  if (out.i !== rawLen) throw new Error("O3A: decoded length mismatch");
  return out.b;
}
export { FAMILY };
