// Run via r26e_check.sh. Only synthetic records and aggregate results on disk.
import assert from "node:assert/strict";
import {readFileSync as read,writeFileSync} from "node:fs";
import {spawnSync} from "node:child_process";
import {createHash} from "node:crypto";
import {brotliDecompressSync} from "node:zlib";
import {readBlob,instantiate} from "../instr/js/core_glue.mjs";
import {readO3I,crc32} from "../instr/js/o3i_read.mjs";
import {decodeRecords} from "../instr/js/o3i_facade.mjs";
import {setMath} from "../instr/js/facade_expand.mjs";
import {object,withoutFeatures} from "../instr/js/r2_tile_fixture.mjs";
import {oracle} from "./r26e_oracle.mjs";

const work="/tmp/claude-1000/r26e/",target=work+"target/";
const [mode="all",exe=target+"release/r25_decode"]=process.argv.slice(2);
const full=mode==="all",first=mode==="first";
const site="/home/tecnagamer/open3dearth-data/instr5/site_r24c2";
const dir=site+"/tiles/fellspoint/11d01dc0870ed760/";
const index=JSON.parse(read(dir+"index.json"));
const table=read(site+"/instr/facade_tables.json"),tables=JSON.parse(table);
const sha=b=>createHash("sha256").update(b).digest(),hex=b=>sha(b).toString("hex");
assert.equal(hex(table),index.objects.tables_sha256);
function moduleAt(path){return new WebAssembly.Module(read(path));}
const previous=instantiate(moduleAt(work+"previous.wasm"));
const mod=moduleAt(first?work+"previous.wasm":work+"o3e_reader.wasm");
const core=instantiate(mod);
const e=new WebAssembly.Instance(first?mod:moduleAt(work+"harness.wasm")).exports;
setMath({sin:e.o3e_sin,cos:e.o3e_cos,atan2:e.o3e_atan2,hypot:e.o3e_hypot,sqrt:e.r25_sqrt??Math.sqrt});
for(const arm of [core,previous])arm.loadTables(table,hex(table));
const tags=["FACD","BSHL","FMAT"];
function fixture(label,ids=read(work+label+".ids"),coLocated=true){
  const args=["fac","sh","fm"].map(ext=>read(work+label+"."+ext));
  const parts=[["BSHL",args[1]],["FACD",args[0]],["FMAT",args[2]]];
  if(ids)parts.push(["IDS ",ids]);
  const {buf,root}=object(parts,coLocated);
  return {data:Buffer.from(buf),root,args,origin:[0,0,0],level:2,label,ids};
}
const decode=(arm,t,layout)=>arm.decode(t.data,t.root,{layout,level:t.level,facOrigin:t.origin});
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const field=b=>Buffer.concat([u32(b.length),b]);
function native({data,root,origin,level},layout){
  const input=Buffer.concat([Buffer.from("D"),sha(table),field(table),Buffer.from(Float64Array.from(origin??[0,0,0]).buffer),
    Buffer.of(layout,level,layout===2?24:0,0),Buffer.from(root,"hex"),field(data)]);
  const p=spawnSync(exe,[],{input:field(field(input)),maxBuffer:256<<20,timeout:60000});
  assert.equal(p.status,0,String(p.stderr));
  assert.equal(p.stdout.readInt32LE(),p.stdout.length-4);
  return Uint8Array.from(p.stdout.subarray(4)).buffer;
}
let diff,failed=0;
function compare(t,layout,blob,expected){
  const b=Buffer.from(blob),off=b.readUInt32LE(60);
  assert(off,t.label+" missing FEAT");
  const {draws,chunks,names,features}=readBlob(blob);
  const ids=decodeRecords(t.ids);
  assert.deepEqual(features,ids);
  let cursor=0,fac=0;
  const wrong=new Set(),seen=new Set();
  for(const [i,d] of draws.entries()){
    const a=b.readUInt32LE(48)+88*i,ref=d.class===2?expected[fac++]:null;
    if(d.class===2)assert(ref);
    if(ref)assert.deepEqual([names[d.material],d.src,chunks[d.chunk].fmt,d.idxCount],
      [ref.name,ref.src,ref.fmt,ref.rows.length*3]);
    const hit={object:{material:{name:"x"},userData:{tile:1,draw:d}}};
    assert.equal(b.readUInt32LE(a+28),cursor);
    let j=0;
    for(let k=0;k<b.readUInt32LE(a+76);k++,cursor++){
      const r=off+8+12*cursor,start=b.readUInt32LE(r),n=b.readUInt32LE(r+4),row=b.readUInt32LE(r+8);
      assert.equal(start,d.idxStart+j*3);assert(n>0&&n%3===0);
      for(let end=j+n/3;j<end;j++){
        const owner=ref?ref.rows[j]:0xffffffff;
        if(ref)seen.add(owner);
        if(full){
          hit.faceIndex=d.idxStart/3+j;
          assert.equal(pick(hit).feature,ref?features[owner]:null);
        }
        if(row!==owner){
          wrong.add(owner);
          diff??="DIFF "+t.label+" D"+layout+" draw="+i+" triangle="+j+" expected="+owner+" got="+row;
        }
      }
    }
    assert.equal(j*3,d.idxCount);
  }
  failed+=wrong.size;
  assert.equal(fac,expected.length);assert.equal(cursor,b.readUInt32LE(off));
  if(t.label.startsWith("F/"))assert.equal(seen.size,ids.length);
  if(t.label==="owners")assert.deepEqual(expected.flatMap(d=>d.rows),[0,2,1]);
  return cursor;
}
if(first){
  const t=fixture("owners");
  for(const layout of [0,2]){
    const expected=oracle(t.args,tables,t.origin);
    compare(t,layout,decode(core,t,layout),expected);
  }
}

