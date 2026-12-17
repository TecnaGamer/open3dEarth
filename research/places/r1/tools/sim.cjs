// R1-stream CPU simulation (research/places/r1/DESIGN.md 6): the REAL compiler/web/static/reader.js and fly.js run in node
// against three r147 (real math, scene graph and materials), with a fake renderer, network, workers and DOM on ONE
// virtual clock. Every piece of main-thread work the reader triggers advances the clock by a modelled cost (ESTIMATES,
// see COST), frames are paced like vsync at 60 Hz, network and worker answers arrive as timed events. It proves the
// streaming LOGIC (what is requested when, what is shown, how work is spread); it does not measure a GPU.
//   node sim.cjs '<json>'      prints ONE JSON line
// options: reader (path, default this checkout's reader.js), q (query string), scenario fly|backforth|teleport|jitter|static|reverse,
//   trace (every n-th run frame and each first late frame: tile states), dump ([frame numbers]: tile states),
//   popRoots (true: give each root a separate strip of the synthetic pop readback),
//   pair (true: run q with flymode=oracle and flymode=stream in two child processes and print fly.js analyse()),
//   cost, net, exp (overrides), maxFrames, three (path to three.min.js; default O3E_THREE or <data>/instr5/site/vendor).
// Tile tree: the 33 Fells nodes (ids, levels, errors, boxes rounded to 1 m, geometry GPU bytes) of INSTR-5 build
// 5b04c17b6c86582b; mesh contents are zero-filled arrays of realistic sizes.
'use strict';
const fs=require('fs'),path=require('path'),vm=require('vm'),cp=require('child_process');
const REPO=path.resolve(__dirname,'../../../..'),STATIC=path.join(REPO,'compiler/web/static');
const O=JSON.parse(process.argv[2]||'{}');
const THREE_PATH=O.three||process.env.O3E_THREE||path.join(process.env.O3E_DATA_ROOT||path.join(require('os').homedir(),'open3dearth-data'),'instr5/site/vendor/three.min.js');

if(O.pair){const F=require(path.join(STATIC,'fly.js')),runs={};
  for(const mode of ['oracle','stream']){const o=Object.assign({},O,{pair:false,q:O.q+'&flymode='+mode});
    if(mode==='oracle'&&O.qOracle!=null)o.q=O.qOracle+'&flymode=oracle';
    const r=cp.spawnSync(process.execPath,[__filename,JSON.stringify(o)],{encoding:'utf8',maxBuffer:1<<28});
    if(r.status!==0){process.stderr.write(r.stderr);process.exit(1);}
    runs[mode]=JSON.parse(r.stdout.trim().split('\n').pop());
    if(!runs[mode].result){process.stderr.write(mode+': no fly result '+JSON.stringify(runs[mode]).slice(0,2000));process.exit(1);}}
  const a=F.analyse(runs.oracle.result,runs.stream.result),slim=function(x){const r=x.result;return {frames:x.frames,inv:x.inv,errors:x.errors,net:x.net,
    r0:r.r0,r1:r.r1||null,load:r.load,flags:r.flags,pop:r.pop,inject:r.inject,stats:r.stats,fixes:r.fixes};};
  console.log(JSON.stringify({analysis:a,oracle:slim(runs.oracle),stream:slim(runs.stream)}));process.exit(0);}

const COST=Object.assign({uploadMsPerMB:4,renderFixed:3,scissorFixed:0.15,perCall:0.002,texUpload:0.8,decodeFirstDraw:25,meshBuild:0.012,shadow:1.5},O.cost||{});
const NET=Object.assign({base:30,msPerMB:10,texBase:20,decode:15,json:5},O.net||{});
const EXP=Object.assign({0:5,1:25,2:80},O.exp||{});
const P=1000/60,NOW_COST=0.0002;          // a clock read costs 0.2 us, so a busy-wait on the clock ends (injected stall)
let T=0;                                   // virtual clock, ms
const events=[];let evSeq=0;
function at(t,fn){const e={t:t,fn:fn,dead:false,q:evSeq++};let i=events.length;events.push(e);
  while(i>0&&(events[i-1].t>e.t||(events[i-1].t===e.t&&events[i-1].q>e.q))){events[i]=events[i-1];i--;}events[i]=e;return e;}
