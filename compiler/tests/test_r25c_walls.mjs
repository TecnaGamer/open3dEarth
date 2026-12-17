// Offline differential. Only synthetic inputs and aggregate digests go to disk.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync as read,realpathSync} from "node:fs";
import {spawn,spawnSync} from "node:child_process";
import {brotliDecompressSync} from "node:zlib";
import {decodeRecords,decodeShell} from "../instr/js/o3i_facade.mjs";
import {readO3I} from "../instr/js/o3i_read.mjs";
import {facadeMeshes} from "../instr/js/reader_hook.mjs";
import {object} from "../instr/js/r2_tile_fixture.mjs";
import {instantiate,readBlob} from "./r26d_hybrid.mjs";
import {quantise} from "../instr/js/facade_quant.mjs";
import * as fixturesModule from "./r25a_fixtures.mjs";
import * as E from "../instr/js/facade_expand.mjs";

const integrated=process.argv.includes("--integrated");
const proj=integrated||process.argv.includes("--proj");
const arch=process.argv.includes("--arch"),rect=process.argv.includes("--rect"),elements=proj||arch||rect;
const coverage=elements&&!integrated?await import("./r26a_coverage.mjs"):null;
const base="/tmp/claude-1000/"+(integrated?"r26d":proj?"r26c":arch?"r26b":rect?"r26a":"r25c"),work=base+"/",target=base+"-target/";
const [mode="all",exe=target+"release/r25_decode"]=process.argv.slice(2).filter(x=>x!=="--integrated"&&x!=="--rect"&&x!=="--arch"&&x!=="--proj");
const full=mode==="all";
const module=new WebAssembly.Module(read(target+"wasm32-unknown-unknown/release/o3e_reader.wasm"));
const wasm=new WebAssembly.Instance(module).exports, glue=instantiate(module);
assert.equal(wasm.r25_no_fma(),1);
const math={sin:wasm.o3e_sin,cos:wasm.o3e_cos,atan2:wasm.o3e_atan2,hypot:wasm.o3e_hypot,sqrt:wasm.r25_sqrt};
E.setMath(math); E.setStub(!elements);
if(coverage)E.setElementFilter(coverage.selected);
const site="/home/tecnagamer/open3dearth-data/instr5/site_r24c2",build="11d01dc0870ed760";
const dir=site+"/tiles/fellspoint/"+build,index=JSON.parse(read(dir+"/index.json"));
assert.equal(index.build,build); assert.equal(index.objects.format,2);
const table=read(site+"/instr/facade_tables.json"),tables=JSON.parse(table);
const sha=b=>createHash("sha256").update(b).digest();
assert.equal(sha(table).toString("hex"),index.objects.tables_sha256);
const source=read(new URL("../instr/js/facade_expand.mjs",import.meta.url),"utf8");
const internals=await import("data:text/javascript;base64,"+Buffer.from(source+"\nexport {Out,cell,spandrels,archGeom,arc,pyRound}").toString("base64"));
internals.setMath(math);
if(arch){
  // Probe the pure geometry only. Never expand the malformed wire frames in JS.
  const [uc,cy,r,,angles]=internals.archGeom(1,3,2,0);
  assert.equal(r,Infinity);
  const coordinates=internals.arc(uc,cy,r,angles).flat();
  assert.equal(coordinates.length,10);
  assert(coordinates.every(x=>!Number.isFinite(x)));
}
const u32=n=>{const b=Buffer.alloc(4); b.writeUInt32LE(n); return b;};
const field=b=>Buffer.concat([u32(b.length),b]);
const frame=(a,s,m,probe=false,pairs=coverage?.pairs)=>Buffer.concat([Buffer.from(probe?"Q":integrated?"U":pairs?"R":"W"),
  ...(pairs&&!probe?[field(Buffer.from(pairs.flat()))]:[]),sha(table),field(table),field(a),field(s),field(m)]);
const fixture=k=>read(work+k);
const inputs=k=>["fac","sh","fm"].map(ext=>fixture(k+"."+ext));

