// Terrain tiles of the browser viewer, no DOM and no network: which bytes belong to which tile, the heights (decoded by
// native/o3e-terrain in WebAssembly) and the drawn pieces. A tile is drawn as four quarters, because a finer tile replaces
// one quarter of its parent. Metres; x east, y up, z south. Used by terrain_worker.mjs and compiler/tests/test_terrain_view.mjs.
import { readO3I } from "./o3i_read.mjs";

export const GROUP = 3, ABI = 1;                    // compiler/instr/terrain_site.py: levels in one object
const KEEP = 160;                                   // decoded tiles kept, 0.26 MB each
export const keyOf = (level, x, y) => level + "_" + x + "_" + y;

// Index buffer of a quarter of m cells: the ground, then a wall hanging from each edge. The walls close the gaps to
// coarser neighbours; their lower corners are the last 4 (m + 1) vertices.
export function quarterIndex(m) {
  const w = m + 1, out = new (w * w + 4 * w > 65535 ? Uint32Array : Uint16Array)(6 * m * m + 24 * m);
  let o = 0;
  const tri = (a, b, c) => { out[o++] = a; out[o++] = b; out[o++] = c; };
  for (let r = 0; r < m; r++) for (let c = 0; c < m; c++) {
    const a = r * w + c;
    tri(a, a + 1, a + w + 1); tri(a, a + w + 1, a + w);
  }
  for (let e = 0; e < 4; e++) for (let i = 0; i < m; i++) {
    let j = i, k = i + 1;
    if (e === 1 || e === 2) { j = i + 1; k = i; }     // seen from outside, left to right
    const top = edgePost(e, j, m), next = edgePost(e, k, m), low = w * w + e * w;
    tri(low + j, low + k, next); tri(low + j, next, top);
  }
  return out;
}
// post i of edge e (south, north, west, east) of a quarter
export function edgePost(e, i, m) { const w = m + 1; return e === 0 ? i : e === 1 ? m * w + i : e === 2 ? i * w : i * w + m; }

export class Tiles {
  constructor(wasm, plan, spacingM) {
    this.w = new WebAssembly.Instance(wasm).exports;
    if (this.w.terrain_abi?.() !== ABI) throw Error("the terrain decoder does not fit this page, reload needed");
    this.plan = plan; this.n = 1 << plan.k; this.spacing = spacingM;
    this.bytes = new Map(); this.posts = new Map();
  }

  // An object of the index, checked against the root it carries. Returns the keys of its tiles.
  async add([level, x, y], data) {
    const keys = [], { chunks } = await readO3I(data, new Set(["HPYR"])), found = [];
    for (const c of chunks) {
      if (!c.known) continue;
      const down = c.level % GROUP, key = keyOf(c.level, c.x, c.y);
      if (c.level - down !== level || c.x >> down !== x || c.y >> down !== y || c.level > this.plan.levels || this.bytes.has(key))
        throw Error("terrain: a tile in the wrong object");
      keys.push([c.level, c.x, c.y]); found.push([key, c.payload.slice()]);
    }
    for (const [key, b] of found) this.bytes.set(key, b);
    return keys;
  }

  // Heights of a tile in mm, row 0 in the south.
  heights(level, x, y) {
    const key = keyOf(level, x, y), had = this.posts.get(key);
    if (had) { this.posts.delete(key); this.posts.set(key, had); return had; }
    const data = this.bytes.get(key), n = this.n;
    if (!data) throw Error("terrain: tile " + key + " is not there");
    let base = null;
    if (level > 0) {
      const up = this.heights(level - 1, x >> 1, y >> 1), m = n / 2;
      base = new Int32Array((m + 1) * (m + 1));
      for (let r = 0; r <= m; r++) {
        const a = ((y & 1) * m + r) * (n + 1) + (x & 1) * m;
        base.set(up.subarray(a, a + m + 1), r * (m + 1));
      }
    }
    const { w } = this, at = w.terrain_tile(data.length);
    new Uint8Array(w.memory.buffer, at, data.length).set(data);
    const from = w.terrain_base(base ? base.length : 0);
    if (base) new Int32Array(w.memory.buffer, from, base.length).set(base);
    const count = w.terrain_decode();
    if (count !== (n + 1) * (n + 1)) throw Error("terrain: tile " + key + " cannot be read (" + count + ")");
    const h = new Int32Array(w.memory.buffer, w.terrain_heights(), count).slice();
    this.posts.set(key, h);
    if (this.posts.size > KEEP) this.posts.delete(this.posts.keys().next().value);
    return h;
  }