const flush=function(){return new Promise(function(r){setImmediate(r);});};

// ---- tile tree (Fells, INSTR-5): id, level, error, box (three axes), geometry GPU bytes, wire bytes
const NODES=[['0_-1_-1',0,16,[-247,0,-9,12,26,379],58060,17305],['0_-1_0',0,16,[-256,1,-374,3,24,26],46900,13762],['0_0_-1',0,16,[-4,0,-8,256,24,371],49330,13891],
['0_0_0',0,16,[-1,1,-379,250,24,11],83530,24562],['1_-1_-1',1,2,[-250,0,-11,12,26,379],1167954,290644],['1_-1_0',1,2,[-257,1,-375,3,24,6],1134912,278122],
['1_0_-1',1,2,[-13,0,-10,257,24,375],1164618,273185],['1_0_0',1,2,[-2,1,-379,250,24,6],1348138,320331],['2_-1_-1',2,0,[-148,2,-9,9,20,133],658290,191704],
['2_-1_-2',2,0,[-142,1,124,2,22,269],737652,202707],['2_-1_-3',2,0,[-138,0,239,13,28,377],382638,102531],['2_-1_0',2,0,[-157,2,-130,3,24,20],645908,140518],
['2_-1_1',2,0,[-134,3,-257,1,27,-125],728848,154131],['2_-1_2',2,0,[-132,6,-375,1,24,-253],555652,134176],['2_-2_-1',2,0,[-250,1,-11,-110,15,131],377304,122118],
['2_-2_-2',2,0,[-248,1,122,-110,22,262],298648,118719],['2_-2_-3',2,0,[-246,0,253,-119,26,379],332424,103064],['2_-2_0',2,0,[-253,1,-132,-110,21,27],318762,89010],
['2_-2_1',2,0,[-255,3,-260,-125,24,-115],434264,166235],['2_-2_2',2,0,[-257,4,-373,-124,16,-243],260510,73583],['2_0_-1',2,0,[-1,2,-14,134,19,129],706062,178764],
['2_0_-2',2,0,[-5,0,127,130,18,259],1009890,198180],['2_0_-3',2,0,[-5,0,224,133,20,375],301510,48244],['2_0_0',2,0,[-2,2,-135,139,23,11],610116,159188],
['2_0_1',2,0,[-1,4,-257,132,27,-125],587918,151530],['2_0_2',2,0,[-1,6,-378,131,24,-255],515850,170127],['2_1_-1',2,0,[125,1,-7,252,26,131],565000,165502],
['2_1_-2',2,0,[126,0,124,255,17,266],698196,167418],['2_1_-3',2,0,[122,0,253,257,25,373],363514,80336],['2_1_0',2,0,[111,1,-143,250,23,8],501318,170644],
['2_1_1',2,0,[112,3,-258,248,18,-124],653748,189647],['2_1_2',2,0,[126,7,-380,246,23,-255],551812,196413]];
const KIDS={'0_-1_-1':['1_-1_-1'],'0_-1_0':['1_-1_0'],'0_0_-1':['1_0_-1'],'0_0_0':['1_0_0'],
  '1_-1_-1':['2_-1_-1','2_-1_-2','2_-1_-3','2_-2_-1','2_-2_-2','2_-2_-3'],'1_-1_0':['2_-1_0','2_-1_1','2_-1_2','2_-2_0','2_-2_1','2_-2_2'],
  '1_0_-1':['2_0_-1','2_0_-2','2_0_-3','2_1_-1','2_1_-2','2_1_-3'],'1_0_0':['2_0_0','2_0_1','2_0_2','2_1_0','2_1_1','2_1_2']};
