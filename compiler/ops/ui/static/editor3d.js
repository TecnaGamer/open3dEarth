// 3D art editor (EDIT-8 M0/M1, EDIT-9 M2 materials, EDIT-24 layout shell, EDIT-30 core in its own files). Engine-neutral: nothing here
// names a game engine or an engine material. The op log stays the only truth. Three layers of edit are shown, WYSIWYG, all through the SAME
// preview code: SAVED (ops already in the op log), PENDING (this page only) and the compiled release.
// Save sends ONE batch (add + supersede) through /api/batch (all or none). The page never writes a file.
//
// This file is the FACADE + VIEW: it builds the page-global editor object from the core (static/core/*.js, loaded before this file: op
// builders, derived state, the session state machine, the refusal table), the three.js preview, and the shell (rail, panel, bottom bar).
(function(){
'use strict';
const C=globalThis.O3E_CORE;
if(!C||!C.ops||!C.derive||!C.frame||!C.session||!C.refusals||!C.terrain)throw new Error('the editor core (core/*.js) must be loaded before editor3d.js');
const E={};window.O3E_EDITOR=E;E.core=C;
const SNAP_MM=C.ops.SNAP_MM;
let H=null;                    // host hooks from app.js (set in E.init)
const SES=C.session.create(),JOBS=C.session.queue(),TR=C.terrain;
const P={obj:null,feat:null,base:null,handle:null,before:false,drag:null,
  palette:{},checked:null,part:'all',lastMsg:'',compiled:null,compiledRoot:null,job:null,jobFail:null,jobUi:null,lastWall:15,recent:[],chip:null,
  tool:'select',hover:null,hoverText:'',ov:{},frame:null,ground:[],nudge:null,walkOut:false,idx:null};
// E.state stays ONE live object for drivers and app.js; the pending / undo / redo / saves part of it IS the core session
['pending','undo','redo','saves','saving','snapshot'].forEach(function(k){Object.defineProperty(P,k,{enumerable:true,get:function(){return SES[k];},set:function(v){SES[k]=v;}});});
E.state=P;
function clone(o){return JSON.parse(JSON.stringify(o));}
function $(id){return document.getElementById(id);}

// ---------- pure helpers: re-exported from the core (ONE source; tests call them through window.O3E_EDITOR)
['ops','derive','frame'].forEach(function(ns){Object.keys(C[ns]).forEach(function(n){E[n]=C[ns][n];});});

// ---------- scene look (neutral profile: sun azimuth/elevation, exposure; preview only, never written)
E.look={az:215,el:48,exposure:1.0};
function applyLook(){
  const sun=P.sun,L=E.look,az=L.az*Math.PI/180,el=L.el*Math.PI/180,R=900;
  sun.position.set(P.center.x+R*Math.cos(el)*Math.sin(az),P.center.y+R*Math.sin(el),P.center.z+R*Math.cos(el)*Math.cos(az));
  sun.target.position.copy(P.center);sun.target.updateMatrixWorld();P.renderer.toneMappingExposure=L.exposure;}

// ---------- init: called by app.js once the GLB is in the scene
E.init=function(host){
  H=host;const T=THREE;
  P.renderer=host.renderer;P.scene=host.scene;P.cam=host.cam;P.ctl=host.ctl;P.root=host.root;
  const bb=new T.Box3().setFromObject(host.root);P.center=bb.getCenter(new T.Vector3());P.size=bb.getSize(new T.Vector3());
  P.renderer.shadowMap.enabled=true;P.renderer.shadowMap.type=T.PCFSoftShadowMap;
  P.renderer.outputEncoding=T.sRGBEncoding;P.renderer.toneMapping=T.ACESFilmicToneMapping;
  P.sun=host.sun;P.sun.castShadow=true;const sc=P.sun.shadow.camera,R=Math.max(P.size.x,P.size.z)*0.6;
  sc.left=-R;sc.right=R;sc.top=R;sc.bottom=-R;sc.near=10;sc.far=3000;P.sun.shadow.mapSize.set(2048,2048);P.sun.shadow.bias=-0.0004;
  P.scene.add(P.sun.target);applyLook();
  P.env=makeEnv();
  host.root.traverse(function(o){if(o.isMesh){o.castShadow=true;o.receiveShadow=true;}});
  // the handle: a cone above the roof, dragged vertically (push-pull). White with a dark halo: readable on any material, and achromatic.
  P.handle=new T.Mesh(new T.ConeGeometry(1.2,3,16),new T.MeshBasicMaterial({color:0xffffff,depthTest:false}));
  const halo=new T.Mesh(P.handle.geometry,new T.MeshBasicMaterial({color:0x101214,side:T.BackSide,depthTest:false}));halo.scale.setScalar(1.28);halo.renderOrder=9;
  halo.raycast=function(){};halo.userData.isHandle=true;P.handle.add(halo);
  P.handle.renderOrder=10;P.handle.visible=false;P.handle.userData.isHandle=true;P.scene.add(P.handle);
  const dom=P.renderer.domElement;
  dom.addEventListener('pointerdown',onDown);dom.addEventListener('pointermove',function(ev){onMove(ev);onHover(ev);});addEventListener('pointerup',onUp);
  addEventListener('keydown',onKey);addEventListener('keyup',onKeyUp);addEventListener('blur',endNudge);
  // EDIT-30 keyboard path (design A5): the view is ONE tab stop; inside it Tab walks the features and the arrow keys nudge the selected one
  dom.tabIndex=0;dom.setAttribute('role','application');dom.setAttribute('aria-label','3D view. Tab and Shift+Tab walk the features. Arrow keys nudge the selected one, Shift for large steps. Escape twice, then Tab, leaves the view.');
  dom.addEventListener('keydown',onViewKey);dom.addEventListener('blur',function(){P.walkOut=false;endNudge();});
  dom.addEventListener('focus',function(){P.walkOut=false;if(dom.matches(':focus-visible')){P.hoverText='Tab: next feature. Arrow keys: nudge it (Shift = 1 m). Esc twice, then Tab: leave the view';refreshStatus();}});
  COACH=C.session.coach(!!(host.coachStore&&host.coachStore.get()));renderCoach();
  // ground (terrain tiles) for tree moves, and the world -> region frame (least squares over the buildings and trees of the release)
  host.root.traverse(function(o){if(o.userData&&o.userData.class==='terrain')P.ground.push(o);});
  P.frame=fitScene();
  buildPanel();refreshPanel();sculptInit();
  H.api('/api/materials').then(function(j){(j.materials||[]).forEach(function(m){P.palette[m.id]=m;});buildPalette();touchAll();});
  E.syncSaved();touchAll();            // saved ops of the log are shown from the first frame
};
function S3(){return H.S;}
function fitScene(){const pairs=[];
  H.S.feats.forEach(function(f){let r=null;if(f.class==='building'&&f.geom)r=[(f.geom.bbox[0]+f.geom.bbox[2])/2,(f.geom.bbox[1]+f.geom.bbox[3])/2];else if(f.class==='tree'&&f.at)r=f.at;
    if(!r)return;const o=featObject(f);if(!o)return;const b=new THREE.Box3().setFromObject(o);if(b.isEmpty())return;pairs.push({rx:r[0],ry:r[1],wx:(b.min.x+b.max.x)/2,wz:(b.min.z+b.max.z)/2});});
  return E.fitFrame(pairs);}
// saved edits = ops of THIS session's author in the op log (other authors' ops are shown too, through the same function)
E.refresh=function(){touchAll();};
// client pixel position of the centre of a feature (used by the headless driver and tests to aim a pointer at it)
E.screenPos=function(f){const o=featObject(f);if(!o)return null;const b=new THREE.Box3().setFromObject(o),c=b.getCenter(new THREE.Vector3()).project(P.cam);
  const r=P.renderer.domElement.getBoundingClientRect();return {x:r.left+(c.x+1)/2*r.width,y:r.top+(1-c.y)/2*r.height,front:c.z<1};};
// client pixel position of the height handle (headless driver: a real pointer drag starts here), or null when it is not shown
E.handlePos=function(){if(!P.handle||!P.handle.visible)return null;const c=P.handle.position.clone().project(P.cam),r=P.renderer.domElement.getBoundingClientRect();
  return {x:r.left+(c.x+1)/2*r.width,y:r.top+(1-c.y)/2*r.height};};
E.focusOn=function(f,dist){const o=featObject(f);if(!o)return;const c=new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3());
  P.ctl.target.copy(c);P.cam.position.set(c.x-dist*0.35,dist*0.7,c.z+dist*0.7);P.ctl.update();};
function makeEnv(){   // tiny sky-to-ground gradient, only so that metallic palette entries are not black in the preview (display only)
  const faces=[];for(let i=0;i<6;i++){const c=document.createElement('canvas');c.width=c.height=16;const g=c.getContext('2d');
    const gr=g.createLinearGradient(0,0,0,16);gr.addColorStop(0,i===2?'#e8f0f6':i===3?'#7a7466':'#cfdde8');gr.addColorStop(1,i===2?'#e8f0f6':i===3?'#7a7466':'#8a8478');g.fillStyle=gr;g.fillRect(0,0,16,16);faces.push(c);}
  const t=new THREE.CubeTexture(faces);t.encoding=THREE.sRGBEncoding;t.needsUpdate=true;return t;}
E.syncSaved=function(){P.saved=E.entriesFromOps(H.S.ops);P.mine=E.entriesFromOps(H.S.ops,H.S.session.author);};

// ---------- selection and preview
function fk(f){return f.class==='tree'?f.veg_key:f.key;}          // the key ops use for a feature
function isVisible(o){while(o){if(o.visible===false)return false;o=o.parent;}return true;}
// feature id -> its node of the release scene (the FIRST node in scene order, as before; the index is built once: the release scene never changes)
function featObject(f){if(!P.idx){P.idx={};P.root.traverse(function(o){const i=o.userData&&o.userData.feature_id;if(i&&!P.idx[i])P.idx[i]=o;});}return P.idx[f.id]||null;}
function meshesOf(o){const m=[];o.traverse(function(x){if(x.isMesh)m.push(x);});return m;}
function ensureOrig(o){if(!o.userData.o3eOrig){const b=new THREE.Box3().setFromObject(o);o.userData.o3eAnchor={cx:(b.min.x+b.max.x)/2,cz:(b.min.z+b.max.z)/2,minY:b.min.y};}
  if(!o.userData.o3eOrig)o.userData.o3eOrig=meshesOf(o).map(function(m){return {m:m,sx:m.scale.x,sy:m.scale.y,sz:m.scale.z,px:m.position.x,py:m.position.y,pz:m.position.z,mat:m.material,geom:m.geometry};});return o.userData.o3eOrig;}
function resetOrig(o){ensureOrig(o).forEach(function(r){r.m.scale.set(r.sx,r.sy,r.sz);r.m.position.set(r.px,r.py,r.pz);r.m.geometry=r.geom;r.m.material=r.mat;});o.visible=true;o.updateMatrixWorld(true);}
// feature node (class, key) of the picked GLB node -> the editable feature, or null with the reason it is not editable
E.featureOfNode=function(ud){return ud&&ud.feature_id&&H.S.byId[ud.feature_id]||null;};
E.isVisible=function(o){return isVisible(o);};   // EDIT-15 14: picking/selection only ever sees the DISPLAYED root (a hidden compiled or preview root is never hit)
E.notEditableReason=function(cls){const ne=(H&&H.S.session&&H.S.session.not_editable)||{};return ne[cls]||('class '+cls+' is not an editable feature');};
E.onSelect=function(f){
  endNudge();P.hoverText='';                 // a key readout of the feature before is not left standing
  const prevId=P.feat&&P.feat.id;P.feat=null;P.obj=null;P.base=null;P.handle&&(P.handle.visible=false);if(!f||f.id!==prevId)P.lastMsg='';
  if(f&&(f.class==='building'||f.class==='tree'||E.isSurface(f.class))){const o=featObject(f);if(o){P.feat=f;P.obj=o;ensureOrig(o);
    const b=new THREE.Box3().setFromObject(o);P.base={minY:b.min.y,maxY:b.max.y,h:b.max.y-b.min.y,cx:(b.min.x+b.max.x)/2,cz:(b.min.z+b.max.z)/2,
      attr_h_mm:(f.attributes&&f.attributes.roof_mm!==undefined&&f.attributes.base_mm!==undefined)?f.attributes.roof_mm-f.attributes.base_mm:Math.round((b.max.y-b.min.y)*1000)};}}
  syncOverlays();renderPreview();refreshPanel();
};
function effective(key){return P.before?{}:E.mergeEntry(P.saved&&P.saved[key],P.pending[key]);}
function curHeight(){if(!P.feat)return 0;const e=effective(fk(P.feat));if(e.height_mm!==undefined)return e.height_mm;if(e.levels!==undefined)return e.levels*3000;
  if(P.feat.class==='tree')return (P.feat.tree&&P.feat.tree.height_mm)||0;return P.base?P.base.attr_h_mm:0;}
function curEntry(){return P.feat?E.mergeEntry(P.saved&&P.saved[fk(P.feat)],P.pending[fk(P.feat)]):{};}
// split a building mesh into a walls group and a roof group by face normal (roof = faces looking up). Display copy only.
function splitGeometry(geom){
  if(geom.userData&&geom.userData.o3eSplit)return geom;
  const pos=geom.getAttribute('position'),idx=geom.index?Array.from(geom.index.array):Array.from({length:pos.count},function(_,i){return i;});
  const w=[],r=[],a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3(),n=new THREE.Vector3();
  for(let t=0;t<idx.length;t+=3){a.fromBufferAttribute(pos,idx[t]);b.fromBufferAttribute(pos,idx[t+1]);c.fromBufferAttribute(pos,idx[t+2]);
    n.subVectors(c,b).cross(a.clone().sub(b)).normalize();(n.y>0.1?r:w).push(idx[t],idx[t+1],idx[t+2]);}
  const g=geom.clone();g.setIndex(w.concat(r));g.clearGroups();g.addGroup(0,w.length,0);g.addGroup(w.length,r.length,1);
  g.userData={o3eSplit:true};return g;}
function partMaterial(base,part){   // base material + the part's {material,tint_srgb} (+ legacy roof_colour for the roof) -> display material
  const e=part||{};let m=base.clone();
  if(e.material&&P.palette[e.material]){const p=P.palette[e.material],c=E.paletteColour(p,e.tint_srgb);m=new THREE.MeshStandardMaterial({
    metalness:p.pbr.metallic_permille/1000,roughness:p.pbr.roughness_permille/1000,flatShading:!!base.flatShading});m.color.setRGB(c[0],c[1],c[2]);
    if(P.env&&m.metalness>0){m.envMap=P.env;m.envMapIntensity=0.7;}}
  else if(e.tint_srgb&&m.color){const t=E.hexRgb(e.tint_srgb).map(E.srgbToLinear);m.color.setRGB(m.color.r*t[0],m.color.g*t[1],m.color.b*t[2]);}
  return m;}
// ---------- EDIT-12 roofs. The preview is the SERVER's (/api/roof-preview calls the compile's own roof functions), never a JS re-implementation.
E.ROOF_SHAPES=['flat','shed','gable','hip','pyramidal'];
E.ROOF_LABEL={flat:'flat',shed:'shed (one slope)',gable:'gable',hip:'hip',pyramidal:'pyramidal'};
function roofCfg(){return (H.S.session&&H.S.session.roof)||{enabled:false};}
P.roofCache={};P.roofPend={};P.roofInfo={};
function roofKey(f,e){return f.key+'|'+JSON.stringify(e.roofshape)+'|'+(e.height_mm!==undefined?e.height_mm:'')+'|'+(e.levels!==undefined?e.levels:'');}
function roofFetch(f,e){const k=roofKey(f,e);if(P.roofCache[k]||P.roofPend[k])return P.roofCache[k]||null;P.roofPend[k]=1;
  const body={key:f.key,roof:e.roofshape};if(e.height_mm!==undefined)body.height_mm=e.height_mm;if(e.levels!==undefined)body.levels=e.levels;
  H.api('/api/roof-preview',body).then(function(j){delete P.roofPend[k];P.roofCache[k]=j;renderPreview();refreshPanel();}).catch(function(){delete P.roofPend[k];});return null;}
function showRoof(f,o,orig,e,bb){const j=roofFetch(f,e);P.roofInfo[f.key]=j;if(!j||j.status!=='roof'||!P.frame||!f.geom)return;
  const b=f.geom.bbox,cx=(b[0]+b[2])/2,cy=(b[1]+b[3])/2,cw=[(bb.min.x+bb.max.x)/2,(bb.min.z+bb.max.z)/2],pos=new Float32Array(j.V.length*3);
  j.V.forEach(function(v,i){const d=E.regionToWorldDelta(P.frame,v[0]-cx,v[1]-cy);pos[3*i]=cw[0]+d[0];pos[3*i+1]=bb.min.y+v[2]/1000;pos[3*i+2]=cw[1]+d[1];});
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pos,3));g.setIndex(j.T.reduce(function(a,t){return a.concat(t);},[]));g.computeVertexNormals();
  orig.forEach(function(r,i){if(i>0){r.m.visible=false;return;}r.m.visible=true;r.m.scale.set(1,1,1);r.m.position.set(0,0,0);r.m.geometry=splitGeometry(g);
    const base=r.mat&&r.mat.isMeshStandardMaterial?r.mat:null;if(base){const roofPart=Object.assign({},e.roof);if(e.roof_colour&&!roofPart.material&&!roofPart.tint_srgb)roofPart.colour=e.roof_colour;
      let rm=Object.keys(roofPart).length?partMaterial(base,roofPart):base;if(roofPart.colour&&!roofPart.material){const c=E.hexRgb(roofPart.colour).map(E.srgbToLinear);rm=base.clone();rm.color.setRGB(c[0],c[1],c[2]);}
      r.m.material=[e.walls&&Object.keys(e.walls).length?partMaterial(base,e.walls):base,rm];}});}
