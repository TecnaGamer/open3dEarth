// Run from the project root after r25b_inputs.py. Real decoded records and
// uncompressed payloads live only in memory. Diagnostic files contain hashes.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync as read, realpathSync, writeFileSync} from "node:fs";
import {spawnSync} from "node:child_process";
import {brotliDecompressSync} from "node:zlib";
import {decodeRecords, decodeShell, streams} from "../instr/js/o3i_facade.mjs";
import {readO3I,crc32} from "../instr/js/o3i_read.mjs";
import {facadeMeshes} from "../instr/js/reader_hook.mjs";
import {object} from "../instr/js/r2_tile_fixture.mjs";
import {faults, hostile} from "./r25b_faults.mjs";

const scratch = "/tmp/claude-1000/r25b/", target = "/tmp/claude-1000/r25b-target/";
const site = "/home/tecnagamer/open3dearth-data/instr5/site_r24c2";
const build = "11d01dc0870ed760", dir = site + "/tiles/fellspoint/" + build;
const index = JSON.parse(read(dir + "/index.json"));
assert.equal(index.build, build);
assert.equal(index.objects.format, 2);
assert.equal(index.objects.tables, "instr/facade_tables.json");
const table = read(site + "/instr/facade_tables.json");
const sha = b => createHash("sha256").update(b).digest();
assert.equal(sha(table).toString("hex"), index.objects.tables_sha256);
const fixture = f => read(scratch + f);
const [mode = "all", exe = target + "release/r25_decode"] = process.argv.slice(2);
const full = mode === "all";
const wasm = full && new WebAssembly.Instance(new WebAssembly.Module(
  read(target + "wasm32-unknown-unknown/release/o3e_reader.wasm"))).exports;
const cat = (...bs) => Buffer.concat(bs);
const u32 = n => { const b = Buffer.alloc(4); b.writeUInt32LE(n); return b; };
const field = b => cat(u32(b.length), b);
const frame = (m, ...args) => cat(Buffer.from(m), ...args);
const rec = b => frame("I", field(b));
const fac = b => frame("A", field(b));
const fm = (b, n) => frame("M", u32(n), field(b));
const sh = (a, b) => frame("S", field(a), field(b));
const tab = (b, pin = sha(b)) => frame("T", sha(table), field(table), pin, field(b));

// Same self-delimiting grammar as decode_harness.rs, written independently.
function canonical(value, buildings) {
  let bytes = Buffer.alloc(4096), p = 0, numbers = 0, neg = 0;
  const ends = [];
  function room(n) {
    if (p + n <= bytes.length) return;
    const more = Buffer.alloc(Math.max(p + n, 2 * bytes.length));
    bytes.copy(more); bytes = more;
  }
  const f = Buffer.alloc(8);
  function write(v) {
    room(17);
    if (v === null) bytes[p++] = 45;
    else if (typeof v === "boolean") bytes[p++] = v ? 116 : 102;
    else if (typeof v === "number") {
      f.writeDoubleBE(v); bytes[p++] = 110;
      p += bytes.write(f.toString("hex"), p, "ascii");
      numbers++; if (Object.is(v,-0)) neg++;
    } else if (typeof v === "string") {
      const n = Buffer.byteLength(v); room(n + 5);
      bytes[p++] = 115; p = bytes.writeUInt32LE(n,p); p += bytes.write(v,p);
    } else if (Array.isArray(v) || ArrayBuffer.isView(v)) {
      bytes[p++] = 91; p = bytes.writeUInt32LE(v.length,p);
      for (const item of v) { write(item); if (v === buildings) ends.push(p); }
    } else {
      const keys = Object.keys(v).sort((a,b) => Buffer.compare(Buffer.from(a),Buffer.from(b)));
      bytes[p++] = 123; p = bytes.writeUInt32LE(keys.length,p);
      for (const k of keys) { write(k); write(v[k]); }
    }
  }
  write(value);
  return {bytes:bytes.subarray(0,p), ends, numbers, neg};
}