function native(frames){
  const proc=spawnSync(exe,[],{input:field(Buffer.concat(frames.map(field))),timeout:60000,maxBuffer:256<<20});
  assert.equal(proc.status,0,String(proc.stderr));
  const b=proc.stdout;
  let p=0;
  const out=frames.map(()=>{
    const n=b.readInt32LE(p);p+=4;
    if(n<0)return -n;
    p+=n;return b.subarray(p-n,p);
  });
  assert.equal(p,b.length);
  return out;
}
function wasmRun(input,cap){
  const p=wasm.o3e_alloc(input.length),o=wasm.o3e_alloc(cap);
  assert(p&&o);
  const buf=(p,n)=>Buffer.from(wasm.memory.buffer,p,n);
  buf(p,input.length).set(input);buf(o,cap).fill(0xa5);
  const before=wasm.r25_live(),n=wasm.r25_decode(p,input.length,o,cap);
  assert.equal(wasm.r25_live(),before);
  if(n<0)assert(buf(o,cap).every(x=>x===0xa5));
  const result=n<0?-n:Buffer.from(buf(o,n));
  wasm.o3e_free(p,input.length); wasm.o3e_free(o,cap);
  return result;
}

class Writer{
  b=Buffer.allocUnsafe(2048); p=0;
  room(n){
    if(this.p+n<=this.b.length)return;
    const next=Buffer.allocUnsafe(Math.max(this.b.length*2,this.p+n));
    this.b.copy(next,0,0,this.p);this.b=next;
  }
  word(n){this.room(4);this.p=this.b.writeUInt32LE(n,this.p);}
  name(k){const n=Buffer.byteLength(k);this.word(n);this.room(n);this.p+=this.b.write(k,this.p);}
  numbers(a){this.room(a.length*8);for(const x of a)this.p=this.b.writeDoubleLE(x,this.p);}
  record(t){
    this.room(4);
    for(const k of ["kind","etype","part","sub"])this.b[this.p++]=t[k];
    for(const k of ["seg","wall","elem","nv"])this.word(t[k]);
    this.name(t.name);
    this.room(64*t.nv);
    for(let i=0;i<t.nv;i++){
      for(const a of [t.P,t.N,t.UV]){
        const stride=a===t.UV?2:3;
        for(let j=0;j<stride;j++)this.p=this.b.writeDoubleLE(a[stride*i+j],this.p);
      }
    }
  }
  arrays(mats){
    this.word(mats.size);
    for(const [k,m] of mats){
      this.name(k);this.word(m.nv);
      for(const a of [m.P,m.N,m.UV])this.numbers(a);
      this.word(m.T.length);for(const x of m.T)this.word(x);
    }
  }
  segments(segs){
    this.word(segs.length);
    for(const s of segs){
      this.numbers([...s.n,...s.r,...s.o,s.d,s.phase,s.u0,s.u1,s.v0,s.v1,s.length]);
      this.word(s.src.length);
      s.src.forEach((t,i)=>{for(const p of t)this.numbers(p);for(const p of s.tri2[i])this.numbers(p);});
      const r=s.region;
      this.numbers([r.u0,r.u1,r.v0,r.v1]);this.word(r.t.length);
      r.t.forEach((t,i)=>{for(const p of t)this.numbers(p);this.numbers(r.lo[i]);this.numbers(r.hi[i]);});
    }
  }
  bytes(){return this.b.subarray(0,this.p);}
}
function probe(input,tap){
  const {Out,cell,makeSegments}=internals;
  const segments=makeSegments(input.segs),s=segments[0],o=new Out(input.mats,input.roof,tap);
  const mat=tables.const.MAT_DETAIL,uv=cell("solid_stone_light");
  o.trace.context(0,0,0,15);o.trace.mark(39);
  o.box(mat,s,1,3,2,4,0,.75,"rfblt",uv);
  o.box(mat,s,1,3,2,4,0,.75,"rf");
  const p=[[1,2,3],[1,4,3],[3,4,3],[3,2,3]];
  o.quad(mat,s,p,[1,1,1],uv,true);
  o.quad(mat,s,p,[0,0,1],[...uv.slice(0,3),[1,1]],true);
  return {mats:o.m,rejected:0,segments};
}
const parts=new Map();
function oracle(input,label,check=true,corpus){
  const obs=coverage&&corpus?coverage.observe(corpus,label,input,internals.expandBuilding,tables.const.WALL_PREFIX):null;
  const a=new Writer(),b=new Writer(),c=new Writer();
  const tap=t=>{
    obs?.tap(t);
    a.record(t);
    if(check)parts.set(t.part,(parts.get(t.part)??0)+1);
  };
  const result=(label==="probe"?probe:E.expandBuilding)(input,tap);
  obs?.end();
  const {segments,mats,rejected}=result;
  if(label.startsWith("zones-"))assert.deepEqual([...mats.values()].map(m=>m.nv),[0,8,4,4,8]);
  if(label.startsWith("fill-")){
    for(const poly of internals.spandrels(input.layout.walls[0].elements[0]))
      assert.equal(poly.reduce((n,p)=>n+p[1],0)/poly.length,input.layout.wall_zones[0].v[1]);
  }
  if(label==="ring-0"&&check)assert.deepEqual(segments.map(s=>s.phase),[0,4,-3,0]);
  if(label==="painted-0")assert(Object.is(input.layout.walls[0].elements[0].v[0],-0));
  if(label.includes("-"))assert.equal(rejected,Number(/^(foreign|noCandidate)-/.test(label)));
  a.word(rejected);b.arrays(mats);b.word(rejected);c.segments(segments);
  return [a.bytes(),b.bytes(),c.bytes()];
}

