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
  palette:{},checked:null,part:'all',lastMsg:'',compiled:null,compiledRoot:null,job:null,
  tool:'select',hover:null,hoverText:'',ov:{},frame:null,ground:[]};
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
function withMeta(o,meta){if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;}
// kind (EDIT-11): the class of a road/footway/water/terrain feature; omitted for buildings (the /2 default), so building ops are unchanged
E.matOpFor=function(key,fp,part,set,meta,kind){const o={op:'material.set',target:{key:key},part:part,set:set};if(fp)o.target.fp=fp;
  if(kind&&kind!=='building')o.kind=kind;return withMeta(o,meta);};
E.SURFACES=['road','footway','water','terrain'];
E.isSurface=function(cls){return E.SURFACES.indexOf(cls)>=0;};
// tree ops of one entry: delete wins; a move is tree.move (at = new position, target.fp = release position); size is tree.set
E.treeOpsFromEntry=function(key,e,meta,at0){const ops=[],t={key:key};if(at0)t.fp=at0;
  if(e.del){ops.push(withMeta({op:'tree.delete',target:t},meta));return ops;}
  if(e.at&&at0&&(e.at[0]!==at0[0]||e.at[1]!==at0[1]))ops.push(withMeta({op:'tree.move',target:t,at:e.at},meta));
  const set={};if(e.height_mm!==undefined)set.height_mm=e.height_mm;if(e.crown_diameter_mm!==undefined)set.crown_diameter_mm=e.crown_diameter_mm;
  if(Object.keys(set).length)ops.push(withMeta({op:'tree.set',target:{key:key,fp:at0},set:set},meta));
  return ops;};
// least-squares similarity (rotation + scale + shift) from world metres (east=x, north=-z) to region mm: r = a*w + b (complex). pairs: [{rx,ry,wx,wz}]
E.fitFrame=function(pairs0){let pairs=pairs0.slice();let fr=null;
  for(let it=0;it<4;it++){fr=fitOnce(pairs);if(!fr)return null;const res=pairs.map(function(p){return fr.resid(p);});
    const med=res.slice().sort(function(a,b){return a-b;})[Math.floor(res.length/2)],lim=Math.max(0.5,3*med);
    const keep=pairs.filter(function(p,i){return res[i]<=lim;});if(keep.length===pairs.length||keep.length<3)break;pairs=keep;}
  return {ar:fr.ar,ai:fr.ai,rms_m:fr.rms_m,used:pairs.length,of:pairs0.length};};
// one least-squares pass; resid(p) = distance in metres between the mapped world point and the region point
function fitOnce(pairs){const n=pairs.length;if(n<2)return null;let mwx=0,mwy=0,mrx=0,mry=0;
  pairs.forEach(function(p){mwx+=p.wx;mwy+=-p.wz;mrx+=p.rx/1000;mry+=p.ry/1000;});mwx/=n;mwy/=n;mrx/=n;mry/=n;
  let nr=0,ni=0,d=0;pairs.forEach(function(p){const wx=p.wx-mwx,wy=-p.wz-mwy,rx=p.rx/1000-mrx,ry=p.ry/1000-mry;
    nr+=wx*rx+wy*ry;ni+=wx*ry-wy*rx;d+=wx*wx+wy*wy;});
  if(!(d>0))return null;const ar=nr/d,ai=ni/d;
  const resid=function(p){const wx=p.wx-mwx,wy=-p.wz-mwy,rx=p.rx/1000-mrx,ry=p.ry/1000-mry;return Math.hypot(ar*wx-ai*wy-rx,ar*wy+ai*wx-ry);};
  let res=0;pairs.forEach(function(p){const e=resid(p);res+=e*e;});return {ar:ar,ai:ai,rms_m:Math.sqrt(res/n),resid:resid};}
// world delta (dx east, dz as glTF z) -> region delta mm, and back. Rotation/scale only (a shift cancels in a delta).
E.worldToRegionDelta=function(fr,dx,dz){const wy=-dz;return [Math.round(1000*(fr.ar*dx-fr.ai*wy)),Math.round(1000*(fr.ai*dx+fr.ar*wy))];};
E.regionToWorldDelta=function(fr,drx,dry){const x=drx/1000,y=dry/1000,d=fr.ar*fr.ar+fr.ai*fr.ai;const wx=(fr.ar*x+fr.ai*y)/d,wy=(fr.ar*y-fr.ai*x)/d;return [wx,-wy];};
E.clampTree=function(h,c){return {height_mm:Math.max(1000,Math.min(60000,Math.round(h))),crown_diameter_mm:Math.max(500,Math.min(40000,Math.round(c)))};};
// ONE entry shape for saved and pending state: {height_mm|levels, roof_colour, walls:{material,tint_srgb}, roof:{material,tint_srgb}}
// trees: {at:[x,y] (tree.move), height_mm, crown_diameter_mm (tree.set), del:true (tree.delete)}
// ops (saved) -> {key: entry}; later ops (sorted by id, as the log is) win per field
E.entriesFromOps=function(ops,author){
  const m={};(ops||[]).forEach(function(o){if(!o.target||!o.target.key)return;if(author&&o.author!==author)return;
    if(o.op==='building.set'){const e=m[o.target.key]=m[o.target.key]||{};const s=o.set||{};
      if(s.height_mm!==undefined){e.height_mm=s.height_mm;delete e.levels;}if(s.levels!==undefined){e.levels=s.levels;delete e.height_mm;}
      if(s.roof_colour!==undefined)e.roof_colour=s.roof_colour;if(s.roof!==undefined)e.roofshape=s.roof;}
    else if(o.op==='material.set'){const e=m[o.target.key]=m[o.target.key]||{};
      (o.part==='all'?['walls','roof']:[o.part]).forEach(function(p){e[p]=Object.assign({},e[p],o.set);});}
    else if(o.op==='tree.move'){(m[o.target.key]=m[o.target.key]||{}).at=o.at;}
    else if(o.op==='tree.set'){Object.assign(m[o.target.key]=m[o.target.key]||{},o.set);}
    else if(o.op==='tree.delete'){(m[o.target.key]=m[o.target.key]||{}).del=true;}});
  return m;};
