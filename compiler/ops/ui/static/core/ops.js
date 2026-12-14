// open3dearth editor core: ops (one gesture -> op batch; save planner; inverse of a saved change; keyboard nudge steps)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
if(!C.derive)throw new Error('O3E core: load core/derive.js first');
const O=C.ops={},D=C.derive,clone=C.clone;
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
  let out=[];Object.keys(pending).sort().forEach(function(k){if(C.terrain&&k===C.terrain.KEY)return;const f=byKey&&byKey[k];out=out.concat(O.opsFromEntry(k,pending[k],meta,O.fpOf(f),f&&f.class));});return out;};
O.OWN_OPS=['building.set','material.set','tree.set','tree.move','tree.delete'];   // the feature ops a save of the same author may supersede
// Save = ONE batch: the new ops for every pending feature, superseding THIS author's saved building.set / material.set / tree ops on the same
// features (a second edit of a field must not conflict with the first). Nothing is lost on refusal: pending edits stay.
O.planSave=function(pending,savedOps,author,meta,byKey){
  const SK=C.terrain?C.terrain.KEY:'@terrain';     // EDIT-32: the pending ground strokes are not a feature entry; each is already one whole op
  const keys=Object.keys(pending).filter(function(k){return k!==SK&&Object.keys(pending[k]).length;}).sort();
  const remove=[],removedOps=[];let ops=[];
  ((pending[SK]&&pending[SK].strokes)||[]).forEach(function(o){ops.push(clone(o));});
  keys.forEach(function(k){const f=byKey&&byKey[k],fp=O.fpOf(f),cls=f&&f.class;
    const mine=(savedOps||[]).filter(function(o){return o.target&&o.target.key===k&&o.author===author&&O.OWN_OPS.indexOf(o.op)>=0;});
    // an older op is superseded only where a pending FIELD overlaps it; what it keeps is re-emitted with ITS OWN metadata, other ops stay untouched
    let pend=clone(pending[k]);
    mine.forEach(function(o){const own=D.entriesFromOps([o])[k]||{},sr=D.stripEntry(own,pending[k]);
      if(JSON.stringify(sr.rest)===JSON.stringify(own))return;                 // no overlap: the older op stays untouched
      remove.push(o.id);removedOps.push(o);ops=ops.concat(O.opsFromEntry(k,sr.rest,O.metaOf(o),fp,cls));
      Object.keys(sr.carry).forEach(function(part){pend[part]=Object.assign({},sr.carry[part],pend[part]);});});
    ops=ops.concat(O.opsFromEntry(k,pend,meta,fp,cls));});
  return {ops:ops,remove:remove,removedOps:removedOps};};
// ---------- revert (EDIT-30): the inverse of ONE saved change, as a PENDING entry patch. Nothing is written by this: the patch goes into the
// pending set (one undo step, one timeline chip) and reaches the op log only through the ordinary save (planSave, ONE batch).
// Why a patch and not an appended "inverse op": the op schema refuses two ops that set the same field of one feature (OPS_CONFLICT) and has no
// op that unsets a field, so "this field as it was without that op" can only be said by the save planner's supersede.
// A field the op set becomes what the REST of the log says for it, or null ("taken back": D.mergeEntry removes it, no op is made of it).
O.canRevert=function(o,author){return !!(o&&typeof o.id==='string'&&o.target&&typeof o.target.key==='string'&&o.author===author&&O.OWN_OPS.indexOf(o.op)>=0);};
O.revertPatch=function(op,ops){const k=op.target.key,own=D.entriesFromOps([op])[k]||{},patch={};
  const rest=D.entriesFromOps((ops||[]).filter(function(o){return o.id!==op.id;}))[k]||{};
  Object.keys(own).forEach(function(f){
    if(f==='walls'||f==='roof'){patch[f]={};Object.keys(own[f]).forEach(function(g){const v=rest[f]&&rest[f][g];patch[f][g]=v===undefined?null:v;});}
    else if(f==='height_mm'||f==='levels'){if(rest.height_mm!==undefined)patch.height_mm=rest.height_mm;else if(rest.levels!==undefined)patch.levels=rest.levels;else patch[f]=null;}
    else patch[f]=rest[f]===undefined?null:clone(rest[f]);});
  return patch;};
// patch -> pending entry (a new object). Height and storeys stay exclusive; a part keeps its other pending fields.
O.applyPatch=function(entry,patch){const e=clone(entry||{});
  Object.keys(patch).forEach(function(f){
    if(f==='walls'||f==='roof')e[f]=Object.assign({},e[f],patch[f]);
    else{if(f==='height_mm'||f==='levels'){delete e.height_mm;delete e.levels;}e[f]=patch[f]===null?null:clone(patch[f]);}});
  return e;};
// ---------- keyboard nudge (EDIT-30, design A5): the same snap grid as the pointer drag; the large step is the drag's Shift grid (1 m).
// One press goes to the NEXT grid line in that direction: exactly one step from a value on the grid, less from a value between two lines.
O.NUDGE_MM={small:O.SNAP_MM,large:1000};
O.nextLine=function(v,dir,s){return dir<0?Math.ceil(v/s)*s-s:Math.floor(v/s)*s+s;};
O.nudgeHeight=function(h_mm,dir,large){return O.clampHeight(O.nextLine(h_mm,dir,large?O.NUDGE_MM.large:O.NUDGE_MM.small));};
// axis 0 = east, 1 = north (region mm); the position stays 1 m inside the window, as a drag does
O.nudgeAt=function(at,axis,dir,large,bbox){const s=large?O.NUDGE_MM.large:O.NUDGE_MM.small,p=[at[0],at[1]];p[axis]=O.nextLine(p[axis],dir,s);
  if(bbox){p[0]=Math.max(bbox[0]+1000,Math.min(bbox[2]-1000,p[0]));p[1]=Math.max(bbox[1]+1000,Math.min(bbox[3]-1000,p[1]));}return p;};

})(typeof globalThis!=='undefined'?globalThis:this);
