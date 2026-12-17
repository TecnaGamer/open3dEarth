// INSTR-2 reader-side facade expander (research/places/instr2/DESIGN_NOTES.md).
//
// A line-by-line port of the BeamNG adapter's EMISSION code (compiler/adapters/beamng/facade.py, style o3e-facade@1):
// Facades._build with supplied=False (the generator's own path: records are already admitted by the generator, so the
// reader runs no ground / lane / mass probe), _emit and every element builder, _wall_pieces, _lift/_affine, the
// rest-wall / steep-roof soups of _building, Region, Segment and _chain_phase, Out.quad/box/_emit, and the material
// library's renaming (matlib.LibOut: per-building wall/roof names, stone cells -> planar UV). Pure ES module, no
// dependencies; works in node and in the browser.
//
// Input per building (what an instruction file carries):
//   layout   : the o3e-facade-layout@1 record (FACD chunk)
//   segs     : [{n: [x, y], d, src: Float64Array(9 * ntri)}] wall segments in the generator's order (record walls[i]
//              <-> segs[i]); src = the segment's released triangles (BSHL chunk); n, d may come from the record's plane
//   restWall, restRoof : Float64Array(9 * k) non-wall / steep-roof released triangles of the building (BSHL chunk)
//   mats     : {palette: library material name | null}; roof: name | null | undefined (FMAT chunk)
// Output: Map material name -> {P, N, UV, T} (plain arrays; UV before the library's uv_scale, as Out.m holds them).
// The rule is pinned by facade_tables.json (sha256 checked by the caller) and style_version o3e-facade@1.

let TB = null;
export function setTables(t) {
  if (!t || t.kind !== "o3e-facade-tables@1") throw new Error("facade tables: wrong kind");
  TB = t;
}

// Oracle only. Resolve functions at call time so already-imported rules see the
// selected implementation. Validate the entire replacement before installing it.
let M = Math;
let stubElements = false;
export function setStub(enabled) { stubElements = enabled === true; }
// Oracle diagnostics only. Select element writes before even an empty material
// can be inserted. Walls (including cuts and fills) and soups bypass quad.
let elementFilter = null;
export function setElementFilter(filter) { elementFilter = filter; }
export function setMath(fns) {
  if (fns === null) { M = Math; return; }
  for (const key of ["sin", "cos", "atan2", "hypot", "sqrt"])
    if (typeof fns?.[key] !== "function") throw new TypeError("facade math: missing " + key);
  M = fns;
}
const square = x => x * x;

// ---- Python semantics helpers ------------------------------------------------------------------------------------------
function truthy(x) {
  if (x === null || x === undefined || x === false || x === 0 || x === "") return false;
  if (Array.isArray(x)) return x.length > 0;
  if (typeof x === "object") return Object.keys(x).length > 0;
  return true;
}
function get(o, k, dflt) { return Object.prototype.hasOwnProperty.call(o, k) ? o[k] : dflt; }
function pyRound(x) {               // Python round(float) -> int: half to even
  const f = Math.floor(x), d = x - f;
  if (d > 0.5) return f + 1;
  if (d < 0.5) return f;
  return (f % 2 === 0) ? f : f + 1;
}
function linspace(a, b, n) {        // numpy.linspace(a, b, n): i * step + a, last = b
  const out = new Array(n), step = (b - a) / (n - 1);
  for (let i = 0; i < n; i++) out[i] = i * step + a;
  if (n > 1) out[n - 1] = b;
  return out;
}
function cmpTuple(x, y) {
  for (let i = 0; i < Math.min(x.length, y.length); i++) { if (x[i] < y[i]) return -1; if (x[i] > y[i]) return 1; }
  return x.length - y.length;
}

// ---- 2D geometry (facade.py "2D geometry") ---------------------------------------------------------------------------
function clip(poly, axis, val, keepGe) {
  const out = [], n = poly.length;
  for (let i = 0; i < n; i++) {
    const a = poly[i], b = poly[(i + 1) % n];
    const ia = keepGe ? a[axis] >= val : a[axis] <= val;
    const ib = keepGe ? b[axis] >= val : b[axis] <= val;
    if (ia) out.push(a);
    if (ia !== ib) {
      const t = (val - a[axis]) / (b[axis] - a[axis]);
      out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);
    }
  }
  return out;
}
function area(poly) {
  let s = 0.0;
  for (let i = 0; i < poly.length; i++) {
    const p = poly[i], q = poly[(i + 1) % poly.length];
    s += p[0] * q[1] - q[0] * p[1];
  }
  return 0.5 * s;
}
function clipRect(poly, u0, u1, v0, v1) {
  for (const [axis, val, ge] of [[0, u0, true], [0, u1, false], [1, v0, true], [1, v1, false]]) {
    if (poly.length < 3) return [];
    poly = clip(poly, axis, val, ge);
  }
  return poly.length >= 3 ? poly : [];
}
function lineHits(tri, axis, val) {
  const o = 1 - axis, pts = [];
  for (let i = 0; i < 3; i++) {
    const a = tri[i], b = tri[(i + 1) % 3];
    const da = a[axis] - val, db = b[axis] - val;
    if (da === 0.0) pts.push(a[o]);
    if ((da < 0 && 0 < db) || (db < 0 && 0 < da)) {
      const t = da / (da - db);
      pts.push(a[o] + t * (b[o] - a[o]));
    }
  }
  return pts.length ? [Math.min(...pts), Math.max(...pts)] : null;
}
function merge(iv, tol = 1e-4) {
  iv = iv.map((x) => [x[0], x[1]]).sort(cmpTuple);
  const out = [];
  for (const [a, b] of iv) {
    if (out.length && a <= out[out.length - 1][1] + tol) out[out.length - 1][1] = Math.max(out[out.length - 1][1], b);
    else out.push([a, b]);
  }
  return out;
}

class Region {
  constructor(tri2) {                // tri2: array of [[u,v],[u,v],[u,v]]
    this.t = [];
    for (const t of tri2) {
      const a = (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1]);
      const tt = a < 0 ? [t[2], t[1], t[0]] : t;
      if (Math.abs(a) > 1e-9) this.t.push(tt);
    }
    const m = this.t.length;
    this.lo = new Array(m); this.hi = new Array(m);
    let u0 = Infinity, v0 = Infinity, u1 = -Infinity, v1 = -Infinity;
    for (let i = 0; i < m; i++) {
      const t = this.t[i];
      const lo = [Math.min(t[0][0], t[1][0], t[2][0]), Math.min(t[0][1], t[1][1], t[2][1])];
      const hi = [Math.max(t[0][0], t[1][0], t[2][0]), Math.max(t[0][1], t[1][1], t[2][1])];
      this.lo[i] = lo; this.hi[i] = hi;
      u0 = Math.min(u0, lo[0]); v0 = Math.min(v0, lo[1]); u1 = Math.max(u1, hi[0]); v1 = Math.max(v1, hi[1]);
    }
    if (m) { this.u0 = u0; this.v0 = v0; this.u1 = u1; this.v1 = v1; } else { this.u0 = this.v0 = this.u1 = this.v1 = 0.0; }
  }
  containsAll(pts, eps = 1e-7) {
    for (const p of pts) {
      let ok = false;
      for (const [a, b, c] of this.t) {
        const s1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);
        const s2 = (c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0]);
        const s3 = (a[0] - c[0]) * (p[1] - c[1]) - (a[1] - c[1]) * (p[0] - c[0]);
        if (s1 >= -eps && s2 >= -eps && s3 >= -eps) { ok = true; break; }
      }
      if (!ok) return false;
    }
    return true;
  }
  rectInside(u0, u1, v0, v1) {
    if (u1 <= u0 || v1 <= v0) return false;
    const A = (u1 - u0) * (v1 - v0);
    let s = 0.0;
    for (let i = 0; i < this.t.length; i++) {
      const lo = this.lo[i], hi = this.hi[i];
      if (!(lo[0] < u1 && hi[0] > u0 && lo[1] < v1 && hi[1] > v0)) continue;
      const p = clipRect(this.t[i].slice(), u0, u1, v0, v1);
      if (p.length) s += area(p);
    }
    if (Math.abs(s - A) > 1e-6 * Math.max(A, 1.0)) return false;
    const g = [0.0, 0.25, 0.5, 0.75, 1.0], pts = [];
    for (const gv of g) for (const gu of g)
      pts.push([u0 + (u1 - u0) * (0.001 + 0.998 * gu), v0 + (v1 - v0) * (0.001 + 0.998 * gv)]);
    return this.containsAll(pts);
  }
  hline(v) {
    const iv = [];
    for (let i = 0; i < this.t.length; i++) {
      if (!(this.lo[i][1] <= v && this.hi[i][1] >= v)) continue;
      const h = lineHits(this.t[i], 1, v);
      if (h) iv.push(h);
    }
    return merge(iv);
  }
  bandSpans(v0, v1, minLen = 0.3) {
    if (v1 <= v0) return [];
    const sets = [v0 + 1e-4, 0.5 * (v0 + v1), v1 - 1e-4].map((v) => this.hline(v));
    let cur = sets[0];
    for (const s of sets.slice(1)) {
      const nx = [];
      for (const [a, b] of cur) for (const [c, d] of s) if (Math.min(b, d) > Math.max(a, c)) nx.push([Math.max(a, c), Math.min(b, d)]);
      cur = nx;
    }
    return cur.filter(([a, b]) => b - a >= minLen && this.rectInside(a, b, v0, v1));
  }
}

