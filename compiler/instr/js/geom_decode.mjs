// INSTR-4: browser-portable decoder of GEOM / GMAT / HGRD chunks (port of compiler/instr/geom.py and hgrd in
// compiler/instr/geom_l0.py; research/places/instr4/DESIGN_NOTES.md section 3). No node imports.
//   decodeGeom(u8)   -> {qUm, uvUnits, meshes: [{nv, nt, flags, P: Float64Array(3nv) integer units, N: Int8 values in a
//                        Float64Array(3nv) or null, UV: Float64Array(2nv) integer units or null, T: Uint32Array(3nt)}]}
//   decodeNames(u8)  -> [material names] (GMAT: canonical JSON list, UTF-8)
//   toThree(mesh, qUm, uvUnits) -> {position Float32 (three frame, metres from the tile origin), normal Float32 | null,
//                        uv Float32 | null, index Uint32}
// Every prediction repeats the Python operation order exactly (integers, or IEEE float64 rounded with floor(x + 0.5)).
export class GeomError extends Error { constructor(m) { super(m); this.name = "GeomError"; } }
const MAX_SAFE = 2 ** 53 - 1, BARY_MAX = 1000;

function readU(b, pos, end) {
  let v = 0, mul = 1, c, n = 0;
  do {
    if (pos.i >= end) throw new GeomError("varint truncated");
    c = b[pos.i++]; n++; v += (c & 0x7f) * mul; mul *= 128;
  } while (c & 0x80);
  if (n > 1 && c === 0) throw new GeomError("non-canonical varint");
  if (n > 8 || v > MAX_SAFE) throw new GeomError("varint too long");
  return v;
}
function uvarints(b, s, e, count) {
  const out = new Float64Array(count), pos = { i: s };
  for (let k = 0; k < count; k++) out[k] = readU(b, pos, e);
  if (pos.i !== e) throw new GeomError("varint stream length");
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
  if (n > 1 << 20) throw new GeomError("too many streams");
  for (let k = 0; k < n; k++) meta.push([readU(b, pos, e), readU(b, pos, e), readU(b, pos, e)]);
  const out = [];
  let i = pos.i;
  for (const [t, c, ln] of meta) { if (i + ln > e) throw new GeomError("stream truncated"); out.push({ t, c, s: i, e: i + ln }); i += ln; }
  if (i !== e) throw new GeomError("trailing bytes");
  return out;
}

// context per new vertex (geom.py context): intro triangle, A, B (known corners), C (neighbour across edge A-B)
function context(T, nv) {
  const intro = new Int32Array(nv).fill(-1), A = new Int32Array(nv).fill(-1), B = new Int32Array(nv).fill(-1), C = new Int32Array(nv).fill(-1);
  const edge = new Map();
  let nxt = 0;
  const nt = T.length / 3;
  for (let j = 0; j < nt; j++) {
    const t0 = T[3 * j], t1 = T[3 * j + 1], t2 = T[3 * j + 2], tri = [t0, t1, t2];
    for (let k = 0; k < 3; k++) {
      const v = tri[k];
      if (v !== nxt) continue;
      const o1 = tri[(k + 1) % 3], o2 = tri[(k + 2) % 3];
      intro[v] = j;
      if (o1 < v && o2 < v) {
        A[v] = o1; B[v] = o2;
        const key = o1 < o2 ? o1 * 4294967296 + o2 : o2 * 4294967296 + o1;
        const c = edge.get(key);
        C[v] = c === undefined ? -1 : c;
      } else if (o1 < v) A[v] = o1;
      else if (o2 < v) A[v] = o2;
      nxt++;
    }
    for (const [p, q, r] of [[t0, t1, t2], [t1, t2, t0], [t2, t0, t1]]) {
      const key = p < q ? p * 4294967296 + q : q * 4294967296 + p;
      if (!edge.has(key)) edge.set(key, r);
    }
  }
  if (nxt !== nv) throw new GeomError("triangles not in first-use order");
  return { intro, A, B, C };
}

function facePred(P, T, j, out, o) {
  const a = T[3 * j], b = T[3 * j + 1], c = T[3 * j + 2];
  const e1x = P[3 * b] - P[3 * a], e1y = P[3 * b + 1] - P[3 * a + 1], e1z = P[3 * b + 2] - P[3 * a + 2];
  const e2x = P[3 * c] - P[3 * a], e2y = P[3 * c + 1] - P[3 * a + 1], e2z = P[3 * c + 2] - P[3 * a + 2];
  const cx = e1y * e2z - e1z * e2y, cy = e1z * e2x - e1x * e2z, cz = e1x * e2y - e1y * e2x;
  const ln = Math.sqrt(cx * cx + cy * cy + cz * cz);
  if (ln > 0) { out[o] = Math.floor(127 * (cx / ln) + 0.5); out[o + 1] = Math.floor(127 * (cy / ln) + 0.5); out[o + 2] = Math.floor(127 * (cz / ln) + 0.5); }
  else { out[o] = 0; out[o + 1] = 0; out[o + 2] = 0; }
}