E.setRoofShape=function(shape){if(!P.feat||P.feat.class!=='building'||!roofCfg().enabled)return;commit(function(){const cur=curEntry().roofshape||{};pe().roofshape=E.roofClean(Object.assign({},cur,{shape:shape}));});};
E.setRoofField=function(field,v){if(!P.feat||P.feat.class!=='building'||!roofCfg().enabled)return;
  if(typeof v!=='number'||!isFinite(v)){P.lastMsg='Roof '+field+': enter a number (empty or invalid input ignored).';refreshPanel();return;}commit(function(){const cur=Object.assign({shape:'gable'},curEntry().roofshape||{});
  if(field==='pitch_deg'){delete cur.height_mm;cur.pitch_deg=v;}else if(field==='height_mm'){delete cur.pitch_deg;cur.height_mm=v;}else cur[field]=v;pe().roofshape=E.roofClean(cur);});};
E.rotateRoof=function(d){const cur=curEntry().roofshape||{shape:'gable'};E.setRoofField('orientation_deg',(cur.orientation_deg||0)+d);};
function roofText(e){const r=e.roofshape;if(!r)return 'release';const j=P.roofInfo[P.feat&&P.feat.key];return r.shape+(r.pitch_deg!==undefined?' '+r.pitch_deg+' deg':'')+(r.height_mm!==undefined?' rise '+r.height_mm+' mm':'')+(r.orientation_deg!==undefined?' dir '+r.orientation_deg+' deg':'')+
  (j&&j.status==='flat'?' -> FLAT: '+j.reason:'')+(j&&j.status==='error'?' -> '+j.reason:'');}
// apply the EFFECTIVE edit (saved + pending) of ONE building to its display copy (never touches the release or the op log)
function showBuilding(f){
  const o=featObject(f);if(!o)return;const orig=ensureOrig(o),e=effective(f.key);
  orig.forEach(function(r){r.m.scale.set(r.sx,r.sy,r.sz);r.m.position.set(r.px,r.py,r.pz);r.m.visible=true;r.m.geometry=r.geom;r.m.material=r.mat;});
  const bb=new THREE.Box3().setFromObject(o),minY=bb.min.y,maxY=bb.max.y;
  let k=1;if(e.height_mm!==undefined||e.levels!==undefined){const h0=(f.attributes&&f.attributes.roof_mm!==undefined)?f.attributes.roof_mm-f.attributes.base_mm:(maxY-minY)*1000;
    const h1=e.height_mm!==undefined?e.height_mm:e.levels*3000;k=Math.max(0.01,h1/Math.max(1,h0));}
  orig.forEach(function(r){r.m.scale.y=r.sy*k;r.m.position.y=minY+(r.py-minY)*k;});   // scale about the wall base, LoD1 flat roof rule
  const wallsEdit=e.walls&&Object.keys(e.walls).length,roofPart=Object.assign({},e.roof);
  if(e.roof_colour&&!roofPart.material&&!roofPart.tint_srgb)roofPart.colour=e.roof_colour;      // material.set wins over the legacy roof_colour
  const roofEdit=Object.keys(roofPart).length;
  if(wallsEdit||roofEdit)orig.forEach(function(r){const base=r.mat&&r.mat.isMeshStandardMaterial?r.mat:null;if(!base)return;
    r.m.geometry=splitGeometry(r.geom);
    const wm=wallsEdit?partMaterial(base,e.walls):base;let rm=roofEdit?partMaterial(base,roofPart):base;
    if(roofPart.colour&&!roofPart.material){const c=E.hexRgb(roofPart.colour).map(E.srgbToLinear);rm=base.clone();rm.color.setRGB(c[0],c[1],c[2]);}
    r.m.material=[wm,rm];});
  if(e.roofshape&&roofCfg().enabled)showRoof(f,o,orig,e,bb);
  o.updateMatrixWorld(true);
}
// a road / footway / water / ground tile: ONE surface; only its material and tint can change (never its shape)
function showSurface(f){
  const o=featObject(f);if(!o)return;const orig=ensureOrig(o),e=effective(f.key),p=e.walls&&Object.keys(e.walls).length?e.walls:null;
  orig.forEach(function(r){r.m.material=(p&&r.mat&&r.mat.isMeshStandardMaterial)?partMaterial(r.mat,p):r.mat;});}
// ground height under a world point (terrain tiles of the release), or null
function groundAt(x,z){if(!P.ground.length)return null;const r=new THREE.Raycaster(new THREE.Vector3(x,P.center.y+P.size.y+5000,z),new THREE.Vector3(0,-1,0));
  const h=r.intersectObjects(P.ground,true)[0];return h?h.point.y:null;}
// a tree: moved on the ground, resized about its trunk base, or hidden (deleted). Display copy only.
function showTree(f){
  const o=featObject(f);if(!o)return;const orig=ensureOrig(o);resetOrig(o);const e=effective(fk(f));
  if(e.del){o.visible=false;return;}
  const a=o.userData.o3eAnchor;
  const h0=(f.tree&&f.tree.height_mm)||1;
  const ky=e.height_mm!==undefined?Math.max(0.05,e.height_mm/h0):1,kx=1;   // the release GLB draws a TRUNK PROXY only: height scales it, the crown has nothing to scale (it shows after a compile)
  let dx=0,dz=0,dy=0;
  if(e.at&&f.at&&P.frame){const w=E.regionToWorldDelta(P.frame,e.at[0]-f.at[0],e.at[1]-f.at[1]);dx=w[0];dz=w[1];
    const g1=groundAt(a.cx+dx,a.cz+dz),g0=groundAt(a.cx,a.cz);if(g1!==null&&g0!==null)dy=g1-g0;}
  orig.forEach(function(r){r.m.scale.set(r.sx*kx,r.sy*ky,r.sz*kx);
    r.m.position.set(a.cx+kx*(r.px-a.cx)+dx,a.minY+ky*(r.py-a.minY)+dy,a.cz+kx*(r.pz-a.cz)+dz);});
  o.updateMatrixWorld(true);}
function featuresWithEdits(){const ks={};Object.keys(P.saved||{}).forEach(function(k){ks[k]=1;});Object.keys(P.pending).forEach(function(k){ks[k]=1;});return ks;}
function renderPreview(){
  const ks=featuresWithEdits();
  H.S.feats.forEach(function(f){const c=f.class;if(c!=='building'&&c!=='tree'&&!E.isSurface(c))return;const o=featObject(f);if(!o)return;
    if(!(ks[fk(f)]||o.userData.o3eOrig))return;if(c==='building')showBuilding(f);else if(c==='tree')showTree(f);else showSurface(f);});
  sculptSync();placeHandle();syncOverlays();
}
// the height handle belongs to Select (EDIT-24: Height folded into Select; 'height' stays as an alias tool for one release)
function handleTool(){return P.tool==='select'||P.tool==='height';}
function treeTool(){return P.tool==='select'||P.tool==='tree';}
function placeHandle(){
  if(!P.feat||!P.obj||P.feat.class!=='building'||!handleTool()){P.handle.visible=false;return;}
  const bb=new THREE.Box3().setFromObject(P.obj);P.handle.position.set(P.base.cx,bb.max.y+2.2,P.base.cz);
  const s=Math.max(1,P.cam.position.distanceTo(P.handle.position)/120);P.handle.scale.setScalar(s);P.handle.visible=!P.before;}
