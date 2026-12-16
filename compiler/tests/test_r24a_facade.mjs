// T-A1. Raw ABI driver, independent JS expansion and quantisation, frozen layout-0 parser.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {brotliDecompressSync} from "node:zlib";
import {spawn} from "node:child_process";
import {loadavg} from "node:os";
import {decodeTileObject, loadTables} from "../instr/js/tile_worker.mjs";
import {quantise} from "../instr/js/facade_quant.mjs";
import {instantiate, readBlob} from "../instr/js/core_glue.mjs";
import {checkHold} from "../instr/js/bench_kernels.mjs";

export const [wasm, native, site, mode] = process.argv.slice(2);
// A second import can drive the same raw harness against a pinned prior build.
const module = new WebAssembly.Module(readFileSync(new URL(import.meta.url).searchParams.get("control") ?? wasm));
const e = new WebAssembly.Instance(module).exports;
const bytes = a => Buffer.from(a.buffer, a.byteOffset, a.byteLength);
const sha = a => createHash("sha256").update(a).digest("hex");
const index = JSON.parse(readFileSync(site + "/index.json"));
assert.equal(index.build, "5b04c17b6c86582b");
await loadTables(readFileSync(site + "/../../../" + index.objects.tables), index.objects.tables_sha256);
const csv = readFileSync(new URL("../../research/places/r2/R2-3b_tiles.csv", import.meta.url), "utf8");
const gold = new Map(csv.trim().split("\n").slice(1).map(line => {
  const fields = line.trim().split(",");
  return [fields[0], fields.at(-1)];
}));

function compare(blob, meshes) {
  const {header,names,chunks,draws} = readBlob(blob);
  assert.deepEqual([header.abi,header.layout], [2,0]);
  const fac = draws.filter(d => d.class === 2).sort((a,b) => a.src-b.src);
  assert.equal(fac.length, meshes.length);
  for (const [src,d] of fac.entries()) {
    const c = chunks[d.chunk], m = meshes[src];
    assert.deepEqual([d.src,names[d.material]], [src,m.material]);
    assert.deepEqual([...d.lo,d.step], [...m.lo,m.step], "T-A1 frame " + src);
    assert.deepEqual([c.fmt,c.is,d.vtxCount,d.idxCount],
      [m.uvHalf ? 7 : 3,m.index.BYTES_PER_ELEMENT,m.nv,m.index.length]);
    for (const attr of ["pos","nrm","uv"]) {
      const expected = bytes(m[attr]);
      const start = c[attr+"Off"] + d.vtxBase * expected.length / m.nv;
      assert.ok(Buffer.from(blob,start,expected.length).equals(expected), "T-A1 " + attr + " " + src);
    }
    const idx = new m.index.constructor(blob,c.idxOff+d.idxStart*c.is,d.idxCount);
    for (let i=0; i<idx.length; i++) assert.equal(idx[i]-d.vtxBase,m.index[i]);
  }
}

async function expand(node) {
  const obj = brotliDecompressSync(readFileSync(site+"/"+node.obj.file), {maxOutputLength:64<<20});
  const {fac} = await decodeTileObject(obj,node.obj.root,node.fac?.origin);
  return {obj, meshes:fac?.meshes ?? [], root:node.obj.root, level:node.lvl};
}

// Before the export exists, simulate add_raw returning the following draw via ABI 2.
if (mode === "fail-first" && import.meta.url === new URL(process.argv[1],"file:").href) {
  const t = await expand(index.nodes.find(n => n.fac));
  const ref = quantise(t.meshes).meshes;
  const wrong = ref.slice();
  wrong[0] = {...ref[1], material:ref[0].material};
  compare(instantiate(module).decode(t.obj,t.root,{},()=>wrong),ref);
  throw Error("wrong draw survived");
}

