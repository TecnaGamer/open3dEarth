// open3dearth editor core: session (state machine of pending changes, truth, compile queue, timeline, coach card)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
if(!C.derive)throw new Error('O3E core: load core/derive.js first');
const SS=C.session={},D=C.derive,clone=C.clone;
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
  if(!same(p.material,q.material)||(p.material===null&&q.material===undefined))w.push(name+' '+(p.material?matName(p.material):'material cleared'));
  if(!same(p.tint_srgb,q.tint_srgb)||(p.tint_srgb===null&&q.tint_srgb===undefined))w.push(name+' '+(p.tint_srgb?'tint '+p.tint_srgb:'tint cleared'));return w;}
const BACK={height_mm:'height',levels:'storeys',roof_colour:'roof colour',roofshape:'roof shape',crown_diameter_mm:'crown',at:'position',del:'removal'};
SS.entryWords=function(e,prev){e=e||{};prev=prev||{};let w=[];
  if(e.del&&!prev.del)return ['removed'];
  Object.keys(BACK).forEach(function(k){if(e[k]===null&&prev[k]!==null)w.push(BACK[k]+' reverted');});     // EDIT-30: a pending inverse of a saved change
  if(e.height_mm!==undefined&&e.height_mm!==null&&e.height_mm!==prev.height_mm)w.push('height '+metres(e.height_mm));
  if(e.levels!==undefined&&e.levels!==null&&e.levels!==prev.levels)w.push(e.levels+' storey'+(e.levels===1?'':'s'));
  if(e.roof_colour!==undefined&&e.roof_colour!==null&&e.roof_colour!==prev.roof_colour)w.push('roof colour '+e.roof_colour);
  if(e.roofshape&&!same(e.roofshape,prev.roofshape))w.push('roof '+e.roofshape.shape+(e.roofshape.pitch_deg!==undefined?' '+e.roofshape.pitch_deg+' deg':''));
  if(e.crown_diameter_mm!==undefined&&e.crown_diameter_mm!==null&&e.crown_diameter_mm!==prev.crown_diameter_mm)w.push('crown '+metres(e.crown_diameter_mm));
  if(e.at&&!same(e.at,prev.at))w.push('moved');
  const cw=!same(e.walls,prev.walls),cr=!same(e.roof,prev.roof);
  if(cw&&cr&&same(e.walls,e.roof)&&same(prev.walls,prev.roof))w=w.concat(partWords('material',e.walls,prev.walls));
  else{if(cw)w=w.concat(partWords('walls',e.walls,prev.walls));if(cr)w=w.concat(partWords('roof',e.roof,prev.roof));}
  return w;};
const OP_NAME={'review-mark':'Review mark','tree.add':'New tree','terrain.sculpt':'Ground sculpt'};
SS.opChip=function(o){const key=o.target&&o.target.key,c={id:o.id,op:o.op};
  if(key){c.key=key;const w=SS.entryWords(D.entriesFromOps([o])[key],{});c.text=key+': '+(w.length?w.join(', '):o.op);}
  else if(o.op==='terrain.sculpt'&&C.terrain)c.text='Ground: '+C.terrain.strokeWords(o);
  else c.text=OP_NAME[o.op]||String(o.op);
  return c;};
function stepChip(a,b){const ks={};Object.keys(a).forEach(function(k){ks[k]=1;});Object.keys(b).forEach(function(k){ks[k]=1;});
  const parts=[];let first;Object.keys(ks).sort().forEach(function(k){if(same(a[k],b[k]))return;
    if(C.terrain&&k===C.terrain.KEY){const x=(a[k]&&a[k].strokes)||[],y=(b[k]&&b[k].strokes)||[];     // EDIT-32: one stroke = one change = one chip
      parts.push(y.length>x.length?'Ground: '+C.terrain.strokeWords(y[y.length-1]):'Ground: stroke taken back');return;}
    if(first===undefined)first=k;
    const w=b[k]===undefined?['change taken back']:SS.entryWords(b[k],a[k]);parts.push(k+': '+(w.length?w.join(', '):'changed'));});
  return {key:first,text:parts.length?parts.join('; '):'no change'};}
SS.timeline=function(ops,undo,pending,ctx){ctx=ctx||{};const out=[],st=ctx.compiledSha&&ctx.compiledSha===ctx.sha?'compiled':'saved';
  (ops||[]).forEach(function(o){const c=SS.opChip(o);c.state=st;out.push(c);});
  const seq=(undo||[]).concat([pending||{}]);
  for(let i=1;i<seq.length;i++){const c=stepChip(seq[i-1],seq[i]);c.state='pending';c.step=i-1;out.push(c);}
  return out;};
// ---------- coach card (EDIT-30, design 11): the first minute. No tour, no modal: three steps, each advances when the user DOES the thing.
// Pure state; whether it was finished before is remembered by the page (per browser), never by the server and never in the op log.
// Step 2 of the design (sculpt the ground) depends on the region having sculpting on, so the card teaches the paint tool there and names nothing that may be off.
SS.COACH=[{on:'change',title:'Click a building',body:'Then drag its white handle, or press the arrow keys (Shift for 1 m steps).'},
  {on:'paint',title:'Paint it',body:'Press M and pick a material for the walls or the roof.'},
  {on:'save',title:'Save when it looks right',body:'Nothing is written until you save. The compile follows by itself and the badge turns from Approximate to Final.'}];
SS.coach=function(done){const c={step:done?-1:0};
  c.done=function(){return c.step<0;};
  c.card=function(){if(c.step<0)return null;const s=SS.COACH[c.step];return {n:c.step+1,of:SS.COACH.length,title:s.title,body:s.body};};
  // returns true when the card changed. 'skip' ends it at any step; any other name advances only the step that waits for it.
  c.event=function(name){if(c.step<0)return false;if(name==='skip'){c.step=-1;return true;}
    if(SS.COACH[c.step].on!==name)return false;c.step=c.step+1<SS.COACH.length?c.step+1:-1;return true;};
  return c;};

})(typeof globalThis!=='undefined'?globalThis:this);