function native(inputs) {
  const proc = spawnSync(exe, [], {input:field(Buffer.concat(inputs.map(field))), timeout:30000, maxBuffer:256<<20});
  assert.equal(proc.status, 0, String(proc.stderr));
  const b = proc.stdout;
  let pos = 0;
  const results = inputs.map(() => {
    const n = b.readInt32LE(pos); pos += 4;
    if (n < 0) return -n;
    pos += n;
    return b.subarray(pos-n,pos);
  });
  assert.equal(pos,b.length);
  return results;
}
let calls = 0;
function wasmRun(input, cap) {
  const p = wasm.o3e_alloc(input.length), out = wasm.o3e_alloc(cap);
  assert(p && out);
  const buf = (start,n) => Buffer.from(wasm.memory.buffer,start,n);
  buf(p,input.length).set(input);
  buf(out,cap).fill(0xa5);
  const before = wasm.r25_live();
  const n = wasm.r25_decode(p,input.length,out,cap);
  assert.equal(wasm.r25_live(),before,"wasm allocation imbalance");
  const result = n < 0 ? -n : Buffer.from(buf(out,n));
  if (n < 0) assert(buf(out,cap).every(x=>x===0xa5),"partial write");
  wasm.o3e_free(p,input.length); wasm.o3e_free(out,cap);
  return result;
}

const manifest = {}, whole = createHash("sha256");
let failure, failedBuildings = 0, failedTiles = 0;
function discrepancy(msg) { failure ??= msg; }
function compare(label, input, expected, count = 0) {
  const {bytes, ends, numbers, neg} = expected;
  const results = [native([input])[0]];
  if (full) results.push(wasmRun(input, bytes.length));
  calls++;
  for (const got of results) {
    if (typeof got === "number") {
      failedTiles++; failedBuildings += count;
      discrepancy(label + " expected=success got=" + got);
    } else if (!got.equals(bytes)) {
      let i = 0;
      while (i < got.length && got[i] === bytes[i]) i++;
      let begin = 0;
      for (const end of ends) {
        if (!got.subarray(begin,end).equals(bytes.subarray(begin,end))) failedBuildings++;
        begin = end;
      }
      const at = bytes.lastIndexOf(110,i);
      const bits = b => b.toString("ascii",at+1,at+17);
      const floats = at >= 0 && i-at <= 16 && [bytes,got].every(b=>/^[0-9a-f]{16}$/.test(bits(b)));
      discrepancy(label + " building=" + (1+ends.findIndex(e=>e>i)) + " byte=" + i +
        (floats ? " js=" + bits(bytes) + " rust=" + bits(got) : " js=" + bytes[i] + " rust=" + got[i]));
    } else {
      assert(sha(got).equals(sha(bytes)));
    }
  }
  manifest[label] = {bytes:bytes.length, numbers, neg, sha256:sha(bytes).toString("hex")};
  if (label.startsWith("F/")) whole.update(field(bytes));
}

function suite(label, a, m, ids, s) {
  const doc = decodeRecords(a), layouts = doc.layouts, n = layouts.length;
  compare(label+"/FACD",fac(a),canonical(doc,layouts),n);
  if (mode === "F") return;
  const mat = decodeRecords(m), rows = decodeRecords(ids), shells = decodeShell(s,layouts);
  assert.equal(mat.b.length,n); assert.equal(rows.length,n);
  compare(label+"/FMAT",fm(m,n),canonical(mat,mat.b),n);
  compare(label+"/IDS",rec(ids),canonical(rows,rows),n);
  compare(label+"/BSHL",sh(a,s),canonical(shells,shells),n);
  if (label==="tie") {
    assert.equal(layouts[0].floors.z0 / .001,2.5);
    assert.equal(shells[0].segs[0].src[2],-.999);
  }
}

