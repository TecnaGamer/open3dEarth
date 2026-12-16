// Differential test of the reader ABI. Native frames are LE u32 length, root, bytes.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { brotliDecompressSync } from "node:zlib";
import { crc32, readO3I, O3IError } from "./o3i_read.mjs";
import { checkHold } from "./bench_kernels.mjs";

const [, , wasm, native, site] = process.argv;
const known = new Set(["FACD", "BSHL", "FMAT", "GEO2", "GMAT", "HGRD"]);
const sha = b => createHash("sha256").update(b).digest();
const { instance: { exports: e } } = await WebAssembly.instantiate(readFileSync(wasm));
function bind(version) {
  assert.equal(version, 2, "reader ABI mismatch");
}
assert.throws(() => bind(1), /ABI mismatch/);
bind(e.o3e_abi_version());
const view = (p, n) => Buffer.from(e.memory.buffer, p, n);
function alloc(n) {
  const p = e.o3e_alloc(n);
  assert.ok(p);
  return p;
}
const out = alloc(68), pin = alloc(32), err = alloc(12);
assert.equal(e.o3e_smoke(out), 0);
const smoke = view(out, 32).toString("hex");
assert.equal(smoke, "270c6f2fde0f6a5399e3240030cd7135f041946a45582d17106850f92dd52b46");
assert.equal(e.o3e_alloc(0), 0);
assert.equal(e.o3e_alloc((64 << 20) + 1), 0);
assert.equal(e.o3e_last_error(err), 600);
import {instantiate,CoreError} from "./core_glue.mjs";
const builder=instantiate(new WebAssembly.Module(readFileSync(wasm)));
const frames = [], results = [smoke];
let refused = 0, accepted = 0;
const classes = new Set();
function check(b, root, expected, record = true) {
  const n = Math.max(1, b.length), p = alloc(n);
  view(p, n).set(b);
  view(pin, 32).set(root);
  view(out, 68).fill(0xaa);
  const code = e.o3e_container_check(p, b.length, pin, out);
  e.o3e_free(p, n);
  let result;
  if (expected) {
    assert.throws(()=>builder.decode(b,root.toString("hex"),{level:0}),
      e=>e instanceof CoreError && e.stage==="begin" && e.code===expected);
    assert.ok(code >= 100 && code < 200, `expected ${expected}, got ${code}`);
    assert.equal(code, expected);
    assert.equal(e.o3e_last_error(err), code);
    assert.equal(view(err, 12).readUInt16LE(), code);
    assert.deepEqual(view(out, 68), Buffer.alloc(68, 0xaa));
    result = String(code);
    if (record) { refused++; classes.add(code); }
  } else {
    assert.equal(code, 0);
    const crc = Buffer.alloc(4);
    crc.writeUInt32LE(crc32([b]));
    result = Buffer.concat([root, crc, sha(b)]).toString("hex");
    assert.equal(view(out, 68).toString("hex"), result);
    if (record) accepted++;
  }
  if (record) {
    const len = Buffer.alloc(4);
    len.writeUInt32LE(b.length);
    frames.push(len, root, b);
    results.push(result);
  }
}
async function oracle(b, root, code = 0) {
  const js = readO3I(b, known, root.toString("hex"));
  if (code) await assert.rejects(js, O3IError);
  else assert.equal((await js).root, root.toString("hex"));
  check(b, root, code);
}

// Two ordered entries with a real padding gap. Repair outer checks to reach inner guards.
function seal(b, count = b.readUInt32LE(16)) {
  b.writeBigUInt64LE(BigInt(b.length), 24);
  b.writeUInt32LE(crc32([b.subarray(0, 20), b.subarray(24, 64 + 64 * count)]), 20);
  return b;
}
function repin(b) {
  const t = Buffer.from(b.subarray(64, 64 + 64 * b.readUInt32LE(16)));
  for (let i = 0; i < t.length; i += 64) t.fill(0, i + 6, i + 8).fill(0, i + 20, i + 40);
  sha(t).copy(b, 32);
  return seal(b);
}
const good = Buffer.alloc(203);
good.set([137,79,51,73,13,10,26,10]);
good[10] = 1;
good[16] = 2;
for (const [i, type, off] of [[64, "GEO2", 192], [128, "GMAT", 200]]) {
  good.write(type, i);
  good[i + 4] = 1;
  good[i + 24] = off;
  good[i + 32] = good[i + 40] = 3;
  good.write(off === 192 ? "abc" : "xyz", off);
  const body = good.subarray(off, off + 3);
  good.writeUInt32LE(crc32([body]), i + 20);
  sha(body).copy(good, i + 48, 0, 16);
}
const root = repin(good).subarray(32, 64);
await oracle(good, root);
assert.equal(e.o3e_last_error(err), 600); // successful calls preserve the last failure

