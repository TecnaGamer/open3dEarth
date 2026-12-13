// 3D art editor core (EDIT-8 M0/M1, EDIT-9 M2 materials). Engine-neutral: nothing here names a game engine or an engine material.
// A thin tool layer on the UI-1 viewer. The op log stays the only truth. Three layers of edit are shown, WYSIWYG, all through the SAME
// preview code: SAVED (ops already in the op log, "saved, not compiled"), PENDING (this page only, not saved) and the compiled release.
// Save sends ONE batch (add + supersede) through /api/batch (all or none). The page never writes a file.
(function(){
'use strict';
const E={};window.O3E_EDITOR=E;
const SNAP_MM=100;            // push-pull snaps to 10 cm; Shift = 1 m
let H=null;                    // host hooks from app.js (set in E.init)
const P={pending:{},undo:[],redo:[],saves:[],obj:null,feat:null,base:null,handle:null,before:false,drag:null,
  palette:{},checked:null,part:'all',lastMsg:'',compiled:null,compiledRoot:null,job:null};
E.state=P;
function clone(o){return JSON.parse(JSON.stringify(o));}
function $(id){return document.getElementById(id);}

// ---------- pure helpers (also used by tests through window.O3E_EDITOR)
E.levelsFromHeight=function(h_mm,storey_mm){return Math.max(1,Math.round(h_mm/(storey_mm||3000)));};
E.snap=function(v,step){return Math.round(v/step)*step;};
E.clampHeight=function(v){return Math.max(500,Math.min(500000,Math.round(v)));};
E.srgbToLinear=function(c8){const c=c8/255;return c<=0.04045?c/12.92:Math.pow((c+0.055)/1.055,2.4);};
E.hexRgb=function(h){return [parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];};
// base colour (linear) of a palette entry, times an optional tint multiplier (white = palette colour). Pure.
E.paletteColour=function(m,tint){const f=m.pbr.base_color_factor_ppm.slice(0,3).map(function(v){return v/1e6;});
  if(tint){const t=E.hexRgb(tint).map(E.srgbToLinear);return [f[0]*t[0],f[1]*t[1],f[2]*t[2]];}return f;};
E.opFor=function(key,fp,set,meta){const o={op:'building.set',target:{key:key},set:set};if(fp)o.target.fp=fp;
  if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;};
E.matOpFor=function(key,fp,part,set,meta){const o={op:'material.set',target:{key:key},part:part,set:set};if(fp)o.target.fp=fp;
  if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;};
// ONE entry shape for saved and pending state: {height_mm|levels, roof_colour, walls:{material,tint_srgb}, roof:{material,tint_srgb}}
// ops (saved) -> {key: entry}; later ops (sorted by id, as the log is) win per field
E.entriesFromOps=function(ops,author){
  const m={};(ops||[]).forEach(function(o){if(!o.target||!o.target.key)return;if(author&&o.author!==author)return;
    if(o.op==='building.set'){const e=m[o.target.key]=m[o.target.key]||{};const s=o.set||{};
      if(s.height_mm!==undefined){e.height_mm=s.height_mm;delete e.levels;}if(s.levels!==undefined){e.levels=s.levels;delete e.height_mm;}
      if(s.roof_colour!==undefined)e.roof_colour=s.roof_colour;}
    else if(o.op==='material.set'){const e=m[o.target.key]=m[o.target.key]||{};
      (o.part==='all'?['walls','roof']:[o.part]).forEach(function(p){e[p]=Object.assign({},e[p],o.set);});}});
  return m;};
// saved entry + pending entry -> effective entry (pending wins per field; height and levels stay exclusive)
E.mergeEntry=function(saved,pend){const e=clone(saved||{});const p=pend||{};
  if(p.height_mm!==undefined){e.height_mm=p.height_mm;delete e.levels;}if(p.levels!==undefined){e.levels=p.levels;delete e.height_mm;}
  if(p.roof_colour!==undefined)e.roof_colour=p.roof_colour;
  ['walls','roof'].forEach(function(k){if(p[k]){e[k]=Object.assign({},e[k],p[k]);if(!Object.keys(e[k]).length)delete e[k];}});return e;};
// one entry -> ops. walls and roof with the same material and tint become ONE part:'all' op. Deterministic order.
E.opsFromEntry=function(key,e,meta,fp){const ops=[],set={};
  if(e.height_mm!==undefined)set.height_mm=e.height_mm;else if(e.levels!==undefined)set.levels=e.levels;
  if(e.roof_colour!==undefined)set.roof_colour=e.roof_colour;
  if(Object.keys(set).length)ops.push(E.opFor(key,fp,set,meta));
  const w=e.walls&&Object.keys(e.walls).length?e.walls:null,r=e.roof&&Object.keys(e.roof).length?e.roof:null;
  if(w&&r&&JSON.stringify(w,Object.keys(w).sort())===JSON.stringify(r,Object.keys(r).sort()))ops.push(E.matOpFor(key,fp,'all',clone(w),meta));
  else{if(w)ops.push(E.matOpFor(key,fp,'walls',clone(w),meta));if(r)ops.push(E.matOpFor(key,fp,'roof',clone(r),meta));}
  return ops;};
E.opsFromPending=function(pending,meta,byKey){
  let out=[];Object.keys(pending).sort().forEach(function(k){const f=byKey&&byKey[k];out=out.concat(E.opsFromEntry(k,pending[k],meta,f&&f.geom?f.geom.fp:undefined));});return out;};
// status of one building: 'pending' | 'saved' | 'checked' | 'compiled' | 'release'  (priority in this order)
E.statusOf=function(key,pending,saved,ctx){ctx=ctx||{};
  if(pending&&pending[key]&&Object.keys(pending[key]).length)return 'pending';
  if(saved&&saved[key]&&Object.keys(saved[key]).length){if(ctx.compiledSha&&ctx.compiledSha===ctx.sha)return 'compiled';
    return ctx.checkedSha&&ctx.checkedSha===ctx.sha?'checked':'saved';}
  return 'release';};
E.STATUS_TEXT={pending:'PENDING (this page only, not saved)',saved:'SAVED in the op log, not compiled',
  checked:'SAVED and ops check passed, not compiled',compiled:'COMPILED (an ordinary compile of the edited source succeeded; not a check that nothing else changed)',release:'as compiled in the release'};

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
  // the handle: a cone above the roof, dragged vertically (push-pull)
  P.handle=new T.Mesh(new T.ConeGeometry(1.2,3,16),new T.MeshBasicMaterial({color:0xff7a00,depthTest:false}));
  P.handle.renderOrder=10;P.handle.visible=false;P.handle.userData.isHandle=true;P.scene.add(P.handle);
  const dom=P.renderer.domElement;
  dom.addEventListener('pointerdown',onDown);dom.addEventListener('pointermove',onMove);addEventListener('pointerup',onUp);
  addEventListener('keydown',function(e){if(S3().tab!=='3d')return;const z=(e.key==='z'||e.key==='Z')&&(e.ctrlKey||e.metaKey);
    if(z&&!e.shiftKey){e.preventDefault();E.undo();}else if(z||((e.key==='y')&&e.ctrlKey)){e.preventDefault();E.redo();}});
  buildPanel();refreshPanel();
  H.api('/api/materials').then(function(j){(j.materials||[]).forEach(function(m){P.palette[m.id]=m;});buildPalette();touchAll();});
  E.syncSaved();touchAll();            // saved ops of the log are shown from the first frame
};
function S3(){return H.S;}
// saved edits = ops of THIS session's author in the op log (other authors' ops are shown too, through the same function)
E.refresh=function(){touchAll();};
function makeEnv(){   // tiny sky-to-ground gradient, only so that metallic palette entries are not black in the preview (display only)
  const faces=[];for(let i=0;i<6;i++){const c=document.createElement('canvas');c.width=c.height=16;const g=c.getContext('2d');
    const gr=g.createLinearGradient(0,0,0,16);gr.addColorStop(0,i===2?'#e8f0f6':i===3?'#7a7466':'#cfdde8');gr.addColorStop(1,i===2?'#e8f0f6':i===3?'#7a7466':'#8a8478');g.fillStyle=gr;g.fillRect(0,0,16,16);faces.push(c);}
  const t=new THREE.CubeTexture(faces);t.encoding=THREE.sRGBEncoding;t.needsUpdate=true;return t;}
E.syncSaved=function(){P.saved=E.entriesFromOps(H.S.ops);P.mine=E.entriesFromOps(H.S.ops,H.S.session.author);};

// ---------- selection and preview
function featObject(f){let found=null;P.root.traverse(function(o){if(!found&&o.userData&&o.userData.feature_id===f.id)found=o;});return found;}
function meshesOf(o){const m=[];o.traverse(function(x){if(x.isMesh)m.push(x);});return m;}
function ensureOrig(o){if(!o.userData.o3eOrig)o.userData.o3eOrig=meshesOf(o).map(function(m){return {m:m,sy:m.scale.y,py:m.position.y,mat:m.material,geom:m.geometry};});return o.userData.o3eOrig;}
E.onSelect=function(f){
  P.feat=null;P.obj=null;P.base=null;P.handle&&(P.handle.visible=false);
  if(f&&f.class==='building'){const o=featObject(f);if(o){P.feat=f;P.obj=o;ensureOrig(o);
    const b=new THREE.Box3().setFromObject(o);P.base={minY:b.min.y,maxY:b.max.y,h:b.max.y-b.min.y,cx:(b.min.x+b.max.x)/2,cz:(b.min.z+b.max.z)/2,
      attr_h_mm:(f.attributes&&f.attributes.roof_mm!==undefined&&f.attributes.base_mm!==undefined)?f.attributes.roof_mm-f.attributes.base_mm:Math.round((b.max.y-b.min.y)*1000)};}}
  renderPreview();refreshPanel();
};
function effective(key){return P.before?{}:E.mergeEntry(P.saved&&P.saved[key],P.pending[key]);}
function curHeight(){if(!P.feat)return 0;const e=effective(P.feat.key);if(e.height_mm!==undefined)return e.height_mm;if(e.levels!==undefined)return e.levels*3000;return P.base?P.base.attr_h_mm:0;}
function curEntry(){return P.feat?E.mergeEntry(P.saved&&P.saved[P.feat.key],P.pending[P.feat.key]):{};}
// split a building mesh into a walls group and a roof group by face normal (roof = faces looking up). Display copy only.
function splitGeometry(geom){
  if(geom.userData&&geom.userData.o3eSplit)return geom;
  const pos=geom.getAttribute('position'),idx=geom.index?Array.from(geom.index.array):Array.from({length:pos.count},function(_,i){return i;});
  const w=[],r=[],a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3(),n=new THREE.Vector3();
  for(let t=0;t<idx.length;t+=3){a.fromBufferAttribute(pos,idx[t]);b.fromBufferAttribute(pos,idx[t+1]);c.fromBufferAttribute(pos,idx[t+2]);
    n.subVectors(c,b).cross(a.clone().sub(b)).normalize();(n.y>0.5?r:w).push(idx[t],idx[t+1],idx[t+2]);}
  const g=geom.clone();g.setIndex(w.concat(r));g.clearGroups();g.addGroup(0,w.length,0);g.addGroup(w.length,r.length,1);
  g.userData={o3eSplit:true};return g;}
function partMaterial(base,part){   // base material + the part's {material,tint_srgb} (+ legacy roof_colour for the roof) -> display material
  const e=part||{};let m=base.clone();
  if(e.material&&P.palette[e.material]){const p=P.palette[e.material],c=E.paletteColour(p,e.tint_srgb);m=new THREE.MeshStandardMaterial({
    metalness:p.pbr.metallic_permille/1000,roughness:p.pbr.roughness_permille/1000,flatShading:!!base.flatShading});m.color.setRGB(c[0],c[1],c[2]);
    if(P.env&&m.metalness>0){m.envMap=P.env;m.envMapIntensity=0.7;}}
  else if(e.tint_srgb&&m.color){const t=E.hexRgb(e.tint_srgb).map(E.srgbToLinear);m.color.setRGB(m.color.r*t[0],m.color.g*t[1],m.color.b*t[2]);}
  return m;}
// apply the EFFECTIVE edit (saved + pending) of ONE building to its display copy (never touches the release or the op log)
function showBuilding(f){
  const o=featObject(f);if(!o)return;const orig=ensureOrig(o),e=effective(f.key);
  orig.forEach(function(r){r.m.scale.y=r.sy;r.m.position.y=r.py;r.m.geometry=r.geom;r.m.material=r.mat;});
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
  o.updateMatrixWorld(true);
}
function buildingsWithEdits(){const ks={};Object.keys(P.saved||{}).forEach(function(k){ks[k]=1;});Object.keys(P.pending).forEach(function(k){ks[k]=1;});return Object.keys(ks);}
function renderPreview(){
  const seen={};
  H.S.feats.forEach(function(f){if(f.class!=='building')return;const o=featObject(f);if(!o)return;
    if(buildingsWithEdits().indexOf(f.key)>=0||o.userData.o3eOrig){seen[f.key]=1;showBuilding(f);}});
  placeHandle();
}
function placeHandle(){
  if(!P.feat||!P.obj){P.handle.visible=false;return;}
  const bb=new THREE.Box3().setFromObject(P.obj);P.handle.position.set(P.base.cx,bb.max.y+2.2,P.base.cz);
  const s=Math.max(1,P.cam.position.distanceTo(P.handle.position)/120);P.handle.scale.setScalar(s);P.handle.visible=!P.before;}
// ---------- history: PENDING edits only. One gesture = one undo entry (a snapshot of the pending map).
// Undo/Redo never touch the op log. "Undo last save" is the explicit, separate way back from a save (below).
function commit(mutator){P.undo.push(clone(P.pending));P.redo=[];mutator();renderPreview();refreshPanel();}
E.undo=function(){if(!P.undo.length)return;P.redo.push(clone(P.pending));P.pending=P.undo.pop();touchAll();};
E.redo=function(){if(!P.redo.length)return;P.undo.push(clone(P.pending));P.pending=P.redo.pop();touchAll();};
function showCompiled(){return !!(P.compiledRoot&&P.compiled&&P.compiled.sha===H.S.sha&&!Object.keys(P.pending).length&&!P.before);}
function applyView(){const c=showCompiled();if(P.compiledRoot)P.compiledRoot.visible=c;P.root.visible=!c;if(c&&P.handle)P.handle.visible=false;}
function touchAll(){renderPreview();refreshPanel();applyView();}
function pe(){return P.pending[P.feat.key]=P.pending[P.feat.key]||{};}
E.setHeight=function(mm){if(!P.feat)return;commit(function(){const e=pe();delete e.levels;e.height_mm=E.clampHeight(mm);});};
E.stepLevels=function(d){if(!P.feat)return;commit(function(){const e=pe();
  const cur=e.levels!==undefined?e.levels:E.levelsFromHeight(curHeight());delete e.height_mm;e.levels=Math.max(1,Math.min(200,cur+d));});};
E.setRoof=function(c){if(!P.feat)return;commit(function(){pe().roof_colour=c.toLowerCase();});};
// material.set (M2): part is 'walls' | 'roof' | 'all'; fields given are set, null clears one field of the pending entry
E.setMaterial=function(part,fields){if(!P.feat)return;commit(function(){const e=pe();
  (part==='all'?['walls','roof']:[part]).forEach(function(p){e[p]=Object.assign({},e[p]);Object.keys(fields).forEach(function(k){if(fields[k]===null)delete e[p][k];else e[p][k]=fields[k];});
    if(!Object.keys(e[p]).length)delete e[p];});});};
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
  const e=pe();delete e.levels;e.height_mm=v;P.dragMoved=true;showBuilding(P.feat);placeHandle();refreshPanel();}
