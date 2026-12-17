// DEDUCED. Same worker handler, WASM and material table as the child, serially in Node.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {brotliDecompressSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const base=pathToFileURL(resolve(process.argv[2])+'/');
const file=name=>read(new URL(name,base));
const area='tiles/fellspoint/11d01dc0870ed760/';
const index=JSON.parse(file(area+'index.json')),lib=JSON.parse(file(area+'materials.json'));
const {readBlob}=await import(new URL('instr/core_glue.mjs',base));
globalThis.fetch=async name=>{
  assert.equal(name,index.objects.tables);
  return new Response(file(name));
};
globalThis.self={};
await import(new URL('instr/core_worker.mjs',base));
function send(data){
  return new Promise((ok,fail)=>{
    self.postMessage=m=>m.type==='error'||m.fallback?fail(Error(JSON.stringify(m.fallback||m.error))):ok(m);
    self.onmessage({data});
  });
}
const module=await WebAssembly.compile(file('instr/o3e_reader.wasm'));
const maxGroups=index.objects.bake.max_groups;
const ready=await send({type:'init',core:{module,maxGroups,chunkLimit:524288,webgl2:true},
  tablesUrl:index.objects.tables,tablesSha256:index.objects.tables_sha256});
assert(ready.core);
function half(bits){
  const exp=bits>>10&31,m=bits&1023;
  assert(exp!==31,'nonfinite half');
  return (bits&32768?-1:1)*(exp?1024+m:m)*2**((exp||1)-25);
}
async function decode(n,buf,layout){
  const m=await send({type:'tile',id:n.id,buf,root:n.obj.root,facOrigin:n.fac?.origin,quant:true,half:true,layout});
  const {chunks,draws,names}=readBlob(m.blob,{layout,maxGroups});
  const rows=new Map();
  for(const d of draws){
    const c=chunks[d.chunk],name=names[d.material],textured=Object.keys(lib[name].maps||{}).length>0;
    assert(!textured||(c.fmt&2),'textured draw without UV');
    const type=c.fmt&4?Uint16Array:Float32Array;
    const uv=c.fmt&2?new type(m.blob,c.uvOff+2*d.vtxBase*type.BYTES_PER_ELEMENT,2*d.vtxCount):[];
    const idx=c.is===4?Uint32Array:Uint16Array;
    const topology=Array.from(new idx(m.blob,c.idxOff+d.idxStart*c.is,d.idxCount),v=>v-d.vtxBase);
    rows.set(d.class+'/'+d.src,{cls:d.class,meta:[name,d.vtxCount,c.fmt,topology],textured,uv:Array.from(uv,x=>c.fmt&4?half(x):x)});
  }
  assert.equal(rows.size,draws.length,'duplicate class/source');
  return {rows,draws:draws.length,chunks:chunks.length,bytes:m.stats.gpu_bytes};
}
const tiles={};
for(const n of index.nodes){
  const buf=brotliDecompressSync(file(area+n.obj.file));
  const a=await decode(n,buf,0),b=await decode(n,buf,2);
  assert.deepEqual([a.draws,a.bytes,a.rows.size],[b.draws,b.bytes,b.rows.size]);
  const t=tiles[n.id]={draws:a.draws,bytes:a.bytes,chunks0:a.chunks,chunks2:b.chunks,
    facades:0,uvDraws:0,textured:0,components:0,changed:0,maxAbs:[0,0]};
  for(const [src,x] of a.rows){
    const y=b.rows.get(src);
    assert.deepEqual(x.meta,y.meta);
    if(x.cls===2)t.facades++;
    if(x.textured)t.textured++;
    if(!x.uv.length)continue;
    t.uvDraws++;
    for(const [i,v] of x.uv.entries()){
      const diff=Math.abs(v-y.uv[i]);
      assert(Number.isFinite(diff));
      t.components++;if(diff)t.changed++;
      t.maxAbs[i%2]=Math.max(t.maxAbs[i%2],diff);
    }
  }
}
const sum=k=>Object.values(tiles).reduce((s,t)=>s+t[k],0);
assert.deepEqual([Object.keys(tiles).length,sum('facades'),sum('draws'),sum('bytes'),sum('chunks2')],[33,1790,2251,80507314,221]);
assert.deepEqual([sum('uvDraws'),sum('textured'),sum('components')],[2189,1985,7168776]);
console.log(JSON.stringify({tiles,uvDraws:sum('uvDraws'),textured:sum('textured'),components:sum('components'),changed:sum('changed')},null,2));
if(sum('changed'))process.exitCode=1;
