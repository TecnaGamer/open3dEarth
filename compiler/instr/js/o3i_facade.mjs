// INSTR-2 reader pieces for facades from records (browser-portable: no node imports).
//   decodeRecords(bytes)          port of compiler/instr/records.py decode_records (lossless columnar JSON records)
//   decodeShell(bytes, layouts)   port of compiler/instr/shell.py decode (BSHL: wall segments + rest soups)
//   expandTile(facd, bshl, fmat)  FACD + BSHL + FMAT payloads of one tile -> per building expander output
// Every reader check of the Python side is kept (exact stream consumption, counts, ranges): fail closed.
import { setTables, expandBuilding } from "./facade_expand.mjs";

export class InstrError extends Error { constructor(m) { super(m); this.name = "InstrError"; } }
const MAX_SAFE = 2 ** 53 - 1;

function uvarints(b, s, e, count) {
  const out = new Array(count);
  let i = s, k = 0;
  while (k < count) {
    let v = 0, mul = 1, c, n = 0;
    do {
      if (i >= e) throw new InstrError("varint truncated");
      c = b[i++]; n++;
      v += (c & 0x7f) * mul; mul *= 128;
    } while (c & 0x80);
    if (n > 1 && c === 0) throw new InstrError("non-canonical varint");
    if (n > 8 || v > MAX_SAFE) throw new InstrError("varint too long");
    out[k++] = v;
  }
  if (i !== e) throw new InstrError("varint stream length");
  return out;
}
const unzig = (z) => (z % 2 === 0 ? z / 2 : -(z + 1) / 2);
function readU(b, pos) {
  let v = 0, mul = 1, c;
  do { if (pos.i >= b.length) throw new InstrError("truncated"); c = b[pos.i++]; v += (c & 0x7f) * mul; mul *= 128; } while (c & 0x80);
  return v;
}
export function streams(b) {
  const pos = { i: 0 };
  const n = readU(b, pos), meta = [];
  if (n > 1 << 20) throw new InstrError("too many streams");
  for (let k = 0; k < n; k++) meta.push([readU(b, pos), readU(b, pos), readU(b, pos)]);
  const out = [];
  let i = pos.i;
  for (const [t, c, ln] of meta) { if (i + ln > b.length) throw new InstrError("stream truncated"); out.push({ t, c, s: i, e: i + ln }); i += ln; }
  if (i !== b.length) throw new InstrError("trailing bytes");
  return out;
}

