// Node worker shim. Deliver a cancellation at a specified MessageChannel turn.
import assert from "node:assert/strict";
import {Worker, parentPort, workerData} from "node:worker_threads";
import {readFileSync} from "node:fs";
import {once} from "node:events";
import {checkHold} from "./bench_kernels.mjs";
import {brotliDecompressSync} from "node:zlib";
import {createHash} from "node:crypto";
import {geometry} from "./r2_tile_fixture.mjs";

if(parentPort){
  globalThis.fetch=async url=>{
    assert.equal(url,"fixture");
    return new Response(workerData.table);
  };
  let instances=0, growth=0, begins=0, turns=0, cancel, trap=false;
  let memory, frees=0;
  const warnings=[];
  console.warn=(...args)=>warnings.push(args);
  const Instance=WebAssembly.Instance;
  WebAssembly.Instance=class {
    constructor(module){
      const e=new Instance(module).exports;
      instances++;
      memory=e.memory;
      this.exports={...e,o3e_tile_free(handle){
        frees++;
        e.o3e_tile_free(handle);
      },o3e_tile_begin(...args){
        begins++;
        if(trap){trap=false;e.o3e_test_trap();}
        const before=e.memory.buffer.byteLength;
        const handle=e.o3e_tile_begin(...args);
        growth+=e.memory.buffer.byteLength-before;
        return handle;
      }};
    }
  };
  const Channel=MessageChannel;
  globalThis.MessageChannel=class extends Channel {
    constructor(){
      super();
      const send=this.port2.postMessage.bind(this.port2);
      this.port2.postMessage=x=>{
        if(++turns===cancel?.turn) self.onmessage({data:{type:"cancel",id:cancel.id}});
        send(x);
      };
    }
  };
  globalThis.self={postMessage(m,tr){
    parentPort.postMessage({...m,instances,begins,frees,turns,growth,warnings:warnings.splice(0)},tr);
    if(m.blob) assert.equal(m.blob.byteLength,0);
  }};
  await import("./core_worker.mjs");
  parentPort.on("message",data=>{
    if(data.test){
      ({cancel,trap}=data.test);turns=0;
      // Shadow only the reported length. Typed array views still use the real backing store.
      if(data.test.bytes) Object.defineProperty(memory.buffer,"byteLength",
        {value:data.test.bytes,configurable:true});
      else if(memory) delete memory.buffer.byteLength;
      return;
    }
    self.onmessage({data});
  });
}else{
  checkHold();
  const module=new WebAssembly.Module(readFileSync(process.argv[2]));
  const {buf,root}=geometry();
  const job=(id,extra={})=>({type:"tile",id,buf,root,quant:true,half:true,...extra});
  async function run(core,test,table,sha){
    const w=new Worker(new URL(import.meta.url),{workerData:{table}});
    const send=m=>w.postMessage(m);
    const next=async()=>{
      const [m]=await once(w,"message");
      if(m.type==="error"){
        // The bad root also fails in the JS fallback, so there is no fallback field.
        assert.equal(m.warnings.length,1);
        assert.deepEqual(m.warnings[0].slice(0,2),["reader core fallback",m.id]);
        assert.deepEqual(m.warnings[0][2],{code:119,stage:"begin",chunk:"",offset:32});
      }else{
        assert.deepEqual(m.warnings,m.fallback?[["reader core fallback",m.id,m.fallback]]:[]);
        if(m.fallback){
          assert.ok(Number.isInteger(m.fallback.code));
          assert.equal(typeof m.fallback.stage,"string");
        }
      }
      return m;
    };
    try{
      send({type:"init",lazy:true,core,tablesUrl:table?"fixture":null,tablesSha256:sha});
      const ready=await next();
      assert.equal(ready.type,"ready");
      assert.equal(ready.core,!!core.module);
      await test(send,next);
    }finally{await w.terminate();}
  }
  await run({module,inject:2},async(send,next)=>{
    send(job(1));send(job(2));send(job(3));
    assert.ok((await next()).blob);
    const m=await next();
    assert.equal(m.id,2);assert.ok(m.geo.meshes.length);
    assert.equal(m.fallback.code,901);
    assert.ok((await next()).blob);
    send(job(4,{quant:false}));
    assert.equal((await next()).fallback.stage,"unsupported");
    send({test:{trap:true}});send(job(5));
    assert.equal((await next()).fallback.stage,"trap");
    send(job(6));
    const fresh=await next();
    assert.ok(fresh.blob);assert.equal(fresh.instances,2);
    send(job(7,{root:"0".repeat(64)}));
    const bad=await next();
    assert.equal(bad.type,"error");
    assert.equal(bad.error,"facade object is not the one the index names");
  });
  await run({module:null},async(send,next)=>{
    send(job(1));assert.equal((await next()).fallback.stage,"no-module");
  });
  await run({module},async(send,next)=>{
    send(job(1));send(job(2));send({type:"cancel",id:2});send(job(3));
    for(const [id,type,begins] of [[1,"tile",1],[2,"cancelled",1],[3,"tile",2]]){
      const m=await next();
      assert.deepEqual([m.id,m.type,m.begins],[id,type,begins]);
    }
    for(const turn of [1,2,3]){
      send({test:{cancel:{turn,id:4}}});send(job(4));
      const m=await next();
      assert.deepEqual([m.id,m.type,m.turns],[4,"cancelled",turn]);
    }
    send(job(4));assert.ok((await next()).blob);
  });
  await run({module},async(send,next)=>{
    // Turn 2 suspends the generator with a live handle. Exhaust all eight slots if it leaks.
    for(let id=1;id<=9;id++){
      send({test:{cancel:{turn:2,id}}});send(job(id));
      const m=await next();
      assert.deepEqual([m.id,m.type,m.turns,m.instances,m.begins,m.frees],
        [id,"cancelled",2,1,id,id]);
    }
    send(job(10));
    const m=await next();
    assert.ok(m.blob);
    assert.deepEqual([m.fallback,m.instances,m.begins,m.frees],[undefined,1,10,10]);
  });
  await run({module},async(send,next)=>{
    const limit=256*1024*1024;
    // Warm up before shadowing byteLength so memory growth cannot replace the buffer.
    for(const [id,bytes,instances] of [[1,0,1],[2,limit,1],[3,limit+65536,1],[4,0,2],[5,0,2]]){
      send({test:{bytes}});send(job(id));
      const m=await next();
      assert.ok(m.blob);
      assert.deepEqual([m.id,m.instances,m.begins,m.fallback],[id,instances,id,undefined]);
    }
  });
  const site=process.argv[3];
  if(site){
    const index=JSON.parse(readFileSync(site+"/index.json"));
    const {obj,fac}=index.nodes.find(n=>n.id==="2_1_1");
    const table=readFileSync(site+"/../../../"+index.objects.tables);
    const b=brotliDecompressSync(readFileSync(site+"/"+obj.file),{maxOutputLength:64<<20});
    const big=job(8,{facOrigin:fac.origin,root:obj.root,buf:b.buffer.slice(b.byteOffset,b.byteOffset+b.length)});
    await run({module},async(send,next)=>{
      send(job(1));const small=await next();assert.ok(small.blob);
      send({type:"warmfac"});
      send({test:{cancel:{turn:3,id:8}}});send(big);
      const cancelled=await next();
      assert.deepEqual([cancelled.type,cancelled.turns],["cancelled",3]);
      send(big);
      const m=await next();
      assert.ok(m.growth>small.growth);
      assert.equal(createHash("sha256").update(new Uint8Array(m.blob)).digest("hex"),
        "3423e2907a636c65269150bd4edf8fc171dec1a8ee560554cff7230f5c88a38c");
      assert.deepEqual([m.stats.chunks,m.stats.draws,m.stats.gpu_bytes,m.stats.oversize],[8,135,4766814,2]);
      send({...big,quant:false});
      const js=await next();
      assert.equal(js.fallback.stage,"unsupported");assert.ok(js.fac.meshes[0].position);
    },table,index.objects.tables_sha256);
  }
  console.log("worker OK");
}