function decodeMesh(b, s, e) {
  const st = streams(b, s, e), tags = st.map((x) => x.t);
  if (tags.length < 5 || tags.slice(0, 5).join() !== "1,2,3,4,5") throw new GeomError("GEOM mesh: unexpected streams");
  const h = uvarints(b, st[0].s, st[0].e, 3), nv = h[0], nt = h[1], flags = h[2];
  const want = [1, 2, 3, 4, 5].concat(flags & 1 ? [6, 7, 8] : [], flags & 2 ? [9, 10] : []);
  if (flags & ~3 || tags.join() !== want.join()) throw new GeomError("GEOM mesh: streams do not match the flags");
  const code = uvarints(b, st[1].s, st[1].e, 3 * nt), T = new Uint32Array(3 * nt);
  let seen = 0;
  for (let i = 0; i < 3 * nt; i++) {
    const c = code[i];
    const v = c === 0 ? seen++ : seen - c;
    if (v < 0) throw new GeomError("GEOM mesh: index codes invalid");
    T[i] = v;
  }
  if (seen !== nv) throw new GeomError("GEOM mesh: index codes invalid");
  const { intro, A, B, C } = context(T, nv);
  const rp = [2, 3, 4].map((k) => svarints(b, st[k].s, st[k].e, nv)), P = new Float64Array(3 * nv);
  for (let v = 0; v < nv; v++) for (let k = 0; k < 3; k++) {
    let p;
    if (C[v] >= 0) p = P[3 * A[v] + k] + P[3 * B[v] + k] - P[3 * C[v] + k];
    else if (A[v] >= 0) p = P[3 * A[v] + k];
    else p = v ? P[3 * (v - 1) + k] : 0;
    P[3 * v + k] = p + rp[k][v];
    if (!(Math.abs(P[3 * v + k]) <= MAX_SAFE)) throw new GeomError("GEOM mesh: position out of range");
  }
  let N = null, UV = null, i = 5;
  if (flags & 1) {
    const rn = [5, 6, 7].map((k) => svarints(b, st[k].s, st[k].e, nv));
    N = new Float64Array(3 * nv);
    for (let v = 0; v < nv; v++) {
      facePred(P, T, intro[v], N, 3 * v);
      for (let k = 0; k < 3; k++) { N[3 * v + k] += rn[k][v]; if (N[3 * v + k] < -127 || N[3 * v + k] > 127) throw new GeomError("GEOM mesh: normal outside int8"); }
    }
    i = 8;
  }
  if (flags & 2) {
    const ru = [i, i + 1].map((k) => svarints(b, st[k].s, st[k].e, nv));
    UV = new Float64Array(2 * nv);
    for (let v = 0; v < nv; v++) {
      let pu, pv, done = false;
      const a = A[v], c = C[v];
      if (c >= 0) {
        const bb = B[v];
        const ax = P[3 * a], ay = P[3 * a + 1], az = P[3 * a + 2];
        const e1 = [P[3 * bb] - ax, P[3 * bb + 1] - ay, P[3 * bb + 2] - az], e2 = [P[3 * c] - ax, P[3 * c + 1] - ay, P[3 * c + 2] - az];
        const n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
        let ax_ = 0;
        if (Math.abs(n[1]) > Math.abs(n[ax_])) ax_ = 1;
        if (Math.abs(n[2]) > Math.abs(n[ax_])) ax_ = 2;
        const i0 = ax_ === 0 ? 1 : 0, i1 = ax_ === 2 ? 1 : 2;
        const A0 = P[3 * a + i0], A1 = P[3 * a + i1];
        const bx = P[3 * bb + i0] - A0, by = P[3 * bb + i1] - A1, cx = P[3 * c + i0] - A0, cy = P[3 * c + i1] - A1;
        const px = P[3 * v + i0] - A0, py = P[3 * v + i1] - A1;
        const den = bx * cy - cx * by;
        if (den !== 0) {
          const lb = (px * cy - cx * py) / den, lc = (bx * py - px * by) / den;
          if (Math.abs(lb) <= BARY_MAX && Math.abs(lc) <= BARY_MAX) {
            const ua = UV[2 * a], va = UV[2 * a + 1];
            pu = Math.floor(ua + lb * (UV[2 * bb] - ua) + lc * (UV[2 * c] - ua) + 0.5);
            pv = Math.floor(va + lb * (UV[2 * bb + 1] - va) + lc * (UV[2 * c + 1] - va) + 0.5);
            done = true;
          }
        }
      }
      if (!done) {
        if (a >= 0) { pu = UV[2 * a]; pv = UV[2 * a + 1]; }
        else if (v) { pu = UV[2 * v - 2]; pv = UV[2 * v - 1]; }
        else { pu = 0; pv = 0; }
      }
      UV[2 * v] = pu + ru[0][v]; UV[2 * v + 1] = pv + ru[1][v];
      if (!(Math.abs(UV[2 * v]) <= MAX_SAFE && Math.abs(UV[2 * v + 1]) <= MAX_SAFE)) throw new GeomError("GEOM mesh: uv out of range");
    }
  }
  return { nv, nt, flags, P, N, UV, T };
}

