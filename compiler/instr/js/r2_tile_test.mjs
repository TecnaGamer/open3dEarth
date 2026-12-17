import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {geometry,object} from "./r2_tile_fixture.mjs";
import {instantiate,CoreError,readBlob} from "../../tests/r26d_hybrid.mjs";
import {checkHold} from "./bench_kernels.mjs";
checkHold();
const module=new WebAssembly.Module(readFileSync(process.argv[2]));
const core=instantiate(module);
let refused=0;
function rejects(fn,code,stage){
  assert.throws(fn,e=>e instanceof CoreError && e.code===code && e.stage===stage);
  refused++;
}
// Tiny valid modules exporting only () -> i32 with the wrong ABI constant.
for(const version of [1,2]){
  const mod=new WebAssembly.Module(Uint8Array.of(0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,
    3,2,1,0,7,19,1,15,...Buffer.from("o3e_abi_version"),0,0,10,6,1,4,0,65,version,11));
  rejects(()=>instantiate(mod),601,"abi");
}
const parts=(...tags)=>object(tags.map(t=>[t,Buffer.of(1)]));
const fac=parts("FACD","BSHL","FMAT");
const decode=({buf,root},meshes=[],chunkLimit=524288)=>core.decode(new Uint8Array(buf),root,{chunkLimit},()=>meshes);
for(const [i,obj] of [parts("FACD","FACD"),parts("BSHL"),parts("GMAT"),
  geometry(undefined,Buffer.from('["a","b"]')),parts("GEOM"),parts("IDS "),fac].entries())
  rejects(()=>decode(obj),200+i,i===6?"finish":"begin");
function mesh(n=3,uvHalf=true){
  const pos=new Uint16Array(4*n);pos.set([3,0,0,0,0,9,0,0,0,0,8,0]);
  return {material:"",step:1,lo:[0,0,0],pos,nrm:new Int8Array(4*n),uvHalf,
    uv:uvHalf?new Uint16Array(2*n):new Float32Array(2*n),
    index:n>65535?Uint32Array.of(0,1,n-1):Uint16Array.of(0,1,n-1)};
}
const a=mesh();
const pack=(ms,limit)=>readBlob(decode(fac,ms,limit));
const pair=decode(fac,[a,a],108);
const {header,chunks,draws,names}=readBlob(pair);
assert.deepEqual(names,[""]);
assert.equal(chunks.length,1);
assert.deepEqual([...new Uint16Array(pair,chunks[0].idxOff,6)],[0,1,2,3,4,5]);
assert.deepEqual(draws[1].qmax,[3,9,8]);
assert.equal(draws[1].rad2x4,154);
const split=decode(fac,[a,a],107);
const multi=readBlob(split);
assert.equal(multi.chunks.length,2);
assert.equal(pack([a,a],53).header.nOversize,2);

// Corrupt private copies. A malformed blob must give the typed refusal, never a RangeError.
function badBlob(source,edit,extra=0){
  const copy=new ArrayBuffer(source.byteLength+extra);
  new Uint8Array(copy).set(new Uint8Array(source));
  edit(Buffer.from(copy));
  rejects(()=>readBlob(copy),601,"badBlob");
}
const {chunksOff,drawsOff,namesOff,namesLen,nMaterials}=header;
badBlob(pair,()=>{},1);
badBlob(pair,b=>b.writeUInt32LE(b.length,8),1);
badBlob(pair,b=>b[namesOff+namesLen]=1);
badBlob(pair,b=>{
  b.writeUInt32LE(107,32);
  b.writeUInt32LE(1,28); // Keep the count correct to isolate the single-draw rule.
});
badBlob(pair,b=>b.writeUInt32LE(65536,chunksOff+8));
badBlob(pair,b=>b.writeUInt32LE(draws[1].vtxBase+1,drawsOff+88+12));
badBlob(pair,b=>b.writeUInt32LE(draws[1].idxStart+1,drawsOff+88+20));
badBlob(pair,b=>b.writeUInt32LE(nMaterials,drawsOff+4));
badBlob(split,b=>{
  const off=multi.header.drawsOff;
  b.writeUInt32LE(1,off+8);
  b.writeUInt32LE(0,off+88+8);
});
badBlob(pair,b=>b.writeUInt32LE(header.flags^1,12));
badBlob(pair,b=>b.writeUInt32LE(1,28));
badBlob(pair,b=>b.writeBigUInt64LE(1n<<36n,drawsOff+80));
badBlob(pair,b=>b.writeUInt32LE(1,60));
badBlob(split,b=>b.writeUInt32LE(1,multi.header.chunksOff+40+36));
badBlob(split,b=>b.writeUInt32LE(1,multi.header.drawsOff+88+76));
assert.equal(pack([a],53).header.nOversize,1);
assert.deepEqual(pack([a,mesh(3,false)]).chunks.map(c=>c.fmt),[3,7]);
const empty=core.decode(new Uint8Array(fac.buf),fac.root,{noFacades:true},
  ()=>assert.fail("noFacades requested expansion"));