const PARENT={};Object.keys(KIDS).forEach(function(p){KIDS[p].forEach(function(c){PARENT[c]=p;});});
const NMAT=O.nmat||40,byIdx={};          // nmat 208 + maps3: the real Fells library size (208 materials, 3 maps each)
const INDEX={schema:'o3e.web.index',version:1,build:'sim',area:'fellspoint',roots:['0_-1_-1','0_-1_0','0_0_-1','0_0_0'],materials:'materials.json',
  requires:['o3e-tile-o3i@2'],sun:{},attribution:['simulation'],disclaimer:'simulation',
  objects:{format:2,worker:'instr/tile_worker.mjs',tables:'instr/facade_tables.json',tables_sha256:'sim'},
  views:[{name:'Street 1',eye:[223.37,217.41,7.82],target:[183.42,215.34,7.32]},{name:'Far corner',eye:[-200,-330,7],target:[-160,-330,6]},
    {name:'Overview',eye:[300,-100,400],target:[0,0,0]}],
  nodes:NODES.map(function(r,i){const n={id:r[0],lvl:r[1],err:r[2],bbox:r[3],raw:0,bytes:0,children:KIDS[r[0]]||[],geo:{origin:[0,0,0],gpu:r[4]},
    obj:{file:'o/'+r[0]+'.o3i.br',bytes:r[5],raw:r[5]*3,root:r[0]}};if(r[1]===2)n.fac={origin:[0,0,0]};byIdx[r[0]]={lvl:r[1],geo:r[4],fac:r[1]===2?1500000+((i*733)%7)*330000:0,wire:r[5]};return n;})};
const LIB={};for(let i=0;i<NMAT;i++)LIB['m'+i]={roughness:0.8,metalness:0,color:[0.5,0.5,0.5],maps:i%2?(O.maps3?{map:'materials/t'+i+'.webp',normalMap:'materials/n'+i+'.webp',roughnessMap:'materials/r'+i+'.webp'}:{map:'materials/t'+i+'.webp'}):{}};
// mesh descriptors of one tile: sizes follow a fixed pattern around the mean, one large mesh per part
function meshes(total,count,salt,quant){const out=[];let w=[],sum=0;for(let i=0;i<count;i++){const x=i===0?8:1+((i*7+salt)%5)/2;w.push(x);sum+=x;}
  for(let i=0;i<count;i++){const bytes=Math.max(440,Math.round(total*w[i]/sum)),nv=Math.max(3,Math.floor(bytes/22));
    const d={material:'m'+((i*3+salt)%NMAT),lo:[0,0,0],step:0.001,index:new Uint32Array(Math.floor(nv*1.5)),uv:new Uint16Array(nv*2)};
    d.pos=new Uint16Array(nv*4);d.nrm=new Int8Array(nv*4);if(quant)d.uvHalf=false;
    d.bytes=d.index.byteLength+d.uv.byteLength+d.pos.byteLength+d.nrm.byteLength;out.push(d);}
  return out;}
function tileMsg(id,jobId){const b=byIdx[id],salt=NODES.findIndex(function(r){return r[0]===id;});
  return {type:'tile',id:jobId,stats:{},geo:{meshes:meshes(b.geo,b.lvl===2?20:b.lvl===1?14:4,salt,false),stats:{}},
    fac:b.fac?{meshes:meshes(b.fac,70,salt+11,true),stats:{}}:null};}

// ---- globals the reader expects
const G=globalThis;G.window=G;G.self=G;
Object.defineProperty(G,'performance',{value:{now:function(){T+=NOW_COST;return T;},getEntriesByType:function(){return [];},setResourceTimingBufferSize:function(){}},configurable:true,writable:true});
Object.defineProperty(G,'navigator',{value:{userAgent:'o3e-sim',hardwareConcurrency:8,clipboard:null},configurable:true,writable:true});
const THREE=require(THREE_PATH);G.THREE=THREE;
const RealMesh=THREE.Mesh;
THREE.Mesh=class extends RealMesh{constructor(g,m){super(g,m);T+=COST.meshBuild;}};
const SIM={move:null,ctl:null,cam:null,renderer:null,requests:[],aborted:0,texReq:0};
THREE.OrbitControls=class{constructor(cam){this.cam=cam;this.target=new THREE.Vector3();this.enabled=true;SIM.ctl=this;SIM.cam=cam;}
  update(){if(SIM.move)SIM.move(this.cam,this);this.cam.lookAt(this.target);this.cam.updateMatrixWorld();}addEventListener(){}};