// ---------- hover and selection highlight: translucent copies of the feature's own meshes (never part of picking). White only:
// every saturated colour on this page means a state, and the scene owns the rest.
const OV={hover:{color:0xffffff,opacity:0.2},sel:{color:0xffffff,opacity:0.42}};
const EDGE=new WeakMap();
function edgesOf(geom){let e=EDGE.get(geom);if(!e){e=new THREE.EdgesGeometry(geom,30);EDGE.set(geom,e);}return e;}
function overlayFor(kind,obj){
  if(P.ov[kind]){P.scene.remove(P.ov[kind]);P.ov[kind]=null;}
  if(!obj||!isVisible(obj))return;obj.updateMatrixWorld(true);const g=new THREE.Group();g.userData.isHandle=true;
  meshesOf(obj).forEach(function(m){const c=new THREE.Mesh(m.geometry,new THREE.MeshBasicMaterial({color:OV[kind].color,transparent:true,opacity:OV[kind].opacity,
    side:THREE.DoubleSide,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));
    c.matrixAutoUpdate=false;c.matrix.copy(m.matrixWorld);c.matrixWorld.copy(m.matrixWorld);c.raycast=function(){};c.userData.isHandle=true;g.add(c);
    // the selection also gets dark edges: a white fill alone is invisible on a pale material, dark edges alone on a dark one
    if(kind==='sel'&&P.feat&&(P.feat.class==='building'||P.feat.class==='tree')){const l=new THREE.LineSegments(edgesOf(m.geometry),new THREE.LineBasicMaterial({color:0x101214,depthTest:false,transparent:true,opacity:0.85}));
      l.matrixAutoUpdate=false;l.matrix.copy(m.matrixWorld);l.matrixWorld.copy(m.matrixWorld);l.raycast=function(){};l.userData.isHandle=true;l.renderOrder=8;g.add(l);}});
  g.raycast=function(){};P.scene.add(g);P.ov[kind]=g;}
function syncOverlays(){if(!P.scene)return;overlayFor('sel',P.feat&&!P.before?P.obj:null);
  const h=P.hover&&(!P.feat||P.hover.id!==P.feat.id)?featObject(P.hover):null;overlayFor('hover',h);}
function nodeAt(ev){setRay(ev);const hits=ray.intersectObjects(P.root.children,true).filter(function(x){return !x.object.userData.isHandle&&isVisible(x.object);});
  for(let i=0;i<hits.length;i++){let o=hits[i].object;while(o&&!(o.userData&&o.userData.feature_id))o=o.parent;if(o)return {node:o,point:hits[i].point};}return null;}
let hoverBusy=false;
function onHover(ev){if(P.tool==='sculpt'){sculptHover(ev);return;}if(S3().tab!=='3d'||P.drag||hoverBusy||showCompiled())return;hoverBusy=true;
  requestAnimationFrame(function(){hoverBusy=false;const h=nodeAt(ev);let f=null,txt='';
    if(h){f=E.featureOfNode(h.node.userData);const u=h.node.userData;txt=f?(f.class+' '+fk(f)+(P.feat&&P.feat.id===f.id?' (selected)':' - click to select')):(u.class+' '+(u.key||'')+' - not editable: '+E.notEditableReason(u.class));}
    const id=f?f.id:null;if((P.hover&&P.hover.id)!==id){P.hover=f;syncOverlays();}P.hoverText=txt;refreshStatus();});}
// ---------- tools (EDIT-11, EDIT-24): ONE active tool. The rail shows Select and Paint; Height and Move tree are handles of Select and stay
// as alias tools (keys H and T, E.setTool) for one release.
E.TOOLS=[['select','Select','V','click a feature to select it; drag its white handle'],['height','Height','H','drag the white cone, or use the buttons'],
  ['tree','Move tree','T','drag the selected tree on the ground; resize or delete it'],['material','Material','M','pick a palette material and a tint'],
  ['sculpt','Sculpt ground','B','drag on the ground to raise, lower, flatten or smooth it']];
// the rail of the approved layout: [id, key, name, icon path, tool or null]. A tool whose gesture is not built yet is shown switched off.
const RAIL=[['select','V','Select and shape','M5 3l12 6-5 2 4 7-2 1-4-7-4 4z','select'],
  ['sculpt','B','Sculpt ground','M3 17c3-8 6-8 9 0M12 17c2-5 4-5 6 0M3 20h18','sculpt'],
  ['zone','Z','Draw a zone','M5 6l9-2 6 7-5 9-10-3z',null],
  ['material','M','Paint materials','M4 20l5-1 10-10-4-4L5 15zM13 7l4 4','material'],
  ['place','P','Place a tree (opens the plan view)','M12 21v-6M12 3l5 7h-3l4 6H6l4-6H7z','place']];
E.setTool=function(t){if(!E.TOOLS.some(function(x){return x[0]===t;}))return;
  if(t==='sculpt'){const a=sculptAvail();if(!a.ok){P.lastMsg=a.text;P.hoverText=a.text;const tb=$('tabi-terrain');if(tb)tb.click();refreshPanel();return;}}   // off, with the reason in plain words; never hidden
  const was=P.tool;P.tool=t;if(P.drag)cancelDrag();if(t==='sculpt'&&was!=='sculpt'){P.hoverText='';if(P.feat)H.select(null);const tb=$('tabi-terrain');if(tb)tb.click();}
  sculptShow();placeHandle();refreshPanel();};
function toolHint(){const f=P.feat,t=P.tool;
  if(t==='sculpt')return 'Drag on the ground to '+SC.brush.mode+'. Alt+drag turns the view. [ and ] change the radius, 1 to 4 the mode';
  if(t==='material')return !f?'Paint: select a building, road, footway, water or ground tile first':f.class==='tree'?'Trees have no material':'Paint: pick a material and a tint in the panel';
  if(!f)return 'Click a building, tree, road, footway, water or ground tile';
  if(f.class==='building')return 'Drag the white cone, or press the up and down arrow keys, to change the height (Shift = 1 m steps)';
  if(f.class==='tree')return 'Drag the tree on the ground, or press the arrow keys, to move it; Del removes it';
  return 'This '+f.class+' keeps its shape; press M to paint its material';}
function refreshStatus(){const e=$('ed-status');if(!e)return;e.textContent=P.hoverText||toolHint();}
function isTyping(ev){const t=ev.target;return t&&(t.tagName==='INPUT'&&t.type!=='color'&&t.type!=='range'||t.tagName==='TEXTAREA'||t.tagName==='SELECT');}
// ---------- keyboard (EDIT-30): feature walk by Tab inside the view, nudge by arrow keys. One HOLD of an arrow key is one gesture (one undo
// step, one timeline chip), exactly as one drag is; it ends on key up, on any other key, on a pointer press and when the view loses focus.
const ARROW={ArrowUp:[0,1],ArrowDown:[0,-1],ArrowLeft:[-1,0],ArrowRight:[1,0]};
function viewHasKeys(){const a=document.activeElement;return !a||a===document.body||a===P.renderer.domElement;}
function walkList(){return C.derive.walkOrder(H.S.feats).filter(function(f){return !!featObject(f);});}
// bring a feature the keyboard selected into the picture: the orbit target moves to it, the viewing direction and distance stay
function reveal(f){const p=E.screenPos(f),r=P.renderer.domElement.getBoundingClientRect();
  if(p&&p.front&&p.x>r.left+40&&p.x<r.right-40&&p.y>r.top+40&&p.y<r.bottom-40)return;
  const o=featObject(f);if(!o)return;const c=new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()),off=P.cam.position.clone().sub(P.ctl.target);
  P.ctl.target.copy(c);P.cam.position.copy(c).add(off);P.ctl.update();placeHandle();}
function onViewKey(ev){if(ev.key!=='Tab'||ev.ctrlKey||ev.metaKey||ev.altKey||P.drag)return;
  if(P.walkOut)return;                                 // Esc with nothing selected: the next Tab leaves the view (never a keyboard trap)
  const next=C.derive.walkNext(walkList(),P.feat?P.feat.id:null,ev.shiftKey?-1:1);
  if(!next)return;                                     // past the last (or before the first) feature: focus moves on to the next control
  ev.preventDefault();H.select(next);reveal(next);P.hoverText=next.class+' '+fk(next)+' selected';refreshStatus();}
function beginNudge(){if(P.nudge)return true;if(strokesFirst())return false;if(!SES.beginGesture())return false;P.nudge={moved:false};return true;}
function endNudge(){if(!P.nudge)return;const m=P.nudge.moved;P.nudge=null;SES.endGesture(m);touchAll();if(m)coach('change');}
function cancelNudge(){if(!P.nudge)return;P.nudge=null;SES.cancelGesture();touchAll();}
function nudge(a,large){const f=P.feat;if(!f||P.drag||P.saving||P.before)return false;
  if(f.class==='building'){if(!a[1])return false;if(!beginNudge())return true;
    const v=E.nudgeHeight(curHeight(),a[1],large),e=pe();if(e.height_mm!==v||e.levels!==undefined){delete e.levels;e.height_mm=v;P.nudge.moved=true;}
    applyView();showBuilding(f);placeHandle();syncOverlays();P.hoverText='height '+metres(v)+' ('+E.levelsFromHeight(v)+' storeys)';refreshPanel();return true;}
  if(f.class==='tree'&&P.frame&&f.at){if(!beginNudge())return true;
    // screen-up and screen-right on the ground, then the nearer region axis: one key press moves exactly one grid step along one axis
    const t=P.cam.getWorldDirection(new THREE.Vector3()),n=Math.hypot(t.x,t.z)||1,d=E.worldToRegionDelta(P.frame,(a[1]*t.x-a[0]*t.z)/n,(a[1]*t.z+a[0]*t.x)/n);
    const axis=Math.abs(d[0])>=Math.abs(d[1])?0:1,k=fk(f),sv=(P.saved&&P.saved[k]&&P.saved[k].at)||f.at,at=E.nudgeAt(curEntry().at||f.at,axis,d[axis],large,H.S.session.bbox_mm),e=pe();
    const was=JSON.stringify(e.at);if(at[0]===sv[0]&&at[1]===sv[1])delete e.at;else e.at=at;if(JSON.stringify(e.at)!==was)P.nudge.moved=true;
    if(!Object.keys(e).length)delete P.pending[k];
    applyView();showTree(f);syncOverlays();P.hoverText='tree moved to '+metres(at[0])+' east, '+metres(at[1])+' north';refreshPanel();return true;}
  return false;}
function onKey(ev){if(S3().tab!=='3d')return;const k=ev.key;
  if(k==='Escape'&&P.nudge){cancelNudge();ev.preventDefault();return;}
  if(!ARROW[k]&&k!=='Shift')endNudge();
  const z=(k==='z'||k==='Z')&&(ev.ctrlKey||ev.metaKey);
  if(z&&!ev.shiftKey){ev.preventDefault();E.undo();return;}if(z||((k==='y')&&ev.ctrlKey)){ev.preventDefault();E.redo();return;}
  if((k==='s'||k==='S')&&(ev.ctrlKey||ev.metaKey)){ev.preventDefault();E.save();return;}
  if(isTyping(ev)||ev.ctrlKey||ev.metaKey||ev.altKey)return;
  if(ARROW[k]){if(viewHasKeys()&&nudge(ARROW[k],ev.shiftKey))ev.preventDefault();return;}
  if(k==='Escape'){if(P.drag)cancelDrag();else if(P.chip!==null){P.chip=null;refreshPanel();}else if(P.feat)H.select(null);
    else{E.setTool('select');if(document.activeElement===P.renderer.domElement){P.walkOut=true;P.hoverText='Tab now leaves the view';refreshStatus();}}ev.preventDefault();return;}
  if(k==='Delete'||k==='Backspace'){ev.preventDefault();E.deleteSelected();return;}
  if(k==='\\'){if(!P.before&&!ev.repeat){P.heldBefore=true;E.toggleBefore();}return;}
  if(String(k).toLowerCase()==='p'){if(H.place)H.place();return;}
  if(P.tool==='sculpt'&&sculptKey(k)){ev.preventDefault();return;}
  const t={v:'select',h:'height',t:'tree',m:'material',b:'sculpt'}[String(k).toLowerCase()];if(t)E.setTool(t);}
function onKeyUp(ev){if(ARROW[ev.key])endNudge();if(ev.key==='\\'&&P.heldBefore){P.heldBefore=false;if(P.before)E.toggleBefore();}}
function cancelDrag(){if(!P.drag)return;SES.cancelGesture();P.drag=null;P.ctl.enabled=true;P.dragMoved=true;tag(null);renderPreview();refreshPanel();}   // dragMoved stays set: the click that ends the cancelled drag must not select what is under the pointer
// ---------- history: PENDING edits only, kept by the core session. One gesture = one undo entry.
// Undo/Redo never touch the op log. "Undo last save" is the explicit, separate way back from a save (below).
function commit(mutator){endNudge();if(strokesFirst())return false;if(!SES.commit(mutator)){P.lastMsg='A save is in progress; try again in a moment.';refreshPanel();return false;}P.hoverText='';touchAll();coach('change');return true;}   // touchAll, not only the preview: the first change after Final must put the preview root back on screen
E.undo=function(){endNudge();P.hoverText='';if(!SES.undoStep()){if(!P.undo.length&&!SES.saving){P.lastMsg='Nothing pending to undo. Saved changes are taken back from the timeline.';refreshPanel();}return;}touchAll();};
E.redo=function(){endNudge();P.hoverText='';if(!SES.redoStep())return;touchAll();};
function showCompiled(){return !!(P.compiledRoot&&P.compiled&&P.compiled.sha===H.S.sha&&!Object.keys(P.pending).length&&!P.before);}
function applyView(){const c=showCompiled();if(P.compiledRoot)P.compiledRoot.visible=c;P.root.visible=!c;
  if(P.ov.sel)P.ov.sel.visible=!c;if(P.ov.hover)P.ov.hover.visible=!c;}
// applyView FIRST: which root is displayed decides what the overlays may copy (a hidden root gets no highlight)
function touchAll(){applyView();renderPreview();refreshPanel();}
function pe(){return P.pending[fk(P.feat)]=P.pending[fk(P.feat)]||{};}
E.setHeight=function(mm){if(!P.feat||P.feat.class!=='building')return;commit(function(){const e=pe();delete e.levels;e.height_mm=E.clampHeight(mm);});};
E.stepLevels=function(d){if(!P.feat||P.feat.class!=='building')return;commit(function(){const e=pe();
  const cur=typeof e.levels==='number'?e.levels:E.levelsFromHeight(curHeight());delete e.height_mm;e.levels=Math.max(1,Math.min(200,cur+d));});};
E.setRoof=function(c){if(!P.feat||P.feat.class!=='building')return;commit(function(){pe().roof_colour=c.toLowerCase();});};
// material.set: buildings take part 'walls' | 'roof' | 'all'; a surface (road, footway, water, ground tile) is always 'all'. null clears one field.
E.setMaterial=function(part,fields){if(!P.feat||P.feat.class==='tree')return;if(P.feat.class!=='building')part='all';
  if(commit(function(){const e=pe();
  (part==='all'?['walls','roof']:[part]).forEach(function(p){e[p]=Object.assign({},e[p]);Object.keys(fields).forEach(function(k){e[p][k]=fields[k];});
    if(!Object.keys(e[p]).length)delete e[p];});})&&fields.material)coach('paint');};
// trees: size (tree.set), delete (tree.delete); the move is a ground drag (tree.move)
E.stepTree=function(field,d){if(!P.feat||P.feat.class!=='tree')return;commit(function(){const e=pe(),cur=curEntry(),t=P.feat.tree||{};
  const c=E.clampTree(cur.height_mm!==undefined?cur.height_mm:t.height_mm,cur.crown_diameter_mm!==undefined?cur.crown_diameter_mm:t.crown_diameter_mm);
  c[field]+=d;const k=E.clampTree(c.height_mm,c.crown_diameter_mm);e.height_mm=k.height_mm;e.crown_diameter_mm=k.crown_diameter_mm;});};
E.deleteSelected=function(){if(!P.feat){P.lastMsg='Nothing selected.';refreshPanel();return;}
  if(P.feat.class!=='tree'){P.lastMsg='Only trees can be deleted. A '+P.feat.class+' cannot be removed (its geometry comes from the source data).';refreshPanel();return;}
  commit(function(){pe().del=true;});};
E.clearOne=function(){if(!P.feat)return;commit(function(){delete P.pending[fk(P.feat)];});};
E.toggleBefore=function(){endNudge();P.before=!P.before;touchAll();};
// ---------- revert (EDIT-30): take ONE saved change back, whichever it is. It becomes a PENDING change (one undo step, one chip); nothing is
// written before the next save, which goes through the ordinary planner and the ONE batch write. The saved chip stays until then.
E.revert=function(id){
  const o=(H.S.ops||[]).filter(function(x){return x.id===id;})[0];
  if(!o||!E.canRevert(o,H.S.session.author)||!H.byKey()[o.target.key]){P.lastMsg='This change cannot be reverted from here.';refreshPanel();return false;}
  const k=o.target.key,next=E.applyPatch(P.pending[k],E.revertPatch(o,H.S.ops));
  if(JSON.stringify(next)===JSON.stringify(P.pending[k]||null)){P.lastMsg='That revert is already pending. Save to write it.';refreshPanel();return false;}
  P.chip=null;if(!commit(function(p){p[k]=next;}))return false;
  P.lastMsg='Revert is pending: Save writes it, Undo takes it back.';refreshPanel();return true;};