if (full || mode==="F" || mode==="measure" || mode==="round") {
  const measured={};
  const roots = new Set();
  let tiles=0, count=0, ties=0, different=0, maxTokens=0;
  for (const {obj,lvl,fac:has} of index.nodes) {
    if (lvl!==2) continue;
    assert(!roots.has(obj.root)); roots.add(obj.root);
    const path=realpathSync(dir+"/"+obj.file);
    assert(path.startsWith(dir+"/"));
    const data=brotliDecompressSync(read(path),{maxOutputLength:64<<20});
    const tags=["FACD","FMAT","IDS ","BSHL"];
    const {chunks}=await readO3I(data,new Set([...tags,"GEO2","GMAT","HGRD"]),obj.root);
    assert.equal(chunks.some(c=>c.type==="FACD"),!!has);
    if (!has) continue;
    const [a,m,ids,s]=tags.map(t=>{
      const found=chunks.filter(c=>c.type===t);
      assert.equal(found.length,1,t); return found[0].payload;
    });
    maxTokens=Math.max(maxTokens,streams(a)[0].c);
    const {layouts}=decodeRecords(a);
    count+=layouts.length;
    let pos=streams(s)[0].s;
    function uvar() {
      let v=0,k=1,c;
      do { c=s[pos++]; v+=(c&127)*k; k*=128; } while (c&128);
      return v;
    }
    assert.equal(uvar(),layouts.length);
    const q=uvar()/1e6;
    for (const l of layouts) {
      const v=l.floors.z0/q;
      if (v-Math.floor(v)===.5) { ties++; if (Math.floor(v)%2===0) different++; }
    }
    if (mode==="measure") {
      const arrays=decodeShell(s,layouts).flatMap(b=>[...b.segs.map(seg=>seg.src),b.restWall,b.restRoof]);
      const input=cat(field(a),field(s),field(Buffer.concat(arrays.map(v=>Buffer.from(v.buffer)))));
      const p=spawnSync("/home/tecnagamer/open3dearth-data/envs/py/bin/python",
        ["-I","-B","compiler/tests/r25b_measure.py"],{input,timeout:30000});
      assert.equal(p.status,0,String(p.stderr));
      const row=JSON.parse(p.stdout);
      for (const [k,v] of Object.entries(row)) measured[k]=(measured[k]??0)+v;
      if (row.affected) measured.tiles=(measured.tiles??0)+1;
      tiles++;
      continue;
    }
    if (mode==="round") {
      const shells=decodeShell(s,layouts);
      compare("F/"+(++tiles)+"/BSHL",sh(a,s),canonical(shells,shells),layouts.length);
    } else suite("F/"+(++tiles),a,m,ids,s);
  }
  assert.equal(roots.size,25); assert.equal(tiles,24); assert.equal(count,1177);
  if (mode==="measure") { assert.equal(measured.ties,ties); assert.equal(measured.affected,different); console.log(measured); }
  if (full) console.log("F", {tiles,count,ties,different,maxTokens,sha256:whole.digest("hex")});
}