class Segment {
  constructor(n, d, src9) {          // src9: Float64Array 9 * ntri (x,y,z per corner)
    this.n = [n[0], n[1]];
    this.r = [-n[1], n[0]];
    this.o = [this.n[0] * d, this.n[1] * d];
    this.d = d;
    this.phase = 0.0;
    const m = src9.length / 9, src = [], tri2 = [];
    let umin = Infinity, umax = -Infinity, vmin = Infinity, vmax = -Infinity;
    for (let i = 0; i < m; i++) {
      let s = [0, 1, 2].map((k) => [src9[9 * i + 3 * k], src9[9 * i + 3 * k + 1], src9[9 * i + 3 * k + 2]]);
      let t = s.map((p) => [(p[0] - this.o[0]) * this.r[0] + (p[1] - this.o[1]) * this.r[1], p[2]]);
      for (const q of t) { umin = Math.min(umin, q[0]); umax = Math.max(umax, q[0]); }
      const a = (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1]);
      if (a < 0) { t = [t[2], t[1], t[0]]; s = [s[2], s[1], s[0]]; }
      if (Math.abs(a) > 1e-9) {
        src.push(s); tri2.push(t);
        for (const p of s) { vmin = Math.min(vmin, p[2]); vmax = Math.max(vmax, p[2]); }
      }
    }
    this.src = src; this.tri2 = tri2;
    this.region = new Region(tri2);
    this._aff = new Map();
    this.u0 = umin; this.u1 = umax; this.v0 = vmin; this.v1 = vmax;
    this.length = this.u1 - this.u0;
  }
  world(u, v, w) { return [this.o[0] + u * this.r[0] + w * this.n[0], this.o[1] + u * this.r[1] + w * this.n[1], v]; }
  worldN(a, b, c) { return [a * this.r[0] + c * this.n[0], a * this.r[1] + c * this.n[1], b]; }
}

function solve3(A, B) {              // A (3x3) X = B (3x3), LU with partial pivoting (as LAPACK dgesv)
  const a = A.map((r) => r.slice()), b = B.map((r) => r.slice()), piv = [0, 1, 2];
  for (let j = 0; j < 3; j++) {
    let p = j;
    for (let i = j + 1; i < 3; i++) if (Math.abs(a[i][j]) > Math.abs(a[p][j])) p = i;
    if (p !== j) { [a[p], a[j]] = [a[j], a[p]]; [b[p], b[j]] = [b[j], b[p]]; }
    const r = 1.0 / a[j][j];
    for (let i = j + 1; i < 3; i++) {
      a[i][j] *= r;
      for (let k = j + 1; k < 3; k++) a[i][k] -= a[i][j] * a[j][k];
    }
  }
  for (let c = 0; c < 3; c++) {
    for (let i = 1; i < 3; i++) for (let k = 0; k < i; k++) b[i][c] -= a[i][k] * b[k][c];
    for (let i = 2; i >= 0; i--) {
      b[i][c] /= a[i][i];
      for (let k = 0; k < i; k++) b[k][c] -= a[k][i] * b[i][c];
    }
  }
  return b;
}
function affine(seg, ti) {            // M with xyz = (u, v, 1) @ M on source triangle ti
  if (!seg._aff.has(ti)) {
    const uv = seg.tri2[ti].map((p) => [p[0], p[1], 1.0]);
    seg._aff.set(ti, solve3(uv, seg.src[ti]));
  }
  return seg._aff.get(ti);
}
function applyAff(M, u, v) {
  return [u * M[0][0] + v * M[1][0] + M[2][0], u * M[0][1] + v * M[1][1] + M[2][1], u * M[0][2] + v * M[1][2] + M[2][2]];
}

function chainPhase(segs, tol = 0.1) {
  const ends = segs.map((s) => [s.u0, s.u1].map((u) => [s.o[0] + u * s.r[0], s.o[1] + u * s.r[1]]));
  const meets = (i, j) => {
    const a = segs[i], b = segs[j];
    return M.hypot(ends[i][1][0] - ends[j][0][0], ends[i][1][1] - ends[j][0][1]) <= tol &&
      Math.min(a.v1, b.v1) > Math.max(a.v0, b.v0);
  };
  const done = segs.map(() => false);
  for (let first = 0; first < segs.length; first++) {
    if (done[first]) continue;
    done[first] = true;
    const todo = [first];
    while (todo.length) {
      const i = todo.pop();
      for (let j = 0; j < segs.length; j++) {
        if (done[j]) continue;
        if (meets(i, j)) segs[j].phase = segs[i].phase + segs[i].u1 - segs[j].u0;
        else if (meets(j, i)) segs[j].phase = segs[i].phase + segs[i].u0 - segs[j].u1;
        else continue;
        done[j] = true;
        todo.push(j);
      }
    }
  }
}

// ---- cells, arches, plans --------------------------------------------------------------------------------------------
function cell(name) {
  const c = TB.cells[name];
  if (!c) throw new Error(`facade tables: unknown cell ${name}`);
  const [s0, t0, s1, t1] = c;
  return [[s0, t0], [s1, t0], [s1, t1], [s0, t1]];
}
function cellMap(name, a, c, v0, v1, pts) {
  const [s0, t0, s1, t1] = TB.cells[name];
  return pts.map((p) => [s0 + (p[0] - a) / (c - a) * (s1 - s0), t0 + (p[1] - v0) / (v1 - v0) * (t1 - t0)]);
}
function archGeom(a, c, v1, rise) {
  const h = 0.5 * (c - a), uc = 0.5 * (a + c);
  const R = (h * h + rise * rise) / (2.0 * rise);
  const cy = v1 - R, vs = v1 - rise;
  const ta = M.atan2(vs - cy, h);
  const nh = Math.max(2, Math.trunc(Math.ceil((0.5 * Math.PI - ta) / (Math.PI / 12) - 1e-9)));
  const th = [];
  for (let i = 0; i < 2 * nh + 1; i++) th.push(Math.PI - ta - (Math.PI - 2 * ta) * i / (2 * nh));
  return [uc, cy, R, vs, th];
}
function arc(uc, cy, R, th) { return th.map((t) => [uc + R * M.cos(t), cy + R * M.sin(t)]); }
function spandrels(e) {
  const [a, c] = e.u, [v0, v1] = e.v;
  const [uc, cy, R, , th] = archGeom(a, c, v1, e.arch.rise);
  const P = arc(uc, cy, R, th), m = Math.trunc(P.length / 2);
  return [[[a, v1], ...P.slice(0, m + 1)], [[c, v1], ...P.slice(m)]];
}
function archOutline(a, c, v0, v1, rise) {
  const [uc, cy, R, , th] = archGeom(a, c, v1, rise);
  return [[a, v0], [c, v0], ...arc(uc, cy, R, th).reverse()];
}
function planPts(u0, u1, d, shape, n = 8) {
  if (shape === "box") return [[u0, 0.0], [u0, d], [u1, d], [u1, 0.0]];
  if (shape === "canted") return [[u0, 0.0], [u0 + d, d], [u1 - d, d], [u1, 0.0]];
  const uc = 0.5 * (u0 + u1), h = 0.5 * (u1 - u0), out = [];
  for (let i = 0; i < n + 1; i++) out.push([uc - h * M.cos(Math.PI * i / n), d * M.sin(Math.PI * i / n)]);
  return out;
}
function edges(plan) {
  const out = [];
  for (let i = 0; i < plan.length - 1; i++) {
    const p = plan[i], q = plan[i + 1];
    const L = M.hypot(q[0] - p[0], q[1] - p[1]);
    if (L < 1e-6) continue;
    const t = [(q[0] - p[0]) / L, (q[1] - p[1]) / L];
    out.push([p, t, [-t[1], t[0]], L]);
  }
  return out;
}
const opening = (e) => [e.u[0], e.u[1], e.v[0], e.v[1]];
function zoneMat(zones, v, wtype) {
  for (const z of zones || []) if (z.v[0] <= v && v < z.v[1]) return z.material;
  return wtype;
}
function spanMat(spans, u, wtype) {
  for (const s of spans || []) if (s.u[0] <= u && u < s.u[1]) return s.material;
  return wtype;
}
const wallMat = (name) => TB.const.WALL_PREFIX + name;
function wallRep(name) {
  const r = TB.wall_repeat[name];
  if (!r) throw new Error(`facade tables: unknown wall material ${name}`);
  return r;
}

// R2-5n §4. One observer per expansion. The callback owns its snapshots, never
// references into the output. Index order is checked separately against Out.m.
const NONE = 0xffffffff;
const ETYPE = {window: 1, balcony_door: 2, door: 3, shop: 4, shop_door: 5, portal: 6,
  column: 7, balconette: 8, console: 9, balcony: 10, oriel: 11, stoop: 12,
  shutter: 13, cornice: 14, band: 15, awning: 16};

class Trace {
  constructor(tap) {
    this.tap = tap;
    this.names = new WeakMap();
  }
  context(seg, wall = NONE, elem = NONE, etype = 0) {
    this.seg = seg;
    this.wall = wall;
    this.elem = elem;
    this.etype = etype;
    this.mark(0);
  }
  mark(part, sub = 0) {
    this.part = part;
    this.sub = sub;
  }
  record(d, start, kind = 0) {
    if (this.tap === null) return;
    const {etype, part, sub, seg, wall, elem} = this;
    this.tap({kind, etype, part, sub, seg, wall, elem, nv: d.nv - start, name: this.names.get(d),
      P: new Float64Array(d.P.slice(3 * start)), N: new Float64Array(d.N.slice(3 * start)),
      UV: new Float64Array(d.UV.slice(2 * start))});
  }
}