// ---------- drags: the height handle (vertical push-pull on a camera-facing plane) and a tree on the ground
const ray=new THREE.Raycaster(),ndc=new THREE.Vector2();
function setRay(ev){const r=P.renderer.domElement.getBoundingClientRect();ndc.set((ev.clientX-r.left)/r.width*2-1,-((ev.clientY-r.top)/r.height)*2+1);ray.setFromCamera(ndc,P.cam);}
function planeY(ev){   // y of the point on the camera-facing vertical plane through the handle
  setRay(ev);const n=new THREE.Vector3(P.cam.position.x-P.drag.p0.x,0,P.cam.position.z-P.drag.p0.z).normalize();
  const pl=new THREE.Plane().setFromNormalAndCoplanarPoint(n,P.drag.p0),hit=new THREE.Vector3();return ray.ray.intersectPlane(pl,hit)?hit.y:null;}
function groundPoint(ev,y0){setRay(ev);const h=P.ground.length?ray.intersectObjects(P.ground,true)[0]:null;if(h)return h.point.clone();
  const hit=new THREE.Vector3();return ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,1,0),-y0),hit)?hit:null;}
// the number tag at the pointer while a handle is dragged
function tag(text,ev){const t=$('ed-tag');if(!t)return;if(!text){t.hidden=true;return;}const r=$('stage').getBoundingClientRect();
  t.textContent=text;t.style.left=(ev.clientX-r.left+16)+'px';t.style.top=(ev.clientY-r.top-10)+'px';t.hidden=false;}
function metres(mm){return (mm/1000).toFixed(1)+' m';}
function onDown(ev){
  endNudge();
  if(S3().tab!=='3d'||ev.button!==0||P.saving)return;
  if(P.tool==='sculpt'){sculptDown(ev);return;}
  if(P.handle&&P.handle.visible){setRay(ev);
    if(ray.intersectObject(P.handle,false).length){if(strokesFirst()||!SES.beginGesture())return;P.drag={kind:'height',p0:P.handle.position.clone(),y0:null,h0:curHeight(),start:null};
      P.drag.y0=planeY(ev);P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.dragMoved=false;return;}}
  if(treeTool()&&P.feat&&P.feat.class==='tree'&&P.obj&&!P.before&&!showCompiled()&&P.frame){setRay(ev);
    const o=P.obj;if(o.visible!==false&&ray.intersectObject(o,true).length){const a=o.userData.o3eAnchor;const g=groundPoint(ev,a.minY);
      if(!g)return;if(strokesFirst()||!SES.beginGesture())return;const e=curEntry();P.drag={kind:'tree',g0:g,at0:(e.at||P.feat.at).slice()};
      P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.dragMoved=false;}}}
function onMove(ev){
  if(!P.drag)return;
  if(P.drag.kind==='sculpt'){sculptMove(ev);return;}
  if(P.drag.kind==='height'){const y=planeY(ev);if(y===null)return;
    const dmm=(y-P.drag.y0)*1000,v=E.clampHeight(E.snap(P.drag.h0+dmm,ev.shiftKey?1000:SNAP_MM));
    const e=pe();delete e.levels;e.height_mm=v;P.dragMoved=true;applyView();showBuilding(P.feat);placeHandle();syncOverlays();refreshPanel();
    tag('height '+metres(P.drag.h0)+' to '+metres(v)+' ('+E.levelsFromHeight(v)+' storeys)',ev);return;}
  const a=P.obj.userData.o3eAnchor,g=groundPoint(ev,a?a.minY:0);if(!g)return;
  const d=E.worldToRegionDelta(P.frame,g.x-P.drag.g0.x,g.z-P.drag.g0.z),bb=H.S.session.bbox_mm;
  const at=[Math.max(bb[0]+1000,Math.min(bb[2]-1000,E.snap(P.drag.at0[0]+d[0],SNAP_MM))),Math.max(bb[1]+1000,Math.min(bb[3]-1000,E.snap(P.drag.at0[1]+d[1],SNAP_MM)))];
  const e=pe();if(at[0]===P.feat.at[0]&&at[1]===P.feat.at[1])delete e.at;else e.at=at;P.dragMoved=true;showTree(P.feat);syncOverlays();refreshPanel();}
function onUp(){
  if(!P.drag)return;
  if(P.drag.kind==='sculpt'){sculptUp();return;}P.drag=null;P.ctl.enabled=true;tag(null);
  SES.endGesture(!!P.dragMoved);
  touchAll();if(P.dragMoved)coach('change');}
