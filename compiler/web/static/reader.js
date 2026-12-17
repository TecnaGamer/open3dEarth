// open3dearth browser reader (WEB-1, minimal). Static files only: tiles/<area>/latest.json -> <build>/index.json + materials.json,
// tiles from packs by byte range when the server answers ranges, else from per-tile files. Quadtree LOD by screen-space error,
// nearest-first queue (at most 6 requests in flight), LRU eviction under a memory budget, shared materials and textures.
// No geocoder, no address search, no analytics, no cookies, no storage. View state lives in the URL fragment only.
// R0-hitch (research/places/r0/HITCH_NOTES.md): the hitch fixes of research/places/reader2/REVIEW.md section 5 sit behind
// ?fix=<n,...> or ?fix=all (REVIEW numbering 1..9); none is on by default. Always on (bug fixes): format-2 tiles can be
// evicted and loaded again, S.netBytes counts each URL once, the tile worker loads facade decoders on first use
// (?lazyfac=0: at worker start, as before). ?fly=<path>&speed=<m/s> runs the measurement harness (fly.js, section "fly").
// R1-stream (research/places/r1/DESIGN.md): #1 (warm uploads) and #2 (off-thread texture decode) are on by default;
// ?ring=<s> prefetch ring along the predicted camera path (default 2 s, 0 = off), ?sms=<ms> one main-thread streaming
// budget per frame with ?smsnow=<ms> while a wanted tile waits (default 0 = the R0 budgets; candidates 1.5 and 4, off until
// measured on a GPU, with the texture-ready gate), ?fade=<ms> dithered LOD cross-fade (default 0 = off until measured
// on a GPU), ?ring3mb=<MB> cap of the all-around prefetch (default 64). ?fix=off is the reader before R0: no fix, no ring, no budget, no fade (?fix=off,6 = only #6).
(function(){
'use strict';
const V=window.O3E_VIEW,$=function(id){return document.getElementById(id);};
const Q=new URLSearchParams(location.search),AREA=Q.get('area')||'fellspoint',CORE_REQUESTED=Q.get('core')!=='0';
// Keep historical all stable. Core defaults survive fallback. Prefix numeric additions with + (decoded as space) or %2B.
const FIXES=[1,2,3,4,5,6,7,8,9],FX={},KNOWN_FIXES=FIXES.concat([10,12,13,14]),FIX_ON=[1,2],OLD=(Q.get('fix')||'').split(',').indexOf('off')>=0;
(function(){const f=Q.get('fix')||'';if(!OLD)FIX_ON.forEach(function(k){FX[k]=true;});
  if(CORE_REQUESTED&&!OLD&&(!Q.has('fix')||/^[+ ]\d/.test(f)))FX[10]=true;
  (f==='all'?FIXES:f.split(',').map(v=>CORE_REQUESTED&&/^[+ ]{2}/.test(v)?NaN:Number(v))).forEach(function(k){if(KNOWN_FIXES.indexOf(k)>=0)FX[k]=true;});})();
function qn(k,d){return Q.has(k)&&Q.get(k)!==''&&isFinite(+Q.get(k))?+Q.get(k):d;}
const SSE_PX=Q.has('sse')?+Q.get('sse'):24,MAX_INFLIGHT=6;
let BUDGET=(Q.has('budget')?+Q.get('budget'):(/Mobi|Android/.test(navigator.userAgent)?150:400))*1048576;   // ?budget=<MB>: test knob
// R0 knobs: #1 upload MB per frame, #4 shadow refresh every k moving frames, #7 frames a request may stay unwanted,
// #9 network and expansion limits, #2 / #3 main-thread ms per frame for texture uploads / shader warm-up
const WARM_MB=Q.has('warmmb')?+Q.get('warmmb'):4,SHADOW_K=Q.has('shadowk')?Math.max(1,+Q.get('shadowk')):4,CANCEL_F=20,
  NET_MAX=6,EXP_MAX=24,TEX_MS=3,SHADER_MS=8,LAZY_FAC=Q.get('lazyfac')!=='0';
// R1 knobs: ring look-ahead s (K samples), frustum pad (tangent factor), distance slack m, request slots kept for wanted
// tiles, ms a request may stay unneeded, teleport speed m/s, ms the omnidirectional class stays on after the last motion,
// streaming budget ms per frame (and while a tile the view wants NOW is still being built or uploaded), fade ms per phase, fade slots (tiles fading at once), ms a tile waits for its textures
const RING_T=Math.max(0,qn('ring',OLD?0:2)),RING_K=4,RING_PAD=qn('ringpad',1.25),RING_SLACK=qn('ringslack',15),RING_RESERVE=2,
  CANCEL_MS=300,TELE_V=1000,ACTIVE_MS=3000,SMS=Math.max(0,qn('sms',0)),SMS_NOW=Math.max(SMS,qn('smsnow',0)),WARM_UNIT=1048576,RING3_MB=Math.max(0,qn('ring3mb',64)),FADE_MS=Math.max(0,qn('fade',0)),FADE_SLOTS=16,
  TEX_WAIT_MS=2000;
const S=window.O3E_STATS={debugNodes:function(){return index.nodes.map(function(n){return [n.id,n.state||'',!!(n.obj&&n.obj.visible)];});},t0:performance.now(),bytes:0,requests:0,firstFrameMs:null,viewCompleteMs:null,mode:null,
  tilesLoaded:0,tilesShown:0,fps:null,errors:[],fix:KNOWN_FIXES.filter(function(k){return FX[k];}),swaps:0};
S.r0={evictions:0,refetches:0,cancels:0,warmMeshes:0,warmBytes:0,texUploads:0,shaderWarmMs:null,programsAfterWarm:null,khrParallel:null,lazyFac:LAZY_FAC};
function U0(){return {n:0,ms:0,max:0,over:0};}
S.r1={ring:RING_T,sms:SMS,fade:FADE_MS,wantIssued:0,ringIssued:0,wantBytes:0,ringBytes:0,ringCancels:0,ringEvictedUnshown:0,teleports:0,
  boostFrames:0,c3Issued:0,c3Bytes:0,texWaitMs:0,warmUnitMax:0,fades:0,fadeSnaps:0,fadeClones:0,fadeShaderMiss:0,texWaits:0,warmRate:262144,units:{tex:U0(),build:U0(),warm:U0()}};
const U=S.r1.units;
const PROF=Q.get('prof')==='1';
S.core={on:false,why:CORE_REQUESTED?'unavailable':'off',tiles:0,chunks:0,draws:0,oversize:0,fallbacks:[],badBlob:0,compileMs:null};
const CORE=CORE_REQUESTED&&!OLD,CHUNK_LIMIT=524288,WARM_N=Math.max(1,Math.floor(qn('warmn',96))),
  WARM_AUTO=CORE&&SMS>0&&qn('warmn',null)===null,WARM_FIXED_MS=0.15,
  WARM_ISO=Q.has('warmiso')?Q.get('warmiso')==='1':WARM_N===24;
const BAKE=CORE&&Q.get('bake')!=='0',WARMUP=CORE&&Q.get('warmup')==='1';
const bake={on:BAKE,ok:false,tiles2:0,tiles0:0,refused:[],noVerdict:0,demoted:0,transparent:0,groups:0};
if(CORE){S.core.warmN=WARM_N;S.core.warmIso=WARM_ISO;}
if(CORE&&!FX[10])S.core.notes=['Explicit fix list disables default 10. Use fix=+14 to add 14 or include 10 in the list.'];
if(CORE)S.core.warmAuto=WARM_AUTO;
const uploadSamples=[];
if(WARM_AUTO){
  S.core.drawMs=0.004;S.core.uploadRate=S.r1.warmRate;
  S.core.agedFrames=0;S.core.warmAgeMax=0;
}
let coreConfig=null,readBlob=null,oversizeFrame=-1;
function coreFallback(stage){
  S.core.on=false;S.core.why=stage;S.core.fallbacks.push({stage});
  console.warn('reader core fallback',stage);
}
const WASM='instr/o3e_reader.wasm',TABLES='instr/facade_tables.json';
function unavailable(error){
  S.core.on=false;S.core.why='unavailable';
  S.core.reason=String(error?.message||error);
  return Error('reader core unavailable: '+S.core.reason);
}
async function prepareCore(){
  let compileReader;
  try{({readBlob,compileReader}=await import('./instr/core_glue.mjs'));}catch(e){return null;}
  const t=performance.now();
  try{
    if(!readBlob||!compileReader)throw Error('incompatible reader glue');
    if(new Uint8Array(new Uint16Array([1]).buffer)[0]!==1)throw Error('unsupported byte order');
    const ix=index.objects;
    return await compileReader(WASM,ix.files[WASM],ix.tables,ix.tables_sha256);
  }catch(e){throw unavailable(e);}finally{S.core.compileMs=performance.now()-t;}
}
if(performance.setResourceTimingBufferSize)performance.setResourceTimingBufferSize(10000);
// bytes over the network: every resource of the page (HTML, scripts, index, tiles, textures), body size as served. Each URL
// counts once (every module worker lists the same imports, served from cache), again only if it really came over the wire.
S.netBytes=function(){const seen=new Set();return performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'))
  .reduce(function(a,e){const dup=seen.has(e.name);seen.add(e.name);return dup&&!(e.transferSize>0)?a:a+(e.encodedBodySize||e.transferSize||0);},0);};
const status=function(t){const e=$('status');e.textContent=t||'';e.style.display=t?'block':'none';};
function fail(e){S.errors.push(String(e&&e.message||e));status('Could not load: '+(e&&e.message||e));}
function L(p){return new THREE.Vector3(p[0],p[2],-p[1]);}         // level (east, north, up) -> three (x, y, z)
function lev(v){return [v.x,-v.z,v.y];}
function sleep(ms){return new Promise(function(ok){setTimeout(ok,ms);});}

async function getBytes(u,options){const r=await fetch(u,options);if(!r.ok)throw new Error(u+' '+r.status);const b=await r.arrayBuffer();S.bytes+=b.byteLength;S.requests++;
  return b;}
function parseJSON(bytes){
  const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
  // In valid JSON every colon outside strings introduces one member.
  // A duplicate (including escaped spellings) loses at least one on parse.
  let members=0;
  const value=JSON.parse(text,function(k,v){
    if(v&&typeof v==='object'&&!Array.isArray(v))members+=Object.keys(v).length;
    return v;
  });
  for(const token of text.matchAll(/"(?:[^"\\]|\\.)*"|:/g))if(token[0]===':')members--;
  if(members)throw Error('duplicate JSON key');
  return value;
}
let verifyDigest;
async function openRelease(){
  if(!/^[\w.-]+$/.test(AREA)||AREA==='.'||AREA==='..')throw Error('invalid map area');
  const dir='tiles/'+AREA+'/',pin=parseJSON(await getBytes(dir+'latest.json',{cache:'no-store'}));
  const full=pin&&Object.hasOwn(pin,'manifest_sha256');
  if(full&&AREA.includes('.'))throw Error('invalid map area');
  if(typeof pin?.build!=='string'||!/^[a-f0-9]{16}$/.test(pin.build)||Object.keys(pin).length!==(full?2:1)||
     (full&&(typeof pin.manifest_sha256!=='string'||!/^[a-f0-9]{64}$/.test(pin.manifest_sha256)||!pin.manifest_sha256.startsWith(pin.build))))
    throw Error('invalid manifest pointer');
  base=dir+pin.build+'/';
  const early=FX[8]?getBytes(base+'materials.json').catch(()=>null):null;
  const ix=parseJSON(await getBytes(base+'index.json',{cache:'no-cache'}));
  if(ix?.schema!=='o3e.web.index'||ix.version!==1||ix.area!==AREA||ix.build!==pin.build)
    throw Error('manifest area, version or build mismatch, reload needed');
  (ix.requires||[]).forEach(function(r){if(REQUIRES.indexOf(r)<0)throw Error('this map needs a newer reader ('+r+')');});
  const objects='objects' in ix||'manifest' in ix||'manifest_sha256' in ix||
    ix.requires?.includes('o3e-tile-o3i@2')||ix.nodes.some(n=>'obj' in n);
  if(!!objects!==full)throw Error('missing or downgraded format-2 manifest pointer');
  const materials=await early||await getBytes(base+'materials.json');
  if(full){
    const glue=await import('./instr/core_glue.mjs');
    await glue.verifyManifest(ix,pin,materials);
    verifyDigest=glue.verifyDigest;
    const {files,tables,tables_sha256}=ix.objects;
    for(const name of [WASM,'instr/core_glue.mjs','instr/core_worker.mjs',ix.objects.worker]){
      if(!/^[a-f0-9]{64}$/.test(files?.[name]))throw unavailable('missing pin for '+name);
    }
    if(tables||ix.nodes.some(n=>n.fac)){
      if(tables!==TABLES||!/^[a-f0-9]{64}$/.test(tables_sha256)||tables_sha256!==files[TABLES])
        throw unavailable('invalid facade tables pin');
    }
  }else if(ix.facades||ix.requires?.includes('o3e-facade-frame@1')||ix.nodes.some(n=>n.fac)){
    (await import('./instr/core_glue.mjs')).verifyFrames(ix,false);
  }
  lib=parseJSON(materials);
  index=ix;
}
async function inflate(buf){return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();}

let base,index,lib,renderer,cam,ctl,Lk,root,loader,byId={},mats={},texCache={},rootsN=[];
const gltfLoader=new THREE.GLTFLoader();
// main-thread streaming work, ms: SW outside the frame callback since the last frame (tile meshes built from worker
// results), SIN inside the current frame callback (warm uploads, texture uploads, shader warm-up, cancels, eviction)
let SW=0,SIN=0;

let texPending=0;const texQ=[];
function tex(url,srgb){let t=texCache[url];if(t)return t;texPending++;
  if(FX[2]){t=texCache[url]=new THREE.Texture();t.flipY=false;t.userData.o3=0;     // #2: decoded off the main thread, uploaded by texStep (o3: 0 pending, 1 done)
    fetch(url).then(function(r){if(!r.ok)throw new Error('texture '+url+' '+r.status);return r.blob();})
      .then(function(b){return createImageBitmap(b,{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'default'});})
      .then(function(bm){texQ.push([t,bm]);},function(e){texPending--;t.userData.o3=1;fail(e);});}
  else t=texCache[url]=new THREE.TextureLoader().load(url,function(){texPending--;dirty=true;shadowDirty=true;},undefined,function(){texPending--;});
  t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
  if(srgb)t.encoding=THREE.sRGBEncoding;
  return t;}
function texOne(){const x=texQ.shift();x[0].image=x[1];x[0].needsUpdate=true;renderer.initTexture(x[0]);x[0].userData.o3=1;texPending--;S.r0.texUploads++;
  dirty=true;shadowDirty=true;}
function texStep(){const t0=performance.now();          // #2 with sms=0: at most TEX_MS of uploads per frame (at least one)
  while(texQ.length){texOne();if(performance.now()-t0>=TEX_MS)break;}
  SIN+=performance.now()-t0;}
function texIdle(){return texPending===0&&texQ.length===0;}
S.r0.state=function(){return {texPending:texPending,texQ:texQ.length,warmQ:warmQ.length,shaderQ:shaderQ?shaderQ.length:null,pendingNow:pendingNow,inflight:inflight,tilesShown:S.tilesShown,phase:fly&&fly.phase};};
function material(name){let m=mats[name];if(m)return m;const r=lib[name];if(!r)throw new Error('material '+name+' not in the library');
  m=mats[name]=V.material(name,r,tex);if(FADE_MS>0)fadePatch(m,FADE_U0);return m;}

// ---- #3 shader warm-up: one dummy mesh per library material compiled against a scene with the same lights, fog and
// environment, SHADER_MS per frame from the start; then one shadow pass of all dummies for the depth variants. three r147
// links each program synchronously inside compile (getProgram reads its uniforms at once), so KHR_parallel_shader_compile
// cannot overlap them without patching three; the warm-up runs before tiles need the programs instead.
let shaderQ=null,WS=null,WSsun=null;const shaderKeep=[];
function shaderInit(){const gl=renderer.getContext();S.r0.khrParallel=!!gl.getExtension('KHR_parallel_shader_compile');
  WS=new THREE.Scene();WS.fog=Lk.scene.fog;WS.environment=Lk.scene.environment;
  WS.add(new THREE.HemisphereLight(0xffffff,0xffffff,1));WSsun=new THREE.DirectionalLight(0xffffff,1);WSsun.castShadow=true;
  WSsun.shadow.mapSize.set(2048,2048);WS.add(WSsun,WSsun.target);
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,1,0,0,0,1,0],3));
  g.setAttribute('normal',new THREE.Float32BufferAttribute([0,0,1,0,0,1,0,0,1],3));g.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,1,0,0,1],2));
  g.setAttribute('uv2',g.attributes.uv);
  const ph={},phTex=function(url,srgb){const k=srgb?1:0;if(!ph[k]){const t=new THREE.DataTexture(new Uint8Array([128,128,128,255]),1,1);
    t.needsUpdate=true;t.wrapS=t.wrapT=THREE.RepeatWrapping;if(srgb)t.encoding=THREE.sRGBEncoding;ph[k]=t;}return ph[k];};
  shaderQ=Object.keys(lib).sort().map(function(name){const mm=V.material(name,lib[name],phTex);if(FADE_MS>0)fadePatch(mm,FADE_U0);const m=new THREE.Mesh(g,mm);
    m.castShadow=m.receiveShadow=true;m.frustumCulled=false;return m;});
  S.r0.shaderWarmMs=0;return g;}