// ---- Out (+ the material library's renaming, matlib.LibOut) ----------------------------------------------------------
class Out {
  constructor(mats, roof, tap) {
    this.m = new Map();
    this.mats = mats || null;          // null: plain facade.Out (no library)
    this.roof = roof;
    this.filter = elementFilter;
    this.trace = tap === null && !this.filter ? null : new Trace(tap);
  }
  rename(key) {
    if (this.mats === null || key.startsWith(TB.const.LIB_PREFIX)) return key;
    if (key.startsWith(TB.const.WALL_PREFIX)) {
      const v = this.mats[key.slice(TB.const.WALL_PREFIX.length)];
      return v || key;
    }
    if (key === TB.const.MAT_ROOF) return this.roof || key;
    return key;
  }
  get(key) {
    const k = this.rename(key);
    let d = this.m.get(k);
    if (!d) {
      d = { P: [], N: [], UV: [], T: [], nv: 0 };
      this.m.set(k, d);
      this.trace?.names.set(d, k);
    }
    return d;
  }
  quad(mat, seg, pts, nrm, uv, twoSided = false) {
    if (this.filter && !this.filter(this.trace.part, this.trace.sub)) return;
    const [u0, v0, w0] = pts[0], [u1, v1, w1] = pts[1], [u2, v2, w2] = pts[2];
    const e1 = [u1 - u0, v1 - v0, w1 - w0], e2 = [u2 - u0, v2 - v0, w2 - w0];
    const cr = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    if (cr[0] * nrm[0] + cr[1] * nrm[1] + cr[2] * nrm[2] < 0) { pts = pts.slice().reverse(); uv = uv.slice().reverse(); }
    this._emit(mat, seg, pts, nrm, uv);
    if (twoSided) this._emit(mat, seg, pts.slice().reverse(), nrm.map((x) => -x), uv.slice().reverse());
  }
  _emit(mat, seg, pts, nrm, uv) {
    if (mat === TB.const.MAT_DETAIL && this.mats !== null) {      // LibOut: stone cells -> library stone, planar UV
      const c = stoneCell(uv);
      if (c !== null) {
        uv = planar(pts, nrm, TB.stone_repeat);
        return this._emitRaw(TB.const.LIB_PREFIX + "stone_" + c.slice("solid_".length), seg, pts, nrm, uv);
      }
    }
    return this._emitRaw(mat, seg, pts, nrm, uv);
  }
  _emitRaw(mat, seg, pts, nrm, uv) {
    const d = this.get(mat), b = d.nv;
    for (const p of pts) { const w = seg.world(p[0], p[1], p[2]); d.P.push(w[0], w[1], w[2]); }
    const nw = seg.worldN(nrm[0], nrm[1], nrm[2]);
    for (let i = 0; i < pts.length; i++) { d.N.push(nw[0], nw[1], nw[2]); d.UV.push(uv[i][0], uv[i][1]); }
    d.nv += pts.length;
    for (let k = 1; k < pts.length - 1; k++) d.T.push(b, b + k, b + k + 1);
    this.trace?.record(d, b);
  }
  box(mat, seg, u0, u1, v0, v1, w0, w1, faces = "ftblr", uv = null) {
    uv = uv || [[0, 0], [1, 0], [1, 1], [0, 1]];
    if (faces.includes("f")) this.quad(mat, seg, [[u0, v0, w1], [u1, v0, w1], [u1, v1, w1], [u0, v1, w1]], [0, 0, 1], uv);
    if (faces.includes("t")) this.quad(mat, seg, [[u0, v1, w1], [u1, v1, w1], [u1, v1, w0], [u0, v1, w0]], [0, 1, 0], uv);
    if (faces.includes("b")) this.quad(mat, seg, [[u0, v0, w0], [u1, v0, w0], [u1, v0, w1], [u0, v0, w1]], [0, -1, 0], uv);
    if (faces.includes("l")) this.quad(mat, seg, [[u0, v0, w0], [u0, v0, w1], [u0, v1, w1], [u0, v1, w0]], [-1, 0, 0], uv);
    if (faces.includes("r")) this.quad(mat, seg, [[u1, v0, w1], [u1, v0, w0], [u1, v1, w0], [u1, v1, w1]], [1, 0, 0], uv);
  }
  soup(mat, P, N, UV) {               // P, N: [x,y,z] per vertex (3 per triangle), UV: [s,t]
    const d = this.get(mat), b = d.nv;
    for (let i = 0; i < P.length; i++) {
      d.P.push(P[i][0], P[i][1], P[i][2]); d.N.push(N[i][0], N[i][1], N[i][2]); d.UV.push(UV[i][0], UV[i][1]);
    }
    for (let i = 0; i < P.length; i += 3) d.T.push(b + i, b + i + 1, b + i + 2);
    d.nv += P.length;
    this.trace?.record(d, b, 1);
  }
}
function stoneCell(uv) {
  if (!uv.length) return null;
  for (const [c, s0, t0, s1, t1] of TB.stone_boxes) {
    let ok = true;
    for (const [s, t] of uv) if (!(s >= s0 && s <= s1 && t >= t0 && t <= t1)) { ok = false; break; }
    if (ok) return c;
  }
  return null;
}
function planar(coords, nrm, rep) {
  const n = nrm.map(Math.abs);
  let ax = 0;
  if (n[1] > n[ax]) ax = 1;
  if (n[2] > n[ax]) ax = 2;
  const keep = [[1, 2], [0, 2], [0, 1]][ax];
  return coords.map((c) => [c[keep[0]] / rep[0], c[keep[1]] / rep[1]]);
}

// ---- the builder (Facades._build, supplied=False, and what it calls) --------------------------------------------------
const MD = () => TB.const.MAT_DETAIL;

function matches(seg, wall) {
  const n = wall.plane.n;
  return n[0] * seg.n[0] + n[1] * seg.n[1] > TB.const.MATCH_COS && Math.abs(wall.plane.d - seg.d) < TB.const.PLANE_TOL &&
    wall.u[0] < seg.u1 && wall.u[1] > seg.u0;
}

class Builder {
  constructor(out) { this.out = out; this.rejected = 0; }

  build(segs, layout) {
    const OPEN = TB.const.OPENINGS;
    const wtype = layout.wall_material;
    if (!TB.wall_repeat[wtype]) throw new Error(`layout ${layout.feature_id}: unknown wall material ${wtype}`);
    const zones = truthy(layout.wall_zones) ? layout.wall_zones : null;
    const targets = new Map(), foreign = new Map(), spans = new Map();
    const push = (m, k, v) => { if (!m.has(k)) m.set(k, []); m.get(k).push(v); };
    const pick = (cs, w) => cs.reduce((best, i) => {
      const ki = Math.abs(segs[i].d - w.plane.d), kb = Math.abs(segs[best].d - w.plane.d);
      return (ki < kb || (ki === kb && i < best)) ? i : best;
    }, cs[0]);
    const trace = this.out.trace;
    let wall = -1;
    for (const w of layout.walls || []) {
      wall++;
      let elem = -1;
      const cand = [];
      segs.forEach((sg, i) => { if (matches(sg, w)) cand.push(i); });
      for (const sp of (w.spans || [])) {
        const um = 0.5 * (sp.u[0] + sp.u[1]);
        const cs = cand.filter((i) => segs[i].u0 - 1e-6 <= um && um <= segs[i].u1 + 1e-6);
        if (cs.length) push(spans, pick(cs, w), sp);
      }
      for (const e of w.elements) {
        elem++;
        const uc = 0.5 * (e.u[0] + e.u[1]);
        const cs = cand.filter((i) => segs[i].u0 - 1e-6 <= uc && uc <= segs[i].u1 + 1e-6);
        if (!cs.length) { this.rejected++; continue; }
        const best = pick(cs, w);
        push(targets, best, trace ? {e, wall, elem} : e);
        if (OPEN.includes(e.type)) for (const i of cand) if (i !== best) push(foreign, i, e);
      }
    }
    segs.forEach((seg, si) => {
      const holes = [], fills = [];
      for (const target of targets.get(si) || []) {
        const e = trace ? target.e : target;
        const op = OPEN.includes(e.type);
        if ((op || e.type === "oriel") &&
            !seg.region.rectInside(e.u[0] + 1e-3, e.u[1] - 1e-3, e.v[0] + 1e-3, e.v[1] - 1e-3)) { this.rejected++; continue; }
        const sp = spans.get(si);
        const wt = truthy(sp) ? spanMat(sp, 0.5 * (e.u[0] + e.u[1]), wtype) : wtype;
        trace?.context(si, target.wall, target.elem, ETYPE[e.type]);
        this.emit(seg, e, zones ? zoneMat(zones, 0.5 * (e.v[0] + e.v[1]), wt) : wt);
        if (op) {
          holes.push(opening(e));
          if (truthy(e.arch)) fills.push(...spandrels(e));
        }
      }
      const extra = (foreign.get(si) || []).map(opening);
      trace?.context(si);
      this.wallPieces(seg, holes, wtype, extra, zones, fills, spans.get(si));
    });
  }