// ---------- shell (EDIT-24): bottom bar (undo, timeline, compile job, state counters, the one primary button), truth badge in the view,
// tool rail, contextual Inspect panel. LAYOUT RULE (EDIT-9 A4): every block has a reserved size, so nothing moves when state changes.
function add(t,a,k,fn){const e=document.createElement(t);Object.keys(a||{}).forEach(function(n){if(n==='text')e.textContent=a[n];else e.setAttribute(n,a[n]);});(k||[]).forEach(function(c){e.appendChild(c);});if(fn)fn(e);return e;}
function dot(state){return add('i',{class:'dot '+state});}
function buildPanel(){
  const L=E.look;
  // bottom bar: fixed, always the same controls in the same order
  const host=$('ed-top');host.innerHTML='';host.hidden=false;
  const bar=add('div',{class:'bar',id:'ed-bar'});
  bar.appendChild(add('button',{id:'ed-undo',text:'Undo',title:'Undo the last pending change (Ctrl+Z)'},[],function(b){b.onclick=E.undo;}));
  bar.appendChild(add('button',{id:'ed-redo',text:'Redo',title:'Redo (Ctrl+Shift+Z)'},[],function(b){b.onclick=E.redo;}));
  host.appendChild(bar);
  const act=$('ed-act');act.innerHTML='';
  act.appendChild(add('button',{id:'ed-save',class:'primary',text:'Save changes',title:'Write the pending changes to the change log; the compile then starts by itself (Ctrl+S)'},[],function(b){b.onclick=E.save;}));
  act.appendChild(add('button',{id:'ed-cert',text:'Compile',title:'Compile the saved changes in the background and show the compiled world',hidden:''},[],function(b){b.onclick=E.compile;}));
  act.appendChild(add('button',{id:'ed-undosave',class:'quiet',text:'Take back last save',title:'Removes the changes of your last save from the change log and restores what that save replaced; they return as pending changes'},[],function(b){b.onclick=E.undoSave;}));
  // truth badge: says what the view is showing, always, in one place
  const over=$('ed-over');const old=$('ed-badge');if(old)old.remove();
  over.insertBefore(add('div',{id:'ed-badge',class:'badge',role:'status','aria-live':'polite'},[add('i',{class:'sw'}),add('span',{id:'ed-badge-t'})]),over.firstChild);
  const so=$('sc-opts');if(so)so.remove();over.appendChild(buildSculptStrip());
  const job=$('ed-job');job.innerHTML='';
  job.appendChild(add('div',{id:'ed-result',class:'edres',role:'status',text:''}));
  job.appendChild(add('div',{class:'prog'},[add('i',{id:'ed-prog'})]));
  job.appendChild(add('div',{id:'ed-msg',class:'msg'}));
  // tool rail
  const rail=$('rail');rail.innerHTML='';
  RAIL.forEach(function(r){const t=E.TOOLS.filter(function(x){return x[0]===r[4];})[0];
    const b=t?add('button',{id:'tool-'+t[0],title:r[2]+' ('+r[1]+')','aria-label':r[2]}):add('button',{id:'rail-'+r[0],title:r[2]+' ('+r[1]+')'+(r[4]?'':': not built yet'),'aria-label':r[2]});
    b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+r[3]+'"/></svg><span class="k">'+r[1]+'</span>';
    if(t)b.onclick=function(){if(t[0]==='sculpt'&&P.tool==='sculpt')return;E.setTool(t[0]);};else if(r[4]==='place')b.onclick=function(){if(H.place)H.place();};else b.disabled=true;
    rail.appendChild(b);});
  E.TOOLS.forEach(function(t){if(!$('tool-'+t[0]))rail.appendChild(add('button',{id:'tool-'+t[0],text:t[1]+' ('+t[2]+')',title:t[3],hidden:''},[],function(b){b.onclick=function(){E.setTool(t[0]);};}));});
  const bf=$('ed-before');if(bf){bf.disabled=false;bf.onclick=E.toggleBefore;}
  // Inspect: only what the selection and the active tool need
  const h=$('editor');h.hidden=false;h.innerHTML='';
  h.appendChild(add('div',{id:'ed-sel',class:'rows'}));
  const s0=add('div',{id:'sec-select'});
  s0.appendChild(add('p',{class:'muted',text:'Click a building, tree, road, footway, water body or ground tile in the view. Hover shows what is under the pointer.'}));
  s0.appendChild(add('p',{class:'muted',id:'ed-notedit',text:''}));
  h.appendChild(s0);
  // Shape (building): height buttons next to the handle, roof
  const s1=add('div',{id:'sec-height'});
  s1.appendChild(add('h4',{text:'Shape'}));
  const r1=add('div',{class:'row'});
  r1.appendChild(add('button',{id:'ed-hm',text:'-1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()-1000);};}));
  r1.appendChild(add('button',{id:'ed-hp',text:'+1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()+1000);};}));
  r1.appendChild(add('button',{id:'ed-lm',text:'- storey'},[],function(b){b.onclick=function(){E.stepLevels(-1);};}));
  r1.appendChild(add('button',{id:'ed-lp',text:'+ storey'},[],function(b){b.onclick=function(){E.stepLevels(1);};}));s1.appendChild(r1);
  s1.appendChild(add('h4',{text:'Roof'}));
  s1.appendChild(add('label',{class:'fld',text:'Colour'},[add('input',{type:'color',id:'ed-rc',value:'#aa5522'},[],function(i){i.onchange=function(){E.setRoof(i.value);};})]));
  const rr=add('div',{id:'ed-roofrow'});
  rr.appendChild(add('label',{class:'fld',text:'Shape'},[add('select',{id:'ed-rshape'},E.ROOF_SHAPES.map(function(x){return add('option',{value:x,text:E.ROOF_LABEL[x]});}),function(sel){sel.onchange=function(){E.setRoofShape(sel.value);};})]));
  rr.appendChild(add('label',{class:'fld',text:'Pitch, degrees'},[add('input',{type:'number',id:'ed-rpitch',min:'5',max:'60',value:'30'},[],function(i){i.onchange=function(){E.setRoofField('pitch_deg',parseInt(i.value,10));};})]));
  rr.appendChild(add('label',{class:'fld',text:'Rise, mm'},[add('input',{type:'number',id:'ed-rrise',min:'300',max:'30000',step:'100'},[],function(i){i.onchange=function(){E.setRoofField('height_mm',parseInt(i.value,10));};})]));
  const rb=add('div',{class:'row'});
  rb.appendChild(add('button',{id:'ed-rrm',text:'Turn ridge -15'},[],function(b){b.onclick=function(){E.rotateRoof(-15);};}));
  rb.appendChild(add('button',{id:'ed-rrp',text:'Turn ridge +15'},[],function(b){b.onclick=function(){E.rotateRoof(15);};}));rr.appendChild(rb);
  s1.appendChild(rr);s1.appendChild(add('p',{class:'muted',id:'ed-roofnote',text:''}));
  h.appendChild(s1);
  // Tree
  const s2=add('div',{id:'sec-tree'});
  s2.appendChild(add('h4',{text:'Size'}));
  const rt1=add('div',{class:'row'});
  [['ed-thm','height -1 m','height_mm',-1000],['ed-thp','height +1 m','height_mm',1000],['ed-tcm','crown -1 m','crown_diameter_mm',-1000],['ed-tcp','crown +1 m','crown_diameter_mm',1000]].forEach(function(b){
    rt1.appendChild(add('button',{id:b[0],text:b[1]},[],function(x){x.onclick=function(){E.stepTree(b[2],b[3]);};}));});s2.appendChild(rt1);
  const rt2=add('div',{class:'row'});
  rt2.appendChild(add('button',{id:'ed-tdel',text:'Delete tree (Del)'},[],function(b){b.onclick=E.deleteSelected;}));s2.appendChild(rt2);
  s2.appendChild(add('p',{class:'muted',text:'The preview draws the trunk only; the crown shows after the compile.'}));
  h.appendChild(s2);
  // Paint: the neutral palette
  const s3=add('div',{id:'sec-mat'});
  s3.appendChild(add('h4',{text:'Material'}));
  const rp=add('div',{class:'seg',id:'ed-parts'});
  [['all','Walls and roof'],['walls','Walls'],['roof','Roof']].forEach(function(p){rp.appendChild(add('button',{id:'ed-part-'+p[0],text:p[1]},[],function(b){b.onclick=function(){P.part=p[0];refreshPanel();};}));});
  s3.appendChild(rp);
  s3.appendChild(add('div',{id:'ed-pal',class:'pal'}));
  s3.appendChild(add('label',{class:'fld',text:'Tint (white = none)'},[add('input',{type:'color',id:'ed-tint',value:'#ffffff'},[],function(i){i.onchange=function(){E.setMaterial(P.part,{tint_srgb:i.value.toLowerCase()});};})]));
  const rt=add('div',{class:'row'});
  rt.appendChild(add('button',{id:'ed-matclear',text:'Clear material and tint'},[],function(b){b.onclick=function(){E.setMaterial(P.part,{material:null,tint_srgb:null});};}));
  s3.appendChild(rt);s3.appendChild(add('p',{class:'muted',id:'ed-matnote',text:''}));
  h.appendChild(s3);
  const r2=add('div',{class:'row'});
  r2.appendChild(add('button',{id:'ed-clear',class:'quiet',text:'Drop the pending change of this feature'},[],function(b){b.onclick=E.clearOne;}));h.appendChild(r2);
  // Look: view only
  const lk=$('ed-look')||h;lk.innerHTML=lk===h?lk.innerHTML:'';
  lk.appendChild(add('p',{class:'muted',text:'Sun and exposure of this view. Never saved with the world.'}));
  [['az','Sun direction',0,360,1],['el','Sun height',5,85,1],['exposure','Exposure',0.4,2,0.05]].forEach(function(s){
    lk.appendChild(add('label',{class:'fld',text:s[1]},[add('input',{type:'range',id:'ed-'+s[0],min:s[2],max:s[3],step:s[4],value:L[s[0]]},[],function(i){i.oninput=function(){L[s[0]]=Number(i.value);applyLook();};})]));});
  lk.appendChild(add('p',{class:'muted',text:'How the world will differ in a given program is a note of its adapter; the changes made here never name one.'}));
}
function allowedMaterials(f){if(!f||f.class==='tree')return [];
  if(f.class==='building')return Object.keys(P.palette).filter(function(id){return P.palette[id].building_surface;});
  return ((H.S.session.surface_materials||{})[f.class]||[]).slice();}
function buildPalette(){
  const d=$('ed-pal');if(!d)return;d.innerHTML='';
  Object.keys(P.palette).sort().forEach(function(id){const m=P.palette[id];
    const s=m.srgb;d.appendChild(add('button',{class:'chip',id:'mat-'+id,title:id},[add('i',{}),add('span',{text:m.label})],function(b){
      b.firstChild.style.background='rgb('+s[0]+','+s[1]+','+s[2]+')';b.onclick=function(){E.setMaterial(P.part,{material:id});};}));});
  refreshPanel();
}
function ctxNow(){return {sha:H.S.sha,checkedSha:P.checked&&P.checked.ok?P.checked.sha:null,compiledSha:P.compiled?P.compiled.sha:null};}
function counts(){const c=C.derive.counts(P.pending,P.saved,ctxNow());      // EDIT-32: every stroke is one change in the counters (the pending key counts as one already)
  const np=TR.pendingStrokes(P.pending).length,ns=TR.savedStrokes(H.S.ops).length,x=ctxNow();
  if(np)c.pending+=np-1;if(ns)c[x.compiledSha&&x.compiledSha===x.sha?'compiled':'saved']+=ns;return c;}
// what the view shows, as the core's truth input (the view cannot set the badge text itself)
function truthInput(c){const x=ctxNow(),ops=H.S.ops||[];
  return {before:P.before,pending:c.pending,saved:c.saved,loose:ops.filter(function(o){return !(o.target&&o.target.key)&&o.op!=='terrain.sculpt';}).length,
    sha:x.sha,compiledSha:x.compiledSha,compiledShown:!!P.compiledRoot,logEmpty:!ops.length};}
function matText(p){return p&&(p.material||p.tint_srgb)?((p.material?String(p.material).replace(/^o3e\.mat\./,''):'as compiled')+(p.tint_srgb?', tint '+p.tint_srgb:'')):'as compiled';}
function selRows(f,e){
  if(f.class==='building'){const hmm=curHeight();const r=[['Height',metres(hmm)],['Storeys',String(e.levels!==undefined?e.levels:E.levelsFromHeight(hmm))],['Walls',matText(e.walls)],['Roof',matText(e.roof)]];
    if(e.roof_colour)r.push(['Roof colour',e.roof_colour]);if(e.roofshape)r.push(['Roof shape',roofText(e)]);return r;}
  if(f.class==='tree'){const t=f.tree||{};return [['Height',metres(e.height_mm!==undefined?e.height_mm:t.height_mm)],['Crown',metres(e.crown_diameter_mm!==undefined?e.crown_diameter_mm:t.crown_diameter_mm)],
    ['Position',(e.at?'moved':'as compiled')+(e.del?', removed':'')]];}
  return [['Material',matText(e.walls)],['Shape','from the source data']];}
function cap(s){return s.charAt(0).toUpperCase()+s.slice(1);}
function isB0(f){return !!f&&f.class==='building';}
let tlSig='',popFocus=false;
function refreshTimeline(x){
  const tl=$('ed-tl');if(!tl)return;const sig=JSON.stringify([x.sha,x.compiledSha,P.undo.length,P.pending,P.chip,P.saves.length,(H.S.ops||[]).length]);
  if(sig===tlSig)return;tlSig=sig;
  const chips=C.session.timeline(H.S.ops,P.undo,P.pending,x);tl.innerHTML='';
  if(!chips.length){tl.appendChild(add('span',{class:'muted',text:'Your changes appear here, oldest first'}));}
  const KEEP=60,skip=Math.max(0,chips.length-KEEP);if(skip)tl.appendChild(add('span',{class:'mark',text:'+ '+skip+' earlier'}));
  let prev=null;chips.forEach(function(c,i){if(i<skip)return;if(prev&&prev!==c.state)tl.appendChild(add('span',{class:'mark',text:'|'}));prev=c.state;
    tl.appendChild(add('button',{class:'tlc'+(P.chip===i?' on':''),'aria-expanded':P.chip===i?'true':'false',title:c.state+(c.id?' | '+c.op+' '+c.id:'')},[dot(c.state),add('span',{text:c.text})],function(b){b.onclick=function(){pickChip(i,c);};}));});
  tl.scrollLeft=tl.scrollWidth;
  const pop=$('ed-pop');if(!pop)return;const c=P.chip!==null?chips[P.chip]:null;pop.innerHTML='';pop.hidden=!c;if(!c)return;
  pop.appendChild(add('div',{},[dot(c.state),add('b',{text:' '+c.state}),add('span',{text:'  '+c.text})]));
  if(c.id)pop.appendChild(add('div',{class:'mono muted',text:c.op+' '+c.id}));
  const row=add('div',{class:'row'});
  const lastSave=P.saves.length?P.saves[P.saves.length-1]:null;
  if(c.state==='pending'&&c.key)row.appendChild(add('button',{id:'ed-pop-drop',text:'Drop the pending change of this feature'},[],function(b){b.onclick=function(){P.chip=null;E.clearOne();};b.disabled=!(P.feat&&fk(P.feat)===c.key);}));
  else if(c.id){const o=(H.S.ops||[]).filter(function(x){return x.id===c.id;})[0];
    if(o&&E.canRevert(o,H.S.session.author)&&H.byKey()[c.key])row.appendChild(add('button',{id:'ed-pop-revert',text:'Revert',title:'Adds a pending change that takes this one back. Nothing is written until you save; Undo takes the revert back.'},[],function(b){b.onclick=function(){E.revert(c.id);};b.disabled=P.saving;}));
    else row.appendChild(add('span',{class:'muted',text:'This change cannot be reverted from here yet. It can be removed from the raw change log in the ? sheet.'}));
    if(lastSave&&lastSave.added.indexOf(c.id)>=0)row.appendChild(add('button',{id:'ed-pop-takeback',text:'Take back last save'},[],function(b){b.onclick=function(){P.chip=null;E.undoSave();};b.disabled=Object.keys(P.pending).length>0;}));}
  row.appendChild(add('button',{class:'quiet',text:'Close'},[],function(b){b.onclick=function(){const i=P.chip;P.chip=null;refreshPanel();const t=document.querySelectorAll('#ed-tl .tlc')[i-skip];if(t)t.focus();};}));pop.appendChild(row);
  if(popFocus){popFocus=false;const b=pop.querySelector('button:not([disabled])');if(b)b.focus();}       // keyboard path: the actions of the chosen chip are the next thing in reach
}
function pickChip(i,c){P.chip=P.chip===i?null:i;popFocus=P.chip!==null;if(P.chip!==null&&c.key){const f=H.byKey()[c.key];if(f&&(!P.feat||P.feat.id!==f.id)){H.select(f);return;}}refreshPanel();}
function refreshPanel(){
  if(!$('ed-badge'))return;const c=counts(),f=P.feat,x=ctxNow();
  const st=f?E.statusOf(fk(f),P.pending,P.saved,x):null,word=st?C.derive.WORD[st]:'';
  // truth badge and counters: text and kind come from the core, from the same inputs showCompiled() uses
  const ti=truthInput(c),kind=C.session.truth(ti);
  $('ed-badge-t').textContent=C.session.truthText(kind,C.session.notCompiled(ti),kind==='final'?P.compiled.release:H.S.session.release);
  $('ed-badge').className='badge '+kind;
  const cn=$('ed-counts');if(cn){cn.innerHTML='';[['pending','On this page only; lost if the page closes'],['saved','Written to the change log; not in the compiled world yet'],['compiled','In the compiled world']].forEach(function(s){
    cn.appendChild(add('span',{title:s[1]},[dot(s[0]),add('b',{text:String(c[s[0]])}),add('span',{class:'lbl',text:s[0]})]));});
    cn.appendChild(add('span',{class:'mono muted',title:'compiled world',text:P.compiled?String(P.compiled.release).slice(0,7):''}));}
  refreshTimeline(x);
  if($('ed-rshape')){const rc=roofCfg(),en=isB0(f)&&rc.enabled;['ed-rshape','ed-rpitch','ed-rrise','ed-rrm','ed-rrp'].forEach(function(i){$(i).disabled=!en;});
    const rs=curEntry().roofshape;   // EDIT-15 20: the controls always show the SELECTED feature's roof (defaults when it has none)
    $('ed-rshape').value=rs?rs.shape:E.ROOF_SHAPES[0];$('ed-rpitch').value=rs&&rs.pitch_deg!==undefined?rs.pitch_deg:30;$('ed-rrise').value=rs&&rs.height_mm!==undefined?rs.height_mm:'';
    $('ed-roofrow').hidden=!rc.enabled;
    $('ed-roofnote').textContent=!rc.enabled?'Roof shapes are off in this region (set params.roof_shapes to ops or tags to edit them).':'The roof preview comes from the compile\'s own roof code. A roof it cannot build (not rectangular enough, too low) stays flat and says why.';}
  const e=curEntry();
  const rows=$('ed-sel');rows.innerHTML='';if(f)selRows(f,e).forEach(function(r){rows.appendChild(add('div',{class:'fld'},[add('span',{class:'muted',text:r[0]}),add('span',{text:r[1]})]));});
  const hd=$('ed-selhdr');if(hd){hd.innerHTML='';hd.className=f?'on':'';
    hd.appendChild(add('b',{text:f?cap(f.class)+' '+fk(f):'Nothing selected'}));
    if(f)hd.appendChild(add('span',{class:'chip'},word?[dot(word),add('span',{text:word})]:[add('span',{class:'muted',text:'unchanged'})]));}
  const cls=f?f.class:'',isB=cls==='building',isT=cls==='tree',isS=E.isSurface(cls),paint=P.tool==='material';
  ['ed-hm','ed-hp','ed-lm','ed-lp','ed-rc'].forEach(function(i){$(i).disabled=!isB;});
  ['ed-thm','ed-thp','ed-tcm','ed-tcp','ed-tdel'].forEach(function(i){$(i).disabled=!isT;});
  $('ed-clear').disabled=!(f&&P.pending[fk(f)]);
  ['ed-matclear','ed-tint'].forEach(function(i){$(i).disabled=!(isB||isS);});
  const allowed=allowedMaterials(f);
  document.querySelectorAll('#ed-pal button').forEach(function(b){const id=b.id.slice(4);b.hidden=allowed.indexOf(id)<0;b.disabled=allowed.indexOf(id)<0;});
  $('ed-parts').hidden=!isB;if(!isB&&P.part!=='all')P.part='all';
  ['all','walls','roof'].forEach(function(p){$('ed-part-'+p).className=P.part===p?'on':'';});
  $('ed-matnote').textContent=!f?'Select a building, road, footway, water body or ground tile, then pick a material.':isS?('A '+cls+' has one surface: the material applies to the whole feature.'):isT?'Trees have no material.':'';
  $('ed-notedit').textContent=isS&&!paint?('A '+cls+' keeps its shape (it comes from the source data). Press M to paint its material.'):'';
  // rail: Select is lit for its alias tools too
  E.TOOLS.forEach(function(t){const on=P.tool===t[0]||(t[0]==='select'&&(P.tool==='height'||P.tool==='tree'));$('tool-'+t[0]).className=on?'on':'';$('tool-'+t[0]).setAttribute('aria-pressed',on?'true':'false');});
  // contextual sections: Shape for a building, Size for a tree, the palette while painting, one sentence otherwise
  $('sec-select').hidden=paint||isB||isT;$('sec-height').hidden=paint||!isB;$('sec-tree').hidden=paint||!isT;$('sec-mat').hidden=!paint;
  const np=Object.keys(P.pending).length;
  $('ed-undo').disabled=!P.undo.length||P.saving;$('ed-redo').disabled=!P.redo.length||P.saving;
  $('ed-save').disabled=!np||P.saving;$('ed-save').textContent=P.saving?'Saving ...':'Save changes';
  $('ed-undosave').hidden=!P.saves.length;$('ed-undosave').disabled=!P.saves.length||np>0||P.saving;
  // "Compile" shows only when no job will start by itself: after a failed job, or for saved changes that no compile of this page covers
  const need=!P.job&&!P.saving&&(!!P.jobFail||((H.S.ops||[]).length>0&&x.compiledSha!==x.sha));
  $('ed-cert').hidden=!need;$('ed-cert').textContent=P.jobFail?'Compile again':'Compile';
  const bf=$('ed-before');if(bf){bf.setAttribute('aria-pressed',P.before?'true':'false');bf.className=P.before?'on':'';}
  const ju=P.jobUi;$('ed-prog').style.width=(ju&&ju.frac?Math.round(ju.frac*100):0)+'%';$('ed-prog').parentNode.hidden=!(ju&&ju.frac);
  refreshSculpt();
  $('ed-msg').textContent=P.lastMsg;$('ed-msg').title=P.lastMsg;refreshStatus();
}
// ---------- coach card (EDIT-30): steps and progress come from the core; "finished" is remembered by the host page, per browser
let COACH=null;
function renderCoach(){const el=$('ed-coach');if(!el||!COACH)return;const c=COACH.card();el.innerHTML='';el.hidden=!c;if(!c)return;
  el.appendChild(add('div',{class:'muted',text:'Getting started, step '+c.n+' of '+c.of}));el.appendChild(add('h4',{text:c.title}));el.appendChild(add('p',{text:c.body}));
  el.appendChild(add('div',{class:'row'},[add('span',{class:'sp'}),add('button',{id:'ed-coach-x',text:'Skip',title:'Close this card. It does not come back in this browser.'},[],function(b){b.onclick=function(){coach('skip');};})]));}
function coach(name){if(!COACH||!COACH.event(name))return;if(COACH.done()&&H.coachStore)H.coachStore.set();renderCoach();}
E.coach=function(){return COACH?COACH.card():null;};
// ---------- refusal card: text by code from the core table; the SAME element and class for every code
function renderRecent(){const d=$('ed-recent');if(!d)return;d.innerHTML='';P.recent.forEach(function(m){d.appendChild(add('div',{},[add('span',{text:m.title+' '}),add('span',{class:'mono muted',text:m.code})]));});
  if(!P.recent.length)d.textContent='(none)';}
E.dismissCard=function(){const c=$('ed-card');if(c){c.hidden=true;c.innerHTML='';}};
E.showRefusal=function(code){
  if(code==='OPS_TERRAIN_REFUSED'&&H&&TR.savedStrokes(H.S.ops).length&&TR.hasFeatureEdits(H.S.ops,{}))code='SCULPT_MIXED';     // the compile's one code for two causes; the page can see which
  const m=C.refusals.model(code);P.recent.push(m);if(P.recent.length>5)P.recent.shift();renderRecent();
  const c=$('ed-card');if(!c)return m;c.innerHTML='';c.appendChild(add('h4',{text:m.title}));if(m.body)c.appendChild(add('p',{text:m.body}));
  const row=add('div',{class:'row'});row.appendChild(add('button',{id:'ed-card-x',text:'Dismiss'},[],function(b){b.onclick=E.dismissCard;}));
  if(m.action==='reload')row.appendChild(add('button',{text:'Read the change log again'},[],function(b){b.onclick=function(){E.dismissCard();if(H)H.reloadOps();};}));
  if(m.action==='compile')row.appendChild(add('button',{text:'Compile again'},[],function(b){b.onclick=function(){E.dismissCard();E.compile();};}));
  if(m.action==='copy')row.appendChild(add('button',{text:'Copy details'},[],function(b){b.onclick=function(){try{navigator.clipboard.writeText(m.title+' '+m.code);}catch(e){}};}));
  row.appendChild(add('span',{class:'sp'}));row.appendChild(add('span',{class:'mono muted',text:m.code}));c.appendChild(row);c.hidden=false;return m;};
// ---------- save and compile (through the server; the browser never writes a file)
E.save=async function(){
  endNudge();if(P.saving||P.drag)return;          // EDIT-15 10: one save at a time; pending is frozen (edits refused) until the server answers
  const meta=Object.assign({intent:'correct',confidence:'observed'},H.cval?H.cval():{});
  const plan=E.planSave(P.pending,H.S.ops,H.S.session.author,meta,H.byKey());
  if(!plan.ops.length&&!plan.remove.length)return;
  if(!SES.beginSave())return;P.lastMsg='Saving ... (changes are paused until the server answers).';refreshPanel();
  let m;try{m=await H.mutate('/api/batch',{ops:plan.ops,remove:plan.remove,base_sha:H.S.sha});}catch(e){SES.endSave(false);throw e;}
  SES.endSave(m.state==='applied');
  const r=m.r;const ids=r.ids||(plan.ops.every(function(o){return typeof o.id==='string';})?plan.ops.map(function(o){return o.id;}):null);
  if(m.state==='applied'){await H.reloadOps();if(ids)P.saves.push({added:ids,removedOps:plan.removedOps,post:postimage(ids)});P.checked=null;
    H.showError('');$('error').textContent='';H.showResult(r);E.syncSaved();P.lastMsg='Saved. Compiling follows by itself.';touchAll();coach('save');
    E.compile();}                      // EDIT-24: Save is the one button; a newer save replaces a waiting job, never the running one
  else if(m.state==='not-applied'){E.syncSaved();P.lastMsg='The save did NOT take effect (the op log is unchanged after re-reading it). Your pending edits are kept.';H.showError(r);touchAll();}
  else if(m.state==='changed'||m.state==='unknown'){E.syncSaved();P.lastMsg='Save outcome UNCERTAIN and the op log is not what you based it on (sha '+String(H.S.sha).slice(0,12)+'). Your pending edits are kept; check the op list before saving again.';H.showError(r);touchAll();}
  else{P.lastMsg='Save refused: nothing was written; your pending edits are kept.';H.showError(r);refreshPanel();}
};
function postimage(ids){const m={};H.S.ops.forEach(function(o){m[o.id]=JSON.stringify(o);});return (ids||[]).map(function(i){return [i,m[i]];});}
// Undo last save: ONE batch that removes what the save added and puts back what it superseded; the edits return to the pending set.
E.undoSave=async function(){
  if(!P.saves.length||Object.keys(P.pending).length)return;const s=P.saves[P.saves.length-1];
  const now={};H.S.ops.forEach(function(o){now[o.id]=JSON.stringify(o);});
  const bad=(s.post||[]).filter(function(p){return now[p[0]]!==p[1];});     // EDIT-15 11: every op the save added must still be exactly as saved
  if(bad.length||!s.post){P.saves=[];P.lastMsg='Undo last save refused: the op log changed since that save ('+bad.length+' op(s) differ or are gone). Nothing was changed.';refreshPanel();return;}
  const have={};H.S.ops.forEach(function(o){have[o.id]=1;});
  const rem=s.added.filter(function(i){return have[i];});
  const m=await H.mutate('/api/batch',{ops:s.removedOps,remove:rem,base_sha:H.S.sha});const r=m.r;
  if(m.state==='applied'){P.saves.pop();P.checked=null;H.showError('');$('error').textContent='';H.showResult(r);await H.reloadOps();E.syncSaved();
    P.lastMsg='Last save undone: its ops were removed from the op log.';touchAll();}
  else if(m.state==='not-applied'){P.lastMsg='Undo did not take effect (the op log is unchanged after re-reading it).';H.showError(r);refreshPanel();}
  else if(m.state==='refused'){P.lastMsg='Undo last save refused: nothing was changed.';H.showError(r);refreshPanel();}
  else if(m.state==='unknown'){P.lastMsg='Undo outcome UNKNOWN (the op log could not be re-read). The undo record is kept: reload, then try again.';H.showError(r);refreshPanel();}
  else{P.saves=[];P.lastMsg='Undo outcome UNCERTAIN and the op log changed: re-read; the undo record was dropped.';H.showError(r);refreshPanel();}
};
// Compile (EDIT-10, EDIT-24): starts by itself after a save. ONE job at a time; the core queue keeps at most one waiting request and a newer
// save replaces it. Per job: ops check first (cheap), then ONE background compile on the server (/api/compile), polled; the compiled visual
// GLB is loaded as the final look. "compiled" means an ordinary compile of the saved source succeeded for this layer hash.
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
function jobLine(text,frac){P.jobUi={frac:frac||0};const res=$('ed-result');if(res){res.textContent=text;res.title=text;}
  const p=$('ed-prog');if(p){p.style.width=Math.round((frac||0)*100)+'%';p.parentNode.hidden=!frac;}}
E.compile=function(){
  if(!H)return Promise.resolve(false);
  const go=JOBS.request(H.S.sha);
  if(go===null){P.lastMsg='The newest save compiles next.';refreshPanel();return Promise.resolve(false);}
  return pump();};
async function pump(){P.job=true;refreshPanel();
  try{let more=true;while(more){await compileOnce();more=JOBS.finished()!==null;}}
  finally{P.job=null;touchAll();}
  return true;}
async function compileOnce(){
  const sha=H.S.sha;P.jobFail=null;          // always the newest saved log: a waiting request is a reason to run again, not a version to run
  if(P.compiled&&P.compiled.sha===sha&&P.compiledRoot)return;
  try{
    jobLine('Compiling: checking saved changes',0.03);const c=await H.api('/api/check',{base_sha:sha});
    if(c.status!=='OK'){P.checked={ok:false,sha:sha};P.jobFail=c.code||'COMPILE_FAILED';H.showResult({});H.showError(c);jobLine('ops check FAILED: '+(c.code||'')+' '+(c.message||''));return;}
    P.checked={ok:true,sha:sha};H.showResult(c);
    const st=await H.api('/api/compile',{base_sha:sha});
    if(st.status!=='OK'){P.jobFail=st.code||'COMPILE_FAILED';H.showError(st);jobLine('compile not started: '+(st.code||''));return;}
    let job=st.job;const jid=job&&job.id;const t0=Date.now();
    while(job&&job.status==='running'){const el=(Date.now()-t0)/1000;jobLine('Compiling ... '+Math.round(el)+' s (editing continues)',Math.min(0.95,0.05+0.9*el/Math.max(5,P.lastWall)));await sleep(1000);
      const r=await H.api('/api/compile');job=r.job;if(!job||job.id!==jid){job={status:'failed',message:'another compile replaced this one'};}}
    if(job&&job.status==='done'&&job.layer_sha!==sha){job={status:'failed',message:'the compiled layer is not the one that was checked (the op log changed)'};}
    if(!job||job.status!=='done'){const jc=job&&typeof job.code==='string'&&job.code?job.code:'COMPILE_FAILED';P.jobFail=jc;jobLine('compile FAILED: '+((job&&job.message)||'unknown'));H.showError({code:jc,message:(job&&job.message)||''});return;}
    const g=await fetch('/api/compiled-glb?job='+encodeURIComponent(jid),{headers:{'X-O3E-Token':H.token()}});
    if(g.status!==200||g.headers.get('X-O3E-Layer-Sha')!==sha)throw new Error('compiled GLB does not belong to this job and layer');const buf=await g.arrayBuffer();
    await new Promise(function(ok,bad){new THREE.GLTFLoader().parse(buf,'',function(gl){
      if(P.compiledRoot)P.scene.remove(P.compiledRoot);P.compiledRoot=gl.scene;P.compiledRoot.visible=false;P.scene.add(P.compiledRoot);ok();},bad);});
    P.compiled={sha:job.layer_sha,release:job.release,wall_s:job.wall_s,verification:job.verification||null};const vt=TR.verifiedText(P.compiled.verification);if(job.wall_s>0)P.lastWall=job.wall_s;
    const stale=H.S.sha!==sha;
    P.lastMsg=stale?'An earlier save was compiled; the newest is not yet.':vt?'Compiled. '+vt:'Compiled: your saved changes are in the compiled world.';
    jobLine('compiled OK | release '+job.release.slice(0,16)+' | '+job.wall_s+' s | layer sha '+String(job.layer_sha).slice(0,12)+
      (vt?'\n'+vt:'\n(an ordinary compile of the edited source succeeded and its visual output is shown; this is NOT a check that nothing else changed)'));
  }catch(e){P.jobFail='COMPILE_ERROR';jobLine('compile error: '+e);H.showError({code:'COMPILE_ERROR',message:String(e)});}
}
// ======================================================================================================================================
// EDIT-32: Sculpt ground (B). One drag = one stroke = one terrain.sculpt op in the pending set (one undo step, one timeline chip).
// The numbers of the preview are the core's integer evaluator (core/terrain.js, a port of compiler/ops/sculpt.py, parity-tested): the same
// node grid as the compile (window corner + cell), the same order (ascending op id). What is approximate and said so: the base heights of
// the nodes are read from the displayed ground meshes (millimetre rounding of the release), and the displaced meshes are the release's
// triangles moved by the bilinear node delta, where the compile drapes them again. Buildings and trees do not follow in the preview.
// Refusals that are public knowledge (bridges and other structures, the window edge) are shown BEFORE the gesture: hatched ground, red ring.
// A place that is refused for a private reason gets no hatch, no red ring and no hint here: the server alone answers, with the generic card.
const SC={info:null,ready:false,fail:null,zmm:null,cur:null,meshes:[],shown:null,brush:TR.clampBrush({}),grp:null,hatch:null,at:null,refuse:null,pts:[],key:null,pre:null,evalErr:null,paneSig:''};
E.sculpt=SC;
const GROUND_CLASSES=['terrain','road','footway','kerb','road_centerline'],RASTER_ORDER=['terrain','road','footway'];
function sculptAvail(){const a=TR.availability(H&&H.S.session&&H.S.session.sculpt,H?H.S.ops:[],P.pending,SC.ready);
  return a.code==='SCULPT_LOADING'&&SC.fail?{ok:false,code:SC.fail,text:TR.WHY[SC.fail]}:a;}
function strokesFirst(){if(!H||!TR.hasStrokes(H.S.ops,P.pending))return false;E.showRefusal('SCULPT_STROKES_FIRST');return true;}
// region mm <-> world metres, through the server's affine fit of the release frame (glTF x = east, z = -north, y = up)
function r2w(x,y){const f=SC.info.fit,dx=(x-f.cx_mm)/1000,dy=(y-f.cy_mm)/1000;
  return {x:f.e[0]*dx+f.e[1]*dy+f.e[2],z:-(f.n[0]*dx+f.n[1]*dy+f.n[2]),u0:f.u[0]+f.u[1]*dx+f.u[2]*dy+f.u[3]*dx*dx+f.u[4]*dx*dy+f.u[5]*dy*dy};}
function w2r(wx,wz){const f=SC.info.fit,e=wx-f.e[2],n=-wz-f.n[2],det=f.e[0]*f.n[1]-f.e[1]*f.n[0];
  return [f.cx_mm+1000*(e*f.n[1]-f.e[1]*n)/det,f.cy_mm+1000*(f.e[0]*n-e*f.n[0])/det];}
function gridOf(){const i=SC.info;return [i.x0_mm,i.y0_mm,i.cell_mm,i.nx,i.ny];}
// height of the ground as shown (base + strokes), millimetres in the region's vertical datum; null outside the grid
function heightMm(x,y){const g=gridOf();x=Math.max(g[0],Math.min(g[0]+(g[3]-1)*g[2],x));y=Math.max(g[1],Math.min(g[1]+(g[4]-1)*g[2],y));      // beyond the grid: the height of its edge (the ring never dives)
  return TR.sample(SC.zmm,g[0],g[1],g[2],g[3],g[4],x,y)+(SC.cur?TR.sample(SC.cur,g[0],g[1],g[2],g[3],g[4],x,y):0);}
function worldAt(x,y,lift){const w=r2w(x,y),z=heightMm(x,y);return [w.x,(z===null?0:z/1000)+w.u0+(lift||0),w.z];}
function sculptInit(){
  const ses=H.S.session.sculpt;if(!ses||!ses.enabled){refreshPanel();return;}
  H.api('/api/terrain').then(function(j){if(!j||j.status!=='OK'||!j.enabled||!j.fit){SC.fail='SCULPT_NO_GROUND';refreshPanel();return;}
    SC.info=j;if(!buildGround()){SC.fail='SCULPT_NO_GROUND';refreshPanel();return;}buildHatch();buildRing();SC.ready=true;sculptSync();sculptShow();refreshPanel();})
  .catch(function(){SC.fail='SCULPT_NO_GROUND';refreshPanel();});}
// the ground meshes of the release: per vertex its grid coordinates and original height; the node heights are rasterised from their triangles
function buildGround(){
  const g=gridOf(),x0=g[0],y0=g[1],cell=g[2],nx=g[3],ny=g[4],z=new Float64Array(nx*ny).fill(NaN);SC.meshes=[];
  P.root.updateMatrixWorld(true);
  P.root.traverse(function(o){if(!(o.isMesh||o.isLine)||!o.geometry||!o.geometry.attributes.position)return;let n=o;while(n&&!(n.userData&&n.userData.class))n=n.parent;
    if(!n||GROUND_CLASSES.indexOf(n.userData.class)<0)return;const pos=o.geometry.attributes.position,k=pos.count,fx=new Float32Array(k),fy=new Float32Array(k),zd=new Float64Array(k);
    let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity;
    for(let v=0;v<k;v++){const r=w2r(pos.getX(v),pos.getZ(v));fx[v]=(r[0]-x0)/cell;fy[v]=(r[1]-y0)/cell;zd[v]=(pos.getY(v)-r2w(r[0],r[1]).u0)*1000;
      if(fx[v]<a)a=fx[v];if(fx[v]>c)c=fx[v];if(fy[v]<b)b=fy[v];if(fy[v]>d)d=fy[v];}
    SC.meshes.push({m:o,cls:n.userData.class,fx:fx,fy:fy,zd:zd,y0:Float32Array.from({length:k},function(_,v){return pos.getY(v);}),box:[a,b,c,d],moved:false,n0:null});});
  RASTER_ORDER.forEach(function(cls){SC.meshes.forEach(function(e){if(e.cls!==cls||!e.m.isMesh)return;const ix=e.m.geometry.index,cnt=ix?ix.count:e.fx.length;
    for(let t=0;t+2<cnt;t+=3){const A=ix?ix.getX(t):t,B=ix?ix.getX(t+1):t+1,Cc=ix?ix.getX(t+2):t+2,ax=e.fx[A],ay=e.fy[A],bx=e.fx[B],by=e.fy[B],cx=e.fx[Cc],cy=e.fy[Cc];
      const den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy);if(Math.abs(den)<1e-9)continue;
      const i0=Math.max(0,Math.ceil(Math.min(ax,bx,cx)-1e-3)),i1=Math.min(nx-1,Math.floor(Math.max(ax,bx,cx)+1e-3)),j0=Math.max(0,Math.ceil(Math.min(ay,by,cy)-1e-3)),j1=Math.min(ny-1,Math.floor(Math.max(ay,by,cy)+1e-3));
      for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++){if(!isNaN(z[j*nx+i]))continue;const u=((by-cy)*(i-cx)+(cx-bx)*(j-cy))/den,v=((cy-ay)*(i-cx)+(ax-cx)*(j-cy))/den,w=1-u-v;
        if(u<-1e-3||v<-1e-3||w<-1e-3)continue;z[j*nx+i]=u*e.zd[A]+v*e.zd[B]+w*e.zd[Cc];}}});});
  let holes=0,seen=0;for(let q=0;q<z.length;q++){if(isNaN(z[q]))holes++;else seen++;}
  if(!seen)return false;
  for(let it=0;it<400&&holes;it++){const nz=z.slice();holes=0;       // nodes no ground triangle covers take the mean of their known neighbours
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){const q=j*nx+i;if(!isNaN(z[q]))continue;let s=0,c=0;
      if(i>0&&!isNaN(z[q-1])){s+=z[q-1];c++;}if(i<nx-1&&!isNaN(z[q+1])){s+=z[q+1];c++;}if(j>0&&!isNaN(z[q-nx])){s+=z[q-nx];c++;}if(j<ny-1&&!isNaN(z[q+nx])){s+=z[q+nx];c++;}
      if(c)nz[q]=s/c;else holes++;}
    z.set(nz);}
  SC.zmm=Int32Array.from(z,function(v){return Math.round(v);});SC.cur=new Int32Array(nx*ny);return true;}
// move the ground meshes to base + delta inside the node box `win` = [i0, j0, i1, j1] (the union of what was and what is now changed)
function applyDelta(win){if(!win)return;const g=gridOf(),nx=g[3],ny=g[4],d=SC.cur;
  SC.meshes.forEach(function(e){if(e.box[2]<win[0]-1||e.box[0]>win[2]+1||e.box[3]<win[1]-1||e.box[1]>win[3]+1)return;const pos=e.m.geometry.attributes.position;let any=false;
    for(let v=0;v<e.fx.length;v++){const fx=e.fx[v],fy=e.fy[v];let dz=0;
      if(fx>=0&&fy>=0&&fx<=nx-1&&fy<=ny-1){const i=Math.min(nx-2,Math.floor(fx)),j=Math.min(ny-2,Math.floor(fy)),u=fx-i,w=fy-j,q=j*nx+i;dz=(d[q]*(1-u)+d[q+1]*u)*(1-w)+(d[q+nx]*(1-u)+d[q+nx+1]*u)*w;}
      if(dz!==0)any=true;pos.setY(v,e.y0[v]+dz/1000);}
    pos.needsUpdate=true;e.m.geometry.computeBoundingSphere();e.m.geometry.boundingBox=null;
    const nrm=e.m.geometry.attributes.normal;if(e.m.isMesh&&nrm){if(any){if(!e.n0)e.n0=Float32Array.from(nrm.array);e.m.geometry.computeVertexNormals();}else if(e.n0){nrm.array.set(e.n0);nrm.needsUpdate=true;}}
    e.moved=any;});}
function winUnion(a,b){if(!a)return b;if(!b)return a;return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])];}
function statWin(stats){let w=null;Object.keys(stats.per_op).forEach(function(k){w=winUnion(w,stats.per_op[k].window);});return w;}
// the strokes the view shows: saved (op log) + pending, none in Before. Evaluated by the core in id order; the last stroke rides on a cached prefix while it is dragged.
function sculptOps(){return P.before?[]:TR.savedStrokes(H.S.ops).concat(TR.pendingStrokes(P.pending));}
function sculptSync(){if(!SC.ready)return;const ops=sculptOps(),key=JSON.stringify(ops);if(key===SC.key)return;SC.key=key;const g=gridOf();let win=null;SC.evalErr=null;
  try{const head=ops.slice(0,-1),hk=JSON.stringify(head);
    if(ops.length&&SC.pre&&SC.pre.key===hk&&ops.every(function(o,i){return i===0||String(ops[i-1].id)<String(o.id);})){
      const r=TR.evaluate([ops[ops.length-1]],SC.zmm,g[0],g[1],g[2],g[3],g[4],SC.pre.delta);SC.cur=r.delta;win=winUnion(SC.pre.win,statWin(r.stats));}
    else{const r0=TR.evaluate(head,SC.zmm,g[0],g[1],g[2],g[3],g[4]);SC.pre={key:hk,delta:r0.delta,win:statWin(r0.stats)};
      const r=ops.length?TR.evaluate([ops[ops.length-1]],SC.zmm,g[0],g[1],g[2],g[3],g[4],r0.delta):r0;
      if(ops.length&&!ops.every(function(o,i){return i===0||String(ops[i-1].id)<String(o.id);})){const all=TR.evaluate(ops,SC.zmm,g[0],g[1],g[2],g[3],g[4]);SC.cur=all.delta;win=statWin(all.stats);SC.pre=null;}
      else{SC.cur=r.delta;win=winUnion(SC.pre.win,ops.length?statWin(r.stats):null);}}
  }catch(e){SC.evalErr=e.message==='OUT_OF_REGION'?'OPS_OUTSIDE_REGION':'SCULPT_BUDGET';SC.cur=new Int32Array(g[3]*g[4]);SC.pre=null;}
  applyDelta(winUnion(SC.shown,win));SC.shown=win;}