// ---- records (records.py) ----------------------------------------------------------------------------------------------
const T_NULL = 0, T_FALSE = 1, T_TRUE = 2, T_INT = 3, T_FRAW = 4, T_STR = 5, T_LIST = 6, T_REF = 7, T_DICT = 8, T_DEC = 9, MAX_D = 15;
const utf8 = new TextDecoder("utf-8", { fatal: true });
export function decodeRecords(b) {
  const st = streams(b);
  if (st.length < 7 || st.slice(0, 7).some((s, i) => s.t !== i + 1)) throw new InstrError("records: unexpected streams");
  const U = (s) => uvarints(b, s.s, s.e, s.c);
  const tok = U(st[0]), lens = U(st[1]), shp = U(st[2]), refs = U(st[3]), sflat = U(st[4]);
  const ns = st[5].c, sb = st[5];
  const pos = { i: sb.s }, sl = [];
  const sub = b.subarray(0, sb.e);
  for (let k = 0; k < ns; k++) sl.push(readU(sub, pos));
  const strs = [];
  let j = pos.i;
  for (const n of sl) { if (j + n > sb.e) throw new InstrError("records: string table truncated"); strs.push(utf8.decode(b.subarray(j, j + n))); j += n; }
  if (j !== sb.e) throw new InstrError("records: string table trailing bytes");
  if (st[6].e - st[6].s !== 8 * st[6].c) throw new InstrError("records: raw float stream length");
  const fdv = new DataView(b.buffer, b.byteOffset + st[6].s, 8 * st[6].c), fraw = [];
  for (let k = 0; k < st[6].c; k++) fraw.push(fdv.getFloat64(8 * k, true));
  const shapes = [];
  for (let k = 0; k < sflat.length;) {
    const n = sflat[k];
    if (k + 1 + n > sflat.length) throw new InstrError("records: shape table invalid");
    const ks = sflat.slice(k + 1, k + 1 + n);
    if (ks.some((x) => x >= strs.length)) throw new InstrError("records: shape table invalid");
    shapes.push(ks.map((x) => strs[x]));
    k += 1 + n;
  }
  const colsDec = st.slice(7).map((s) => {
    if (s.t !== 8 && s.t !== 9) throw new InstrError("records: unexpected column stream");
    const a = U(s);
    if (s.t === 8) { let acc = 0; for (let i = 0; i < a.length; i++) { acc += unzig(a[i]); a[i] = acc; } }
    return { t: s.t, v: a };
  });
  const colmap = new Map(), cpos = [], it = { t: 0, l: 0, s: 0, r: 0, f: 0 }, seen = new Map();
  const column = (path, kind) => {
    const key = path + "\u0001" + kind;
    let ci = colmap.get(key);
    if (ci === undefined) {
      ci = colmap.size;
      if (ci >= colsDec.length || colsDec[ci].t !== (kind === "n" ? 8 : 9)) throw new InstrError("records: column table does not match the structure");
      colmap.set(key, ci); cpos.push(0);
    }
    const vals = colsDec[ci].v;
    if (cpos[ci] >= vals.length) throw new InstrError("records: column exhausted");
    return vals[cpos[ci]++];
  };
  const nxt = (name, seq) => { if (it[name] >= seq.length) throw new InstrError("records: stream exhausted"); return seq[it[name]++]; };
  const walk = (path, depth) => {
    if (depth > 64) throw new InstrError("records: nesting too deep");
    const t = nxt("t", tok);
    if (t === T_NULL) return null;
    if (t === T_FALSE) return false;
    if (t === T_TRUE) return true;
    if (t === T_INT) return column(path, "n");
    if (t === T_FRAW) return nxt("f", fraw);
    if (t === T_STR) { const s = column(path, "s"); if (s >= strs.length) throw new InstrError("records: string id out of range"); return strs[s]; }
    if (t === T_LIST) { const n = nxt("l", lens), p = path + "\u0000*", out = new Array(n); for (let i = 0; i < n; i++) out[i] = walk(p, depth + 1); return out; }
    if (t === T_REF) { const r = nxt("r", refs), lst = seen.get(path) || []; if (r >= lst.length) throw new InstrError("records: back-reference out of range"); return lst[r]; }
    if (t === T_DICT) {
      const si = nxt("s", shp);
      if (si >= shapes.length) throw new InstrError("records: shape id out of range");
      if (!seen.has(path)) seen.set(path, []);
      const lst = seen.get(path), slot = lst.length;
      lst.push(null);
      const d = {};
      for (const k of shapes[si]) d[k] = walk(path + "\u0000" + k, depth + 1);
      lst[slot] = d;
      return d;
    }
    if (t >= T_DEC && t <= T_DEC + MAX_D) return column(path, "n") / 10 ** (t - T_DEC);
    throw new InstrError("records: unknown token " + t);
  };
  const out = walk("", 0);
  if (it.t !== tok.length || it.l !== lens.length || it.s !== shp.length || it.r !== refs.length || it.f !== fraw.length ||
      colmap.size !== colsDec.length || cpos.some((p, i) => p !== colsDec[i].v.length)) throw new InstrError("records: streams not fully consumed");
  return out;
}

