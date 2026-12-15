// INSTR-5: browser-portable decoder of GEO2 chunks (GEOM v2; port of compiler/instr/geom2.py decode_tile; byte layout:
// research/places/instr5/FORMAT_V2.md). Self-contained (no imports): the reference for the Rust/WASM port.
//   decodeGeo2(u8) -> {qUm, uvUnits, meshes: [{nv, nt, flags, P: Float64Array(3nv) integer units, N: Float64Array(3nv)
//                     int8 values | null, UV: Float64Array(2nv) integer units | null, T: Uint32Array(3nt)}]}
// Per mesh: MRU index codes -> T, position references -> pid, breadth-first walk over the position mesh, positions
// (parallelogram across the entry edge), then uv + normals in the same walk order. Float operations repeat the Python
// order exactly (IEEE float64, floor(x + 0.5)).
export class Geo2Error extends Error { constructor(m) { super(m); this.name = "Geo2Error"; } }
const MAX_SAFE = 2 ** 53 - 1, BARY_MAX = 1000, VERSION = 2, MRU = 32;

function readU(b, pos, end) {
  let v = 0, mul = 1, c, n = 0;
  do {
    if (pos.i >= end) throw new Geo2Error("varint truncated");
    c = b[pos.i++]; n++; v += (c & 0x7f) * mul; mul *= 128;
  } while (c & 0x80);
  if (n > 1 && c === 0) throw new Geo2Error("non-canonical varint");
  if (n > 8 || v > MAX_SAFE) throw new Geo2Error("varint too long");
  return v;
}
function uvarints(b, s, e, count) {
  const out = new Float64Array(count), pos = { i: s };
  for (let k = 0; k < count; k++) out[k] = readU(b, pos, e);
  if (pos.i !== e) throw new Geo2Error("varint stream length");
  return out;
}
function svarints(b, s, e, count) {
  const out = uvarints(b, s, e, count);
  for (let k = 0; k < count; k++) { const z = out[k]; out[k] = z % 2 === 0 ? z / 2 : -(z + 1) / 2; }
  return out;
}
function streams(b, s = 0, e = b.length) {
  const pos = { i: s };
  const n = readU(b, pos, e), meta = [];
  if (n > 1 << 20) throw new Geo2Error("too many streams");
  for (let k = 0; k < n; k++) meta.push([readU(b, pos, e), readU(b, pos, e), readU(b, pos, e)]);
  const out = [];
  let i = pos.i;
  for (const [t, c, ln] of meta) { if (i + ln > e) throw new Geo2Error("stream truncated"); out.push({ t, c, s: i, e: i + ln }); i += ln; }
  if (i !== e) throw new Geo2Error("trailing bytes");
  return out;
}

function indexDecode(code, o, n3, nv) {
  const T = new Uint32Array(n3), mru = [];
  let h = -1;
  for (let i = 0; i < n3; i++) {
    const c = code[o + i];
    let v;
    if (c === 0) v = ++h;
    else if (c <= MRU) { if (c > mru.length) throw new Geo2Error("GEO2: index code outside the recent-vertex list"); v = mru.splice(c - 1, 1)[0]; }
    else { v = h - (c - MRU - 1); if (v < 0) throw new Geo2Error("GEO2: index code below the first vertex"); const j = mru.indexOf(v); if (j >= 0) mru.splice(j, 1); }
    mru.unshift(v);
    if (mru.length > MRU) mru.pop();
    T[i] = v;
  }
  if (h + 1 !== nv) throw new Geo2Error("GEO2: index codes do not introduce every vertex");
  return T;
}