THREE.GLTFLoader=class{parse(b,p,ok){ok({scene:new THREE.Group()});}};
THREE.TextureLoader=class{load(url,onLoad){const t=new THREE.Texture();SIM.texReq++;at(T+NET.texBase,function(){t.image={};t.__decodeAtDraw=true;if(onLoad)onLoad(t);});return t;}};
function elem(){return {textContent:'',title:'',style:{display:''},classList:{toggle:function(){}},children:[],appendChild:function(c){this.children.push(c);},onclick:null,
  addEventListener:function(){},getBoundingClientRect:function(){return {left:0,top:0,width:2229,height:984};}};}
const els={};
function fakeCanvas2d(){return {width:1,height:1,getContext:function(){const c=this;return {drawImage:function(){},getImageData:function(x,y,W,H){return {data:pixels(W,H)};}};}};}
G.document={hidden:false,getElementById:function(id){return els[id]||(els[id]=elem());},addEventListener:function(){},
  createElement:function(tag){if(tag==='canvas')return fakeCanvas2d();const e=elem();e.tag=tag;return e;},
  head:{appendChild:function(s){at(T+NET.json,function(){try{vm.runInThisContext(fs.readFileSync(path.join(STATIC,path.basename(s.src)),'utf8'),{filename:s.src});s.onload();}catch(e){s.onerror(e);}});}}};
G.location={search:'?'+(O.q||''),hash:'',href:'http://sim/index.html'};G.history={replaceState:function(){}};
G.innerWidth=2229;G.innerHeight=984;G.devicePixelRatio=1;G.addEventListener=function(){};G.prompt=function(){};
G.requestAnimationFrame=function(cb){SIM.raf=cb;return 1;};
G.setTimeout=function(fn,ms){return at(T+(ms||0),fn);};G.clearTimeout=function(e){if(e&&typeof e==='object')e.dead=true;};
G.createImageBitmap=function(){return new Promise(function(ok){at(T+NET.decode,function(){ok({});});});};
function abortErr(){const e=new Error('aborted');e.name='AbortError';return e;}
const MAGIC=[0x89,0x4f,0x33,0x49,0x0d,0x0a,0x1a,0x0a];
G.fetch=function(url,opt){opt=opt||{};const rec={url:url,t:T,aborted:false};SIM.requests.push(rec);
  return new Promise(function(ok,no){let lat=NET.json,body=null,json=null,m;
    if(/latest\.json$/.test(url))json={build:'sim'};else if(/index\.json$/.test(url))json=INDEX;else if(/materials\.json$/.test(url))json=LIB;
    else if((m=/o\/([0-9_-]+)\.o3i\.br$/.exec(url))){const b=byIdx[m[1]];lat=NET.base+b.wire/1048576*NET.msPerMB;body=new Uint8Array(MAGIC.concat([0,0,0,0,0,0,0,0])).buffer;rec.tile=m[1];}
    else if(/\.webp$/.test(url)){lat=NET.texBase;body=new ArrayBuffer(8);SIM.texReq++;}
    else{at(T+1,function(){ok({ok:false,status:404,body:null,arrayBuffer:async function(){return new ArrayBuffer(0);}});});return;}
    if(json)body=new TextEncoder().encode(JSON.stringify(json)).buffer;
    const ev=at(T+lat,function(){ok({ok:true,status:200,body:null,arrayBuffer:async function(){return body;},blob:async function(){return {};}});});
    if(opt.signal){if(opt.signal.aborted){ev.dead=true;rec.aborted=true;SIM.aborted++;no(abortErr());return;}
      opt.signal.addEventListener('abort',function(){if(ev.dead)return;ev.dead=true;rec.aborted=true;SIM.aborted++;no(abortErr());});}});};