function split(b,n){
  assert(Buffer.isBuffer(b),"unexpected refusal "+(typeof b==="number"?b:""));
  let p=0;
  const rows=Array.from({length:n},()=>[0,1,2].map(()=>{
    const len=b.readUInt32LE(p);p+=4+len;
    return b.subarray(p-len,p);
  }));
  assert.equal(p,b.length);return rows;
}
function difference(a,b,level){
  let i=0;
  while(i<a.length&&a[i]===b[i])i++;
  let p=0,record=0;
  const word=()=>{p+=4;return a.readUInt32LE(p-4);};
  const hex=(buf,pos)=>buf.readBigUInt64LE(pos).toString(16).padStart(16,"0");
  if(level===0){
    while(p<a.length-4){
      record++;
      const tag=a[p+2]+"."+a[p+3];
      p+=16;
      const nv=word(),len=word();p+=len;
      if(i<p)return "record="+record+" tag="+tag+" header="+i+" js="+a[i]+" rust="+b[i];
      if(i<p+64*nv){
        const k=Math.floor((i-p)/8),pos=p+8*k;
        if(pos+8<=b.length)return "record="+record+" tag="+tag+" float="+k+" js="+hex(a,pos)+" rust="+hex(b,pos);
        break;
      }
      p+=64*nv;
    }
  }else if(level===1){
    const count=word();
    if(i<4)return "materials js="+count+" rust="+b.readUInt32LE();
    for(record=1;record<=count;record++){
      const len=word();p+=len;
      if(i<p)return "material="+record+" nameByte="+i+" js="+a[i]+" rust="+b[i];
      const nv=word();p+=64*nv;
      if(i<p)break;
      const ni=word();
      if(i>=p&&i<p+4*ni){
        const k=Math.floor((i-p)/4);
        return "material="+record+" index="+k+" js="+a.readUInt32LE(p+4*k)+" rust="+b.readUInt32LE(p+4*k);
      }
      p+=4*ni;
    }
  }
  return "byte="+i+" js="+a[i]+" rust="+b[i];
}
// Compare actual tap floats on selected elements only. Wall fills share
// the arc computation, so counting whole buildings alone cannot prove this.
const mathDiff={F:{},V:{}};
function compareMath(core,engine,corpus){
  let p=0;
  assert.equal(core.length,engine.length);
  while(p<core.length-4){
    const tag=[core[p+1],core[p+2],core[p+3]].join("/");
    const nv=core.readUInt32LE(p+16), start=p+24+core.readUInt32LE(p+20);
    assert(core.subarray(p,start).equals(engine.subarray(p,start)));
    const end=start+64*nv;
    if(integrated||core[p+1]){
      if(coverage)assert(coverage.selected(core[p+2],core[p+3]));
      const diff=mathDiff[corpus];
      diff[tag]??=0;
      for(let i=start;i<end;i+=8)
        if(!Object.is(core.readDoubleLE(i),engine.readDoubleLE(i)))diff[tag]++;
    }
    p=end;
  }
  assert.equal(p,core.length-4);
}
const levels=["A","B","segments","C","D0","D2"];
const hashes=levels.map(()=>createHash("sha256"));
const byTile=[];
let tileHashes;
function feed(k,data){
  hashes[k].update(data);
  tileHashes[k].update(data);
}
let first,failed=0,engine=0,syntheticEngine=0,neighbor=0,count=0,triangles=0;
function compare(ref,rows,label,names){
  for(const [j,r] of ref.entries()){
    const k=r.findIndex((x,k)=>!x.equals(rows[j][k]));
    if(k<0)continue;
    failed++;
    // Prefer the unaliased five-material zone-gap witness for lazy insertion.
    // Pin the width .86, rise .43, top 3 witness when several arches differ.
    if(first && !(k===1 && names?.[j]==="zones-0") && !(arch && names?.[j]==="archTop-0"))continue;
    first=label+" building="+(j+1)+(names?" fixture="+names[j]:"")+" "+levels[k]+" "+difference(r[k],rows[j][k],k);
  }
}
// An unmatched nonempty selector still executes the element rules. Its
// complete result must match skipping the dispatch, down to empty entries.
function filterControl(items,names,args){
  const disabled=frame(...args,false,[[255,0]]), stub=frame(...args,false,null);
  const [a,b]=native([disabled,stub]);
  assert(a.equals(b)&&a.equals(wasmRun(disabled,a.length))&&a.equals(wasmRun(stub,a.length)));
  const rows=split(a,items.length);
  try {
    E.setElementFilter(()=>false);
    for(const [j,x] of items.entries()){
      const ref=oracle(x,names[j],false);
      assert(ref.every((v,k)=>v.equals(rows[j][k])),names[j]);
    }
    if(proj){
      // Also check every decoded synthetic with every element writer live,
      // including balcony doors and the empty portal lists from earlier slices.
      E.setElementFilter(null);
      const input=frame(...args,false,coverage.allPairs);
      const [all]=native([input]);
      const live=split(all,items.length);
      assert(all.equals(wasmRun(input,all.length)));
      for(const [j,x] of items.entries()){
        const ref=oracle(x,names[j],false);
        assert(ref.every((v,k)=>v.equals(live[j][k])),names[j]);
      }
    }
  } finally {
    E.setElementFilter(coverage.selected);
  }
}
const integration=integrated?(await import("./test_r26d.mjs")).checks({
  mode,work,module,math,site,index,dir,table,tables,sha,field,u32,inputs,fixture,native,wasmRun,feed
}):null;
async function suite(label,[a,s,m],tile){
  const {layouts}=decodeRecords(a),shells=decodeShell(s,layouts),fm=decodeRecords(m);
  const tb={...tables,stone_repeat:fm.lib.stone_repeat};
  E.setTables(tb);internals.setTables(tb);
  const names=label==="V"?JSON.parse(fixture("families.json")):null;
  if(names){
    assert.equal(names.length,proj?293:arch?225:rect?201:171);assert.equal(new Set(names).size,names.length);assert.equal(layouts.length,names.length);
    const {fixtures}=fixturesModule;
    const expected=[0,1,2].flatMap(i=>Object.keys(fixtures(i)).map(k=>k+"-"+i));
    assert.deepEqual(names.slice(0,153),expected);
    assert.deepEqual(names.slice(153,156),["fill-0","fill-1","fill-2"]);
  }
  const n=layouts.length;
  const items=layouts.map((layout,i)=>({layout,...shells[i],...fm.b[i]}));
  if(proj&&names){
    const repeats=items.filter((_,j)=>names[j].startsWith("repeat-"));
    if(full){
      // Isolate the table boundary on a valid synthetic clone. Never expand
      // the malformed wire frames (some have unbounded loops) with JS.
      const x=structuredClone(repeats[0]);
      for(const name of Object.keys(tables.wall_repeat)){
        if(Object.hasOwn(tables.oriel_wall_repeat,name))continue;
        x.layout.walls[0].elements[0].material=name;
        assert.throws(()=>internals.expandBuilding(x),{message:"facade tables: unknown oriel wall "+name});
      }
    }
    assert.deepEqual(repeats.map(x=>x.layout.walls[0].elements[0].material),Object.keys(tables.oriel_wall_repeat).sort());
  }
  if(proj&&label==="hostile"){
    assert.equal(n,16);
    const e=items.slice(10).map(x=>x.layout.walls[0].elements[0]);
    assert.deepEqual(e.slice(1,5).map(x=>x.brackets.spacing),[-1e-5,-0,0,0]);
    assert(!Object.hasOwn(e[5],"windows"));
  }
  if(full&&coverage&&names)filterControl(items,names,[a,s,m]);
  const corpus=names?"V":label.startsWith("F/")?"F":null;
  const ref=items.map((x,j)=>oracle(x,names?.[j]??label,true,corpus));
  const input=frame(a,s,m,label==="probe"),bytes=ref.flat().reduce((n,b)=>n+b.length+4,0);
  const copies=full&&tile?3:1;
  const outputs=native(Array(copies).fill(input));
  const rows=split(outputs[0],n);
  compare(ref,rows,label,names);
  if(full){
    for(const out of outputs)assert(out.equals(outputs[0]),"repeat native");
    for(let i=0;i<copies;i++)assert(outputs[0].equals(wasmRun(input,bytes)),"native vs wasm");
    if(tile){
      tileHashes=levels.map(()=>createHash("sha256"));
      for(const row of rows)row.forEach((b,k)=>feed(k,field(b)));
      if(label.startsWith("F/")||label==="V"){
        if(!names)count+=n;
        E.setMath(null);
        for(const [j,x] of items.entries()){
          const other=oracle(x,label,false);
          if(arch||proj)compareMath(ref[j][0],other[0],corpus);
          if(names){if(!other[0].equals(ref[j][0]))syntheticEngine++;continue;}
          if(!other[0].equals(ref[j][0]))engine++;
          if(!ref[(j+1)%n][0].equals(rows[j][0]))neighbor++;
        }
        E.setMath(math);
      }
      if(integrated)triangles+=integration.tile(label,[a,s,m],tile,rows);
      else await bridge(rows,[a,s,m],tile,label);
      byTile.push([label,n,...tileHashes.map(h=>h.digest("hex"))].join(","));
    }
  }
}

