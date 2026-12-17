// Run directly with node. Optional argument is the pre-edit fixture snapshot.
import assert from "node:assert/strict";
import {readFileSync as read} from "node:fs";
import {deserialize} from "node:v8";
import {fixtures} from "./r25a_fixtures.mjs";
import {compare, checkRecord} from "../../research/places/r2/tools/r25a_check.mjs";
import * as E from "../instr/js/facade_expand.mjs";

const tables = JSON.parse(read(new URL("../instr/js/facade_tables.json", import.meta.url)));
E.setTables(tables);
const csv = read(new URL("../../research/places/r2/tools/R2-5_targets.csv", import.meta.url), "utf8");
const targets = new Map();
for (const row of csv.trim().split("\n").slice(1)) {
  const [family, etype, part, sub, min, max] = row.split(",");
  const key = [etype, part, sub].join("/");
  if (!targets.has(family)) targets.set(family, new Map());
  assert(!targets.get(family).has(key) && +min >= 0 && +max >= +min);
  targets.get(family).set(key, [+min, +max]);
}
function checkTargets(family, variant, records) {
  const hits = new Map();
  for (const r of records) {
    assert(r.nv >= 3);
    const key = [r.etype, r.part, r.sub].join("/");
    hits.set(key, (hits.get(key) ?? 0) + 1);
  }
  for (const [key, [min,max]] of targets.get(family)) {
    const n = hits.get(key) ?? 0;
    assert(min <= n && n <= max, family + "-" + variant + " tag " + key + " expected " + min + ".." + max + " got " + n);
  }
}

// A source mutation must match exactly once, load successfully, and fail the
// named semantic assertion. Do not count import or execution failures as kills.
const source = read(new URL("../instr/js/facade_expand.mjs", import.meta.url), "utf8");
async function mutant(from, to) {
  assert.equal(source.split(from).length, 2);
  const js = Buffer.from(source.replace(from, to)).toString("base64");
  const module = await import("data:text/javascript;base64," + js);
  module.setTables(tables);
  return module;
}
const wrongClass = await mutant("band: 15", "band: 14");
const wrongTag = await mutant("mark(27, 1)", "mark(27, 2)");
const baseline = process.argv[2] ? deserialize(read(process.argv[2])) : null;
let ordinal = 0;
const variants = new Map(), parts = new Set(), classes = new Set();
for (const i of [0,1,2]) {
  const cases = fixtures(i);
  assert.deepEqual(new Set(Object.keys(cases)), new Set(targets.keys()));
  for (const [family, input] of Object.entries(cases)) {
    const records = [];
    const off = E.expandBuilding(input), on = E.expandBuilding(input, r => records.push(r));
    if (baseline) {
      const [mats,rejected] = baseline[ordinal];
      compare({mats,rejected}, off, family + "-" + i + " unedited");
    }
    ordinal++;
    compare(off, on, family + "-" + i + " tapped");
    assert.equal(on.rejected, Number(family === "noCandidate" || family === "foreign"));
    if (!variants.has(family)) variants.set(family, new Set());
    variants.get(family).add(JSON.stringify(input));
    for (const r of records) { parts.add(r.part); classes.add(r.etype); }
    if (family === "band" && i === 1) {
      const wrong = [];
      compare(off, wrongClass.expandBuilding(input, r => wrong.push(r)), "class control");
      assert.equal(wrong.filter(r => r.etype === 14 && r.part === 39).length, 5);
      assert.throws(() => checkTargets(family, i, wrong), /band-1 tag 15\/39\/0 expected 5\.\.5 got 0/);
      console.log("LOCAL-MEASURED wrong class KILLED band-1 tag 15/39/0 expected 5 got 0");
    }
    if (family === "pediment" && i === 1) {
      // Corrupt one real output tag, leaving the other two fixtures and the parent intact.
      const wrong = [];
      compare(off, wrongTag.expandBuilding(input, r => wrong.push(r)), "tag control");
      assert.equal(wrong.filter(r => r.part === 27 && r.sub === 2).length, 3);
      assert.throws(() => checkTargets(family, i, wrong), /pediment-1 tag 1\/27\/1 expected 3\.\.3 got 0/);
      console.log("LOCAL-MEASURED wrong sub KILLED pediment-1 tag 1/27/1 expected 3 got 0");
    }
    checkTargets(family, i, records);
    const offsets = new Map();
    for (const r of records) checkRecord(off, offsets, r, family);
    for (const [name,d] of off.mats) {
      assert.equal(offsets.get(name)?.v ?? 0, d.nv);
      assert.equal(offsets.get(name)?.t ?? 0, d.T.length);
    }
    if (family === "zones") {
      assert.deepEqual([...on.mats].map(([name,d]) => [name.slice(tables.const.WALL_PREFIX.length), d.nv]),
        [["brick_brown",0],["brick_dark",8],["brick_orange",4],["brick_charcoal",4],["brick_grey",8]]);
    }
    if (["portal","portalZones","painted"].includes(family)) {
      const expected = family === "portal" ? "brick_brown" : "brick_grey";
      assert(records.filter(r => r.part === 10).every(r => r.name === tables.const.WALL_PREFIX + expected));
    }
  }
}
if (baseline) assert.equal(ordinal, baseline.length);
for (const values of variants.values()) assert.equal(values.size, 3);
assert.deepEqual(classes, new Set(Array.from({length:17}, (_,i) => i)));
assert.deepEqual(parts, new Set([1,2,3,4,5,...Array.from({length:18}, (_,i) => i+10),
  ...Array.from({length:11}, (_,i) => i+30)]));
