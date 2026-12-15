// open3dearth browser reader (WEB-1, minimal). Static files only: tiles/<area>/latest.json -> <build>/index.json + materials.json,
// tiles from packs by byte range when the server answers ranges, else from per-tile files. Quadtree LOD by screen-space error,
// nearest-first queue (at most 6 requests in flight), LRU eviction under a memory budget, shared materials and textures.
// No geocoder, no address search, no analytics, no cookies, no storage. View state lives in the URL fragment only.
(function(){
'use strict';
const V=window.O3E_VIEW,$=function(id){return document.getElementById(id);};
const Q=new URLSearchParams(location.search),AREA=Q.get('area')||'fellspoint';
const SSE_PX=Q.has('sse')?+Q.get('sse'):24,MAX_INFLIGHT=6,BUDGET=(/Mobi|Android/.test(navigator.userAgent)?150:400)*1048576;
const S=window.O3E_STATS={debugNodes:function(){return index.nodes.map(function(n){return [n.id,n.state||'',!!(n.obj&&n.obj.visible)];});},t0:performance.now(),bytes:0,requests:0,firstFrameMs:null,viewCompleteMs:null,mode:null,
  tilesLoaded:0,tilesShown:0,fps:null,errors:[]};
if(performance.setResourceTimingBufferSize)performance.setResourceTimingBufferSize(10000);
// bytes over the network: every resource of the page (HTML, scripts, index, tiles, textures), body size as served
S.netBytes=function(){return performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'))
  .reduce(function(a,e){return a+(e.encodedBodySize||e.transferSize||0);},0);};
const status=function(t){const e=$('status');e.textContent=t||'';e.style.display=t?'block':'none';};
function fail(e){S.errors.push(String(e&&e.message||e));status('Could not load: '+(e&&e.message||e));}
function L(p){return new THREE.Vector3(p[0],p[2],-p[1]);}         // level (east, north, up) -> three (x, y, z)
function lev(v){return [v.x,-v.z,v.y];}

async function getJSON(u){const r=await fetch(u);if(!r.ok)throw new Error(u+' '+r.status);const b=await r.arrayBuffer();S.bytes+=b.byteLength;S.requests++;
  return JSON.parse(new TextDecoder().decode(b));}
async function inflate(buf){return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();}

let base,index,lib,renderer,cam,ctl,Lk,root,loader,byId={},mats={},texCache={};
const gltfLoader=new THREE.GLTFLoader();

function tex(url,srgb){let t=texCache[url];if(t)return t;
  t=texCache[url]=new THREE.TextureLoader().load(url,function(){dirty=true;shadowDirty=true;});
  t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
  if(srgb)t.encoding=THREE.sRGBEncoding;
  return t;}
function material(name){let m=mats[name];if(m)return m;const r=lib[name];if(!r)throw new Error('material '+name+' not in the library');
  return mats[name]=V.material(name,r,tex);}

// ---- fetching: packs by range (object storage) or per-tile files (plain static servers)
async function detectMode(){const pack=index.nodes.find(function(n){return n.pack;});if(!pack){S.mode='files';return;}
  try{const r=await fetch(base+pack.pack,{headers:{Range:'bytes=0-7'}});
    if(r.status===206){await r.arrayBuffer();S.bytes+=8;S.requests++;S.mode='packs';return;}
    if(r.body)r.body.cancel();}catch(e){}
  S.mode='files';}
async function fetchTile(n){let r;
  if(S.mode==='packs'){r=await fetch(base+n.pack,{headers:{Range:'bytes='+n.off+'-'+(n.off+n.len-1)}});
    if(r.status!==206){if(r.body)r.body.cancel();S.mode='files';return fetchTile(n);}}
  else r=await fetch(base+n.file);
  if(!r.ok)throw new Error('tile '+n.id+' '+r.status);
  const z=await r.arrayBuffer();S.bytes+=z.byteLength;S.requests++;return inflate(z);}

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
function addFacades(o,n,m){const og=L(n.fac.origin);let bytes=0;
  // CITY-1: records of a chunk build stay in the chunk's frame; fac.frame (glTF axes, column-major) places them in the site frame
  if(n.fac.frame){const g=new THREE.Group();g.matrix.fromArray(n.fac.frame);g.matrixAutoUpdate=false;g.userData.fac=true;o.add(g);o=g;}
  m.meshes.forEach(function(d){const g=new THREE.BufferGeometry();
    if(d.pos){g.setAttribute('position',new THREE.BufferAttribute(d.pos,4));g.setAttribute('normal',new THREE.BufferAttribute(d.nrm,4,true));
      g.setAttribute('uv',d.uvHalf?new THREE.Float16BufferAttribute(d.uv,2):new THREE.BufferAttribute(d.uv,2));}
    else{g.setAttribute('position',new THREE.BufferAttribute(d.position,3));g.setAttribute('normal',new THREE.BufferAttribute(d.normal,3));
      g.setAttribute('uv',new THREE.BufferAttribute(d.uv,2));}
    g.setIndex(new THREE.BufferAttribute(d.index,1));
    const x=new THREE.Mesh(g,material(d.material));if(x.material.aoMap)g.setAttribute('uv2',g.attributes.uv);
    if(d.pos){x.position.set(og.x+d.lo[0],og.y+d.lo[1],og.z+d.lo[2]);x.scale.setScalar(d.step);}else x.position.copy(og);
    x.userData.fac=true;x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();o.add(x);bytes+=d.bytes;});
  n.facBytes=bytes;S.fac.gpuBytes+=bytes;S.fac.tiles++;S.fac.ms.push(Math.round(performance.now()-m.t0));S.fac.worker.push(m.stats);}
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
function addGeoms(o,n,m){const og=L(n.geo.origin);let bytes=0;
  m.meshes.forEach(function(d){const g=new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.BufferAttribute(d.pos,4));
    if(d.nrm)g.setAttribute('normal',new THREE.BufferAttribute(d.nrm,4,true));
    if(d.uv)g.setAttribute('uv',new THREE.BufferAttribute(d.uv,2));
    g.setIndex(new THREE.BufferAttribute(d.index,1));
    const x=new THREE.Mesh(g,material(d.material));if(x.material.aoMap&&d.uv)g.setAttribute('uv2',g.attributes.uv);
    x.position.set(og.x+d.lo[0],og.y+d.lo[1],og.z+d.lo[2]);x.scale.setScalar(d.step);
    x.userData.geo=true;x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();o.add(x);bytes+=d.bytes;});
  n.geoBytes=bytes;S.geo.gpuBytes+=bytes;S.geo.tiles++;S.geo.ms.push(Math.round(performance.now()-m.t0));S.geo.worker.push(m.stats);}
// ---- INSTR-5 (format 2, research/places/instr5/DESIGN_NOTES.md): ONE object per tile (o/<lvl>_<x>_<y>.o3i.br: facade and
// geometry chunks together): one fetch, one container check, one tile worker pool (<= FAC_WORKERS). The INSTR-3/4 paths
// above serve only indexes without an "objects" block (format 1).
let objW=[],objReady=null,objSeq=0;const objWait={};
S.obj={tiles:0,objectBytes:0,decodedBytes:0,ms:[],worker:[]};
function objInit(){if(objReady)return objReady;
  const all=[],ix=index.objects;
  for(let i=0;i<FAC_WORKERS;i++){const w=new Worker(ix.worker,{type:'module'});w.busy=0;objW.push(w);
    all.push(new Promise(function(ok,no){
      w.onmessage=function(ev){const m=ev.data;
        if(m.type==='ready'){ok();return;}
        if(m.type==='error'&&m.id===undefined){no(new Error(m.error));return;}
        const q=objWait[m.id];if(!q)return;delete objWait[m.id];w.busy--;
        if(m.type==='error')q[1](new Error('tile object: '+m.error));else q[0](m);};
      w.onerror=function(e){no(new Error('tile worker: '+(e.message||'failed')));
        Object.keys(objWait).forEach(function(k){if(objWait[k][2]===w){objWait[k][1](new Error('tile worker: '+(e.message||'failed')));delete objWait[k];}});};
      w.postMessage({type:'init',tablesUrl:ix.tables?new URL(ix.tables,location.href).href:null,tablesSha256:ix.tables_sha256||null});}));}
  objReady=Promise.all(all);return objReady;}
async function loadObject(n){const t0=performance.now();await objInit();
  const r=await fetch(base+n.obj.file);if(!r.ok)throw new Error('tile object '+n.id+' '+r.status);
  let b=await r.arrayBuffer();S.requests++;S.obj.objectBytes+=b.byteLength;
  const h=new Uint8Array(b,0,Math.min(8,b.byteLength));if(!O3I_MAGIC.every(function(v,i){return h[i]===v;}))b=await unbrotli(b);
  S.obj.decodedBytes+=b.byteLength;
  const w=objW.reduce(function(a,x){return x.busy<a.busy?x:a;});w.busy++;
  const id=++objSeq,res=new Promise(function(ok,no){objWait[id]=[ok,no,w];});
  w.postMessage({type:'tile',id:id,buf:b,root:n.obj.root,facOrigin:n.fac?n.fac.origin:null,quant:FQ,half:renderer.capabilities.isWebGL2},[b]);
  const m=await res;S.obj.tiles++;S.obj.ms.push(Math.round(performance.now()-t0));S.obj.worker.push(m.stats);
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
S.shot=function(type,q){renderer.render(Lk.scene,cam);return renderer.domElement.toDataURL(type||'image/png',q);};

async function load(n){n.state='loading';inflight++;
  try{const op=n.obj?loadObject(n):null,fp=!op&&n.fac?loadFacades(n):null,gp=!op&&n.geo?loadGeoms(n):null;
    const o=n.file||n.pack?(await parse(await fetchTile(n))).scene:new THREE.Group();
    o.traverse(function(x){if(!x.isMesh)return;const old=x.material;x.material=material(old.name);old.dispose();
      if(x.material.aoMap&&x.geometry.attributes.uv)x.geometry.setAttribute('uv2',x.geometry.attributes.uv);
      x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();});
    if(op){const m=await op;if(m.fac)addFacades(o,n,m.fac);if(m.geo)addGeoms(o,n,m.geo);}
    if(fp)addFacades(o,n,await fp);
    if(gp)addGeoms(o,n,await gp);
    o.visible=false;root.add(o);o.updateMatrixWorld(true);n.obj=o;n.state='ready';n.used=performance.now();S.tilesLoaded++;
    mem+=n.raw+(n.facBytes||0)+(n.geoBytes||0);}
  catch(e){n.state='failed';fail(e);}
  finally{inflight--;dirty=true;}}
function evict(n){if(!n.obj)return;root.remove(n.obj);n.obj.traverse(function(x){if(x.isMesh)x.geometry.dispose();});
  n.obj=null;n.state=null;mem-=n.raw+(n.facBytes||0)+(n.geoBytes||0);if(n.facBytes){S.fac.gpuBytes-=n.facBytes;n.facBytes=0;}
  if(n.geoBytes){S.geo.gpuBytes-=n.geoBytes;n.geoBytes=0;}}

// ---- LOD selection (replacement refinement: a parent stays until every in-view child is ready)
let inflight=0,mem=0,dirty=true,shadowDirty=true,lastShown='';
const frustum=new THREE.Frustum(),pm=new THREE.Matrix4(),box=new THREE.Box3();
function boxOf(n){if(!n.box)n.box=new THREE.Box3(new THREE.Vector3(n.bbox[0],n.bbox[1],n.bbox[2]),new THREE.Vector3(n.bbox[3],n.bbox[4],n.bbox[5]));return n.box;}
function sse(n){const d=Math.max(1,boxOf(n).distanceToPoint(cam.position));return n.err*renderer.domElement.clientHeight/(2*d*Math.tan(cam.fov*Math.PI/360));}
function select(){
  pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);frustum.setFromProjectionMatrix(pm);
  const show=[],want=[];
  function visit(n){if(!frustum.intersectsBox(boxOf(n)))return;
    const kids=n.children.map(function(i){return byId[i];}).filter(function(c){return frustum.intersectsBox(boxOf(c));});
    if(kids.length&&sse(n)>SSE_PX){kids.forEach(function(c){if(c.state!=='ready')want.push(c);});
      if(kids.every(function(c){return c.state==='ready';})){kids.forEach(visit);return;}}
    if(n.state==='ready')show.push(n);else want.push(n);}
  index.roots.forEach(function(i){visit(byId[i]);});
  const key=show.map(function(n){return n.id;}).join(',');
  if(key!==lastShown){index.nodes.forEach(function(n){if(n.obj)n.obj.visible=false;});
    show.forEach(function(n){n.obj.visible=true;});lastShown=key;shadowDirty=true;}
  const now=performance.now();show.forEach(function(n){n.used=now;});S.tilesShown=show.length;
  want.sort(function(a,b){return a.lvl-b.lvl||boxOf(a).distanceToPoint(cam.position)-boxOf(b).distanceToPoint(cam.position);});
  for(const n of want){if(inflight>=MAX_INFLIGHT)break;if(!n.state)load(n);}
  const pending=want.some(function(n){return n.state!=='failed';});
  if(!pending&&inflight===0&&show.length){if(S.viewCompleteMs===null)S.viewCompleteMs=Math.round(now-S.t0);
    if($('status').textContent&&!S.errors.length)status('');}
  else if(pending)status('Loading '+(inflight+want.length)+' tiles');
  if(mem>BUDGET){const old=index.nodes.filter(function(n){return n.obj&&!n.obj.visible;}).sort(function(a,b){return a.used-b.used;});
    for(const n of old){if(mem<=BUDGET*0.8)break;evict(n);}}}

// ---- camera, URL fragment, start views
function setView(eye,target){cam.position.copy(eye);ctl.target.copy(target);ctl.update();dirty=true;}
function fromHash(){const m=/v=([-0-9.,]+)/.exec(location.hash);if(!m)return false;const a=m[1].split(',').map(Number);
  if(a.length!==6||!a.every(isFinite))return false;setView(L(a.slice(0,3)),L(a.slice(3)));return true;}
let hashTimer=null;
function toHash(){clearTimeout(hashTimer);hashTimer=setTimeout(function(){
  const v=lev(cam.position).concat(lev(ctl.target)).map(function(x){return x.toFixed(1);}).join(',');
  history.replaceState(null,'','#v='+v);},400);}

let frames=0,fpsT=performance.now(),bench=Q.has('bench')?+Q.get('bench')||10:0,benchT=null,benchFrames=0;
function frame(now){requestAnimationFrame(frame);
  if(bench&&S.viewCompleteMs!==null){if(benchT===null){benchT=now;benchFrames=0;}
    const a=(now-benchT)/1000*0.25,t=ctl.target,dx=cam.position.x-t.x,dz=cam.position.z-t.z,r=Math.hypot(dx,dz),a0=Math.atan2(dz,dx);
    cam.position.x=t.x+r*Math.cos(a0+0.004);cam.position.z=t.z+r*Math.sin(a0+0.004);cam.lookAt(t);dirty=true;benchFrames++;
    if(now-benchT>bench*1000){S.fps=Math.round(benchFrames/((now-benchT)/1000)*10)/10;bench=0;}}
  ctl.update();select();
  if(shadowDirty){const d=cam.position.distanceTo(ctl.target);V.placeShadow(Lk,ctl.target,Math.min(700,Math.max(60,d*0.9)));
    renderer.shadowMap.needsUpdate=true;shadowDirty=false;}
  Lk.sky.position.copy(cam.position);
  renderer.render(Lk.scene,cam);
  if(S.firstFrameMs===null&&S.tilesShown)S.firstFrameMs=Math.round(now-S.t0);
  frames++;if(now-fpsT>1000){S.fpsLive=Math.round(frames*1000/(now-fpsT));frames=0;fpsT=now;
    if($('hud').style.display!=='none')$('hud').textContent=S.fpsLive+' fps, '+(S.netBytes()/1048576).toFixed(1)+' MB, '+S.tilesShown+' tiles';}}

async function start(){
  try{
    const latest=await getJSON('tiles/'+AREA+'/latest.json');base='tiles/'+AREA+'/'+latest.build+'/';
    index=await getJSON(base+'index.json');
    (index.requires||[]).forEach(function(r){if(REQUIRES.indexOf(r)<0)throw new Error('this map needs a newer reader ('+r+')');});
    lib=await getJSON(base+index.materials);
    index.nodes.forEach(function(n){byId[n.id]=n;});
    renderer=V.renderer($('view'));Lk=V.scene(index.sun);root=new THREE.Group();Lk.scene.add(root);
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
      ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-((e.clientY-r.top)/r.height)*2+1),cam);
      const h=ray.intersectObjects(root.children.filter(function(o){return o.visible;}),true)[0];
      if(h){const d=cam.position.clone().sub(ctl.target);ctl.target.copy(h.point);cam.position.copy(h.point).add(d.multiplyScalar(0.5));ctl.update();}});
    status('Loading');await detectMode();requestAnimationFrame(frame);
  }catch(e){fail(e);}}
start();
})();
