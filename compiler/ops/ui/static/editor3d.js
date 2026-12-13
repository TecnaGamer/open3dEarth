// 3D art editor core (EDIT-8, milestones M0 and M1). Engine-neutral: nothing here names a game engine or an engine material.
// A thin tool layer on the UI-1 viewer. The op log stays the only truth: this module keeps a PENDING edit set (display only),
// shows an APPROXIMATE preview of it, and Save sends ONE batch of o3e.ops/1 building.set ops through /api/batch (all or none).
(function(){
'use strict';
const E={};window.O3E_EDITOR=E;
const SNAP_MM=100;            // push-pull snaps to 10 cm; Shift = 1 m
let H=null;                    // host hooks from app.js (set in E.init)
const P={pending:{},undo:[],redo:[],obj:null,feat:null,base:null,handle:null,before:false,drag:null,saved:false};
E.state=P;
function clone(o){return JSON.parse(JSON.stringify(o));}
function $(id){return document.getElementById(id);}

// ---------- pure helpers (also used by tests through window.O3E_EDITOR)
E.levelsFromHeight=function(h_mm,storey_mm){return Math.max(1,Math.round(h_mm/(storey_mm||3000)));};
E.snap=function(v,step){return Math.round(v/step)*step;};
E.clampHeight=function(v){return Math.max(500,Math.min(500000,Math.round(v)));};
E.opFor=function(key,fp,set,meta){const o={op:'building.set',target:{key:key},set:set};if(fp)o.target.fp=fp;
  if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;};
// pending map -> op list, in key order (deterministic). One op per edited building; height and levels are never both set.
E.opsFromPending=function(pending,meta,byKey){
  return Object.keys(pending).sort().map(function(k){const e=pending[k],set={};
    if(e.height_mm!==undefined)set.height_mm=e.height_mm;else if(e.levels!==undefined)set.levels=e.levels;
    if(e.roof_colour!==undefined)set.roof_colour=e.roof_colour;
    const f=byKey&&byKey[k];return Object.keys(set).length?E.opFor(k,f&&f.geom?f.geom.fp:undefined,set,meta):null;}).filter(Boolean);};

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
  host.root.traverse(function(o){if(o.isMesh){o.castShadow=true;o.receiveShadow=true;
    if(o.material&&o.material.isMeshStandardMaterial){o.userData.baseColor=o.material.color.clone();}}});
  // the handle: a cone above the roof, dragged vertically (push-pull)
  P.handle=new T.Mesh(new T.ConeGeometry(1.2,3,16),new T.MeshBasicMaterial({color:0xff7a00,depthTest:false}));
  P.handle.renderOrder=10;P.handle.visible=false;P.handle.userData.isHandle=true;P.scene.add(P.handle);
  const dom=P.renderer.domElement;
  dom.addEventListener('pointerdown',onDown);dom.addEventListener('pointermove',onMove);addEventListener('pointerup',onUp);
  addEventListener('keydown',function(e){if(S3().tab!=='3d')return;const z=(e.key==='z'||e.key==='Z')&&(e.ctrlKey||e.metaKey);
    if(z&&!e.shiftKey){e.preventDefault();E.undo();}else if(z||((e.key==='y')&&e.ctrlKey)){e.preventDefault();E.redo();}});
  buildPanel();refreshPanel();
};
function S3(){return H.S;}

// ---------- selection and preview
function featObject(f){let found=null;P.root.traverse(function(o){if(!found&&o.userData&&o.userData.feature_id===f.id)found=o;});return found;}
function meshesOf(o){const m=[];o.traverse(function(x){if(x.isMesh)m.push(x);});return m;}
E.onSelect=function(f){
  restore(P.obj);P.feat=null;P.obj=null;P.base=null;P.handle&&(P.handle.visible=false);
  if(f&&f.class==='building'){const o=featObject(f);if(o){P.feat=f;P.obj=o;
    const b=new THREE.Box3().setFromObject(o);P.base={minY:b.min.y,maxY:b.max.y,h:b.max.y-b.min.y,cx:(b.min.x+b.max.x)/2,cz:(b.min.z+b.max.z)/2,
      attr_h_mm:(f.attributes&&f.attributes.roof_mm!==undefined&&f.attributes.base_mm!==undefined)?f.attributes.roof_mm-f.attributes.base_mm:Math.round((b.max.y-b.min.y)*1000)};
    if(!o.userData.o3eOrig){o.userData.o3eOrig=meshesOf(o).map(function(m){return {m:m,sy:m.scale.y,py:m.position.y,mat:m.material};});}}}
  renderPreview();refreshPanel();
};
function curHeight(){const e=P.feat&&P.pending[P.feat.key];if(e&&e.height_mm!==undefined)return e.height_mm;if(e&&e.levels!==undefined)return e.levels*3000;return P.base?P.base.attr_h_mm:0;}
function restore(o){if(!o||!o.userData.o3eOrig)return;}
// apply the pending edits of ONE building to its display copy (never touches the release or the op log)
function showBuilding(f){
  const o=featObject(f);if(!o||!o.userData.o3eOrig){return;}
  const e=P.before?null:P.pending[f.key],orig=o.userData.o3eOrig,b0=new THREE.Box3();
  let minY=Infinity,maxY=-Infinity;orig.forEach(function(r){r.m.scale.y=r.sy;r.m.position.y=r.py;});
  const bb=new THREE.Box3().setFromObject(o);minY=bb.min.y;maxY=bb.max.y;
  let k=1;if(e&&(e.height_mm!==undefined||e.levels!==undefined)){const h0=(f.attributes&&f.attributes.roof_mm!==undefined)?f.attributes.roof_mm-f.attributes.base_mm:(maxY-minY)*1000;
    const h1=e.height_mm!==undefined?e.height_mm:e.levels*3000;k=Math.max(0.01,h1/Math.max(1,h0));}
  orig.forEach(function(r){r.m.scale.y=r.sy*k;r.m.position.y=minY+(r.py-minY)*k;});   // scale about the wall base, LoD1 flat roof rule
  orig.forEach(function(r){const base=r.mat;if(e&&e.roof_colour&&base&&base.isMeshStandardMaterial){
      if(!r.tint){r.tint=base.clone();}r.tint.color.set(e.roof_colour);r.m.material=r.tint;}else r.m.material=r.mat;});
  o.updateMatrixWorld(true);
}
function renderPreview(){
  Object.keys(P.pending).forEach(function(k){const f=H.S.feats.find(function(x){return x.key===k;});if(f){if(!featObject(f))return;
    const o=featObject(f);if(!o.userData.o3eOrig)o.userData.o3eOrig=meshesOf(o).map(function(m){return {m:m,sy:m.scale.y,py:m.position.y,mat:m.material};});showBuilding(f);}});
  if(P.feat)showBuilding(P.feat);
  placeHandle();
}
function placeHandle(){
  if(!P.feat||!P.obj){P.handle.visible=false;return;}
  const bb=new THREE.Box3().setFromObject(P.obj);P.handle.position.set(P.base.cx,bb.max.y+2.2,P.base.cz);
  const s=Math.max(1,P.cam.position.distanceTo(P.handle.position)/120);P.handle.scale.setScalar(s);P.handle.visible=!P.before;}
// ---------- history: one gesture = one undo entry (a snapshot of the pending map)
function commit(mutator){P.undo.push(clone(P.pending));P.redo=[];mutator();P.saved=false;renderPreview();refreshPanel();}
E.undo=function(){if(!P.undo.length)return;P.redo.push(clone(P.pending));P.pending=P.undo.pop();touchAll();};
E.redo=function(){if(!P.redo.length)return;P.undo.push(clone(P.pending));P.pending=P.redo.pop();touchAll();};
function touchAll(){H.S.feats.forEach(function(f){if(f.class==='building'){const o=featObject(f);if(o&&o.userData.o3eOrig)showBuilding(f);}});renderPreview();refreshPanel();}
E.setHeight=function(mm){if(!P.feat)return;commit(function(){const e=P.pending[P.feat.key]=P.pending[P.feat.key]||{};delete e.levels;e.height_mm=E.clampHeight(mm);});};
E.stepLevels=function(d){if(!P.feat)return;commit(function(){const e=P.pending[P.feat.key]=P.pending[P.feat.key]||{};
  const cur=e.levels!==undefined?e.levels:E.levelsFromHeight(curHeight());delete e.height_mm;e.levels=Math.max(1,Math.min(200,cur+d));});};
E.setRoof=function(c){if(!P.feat)return;commit(function(){const e=P.pending[P.feat.key]=P.pending[P.feat.key]||{};e.roof_colour=c.toLowerCase();});};
E.clearOne=function(){if(!P.feat)return;commit(function(){delete P.pending[P.feat.key];});};
E.toggleBefore=function(){P.before=!P.before;touchAll();};
// ---------- handle drag (vertical push-pull on a camera-facing plane through the handle)
const ray=new THREE.Raycaster(),ndc=new THREE.Vector2();
function setRay(ev){const r=P.renderer.domElement.getBoundingClientRect();ndc.set((ev.clientX-r.left)/r.width*2-1,-((ev.clientY-r.top)/r.height)*2+1);ray.setFromCamera(ndc,P.cam);}
function planeY(ev){   // y of the point on the camera-facing vertical plane through the handle
  setRay(ev);const n=new THREE.Vector3(P.cam.position.x-P.drag.p0.x,0,P.cam.position.z-P.drag.p0.z).normalize();
  const pl=new THREE.Plane().setFromNormalAndCoplanarPoint(n,P.drag.p0),hit=new THREE.Vector3();return ray.ray.intersectPlane(pl,hit)?hit.y:null;}
function onDown(ev){
  if(S3().tab!=='3d'||!P.handle||!P.handle.visible)return;setRay(ev);
  if(ray.intersectObject(P.handle,false).length){P.drag={p0:P.handle.position.clone(),y0:null,h0:curHeight(),start:null};
    P.drag.y0=planeY(ev);P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.snapshot=clone(P.pending);P.dragMoved=false;}}
function onMove(ev){
  if(!P.drag)return;const y=planeY(ev);if(y===null)return;
  const dmm=(y-P.drag.y0)*1000,v=E.clampHeight(E.snap(P.drag.h0+dmm,ev.shiftKey?1000:SNAP_MM));
  const e=P.pending[P.feat.key]=P.pending[P.feat.key]||{};delete e.levels;e.height_mm=v;P.dragMoved=true;showBuilding(P.feat);placeHandle();refreshPanel();}
function onUp(){
  if(!P.drag)return;P.drag=null;P.ctl.enabled=true;
  if(P.dragMoved){P.undo.push(P.snapshot);P.redo=[];P.saved=false;}else{P.pending=P.snapshot;}
  P.snapshot=null;renderPreview();refreshPanel();}
// ---------- panel
function buildPanel(){
  const h=$('editor');h.hidden=false;
  const L=E.look;
  h.innerHTML='';
  const add=function(t,a,k,fn){const e=document.createElement(t);Object.keys(a||{}).forEach(function(n){if(n==='text')e.textContent=a[n];else e.setAttribute(n,a[n]);});(k||[]).forEach(function(c){e.appendChild(c);});if(fn)fn(e);return e;};
  h.appendChild(add('h3',{text:'3D editor (preview is approximate)'}));
  h.appendChild(add('div',{id:'ed-badge',class:'badge'}));
  h.appendChild(add('div',{id:'ed-sel',class:'kv'}));
  const r1=add('div',{class:'row'});
  r1.appendChild(add('button',{id:'ed-hm',text:'-1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()-1000);};}));
  r1.appendChild(add('button',{id:'ed-hp',text:'+1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()+1000);};}));
  r1.appendChild(add('button',{id:'ed-lm',text:'- storey'},[],function(b){b.onclick=function(){E.stepLevels(-1);};}));
  r1.appendChild(add('button',{id:'ed-lp',text:'+ storey'},[],function(b){b.onclick=function(){E.stepLevels(1);};}));h.appendChild(r1);
  h.appendChild(add('label',{text:'roof colour'},[add('input',{type:'color',id:'ed-rc',value:'#aa5522'},[],function(i){i.onchange=function(){E.setRoof(i.value);};})]));
  h.appendChild(add('div',{class:'note',text:'Drag the orange cone above a selected building to push or pull its height (Shift = 1 m steps, otherwise 10 cm).'}));
  const r2=add('div',{class:'row'});
  r2.appendChild(add('button',{id:'ed-undo',text:'Undo'},[],function(b){b.onclick=E.undo;}));
  r2.appendChild(add('button',{id:'ed-redo',text:'Redo'},[],function(b){b.onclick=E.redo;}));
  r2.appendChild(add('button',{id:'ed-before',text:'Before / After'},[],function(b){b.onclick=E.toggleBefore;}));
  r2.appendChild(add('button',{id:'ed-clear',text:'Drop edit of this building'},[],function(b){b.onclick=E.clearOne;}));h.appendChild(r2);
  const r3=add('div',{class:'row'});
  r3.appendChild(add('button',{id:'ed-save',text:'Save edits (one batch)'},[],function(b){b.onclick=E.save;}));
  r3.appendChild(add('button',{id:'ed-cert',text:'Compile and certify (ops check)'},[],function(b){b.onclick=E.certify;}));h.appendChild(r3);
  h.appendChild(add('h3',{text:'Look (preview only, not saved)'}));
  [['az','sun azimuth',0,360,1],['el','sun elevation',5,85,1],['exposure','exposure',0.4,2,0.05]].forEach(function(s){
    h.appendChild(add('label',{text:s[1]},[add('input',{type:'range',id:'ed-'+s[0],min:s[2],max:s[3],step:s[4],value:L[s[0]]},[],function(i){i.oninput=function(){L[s[0]]=Number(i.value);applyLook();};})]));});
  h.appendChild(add('div',{class:'note',text:'How it will differ in a given game or program is an adapter note (later milestone); the edits here never name one.'}));
}
function refreshPanel(){
  if(!$('ed-badge'))return;const n=Object.keys(P.pending).length;
  $('ed-badge').textContent=(P.before?'BEFORE (release as compiled)':'APPROXIMATE preview, not certified')+' | pending edits: '+n+(P.saved?' | saved to the op log, not yet re-compiled':'');
  $('ed-badge').className='badge '+(P.before?'before':'approx');
  const f=P.feat;$('ed-sel').textContent=f?('building '+f.key+' | height '+curHeight()+' mm | levels '+((P.pending[f.key]||{}).levels!==undefined?P.pending[f.key].levels:E.levelsFromHeight(curHeight()))+((P.pending[f.key])?' | edited':'')):'select a building in the 3D view';
  ['ed-hm','ed-hp','ed-lm','ed-lp','ed-rc','ed-clear'].forEach(function(i){$(i).disabled=!f;});
  $('ed-undo').disabled=!P.undo.length;$('ed-redo').disabled=!P.redo.length;$('ed-save').disabled=!n;
}
// ---------- save and certify (through the server; the browser never writes a file)
E.save=async function(){
  const meta=H.cval?H.cval():{confidence:'observed'};
  const ops=E.opsFromPending(P.pending,Object.assign({intent:'correct',confidence:'observed'},meta),H.byKey());
  if(!ops.length)return;
  const r=await H.api('/api/batch',{ops:ops,base_sha:H.S.sha});
  if(r.status==='OK'){P.pending={};P.undo=[];P.redo=[];P.saved=true;H.showError('');$('error').textContent='';H.showResult(r);await H.reloadOps();touchAll();}
  else H.showError(r);                       // refused: nothing was written, pending edits stay so nothing is lost
};
E.certify=async function(){$('result').textContent='checking ...';const r=await H.api('/api/check',{});if(r.status==='OK'){H.showResult(r);}else{H.showResult({});H.showError(r);}};
})();
