(function(){
'use strict';
const TOKEN=document.querySelector('meta[name=o3e-token]').content;
const $=function(id){return document.getElementById(id);};
const Q=new URLSearchParams(location.search);
function el(tag,attrs,kids){const e=document.createElement(tag);Object.keys(attrs||{}).forEach(function(k){if(k==='text')e.textContent=attrs[k];else if(k==='onclick')e.onclick=attrs[k];else e.setAttribute(k,attrs[k]);});(kids||[]).forEach(function(c){e.appendChild(c);});return e;}
async function api(path,body){
  const o={headers:{'X-O3E-Token':TOKEN}};
  if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body);}
  const r=await fetch(path,o);const j=await r.json();j._http=r.status;return j;
}
// EDIT-19 7: THE write path of the page. Every mutation goes through mutate(); an uncertain outcome (HTTP 503 / OPS_WRITE_UNCERTAIN / a
// network failure after the request left) is reconciled by ONE rule: re-read the layer and compare its sha with the sha the write
// intended and with the sha it was based on. state: applied | not-applied | changed (some other writer) | refused.
function validOps(o){return !!o&&o._http===200&&o.status!=='ERROR'&&typeof o.sha256==='string'&&/^[0-9a-f]{64}$/.test(o.sha256)&&Array.isArray(o.ops);}
async function mutate(path,body){
  let r;try{r=await api(path,body);}catch(e){r={status:'ERROR',code:'NETWORK',_http:0};}
  if(r.status==='OK')return {state:'applied',r:r};
  if(!(r._http===503||r._http===0||r.code==='OPS_WRITE_UNCERTAIN'))return {state:'refused',r:r};
  let now=null;try{const o=await api('/api/ops');if(validOps(o)){S.ops=o.ops;S.sha=o.sha256;now=o.sha256;renderOps();}}catch(e){}   // EDIT-21 6: an error body is NOT a snapshot
  const state=now===null?'unknown':(r.intended_sha256&&now===r.intended_sha256)?'applied':(now===body.base_sha)?'not-applied':'changed';
  return {state:state,r:r};
}
// EDIT-30 (review EDIT-23 finding 7): ONE read of the three snapshots a page load or a manual Reload needs. Nothing is believed before ALL
// three answers are valid: an error body (refused, unknown, half a response, a network failure) is never a snapshot, and one valid answer
// next to a refused one is not installed either.
function validSession(s){return !!s&&s._http===200&&s.status!=='ERROR'&&typeof s.region==='string'&&typeof s.release==='string'&&typeof s.author==='string'
  &&Array.isArray(s.bbox_mm)&&s.bbox_mm.length===4&&s.bbox_mm.every(function(v){return typeof v==='number'&&isFinite(v);})&&s.bbox_mm[0]<s.bbox_mm[2]&&s.bbox_mm[1]<s.bbox_mm[3]
  &&!!s.layer&&typeof s.layer==='object'&&!!s.footprint&&typeof s.footprint==='object'&&Array.isArray(s.intents)&&Array.isArray(s.confidence);}
function validFeatures(f){return !!f&&f._http===200&&f.status!=='ERROR'&&Array.isArray(f.features)
  &&f.features.every(function(x){return !!x&&typeof x==='object'&&typeof x.id==='string'&&typeof x.class==='string';});}
async function readAll(){
  let s,f,o;try{s=await api('/api/session');f=await api('/api/features');o=await api('/api/ops');}catch(e){return {ok:false,r:{status:'ERROR',code:'NETWORK',_http:0}};}
  if(!validSession(s))return {ok:false,r:s};if(!validFeatures(f))return {ok:false,r:f};if(!validOps(o))return {ok:false,r:o};
  return {ok:true,session:s,feats:f.features,ops:o.ops,sha:o.sha256};}
