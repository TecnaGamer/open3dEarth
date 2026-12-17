import assert from "node:assert/strict";
import {readO3I} from "./o3i_read.mjs";
import {hgrdDecode} from "./geom_l0.mjs";
function compare(blob, oracle, gridCount) {
  assert.ok(blob.byteLength >= 64, "missing O3TO header");
  const {header, names, chunks, draws} = readBlob(blob);
  const geo = oracle.geo?.meshes ?? [], split = geo.length-gridCount;
  const sources = [geo.slice(0,split),geo.slice(split),oracle.fac?.meshes ?? []];
  assert.equal(draws.length, geo.length + sources[2].length);
  const seen = new Set();
  let bytes = 0;
  for (const d of draws) {
    const c = chunks[d.chunk];
    const m = sources[d.class][d.src];
    assert.ok(m);
    seen.add(d.class + "/" + d.src);
    assert.equal(names[d.material], m.material);
    assert.deepEqual([...d.lo, d.step], [...m.lo, m.step]);
    assert.equal(c.is, m.index.BYTES_PER_ELEMENT);
    assert.equal(d.idxCount, m.index.length);
    assert.equal(4*d.vtxCount, m.pos.length);
    assert.equal(c.fmt, +!!m.nrm + 2*!!m.uv + 4*!!m.uvHalf);
    for (const k of ["pos","nrm","uv"]) if (m[k]) {
      const a = m[k], start = c[k+"Off"] + d.vtxBase * a.byteLength / d.vtxCount;
      assert.ok(Buffer.from(blob,start,a.byteLength).equals(Buffer.from(a.buffer,a.byteOffset,a.byteLength)), k);
    }
    const indices = new m.index.constructor(blob,c.idxOff+c.is*d.idxStart,d.idxCount);
    for (let i=0;i<indices.length;i++) assert.equal(indices[i]-d.vtxBase,m.index[i]);
    const lo=[65535,65535,65535], hi=[0,0,0];
    for(let i=0;i<m.pos.length;i+=4) for(let j=0;j<3;j++){
      lo[j]=Math.min(lo[j],m.pos[i+j]); hi[j]=Math.max(hi[j],m.pos[i+j]);
    }
    assert.deepEqual(d.qmin,lo); assert.deepEqual(d.qmax,hi);
    let rad=0;
    for(let i=0;i<m.pos.length;i+=4){
      let s=0;
      for(let j=0;j<3;j++) s+=(2*m.pos[i+j]-lo[j]-hi[j])**2;
      rad=Math.max(rad,s);
    }
    assert.equal(d.rad2x4,rad);
    bytes+=m.bytes;
  }
  assert.equal(seen.size, draws.length);
  assert.equal(bytes,chunks.reduce((n,c)=>n+c.bytes,0));
  return {bytes, chunks:chunks.length, draws:draws.length, oversize:header.nOversize};
}