if (full || mode==="tie" || mode==="valid") {
  for (const name of full ? ["valid","tie","empty","blank"] : [mode]) {
    const [a,m,ids,s]=["fac","fm","ids","sh"].map(k=>fixture(name+"."+k));
    suite(name,a,m,ids,s);
    if (["empty","blank"].includes(name)) {
      assert.equal(facadeMeshes(a,s,m,JSON.parse(table)).meshes.length,0);
      const {buf,root}=object([["FACD",a],["BSHL",s],["FMAT",m]]);
      for (const layout of [0,2]) {
        const input=frame("E",Buffer.of(layout),Buffer.from(root,"hex"),field(Buffer.from(buf)));
        assert.equal(native([input])[0],206);
        assert.equal(wasmRun(input,32),206);
      }
    }
  }
}
if (full || mode==="helpers") {
  const src=read(new URL("../instr/js/facade_expand.mjs",import.meta.url),"utf8");
  const {truthy,get}=await import("data:text/javascript;base64,"+
    Buffer.from(src+"\nexport {truthy,get};").toString("base64"));
  const cases=[undefined,null,false,true,0,-0,1,-2,NaN,"","x",[],[null],{},{x:null}];
  const expected=cases.flatMap(x=>[truthy(x),x!==null && x!==undefined]);
  expected.push(get({x:null},"x",true),get({x:null},"y",true),
    ...[undefined,null,"","a"].map(x=>x||"key"),...[undefined,null,[],[null]].map(x=>x||[]));
  compare("helpers",frame("H"),{bytes:Buffer.concat(expected.map(x=>canonical(x).bytes)),ends:[]});
}
if (full || mode==="hostile") {
  for (const [name,b] of hostile()) compare(name,rec(b),canonical(decodeRecords(b)));
}
if (full) {
  for (let d=0;d<=15;d++) assert.equal(10**d,Number("1e"+d));
  compare("tables",tab(table),canonical(JSON.parse(table)));
  const extra=cat(Buffer.from(String.raw`{"extra":["\ud83d\ude00",0.00012345678901234567,-0,3.5E-4,true,null],`),table.subarray(1));
  compare("table-escapes",tab(extra),canonical(JSON.parse(extra)));
}
// Integrity faults belong at the container boundary. IDS is ancillary
// in ABI 3, so check its stored CRC with the explicitly opted-in JS reader.
if (full) {
  const parts=[["FACD","fac"],["BSHL","sh"],["FMAT","fm"],["IDS ","ids"]]
    .map(([tag,k])=>[tag,fixture("tie."+k)]);
  const {buf,root}=object(parts), bytes=Buffer.from(buf), pin=Buffer.from(root,"hex");
  const envelope=(b,p=pin)=>frame("E",Buffer.of(0),p,field(b));
  const known=new Set(parts.map(([tag])=>tag));
  const {chunks}=await readO3I(bytes,known,root);
  function refuse(b,code,p=pin) {
    const input=envelope(b,p);
    assert.equal(native([input])[0],code);
    assert.equal(wasmRun(input,32),code);
  }
  refuse(bytes,206);
  refuse(bytes,119,Buffer.alloc(32));
  const seal=b=>b.writeUInt32LE(crc32([b.subarray(0,20),b.subarray(24,320)]),20);
  const zero=Buffer.from(bytes); zero.fill(0,32,64); seal(zero); refuse(zero,112);
  const edit=Buffer.from(bytes); edit[64]^=1; refuse(edit,106);
  const swap=Buffer.from(bytes);
  bytes.copy(swap,64,128,192); bytes.copy(swap,128,64,128); seal(swap); refuse(swap,109);
  let flips=0;
  for (const {type,offset,payload} of chunks) {
    for (const i of [0,...streams(payload).filter(x=>x.e>x.s).map(x=>x.s)]) {
      const b=Buffer.from(bytes); b[offset+i]^=1;
      if (type==="IDS ") await assert.rejects(readO3I(b,known,root),/stored-bytes CRC/);
      else refuse(b,114);
      flips++;
    }
  }
  console.log("container flips",flips);
}
if (full || mode==="fault" || mode==="neg" || mode==="reload") {
  const cases=faults({fixture,table,tab,sh,fm,rec,fac,full:mode==="reload"?"reload":mode!=="fault"});
  for (let i=0;i<cases.length;i+=128) {
    const batch=cases.slice(i,i+128), results=native(batch.map(c=>c[1]));
    for (const [j,[name,input,code]] of batch.entries()) {
      const codes=[results[j]];
      if (full) codes.push(wasmRun(input,64));
      for (const got of codes) {
        if (got!==code) discrepancy(name+" expected="+code+" got="+(typeof got==="number"?got:"success"));
      }
      calls++;
    }
  }
  if (full) {
    assert(!failure,failure);
    console.log("refused",cases.length,Object.fromEntries([...new Set(cases.map(c=>c[2]))]
      .map(code=>[code,cases.filter(c=>c[2]===code).length])));
  }
}
if (failure) {
  console.error("DIFF "+failure+(failedBuildings ? " failingBuildings="+failedBuildings : "")+
    (failedTiles ? " refusedTiles="+failedTiles : ""));
  process.exitCode=1;
} else if (full) {
  writeFileSync(scratch+"oracle.json",JSON.stringify(manifest,null,2)+"\n");
  console.log("PASS",calls,"checks",manifest.tables);
}

// Reproduce both frozen maps through the unmodified hybrid facade callback.
// The maps use the existing index order internally. Print aggregate hashes only.
if (mode==="hybrid") {
  const {instantiate}=await import("../instr/js/core_glue.mjs");
  const {quantise}=await import("../instr/js/facade_quant.mjs");
  const core=instantiate(new WebAssembly.Module(read(target+"wasm32-unknown-unknown/release/o3e_reader.wasm")));
  const maps=[{},{}], tables=JSON.parse(table);
  for (const {obj,id,fac:part} of index.nodes) {
    const path=realpathSync(dir+"/"+obj.file);
    assert(path.startsWith(dir+"/"));
    const data=brotliDecompressSync(read(path),{maxOutputLength:64<<20});
    let raw;
    for (const [i,layout] of [0,2].entries()) {
      const blob=core.decode(data,obj.root,{layout},({FACD,BSHL,FMAT})=>{
        raw??=facadeMeshes(FACD,BSHL,FMAT,tables,part.origin).meshes;
        return layout===2 ? raw : quantise(raw,{half:true}).meshes;
      });
      maps[i][id]=sha(Buffer.from(blob)).toString("hex");
    }
  }
  for (const map of maps) assert.equal(Object.keys(map).length,33);
  const hashes=maps.map(map=>sha(JSON.stringify(map)).toString("hex"));
  console.log("hybrid",hashes);
  assert.deepEqual(hashes,["cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333",
    "d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9"]);
}