const S={session:null,feats:[],byId:{},ops:[],sha:'',sel:null,mode:'select',view:null,drag:null,box:null,tab:'3d',three:null};
// EDIT-24: the verbatim response stays in the ? sheet (#error); what the artist sees is a card whose text the page chooses by CODE.
function showError(j){$('error').textContent=JSON.stringify(j,null,1);
  const code=j&&typeof j==='object'?(j.code||(Array.isArray(j.problems)&&j.problems[0]&&j.problems[0].code)):null;
  if(code&&window.O3E_EDITOR)window.O3E_EDITOR.showRefusal(code);}
function showResult(j){$('result').textContent=JSON.stringify(j,null,1);}

// ---------- data
async function load(){
  const n=await readAll();
  if(!n.ok){$('error').textContent=JSON.stringify(n.r,null,1);if(window.O3E_EDITOR)window.O3E_EDITOR.showRefusal('READ_REFUSED');return false;}   // page state untouched
  S.session=n.session;S.feats=n.feats;S.byId={};S.feats.forEach(function(x){S.byId[x.id]=x;});S.ops=n.ops;S.sha=n.sha;
  const bb=S.session.bbox_mm;$('place').textContent=S.session.region;$('win').textContent='window '+Math.round((bb[2]-bb[0])/1000)+' m by '+Math.round((bb[3]-bb[1])/1000)+' m';
  $('hdr').textContent=S.session.region+' | release '+S.session.release.slice(0,12)+' | layer '+S.session.layer.layer+' | author '+S.session.author+' ('+S.session.author_class+')';
  $('deferred').textContent=S.session.footprint.notice;$('fp-deferred').title=S.session.footprint.notice;$('error').textContent='';
  if(S.session.problems&&S.session.problems.length) showError({layer_problems:S.session.problems});
  if(!S.view) fit();
  renderOps();
  if(S.sel)select(S.byId[S.sel.id]||null);else draw();          // the selection is re-bound to the feature object just read
  syncEditor();return true;
}
function syncEditor(){if(window.O3E_EDITOR&&S.three&&S.three.ready&&window.O3E_EDITOR.state.root){window.O3E_EDITOR.syncSaved();window.O3E_EDITOR.refresh();}}
function fit(){
  const b=S.session.bbox_mm,c=$('plan'),w=c.clientWidth||800,h=c.clientHeight||600;
  const sc=Math.min(w/(b[2]-b[0]),h/(b[3]-b[1]))*0.95;S.view={sc:sc,cx:(b[0]+b[2])/2,cy:(b[1]+b[3])/2};
}
// ---------- plan canvas (region mm, y up)
function tx(x){const c=$('plan');return (x-S.view.cx)*S.view.sc+c.width/2;}
function ty(y){const c=$('plan');return c.height/2-(y-S.view.cy)*S.view.sc;}
function ux(px){const c=$('plan');return (px-c.width/2)/S.view.sc+S.view.cx;}
function uy(py){const c=$('plan');return (c.height/2-py)/S.view.sc+S.view.cy;}
function opTargets(){const m={};S.ops.forEach(function(o){const k=o.target&&o.target.key;if(k)(m[k]=m[k]||[]).push(o);});return m;}
function draw(){
  const c=$('plan');c.width=c.clientWidth;c.height=c.clientHeight;const g=c.getContext('2d');
  g.fillStyle='#d6d8da';g.fillRect(0,0,c.width,c.height);
  const b=S.session.bbox_mm;g.strokeStyle='#889';g.strokeRect(tx(b[0]),ty(b[3]),(b[2]-b[0])*S.view.sc,(b[3]-b[1])*S.view.sc);
  const tg=opTargets();
  S.feats.forEach(function(f){
    const sel=S.sel&&S.sel.id===f.id,edited=!!tg[f.class==='tree'?f.veg_key:f.key];
    if(f.class==='building'&&f.geom){g.beginPath();f.geom.ring.forEach(function(p,i){const X=tx(p[0]),Y=ty(p[1]);if(i)g.lineTo(X,Y);else g.moveTo(X,Y);});g.closePath();
      g.fillStyle=sel?'#ffd24a':edited?'#f4a259':'#c9b8a8';g.fill();g.strokeStyle=sel?'#c00':'#5a4a3a';g.lineWidth=sel?2:1;g.stroke();}
    if(f.class==='tree'&&f.at){const r=Math.max(3,((f.tree&&f.tree.crown_diameter_mm)||5000)/2*S.view.sc);g.beginPath();g.arc(tx(f.at[0]),ty(f.at[1]),r,0,6.3);
      g.fillStyle=sel?'#ffd24a':edited?'#f4a259':'rgba(60,140,70,.7)';g.fill();g.strokeStyle='#245c2e';g.lineWidth=sel?2:1;g.stroke();}
  });
  S.ops.forEach(function(o){
    if(o.op==='review-mark'){const a=o.area.bbox;g.setLineDash([5,3]);g.strokeStyle='#2f6f9f';g.lineWidth=2;g.strokeRect(tx(a[0]),ty(a[3]),(a[2]-a[0])*S.view.sc,(a[3]-a[1])*S.view.sc);g.setLineDash([]);}
    if(o.op==='tree.move'){g.beginPath();g.arc(tx(o.at[0]),ty(o.at[1]),5,0,6.3);g.strokeStyle='#d35400';g.lineWidth=2;g.stroke();}
    if(o.op==='tree.add'){g.beginPath();g.arc(tx(o.at[0]),ty(o.at[1]),Math.max(4,o.set.crown_diameter_mm/2*S.view.sc),0,6.3);g.strokeStyle='#d35400';g.lineWidth=2;g.stroke();}
  });
  if(S.box){const a=S.box;g.setLineDash([3,3]);g.strokeStyle='#c00';g.strokeRect(tx(Math.min(a[0],a[2])),ty(Math.max(a[1],a[3])),Math.abs(a[2]-a[0])*S.view.sc,Math.abs(a[3]-a[1])*S.view.sc);g.setLineDash([]);}
}
function inRing(ring,x,y){let r=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[i],b=ring[j];if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])r=!r;}return r;}
function pick(x,y){
  let best=null,bd=1e18;
  S.feats.forEach(function(f){if(f.class==='tree'&&f.at){const r=Math.max(2000,((f.tree&&f.tree.crown_diameter_mm)||5000)/2),d=Math.hypot(f.at[0]-x,f.at[1]-y);if(d<=r&&d<bd){bd=d;best=f;}}});
  if(best)return best;
  S.feats.forEach(function(f){if(f.class==='building'&&f.geom&&inRing(f.geom.ring,x,y))best=f;});
  return best;
}
const plan=$('plan');
plan.addEventListener('mousedown',function(e){const x=Math.round(ux(e.offsetX)),y=Math.round(uy(e.offsetY));
  if(S.mode==='box'){S.box=[x,y,x,y];S.drag='box';}
  else if(S.mode==='tree'){addTree(x,y);}
  else{S.drag={px:e.offsetX,py:e.offsetY,moved:false,cx:S.view.cx,cy:S.view.cy};}});
