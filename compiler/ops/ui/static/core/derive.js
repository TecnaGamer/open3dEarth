// open3dearth editor core: derive (effective entry per feature = merge(saved, pending); status; counts; keyboard walk order)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
const D=C.derive={};
function clone(o){return JSON.parse(JSON.stringify(o));}
C.clone=clone;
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
  ['walls','roof'].forEach(function(k){if(p[k]){e[k]=Object.assign({},e[k],p[k]);Object.keys(e[k]).forEach(function(f){if(e[k][f]===null)delete e[k][f];});if(!Object.keys(e[k]).length)delete e[k];}});
  // EDIT-30: a null field is an explicit "taken back" (the pending inverse of a saved change): it removes the field and never becomes an op
  D.SCALARS.forEach(function(k){if(e[k]===null)delete e[k];});return e;};
D.SCALARS=['height_mm','levels','roof_colour','roofshape','crown_diameter_mm','at','del'];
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
// ---------- keyboard walk (EDIT-30): the features Tab steps through, in ONE stable order: buildings, trees, then surfaces; inside a class by
// key (numbers compared as numbers). Only features the server sent are in it; the order says nothing else about a feature.
D.WALK=['building','tree','road','footway','water','terrain'];
D.featKey=function(f){return f.class==='tree'?f.veg_key:f.key;};
function natCmp(a,b){const x=String(a).split(/(\d+)/),y=String(b).split(/(\d+)/);
  for(let i=0;i<Math.max(x.length,y.length);i++){const p=x[i],q=y[i];if(p===undefined)return -1;if(q===undefined)return 1;if(p===q)continue;
    if(i%2&&p.length!==q.length&&Number(p)!==Number(q))return Number(p)-Number(q);return p<q?-1:1;}
  return 0;}
D.walkOrder=function(feats){return (feats||[]).filter(function(f){return f&&D.WALK.indexOf(f.class)>=0&&typeof D.featKey(f)==='string';})
  .sort(function(a,b){return D.WALK.indexOf(a.class)-D.WALK.indexOf(b.class)||natCmp(D.featKey(a),D.featKey(b))||natCmp(a.id,b.id);});};
// next feature from the selected one (dir +1 / -1). null past either end: the walk never wraps, so keyboard focus can leave the view.
D.walkNext=function(order,curId,dir){if(!order.length)return null;let i=-1;if(curId!==undefined&&curId!==null)for(let j=0;j<order.length;j++)if(order[j].id===curId){i=j;break;}
  if(i<0)return dir<0?order[order.length-1]:order[0];
  const n=i+(dir<0?-1:1);return n<0||n>=order.length?null:order[n];};

})(typeof globalThis!=='undefined'?globalThis:this);