// All-zero extra alignment block isolates the strict gap bound from the zero-padding check.
const gap = Buffer.concat([good.subarray(0, 192), Buffer.alloc(8), good.subarray(192)]);
gap.writeBigUInt64LE(200n, 88);
gap.writeBigUInt64LE(208n, 152);
await oracle(seal(gap), root, 109);

for (const minor of [0, 2, 0xffff]) {
  const b = Buffer.from(good);
  b.writeUInt16LE(minor, 10);
  await oracle(seal(b), root);
}
// Exercise key precedence and signed ordering in both dimensions, including extrema.
for (const [x0, y0, x1, y1, code] of [
  [0, 1, 5, 0, 111], [5, 0, 0, 1, 0],
  [-1, 0, 1, 0, 0], [1, 0, -1, 0, 111],
  [0, -2147483648, 0, 2147483647, 0], [0, 2147483647, 0, -2147483648, 111],
]) {
  const b = Buffer.from(good);
  b.writeInt32LE(x0, 76);
  b.writeInt32LE(y0, 80);
  b.writeInt32LE(x1, 140);
  b.writeInt32LE(y1, 144);
  await oracle(repin(b), b.subarray(32, 64), code);
}
for (const pos of [72, 76, 80, 136, 140, 144]) {
  const b = Buffer.from(good);
  b[pos] ^= 1;
  await oracle(repin(b), b.subarray(32, 64), pos < 128 ? 111 : 0);
}

// Verify every byte of the header pin and every byte of both raw digest prefixes.
for (let i = 0; i < 32; i++) {
  const b = Buffer.from(good);
  b[32 + i] ^= 1;
  await oracle(seal(b), root, 112);
  const wrong = Buffer.from(root);
  wrong[i] ^= 1;
  await oracle(good, wrong, 119);
}
for (const entry of [64, 128]) {
  for (let i = 0; i < 16; i++) {
    const b = Buffer.from(good);
    b[entry + 48 + i] ^= 1;
    await oracle(repin(b), b.subarray(32, 64), 117);
  }
  for (const [field, code] of [[4, 108], [5, 108], [6, 115], [7, 115],
    [9, 107], [10, 107], [11, 107], [20, 114], [21, 114], [22, 114], [23, 114]]) {
    const b = Buffer.from(good);
    b[entry + field] ^= field === 4 ? 2 : 1;
    await oracle(seal(b), root, code);
  }
  for (let i = 0; i < 8; i++) {
    const b = Buffer.from(good);
    b[entry + 40 + i] ^= 1;
    await oracle(repin(b), b.subarray(32, 64), 116);
  }
}
for (const [start, end, code] of [[0, 8, 101], [8, 10, 102], [12, 16, 103],
  [20, 24, 106], [24, 32, 104], [195, 200, 110]]) {
  for (let pos = start; pos < end; pos++) {
    const b = Buffer.from(good);
    b[pos] ^= 0x80;
    if (pos < 20) seal(b);
    await oracle(b, root, code);
  }
}
// Also isolate reserved and critical checks from root failures.
for (const pos of [73, 74, 75, 137, 138, 139, 128]) {
  const b = Buffer.from(good);
  b[pos] ^= pos === 128 ? 16 : 1;
  await oracle(repin(b), b.subarray(32, 64), pos === 128 ? 113 : 107);
}
for (const [pos, code] of [[0,101],[8,102],[12,103],[16,105],[20,106],[32,112],
    [68,108],[70,115],[71,115],[73,107],[84,114],[88,109],[96,110],[104,116],
    [112,112],[128,113],[192,114],[195,110],[202,114]]) {
  const b = Buffer.from(good);
  b[pos] ^= pos === 68 ? 2 : pos === 128 ? 16 : 1;
  if (pos !== 20) seal(b);
  if (pos === 104) repin(b);
  await oracle(b, b.subarray(32,64), code);
}
for (const pos of [16, 24, 88, 96, 104]) {
  const b = Buffer.from(good);
  b.fill(255, pos, pos + (pos === 16 ? 4 : 8));
  if (pos !== 24) seal(b);
  if (pos === 104) repin(b);
  await oracle(b, b.subarray(32,64), pos === 16 ? 105 : pos === 24 ? 104 : pos === 104 ? 116 : 109);
}
for (const tag of ["GEO2","AAAA"]) {
  const b = Buffer.from(good);
  b.write(tag,128);
  await oracle(repin(b), b.subarray(32,64), 111);
}
// Swap complete entries (bad offsets), then just their payloads (bad CRC).
const swapped = Buffer.concat([good.subarray(0,64), good.subarray(128,192),
  good.subarray(64,128), good.subarray(192)]);