assert.equal(empty.byteLength,64);
assert.equal(readBlob(empty).header.nDraws,0);
rejects(()=>decode(fac,[{...mesh(3,false),uv:new Float32Array(6).fill(NaN)}]),500,"add");
const warm=core.memoryBytes();
assert.equal(pack([mesh(65532),a],2**24).chunks.length,1);
assert.ok(core.memoryBytes()>warm);
assert.equal(pack([mesh(65533),a],2**24).chunks.length,2);
// Split a valid wide draw in two without changing its arenas. This isolates the
// vertex cap from the width, byte limit, arena extent and cumulative count checks.
const wide=decode(fac,[{...mesh(65536),index:Uint32Array.of(0,1,2,3,4,65535)}],2**24);
const wideBlob=readBlob(wide);
assert.equal(wideBlob.chunks[0].is,4);
badBlob(wide,b=>{
  const {dataOff,drawsOff,chunksOff}=wideBlob.header;
  b.copyWithin(dataOff+88,dataOff,wide.byteLength);
  b.copyWithin(dataOff,drawsOff,dataOff);
  for(const off of [8,52,chunksOff+16,chunksOff+20,chunksOff+24,chunksOff+28])
    b.writeUInt32LE(b.readUInt32LE(off)+88,off);
  b.writeUInt32LE(2,24);
  b.writeUInt16LE(2,chunksOff+2);
  b.writeUInt32LE(3,drawsOff+16);
  b.writeUInt32LE(3,drawsOff+24);
  b.writeUInt32LE(1,dataOff+8);
  b.writeUInt32LE(3,dataOff+12);
  b.writeUInt32LE(65533,dataOff+16);
  b.writeUInt32LE(3,dataOff+20);
  b.writeUInt32LE(3,dataOff+24);
},88);
for(const [key,value,code] of [["step",0,500],["step",Infinity,500],["lo",[NaN,0,0],500],
  ["material","é".repeat(128),601],["index",Uint16Array.of(0,1,3),306],["uv",new Uint16Array(6).fill(0x7c00),500],
  ["index",new Uint16Array(3145729),312],["pos",new Uint16Array(4194308),312]])
  rejects(()=>decode(fac,[a,{...a,[key]:value}]),code,"add");
for(const k of ["pos","nrm","uv","index"])
  rejects(()=>decode(fac,[{...a,[k]:a[k].subarray(1)}]),k==="index"?304:601,"add");