// #14 uses #3's factory, placeholders and lighting. r147 selects UVs by map
// use, not buffer presence. Object tiles have no tangents, skin or morphs.
// Match chunkBuild and the indexed JS object meshes, including r147's half UV marker.
function bootLayouts(){
  const layouts=[];
  for(const fmt of [0,1,2,3,7])for(const Index of [Uint16Array,Uint32Array]){
    const g=new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.BufferAttribute(new Uint16Array([0,0,0,0,1,0,0,0,0,1,0,0]),4));
    if(fmt&1)g.setAttribute('normal',new THREE.BufferAttribute(new Int8Array([0,0,127,0,0,0,127,0,0,0,127,0]),4,true));
    if(fmt&2){
      const uv=new THREE.BufferAttribute(fmt&4?new Uint16Array([0,0,15360,0,0,15360]):new Float32Array([0,0,1,0,0,1]),2);
      if(fmt&4)uv.isFloat16BufferAttribute=true;
      g.setAttribute('uv',uv);g.setAttribute('uv2',uv);
    }
    g.setIndex(new THREE.BufferAttribute(new Index([0,1,2]),1));layouts.push(g);
  }
  return layouts;
}
function bootCompile(){
  const start=performance.now(),sd=renderer.shadowMap.needsUpdate;
  const geometry=shaderInit(),layouts=bootLayouts(),seen=new Set(),fadeDepth=FADE_MS>0?makeFadeDepth(FADE_U0):null;
  WSsun.position.set(0,0,2);WSsun.shadow.mapSize.set(16,16);
  for(const x of shaderQ){
    const m=x.material,key=[m.type,m.side,m.shadowSide,m.flatShading,m.vertexColors,m.alphaTest>0,
      !!m.map,!!m.normalMap,!!m.roughnessMap,!!m.aoMap,m.customProgramCacheKey()].join('|');
    if(seen.has(key))continue;
    seen.add(key);shaderKeep.push(x);
    for(const g of [geometry,...layouts]){
      if(m.normalMap&&!g.attributes.normal)continue;
      if((m.map||m.normalMap||m.roughnessMap||m.aoMap)&&!g.attributes.uv)continue;
      const caster=g===geometry?x:new THREE.Mesh(g,m);
      caster.frustumCulled=false;caster.castShadow=caster.receiveShadow=true;WS.add(caster);
      if(fadeDepth&&!(m.alphaTest>0)){
        const faded=new THREE.Mesh(g,m);
        faded.frustumCulled=false;faded.castShadow=true;faded.customDepthMaterial=fadeDepth;
        WS.add(faded);
      }
    }
  }
  if(WARMUP){
    const triangle=new THREE.Mesh(geometry,cheap);
    triangle.frustumCulled=false;WS.add(triangle);
  }
  if(Lk.sky.material){
    const sky=new THREE.Mesh(geometry,Lk.sky.material);
    sky.frustumCulled=false;WS.add(sky);
  }
  shaderQ=null;
  try{
    renderer.compile(WS,cam);
    // compile omits the shadow pass. Let Three select the actual depth variants.
    renderer.shadowMap.needsUpdate=true;scissorRender(WS);
  }finally{
    renderer.shadowMap.needsUpdate=sd;
    if(WSsun.shadow.map){WSsun.shadow.map.dispose();WSsun.shadow.map=null;}
  }
  S.r0.shaderWarmMs=performance.now()-start;S.r0.programsAfterWarm=renderer.info.programs.length;
  if(PROF){S.prof.bootCompileMs=S.r0.shaderWarmMs;S.prof.bootPrograms=S.r0.programsAfterWarm;}
  effectiveFix(14);
}
function shaderStep(){const t0=performance.now();
  while(shaderQ.length&&performance.now()-t0<SHADER_MS){const m=shaderQ.shift();WS.add(m);renderer.compile(WS,cam);WS.remove(m);shaderKeep.push(m);}
  if(!shaderQ.length){shaderKeep.forEach(function(m){WS.add(m);});                  // depth programs: one shadow pass
    const sd=renderer.shadowMap.needsUpdate;renderer.shadowMap.needsUpdate=true;scissorRender(WS);renderer.shadowMap.needsUpdate=sd;
    shaderKeep.forEach(function(m){WS.remove(m);});if(WSsun.shadow.map){WSsun.shadow.map.dispose();WSsun.shadow.map=null;}
    shaderQ=null;S.r0.programsAfterWarm=renderer.info.programs.length;shadowDirty=true;}   // dummy materials stay referenced: the programs live on
  const dt=performance.now()-t0;S.r0.shaderWarmMs+=dt;SIN+=dt;}
function scissorRender(sc){renderer.setScissorTest(true);renderer.setScissor(0,0,1,1);try{renderer.render(sc,cam);}finally{renderer.setScissorTest(false);
  renderer.setScissor(0,0,renderer.domElement.clientWidth,renderer.domElement.clientHeight);}}

// ---- fetching: packs by range (object storage) or per-tile files (plain static servers)
async function detectMode(){const pack=index.nodes.find(function(n){return n.pack;});if(!pack){S.mode='files';return;}
  try{const r=await fetch(base+pack.pack,{headers:{Range:'bytes=0-7'}});
    if(r.status===206){await r.arrayBuffer();S.bytes+=8;S.requests++;S.mode='packs';return;}
    if(r.body)r.body.cancel();}catch(e){}
  S.mode='files';}
function fopt(n){const o={};if(n.ac)o.signal=n.ac.signal;if(FX[9])o.priority=n.prio||'auto';return o;}
async function fetchTile(n){let r;
  if(S.mode==='packs'){r=await fetch(base+n.pack,Object.assign({headers:{Range:'bytes='+n.off+'-'+(n.off+n.len-1)}},fopt(n)));
    if(r.status!==206){if(r.body)r.body.cancel();S.mode='files';return fetchTile(n);}}
  else r=await fetch(base+n.file,fopt(n));
  if(!r.ok)throw new Error('tile '+n.id+' '+r.status);
  const z=await r.arrayBuffer();S.bytes+=z.byteLength;S.requests++;netDone(n);
  if(index.manifest)await verifyDigest(z,n.sha256,'GLB '+n.id);
  return inflate(z);}

function parse(buf){return new Promise(function(ok,no){gltfLoader.parse(buf,'',ok,no);});}

// ---- INSTR-3 facades from instruction objects (research/places/instr3/DESIGN_NOTES.md): one brotli-encoded O3I object per
// L2 tile, decoded by the HTTP layer (Content-Encoding: br), checked and expanded in a module worker, quantised meshes.
const REQUIRES=['o3e-facades-o3i@1','o3e-facade-frame@1','o3e-geom-o3i@1','o3e-tile-o3i@2'],FQ=Q.get('fq')!=='0';   // ?fq=0: unquantised Float32 facades (comparison only)
const O3I_MAGIC=[0x89,0x4f,0x33,0x49,0x0d,0x0a,0x1a,0x0a];
let facW=[],facReady=null,facSeq=0;const facWait={};
const FAC_WORKERS=Math.max(1,Math.min(4,((navigator.hardwareConcurrency||2)>>1)));   // tiles expand in parallel, nearest first
S.fac={tiles:0,objectBytes:0,decodedBytes:0,fallback:null,ms:[],worker:[],gpuBytes:0,workers:FAC_WORKERS};
// INSTR-4: at most FAC_WORKERS (<= 4) workers in all: split between facade and geometry workers when a site has both
function geoN(){return index.facades?Math.max(1,FAC_WORKERS>>1):FAC_WORKERS;}
function facN(){return index.geoms?Math.max(1,FAC_WORKERS-geoN()):FAC_WORKERS;}
function facInit(){if(facReady)return facReady;
  const all=[];
  for(let i=0;i<facN();i++){const w=new Worker(index.facades.worker,{type:'module'});w.busy=0;facW.push(w);
    all.push(new Promise(function(ok,no){
      w.onmessage=function(ev){const m=ev.data;
        if(m.type==='ready'){ok();return;}
        if(m.type==='error'&&m.id===undefined){no(new Error(m.error));return;}
        const q=facWait[m.id];if(!q)return;delete facWait[m.id];w.busy--;
        if(m.type==='error')q[1](new Error('facades: '+m.error));else q[0](m);};
      w.onerror=function(e){no(new Error('facade worker: '+(e.message||'failed')));
        Object.keys(facWait).forEach(function(k){if(facWait[k][2]===w){facWait[k][1](new Error('facade worker: '+(e.message||'failed')));delete facWait[k];}});};
      w.postMessage({type:'init',tablesUrl:new URL(index.facades.tables,location.href).href,tablesSha256:index.facades.tables_sha256});}));}
  facReady=Promise.all(all);return facReady;}
async function unbrotli(buf){       // the host served the object without Content-Encoding: br
  if(typeof DecompressionStream==='undefined')throw new Error('facade object arrived brotli-encoded and this browser cannot decode it');
  let ds;try{ds=new DecompressionStream('brotli');}catch(e){throw new Error('facade object arrived brotli-encoded (host dropped Content-Encoding: br) and this browser has no brotli DecompressionStream');}
  S.fac.fallback='DecompressionStream';
  return new Response(new Blob([buf]).stream().pipeThrough(ds)).arrayBuffer();}
async function loadFacades(n){const t0=performance.now();await facInit();
  const r=await fetch(base+n.fac.file);if(!r.ok)throw new Error('facades '+n.id+' '+r.status);
  let b=await r.arrayBuffer();S.requests++;
  const h=new Uint8Array(b,0,Math.min(8,b.byteLength));if(!O3I_MAGIC.every(function(v,i){return h[i]===v;}))b=await unbrotli(b);
  S.fac.decodedBytes+=b.byteLength;
  const w=facW.reduce(function(a,x){return x.busy<a.busy?x:a;});w.busy++;
  const id=++facSeq,res=new Promise(function(ok,no){facWait[id]=[ok,no,w];});
  w.postMessage({type:'tile',id:id,buf:b,root:n.fac.root,origin:n.fac.origin,quant:FQ,half:renderer.capabilities.isWebGL2},[b]);
  const m=await res;m.t0=t0;return m;}
// one mesh at a time (facGroup, facMesh, facDone), so the streaming budget can spread a tile over frames (R1 buildQ)
function facGroup(o,n){
  // CITY-1: records of a chunk build stay in the chunk's frame; fac.frame (glTF axes, column-major) places them in the site frame
  if(n.fac.frame){const g=new THREE.Group();g.matrix.fromArray(n.fac.frame);g.matrixAutoUpdate=false;g.userData.fac=true;o.add(g);o=g;}
  return o;}
// JS descriptors have no per-draw bounds. Match r147's box-center sphere
// directly on the stored XYZ lanes (quantized positions have a fourth pad).
function storedBounds(g){
  const {array:a,itemSize:k}=g.attributes.position;
  if(!a.length)return;
  let x=Infinity,y=Infinity,z=Infinity,X=-Infinity,Y=-Infinity,Z=-Infinity;
  for(let i=0;i<a.length;i+=k){
    x=Math.min(x,a[i]);y=Math.min(y,a[i+1]);z=Math.min(z,a[i+2]);
    X=Math.max(X,a[i]);Y=Math.max(Y,a[i+1]);Z=Math.max(Z,a[i+2]);
  }
  g.boundingBox=new THREE.Box3(new THREE.Vector3(x,y,z),new THREE.Vector3(X,Y,Z));
  const c=g.boundingBox.getCenter(new THREE.Vector3());
  let r2=0;
  for(let i=0;i<a.length;i+=k){
    const dx=a[i]-c.x,dy=a[i+1]-c.y,dz=a[i+2]-c.z;
    r2=Math.max(r2,dx*dx+dy*dy+dz*dz);
  }
  g.boundingSphere=new THREE.Sphere(c,Math.sqrt(r2));
  effectiveFix(12);
}
function facMesh(o,og,d){const g=new THREE.BufferGeometry();
  if(d.pos){g.setAttribute('position',new THREE.BufferAttribute(d.pos,4));g.setAttribute('normal',new THREE.BufferAttribute(d.nrm,4,true));
    g.setAttribute('uv',d.uvHalf?new THREE.Float16BufferAttribute(d.uv,2):new THREE.BufferAttribute(d.uv,2));}
  else{g.setAttribute('position',new THREE.BufferAttribute(d.position,3));g.setAttribute('normal',new THREE.BufferAttribute(d.normal,3));
    g.setAttribute('uv',new THREE.BufferAttribute(d.uv,2));}
  g.setIndex(new THREE.BufferAttribute(d.index,1));if(FX[12]&&!CORE)storedBounds(g);
  const x=new THREE.Mesh(g,material(d.material));if(x.material.aoMap)g.setAttribute('uv2',g.attributes.uv);
  if(d.pos){x.position.set(og.x+d.lo[0],og.y+d.lo[1],og.z+d.lo[2]);x.scale.setScalar(d.step);}else x.position.copy(og);
  x.userData.fac=true;x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();o.add(x);return d.bytes;}