// ---------- no-sculpt ground: hatched while the tool is active. Only what the server sent (structures of the public survey, inside the window).
function buildHatch(){const polys=SC.info.no_sculpt||[],g=gridOf(),x0=g[0],y0=g[1],cell=g[2],nx=g[3],ny=g[4],pos=[],uv=[];
  const quad=function(X,Y){[[X,Y],[X+cell,Y],[X+cell,Y+cell],[X,Y],[X+cell,Y+cell],[X,Y+cell]].forEach(function(q){const w=worldAt(q[0],q[1],0.12);pos.push(w[0],w[1],w[2]);uv.push(q[0]/3000,q[1]/3000);});};
  // ground where even the smallest brush is refused because the structure survey ends too close (its box is the server's, clipped near the window)
  const cov=SC.info.coverage_mm,m0=TR.RADIUS_MM[0]+TR.marginMmUp(cell,SC.info.reach_mm)+SC.info.clear_mm;
  if(cov)for(let j=0;j<ny-1;j++)for(let i=0;i<nx-1;i++){const X=x0+i*cell+cell/2,Y=y0+j*cell+cell/2;if(X-m0<cov[0]||Y-m0<cov[1]||X+m0>cov[2]||Y+m0>cov[3])quad(x0+i*cell,y0+j*cell);}
  polys.forEach(function(poly){let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity;poly[0].forEach(function(p){a=Math.min(a,p[0]);b=Math.min(b,p[1]);c=Math.max(c,p[0]);d=Math.max(d,p[1]);});
    const i0=Math.max(0,Math.floor((a-x0)/cell)-1),i1=Math.min(nx-2,Math.ceil((c-x0)/cell)),j0=Math.max(0,Math.floor((b-y0)/cell)-1),j1=Math.min(ny-2,Math.ceil((d-y0)/cell));
    for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++){const X=x0+i*cell,Y=y0+j*cell;
      if(![[X,Y],[X+cell,Y],[X+cell,Y+cell],[X,Y+cell],[X+cell/2,Y+cell/2]].some(function(q){return TR.inPolygon(poly,q);}))continue;
      quad(X,Y);}});
  if(!pos.length)return;const cv=document.createElement('canvas');cv.width=cv.height=32;const x=cv.getContext('2d');x.strokeStyle='#e0604f';x.lineWidth=5;
  [-32,0,32].forEach(function(o){x.beginPath();x.moveTo(o,32);x.lineTo(o+32,0);x.stroke();});
  const tex=new THREE.CanvasTexture(cv);tex.wrapS=tex.wrapT=THREE.RepeatWrapping;tex.encoding=THREE.sRGBEncoding;
  const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));geo.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  SC.hatch=new THREE.Mesh(geo,new THREE.MeshBasicMaterial({map:tex,transparent:true,opacity:0.9,depthWrite:false,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-4}));
  SC.hatch.raycast=function(){};SC.hatch.userData.isHandle=true;SC.hatch.visible=false;SC.hatch.renderOrder=7;P.scene.add(SC.hatch);}