// breadth-first walk over the position mesh: Int32Array 4 per visit (t, s, ea, eb); s = -1 for a seed. The triangles on
// edge {p, q} in ascending order = the triangles incident to p (CSR, ascending) that also contain q: the same order as the
// Python edge lists (FORMAT_V2.md 3.2 step 3), without a hash map.
function walk(Tp, nt, npos) {
  const start = new Uint32Array(npos + 1);
  for (let i = 0; i < 3 * nt; i++) start[Tp[i] + 1]++;
  for (let p = 0; p < npos; p++) start[p + 1] += start[p];
  const fill = start.slice(0, npos), inc = new Uint32Array(3 * nt);
  for (let i = 0; i < 3 * nt; i++) inc[fill[Tp[i]]++] = (i / 3) | 0;
  const vis = new Uint8Array(nt), out = new Int32Array(4 * nt);
  let n = 0, tail = 0;
  for (let seed = 0; seed < nt; seed++) {
    if (vis[seed]) continue;
    vis[seed] = 1;
    out[4 * tail] = seed; out[4 * tail + 1] = -1; out[4 * tail + 2] = -1; out[4 * tail + 3] = -1; tail++;
    while (n < tail) {
      const t = out[4 * n]; n++;
      for (let k = 0; k < 3; k++) {
        const p = Tp[3 * t + k], q = Tp[3 * t + (k + 1) % 3];
        if (p === q) continue;
        for (let i = start[p], e = start[p + 1]; i < e; i++) {
          const s2 = inc[i];
          if (vis[s2] || (Tp[3 * s2] !== q && Tp[3 * s2 + 1] !== q && Tp[3 * s2 + 2] !== q)) continue;
          vis[s2] = 1;
          out[4 * tail] = s2; out[4 * tail + 1] = t; out[4 * tail + 2] = p; out[4 * tail + 3] = q; tail++;
        }
      }
    }
  }
  return out;
}

function uvBary(P, a, b, c, v, UV, out) {
  const ax = P[3 * a], ay = P[3 * a + 1], az = P[3 * a + 2];
  const e1 = [P[3 * b] - ax, P[3 * b + 1] - ay, P[3 * b + 2] - az], e2 = [P[3 * c] - ax, P[3 * c + 1] - ay, P[3 * c + 2] - az];
  const n = [Math.abs(e1[1] * e2[2] - e1[2] * e2[1]), Math.abs(e1[2] * e2[0] - e1[0] * e2[2]), Math.abs(e1[0] * e2[1] - e1[1] * e2[0])];
  const m = n[0] >= n[1] && n[0] >= n[2] ? 0 : (n[1] >= n[2] ? 1 : 2);
  const i0 = m === 0 ? 1 : 0, i1 = m === 2 ? 1 : 2;
  const A0 = P[3 * a + i0], A1 = P[3 * a + i1];
  const bx = P[3 * b + i0] - A0, by = P[3 * b + i1] - A1, cx = P[3 * c + i0] - A0, cy = P[3 * c + i1] - A1;
  const px = P[3 * v + i0] - A0, py = P[3 * v + i1] - A1;
  const den = bx * cy - cx * by;
  if (den === 0) return false;
  const lb = (px * cy - cx * py) / den, lc = (bx * py - px * by) / den;
  if (!(Math.abs(lb) <= BARY_MAX && Math.abs(lc) <= BARY_MAX)) return false;
  for (let k = 0; k < 2; k++) { const u0 = UV[2 * a + k]; out[k] = Math.floor(u0 + lb * (UV[2 * b + k] - u0) + lc * (UV[2 * c + k] - u0) + 0.5); }
  return true;
}

function faceN8(P, a, b, c, out) {
  const e1x = P[3 * b] - P[3 * a], e1y = P[3 * b + 1] - P[3 * a + 1], e1z = P[3 * b + 2] - P[3 * a + 2];
  const e2x = P[3 * c] - P[3 * a], e2y = P[3 * c + 1] - P[3 * a + 1], e2z = P[3 * c + 2] - P[3 * a + 2];
  const cx = e1y * e2z - e1z * e2y, cy = e1z * e2x - e1x * e2z, cz = e1x * e2y - e1y * e2x;
  const ln = Math.sqrt(cx * cx + cy * cy + cz * cz);
  if (ln > 0) { out[0] = Math.floor(127 * (cx / ln) + 0.5); out[1] = Math.floor(127 * (cy / ln) + 0.5); out[2] = Math.floor(127 * (cz / ln) + 0.5); }
  else { out[0] = 0; out[1] = 0; out[2] = 0; }
}