function facDone(n,m,bytes){n.facBytes=bytes;S.fac.gpuBytes+=bytes;S.fac.tiles++;S.fac.ms.push(Math.round(performance.now()-m.t0));if(!m.core)S.fac.worker.push(m.stats);}
function addFacades(o,n,m){const og=L(n.fac.origin);let bytes=0;o=facGroup(o,n);
  m.meshes.forEach(function(d){bytes+=facMesh(o,og,d);});facDone(n,m,bytes);}
// ---- INSTR-4 geometry from instruction objects (research/places/instr4/DESIGN_NOTES.md): one brotli-encoded O3I object per
// tile (g/<lvl>_<x>_<y>.o3i.br: GEOM + GMAT, HGRD on L0) decoded in module workers to the baked tiles' own GPU layout. A
// tile whose geometry is all in its object has no GLB file.
let geoW=[],geoReady=null,geoSeq=0;const geoWait={};
S.geo={tiles:0,objectBytes:0,decodedBytes:0,ms:[],worker:[],gpuBytes:0};
function geoInit(){if(geoReady)return geoReady;
  const all=[];
  for(let i=0;i<geoN();i++){const w=new Worker(index.geoms.worker,{type:'module'});w.busy=0;geoW.push(w);
    all.push(new Promise(function(ok,no){
      w.onmessage=function(ev){const m=ev.data;
        if(m.type==='ready'){ok();return;}
        const q=geoWait[m.id];if(!q)return;delete geoWait[m.id];w.busy--;
        if(m.type==='error')q[1](new Error('geometry: '+m.error));else q[0](m);};
      w.onerror=function(e){no(new Error('geometry worker: '+(e.message||'failed')));
        Object.keys(geoWait).forEach(function(k){if(geoWait[k][2]===w){geoWait[k][1](new Error('geometry worker: '+(e.message||'failed')));delete geoWait[k];}});};}));}
  geoReady=Promise.all(all);return geoReady;}
async function loadGeoms(n){const t0=performance.now();await geoInit();
  const r=await fetch(base+n.geo.file);if(!r.ok)throw new Error('geometry '+n.id+' '+r.status);
  let b=await r.arrayBuffer();S.requests++;
  const h=new Uint8Array(b,0,Math.min(8,b.byteLength));if(!O3I_MAGIC.every(function(v,i){return h[i]===v;}))b=await unbrotli(b);
  S.geo.decodedBytes+=b.byteLength;
  const w=geoW.reduce(function(a,x){return x.busy<a.busy?x:a;});w.busy++;
  const id=++geoSeq,res=new Promise(function(ok,no){geoWait[id]=[ok,no,w];});
  w.postMessage({type:'tile',id:id,buf:b,root:n.geo.root},[b]);
  const m=await res;m.t0=t0;return m;}
function geoMesh(o,og,d){const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.BufferAttribute(d.pos,4));
  if(d.nrm)g.setAttribute('normal',new THREE.BufferAttribute(d.nrm,4,true));
  if(d.uv)g.setAttribute('uv',new THREE.BufferAttribute(d.uv,2));
  g.setIndex(new THREE.BufferAttribute(d.index,1));if(FX[12]&&!CORE)storedBounds(g);
  const x=new THREE.Mesh(g,material(d.material));if(x.material.aoMap&&d.uv)g.setAttribute('uv2',g.attributes.uv);
  x.position.set(og.x+d.lo[0],og.y+d.lo[1],og.z+d.lo[2]);x.scale.setScalar(d.step);
  x.userData.geo=true;x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();o.add(x);return d.bytes;}
function geoDone(n,m,bytes){n.geoBytes=bytes;S.geo.gpuBytes+=bytes;S.geo.tiles++;S.geo.ms.push(Math.round(performance.now()-m.t0));if(!m.core)S.geo.worker.push(m.stats);}
function addGeoms(o,n,m){const og=L(n.geo.origin);let bytes=0;
  m.meshes.forEach(function(d){bytes+=geoMesh(o,og,d);});geoDone(n,m,bytes);}
// One set of attributes per chunk. All views live through picking until whole-tile eviction.
function chunkBuild(j){
  const {m,n,o}=j,{chunks,draws,names}=m.core,c=chunks[j.ci++];
  const baked=m.core.header.layout===2,fac=draws[c.firstDraw].class===2;
  if(baked&&j.ci===1&&names.some(name=>material(name).transparent||lib[name].transparent===true)){
    bake.transparent++;throw Error('transparent-in-chunk '+n.id);
  }
  if(fac&&!j.fo)j.fo=facGroup(o,n);
  const parent=fac?j.fo:o,og=L((fac?n.fac:n.geo).origin);
  const attr=(Type,off,count,size,norm=false)=>new THREE.BufferAttribute(new Type(m.blob,off,count*size),size,norm);
  const pos=attr(Uint16Array,c.posOff,c.nv,4),idx=attr(c.is===4?Uint32Array:Uint16Array,c.idxOff,c.ni,1);
  const normal=c.fmt&1?attr(Int8Array,c.nrmOff,c.nv,4,true):null;
  const uv=c.fmt&2?attr(c.fmt&4?Uint16Array:Float32Array,c.uvOff,c.nv,2):null;
  if(c.fmt&4)uv.isFloat16BufferAttribute=true; // r147 Float16BufferAttribute would copy
  let ds,materials,grouped=false;
  if(baked){
    ds=draws.slice(c.firstDraw,c.firstDraw+c.nDraws);
    materials=ds.map(d=>material(names[d.material]));
    grouped=materials.every(mat=>(mat.alphaTest>0)===(materials[0].alphaTest>0));
    if(!grouped)bake.demoted++;
  }
  j.groups=c.nDraws;j.built=0;
  for(let i=0;i<(grouped?1:c.nDraws);i++){
    const d=draws[c.firstDraw+i],g=new THREE.BufferGeometry();
    const mat=grouped?materials:material(names[d.material]);
    const bounds=grouped?c:d,frame=grouped?m.core.frames[c.frame]:d;
    g.setAttribute('position',pos);if(normal)g.setAttribute('normal',normal);
    if(uv){g.setAttribute('uv',uv);if(grouped?materials.some(m=>m.aoMap):mat.aoMap)g.setAttribute('uv2',uv);}
    g.setIndex(idx);
    if(grouped)ds.forEach((draw,k)=>g.addGroup(draw.idxStart,draw.idxCount,k));
    else g.setDrawRange(d.idxStart,d.idxCount);
    g.boundingBox=new THREE.Box3(new THREE.Vector3(...bounds.qmin),new THREE.Vector3(...bounds.qmax));
    g.boundingSphere=new THREE.Sphere(g.boundingBox.getCenter(new THREE.Vector3()),Math.sqrt(bounds.rad2x4)/2);
    const x=new THREE.Mesh(g,mat);
    x.position.set(og.x+frame.lo[0],og.y+frame.lo[1],og.z+frame.lo[2]);x.scale.setScalar(frame.step);
    x.userData[fac?'fac':'geo']=true;x.userData.chunk=true;x.userData.wb=i?0:c.bytes;
    if(grouped){x.userData.draws=ds;x.userData.ng=ds.length;}
    else x.userData.draw=d;
    x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();parent.add(x);
    j.built++;
  }
  j.objects=(j.objects||0)+j.built;
  if(fac)j.fb+=c.bytes;else j.gb+=c.bytes;

}
function blobDone(j){
  const {m,n}=j,h=m.core.header;
  if(n.fac)facDone(n,m,j.fb);if(n.geo)geoDone(n,m,j.gb);
  S.core.objects+=j.objects;
  if(h.layout===2)bake.groups+=h.nDraws;
  S.core.tiles++;S.core.chunks+=h.nChunks;S.core.draws+=h.nDraws;S.core.oversize+=h.nOversize;
}
// R1 build queue (sms > 0): a worker result is turned into meshes by streamStep, one mesh per unit, inside the budget
const buildQ=[];
function buildOne(){const j=buildQ[0],m=j.m;
  try{
    if(j.n.cancelled)throw abortErr();
    if(m.core){
      chunkBuild(j);
      if(j.ci===m.core.chunks.length){blobDone(j);buildQ.shift();j.ok();}
      return;
    }
    if(m.fac&&j.fi<m.fac.meshes.length){if(j.fi===0){j.fo=facGroup(j.o,j.n);j.og=L(j.n.fac.origin);}j.fb+=facMesh(j.fo,j.og,m.fac.meshes[j.fi++]);return;}
    if(m.geo&&j.gi<m.geo.meshes.length){if(j.gi===0)j.og2=L(j.n.geo.origin);j.gb+=geoMesh(j.o,j.og2,m.geo.meshes[j.gi++]);return;}
    buildQ.shift();if(m.fac)facDone(j.n,m.fac,j.fb);if(m.geo)geoDone(j.n,m.geo,j.gb);j.ok();}
  catch(e){const k=buildQ.indexOf(j);if(k>=0)buildQ.splice(k,1);j.no(e);}}
// ---- INSTR-5 (format 2, research/places/instr5/DESIGN_NOTES.md): ONE digest-addressed object per tile (facade and
// geometry chunks together): one fetch, one container check, one tile worker pool (<= FAC_WORKERS). The INSTR-3/4 paths
// above serve only indexes without an "objects" block (format 1). The index's object block of a node is n.ob (n.obj is
// the loaded three object).
let objW=[],objReady=null,objSeq=0;const objWait={},PRE_URL='instr/tile_worker.mjs';
S.obj={tiles:0,objectBytes:0,decodedBytes:0,ms:[],worker:[]};
function spawnTileWorkers(url){
  const ws=[];
  try{for(let i=0;i<FAC_WORKERS;i++){const w=new Worker(url,{type:'module'});w.busy=0;ws.push(w);}}
  catch(e){ws.forEach(w=>w.terminate());throw e;}
  return ws;
}
function objInit(){if(objReady)return objReady;
  const all=[],ix=index.objects;let ws;
  const config=coreConfig;
  if(config){
    try{ws=spawnTileWorkers('instr/core_worker.mjs');}
    catch(e){coreConfig=null;coreFallback('worker-init');return objInit();}
  }
  else ws=spawnTileWorkers(ix.worker);
  if(config)S.core.workers=[];
  ws.forEach(function(w,slot){objW.push(w);
    all.push(new Promise(function(ok,no){
      w.onmessage=function(ev){const m=ev.data;
        if(m.type==='ready'){
          if(m.frame!==index.manifest.frame){no(Error('tile worker frame mismatch, reload needed'));return;}
          if(config){
            const why=m.core?null:m.why||'unavailable';
            S.core.workers[slot]={on:!!m.core,why};
            if(config.tables&&m.core&&m.tablesSha256!==ix.tables_sha256){
              no(Error('worker tables acknowledgement mismatch'));return;}
          }ok();return;}
        if(m.type==='error'&&m.id===undefined){no(new Error(m.error));return;}
        const q=objWait[m.id];if(!q||q[2]!==w)return;delete objWait[m.id];w.busy--;
        if(m.type==='error')q[1](new Error('tile object: '+m.error));else q[0](m);
        if(FX[9])pump();};
      w.onerror=function(e){no(new Error('tile worker: '+(e.message||'failed')));
        Object.keys(objWait).forEach(function(k){if(objWait[k][2]===w){objWait[k][1](new Error('tile worker: '+(e.message||'failed')));delete objWait[k];}});};
      const init={type:'init',frame:index.manifest.frame,wasmSha256:ix.files[WASM],tablesUrl:ix.tables?new URL(ix.tables,location.href).href:null,tablesSha256:ix.tables_sha256||null,lazy:LAZY_FAC};
      if(config)init.core=config;
      w.postMessage(init);}));});
  objReady=Promise.all(all);
  if(config)objReady=objReady.then(function(){
    const failed=S.core.workers.find(w=>!w.on);
    if(failed)throw Error(failed.why);
    S.core.on=true;
  }).catch(function(error){
    // A rejected module, worker handshake or table install invalidates
    // the whole pool. Keep the rejected promise for concurrent loads.
    ws.forEach(w=>w.terminate());objW=[];throw unavailable(error);
  });
  return objReady;}
function layoutFor(n){
  return BAKE&&FQ&&coreConfig?.webgl2&&bake.ok&&n.ob.bake?.fits===true&&n.ob.bake.layout===2?2:0;
}
function postJob(w,n,b){w.busy++;const id=++objSeq,layout=layoutFor(n);n.job={id,w,layout};
  const res=new Promise(function(ok,no){objWait[id]=[ok,no,w];});
  w.postMessage({type:'tile',id:id,layout,buf:b,key:n.key,frame:index.manifest.frame,root:n.ob.root,facOrigin:n.fac?n.fac.origin:null,quant:FQ,half:renderer.capabilities.isWebGL2},[b]);
  return res;}
// #9: fetched objects wait here; a free worker takes the coarsest, then nearest one (one job per worker at a time)
const expQ=[];let netInflight=0;
function netDone(n){if(n.net){n.net=false;netInflight--;}}
function expEnqueue(n,b){return new Promise(function(ok,no){n.expJob=[ok,no,b];expQ.push(n);pump();});}
function pump(){while(expQ.length){let w=null;for(let i=0;i<objW.length;i++)if(objW[i].busy===0){w=objW[i];break;}if(!w)return;
  let bi=0,bd=Infinity;for(let i=0;i<expQ.length;i++){const a=expQ[i],d=a.lvl*1e6+boxOf(a).distanceToPoint(cam.position);if(d<bd){bd=d;bi=i;}}
  const n=expQ.splice(bi,1)[0],j=n.expJob;n.expJob=null;postJob(w,n,j[2]).then(j[0],j[1]);}}