// ---- BSHL (shell.py) ---------------------------------------------------------------------------------------------------
const TILE = 128.0;
export function decodeShell(b, layouts) {
  const st = streams(b);
  if (st.length !== 12 || st.some((s, i) => s.t !== i + 1)) throw new InstrError("shell: unexpected streams");
  const U = (s) => uvarints(b, s.s, s.e, s.c);
  const [nb, qUm, zx, zy] = U(st[0]);
  const tx = unzig(zx), ty = unzig(zy), q = qUm / 1e6;
  if (nb !== layouts.length) throw new InstrError("shell: building count differs from the records");
  const s2 = U(st[1]), s3 = U(st[2]), cd = U(st[3]);
  const cum = (a) => { let acc = 0; for (let i = 0; i < a.length; i++) { acc += unzig(a[i]); a[i] = acc; } return a; };
  const PU = U(st[4]).map(unzig), IU = U(st[5]), PZ = U(st[6]).map(unzig), IZ = U(st[7]), W = U(st[8]).map(unzig);
  const X = cum(U(st[9])), Y = cum(U(st[10])), ZZ = cum(U(st[11]));
  if (s2.length !== 6 * nb || IU.length !== W.length || IZ.length !== W.length || Y.length !== X.length || ZZ.length !== X.length) throw new InstrError("shell: table sizes");
  let ic = 0, iv = 0, jv = 0, k3 = 0, ju = 0, jz = 0;
  const tris = (nv, nt) => {
    if (ic + 3 * nt > cd.length) throw new InstrError("shell: index codes truncated");
    const T = new Int32Array(3 * nt);
    let seen = 0;
    for (let i = 0; i < 3 * nt; i++) {
      const c = cd[ic + i], idx = seen - c;
      if (idx < 0) throw new InstrError("shell: index codes invalid");
      if (c === 0) seen++;
      T[i] = idx;
    }
    if (seen !== nv) throw new InstrError("shell: index codes invalid");
    ic += 3 * nt;
    return T;
  };
  const out = [];
  layouts.forEach((L, bi) => {
    const [nseg, nz, nvw, ntw, nvr, ntr] = s2.slice(6 * bi, 6 * bi + 6);
    if (nseg !== L.walls.length || jz + nz > PZ.length) throw new InstrError("shell: segment count differs from the record");
    const z0q = Math.round(L.floors.z0 / q), zpal = new Float64Array(nz);
    let acc = 0;
    for (let i = 0; i < nz; i++) { acc += PZ[jz + i]; zpal[i] = (acc + z0q) * q; }
    jz += nz;
    const segs = L.walls.map((w) => {
      if (k3 + 3 > s3.length) throw new InstrError("shell: segment table truncated");
      const nv = s3[k3], nt = s3[k3 + 1], nu = s3[k3 + 2];
      k3 += 3;
      const T = tris(nv, nt);
      if (ju + nu > PU.length || iv + nv > IU.length) throw new InstrError("shell: palette truncated");
      const upal = new Float64Array(nu);
      let a = 0;
      for (let i = 0; i < nu; i++) { a += PU[ju + i]; upal[i] = a * q + w.u[0]; }
      ju += nu;
      const n = w.plane.n, d = w.plane.d, r = [-n[1], n[0]], o = [n[0] * d, n[1] * d];
      const V = new Float64Array(3 * nv);
      for (let i = 0; i < nv; i++) {
        const ui = IU[iv + i], zi = IZ[iv + i];
        if (ui >= nu || zi >= nz) throw new InstrError("shell: palette index out of range");
        const u = upal[ui], ww = W[iv + i] * q;
        V[3 * i] = o[0] + u * r[0] + ww * n[0]; V[3 * i + 1] = o[1] + u * r[1] + ww * n[1]; V[3 * i + 2] = zpal[zi];
      }
      iv += nv;
      const src = new Float64Array(9 * nt);
      for (let i = 0; i < 3 * nt; i++) { src[3 * i] = V[3 * T[i]]; src[3 * i + 1] = V[3 * T[i] + 1]; src[3 * i + 2] = V[3 * T[i] + 2]; }
      return { n, d, src };
    });
    const rest = [[nvw, ntw], [nvr, ntr]].map(([nv, nt]) => {
      const T = tris(nv, nt), src = new Float64Array(9 * nt);
      for (let i = 0; i < 3 * nt; i++) {
        const k = jv + T[i];
        src[3 * i] = X[k] * q + tx * TILE; src[3 * i + 1] = Y[k] * q + ty * TILE; src[3 * i + 2] = ZZ[k] * q;
      }
      jv += nv;
      return src;
    });
    out.push({ segs, restWall: rest[0], restRoof: rest[1] });
  });
  if (ic !== cd.length || iv !== IU.length || jv !== X.length || k3 !== s3.length || ju !== PU.length || jz !== PZ.length) throw new InstrError("shell: streams not fully consumed");
  return out;
}

// ---- one tile --------------------------------------------------------------------------------------------------------
// fmat: {"lib": {"stone_repeat": [a, b], "uv_scale": {...}}, "b": [{"mats": {...}, "roof"?: name|null}]}
export function expandTile(facdRaw, bshlRaw, fmatRaw, tables) {
  const fac = decodeRecords(facdRaw), layouts = fac.layouts;
  const shells = decodeShell(bshlRaw, layouts);
  const fm = decodeRecords(fmatRaw);
  if (fm.b.length !== layouts.length) throw new InstrError("FMAT: building count differs from the records");
  setTables({ ...tables, stone_repeat: fm.lib.stone_repeat });
  return layouts.map((layout, i) => {
    const m = fm.b[i];
    const r = expandBuilding({ layout, segs: shells[i].segs, restWall: shells[i].restWall, restRoof: shells[i].restRoof,
      mats: m.mats, roof: Object.prototype.hasOwnProperty.call(m, "roof") ? m.roof : undefined });
    return { fid: layout.feature_id, mats: r.mats, rejected: r.rejected, uvScale: fm.lib.uv_scale };
  });
}