const pickSource=read("compiler/web/static/reader.js","utf8");
const pick=Function("const S={};"+pickSource.slice(pickSource.indexOf("S.pick=function"),pickSource.indexOf("function rayHit("))+"return S.pick;")();
function picked(b){
  return readBlob(b).draws.flatMap(d=>Array.from({length:d.idxCount/3},(_,k)=>
    pick({object:{material:{name:"x"},userData:{tile:1,draw:d}},faceIndex:d.idxStart/3+k}).feature));
}
function parity(t,layout){
  const b=native(t,layout),w=decode(core,t,layout);
  assert(Buffer.from(b).equals(Buffer.from(w)),t.label+" native vs release wasm");
  readBlob(w);
  assert(withoutFeatures(w).equals(Buffer.from(decode(previous,t,layout))),t.label+" geometry bytes");
  return b;
}
function controls(layout){
  const t=fixture("owners"),b=parity(t,layout),before=picked(b);
  const ids=decodeRecords(t.ids);
  assert.deepEqual(before,[ids[0],ids[2],ids[1]]);
  const removed=fixture("removed"),after=parity(removed,layout);
  assert.deepEqual(picked(after),before.slice(1));
  assert.deepEqual(readBlob(after).features,ids.slice(1));
  assert.deepEqual(picked(parity(fixture("owners",read(work+"blank.ids")),layout)),[null,...before.slice(1)]);
  // Change a payload byte without updating the stored CRC, then repair only
  // CRCs. The digest-only case must still decode as a valid, different IDS.
  const crc=fixture("owners"),digest=fixture("owners");
  const entry=4*64,offset=crc.data.readUInt32LE(entry+24);
  for(const bad of [crc,digest]){
    const p=bad.data.indexOf("key-0",offset);
    assert(p>=offset);bad.data[p+4]=57;
    assert.equal(decodeRecords(bad.data.subarray(offset))[0][2],"key-9");
  }
  const data=digest.data;
  data.writeUInt32LE(crc32([data.subarray(offset)]),entry+20);
  data.writeUInt32LE(crc32([data.subarray(0,20),data.subarray(24,entry+64)]),20);
  const codec=fixture("owners");
  codec.data[entry+6]=1;
  codec.data.writeUInt32LE(crc32([codec.data.subarray(0,20),codec.data.subarray(24,entry+64)]),20);
  for(const bad of [crc,digest,codec,fixture("owners",t.ids,false),...[null,read(work+"removed.ids"),read(work+"wrong.ids"),Buffer.of(1)].map(x=>fixture("owners",x))]){
    const out=parity(bad,layout);
    assert(Buffer.from(out).equals(withoutFeatures(b)));
    assert.deepEqual(picked(out),[null,null,null]);
  }
  const bytes=Buffer.from(b),dr=bytes.readUInt32LE(48),feat=bytes.readUInt32LE(60),r=feat+8;
  assert.equal(bytes.readUInt32LE(feat),3);
  for(const [off,value] of [[60,feat-8],[feat,2],[feat+4,1],[dr+28,1],[dr+76,0],
    [r,3],[r+12,0],[r+12,6],[r+4,0],[r+4,2],[r+4,6],[r+8,3],[r+36,2],[r+40,0xffffffff]]){
    const x=b.slice(0);Buffer.from(x).writeUInt32LE(value,off);
    assert.throws(()=>readBlob(x),{stage:"badBlob"});
  }
  const truncated=b.slice(0,feat);
  assert.throws(()=>readBlob(truncated),{stage:"badBlob"});
  console.log("controls PASS",layout,"shifted rows, blank key, eight ancillary failures, fifteen malformed blobs");
}
if(mode==="controls")for(const layout of [0,2])controls(layout);
const pins=read("research/places/r2/R2-6d_digest_map.csv","utf8").trim().split("\n").slice(1);
const map=["ordinal,layout,r26d,r26e,feat_bytes,runs"],hashes=[{},{}],gpu=[0,0];
let buildings=0,triangles=0,facadeTriangles=0,changes=0;
function check(t){
  const expected=t.args?oracle(t.args,tables,t.origin):null;
  if(t.label==="valid")assert.equal(decodeRecords(t.ids).length,293);
  if(t.label.startsWith("F/")&&t.args){
    facadeTriangles+=expected.reduce((count,d)=>count+d.rows.length,0);
    const n=decodeRecords(t.args[0]).layouts.length;
    assert.equal(n,decodeRecords(t.ids).length);buildings+=n;
  }
  for(const layout of full?[0,2]:[0]){
    const b=full?parity(t,layout):native(t,layout);
    const runs=expected?compare(t,layout,b,expected):0;
    if(t.i!==undefined&&full){
      const {chunks,header}=readBlob(b);
      const old=withoutFeatures(b),prev=hex(old),next=hex(Buffer.from(b));
      const pin=pins[t.i*2+layout/2].split(",");
      assert.deepEqual([String(t.i+1),String(layout),prev],[pin[0],pin[1],pin[4]]);
      assert.equal(prev!==next,!!expected);
      hashes[layout/2][t.id]=next;
      gpu[layout/2]+=chunks.reduce((s,c)=>s+c.bytes,0);
      if(prev!==next)changes++;
      map.push([t.i+1,layout,prev,next,b.byteLength-old.length,runs].join(","));
      if(!layout)triangles+=header.triangles;
    }else if(full)console.log(t.label,layout,"runs",runs,"old",hex(withoutFeatures(b)),"new",hex(Buffer.from(b)));
  }
}
if(full||mode==="clean"||mode==="owners")check(fixture("owners"));
if(full||mode==="clean"||mode==="V")check(fixture("valid"));
if(full||mode==="clean"||mode==="F")for(const [i,n] of index.nodes.entries()){
  if(!full&&!n.fac)continue;
  const {root,file}=n.obj,data=brotliDecompressSync(read(dir+file),{maxOutputLength:64<<20});
  const {chunks}=await readO3I(data,new Set([...tags,"IDS ","GEO2","GMAT","HGRD"]),root);
  const get=tag=>chunks.find(c=>c.type===tag)?.payload;
  check({i,id:n.id,label:"F/"+(i+1),data,root,args:n.fac?tags.map(get):null,ids:get("IDS "),origin:n.fac?.origin,level:n.lvl});
}
if(diff){console.error(diff+" failingBuildings="+failed);process.exit(1);}
if(full){
  assert.equal(buildings,1177);assert.equal(changes,48);assert.equal(map.length,67);
  assert.deepEqual(gpu,[80507314,80507314]);
  for(const layout of [0,2])controls(layout);
  console.log({buildings,triangles,facadeTriangles,changes,gpu,maps:hashes.map(x=>hex(JSON.stringify(x)))});
  writeFileSync(work+"map.csv",map.join("\n")+"\n");
}
console.log("clean PASS",mode);