async function loadObject(n){const t0=performance.now();await objInit();
  let b;
  try{const r=await fetch(n.objectURL,fopt(n));if(!r.ok)throw new Error('tile object '+n.id+' '+r.status);
    b=await r.arrayBuffer();}finally{netDone(n);}
  S.requests++;S.obj.objectBytes+=b.byteLength;
  const h=new Uint8Array(b,0,Math.min(8,b.byteLength));
  if(!O3I_MAGIC.every(function(v,i){return h[i]===v;})){
    await verifyDigest(b,n.ob.sha256,'stored object '+n.id);
    b=await unbrotli(b);
  }
  if(b.byteLength!==n.ob.raw)throw Error('tile object size mismatch '+n.id);
  S.obj.decodedBytes+=b.byteLength;
  const m=await(FX[9]?expEnqueue(n,b):postJob(objW.reduce(function(a,x){return x.busy<a.busy?x:a;}),n,b));
  S.obj.tiles++;S.obj.ms.push(Math.round(performance.now()-t0));S.obj.worker.push(m.stats);
  if(coreConfig){
    if(m.fallback)S.core.fallbacks.push({tile:n.id,...m.fallback});
    else{
      const t=performance.now();
      try{
        m.core=readBlob(m.blob,{maxGroups:coreConfig.maxGroups});m.t0=t0;
        const h=m.core.header,asked=n.job.layout,retry=m.stats.bake;
        const downgraded=asked===2&&h.layout===0&&retry?.code===208&&retry.asked===2&&retry.got===0;
        if(h.layout!==m.layout||(asked!==h.layout?!downgraded:!!retry))
          throw Error('tile object '+n.id+' unexpected layout');
        if(!h.nChunks||h.level!==n.lvl||h.chunkLimit!==CHUNK_LIMIT||!!(h.flags&4)!==!!n.fac||!!(h.flags&3)!==!!n.geo)
          throw new Error('tile object '+n.id+' blob disagrees with index or options');
        if(downgraded)bake.refused.push({tile:n.id,code:retry.code});
        if(h.layout===2)bake.tiles2++;else bake.tiles0++;
        return m;
      }catch(e){S.core.badBlob++;throw e;}finally{SW+=performance.now()-t;}
    }
  }
  if(!!m.fac!==!!n.fac||!!m.geo!==!!n.geo)throw new Error('tile object '+n.id+' does not hold the parts the index names');
  if(m.fac)m.fac.t0=t0;if(m.geo)m.geo.t0=t0;return m;}
// GPU-side estimate: bytes of every attribute array and index uploaded for loaded tiles (facade meshes and tile meshes)
S.gpu=function(){const seen=new Set(),out={facade:0,tiles:0,geo:0,meshes_facade:0,meshes_tiles:0,meshes_geo:0};
  root.traverse(function(x){if(!x.isMesh)return;const k=x.userData.fac?'facade':x.userData.geo?'geo':'tiles';out['meshes_'+k]++;const g=x.geometry;
    Object.keys(g.attributes).concat(g.index?['__index']:[]).forEach(function(a){const at=a==='__index'?g.index:g.attributes[a];
      const arr=at.isInterleavedBufferAttribute?at.data.array:at.array;if(seen.has(arr))return;seen.add(arr);out[k]+=arr.byteLength;});});
  out.total=out.facade+out.tiles+out.geo;out.info={geometries:renderer.info.memory.geometries,textures:renderer.info.memory.textures,
    programs:renderer.info.programs?renderer.info.programs.length:null,calls:renderer.info.render.calls,triangles:renderer.info.render.triangles};
  return out;};
// Test diagnostics only. Group ordinals are local to the hit mesh.
S.pick=function(hit){
  if(!hit)return null;
  const x=hit.object,u=x.userData,k=hit.face?.materialIndex;
  let o=x;while(o&&o.userData.tile===undefined)o=o.parent;
  if(!o)return null;
  const d=u.draws?u.draws[k]:u.draw,mat=Array.isArray(x.material)?x.material[k]:x.material;
  let feature=null;
  const j=3*hit.faceIndex;
  if(d?.features&&Number.isInteger(hit.faceIndex)&&j>=d.idxStart&&j<d.idxStart+d.idxCount){
    // faceIndex is relative to the chunk, including for drawRange meshes.
    let lo=0,hi=d.runs.length/3;
    while(lo+1<hi){
      const mid=(lo+hi)>>>1;
      if(d.runs[3*mid]<=j)lo=mid;else hi=mid;
    }
    const triple=d.features[d.runs[3*lo+2]];
    if(triple[2])feature=triple;
  }
  return {tile:o.userData.tile,class:d?.class??null,src:d?.src??null,material:mat.name,feature};
};
function rayHit(x,y){
  const ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2(x,y),cam);
  return ray.intersectObjects(root.children.filter(o=>o.visible),true)[0];
}
S.pickAt=(x,y)=>S.pick(rayHit(x,y));
S.shot=function(type,q){renderer.render(Lk.scene,cam);return renderer.domElement.toDataURL(type||'image/png',q);};

// #7: requests in flight; one that no frame has wanted for CANCEL_F frames is aborted (fetch) or dropped (worker job)
const loadingL=[];
function abortErr(){const e=new Error('cancelled');e.name='AbortError';return e;}
function cancel(n){if(n.cancelled)return;n.cancelled=true;S.r0.cancels++;if(n.viaRing)S.r1.ringCancels++;if(n.ac)n.ac.abort();
  const j=n.job;if(j){n.job=null;const q=objWait[j.id];if(q){delete objWait[j.id];j.w.busy--;j.w.postMessage({type:'cancel',id:j.id});q[1](abortErr());}}
  const k=expQ.indexOf(n);if(k>=0){expQ.splice(k,1);const x=n.expJob;n.expJob=null;x[1](abortErr());}
  if(FX[9])pump();}
// R1 (ring on): a request is cancelled when no need stamp reached it for CANCEL_MS (at once on a teleport frame)
function cancelStep(now){if(!loadingL.length)return;const t0=performance.now();
  for(let i=loadingL.length-1;i>=0;i--){const n=loadingL[i];
    if(RING_T>0?(n.needF!==frameNo&&(teleF===frameNo||now-n.needMs>CANCEL_MS)):frameNo-n.wantF>CANCEL_F)cancel(n);}
  SIN+=performance.now()-t0;}

function memEst(n){return n.memE||(n.raw||0)+(n.geo&&n.geo.gpu||0)+(n.fac?(n.fac.gpu||2600000):0);}   // 2.6 MB: mean Fells facade tile (ESTIMATE until loaded once)
// r147 propagates force even through matrixWorldAutoUpdate=false. Skip
// the entire static subtree until its parent world changes (e.g. rebasing).
let frozenObjects=0;
function freezeTile(o){
  effectiveFix(10);
  o.traverse(function(x){x.matrixAutoUpdate=false;frozenObjects++;});
  const parentWorld=o.parent.matrixWorld.clone(),update=o.updateMatrixWorld;
  o.updateMatrixWorld=function(){
    if(!this.parent)return update.call(this,true);
    if(parentWorld.equals(this.parent.matrixWorld))return;
    parentWorld.copy(this.parent.matrixWorld);update.call(this,true);
  };
}
async function load(n){n.state='loading';inflight++;n.loads=(n.loads||0)+1;if(n.loads>1)S.r0.refetches++;
  n.pendE=memEst(n);memPend+=n.pendE;n.seen=false;
  if((FX[7]||RING_T>0)&&!ORACLE){n.ac=new AbortController();loadingL.push(n);}
  if(FX[9]){n.net=true;netInflight++;}
  try{const op=n.ob?loadObject(n):null,fp=!op&&n.fac?loadFacades(n):null,gp=!op&&n.geo?loadGeoms(n):null;
    const o=n.file||n.pack?(await Promise.all([fetchTile(n).then(parse),op,fp,gp]))[0].scene:new THREE.Group();
    const t1=performance.now();
    o.traverse(function(x){if(!x.isMesh)return;const old=x.material;x.material=material(old.name);old.dispose();
      if(x.material.aoMap&&x.geometry.attributes.uv)x.geometry.setAttribute('uv2',x.geometry.attributes.uv);
      x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();});
    SW+=performance.now()-t1;
    if(op){const m=await op;
      if(n.cancelled)throw abortErr();
      if(SMS>0)await new Promise(function(ok,no){buildQ.push({n:n,o:o,m:m,ci:0,fi:0,gi:0,fb:0,gb:0,fo:null,og:null,og2:null,ok:ok,no:no});});
      else{const t2=performance.now();
        if(m.core){const j={m,n,o,ci:0,fb:0,gb:0};while(j.ci<m.core.chunks.length)chunkBuild(j);blobDone(j);}
        if(m.fac)addFacades(o,n,m.fac);if(m.geo)addGeoms(o,n,m.geo);SW+=performance.now()-t2;}}
    if(fp)addFacades(o,n,await fp);
    if(gp)addGeoms(o,n,await gp);
    const t3=performance.now();
    o.userData.tile=n.id;o.visible=false;root.add(o);
    if(FX[10])root.updateWorldMatrix(true,false);
    o.updateMatrixWorld(true);
    if(FX[10])freezeTile(o);
    n.obj=o;n.used=performance.now();S.tilesLoaded++;
    mem+=n.raw+(n.facBytes||0)+(n.geoBytes||0);n.memE=n.raw+(n.facBytes||0)+(n.geoBytes||0);n.fa=1;n.ft=0;
    if(n.c3){mem3+=n.memE-n.c3E;n.c3E=n.memE;}
    if(FX[1]){n.state='warm';n.warmM=[];n.warmI=0;n.warmDone=false;n.warmT=null;o.traverse(function(x){if(x.isMesh)n.warmM.push(x);});
      if(FX[2]&&SMS>0)texNeed(n);
      if(WARM_AUTO)n.warmF=n.warmM.some(x=>x.userData.chunk)?frameNo:undefined;
      warmQ.push(n);}
    else n.state='ready';
    SW+=performance.now()-t3;}
  catch(e){if(n.cancelled||(e&&e.name==='AbortError'))n.state=null;else{n.state='failed';fail(e);}}
  finally{inflight--;memPend-=n.pendE;n.pendE=0;dirty=true;if(n.c3&&n.state!=='warm'&&n.state!=='ready')c3Drop(n);netDone(n);n.ac=null;n.job=null;n.cancelled=false;
    if(FX[7]||RING_T>0){const k=loadingL.indexOf(n);if(k>=0)loadingL.splice(k,1);}if(FX[9])pump();}}
function evict(n){if(!n.obj)return;if(n.fs)fadeClear(n);n.fa=1;n.ft=0;if(n.c3)c3Drop(n);
  root.remove(n.obj);n.obj.traverse(function(x){if(FX[10])frozenObjects--;if(x.isMesh)x.geometry.dispose();});
  if(CORE){
    // A partially warmed tile can be reissued before its stale queue entry drains.
    const i=warmQ.indexOf(n);if(i>=0)warmQ.splice(i,1);
    const k=waitT.indexOf(n);if(k>=0)waitT.splice(k,1);
    n.inWait=false;n.warmM=n.warmT=null;warmSel.length=warmTiles.length=0;
  }
  n.obj=null;n.state=null;mem-=n.raw+(n.facBytes||0)+(n.geoBytes||0);if(n.facBytes){S.fac.gpuBytes-=n.facBytes;n.facBytes=0;}
  if(n.geoBytes){S.geo.gpuBytes-=n.geoBytes;n.geoBytes=0;}S.r0.evictions++;if(n.viaRing&&!n.seen)S.r1.ringEvictedUnshown++;}

// ---- #1 warm queue: a loaded tile uploads its meshes (WARM_MB per frame, whole meshes, at least one) through a 1 px
// scissor draw before it may be shown; it becomes 'ready' only when every mesh has been drawn once
const warmQ=[];
function geoBytes(g){let b=g.index?g.index.array.byteLength:0;for(const k in g.attributes){const a=g.attributes[k];
  if(k==='uv2'&&a===g.attributes.uv)continue;b+=(a.isInterleavedBufferAttribute?a.data.array:a.array).byteLength;}return b;}
function hideMesh(x){if(x.isMesh)x.visible=false;}
function showMesh(x){if(x.isMesh)x.visible=true;}
// R1: warmRun(lim) is one unit of streamStep (lim = bytes the rest of the frame's budget allows: whole meshes that fit, at
// least one); a warmed tile becomes 'ready' through warmFinish: at once, or (B2) after its textures when it replaces
// something that is on screen (waitT, at most TEX_WAIT_MS)
const warmSel=[],warmTiles=[],waitT=[],TEXK=['map','normalMap','roughnessMap','aoMap'];
function texNeed(n){let a=null;for(let i=0;i<n.warmM.length;i++){const base=n.warmM[i].material;
    for(const m of Array.isArray(base)?base:[base])
    for(let k=0;k<4;k++){const t=m[TEXK[k]];if(t&&t.userData.o3===0&&(!a||a.indexOf(t)<0))(a||(a=[])).push(t);}}
  n.warmT=a;}
function texDone(n){const a=n.warmT;if(!a)return true;for(let i=0;i<a.length;i++)if(a[i].userData.o3===0)return false;return true;}
function visAnc(n){for(let p=n.parentN;p;p=p.parentN)if(p.obj&&p.obj.visible)return true;return false;}
function visDesc(n){const k=n.kidsN;for(let i=0;i<k.length;i++){const c=k[i];if((c.obj&&c.obj.visible)||visDesc(c))return true;}return false;}
function warmFinish(n){if(n.state!=='warm')return;
  if(texDone(n)||!(visAnc(n)||visDesc(n))){n.state='ready';n.warmT=null;dirty=true;return;}
  if(!n.inWait){n.inWait=true;n.warmAt=performance.now();waitT.push(n);S.r1.texWaits++;}}
function waitStep(){if(!waitT.length)return;const now=performance.now();let w=0;
  for(let i=0;i<waitT.length;i++){const n=waitT[i];if(n.state!=='warm'||!n.warmDone){n.inWait=false;continue;}        // evicted meanwhile
    if(texDone(n)||now-n.warmAt>TEX_WAIT_MS||!(visAnc(n)||visDesc(n))){n.state='ready';n.warmT=null;n.inWait=false;dirty=true;S.r1.texWaitMs+=now-n.warmAt;}else waitT[w++]=n;}
  waitT.length=w;}
function warmStep(){const t0=performance.now();warmRun(WARM_MB*1048576,true);SIN+=performance.now()-t0;}
// the most urgent tile first: the entry whose need stamp is fresh and whose priority key is smallest (ring off: a tile
// the selection wanted on the last frame, coarsest first) moves to the head of a queue of tiles (warmQ) or build jobs
// (buildQ); without a fresh stamp the queue order stays. Returns the best key (< 1e8: wanted now).
function urgent(q,job){if(!q.length)return 9e9;let bi=0,bk=Infinity;
  for(let i=0;i<q.length;i++){const n=job?q[i].n:q[i],k=RING_T>0?(n.needF>=frameNo-1?n.pri:9e9+i):(n.wantF>=frameNo-1?n.lvl:9e9+i);if(k<bk){bk=k;bi=i;}}
  if(bi>0){const x=q[bi];q[bi]=q[0];q[0]=x;}return bk;}