  emit(seg, e, wtype) {
    if (stubElements) return;
    const o = this.out, t = e.type, [a, c] = e.u, [v0, v1] = e.v;
    const ar = truthy(e.arch) ? e.arch : null;
    if (t === "window" || t === "balcony_door") {
      const D = e.depth;
      this.reveals(seg, a, c, v0, v1, D, wtype, e.sill !== null && e.sill !== undefined, ar);
      this.out.trace?.mark(11, ar ? 1 : 0);
      if (e.frame.style === "modelled") this.frame(seg, a, c, v0, v1, D, e.frame, e.glass, ar);
      else if (ar) {
        const pts = archOutline(a, c, v0, v1, ar.rise).map(([u, v]) => [u, v, -D]);
        o.quad(MD(), seg, pts, [0, 0, 1], cellMap(e.glass, a, c, v0, v1, pts));
      } else o.quad(MD(), seg, [[a, v0, -D], [c, v0, -D], [c, v1, -D], [a, v1, -D]], [0, 0, 1], cell(e.glass));
      const s = e.sill;
      this.out.trace?.mark(13);
      if (truthy(s)) o.box(MD(), seg, a - s.over, c + s.over, v0 - s.h, v0, -D, s.out, "ftblr", cell(s.material));
      const li = e.lintel;
      if (truthy(li) && truthy(li.splay)) this.jackArch(seg, a - li.over, c + li.over, v1, v1 + li.h, li.out, li.splay, li.material);
      else if (truthy(li)) {
        o.trace?.mark(14);
        o.box(MD(), seg, a - li.over, c + li.over, v1, v1 + li.h, 0.0, li.out, "fblr", cell(li.material));
      }
      if (ar && truthy(ar.trim)) this.archivolt(seg, a, c, v1, ar.rise, ar.trim);
      if (ar && truthy(ar.key)) this.keystone(seg, 0.5 * (a + c), v1, ar.key);
      if (truthy(e.surround)) this.surround(seg, a, c, v0, v1, ar, e.surround);
      if (truthy(e.hood)) this.hood(seg, a, c, v1, e.hood);
    } else if (t === "door") {
      const D = e.depth;
      this.reveals(seg, a, c, v0, v1, D, wtype, false, ar);
      this.out.trace?.mark(11, ar ? 1 : 0);
      if (ar) {
        const pts = archOutline(a, c, v0, v1, ar.rise).map(([u, v]) => [u, v, -D]);
        o.quad(MD(), seg, pts, [0, 0, 1], cellMap(e.material, a, c, v0, v1, pts));
        if (truthy(ar.trim)) this.archivolt(seg, a, c, v1, ar.rise, ar.trim);
      } else if (truthy(e.transom)) {
        const tr = e.transom, vt = v1 - tr.h;
        o.quad(MD(), seg, [[a, v0, -D], [c, v0, -D], [c, vt, -D], [a, vt, -D]], [0, 0, 1], cell(e.material));
        o.quad(MD(), seg, [[a, vt, -D], [c, vt, -D], [c, v1, -D], [a, v1, -D]], [0, 0, 1], cell(tr.glass));
        this.out.trace?.mark(16);
        o.box(MD(), seg, a, c, vt - 0.04, vt + 0.04, -D, -D + 0.07, "ftb", cell(tr.material));
        const um = 0.5 * (a + c);
        o.box(MD(), seg, um - 0.025, um + 0.025, vt + 0.04, v1, -D, -D + 0.04, "flr", cell(tr.material));
      } else o.quad(MD(), seg, [[a, v0, -D], [c, v0, -D], [c, v1, -D], [a, v1, -D]], [0, 0, 1], cell(e.material));
      const h = e.head;
      this.out.trace?.mark(17);
      if (truthy(h)) o.box(MD(), seg, a - h.over, c + h.over, v1, v1 + h.h, 0.0, h.out, "ftblr", cell(h.material));
      const st = e.step;
      this.out.trace?.mark(18);
      if (truthy(st)) o.box(MD(), seg, a - st.over, c + st.over, v0, v0 + st.h, -D, st.out, "ftlr", cell(st.material));
    } else if (t === "shop" || t === "shop_door") {
      const D = e.depth, k = e.kick;
      this.reveals(seg, a, c, v0, v1, D, wtype, k !== null && k !== undefined, null);
      this.out.trace?.mark(11);
      if (truthy(e.frame)) this.frame(seg, a, c, v0, v1, D, e.frame, e.material, null);
      else o.quad(MD(), seg, [[a, v0, -D], [c, v0, -D], [c, v1, -D], [a, v1, -D]], [0, 0, 1], cell(e.material));
      this.out.trace?.mark(19);
      if (truthy(k)) o.box(MD(), seg, a - k.over, c + k.over, v0 - k.h, v0, -D, k.out, "ftlr", cell(k.material));
    } else if (t === "portal") {
      const D = e.depth;
      if (wtype !== null) this.reveals(seg, a, c, v0, v1, D, wtype, false, ar);
      this.portalInfill(seg, a, c, v0, v1, D, ar.rise, e.glass, e.frame);
      this.voussoirs(seg, a, c, v1, ar.rise, e.ring);
      if (truthy(ar.key)) this.keystone(seg, 0.5 * (a + c), v1, ar.key);
    } else if (t === "column") this.column(seg, e);
    else if (t === "balconette") this.balconette(seg, e);
    else if (t === "console") {
      this.out.trace?.mark(36);
      o.box(MD(), seg, a, c, v1 - 0.3 * (v1 - v0), v1, 0.0, e.depth, "ftblr", cell(e.material));
      o.box(MD(), seg, a + 0.03, c - 0.03, v0, v1 - 0.3 * (v1 - v0), 0.0, 0.55 * e.depth, "ftblr", cell(e.material));
    } else if (t === "balcony") this.balcony(seg, e);
    else if (t === "oriel") this.oriel(seg, e);
    else if (t === "stoop") this.stoop(seg, e);
    else if (t === "shutter") this.shutter(seg, e);
    else if (t === "cornice") this.cornice(seg, e);
    else if (t === "band") {
      o.trace?.mark(39);
      o.box(MD(), seg, a, c, v0, v1, 0.0, e.depth, get(e, "faces", "ftblr"), cell(e.material));
    }
    else if (t === "awning") {
      this.out.trace?.mark(40);
      const ybot = v0, ytop = v1, depth = e.depth, val = get(e, "valance", 0.2), cl = cell(e.material);
      o.quad(MD(), seg, [[a, ybot, depth], [c, ybot, depth], [c, ytop, 0.02], [a, ytop, 0.02]], [0.0, depth, ytop - ybot], cl, true);
      o.quad(MD(), seg, [[a, ybot - val, depth], [c, ybot - val, depth], [c, ybot, depth], [a, ybot, depth]], [0, 0, 1], cl, true);
    } else throw new Error(`unknown facade element type ${t}`);
  }

  hood(seg, a, c, v1, hd) {
    this.out.trace?.mark(21);
    const o = this.out, cl = cell(hd.material), out = hd.out;
    a = a - 0.1; c = c + 0.1;
    o.box(MD(), seg, a - 0.03, c + 0.03, v1, v1 + 0.06, 0.0, out + 0.02, "ftblr", cl);
    if (hd.kind === "flat") { o.box(MD(), seg, a, c, v1 + 0.06, v1 + hd.rise, 0.0, out, "ftblr", cl); return; }
    const uc = 0.5 * (a + c), R = 0.5 * (c - a), H = hd.rise - 0.06, base = v1 + 0.06;
    const P = linspace(0.0, Math.PI, 17).map((t) => [uc + R * M.cos(t), base + H * M.sin(t)]);
    o.quad(MD(), seg, P.map(([u, v]) => [u, v, out]), [0, 0, 1], P.map(() => cl[0]));
    for (let i = 0; i < P.length - 1; i++) {
      const [pu, pv] = P[i], [qu, qv] = P[i + 1];
      const ln = Math.max(M.hypot(qv - pv, pu - qu), 1e-9);
      o.quad(MD(), seg, [[pu, pv, 0.0], [pu, pv, out], [qu, qv, out], [qu, qv, 0.0]], [(qv - pv) / ln, (pu - qu) / ln, 0], cl);
    }
    if (truthy(hd.oculus)) {
      const r = 0.32 * Math.min(R, H), cy = base + 0.45 * H;
      const Q = linspace(0.0, 2 * Math.PI, 17).slice(0, -1).map((t) => [uc + r * M.cos(t), cy + r * M.sin(t), out + 0.004]);
      const oc = cell(hd.oculus);
      o.quad(MD(), seg, Q, [0, 0, 1], Q.map(() => oc[0]));
    }
  }

  reveals(seg, a, c, v0, v1, D, wtype, sill = true, arch = null) {
    this.out.trace?.mark(10, arch ? 1 : 0);
    const wm = wallMat(wtype), [ru, rv] = wallRep(wtype), o = this.out;
    const uv = (pts) => pts.map((p) => [(p[0] - p[2]) / ru, p[1] / rv]);
    if (arch) {
      const [uc, cy, R, vs, th] = archGeom(a, c, v1, arch.rise);
      for (const [pts, n] of [[[[a, v0, 0], [a, v0, -D], [a, vs, -D], [a, vs, 0]], [1, 0, 0]],
        [[[c, v0, -D], [c, v0, 0], [c, vs, 0], [c, vs, -D]], [-1, 0, 0]]]) o.quad(wm, seg, pts, n, uv(pts));
      const P = arc(uc, cy, R, th);
      for (let i = 0; i < P.length - 1; i++) {
        const [pu, pv] = P[i], [qu, qv] = P[i + 1];
        const mu = 0.5 * (pu + qu), mv = 0.5 * (pv + qv), ln = M.hypot(uc - mu, cy - mv);
        const pts = [[pu, pv, 0], [pu, pv, -D], [qu, qv, -D], [qu, qv, 0]];
        o.quad(wm, seg, pts, [(uc - mu) / ln, (cy - mv) / ln, 0], uv(pts));
      }
    } else {
      for (const [pts, n] of [[[[a, v0, 0], [a, v0, -D], [a, v1, -D], [a, v1, 0]], [1, 0, 0]],
        [[[c, v0, -D], [c, v0, 0], [c, v1, 0], [c, v1, -D]], [-1, 0, 0]],
        [[[a, v1, 0], [a, v1, -D], [c, v1, -D], [c, v1, 0]], [0, -1, 0]]]) o.quad(wm, seg, pts, n, uv(pts));
    }
    if (!sill) {
      const pts = [[a, v0, -D], [a, v0, 0], [c, v0, 0], [c, v0, -D]];
      o.quad(wm, seg, pts, [0, 1, 0], uv(pts));
    }
  }

  frame(seg, a, c, v0, v1, D, fr, glass, arch = null) {
    if (arch) return this.frameArched(seg, a, c, v0, v1, D, fr, glass, arch.rise);
    const o = this.out, fm = cell(fr.material);
    this.out.trace?.mark(12);
    const fw = get(fr, "width", 0.065), fd = get(fr, "depth", 0.06), wf = -D + fd;
    const ms = fr.mullions;
    if (truthy(ms)) {
      const ed = [a, ...ms, c];
      for (let i = 0; i < ed.length - 1; i++) {
        const p0 = ed[i], p1 = ed[i + 1];
        o.quad(MD(), seg, [[p0, v0, -D], [p1, v0, -D], [p1, v1, -D], [p0, v1, -D]], [0, 0, 1], cell(glass));
      }
    } else o.quad(MD(), seg, [[a, v0, -D], [c, v0, -D], [c, v1, -D], [a, v1, -D]], [0, 0, 1], cell(glass));
    const ai = a + fw, ci = c - fw, v0i = v0 + fw, v1i = v1 - fw;
    for (const [u0, u1, w0, w1] of [[a, ai, v0, v1], [ci, c, v0, v1], [ai, ci, v1i, v1], [ai, ci, v0, v0i]])
      o.quad(MD(), seg, [[u0, w0, wf], [u1, w0, wf], [u1, w1, wf], [u0, w1, wf]], [0, 0, 1], fm);
    if (truthy(get(fr, "sides", true))) {
      o.quad(MD(), seg, [[ai, v0i, -D], [ai, v0i, wf], [ai, v1i, wf], [ai, v1i, -D]], [1, 0, 0], fm);
      o.quad(MD(), seg, [[ci, v0i, wf], [ci, v0i, -D], [ci, v1i, -D], [ci, v1i, wf]], [-1, 0, 0], fm);
      o.quad(MD(), seg, [[ai, v1i, -D], [ai, v1i, wf], [ci, v1i, wf], [ci, v1i, -D]], [0, -1, 0], fm);
      o.quad(MD(), seg, [[ai, v0i, wf], [ai, v0i, -D], [ci, v0i, -D], [ci, v0i, wf]], [0, 1, 0], fm);
    }
    const wm_ = -D + fd * 0.7;
    if (truthy(fr.mullion)) {
      const m = 0.5 * (a + c);
      o.quad(MD(), seg, [[m - 0.03, v0i, wm_], [m + 0.03, v0i, wm_], [m + 0.03, v1i, wm_], [m - 0.03, v1i, wm_]], [0, 0, 1], fm);
    }
    for (const m of (truthy(ms) ? ms : [])) {
      const h = 0.5 * TB.const.BAND_MULLION_W;
      o.quad(MD(), seg, [[m - h, v0i, wf], [m + h, v0i, wf], [m + h, v1i, wf], [m - h, v1i, wf]], [0, 0, 1], fm);
    }
    if (fr.transom !== null && fr.transom !== undefined) {
      const t = v0 + (v1 - v0) * fr.transom;
      o.quad(MD(), seg, [[ai, t - 0.03, wm_], [ci, t - 0.03, wm_], [ci, t + 0.03, wm_], [ai, t + 0.03, wm_]], [0, 0, 1], fm);
    }
  }