function onUp(){
  if(!P.drag)return;P.drag=null;P.ctl.enabled=true;
  if(P.dragMoved){P.undo.push(P.snapshot);P.redo=[];}else{P.pending=P.snapshot;}
  P.snapshot=null;renderPreview();refreshPanel();}
// ---------- panel. LAYOUT RULE (EDIT-9 A4): every block has a reserved height and the action bar is first, so nothing moves when state changes.
function add(t,a,k,fn){const e=document.createElement(t);Object.keys(a||{}).forEach(function(n){if(n==='text')e.textContent=a[n];else e.setAttribute(n,a[n]);});(k||[]).forEach(function(c){e.appendChild(c);});if(fn)fn(e);return e;}
function buildPanel(){
  const h=$('editor');h.hidden=false;const L=E.look;h.innerHTML='';
  h.appendChild(add('h3',{text:'3D editor (preview is approximate)'}));
  // fixed action bar: always the first block, always the same buttons in the same order
  const bar=add('div',{class:'row bar',id:'ed-bar'});const host=$('ed-top');host.innerHTML='';
  bar.appendChild(add('button',{id:'ed-save',text:'Save edits'},[],function(b){b.onclick=E.save;}));
  bar.appendChild(add('button',{id:'ed-cert',text:'Compile edits',title:'runs an ordinary compile of the saved edits in the background and loads the compiled result'},[],function(b){b.onclick=E.compile;}));
  bar.appendChild(add('button',{id:'ed-undosave',text:'Undo last save',title:'removes the ops of your last save from the op log and restores the ops that save superseded'},[],function(b){b.onclick=E.undoSave;}));
  host.appendChild(bar);host.hidden=false;
  host.appendChild(add('div',{id:'ed-badge',class:'badge'}));
  host.appendChild(add('div',{id:'ed-msg',class:'msg'}));
  host.appendChild(add('pre',{id:'ed-result',class:'edres',text:'(Compile result appears here)'}));
  h.appendChild(add('div',{id:'ed-sel',class:'kv'}));
  const r1=add('div',{class:'row'});
  r1.appendChild(add('button',{id:'ed-hm',text:'-1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()-1000);};}));
  r1.appendChild(add('button',{id:'ed-hp',text:'+1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()+1000);};}));
  r1.appendChild(add('button',{id:'ed-lm',text:'- storey'},[],function(b){b.onclick=function(){E.stepLevels(-1);};}));
  r1.appendChild(add('button',{id:'ed-lp',text:'+ storey'},[],function(b){b.onclick=function(){E.stepLevels(1);};}));h.appendChild(r1);
  h.appendChild(add('label',{text:'roof colour'},[add('input',{type:'color',id:'ed-rc',value:'#aa5522'},[],function(i){i.onchange=function(){E.setRoof(i.value);};})]));
  h.appendChild(add('div',{class:'note',text:'Drag the orange cone above a selected building to push or pull its height (Shift = 1 m steps, otherwise 10 cm).'}));
  // materials
  h.appendChild(add('h3',{text:'Material (neutral palette)'}));
  const rp=add('div',{class:'row'});
  [['all','walls and roof'],['walls','walls'],['roof','roof']].forEach(function(p){rp.appendChild(add('button',{id:'ed-part-'+p[0],text:p[1]},[],function(b){b.onclick=function(){P.part=p[0];refreshPanel();};}));});
  h.appendChild(rp);
  h.appendChild(add('div',{id:'ed-pal',class:'pal'}));
  const rt=add('div',{class:'row'});
  rt.appendChild(add('label',{text:'tint (multiplies the palette colour; white = none)'},[add('input',{type:'color',id:'ed-tint',value:'#ffffff'},[],function(i){i.onchange=function(){E.setMaterial(P.part,{tint_srgb:i.value.toLowerCase()});};})]));
  rt.appendChild(add('button',{id:'ed-matclear',text:'Clear material and tint'},[],function(b){b.onclick=function(){E.setMaterial(P.part,{material:null,tint_srgb:null});};}));
  h.appendChild(rt);
  const r2=add('div',{class:'row'});
  r2.appendChild(add('button',{id:'ed-undo',text:'Undo (pending)'},[],function(b){b.onclick=E.undo;}));
  r2.appendChild(add('button',{id:'ed-redo',text:'Redo (pending)'},[],function(b){b.onclick=E.redo;}));
  r2.appendChild(add('button',{id:'ed-before',text:'Before / After'},[],function(b){b.onclick=E.toggleBefore;}));
  r2.appendChild(add('button',{id:'ed-clear',text:'Drop pending edit of this building'},[],function(b){b.onclick=E.clearOne;}));h.appendChild(r2);
  h.appendChild(add('div',{class:'note',text:'Undo and Redo act on pending edits only. Saved edits are removed with "Undo last save" or from the op log list below.'}));
  h.appendChild(add('h3',{text:'Look (preview only, not saved)'}));
  [['az','sun azimuth',0,360,1],['el','sun elevation',5,85,1],['exposure','exposure',0.4,2,0.05]].forEach(function(s){
    h.appendChild(add('label',{text:s[1]},[add('input',{type:'range',id:'ed-'+s[0],min:s[2],max:s[3],step:s[4],value:L[s[0]]},[],function(i){i.oninput=function(){L[s[0]]=Number(i.value);applyLook();};})]));});
  h.appendChild(add('div',{class:'note',text:'How it will differ in a given game or program is an adapter note (later milestone); the edits here never name one.'}));
}
function buildPalette(){
  const d=$('ed-pal');if(!d)return;d.innerHTML='';
  Object.keys(P.palette).sort().forEach(function(id){const m=P.palette[id];if(!m.building_surface)return;
    const s=m.srgb;d.appendChild(add('button',{class:'chip',id:'mat-'+id,title:id,text:m.label},[],function(b){
      b.style.borderLeft='14px solid rgb('+s[0]+','+s[1]+','+s[2]+')';b.onclick=function(){E.setMaterial(P.part,{material:id});};}));});
}
function ctxNow(){return {sha:H.S.sha,checkedSha:P.checked&&P.checked.ok?P.checked.sha:null,compiledSha:P.compiled?P.compiled.sha:null};}
function counts(){const c={pending:0,saved:0,checked:0,compiled:0},x=ctxNow();
  const keys={};Object.keys(P.saved||{}).forEach(function(k){keys[k]=1;});Object.keys(P.pending).forEach(function(k){keys[k]=1;});
  Object.keys(keys).forEach(function(k){const s=E.statusOf(k,P.pending,P.saved,x);if(c[s]!==undefined)c[s]++;});return c;}
function refreshPanel(){
  if(!$('ed-badge'))return;const c=counts(),f=P.feat;
  const st=f?E.statusOf(f.key,P.pending,P.saved,ctxNow()):null;
  $('ed-badge').textContent=(P.before?'BEFORE (release as compiled)':showCompiled()?'AFTER: compiled release '+P.compiled.release.slice(0,12):'APPROXIMATE preview, not compiled')+' | pending '+c.pending+' | saved, not compiled '+(c.saved+c.checked)+' | compiled '+c.compiled;
  $('ed-badge').className='badge '+(P.before?'before':st||'release');
  const e=curEntry();
  $('ed-sel').textContent=f?('building '+f.key+' | height '+curHeight()+' mm | levels '+(e.levels!==undefined?e.levels:E.levelsFromHeight(curHeight()))+' | state: '+E.STATUS_TEXT[st]+
    ' | walls '+matText(e.walls)+' | roof '+matText(e.roof)+(e.roof_colour?' | roof colour '+e.roof_colour:'')):'select a building in the 3D view';
  ['ed-hm','ed-hp','ed-lm','ed-lp','ed-rc','ed-clear','ed-matclear','ed-tint'].forEach(function(i){$(i).disabled=!f;});
  document.querySelectorAll('#ed-pal button').forEach(function(b){b.disabled=!f;});
  ['all','walls','roof'].forEach(function(p){$('ed-part-'+p).className=P.part===p?'on':'';});
  $('ed-undo').disabled=!P.undo.length;$('ed-redo').disabled=!P.redo.length;$('ed-save').disabled=!Object.keys(P.pending).length;
  $('ed-undosave').disabled=!P.saves.length||Object.keys(P.pending).length>0;
  $('ed-msg').textContent=P.lastMsg;
}
function matText(p){return p&&(p.material||p.tint_srgb)?((p.material||'release')+(p.tint_srgb?' tint '+p.tint_srgb:'')):'release';}
// ---------- save and certify (through the server; the browser never writes a file)
// Save = ONE batch: the new ops for every pending building, superseding THIS author's saved building.set / material.set ops on the same
// buildings (a second edit of a field must not conflict with the first). Nothing is lost on refusal: pending edits stay.
E.planSave=function(pending,savedOps,author,meta,byKey){
  const keys=Object.keys(pending).filter(function(k){return Object.keys(pending[k]).length;}).sort();
  const remove=[],removedOps=[];let ops=[];
  keys.forEach(function(k){const mine=(savedOps||[]).filter(function(o){return o.target&&o.target.key===k&&o.author===author&&(o.op==='building.set'||o.op==='material.set');});
    const merged=E.mergeEntry(E.entriesFromOps(mine)[k],pending[k]);mine.forEach(function(o){remove.push(o.id);removedOps.push(o);});
    const f=byKey&&byKey[k];ops=ops.concat(E.opsFromEntry(k,merged,meta,f&&f.geom?f.geom.fp:undefined));});
  return {ops:ops,remove:remove,removedOps:removedOps};};
E.save=async function(){
  const meta=Object.assign({intent:'correct',confidence:'observed'},H.cval?H.cval():{});
  const plan=E.planSave(P.pending,H.S.ops,H.S.session.author,meta,H.byKey());
  if(!plan.ops.length&&!plan.remove.length)return;
  const r=await H.api('/api/batch',{ops:plan.ops,remove:plan.remove,base_sha:H.S.sha});
  if(r.status==='OK'){P.saves.push({added:r.ids,removedOps:plan.removedOps});P.pending={};P.undo=[];P.redo=[];P.checked=null;
    H.showError('');$('error').textContent='';H.showResult(r);await H.reloadOps();E.syncSaved();P.lastMsg='Saved '+r.added+' op(s) to the op log (state: saved, not compiled).';touchAll();}
  else{P.lastMsg='Save refused: nothing was written; your pending edits are kept.';H.showError(r);refreshPanel();}
};
// Undo last save: ONE batch that removes what the save added and puts back what it superseded; the edits return to the pending set.
E.undoSave=async function(){
  if(!P.saves.length||Object.keys(P.pending).length)return;const s=P.saves[P.saves.length-1];
  const have={};H.S.ops.forEach(function(o){have[o.id]=1;});
  const rem=s.added.filter(function(i){return have[i];});
  const r=await H.api('/api/batch',{ops:s.removedOps,remove:rem,base_sha:H.S.sha});
  if(r.status==='OK'){P.saves.pop();P.checked=null;H.showError('');$('error').textContent='';H.showResult(r);await H.reloadOps();E.syncSaved();
    P.lastMsg='Last save undone: its ops were removed from the op log.';touchAll();}
  else{P.lastMsg='Undo last save refused: nothing was changed.';H.showError(r);refreshPanel();}
};
// Compile edits (EDIT-10): ops check first (cheap), then ONE background compile job on the server (/api/compile), polled; the compiled
// visual GLB is loaded as the "After" look. "compiled" means an ordinary compile of the saved source succeeded for this layer hash.
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
E.compile=async function(){
  if(P.job)return;P.job=true;$('ed-cert').disabled=true;const res=$('ed-result');const sha=H.S.sha;
  try{
    res.textContent='checking ...';const c=await H.api('/api/check',{});
    if(c.status!=='OK'){P.checked={ok:false,sha:sha};H.showResult({});H.showError(c);res.textContent='ops check FAILED: '+(c.code||'')+' '+(c.message||'');return;}
    P.checked={ok:true,sha:sha};H.showResult(c);
    const st=await H.api('/api/compile',{});
    if(st.status!=='OK'){H.showError(st);res.textContent='compile not started: '+(st.code||'');return;}
    let job=st.job;const t0=Date.now();
    while(job&&job.status==='running'){res.textContent='compiling in the background ... '+Math.round((Date.now()-t0)/1000)+' s (the editor stays usable)';await sleep(1000);
      const r=await H.api('/api/compile');job=r.job;}
    if(!job||job.status!=='done'){res.textContent='compile FAILED: '+((job&&job.message)||'unknown');H.showError({code:'COMPILE_FAILED',message:(job&&job.message)||''});return;}
    const g=await fetch('/api/compiled-glb',{headers:{'X-O3E-Token':H.token()}});const buf=await g.arrayBuffer();
    await new Promise(function(ok,bad){new THREE.GLTFLoader().parse(buf,'',function(gl){
      if(P.compiledRoot)P.scene.remove(P.compiledRoot);P.compiledRoot=gl.scene;P.compiledRoot.visible=false;P.scene.add(P.compiledRoot);ok();},bad);});
    P.compiled={sha:job.layer_sha,release:job.release,wall_s:job.wall_s};
    P.lastMsg='Compiled: an ordinary compile of the saved edits succeeded (release '+job.release.slice(0,12)+').';
    res.textContent='compiled OK | release '+job.release.slice(0,16)+' | '+job.wall_s+' s | layer sha '+String(job.layer_sha).slice(0,12)+
      '\n(an ordinary compile of the edited source succeeded and its visual output is shown; this is NOT a check that nothing else changed)';
  }catch(e){res.textContent='compile error: '+e;H.showError({code:'COMPILE_ERROR',message:String(e)});}
  finally{P.job=null;$('ed-cert').disabled=false;touchAll();}};
})();