// Only flat static tiles. Narrow the synchronous traversal without
// reparenting or changing scene lights, environment, fog or material state.
const cheap=WARMUP&&new THREE.ShaderMaterial({
  vertexShader:'varying vec3 v; void main(){v=normal+vec3(uv,0.);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:'varying vec3 v; void main(){gl_FragColor=vec4(v,1.);}'});
function warmRender(sel){
  if(!WARMUP)return scissorRender(Lk.scene);
  const scene=Lk.scene,old=scene.overrideMaterial,saved=[];
  try{
    scene.overrideMaterial=cheap;
    for(const x of sel){
      const g=x.geometry,r=g.drawRange;
      saved.push([x,x.material,r.start,r.count]);
      x.material=cheap;g.setDrawRange(r.start,3);
    }
    scissorRender(scene);
  }finally{
    scene.overrideMaterial=old;
    for(const [x,m,start,count] of saved){x.material=m;x.geometry.setDrawRange(start,count);}
  }
}
function warmOnly(sel){
  const lists=new Map(),children=root.children,sky=Lk.sky.visible,sd=renderer.shadowMap.needsUpdate;
  try{
    // A rebase must reach even the siblings we are about to omit.
    if(FX[10])root.updateWorldMatrix(true,false);
    root.children=[];Lk.sky.visible=false;renderer.shadowMap.needsUpdate=false;
    for(const x of sel){
      const o=x.parent;
      if(!lists.has(o)){
        if(FX[10])o.updateMatrixWorld(true);
        lists.set(o,o.children);o.children=[];o.visible=true;root.children.push(o);
      }
      o.children.push(x);x.frustumCulled=false;
    }
    warmRender(sel);
    effectiveFix(13);
  }finally{
    for(const [o,list] of lists){o.children=list;o.visible=false;}
    for(const x of sel)x.frustumCulled=true;
    root.children=children;Lk.sky.visible=sky;renderer.shadowMap.needsUpdate=sd;
  }
}
function warmGroups(){return warmSel.reduce((sum,x)=>sum+(x.userData.ng||1),0);}
// force: take one mesh even when it is larger than lim (so the queue always moves)
function warmRun(lim,force,left){const sel=warmSel,tiles=warmTiles;let bytes=0,groups=0,hasChunk=false;sel.length=0;tiles.length=0;
  // Keep stable traces at full capacity. Guard noisy uploads against recent slow samples.
  const slow=WARM_AUTO?Math.min(...uploadSamples):Infinity;
  const noisy=WARM_AUTO&&Math.max(...uploadSamples)>1.15*slow;
  const allowance=noisy?0.85*left:left;
  while(warmQ.length&&(bytes<lim||(force&&!sel.length))){urgent(warmQ,false);const n=warmQ[0];if(n.state!=='warm'){warmQ.shift();continue;}
    tiles.push(n);let fit=true;
    while(n.warmI<n.warmM.length){const x=n.warmM[n.warmI];if(x.userData.wb==null)x.userData.wb=geoBytes(x.geometry);
      if(WARM_AUTO&&!hasChunk&&!x.userData.chunk)lim=Math.min(WARM_UNIT,Math.max(0,left)*S.r1.warmRate);
      if(bytes+x.userData.wb>lim&&(sel.length||!force)){fit=false;break;}
      if(CORE){
        // Only the forced first draw may exceed the remaining allowance.
        if(x.userData.chunk)hasChunk=true;
        if(WARM_AUTO&&hasChunk&&(sel.length||!force)){
          const total=bytes+x.userData.wb;
          const rate=S.core.uploadRate;
          const budget=noisy&&total>CHUNK_LIMIT?allowance*Math.min(1,slow/rate):allowance;
          if(WARM_FIXED_MS+(groups+(x.userData.ng||1))*S.core.drawMs+total/rate>budget){fit=false;break;}
        }
        const big=WARM_ISO&&x.userData.chunk&&x.userData.wb>CHUNK_LIMIT;
        if(oversizeFrame===frameNo||(big&&sel.length)||((x.userData.chunk||(WARM_AUTO&&hasChunk))&&sel.length>=WARM_N)){fit=false;break;}
        if(big)oversizeFrame=frameNo;
      }
      if(WARM_AUTO&&x.userData.chunk)S.core.warmAgeMax=Math.max(S.core.warmAgeMax,frameNo-n.warmF);
      n.warmI++;sel.push(x);groups+=x.userData.ng||1;bytes+=x.userData.wb;}
    if(fit&&n.warmI>=n.warmM.length){warmQ.shift();n.warmDone=true;}else break;}
  if(sel.length){
    if(FX[13]&&tiles.every(n=>!n.file&&!n.pack)&&sel.every(x=>x.parent.parent===root&&x.visible&&x.frustumCulled&&!x.children.length&&!x.parent.visible))
      warmOnly(sel);
    else{
      const sky=Lk.sky.visible,sh=curShowList();for(let i=0;i<sh.length;i++)if(sh[i].obj)sh[i].obj.visible=false;Lk.sky.visible=false;
      for(let i=0;i<fadeL.length;i++){const f=fadeL[i];f.wv=!!(f.obj&&f.obj.visible);if(f.wv)f.obj.visible=false;}      // tiles still dithering out
      for(const n of tiles){n.obj.visible=true;n.obj.traverse(hideMesh);}
      for(const x of sel){x.visible=true;x.frustumCulled=false;}
      const sd=renderer.shadowMap.needsUpdate;renderer.shadowMap.needsUpdate=false;
      try{warmRender(sel);}finally{
        renderer.shadowMap.needsUpdate=sd;
        for(const n of tiles){n.obj.traverse(showMesh);n.obj.visible=false;}
        for(const x of sel)x.frustumCulled=true;
        Lk.sky.visible=sky;for(let i=0;i<sh.length;i++)if(sh[i].obj)sh[i].obj.visible=true;
        for(let i=0;i<fadeL.length;i++){const f=fadeL[i];if(f.wv&&f.obj)f.obj.visible=true;}
      }
    }
    S.r0.warmMeshes+=sel.length;S.r0.warmBytes+=bytes;}
  for(let i=0;i<tiles.length;i++)if(tiles[i].warmDone)warmFinish(tiles[i]);
  return bytes;}
// Only experimental switches, in order of first use. A request may
// fall back to another worker path or never reach a warm render.
function effectiveFix(k){
  if(PROF&&!S.prof.fixesEffective.includes(k))S.prof.fixesEffective.push(k);
}
// M1 (R2-3_RUN_PLAN section 3). Only the profiled reader decorates the existing hooks.
// Rows: stage, frame, tile, level, ms, meshes, chunks, nBuf, bytes, bufMs, nVao,
// nAttrPtr, nDraw, drawMs, nTex, texMs, mipMs, nDel. Frame ms sums ALL wrapped calls.
// nTex counts image, subimage and storage calls, including multiple calls per texture.
function installProfile(gl){
  const p=S.r2=S.prof={units:[],frames:[],multi:[],methods:{},dropped:0};
  // Keep the M1 row ABI. These extra counters align with units by ordinal.
  if(S.fix.some(k=>k>=10)){p.fixes=S.fix.slice();p.fixesEffective=[];}
  if(FX[10])p.matrixAutoUpdateOff=[];
  if(coreConfig)p.groups=[];
  if(CORE){p.createBuffer=[];p.bufferData=[];}
  let creates=0,uploads=0;
  function blank(){return [null,0,null,null,0,0,0,0,0,0,0,0,0,0,0,0,0,0];}
  let outside=blank(),row=outside,active=false,job=null;
  function wrap(name,count,time,data){
    const original=gl[name];if(typeof original!=='function')return; // WebGL1
    const total=p.methods[name]={calls:0,bytes:0,ms:0};
    gl[name]=function(){
      const t=performance.now();
      try{return original.apply(this,arguments);}
      finally{
        const ms=performance.now()-t;total.calls++;total.ms+=ms;
        if(row===outside){active=true;row[4]+=ms;}
        if(CORE&&row!==outside){
          if(name==='createBuffer')creates++;
          if(name==='bufferData')uploads++;
        }
        if(data){
          const a=arguments[data];let bytes=a&&a.byteLength||0;
          if(bytes&&arguments.length>3){
            const stride=a.BYTES_PER_ELEMENT||1; // DataView offsets are bytes
            bytes=arguments[4]?arguments[4]*stride:bytes-(arguments[3]||0)*stride;
          }
          row[7]++;row[8]+=bytes;total.bytes+=bytes;
        }else if(count)row[count]++;
        if(time)row[time]+=ms;
      }
    };
  }
  wrap('bufferData',0,9,1);wrap('bufferSubData',0,9,2);
  wrap('texImage2D',14,15);wrap('texSubImage2D',14,15);wrap('texStorage2D',14,15);wrap('generateMipmap',0,16);
  wrap('createBuffer');wrap('deleteBuffer',17);wrap('createVertexArray',10);wrap('deleteVertexArray',17);
  wrap('vertexAttribPointer',11);wrap('drawElements',12,13);

  const build=buildOne,measure=unit,stream=streamStep,tick=frame;
  buildOne=function(){job=buildQ[0];build();};
  unit=function(st,t){
    const ms=measure(st,t);let n=null,multi=false,groups=0;
    row[0]=st===U.build?'build':st===U.warm?'warm':'tex';row[1]=frameNo;row[4]=ms;
    if(st===U.build){
      n=job.n;
      if(job.m.core){groups=job.groups;row[5]=job.built;row[6]=1;}
      else row[5]=buildQ[0]===job?1:0; // final JS bookkeeping unit builds nothing
      job=null;
    }else if(st===U.warm){
      // warmTiles may include an empty tile or the next tile that didn't fit.
      n=warmTiles.find(tile=>tile.warmM.includes(warmSel[0]));
      if(CORE)for(const x of warmSel)if(x.userData.chunk&&x.userData.wb)row[6]++;
      if(p.groups)groups=warmGroups();
      row[5]=warmSel.length;multi=!n.warmM.includes(warmSel[warmSel.length-1]);
    }
    if(n){row[2]=n.id;row[3]=n.lvl;}
    if(p.units.length<20000){
      if(CORE){p.createBuffer.push(creates);p.bufferData.push(uploads);}
      if(p.groups)p.groups.push(groups);
      if(multi)p.multi.push(p.units.length);p.units.push(row);}else p.dropped++;
    creates=uploads=0;row=blank();return ms;
  };
  streamStep=function(){row=blank();try{stream();}finally{row=outside;}};
  if(CORE&&!SMS){
    const warm=warmStep;
    warmStep=function(){
      row=blank();const t=performance.now();
      try{warm();if(warmSel.length)unit(U.warm,t);}finally{row=outside;}
    };
  }
  frame=function(now){
    const before=frameNo;tick(now);
    if(FX[10]&&before!==frameNo&&p.matrixAutoUpdateOff.length<20000){
      p.matrixAutoUpdateOff.push([frameNo,frozenObjects]);
    }
    if(active){
      outside[0]='frame';outside[1]=frameNo;
      if(p.frames.length<20000)p.frames.push(outside);else p.dropped++;
      active=false;row=outside=blank();
    }
  };
}

// ---- R1 streaming budget (B1): ONE budget of SMS ms per frame for texture uploads (unit: one texture), mesh building
// (unit: one mesh) and warm uploads (unit: one scissor draw sized by the measured upload rate). At least one unit per
// frame; the stage that goes first rotates, so none starves. Per-unit cost is recorded per stage (S.r1.units).
// While a tile that the view wants NOW (class 0: something coarser, or nothing, is on screen in its place) waits in the
// build or warm queue the budget is SMS_NOW: a late tile is visible, 4 ms of work in a 16.7 ms frame is not.
// Textures: the most urgent tile that waits for its textures (waitT) gets one of them moved to the head of texQ, and a
// wanted-now tile waiting there raises the budget like one in the build or warm queue. Returns that tile's key.
function texUrgent(){let b=null,bk=9e9;
  for(let i=0;i<waitT.length;i++){const n=waitT[i],k=RING_T>0?(n.needF>=frameNo-1?n.pri:9e9):(n.wantF>=frameNo-1?n.lvl:9e9);if(k<bk){bk=k;b=n;}}
  if(b&&b.warmT&&texQ.length>1&&b.warmT.indexOf(texQ[0][0])<0)for(let i=1;i<texQ.length;i++)if(b.warmT.indexOf(texQ[i][0])>=0){const x=texQ[i];texQ[i]=texQ[0];texQ[0]=x;break;}
  return bk;}
function unit(st,t){const d=performance.now()-t;st.n++;st.ms+=d;if(d>st.max)st.max=d;if(d>SMS)st.over++;return d;}
// Continuations isolate draw cost from buffer uploads. Keep the adaptive byte rate
// conservative (includes draw work above the floor), and don't train on empty or sub-tick units.
function learnWarmDraw(ms,count){
  if(count&&ms>0.02){
    const sample=Math.min(0.25,Math.max(0.002,(ms-WARM_FIXED_MS)/count));
    S.core.drawMs=0.7*S.core.drawMs+0.3*sample;
  }
}
function streamStep(){const t0=performance.now();let did=0;
  const B=Math.min(urgent(buildQ,true),urgent(warmQ,false),texUrgent())<1e8?SMS_NOW:SMS;if(B>SMS)S.r1.boostFrames++;
  for(let j=0;j<3;j++){const st=(frameNo+j)%3;
    if(st===0){while(texQ.length&&(!did||performance.now()-t0<B)){const t=performance.now();texOne();unit(U.tex,t);did++;texUrgent();}}
    else if(st===1){while(buildQ.length&&(!did||performance.now()-t0<B)){const t=performance.now();buildOne();unit(U.build,t);did++;}}
    else if(warmQ.length){
      // Extend only warm service, never the following build or texture loops.
      const ceiling=Math.min(2,SMS_NOW);
      const aged=WARM_AUTO&&warmQ.some(n=>frameNo-n.warmF>=4);
      if(aged&&ceiling>B)S.core.agedFrames++;
      const left=(aged?Math.max(B,ceiling):B)-(performance.now()-t0);
      if(left>0||!did){const t=performance.now(),b=warmRun(WARM_AUTO?(aged?2*WARM_UNIT:WARM_UNIT):Math.min(WARM_UNIT,Math.max(0,left)*S.r1.warmRate),!did,left);
        if(b>0||(CORE&&warmSel.length)){const d=unit(U.warm,t);did++;
          const adaptive=WARM_AUTO&&warmSel.some(x=>x.userData.chunk);
          if(adaptive&&!b)learnWarmDraw(d,warmGroups());
          if(b>S.r1.warmUnitMax)S.r1.warmUnitMax=b;
          if(b>0&&d>0.02){
            // Fallback sees the historical raw rate, even after a chunk unit.
            S.r1.warmRate=0.7*S.r1.warmRate+0.3*Math.min(8388608,Math.max(32768,b/d));
            if(adaptive){
              const uploadMs=Math.max(0.02,d-WARM_FIXED_MS-0.002*warmGroups());
              const sample=Math.min(8388608,Math.max(32768,b/uploadMs));
              S.core.uploadRate=0.7*S.core.uploadRate+0.3*sample;
              uploadSamples.push(sample);if(uploadSamples.length>8)uploadSamples.shift();
            }
          }
        }
      }
    }
  }
  waitStep();SIN+=performance.now()-t0;}

// ---- LOD selection (replacement refinement: a parent stays until every in-view child is ready)
let inflight=0,mem=0,memPend=0,dirty=true,shadowDirty=true,lastShown='',frameNo=0,pendingNow=true,curShow=[],curWant=[],statusN=-1;
const frustum=new THREE.Frustum(),pm=new THREE.Matrix4(),box=new THREE.Box3();
function boxOf(n){if(!n.box)n.box=new THREE.Box3(new THREE.Vector3(n.bbox[0],n.bbox[1],n.bbox[2]),new THREE.Vector3(n.bbox[3],n.bbox[4],n.bbox[5]));return n.box;}
// bbox describes this tile only. Expand the shared traversal box after linking, before any selection.
function subtreeBox(n){for(const c of n.kidsN)n.box.union(subtreeBox(c));return n.box;}
function sse(n){const d=Math.max(1,boxOf(n).distanceToPoint(cam.position));return n.err*renderer.domElement.clientHeight/(2*d*Math.tan(cam.fov*Math.PI/360));}
function select(){
  pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);frustum.setFromProjectionMatrix(pm);
  const show=[],want=[];
  function visit(n){if(!frustum.intersectsBox(boxOf(n)))return;n.visitF=frameNo;
    const kids=n.children.map(function(i){return byId[i];}).filter(function(c){return frustum.intersectsBox(boxOf(c));});
    if(kids.length&&sse(n)>SSE_PX){kids.forEach(function(c){if(c.state!=='ready'){c.wantF=frameNo;want.push(c);}});
      if(kids.every(function(c){return c.state==='ready';})){kids.forEach(visit);return;}}
    if(n.state==='ready')show.push(n);else{n.wantF=frameNo;want.push(n);}}
  index.roots.forEach(function(i){visit(byId[i]);});
  const key=show.map(function(n){return n.id;}).join(',');
  if(key!==lastShown){if(FADE_MS>0)applyShow(show,curShow);
    else{index.nodes.forEach(function(n){if(n.obj)n.obj.visible=false;});show.forEach(function(n){n.obj.visible=true;});}
    lastShown=key;shadowDirty=true;S.swaps++;}
  curShow=show;curWant=want;
  const now=performance.now();show.forEach(function(n){n.used=now;});S.tilesShown=show.length;
  if(!RING_T){               // ring on: ringStep is the only issuer (R2)
    want.sort(function(a,b){return a.lvl-b.lvl||boxOf(a).distanceToPoint(cam.position)-boxOf(b).distanceToPoint(cam.position);});
    let issued=0;
    for(const n of want){if(FX[9]?(netInflight>=NET_MAX||inflight>=EXP_MAX):inflight>=MAX_INFLIGHT)break;if(!n.state){n.prio=issued++<2?'high':'low';load(n);}}}
  const pending=want.some(function(n){return n.state!=='failed';});pendingNow=pending;
  if(!pending&&(RING_T>0||inflight===0)&&show.length){if(S.viewCompleteMs===null)S.viewCompleteMs=Math.round(now-S.t0);
    if($('status').textContent&&!S.errors.length)status('');}
  else if(pending)status('Loading '+(inflight+want.length)+' tiles');
  if(!RING_T)evictStep();}

// ---- #5 allocation-free selection: same rule as select(), reused arrays, child links resolved once, no closures, the
// visibility change found from the previous shown list (no scan of all nodes), status text written only when it changes
let showA=[],showB=[];const WANT=[];
function cmpWant(a,b){return a.lvl-b.lvl||a.dist-b.dist;}
function pushWant(c){c.wantF=frameNo;c.dist=boxOf(c).distanceToPoint(cam.position);WANT.push(c);}
function visit5(n,show){if(!frustum.intersectsBox(n.box))return;n.visitF=frameNo;
  const k=n.kidsN;
  if(k.length&&sse(n)>SSE_PX){let nk=0,ready=true;
    for(let i=0;i<k.length;i++){const c=k[i];if(!frustum.intersectsBox(c.box))continue;nk++;if(c.state!=='ready'){ready=false;pushWant(c);}}
    if(nk){if(ready){for(let i=0;i<k.length;i++)visit5(k[i],show);return;}}}
  if(n.state==='ready'){n.showF=frameNo;show.push(n);}else pushWant(n);}
function select5(){
  pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);frustum.setFromProjectionMatrix(pm);
  const show=showA;show.length=0;WANT.length=0;
  for(let i=0;i<rootsN.length;i++)visit5(rootsN[i],show);
  let changed=show.length!==showB.length;
  for(let i=0;i<show.length&&!changed;i++)if(!show[i].obj.visible)changed=true;
  if(changed){if(FADE_MS>0)applyShow(show,showB);
    else{for(let i=0;i<showB.length;i++){const n=showB[i];if(n.showF!==frameNo&&n.obj)n.obj.visible=false;}
      for(let i=0;i<show.length;i++)show[i].obj.visible=true;}
    shadowDirty=true;S.swaps++;}
  showA=showB;showB=show;
  const now=performance.now();for(let i=0;i<show.length;i++)show[i].used=now;S.tilesShown=show.length;
  let issued=0,pending=false;
  if(!RING_T)WANT.sort(cmpWant);
  for(let i=0;i<WANT.length;i++){const n=WANT[i];if(n.state!=='failed')pending=true;
    if(RING_T>0)continue;               // ring on: ringStep is the only issuer (R2)
    if(FX[9]?(netInflight>=NET_MAX||inflight>=EXP_MAX):inflight>=MAX_INFLIGHT)continue;if(!n.state){n.prio=issued++<2?'high':'low';load(n);}}
  pendingNow=pending;
  let sn=-1;
  if(!pending&&(RING_T>0||inflight===0)&&show.length){if(S.viewCompleteMs===null)S.viewCompleteMs=Math.round(now-S.t0);if(!S.errors.length)sn=0;}
  else if(pending)sn=inflight+WANT.length;
  if(sn>=0&&sn!==statusN){statusN=sn;if(sn===0){if($('status').textContent)status('');}else status('Loading '+sn+' tiles');}
  if(!RING_T)evictStep();}