  frameArched(seg, a, c, v0, v1, D, fr, glass, rise) {
    this.out.trace?.mark(25);
    const o = this.out, fm = cell(fr.material);
    const fw = get(fr, "width", 0.065), fd = get(fr, "depth", 0.06), wf = -D + fd, wm_ = -D + fd * 0.7;
    const [uc, cy, R, vs, th] = archGeom(a, c, v1, rise);
    const pts = archOutline(a, c, v0, v1, rise).map(([u, v]) => [u, v, -D]);
    o.quad(MD(), seg, pts, [0, 0, 1], cellMap(glass, a, c, v0, v1, pts));
    const ai = a + fw, ci = c - fw, v0i = v0 + fw;
    for (const [u0, u1, w0, w1] of [[a, ai, v0, vs], [ci, c, v0, vs], [ai, ci, v0, v0i]])
      o.quad(MD(), seg, [[u0, w0, wf], [u1, w0, wf], [u1, w1, wf], [u0, w1, wf]], [0, 0, 1], fm);
    const P = arc(uc, cy, R, th), Q = arc(uc, cy, Math.max(R - fw, 1e-3), th);
    for (let i = 0; i < P.length - 1; i++)
      o.quad(MD(), seg, [[P[i][0], P[i][1], wf], [P[i + 1][0], P[i + 1][1], wf], [Q[i + 1][0], Q[i + 1][1], wf], [Q[i][0], Q[i][1], wf]], [0, 0, 1], fm);
    if (truthy(get(fr, "sides", true))) {
      o.quad(MD(), seg, [[ai, v0i, -D], [ai, v0i, wf], [ai, vs, wf], [ai, vs, -D]], [1, 0, 0], fm);
      o.quad(MD(), seg, [[ci, v0i, wf], [ci, v0i, -D], [ci, vs, -D], [ci, vs, wf]], [-1, 0, 0], fm);
      o.quad(MD(), seg, [[ai, v0i, wf], [ai, v0i, -D], [ci, v0i, -D], [ci, v0i, wf]], [0, 1, 0], fm);
      for (let i = 0; i < Q.length - 1; i++) {
        const mu = 0.5 * (Q[i][0] + Q[i + 1][0]), mv = 0.5 * (Q[i][1] + Q[i + 1][1]);
        const ln = Math.max(M.hypot(uc - mu, cy - mv), 1e-9);
        o.quad(MD(), seg, [[Q[i][0], Q[i][1], wf], [Q[i][0], Q[i][1], -D], [Q[i + 1][0], Q[i + 1][1], -D], [Q[i + 1][0], Q[i + 1][1], wf]],
          [(uc - mu) / ln, (cy - mv) / ln, 0], fm);
      }
    }
    const t = (rise >= 0.2 || (fr.transom !== null && fr.transom !== undefined)) ? vs : null;
    this.out.trace?.mark(25, 1);
    if (t !== null && t - 0.03 > v0i + 0.2)
      o.quad(MD(), seg, [[ai, t - 0.03, wm_], [ci, t - 0.03, wm_], [ci, t + 0.03, wm_], [ai, t + 0.03, wm_]], [0, 0, 1], fm);
    if (truthy(fr.mullion)) {
      this.out.trace?.mark(25, 2);
      const m = uc, top = t !== null ? t : vs;
      o.quad(MD(), seg, [[m - 0.03, v0i, wm_], [m + 0.03, v0i, wm_], [m + 0.03, top, wm_], [m - 0.03, top, wm_]], [0, 0, 1], fm);
    }
  }

  archivolt(seg, a, c, v1, rise, trim) {
    this.out.trace?.mark(20);
    const o = this.out, cm = cell(trim.material), h = trim.h, out = trim.out;
    const [uc, cy, R, , th] = archGeom(a, c, v1, rise);
    const P = arc(uc, cy, R, th), Q = arc(uc, cy, R + h, th);
    for (let i = 0; i < P.length - 1; i++) {
      o.quad(MD(), seg, [[P[i][0], P[i][1], out], [P[i + 1][0], P[i + 1][1], out], [Q[i + 1][0], Q[i + 1][1], out], [Q[i][0], Q[i][1], out]], [0, 0, 1], cm);
      for (const [A_, sgn] of [[P, 1.0], [Q, -1.0]]) {
        const mu = 0.5 * (A_[i][0] + A_[i + 1][0]), mv = 0.5 * (A_[i][1] + A_[i + 1][1]);
        const ln = Math.max(M.hypot(uc - mu, cy - mv), 1e-9);
        o.quad(MD(), seg, [[A_[i][0], A_[i][1], 0.0], [A_[i][0], A_[i][1], out], [A_[i + 1][0], A_[i + 1][1], out], [A_[i + 1][0], A_[i + 1][1], 0.0]],
          [sgn * (uc - mu) / ln, sgn * (cy - mv) / ln, 0], cm);
      }
    }
    for (const [i, j] of [[0, 1], [P.length - 1, P.length - 2]]) {
      const du = P[i][0] - P[j][0], dv = P[i][1] - P[j][1], ln = Math.max(M.hypot(du, dv), 1e-9);
      o.quad(MD(), seg, [[P[i][0], P[i][1], 0.0], [P[i][0], P[i][1], out], [Q[i][0], Q[i][1], out], [Q[i][0], Q[i][1], 0.0]], [du / ln, dv / ln, 0], cm);
    }
  }

  portalInfill(seg, a, c, v0, v1, D, rise, glass, fr) {
    this.out.trace?.mark(23);
    const o = this.out, fm = cell(fr.material), fw = fr.width, wf = -D + 0.07;
    const [uc, cy, R, vs, th] = archGeom(a, c, v1, rise);
    const pts = archOutline(a, c, v0, v1, rise).map(([u, v]) => [u, v, -D]);
    o.quad(MD(), seg, pts, [0, 0, 1], cellMap(glass, a, c, v0, v1, pts));
    for (const [u0, u1, w0, w1] of [[a, a + fw, v0, vs], [c - fw, c, v0, vs], [a, c, v0, v0 + fw]])
      o.quad(MD(), seg, [[u0, w0, wf], [u1, w0, wf], [u1, w1, wf], [u0, w1, wf]], [0, 0, 1], fm);
    const P = arc(uc, cy, R, th), Q = arc(uc, cy, Math.max(R - fw, 1e-3), th);
    for (let i = 0; i < P.length - 1; i++)
      o.quad(MD(), seg, [[P[i][0], P[i][1], wf], [P[i + 1][0], P[i + 1][1], wf], [Q[i + 1][0], Q[i + 1][1], wf], [Q[i][0], Q[i][1], wf]], [0, 0, 1], fm);
    const ytop = (u) => (u > a && u < c) ? cy + M.sqrt(Math.max(R * R - square(u - uc), 0.0)) : vs;
    for (const m of fr.mullions) {
      const top = Math.min(ytop(m - 0.5 * fw), ytop(m + 0.5 * fw), v1) - 0.5 * fw;
      o.trace?.mark(23, m - 0.5 * fw > a && m + 0.5 * fw < c ? 1 : 2);
      if (top > v0 + fw)
        o.quad(MD(), seg, [[m - 0.5 * fw, v0, wf], [m + 0.5 * fw, v0, wf], [m + 0.5 * fw, top, wf], [m - 0.5 * fw, top, wf]], [0, 0, 1], fm);
    }
    for (const t of fr.transoms) {
      const hw = t <= vs ? 0.5 * (c - a) : M.sqrt(Math.max(R * R - square(t - cy), 0.0));
      const x0 = Math.max(a, uc - hw) + fw, x1 = Math.min(c, uc + hw) - fw;
      o.trace?.mark(23, t <= vs ? 3 : 4);
      if (x1 - x0 > 0.2)
        o.quad(MD(), seg, [[x0, t - 0.5 * fw, wf], [x1, t - 0.5 * fw, wf], [x1, t + 0.5 * fw, wf], [x0, t + 0.5 * fw, wf]], [0, 0, 1], fm);
    }
  }