plan.addEventListener('mousemove',function(e){
  if(S.drag==='box'){S.box[2]=Math.round(ux(e.offsetX));S.box[3]=Math.round(uy(e.offsetY));draw();}
  else if(S.drag){const dx=e.offsetX-S.drag.px,dy=e.offsetY-S.drag.py;if(Math.abs(dx)+Math.abs(dy)>3)S.drag.moved=true;S.view.cx=S.drag.cx-dx/S.view.sc;S.view.cy=S.drag.cy+dy/S.view.sc;draw();}
  $('hint').textContent='region mm: x='+Math.round(ux(e.offsetX))+' y='+Math.round(uy(e.offsetY));});
plan.addEventListener('mouseup',function(e){
  if(S.drag==='box'){const a=S.box;S.drag=null;const bb=[Math.min(a[0],a[2]),Math.min(a[1],a[3]),Math.max(a[0],a[2]),Math.max(a[1],a[3])];S.box=null;
    if(bb[0]<bb[2]&&bb[1]<bb[3])boxForm(bb);else draw();return;}
  if(S.drag&&!S.drag.moved){select(pick(ux(e.offsetX),uy(e.offsetY)));}S.drag=null;});
plan.addEventListener('wheel',function(e){e.preventDefault();S.view.sc*=e.deltaY<0?1.2:1/1.2;draw();},{passive:false});
addEventListener('resize',draw);