function curShowList(){return FX[5]?showB:curShow;}
function wantList(){return FX[5]?WANT:curWant;}
function hideAll(){for(const n of index.nodes){if(n.obj){n.obj.visible=false;if(n.fs)fadeClear(n);}n.fa=1;n.inFade=false;}fadeL.length=0;}
function resetShown(){hideAll();lastShown='';showA.length=0;showB.length=0;curShow=[];}

// ---- eviction over the budget. Before R0: invisible tiles, least recently shown first (a prefetched tile that was never
// shown, or a child waiting for its siblings, goes early). #6: tiles wanted or visited this frame are protected; the rest
// go farthest first from where the camera will be in 1.5 s.
const camVel=new THREE.Vector3(),camPrev=new THREE.Vector3(),camPrevQ=new THREE.Quaternion(),tmpV=new THREE.Vector3(),predP=new THREE.Vector3();
let prevFrameT=null;
function evictStep(){if(mem<=BUDGET)return;const t0=performance.now();
  if(FX[6]){predP.copy(cam.position).addScaledVector(camVel,1.5);const c=[];
    for(const n of index.nodes)if(n.obj&&!n.obj.visible&&n.wantF!==frameNo&&n.visitF!==frameNo&&n.state!=='held'){n.evd=boxOf(n).distanceToPoint(predP);c.push(n);}
    c.sort(function(a,b){return b.evd-a.evd;});for(const n of c){if(mem<=BUDGET*0.8)break;evict(n);}}
  else{const old=index.nodes.filter(function(n){return n.obj&&!n.obj.visible;}).sort(function(a,b){return a.used-b.used;});
    for(const n of old){if(mem<=BUDGET*0.8)break;evict(n);}}
  SIN+=performance.now()-t0;}

// ---- R1 motion (one writer of the camera's velocity, angular velocity and teleport frame; runs before the selection)
const camW=new THREE.Vector3(),qD=new THREE.Quaternion();
let camMoved=false,lastMoveT=-1e9,teleF=-1,teleNext=false;
function teleport(){camVel.set(0,0,0);camW.set(0,0,0);teleF=frameNo;teleNext=false;S.r1.teleports++;}
function motionStep(now){camMoved=!cam.position.equals(camPrev)||!cam.quaternion.equals(camPrevQ);
  if(prevFrameT!==null){const dt=Math.max(1e-3,(now-prevFrameT)/1000);tmpV.subVectors(cam.position,camPrev);const sp=tmpV.length()/dt;
    if(teleNext||sp>TELE_V)teleport();
    else{tmpV.divideScalar(dt);camVel.lerp(tmpV,0.2);
      qD.copy(camPrevQ).invert().premultiply(cam.quaternion);              // rotation since the last frame, world axes
      const sn=Math.sqrt(qD.x*qD.x+qD.y*qD.y+qD.z*qD.z);let ang=2*Math.atan2(sn,Math.abs(qD.w));
      if(sn>1e-9){const f=(qD.w<0?-ang:ang)/(sn*dt);tmpV.set(qD.x*f,qD.y*f,qD.z*f);}else{tmpV.set(0,0,0);ang=0;}
      camW.lerp(tmpV,0.2);if(sp>0.05||ang>1e-4)lastMoveT=now;}}
  else teleNext=false;
  camPrev.copy(cam.position);camPrevQ.copy(cam.quaternion);prevFrameT=now;}

// ---- R1 prefetch ring (DESIGN 4.1). Need is recomputed every frame (R1): the selection's wanted list (class 0) and the
// ideal selection at RING_K + 1 predicted poses up to RING_T s ahead (class 1: leaves inside the predicted, padded
// frustum; class 2: their ancestors, the fallback when a child is missing; class 3, only while the camera moved in the
// last ACTIVE_MS: the same selection without the frustum test). ringStep is the only issuer of tile requests (R2): a binary heap on a fixed array, smallest key first.
const RQ=[],rP=new THREE.Vector3(),rQ=new THREE.Quaternion(),rQd=new THREE.Quaternion(),rAx=new THREE.Vector3(),rM=new THREE.Matrix4(),
  rMi=new THREE.Matrix4(),rPr=new THREE.Matrix4(),rFr=new THREE.Frustum(),ONE=new THREE.Vector3(1,1,1);
let RQN=0,SSEK=1,ringOmni=false,ringNow=0,mem3=0;
// class 3 memory: tiles requested only by the all-around class and not needed by a nearer class or shown since (capped)
function c3Drop(n){mem3-=n.c3E;n.c3=false;n.c3E=0;}
function stamp(n,pri){if(n.c3&&pri<3e8)c3Drop(n);if(n.needF!==frameNo){n.needF=frameNo;n.pri=pri;n.needMs=ringNow;if(!n.state)RQ[RQN++]=n;}else if(pri<n.pri)n.pri=pri;}
function rv(n,k,inF){const kids=n.kidsN;let leaf=true,anyF=false;
  if(kids.length&&n.err*SSEK/Math.max(1,n.box.distanceToPoint(rP)-RING_SLACK)>SSE_PX){leaf=false;
    for(let i=0;i<kids.length;i++){const c=kids[i],cf=inF&&rFr.intersectsBox(c.box);if(cf)anyF=true;if(cf||ringOmni)rv(c,k,cf);}}
  stamp(n,(inF?(leaf||!anyF?1e8:2e8):3e8)+k*1e7+n.lvl*1e6+Math.min(999999,n.box.distanceToPoint(rP)));}
function heapDown(i){const a=RQ,n=RQN,x=a[i];for(;;){let c=2*i+1;if(c>=n)break;if(c+1<n&&a[c+1].pri<a[c].pri)c++;if(a[c].pri>=x.pri)break;a[i]=a[c];i=c;}a[i]=x;}
function ringStep(now){const t0=performance.now();RQN=0;ringNow=now;
  SSEK=renderer.domElement.clientHeight/(2*Math.tan(cam.fov*Math.PI/360));
  const w=wantList(),sh=curShowList();
  for(let i=0;i<sh.length;i++){sh[i].seen=true;if(sh[i].c3)c3Drop(sh[i]);}
  for(let i=0;i<w.length;i++){const n=w[i];stamp(n,n.lvl*1e6+Math.min(999999,n.box.distanceToPoint(cam.position)));}
  const wa=camW.length(),nk=camVel.lengthSq()<0.0025&&wa<1e-3?1:RING_K+1,top=cam.near*Math.tan(cam.fov*Math.PI/360)*RING_PAD,right=top*cam.aspect;
  ringOmni=now-lastMoveT<ACTIVE_MS;
  rPr.makePerspective(-right,right,top,-top,cam.near,cam.far);
  for(let k=0;k<nk;k++){const tau=RING_T*k/RING_K,ang=Math.min(wa*tau,Math.PI/2);
    rP.copy(cam.position).addScaledVector(camVel,tau);rQ.copy(cam.quaternion);
    if(ang>1e-4){rAx.copy(camW).divideScalar(wa);rQd.setFromAxisAngle(rAx,ang);rQ.premultiply(rQd);}
    rM.compose(rP,rQ,ONE);rMi.copy(rM).invert();rM.multiplyMatrices(rPr,rMi);rFr.setFromProjectionMatrix(rM);
    for(let i=0;i<rootsN.length;i++){const r=rootsN[i],f=rFr.intersectsBox(r.box);if(f||ringOmni)rv(r,k,f);}}
  for(let i=(RQN>>1)-1;i>=0;i--)heapDown(i);
  let issued=0;
  while(RQN>0){const n=RQ[0],ring=n.pri>=1e8,res=ring?RING_RESERVE:0;
    if(FX[9]?(netInflight>=NET_MAX-res||inflight>=EXP_MAX-res):inflight>=MAX_INFLIGHT-res)break;
    RQ[0]=RQ[--RQN];RQ[RQN]=null;if(RQN>0)heapDown(0);
    if(ring&&mem+memPend+memEst(n)>BUDGET*0.8)continue;                    // R3: prefetch never pushes memory into eviction
    if(n.pri>=3e8){if(mem3+memEst(n)>Math.min(BUDGET*0.8,RING3_MB*1048576))continue;         // all-around prefetch: hard cap
      n.c3=true;n.c3E=memEst(n);mem3+=n.c3E;S.r1.c3Issued++;S.r1.c3Bytes+=n.ob?n.ob.bytes||0:0;}
    n.viaRing=ring;n.prio=!ring&&issued++<2?'high':'low';
    if(ring){S.r1.ringIssued++;S.r1.ringBytes+=n.ob?n.ob.bytes||0:0;}else{S.r1.wantIssued++;S.r1.wantBytes+=n.ob?n.ob.bytes||0:0;}
    load(n);}
  SIN+=performance.now()-t0;}
