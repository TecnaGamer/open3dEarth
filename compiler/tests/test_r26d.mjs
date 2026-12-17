// Invoked by test_r25c_walls.mjs all --integrated. No real records written.
import {spawn} from "node:child_process";
import {decodeRecords} from "../instr/js/o3i_facade.mjs";
import assert from "node:assert/strict";
import {readFileSync as read,writeFileSync,rmSync} from "node:fs";
import {brotliDecompressSync} from "node:zlib";
import {instantiate,readBlob} from "../instr/js/core_glue.mjs";
import * as hybrid from "./r26d_hybrid.mjs";
import {object,withoutFeatures} from "../instr/js/r2_tile_fixture.mjs";
import {readO3I} from "../instr/js/o3i_read.mjs";
import {facadeMeshes} from "../instr/js/reader_hook.mjs";
import {quantise} from "../instr/js/facade_quant.mjs";
import * as E from "../instr/js/facade_expand.mjs";

const bytes=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength);
const tags=["FACD","BSHL","FMAT"];
const zero=[0,0,0];
function synthetic(args){
  const {buf,root}=object(tags.map((t,i)=>[t,args[i]]));
  return {data:Buffer.from(buf),root,origin:zero};
}
function masked(blob,old,layout,fac){
  const parser=old?hybrid.readBlob:readBlob, h=parser(blob,{layout}).header;
  assert.deepEqual([h.abi,h.rulesVersion,h.flags&8,h.flags&4],
    [old?(layout===2?3:2):4,old?0:1,old&&fac?8:0,fac?4:0]);
  const b=withoutFeatures(blob);
  b.fill(0,4,6);b[12]&=~8;b.fill(0,16,20);
  return b;
}
function same(ref,b,label){
  assert(Buffer.isBuffer(b),label+" unexpected refusal "+(typeof b==="number"?b:""));
  if(ref.equals(b))return;
  let i=0;
  while(i<ref.length&&ref[i]===b[i])i++;
  const word=x=>x.subarray(i&~3,(i&~3)+4).toString("hex");
  throw Error("DIFF "+label+" byte="+i+" js="+word(ref)+" rust="+word(b));
}
function owners(blob){
  const {draws,chunks}=readBlob(blob);
  const observed=[],formats=[],bySource=[];
  for(const d of draws){
    const c=chunks[d.chunk];
    const idx=new (c.is===2?Uint16Array:Uint32Array)(blob,c.idxOff,c.ni);
    const pos=new Uint16Array(blob,c.posOff,c.nv*4);
    for(let j=d.idxStart;j<d.idxStart+d.idxCount;j+=3){
      const x=d.lo[0]+d.step*pos[idx[j]*4];
      const owner=[80,0,40].findIndex(v=>Math.abs(v-x)<.01);
      assert(owner>=0);observed.push(owner);formats.push(c.fmt);
      (bySource[d.src]??=[]).push(owner);
    }
  }
  // Source 0,1,2. Half first in pack, then sorted by fmt in out.
  const source=[{owner:0,fmt:3},{owner:1,fmt:7},{owner:2,fmt:3}];
  const partition=[7,3].map(f=>source.filter(t=>t.fmt===f));
  assert.deepEqual(partition.flat().map(t=>t.owner),[1,0,2]);
  const expected=partition.sort((a,b)=>a[0].fmt-b[0].fmt).flat();
  assert.deepEqual(formats,expected.map(t=>t.fmt));
  const verify=a=>{
    for(const [j,t] of expected.entries())if(a[j]!==t.owner)
      throw Error("triangle="+j+" expected="+t.owner+" got="+a[j]);
  };
  verify(observed);
  if(bySource.flat().join()!=="1,0,2")throw Error("partition expected=1,0,2 got="+bySource.flat().join());
  const swap=observed.slice();
  [swap[0],swap[1]]=[swap[1],swap[0]];
  for(const [name,list] of [["prepartition",source.map(t=>t.owner)],["shift",observed.slice(1).concat(observed[0])],["seeded-swap",swap]]){
    assert.throws(()=>verify(list),e=>{
      console.log("ownership",readBlob(blob).header.layout,name,"KILLED",e.message);
      return /triangle=/.test(e.message);
    });
  }
}