assert.equal(e.o3e_abi_version(),3);
function scope(fn) {
  const live = [];
  function alloc(a) {
    const p = e.o3e_alloc(a.byteLength);
    assert.ok(p);
    live.push([p,a.byteLength]);
    new Uint8Array(e.memory.buffer,p,a.byteLength).set(bytes(a));
    return p;
  }
  try { return fn(alloc); }
  finally { for (const [p,n] of live.reverse()) e.o3e_free(p,n); }
}
function begin(t, version=3, layout=t.layout??0) {
  return scope(alloc => {
    const opts = new Uint32Array(8);
    opts[0] = version | layout<<16 | t.level<<24;
    opts[1] = (t.groups??(layout===2?24:0))<<16;
    opts[2] = 524288;
    return e.o3e_tile_begin(alloc(t.obj),t.obj.length,alloc(Buffer.from(t.root,"hex")),
      alloc(opts),alloc(new Uint8Array(40)));
  });
}
const fields = m => [Buffer.from(m.material),m.position,m.normal,m.uv,m.index];
function stage(m,alloc,change) {
  const [name,p,n,u,i] = fields(m).map(alloc);
  const d = Uint32Array.of(name,Buffer.byteLength(m.material),m.position.length/3,m.index.length,p,n,u,i,0,0);
  change?.(d);
  return alloc(d);
}
function stagePacked(m,alloc) {
  const name = Buffer.from(m.material);
  const d = new Uint32Array(18);
  d.set([alloc(name),name.length]);
  new Float64Array(d.buffer,8,4).set([...m.lo,m.step]);
  d.set([(m.uvHalf ? 7 : 3) | m.index.BYTES_PER_ELEMENT<<8, m.nv, m.index.length,
    ...[m.pos,m.nrm,m.uv,m.index].map(alloc)],10);
  return alloc(d);
}
function pack(t, timed=false, packed=false) {
  const h = begin(t);
  assert.ok(h);
  let ms = 0;
  try {
    for (const m of t.meshes) scope(alloc => {
      const d = packed ? stagePacked(m,alloc) : stage(m,alloc);
      const start = timed && performance.now();
      const status = packed ? e.o3e_tile_add_packed(h,d) : e.o3e_tile_add_raw(h,d);
      if (timed) ms += performance.now()-start;
      assert.equal(status,0,m.material);
    });
    assert.equal(e.o3e_tile_finish(h),0);
    const blob = new Uint8Array(e.memory.buffer,e.o3e_tile_blob(h),e.o3e_tile_blob_len(h)).slice().buffer;
    return {blob,ms};
  } finally { e.o3e_tile_free(h); }
}
async function nativeHash(t) {
  const word = n => bytes(Uint32Array.of(n));
  const frame = a => Buffer.concat([word(a.byteLength),bytes(a)]);
  const input = Buffer.concat([Buffer.of(t.level),word(524288),Buffer.from(t.root,"hex"),
    frame(t.obj),...t.meshes.flatMap(m=>fields(m).map(frame))]);
  const child = spawn(native,t.layout===2 ? ["--raw",String(t.groups??24)] : ["--raw"],{stdio:["pipe","pipe","inherit"],timeout:30000});
  const chunks = [];
  child.stdout.on("data",b=>chunks.push(b));
  const done = new Promise((resolve,reject)=>{
    child.on("error",reject);
    child.stdin.on("error",reject);
    child.on("close",resolve);
  });
  child.stdin.end(frame(input));
  assert.equal(await done,0);
  const result = Buffer.concat(chunks);
  assert.equal(result.readUInt32LE(),0);
  return result.subarray(4).toString("hex");
}
function fixture() {
  return {material:"brick", position:Float32Array.of(-0,0,0, 1,0,0, 2,0,0),
    normal:Float32Array.of(0,0,0, 0,-1,0, 1,1,1),
    uv:Float32Array.of(0,0, 1+1/2048,2**-25, 1+3/2048,3*2**-25),
    index:Uint32Array.of(0,1,2)};
}
function faults(t) {
  assert.equal(begin(t,2),0);
  assert.equal(begin(t,3,1),0);
  for (const ptr of [0, 0xfffffff0]) {
    const h = begin(t);
    assert.ok(h);
    assert.equal(e.o3e_tile_add_raw(h,ptr),601);
    assert.equal(e.o3e_tile_finish(h),601);
    e.o3e_tile_free(h);
  }
  let stale;
  for (const [edit,code=209] of [
    [m=>m.position[0]=NaN], [m=>m.normal[3]=-Infinity], [m=>m.uv[2]=Infinity],
    [m=>m.index[2]=3], [m=>m.position[6]=1000], [m=>m.uv.set([-1e8,0,0.1,0,1,0])],
    [(_,d)=>d[2]=1048577], [(_,d)=>d[3]=4], [(_,d)=>d[3]=3145731],
    [(_,d)=>d[9]=1], [(_,d)=>d[4]++,601], [(_,d)=>d[6]=d[4],601],
  ]) {
    const h = begin(t);
    assert.ok(h);
    if (stale) assert.equal(e.o3e_tile_add_raw(stale,0),601);
    scope(alloc => {
      assert.equal(e.o3e_tile_add_raw(h,stage(fixture(),alloc)),0);
      const m = fixture();
      if (edit.length === 1) edit(m);
      const p = stage(m,alloc,edit.length === 2 ? desc=>edit(m,desc) : null);
      assert.equal(e.o3e_tile_add_raw(h,p),code,String(edit));
    });
    assert.equal(e.o3e_last_error(0),code);
    assert.equal(e.o3e_tile_finish(h),601);
    assert.equal(e.o3e_tile_blob_len(h),0);
    e.o3e_tile_free(h);
    stale = h;
  }
  const tie = fixture(), zero = fixture();
  zero.position.fill(0);
  zero.index.fill(0);
  const meshes = [tie,zero];
  compare(pack({...t,meshes}).blob,quantise(meshes).meshes);
}
export {module,e,bytes,sha,index,expand,scope,begin,stage,stagePacked,pack,nativeHash,fixture};
if (import.meta.url === new URL(process.argv[1],"file:").href) {
const sample = await expand(index.nodes.find(n=>n.fac));
if (mode === "bench") {
  const tiles = [];
  for (const node of index.nodes.filter(n=>n.lvl===2)) tiles.push(await expand(node));
  assert.equal(tiles.length,25);
  pack(sample);
  quantise(sample.meshes);
  const load = loadavg();
  let js=0, wasmMs=0;
  for (const [i,t] of tiles.entries()) {
    checkHold();
    let ref, out;
    function oracle() {
      const start = performance.now();
      ref = quantise(t.meshes).meshes;
      js += performance.now()-start;
    }
    if (i%2) oracle();
    out = pack(t,true);
    if (!(i%2)) oracle();
    wasmMs += out.ms;
    compare(out.blob,ref);
  }
  console.log(JSON.stringify({load,end:loadavg(),js,wasmMs,ratio:wasmMs/js}));
  assert.ok(wasmMs/js <= 0.4);
} else if (mode === "mutant") {
  compare(pack(sample).blob,quantise(sample.meshes).meshes);
  faults(sample);
} else {
  faults(sample);
  // Exercise a real raw substitution too. Both inputs must split into two parts.
  const pair = sample.meshes.filter(m=>quantise([m]).meshes.length===2).slice(0,2);
  assert.equal(pair.length,2);
  const other = {...pair[1], material:pair[0].material};
  const wrong = pack({...sample,meshes:[other]}).blob;
  assert.throws(()=>compare(wrong,quantise([pair[0]]).meshes),/T-A1 frame/);
  const hashes = {};
  let count=0, floats=0;
  for (const node of index.nodes) {
    checkHold();
    const t = await expand(node);
    const ref = quantise(t.meshes).meshes;
    const {blob} = pack(t);
    compare(blob,ref);
    count += ref.length;
    floats += ref.filter(m=>!m.uvHalf).length;
    hashes[node.id] = sha(Buffer.from(blob));
    assert.equal(hashes[node.id],gold.get(node.id),node.id);
    const control = pack({...t,meshes:ref},false,true);
    assert.ok(Buffer.from(control.blob).equals(Buffer.from(blob)),node.id);
    assert.equal(await nativeHash(t),hashes[node.id],node.id);
  }
  assert.deepEqual([Object.keys(hashes).length,count,floats],[33,1790,874]);
  const digest = sha(JSON.stringify(hashes));
  assert.equal(digest,"cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333");
  console.log({count,floats,digest});
}
}
