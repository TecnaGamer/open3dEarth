// R2-5a. Run from the repo root. See handoffs/R2-5a-1.md for freeze and replay.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {appendFileSync, closeSync, mkdirSync, openSync, readFileSync as read, readSync, realpathSync, writeFileSync} from "node:fs";
import {brotliDecompressSync} from "node:zlib";
import {readO3I} from "../../../../compiler/instr/js/o3i_read.mjs";
import {decodeRecords, decodeShell} from "../../../../compiler/instr/js/o3i_facade.mjs";

const build = "11d01dc0870ed760", blob = "615689eacc19544240412648fdb67f10aa79616f";
const site = "/home/tecnagamer/open3dearth-data/instr5/site_r24c2";
const dir = site + "/tiles/fellspoint/" + build;
const [mode, work] = process.argv.slice(2);
assert(["freeze", "check"].includes(mode) && work, "usage: node r25a_dump.mjs freeze|check WORK");
const freeze = mode === "freeze";
const source = read(work + "/unedited.mjs");
assert.equal(createHash("sha1").update("blob " + source.length + "\0").update(source).digest("hex"), blob);
const original = await import("data:text/javascript;base64," + source.toString("base64"));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");

async function* corpus() {
  const index = JSON.parse(read(dir + "/index.json"));
  assert.equal(index.build, build);
  assert.equal(index.objects.format, 2);
  assert.equal(index.objects.tables, "instr/facade_tables.json");
  const raw = read(site + "/instr/facade_tables.json");
  assert.equal(sha(raw), index.objects.tables_sha256);
  const tables = JSON.parse(raw), roots = new Set();
  for (const {obj, lvl, fac} of index.nodes) {
    if (lvl !== 2) continue;
    assert(!roots.has(obj.root) && /^[0-9a-f]{64}$/.test(obj.root));
    roots.add(obj.root);
    const path = realpathSync(dir + "/" + obj.file);
    assert(path.startsWith(dir + "/"));
    const bytes = brotliDecompressSync(read(path), {maxOutputLength: 64 << 20});
    const known = new Set(["FACD", "BSHL", "FMAT", "GEO2", "GMAT", "HGRD"]);
    const {chunks} = await readO3I(bytes, known, obj.root);
    const by = Object.fromEntries(chunks.map(c => [c.type, c.payload]));
    assert.equal(!!by.FACD, !!fac);
    if (!fac) continue;
    for (const type of ["FACD", "BSHL", "FMAT"]) assert.equal(chunks.filter(c => c.type === type).length, 1);
    const {layouts} = decodeRecords(by.FACD), shells = decodeShell(by.BSHL, layouts);
    const fm = decodeRecords(by.FMAT);
    assert(layouts.length && layouts.length === shells.length && layouts.length === fm.b.length);
    const inputs = layouts.map((layout, i) => ({layout, ...shells[i], mats: fm.b[i].mats, roof: fm.b[i].roof}));
    yield {inputs, tables: {...tables, stone_repeat: fm.lib.stone_repeat}};
  }
  assert.equal(roots.size, 25);
}

// L-B in Map order, including empty entries. All counts and indices u32 LE.
// Explicit lengths keep empty materials and adjacent buildings unambiguous.
function encode({mats, rejected}) {
  let size = 8;
  for (const [name, d] of mats) size += 12 + Buffer.byteLength(name) + 64 * d.nv + 4 * d.T.length;
  const b = Buffer.allocUnsafe(size);
  let p = 0;
  function u32(n) {
    assert(Number.isInteger(n) && n >= 0 && n <= 0xffffffff);
    p = b.writeUInt32LE(n, p);
  }
  u32(mats.size);
  for (const [name, {nv, P, N, UV, T}] of mats) {
    assert(P.length === 3 * nv && N.length === 3 * nv && UV.length === 2 * nv && T.length % 3 === 0);
    u32(Buffer.byteLength(name));
    p += b.write(name, p);
    u32(nv);
    for (const arr of [P, N, UV]) for (const x of arr) {
      assert(Number.isFinite(x));
      p = b.writeDoubleLE(x, p);
    }
    u32(T.length);
    for (const i of T) { assert(i < nv); u32(i); }
  }
  u32(rejected);
  assert.equal(p, size);
  return b;
}

const base = work + "/frozen", file = base + "/arrays.bin";
if (freeze) mkdirSync(base);
const fd = openSync(file, freeze ? "wx" : "r");
const whole = createHash("sha256");
let tiles = 0, count = 0, floats = 0, rejected = 0;
let csv = "ordinal,bytes,sha256\n";
const check = freeze ? null : await import("./r25a_check.mjs");
for await (const {inputs, tables} of corpus()) {
  tiles++;
  original.setTables(tables);
  check?.beginTile(tables);
  for (const input of inputs) {
    const ref = original.expandBuilding(input), bytes = encode(ref);
    count++;
    for (const d of ref.mats.values()) floats += 8 * d.nv;
    rejected += ref.rejected;
    whole.update(bytes);
    csv += [count, bytes.length, sha(bytes)].join(",") + "\n";
    if (freeze) appendFileSync(fd, bytes);
    else {
      const frozen = Buffer.allocUnsafe(bytes.length);
      assert.equal(readSync(fd, frozen), bytes.length);
      assert(frozen.equals(bytes), "frozen output differs at ordinal " + count);
      check.building(input, ref, count);
    }
  }
}
if (!freeze) assert.equal(readSync(fd, Buffer.alloc(1)), 0);
closeSync(fd);
assert.equal(tiles, 24);
assert.equal(count, 1177);
const result = {build, blob, tiles, count, floats, rejected, sha256: whole.digest("hex")};
for (const [name, data] of [["buildings.csv", csv], ["manifest.json", JSON.stringify(result, null, 2) + "\n"]]) {
  if (freeze) writeFileSync(base + "/" + name, data, {flag: "wx"});
  else assert(read(base + "/" + name, "utf8") === data, "stale " + name);
}
console.log("LOCAL-MEASURED", mode, result);
check?.finish(work, result);