export function checks({mode,work,module,math,index,dir,table,tables,sha,field,u32,inputs,fixture,native,wasmRun,feed}){
  const release=new WebAssembly.Module(read(work+"o3e_reader.wasm"));
  const exports=WebAssembly.Module.exports(release).map(e=>e.name);
  assert(exports.includes("o3e_tables_load")&&!exports.some(x=>/test|r25|tile_add/.test(x)));
  const core=instantiate(release), instrumentation=instantiate(module);
  const previous=new WebAssembly.Module(read(work+"abi3.wasm")),old=hybrid.instantiate(previous);
  assert.throws(()=>instantiate(previous),{stage:"abi"});
  const hex=b=>sha(b).toString("hex"),pin=index.objects.tables_sha256;
  const prefix=(k,origin)=>[Buffer.from(k),sha(table),field(table),bytes(Float64Array.from(origin??zero))];
  const dFrame=({data,root,origin},layout,level=2)=>Buffer.concat([...prefix("D",origin),
    Buffer.of(layout,level,layout===2?24:0,0),Buffer.from(root,"hex"),field(data)]);
  function raw(label,args,origin,both){
    const {meshes,triangles}=facadeMeshes(...args,tables,origin);
    const expected=Buffer.concat([u32(meshes.length),...meshes.flatMap(m=>[
      field(Buffer.from(m.material)),u32(m.position.length/3),u32(m.index.length),
      ...[m.position,m.normal,m.uv,m.index].map(bytes)])]);
    const input=Buffer.concat([...prefix("C",origin),...args.map(field)]);
    const [got]=native([input]);
    same(expected,got,label+" C");
    if(both)same(expected,wasmRun(input,expected.length),label+" C wasm");
    return {got,meshes,triangles};
  }
  const decode=(c,t,layout,level=2)=>c.decode(t.data,t.root,{layout,level,facOrigin:t.origin});
  const callback=(t,layout,level=2)=>old.decode(t.data,t.root,{layout,level},({FACD,BSHL,FMAT})=>{
    const raw=facadeMeshes(FACD,BSHL,FMAT,tables,t.origin).meshes;
    return layout===2?raw:quantise(raw,{half:true}).meshes;
  });
  const digest=[new Map(),new Map()], gpu=[0,0];
  let neighbor;
  function blob(t,layout,level,fac,label){
    const ref=callback(t,layout,level);
    const result=decode(core,t,layout,level);
    same(masked(ref,true,layout,fac),masked(result,false,layout,fac),label+" D"+layout);
    same(Buffer.from(result),native([dFrame(t,layout,level)])[0],label+" native D"+layout);
    same(Buffer.from(result),Buffer.from(decode(instrumentation,t,layout,level)),label+" harness D"+layout);
    assert.throws(()=>readBlob(ref),{stage:"badBlob"});
    assert.throws(()=>hybrid.readBlob(result),{stage:"badBlob"});
    for(const offset of [4,12,16,60]){
      const damaged=result.slice(0);
      new Uint8Array(damaged)[offset]^=offset===12?8:1;
      assert.throws(()=>readBlob(damaged),{stage:"badBlob"});
    }
    if(label.startsWith("F/")){
      digest[layout/2].set(t.root,hex(Buffer.from(result)));
      if(layout===2){
        if(neighbor && label==="F/2")assert.throws(()=>same(neighbor,masked(result,false,2,true),"other tile"),/DIFF/);
        neighbor=masked(ref,true,2,true);
      }
    }
    return result;
  }
  const truth=new Map();
  function tile(label,args,t,rows){
    if(label.startsWith("F/")){
      for(const [i,x] of decodeRecords(args[0]).layouts.entries()){
        assert(!truth.has(x.feature_id));
        truth.set(x.feature_id,rows[i][1]);
      }
    }
    const {got,triangles}=raw(label,args,t.origin,true);
    feed(3,got);
    for(const layout of [0,2]){
      const result=blob(t,layout,2,true,label);
      feed(layout===0?4:5,field(Buffer.from(result)));
      if(label==="owners")owners(result);
    }
    return triangles;
  }
  // Bypass the glue. A failed replacement must clear the very same
  // instance, even if the caller retries without creating a new worker.
  function state(){
    const e=new WebAssembly.Instance(module).exports;
    const allocations=[];
    const mem=(p,n)=>Buffer.from(e.memory.buffer,p,n);
    function alloc(b){
      const p=e.o3e_alloc(b.length);
      assert(p);allocations.push([p,b.length]);mem(p,b.length).set(b);return p;
    }
    const t=synthetic(inputs("parents"));
    const obj=alloc(t.data),root=alloc(Buffer.from(t.root,"hex")),info=alloc(Buffer.alloc(40));
    const op=alloc(Buffer.alloc(40));
    const opts=()=>mem(op,40);
    opts().set([4,0,0,2,1]);opts().writeUInt32LE(524288,8);
    const begin=()=>e.o3e_tile_begin(obj,t.data.length,root,op,info);
    function refuse(code){
      mem(info,40).fill(0xa5);
      assert.equal(begin(),0);assert.equal(e.o3e_last_error(0),code);
      assert(mem(info,40).every(b=>b===0xa5));
    }
    opts()[0]=3;refuse(601);opts()[0]=4;
    refuse(413);
    const load=(data,hash=sha(data))=>e.o3e_tables_load(alloc(data),data.length,alloc(hash));
    for(const [code,data] of [[403,Buffer.from("{}")],[404,table],[405,Buffer.from(table.toString().replace("o3e-facade@1","o3e-facade@2"))]]){
      assert.equal(load(table),0);
      const h=begin();assert(h);
      assert.equal(load(data,code===404?Buffer.alloc(32):sha(data)),code);
      refuse(413);
      // The open transaction owns its draws and cannot observe new tables.
      assert.equal(e.o3e_tile_finish(h),0);assert(e.o3e_tile_blob_len(h)>64);
      e.o3e_tile_free(h);
      assert.equal(e.o3e_tile_blob_len(h),0);
    }
    assert.equal(load(table),0);
    opts().writeDoubleLE(Infinity,16);refuse(601);opts().writeDoubleLE(0,16);
    opts()[4]=5;
    for(const k of ["zero","silent"]){
      const {data,root}=synthetic(inputs(k));
      const h=e.o3e_tile_begin(alloc(data),data.length,alloc(Buffer.from(root,"hex")),op,info);
      assert(h);assert.equal(e.o3e_tile_raw(h,info),0);
      assert.equal(e.o3e_tile_finish(h),206);
      assert.equal(e.o3e_tile_raw(h,info),0);assert.equal(e.o3e_tile_blob_len(h),0);
      e.o3e_tile_free(h);
    }
    const baseline=e.r25_live();
    for(let i=0;i<10;i++){
      const h=begin();assert(h);
      assert.equal(e.o3e_tile_raw(h,info),0);
      assert.equal(e.o3e_tile_finish(h),0);
      assert(e.o3e_tile_raw(h,info));assert(mem(info,4).readUInt32LE()>4);
      e.o3e_tile_free(h);
      assert.equal(e.o3e_tile_raw(h,info),0);
      assert.equal(e.r25_live(),baseline);
    }
    for(const pair of allocations)e.o3e_free(...pair);
  }
  function refusals(){
    state();
    const parent=synthetic(inputs("parents"));
    const load=c=>c.loadTables(table,pin);
    for(const c of [core,instrumentation]){
      for(const layout of [0,2])assert.throws(()=>decode(c,parent,layout),{code:413});
      for(const [code,data] of [[403,Buffer.from("{}")],[404,table],[405,Buffer.from(table.toString().replace("o3e-facade@1","o3e-facade@2"))]]){
        load(c);readBlob(decode(c,parent,0));
        assert.throws(()=>c.loadTables(data,code===404?"0".repeat(64):hex(data)),{code});
        assert.throws(()=>decode(c,parent,0),{code:413});
      }
      load(c);
      assert.throws(()=>decode(c,{...parent,origin:null},0),{code:601});
      assert.throws(()=>decode(c,{...parent,origin:[NaN,0,0]},0),{code:601});
      for(const layout of [0,2]){
        readBlob(decode(c,parent,layout));
        const skipped=c.decode(parent.data,parent.root,{layout,noFacades:true,level:2});
        assert.equal(readBlob(skipped).draws.length,0);
      }
    }
    const [,sh,fm]=inputs("parents");
    const bad=Object.entries(JSON.parse(fixture("faults.json"))).map(([k,code])=>[k,code,[fixture(k+".bad"),sh,fm]]);
    const [a,s]=inputs("valid");
    bad.push(["scale",411,[a,s,fixture("scale.badfm")]],["zero",206,inputs("zero")],["silent",206,inputs("silent")]);
    for(const layout of [0,2]){
      readBlob(decode(core,synthetic(inputs("valid")),layout));
      const frames=[];
      for(const [name,code,args] of bad){
        const t=synthetic(args);
        if(code===206)assert.throws(()=>callback(t,layout),{code});
        for(const c of [core,instrumentation])assert.throws(()=>decode(c,t,layout),{code},name);
        const input=dFrame(t,layout);
        assert.equal(wasmRun(input,65536),code,name);
        frames.push(input);
      }
      assert.deepEqual(native(frames),bad.map(r=>r[1]));
      readBlob(decode(core,parent,layout));
    }
    console.log("T-6d-7 PASS",bad.length,"per layout");
  }
  async function* tiles(){
    for(const [i,n] of index.nodes.entries()){
      const {obj,lvl,fac}=n;
      const data=brotliDecompressSync(read(dir+"/"+obj.file),{maxOutputLength:64<<20});
      yield {data,root:obj.root,origin:fac?.origin,id:n.id,i,level:lvl};
    }
  }
  async function special(){
    if(mode==="timing")return timing();
    try{
      if(mode==="owners"||mode==="clean"){
        const args=inputs("owners");
        const {meshes}=facadeMeshes(...args,tables,zero);
        assert.equal(meshes.length,1);
        const [m]=meshes;
        assert.deepEqual([0,3,6].map(j=>m.position[3*m.index[j]]),[80,0,40]);
        for(const layout of [0,2]){
          const [out]=native([dFrame(synthetic(args),layout)]);
          assert(Buffer.isBuffer(out));
          try{owners(Uint8Array.from(out).buffer);}
          catch(e){throw Error("DIFF owners D"+layout+" "+e.message);}
        }
      }
      if(mode==="zones"||mode==="clean"){
        const fixture=inputs("zones");
        assert.equal(facadeMeshes(...fixture,tables,zero).meshes.length,4);
        raw("zones",fixture,zero,false);
      }
      if(mode==="F"||mode==="clean")for await(const t of tiles())if(t.origin){
        const {chunks}=await readO3I(t.data,new Set([...tags,"GEO2","GMAT","HGRD"]),t.root);
        raw("F/"+(t.i+1),tags.map(tag=>chunks.find(c=>c.type===tag).payload),t.origin,false);
      }
    }catch(e){
      if(!e.message.startsWith("DIFF "))throw e;
      console.error(e.message);process.exit(1);
    }
    console.log("clean PASS",mode);
  }
  if(mode==="all")refusals();
  async function timing(){
    // Single paired pass. Decompression, compilation and table load outside timing.
    core.loadTables(table,pin);
    const rows=[];
    for await(const t of tiles())if(t.origin){
      const row=[t.i+1];
      for(const layout of [0,2]){
        const pair=[];
        for(const arm of rows.length%2?[1,0]:[0,1]){
          const start=performance.now();
          const b=arm?decode(core,t,layout):callback(t,layout);
          pair[arm]=performance.now()-start;
          assert(b.byteLength);
        }
        row.push(...pair.map(x=>x.toFixed(3)));
      }
      rows.push(row);
    }
    assert.equal(rows.length,24);
    console.log("ordinal,hybrid0_ms,core0_ms,hybrid2_ms,core2_ms");
    for(const row of rows)console.log(row.join(","));
  }
  async function finish(){
    const path="/home/tecnagamer/open3dearth-data/instr3/truth";
    const {buildings}=JSON.parse(read(path+"/truth.json"));
    assert.equal(truth.size,1177);assert.equal(buildings.length,1177);
    const input=Buffer.concat(buildings.map(b=>truth.get(b.fid)));
    const dest=work+"fidelity-"+process.pid+".json";
    rmSync(dest,{force:true});
    const child=spawn(process.execPath,["compiler/instr/js/facade_check.mjs",path,
      "--mode","format","--rounds","0","--rust-arrays","--json",dest],{stdio:["pipe","ignore","inherit"],timeout:120000});
    const done=new Promise((resolve,reject)=>{
      child.once("error",reject);
      child.stdin.once("error",reject);
      child.once("close",resolve);
    });
    child.stdin.end(input);
    const status=await done;
    assert.equal(status,0);
    const report=JSON.parse(read(dest));
    console.log("F-I1",report.buildings,report.equivalence);
    assert.equal(report.buildings,1177);assert(report.equivalence.pass);
    const maps=Array.from({length:6},()=>({}));
    const lines=["ordinal,layout,engine_abi3,core_math_abi3,rust_abi4,changed_f32,first_changed_draw"];
    const floats=async t=>{
      if(!t.origin)return 0;
      const {chunks}=await readO3I(t.data,new Set([...tags,"GEO2","GMAT","HGRD"]),t.root);
      const args=tags.map(tag=>chunks.find(c=>c.type===tag).payload);
      const expand=()=>facadeMeshes(...args,tables,t.origin).meshes;
      const a=expand();
      E.setMath(null);
      const b=expand();
      E.setMath(math);
      let n=0;
      assert.equal(a.length,b.length);
      for(const [i,m] of a.entries()){
        assert.equal(m.material,b[i].material);
        for(const k of ["position","normal","uv"]){
          assert.equal(m[k].length,b[i][k].length);
          for(let j=0;j<m[k].length;j++)if(!Object.is(m[k][j],b[i][k][j]))n++;
        }
      }
      return n;
    };
    let count=0;
    for await(const t of tiles()){
      const changed=await floats(t);
      count+=changed;
      for(const layout of [0,2]){
        const i=layout/2;
        const ref=callback(t,layout,t.level);
        E.setMath(null);
        const engine=callback(t,layout,t.level);
        E.setMath(math);
        const result=t.origin?decode(core,t,layout,t.level):blob(t,layout,t.level,false,"geometry");
        same(masked(ref,true,layout,!!t.origin),masked(result,false,layout,!!t.origin),"D"+layout);
        const hashes=[engine,ref,result].map((v,j)=>maps[i*3+j][t.id]=hex(Buffer.from(v)));
        if(t.origin)assert.equal(digest[i].get(t.root),hashes[2]);
        const sum=p=>p.chunks.reduce((n,c)=>n+c.bytes,0);
        const p=hybrid.readBlob(engine),q=hybrid.readBlob(ref);
        assert.equal(sum(p),sum(q));
        gpu[i]+=sum(readBlob(result));
        let first="-";
        if(hashes[0]!==hashes[1]){
          first=p.draws.findIndex((d,k)=>{
            const e=q.draws[k];
            if(JSON.stringify(d)!==JSON.stringify(e))return true;
            const range=(b,c,d,key,stride)=>Buffer.from(b,c[key+"Off"]+stride*(key==="idx"?d.idxStart:d.vtxBase),
              stride*(key==="idx"?d.idxCount:d.vtxCount));
            const c=p.chunks[d.chunk];
            return [["pos",8],["nrm",4],["uv",c.fmt&4?4:8],["idx",c.is]].some(([key,stride])=>
              (key!=="uv"||c.fmt&2)&&(key!=="nrm"||c.fmt&1)&&
              !range(engine,c,d,key,stride).equals(range(ref,q.chunks[e.chunk],e,key,stride)));
          });
          assert(first>=0);
        }
        lines.push([t.i+1,layout,...hashes,changed,first].join(","));
      }
    }
    assert.deepEqual(gpu,[80507314,80507314]);
    const hashes=maps.map(m=>{assert.equal(Object.keys(m).length,33);return hex(JSON.stringify(m));});
    assert.equal(hashes[0],"cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333");
    assert.equal(hashes[3],"d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9");
    console.log("maps",hashes,"GPU",gpu,"changed f32",count);
    writeFileSync(work+"map.csv",lines.join("\n")+"\n");
  }

  return {tile,finish,special};
}