// ---------- selection and forms
function row(label,input){return el('label',{},[document.createTextNode(label),input]);}
function select(f){S.sel=f;if(window.O3E_EDITOR&&S.three&&S.three.ready)window.O3E_EDITOR.onSelect(f);const d=$('sel');d.textContent='';const forms=$('forms');forms.textContent='';
  if(!f){d.textContent='nothing selected';draw();return;}
  d.appendChild(el('div',{text:f.class+' '+f.key+'  ('+f.id+')',class:'kv'}));
  if(f.tags)d.appendChild(el('div',{text:'source tags: '+JSON.stringify(f.tags),class:'kv'}));
  if(f.tree)d.appendChild(el('div',{text:'source tree: '+JSON.stringify(f.tree)+' at '+JSON.stringify(f.at),class:'kv'}));
  d.appendChild(el('div',{text:'release attributes: '+JSON.stringify(f.attributes),class:'kv'}));
  const key=f.class==='tree'?f.veg_key:f.key;
  const mine=S.ops.filter(function(o){return o.target&&o.target.key===key;});
  d.appendChild(el('div',{text:'ops on this feature: '+(mine.length?mine.map(function(o){return o.id;}).join(', '):'none'),class:'kv'}));
  if(f.class==='building')buildingForm(f);else if(f.class==='tree')treeForm(f);else surfaceNote(f);
  draw();}
function common(){
  const intent=el('select',{id:'f-intent'});intent.appendChild(el('option',{value:'',text:'(no intent)'}));S.session.intents.forEach(function(i){intent.appendChild(el('option',{value:i,text:i}));});
  const conf=el('select',{id:'f-conf'});S.session.confidence.forEach(function(i){conf.appendChild(el('option',{value:i,text:i}));});
  return [row('intent',intent),row('confidence',conf),row('why (optional)',el('input',{type:'text',id:'f-why',maxlength:'500'}))];}
function cval(){const o={};const i=$('f-intent').value;if(i)o.intent=i;o.confidence=$('f-conf').value;const w=$('f-why').value;if(w)o.why=w;return o;}
function buildingForm(f){const F=$('forms');
  F.appendChild(el('h3',{text:'Edit building (building.set)'}));
  F.appendChild(row('height_mm',el('input',{type:'number',id:'f-h',placeholder:'500..500000'})));
  F.appendChild(row('levels (instead of height)',el('input',{type:'number',id:'f-lv',placeholder:'1..200'})));
  F.appendChild(row('roof colour',el('input',{type:'color',id:'f-rc'})));
  F.appendChild(row('set roof colour',el('input',{type:'checkbox',id:'f-rcon'})));
  common().forEach(function(x){F.appendChild(x);});
  F.appendChild(el('button',{text:'Add building.set op',onclick:async function(){
    const set={};const h=$('f-h').value,lv=$('f-lv').value;if(h!=='')set.height_mm=Number(h);if(lv!=='')set.levels=Number(lv);if($('f-rcon').checked)set.roof_colour=$('f-rc').value.toLowerCase();
    await submit(Object.assign({op:'building.set',target:{key:f.key,fp:f.geom?f.geom.fp:undefined},set:set},cval()));}}));
  F.appendChild(el('div',{class:'note',text:'Corner moves, footprint edits and deleting a building are not available in this editor yet.'}));}