// The existing r2_blob harness reads until EOF. Use asynchronous pipes so
// the parent closes stdin before waiting for the native child to exit.
async function nativeBlob(data,root,layout,meshes){
  const fields=[Buffer.of(2),u32(524288),Buffer.from(root,"hex"),field(data)];
  for(const m of meshes){
    if(layout===0){
      const header=Buffer.alloc(33);
      [...m.lo,m.step].forEach((x,i)=>header.writeDoubleLE(x,8*i));
      header[32]=Number(m.uvHalf);
      fields.push(header);
    }
    fields.push(field(Buffer.from(m.material)));
    const attrs=layout===0?[m.pos,m.nrm,m.uv,m.index]:[m.position,m.normal,m.uv,m.index];
    for(const v of attrs)fields.push(field(Buffer.from(v.buffer,v.byteOffset,v.byteLength)));
  }
  const child=spawn(target+"release/r2_blob",layout===2?["--raw","24"]:[],
    {stdio:["pipe","pipe","inherit"],timeout:30000});
  const chunks=[];
  child.stdout.on("data",b=>chunks.push(b));
  const done=new Promise((resolve,reject)=>{
    child.once("error",reject);
    child.stdin.once("error",reject);
    child.once("close",resolve);
  });
  child.stdin.end(field(Buffer.concat(fields)));
  assert.equal(await done,0);
  const result=Buffer.concat(chunks);
  assert.equal(result.readUInt32LE(),0);
  assert.equal(result.length,36);
  return result.subarray(4);
}