  voussoirs(seg, a, c, v1, rise, ring) {
    this.out.trace?.mark(22);
    const o = this.out, cm = cell(ring.material), h = ring.h, n = ring.n;
    const [uc, cy, R, , th] = archGeom(a, c, v1, rise);
    const t0 = th[0], t1 = th[th.length - 1], jt = 0.005 / (R + 0.5 * h);
    const pmod = (x, m) => ((x % m) + m) % m;
    for (let j = 0; j < n; j++) {
      const pa = t0 + (t1 - t0) * j / n - (j > 0 ? jt : 0.0);
      const pb = t0 + (t1 - t0) * (j + 1) / n + (j < n - 1 ? jt : 0.0);
      const out = ring.out + (pmod(j - Math.floor(n / 2), 2) === 0 ? 0.025 : 0.0);
      const I0 = [uc + R * M.cos(pa), cy + R * M.sin(pa)], I1 = [uc + R * M.cos(pb), cy + R * M.sin(pb)];
      const X0 = [uc + (R + h) * M.cos(pa), cy + (R + h) * M.sin(pa)];
      const X1 = [uc + (R + h) * M.cos(pb), cy + (R + h) * M.sin(pb)];
      o.quad(MD(), seg, [[...I0, out], [...I1, out], [...X1, out], [...X0, out]], [0, 0, 1], cm);
      const pm = 0.5 * (pa + pb);
      o.quad(MD(), seg, [[...I0, 0.0], [...I0, out], [...I1, out], [...I1, 0.0]], [-M.cos(pm), -M.sin(pm), 0], cm);
      o.quad(MD(), seg, [[...X0, 0.0], [...X0, out], [...X1, out], [...X1, 0.0]], [M.cos(pm), M.sin(pm), 0], cm);
      o.quad(MD(), seg, [[...I0, 0.0], [...I0, out], [...X0, out], [...X0, 0.0]], [-M.sin(pa), M.cos(pa), 0], cm);
      o.quad(MD(), seg, [[...I1, 0.0], [...I1, out], [...X1, out], [...X1, 0.0]], [M.sin(pb), -M.cos(pb), 0], cm);
    }
  }

  keystone(seg, uc, v1, key) {
    this.out.trace?.mark(26);
    this.out.box(MD(), seg, uc - 0.5 * key.w, uc + 0.5 * key.w, v1 - 0.06, v1 - 0.06 + key.h, 0.0, key.out, "ftblr", cell(key.material));
  }

  surround(seg, a, c, v0, v1, ar, sr) {
    this.out.trace?.mark(27);
    const o = this.out, cm = cell(sr.material), w = sr.w, out = sr.out, hh = sr.head, ped = sr.ped;
    let base = v1;
    if (ar && truthy(ar.trim)) base = v1 + ar.trim.h + 0.02;
    if (ar && truthy(ar.key)) base = Math.max(base, v1 - 0.06 + ar.key.h + 0.01);
    const la = a - 0.08 - w, rc = c + 0.08 + w;
    o.box(MD(), seg, la, a - 0.08, v0 - 0.07, base, 0.0, out, "fblr", cm);
    o.box(MD(), seg, c + 0.08, rc, v0 - 0.07, base, 0.0, out, "fblr", cm);
    const L = la - 0.05, Rr = rc + 0.05, wp = out + 0.03;
    o.box(MD(), seg, L, Rr, base, base + hh, 0.0, wp, "ftblr", cm);
    if (ped > 0) {
      this.out.trace?.mark(27, 1);
      const hb = base + hh, um = 0.5 * (L + Rr);
      o.quad(MD(), seg, [[L, hb, wp], [Rr, hb, wp], [um, hb + ped, wp]], [0, 0, 1], cm.slice(0, 3));
      const ln = M.hypot(ped, um - L);
      o.quad(MD(), seg, [[L, hb, 0.0], [L, hb, wp], [um, hb + ped, wp], [um, hb + ped, 0.0]], [-ped / ln, (um - L) / ln, 0], cm);
      o.quad(MD(), seg, [[um, hb + ped, 0.0], [um, hb + ped, wp], [Rr, hb, wp], [Rr, hb, 0.0]], [ped / ln, (Rr - um) / ln, 0], cm);
    }
  }

  column(seg, e) {
    this.out.trace?.mark(24);
    const o = this.out, [a, c] = e.u, [vb, vt] = e.v;
    const D = c - a, r = 0.5 * D, uc = 0.5 * (a + c), wc = e.gap + r, cm = cell(e.material), bh = e.base, ch = e.cap;
    const ang = [];
    for (let k = 0; k < 12; k++) ang.push(2.0 * Math.PI * k / 12);
    const frustum = (r0, r1, z0, z1) => {
      const sl = (r0 - r1) / Math.max(z1 - z0, 1e-6);
      for (let k = 0; k < 12; k++) {
        const p = ang[k], q = ang[(k + 1) % 12];
        const m = k < 11 ? 0.5 * (p + q) : p + Math.PI / 12;
        o.quad(MD(), seg, [[uc + r0 * M.cos(p), z0, wc + r0 * M.sin(p)], [uc + r0 * M.cos(q), z0, wc + r0 * M.sin(q)],
          [uc + r1 * M.cos(q), z1, wc + r1 * M.sin(q)], [uc + r1 * M.cos(p), z1, wc + r1 * M.sin(p)]],
        [M.cos(m), sl, M.sin(m)], cm);
      }
    };
    const block = (hw, z0, z1) => {
      o.box(MD(), seg, uc - hw, uc + hw, z0, z1, wc - hw, wc + hw, "ftblr", cm);
      o.quad(MD(), seg, [[uc - hw, z0, wc - hw], [uc + hw, z0, wc - hw], [uc + hw, z1, wc - hw], [uc - hw, z1, wc - hw]], [0, 0, -1], cm);
    };
    block(1.3 * r, vb, vb + 0.45 * bh);
    frustum(1.15 * r, 1.05 * r, vb + 0.45 * bh, vb + bh);
    frustum(r, 0.88 * r, vb + bh, vt - ch);
    frustum(0.88 * r, 1.2 * r, vt - ch, vt - 0.4 * ch);
    block(1.3 * r, vt - 0.4 * ch, vt);
  }

  balconette(seg, e) {
    this.out.trace?.mark(30);
    const o = this.out, [a, c] = e.u, [vb, vt] = e.v, d = e.depth, cm = cell(e.material);
    o.box(MD(), seg, a, c, vt - 0.04, vt, d - 0.045, d, "ftblr", cm);
    o.box(MD(), seg, a, c, vb, vb + 0.035, d - 0.035, d, "ftlr", cm);
    for (const [u0, u1] of [[a, a + 0.03], [c - 0.03, c]]) {
      o.box(MD(), seg, u0, u1, vt - 0.04, vt, 0.0, d - 0.045, "tblr", cm);
      o.box(MD(), seg, u0, u1, vb + 0.035, vt - 0.04, 0.5 * d - 0.008, 0.5 * d + 0.008, "flr", cm);
    }
    const n = Math.max(2, pyRound((c - a) / e.spacing));
    for (let j = 0; j < n + 1; j++) {
      const u = Math.min(Math.max(a + (c - a) * j / n, a + 0.008), c - 0.008);
      o.box(MD(), seg, u - 0.008, u + 0.008, vb + 0.035, vt - 0.04, d - 0.03, d - 0.014, "f", cm);
    }
  }

  oriel(seg, e) {
    this.out.trace?.mark(32);
    const o = this.out, [u0, u1] = e.u, [vb, vt] = e.v, d = e.depth, shape = e.shape, mat = e.material;
    const wm = wallMat(mat), rep = TB.oriel_wall_repeat[mat];
    if (!rep) throw new Error(`facade tables: unknown oriel wall ${mat}`);
    const [ru, rv] = rep;
    const fm = cell(e.frame), gl = e.glass, cap = cell(e.cap);
    const wins = get(e, "windows", []).map((w) => w.slice());
    const plan = planPts(u0, u1, d, shape), rd = TB.const.ORIEL_REVEAL;
    const at = (p, t, n, s, v, inset = 0.0) => [p[0] + t[0] * s - n[0] * inset, v, p[1] + t[1] * s - n[1] * inset];
    const wallQuad = (p, t, n, s0, s1, a, b) => {
      if (s1 - s0 < 1e-4 || b - a < 1e-4) return;
      const pts = [at(p, t, n, s0, a), at(p, t, n, s1, a), at(p, t, n, s1, b), at(p, t, n, s0, b)];
      o.quad(wm, seg, pts, [n[0], 0.0, n[1]], [[s0, a], [s1, a], [s1, b], [s0, b]].map(([s, v]) => [s / ru, v / rv]));
    };
    for (const [p, t, n, L] of edges(plan)) {
      const nl = [n[0], 0.0, n[1]];
      let s0, s1;
      if (shape === "round" || L < 0.7) { s0 = 0.0; s1 = L; } else { s0 = Math.max(0.15, 0.5 * (L - 1.6)); s1 = L - s0; }
      const cuts = (shape === "round" || L >= 0.7) ? wins.slice().sort(cmpTuple) : [];
      let vprev = vb;
      for (const [a, b] of cuts) {
        wallQuad(p, t, n, 0.0, L, vprev, a);
        if (s0 > 0) { wallQuad(p, t, n, 0.0, s0, a, b); wallQuad(p, t, n, s1, L, a, b); }
        vprev = b;
        const ins = shape !== "round" ? rd : 0.5 * rd;
        const g = [at(p, t, n, s0, a, ins), at(p, t, n, s1, a, ins), at(p, t, n, s1, b, ins), at(p, t, n, s0, b, ins)];
        this.out.trace?.mark(32, 1);
        o.quad(MD(), seg, g, nl, cell(gl));
        for (const [[sa, va], [sb, vb_], rn] of [[[s0, b], [s1, b], [0.0, -1.0, 0.0]], [[s1, a], [s0, a], [0.0, 1.0, 0.0]]]) {
          const q = [at(p, t, n, sa, va), at(p, t, n, sb, vb_), at(p, t, n, sb, vb_, ins), at(p, t, n, sa, va, ins)];
          o.quad(wm, seg, q, rn, q.map((x) => [x[0] / ru, x[1] / rv]));
        }
        this.out.trace?.mark(32);
        if (s0 > 0) {
          for (const [sx, sgn] of [[s0, 1.0], [s1, -1.0]]) {
            const q = [at(p, t, n, sx, a), at(p, t, n, sx, a, ins), at(p, t, n, sx, b, ins), at(p, t, n, sx, b)];
            o.quad(wm, seg, q, [sgn * t[0], 0.0, sgn * t[1]], q.map((x) => [x[2] / ru, x[1] / rv]));
          }
          const fw = 0.05, wf = ins - 0.03;
          for (const [fa, fb, ga, gb] of [[s0, s0 + fw, a, b], [s1 - fw, s1, a, b], [s0, s1, a, a + fw], [s0, s1, b - fw, b]])
            o.quad(MD(), seg, [at(p, t, n, fa, ga, wf), at(p, t, n, fb, ga, wf), at(p, t, n, fb, gb, wf), at(p, t, n, fa, gb, wf)], nl, fm);
        } else {
          for (const [fa, fb] of [[0.0, Math.min(0.03, L / 4)], [L - Math.min(0.03, L / 4), L]])
            o.quad(MD(), seg, [at(p, t, n, fa, a, 0.005), at(p, t, n, fb, a, 0.005), at(p, t, n, fb, b, 0.005), at(p, t, n, fa, b, 0.005)], nl, fm);
        }
      }
      wallQuad(p, t, n, 0.0, L, vprev, vt);
    }
    const soff = plan.map(([u, w]) => [u, vb, w]);
    o.quad(wm, seg, soff, [0.0, -1.0, 0.0], soff.map((x) => [x[0] / ru, x[2] / rv]));
    const [co, ct] = TB.const.ORIEL_CAP;
    const cp = planPts(u0 - co, u1 + co, d + co, shape), uvc = cp.map(() => cap[0]);
    o.quad(MD(), seg, cp.map(([u, w]) => [u, vt + ct, w]), [0.0, 1.0, 0.0], uvc);
    o.quad(MD(), seg, cp.map(([u, w]) => [u, vt, w]), [0.0, -1.0, 0.0], uvc);
    for (const [p, t, n, L] of edges(cp))
      o.quad(MD(), seg, [at(p, t, n, 0.0, vt), at(p, t, n, L, vt), at(p, t, n, L, vt + ct), at(p, t, n, 0.0, vt + ct)], [n[0], 0.0, n[1]], cap);
  }

