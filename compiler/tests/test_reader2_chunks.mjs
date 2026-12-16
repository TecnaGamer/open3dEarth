// Exercise reader startup, the pool, load/build/warm and eviction without a browser.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {brotliDecompressSync} from 'node:zlib';
import {Worker, parentPort, workerData} from 'node:worker_threads';
import {setTimeout as turn} from 'node:timers/promises';
import {checkHold} from '../instr/js/bench_kernels.mjs';
import {readBlob} from '../instr/js/core_glue.mjs';

if(parentPort){
  globalThis.self={postMessage:(m,tr)=>parentPort.postMessage(m,tr)};
  globalThis.fetch=async url=>{
    assert.equal(url,'https://fixture/instr/facade_tables.json');
    return new Response(readFileSync(workerData.site+'/instr/facade_tables.json'));
  };
  await import(workerData.site+'/'+workerData.url);
  parentPort.on('message',data=>self.onmessage({data}));
}else{
  try{await main();}catch(e){console.error(e);process.exit(1);}
}

async function main(){
  const [site,build]=process.argv.slice(2);
  const T=globalThis.THREE=createRequire(import.meta.url)(site+'/vendor/three.min.js');
  assert.equal(T.REVISION,'147');
  T.GLTFLoader=class {};
  T.OrbitControls=class{target=new T.Vector3();update(){}addEventListener(){}};
  const el={style:{},appendChild(){},addEventListener(){}};
  Object.assign(globalThis,{window:globalThis,document:{getElementById:()=>el,createElement:()=>el},
    innerWidth:800,innerHeight:600,addEventListener(){},requestAnimationFrame(){}});
  Object.defineProperty(globalThis,'navigator',{value:{hardwareConcurrency:2,userAgent:''}});
  // Expose closure state only in the test. Keep the real asynchronous start() and module import.
  const src=readFileSync(site+'/reader.js','utf8')
    .replace("import('./instr/core_glue.mjs')","import('"+site+"/instr/core_glue.mjs')")
    .replace('start();\n})();',`globalThis.boot=start().then(()=>({load,evict,warmQ,waitT,core:S.core,nodes:index.nodes,
      step(){frameNo++;if(SMS)streamStep();else if(warmQ.length)warmStep();},
      get mem(){return mem;},get frame(){return frameNo;}}));})();`);
  async function open(query,fault=''){
    checkHold();
    navigator.hardwareConcurrency=fault==='mixed'?4:2;
    const invalid=['corrupt','level','parts'].includes(fault);
    const workers=[],blobs=new Map(),buffers=new Set(),vaos=new Set(),bigFrames=new Set();
    let renderFrame=-1,frameMeshes=0;
    let compiled=false,api,count=0,bytes=0;
    const gl={createBuffer(){},bufferData(){},createVertexArray(){},drawElements(){},deleteBuffer(){},deleteVertexArray(){}};
    const renderer={domElement:el,capabilities:{isWebGL2:true},shadowMap:{},info:{memory:{},render:{}},
      getContext:()=>gl,setScissorTest(){},setScissor(){},render(scene){
        if(renderFrame!==api.frame){renderFrame=api.frame;frameMeshes=0;}
        scene.traverseVisible(x=>{
          if(!x.isMesh)return;
          frameMeshes++;
          const g=x.geometry;
          if(api.core.on&&x.userData.wb>524288){
            assert.ok(!bigFrames.has(api.frame),'two oversize uploads in a frame');bigFrames.add(api.frame);
          }
          const attrs=new Set([g.index,...Object.values(g.attributes)]);
          for(const a of attrs)if(!buffers.has(a)){
            gl.createBuffer();gl.bufferData(0,a.array,0);buffers.add(a);count++;bytes+=a.array.byteLength;
          }
          if(!vaos.has(g)){
            vaos.add(g);gl.createVertexArray();
            g.addEventListener('dispose',()=>{
              for(const a of attrs)if(buffers.delete(a))gl.deleteBuffer();
              assert.ok(vaos.delete(g));gl.deleteVertexArray();
            });
          }
          gl.drawElements();
        });
        if(bigFrames.has(api.frame))assert.equal(frameMeshes,1,'oversize must warm alone');
      }};
    globalThis.O3E_VIEW={renderer:()=>renderer,scene:()=>({scene:new T.Scene(),sky:{}}),
      material:(name,r)=>Object.assign(new T.MeshStandardMaterial(),{name,aoMap:r.maps?.aoMap?new T.Texture():null})};
    globalThis.location={href:'https://fixture/index.html',hash:'',search:'?'+query};
    globalThis.fetch=async url=>{
      if(url.endsWith('latest.json'))return Response.json({build});
      if(url.endsWith('.wasm')){
        assert.ok(query.includes('core=1')&&!query.includes('fix=off'));
        if(fault==='missing')return new Response(null,{status:404});
        return new Response(readFileSync(site+'/'+url),{headers:{'Content-Type':'application/wasm'}});
      }
      const b=readFileSync(site+'/'+url);
      if(url.endsWith('index.json')&&fault==='parts'){
        const ix=JSON.parse(b),n=ix.nodes.find(n=>n.id==='2_1_1');
        assert.ok(n.fac&&n.geo);delete n.geo;return Response.json(ix); // Worker needs the facade origin to decode.
      }
      if(url.endsWith('index.json')&&fault==='legacy'){
        const ix=JSON.parse(b);delete ix.objects;return Response.json(ix);
      }
      return new Response(url.endsWith('.br')?brotliDecompressSync(b):b);
    };
    const compile=WebAssembly.compileStreaming;
    WebAssembly.compileStreaming=async r=>{const m=await compile(r);compiled=true;return m;};
    globalThis.Worker=class{
      constructor(url){
        if(url.endsWith('core_worker.mjs'))assert.ok(compiled||fault==='missing','early worker spawn');
        this.w=new Worker(new URL(import.meta.url),{workerData:{site,url}});
        workers.push(this.w);
        this.w.on('message',data=>{
          if(data.blob){
            blobs.set(data.id,data.blob);
            if(fault==='level'){
              const b=new Uint8Array(data.blob);b[7]=(b[7]+1)%3;
            }
            if(fault==='corrupt')new DataView(data.blob).setUint16(4,1,true);
          }
          this.onmessage({data});
        });
        this.w.on('error',e=>this.onerror(e));
      }
      postMessage(m,tr){
        if(fault==='mixed'&&m.type==='init'&&this.w===workers[1])m={...m,core:{...m.core,module:null}};
        this.w.postMessage(m,tr);
      }
      terminate(){this.w.terminate();}
    };
    Function(src)();
    api=await globalThis.boot;
    WebAssembly.compileStreaming=compile;
    const S=globalThis.O3E_STATS;
    assert.deepEqual(S.errors,[]);
    // Bound stalled workers and scheduler regressions, even when profiling each step.
    async function advance(n,partial=false){
      const pending=api.load(n);
      for(let steps=0;n.state==='loading'||n.state==='warm';steps++){
        if(partial&&n.state==='warm'&&n.warmI)break;
        if(steps%64===0)checkHold();
        assert.ok(steps<4096,`stalled ${n.id} ${n.state} at mesh ${n.warmI}`);
        api.step();
        await turn(1);
      }
      await pending;
    }
    return {S,api,blobs,advance,bigFrames,buffers,vaos,get count(){return count;},get bytes(){return bytes;},
      async load(i){
        const n=api.nodes[i];
        await advance(n);
        if(!invalid){assert.deepEqual(S.errors,[]);assert.equal(n.state,'ready');}
        return n;
      },close:()=>Promise.all(workers.map(w=>w.terminate()))};
  }
  function meshes(n){
    const out=[];n.obj.traverse(x=>{if(x.isMesh)out.push(x);});return out;
  }
  function compare(n,ref,blob){
    const {draws,chunks}=readBlob(blob),xs=meshes(n),ys=meshes(ref);
    assert.equal(xs.length,draws.length);assert.equal(ys.length,xs.length);
    assert.deepEqual([n.geoBytes,n.facBytes,n.memE],[ref.geoBytes,ref.facBytes,ref.memE]);
    const geo=ys.filter(x=>x.userData.geo),fac=ys.filter(x=>x.userData.fac);
    const split=draws.filter(d=>d.class===0).length;
    const sources=[geo.slice(0,split),geo.slice(split),fac];
    for(const [i,d] of draws.entries()){
      const c=chunks[d.chunk],x=xs[i],y=sources[d.class][d.src],g=x.geometry,h=y.geometry;
      assert.equal(x.material.name,y.material.name);
      assert.equal(x.userData.fac,y.userData.fac);
      assert.equal(x.userData.geo,y.userData.geo);
      assert.deepEqual(x.matrixWorld.elements,y.matrixWorld.elements);
      assert.deepEqual(g.drawRange,{start:d.idxStart,count:h.index.count});
      assert.equal(x.userData.wb,i===c.firstDraw?c.bytes:0);
      assert.deepEqual(Object.keys(g.attributes),Object.keys(h.attributes));
      const first=xs[c.firstDraw].geometry;
      for(const [key,a] of Object.entries(g.attributes)){
        const b=h.attributes[key];
        assert.ok(a===(key==='uv2'?g.attributes.uv:first.attributes[key])&&a.array.buffer===blob);
        assert.equal(a.itemSize,b.itemSize);assert.equal(a.normalized,b.normalized);
        assert.equal(!!a.isFloat16BufferAttribute,!!b.isFloat16BufferAttribute);
        assert.equal(a.array.constructor,b.array.constructor);
        assert.equal(d.vtxCount,b.count);
        assert.ok(Buffer.from(blob,a.array.byteOffset+d.vtxBase*a.itemSize*a.array.BYTES_PER_ELEMENT,b.array.byteLength)
          .equals(Buffer.from(b.array.buffer,b.array.byteOffset,b.array.byteLength)),key);
      }
      assert.ok(g.index===first.index&&g.index.array.buffer===blob);
      assert.equal(g.index.array.constructor,h.index.array.constructor);
      for(let k=0;k<h.index.count;k++)assert.equal(g.index.array[g.drawRange.start+k]-d.vtxBase,h.index.array[k]);
      h.computeBoundingBox();h.computeBoundingSphere();
      assert.ok(g.boundingBox.equals(h.boundingBox)&&g.boundingSphere.equals(h.boundingSphere));
    }
    return chunks.reduce((a,c)=>a+2+!!(c.fmt&1)+!!(c.fmt&2),0);
  }
  const mixed=await open('core=1','mixed');
  await mixed.load(0);
  assert.deepEqual(mixed.S.core.workers,[{on:true,why:null},{on:false,why:'no-module'}]);
  assert.equal(mixed.S.core.on,false);
  assert.equal(mixed.S.core.why,'no-module');
  await mixed.close();
  const js=await open('core=0'),core=await open('core=1&sms=1&prof=1');
  const {S,api}=core;
  let expected=0;
  assert.equal(api.nodes.length,33);
  for(let i=0;i<33;i++){
    checkHold();
    const ref=await js.load(i),n=await core.load(i);
    expected+=compare(n,ref,core.blobs.get(i+1));
    assert.equal(core.count,expected);
  }
  assert.deepEqual(S.core.fallbacks,[]);assert.ok(S.core.on);
  assert.deepEqual([S.core.tiles,S.core.chunks,S.core.draws,S.core.oversize,S.core.badBlob],[33,190,2251,36,0]);
  assert.equal(core.bigFrames.size,36);
  assert.deepEqual([S.obj.worker.length,S.fac.worker.length,S.geo.worker.length],[33,0,0]);
  assert.deepEqual(S.gpu(),js.S.gpu());
  assert.equal(api.mem,js.api.mem);assert.equal(api.mem,80507314);
  assert.equal(core.bytes,api.mem);assert.equal(S.r0.warmBytes,api.mem);
  const p=S.prof,warm=p.units.filter(u=>u[0]==='warm'),built=p.units.filter(u=>u[0]==='build');
  assert.equal(built.length,190);assert.ok(built.every(u=>u[6]===1));
  assert.equal(built.reduce((a,u)=>a+u[5],0),2251);
  assert.ok(warm.some(u=>!u[8]&&u[5]));
  assert.ok(warm.every(u=>u[5]<=24&&u[5]===u[10]&&u[5]===u[12]&&u[7]<=4*u[6]));
  assert.equal(warm.reduce((a,u)=>a+u[10],0),2251);
  assert.equal(warm.reduce((a,u)=>a+u[6],0),190);
  assert.equal(warm.reduce((a,u)=>a+u[7],0),expected);
  assert.deepEqual(p.createBuffer,p.units.map(u=>u[7]));assert.deepEqual(p.bufferData,p.createBuffer);
  console.log({expected,jsBuffers:js.count,warm:warm.length,bytes:core.bytes,vaos:core.vaos.size});
  for(const n of api.nodes)api.evict(n);
  assert.equal(api.mem,0);assert.equal(core.buffers.size+core.vaos.size,0);
  assert.equal(p.methods.deleteBuffer.calls,expected);
  assert.equal(p.methods.deleteVertexArray.calls,2251);
  for(let k=0;k<100;k++){
    const n=await core.load(0);
    assert.ok(core.buffers.size>0);api.evict(n);
    // Never pass the mesh graph to assert.equal, even on a failed eviction.
    assert.ok(n.warmM===null,'eviction retained warm meshes');assert.equal(api.mem+core.buffers.size+core.vaos.size,0);
  }
  assert.equal(p.methods.deleteBuffer.calls,core.count);
  assert.equal(p.methods.deleteVertexArray.calls,S.core.draws);
  assert.deepEqual(S.core.fallbacks,[]);
  const i=api.nodes.findIndex(n=>n.id==='2_1_1');
  for(const waiting of [false,true]){
    checkHold();
    const n=api.nodes[i];
    await core.advance(n,true);
    assert.ok(n.state==='warm'&&n.warmI>0&&n.warmI<n.warmM.length&&api.warmQ.includes(n));
    const draws=n.warmM.length;
    if(waiting){
      // Model a visible ancestor and a pending texture so warmFinish queues this node.
      n.parentN.obj={visible:true};n.warmT=[{userData:{o3:0}}];
      for(let step=0;!n.warmDone;step++){
        checkHold();
        const before=n.warmI;
        assert.ok(step<draws,'warm queue stalled');
        api.step();
        assert.ok(n.warmI>before,'no warm progress');
      }
      assert.ok(n.inWait&&api.waitT.includes(n));
      n.parentN.obj=null;
    }
    api.evict(n);
    assert.ok(!api.warmQ.includes(n)&&!api.waitT.includes(n)&&!n.inWait);
    assert.ok(n.warmM===null);assert.ok(n.warmT===null);
    assert.equal(api.mem+core.buffers.size+core.vaos.size,0);
    const before=S.r0.warmMeshes;
    await core.load(i);
    assert.equal(S.r0.warmMeshes-before,draws);
    api.evict(n);
  }
  await core.close();
  const single=await open('core=1&coreinject=2&prof=1&fix=8');
  compare(await single.load(i),js.api.nodes[i],single.blobs.get(1));
  assert.equal(single.S.prof.bufferData.reduce((a,b)=>a+b,0),single.count);
  assert.ok(single.bigFrames.size>1);
  const fallback=await single.load(0);
  assert.deepEqual(single.S.core.fallbacks.map(f=>[f.stage,f.code,f.tile]),[['inject',901,fallback.id]]);
  assert.equal(fallback.memE,js.api.nodes[0].memE);
  compare(await single.load(1),js.api.nodes[1],single.blobs.get(3));
  await single.close();await js.close();
  for(const [fault,why] of [['missing','no-module'],['legacy','format-1'],['corrupt',null],['level',null],['parts',null],['','unavailable']]){
    const r=await open('core=1'+(fault?'':'&fix=off'),fault);
    if(fault!=='legacy')await r.load(fault==='parts'?i:0);
    assert.equal(r.S.core.why,why);
    if(fault==='missing')assert.equal(r.S.core.fallbacks[0].stage,why);
    if(fault==='level'||fault==='parts')assert.match(r.S.errors[0],/blob disagrees with index or options/);
    if(why===null)assert.deepEqual([r.S.core.badBlob,r.api.mem,r.S.errors.length,r.S.core.fallbacks.length],[1,0,1,0]);
    await r.close();
  }
}