// eviction with the ring on (replaces the LRU order and #6): tiles nobody needs go first, farthest from where the camera
// will be in RING_T s, then class 3 tiles; never a visible, wanted, class 1 or class 2 tile. One tile per frame unless
// 25 % over. The budget stays soft, as before: what the view needs is never evicted.
function evictRing(){if(mem<=BUDGET)return;const t0=performance.now();predP.copy(cam.position).addScaledVector(camVel,RING_T);
  let left=mem>BUDGET*1.25?64:1;
  while(left-->0&&mem>BUDGET*0.8){let b=null,bs=-1;
    for(let i=0;i<index.nodes.length;i++){const n=index.nodes[i];if(!n.obj||n.obj.visible||n.state==='held')continue;
      let s=n.box.distanceToPoint(predP);if(n.needF===frameNo){if(n.pri<3e8)continue;}else s+=1e9;
      if(s>bs){bs=s;b=n;}}
    if(!b)break;evict(b);}
  SIN+=performance.now()-t0;}

// ---- R1 cross-fade (DESIGN 4.2). Fade on: applyShow and fadeStep are the only writers of a tile's visibility and alpha
// (F1). A fragment is kept if noise(gl_FragCoord) < alpha (interleaved gradient noise); every tile material carries the
// test from its first compile with threshold 2 (keeps everything), so a fade compiles no program (F4). A fading tile's
// meshes use pooled clones (one uniform per slot) and a dithered depth material, so its shadow fades too.
const FADE_U0={value:2},fadeL=[],fadeSlots=[],fadeFree=[];let fadeN=0;
const FADE_GLSL='void main() {\n\tif(fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(0.06711056,0.00583715))))>=o3eFade)discard;';
function fadeKey(){return 'o3e-fade@1';}
function fadeHook(u){return function(sh){const a=sh.fragmentShader,b=a.replace('void main() {',FADE_GLSL);
  if(a===b){S.r1.fadeShaderMiss++;return;}sh.uniforms.o3eFade=u;sh.fragmentShader='uniform float o3eFade;\n'+b;};}
function fadePatch(m,u){m.onBeforeCompile=fadeHook(u);m.customProgramCacheKey=fadeKey;return m;}
function makeFadeDepth(u){return fadePatch(new THREE.MeshDepthMaterial({depthPacking:THREE.RGBADepthPacking}),u);}
function slotGet(){if(fadeFree.length)return fadeFree.pop();if(fadeN>=FADE_SLOTS)return null;fadeN++;
  const u={value:1},s={u:u,mats:{},depth:makeFadeDepth(u)};fadeSlots.push(s);return s;}
function fadeSet(n,slot){n.fs=slot;S.r1.fades++;
  function clone(b){let c=slot.mats[b.name];
    if(!c){c=slot.mats[b.name]=fadePatch(b.clone(),slot.u);c.name=b.name;S.r1.fadeClones++;}
    return c;}
  n.obj.traverse(function(x){if(!x.isMesh)return;const b=x.material,array=Array.isArray(b);
    x.userData.bm=b;x.material=array?b.map(clone):clone(b);
    if(!((array?b[0]:b).alphaTest>0))x.customDepthMaterial=slot.depth;});}
function fadeClear(n){const slot=n.fs;if(!slot)return;n.fs=null;fadeFree.push(slot);
  if(n.obj)n.obj.traverse(function(x){if(!x.isMesh||!x.userData.bm)return;x.material=x.userData.bm;x.userData.bm=null;x.customDepthMaterial=undefined;});}
function fadeAdd(n){if(!n.inFade){n.inFade=true;fadeL.push(n);}}
function hideNow(n){n.obj.visible=false;fadeClear(n);n.fa=1;}
function full(n){return !!(n.obj&&n.obj.visible&&!(n.fa<1));}
// F2a: n may dither in only over a cover at alpha 1: an ancestor, or its in-view children (recursively)
function covDown(n){const k=n.kidsN;let any=false;
  for(let i=0;i<k.length;i++){const c=k[i];if(!frustum.intersectsBox(c.box))continue;any=true;if(!full(c)&&!covDown(c))return false;}
  return any;}
function covered(n){for(let p=n.parentN;p;p=p.parentN)if(full(p))return true;return covDown(n);}
// F2b: a tile that is no longer selected holds its alpha while a related selected tile is still dithering in
function rising(n){return n.ft===1&&n.fa<1&&!!n.obj&&n.obj.visible;}
function riseDown(n){const k=n.kidsN;for(let i=0;i<k.length;i++){const c=k[i];if(rising(c)||riseDown(c))return true;}return false;}
function fadeBlocked(n){for(let p=n.parentN;p;p=p.parentN)if(rising(p))return true;return riseDown(n);}
function applyShow(show,prev){const snap=teleF===frameNo;
  for(let i=0;i<show.length;i++)show[i].showF=frameNo;
  for(let i=0;i<prev.length;i++){const n=prev[i];if(n.showF===frameNo||!n.obj||!n.obj.visible)continue;
    n.ft=0;if(snap||!frustum.intersectsBox(n.box))hideNow(n);else fadeAdd(n);}
  for(let i=0;i<show.length;i++){const n=show[i];n.ft=1;if(n.obj.visible)continue;
    const slot=snap||!covered(n)?null:slotGet();
    if(slot){n.fa=0;slot.u.value=0;fadeSet(n,slot);fadeAdd(n);}else{n.fa=1;if(!snap&&covered(n))S.r1.fadeSnaps++;}
    n.obj.visible=true;}}
function fadeStep(dt){if(!fadeL.length)return;const t0=performance.now(),st=teleF===frameNo?1:dt/FADE_MS;let w=0;
  for(let i=0;i<fadeL.length;i++){const n=fadeL[i];if(n.obj&&n.ft===1&&n.fa<1)n.fa=Math.min(1,n.fa+st);}
  for(let i=0;i<fadeL.length;i++){const n=fadeL[i];let keep=false;
    if(!n.obj||!n.obj.visible){if(n.obj&&n.fs)fadeClear(n);}
    else if(n.ft===1){if(n.fa>=1){fadeClear(n);n.fa=1;}else{n.fs.u.value=n.fa;keep=true;}}
    else if(!frustum.intersectsBox(n.box))hideNow(n);
    else if(fadeBlocked(n))keep=true;
    else{if(!n.fs){const slot=slotGet();if(slot)fadeSet(n,slot);else S.r1.fadeSnaps++;}
      n.fa=n.fs?n.fa-st:0;if(n.fa<=0)hideNow(n);else{n.fs.u.value=n.fa;keep=true;}}
    if(keep)fadeL[w++]=n;else n.inFade=false;}
  fadeL.length=w;shadowDirty=true;dirty=true;SIN+=performance.now()-t0;}
S.r1.state=function(){return {frame:frameNo,inflight:inflight,loading:loadingL.length,queue:RQN,fades:fadeL.length,slots:fadeN,slotsFree:fadeFree.length,
  mem:mem,memPend:memPend,budget:BUDGET===Infinity?null:BUDGET,buildQ:buildQ.length,waitT:waitT.length,warmQ:warmQ.length,texQ:texQ.length,
  speed:camVel.length(),omega:camW.length(),omni:ringOmni,teleF:teleF,mem3:mem3,
  ringInflight:loadingL.reduce(function(a,n){return a+(n.viaRing?1:0);},0)};};
// per node: id, state, visible, alpha, target, need class this frame (-1 none), loads, materials swapped for a fade
S.r1.nodes=function(){return index.nodes.map(function(n){let sw=0;if(n.obj)n.obj.traverse(function(x){if(x.isMesh&&x.userData.bm)sw++;});
  return [n.id,n.state||'',!!(n.obj&&n.obj.visible),n.fa==null?1:n.fa,n.ft==null?0:n.ft,n.needF===frameNo?Math.floor(n.pri/1e8):-1,n.loads||0,sw];});};

// ideal selection (every tile ready) at the current camera: the tiles the oracle shows, and every tile the selection
// visits on the way (which must be ready for the refinement to happen)
function iv(n,out,vis){if(!frustum.intersectsBox(boxOf(n)))return;if(vis)vis.add(n);const k=n.kidsN;
  if(k.length&&sse(n)>SSE_PX){let any=false;for(let i=0;i<k.length;i++)if(frustum.intersectsBox(boxOf(k[i]))){any=true;iv(k[i],out,vis);}if(any)return;}
  out.push(n);}
function idealAt(out,vis){pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);frustum.setFromProjectionMatrix(pm);
  for(let i=0;i<rootsN.length;i++)iv(rootsN[i],out,vis);return out;}

// ---- #4 shadows: the shadow box is snapped to whole shadow texels (its size to quarter octaves) and refreshed at most every
// SHADOW_K frames while the camera moves; at once when it stands still. Before R0: refreshed on every moving frame.
const sU=new THREE.Vector3(),sV=new THREE.Vector3(),sC=new THREE.Vector3(),UPV=new THREE.Vector3(0,1,0);let lastShadowF=-1e9;
function placeShadow(){const d=cam.position.distanceTo(ctl.target),h0=Math.min(700,Math.max(60,d*0.9));
  if(!FX[4]){V.placeShadow(Lk,ctl.target,h0);return;}
  const half=60*Math.pow(2,Math.ceil(Math.log2(h0/60)*4)/4),texel=2*half/2048,dir=Lk.sunDir;
  sU.crossVectors(UPV,dir).normalize();sV.crossVectors(dir,sU);
  const u=Math.round(ctl.target.dot(sU)/texel)*texel,v=Math.round(ctl.target.dot(sV)/texel)*texel,w=ctl.target.dot(dir);
  sC.copy(sU).multiplyScalar(u).addScaledVector(sV,v).addScaledVector(dir,w);V.placeShadow(Lk,sC,half);}
function shadowStep(){if(!shadowDirty)return;
  if(FX[4]&&camMoved&&frameNo-lastShadowF<SHADOW_K)return;
  placeShadow();renderer.shadowMap.needsUpdate=true;shadowDirty=false;lastShadowF=frameNo;}

// ---- camera, URL fragment, start views
function setView(eye,target){cam.position.copy(eye);ctl.target.copy(target);ctl.update();dirty=true;teleNext=true;}
function fromHash(){const m=/v=([-0-9.,]+)/.exec(location.hash);if(!m)return false;const a=m[1].split(',').map(Number);
  if(a.length!==6||!a.every(isFinite))return false;setView(L(a.slice(0,3)),L(a.slice(3)));return true;}
let hashTimer=null;
function toHash(){clearTimeout(hashTimer);hashTimer=setTimeout(function(){
  const v=lev(cam.position).concat(lev(ctl.target)).map(function(x){return x.toFixed(1);}).join(',');
  history.replaceState(null,'','#v='+v);},400);}

// ---- fly: R0 measurement harness (research/places/r0/HITCH_NOTES.md). ?fly=<street|flight>&speed=<m/s>
// [&flymode=oracle|stream][&dur=<s>][&inject=stall@<s>,late@<s>][&pop=1]. Both modes start at the path start once its
// view is complete. The oracle first loads every tile the path will visit and draws each once (uploads, programs,
// textures, shadows); the camera then moves by time (arc length = speed x seconds since the start; no randomness).
// Per frame: rAF interval, main-thread work in the frame callback (harness time excluded), streaming work outside it,
// ideal tiles not shown (late), draw calls. Result in window.__flyResult.
const FLY=Q.get('fly'),ORACLE=!!FLY&&Q.get('flymode')==='oracle';
let fly=null;
function r2(x){return Math.round(x*100)/100;}
function flyInit(){const F=window.O3E_FLY,P=F.path(FLY),speed=+Q.get('speed')||13.9,inj={};
  (Q.get('inject')||'').split(',').forEach(function(x){const m=/^(stall|late)@([0-9.]+)$/.exec(x);if(m)inj[m[1]]={at:+m[2]};});
  fly={F:F,P:P,speed:speed,dur:F.duration(P,speed,+Q.get('dur')||0),phase:'boot',hold:false,t0:0,s:0,prevNow:null,stallNow:false,
    t:{dt:[],work:[],sw:[],sin:[],late:[],calls:[],s:[]},swaps:[],inj:inj,swapsSeen:0,prevKey:'',settleT:0,settleDt:[],bootT:performance.now()};
  ctl.enabled=false;if(ORACLE)BUDGET=Infinity;S.fly=fly;
  document.addEventListener('visibilitychange',function(){if(document.hidden&&fly.phase==='run')fly.hidden=(fly.hidden||0)+1;});}
function flyPose(s){const p=fly.F.pose(fly.P,s);cam.position.copy(L(p.eye));ctl.target.copy(L(p.target));cam.lookAt(ctl.target);cam.updateMatrixWorld();}
function flyQuiet(){return !pendingNow&&inflight===0&&S.tilesShown>0&&texIdle()&&!warmQ.length&&!shaderQ&&!buildQ.length&&!waitT.length&&!fadeL.length;}
function shownKey(){return curShowList().map(function(n){return n.id;}).join(',');}
function flyBefore(now){const f=fly,h0=performance.now();
  if(f.phase==='boot'||f.phase==='prep'||f.phase==='settle'){flyPose(0);
    if(f.phase==='boot'&&flyQuiet()){if(ORACLE){f.phase='prep';flyPreload();}else{f.phase='settle';f.settleT=now;}}
    if(f.phase==='settle'){if(f.prevNow!==null)f.settleDt.push(now-f.prevNow);
      if(now-f.settleT>=1000&&flyQuiet()){f.phase='run';f.t0=now;}}}
  if(f.phase==='run'){const tr=(now-f.t0)/1000,s=f.speed*tr;
    if(tr>=f.dur||(!f.P.closed&&s>=f.P.length)){f.phase='end';f.hold=true;flyEnd();return performance.now()-h0;}
    f.s=s;flyPose(s);dirty=true;shadowDirty=true;          // what the orbit control's 'change' event does
    const L1=f.inj.late;
    if(L1&&L1.node==null&&tr>=L1.at){const sh=curShowList();let b=null;          // forced late tile: the finest, nearest shown tile is held back 1 s
      for(const n of sh)if(!b||n.lvl>b.lvl||(n.lvl===b.lvl&&boxOf(n).distanceToPoint(cam.position)<boxOf(b).distanceToPoint(cam.position)))b=n;
      if(b){L1.node=b.id;L1.frame=f.t.dt.length;b.state='held';setTimeout(function(){if(b.state==='held')b.state='ready';},1000);}}
    const S1=f.inj.stall;if(S1&&S1.frame==null&&tr>=S1.at){S1.frame=f.t.dt.length;f.stallNow=true;}}
  return performance.now()-h0;}
function flyAfter(now,fa,h){const f=fly;
  if(f.phase==='run'){const h1=performance.now(),ideal=idealAt([],null);let late=0;
    for(const n of ideal){if(n.obj&&n.obj.visible&&n.state==='ready')continue;if(!shownBelow(n))late++;}
    f.t.dt.push(r2(now-f.prevNow));f.t.work.push(r2(h1-fa-h));f.t.sw.push(r2(SW));f.t.sin.push(r2(SIN));f.t.late.push(late);
    f.t.calls.push(renderer.info.render.calls);f.t.s.push(Math.round(f.s*10)/10);
    if(S.swaps!==f.swapsSeen){f.swapsSeen=S.swaps;const key=shownKey();f.swaps.push({i:f.t.dt.length-1,s:f.s,prev:f.prevKey,next:key});f.prevKey=key;}}
  else if(f.phase==='boot'||f.phase==='settle'){f.prevKey=shownKey();f.swapsSeen=S.swaps;}
  SW=0;f.prevNow=now;}