  balcony(seg, e) {
    this.out.trace?.mark(31);
    const [u0, u1] = e.u, [zb, z] = e.v, depth = e.depth, kind = get(e, "kind", "slab"), h = z + get(e, "rail_h", 1.05);
    const o = this.out, rail = cell(e.rail);
    if (e.shape === "round") {
      const plan = planPts(u0, u1, depth, "round"), sm = cell(e.material);
      o.quad(MD(), seg, plan.map(([u, w]) => [u, z, w]), [0.0, 1.0, 0.0], plan.map(() => sm[0]));
      o.quad(MD(), seg, plan.map(([u, w]) => [u, zb, w]), [0.0, -1.0, 0.0], plan.map(() => sm[0]));
      const rp = planPts(u0 + 0.03, u1 - 0.03, depth - 0.03, "round");
      const E1 = edges(plan), E2 = edges(rp);
      for (let i = 0; i < Math.min(E1.length, E2.length); i++) {
        const [p, t, n, L] = E1[i], [rq, rt, rn, RL] = E2[i];
        o.quad(MD(), seg, [[p[0], zb, p[1]], [p[0] + t[0] * L, zb, p[1] + t[1] * L], [p[0] + t[0] * L, z, p[1] + t[1] * L], [p[0], z, p[1]]], [n[0], 0.0, n[1]], sm);
        o.quad(MD(), seg, [[rq[0], z, rq[1]], [rq[0] + rt[0] * RL, z, rq[1] + rt[1] * RL], [rq[0] + rt[0] * RL, h, rq[1] + rt[1] * RL], [rq[0], h, rq[1]]],
          [rn[0], 0.0, rn[1]], rail, true);
      }
      return;
    }
    o.box(MD(), seg, u0, u1, zb, z + (kind === "french" ? 0.02 : 0.0), 0.0, depth, "ftblr", cell(e.material));
    if (kind === "french") {
      o.quad(MD(), seg, [[u0, z + 0.02, depth - 0.02], [u1, z + 0.02, depth - 0.02], [u1, h, depth - 0.02], [u0, h, depth - 0.02]], [0, 0, 1], rail, true);
      return;
    }
    const wr = depth - 0.03;
    o.quad(MD(), seg, [[u0, z, wr], [u1, z, wr], [u1, h, wr], [u0, h, wr]], [0, 0, 1], rail, true);
    o.quad(MD(), seg, [[u0 + 0.03, z, 0.0], [u0 + 0.03, z, wr], [u0 + 0.03, h, wr], [u0 + 0.03, h, 0.0]], [-1, 0, 0], rail, true);
    o.quad(MD(), seg, [[u1 - 0.03, z, wr], [u1 - 0.03, z, 0.0], [u1 - 0.03, h, 0.0], [u1 - 0.03, h, wr]], [1, 0, 0], rail, true);
  }

  jackArch(seg, a, c, v0, v1, out, splay, material) {
    this.out.trace?.mark(15);
    const o = this.out, uv = cell(material);
    o.quad(MD(), seg, [[a, v0, out], [c, v0, out], [c + splay, v1, out], [a - splay, v1, out]], [0, 0, 1], uv);
    o.quad(MD(), seg, [[a - splay, v1, out], [c + splay, v1, out], [c + splay, v1, 0.0], [a - splay, v1, 0.0]], [0, 1, 0], uv);
    const h = v1 - v0, n = M.hypot(h, splay);
    o.quad(MD(), seg, [[a, v0, 0.0], [a, v0, out], [a - splay, v1, out], [a - splay, v1, 0.0]], [-h / n, -splay / n, 0.0], uv);
    o.quad(MD(), seg, [[c, v0, out], [c, v0, 0.0], [c + splay, v1, 0.0], [c + splay, v1, out]], [h / n, -splay / n, 0.0], uv);
  }

  stoop(seg, e) {
    this.out.trace?.mark(37);
    const o = this.out, [a, c] = e.u, [v0, v1] = e.v, n = e.steps, depth = e.depth;
    const r = (v1 - v0) / n, t = depth / n, uv = cell(e.material);
    for (let i = 0; i < n; i++) o.box(MD(), seg, a, c, v0 + i * r, v0 + (i + 1) * r, 0.0, depth - i * t, "ftlr", uv);
    if (truthy(e.rail)) {
      this.out.trace?.mark(37, 1);
      const ruv = cell(e.rail), h = 0.9;
      for (const u of [a + 0.02, c - 0.06]) {
        for (const [w, base] of [[depth - 0.5 * t, v0 + r], [0.04, v1]])
          o.box(MD(), seg, u, u + 0.04, base, base + h, w - 0.02, w + 0.02, "ftlr", ruv);
        const lo = [depth - 0.5 * t, v0 + r + h], hi = [0.04, v1 + h];
        for (const [du, nrm] of [[0.0, [-1, 0, 0]], [0.04, [1, 0, 0]]])
          o.quad(MD(), seg, [[u + du, lo[1] - 0.05, lo[0]], [u + du, lo[1], lo[0]], [u + du, hi[1], hi[0]], [u + du, hi[1] - 0.05, hi[0]]], nrm, ruv);
        o.quad(MD(), seg, [[u, lo[1], lo[0]], [u + 0.04, lo[1], lo[0]], [u + 0.04, hi[1], hi[0]], [u, hi[1], hi[0]]], [0, 1, 0], ruv);
      }
    }
  }

  shutter(seg, e) {
    this.out.trace?.mark(38);
    const o = this.out, [a, c] = e.u, [v0, v1] = e.v, d = e.depth, uv = cell(e.material);
    const base = 0.45 * d;
    o.box(MD(), seg, a, c, v0, v1, 0.0, base, "ftblr", uv);
    const rim = Math.min(0.06, 0.18 * (c - a));
    for (const [u0, u1] of [[a, a + rim], [c - rim, c]]) o.box(MD(), seg, u0, u1, v0, v1, base, d, "flr", uv);
    const vm = v0 + 0.46 * (v1 - v0);
    for (const [y0, y1] of [[v0, v0 + rim], [vm - rim / 2, vm + rim / 2], [v1 - rim, v1]])
      o.box(MD(), seg, a + rim, c - rim, y0, y1, base, d, "ftb", uv);
    for (const [y0, y1] of [[v0 + rim, vm - rim / 2], [vm + rim / 2, v1 - rim]]) {
      if (e.style === "panel") {
        o.box(MD(), seg, a + 1.7 * rim, c - 1.7 * rim, y0 + 0.7 * rim, y1 - 0.7 * rim, base, base + 0.6 * (d - base), "ftblr", uv);
        continue;
      }
      const n = Math.max(2, Math.trunc((y1 - y0) / 0.11)), p = (y1 - y0) / n;
      for (let i = 0; i < n; i++) {
        const lo = y0 + i * p + 0.015, hi = y0 + (i + 1) * p;
        const ny = d - base, nz = hi - lo, k = M.hypot(ny, nz);
        o.quad(MD(), seg, [[a + rim, lo, d], [c - rim, lo, d], [c - rim, hi, base], [a + rim, hi, base]], [0.0, ny / k, nz / k], uv);
        o.quad(MD(), seg, [[a + rim, lo, base], [c - rim, lo, base], [c - rim, lo, d], [a + rim, lo, d]], [0.0, -1.0, 0.0], uv);
      }
    }
  }

