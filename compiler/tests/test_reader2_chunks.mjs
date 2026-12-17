// Exercise reader startup, the pool, load/build/warm and eviction without a browser.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {brotliDecompressSync} from 'node:zlib';
import {Worker, parentPort, workerData} from 'node:worker_threads';
import {setTimeout as turn} from 'node:timers/promises';
import {checkHold} from '../instr/js/bench_kernels.mjs';
import {createHash} from 'node:crypto';
import {canonicalManifest,readBlob} from '../instr/js/core_glue.mjs';

if(parentPort){
  globalThis.self={postMessage:(m,tr)=>parentPort.postMessage(m,tr)};
  globalThis.fetch=async url=>{
    if(url instanceof URL && url.pathname.endsWith('/o3e_reader.wasm'))
      return new Response(readFileSync(workerData.site+'/instr/o3e_reader.wasm'));
    assert.equal(url,'https://fixture/instr/facade_tables.json');
    return new Response(readFileSync(workerData.site+'/instr/facade_tables.json'));
  };
  await import(workerData.oracle?'../instr/js/legacy_tile_worker.mjs':workerData.site+'/'+workerData.url);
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
  const el={clientHeight:600,style:{},appendChild(){},addEventListener(){}};
  Object.assign(globalThis,{window:globalThis,document:{getElementById:()=>el,createElement:()=>el},
    innerWidth:800,innerHeight:600,addEventListener(){},requestAnimationFrame(){}});
  Object.defineProperty(globalThis,'navigator',{value:{hardwareConcurrency:2,userAgent:''}});
  // Expose closure state only in the test. Keep the real asynchronous start() and module import.
  const instrument=source=>source
    .replaceAll("import('./instr/core_glue.mjs')","import('"+site+"/instr/core_glue.mjs')")
    .replace('start();\n})();',`globalThis.boot=start().then(()=>({load,evict,warmQ,waitT,root,renderer,Lk,cam,slotGet,fadeSet,fadeClear,texNeed,warmRender,warmRun,chunkBuild,material,lib,core:S.core,nodes:index?.nodes,
      step(){frameNo++;this.aged=warmQ.some(n=>frameNo-n.warmF>=4);if(SMS)streamStep();else if(warmQ.length)warmStep();},
      show(){cam.updateMatrixWorld();select();return shownKey();},
      get mem(){return mem;},get frame(){return frameNo;}}));})();`);
  const src=instrument(readFileSync(site+'/reader.js','utf8'));
  Function(readFileSync(site+'/view.js','utf8'))();
  const view=globalThis.O3E_VIEW;
  view.makeEnv=()=>new T.CubeTexture();
  // Independent signature for the features produced by view.js on object tiles.
  function signature(x,m=x.material){
    const a=x.geometry.attributes;
    assert.ok(!a.tangent&&!a.color&&!x.isSkinnedMesh);
    if(m.normalMap)assert.ok(a.normal&&a.uv);
    if(m.aoMap)assert.ok(a.uv2);
    return JSON.stringify([m.type,m.side,m.shadowSide,m.vertexColors,m.flatShading,m.fog,m.alphaTest>0,
      ...['map','normalMap','aoMap','roughnessMap'].map(k=>m[k]?.encoding),m.customProgramCacheKey()]);
  }
  function layout(g){
    return [g.attributes.position,g.attributes.normal,g.attributes.uv,g.index].map(a=>
      a?[a.array.constructor.name,a.itemSize,+a.normalized,+!!a.isFloat16BufferAttribute].join('/'):'-').join('|');
  }
  function checkBoot(renderer,look,fade){
    const keys=new Map();
    renderer.info.programs=[];
    renderer.compile=(sc,cam)=>{
      assert.ok(cam.isPerspectiveCamera&&sc!==look.scene&&sc.environment===look.scene.environment&&sc.fog===look.scene.fog,'scene');
      assert.equal(sc.children.filter(x=>x.isDirectionalLight&&x.castShadow).length,1,'sun');
      assert.equal(sc.children.filter(x=>x.isHemisphereLight).length,1,'fill');
      assert.equal(sc.children.filter(x=>x.material===look.sky.material).length,1,'sky');
      for(const x of sc.children.filter(x=>x.isMesh&&x.castShadow&&!x.customDepthMaterial)){
        assert.equal(x.geometry.attributes.position.count,3);
        assert.equal(x.material.customProgramCacheKey()==='o3e-fade@1',fade,'fade hook');
        const key=signature(x);
        if(!keys.has(key))keys.set(key,new Set());
        const formats=keys.get(key),fmt=layout(x.geometry);
        assert.ok(!formats.has(fmt),'duplicate variant');formats.add(fmt);
      }
      renderer.info.programs.push(...keys.keys(),'sky');
    };
    const render=renderer.render;
    renderer.render=function(sc,...rest){
      if(sc===look.scene)return render.call(this,sc,...rest);
      assert.ok(keys.size&&this.shadowMap.needsUpdate,'depth pass');
      for(const formats of keys.values())for(const index of ['Uint16Array','Uint32Array']){
        for(const uv of ['Uint16Array/2/0/1','Float32Array/2/0/0']){
          assert.ok(formats.has('Uint16Array/4/0/0|Int8Array/4/1/0|'+uv+'|'+index+'/1/0/0'),'chunk layout');
        }
      }
      const depth=sc.children.filter(x=>x.customDepthMaterial);
      assert.equal(depth.length,fade?sc.children.filter(x=>x.isMesh&&x.castShadow&&!x.customDepthMaterial&&!x.material.alphaTest).length:0,'fade depth');
      for(const x of depth)assert.equal(x.customDepthMaterial.customProgramCacheKey(),'o3e-fade@1');
      this.info.programs.push('depth');
    };
    return keys;
  }
  async function open(query,fault='',hooks={}){
    checkHold();
    navigator.hardwareConcurrency=fault==='mixed'?4:2;
    const invalid=['corrupt','level','parts'].includes(fault);
    const workers=[],blobs=new Map(),buffers=new Set(),vaos=new Set(),bigFrames=new Set();
    const opts=new URLSearchParams(query),sms=Number(opts.get('sms'))>0;
    const cap=Number(opts.get('warmn'))||96;
    const isolate=opts.has('warmiso')?opts.get('warmiso')==='1':cap===24;

    let renderFrame=-1,frameMeshes=0;
    let compiled=false,api,count=0,bytes=0;
    const gl={getExtension:()=>null,createBuffer(){},bufferData(){},createVertexArray(){},drawElements(){},deleteBuffer(){},deleteVertexArray(){}};
    const renderer={domElement:el,capabilities:{isWebGL2:!hooks.webgl1},shadowMap:{},info:{memory:{},render:{}},
      getContext:()=>gl,setScissorTest(){},setScissor(){},render(scene){
        if(renderFrame!==api.frame){renderFrame=api.frame;frameMeshes=0;}
        const isolatedAbove=isolate?524288:sms?(api.aged?2097152:1048576):4194304;
        scene.traverseVisible(x=>{
          if(!x.isMesh)return;
          hooks.render?.(x,scene);
          frameMeshes++;
          const g=x.geometry;
          if(api.core.on&&x.userData.wb>isolatedAbove){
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
    if(hooks.material)O3E_VIEW.material=hooks.material;
    const precompile=query.includes(',14');
    let keys;
    if(precompile){
      const look=view.scene({azimuth_deg:0,elevation_deg:45});
      keys=checkBoot(renderer,look,false);
      globalThis.O3E_VIEW={renderer:()=>renderer,scene:()=>look,material:view.material};
    }
    const page=new URL('https://fixture/index.html?core=0&bake=0&warmup=0&fix=1,2');
    if(opts.get('core')==='1')page.searchParams.set('fix','10');
    for(const [key,value] of opts)page.searchParams.set(key,value);
    // Only the default contract test removes switches from an explicit URL.
    for(const key of hooks.omit??[])page.searchParams.delete(key);
    globalThis.location=page;
    const sha=b=>createHash('sha256').update(b).digest('hex');
    const base=site+'/tiles/fellspoint/'+build+'/';
    const json=name=>{
      const data=JSON.parse(readFileSync(base+name));
      return hooks.json?.(name,data)??data;
    };
    const ix=json('index.json'),materials=JSON.stringify(json('materials.json'));
    if(fault==='parts')delete ix.nodes.find(n=>n.id==='2_1_1').geo;
    if(fault==='legacy'){
      delete ix.objects;delete ix.manifest;delete ix.requires;
      for(const n of ix.nodes){delete n.obj;delete n.fac;delete n.geo;}
    }else ix.manifest.materials_sha256=sha(materials);
    const manifest_sha256=sha(canonicalManifest(ix));
    ix.build=manifest_sha256.slice(0,16);
    globalThis.fetch=async url=>{
      if(url.startsWith('objects/'))hooks.object?.(url);
      if(url.endsWith('latest.json'))return Response.json(fault==='legacy'?{build:ix.build}:{build:ix.build,manifest_sha256});
      if(url.endsWith('index.json'))return Response.json(ix);
      if(url.endsWith('materials.json'))return new Response(materials);
      if(url.endsWith('.wasm')){
        assert.ok(!hooks.oracle);
        if(fault==='missing')return new Response(null,{status:404});
        return new Response(readFileSync(site+'/'+url),{headers:{'Content-Type':'application/wasm'}});
      }
      if(hooks.wide&&url.includes(sha(hooks.wide)))return new Response(hooks.wide);
      const b=readFileSync(site+'/'+url);
      return new Response(url.endsWith('.br')?brotliDecompressSync(b):b);
    };
    const compile=WebAssembly.compile,streaming=WebAssembly.compileStreaming;
    WebAssembly.compile=async r=>{const m=await compile(r);compiled=true;return m;};
    // Only the pre-flip reference uses compileStreaming.
    WebAssembly.compileStreaming=async r=>{const m=await streaming(r);compiled=true;return m;};
    globalThis.Worker=class{
      constructor(url){
        if(!hooks.oracle)assert.ok(compiled,'early worker spawn');
        this.w=new Worker(new URL(import.meta.url),{workerData:{site,url,oracle:hooks.oracle}});
        workers.push(this.w);
        this.w.on('message',data=>{
          hooks.reply?.(data);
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
        if(hooks.request)m=hooks.request(m)??m;
        this.w.postMessage(m,tr);
      }
      terminate(){this.w.terminate();}
    };
    // Stub texture transport only. Preserve the actual factory and encoding.
    const source=hooks.source?.(src)??src;
    Function(precompile?source.replace('function tex(url,srgb){',`function tex(url,srgb){
      const mock=new THREE.Texture();if(srgb)mock.encoding=THREE.sRGBEncoding;return mock;`):source)();
    api=await globalThis.boot;
    WebAssembly.compile=compile;WebAssembly.compileStreaming=streaming;
    const S=globalThis.O3E_STATS;
    if(fault==='missing'){
      assert.match(api.core.why,/unavailable.*wasm 404/);
      assert.match(api.core.reason,/wasm 404/);
      assert.equal(S.tilesLoaded,0);assert.equal(workers.length,0);
      return;
    }
    if(fault!=='mixed')assert.deepEqual(S.errors,[]);
    if(api.core.on)assert.deepEqual([S.core.warmN,S.core.warmIso],[cap,isolate]);
    if(precompile){
      assert.equal(keys.size,6,'boot variants');
      if(S.prof)assert.equal(S.prof.bootPrograms,renderer.info.programs.length);
    }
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
        if(precompile)for(const x of meshes(n))for(const mat of [].concat(x.material))
          assert.ok(keys.get(signature(x,mat))?.has(layout(x.geometry)),'uncompiled '+mat.name+' '+layout(x.geometry));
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
  // Synthetic draw bounds, freeze and warm-state restoration.
  function experiment(reader){
    globalThis.location={search:'?core=1&bake=0&warmup=0&fix=10,12,13&prof=1'};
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
    f.chunkBuild({m:{blob,core:{header:{layout:0},draws,chunks,names:['a','b']}},n:{geo:{origin:[0,0,0]}},o,ci:0,gb:0});
    const [first,last]=o.children;
    assert.equal(o.children.length,draws.length);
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
  const sms='&sms=1.5&smsnow=3';
  const reader=readFileSync(site+'/reader.js','utf8');
  if(process.argv[4]==='defaults'){
    const rows=readFileSync(new URL('../../research/places/r2/R2-6e_digest_map.csv',import.meta.url),'utf8')
      .trim().split('\n').slice(1).map(line=>line.split(','));
    assert.equal(rows.length,66);
    async function trace(layout,omit,source){
      const requests=[],shown=[],objects=[];
      const run=await open('core=1&bake='+(layout===2?1:0)+'&prof=1','',{
        omit,source,object:url=>objects.push(url),request(m){if(m.type==='tile')requests.push([m.key,m.layout]);}
      });
      try{
        for(let i=0;i<33;i++){
          await run.load(i);
          shown.push(run.api.show());
          const blob=run.blobs.get(i+1);
          assert.ok(blob,'missing core blob '+i);
          assert.equal(createHash('sha256').update(new Uint8Array(blob)).digest('hex'),
            rows.find(r=>+r[0]===i+1&&+r[1]===layout)[3]);
        }
        const {core,prof}=run.S;
        assert.ok(core.on);assert.equal(core.warmup,false);
        assert.equal(core.bake['tiles'+layout],33);
        assert.deepEqual([core.fallbacks,core.badBlob,core.bake.refused],[[],0,[]]);
        assert.equal(requests.length,33);assert.ok(requests.every(r=>r[1]===layout));
        const units=prof.units.map(u=>[u[0],u[2],u[3],...u.slice(5,9)]);
        assert.ok(units.length&&shown.some(Boolean));
        assert.equal(new Set(objects).size,33);
        return {objects,requests,units,shown,fix:run.S.fix};
      }finally{await run.close();}
    }
    const previous=()=>instrument(readFileSync(process.argv[5],'utf8'));
    const explicit=await trace(2,['fix','warmup'],previous);
    assert.deepEqual(await trace(2,['fix','warmup']),explicit);
    assert.deepEqual(await trace(2,['core','bake','fix','warmup']),explicit);
    assert.deepEqual(await trace(0,['core','fix','warmup']),await trace(0,['fix','warmup'],previous));
    // A real per-job option error must never activate geometry.
    const retry=await open('core=1&bake=1','',{request(m){if(m.type==='init')m.core.chunkLimit=-1;}});
    try{
      const node=retry.api.nodes[0];
      await retry.advance(node);
      assert.equal(node.state,'failed');
      assert.match(retry.S.errors.join(),/opts .*601/);
      assert.deepEqual(retry.S.core.fallbacks,[]);
      assert.deepEqual([retry.blobs.size,retry.api.mem,retry.S.tilesLoaded],[0,0,0]);
    }finally{await retry.close();}
    return;
  }
  if(process.argv[4]==='bake'){
    const {run}=await import('./test_r24c_bake.mjs');
    return run({open,meshes,T,reader,boundaries,replay,view});
  }
  experiment(reader);
  for(const [from,to,why] of [
    ['new THREE.Sphere(c,Math.sqrt(r2))','new THREE.Sphere(c,0)',/radius/],
    ['if(parentWorld.equals(this.parent.matrixWorld))return;','',/forced cascade/],
    ['if(FX[10])o.updateMatrixWorld(true);','',/rebase/],
    ['root.children=children;','',/restore/],
    ['o.children.push(x);x.frustumCulled=false;','o.children.push(x);',/warm selection/],
    ['root.children=[];Lk.sky.visible=false;','root.children=[];',/warm state/],
    ['parentWorld.copy(this.parent.matrixWorld);','',/repeated cascade/],
    ['g.matrix.fromArray(n.fac.frame);','',/explicit frame/],
    ['const {array:a,itemSize:k}=g.attributes.position;','const a=g.attributes.position.array,k=4;',/radius/],
    ['o.children=list;o.visible=false;','o.visible=false;',/restore/],
    ['for(const x of sel)x.frustumCulled=true;\n    root.children','root.children',/restore/],
  ]){
    assert.equal(reader.split(from).length,2);
    assert.throws(()=>experiment(reader.replace(from,to)),why);
  }
  function shaderProbe(source){
    globalThis.location={search:'?core=0&bake=0&warmup=0&fix=14&prof=1&fade=250'};
    globalThis.O3E_VIEW=view;
    const Lk=view.scene({azimuth_deg:0,elevation_deg:45});
    const renderer={info:{},domElement:el,shadowMap:{needsUpdate:false},getContext:()=>({getExtension:()=>null}),
      setScissorTest(){},setScissor(){}};
    const keys=checkBoot(renderer,Lk,true);
    const lib={},base={roughness:1,metalness:0,color:[1,1,1]};
    for(const [i,r] of [{},{},{double:true},{flat:true},{maps:{map:'a'}},{maps:{map:'a'},alpha_test:.5},
      {maps:{normalMap:'b'}},{maps:{aoMap:'c'}},{maps:{roughnessMap:'d'}}].entries())lib[i]={...base,...r};
    Function('fixture',source.replace('start();\n})();',`
      ({renderer,Lk,lib}=fixture);cam=new THREE.PerspectiveCamera();S.prof={fixesEffective:[]};
      bootCompile();
    })();`))({renderer,Lk,lib});
    assert.equal(keys.size,8,'feature split');
    assert.equal(globalThis.O3E_STATS.prof.bootPrograms,10,'program count');
    assert.equal(renderer.shadowMap.needsUpdate,false,'restore shadow');
  }
  shaderProbe(reader);
  for(const [from,to,why] of [
    ['new Int8Array([0,0,127,0,0,0,127,0,0,0,127,0]),4,true','new Int8Array(12),4,false',/chunk layout/],
    ['[Uint16Array,Uint32Array]','[Uint16Array]',/chunk layout/],
    ['m.side,m.shadowSide','m.shadowSide',/feature split/],
    ['m.vertexColors,m.alphaTest>0','m.vertexColors',/feature split/],
    ['!!m.roughnessMap,!!m.aoMap','!!m.roughnessMap',/feature split/],
    ['if(seen.has(key))continue;','',/duplicate variant/],
    ['if(Lk.sky.material)','if(false)',/sky/],
    ['WS.fog=Lk.scene.fog','WS.fog=null',/scene/],
    ['if(fadeDepth&&','if(false&&',/fade depth/],
    ['S.prof.bootPrograms=S.r0.programsAfterWarm','S.prof.bootPrograms=0',/program count/],
  ]){
    assert.equal(reader.split(from).length,2);
    assert.throws(()=>shaderProbe(reader.replace(from,to)),why);
  }
  const mixed=await open('core=1&bake=0','mixed');
  assert.equal(mixed.blobs.size,0);
  assert.deepEqual(mixed.S.core.workers,[{on:true,why:null},{on:false,why:'no-module'}]);
  assert.equal(mixed.S.core.on,false);
  assert.match(mixed.S.core.why,/unavailable.*no-module/);
  assert.equal(mixed.S.tilesLoaded,0);
  assert.match(mixed.S.errors.join(),/no-module/);
  await mixed.close();
  // Exercise the independent descriptor oracle only with its frozen reader.
  const oracle={oracle:true,source:()=>instrument(readFileSync(process.argv[5],'utf8'))
    .replace('start().then(', 'start().then(objInit).then(')};
  const js=await open('core=0&bake=0','',oracle),core=await open('core=1&bake=0&sms=1&prof=1&warmn=24');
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
  assert.equal(S.core.warmAuto,false);
  assert.deepEqual([S.core.tiles,S.core.chunks,S.core.draws,S.core.oversize,S.core.badBlob],[33,190,2251,36,0]);
  assert.equal(core.bigFrames.size,36);
  assert.deepEqual([S.obj.worker.length,S.fac.worker.length,S.geo.worker.length],[33,0,0]);
  assert.deepEqual(S.gpu(),js.S.gpu());
  assert.equal(api.mem,js.api.mem);assert.equal(api.mem,80507314);
  assert.equal(core.bytes,api.mem);assert.equal(S.r0.warmBytes,api.mem);
  const p=S.prof,warm=p.units.filter(u=>u[0]==='warm'),built=p.units.filter(u=>u[0]==='build');
  assert.deepEqual(p.fixesEffective,[10]);
  assert.equal(built.length,190);assert.ok(built.every(u=>u[6]===1));
  assert.equal(built.reduce((a,u)=>a+u[5],0),2251);
  assert.ok(warm.some(u=>!u[8]&&u[5]));
  assert.ok(warm.every(u=>u[5]<=24&&u[5]===u[10]&&u[5]===u[12]&&u[7]<=4*u[6]));
  assert.equal(warm.reduce((a,u)=>a+u[10],0),2251);
  assert.equal(warm.reduce((a,u)=>a+u[6],0),190);
  assert.equal(warm.reduce((a,u)=>a+u[7],0),expected);
  assert.deepEqual(p.createBuffer,p.units.map(u=>u[7]));assert.deepEqual(p.bufferData,p.createBuffer);
  console.log({expected,jsBuffers:js.count,warm:warm.length,bytes:core.bytes,vaos:core.vaos.size});
  // Replay B events relative to the first street82 V2 episode (3h analysis_diag,
  // run 1). Use actual worker draw charges. Isolate service from build/texture
  // contention and priority changes, with the R1 scissor and upload cost model.
  function replay(source,options,arrivals,upload=4,probe,noise=()=>1){
    let time=0,peak=0,age=0,due=0,over=0;
    const frames=[],tiles=[];
    const win={};
    const hook=`renderer={shadowMap:{}};Lk={sky:{}};
      scissorRender=()=>charge(warmSel);
      window.tick=f=>{frameNo=f;if(SMS)streamStep();else warmStep();};
      window.queue=warmQ;
      window.buildFirst=fn=>{buildQ.push({n:{}});buildOne=()=>{buildQ.shift();fn();};};
      if(typeof learnWarmDraw==='function')window.learn=learnWarmDraw;`;
    Function('window','location','performance','charge',source.replace('start();\n})();',hook+'})();'))(
      win,{search:'?core=1&bake=0&warmup=0&fix=10'+options},{now:()=>time},sel=>{
        const bytes=sel.reduce((s,x)=>s+x.userData.wb,0);
        time+=noise()*(0.15+0.002*sel.length+upload*bytes/1048576);
        frames.push(sel.length);
      });
    if(probe)probe(win,ms=>{time+=ms;});
    for(let f=-45;f<512;f++){
      for(const [at,charges] of arrivals)if(f===at){
        const warmM=charges.map(wb=>({isMesh:true,userData:{chunk:true,wb}}));
        const n={at,warmF:f+100,state:'warm',warmM,warmI:0,obj:{traverse:fn=>warmM.forEach(fn)}};
        tiles.push(n);win.queue.push(n);
      }
      if(f===0)due=win.queue.length;
      if(win.queue.length){
        for(const n of win.queue){
          age=Math.max(age,f-n.at);
          if(f>=0){n.needF=f+100;n.pri=0;}
        }
        const before=time,prior=frames.length;
        const budget=f>=0?3:win.queue.some(n=>f-n.at>=4)?2:1.5;
        win.tick(f+100);
        if(frames[prior]>1&&time-before>budget+1e-9)over++;
        if(process.argv[4]!=='bake'&&source===reader&&options===sms&&arrivals===street82&&frames.length>prior){
          assert.ok(time-before<=budget+1e-9||frames[prior]===1,'frame allowance');
        }
        peak=Math.max(peak,win.queue.reduce((s,n)=>s+n.warmM.length-n.warmI,0));
      }
      if(f>=0&&!win.queue.length&&tiles.length===arrivals.length)break;
    }
    assert.equal(tiles.length,arrivals.length);
    assert.ok(tiles.every(n=>n.state==='ready'&&n.warmI===n.warmM.length),'drain');
    assert.equal(win.O3E_STATS.r0.warmBytes,arrivals.flatMap(a=>a[1]).reduce((a,b)=>a+b,0));
    return {peak,age,due,frames,over};
  }
  const street82=Object.entries({
    '2_-1_-1':-40,'2_-1_-2':-37,'2_-1_-3':-23,
    '2_-2_-1':-45,'2_-2_-2':-40,'2_-2_-3':-19,
    '2_0_-1':-32,'2_0_-2':-31,'2_0_-3':-25,
    '2_1_-1':-27,'2_1_-2':-25,'2_1_-3':-18,'2_2_-3':-21,
  }).map(([id,at])=>[at,api.nodes.find(n=>n.id===id).warmM.map(x=>x.userData.wb)]);
  console.log('street82 MiB',street82.flatMap(a=>a[1]).reduce((a,b)=>a+b,0)/1048576);
  const baseline=readFileSync(process.argv[4],'utf8');
  for(const [opts,upload] of [['',4],[sms,4],[sms,1]]){
    const old=replay(reader,opts+'&warmn=24',street82,upload),now=replay(reader,opts,street82,upload);
    for(const {peak,age,due,frames} of [old,now])console.log('street82',opts,upload,{peak,age,due,units:frames.length});
    assert.deepEqual(old,replay(baseline,opts,street82,upload),'legacy replay');
    assert.ok(old.peak>400&&old.age>20&&old.due>0,'legacy backlog');
    assert.ok(now.peak<old.peak&&now.age<old.age&&now.due<old.due,'backlog reduction');
    if(opts)assert.ok(now.age<=(upload===1?11:41),'street82 age bound');
    if(!opts||upload===1)assert.equal(now.due,0,'episode deadline');
  }
  // Reconstruct the review shapes with reproducible sizes and per-unit jitter.
  function workloads(source){
    function random(){
      let seed=42;
      return ()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
    }
    for(const [name,count,width] of [['urgent',12,5],['noise A',12,5],['noise B',5,12]]){
      const size=random(),urgent=name==='urgent';
      const times=urgent?Array.from({length:64},(_,i)=>4*i):street82.map(a=>a[0]);
      const arrivals=times.map(at=>[at,Array.from({length:count*width},(_,i)=>
        i%width?0:Math.round(1024*(width===5?110+220*size():510+40*size())))]);
      function run(opts){
        const jitter=random();
        const {age,peak,over}=replay(source,opts,arrivals,4,null,urgent?undefined:()=>0.5+jitter());
        return {age,peak,over};
      }
      const old=run(sms+'&warmn=24'),now=run(sms);
      if(source===reader)console.log(name,{old,now});
      if(urgent)assert.ok(now.age<=old.age&&now.peak<=old.peak,'sustained backlog');
      else assert.ok(now.over<=old.over,name);
    }
  }
  workloads(reader);
  for(const [from,to,why] of [
    ['S.core.drawMs=0.004','S.core.drawMs=0.02',/sustained backlog/],
    ['noisy?0.85*left:left','left',/noise B/],
    ['allowance*Math.min(1,slow/rate)','allowance',/noise B/],
  ]){
    assert.equal(reader.split(from).length,2,from);
    assert.throws(()=>workloads(reader.replace(from,to)),why,from);
  }
  function boundaries(source){
    const batch=(o,...charges)=>replay(source,o,[[0,charges]]).frames;
    const big=600000,M=1048576;
    assert.deepEqual(batch('',1,big,big,1),[4],'sharing');
    assert.deepEqual(batch('&warmn=24',1,big,big,1),[1,1,1,1],'isolation');
    assert.deepEqual(batch('&warmn=12',1,big,big,1),[4],'below 24');
    assert.deepEqual(batch('&warmn=96&warmiso=1',1,big,big,1),[1,1,1,1],'force isolation');
    assert.deepEqual(batch('&warmn=24&warmiso=0',1,big,big,1),[4],'disable isolation');
    assert.deepEqual(batch('&warmiso=1',1,524288,1),[3],'exact threshold');
    assert.deepEqual(batch('',M,3*M,1),[2,1],'exact fit');
    assert.deepEqual(batch('&warmmb=1',1,M+1,0,2),[1,1,2],'force alone');
    assert.deepEqual(batch('&warmmb=0',1,2),[1,1],'zero budget');
    for(const opts of ['',sms]){
      const draws=[1,...Array(100).fill(0)];
      assert.deepEqual(batch(opts,...draws),[96,5],'mesh cap');
      assert.deepEqual(batch(opts+'&warmn=50',...draws),[50,50,1],'custom cap');
      assert.deepEqual(batch(opts+'&warmn=24',...draws),[24,24,24,24,5],'legacy cap');
    }
    replay(source,sms,[],4,win=>{
      const ms=()=>win.O3E_STATS.core.drawMs;
      win.learn(1,0);win.learn(0,1);
      assert.equal(ms(),0.004,'empty sample');
      win.learn(100,1);
      assert.ok(Math.abs(ms()-0.0778)<1e-9,'upper clamp');
      win.learn(0.1,1);
      assert.ok(Math.abs(ms()-0.05506)<1e-9,'lower clamp');
    });
    assert.deepEqual(batch('&sms=0.158',0,0,0),[2,1],'exact time');
    const zeros=Array(160).fill(0);
    assert.deepEqual(batch('&sms=0.36',...zeros).slice(0,2),[52,61],'learn continuations');
    // Frame 100 runs build before warm. Spending 0.5 ms leaves room for 87 draws.
    const shared=replay(source,'&sms=1',[[0,zeros]],4,(w,spend)=>w.buildFirst(()=>spend(0.5)));
    assert.equal(shared.frames[0],87,'earlier build');
    const mixed=opts=>replay(source,opts,[[0,zeros.slice(0,101)]],4,w=>{
      const tick=w.tick;
      w.tick=f=>{
        w.tick=tick;
        for(const x of w.queue[0].warmM.slice(1))x.userData.chunk=false;
        tick(f);
      };
    });
    assert.equal(mixed('&sms=0.36').frames[0],52,'mixed batch');
    assert.deepEqual(mixed('&sms=10').frames,[96,5],'mixed cap');
    let stats;
    const fallback=replay(source,'&sms=1',[[0,[131072]],[1,[120000,140000]]],4,w=>{
      stats=w.O3E_STATS;
      const tick=w.tick;
      w.tick=f=>{
        if(f===101){
          assert.equal(stats.core.drawMs,0.004,'upload sample');
          assert.ok(stats.r1.warmRate<260000&&stats.core.uploadRate===262144,'raw fallback rate');
          for(const x of w.queue[0].warmM)x.userData.chunk=false;
          w.queue[0].warmF=undefined;
        }
        tick(f);
      };
    });
    assert.deepEqual(fallback.frames,[1,1,1],'fallback admission');
    assert.equal(stats.core.warmAgeMax,0,'fallback age');
    const aged=replay(source,sms,[[-20,Array(600).fill(0)]],4,w=>{stats=w.O3E_STATS;stats.core.drawMs=0.06;}).frames;
    assert.ok(aged[3]<96&&aged[4]===96,'age boost');
    assert.equal(stats.core.warmAuto,true);
    assert.equal(stats.core.agedFrames,aged.length-4,'aged frames');
    assert.equal(stats.core.warmAgeMax,aged.length-1,'service age');
    assert.deepEqual(batch('&sms=0.36',...Array(60).fill(0)),[52,8],'draw budget');
    assert.deepEqual(batch('&sms=0.36&warmn=96',...Array(60).fill(0)),[60],'fixed override');
    assert.deepEqual(batch(sms+'&warmiso=1',1,big,1),[1,1,1],'SMS isolation');
    assert.deepEqual(batch(sms+'&warmiso=0',1,big,1),[3],'boost sharing');
    assert.deepEqual(batch('&sms=1.5&warmn=96&warmiso=0',1,big,1),[1,1,1],'rate limit');
    const capped=replay(source,sms,[[-20,Array(40).fill(262144)]]).frames;
    assert.equal(capped[4],1,'age time ceiling');
    const packed=replay(source,'&sms=10',[[-20,Array(16).fill(big)]]).frames;
    assert.deepEqual(packed.slice(0,5),[1,1,1,1,3],'aged ceiling');
    assert.deepEqual(batch('&sms=10&warmiso=0',big,big),[1,1],'unit ceiling');
  }
  boundaries(reader);
  for(const [from,to,why] of [
    ["qn('warmn',96)","qn('warmn',24)",/sharing/],
    ["qn('warmn',null)===null","true",/fixed override/],
    ['Math.min(2,SMS_NOW)','1e9',/age time ceiling/],
    ['(groups+(x.userData.ng||1))*S.core.drawMs','sel.length*S.core.drawMs',/exact time/],
    ['frameNo-n.warmF>=4','frameNo-n.warmF>=3',/age boost|aged frames/],
    ["qn('warmn',96)","qn('warmn',SMS>0?24:96)",/mesh cap/],
    ['WARM_AUTO&&warmQ.some','WARM_AUTO||warmQ.some',/age boost|aged frames/],
    ['if(adaptive&&!b)','if(adaptive)',/upload sample/],
    ['if(WARM_AUTO&&hasChunk&&(sel.length||!force))','if(WARM_AUTO&&hasChunk)',/drain|tiles.length/],
    ['d-WARM_FIXED_MS-0.002','d-0.002',/raw fallback rate/],
    ['aged?2*WARM_UNIT','aged?4*WARM_UNIT',/aged ceiling/],
    ['S.core.drawMs=0.004','S.core.drawMs=0.002',/empty sample/],
    ['Math.min(2,SMS_NOW)','Math.min(2,SMS)',/age boost/],
    ['0.7*S.core.drawMs+0.3*sample','0.3*S.core.drawMs+0.7*sample',/upper clamp/],
    ['total/rate>budget','total/rate>=budget',/exact time/],
    ['WARM_FIXED_MS=0.15','WARM_FIXED_MS=0',/lower clamp/],
    ['if(count&&ms>0.02)','if(count)',/empty sample/],
    ['left)*S.r1.warmRate);','left)*S.core.uploadRate);',/fallback admission/],
    ['if(aged&&ceiling>B)','if(false)',/aged frames/],
    ['frameNo-n.warmF);','frameNo-n.warmF+1);',/service age|fallback age/],
    ['||(WARM_AUTO&&hasChunk)','',/mixed cap/],
    ['if(WARM_AUTO&&hasChunk&&','if(WARM_AUTO&&x.userData.chunk&&',/mixed batch/],
    ['Math.max(B,ceiling):B)-(performance.now()-t0)','Math.max(B,ceiling):B)',/earlier build/],
    ['frameNo-n.warmF>=4','frameNo-n.warmF>=5',/age boost/],
    ['if(count&&ms>0.02)','if(ms>0.02)',/empty sample/],
    ['Math.min(0.25,Math.max(0.002','Math.min(1,Math.max(0.002',/upper clamp/],
    ['Math.max(0.002,(ms','Math.max(0,(ms',/lower clamp/],
    ['if(adaptive&&!b)','if(false)',/learn continuations/],
    ['WARM_FIXED_MS+(groups+(x.userData.ng||1))*S.core.drawMs','0',/exact time/],
    ['WARM_ISO&&','false&&',/isolation/],
    ['WARM_N===24','WARM_N<=24',/below 24/],
    ['WARM_ISO&&','WARM_N===24&&',/force isolation/],
    ["Q.get('warmiso')==='1'","true",/disable isolation/],
    ['if(big)oversizeFrame=frameNo;','',/isolation/],
    ['(big&&sel.length)','false',/isolation/],
    ['sel.length>=WARM_N','sel.length>WARM_N',/mesh cap/],
    ["qn('warmn',96)",'96',/isolation/],
    ['bytes+x.userData.wb>lim','bytes+x.userData.wb>=lim',/exact fit/],
    ['aged?2*WARM_UNIT:WARM_UNIT','WARM_UNIT',/aged ceiling/],
    ['aged?2*WARM_UNIT:WARM_UNIT','Infinity',/aged ceiling/],
    ['Math.min(WARM_UNIT,Math.max(0,left)*S.r1.warmRate),!did','Infinity,!did',/rate limit/],
  ]){
    assert.equal(reader.split(from).length,2,from);
    assert.throws(()=>boundaries(reader.replace(from,to)),why,from);
  }
  // Compare the experimental arms to the already verified classic corpus.
  const bounded=await open('core=0&bake=0&fix=12,14','',oracle),frozen=await open('core=1&bake=0&fix=10,12,13,14&prof=1&sms=1');
  const cameras=[];
  for(let i=0;i<12;i++){
    const cam=new T.PerspectiveCamera(45,1.6,.5,9000);
    cam.position.set(100*Math.sin(i),18,100*Math.cos(i));cam.lookAt(0,0,0);cam.updateMatrixWorld();
    cameras.push(new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)));
  }
  let inside=0,outside=0;
  for(let i=0;i<33;i++){
    const a=await bounded.load(i),b=await frozen.load(i),ref=meshes(js.api.nodes[i]);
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
        assert.ok(x.matrixWorld.equals(y.matrixWorld),'frozen world');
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
    bounded.api.evict(a);frozen.api.evict(b);
  }
  assert.ok(inside&&outside);assert.equal(frozen.S.r0.warmBytes,api.mem);
  assert.deepEqual(frozen.S.core.fallbacks,[]);
  assert.equal(frozen.S.r0.warmMeshes,2251);
  assert.deepEqual(frozen.S.prof.fixesEffective,[14,10,13]);
  console.log({coreMeshes:frozen.S.r0.warmMeshes,inside,outside});
  await bounded.close();await frozen.close();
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
  const auto=await open('core=1&bake=0&sms=1.5&coreinject=2&prof=1');
  const stamps=[];
  auto.api.warmQ.push=function(n){
    stamps.push([n.warmF,auto.api.frame]);
    return Array.prototype.push.call(this,n);
  };
  const first=await auto.load(i);
  auto.api.evict(first);
  await auto.advance(first);
  assert.equal(first.state,'failed');
  assert.match(auto.S.errors.pop(),/inject .*901/);
  assert.deepEqual([auto.api.mem,stamps.length,auto.S.core.fallbacks.length],[0,1,0]);
  const retry=await auto.load(i);
  assert.ok(first===retry&&stamps.length===2&&stamps[0][1]<stamps[1][1]);
  assert.equal(stamps[0][0],stamps[0][1],'chunk load stamp');
  assert.equal(stamps[1][0],stamps[1][1],'retry load stamp');
  await auto.close();
  const single=await open('core=1&bake=0&coreinject=2&prof=1&fix=8&warmn=24');
  compare(await single.load(i),js.api.nodes[i],single.blobs.get(1));
  assert.equal(single.S.prof.bufferData.reduce((a,b)=>a+b,0),single.count);
  assert.ok(single.bigFrames.size>1);
  const before=single.api.mem;
  await single.advance(single.api.nodes[0]);
  assert.equal(single.api.nodes[0].state,'failed');
  assert.match(single.S.errors.pop(),/inject .*901/);
  assert.deepEqual(single.S.core.fallbacks,[]);
  assert.equal(single.api.mem,before);
  compare(await single.load(1),js.api.nodes[1],single.blobs.get(3));
  await single.close();await js.close();
  await open('core=1&bake=0','missing');
  for(const [fault,why] of [['legacy','format-1'],['corrupt',null],['level',null],['parts',null],['',null]]){
    const r=await open('core=1&bake=0'+(fault?'':'&fix=off'),fault);
    if(fault!=='legacy')await r.load(fault==='parts'?i:0);
    assert.equal(r.S.core.why,why);
    if(fault==='level'||fault==='parts')assert.match(r.S.errors[0],/blob disagrees with index or options/);
    if(!fault)assert.equal(r.S.core.tiles,1);
    else if(why===null)assert.deepEqual([r.S.core.badBlob,r.api.mem,r.S.errors.length,r.S.core.fallbacks.length],[1,0,1,0]);
    await r.close();
  }
}