G.Worker=class{constructor(){this.busyUntil=0;this.cancelled=new Set();this.onmessage=null;this.jobs=0;}
  postMessage(m){const w=this;
    if(m.type==='init'){at(T+1,function(){w.onmessage({data:{type:'ready'}});});return;}
    if(m.type==='cancel'){w.cancelled.add(m.id);return;}
    if(m.type!=='tile')return;
    const start=Math.max(T,w.busyUntil);w.busyUntil=start+EXP[byIdx[m.root].lvl];w.jobs++;
    at(w.busyUntil,function(){if(w.cancelled.has(m.id)){w.cancelled.delete(m.id);w.onmessage({data:{type:'cancelled',id:m.id}});return;}
      w.onmessage({data:tileMsg(m.root,m.id)});});}
  terminate(){}};

// ---- fake renderer: uploads on first draw, decode at first draw for image-element textures, fixed frame cost
const MAPK=['map','normalMap','roughnessMap'];
const drawn=[];                 // per render: [tile object id, alpha, tile] of every visible tile object (alpha from the material's own uniform)
function fadeOf(mat){if(mat.__fu===undefined){const sh={uniforms:{},fragmentShader:'void main() {\n}'};if(mat.onBeforeCompile)mat.onBeforeCompile(sh,null);mat.__fu=sh.uniforms.o3eFade||null;
    mat.__patched=sh.fragmentShader.indexOf('o3eFade')>=0;}
  return mat.__fu?Math.min(1,mat.__fu.value):1;}
function gbytes(g){let b=g.index?g.index.array.byteLength:0;for(const k in g.attributes){if(k==='uv2')continue;b+=g.attributes[k].array.byteLength;}return b;}
const inv={hard:[],frames:0,f2:0,f2ids:[],maxStep:0,hardSwaps:0,swLeak:0,alphaMismatch:0,mixedAlpha:0,memNeg:0,overBudgetFrames:0,maxMemMB:0,maxInflight:0,maxRingInflight:0,maxMem3MB:0,missTexRun:0,uploadMaxMsFrame:0,shownFramesMissingTex:0};
function makeRenderer(){const R={domElement:{clientHeight:984,clientWidth:2229,width:2229,height:984,addEventListener:function(){},
    getBoundingClientRect:function(){return {left:0,top:0,width:2229,height:984};},toDataURL:function(){return '';}},
  capabilities:{isWebGL2:true,getMaxAnisotropy:function(){return 8;}},shadowMap:{needsUpdate:false},info:{render:{calls:0,triangles:0},programs:[],memory:{geometries:0,textures:0}},
  _sc:false,setScissorTest:function(b){this._sc=b;},setScissor:function(){},setSize:function(){},getContext:function(){return {getExtension:function(){return null;}};},compile:function(){},
  initTexture:function(t){T+=COST.texUpload;t.__up=true;},
  render:function(scene){const sc=this._sc;T+=sc?COST.scissorFixed:COST.renderFixed;let calls=0,up=0;const per=new Map();
    if(this.shadowMap.needsUpdate){T+=COST.shadow;this.shadowMap.needsUpdate=false;}
    scene.traverseVisible(function(x){if(!x.isMesh)return;calls++;const g=x.geometry;if(!g.__up){g.__up=true;up+=gbytes(g);}
      for(const mk of MAPK){const mp=x.material[mk];if(mp&&!mp.__up){if(mp.__decodeAtDraw){mp.__up=true;T+=COST.decodeFirstDraw;}else if(!sc)R._missTex=true;}}
      if(!sc){let o=x;while(o.parent&&o.parent.parent&&o.parent.parent!==scene)o=o.parent;const a=fadeOf(x.material),e=per.get(o.id);
        if(!e)per.set(o.id,[a,a,o.userData.tile]);else{if(a<e[0])e[0]=a;if(a>e[1])e[1]=a;}}});
    const ms=up/1048576*COST.uploadMsPerMB;T+=ms+calls*COST.perCall;this.info.render.calls=calls;
    if(!sc){drawn.length=0;per.forEach(function(e,id){drawn.push([id,e[0],e[2]]);if(e[1]-e[0]>1e-9)inv.mixedAlpha++;});if(ms>inv.uploadMaxMsFrame)inv.uploadMaxMsFrame=ms;}}};
  SIM.renderer=R;return R;}