import {readFileSync,writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {spawn} from "node:child_process";
import {brotliDecompressSync} from "node:zlib";
import {tile,loadTables,facadeModules,tables} from "./oracle_tile.mjs";
import {instantiate,readBlob,CoreError} from "../../tests/r26d_hybrid.mjs";
import {checkHold} from "./bench_kernels.mjs";
const [wasm,native,site,mode]=process.argv.slice(2);
const module=new WebAssembly.Module(readFileSync(wasm)), core=instantiate(module);
const sha=b=>createHash("sha256").update(b).digest("hex");
const data=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength);
const word=n=>data(Uint32Array.of(n));
const frame=b=>Buffer.concat([word(b.length),b]);
async function nativeDigest(obj,root,level,meshes,limit=524288){
  const parts=[Buffer.of(level),word(limit),Buffer.from(root,"hex"),frame(obj)];
  for(const m of meshes) parts.push(data(Float64Array.of(...m.lo,m.step)),Buffer.of(+m.uvHalf),
    frame(Buffer.from(m.material)),...[m.pos,m.nrm,m.uv,m.index].map(a=>frame(data(a))));
  const child=spawn(native,[],{stdio:["pipe","pipe","inherit"],timeout:30000});
  const buffers=[];
  child.stdout.on("data",b=>buffers.push(b));
  const done=new Promise((resolve,reject)=>{child.once("close",resolve);child.once("error",reject);});
  child.stdin.end(frame(Buffer.concat(parts)));
  assert.equal(await done,0);
  const stdout=Buffer.concat(buffers);
  assert.equal(stdout.readUInt32LE(),0);
  return stdout.subarray(4).toString("hex");
}
if(site){
  const index=JSON.parse(readFileSync(site+"/index.json"));
  assert.equal(index.build,"5b04c17b6c86582b");
  const table=readFileSync(site+"/../../../"+index.objects.tables);
  await loadTables(table,index.objects.tables_sha256);
  const {facadeMeshes,quantise}=await facadeModules();
  const jobs=[],gold={};
  let bytes=0,geo=0,fac=0,oversize=0;
  for(const {id,lvl,obj,fac:part} of index.nodes){
    checkHold();
    assert.match(id,/^[012]_-?\d+_-?\d+$/);
    const b=brotliDecompressSync(readFileSync(site+"/"+obj.file),{maxOutputLength:64<<20});
    const msg={type:"tile",id,root:obj.root,facOrigin:part?.origin,buf:b.buffer.slice(b.byteOffset,b.byteOffset+b.length),quant:true,half:true};
    const js=async()=> (await tile(msg))[0];
    const rust=()=>core.decode(b,obj.root,{},({FACD,BSHL,FMAT})=>
      quantise(facadeMeshes(FACD,BSHL,FMAT,tables,part.origin).meshes,{half:true}).meshes);
    jobs.push({id,lvl,msg,js,rust});
    const oracle=await js(), blob=rust();
    const container=await readO3I(b,new Set(["FACD","BSHL","FMAT","GEO2","GMAT","HGRD"]),obj.root);
    const grid=container.chunks.find(c=>c.type==="HGRD");
    const result=compare(blob,oracle,grid?hgrdDecode(grid.payload).length:0);
    const {header,chunks,draws}=readBlob(blob);
    assert.equal(header.level,lvl);
    assert.equal(header.chunkLimit,524288);
    assert.equal(header.flags,1+(lvl===0?2:0)+(part?12:0));
    geo+=oracle.geo?.meshes.length??0;fac+=oracle.fac?.meshes.length??0;
    bytes+=result.bytes; oversize+=result.oversize;
    gold[id]=sha(Buffer.from(blob));
    assert.equal(await nativeDigest(b,obj.root,lvl,oracle.fac?.meshes??[]),gold[id],id);
    if(process.env.R2_DUMP) writeFileSync(process.env.R2_DUMP+"/"+id+".o3to",Buffer.from(blob));
    for(const [k,c] of chunks.entries()) if(c.bytes>header.chunkLimit) console.log("exception",id,k,c.bytes,draws[c.firstDraw].class,draws[c.firstDraw].src);
    console.log(id,result.chunks,result.bytes,result.draws,result.oversize,Math.max(...chunks.map(c=>c.bytes)),gold[id]);
  }
  console.log({bytes,geo,fac,oversize,digest:sha(JSON.stringify(gold))});
  assert.deepEqual([Object.keys(gold).length,geo,fac,bytes],[33,461,1790,80507314]);
  assert.equal(oversize,36);
  assert.equal(sha(JSON.stringify(gold)),"cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333");
  if(mode==="bench"){
    for(let i=0;i<20;i++) for(const {id,lvl,js,rust} of jobs) if(lvl){
      checkHold();
      const times=[];
      for(const fn of i%2?[rust,js]:[js,rust]){
        const t=performance.now();await fn();times.push(performance.now()-t);
      }
      if(i%2)times.reverse();
      console.log("pair",id,i,...times);
    }
  }
}
