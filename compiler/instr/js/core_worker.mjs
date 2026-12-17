// Module worker. Only this handler dispatches jobs after tile_worker has loaded.
import {tile} from "./tile_worker.mjs";
import {instantiate, CoreError, checkPlacement} from "./core_glue.mjs";

let core, config, source, loading, unavailable, ordinal=0;
let queue=Promise.resolve();
const pending=new Map();
const now=()=>performance.now();
function warm(){
  return loading ??= (async()=>{
    if(config.tables)return config.tables;
    if(!source.tablesUrl)throw new CoreError(413,"tables");
    const response=await fetch(source.tablesUrl);
    if(!response.ok) throw Error("facade tables "+response.status);
    return new Uint8Array(await response.arrayBuffer());
  })();
}
async function install(){
  const bytes=await warm();
  core.loadTables(bytes,source.tablesSha256);
}
async function init(msg){
  core=loading=unavailable=undefined;ordinal=0;source=msg;
  config=msg.core??{};

  try{
    if(!config.module) throw new CoreError(0,"no-module");
    core=instantiate(config.module);
  }catch(e){
    unavailable=e instanceof CoreError?e:new CoreError(900,"instantiate");
  }
  if(core&&(config.tables||(!msg.lazy&&source.tablesUrl)))await install();
  const ready={type:"ready",frame:source.frame,core:!!core,why:unavailable?.stage};
  if(core&&config.tables)ready.tablesSha256=source.tablesSha256;
  self.postMessage(ready);
}
function checkpoint(job){
  return new Promise(resolve=>{
    const channel=new MessageChannel();
    channel.port1.onmessage=()=>{
      channel.port1.close();channel.port2.close();resolve();
    };
    channel.port2.postMessage(null);
  }).then(()=>check(job));
}
function check(job){
  if(job.cancelled) throw Object.assign(Error("cancelled"),{cancelled:true});
}
async function run(msg,job){
  const {id}=msg, start=now();
  const stats={ms_expand:0,ms_quant:0,ms_copy:0,gpu_bytes:0};
  const pause=()=>checkpoint(job);
  check(job);
  await pause();
  checkPlacement(msg,source.frame);
  const asked=msg.layout===2?2:0;
  let blob,got=asked;
  try{
    if(!core) throw unavailable;
    if(!msg.quant || msg.webgl2===false || config.webgl2===false) throw new CoreError(0,"unsupported");
    if(++ordinal===Number(config.inject)) throw new CoreError(901,"inject");
    const obj=new Uint8Array(msg.buf);
    const attempt=async layout=>{
      const decode=()=>core.decodeAsync(obj,msg.root,
        {layout,level:msg.key?.[0],facOrigin:msg.facOrigin,maxGroups:config.maxGroups,chunkLimit:config.chunkLimit,stats},pause);
      try{return await decode();}
      catch(e){
        if(!(e instanceof CoreError && e.code===413))throw e;
        await install();
        check(job);
        return decode();
      }
    };
    try{
      blob=await attempt(asked);
    }catch(e){
      if(!(e instanceof CoreError && e.code===208 && asked===2))throw e;
      await pause();
      got=0;
      blob=await attempt(got);
      stats.bake={asked,got,code:e.code};
    }
    check(job);
  }catch(e){
    check(job);
    const {code,chunk,offset,stage}=e instanceof CoreError?e:new CoreError(900,
      e instanceof WebAssembly.RuntimeError?"trap":"host");
    const fallback={code,chunk,offset,stage};
    console.warn("reader core fallback",id,fallback);
    // No facade fallback to a different implementation. Only the legacy
    // descriptor transport (unsupported renderer or explicit test injection)
    // can retry a facade tile, on this same Rust reader.
    if(msg.facOrigin && (!core || !["unsupported","inject"].includes(stage)))throw e;
    if(msg.facOrigin)await install();
    check(job);
    const [out,transfer]=await tile(msg,core,source.frame);
    await pause();
    self.postMessage({...out,fallback},transfer);
    return;
  }
  const v=new DataView(blob);
  stats.chunks=v.getUint16(20,true);
  stats.draws=v.getUint32(24,true);
  stats.oversize=v.getUint32(28,true);
  const off=v.getUint32(44,true);
  for(let i=0;i<stats.chunks;i++) stats.gpu_bytes+=v.getUint32(off+(got===2?64:40)*i+32,true);
  await pause();
  stats.ms_total=now()-start;
  stats.ms_core=stats.ms_total-stats.ms_expand-stats.ms_quant-stats.ms_copy;
  self.postMessage({type:"tile",id,blob,stats,layout:got},[blob]);
}

self.onmessage=({data:msg})=>{
  const {type,id}=msg;
  if(type==="cancel"){
    const job=pending.get(id);
    if(job) job.cancelled=true;
    return;
  }
  if(type==="warmfac"){warm().catch(()=>{});return;}
  const job={cancelled:false};
  if(type==="tile") pending.set(id,job);
  queue=queue.then(async()=>{
    try{
      if(type==="init") await init(msg);
      else await run(msg,job);
    }catch(e){
      self.postMessage(job.cancelled?{type:"cancelled",id}:{type:"error",id,error:String(e?.message ?? e)});
    }finally{
      if(pending.get(id)===job) pending.delete(id);
    }
  });
};