// fake pixels for the pop replay: pixel j shows the top tile object (highest id) whose alpha exceeds the pixel's dither value
function pixels(W,H){const n=W*H,d=new Uint8ClampedArray(n*4),ds=drawn.slice().sort(function(a,b){return b[0]-a[0];});
  // R2-4g. Preserve topmost-object order within each root. An unrelated
  // opaque tile can otherwise hide every transition in the simulated picture.
  const bands=O.popRoots?INDEX.roots.map(()=>[]):[ds];
  if(O.popRoots)for(const tile of ds){
    let root=tile[2];
    while(PARENT[root])root=PARENT[root];
    bands[INDEX.roots.indexOf(root)].push(tile);
  }
  for(let j=0;j<n;j++){const band=bands[j%bands.length],dv=(j*0.6180339887)%1;let v=0;for(let k=0;k<band.length;k++)if(dv<band[k][1]){v=40+(band[k][0]*89)%200;break;}d[4*j]=d[4*j+1]=d[4*j+2]=v;d[4*j+3]=255;}
  return d;}
G.O3E_VIEW={renderer:function(){return makeRenderer();},
  scene:function(){return {scene:new THREE.Scene(),sun:{},sunDir:new THREE.Vector3(0.3,0.8,0.5).normalize(),sky:new THREE.Object3D()};},
  material:function(name,r,tex){const m=new THREE.MeshStandardMaterial();m.name=name;if(r.maps&&r.maps.map)m.map=tex(r.maps.map,true);if(r.maps&&r.maps.normalMap)m.normalMap=tex(r.maps.normalMap,false);
    if(r.maps&&r.maps.roughnessMap)m.roughnessMap=tex(r.maps.roughnessMap,false);return m;},
  placeShadow:function(){}};

// ---- invariants checked from outside the reader after every frame (new reader only: needs S.r1.nodes)
let prevN=null;
function related(a,b){for(let p=PARENT[a];p;p=PARENT[p])if(p===b)return true;for(let p=PARENT[b];p;p=PARENT[p])if(p===a)return true;return false;}
function monitor(){const S=G.O3E_STATS;inv.frames++;if(!S||!S.r1||!S.r1.nodes)return;
  const st=S.r1.state(),N=S.r1.nodes(),cur={};
  if(st.mem<0||st.memPend<-1e-6)inv.memNeg++;if(st.budget&&st.mem>st.budget*1.25)inv.overBudgetFrames++;
  if(st.mem/1048576>inv.maxMemMB)inv.maxMemMB=Math.round(st.mem/1048576*100)/100;if(st.inflight>inv.maxInflight)inv.maxInflight=st.inflight;
  if(st.ringInflight>inv.maxRingInflight)inv.maxRingInflight=st.ringInflight;if(st.mem3/1048576>inv.maxMem3MB)inv.maxMem3MB=Math.round(st.mem3/1048576*100)/100;
  const vis=N.filter(function(n){return n[2];});
  for(const n of N){cur[n[0]]=n;if(n[7]>0&&!(n[2]&&n[3]<1))inv.swLeak++;}
  for(const n of vis){
    if(n[3]<1&&n[4]===1){if(!vis.some(function(m){return m!==n&&m[3]>=1&&related(n[0],m[0]);})){inv.f2++;if(inv.f2ids.length<5)inv.f2ids.push([inv.frames,n[0],n[3]]);}}
    if(prevN&&st.teleF!==st.frame){const p=prevN[n[0]];
      if(p&&p[2])inv.maxStep=Math.max(inv.maxStep,Math.abs(n[3]-p[3]));
      else if(n[3]>=1&&Object.keys(prevN).some(function(k){const m=prevN[k];return m[2]&&m[3]>=1&&related(n[0],k);})){inv.hardSwaps++;
        if(inv.hard.length<12)inv.hard.push([inv.frames,'in',n[0],vis.map(function(m){return m[0]+'@'+Math.round(m[3]*100);}).join(' ')]);}}}
  if(prevN&&st.teleF!==st.frame)for(const k in prevN){const p=prevN[k],n=cur[k];          // a tile that vanished: was it still solid over a visible relative?
    if(p[2]&&p[3]>=1&&!n[2]&&vis.some(function(m){return related(k,m[0]);})&&n[1]!==''){inv.hardSwaps++;if(inv.hard.length<12)inv.hard.push([inv.frames,'out',k]);}}
  const a=vis.map(function(n){return Math.round(n[3]*1e6);}).sort(),b=drawn.map(function(x){return Math.round(x[1]*1e6);}).sort();
  if(SIM.sawRender&&JSON.stringify(a)!==JSON.stringify(b))inv.alphaMismatch++;
  if(SIM.renderer&&SIM.renderer._missTex){inv.shownFramesMissingTex++;if(S.fly&&S.fly.phase==='run')inv.missTexRun++;SIM.renderer._missTex=false;}
  if(O.dump&&O.dump.indexOf(inv.frames)>=0)(SIM.trace=SIM.trace||[]).push({frame:inv.frames,n:N.filter(function(n){return n[1]||n[5]>=0;}).map(function(n){return n[0]+':'+(n[1]||'-')+(n[2]?'*'+Math.round(n[3]*100):'')+(n[5]>=0?'c'+n[5]:'');}).join(' ')});
  if(O.trace){const f=S.fly,i=f&&f.t.late.length-1;if(f&&f.phase==='run'&&i>=0&&(i%O.trace===0||(f.t.late[i]>0&&(i===0||!f.t.late[i-1])))){(SIM.trace=SIM.trace||[]).push({i:i,s:f.t.s[i],late:f.t.late[i],
      st:{mem:Math.round(st.mem/1e5)/10,inflight:st.inflight,warmQ:st.warmQ,buildQ:st.buildQ,waitT:st.waitT,speed:Math.round(st.speed),omega:Math.round(st.omega*100)/100},
      n:N.filter(function(n){return n[1]!=='ready'||n[2];}).map(function(n){return n[0]+':'+(n[1]||'-')+(n[2]?'*':'')+(n[5]>=0?'c'+n[5]:'');}).join(' ')});}}
  prevN=cur;}