// saved entry + pending entry -> effective entry (pending wins per field; height and levels stay exclusive)
E.mergeEntry=function(saved,pend){const e=clone(saved||{});const p=pend||{};
  if(p.height_mm!==undefined){e.height_mm=p.height_mm;delete e.levels;}if(p.levels!==undefined){e.levels=p.levels;delete e.height_mm;}
  if(p.roof_colour!==undefined)e.roof_colour=p.roof_colour;if(p.roofshape!==undefined)e.roofshape=p.roofshape;
  if(p.crown_diameter_mm!==undefined)e.crown_diameter_mm=p.crown_diameter_mm;if(p.at!==undefined)e.at=p.at;if(p.del!==undefined)e.del=p.del;
  ['walls','roof'].forEach(function(k){if(p[k]){e[k]=Object.assign({},e[k],p[k]);Object.keys(e[k]).forEach(function(f){if(e[k][f]===null)delete e[k][f];});if(!Object.keys(e[k]).length)delete e[k];}});return e;};
// EDIT-15 15: remove from a SAVED entry every field the pending entry overrides or explicitly removes (a null field). Pure.
E.stripEntry=function(old,pend){const e=clone(old||{}),p=pend||{},carry={};
  if(p.height_mm!==undefined||p.levels!==undefined){delete e.height_mm;delete e.levels;}
  ['roof_colour','roofshape','at','del'].forEach(function(k){if(p[k]!==undefined)delete e[k];});
  if(p.crown_diameter_mm!==undefined)delete e.crown_diameter_mm;
  if(p.del)Object.keys(e).forEach(function(k){delete e[k];});
  // a part (walls / roof) the pending entry touches is superseded as a whole; its OTHER fields are carried into the new op so nothing is lost
  ['walls','roof'].forEach(function(k){if(p[k]&&e[k]){carry[k]=Object.assign({},e[k]);delete e[k];}});
  return {rest:e,carry:carry};};
E.metaOf=function(o){const m={};['intent','confidence','why'].forEach(function(k){if(o[k]!==undefined)m[k]=o[k];});return m;};
// one entry -> ops. walls and roof with the same material and tint become ONE part:'all' op. Deterministic order.
E.opsFromEntry=function(key,e,meta,fp,cls){const ops=[],set={};e=E.mergeEntry({},e);   // nulls (explicit removals) never become ops
  if(cls==='tree')return E.treeOpsFromEntry(key,e,meta,fp);
  if(E.isSurface(cls)){const p=e.walls&&Object.keys(e.walls).length?e.walls:e.roof;return p&&Object.keys(p).length?[E.matOpFor(key,undefined,'all',clone(p),meta,cls)]:[];}
  if(e.height_mm!==undefined)set.height_mm=e.height_mm;else if(e.levels!==undefined)set.levels=e.levels;
  if(e.roof_colour!==undefined)set.roof_colour=e.roof_colour;if(e.roofshape!==undefined)set.roof=e.roofshape;
  if(Object.keys(set).length)ops.push(E.opFor(key,fp,set,meta));
  const w=e.walls&&Object.keys(e.walls).length?e.walls:null,r=e.roof&&Object.keys(e.roof).length?e.roof:null;
  if(w&&r&&JSON.stringify(w,Object.keys(w).sort())===JSON.stringify(r,Object.keys(r).sort()))ops.push(E.matOpFor(key,fp,'all',clone(w),meta));
  else{if(w)ops.push(E.matOpFor(key,fp,'walls',clone(w),meta));if(r)ops.push(E.matOpFor(key,fp,'roof',clone(r),meta));}
  return ops;};
E.fpOf=function(f){return f?(f.geom?f.geom.fp:f.class==='tree'?f.at:undefined):undefined;};
E.opsFromPending=function(pending,meta,byKey){
  let out=[];Object.keys(pending).sort().forEach(function(k){const f=byKey&&byKey[k];out=out.concat(E.opsFromEntry(k,pending[k],meta,E.fpOf(f),f&&f.class));});return out;};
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
  dom.addEventListener('pointerdown',onDown);dom.addEventListener('pointermove',function(ev){onMove(ev);onHover(ev);});addEventListener('pointerup',onUp);
  addEventListener('keydown',onKey);
  // ground (terrain tiles) for tree moves, and the world -> region frame (least squares over the buildings and trees of the release)
  host.root.traverse(function(o){if(o.userData&&o.userData.class==='terrain')P.ground.push(o);});
  P.frame=fitScene();
  buildPanel();refreshPanel();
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
function featObject(f){let found=null;P.root.traverse(function(o){if(!found&&o.userData&&o.userData.feature_id===f.id)found=o;});return found;}
function meshesOf(o){const m=[];o.traverse(function(x){if(x.isMesh)m.push(x);});return m;}
function ensureOrig(o){if(!o.userData.o3eOrig){const b=new THREE.Box3().setFromObject(o);o.userData.o3eAnchor={cx:(b.min.x+b.max.x)/2,cz:(b.min.z+b.max.z)/2,minY:b.min.y};}
  if(!o.userData.o3eOrig)o.userData.o3eOrig=meshesOf(o).map(function(m){return {m:m,sx:m.scale.x,sy:m.scale.y,sz:m.scale.z,px:m.position.x,py:m.position.y,pz:m.position.z,mat:m.material,geom:m.geometry};});return o.userData.o3eOrig;}
