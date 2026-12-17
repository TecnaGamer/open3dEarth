// Legacy worker transport for format 1 and ungrouped format 2.
// All geometry in a facade tile comes from one verified Rust transaction.
import {compileReader,instantiate,readBlob} from "./core_glue.mjs";

export function reader({tablesUrl,tablesSha256,wasmSha256,frame}){
  let loading;
  return ()=>loading??=(async()=>{
    if(!tablesUrl)throw Error("missing tables");
    const url=new URL("./o3e_reader.wasm",import.meta.url);
    // Keep descriptor workers lazy. Only format 1 and standalone codec
    // probes lack a sealed manifest with a wasm digest.
    const {module,tables:bytes}=frame===undefined
      ?await legacyAssets(url,tablesUrl)
      :await compileReader(url,wasmSha256,tablesUrl,tablesSha256);
    const core=instantiate(module);
    core.loadTables(bytes,tablesSha256);
    // The glue may discard an oversized instance after a transaction.
    return {decode(...args){
      try{return core.decode(...args);}
      catch(e){
        if(e.code!==413)throw e;
        core.loadTables(bytes,tablesSha256);
        return core.decode(...args);
      }
    }};
  })();
}

async function legacyAssets(url,tablesUrl){
  const fetchBytes=async url=>{
    const r=await fetch(url);
    if(!r.ok)throw Error("reader asset "+r.status);
    return new Uint8Array(await r.arrayBuffer());
  };
  const [module,tables]=await Promise.all([
    fetchBytes(url).then(b=>WebAssembly.compile(b)),fetchBytes(tablesUrl)
  ]);
  return {module,tables};
}

function unquantised(buffer){
  const v=new DataView(buffer),text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});
  let p=0;
  const word=()=>{p+=4;return v.getUint32(p-4,true);};
  const take=n=>{const a=new Uint8Array(buffer,p,n);p+=n;return a;};
  const array=(Type,n)=>new Type(take(n*4).slice().buffer);
  const meshes=Array.from({length:word()},()=>{
    const material=text.decode(take(word())),nv=word(),ni=word();
    return {material,position:array(Float32Array,nv*3),normal:array(Float32Array,nv*3),
      uv:array(Float32Array,nv*2),index:array(Uint32Array,ni),bytes:nv*32+ni*4};
  });
  if(p!==buffer.byteLength)throw Error("raw length");
  return meshes;
}

export function classic(core,msg){
  const start=performance.now(),stats={},raw=msg.quant?null:{};
  const blob=core.decode(new Uint8Array(msg.buf),msg.root,
    {facOrigin:msg.facOrigin,raw,floatUV:msg.half===false,stats});
  const {draws,chunks,names,header}=readBlob(blob,{layout:0});
  if(!(header.flags&4))throw Error("missing facade draws");
  const geometry=[],facades=raw?unquantised(raw.buffer):[];
  // O3TO sorts by format. The old message contract uses source order
  // and local indices, with independently transferable arrays.
  for(const d of draws.sort((a,b)=>a.class-b.class||a.src-b.src)){
    if(raw&&d.class===2)continue;
    const c=chunks[d.chunk],uvHalf=!!(c.fmt&4);
    const attr=(Type,offset,width)=>new Type(blob,offset+d.vtxBase*width*Type.BYTES_PER_ELEMENT,d.vtxCount*width).slice();
    const pos=attr(Uint16Array,c.posOff,4),nrm=c.fmt&1?attr(Int8Array,c.nrmOff,4):null;
    const uv=c.fmt&2?attr(uvHalf?Uint16Array:Float32Array,c.uvOff,2):null;
    const index=new (c.is===2?Uint16Array:Uint32Array)(blob,c.idxOff+d.idxStart*c.is,d.idxCount).map(i=>i-d.vtxBase);
    const bytes=pos.byteLength+(nrm?.byteLength??0)+(uv?.byteLength??0)+index.byteLength;
    (d.class===2?facades:geometry).push({material:names[d.material],lo:d.lo,step:d.step,pos,nrm,uv,uvHalf,index,bytes});
  }
  const transfer=[];
  function part(meshes){
    if(!meshes.length)return null;
    let triangles=0,gpu_bytes=0;
    for(const m of meshes){
      triangles+=m.index.length/3;gpu_bytes+=m.bytes;
      for(const a of Object.values(m))if(ArrayBuffer.isView(a))transfer.push(a.buffer);
    }
    return {meshes,stats:{triangles,gpu_bytes}};
  }
  const fac=part(facades),geo=part(geometry),ms_total=performance.now()-start;
  Object.assign(fac.stats,{buildings:stats.buildings,ms_check:0,ms_expand:ms_total,ms_quant:0,ms_total});
  if(geo)geo.stats.ms=0;
  return [{type:"tile",id:msg.id,fac,geo,stats:{ms_total,ms_check:0}},transfer];
}