  // Height in mm of a post of `level` anywhere in the layer, from the finest tile up to that level; null outside.
  // Only for posts next to a tile, so that both sides of an edge get the same shading.
  outside(level, col, row) {
    const n = this.n;
    if (col < 0 || row < 0 || col > (this.plan.roots_x << level) * n || row > (this.plan.roots_y << level) * n) return null;
    for (let l = level; l >= 0; l--) {
      const s = 2 ** (level - l), u = col / s, v = row / s;
      const x = Math.min(Math.floor(u / n), (this.plan.roots_x << l) - 1), y = Math.min(Math.floor(v / n), (this.plan.roots_y << l) - 1);
      if (!this.bytes.has(keyOf(l, x, y))) continue;
      const h = this.heights(l, x, y), a = u - x * n, b = v - y * n, c = Math.min(Math.floor(a), n - 1), r = Math.min(Math.floor(b), n - 1);
      const i = r * (n + 1) + c, fa = a - c, fb = b - r;
      return (h[i] * (1 - fa) + h[i + 1] * fa) * (1 - fb) + (h[i + n + 1] * (1 - fa) + h[i + n + 2] * fa) * fb;
    }
    return null;
  }

  // The four quarters (south-west, south-east, north-west, north-east): vertices relative to the south-west corner of the
  // quarter at height 0, normals, lowest and highest point, gaps[j]: how far an edge can lie from that of a neighbour drawn j or
  // fewer levels coarser, and which edges are the outer border of the layer (bit e).
  mesh(level, x, y) {
    const n = this.n, h = this.heights(level, x, y), W = n + 3, A = new Float64Array(W * W);
    const at = (c, r) => (r + 1) * W + c + 1;
    for (let r = 0; r <= n; r++) for (let c = 0; c <= n; c++) A[at(c, r)] = h[r * (n + 1) + c];
    for (let i = 0; i <= n; i++) for (const [c, r, ci, ri, c2, r2] of [[i, -1, i, 0, i, 1], [i, n + 1, i, n, i, n - 1], [-1, i, 0, i, 1, i], [n + 1, i, n, i, n - 1, i]])
      A[at(c, r)] = this.outside(level, x * n + c, y * n + r) ?? 2 * A[at(ci, ri)] - A[at(c2, r2)];
    const s = this.spacing * 2 ** (this.plan.levels - level), m = n / 2, w = m + 1, out = [];
    for (const [qx, qy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
      const position = new Float32Array(3 * (w * w + 4 * w)), normal = new Int8Array(4 * (w * w + 4 * w));
      let low = Infinity, high = -Infinity;
      for (let r = 0; r < w; r++) for (let c = 0; c < w; c++) {
        const k = at(qx * m + c, qy * m + r), v = r * w + c, z = A[k] / 1000;
        const e = (A[k + 1] - A[k - 1]) / (2000 * s), u = (A[k + W] - A[k - W]) / (2000 * s), f = 127 / Math.hypot(e, u, 1);
        position[3 * v] = c * s; position[3 * v + 1] = z; position[3 * v + 2] = -r * s;
        normal[4 * v] = Math.round(-e * f); normal[4 * v + 1] = Math.round(f); normal[4 * v + 2] = Math.round(u * f);
        if (z < low) low = z;
        if (z > high) high = z;
      }
      const gaps = [0], last = [y * 2 + qy === 0, y * 2 + qy === (this.plan.roots_y << (level + 1)) - 1, x * 2 + qx === 0, x * 2 + qx === (this.plan.roots_x << (level + 1)) - 1];
      for (let e = 0; e < 4; e++) for (let i = 0; i <= m; i++) {
        const a = edgePost(e, i, m), b = w * w + e * w + i;
        for (let j = 0; j < 3; j++) { position[3 * b + j] = position[3 * a + j]; normal[4 * b + j] = normal[4 * a + j]; }
      }
      for (let g = 2; g <= m; g *= 2) {
        let gap = gaps.at(-1);
        for (let e = 0; e < 4; e++) for (let i = 0; i < m; i++) {
          const a = i - i % g, t = (i - a) / g, z = (j) => position[3 * edgePost(e, j, m) + 1];
          gap = Math.max(gap, Math.abs(z(i) - z(a) * (1 - t) - z(a + g) * t));
        }
        gaps.push(gap);
      }
      out.push({ position, normal, low, high, gaps, outer: last.reduce((a, v, e) => a | v << e, 0) });
    }
    return out;
  }
}