function treeForm(f){const F=$('forms');const key=f.veg_key;
  F.appendChild(el('h3',{text:'Edit tree'}));
  F.appendChild(row('height_mm',el('input',{type:'number',id:'f-h',placeholder:'1000..60000'})));
  F.appendChild(row('crown_diameter_mm',el('input',{type:'number',id:'f-cd',placeholder:'500..40000'})));
  common().forEach(function(x){F.appendChild(x);});
  const tgt=function(){const t={key:key};if(f.at)t.fp=f.at;return t;};
  F.appendChild(el('button',{text:'Add tree.set op',onclick:async function(){const set={};const h=$('f-h').value,c=$('f-cd').value;if(h!=='')set.height_mm=Number(h);if(c!=='')set.crown_diameter_mm=Number(c);
    await submit(Object.assign({op:'tree.set',target:tgt(),set:set},cval()));}}));
  F.appendChild(row('move to x_mm',el('input',{type:'number',id:'f-mx',value:f.at?f.at[0]:''})));F.appendChild(row('move to y_mm',el('input',{type:'number',id:'f-my',value:f.at?f.at[1]:''})));
  F.appendChild(el('button',{text:'Add tree.move op',onclick:async function(){const x=$('f-mx').value,y=$('f-my').value;if(x===''||y==='')return;
    await submit(Object.assign({op:'tree.move',target:tgt(),at:[Number(x),Number(y)]},cval()));}}));
  F.appendChild(el('button',{text:'Add tree.delete op',onclick:async function(){await submit(Object.assign({op:'tree.delete',target:tgt()},cval()));}}));}
function surfaceNote(f){const F=$('forms');F.appendChild(el('h3',{text:'Edit '+f.class}));
  F.appendChild(el('div',{class:'note',text:'Only the appearance of a '+f.class+' (material.set) can be edited, with the Material tool in the 3D view. Its shape is not editable: '+((S.session.not_editable||{})[f.class]||'it comes from the source data')+'.'}));}
function boxForm(bb){select(null);const F=$('forms');F.textContent='';
  F.appendChild(el('h3',{text:'Review mark (looked here, nothing to fix)'}));F.appendChild(el('div',{class:'kv',text:'area '+JSON.stringify(bb)}));
  common().forEach(function(x){F.appendChild(x);});
  F.appendChild(el('button',{text:'Add review-mark op',onclick:async function(){await submit(Object.assign({op:'review-mark',area:{bbox:bb}},cval()));}}));
  S.box=bb;S.box=[bb[0],bb[1],bb[2],bb[3]];draw();S.box=null;}
function addTree(x,y){select(null);const F=$('forms');F.textContent='';
  F.appendChild(el('h3',{text:'New tree (tree.add) at '+x+', '+y}));
  F.appendChild(row('height_mm',el('input',{type:'number',id:'f-h',value:'9000'})));
  F.appendChild(row('crown_diameter_mm',el('input',{type:'number',id:'f-cd',value:'6000'})));
  common().forEach(function(z){F.appendChild(z);});
  F.appendChild(el('button',{text:'Add tree.add op',onclick:async function(){await submit(Object.assign({op:'tree.add',at:[x,y],set:{height_mm:Number($('f-h').value),crown_diameter_mm:Number($('f-cd').value)}},cval()));}}));}
async function submit(op){
  op.base_sha=S.sha;Object.keys(op).forEach(function(k){if(op[k]===undefined)delete op[k];});
  if(op.target&&op.target.fp===undefined)delete op.target.fp;
  const m=await mutate('/api/append',op);const r=m.r;
  if(m.state==='applied'){showError('');$('error').textContent='';showResult(r);await reloadOps();}else{showError(r);}
}
async function reloadOps(){const o=await api('/api/ops');if(!validOps(o)){showError(o);return false;}S.ops=o.ops;S.sha=o.sha256;renderOps();const keep=S.sel;select(keep);syncEditor();return true;}
function renderOps(){const d=$('ops');d.textContent='';$('sha').textContent=S.sha.slice(0,12);
  S.ops.forEach(function(o){d.appendChild(el('div',{class:'op'},[el('span',{text:JSON.stringify(o)}),
    el('button',{text:'remove',onclick:async function(){const m=await mutate('/api/remove',{id:o.id,base_sha:S.sha});const r=m.r;if(m.state==='applied'){$('error').textContent='';await reloadOps();}else showError(r);}})]));});
  if(!S.ops.length)d.textContent='(no ops)';draw();}