export function decodeGeo2(u8) {
  const st = streams(u8);
  if (st.map((x) => x.t).join() !== "1,2,3,4,5,6,7,8,9,10,11,12") throw new Geo2Error("GEO2: unexpected streams");
  const h = uvarints(u8, st[0].s, st[0].e, 4), n = h[1];
  if (h[0] !== VERSION) throw new Geo2Error("GEO2: unknown version " + h[0]);
  if (st[0].c !== 4 || st[1].c !== 4 * n || !(n >= 1) || !(h[2] > 0) || !(h[3] > 0)) throw new Geo2Error("GEO2: header");
  const hd = uvarints(u8, st[1].s, st[1].e, 4 * n);
  let nvT = 0, ntT = 0, npT = 0, nuv = 0, nnr = 0;
  for (let m = 0; m < n; m++) {
    const nv = hd[4 * m], nt = hd[4 * m + 1], fl = hd[4 * m + 2], np = hd[4 * m + 3];
    if (fl > 3 || nt < 1 || np > nv) throw new Geo2Error("GEO2: mesh header");
    nvT += nv; ntT += nt; npT += np; if (fl & 2) nuv += nv; if (fl & 1) nnr += nv;
  }
  const want = [4, 4 * n, 3 * ntT, nvT, npT, npT, npT, nuv, nuv, nnr, nnr, nnr];
  if (st.some((x, k) => x.c !== want[k])) throw new Geo2Error("GEO2: stream counts do not match the mesh headers");
  const ic = uvarints(u8, st[2].s, st[2].e, 3 * ntT), rc = uvarints(u8, st[3].s, st[3].e, nvT);
  const rp = [4, 5, 6].map((k) => svarints(u8, st[k].s, st[k].e, npT));
  const ru = [7, 8].map((k) => svarints(u8, st[k].s, st[k].e, nuv));
  const rn = [9, 10, 11].map((k) => svarints(u8, st[k].s, st[k].e, nnr));
  let oi = 0, orc = 0, op = 0, ou = 0, on = 0;
  const meshes = [], pr = [0, 0, 0];
  for (let m = 0; m < n; m++) {
    const nv = hd[4 * m], nt = hd[4 * m + 1], flags = hd[4 * m + 2], npos = hd[4 * m + 3];
    const T = indexDecode(ic, oi, 3 * nt, nv); oi += 3 * nt;
    const pid = new Uint32Array(nv);
    let cnt = 0;
    for (let v = 0; v < nv; v++) {
      const c = rc[orc + v];
      if (c === 0) pid[v] = cnt++;
      else if (c <= cnt) pid[v] = cnt - c;
      else throw new Geo2Error("GEO2: position reference outside the positions so far");
    }
    orc += nv;
    if (cnt !== npos) throw new Geo2Error("GEO2: position count");
    const Tp = new Uint32Array(3 * nt);
    for (let i = 0; i < 3 * nt; i++) Tp[i] = pid[T[i]];
    const vis = walk(Tp, nt, npos);
    // positions
    const Pp = new Float64Array(3 * npos), known = new Uint8Array(npos);
    let last = -1;
    for (let i = 0; i < nt; i++) {
      const t = vis[4 * i], s = vis[4 * i + 1], ea = vis[4 * i + 2], eb = vis[4 * i + 3];
      for (let k = 0; k < 3; k++) {
        const q = Tp[3 * t + k];
        if (known[q]) continue;
        if (s >= 0) {
          let c = -1;
          for (let j = 0; j < 3; j++) { const x = Tp[3 * s + j]; if (x !== ea && x !== eb) { c = x; break; } }
          for (let a = 0; a < 3; a++) pr[a] = c >= 0 ? Pp[3 * ea + a] + Pp[3 * eb + a] - Pp[3 * c + a] : Pp[3 * ea + a];
        } else {
          let x = -1;
          for (let j = 0; j < 3; j++) if (known[Tp[3 * t + j]]) { x = Tp[3 * t + j]; break; }
          if (x < 0) x = last;
          for (let a = 0; a < 3; a++) pr[a] = x >= 0 ? Pp[3 * x + a] : 0;
        }
        for (let a = 0; a < 3; a++) {
          const val = pr[a] + rp[a][op];
          if (!(Math.abs(val) <= MAX_SAFE)) throw new Geo2Error("GEO2: position out of range");
          Pp[3 * q + a] = val;
        }
        op++; known[q] = 1; last = q;
      }
    }
    const P = new Float64Array(3 * nv);
    for (let v = 0; v < nv; v++) { const o = 3 * pid[v]; P[3 * v] = Pp[o]; P[3 * v + 1] = Pp[o + 1]; P[3 * v + 2] = Pp[o + 2]; }
    // uv + normals in walk order
    const UV = flags & 2 ? new Float64Array(2 * nv) : null, N = flags & 1 ? new Float64Array(3 * nv) : null;
    if (UV || N) {
      const kv = new Uint8Array(nv), pu = [0, 0], pn = [0, 0, 0];
      let lastv = -1;
      for (let i = 0; i < nt; i++) {
        const t = vis[4 * i], s = vis[4 * i + 1];
        for (let k = 0; k < 3; k++) {
          const w = T[3 * t + k];
          if (kv[w]) continue;
          const q = Tp[3 * t + k];
          let sw = -1;
          if (s >= 0) for (let j = 0; j < 3; j++) if (Tp[3 * s + j] === q) { sw = T[3 * s + j]; break; }
          if (UV) {
            if (sw >= 0) { pu[0] = UV[2 * sw]; pu[1] = UV[2 * sw + 1]; }
            else if (s >= 0) {
              const a = T[3 * s], b = T[3 * s + 1], c = T[3 * s + 2];
              if (!uvBary(P, a, b, c, w, UV, pu)) { pu[0] = UV[2 * a]; pu[1] = UV[2 * a + 1]; }
            } else {
              let x = -1;
              for (let j = 0; j < 3; j++) if (kv[T[3 * t + j]]) { x = T[3 * t + j]; break; }
              if (x < 0) x = lastv;
              pu[0] = x >= 0 ? UV[2 * x] : 0; pu[1] = x >= 0 ? UV[2 * x + 1] : 0;
            }
            UV[2 * w] = pu[0] + ru[0][ou]; UV[2 * w + 1] = pu[1] + ru[1][ou]; ou++;
            if (!(Math.abs(UV[2 * w]) <= MAX_SAFE && Math.abs(UV[2 * w + 1]) <= MAX_SAFE)) throw new Geo2Error("GEO2: uv out of range");
          }
          if (N) {
            if (sw >= 0 && UV && (UV[2 * sw] !== UV[2 * w] || UV[2 * sw + 1] !== UV[2 * w + 1])) { pn[0] = N[3 * sw]; pn[1] = N[3 * sw + 1]; pn[2] = N[3 * sw + 2]; }
            else faceN8(P, T[3 * t], T[3 * t + 1], T[3 * t + 2], pn);
            for (let a = 0; a < 3; a++) {
              const val = pn[a] + rn[a][on];
              if (val < -127 || val > 127) throw new Geo2Error("GEO2: normal outside int8");
              N[3 * w + a] = val;
            }
            on++;
          }
          kv[w] = 1; lastv = w;
        }
      }
    }
    meshes.push({ nv, nt, flags, P, N, UV, T });
  }
  return { qUm: h[2], uvUnits: h[3], meshes };
}
