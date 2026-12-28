// The browser side of the terrain layer without a browser: node test_terrain_view.mjs SITE AREA SURFACE.i32
// SURFACE: the drawn ground in mm at every post of the finest grid, by the native program (test_terrain_view.py writes it).
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { Tiles, quarterIndex, edgePost, keyOf } from "../instr/js/terrain_mesh.mjs";

const [site, area, surface] = process.argv.slice(2), here = path.dirname(fileURLToPath(import.meta.url));
const base = path.join(site, "terrain"), read = (...p) => fs.readFileSync(path.join(base, ...p));
const pin = JSON.parse(read(area, "latest.json")), index = JSON.parse(read(area, pin.build, "index.json")), { plan } = index;
const wasm = new WebAssembly.Module(fs.readFileSync(path.join(here, "../instr/js/o3e_terrain.wasm")));
const s = index.grid.spacing_mm / 1000, make = () => new Tiles(wasm, plan, s), object = (o) => new Uint8Array(read("objects", o[3].slice(0, 2), o[3] + ".o3i"));
const tiles = make(), keys = [];
for (const o of index.objects) keys.push(...await tiles.add(o, object(o)));
const n = tiles.n, m = n / 2, w = m + 1, raw = fs.readFileSync(surface), want = new Int32Array(raw.buffer, raw.byteOffset, raw.length / 4);
const width = plan.roots_x * (n << plan.levels) + 1;

// The shipped decoder reads the tiles that all implementations share.
{
  const w = new WebAssembly.Instance(wasm).exports, L = fs.readFileSync(path.join(here, "../../native/o3e-terrain/tests/vectors.txt"), "utf8").trimEnd().split("\n").slice(1);
  assert.ok(L.length >= 50 && L.length % 5 === 0);
  for (let i = 0; i < L.length; i += 5) {
    const t = Buffer.from(L[i + 1], "hex"), list = (v) => v === "-" ? [] : v.split(" ").map(Number), b = list(L[i + 2]), h = list(L[i + 4]);
    const at = w.terrain_tile(t.length); new Uint8Array(w.memory.buffer, at, t.length).set(t);
    const from = w.terrain_base(b.length); new Int32Array(w.memory.buffer, from, b.length).set(b);
    assert.equal(w.terrain_decode(), h.length, L[i]);
    assert.deepEqual([...new Int32Array(w.memory.buffer, w.terrain_heights(), h.length)], h, L[i]);
  }
}

// Every quarter without a finer tile is what the native program draws.
const drawn = [], far = [];
for (const [level, x, y] of keys) tiles.mesh(level, x, y).forEach((q, i) => {
  const c = keyOf(level + 1, 2 * x + i % 2, 2 * y + (i >> 1)), step = 2 ** (plan.levels - level);
  const piece = { ...q, level, col: (2 * x + i % 2) * m * step, row: (2 * y + (i >> 1)) * m * step, step };
  if (level <= 1) far.push(piece);
  if (tiles.bytes.has(c)) return;
  drawn.push(piece);
  for (let r = 0; r <= m; r++) for (let k = 0; k <= m; k++) {
    const h = want[(piece.row + r * step) * width + piece.col + k * step], v = 3 * (r * w + k);
    assert.ok(Math.abs(q.position[v + 1] * 1000 - h) <= 2.1, `height ${q.position[v + 1]} ${h}`);
    assert.ok(q.position[v] === Math.fround(k * step * s) && q.position[v + 2] === Math.fround(-r * step * s) || r === 0);
  }
});
assert.ok(new Set(drawn.map((d) => d.level)).size > 1, "the ground needs tiles of several levels");

// Neighbours of the same level: same heights and same shading on their edge. Coarser ones: apart by no more than `gaps`.
// In `mixed` the east is near and drawn in full, the west is far and drawn from level 1, as the page does.
let same = 0, uneven = 0, widest = 0;
const east = (p) => p.col >= width >> 1, mixed = [...drawn.filter(east), ...far.filter((p) => !east(p) && p.level === 1)];
for (const set of [drawn, mixed]) for (const a of set) for (const b of set) {
  for (const [ea, eb, meets, along] of [[3, 2, b.col === a.col + m * a.step, "row"], [1, 0, b.row === a.row + m * a.step, "col"]]) {
    if (!meets || a[along] >= b[along] + m * b.step || b[along] >= a[along] + m * a.step) continue;
    const [f, g, ef, eg] = a.step <= b.step ? [a, b, ea, eb] : [b, a, eb, ea];
    for (let i = 0; i <= m; i++) {
      const u = (f[along] + i * f.step - g[along]) / g.step, j = Math.min(Math.floor(u), m - 1), t = u - j, p = edgePost(ef, i, m), z = (k) => g.position[3 * edgePost(eg, k, m) + 1];
      const apart = Math.abs(f.position[3 * p + 1] - z(j) * (1 - t) - z(j + 1) * t);
      if (f.step === g.step) {
        assert.ok(apart <= 0.0021, "crack between equals");
        for (let c = 0; c < 3; c++) assert.ok(Math.abs(f.normal[4 * p + c] - g.normal[4 * edgePost(eg, i, m) + c]) <= 1, "seam in the shading");
        same++;
      } else { assert.ok(apart <= f.gaps[Math.min(f.gaps.length - 1, Math.abs(f.level - g.level))] + 0.0021, "gap wider than its wall"); uneven++; widest = Math.max(widest, apart); }
    }
  }
}
assert.ok(same > 100 && uneven > 100, `${same} ${uneven}`);

// Index buffer: the ground faces up, the walls face out, every corner is used.
const T = quarterIndex(m), P = drawn[0].position, used = new Set(T), v = (i, drop) => [P[3 * i], (i >= w * w ? drop : 0), P[3 * i + 2]];
assert.equal(used.size, w * w + 4 * w);
for (let i = 0; i < T.length; i += 3) {
  const [a, b, c] = [T[i], T[i + 1], T[i + 2]].map((k) => v(k, -5)), e = b.map((x, k) => x - a[k]), f = c.map((x, k) => x - a[k]);
  const N = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]], mid = m * drawn[0].step * s / 2;
  if (i < 6 * m * m) assert.ok(N[1] > 0 && N[0] === 0 && N[2] === 0);
  else assert.ok(N[1] === 0 && N[0] * (a[0] - mid) + N[2] * (a[2] + mid) > 0, "a wall faces in");
}

// Refused: a changed byte, an object in another's place, a tile without its parent.
const o = index.objects[0], bad = object(o); bad[bad.length - 9] ^= 1;
await assert.rejects(make().add(o, bad), /mismatch|differs/);
await assert.rejects(make().add([o[0], o[1] + 1, o[2]], object(o)), /wrong object/);
const orphan = make(), deep = index.objects.find((q) => q[0] > 0);
assert.ok(deep, "the test needs a second generation of objects");
const [first] = await orphan.add(deep, object(deep));
assert.throws(() => orphan.mesh(...first), /not there/);
console.log(JSON.stringify({ tiles: keys.length, drawn: drawn.length, same, uneven, widest_gap_m: +widest.toFixed(3) }));