$('btn-check').onclick=async function(){$('result').textContent='checking ...';const r=await api('/api/check',{base_sha:S.sha});if(r.status==='OK')showResult(r);else{showResult({});showError(r);}};
$('btn-diff').onclick=async function(){showResult(await api('/api/diff'));};
$('btn-reload').onclick=function(){load();};
function setMode(m){S.mode=m;['select','box','tree'].forEach(function(k){$('mode-'+k).className=(k===m?'on':'');});
  $('hint').textContent=m==='box'?'drag a rectangle on the plan':m==='tree'?'click the plan to place a tree':'click a building or tree; drag to pan; wheel to zoom';}
$('mode-select').onclick=function(){setMode('select');};$('mode-box').onclick=function(){setMode('box');};$('mode-tree').onclick=function(){setMode('tree');};

// ---------- 3D preview (vendored three.js r147, GLB streamed from /api/glb)
function tab(t){S.tab=t;$('plan').hidden=t!=='plan';$('editor').hidden=!S.three;$('three').hidden=t!=='3d';$('tab-plan').className=t==='plan'?'on':'';$('tab-3d').className=t==='3d'?'on':'';
  $('opts').hidden=t!=='plan';const bd=$('ed-badge');if(bd)bd.hidden=t!=='3d';if(t!=='3d')$('ed-status').textContent='';
  if(t==='3d'){$('hint').textContent='';init3d();}else{fit();draw();setMode(S.mode);}}