function resetOrig(o){ensureOrig(o).forEach(function(r){r.m.scale.set(r.sx,r.sy,r.sz);r.m.position.set(r.px,r.py,r.pz);r.m.geometry=r.geom;r.m.material=r.mat;});o.visible=true;o.updateMatrixWorld(true);}
// feature node (class, key) of the picked GLB node -> the editable feature, or null with the reason it is not editable
E.featureOfNode=function(ud){return ud&&ud.feature_id&&H.S.byId[ud.feature_id]||null;};
E.isVisible=function(o){return isVisible(o);};   // EDIT-15 14: picking/selection only ever sees the DISPLAYED root (a hidden compiled or preview root is never hit)
E.notEditableReason=function(cls){const ne=(H&&H.S.session&&H.S.session.not_editable)||{};return ne[cls]||('class '+cls+' is not an editable feature');};
E.onSelect=function(f){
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
E.roofClean=function(r){const o={shape:r.shape};
  if(r.shape==='flat')return o;
  if(r.pitch_deg!==undefined)o.pitch_deg=Math.max(5,Math.min(60,Math.round(r.pitch_deg)));else if(r.height_mm!==undefined)o.height_mm=Math.max(300,Math.min(30000,Math.round(r.height_mm)));
  if(r.orientation_deg!==undefined&&r.shape!=='pyramidal')o.orientation_deg=((Math.round(r.orientation_deg)%360)+360)%360;return o;};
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
  placeHandle();syncOverlays();
}
function placeHandle(){
  if(!P.feat||!P.obj||P.feat.class!=='building'||P.tool!=='height'){P.handle.visible=false;return;}
  const bb=new THREE.Box3().setFromObject(P.obj);P.handle.position.set(P.base.cx,bb.max.y+2.2,P.base.cz);
  const s=Math.max(1,P.cam.position.distanceTo(P.handle.position)/120);P.handle.scale.setScalar(s);P.handle.visible=!P.before;}