// ---------- the brush, drawn ON the ground: solid ring = radius, dashed ring = full-strength core, two faint bands between them, a stem for the strength
const RING_N=96,WHITE=0xffffff,DARK=0x101214,RED=0xe0604f;
function ribbon(color,opacity,order){const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(new Float32Array(RING_N*2*3),3));
  const m=new THREE.Mesh(geo,new THREE.MeshBasicMaterial({color:color,transparent:true,opacity:opacity,depthTest:false,depthWrite:false,side:THREE.DoubleSide}));
  m.raycast=function(){};m.userData.isHandle=true;m.renderOrder=order;m.frustumCulled=false;return m;}
function setRibbon(m,cx,cy,rad,width,dashed,flatY){const pos=m.geometry.attributes.position,idx=[];
  for(let k=0;k<RING_N;k++){const a=k/RING_N*2*Math.PI,c=Math.cos(a),s=Math.sin(a);
    [rad-width/2,rad+width/2].forEach(function(r,q){const X=cx+r*c,Y=cy+r*s,w=worldAt(X,Y,0.1);pos.setXYZ(2*k+q,w[0],flatY===undefined?w[1]:flatY,w[2]);});
    if(dashed&&k%4>=2)continue;const n=(k+1)%RING_N;idx.push(2*k,2*k+1,2*n,2*k+1,2*n+1,2*n);}
  m.geometry.setIndex(idx);pos.needsUpdate=true;}
function buildRing(){const g=new THREE.Group();g.userData.isHandle=true;g.raycast=function(){};
  SC.parts={halo:ribbon(DARK,0.75,11),ring:ribbon(WHITE,1,12),core:ribbon(WHITE,0.9,12),b1:ribbon(WHITE,0.28,12),b2:ribbon(WHITE,0.28,12),plane:ribbon(WHITE,0.55,12)};
  Object.keys(SC.parts).forEach(function(k){g.add(SC.parts[k]);});
  const sg=new THREE.BufferGeometry();sg.setAttribute('position',new THREE.BufferAttribute(new Float32Array(6),3));
  SC.stem=new THREE.Line(sg,new THREE.LineBasicMaterial({color:WHITE,depthTest:false}));SC.stem.renderOrder=12;SC.stem.frustumCulled=false;SC.stem.raycast=function(){};g.add(SC.stem);
  SC.dot=new THREE.Mesh(new THREE.SphereGeometry(1,12,8),new THREE.MeshBasicMaterial({color:WHITE,depthTest:false}));SC.dot.renderOrder=13;SC.dot.raycast=function(){};SC.dot.userData.isHandle=true;g.add(SC.dot);
  g.visible=false;SC.grp=g;P.scene.add(g);}