console.log("LOCAL-MEASURED clean PASS", ordinal, "fixtures", csv.trim().split("\n").length - 1, "targets");

// Single-site math fault. The arch is reached even with the tap disabled.
const {archHigh, portal, soups, band} = fixtures(0);
const original = E.expandBuilding(archHigh);
const wrongCos = await mutant("uc + R * M.cos(t), cy", "uc + R * M.sin(t), cy");
const corrupted = wrongCos.expandBuilding(archHigh);
assert.throws(() => compare(original, corrupted, "arc"), err =>
  err.code === "ERR_ASSERTION" && err.message.startsWith("arc nv") && err.actual === 84 && err.expected === 92);
console.log("LOCAL-MEASURED cos to sin KILLED archHigh-0 nv expected 92 got 84");

// Reverse one polygon's position order in the tap only. The returned arrays must
// remain intact, but the append comparator must report the exact affected field.
const reversed = [];
const ref = E.expandBuilding(band);
const got = E.expandBuilding(band, r => {
  if (!reversed.length) {
    const v = r.P.slice();
    for (let i = 0; i < r.nv; i++) r.P.set(v.subarray(3*i, 3*i+3), 3*(r.nv-1-i));
  }
  reversed.push(r);
});
compare(ref, got, "snapshot isolation");
assert.throws(() => checkRecord(ref, new Map(), reversed[0], "band"), /band tap 15,39,0 P\[\d+\]/);
console.log("LOCAL-MEASURED reversed tap KILLED band-0 P");

// Keep original ordinals after a rejection, including shared object references,
// when multiple layout walls select the same segment.
const w = band.layout.walls[0], e = w.elements[0];
band.layout.walls = [{...w, elements: [{...e, u:[6,7]}, e, e]}, w];
const ordinals = new Set();
assert.equal(E.expandBuilding(band, r => {
  if (r.etype) ordinals.add([r.seg,r.wall,r.elem].join("/"));
}).rejected, 1);
assert.deepEqual([...ordinals], ["0/0/1","0/0/2","0/1/0"]);

const calls = {sin:0, cos:0, atan2:0, hypot:0, sqrt:0};
const math = {};
for (const key of Object.keys(calls)) math[key] = (...args) => {
  assert.equal(args.length, key === "hypot" || key === "atan2" ? 2 : 1);
  calls[key]++;
  return Math[key](...args);
};
const clean = E.expandBuilding(portal);
try {
  E.setMath(math);
  for (const key of Object.keys(math)) assert.throws(() => E.setMath({...math, [key]:null}), TypeError);
  compare(clean, E.expandBuilding(portal), "injected Math");
  assert(Object.values(calls).every(n => n > 0));
  const prior = calls.sqrt;
  E.expandBuilding(soups);
  assert.equal(calls.sqrt - prior, 3);
  E.setMath({...math, sin:x => Math.fround(Math.sin(x))});
  assert(compare(clean, E.expandBuilding(portal), "live sin", true) > 0);
} finally { E.setMath(null); }
const frozenCalls = {...calls};
compare(clean, E.expandBuilding(portal), "reset");
assert.deepEqual(calls, frozenCalls);
assert(!/Math\.(?:sin|cos|atan2|hypot|sqrt)\s*\(|\*\*/.test(source));

// Exercise the actual square helper over seeded binary64 bit patterns, including
// underflow and overflow. One tiny wasm f64.sqrt instruction checks the engine,
// independently of any Rust build.
const probe = await mutant("const square =", "export const square =");
const wasm = new WebAssembly.Module(Uint8Array.of(
  0,97,115,109,1,0,0,0, 1,6,1,96,1,124,1,124, 3,2,1,0,
  7,8,1,4,115,113,114,116,0,0, 10,7,1,5,0,32,0,159,11));
const {sqrt} = new WebAssembly.Instance(wasm).exports;
let seed = 0x52523561;
function next() {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed >>> 0;
}
const bits = new DataView(new ArrayBuffer(8));
for (let i = 0; i < 2000000; i++) {
  bits.setUint32(0, next());
  bits.setUint32(4, next());
  const x = bits.getFloat64(0);
  assert(Object.is(probe.square(x), x ** 2));
  assert(Object.is(sqrt(Math.abs(x)), Math.sqrt(Math.abs(x))));
}
for (const x of [0,-0,Infinity,-Infinity,NaN,Number.MIN_VALUE,Number.MAX_VALUE])
  assert(Object.is(probe.square(x), x ** 2));
console.log("LOCAL-MEASURED five math hooks PASS, 2000000 seeded square and wasm sqrt differences 0");