// ---------- hover and selection highlight: translucent copies of the feature's own meshes (never part of picking)
const OV={hover:{color:0xffe000,opacity:0.38},sel:{color:0xff7a00,opacity:0.42}};
function overlayFor(kind,obj){
  if(P.ov[kind]){P.scene.remove(P.ov[kind]);P.ov[kind]=null;}
  if(!obj||!isVisible(obj))return;obj.updateMatrixWorld(true);const g=new THREE.Group();g.userData.isHandle=true;
  meshesOf(obj).forEach(function(m){const c=new THREE.Mesh(m.geometry,new THREE.MeshBasicMaterial({color:OV[kind].color,transparent:true,opacity:OV[kind].opacity,
    side:THREE.DoubleSide,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));
    c.matrixAutoUpdate=false;c.matrix.copy(m.matrixWorld);c.matrixWorld.copy(m.matrixWorld);c.raycast=function(){};c.userData.isHandle=true;g.add(c);});
  g.raycast=function(){};P.scene.add(g);P.ov[kind]=g;}
function syncOverlays(){if(!P.scene)return;overlayFor('sel',P.feat&&!P.before?P.obj:null);
  const h=P.hover&&(!P.feat||P.hover.id!==P.feat.id)?featObject(P.hover):null;overlayFor('hover',h);}
function nodeAt(ev){setRay(ev);const hits=ray.intersectObjects(P.root.children,true).filter(function(x){return !x.object.userData.isHandle&&isVisible(x.object);});
  for(let i=0;i<hits.length;i++){let o=hits[i].object;while(o&&!(o.userData&&o.userData.feature_id))o=o.parent;if(o)return {node:o,point:hits[i].point};}return null;}
let hoverBusy=false;
function onHover(ev){if(S3().tab!=='3d'||P.drag||hoverBusy||showCompiled())return;hoverBusy=true;
  requestAnimationFrame(function(){hoverBusy=false;const h=nodeAt(ev);let f=null,txt='';
    if(h){f=E.featureOfNode(h.node.userData);const u=h.node.userData;txt=f?(f.class+' '+fk(f)+(P.feat&&P.feat.id===f.id?' (selected)':' - click to select')):(u.class+' '+(u.key||'')+' - not editable: '+E.notEditableReason(u.class));}
    const id=f?f.id:null;if((P.hover&&P.hover.id)!==id){P.hover=f;syncOverlays();}P.hoverText=txt;refreshStatus();});}
// ---------- tools (EDIT-11): ONE active tool; its section of the panel is the only one shown
E.TOOLS=[['select','Select','V','click a feature to select it'],['height','Height','H','drag the orange cone, or use the buttons'],
  ['tree','Move tree','T','drag the selected tree on the ground; resize or delete it'],['material','Material','M','pick a palette material and a tint']];
E.setTool=function(t){if(!E.TOOLS.some(function(x){return x[0]===t;}))return;P.tool=t;if(P.drag)cancelDrag();placeHandle();refreshPanel();};
function toolHint(){const f=P.feat,t=P.tool;
  if(t==='select')return f?'selected '+f.class+'; choose Height, Move tree or Material to edit it':'click a building, tree, road, footway, water or ground tile';
  if(t==='height')return !f?'Height: select a building first':f.class!=='building'?'Height works on buildings only':'drag the orange cone, or press the +/- buttons';
  if(t==='tree')return !f?'Move tree: select a tree first':f.class!=='tree'?'Move tree works on trees only':'drag the tree on the ground; Del deletes it';
  return !f?'Material: select a building, road, footway, water or ground tile first':f.class==='tree'?'trees have no material in the op model':'pick a material and a tint';}
function refreshStatus(){const e=$('ed-status');if(!e)return;const T=E.TOOLS.filter(function(x){return x[0]===P.tool;})[0];
  e.textContent='Tool: '+T[1]+' ('+T[2]+')  |  '+(P.hoverText||toolHint())+'  |  Esc deselect, Del delete tree, Ctrl+Z undo';}
function isTyping(ev){const t=ev.target;return t&&(t.tagName==='INPUT'&&t.type!=='color'&&t.type!=='range'||t.tagName==='TEXTAREA'||t.tagName==='SELECT');}
function onKey(ev){if(S3().tab!=='3d')return;const k=ev.key,z=(k==='z'||k==='Z')&&(ev.ctrlKey||ev.metaKey);
  if(z&&!ev.shiftKey){ev.preventDefault();E.undo();return;}if(z||((k==='y')&&ev.ctrlKey)){ev.preventDefault();E.redo();return;}
  if(isTyping(ev)||ev.ctrlKey||ev.metaKey||ev.altKey)return;
  if(k==='Escape'){if(P.drag)cancelDrag();else if(P.feat)H.select(null);else E.setTool('select');ev.preventDefault();return;}
  if(k==='Delete'||k==='Backspace'){ev.preventDefault();E.deleteSelected();return;}
  const t={v:'select',h:'height',t:'tree',m:'material'}[String(k).toLowerCase()];if(t)E.setTool(t);}
function cancelDrag(){if(!P.drag)return;P.pending=P.snapshot||P.pending;P.snapshot=null;P.drag=null;P.ctl.enabled=true;P.dragMoved=false;renderPreview();refreshPanel();}
// ---------- history: PENDING edits only. One gesture = one undo entry (a snapshot of the pending map).
// Undo/Redo never touch the op log. "Undo last save" is the explicit, separate way back from a save (below).
function commit(mutator){if(P.saving){P.lastMsg='A save is in progress; try again in a moment.';refreshPanel();return;}P.undo.push(clone(P.pending));P.redo=[];mutator();renderPreview();refreshPanel();}
E.undo=function(){if(!P.undo.length)return;P.redo.push(clone(P.pending));P.pending=P.undo.pop();touchAll();};
E.redo=function(){if(!P.redo.length)return;P.undo.push(clone(P.pending));P.pending=P.redo.pop();touchAll();};
function showCompiled(){return !!(P.compiledRoot&&P.compiled&&P.compiled.sha===H.S.sha&&!Object.keys(P.pending).length&&!P.before);}
function applyView(){const c=showCompiled();if(P.compiledRoot)P.compiledRoot.visible=c;P.root.visible=!c;if(c&&P.handle)P.handle.visible=false;
  if(P.ov.sel)P.ov.sel.visible=!c;if(P.ov.hover)P.ov.hover.visible=!c;}
function touchAll(){renderPreview();refreshPanel();applyView();}
function pe(){return P.pending[fk(P.feat)]=P.pending[fk(P.feat)]||{};}
function needs(cls,what){if(P.feat&&P.feat.class===cls)return true;P.lastMsg=what+' needs a selected '+cls+'.';refreshPanel();return false;}
E.setHeight=function(mm){if(!P.feat||P.feat.class!=='building')return;commit(function(){const e=pe();delete e.levels;e.height_mm=E.clampHeight(mm);});};
E.stepLevels=function(d){if(!P.feat||P.feat.class!=='building')return;commit(function(){const e=pe();
  const cur=e.levels!==undefined?e.levels:E.levelsFromHeight(curHeight());delete e.height_mm;e.levels=Math.max(1,Math.min(200,cur+d));});};
E.setRoof=function(c){if(!P.feat||P.feat.class!=='building')return;commit(function(){pe().roof_colour=c.toLowerCase();});};
// material.set: buildings take part 'walls' | 'roof' | 'all'; a surface (road, footway, water, ground tile) is always 'all'. null clears one field.
E.setMaterial=function(part,fields){if(!P.feat||P.feat.class==='tree')return;if(P.feat.class!=='building')part='all';
  commit(function(){const e=pe();
  (part==='all'?['walls','roof']:[part]).forEach(function(p){e[p]=Object.assign({},e[p]);Object.keys(fields).forEach(function(k){e[p][k]=fields[k];});
    if(!Object.keys(e[p]).length)delete e[p];});});};
// trees: size (tree.set), delete (tree.delete); the move is a ground drag (tree.move)
E.stepTree=function(field,d){if(!P.feat||P.feat.class!=='tree')return;commit(function(){const e=pe(),cur=curEntry(),t=P.feat.tree||{};
  const c=E.clampTree(cur.height_mm!==undefined?cur.height_mm:t.height_mm,cur.crown_diameter_mm!==undefined?cur.crown_diameter_mm:t.crown_diameter_mm);
  c[field]+=d;const k=E.clampTree(c.height_mm,c.crown_diameter_mm);e.height_mm=k.height_mm;e.crown_diameter_mm=k.crown_diameter_mm;});};
E.deleteSelected=function(){if(!P.feat){P.lastMsg='Nothing selected.';refreshPanel();return;}
  if(P.feat.class!=='tree'){P.lastMsg='Only trees can be deleted. A '+P.feat.class+' cannot be removed (its geometry comes from the source data).';refreshPanel();return;}
  commit(function(){pe().del=true;});};
E.clearOne=function(){if(!P.feat)return;commit(function(){delete P.pending[fk(P.feat)];});};
E.toggleBefore=function(){P.before=!P.before;touchAll();};
// ---------- drags: the height handle (vertical push-pull on a camera-facing plane) and a tree on the ground
const ray=new THREE.Raycaster(),ndc=new THREE.Vector2();
function setRay(ev){const r=P.renderer.domElement.getBoundingClientRect();ndc.set((ev.clientX-r.left)/r.width*2-1,-((ev.clientY-r.top)/r.height)*2+1);ray.setFromCamera(ndc,P.cam);}
function planeY(ev){   // y of the point on the camera-facing vertical plane through the handle
  setRay(ev);const n=new THREE.Vector3(P.cam.position.x-P.drag.p0.x,0,P.cam.position.z-P.drag.p0.z).normalize();
  const pl=new THREE.Plane().setFromNormalAndCoplanarPoint(n,P.drag.p0),hit=new THREE.Vector3();return ray.ray.intersectPlane(pl,hit)?hit.y:null;}
function groundPoint(ev,y0){setRay(ev);const h=P.ground.length?ray.intersectObjects(P.ground,true)[0]:null;if(h)return h.point.clone();
  const hit=new THREE.Vector3();return ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,1,0),-y0),hit)?hit:null;}