  cornice(seg, e) {
    this.out.trace?.mark(33);
    const o = this.out, [a, c] = e.u, [v0, v1] = e.v, d = e.depth, uv = cell(e.material);
    const ch = v1 - v0, crown = Math.min(0.13, 0.35 * ch), under = v1 - crown;
    o.box(MD(), seg, a, c, v0, under, 0.0, 0.035, "fblr", cell(get(e, "frieze", e.material)));
    o.box(MD(), seg, a, c, v0, v0 + 0.035, 0.035, 0.06, "ftblr", uv);
    o.box(MD(), seg, a, c, under, under + 0.45 * crown, 0.0, 0.8 * d, "fblr", uv);
    o.box(MD(), seg, a, c, under + 0.45 * crown, v1, 0.0, d, "ftblr", uv);
    const br = e.brackets;
    if (!truthy(br)) return;
    const bw = br.width, n = Math.max(1, pyRound((c - a - bw) / br.spacing));
    const starts = [];
    if (c - a > bw) for (let i = 0; i < n + 1; i++) starts.push(a + i * (c - a - bw) / n);
    const bd = 0.72 * d, low = v0 + 0.01;
    const prof = [[low, 0.035], [low, 0.08], [low + 0.5 * (under - low), 0.4 * bd], [under - 0.1 * (under - low), bd], [under, bd], [under, 0.035]];
    this.out.trace?.mark(34);
    for (const x of starts) {
      for (const [u, nu] of [[x, -1.0], [x + bw, 1.0]]) {
        o.quad(MD(), seg, [prof[0], prof[1], prof[4], prof[5]].map(([v, w]) => [u, v, w]), [nu, 0, 0], uv);
        o.quad(MD(), seg, [prof[1], prof[2], prof[3], prof[4]].map(([v, w]) => [u, v, w]), [nu, 0, 0], uv);
      }
      for (let i = 1; i < 4; i++) {
        const [va, wa] = prof[i], [vb, wb] = prof[i + 1], k = M.hypot(vb - va, wb - wa);
        o.quad(MD(), seg, [[x, va, wa], [x + bw, va, wa], [x + bw, vb, wb], [x, vb, wb]], [0.0, -(wb - wa) / k, (vb - va) / k], uv);
      }
    }
    if (truthy(e.dentils)) {
      this.out.trace?.mark(35);
      for (let s = 0; s < starts.length - 1; s++) {
        const x0 = starts[s], x1 = starts[s + 1], gap0 = x0 + bw + 0.05, gap1 = x1 - 0.05;
        const m = Math.trunc((gap1 - gap0 + 0.07) / 0.16);
        for (let j = 0; j < m; j++) {
          const u = gap0 + 0.5 * (gap1 - gap0 - (m * 0.16 - 0.07)) + j * 0.16;
          o.box(MD(), seg, u, u + 0.09, under - 0.08, under, 0.035, 0.1, "fblr", uv);
        }
      }
    }
  }

  // F2: the released wall region minus the openings (facade.py _wall_pieces)
  wallPieces(seg, holes, wtype, extra = [], zones = null, fills = [], uSpans = null) {
    let [ru, rv] = wallRep(wtype);
    const wm = wallMat(wtype), reg = seg.region;
    holes = [...holes, ...extra.filter((h) => h[0] < reg.u1 && h[1] > reg.u0)];
    const vset = new Set([reg.v0, reg.v1]);
    for (const h of holes) { vset.add(h[2]); vset.add(h[3]); }
    if (zones) for (const z of zones) for (const v of z.v) vset.add(v);
    const vs = [...vset].sort((x, y) => x - y).filter((v) => reg.v0 <= v && v <= reg.v1);
    let d = this.out.get(wm);
    const nrm = seg.worldN(0, 0, 1);
    const cuts = truthy(uSpans) ? [...new Set(uSpans.flatMap((sp) => sp.u.map(Number)))].sort((x, y) => x - y) : [];
    const self = this;
    const emitOne = (part, sub, poly, A) => {
      if (poly.length < 3 || Math.abs(area(poly)) < 1e-7) return;
      let X;
      if (A === null) X = self.lift(seg, poly);
      else X = poly.map(([u, v]) => applyAff(A, u, v));
      const b0 = d.nv;
      for (const x of X) d.P.push(x[0], x[1], x[2]);
      for (let i = 0; i < poly.length; i++) d.N.push(nrm[0], nrm[1], nrm[2]);
      for (const [u, v] of poly) d.UV.push((u + seg.phase) / ru, v / rv);
      d.nv += poly.length;
      for (let k = 1; k < poly.length - 1; k++) d.T.push(b0, b0 + k, b0 + k + 1);
      if (self.out.trace) {
        self.out.trace.mark(part, sub);
        self.out.trace.record(d, b0);
      }
    };
    const emit = (tag, poly, A = null) => {
      if (!cuts.length) return emitOne(tag, 0, poly, A);
      const eds = [-1e9, ...cuts, 1e9];
      for (let i = 0; i < eds.length - 1; i++) {
        const part = clip(clip(poly.slice(), 0, eds[i], true), 0, eds[i + 1], false);
        if (part.length < 3 || Math.abs(area(part)) < 1e-7) continue;
        let su = 0, sv = 0;
        for (const p of part) { su += p[0]; sv += p[1]; }
        const um = su / part.length, vm = sv / part.length;
        const zone = zones && zoneMat(zones, vm, null);
        const m = zone || spanMat(uSpans, um, wtype);
        [ru, rv] = wallRep(m);
        d = this.out.get(wallMat(m));
        emitOne(tag, zone ? 1 : 2, part, A);
      }
    };
    for (let bi = 0; bi < vs.length - 1; bi++) {
      const va = vs[bi], vb = vs[bi + 1];
      if (vb - va < 1e-6) continue;
      if (zones) {
        const zt = zoneMat(zones, 0.5 * (va + vb), wtype);
        [ru, rv] = wallRep(zt);
        d = this.out.get(wallMat(zt));
      }
      const hs = holes.filter((h) => h[2] <= va + 1e-9 && h[3] >= vb - 1e-9).map((h) => [h[0], h[1]]);
      const spans = reg.bandSpans(va, vb, 1e-3);
      const hsSorted = hs.slice().sort(cmpTuple);
      for (const [a, b] of spans) {
        let cur = a;
        for (const [c, e] of hsSorted) {
          if (e <= cur || c >= b) continue;
          if (c > cur) emit(1, [[cur, va], [c, va], [c, vb], [cur, vb]]);
          cur = Math.max(cur, e);
        }
        if (b > cur) emit(1, [[cur, va], [b, va], [b, vb], [cur, vb]]);
      }
      const excl = merge([...spans, ...hs], 0.0);
      const gaps = [];
      let cur = -1e9;
      for (const [a, b] of excl) { if (a > cur) gaps.push([cur, a]); cur = Math.max(cur, b); }
      gaps.push([cur, 1e9]);
      for (let ti = 0; ti < reg.t.length; ti++) {
        if (!(reg.lo[ti][1] < vb && reg.hi[ti][1] > va)) continue;
        const poly = clip(clip(reg.t[ti].slice(), 1, va, true), 1, vb, false);
        if (poly.length < 3) continue;
        const A = affine(seg, ti);
        let loU = Infinity, hiU = -Infinity;
        for (const p of poly) { loU = Math.min(loU, p[0]); hiU = Math.max(hiU, p[0]); }
        for (const [g0, g1] of gaps) {
          if (g1 <= loU || g0 >= hiU) continue;
          emit(2, clip(clip(poly, 0, g0, true), 0, g1, false), A);
        }
      }
    }
    for (const poly of fills) {
      let sv = 0;
      for (const p of poly) sv += p[1];
      const zt = zones ? zoneMat(zones, sv / poly.length, wtype) : wtype;
      [ru, rv] = wallRep(zt);
      d = this.out.get(wallMat(zt));
      emit(3, poly);
    }
  }

  lift(seg, P2) {
    const reg = seg.region, t = reg.t;
    return P2.map(([u, v]) => {
      for (let ti = 0; ti < t.length; ti++) {
        const lo = reg.lo[ti], hi = reg.hi[ti];
        if (!(lo[0] <= u + 1e-6 && hi[0] >= u - 1e-6 && lo[1] <= v + 1e-6 && hi[1] >= v - 1e-6)) continue;
        const [a, b, c] = t[ti];
        const den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
        const l1 = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / den;
        const l2 = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / den;
        if (l1 >= -1e-7 && l2 >= -1e-7 && l1 + l2 <= 1 + 1e-7) return applyAff(affine(seg, ti), u, v);
      }
      return seg.world(u, v, 0.0);
    });
  }
}

// ---- the released soups (Facades._building after _build) --------------------------------------------------------------
function soupArrays(tris9, rep) {   // -> {P, N, UV} like M.face_normals + M.corner_uvs (per corner)
  const m = tris9.length / 9, P = [], N = [], UV = [];
  for (let i = 0; i < m; i++) {
    const c = [0, 1, 2].map((k) => [tris9[9 * i + 3 * k], tris9[9 * i + 3 * k + 1], tris9[9 * i + 3 * k + 2]]);
    const e1 = [c[1][0] - c[0][0], c[1][1] - c[0][1], c[1][2] - c[0][2]];
    const e2 = [c[2][0] - c[0][0], c[2][1] - c[0][1], c[2][2] - c[0][2]];
    const n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    const ln = Math.max(M.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]), 1e-18);
    const fn = [n[0] / ln, n[1] / ln, n[2] / ln];
    const an = fn.map(Math.abs);
    let ax = 0;
    if (an[1] > an[ax]) ax = 1;
    if (an[2] > an[ax]) ax = 2;
    for (const p of c) {
      P.push(p); N.push(fn);
      const u = ax === 2 ? p[0] : ax === 0 ? p[1] * Math.sign(fn[0]) : -p[0] * Math.sign(fn[1]);
      const v = ax === 2 ? p[1] : p[2];
      UV.push([u / rep[0], v / rep[1]]);
    }
  }
  return { P, N, UV };
}

// ---- entry point ------------------------------------------------------------------------------------------------------
export function makeSegments(segIn) {
  const segs = segIn.map((s) => new Segment(s.n, s.d, s.src));
  chainPhase(segs);
  return segs;
}

// Optional tap(record) receives one world-space fan or triangle soup per append.
export function expandBuilding(inp, tap = null) {
  if (TB === null) throw new Error("facade tables not set");
  const layout = inp.layout;
  const segs = inp.segments || makeSegments(inp.segs);
  const out = new Out(inp.mats === undefined ? null : inp.mats, inp.roof, tap);
  const b = new Builder(out);
  b.build(segs, layout);
  const wt = layout.wall_material;
  for (const [part, mat, tris, rep] of [[4, wallMat(wt), inp.restWall, wallRep(wt)],
    [5, TB.const.MAT_ROOF, inp.restRoof, [TB.const.ROOF_REPEAT, TB.const.ROOF_REPEAT]]]) {
    if (!tris || !tris.length) continue;
    const s = soupArrays(tris, rep);
    out.trace?.context(NONE);
    out.trace?.mark(part);
    out.soup(mat, s.P, s.N, s.UV);
  }
  return { mats: out.m, rejected: b.rejected, segments: segs };
}
