// 3D art editor (EDIT-8 M0/M1, EDIT-9 M2 materials, EDIT-24 core split + layout shell). Engine-neutral: nothing here names a game engine
// or an engine material. The op log stays the only truth. Three layers of edit are shown, WYSIWYG, all through the SAME preview code:
// SAVED (ops already in the op log), PENDING (this page only) and the compiled release.
// Save sends ONE batch (add + supersede) through /api/batch (all or none). The page never writes a file.
//
// This ONE served file has two parts (the local server serves a fixed table of static files, so the core cannot be a file of its own yet):
//   1. CORE, between the two markers below: op builders, derived state, the session state machine, the refusal table. It names no page
//      object and no 3D library and runs alone under node (compiler/tests/test_ui_contract.py extracts and runs exactly this block).
//   2. FACADE + VIEW: builds the page-global editor object from the core, the three.js preview, and the shell (rail, panel, bottom bar).
/*O3E-CORE-BEGIN*/
(function(G){
'use strict';
const C={ops:{},derive:{},frame:{},session:{},refusals:{}};
const O=C.ops,D=C.derive,F=C.frame,SS=C.session,R=C.refusals;
function clone(o){return JSON.parse(JSON.stringify(o));}
C.clone=clone;
function withMeta(o,meta){if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;}

// ---------- ops: one gesture -> op batch. Region millimetres and op-schema field names only.
O.SNAP_MM=100;            // push-pull snaps to 10 cm; Shift = 1 m
O.levelsFromHeight=function(h_mm,storey_mm){return Math.max(1,Math.round(h_mm/(storey_mm||3000)));};
O.snap=function(v,step){return Math.round(v/step)*step;};
O.clampHeight=function(v){return Math.max(500,Math.min(500000,Math.round(v)));};
O.srgbToLinear=function(c8){const c=c8/255;return c<=0.04045?c/12.92:Math.pow((c+0.055)/1.055,2.4);};
O.hexRgb=function(h){return [parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];};
// base colour (linear) of a palette entry, times an optional tint multiplier (white = palette colour). Pure.
O.paletteColour=function(m,tint){const f=m.pbr.base_color_factor_ppm.slice(0,3).map(function(v){return v/1e6;});
  if(tint){const t=O.hexRgb(tint).map(O.srgbToLinear);return [f[0]*t[0],f[1]*t[1],f[2]*t[2]];}return f;};
O.opFor=function(key,fp,set,meta){const o={op:'building.set',target:{key:key},set:set};if(fp)o.target.fp=fp;
  if(meta){if(meta.intent)o.intent=meta.intent;if(meta.confidence)o.confidence=meta.confidence;if(meta.why)o.why=meta.why;}return o;};
// kind (EDIT-11): the class of a road/footway/water/terrain feature; omitted for buildings (the /2 default), so building ops are unchanged
O.matOpFor=function(key,fp,part,set,meta,kind){const o={op:'material.set',target:{key:key},part:part,set:set};if(fp)o.target.fp=fp;
  if(kind&&kind!=='building')o.kind=kind;return withMeta(o,meta);};
O.SURFACES=['road','footway','water','terrain'];
O.isSurface=function(cls){return O.SURFACES.indexOf(cls)>=0;};
// tree ops of one entry: delete wins; a move is tree.move (at = new position, target.fp = release position); size is tree.set
O.treeOpsFromEntry=function(key,e,meta,at0){const ops=[],t={key:key};if(at0)t.fp=at0;
  if(e.del){ops.push(withMeta({op:'tree.delete',target:t},meta));return ops;}
  if(e.at&&at0&&(e.at[0]!==at0[0]||e.at[1]!==at0[1]))ops.push(withMeta({op:'tree.move',target:t,at:e.at},meta));
  const set={};if(e.height_mm!==undefined)set.height_mm=e.height_mm;if(e.crown_diameter_mm!==undefined)set.crown_diameter_mm=e.crown_diameter_mm;
  if(Object.keys(set).length)ops.push(withMeta({op:'tree.set',target:{key:key,fp:at0},set:set},meta));
  return ops;};
O.clampTree=function(h,c){return {height_mm:Math.max(1000,Math.min(60000,Math.round(h))),crown_diameter_mm:Math.max(500,Math.min(40000,Math.round(c)))};};
O.roofClean=function(r){const o={shape:r.shape};
  if(r.shape==='flat')return o;
  if(r.pitch_deg!==undefined)o.pitch_deg=Math.max(5,Math.min(60,Math.round(r.pitch_deg)));else if(r.height_mm!==undefined)o.height_mm=Math.max(300,Math.min(30000,Math.round(r.height_mm)));
  if(r.orientation_deg!==undefined&&r.shape!=='pyramidal')o.orientation_deg=((Math.round(r.orientation_deg)%360)+360)%360;return o;};
O.metaOf=function(o){const m={};['intent','confidence','why'].forEach(function(k){if(o[k]!==undefined)m[k]=o[k];});return m;};
// one entry -> ops. walls and roof with the same material and tint become ONE part:'all' op. Deterministic order.
O.opsFromEntry=function(key,e,meta,fp,cls){const ops=[],set={};e=D.mergeEntry({},e);   // nulls (explicit removals) never become ops
  if(cls==='tree')return O.treeOpsFromEntry(key,e,meta,fp);
  if(O.isSurface(cls)){const p=e.walls&&Object.keys(e.walls).length?e.walls:e.roof;return p&&Object.keys(p).length?[O.matOpFor(key,undefined,'all',clone(p),meta,cls)]:[];}
  if(e.height_mm!==undefined)set.height_mm=e.height_mm;else if(e.levels!==undefined)set.levels=e.levels;
  if(e.roof_colour!==undefined)set.roof_colour=e.roof_colour;if(e.roofshape!==undefined)set.roof=e.roofshape;
  if(Object.keys(set).length)ops.push(O.opFor(key,fp,set,meta));
  const w=e.walls&&Object.keys(e.walls).length?e.walls:null,r=e.roof&&Object.keys(e.roof).length?e.roof:null;
  if(w&&r&&JSON.stringify(w,Object.keys(w).sort())===JSON.stringify(r,Object.keys(r).sort()))ops.push(O.matOpFor(key,fp,'all',clone(w),meta));
  else{if(w)ops.push(O.matOpFor(key,fp,'walls',clone(w),meta));if(r)ops.push(O.matOpFor(key,fp,'roof',clone(r),meta));}
  return ops;};
O.fpOf=function(f){return f?(f.geom?f.geom.fp:f.class==='tree'?f.at:undefined):undefined;};
O.opsFromPending=function(pending,meta,byKey){
  let out=[];Object.keys(pending).sort().forEach(function(k){const f=byKey&&byKey[k];out=out.concat(O.opsFromEntry(k,pending[k],meta,O.fpOf(f),f&&f.class));});return out;};
// Save = ONE batch: the new ops for every pending feature, superseding THIS author's saved building.set / material.set / tree ops on the same
// features (a second edit of a field must not conflict with the first). Nothing is lost on refusal: pending edits stay.
O.planSave=function(pending,savedOps,author,meta,byKey){
  const keys=Object.keys(pending).filter(function(k){return Object.keys(pending[k]).length;}).sort();
  const remove=[],removedOps=[];let ops=[];
  keys.forEach(function(k){const f=byKey&&byKey[k],fp=O.fpOf(f),cls=f&&f.class;
    const mine=(savedOps||[]).filter(function(o){return o.target&&o.target.key===k&&o.author===author&&(o.op==='building.set'||o.op==='material.set'||o.op==='tree.set'||o.op==='tree.move'||o.op==='tree.delete');});
    // an older op is superseded only where a pending FIELD overlaps it; what it keeps is re-emitted with ITS OWN metadata, other ops stay untouched
    let pend=clone(pending[k]);
    mine.forEach(function(o){const own=D.entriesFromOps([o])[k]||{},sr=D.stripEntry(own,pending[k]);
      if(JSON.stringify(sr.rest)===JSON.stringify(own))return;                 // no overlap: the older op stays untouched
      remove.push(o.id);removedOps.push(o);ops=ops.concat(O.opsFromEntry(k,sr.rest,O.metaOf(o),fp,cls));
      Object.keys(sr.carry).forEach(function(part){pend[part]=Object.assign({},sr.carry[part],pend[part]);});});
    ops=ops.concat(O.opsFromEntry(k,pend,meta,fp,cls));});
  return {ops:ops,remove:remove,removedOps:removedOps};};

// ---------- frame: least-squares similarity (rotation + scale + shift) from world metres (east=x, north=-z) to region mm: r = a*w + b (complex).
// pairs: [{rx,ry,wx,wz}]. The view converts at its boundary; everything else speaks region mm.
F.fitFrame=function(pairs0){let pairs=pairs0.slice();let fr=null;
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
F.worldToRegionDelta=function(fr,dx,dz){const wy=-dz;return [Math.round(1000*(fr.ar*dx-fr.ai*wy)),Math.round(1000*(fr.ai*dx+fr.ar*wy))];};
F.regionToWorldDelta=function(fr,drx,dry){const x=drx/1000,y=dry/1000,d=fr.ar*fr.ar+fr.ai*fr.ai;const wx=(fr.ar*x+fr.ai*y)/d,wy=(fr.ar*y-fr.ai*x)/d;return [wx,-wy];};

// ---------- derive: effective entry per feature = merge(saved, pending)
// ONE entry shape for saved and pending state: {height_mm|levels, roof_colour, walls:{material,tint_srgb}, roof:{material,tint_srgb}}
// trees: {at:[x,y] (tree.move), height_mm, crown_diameter_mm (tree.set), del:true (tree.delete)}
// ops (saved) -> {key: entry}; later ops (sorted by id, as the log is) win per field
D.entriesFromOps=function(ops,author){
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
D.mergeEntry=function(saved,pend){const e=clone(saved||{});const p=pend||{};
  if(p.height_mm!==undefined){e.height_mm=p.height_mm;delete e.levels;}if(p.levels!==undefined){e.levels=p.levels;delete e.height_mm;}
  if(p.roof_colour!==undefined)e.roof_colour=p.roof_colour;if(p.roofshape!==undefined)e.roofshape=p.roofshape;
  if(p.crown_diameter_mm!==undefined)e.crown_diameter_mm=p.crown_diameter_mm;if(p.at!==undefined)e.at=p.at;if(p.del!==undefined)e.del=p.del;
  ['walls','roof'].forEach(function(k){if(p[k]){e[k]=Object.assign({},e[k],p[k]);Object.keys(e[k]).forEach(function(f){if(e[k][f]===null)delete e[k][f];});if(!Object.keys(e[k]).length)delete e[k];}});return e;};
// EDIT-15 15: remove from a SAVED entry every field the pending entry overrides or explicitly removes (a null field). Pure.
D.stripEntry=function(old,pend){const e=clone(old||{}),p=pend||{},carry={};
  if(p.height_mm!==undefined||p.levels!==undefined){delete e.height_mm;delete e.levels;}
  ['roof_colour','roofshape','at','del'].forEach(function(k){if(p[k]!==undefined)delete e[k];});
  if(p.crown_diameter_mm!==undefined)delete e.crown_diameter_mm;
  if(p.del)Object.keys(e).forEach(function(k){delete e[k];});
  // a part (walls / roof) the pending entry touches is superseded as a whole; its OTHER fields are carried into the new op so nothing is lost
  ['walls','roof'].forEach(function(k){if(p[k]&&e[k]){carry[k]=Object.assign({},e[k]);delete e[k];}});
  return {rest:e,carry:carry};};
// status of one feature: 'pending' | 'saved' | 'checked' | 'compiled' | 'release'  (priority in this order)
D.statusOf=function(key,pending,saved,ctx){ctx=ctx||{};
  if(pending&&pending[key]&&Object.keys(pending[key]).length)return 'pending';
  if(saved&&saved[key]&&Object.keys(saved[key]).length){if(ctx.compiledSha&&ctx.compiledSha===ctx.sha)return 'compiled';
    return ctx.checkedSha&&ctx.checkedSha===ctx.sha?'checked':'saved';}
  return 'release';};
D.STATUS_TEXT={pending:'PENDING (this page only, not saved)',saved:'SAVED in the op log, not compiled',
  checked:'SAVED and ops check passed, not compiled',compiled:'COMPILED (an ordinary compile of the edited source succeeded; not a check that nothing else changed)',release:'as compiled in the release'};
// the three always-visible words. 'checked' is still 'saved' for the artist: a check is not a compile.
D.WORD={pending:'pending',saved:'saved',checked:'saved',compiled:'compiled',release:''};
// features per state: {pending, saved, compiled}. A compile of an OLDER log counts nothing as compiled.
D.counts=function(pending,saved,ctx){const c={pending:0,saved:0,compiled:0},ks={};
  Object.keys(saved||{}).forEach(function(k){ks[k]=1;});Object.keys(pending||{}).forEach(function(k){ks[k]=1;});
  Object.keys(ks).forEach(function(k){const w=D.WORD[D.statusOf(k,pending,saved,ctx)];if(w)c[w]++;});return c;};

// ---------- session: the state machine of pending changes. One gesture = one undo step (a snapshot of the pending map).
// Undo/Redo never touch the op log. While a save is in flight the pending set is FROZEN: every mutation is refused (returns false).
SS.create=function(){
  const s={pending:{},undo:[],redo:[],saves:[],saving:false,snapshot:null};
  s.hasPending=function(){return Object.keys(s.pending).length>0;};
  s.commit=function(mutator){if(s.saving)return false;s.undo.push(clone(s.pending));s.redo=[];mutator(s.pending);return true;};
  s.undoStep=function(){if(s.saving||!s.undo.length)return false;s.redo.push(clone(s.pending));s.pending=s.undo.pop();return true;};
  s.redoStep=function(){if(s.saving||!s.redo.length)return false;s.undo.push(clone(s.pending));s.pending=s.redo.pop();return true;};
  // a drag: many samples mutate pending between begin and end; end(moved) keeps ONE step, end(false) and cancel restore the snapshot exactly
  s.beginGesture=function(){if(s.saving)return false;s.snapshot=clone(s.pending);return true;};
  s.endGesture=function(moved){if(s.snapshot===null)return;if(moved){s.undo.push(s.snapshot);s.redo=[];}else s.pending=s.snapshot;s.snapshot=null;};
  s.cancelGesture=function(){if(s.snapshot!==null)s.pending=s.snapshot;s.snapshot=null;};
  s.beginSave=function(){if(s.saving)return false;s.saving=true;return true;};
  s.endSave=function(applied){s.saving=false;if(applied){s.pending={};s.undo=[];s.redo=[];}};
  return s;};
// What the view is showing. x: {before, pending, saved, loose, sha, compiledSha, compiledShown, logEmpty}; pending/saved = feature counts,
// loose = saved ops without a feature key (they have no preview at all), compiledShown = the compiled geometry is what is on screen.
// 'final' ONLY when nothing is pending and the geometry shown is the compile of exactly this log. A stale compile is never final.
SS.truth=function(x){
  if(x.before)return 'before';
  if(x.pending===0&&x.compiledShown&&!!x.compiledSha&&x.compiledSha===x.sha)return 'final';
  if(x.pending===0&&x.saved===0&&x.loose===0&&x.logEmpty)return 'base';
  return 'approximate';};
SS.notCompiled=function(x){return x.pending+x.saved+(x.compiledSha&&x.compiledSha===x.sha?0:x.loose);};
SS.truthText=function(kind,n,hash){const h=String(hash||'').slice(0,7);
  if(kind==='before')return 'Before: the last compiled world without your changes';
  if(kind==='final')return 'Final. Compiled world '+h;
  if(kind==='base')return 'Compiled world '+h+' as loaded. No changes yet';
  const k=Math.max(1,n);return 'Approximate preview. '+k+' change'+(k===1?' is':'s are')+' not in the compiled world yet';};
// One compile job at a time; a newer request replaces a WAITING one (never the running one). The values are log hashes.
SS.queue=function(){const q={running:null,waiting:null};
  q.request=function(sha){if(q.running!==null){q.waiting=sha;return null;}q.running=sha;return sha;};
  q.finished=function(){q.running=null;const w=q.waiting;q.waiting=null;if(w!==null){q.running=w;return w;}return null;};
  return q;};
// timeline: the change log made readable. One chip per saved op, then one chip per pending gesture, oldest first.
function metres(mm){return (mm/1000).toFixed(1)+' m';}
function matName(id){return String(id).replace(/^o3e\.mat\./,'');}
function same(a,b){return JSON.stringify(a===undefined?null:a)===JSON.stringify(b===undefined?null:b);}
function partWords(name,p,q){const w=[];p=p||{};q=q||{};
  if(!same(p.material,q.material))w.push(name+' '+(p.material?matName(p.material):'material cleared'));
  if(!same(p.tint_srgb,q.tint_srgb))w.push(name+' '+(p.tint_srgb?'tint '+p.tint_srgb:'tint cleared'));return w;}
SS.entryWords=function(e,prev){e=e||{};prev=prev||{};let w=[];
  if(e.del&&!prev.del)return ['removed'];
  if(e.height_mm!==undefined&&e.height_mm!==prev.height_mm)w.push('height '+metres(e.height_mm));
  if(e.levels!==undefined&&e.levels!==prev.levels)w.push(e.levels+' storey'+(e.levels===1?'':'s'));
  if(e.roof_colour!==undefined&&e.roof_colour!==prev.roof_colour)w.push('roof colour '+e.roof_colour);
  if(e.roofshape&&!same(e.roofshape,prev.roofshape))w.push('roof '+e.roofshape.shape+(e.roofshape.pitch_deg!==undefined?' '+e.roofshape.pitch_deg+' deg':''));
  if(e.crown_diameter_mm!==undefined&&e.crown_diameter_mm!==prev.crown_diameter_mm)w.push('crown '+metres(e.crown_diameter_mm));
  if(e.at&&!same(e.at,prev.at))w.push('moved');
  const cw=!same(e.walls,prev.walls),cr=!same(e.roof,prev.roof);
  if(cw&&cr&&same(e.walls,e.roof)&&same(prev.walls,prev.roof))w=w.concat(partWords('material',e.walls,prev.walls));
  else{if(cw)w=w.concat(partWords('walls',e.walls,prev.walls));if(cr)w=w.concat(partWords('roof',e.roof,prev.roof));}
  return w;};
const OP_NAME={'review-mark':'Review mark','tree.add':'New tree','terrain.sculpt':'Ground sculpt'};
SS.opChip=function(o){const key=o.target&&o.target.key,c={id:o.id,op:o.op};
  if(key){c.key=key;const w=SS.entryWords(D.entriesFromOps([o])[key],{});c.text=key+': '+(w.length?w.join(', '):o.op);}
  else c.text=OP_NAME[o.op]||String(o.op);
  return c;};
function stepChip(a,b){const ks={};Object.keys(a).forEach(function(k){ks[k]=1;});Object.keys(b).forEach(function(k){ks[k]=1;});
  const parts=[];let first;Object.keys(ks).sort().forEach(function(k){if(same(a[k],b[k]))return;if(first===undefined)first=k;
    const w=b[k]===undefined?['change taken back']:SS.entryWords(b[k],a[k]);parts.push(k+': '+(w.length?w.join(', '):'changed'));});
  return {key:first,text:parts.length?parts.join('; '):'no change'};}
SS.timeline=function(ops,undo,pending,ctx){ctx=ctx||{};const out=[],st=ctx.compiledSha&&ctx.compiledSha===ctx.sha?'compiled':'saved';
  (ops||[]).forEach(function(o){const c=SS.opChip(o);c.state=st;out.push(c);});
  const seq=(undo||[]).concat([pending||{}]);
  for(let i=1;i<seq.length;i++){const c=stepChip(seq[i-1],seq[i]);c.state='pending';c.step=i-1;out.push(c);}
  return out;};

// ---------- refusals: code -> text, chosen HERE from a fixed table. The server sends a code; no server sentence is ever shown in a card.
// The view receives {title, body, action, code} and nothing else, so it has nothing to style one kind of refusal differently by.
R.GENERIC='This feature or location cannot be edited here';
const GENERIC_ONLY={OPS_NOT_ENABLED:1,UI_REFUSED:1};      // exactly the generic sentence: no reason, no advice, no action
R.TABLE={
  OPS_NOT_EDITABLE:{family:'design',title:'This kind of feature keeps its shape',body:'Roads, footways, kerbs, water edges and the ground take their shape from the source data. Where a material applies it can be painted (M).'},
  OPS_FOOTPRINT_DEFERRED:{family:'design',title:'Footprints cannot be reshaped yet',body:'Height, roof and materials of a building can be changed. Moving its corners is not built yet.'},
  OPS_BAD_VALUE:{family:'value',title:'A value is outside its allowed range',body:'Nothing was written. Change the value and save again.'},
  OPS_OUTSIDE_REGION:{family:'place',title:'That position is outside the edit window',body:'Nothing was written. Keep the change inside it.'},
  OPS_TERRAIN_REFUSED:{family:'place',title:'This ground cannot be sculpted',body:'The change reached ground on or beside a structure. Nothing was written.'},
  OPS_UNSUPPORTED_TERRAIN:{family:'place',title:'This ground cannot be sculpted',body:'The ground data of this window does not support that change. Nothing was written.'},
  OPS_STALE:{family:'stale',title:'The change log moved on',body:'Something was saved or a compile started since this page last read the change log. Your pending changes are kept. Read the log again, then repeat the action.',action:'reload'},
  OPS_CONFLICT:{family:'stale',title:'This change collides with a saved one',body:'Two changes set the same thing on the same feature. Nothing was written. Read the log again and decide which one stays.',action:'reload'},
  OPS_AMBIGUOUS:{family:'stale',title:'The feature could not be matched for certain',body:'More than one feature fits this change. Nothing was written. Read the log again and select the feature in the view.',action:'reload'},
  OPS_ORPHAN:{family:'compile',title:'A saved change no longer finds its feature',body:'The source data changed under it. Remove that change from the change log (see the ? sheet), then compile again.'},
  OPS_NEIGHBOUR_CHANGED:{family:'compile',title:'The compile changed a feature the change did not target',body:'The compiled world was not accepted. Take the last save back from the timeline, or change it, and save again.'},
  OPS_TERRAIN_NEIGHBOUR_CHANGED:{family:'compile',title:'The compile changed ground the change did not target',body:'The compiled world was not accepted. Take the last save back from the timeline, or change it, and save again.'},
  OPS_NOT_REALISED:{family:'compile',title:'A saved change did not appear in the compiled world',body:'The compiled world was not accepted. Take the last save back from the timeline, or change it, and save again.'},
  OPS_GATE_ATTRIBUTED:{family:'compile',title:'The compile did not accept the saved changes',body:'Take the last save back from the timeline, or change it, and save again.'},
  OPS_WRITE_UNCERTAIN:{family:'network',title:'It is not certain that the save was written',body:'The page got no clear answer. Nothing is retried by itself. Read the change log again to see what was written.',action:'reload'},
  NETWORK:{family:'network',title:'The local server did not answer',body:'Nothing is retried by itself. Read the change log again to see what was written.',action:'reload'},
  COMPILE_FAILED:{family:'compile',title:'The compile did not finish',body:'Your saved changes are still saved. The view stays an approximate preview until a compile succeeds.',action:'compile'},
  COMPILE_ERROR:{family:'compile',title:'The compile did not finish',body:'Your saved changes are still saved. The view stays an approximate preview until a compile succeeds.',action:'compile'}};
R.model=function(code){const c=typeof code==='string'?code:'';
  if(GENERIC_ONLY[c])return {title:R.GENERIC,body:'',action:null,code:c};
  const t=R.TABLE[c];if(!t)return {title:'That change was refused',body:'',action:'copy',code:c};
  return {title:t.title,body:t.body,action:t.action||null,code:c};};

G.O3E_CORE=C;
})(typeof globalThis!=='undefined'?globalThis:this);
/*O3E-CORE-END*/

(function(){
'use strict';
const C=globalThis.O3E_CORE;
const E={};window.O3E_EDITOR=E;E.core=C;
const SNAP_MM=C.ops.SNAP_MM;
let H=null;                    // host hooks from app.js (set in E.init)
const SES=C.session.create(),JOBS=C.session.queue();
const P={obj:null,feat:null,base:null,handle:null,before:false,drag:null,
  palette:{},checked:null,part:'all',lastMsg:'',compiled:null,compiledRoot:null,job:null,jobFail:null,jobUi:null,lastWall:15,recent:[],chip:null,
  tool:'select',hover:null,hoverText:'',ov:{},frame:null,ground:[]};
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
  addEventListener('keydown',onKey);addEventListener('keyup',onKeyUp);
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
function onHover(ev){if(S3().tab!=='3d'||P.drag||hoverBusy||showCompiled())return;hoverBusy=true;
  requestAnimationFrame(function(){hoverBusy=false;const h=nodeAt(ev);let f=null,txt='';
    if(h){f=E.featureOfNode(h.node.userData);const u=h.node.userData;txt=f?(f.class+' '+fk(f)+(P.feat&&P.feat.id===f.id?' (selected)':' - click to select')):(u.class+' '+(u.key||'')+' - not editable: '+E.notEditableReason(u.class));}
    const id=f?f.id:null;if((P.hover&&P.hover.id)!==id){P.hover=f;syncOverlays();}P.hoverText=txt;refreshStatus();});}
// ---------- tools (EDIT-11, EDIT-24): ONE active tool. The rail shows Select and Paint; Height and Move tree are handles of Select and stay
// as alias tools (keys H and T, E.setTool) for one release.
E.TOOLS=[['select','Select','V','click a feature to select it; drag its white handle'],['height','Height','H','drag the white cone, or use the buttons'],
  ['tree','Move tree','T','drag the selected tree on the ground; resize or delete it'],['material','Material','M','pick a palette material and a tint']];
// the rail of the approved layout: [id, key, name, icon path, tool or null]. A tool whose gesture is not built yet is shown switched off.
const RAIL=[['select','V','Select and shape','M5 3l12 6-5 2 4 7-2 1-4-7-4 4z','select'],
  ['sculpt','B','Sculpt ground','M3 17c3-8 6-8 9 0M12 17c2-5 4-5 6 0M3 20h18',null],
  ['zone','Z','Draw a zone','M5 6l9-2 6 7-5 9-10-3z',null],
  ['material','M','Paint materials','M4 20l5-1 10-10-4-4L5 15zM13 7l4 4','material'],
  ['place','P','Place a tree (opens the plan view)','M12 21v-6M12 3l5 7h-3l4 6H6l4-6H7z','place']];
E.setTool=function(t){if(!E.TOOLS.some(function(x){return x[0]===t;}))return;P.tool=t;if(P.drag)cancelDrag();placeHandle();refreshPanel();};
function toolHint(){const f=P.feat,t=P.tool;
  if(t==='material')return !f?'Paint: select a building, road, footway, water or ground tile first':f.class==='tree'?'Trees have no material':'Paint: pick a material and a tint in the panel';
  if(!f)return 'Click a building, tree, road, footway, water or ground tile';
  if(f.class==='building')return 'Drag the white cone to change the height (Shift = 1 m steps)';
  if(f.class==='tree')return 'Drag the tree on the ground to move it; Del removes it';
  return 'This '+f.class+' keeps its shape; press M to paint its material';}
function refreshStatus(){const e=$('ed-status');if(!e)return;e.textContent=P.hoverText||toolHint();}
function isTyping(ev){const t=ev.target;return t&&(t.tagName==='INPUT'&&t.type!=='color'&&t.type!=='range'||t.tagName==='TEXTAREA'||t.tagName==='SELECT');}
function onKey(ev){if(S3().tab!=='3d')return;const k=ev.key,z=(k==='z'||k==='Z')&&(ev.ctrlKey||ev.metaKey);
  if(z&&!ev.shiftKey){ev.preventDefault();E.undo();return;}if(z||((k==='y')&&ev.ctrlKey)){ev.preventDefault();E.redo();return;}
  if((k==='s'||k==='S')&&(ev.ctrlKey||ev.metaKey)){ev.preventDefault();E.save();return;}
  if(isTyping(ev)||ev.ctrlKey||ev.metaKey||ev.altKey)return;
  if(k==='Escape'){if(P.drag)cancelDrag();else if(P.chip!==null){P.chip=null;refreshPanel();}else if(P.feat)H.select(null);else E.setTool('select');ev.preventDefault();return;}
  if(k==='Delete'||k==='Backspace'){ev.preventDefault();E.deleteSelected();return;}
  if(k==='\\'){if(!P.before&&!ev.repeat){P.heldBefore=true;E.toggleBefore();}return;}
  if(String(k).toLowerCase()==='p'){if(H.place)H.place();return;}
  const t={v:'select',h:'height',t:'tree',m:'material'}[String(k).toLowerCase()];if(t)E.setTool(t);}
function onKeyUp(ev){if(ev.key==='\\'&&P.heldBefore){P.heldBefore=false;if(P.before)E.toggleBefore();}}
function cancelDrag(){if(!P.drag)return;SES.cancelGesture();P.drag=null;P.ctl.enabled=true;P.dragMoved=true;tag(null);renderPreview();refreshPanel();}   // dragMoved stays set: the click that ends the cancelled drag must not select what is under the pointer
// ---------- history: PENDING edits only, kept by the core session. One gesture = one undo entry.
// Undo/Redo never touch the op log. "Undo last save" is the explicit, separate way back from a save (below).
function commit(mutator){if(!SES.commit(mutator)){P.lastMsg='A save is in progress; try again in a moment.';refreshPanel();return;}touchAll();}   // touchAll, not only the preview: the first change after Final must put the preview root back on screen
E.undo=function(){if(!SES.undoStep()){if(!P.undo.length&&!SES.saving){P.lastMsg='Nothing pending to undo. Saved changes are taken back from the timeline.';refreshPanel();}return;}touchAll();};
E.redo=function(){if(!SES.redoStep())return;touchAll();};
function showCompiled(){return !!(P.compiledRoot&&P.compiled&&P.compiled.sha===H.S.sha&&!Object.keys(P.pending).length&&!P.before);}
function applyView(){const c=showCompiled();if(P.compiledRoot)P.compiledRoot.visible=c;P.root.visible=!c;
  if(P.ov.sel)P.ov.sel.visible=!c;if(P.ov.hover)P.ov.hover.visible=!c;}
// applyView FIRST: which root is displayed decides what the overlays may copy (a hidden root gets no highlight)
function touchAll(){applyView();renderPreview();refreshPanel();}
function pe(){return P.pending[fk(P.feat)]=P.pending[fk(P.feat)]||{};}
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
// the number tag at the pointer while a handle is dragged
function tag(text,ev){const t=$('ed-tag');if(!t)return;if(!text){t.hidden=true;return;}const r=$('stage').getBoundingClientRect();
  t.textContent=text;t.style.left=(ev.clientX-r.left+16)+'px';t.style.top=(ev.clientY-r.top-10)+'px';t.hidden=false;}
function metres(mm){return (mm/1000).toFixed(1)+' m';}
function onDown(ev){
  if(S3().tab!=='3d'||ev.button!==0||P.saving)return;
  if(P.handle&&P.handle.visible){setRay(ev);
    if(ray.intersectObject(P.handle,false).length){if(!SES.beginGesture())return;P.drag={kind:'height',p0:P.handle.position.clone(),y0:null,h0:curHeight(),start:null};
      P.drag.y0=planeY(ev);P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.dragMoved=false;return;}}
  if(treeTool()&&P.feat&&P.feat.class==='tree'&&P.obj&&!P.before&&!showCompiled()&&P.frame){setRay(ev);
    const o=P.obj;if(o.visible!==false&&ray.intersectObject(o,true).length){const a=o.userData.o3eAnchor;const g=groundPoint(ev,a.minY);
      if(!g)return;if(!SES.beginGesture())return;const e=curEntry();P.drag={kind:'tree',g0:g,at0:(e.at||P.feat.at).slice()};
      P.ctl.enabled=false;ev.stopPropagation();ev.preventDefault();P.dragMoved=false;}}}
function onMove(ev){
  if(!P.drag)return;
  if(P.drag.kind==='height'){const y=planeY(ev);if(y===null)return;
    const dmm=(y-P.drag.y0)*1000,v=E.clampHeight(E.snap(P.drag.h0+dmm,ev.shiftKey?1000:SNAP_MM));
    const e=pe();delete e.levels;e.height_mm=v;P.dragMoved=true;applyView();showBuilding(P.feat);placeHandle();syncOverlays();refreshPanel();
    tag('height '+metres(P.drag.h0)+' to '+metres(v)+' ('+E.levelsFromHeight(v)+' storeys)',ev);return;}
  const a=P.obj.userData.o3eAnchor,g=groundPoint(ev,a?a.minY:0);if(!g)return;
  const d=E.worldToRegionDelta(P.frame,g.x-P.drag.g0.x,g.z-P.drag.g0.z),bb=H.S.session.bbox_mm;
  const at=[Math.max(bb[0]+1000,Math.min(bb[2]-1000,E.snap(P.drag.at0[0]+d[0],SNAP_MM))),Math.max(bb[1]+1000,Math.min(bb[3]-1000,E.snap(P.drag.at0[1]+d[1],SNAP_MM)))];
  const e=pe();if(at[0]===P.feat.at[0]&&at[1]===P.feat.at[1])delete e.at;else e.at=at;P.dragMoved=true;showTree(P.feat);syncOverlays();refreshPanel();}
function onUp(){
  if(!P.drag)return;P.drag=null;P.ctl.enabled=true;tag(null);
  SES.endGesture(!!P.dragMoved);
  touchAll();}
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
  const job=$('ed-job');job.innerHTML='';
  job.appendChild(add('div',{id:'ed-result',class:'edres',role:'status',text:''}));
  job.appendChild(add('div',{class:'prog'},[add('i',{id:'ed-prog'})]));
  job.appendChild(add('div',{id:'ed-msg',class:'msg'}));
  // tool rail
  const rail=$('rail');rail.innerHTML='';
  RAIL.forEach(function(r){const t=E.TOOLS.filter(function(x){return x[0]===r[4];})[0];
    const b=t?add('button',{id:'tool-'+t[0],title:r[2]+' ('+r[1]+')','aria-label':r[2]}):add('button',{id:'rail-'+r[0],title:r[2]+' ('+r[1]+')'+(r[4]?'':': not built yet'),'aria-label':r[2]});
    b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+r[3]+'"/></svg><span class="k">'+r[1]+'</span>';
    if(t)b.onclick=function(){E.setTool(t[0]);};else if(r[4]==='place')b.onclick=function(){if(H.place)H.place();};else b.disabled=true;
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
function counts(){return C.derive.counts(P.pending,P.saved,ctxNow());}
// what the view shows, as the core's truth input (the view cannot set the badge text itself)
function truthInput(c){const x=ctxNow(),ops=H.S.ops||[];
  return {before:P.before,pending:c.pending,saved:c.saved,loose:ops.filter(function(o){return !(o.target&&o.target.key);}).length,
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
let tlSig='';
function refreshTimeline(x){
  const tl=$('ed-tl');if(!tl)return;const sig=JSON.stringify([x.sha,x.compiledSha,P.undo.length,P.pending,P.chip,P.saves.length,(H.S.ops||[]).length]);
  if(sig===tlSig)return;tlSig=sig;
  const chips=C.session.timeline(H.S.ops,P.undo,P.pending,x);tl.innerHTML='';
  if(!chips.length){tl.appendChild(add('span',{class:'muted',text:'Your changes appear here, oldest first'}));}
  const KEEP=60,skip=Math.max(0,chips.length-KEEP);if(skip)tl.appendChild(add('span',{class:'mark',text:'+ '+skip+' earlier'}));
  let prev=null;chips.forEach(function(c,i){if(i<skip)return;if(prev&&prev!==c.state)tl.appendChild(add('span',{class:'mark',text:'|'}));prev=c.state;
    tl.appendChild(add('button',{class:'tlc'+(P.chip===i?' on':''),title:c.state+(c.id?' | '+c.op+' '+c.id:'')},[dot(c.state),add('span',{text:c.text})],function(b){b.onclick=function(){pickChip(i,c);};}));});
  tl.scrollLeft=tl.scrollWidth;
  const pop=$('ed-pop');if(!pop)return;const c=P.chip!==null?chips[P.chip]:null;pop.innerHTML='';pop.hidden=!c;if(!c)return;
  pop.appendChild(add('div',{},[dot(c.state),add('b',{text:' '+c.state}),add('span',{text:'  '+c.text})]));
  if(c.id)pop.appendChild(add('div',{class:'mono muted',text:c.op+' '+c.id}));
  const row=add('div',{class:'row'});
  const lastSave=P.saves.length?P.saves[P.saves.length-1]:null;
  if(c.state==='pending'&&c.key)row.appendChild(add('button',{id:'ed-pop-drop',text:'Drop the pending change of this feature'},[],function(b){b.onclick=function(){P.chip=null;E.clearOne();};b.disabled=!(P.feat&&fk(P.feat)===c.key);}));
  else if(c.id&&lastSave&&lastSave.added.indexOf(c.id)>=0)row.appendChild(add('button',{id:'ed-pop-revert',text:'Take back last save'},[],function(b){b.onclick=function(){P.chip=null;E.undoSave();};b.disabled=Object.keys(P.pending).length>0;}));
  else if(c.id)row.appendChild(add('span',{class:'muted',text:'Saved earlier. It can be removed from the raw change log in the ? sheet.'}));
  row.appendChild(add('button',{class:'quiet',text:'Close'},[],function(b){b.onclick=function(){P.chip=null;refreshPanel();};}));pop.appendChild(row);
}
function pickChip(i,c){P.chip=P.chip===i?null:i;if(P.chip!==null&&c.key){const f=H.byKey()[c.key];if(f&&(!P.feat||P.feat.id!==f.id)){H.select(f);return;}}refreshPanel();}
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
  $('ed-msg').textContent=P.lastMsg;$('ed-msg').title=P.lastMsg;refreshStatus();
}
// ---------- refusal card: text by code from the core table; the SAME element and class for every code
function renderRecent(){const d=$('ed-recent');if(!d)return;d.innerHTML='';P.recent.forEach(function(m){d.appendChild(add('div',{},[add('span',{text:m.title+' '}),add('span',{class:'mono muted',text:m.code})]));});
  if(!P.recent.length)d.textContent='(none)';}
E.dismissCard=function(){const c=$('ed-card');if(c){c.hidden=true;c.innerHTML='';}};
E.showRefusal=function(code){const m=C.refusals.model(code);P.recent.push(m);if(P.recent.length>5)P.recent.shift();renderRecent();
  const c=$('ed-card');if(!c)return m;c.innerHTML='';c.appendChild(add('h4',{text:m.title}));if(m.body)c.appendChild(add('p',{text:m.body}));
  const row=add('div',{class:'row'});row.appendChild(add('button',{id:'ed-card-x',text:'Dismiss'},[],function(b){b.onclick=E.dismissCard;}));
  if(m.action==='reload')row.appendChild(add('button',{text:'Read the change log again'},[],function(b){b.onclick=function(){E.dismissCard();if(H)H.reloadOps();};}));
  if(m.action==='compile')row.appendChild(add('button',{text:'Compile again'},[],function(b){b.onclick=function(){E.dismissCard();E.compile();};}));
  if(m.action==='copy')row.appendChild(add('button',{text:'Copy details'},[],function(b){b.onclick=function(){try{navigator.clipboard.writeText(m.title+' '+m.code);}catch(e){}};}));
  row.appendChild(add('span',{class:'sp'}));row.appendChild(add('span',{class:'mono muted',text:m.code}));c.appendChild(row);c.hidden=false;return m;};
// ---------- save and compile (through the server; the browser never writes a file)
E.save=async function(){
  if(P.saving||P.drag)return;          // EDIT-15 10: one save at a time; pending is frozen (edits refused) until the server answers
  const meta=Object.assign({intent:'correct',confidence:'observed'},H.cval?H.cval():{});
  const plan=E.planSave(P.pending,H.S.ops,H.S.session.author,meta,H.byKey());
  if(!plan.ops.length&&!plan.remove.length)return;
  if(!SES.beginSave())return;P.lastMsg='Saving ... (changes are paused until the server answers).';refreshPanel();
  let m;try{m=await H.mutate('/api/batch',{ops:plan.ops,remove:plan.remove,base_sha:H.S.sha});}catch(e){SES.endSave(false);throw e;}
  SES.endSave(m.state==='applied');
  const r=m.r;const ids=r.ids||(plan.ops.every(function(o){return typeof o.id==='string';})?plan.ops.map(function(o){return o.id;}):null);
  if(m.state==='applied'){await H.reloadOps();if(ids)P.saves.push({added:ids,removedOps:plan.removedOps,post:postimage(ids)});P.checked=null;
    H.showError('');$('error').textContent='';H.showResult(r);E.syncSaved();P.lastMsg='Saved '+plan.ops.length+' change(s). Compiling follows by itself.';touchAll();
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
    if(!job||job.status!=='done'){P.jobFail='COMPILE_FAILED';jobLine('compile FAILED: '+((job&&job.message)||'unknown'));H.showError({code:'COMPILE_FAILED',message:(job&&job.message)||''});return;}
    const g=await fetch('/api/compiled-glb?job='+encodeURIComponent(jid),{headers:{'X-O3E-Token':H.token()}});
    if(g.status!==200||g.headers.get('X-O3E-Layer-Sha')!==sha)throw new Error('compiled GLB does not belong to this job and layer');const buf=await g.arrayBuffer();
    await new Promise(function(ok,bad){new THREE.GLTFLoader().parse(buf,'',function(gl){
      if(P.compiledRoot)P.scene.remove(P.compiledRoot);P.compiledRoot=gl.scene;P.compiledRoot.visible=false;P.scene.add(P.compiledRoot);ok();},bad);});
    P.compiled={sha:job.layer_sha,release:job.release,wall_s:job.wall_s};if(job.wall_s>0)P.lastWall=job.wall_s;
    const stale=H.S.sha!==sha;
    P.lastMsg=stale?'An earlier save was compiled; the newest is not yet.':'Compiled: your saved changes are in the compiled world.';
    jobLine('compiled OK | release '+job.release.slice(0,16)+' | '+job.wall_s+' s | layer sha '+String(job.layer_sha).slice(0,12)+
      '\n(an ordinary compile of the edited source succeeded and its visual output is shown; this is NOT a check that nothing else changed)');
  }catch(e){P.jobFail='COMPILE_ERROR';jobLine('compile error: '+e);H.showError({code:'COMPILE_ERROR',message:String(e)});}
}
})();