function drawRing(){if(!SC.grp)return;const on=P.tool==='sculpt'&&!!SC.at&&S3().tab==='3d'&&!P.before;SC.grp.visible=on;if(!on)return;
  const b=SC.brush,x=SC.at[0],y=SC.at[1],c=worldAt(x,y,0.1),px=Math.max(60,P.cam.position.distanceTo(new THREE.Vector3(c[0],c[1],c[2]))*5),col=SC.refuse?RED:WHITE,inner=b.radius_mm*b.hardness_permille/1000;
  setRibbon(SC.parts.halo,x,y,b.radius_mm,px*1.9,false);setRibbon(SC.parts.ring,x,y,b.radius_mm,px,false);
  setRibbon(SC.parts.core,x,y,Math.max(px,inner),px*0.8,true);
  setRibbon(SC.parts.b1,x,y,inner+(b.radius_mm-inner)/3,px*0.6,false);setRibbon(SC.parts.b2,x,y,inner+2*(b.radius_mm-inner)/3,px*0.6,false);
  ['ring','core','b1','b2','plane'].forEach(function(k){SC.parts[k].material.color.setHex(col);});SC.stem.material.color.setHex(col);SC.dot.material.color.setHex(col);
  const off=b.mode==='raise'?b.strength_mm/1000:b.mode==='lower'?-b.strength_mm/1000:0,sp=SC.stem.geometry.attributes.position;
  sp.setXYZ(0,c[0],c[1],c[2]);sp.setXYZ(1,c[0],c[1]+off,c[2]);sp.needsUpdate=true;SC.stem.visible=off!==0;
  SC.dot.position.set(c[0],c[1]+off,c[2]);SC.dot.scale.setScalar(px/1000*2.2);
  const lv=b.mode==='level';SC.parts.plane.visible=lv;      // Flatten: a level ring at the target height (the ground under the first press)
  if(lv){const zt=P.drag&&P.drag.kind==='sculpt'&&b.z_mm!==null?b.z_mm:heightMm(x,y);setRibbon(SC.parts.plane,x,y,b.radius_mm*0.5,px*0.7,true,(zt||0)/1000+r2w(x,y).u0);}}
function sculptShow(){const on=P.tool==='sculpt';if(SC.hatch)SC.hatch.visible=on&&!P.before;if(!on){SC.at=null;SC.refuse=null;tag(null);}drawRing();}
function groundHit(ev){setRay(ev);const ms=SC.meshes.filter(function(e){return e.m.isMesh;}).map(function(e){return e.m;});const h=ray.intersectObjects(ms,false)[0];return h?w2r(h.point.x,h.point.z):null;}
function snapPt(p){return [Math.round(p[0]/100)*100,Math.round(p[1]/100)*100];}
function dabOp(at,id){const b=Object.assign({},SC.brush);if(b.mode==='level'&&b.z_mm===null)b.z_mm=heightMm(at[0],at[1])||0;return TR.strokeOp(b,[at],id);}
function brushWords(){const b=SC.brush,r='radius '+(b.radius_mm/1000)+' m';
  return b.mode==='raise'||b.mode==='lower'?b.mode+' '+(b.strength_mm/1000)+' m, '+r:b.mode==='level'?'flatten, '+r:'smooth, '+b.passes+' pass'+(b.passes===1?'':'es')+', '+r;}
let scBusy=false;
function sculptHover(ev){if(!SC.ready||P.drag||scBusy||S3().tab!=='3d')return;scBusy=true;
  requestAnimationFrame(function(){scBusy=false;if(P.tool!=='sculpt'||P.drag)return;const p=groundHit(ev);
    if(!p){SC.at=null;drawRing();P.hoverText='';refreshStatus();return;}
    SC.at=snapPt(p);SC.refuse=TR.preflight(dabOp(SC.at),SC.info,H.S.session.bbox_mm);drawRing();
    const z=heightMm(SC.at[0],SC.at[1]);P.hoverText=SC.refuse?C.refusals.model(SC.refuse).title:'ground '+(z/1000).toFixed(2)+' m | '+brushWords();refreshStatus();
    if(SC.refuse)tag('cannot sculpt here',ev);else tag(null);});}
function allIds(){return (H.S.ops||[]).map(function(o){return o.id;}).concat(TR.pendingStrokes(P.pending).map(function(o){return o.id;}));}
function sculptDown(ev){if(ev.altKey||!SC.ready||P.before)return;           // Alt+drag is the orbit; the brush leaves it alone
  P.dragMoved=true;                                                          // the click that ends this press never selects what is under it
  const a=sculptAvail();if(!a.ok){E.showRefusal(a.code==='SCULPT_MIXED'?'SCULPT_MIXED':'OPS_TERRAIN_NOT_ENABLED');return;}
  const p=groundHit(ev);if(!p)return;const at=snapPt(p);SC.at=at;
  const b=SC.brush;b.z_mm=b.mode==='level'?Math.round(heightMm(at[0],at[1])||0):null;
  const pre=TR.preflight(dabOp(at),SC.info,H.S.session.bbox_mm);
  if(pre){SC.refuse=pre;drawRing();E.showRefusal(pre);b.z_mm=null;return;}      // refused BEFORE the gesture: nothing starts, nothing changes
  if(!SES.beginGesture())return;E.dismissCard();
  P.drag={kind:'sculpt',id:TR.strokeId(Date.now(),allIds())};SC.pts=[at];SC.refuse=null;P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();
  putStroke();tag(brushWords(),ev);}
function liveOp(){const o=TR.strokeOp(SC.brush,TR.simplifyPath(SC.pts,150),P.drag.id);o.intent='style';return o;}
// the stroke being dragged IS the last pending stroke (so the view, the counters and Undo all see one thing); the gesture keeps or drops it whole
function putStroke(){const o=liveOp(),e=P.pending[TR.KEY]=P.pending[TR.KEY]||{strokes:[]};
  if(e.strokes.length&&e.strokes[e.strokes.length-1].id===o.id)e.strokes[e.strokes.length-1]=o;else e.strokes.push(o);
  SC.refuse=TR.preflight(o,SC.info,H.S.session.bbox_mm);applyView();sculptSync();if(!SC.refuse&&SC.evalErr)SC.refuse=SC.evalErr;drawRing();refreshPanel();}
function sculptMove(ev){const p=groundHit(ev);if(!p)return;const at=snapPt(p),l=SC.pts[SC.pts.length-1];if(l[0]===at[0]&&l[1]===at[1])return;
  SC.pts.push(at);SC.at=at;putStroke();tag(SC.refuse?'cannot sculpt here':brushWords(),ev);}
function sculptUp(){const refused=SC.refuse;P.drag=null;P.ctl.enabled=true;tag(null);SC.brush.z_mm=null;
  if(refused){SES.cancelGesture();SC.refuse=null;touchAll();drawRing();E.showRefusal(refused);return;}     // a stroke that reached no-sculpt ground is refused whole, never clipped
  SES.endGesture(true);P.hoverText='';touchAll();drawRing();coach('change');}
function setBrush(patch){SC.brush=TR.clampBrush(Object.assign({},SC.brush,patch));if(SC.at)SC.refuse=SC.ready?TR.preflight(dabOp(SC.at),SC.info,H.S.session.bbox_mm):null;drawRing();refreshPanel();}
E.setBrush=function(patch){setBrush(patch);return SC.brush;};
function sculptKey(k){const b=SC.brush,m={'1':'raise','2':'lower','3':'level','4':'smooth'}[k];
  if(m){setBrush({mode:m});return true;}
  if(k==='['||k===']'){setBrush({radius_mm:b.radius_mm+(k===']'?1:-1)*(b.radius_mm>=20000?5000:1000)});return true;}
  if(k==='{'||k==='}'){setBrush({hardness_permille:b.hardness_permille+(k==='}'?50:-50)});return true;}
  return false;}
// client pixel position of a region point on the ground (headless drivers and tests aim a real pointer with it)
E.groundScreen=function(x,y){if(!SC.ready)return null;const w=worldAt(x,y,0),c=new THREE.Vector3(w[0],w[1],w[2]).project(P.cam),r=P.renderer.domElement.getBoundingClientRect();
  return {x:r.left+(c.x+1)/2*r.width,y:r.top+(1-c.y)/2*r.height,front:c.z<1};};
// ---------- tool options strip (next to the truth badge; only while the tool is active) and the Terrain tab
function buildSculptStrip(){const s=add('div',{id:'sc-opts',role:'toolbar','aria-label':'Sculpt ground',hidden:''});
  s.appendChild(add('span',{class:'seg',id:'sc-modes'},TR.BRUSH_MODES.map(function(m,i){return add('button',{id:'sc-mode-'+m[0],text:m[1],title:m[1]+' ('+(i+1)+')'},[],function(b){b.onclick=function(){setBrush({mode:m[0]});};});})));
  [['radius','Radius',1,100,0.5,function(v){return {radius_mm:v*1000};}],['strength','Height',0.05,5,0.05,function(v){return {strength_mm:v*1000};}],
   ['hard','Full-strength core',0,100,5,function(v){return {hardness_permille:v*10};}],['passes','Passes',1,8,1,function(v){return {passes:v};}]].forEach(function(f){
    s.appendChild(add('label',{class:'scf',id:'sc-f-'+f[0]},[add('span',{text:f[1]}),add('input',{type:'range',id:'sc-'+f[0],min:f[2],max:f[3],step:f[4]},[],function(i){i.oninput=function(){setBrush(f[5](Number(i.value)));};}),add('b',{id:'sc-v-'+f[0]})]));});
  s.appendChild(add('span',{class:'chip',title:'Ground shaped here is authored by hand. It is not measured ground and is labelled so.'},[add('span',{text:'authored'})]));
  return s;}
function refreshSculpt(){const a=sculptAvail(),on=P.tool==='sculpt',b=SC.brush,rb=$('tool-sculpt');
  if(rb){rb.setAttribute('aria-disabled',a.ok?'false':'true');rb.classList.toggle('off',!a.ok);rb.title='Sculpt ground (B)'+(a.ok?'':': '+a.text);}
  if(on&&!a.ok&&!P.drag){P.tool='select';sculptShow();}                          // e.g. a building change arrived by Undo/Redo: the brush steps back and says why
  const s=$('sc-opts');if(s){s.hidden=P.tool!=='sculpt'||S3().tab!=='3d';
    TR.BRUSH_MODES.forEach(function(m){const e=$('sc-mode-'+m[0]);e.className=b.mode===m[0]?'on':'';e.setAttribute('aria-pressed',b.mode===m[0]?'true':'false');});
    const off=b.mode==='raise'||b.mode==='lower';$('sc-f-strength').hidden=!off;$('sc-f-passes').hidden=b.mode!=='smooth';
    [['radius',b.radius_mm/1000,' m'],['strength',b.strength_mm/1000,' m'],['hard',b.hardness_permille/10,' %'],['passes',b.passes,'']].forEach(function(f){const i=$('sc-'+f[0]);if(document.activeElement!==i)i.value=f[1];$('sc-v-'+f[0]).textContent=f[1]+f[2];});}
  if(SC.hatch)SC.hatch.visible=P.tool==='sculpt'&&!P.before;
  const pane=$('sc-pane');if(!pane)return;const x=ctxNow(),pend=TR.pendingStrokes(P.pending),sav=TR.savedStrokes(H.S.ops),n=pend.length+sav.length;
  const state=pend.length?'pending':sav.length?(x.compiledSha&&x.compiledSha===x.sha?'compiled':'saved'):'';
  const ver=P.compiled&&P.compiled.sha===x.sha&&sav.length?TR.verifiedText(P.compiled.verification):'';
  const sig=JSON.stringify([a,n,state,ver,P.tool==='sculpt',pend.map(function(o){return o.id;}),SC.evalErr]);if(sig===SC.paneSig)return;SC.paneSig=sig;pane.innerHTML='';
  pane.appendChild(add('h4',{text:'Ground layers'}));
  const hd=[];if(state)hd.push(dot(state));hd.push(add('b',{id:'sc-layer',text:'Hand sculpting ('+n+' stroke'+(n===1?'':'s')+')'}));if(state)hd.push(add('span',{class:'muted',text:state}));hd.push(add('span',{class:'sp'}));hd.push(add('span',{class:'chip',text:'authored'}));
  pane.appendChild(add('div',{class:'lay',id:'sc-row'},hd));
  pane.appendChild(add('p',{class:'muted',text:'Ground shaped here is authored by hand, not measured. The measured ground below is never changed: each stroke is a change saved on top of it.'}));
  if(n){const ul=add('div',{id:'sc-strokes'});const all=sav.map(function(o){return [o,x.compiledSha&&x.compiledSha===x.sha?'compiled':'saved'];}).concat(pend.map(function(o){return [o,'pending'];}));
    all.slice(-8).forEach(function(r){ul.appendChild(add('div',{class:'str'},[dot(r[1]),add('span',{text:TR.strokeWords(r[0])})]));});
    if(all.length>8)ul.insertBefore(add('div',{class:'muted',text:'+ '+(all.length-8)+' earlier'}),ul.firstChild);pane.appendChild(ul);}
  if(ver)pane.appendChild(add('p',{id:'sc-verified',text:ver}));
  else if(sav.length&&!pend.length)pane.appendChild(add('p',{class:'muted',id:'sc-unverified',text:'Not verified yet: the check runs in the compile that follows a save.'}));
  pane.appendChild(add('div',{class:'lay base'},[add('b',{text:'Measured ground'}),add('span',{class:'sp'}),add('span',{class:'muted',text:'source data, never changed'})]));
  if(!a.ok)pane.appendChild(add('p',{id:'sc-off',role:'note',text:a.text}));
  else{pane.appendChild(add('div',{class:'row'},[add('button',{id:'sc-go',text:P.tool==='sculpt'?'Brush is active':'Sculpt ground (B)'},[],function(bn){bn.disabled=P.tool==='sculpt';bn.onclick=function(){E.setTool('sculpt');};})]));
    pane.appendChild(add('p',{class:'muted',text:'The preview uses the compile\'s own arithmetic for the change. Buildings and trees on changed ground follow only in the compile, which also refuses a stroke that would move anything outside it.'}));}
  pane.appendChild(add('p',{class:'muted',text:'A saved stroke is taken back with "Take back last save". Not built yet: reordering, switching a layer off, one stroke at a time.'}));}
})();