export function decodeGeom(u8) {
  const st = streams(u8);
  if (!st.length || st[0].t !== 1) throw new GeomError("GEOM: header stream missing");
  const h = uvarints(u8, st[0].s, st[0].e, 3), n = h[0];
  if (st.length !== n + 1 || st.some((x, k) => x.t !== k + 1 || (k && x.c !== 1))) throw new GeomError("GEOM: mesh streams do not match the header");
  if (!(h[1] > 0) || !(h[2] > 0)) throw new GeomError("GEOM: bad quanta");
  return { qUm: h[1], uvUnits: h[2], meshes: st.slice(1).map((x) => decodeMesh(u8, x.s, x.e)) };
}

export function decodeNames(u8) {
  const v = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(u8));
  if (!Array.isArray(v) || !v.every((x) => typeof x === "string" && x.length > 0 && x.length < 200)) throw new GeomError("GMAT: not a list of names");
  return v;
}

// level (east, north, up) integer units -> three.js (x, y, z) = (east, up, -north) metres from the tile origin
export function toThree(m, qUm, uvUnits) {
  const s = qUm / 1e6, nv = m.nv, position = new Float32Array(3 * nv);
  for (let v = 0; v < nv; v++) {
    position[3 * v] = m.P[3 * v] * s; position[3 * v + 1] = m.P[3 * v + 2] * s; position[3 * v + 2] = -m.P[3 * v + 1] * s;
  }
  let normal = null, uv = null;
  if (m.N) {
    normal = new Float32Array(3 * nv);
    for (let v = 0; v < nv; v++) { normal[3 * v] = m.N[3 * v] / 127; normal[3 * v + 1] = m.N[3 * v + 2] / 127; normal[3 * v + 2] = -m.N[3 * v + 1] / 127; }
  }
  if (m.UV) { uv = new Float32Array(2 * nv); for (let k = 0; k < 2 * nv; k++) uv[k] = m.UV[k] / uvUnits; }
  return { position, normal, uv, index: m.T };
}

// GPU arrays of one decoded mesh, the baked tiles' own layout (gltf.write_tile): positions Uint16 x4 on ONE uniform step
// per mesh (mesh.position = origin + lo, mesh.scale = step), normals the decoded int8 values (identical to the baked tile),
// uv Float32 (as the baked tile), index Uint16 when nv <= 65535. err.dP_m = max |quantised - decoded| in metres.
export const QMAX = 65535;
export function gpuMesh(m, qUm, uvUnits, frame) {
  const s = qUm / 1e6, nv = m.nv, lo = frame?.lo ?? [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  const X = new Float64Array(3 * nv);                     // three frame metres (float64, exact from the integers)
  for (let v = 0; v < nv; v++) {
    X[3 * v] = m.P[3 * v] * s; X[3 * v + 1] = m.P[3 * v + 2] * s; X[3 * v + 2] = -m.P[3 * v + 1] * s;
    if (!frame) for (let a = 0; a < 3; a++) { const x = X[3 * v + a]; if (x < lo[a]) lo[a] = x; if (x > hi[a]) hi[a] = x; }
  }
  const step = frame?.step ?? Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 1e-3) / QMAX;
  const pos = new Uint16Array(4 * nv);
  let dP = 0;
  for (let v = 0; v < nv; v++) for (let a = 0; a < 3; a++) {
    const q = Math.min(QMAX, Math.max(0, Math.round((X[3 * v + a] - lo[a]) / step)));
    pos[4 * v + a] = q;
    dP = Math.max(dP, Math.abs(Math.fround(q * step + lo[a]) - X[3 * v + a]));
  }
  let nrm = null, uv = null;
  if (m.N) {
    nrm = new Int8Array(4 * nv);
    for (let v = 0; v < nv; v++) { nrm[4 * v] = m.N[3 * v]; nrm[4 * v + 1] = m.N[3 * v + 2]; nrm[4 * v + 2] = -m.N[3 * v + 1]; }
  }
  if (m.UV) { uv = new Float32Array(2 * nv); for (let k = 0; k < 2 * nv; k++) uv[k] = m.UV[k] / uvUnits; }
  const index = nv <= QMAX ? Uint16Array.from(m.T) : m.T;
  const bytes = pos.byteLength + (nrm ? nrm.byteLength : 0) + (uv ? uv.byteLength : 0) + index.byteLength;
  return { ...(frame && {source:X}), lo, step, pos, nrm, uv, index, nv, nt: m.nt, bytes, err: { dP_m: dP } };
}