function shownBelow(n){const k=n.kidsN;for(let i=0;i<k.length;i++){const c=k[i];if(c.obj&&c.obj.visible)return true;if(shownBelow(c))return true;}return false;}
async function flyPreload(){const f=fly,t0=performance.now(),need=new Set(),out=[],step=f.P.closed?5:1,
  end=Math.min(f.P.closed?Infinity:f.P.length,f.speed*f.dur)+f.speed*0.5;
  for(let s=0;s<=end;s+=step){flyPose(s);out.length=0;idealAt(out,need);}
  flyPose(0);
  for(const n of need){while(inflight>=MAX_INFLIGHT)await sleep(4);if(!n.state)load(n);}
  for(;;){let busy=false;for(const n of need)if(n.state!=='ready'&&n.state!=='failed')busy=true;if(!busy&&!fadeL.length)break;await sleep(20);}
  f.hold=true;hideAll();                       // draw every preloaded tile once: uploads, programs, textures, shadow pass
  need.forEach(function(n){if(n.obj){n.obj.visible=true;n.obj.traverse(function(x){if(x.isMesh)x.frustumCulled=false;});}});
  renderer.shadowMap.needsUpdate=true;renderer.render(Lk.scene,cam);
  while(!texIdle()){if(texQ.length)texStep();await sleep(20);}
  renderer.shadowMap.needsUpdate=true;renderer.render(Lk.scene,cam);
  need.forEach(function(n){if(n.obj)n.obj.traverse(function(x){if(x.isMesh)x.frustumCulled=true;});});
  resetShown();shadowDirty=true;f.hold=false;
  f.preload={ms:Math.round(performance.now()-t0),nodes:need.size,memMB:r2(mem/1048576)};
  f.phase='settle';f.settleT=performance.now();}
// LOD pop: each recorded swap is replayed after the run at its camera, old tile set then new tile set, each with its own
// shadow pass; the share of pixels whose largest channel change exceeds 24/255 on a 1/4-scale readback of the canvas
async function flyPop(){const f=fly,sw=f.swaps.filter(function(x){return x.prev&&x.next;}),N=Math.min(60,sw.length),list=[];
  if(!N)return {n:0,maxPct:null,scale:4,list:list};
  const W=Math.max(1,Math.round(renderer.domElement.width/4)),H=Math.max(1,Math.round(renderer.domElement.height/4)),
    c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d',{willReadFrequently:true});
  function showSet(key){hideAll();const ids=key.split(',');for(const id of ids){const n=byId[id];if(!n||!n.obj)return false;n.obj.visible=true;}return true;}
  function grab(){placeShadow();renderer.shadowMap.needsUpdate=true;Lk.sky.position.copy(cam.position);renderer.render(Lk.scene,cam);
    g.drawImage(renderer.domElement,0,0,W,H);return g.getImageData(0,0,W,H).data;}
  for(let k=0;k<N;k++){const x=sw[Math.floor(k*sw.length/N)];flyPose(x.s);
    if(!showSet(x.prev))continue;const a=grab();if(!showSet(x.next))continue;const b=grab();let cnt=0;
    for(let i=0;i<a.length;i+=4)if(Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))>24)cnt++;
    list.push(Math.round(cnt/(W*H)*1e6)/1e4);if(k%4===3)await sleep(0);}
  resetShown();
  return {n:list.length,maxPct:list.length?Math.max.apply(null,list):null,p50Pct:fly.F.pct(list,0.5),over05:list.filter(function(v){return v>0.5;}).length,scale:4,list:list};}
// LOD pop with the fade on: each recorded swap (up to 30) is replayed at its camera through applyShow/fadeStep with a
// fixed 16.67 ms step; maxPct = the largest share of pixels that change by more than 24/255 between two CONSECUTIVE
// frames (REVIEW 8.4), hardMaxPct = old set against new set (what a hard swap would flip). ?popscale=<n>: readback scale.
async function flyPopFade(){const f=fly,sw=f.swaps.filter(function(x){return x.prev&&x.next;}),N=Math.min(30,sw.length),list=[],hard=[],steps=[],SC=Math.max(1,qn('popscale',4));
  if(!N)return {n:0,maxPct:null,hardMaxPct:null,scale:SC,list:list,fade:true};
  const W=Math.max(1,Math.round(renderer.domElement.width/SC)),H=Math.max(1,Math.round(renderer.domElement.height/SC)),
    c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d',{willReadFrequently:true});
  function nodes(key){const a=[];for(const id of key.split(',')){const n=byId[id];if(!n||!n.obj)return null;a.push(n);}return a;}
  function grab(){placeShadow();renderer.shadowMap.needsUpdate=true;Lk.sky.position.copy(cam.position);renderer.render(Lk.scene,cam);
    g.drawImage(renderer.domElement,0,0,W,H);return g.getImageData(0,0,W,H).data;}
  function diff(a,b){let cnt=0;for(let i=0;i<a.length;i+=4)if(Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))>24)cnt++;
    return Math.round(cnt/(W*H)*1e6)/1e4;}
  for(let k=0;k<N;k++){const x=sw[Math.floor(k*sw.length/N)],A=nodes(x.prev),B=nodes(x.next);if(!A||!B)continue;
    flyPose(x.s);pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);frustum.setFromProjectionMatrix(pm);
    hideAll();for(const n of A){n.obj.visible=true;n.ft=1;n.fa=1;}
    const first=grab();let prev=first,mx=0,nf=0;frameNo++;applyShow(B,A);
    while(nf<200){const cur=grab();mx=Math.max(mx,diff(prev,cur));prev=cur;nf++;if(!fadeL.length)break;frameNo++;fadeStep(1000/60);}
    list.push(mx);hard.push(diff(first,prev));steps.push(nf);if(k%2===1)await sleep(0);}
  resetShown();
  return {n:list.length,maxPct:list.length?Math.max.apply(null,list):null,p50Pct:fly.F.pct(list,0.5),over05:list.filter(function(v){return v>0.5;}).length,
    hardMaxPct:hard.length?Math.max.apply(null,hard):null,scale:SC,list:list,hard:hard,steps:steps,fade:true};}
async function flyEnd(){const f=fly,F=f.F;
  try{if(Q.get('pop')==='1')f.pop=await(FADE_MS>0?flyPopFade():flyPop());}catch(e){f.pop={error:String(e&&e.message||e)};}
  const r={v:2,path:f.P.name,speed:f.speed,mode:ORACLE?'oracle':'stream',fixes:S.fix,budgetMB:BUDGET===Infinity?null:BUDGET/1048576,
    dur:r2(f.dur),t:f.t,swaps:f.swaps.map(function(x){return {i:x.i,s:Math.round(x.s*10)/10};}),inject:f.inj,pop:f.pop||null,fadeMs:FADE_MS,
    ring:RING_T,sms:SMS,r1:S.r1,
    preload:f.preload||null,r0:S.r0,load:{tilesLoaded:S.tilesLoaded,requests:S.requests,memMB:r2(mem/1048576),errors:S.errors.slice(0,5)},
    programs:renderer.info.programs.length,bootToRunMs:Math.round(f.t0-f.bootT),hiddenDuringRun:f.hidden||0,
    env:{w:renderer.domElement.width,h:renderer.domElement.height,dpr:devicePixelRatio,hz:Math.round(1000/(F.pct(f.settleDt,0.5)||16.7)),ua:navigator.userAgent}};
  if(PROF)r.prof=S.prof;if(PROF||CORE)r.core=S.core;
  r.stats={dt:F.stats(f.t.dt),work:F.stats(f.t.work),sw:F.stats(f.t.sw),sin:F.stats(f.t.sin),calls:F.stats(f.t.calls)};r.flags=F.flags(r);
  f.phase='done';window.__flyResult=r;}

let frames=0,fpsT=performance.now(),bench=Q.has('bench')?+Q.get('bench')||10:0,benchT=null,benchFrames=0;
function frame(now){requestAnimationFrame(frame);if(fly&&fly.hold)return;const fa=performance.now();frameNo++;SIN=0;
  let h=0;if(fly){h=flyBefore(now);if(fly.hold)return;
    if(fly.stallNow){fly.stallNow=false;const e=performance.now()+40;while(performance.now()<e){}}}   // injected 40 ms stall
  if(bench&&S.viewCompleteMs!==null){if(benchT===null){benchT=now;benchFrames=0;}
    const a=(now-benchT)/1000*0.25,t=ctl.target,dx=cam.position.x-t.x,dz=cam.position.z-t.z,r=Math.hypot(dx,dz),a0=Math.atan2(dz,dx);
    cam.position.x=t.x+r*Math.cos(a0+0.004);cam.position.z=t.z+r*Math.sin(a0+0.004);cam.lookAt(t);dirty=true;benchFrames++;
    if(now-benchT>bench*1000){S.fps=Math.round(benchFrames/((now-benchT)/1000)*10)/10;bench=0;}}
  if(!fly)ctl.update();
  const fdt=prevFrameT===null?0:Math.min(50,now-prevFrameT);
  motionStep(now);
  if(shaderQ)shaderStep();
  if(SMS>0)streamStep();else{if(texQ.length)texStep();if(warmQ.length)warmStep();waitStep();}
  if(FX[5])select5();else select();
  if(RING_T>0){ringStep(now);evictRing();}
  if((FX[7]||RING_T>0)&&!ORACLE)cancelStep(now);
  if(FADE_MS>0)fadeStep(fdt);
  shadowStep();
  Lk.sky.position.copy(cam.position);
  renderer.render(Lk.scene,cam);
  if(S.firstFrameMs===null&&S.tilesShown)S.firstFrameMs=Math.round(now-S.t0);
  frames++;if(now-fpsT>1000){S.fpsLive=Math.round(frames*1000/(now-fpsT));frames=0;fpsT=now;
    if($('hud').style.display!=='none')$('hud').textContent=S.fpsLive+' fps, '+(S.netBytes()/1048576).toFixed(1)+' MB, '+S.tilesShown+' tiles';}
  if(fly)flyAfter(now,fa,h);}

function loadScript(src){return new Promise(function(ok,no){const s=document.createElement('script');s.src=src;s.onload=ok;
  s.onerror=function(){no(new Error(src+' did not load'));};document.head.appendChild(s);});}
async function start(){
  try{
    if(FLY)await loadScript('fly.js');
    await openRelease();
    index.nodes.forEach(function(n){byId[n.id]=n;n.ob=n.obj||null;n.obj=null;});
    index.nodes.forEach(function(n){n.kidsN=n.children.map(function(i){return byId[i];});boxOf(n);n.parentN=n.parentN||null;
      n.kidsN.forEach(function(c){c.parentN=n;});RQ.push(null);});
    rootsN=index.roots.map(function(i){return byId[i];});
    rootsN.forEach(subtreeBox);
    renderer=V.renderer($('view'));Lk=V.scene(index.sun);root=new THREE.Group();Lk.scene.add(root);
    if(CORE){
      if(!index.objects||index.objects.worker!==PRE_URL){
        S.core.why=index.objects?'unknown-worker':'format-1';console.warn('reader core disabled',S.core.why);
      }else{
        const assets=await prepareCore();
        if(!readBlob)coreFallback('glue');
        else{
          S.core.why=null;
          const policy=index.objects.bake,maxGroups=policy?.max_groups;
          bake.ok=policy?.v===1&&Number.isInteger(maxGroups)&&maxGroups>=0&&maxGroups<=65535;
          if(BAKE)for(const n of index.nodes)if(n.ob&&(!bake.ok||!n.ob.bake))bake.noVerdict++;
          Object.assign(S.core,{bake,objects:0,warmup:WARMUP});
          coreConfig={...assets,maxGroups,chunkLimit:CHUNK_LIMIT,inject:qn('coreinject',0),webgl2:renderer.capabilities.isWebGL2};
        }
      }
    }
    if(PROF)installProfile(renderer.getContext());
    cam=new THREE.PerspectiveCamera(45,innerWidth/innerHeight,0.5,9000);
    ctl=new THREE.OrbitControls(cam,renderer.domElement);ctl.enableDamping=true;ctl.dampingFactor=0.12;ctl.maxPolarAngle=Math.PI*0.49;
    ctl.minDistance=3;ctl.maxDistance=3000;ctl.screenSpacePanning=false;
    ctl.addEventListener('change',function(){dirty=true;shadowDirty=true;toHash();});
    addEventListener('resize',function(){renderer.setSize(innerWidth,innerHeight);cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();});
    $('attr-text').textContent=index.attribution.join(' · ');$('disclaimer').textContent=index.disclaimer;
    $('attr-text').title='Click to show all credits';$('attr-text').onclick=function(){$('attr').classList.toggle('open');};
    const views=$('views');index.views.forEach(function(v){const b=document.createElement('button');b.textContent=v.name;
      b.onclick=function(){setView(L(v.eye),L(v.target));};views.appendChild(b);});
    $('share').onclick=function(){const u=location.href;(navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(
      function(){$('share').textContent='Link copied';setTimeout(function(){$('share').textContent='Copy view link';},1500);},
      function(){prompt('View link',u);});};
    if(Q.has('stats'))$('hud').style.display='block';
    addEventListener('keydown',function(e){if(e.key==='f'||e.key==='F'){const h=$('hud');h.style.display=h.style.display==='none'?'block':'none';}});
    if(!fromHash()){const v=index.views[0];setView(L(v.eye),L(v.target));}
    renderer.domElement.addEventListener('dblclick',function(e){const r=renderer.domElement.getBoundingClientRect(),
      h=rayHit((e.clientX-r.left)/r.width*2-1,-((e.clientY-r.top)/r.height)*2+1);
      if(h){const d=cam.position.clone().sub(ctl.target);ctl.target.copy(h.point);cam.position.copy(h.point).add(d.multiplyScalar(0.5));ctl.update();}});
    if(FLY){flyInit();flyPose(0);}
    if(FX[8]){if(index.objects){await objInit();         // prewarm only after release verification
        cam.updateMatrixWorld();if(idealAt([],null).some(function(n){return !!n.fac;}))objW.forEach(function(w){w.postMessage({type:'warmfac'});});}
      await detectMode();cam.updateMatrixWorld();if(FX[5])select5();else select();}
    if(FX[14]){
      try{bootCompile();}
      catch(e){
        shaderQ=null;S.r0.bootCompileError=String(e&&e.message||e);
        console.warn('reader boot compile failed',S.r0.bootCompileError);
      }
    }else if(FX[3])shaderInit();
    status('Loading');if(!S.mode)await detectMode();requestAnimationFrame(frame);
  }catch(e){fail(e);}}
start();
})();