// Test-only bridge from the Rust L-B bytes to existing ABI 3 packing. Compare
// independently against reader_hook on the same decoded inputs and origin.
async function bridge(rows,[a,s,m],{data,root,origin},label){
  const scales=decodeRecords(m).lib.uv_scale;
  const acc=new Map();
  for(const [owner,[,b]] of rows.entries()){
    let p=0;
    const word=()=>{p+=4;return b.readUInt32LE(p-4);};
    const numbers=n=>Array.from({length:n},()=>{p+=8;return b.readDoubleLE(p-8);});
    const nm=word();
    for(let j=0;j<nm;j++){
      const len=word(),name=b.toString("utf8",p,p+len);p+=len;
      const nv=word(),P=numbers(nv*3),N=numbers(nv*3),UV=numbers(nv*2),T=Array.from({length:word()},word);
      if(!nv)continue;
      if(!acc.has(name))acc.set(name,{position:[],normal:[],uv:[],index:[],owners:[]});
      const d=acc.get(name),base=d.position.length/3,sc=scales[name]??[1,1];
      for(let k=0;k<nv;k++){
        d.position.push(P[k*3]-origin[0],P[k*3+2]-origin[2],-(P[k*3+1]-origin[1]));
        d.normal.push(N[k*3],N[k*3+2],-N[k*3+1]);
        d.uv.push(UV[k*2]*sc[0],UV[k*2+1]*sc[1]);
      }
      for(const x of T){assert(x<nv);d.index.push(x+base);}
      assert.equal(T.length%3,0);
      for(let k=0;k<T.length;k+=3)d.owners.push(owner);
      triangles+=T.length/3;
    }
    word();assert.equal(p,b.length);
  }
  const meshes=[...acc].map(([material,d])=>({material,position:new Float32Array(d.position),
    normal:new Float32Array(d.normal),uv:new Float32Array(d.uv),index:new Uint32Array(d.index)}));
  const expected=facadeMeshes(a,s,m,tables,origin).meshes;
  const bytes=v=>Buffer.from(v.buffer,v.byteOffset,v.byteLength);
  assert.equal(meshes.length,expected.length);
  feed(3,u32(meshes.length));
  for(const [i,x] of meshes.entries()){
    assert.equal(x.material,expected[i].material);
    feed(3,field(Buffer.from(x.material)));feed(3,u32(x.position.length/3));feed(3,u32(x.index.length));
    for(const k of ["position","normal","uv","index"]){
      assert(bytes(x[k]).equals(bytes(expected[i][k])),label+" "+k);
      feed(3,bytes(x[k]));
    }
  }
  for(const layout of [0,2]){
    const pack=ms=>glue.decode(data,root,{layout,level:2},()=>layout===2?ms:quantise(ms,{half:true}).meshes);
    const blob=pack(meshes);
    assert(Buffer.from(blob).equals(Buffer.from(pack(expected))));
    const staged=layout===2?meshes:quantise(meshes,{half:true}).meshes;
    const nativeDigest=await nativeBlob(data,root,layout,staged);
    assert(nativeDigest.equals(sha(Buffer.from(blob))),label+" native layout "+layout);
    feed(layout===0?4:5,field(Buffer.from(blob)));
    if(label==="owners"&&layout===2){
      assert.deepEqual([...acc.values()][0].owners,[0,1,2]);
      const {draws,chunks}=readBlob(blob),owners=[],formats=[];
      for(const d of draws){
        const c=chunks[d.chunk];
        const idx=c.is===2?new Uint16Array(blob,c.idxOff,c.ni):new Uint32Array(blob,c.idxOff,c.ni);
        const pos=new Uint16Array(blob,c.posOff,c.nv*4);
        for(let j=d.idxStart;j<d.idxStart+d.idxCount;j+=3){
          const x=d.lo[0]+d.step*pos[idx[j]*4];
          assert([80,0,40].some(v=>Math.abs(v-x)<.01));
          owners.push(x>60?0:x>20?2:1);formats.push(c.fmt);
        }
      }
      console.log("partition",owners,formats);
      assert.deepEqual(owners,[0,2,1]);assert.deepEqual(formats,[3,3,7]);
      assert.equal(new Set(formats).size,2);
    }
  }
}
async function synthetic(k){
  const [a,s,m]=inputs(k);
  const {buf,root}=object([["FACD",a],["BSHL",s],["FMAT",m]]);
  await suite(k==="valid"?"V":k,[a,s,m],{data:Buffer.from(buf),root,origin:[0,0,0]});
}
// Independent frames keep a late 412 from hiding the other three outcomes.
// The oracle must actually draw the cornice but no brackets or dentils.
if(proj&&(full||mode==="guard")){
  const status=[];
  for(const [j,spacing] of [-1e-5,-0,0,0].entries()){
    const args=inputs("guard"+j),[fac,sh,fm]=args;
    const {layouts}=decodeRecords(fac),[layout]=layouts;
    const e=layout.walls[0].elements[0],br=e.brackets;
    assert(Object.is(br.spacing,spacing));
    const q=(e.u[1]-e.u[0]-br.width)/br.spacing;
    const bound=Math.max(1,internals.pyRound(q));
    assert(Object.is(bound,[10000,Infinity,1,NaN][j]));
    const mat=decodeRecords(fm);
    E.setTables({...tables,stone_repeat:mat.lib.stone_repeat});
    const x={layout,...decodeShell(sh,layouts)[0],...mat.b[0]};
    const partsSeen=[];
    E.expandBuilding(x,t=>{if(t.etype)partsSeen.push(t.part);});
    assert.deepEqual(partsSeen,Array(18).fill(33));
    const ref=Buffer.concat(oracle(x,"guard").map(field));
    const input=frame(...args),[out]=native([input]);
    assert(ref.equals(wasmRun(input,ref.length)));
    if(typeof out==="number"){
      assert.equal(out,412);
      status.push(out);
    }else{
      assert(ref.equals(out));
      status.push("success");
    }
  }
  if(status.includes(412)){
    first="guard building=1 A expected=success got="+status.join(",");
    failed=status.filter(x=>x===412).length;
  }
}
if(integrated && !full){
  await integration.special();
  process.exit(0);
}
if(full||mode==="V")await synthetic("valid");
if(full||mode==="probe")await suite("probe",inputs("probe"));
if(full||mode==="hostile")await suite("hostile",inputs("hostile"));
if(full){
  await synthetic("owners");
  await suite("parents",inputs("parents"));
  const [,s,m]=inputs("parents");
  const faults=JSON.parse(fixture("faults.json"));
  assert.equal(Object.keys(faults).length,proj?56:arch?30:rect?20:12);
  if(proj){
    assert.equal(faults["baluster-zero"],412);
    const excluded=Object.keys(tables.wall_repeat).filter(k=>!Object.hasOwn(tables.oriel_wall_repeat,k)).sort();
    assert.equal(excluded.length,15);
    for(const [j,name] of excluded.entries()){
      const key="oriel-table-"+j;
      assert.equal(faults[key],407);
      const e=decodeRecords(fixture(key+".bad")).layouts[14].walls[0].elements[0];
      assert.equal(e.material,name);
    }
  }
  if(arch||proj){assert.equal(faults["portal-arch"],411);assert.equal(faults["surround-ped"],411);assert.equal(faults.rise,409);}
  if(elements){assert.equal(faults["missing-depth"],411);assert.equal(faults["fractional-steps"],411);}
  for(const [key,code] of Object.entries(faults)){
    const input=frame(fixture(key+".bad"),s,m);
    assert.equal(native([input])[0],code,key);assert.equal(wasmRun(input,65536),code,key);
  }
  console.log("refusals",faults);
}
if(full||mode==="F"){
  const roots=new Set();
  let tiles=0,n=0;
  for(const {obj,lvl,fac} of index.nodes){
    if(lvl!==2)continue;
    assert(!roots.has(obj.root));roots.add(obj.root);
    const path=realpathSync(dir+"/"+obj.file);assert(path.startsWith(dir+"/"));
    const data=brotliDecompressSync(read(path),{maxOutputLength:64<<20});
    const tags=["FACD","BSHL","FMAT"];
    const {chunks}=await readO3I(data,new Set([...tags,"GEO2","GMAT","HGRD"]),obj.root);
    assert.equal(chunks.some(c=>c.type==="FACD"),!!fac);
    if(!fac)continue;
    const args=tags.map(t=>{const cs=chunks.filter(c=>c.type===t);assert.equal(cs.length,1);return cs[0].payload;});
    n+=decodeRecords(args[0]).layouts.length;
    await suite("F/"+(++tiles),args,{data,root:obj.root,origin:fac.origin});
  }
  assert.deepEqual([roots.size,tiles,n],[25,24,1177]);
  if(full){
    console.log({engine,syntheticEngine,neighbor,count,triangles,parts:[...parts]});
    assert(engine+syntheticEngine>0&&neighbor>0);
    if(arch||proj)for(const [corpus,tags] of Object.entries(mathDiff)){
      const changed=Object.values(tags).reduce((a,b)=>a+b,0);
      assert(changed>0);
      if(proj){
        assert(tags["14/34/0"]>0);
        if(corpus==="V")assert(tags["10/31/0"]>0 && tags["11/32/0"]>0 && tags["11/32/1"]>0);
      }
      console.log("engine vs core",corpus,changed,JSON.stringify(tags));
    }
    for(const [k,h] of hashes.entries())console.log(levels[k],h.digest("hex"));
    assert.equal(byTile.length,26);
    if(!first)console.log(["corpus,buildings,"+levels.join(","),...byTile].join("\n"));
  }
}
if(integrated)await integration.finish();
if(coverage&&["all","F","V"].includes(mode))coverage.checkCoverage(mode);
E.setElementFilter(null);E.setStub(false);E.setMath(null);
if(first){console.error("DIFF "+first+" failingBuildings="+failed);process.exitCode=1;}
else {assert(parts.size);console.log("clean PASS",mode);}
