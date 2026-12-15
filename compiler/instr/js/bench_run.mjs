// Usage: nice -n 19 node bench_run.mjs DIRECTORY (see test_r0bench.py for builds)
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { getPriority } from "node:os";
import { pathToFileURL } from "node:url";

export const hash=out=>createHash("sha256").update(out).digest("hex");
export function verify(expected,out) {
  if (hash(out)!==expected) throw Error("output hash mismatch: run void");
}

function wasm(k,a,code) {
  const {exports:e}=new WebAssembly.Instance(new WebAssembly.Module(code));
  new Uint8Array(e.memory.buffer,e.arena(),a.byteLength)
    .set(new Uint8Array(a.buffer,a.byteOffset,a.byteLength));
  const out=new Int32Array(e.memory.buffer,e.output(),172000*4);
  return {run:()=>e.run(k,a.byteLength),out};
}

function cold(k,a,code) {
  return new Promise((resolve,reject)=>{
    const worker=new Worker(new URL(import.meta.url),{workerData:{k,a,code}});
    let result;
    worker.on("message",m=>result=m);
    worker.on("error",reject);
    worker.on("exit",status=>status || !result ? reject(Error("cold worker failed")) : resolve(result));
  });
}
function median(a) {
  const sorted=a.slice().sort((x,y)=>x-y);
  return (sorted[14]+sorted[15])/2;
}
function time(fn) {
  const start=performance.now();
  fn();
  return performance.now()-start;
}

async function main(dir) {
  if (getPriority(process.pid)!==19) throw Error("run under nice -n 19, observed "+getPriority(process.pid));
  const {fixture,javascript,checkHold}=await import("./bench_kernels.mjs");
  checkHold();
  const names=["scalar-on","scalar-off","simd-on","simd-off"];
  const binaries=names.map(name=>readFileSync(dir+"/"+name+".wasm"));
  const rows=[];
  for (const k of [1,2,3]) {
    checkHold();
    const a=fixture(k), js=javascript(k,a);
    const first=await cold(k,a,null);
    js.run();
    verify(first.hash,js.out);
    const pairs=[];
    for (const [i,code] of binaries.entries()) {
      checkHold();
      // Distinct valid custom sections discourage cross-worker compiled module reuse.
      const fresh=Buffer.concat([code,Buffer.from([0,3,2,48+k,48+i])]);
      const w=await cold(k,a,fresh);
      if (w.hash!==first.hash) throw Error("cold hash mismatch: run void");
      const impl=wasm(k,a,code);
      for (let j=0;j<4;j++) { js.run(); impl.run(); }
      verify(first.hash,impl.out);
      pairs.push({name:names[i],impl,coldMs:w.ms,j:[],w:[]});
    }
    for (let r=0;r<30;r++) {
      for (let i=0;i<4;i++) {
        checkHold();
        const p=pairs[(i+r)%4];
        if (r%2===0) p.j.push(time(js.run));
        p.w.push(time(p.impl.run));
        if (r%2===1) p.j.push(time(js.run));
      }
    }
    verify(first.hash,js.out);
    for (const p of pairs) {
      verify(first.hash,p.impl.out);
      const warm=median(p.j.map((x,i)=>x/p.w[i])), coldRatio=first.ms/p.coldMs;
      rows.push({k,name:p.name,hash:first.hash,coldJs:first.ms,coldWasm:p.coldMs,coldRatio,
        warmJs:median(p.j),warmWasm:median(p.w),warm,pass:k===3 ? warm>=.9 && coldRatio>=1 : undefined});
    }
  }
  const overhead=rows.filter(r=>r.name.endsWith("-on")).map(r=>{
    const off=rows.find(s=>s.k===r.k && s.name===r.name.replace("-on","-off"));
    return {k:r.k,name:r.name,warmPercent:100*(r.warmWasm/off.warmWasm-1),
      coldPercent:100*(r.coldWasm/off.coldWasm-1)};
  });
  checkHold();
  console.log(JSON.stringify({rows,overhead,node:process.version,ms:performance.now()}));
}
if (!isMainThread && parentPort && workerData?.k) {
  const {k,a,code}=workerData;
  const start=performance.now();
  const impl=code ? wasm(k,a,code) : (await import("./bench_kernels.mjs")).javascript(k,a);
  impl.run();
  const ms=performance.now()-start;
  parentPort.postMessage({ms,hash:hash(impl.out)});
} else if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  await main(process.argv[2]);
}
