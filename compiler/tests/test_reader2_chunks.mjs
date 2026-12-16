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
  // Synthetic positive merge (same frame), then independent material,
  // translation, scale and index-gap barriers. Real Fells need not contain such a pair.
  function experiment(reader){
    globalThis.location={search:'?core=1&fix=10,11,12,13&prof=1'};
    globalThis.O3E_VIEW={};
    const scene=new T.Scene(),root=new T.Group(),o=new T.Group(),other=new T.Group();
    scene.add(root);root.add(o,other);o.visible=false;
    const sky={visible:true};
    let scissor=false;
    const renderer={shadowMap:{needsUpdate:true},domElement:{},setScissorTest(v){scissor=v;},setScissor(){},
      render(sc){
        sc.updateMatrixWorld();
        assert.ok(root.children.length===1&&o.children.length===1,'warm list');
        const visible=[];
        sc.traverseVisible(x=>{if(x.isMesh)visible.push(x);});
        assert.ok(scissor&&o.visible&&visible.length===1&&visible[0]===first&&!first.frustumCulled,'warm selection');
        assert.ok(!sky.visible&&!renderer.shadowMap.needsUpdate,'warm state');
        throw Error('render failure');
      }};
    const get=Function('fixture',reader.replace('start();\n})();',`
      ({root,renderer,Lk}=fixture);mats={a:new THREE.MeshBasicMaterial(),b:new THREE.MeshBasicMaterial()};
      S.prof={fixesEffective:[]};
      return {chunkBuild,freezeTile,warmOnly,storedBounds,facGroup};
    })();`).replace('(function(){','return (function(){'));
    const f=get({root,renderer,Lk:{scene,sky}});
    const blob=new ArrayBuffer(186),pos=new Uint16Array(blob,0,72),idx=new Uint16Array(blob,144,21);
    const draws=[0,1,2,3,4,5].map(i=>{
      const x=i*4,idxStart=i===5?18:3*i;
      pos.set([x,0,0,0,x+2,0,0,0,x,2,0,0],12*i);idx.set([3*i,3*i+1,3*i+2],idxStart);
      return {class:0,src:i,material:i>=2?1:0,lo:[i>=3?1:0,0,0],step:i>=4?2:1,
        idxStart,idxCount:3,qmin:[x,0,0],qmax:[x+2,2,0],rad2x4:8};
    });
    const chunks=[{firstDraw:0,nDraws:6,nv:18,ni:21,posOff:0,idxOff:144,is:2,fmt:0,bytes:186}];
    f.chunkBuild({m:{blob,core:{draws,chunks,names:['a','b']}},n:{geo:{origin:[0,0,0]}},o,ci:0,gb:0});
    assert.deepEqual(o.children.map(x=>x.geometry.drawRange),
      [[0,6],[6,3],[9,3],[12,3],[18,3]].map(([start,count])=>({start,count})),'merge barriers');
    assert.deepEqual(O3E_STATS.prof.fixesEffective,[11],'merge profile');
    const [first,last]=o.children;
    const hit=new T.Raycaster(new T.Vector3(4.5,.5,1),new T.Vector3(0,0,-1)).intersectObject(first)[0];
    assert.ok(hit?.faceIndex===1&&first.userData.ranges[1].idxStart===3,'second pick');
    for(const {geometry:g} of o.children){
      const {start,count}=g.drawRange,v=new T.Vector3();
      for(let i=start;i<start+count;i++){
        v.fromBufferAttribute(g.attributes.position,g.index.getX(i));
        assert.ok(g.boundingBox.containsPoint(v)&&v.distanceTo(g.boundingSphere.center)<=g.boundingSphere.radius,'draw enclosure');
      }
    }
    const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute([-1,2,3,4,1,7,3,9,1],3));
    f.storedBounds(g);const sphere=g.boundingSphere.clone();g.computeBoundingSphere();
    assert.ok(sphere.equals(g.boundingSphere),'radius');
    const frame=new T.Matrix4().makeRotationY(.5).setPosition(7,8,9);
    const group=f.facGroup(other,{fac:{frame:frame.toArray()}}),leaf=new T.Object3D();
    leaf.position.set(1,2,3);group.add(leaf);
    scene.updateMatrixWorld();f.freezeTile(other);f.freezeTile(o);
    function checkFrame(){
      const world=root.matrixWorld.clone().multiply(frame);
      assert.ok(group.matrix.equals(frame)&&group.matrixWorld.equals(world)&&
        leaf.matrixWorld.equals(world.multiply(leaf.matrix)),'explicit frame');
    }
    checkFrame();
    const expected=last.matrixWorld.clone(),children=root.children,list=o.children;
    let updates=0;
    const update=last.updateMatrixWorld;
    last.updateMatrixWorld=function(force){updates++;update.call(this,force);};
    scene.updateMatrixWorld();assert.equal(updates,0,'forced cascade');
    root.position.x=13;expected.elements[12]+=13;
    assert.throws(()=>f.warmOnly([first]),/render failure/);
    assert.ok(!scissor&&sky.visible&&renderer.shadowMap.needsUpdate&&children===root.children&&o.children===list&&!o.visible&&first.frustumCulled,'restore');
    assert.ok(last.matrixWorld.equals(expected),'rebase');
    assert.equal(updates,1,'refresh omitted sibling once');
    scene.updateMatrixWorld();scene.updateMatrixWorld();
    assert.equal(updates,1,'repeated cascade');
    checkFrame();
  }
  const reader=readFileSync(site+'/reader.js','utf8');
  experiment(reader);
  for(const [from,to,why] of [
    ['if(FX[11])while','if(false)while',/merge barriers/],
    ['next.material!==d.material||','',/merge barriers/],
    ['next.step!==d.step||','',/merge barriers/],
    ['next.lo.some((v,k)=>v!==d.lo[k])','false',/merge barriers/],
    ['g.boundingBox.expandByPoint(new THREE.Vector3(...next.qmax));','',/second pick/],
    ['new THREE.Sphere(c,Math.sqrt(r2))','new THREE.Sphere(c,0)',/radius/],
    ['if(parentWorld.equals(this.parent.matrixWorld))return;','',/forced cascade/],
    ['if(FX[10])o.updateMatrixWorld(true);','',/rebase/],
    ['root.children=children;','',/restore/],
    ['o.children.push(x);x.frustumCulled=false;','o.children.push(x);',/warm selection/],
    ['root.children=[];Lk.sky.visible=false;','root.children=[];',/warm state/],
    ['next.idxStart!==d.idxStart+g.drawRange.count','false',/merge barriers/],
    ['g.boundingBox.getBoundingSphere(g.boundingSphere);','$&g.boundingSphere.radius/=2;',/draw enclosure/],
    ['parentWorld.copy(this.parent.matrixWorld);','',/repeated cascade/],
    ['g.matrix.fromArray(n.fac.frame);','',/explicit frame/],
    ['effectiveFix(11);','',/merge profile/],
    ['g.drawRange.count+=next.idxCount;','g.drawRange.count+=next.idxCount-3;',/merge barriers/],
    ['g.boundingBox.getBoundingSphere(g.boundingSphere);','',/second pick/],
    ['const {array:a,itemSize:k}=g.attributes.position;','const a=g.attributes.position.array,k=4;',/radius/],
    ['o.children=list;o.visible=false;','o.visible=false;',/restore/],
    ['for(const x of sel)x.frustumCulled=true;\n    root.children','root.children',/restore/],
  ]){
    assert.equal(reader.split(from).length,2);
    assert.throws(()=>experiment(reader.replace(from,to)),why);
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
  // Compare the experimental arms to the already verified unmerged corpus.
  const bounded=await open('core=0&fix=12'),merged=await open('core=1&fix=10,11,12,13&prof=1&sms=1');
  const cameras=[];
  for(let i=0;i<12;i++){
    const cam=new T.PerspectiveCamera(45,1.6,.5,9000);
    cam.position.set(100*Math.sin(i),18,100*Math.cos(i));cam.lookAt(0,0,0);cam.updateMatrixWorld();
    cameras.push(new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)));
  }
  let sameMaterial=0,repeats=0,compatible=0,inside=0,outside=0;
  for(let i=0;i<33;i++){
    const a=await bounded.load(i),b=await merged.load(i),ref=meshes(js.api.nodes[i]);
    for(const [k,x] of meshes(a).entries()){
      const g=x.geometry,h=ref[k].geometry;
      assert.ok(g.boundingBox?.equals(h.boundingBox)&&g.boundingSphere?.equals(h.boundingSphere),'stored bounds');
      const v=new T.Vector3(),p=g.attributes.position;
      for(let j=0;j<p.count;j++){
        v.fromBufferAttribute(p,j);
        assert.ok(g.boundingBox.containsPoint(v)&&v.distanceTo(g.boundingSphere.center)<=g.boundingSphere.radius,'enclosure');
      }
      for(const f of cameras){
        const visible=f.intersectsObject(x);
        assert.equal(visible,f.intersectsObject(ref[k]),'frustum');if(visible)inside++;else outside++;
      }
    }
    const original=meshes(api.nodes[i]),xs=meshes(b);
    let cursor=0,picked=false;
    for(const x of xs){
      const g=x.geometry,r=g.drawRange;
      let j=r.start;
      while(j<r.start+r.count){
        const y=original[cursor++],h=y.geometry,d=h.drawRange;
        assert.equal(j,d.start);assert.equal(x.material.name,y.material.name);
        assert.ok(x.matrixWorld.equals(y.matrixWorld),'merged world');
        assert.ok(g.index.array.subarray(j,j+d.count).every((v,k)=>v===h.index.array[j+k]),'index range');
        assert.ok(g.boundingBox.containsBox(h.boundingBox));
        if(!picked){
          const tri=new T.Triangle();
          tri.setFromAttributeAndIndices(g.attributes.position,...g.index.array.subarray(j,j+3));
          if(tri.getArea()>0){
            const normal=tri.getNormal(new T.Vector3()).transformDirection(x.matrixWorld);
            const center=tri.getMidpoint(new T.Vector3()).applyMatrix4(x.matrixWorld);
            const ray=new T.Raycaster(center.addScaledVector(normal,1),normal.negate());
            const hit=z=>ray.intersectObject(z).some(t=>t.faceIndex===j/3);
            assert.ok(hit(y)&&hit(x),'CPU pick');picked=true;
          }
        }
        j+=d.count;
      }
      assert.equal(j,r.start+r.count);
    }
    assert.ok(picked);assert.equal(cursor,original.length);
    const {draws}=readBlob(merged.blobs.get(i+1));
    repeats+=draws.length-new Set(draws.map(d=>[d.chunk,d.material].join())).size;
    compatible+=draws.length-new Set(draws.map(d=>[d.chunk,d.material,...d.lo,d.step].join())).size;
    sameMaterial+=draws.filter((d,k)=>k&&d.chunk===draws[k-1].chunk&&d.material===draws[k-1].material).length;
    bounded.api.evict(a);merged.api.evict(b);
  }
  assert.ok(inside&&outside);assert.equal(merged.S.r0.warmBytes,api.mem);
  assert.deepEqual(merged.S.core.fallbacks,[]);
  assert.deepEqual([repeats,compatible,merged.S.r0.warmMeshes],[0,0,2251]);
  assert.deepEqual(merged.S.prof.fixesEffective,[10,13]);
  console.log({sameMaterial,repeats,compatible,mergedMeshes:merged.S.r0.warmMeshes,inside,outside});
  await bounded.close();await merged.close();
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