function onDown(ev){
  if(S3().tab!=='3d'||ev.button!==0||P.saving)return;
  if(P.handle&&P.handle.visible){setRay(ev);
    if(ray.intersectObject(P.handle,false).length){P.drag={kind:'height',p0:P.handle.position.clone(),y0:null,h0:curHeight(),start:null};
      P.drag.y0=planeY(ev);P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.snapshot=clone(P.pending);P.dragMoved=false;return;}}
  if(P.tool==='tree'&&P.feat&&P.feat.class==='tree'&&P.obj&&!P.before&&!showCompiled()&&P.frame){setRay(ev);
    const o=P.obj;if(o.visible!==false&&ray.intersectObject(o,true).length){const a=o.userData.o3eAnchor;const g=groundPoint(ev,a.minY);
      if(!g)return;const e=curEntry();P.drag={kind:'tree',g0:g,at0:(e.at||P.feat.at).slice()};
      P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.snapshot=clone(P.pending);P.dragMoved=false;}}}
function onMove(ev){
  if(!P.drag)return;
  if(P.drag.kind==='height'){const y=planeY(ev);if(y===null)return;
    const dmm=(y-P.drag.y0)*1000,v=E.clampHeight(E.snap(P.drag.h0+dmm,ev.shiftKey?1000:SNAP_MM));
    const e=pe();delete e.levels;e.height_mm=v;P.dragMoved=true;showBuilding(P.feat);placeHandle();syncOverlays();refreshPanel();return;}
  const a=P.obj.userData.o3eAnchor,g=groundPoint(ev,a?a.minY:0);if(!g)return;
  const d=E.worldToRegionDelta(P.frame,g.x-P.drag.g0.x,g.z-P.drag.g0.z),bb=H.S.session.bbox_mm;
  const at=[Math.max(bb[0]+1000,Math.min(bb[2]-1000,E.snap(P.drag.at0[0]+d[0],SNAP_MM))),Math.max(bb[1]+1000,Math.min(bb[3]-1000,E.snap(P.drag.at0[1]+d[1],SNAP_MM)))];
  const e=pe();if(at[0]===P.feat.at[0]&&at[1]===P.feat.at[1])delete e.at;else e.at=at;P.dragMoved=true;showTree(P.feat);syncOverlays();refreshPanel();}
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
  // tool palette: four tools, one shown section
  const tp=add('div',{class:'row tools',id:'ed-tools'});
  E.TOOLS.forEach(function(t){tp.appendChild(add('button',{id:'tool-'+t[0],text:t[1]+' ('+t[2]+')',title:t[3]},[],function(b){b.onclick=function(){E.setTool(t[0]);};}));});
  h.appendChild(tp);
  h.appendChild(add('div',{id:'ed-sel',class:'kv'}));
  // Select
  const s0=add('div',{id:'sec-select'});
  s0.appendChild(add('div',{class:'note',text:'Select: click a building, tree, road, footway, water body or ground tile. Hover shows what is under the pointer.'}));
  s0.appendChild(add('div',{class:'note',id:'ed-notedit',text:''}));
  h.appendChild(s0);
  // Height
  const s1=add('div',{id:'sec-height'});
  const r1=add('div',{class:'row'});
  r1.appendChild(add('button',{id:'ed-hm',text:'-1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()-1000);};}));
  r1.appendChild(add('button',{id:'ed-hp',text:'+1 m'},[],function(b){b.onclick=function(){E.setHeight(curHeight()+1000);};}));
  r1.appendChild(add('button',{id:'ed-lm',text:'- storey'},[],function(b){b.onclick=function(){E.stepLevels(-1);};}));
  r1.appendChild(add('button',{id:'ed-lp',text:'+ storey'},[],function(b){b.onclick=function(){E.stepLevels(1);};}));s1.appendChild(r1);
  s1.appendChild(add('label',{text:'roof colour'},[add('input',{type:'color',id:'ed-rc',value:'#aa5522'},[],function(i){i.onchange=function(){E.setRoof(i.value);};})]));
  const rr=add('div',{class:'row',id:'ed-roofrow'});
  rr.appendChild(add('label',{text:'roof shape '},[add('select',{id:'ed-rshape'},E.ROOF_SHAPES.map(function(x){return add('option',{value:x,text:E.ROOF_LABEL[x]});}),function(sel){sel.onchange=function(){E.setRoofShape(sel.value);};})]));
  rr.appendChild(add('label',{text:' pitch deg '},[add('input',{type:'number',id:'ed-rpitch',min:'5',max:'60',value:'30',style:'width:4em'},[],function(i){i.onchange=function(){E.setRoofField('pitch_deg',parseInt(i.value,10));};})]));
  rr.appendChild(add('label',{text:' rise mm '},[add('input',{type:'number',id:'ed-rrise',min:'300',max:'30000',step:'100',style:'width:5em'},[],function(i){i.onchange=function(){E.setRoofField('height_mm',parseInt(i.value,10));};})]));
  rr.appendChild(add('button',{id:'ed-rrm',text:'turn -15'},[],function(b){b.onclick=function(){E.rotateRoof(-15);};}));
  rr.appendChild(add('button',{id:'ed-rrp',text:'turn +15'},[],function(b){b.onclick=function(){E.rotateRoof(15);};}));
  s1.appendChild(rr);s1.appendChild(add('div',{class:'note',id:'ed-roofnote',text:''}));
  s1.appendChild(add('div',{class:'note',text:'Drag the orange cone above a selected building to push or pull its height (Shift = 1 m steps, otherwise 10 cm).'}));
  h.appendChild(s1);
  // Move tree
  const s2=add('div',{id:'sec-tree'});
  s2.appendChild(add('div',{class:'note',text:'Drag the selected tree on the ground to move it (10 cm steps). Species class is not an editable field of the op model: a tree has a position, a height and a crown diameter. The preview draws the trunk proxy of the release (height scales it); the crown shows after Compile edits.'}));
  const rt1=add('div',{class:'row'});
  [['ed-thm','height -1 m','height_mm',-1000],['ed-thp','height +1 m','height_mm',1000],['ed-tcm','crown -1 m','crown_diameter_mm',-1000],['ed-tcp','crown +1 m','crown_diameter_mm',1000]].forEach(function(b){
    rt1.appendChild(add('button',{id:b[0],text:b[1]},[],function(x){x.onclick=function(){E.stepTree(b[2],b[3]);};}));});s2.appendChild(rt1);
  const rt2=add('div',{class:'row'});
  rt2.appendChild(add('button',{id:'ed-tdel',text:'Delete tree (Del)'},[],function(b){b.onclick=E.deleteSelected;}));s2.appendChild(rt2);
  h.appendChild(s2);
  // Material
  const s3=add('div',{id:'sec-mat'});
  s3.appendChild(add('h3',{text:'Material (neutral palette)'}));
  const rp=add('div',{class:'row',id:'ed-parts'});
  [['all','walls and roof'],['walls','walls'],['roof','roof']].forEach(function(p){rp.appendChild(add('button',{id:'ed-part-'+p[0],text:p[1]},[],function(b){b.onclick=function(){P.part=p[0];refreshPanel();};}));});
  s3.appendChild(rp);
  s3.appendChild(add('div',{id:'ed-pal',class:'pal'}));
  const rt=add('div',{class:'row'});
  rt.appendChild(add('label',{text:'tint (multiplies the palette colour; white = none)'},[add('input',{type:'color',id:'ed-tint',value:'#ffffff'},[],function(i){i.onchange=function(){E.setMaterial(P.part,{tint_srgb:i.value.toLowerCase()});};})]));
  rt.appendChild(add('button',{id:'ed-matclear',text:'Clear material and tint'},[],function(b){b.onclick=function(){E.setMaterial(P.part,{material:null,tint_srgb:null});};}));
  s3.appendChild(rt);s3.appendChild(add('div',{class:'note',id:'ed-matnote',text:''}));
  h.appendChild(s3);
  const r2=add('div',{class:'row'});
  r2.appendChild(add('button',{id:'ed-undo',text:'Undo (pending)'},[],function(b){b.onclick=E.undo;}));
  r2.appendChild(add('button',{id:'ed-redo',text:'Redo (pending)'},[],function(b){b.onclick=E.redo;}));
  r2.appendChild(add('button',{id:'ed-before',text:'Before / After'},[],function(b){b.onclick=E.toggleBefore;}));
  r2.appendChild(add('button',{id:'ed-clear',text:'Drop pending edit of this feature'},[],function(b){b.onclick=E.clearOne;}));h.appendChild(r2);
  h.appendChild(add('div',{class:'note',text:'Undo and Redo act on pending edits only. Saved edits are removed with "Undo last save" or from the op log list below.'}));
  h.appendChild(add('h3',{text:'Look (preview only, not saved)'}));
  [['az','sun azimuth',0,360,1],['el','sun elevation',5,85,1],['exposure','exposure',0.4,2,0.05]].forEach(function(s){
    h.appendChild(add('label',{text:s[1]},[add('input',{type:'range',id:'ed-'+s[0],min:s[2],max:s[3],step:s[4],value:L[s[0]]},[],function(i){i.oninput=function(){L[s[0]]=Number(i.value);applyLook();};})]));});
  h.appendChild(add('div',{class:'note',text:'How it will differ in a given game or program is an adapter note (later milestone); the edits here never name one.'}));
}
function allowedMaterials(f){if(!f||f.class==='tree')return [];
  if(f.class==='building')return Object.keys(P.palette).filter(function(id){return P.palette[id].building_surface;});
  return ((H.S.session.surface_materials||{})[f.class]||[]).slice();}
function buildPalette(){
  const d=$('ed-pal');if(!d)return;d.innerHTML='';
  Object.keys(P.palette).sort().forEach(function(id){const m=P.palette[id];
    const s=m.srgb;d.appendChild(add('button',{class:'chip',id:'mat-'+id,title:id,text:m.label},[],function(b){
      b.style.borderLeft='14px solid rgb('+s[0]+','+s[1]+','+s[2]+')';b.onclick=function(){E.setMaterial(P.part,{material:id});};}));});
  refreshPanel();
}
function ctxNow(){return {sha:H.S.sha,checkedSha:P.checked&&P.checked.ok?P.checked.sha:null,compiledSha:P.compiled?P.compiled.sha:null};}
function counts(){const c={pending:0,saved:0,checked:0,compiled:0},x=ctxNow();
  const keys=featuresWithEdits();
  Object.keys(keys).forEach(function(k){const s=E.statusOf(k,P.pending,P.saved,x);if(c[s]!==undefined)c[s]++;});return c;}
function selText(f,e,st){
  if(f.class==='building')return 'building '+f.key+' | height '+curHeight()+' mm | levels '+(e.levels!==undefined?e.levels:E.levelsFromHeight(curHeight()))+' | state: '+E.STATUS_TEXT[st]+
    ' | walls '+matText(e.walls)+' | roof '+matText(e.roof)+(e.roof_colour?' | roof colour '+e.roof_colour:'')+(e.roofshape?' | roof shape '+roofText(e):'');
  if(f.class==='tree'){const t=f.tree||{};return 'tree '+f.veg_key+' | height '+(e.height_mm!==undefined?e.height_mm:t.height_mm)+' mm | crown '+(e.crown_diameter_mm!==undefined?e.crown_diameter_mm:t.crown_diameter_mm)+
    ' mm | position '+JSON.stringify(e.at||f.at)+(e.at?' (moved)':'')+(e.del?' | DELETED':'')+' | state: '+E.STATUS_TEXT[st];}
  return f.class+' '+f.key+' | surface material '+matText(e.walls)+' | shape not editable | state: '+E.STATUS_TEXT[st];}
function headerText(f,st){if(!f)return 'Nothing selected. Click a building, tree, road, footway, water body or ground tile in the 3D view.';
  return 'SELECTED: '+f.class.toUpperCase()+' '+fk(f)+'  -  '+({pending:'edited, not saved',saved:'edited, saved, not compiled',checked:'edited, saved and checked',compiled:'edited and compiled',release:'unedited'}[st]);}
function isB0(f){return !!f&&f.class==='building';}
function refreshPanel(){
  if(!$('ed-badge'))return;const c=counts(),f=P.feat;
  const st=f?E.statusOf(fk(f),P.pending,P.saved,ctxNow()):null;
  $('ed-badge').textContent=(P.before?'BEFORE (release as compiled)':showCompiled()?'AFTER: compiled release '+P.compiled.release.slice(0,12):'APPROXIMATE preview, not compiled')+' | pending '+c.pending+' | saved, not compiled '+(c.saved+c.checked)+' | compiled '+c.compiled;
  if($('ed-rshape')){const rc=roofCfg(),en=isB0(f)&&rc.enabled;['ed-rshape','ed-rpitch','ed-rrise','ed-rrm','ed-rrp'].forEach(function(i){$(i).disabled=!en;});
    const rs=curEntry().roofshape;   // EDIT-15 20: the controls always show the SELECTED feature's roof (defaults when it has none)
    $('ed-rshape').value=rs?rs.shape:E.ROOF_SHAPES[0];$('ed-rpitch').value=rs&&rs.pitch_deg!==undefined?rs.pitch_deg:30;$('ed-rrise').value=rs&&rs.height_mm!==undefined?rs.height_mm:'';
    $('ed-roofnote').textContent=!rc.enabled?'Roofs are off in this region (set params.roof_shapes to ops or tags to edit roofs).':'Roof preview comes from the compile\'s own roof code (server). A roof the generator cannot build (not rectangular enough, too low) stays flat and says why. Turn = ridge direction (compass, shed: downslope).';}
  $('ed-badge').className='badge '+(P.before?'before':st||'release');
  const e=curEntry();
  $('ed-sel').textContent=f?selText(f,e,st):'select a feature in the 3D view';
  const hd=$('ed-selhdr');if(hd){hd.textContent=headerText(f,st);hd.className=f?'on':'';}
  const cls=f?f.class:'',isB=cls==='building',isT=cls==='tree',isS=E.isSurface(cls);
  ['ed-hm','ed-hp','ed-lm','ed-lp','ed-rc'].forEach(function(i){$(i).disabled=!isB;});
  ['ed-thm','ed-thp','ed-tcm','ed-tcp','ed-tdel'].forEach(function(i){$(i).disabled=!isT;});
  ['ed-clear'].forEach(function(i){$(i).disabled=!f;});
  ['ed-matclear','ed-tint'].forEach(function(i){$(i).disabled=!(isB||isS);});
  const allowed=allowedMaterials(f);
  document.querySelectorAll('#ed-pal button').forEach(function(b){const id=b.id.slice(4);b.hidden=allowed.indexOf(id)<0;b.disabled=allowed.indexOf(id)<0;});
  $('ed-parts').hidden=!isB;if(!isB&&P.part!=='all')P.part='all';
  ['all','walls','roof'].forEach(function(p){$('ed-part-'+p).className=P.part===p?'on':'';});
  $('ed-matnote').textContent=isS?('A '+cls+' has one surface: the material applies to the whole feature. Its shape ('+(H.S.session.not_editable&&H.S.session.not_editable[cls]||'')+') is not editable.'):isT?'Trees have no material in the op model.':'';
  $('ed-notedit').textContent=f&&!isB&&!isT&&!isS?'':'Not editable: geometry of roads, footways, kerbs, water boundaries and terrain (it comes from the source data); trees cannot be changed by species. Their appearance (material, tint) can.';
  E.TOOLS.forEach(function(t){$('tool-'+t[0]).className=P.tool===t[0]?'on':'';});
  [['select','sec-select'],['height','sec-height'],['tree','sec-tree'],['material','sec-mat']].forEach(function(p){$(p[1]).hidden=P.tool!==p[0];});
  $('ed-undo').disabled=!P.undo.length;$('ed-redo').disabled=!P.redo.length;$('ed-save').disabled=!Object.keys(P.pending).length;
  $('ed-undosave').disabled=!P.saves.length||Object.keys(P.pending).length>0;
  $('ed-msg').textContent=P.lastMsg;refreshStatus();
}
function matText(p){return p&&(p.material||p.tint_srgb)?((p.material||'release')+(p.tint_srgb?' tint '+p.tint_srgb:'')):'release';}
// ---------- save and certify (through the server; the browser never writes a file)
// Save = ONE batch: the new ops for every pending building, superseding THIS author's saved building.set / material.set ops on the same
// buildings (a second edit of a field must not conflict with the first). Nothing is lost on refusal: pending edits stay.
E.planSave=function(pending,savedOps,author,meta,byKey){
  const keys=Object.keys(pending).filter(function(k){return Object.keys(pending[k]).length;}).sort();
  const remove=[],removedOps=[];let ops=[];
  keys.forEach(function(k){const f=byKey&&byKey[k],fp=E.fpOf(f),cls=f&&f.class;
    const mine=(savedOps||[]).filter(function(o){return o.target&&o.target.key===k&&o.author===author&&(o.op==='building.set'||o.op==='material.set'||o.op==='tree.set'||o.op==='tree.move'||o.op==='tree.delete');});
    // an older op is superseded only where a pending FIELD overlaps it; what it keeps is re-emitted with ITS OWN metadata, other ops stay untouched
    let pend=clone(pending[k]);
    mine.forEach(function(o){const own=E.entriesFromOps([o])[k]||{},sr=E.stripEntry(own,pending[k]);
      if(JSON.stringify(sr.rest)===JSON.stringify(own))return;                 // no overlap: the older op stays untouched
      remove.push(o.id);removedOps.push(o);ops=ops.concat(E.opsFromEntry(k,sr.rest,E.metaOf(o),fp,cls));
      Object.keys(sr.carry).forEach(function(part){pend[part]=Object.assign({},sr.carry[part],pend[part]);});});
    ops=ops.concat(E.opsFromEntry(k,pend,meta,fp,cls));});
  return {ops:ops,remove:remove,removedOps:removedOps};};
E.save=async function(){
  if(P.saving||P.job)return;          // EDIT-15 10: one save at a time; pending is frozen (edits refused) until the server answers
  const meta=Object.assign({intent:'correct',confidence:'observed'},H.cval?H.cval():{});
  const plan=E.planSave(P.pending,H.S.ops,H.S.session.author,meta,H.byKey());
  if(!plan.ops.length&&!plan.remove.length)return;
  P.saving=true;P.lastMsg='Saving ... (edits are paused until the server answers).';refreshPanel();
  let m;try{m=await H.mutate('/api/batch',{ops:plan.ops,remove:plan.remove,base_sha:H.S.sha});}finally{P.saving=false;}
  const r=m.r;const ids=r.ids||(plan.ops.every(function(o){return typeof o.id==='string';})?plan.ops.map(function(o){return o.id;}):null);
  if(m.state==='applied'){P.pending={};P.undo=[];P.redo=[];await H.reloadOps();if(ids)P.saves.push({added:ids,removedOps:plan.removedOps,post:postimage(ids)});P.undo=[];P.redo=[];P.checked=null;
    H.showError('');$('error').textContent='';H.showResult(r);E.syncSaved();P.lastMsg='Saved '+plan.ops.length+' op(s) to the op log (state: saved, not compiled).';touchAll();}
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
// Compile edits (EDIT-10): ops check first (cheap), then ONE background compile job on the server (/api/compile), polled; the compiled
// visual GLB is loaded as the "After" look. "compiled" means an ordinary compile of the saved source succeeded for this layer hash.
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
E.compile=async function(){
  if(P.job)return;P.job=true;$('ed-cert').disabled=true;const res=$('ed-result');const sha=H.S.sha;
  try{
    res.textContent='checking ...';const c=await H.api('/api/check',{base_sha:sha});
    if(c.status!=='OK'){P.checked={ok:false,sha:sha};H.showResult({});H.showError(c);res.textContent='ops check FAILED: '+(c.code||'')+' '+(c.message||'');return;}
    P.checked={ok:true,sha:sha};H.showResult(c);
    const st=await H.api('/api/compile',{base_sha:sha});
    if(st.status!=='OK'){H.showError(st);res.textContent='compile not started: '+(st.code||'');return;}
    let job=st.job;const jid=job&&job.id;const t0=Date.now();
    while(job&&job.status==='running'){res.textContent='compiling in the background ... '+Math.round((Date.now()-t0)/1000)+' s (the editor stays usable)';await sleep(1000);
      const r=await H.api('/api/compile');job=r.job;if(!job||job.id!==jid){job={status:'failed',message:'another compile replaced this one'};}}
    if(job&&job.status==='done'&&job.layer_sha!==sha){job={status:'failed',message:'the compiled layer is not the one that was checked (the op log changed)'};}
    if(!job||job.status!=='done'){res.textContent='compile FAILED: '+((job&&job.message)||'unknown');H.showError({code:'COMPILE_FAILED',message:(job&&job.message)||''});return;}
    const g=await fetch('/api/compiled-glb?job='+encodeURIComponent(jid),{headers:{'X-O3E-Token':H.token()}});
    if(g.status!==200||g.headers.get('X-O3E-Layer-Sha')!==sha)throw new Error('compiled GLB does not belong to this job and layer');const buf=await g.arrayBuffer();
    await new Promise(function(ok,bad){new THREE.GLTFLoader().parse(buf,'',function(gl){
      if(P.compiledRoot)P.scene.remove(P.compiledRoot);P.compiledRoot=gl.scene;P.compiledRoot.visible=false;P.scene.add(P.compiledRoot);ok();},bad);});
    P.compiled={sha:job.layer_sha,release:job.release,wall_s:job.wall_s};
    P.lastMsg='Compiled: an ordinary compile of the saved edits succeeded (release '+job.release.slice(0,12)+').';
    res.textContent='compiled OK | release '+job.release.slice(0,16)+' | '+job.wall_s+' s | layer sha '+String(job.layer_sha).slice(0,12)+
      '\n(an ordinary compile of the edited source succeeded and its visual output is shown; this is NOT a check that nothing else changed)';
  }catch(e){res.textContent='compile error: '+e;H.showError({code:'COMPILE_ERROR',message:String(e)});}
  finally{P.job=null;$('ed-cert').disabled=false;touchAll();}};
})();