$('tab-plan').onclick=function(){tab('plan');};$('tab-3d').onclick=function(){tab('3d');};
async function init3d(){
  if(S.three){return;}
  const host=$('three'),w=host.clientWidth,h=host.clientHeight;
  const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(w,h);host.appendChild(renderer.domElement);
  const scene=new THREE.Scene();scene.background=new THREE.Color(0xa9acaf);scene.add(new THREE.HemisphereLight(0xffffff,0x6b6355,0.8));
  const sun=new THREE.DirectionalLight(0xffffff,0.6);sun.position.set(-300,700,400);scene.add(sun);
  const cam=new THREE.PerspectiveCamera(45,w/h,1,20000);const ctl=new THREE.OrbitControls(cam,renderer.domElement);
  S.three={renderer:renderer,scene:scene,cam:cam,ready:false};
  const r=await fetch('/api/glb',{headers:{'X-O3E-Token':TOKEN}});const buf=await r.arrayBuffer();
  new THREE.GLTFLoader().parse(buf,'',function(g){scene.add(g.scene);const bb=new THREE.Box3().setFromObject(g.scene),c=bb.getCenter(new THREE.Vector3()),s=bb.getSize(new THREE.Vector3());
    const R=Math.max(s.x,s.z);cam.position.set(c.x-R*0.5,R*0.55,c.z+R*0.75);ctl.target.copy(c);ctl.update();cam.near=R/2000;cam.far=R*20;cam.updateProjectionMatrix();S.three.ready=true;$('editor').hidden=false;window.O3E_EDITOR.init({renderer:renderer,scene:scene,cam:cam,ctl:ctl,root:g.scene,sun:sun,S:S,api:api,mutate:mutate,showError:showError,token:function(){return TOKEN;},showResult:showResult,reloadOps:reloadOps,select:select,coachStore:coachStore,place:function(){tab('plan');setMode('tree');},cval:function(){return $('f-conf')?cval():{confidence:'observed'};},byKey:function(){const m={};S.feats.forEach(function(x){m[x.class==='tree'?x.veg_key:x.key]=x;});return m;}});if(S.sel)window.O3E_EDITOR.onSelect(S.sel);if(Q.get('demo')==='push'&&S.sel){window.O3E_EDITOR.setHeight(26000);window.O3E_EDITOR.setRoof('#aa3322');}window.O3E_3D_READY=true;},
    function(e){$('hint').textContent='glb load error';});
  const ray=new THREE.Raycaster();
  renderer.domElement.addEventListener('click',function(ev){const rc=renderer.domElement.getBoundingClientRect();
    const p=new THREE.Vector2((ev.clientX-rc.left)/rc.width*2-1,-((ev.clientY-rc.top)/rc.height)*2+1);ray.setFromCamera(p,cam);
    if(window.O3E_EDITOR.state.dragMoved){window.O3E_EDITOR.state.dragMoved=false;return;}const hit=ray.intersectObjects(scene.children,true).filter(function(x){return !x.object.userData.isHandle&&window.O3E_EDITOR.isVisible(x.object);})[0];if(!hit)return;let o=hit.object;while(o&&!(o.userData&&o.userData.feature_id))o=o.parent;
    if(o&&S.byId[o.userData.feature_id])select(S.byId[o.userData.feature_id]);else{const u=(o&&o.userData)||{};$('hint').textContent=(u.class||'this')+' is not editable here: '+window.O3E_EDITOR.notEditableReason(u.class);window.O3E_EDITOR.showRefusal('OPS_NOT_EDITABLE');}});
  addEventListener('resize',function(){const W=host.clientWidth,Hh=host.clientHeight;if(!W||!Hh)return;renderer.setSize(W,Hh);cam.aspect=W/Hh;cam.updateProjectionMatrix();});
  (function loop(){requestAnimationFrame(loop);if(S.tab==='3d')renderer.render(scene,cam);})();
}
// ---------- shell (EDIT-24): theme, ? sheet, inspector tabs. Presentation only; nothing here touches the op log.
function setTheme(t){document.documentElement.setAttribute('data-theme',t==='light'?'light':'dark');$('b-theme').textContent=t==='light'?'Dark':'Light';}
$('b-theme').onclick=function(){setTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark');};
if(Q.get('theme')==='light')setTheme('light');
function sheet(open){$('sheet').hidden=!open;if(open)$('sheet-x').focus();}
$('b-help').onclick=function(){sheet($('sheet').hidden);};$('sheet-x').onclick=function(){sheet(false);};
$('sheet').addEventListener('click',function(e){if(e.target===$('sheet'))sheet(false);});
addEventListener('keydown',function(e){const t=e.target,typing=t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.tagName==='SELECT');
  if(e.key==='?'&&!typing){sheet($('sheet').hidden);e.preventDefault();}else if(e.key==='Escape'&&!$('sheet').hidden){sheet(false);e.stopImmediatePropagation();}},true);
// EDIT-30: the ONE thing this page keeps in the browser: that the getting-started card was finished or skipped. No change, no key, no
// place and nothing from the server is ever stored; a browser that refuses storage simply shows the card again.
const COACH_KEY='o3e.coach';
const coachStore={get:function(){try{return localStorage.getItem(COACH_KEY)==='done';}catch(e){return false;}},set:function(){try{localStorage.setItem(COACH_KEY,'done');}catch(e){}}};
function pane(n){['inspect','terrain','rules','look'].forEach(function(k){$('pane-'+k).hidden=k!==n;$('tabi-'+k).setAttribute('aria-selected',k===n?'true':'false');});}
['inspect','terrain','rules','look'].forEach(function(k){$('tabi-'+k).onclick=function(){pane(k);};});
// ---------- start
load().then(function(ok){
  if(!ok){$('place').textContent='The session could not be read';$('hint').textContent='Nothing was loaded. If the local server was restarted, open the address it printed.';return;}
  const sel=Q.get('sel');if(sel){const f=S.feats.find(function(x){return x.key===sel||x.veg_key===sel;});if(f)select(f);}
  setMode('select');
  tab(Q.get('tab')==='plan'?'plan':'3d');          // EDIT-24: the 3D view is the page; the plan is a second view
  if(Q.has('shot')){document.title='READY';}
}).catch(function(e){$('error').textContent=String(e);});
})();