await oracle(repin(swapped), swapped.subarray(32,64), 109);
const swappedBodies = Buffer.from(good);
good.copy(swappedBodies, 192, 200, 203);
good.copy(swappedBodies, 200, 192, 195);
await oracle(swappedBodies, root, 114);
const changed = Buffer.from(good);
changed[192] ^= 1;
changed.writeUInt32LE(crc32([changed.subarray(192,195)]),84);
await oracle(seal(changed), root, 117);
const ancillary = Buffer.from(good);
ancillary.write("ZZZZ",128);
ancillary[132] = 0;
ancillary[202] ^= 1;
await oracle(repin(ancillary), ancillary.subarray(32,64));
await oracle(seal(Buffer.concat([good, Buffer.alloc(1)])), root, 118);
await oracle(good, Buffer.alloc(32), 119);
const stale = Buffer.from(root);
stale[31] ^= 1;
await oracle(good, stale, 119);
for (let i = 0; i < good.length; i++) await oracle(good.subarray(0,i), root, i < 64 ? 100 : 104);
let seed = 37;
const large = seal(Buffer.concat([good, Buffer.alloc(8192)]));
large.writeBigUInt64LE(8195n,160);
large.writeBigUInt64LE(8195n,168);
large.writeUInt32LE(crc32([large.subarray(200)]),148);
sha(large.subarray(200)).copy(large,176,0,16);
const bigRoot = repin(large).subarray(32,64);
await oracle(large,bigRoot);
const extraEntry = Buffer.from(large);
extraEntry.writeUInt32LE(large.readUInt32LE(16) + 1, 16);
await oracle(seal(extraEntry), bigRoot, 109); // table now overlaps payload 0
const oversized = Buffer.from(large);
oversized.writeUInt32LE(Math.floor((large.length - 64) / 64) + 1, 16);
await oracle(seal(oversized), bigRoot, 105);
for (let i = 0; i < 1000; i++) {
  seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
  const n = seed % large.length;
  await oracle(large.subarray(0,n),bigRoot,n < 64 ? 100 : 104);
}
assert.deepEqual([...classes].sort(), Array.from({length: 20}, (_, i) => 100 + i));
const syntheticRefused = refused;
let baseline;
for (let i = 0; i < 10000; i++) {
  check(good, root, 0, false);
  if (i === 0) baseline = e.memory.buffer.byteLength;
}
assert.equal(e.memory.buffer.byteLength, baseline);
if (site) {
  const index = JSON.parse(readFileSync(site + "/index.json"));
  assert.equal(index.build, "5b04c17b6c86582b");
  assert.equal(index.objects.format, 2);
  assert.equal(index.nodes.length, 33);
  assert.equal(new Set(index.nodes.map(n => n.id)).size, 33);
  for (const {id,obj} of index.nodes) {
    checkHold();
    assert.match(id, /^[012]_-?\d+_-?\d+$/);
    assert.equal(obj.file, "o/" + id + ".o3i.br");
    const b = brotliDecompressSync(readFileSync(site + "/" + obj.file), {maxOutputLength: 64 << 20});
    assert.equal(b.length, obj.raw);
    assert.match(obj.root, /^[a-f0-9]{64}$/);
    const expected = Buffer.from(obj.root, "hex");
    await oracle(b, expected);
    const wrong = Buffer.from(expected);
    wrong[31] ^= 128;
    await oracle(b, wrong, 119);
    const damaged = Buffer.from(b);
    const first = Number(b.readBigUInt64LE(88));
    damaged[first] ^= 1;
    await oracle(damaged, expected, 114);

    const last = b.readUInt32LE(16) * 64;
    let tail = last;
    while (tail >= 64 && !known.has(b.toString("latin1", tail, tail + 4))) tail -= 64;
    assert.ok(tail >= 64);
    const end = Number(b.readBigUInt64LE(tail + 24) + b.readBigUInt64LE(tail + 32));
    assert.ok(b.readBigUInt64LE(tail + 32) > 0n);
    const finalByte = Buffer.from(b);
    finalByte[end - 1] ^= 1;
    await oracle(finalByte, expected, 114);
    // A repinned digest on the physical last entry can belong to skipped IDS.
    for (const entry of new Set([tail, last])) {
      const altered = Buffer.from(b);
      altered[entry + 63] ^= 1;
      if (entry !== tail) assert.equal(b.toString("latin1", entry, entry + 4), "IDS ");
      await oracle(repin(altered), altered.subarray(32, 64), entry === tail ? 117 : 0);
    }
  }
}
for (const [p,n] of [[out,68],[pin,32],[err,12]]) e.o3e_free(p,n);
const child = spawn(native, [], {stdio: ["pipe", "pipe", "inherit"], timeout: 30000});
const done = new Promise((resolve, reject) => {
  child.on("error", reject);
  child.on("close", resolve);
});
let output = "";
child.stdout.setEncoding("utf8").on("data", chunk => { output += chunk; });
child.stdin.end(Buffer.concat(frames));
assert.equal(await done, 0);
const actual = output.trim().split("\n");
assert.equal(actual.length, results.length);
for (const [i, expected] of results.entries()) {
  assert.equal(actual[i], expected, `native record ${i}: expected ${expected}, got ${actual[i]}`);
}
console.log({smoke, accepted, refused, syntheticRefused, classes: classes.size, fells: site ? 33 : 0});
