// Node-only differential harness. Optional R2_DUMP directory receives per-array JS bytes and SHA-256.
import assert from "node:assert/strict";
import {readFileSync, writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {spawn} from "node:child_process";
import {brotliDecompressSync} from "node:zlib";
import {decodeTileObject, loadTables} from "./tile_worker.mjs";
import {readO3I} from "./o3i_read.mjs";
import {decodeGeo2} from "./geo2_decode.mjs";
import {gpuMesh} from "./geom_decode.mjs";
import {hgrdDecode, hgrdMeshes} from "./geom_l0.mjs";
import {checkHold} from "./bench_kernels.mjs";

const [wasm, native, site, bench] = process.argv.slice(2);
const vectors = JSON.parse(readFileSync(new URL("../../../research/places/instr5/test_vectors.json", import.meta.url)));
const sha = b => createHash("sha256").update(b).digest("hex");
const bytes = a => a ? Buffer.from(a.buffer,a.byteOffset,a.byteLength) : Buffer.alloc(0);
const word = x => bytes(Uint32Array.of(x));
const frame = b => Buffer.concat([word(b.length),b]);
const cases = [], l1 = [], manifest = {};
let arrays=0, meshes=0, grids=0, objects=0;
function expected(id, raw, gpu) {
  assert.equal(raw.length,gpu.length);
  const parts=[];
  for (const [k,m] of raw.entries()) {
    const q=gpu[k];
    const fields={material:Buffer.from(q.material??""), meta:Float64Array.of(...q.lo,q.step,q.err.dP_m),
      P:m.P,N:m.N,UV:m.UV,T:m.T,pos:q.pos,nrm:q.nrm,uv:q.uv,index:q.index};
    for(const [field,a] of Object.entries(fields)) {
      const b=bytes(a);
      parts.push(frame(b));
      if(id && a) {
        const key=id+"."+k+"."+field;
        manifest[key]=[a.constructor.name,b.length,sha(b)];
        if(process.env.R2_DUMP) writeFileSync(process.env.R2_DUMP+"/"+key,b);
        if(field!=="material" && field!=="meta") arrays++;
      }
    }
  }
  if(id) meshes+=raw.length;
  return Buffer.concat(parts);
}
function add(label,tag,b,output,code=0) {
  cases.push({label,input:Buffer.concat([Buffer.from(tag),b]),output,code});
}
for(const v of vectors.vectors) {
  const b=Buffer.from(v.geo2_hex,"hex"), g=decodeGeo2(b);
  assert.equal(g.qUm,vectors.q_um);
  assert.equal(g.uvUnits,vectors.uv_units);
  assert.equal(g.meshes.length,1);
  for(const [key,a] of Object.entries(v.decoded)) assert.deepEqual(g.meshes[0][key] && [...g.meshes[0][key]],a);
  add(v.name,"GEO2",b,expected(null,g.meshes,g.meshes.map(m=>gpuMesh(m,g.qUm,g.uvUnits))));
}
function equalBytes(a,b,label) {
  assert.ok(a.equals(b),label+" got "+sha(a)+" expected "+sha(b));
}
// geom_l0.encode(-1,5,10,arange(8).reshape(2,4),first_corner_invalid,[[0,1,0]],["a","b"])
const grid=Buffer.from("0501040402020203011904030305020903010a02010a0301040402030303080804020a0300010700020202080000000102015b2261222c2262225d","hex");
add("masked","HGRD",grid,expected(null,hgrdDecode(grid),hgrdMeshes(grid)));
const bad=(tag,b,code,label)=>add(tag+" "+label,tag,b,null,code);
const flip=(b,i,x)=>{const c=Buffer.from(b);c[i]=x;return c;};
const uv=x=>{
  const a=[];
  while(x>=128){a.push(128+x%128);x=Math.floor(x/128);}
  return Buffer.from([...a,x]);
};
const set=rows=>Buffer.concat([uv(rows.length),...rows.flatMap(([count,b],i)=>[uv(i+1),uv(count),uv(b.length)]),...rows.map(r=>r[1])]);
const make=fields=>set(fields.map(a=>[a.length,Buffer.concat(a.map(uv))]));
const zeros=[0,0,0];
const simple=[[2,1,1000,10000],[3,1,3,3],zeros,zeros,[0,2,0],[0,0,2],zeros,zeros,zeros,zeros,zeros,zeros];
function positive(fields,label) {
  const b=make(fields),g=decodeGeo2(b);
  add(label,"GEO2",b,expected(null,g.meshes,g.meshes.map(m=>gpuMesh(m,g.qUm,g.uvUnits))));
}
positive(simple,"triangle");
// Parallelogram sum 2^53+1 rounds before the third point is subtracted.
const four=[0,0,0,0];
const extreme=[[2,1,1,1],[4,2,0,4],[0,0,0,3,3,0],four,[2**53-2,6,2,0],four,four,[],[],[],[],[]];
assert.equal(decodeGeo2(make(extreme)).meshes[0].P[9],2**52);
positive(extreme,"intermediate rounding");
// Pack also protects the int8 range. Verify geo2::decode alone enforces it.
add("raw control","RAW2",make(simple),Buffer.alloc(0));
bad("RAW2",make(simple.with(9,[256,0,0])),308,"normal +128");
bad("RAW2",make(simple.with(10,[255,0,0])),308,"normal -128");
for(const [i,a,code] of [
  [0,[1,1,1000,10000],303],[0,[2,1,0,1],304],[0,[2,1,1,0],304],[0,[2,0,1,1],304],
  [0,[2,4294967295,1,1],304],[1,[3,0,3,3],305],[1,[3,1,4,3],305],[1,[3,1,3,4],305],
  [1,[3,1,3,0],305],[1,[3,4294967295,3,3],304],[1,[3,1,1,3],304],
  [2,[1,0,0],306],[2,[0,2,0],306],[2,[0,0,35],306],[2,[0,0,1],306],[2,[0,0,33],306],
  [3,[1,0,0],307],[3,[0,0,1],307],[3,[0,0,3],307],
  [4,[2**53-1,2**53-1,0],302],[7,[2**53-1,2**53-1,0],302],
  [9,[256,0,0],308],[10,[0,255,0],308],[11,[0,0,2],308]
]) bad("GEO2",make(simple.with(i,a)),code,JSON.stringify([i,a]));
for (const [tag,b,n] of [["GEO2",make(simple),12],["HGRD",grid,5]]) {
  for(let i=0;i<b.length;i++) bad(tag,b.subarray(0,i),300,"cut "+i);
  bad(tag,Buffer.concat([b,word(0)]),303,"tail");
  bad(tag,Buffer.concat([Buffer.from([128+n,0]),b.subarray(1)]),301,"noncanonical");
  bad(tag,Buffer.alloc(8,255),302,"oversize");
  bad(tag,flip(b,0,n+1),303,"arity");
  for(let i=1;i<=3*n;i+=3) {
    bad(tag,flip(b,i,0),303,"tag "+i);
    bad(tag,flip(b,i+1,b[i+1]+1),tag==="HGRD"&&[7,13].includes(i)?309:304,"count "+i);
    bad(tag,flip(b,i+2,127),300,"length "+i);
  }
}
for(const [i,x,c] of [[16,0,309],[17,4,309],[18,0,309],[19,1,309],[22,2,303],[23,2,303],
  [24,3,304],[27,4,304],[30,9,304],[32,3,309],[33,1,309],[34,1,309],[35,4,304],
  [36,1,310],[37,0,310],[38,6,310],[38,8,310],[47,3,311],[49,255,300],[51,0xff,311]]) {
  bad("HGRD",flip(grid,i,x),c,"field "+i+"="+x);
}
const nested=(shape,run,r)=>make([shape,run,r]);
const hg=(head,g)=>set([[4,Buffer.concat(head.map(uv))],[2,Buffer.alloc(2)],[1,g],[1,Buffer.of(1)],[1,Buffer.from('["a"]')]]);
bad("HGRD",hg([65535,65535,1,1],nested([65536,65536,1,1],[1],[1])),304,"product");
bad("HGRD",hg([1,1,1,1],nested([2,2,1,1],[4294967295],[1,1,1,1])),310,"run bomb");
bad("HGRD",hg([1,1,1,1],nested([2,2,1,1],[4],[2**53-1,2**53-1,1,1])),302,"height overflow");
for(const s of ['{}','[0]','[""]','["x",]','["x"]x','["\\uD800"]','["\\q"]','["'+"😀".repeat(100)+'"]'])
  bad("GMAT",Buffer.from(s),311,s);
const strings=String.raw` ["\ud83d\ude00", "a\/b\t\n\u1234", "é"] `;
add("names","GMAT",Buffer.from(strings),Buffer.concat(JSON.parse(strings).map(s=>frame(Buffer.from(s)))));
for(const nv of [65535,65536]) {
  const nt=Math.ceil(nv/3),a=Array(nv).fill(0);
  positive([[2,1,1,1],[nv,nt,0,nv],a.concat(Array(3*nt-nv).fill(1)),a,a,a,a,[],[],[],[],[]],"width "+nv);
}
// Probe actual varint bodies independently of metadata length failures.
const descriptors=simple.map(a=>[a.length,Buffer.concat(a.map(uv))]);
for(let i=0;i<12;i++){
  const [n,b]=descriptors[i];
  bad("GEO2",set(descriptors.with(i,[n,Buffer.concat([b,Buffer.of(0)])])),303,"extra value "+i);
  bad("GEO2",set(descriptors.with(i,[n,Buffer.concat([Buffer.of(128,0),b.subarray(1)])])),301,"overlong "+i);
}
bad("GEO2",make(simple.with(0,[2,2**53-1,1,1])),302,"max mesh count");
bad("GEO2",set(descriptors.with(2,[2**53-1,Buffer.alloc(3)])),302,"max count");
const repeated=nt=>[[2,1,1,1],[3,nt,0,3],[0,0,0,...Array(nt*3-3).fill(3)],zeros,zeros,zeros,zeros,[],[],[],[],[]];
positive(repeated(256),"incidence limit");
bad("GEO2",make(repeated(257)),312,"incidence work");
const cuts=vectors.vectors.map(v=>Buffer.from(v.geo2_hex,"hex"));
let seed=0x12345678;
for(let i=0;i<1000;i++){
  seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  const b=i%2?grid:cuts[(i>>1)%cuts.length];
  bad(i%2?"HGRD":"GEO2",b.subarray(0,seed%b.length),300,"seeded "+i);
}
if(site) {
  const index=JSON.parse(readFileSync(site+"/index.json"));
  assert.equal(index.build,"5b04c17b6c86582b");
  assert.equal(new Set(index.nodes.map(n=>n.id)).size,33);
  assert.equal(index.nodes.length,33);
  await loadTables(readFileSync(site+"/../../../"+index.objects.tables),index.objects.tables_sha256);
  for(const {id,lvl,obj,fac} of index.nodes) {
    checkHold();
    assert.match(id,/^[012]_-?\d+_-?\d+$/);
    const b=brotliDecompressSync(readFileSync(site+"/"+obj.file),{maxOutputLength:64<<20});
    const {geo}=await decodeTileObject(b,obj.root,fac?.origin);
    const {chunks}=await readO3I(b,new Set(["FACD","BSHL","FMAT","GMAT","GEO2","HGRD"]),obj.root);
    const get=t=>chunks.find(c=>c.type===t)?.payload;
    const raw=get("GEO2")?decodeGeo2(get("GEO2")).meshes:[];
    if(get("HGRD")) {grids++;raw.push(...hgrdDecode(get("HGRD")));}
    add(id,"TILE",Buffer.concat([Buffer.from(obj.root,"hex"),b]),expected(id,raw,geo?.meshes??[]));
    objects++;
    if(lvl===1) l1.push({id,b,root:obj.root,input:cases.at(-1).input});
  }
  assert.equal(l1.length,4);
  if(process.env.R2_DUMP) writeFileSync(process.env.R2_DUMP+"/manifest.json",JSON.stringify(manifest,null,2));
}
checkHold();
const {instance:{exports:e}}=await WebAssembly.instantiate(readFileSync(wasm));
const view=(p,n)=>Buffer.from(e.memory.buffer,p,n);
const alloc=n=>{const p=e.o3e_alloc(n);assert.ok(p);return p;};
const child=spawn(native,[],{stdio:["pipe","pipe","inherit"]});
const chunks=[];
child.stdout.on("data",b=>chunks.push(b));
const done=new Promise((resolve,reject)=>{child.once("close",resolve);child.once("error",reject);});
child.stdin.end(Buffer.concat(cases.map(c=>frame(c.input))));
assert.equal(await done,0);
const result={stdout:Buffer.concat(chunks)};
let off=0;
const codes=new Set();
import {geometry,object} from "./r2_tile_fixture.mjs";
import {instantiate,CoreError} from "./core_glue.mjs";
const builder=instantiate(new WebAssembly.Module(readFileSync(wasm)));
for(const {input,label,output,code} of cases) {
  const n=result.stdout.readInt32LE(off);off+=4;
  const want=code?-code:output.length;
  assert.equal(n,want,"native "+label);
  if(!code){equalBytes(result.stdout.subarray(off,off+n),output,"native "+label);off+=n;}
  const p=alloc(input.length),cap=output?.length||16,out=alloc(cap);
  input.copy(view(p,input.length));view(out,cap).fill(170);
  assert.equal(e.o3e_geo_dump(p,input.length,out,cap),want,"wasm "+label);
  if(code){
    assert.equal(e.o3e_last_error(0),code);
    assert.ok(view(out,cap).every(x=>x===170));
    codes.add(code);
    const tag=input.toString("ascii",0,4), body=input.subarray(4);
    const {buf,root}=tag==="GMAT"?geometry(undefined,body):tag==="HGRD"?object([[tag,body]]):geometry(body);
    assert.throws(()=>builder.decode(new Uint8Array(buf),root,{}),
      err=>err instanceof CoreError && err.stage==="begin" && err.code===code,label);
  }else equalBytes(view(out,n),output,"wasm "+label);
  e.o3e_free(out,cap);e.o3e_free(p,input.length);
}
assert.equal(off,result.stdout.length);
const good=cases[0],p=alloc(good.input.length),out=alloc(good.output.length);
good.input.copy(view(p,good.input.length));
function reuse(){
  assert.equal(e.o3e_geo_dump(p,good.input.length,out,good.output.length),good.output.length);
}
reuse();
const warm=e.memory.buffer.byteLength;
for(let i=0;i<10000;i++)reuse();
assert.equal(e.memory.buffer.byteLength,warm);
equalBytes(view(out,good.output.length),good.output,"reuse");
e.o3e_free(out,good.output.length);e.o3e_free(p,good.input.length);
const refusals={};
for(const {input,code} of cases) if(code) {
  const tag=input.toString("ascii",0,4);
  refusals[tag]=(refusals[tag]??0)+1;
}
assert.equal(codes.size,13);
console.log({objects,meshes,arrays,grids,refusals,classes:codes.size,
  digest:sha(JSON.stringify(manifest))});
if(site) assert.equal(sha(JSON.stringify(manifest)),"4bbdf9c630471fffb6824c2d3ff1c5607895e47ac42d3ee79ab8cee8e226b7fb");
if(bench==="bench") {
  assert.equal(l1.length,4);
  const median=a=>{const b=[...a].sort((x,y)=>x-y);return (b[b.length/2-1]+b[b.length/2])/2;};
  const all=[];
  for(const {id,b,root,input} of l1) {
    const pairs=[];
    const js=async()=>{
      const t=performance.now();
      const out=await decodeTileObject(b,root);
      const dt=performance.now()-t;
      assert.ok(out.geo.meshes.length);
      return dt;
    };
    const rust=()=>{
      const t=performance.now();
      const p=alloc(input.length);
      input.copy(view(p,input.length));
      const rc=e.o3e_geo_dump(p,input.length,0,0);
      e.o3e_free(p,input.length);
      const dt=performance.now()-t;
      assert.equal(rc,0);
      return dt;
    };
    for(let i=-6;i<20;i++) {
      checkHold();
      const pair=i%2?[rust(),await js()].reverse():[await js(),rust()];
      if(i>=0)pairs.push(pair);
    }
    all.push(...pairs);
    console.log(id,JSON.stringify(pairs.map(a=>a.map(x=>+x.toFixed(3)))));
    const j=median(pairs.map(a=>a[0])),w=median(pairs.map(a=>a[1]));
    console.log("median",j,w,w/j);
  }
  const j=median(all.map(a=>a[0])),w=median(all.map(a=>a[1]));
  console.log("pooled",j,w,w/j, "median pair ratio",median(all.map(([a,b])=>b/a)));
}