// Direct ABI tests bypass JS validation. All descriptor arrays are separate live allocations.
const e=new WebAssembly.Instance(module).exports;
const alloc=n=>{const p=e.o3e_alloc(n);assert.ok(p);return p;};
const mem=(p,n)=>Buffer.from(e.memory.buffer,p,n);
const op=alloc(32),info=alloc(40),pin=alloc(32),d=alloc(72),input=alloc(4096);
mem(op,32)[0]=3;mem(op,32).writeUInt32LE(524288,8);
function begin(obj=fac){
  mem(input,4096).set(new Uint8Array(obj.buf));
  mem(pin,32).set(Buffer.from(obj.root,"hex"));
  return e.o3e_test_begin(input,obj.buf.byteLength,pin,op,info);
}
const {o3e_tile_finish:finish,o3e_tile_free:free,o3e_tile_add_packed:add}=e;
function refusal(actual,code=601){
  assert.equal(actual,code);assert.equal(e.o3e_last_error(0),code);refused++;
}
// last_error persists across successful calls. Probe stale free before any refusal.
const stale=begin();
assert.ok(stale);free(stale);
const live=begin();
assert.ok(live);assert.notEqual(live,stale);assert.equal(live&7,stale&7);
assert.equal(e.o3e_last_error(0),0);
free(stale);refusal(e.o3e_last_error(0));
refusal(finish(live),206);free(live);
const validOpts=Buffer.from(mem(op,32));
for(const [offset,value] of [[2,1],[3,3],[4,1],[4,4],[5,1],[6,1],[10,0],[31,1]]){
  // 524288 is 0x00080000, so clearing byte 10 sets the limit to zero.
  mem(op,32)[offset]=value;
  assert.equal(begin(),0);refusal(e.o3e_last_error(0));
  mem(op,32).set(validOpts);
}
refusal(finish(0));refusal(add(0,d));
const slots=Array.from({length:8},()=>begin());
assert.ok(slots.every(Boolean));assert.equal(begin(),0);refusal(e.o3e_last_error(0),600);
slots.forEach(free);
const h=begin(geometry());
refusal(finish(slots[0]));refusal(add(h,d));free(h);
const fields=[[0,2],[52,24],[56,12],[60,12],[64,6]];
const arrays=fields.map(([,n])=>alloc(n));
function descriptor(){
  const v=mem(d,72);v.fill(0);v.writeUInt32LE(2,4);v.writeDoubleLE(1,32);
  v[40]=7;v[41]=2;v.writeUInt32LE(3,44);v.writeUInt32LE(3,48);
  fields.forEach(([off],i)=>v.writeUInt32LE(arrays[i],off));
}
descriptor();
mem(op,32)[4]=2;
const disabled=begin();
mem(op,32).set(validOpts);
assert.ok(disabled);refusal(add(disabled,d));free(disabled);
for(const [off,n] of fields)for(const size of [n-1,n+1]){
  const p=alloc(size), handle=begin();descriptor();mem(d,72).writeUInt32LE(p,off);
  refusal(add(handle,d));refusal(add(handle,d));refusal(finish(handle));
  assert.equal(e.o3e_tile_blob_len(handle),0);free(handle);e.o3e_free(p,size);
}
const beforeCounts=e.memory.buffer.byteLength;
for(const [off,value,code] of [[40,0,601],[41,4,601],[44,0xffffffff,312],[48,0xffffffff,312]]){
  const handle=begin();descriptor();mem(d,72).writeUInt32LE(value,off);
  refusal(add(handle,d),code);free(handle);
}
assert.equal(e.memory.buffer.byteLength,beforeCounts);
descriptor();
const sealed=begin();
assert.equal(add(sealed,d),0);assert.equal(add(sealed,d),0);assert.equal(finish(sealed),0);
const size=e.o3e_tile_blob_len(sealed);assert.ok(size);
refusal(add(sealed,d));refusal(add(sealed,d));refusal(finish(sealed));
assert.equal(e.o3e_tile_blob_len(sealed),size);free(sealed);free(sealed);
refusal(finish(sealed));
function cycle(i){
  decode(fac,[a]);
  if(i%10===0){
    rejects(()=>decode(parts("FACD")),201,"begin");
    rejects(()=>decode(fac,[{...a,step:0}]),500,"add");
    rejects(()=>decode(fac),206,"finish");
  }
}
for(let i=0;i<100;i++)cycle(i);
const baseline=core.memoryBytes(),before=refused;
for(let i=0;i<10000;i++){if(i%500===0)checkHold();cycle(i);}
assert.equal(core.memoryBytes(),baseline);
console.log({before,refused,baseline,cycles:10000});
// Two individually valid batches together exceed the per-tile vertex cap.
const batch=mesh(65536);
rejects(()=>decode(fac,Array(17).fill(batch)),312,"add");
assert.ok(core.memoryBytes()<64*1024*1024);
assert.equal(pack([a]).header.nDraws,1);
console.log({refused,afterBudget:core.memoryBytes()});