// ---- scenarios without the fly harness: the camera is moved through the fake orbit control
const L=function(p){return new THREE.Vector3(p[0],p[2],-p[1]);};
function scenario(name){let t0=null;const S=function(){return G.O3E_STATS;};
  if(name==='backforth')return {move:function(cam,ctl){if(t0===null)t0=T;const t=(T-t0)/1000,leg=O.leg||16,u=(t%(2*leg))<leg?(t%(2*leg))/leg:2-(t%(2*leg))/leg,dir=(t%(2*leg))<leg?-1:1,
      x=240-480*u;cam.position.copy(L([x,215,7]));ctl.target.copy(L([x+dir*40,215,6]));},done:function(){return t0!==null&&T-t0>(O.seconds||64)*1000;}};
  if(name==='jitter')return {move:function(cam,ctl){if(t0===null)t0=T;const t=(T-t0)/1000,x=150+40*Math.sin(t*2*Math.PI/(O.period||0.7));   // crosses an L1/L2 boundary back and forth
      cam.position.copy(L([x,215,7]));ctl.target.copy(L([x-40,215,6]));},done:function(){return t0!==null&&T-t0>(O.seconds||12)*1000;}};
  if(name==='teleport'){let phase=0,x=240;const log=[],TT=O.times||[2,6,10];SIM.log=log;
    return {move:function(cam,ctl){if(t0===null)t0=T;const t=(T-t0)/1000;
      if(phase===0){x=240-30*t;cam.position.copy(L([x,215,7]));ctl.target.copy(L([x-40,215,6]));if(t>=TT[0]){phase=1;log.push({at:'before',st:S().r1?S().r1.state():null,r0:Object.assign({},S().r0),aborted:SIM.aborted});
          els.views.children[1].onclick();SIM.teleT=T;}}
      else if(phase===1&&SIM.farMs==null&&T-SIM.teleT>100&&!S().r0.state().pendingNow&&S().r0.state().inflight===0){SIM.farMs=Math.round(T-SIM.teleT);}
      else if(phase===1&&t>=TT[1]){phase=2;log.push({at:'far',st:S().r1?S().r1.state():null,r0:Object.assign({},S().r0),aborted:SIM.aborted,pending:S().r0.state().pendingNow,shown:S().tilesShown,
          nodes:S().r1?S().r1.nodes().filter(function(n){return n[1]==='loading';}).length:null});els.views.children[0].onclick();}
      else if(phase===2&&t>=TT[2]){phase=3;log.push({at:'back',st:S().r1?S().r1.state():null,r0:Object.assign({},S().r0),aborted:SIM.aborted,pending:S().r0.state().pendingNow,shown:S().tilesShown});}},
      done:function(){return phase===3;}};}
  if(name==='reverse')return {move:function(cam,ctl){if(t0===null)t0=T;const t=(T-t0)/1000,v=O.v||60,tr=O.turn||2.2,x=t<tr?240-v*t:240-v*tr+v*(t-tr),dir=t<tr?-1:1;   // west, then straight back east
      cam.position.copy(L([x,215,7]));ctl.target.copy(L([x+dir*40,215,6]));},done:function(){return t0!==null&&T-t0>(O.seconds||6)*1000;}};
  if(name==='static')return {move:null,done:function(){return T>(O.seconds||6)*1000;}};          // the start view, camera at rest
  return {move:null,done:function(){return !!G.__flyResult;}};}

(async function main(){
  const sc=scenario(O.scenario||'fly');SIM.move=sc.move;
  const src=fs.readFileSync(O.reader||path.join(STATIC,'reader.js'),'utf8');
  vm.runInThisContext(src,{filename:'reader.js'});
  await flush();
  let lastV=0,frames=0;const maxFrames=O.maxFrames||40000;let stuck=0;
  while(!sc.done()&&frames<maxFrames){
    let nextV=Math.max(lastV+P,Math.ceil((T-1e-9)/P)*P);
    while(events.length&&events[0].t<=nextV){const e=events.shift();if(e.dead)continue;T=Math.max(T,e.t);e.fn();await flush();nextV=Math.max(nextV,Math.ceil((T-1e-9)/P)*P);}
    T=Math.max(T,nextV);lastV=nextV;const cb=SIM.raf;SIM.raf=null;
    if(cb){const d0=drawn.length;drawn.__seq=(drawn.__seq||0);const before=SIM.renderer?SIM.renderer.info.render.calls:0;SIM.sawRender=false;
      const r=SIM.renderer&&SIM.renderer.render;if(r&&!SIM.wrapped){SIM.wrapped=true;const R=SIM.renderer,orig=R.render;R.render=function(s,c){if(!this._sc)SIM.sawRender=true;return orig.call(this,s,c);};}
      cb(nextV);await flush();frames++;if(SIM.sawRender)monitor();stuck=0;}
    else{await flush();if(!events.length&&++stuck>50)break;}}
  const S=G.O3E_STATS||{},out={fix:S.fix||null,firstTiles:SIM.requests.filter(function(r){return r.tile;}).slice(0,8).map(function(r){return r.tile;}),frames:frames,T:Math.round(T),errors:S.errors||[],inv:inv,net:{requests:SIM.requests.length,tileRequests:SIM.requests.filter(function(r){return r.tile;}).length,
      aborted:SIM.aborted,texRequests:SIM.texReq,tileBytes:SIM.requests.reduce(function(a,r){return a+(r.tile&&!r.aborted?byIdx[r.tile].wire:0);},0)},
    r0:S.r0?Object.assign({},S.r0,{state:undefined}):null,r1:S.r1?Object.assign({},S.r1,{state:undefined,nodes:undefined}):null,
    state:S.r1&&S.r1.state?S.r1.state():null,quiet:S.r0&&S.r0.state?S.r0.state():null,viewCompleteMs:S.viewCompleteMs,tilesShown:S.tilesShown,tilesLoaded:S.tilesLoaded,
    nodes:S.r1&&S.r1.nodes?S.r1.nodes():(S.debugNodes?S.debugNodes():null),log:SIM.log||null,farMs:SIM.farMs==null?null:SIM.farMs,trace:SIM.trace||null,result:G.__flyResult||null,stuck:stuck>50};
  console.log(JSON.stringify(out));process.exit(0);
})().catch(function(e){process.stderr.write(String(e&&e.stack||e)+'\n');process.exit(1);});
