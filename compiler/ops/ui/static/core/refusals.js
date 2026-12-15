// open3dearth editor core: refusals (code -> text table)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
const R=C.refusals={};
// ---------- refusals: code -> text, chosen HERE from a fixed table. The server sends a code; no server sentence is ever shown in a card.
// The view receives {title, body, action, code} and nothing else, so it has nothing to style one kind of refusal differently by.
R.GENERIC='This feature or location cannot be edited here';
const GENERIC_ONLY={OPS_NOT_ENABLED:1,UI_REFUSED:1};      // exactly the generic sentence: no reason, no advice, no action
R.TABLE={
  OPS_NOT_EDITABLE:{family:'design',title:'This kind of feature keeps its shape',body:'Roads, footways, kerbs, water edges and the ground take their shape from the source data. Where a material applies it can be painted (M).'},
  OPS_FOOTPRINT_DEFERRED:{family:'design',title:'Footprints cannot be reshaped yet',body:'Height, roof and materials of a building can be changed. Moving its corners is not built yet.'},
  OPS_BAD_VALUE:{family:'value',title:'A value is outside its allowed range',body:'Nothing was written. Change the value and save again.'},
  OPS_UNKNOWN_FIELD:{family:'value',title:'The server did not accept the form of that change',body:'Nothing was written. This is a fault of the page, not of your change. Reload the page and try again.'},
  OPS_OUTSIDE_REGION:{family:'place',title:'That position is outside the edit window',body:'Nothing was written. Keep the change inside it.'},
  OPS_TERRAIN_REFUSED:{family:'place',title:'This ground cannot be sculpted',body:'The stroke reached ground on or beside a bridge, a tunnel, a covered way or a rail structure, where the clearance was never measured, or ground so close to the window edge that it is not known whether one is near. Nothing was changed. Sculpt outside the hatched ground, or use a smaller brush.'},
  OPS_TERRAIN_NOT_ENABLED:{family:'design',title:'Ground sculpting is off for this region',body:'Nothing was written. Ground sculpting is not available here: the region file switches it off (terrain_sculpt), or the region\'s ground settings or the bridge and tunnel survey do not allow it.'},
  SCULPT_MIXED:{family:'design',title:'Ground strokes need a change log of their own',body:'A compile checks strokes by comparing the world with and without them, and it can only do that when no other kind of change is in the same log. Save and compile the other changes in another session, or take them back, then sculpt.'},
  SCULPT_STROKES_FIRST:{family:'design',title:'This change log holds ground strokes',body:'Building, tree and material changes cannot join a log with ground strokes yet. Take the strokes back, or make this change in another session.'},
  SCULPT_BUDGET:{family:'value',title:'That stroke is too large',body:'The brush would touch more ground than one change log may hold. Nothing was changed. Use a smaller brush or a shorter stroke.'},
  OPS_UNSUPPORTED_TERRAIN:{family:'place',title:'This ground cannot be sculpted',body:'The ground data of this window does not support that change. Nothing was written.'},
  OPS_STALE:{family:'stale',title:'The change log moved on',body:'Something was saved or a compile started since this page last read the change log. Your pending changes are kept. Read the log again, then repeat the action.',action:'reload'},
  OPS_CONFLICT:{family:'stale',title:'This change collides with a saved one',body:'Two changes set the same thing on the same feature. Nothing was written. Read the log again and decide which one stays.',action:'reload'},
  OPS_AMBIGUOUS:{family:'stale',title:'The feature could not be matched for certain',body:'More than one feature fits this change. Nothing was written. Read the log again and select the feature in the view.',action:'reload'},
  OPS_ORPHAN:{family:'compile',title:'A saved change no longer finds its feature',body:'The source data changed under it. Remove that change from the change log (see the ? sheet), then compile again.'},
  OPS_NEIGHBOUR_CHANGED:{family:'compile',title:'The compile changed a feature the change did not target',body:'The compiled world was not accepted. Take the last save back from the timeline, or change it, and save again.'},
  OPS_TERRAIN_NEIGHBOUR_CHANGED:{family:'compile',title:'This stroke would move more than the ground under it',body:'The compile compared every released file with and without the strokes and found a change outside the stroke area, for example a building, a tree or a road edge that follows the ground. Nothing was published and the compiled world is as before. Take the last save back from the timeline, then try a gentler or smaller stroke, further from buildings and roads.'},
  OPS_NOT_REALISED:{family:'compile',title:'A saved change did not appear in the compiled world',body:'The compiled world was not accepted. Take the last save back from the timeline, or change it, and save again.'},
  OPS_GATE_ATTRIBUTED:{family:'compile',title:'The compile did not accept the saved changes',body:'Take the last save back from the timeline, or change it, and save again.'},
  OPS_WRITE_UNCERTAIN:{family:'network',title:'It is not certain that the save was written',body:'The page got no clear answer. Nothing is retried by itself. Read the change log again to see what was written.',action:'reload'},
  NETWORK:{family:'network',title:'The local server did not answer',body:'Nothing is retried by itself. Read the change log again to see what was written.',action:'reload'},
  READ_REFUSED:{family:'network',title:'The page could not read the session',body:'Nothing on this page was changed: the view, the change log shown and your pending changes are as before. If the local server was restarted, open the address it printed.'},
  COMPILE_FAILED:{family:'compile',title:'The compile did not finish',body:'Your saved changes are still saved. The view stays an approximate preview until a compile succeeds.',action:'compile'},
  COMPILE_ERROR:{family:'compile',title:'The compile did not finish',body:'Your saved changes are still saved. The view stays an approximate preview until a compile succeeds.',action:'compile'}};
R.model=function(code){const c=typeof code==='string'?code:'';
  if(GENERIC_ONLY[c])return {title:R.GENERIC,body:'',action:null,code:c};
  const t=R.TABLE[c];if(!t)return {title:'That change was refused',body:'',action:'copy',code:c};
  return {title:t.title,body:t.body,action:t.action||null,code:c};};
})(typeof globalThis!=='undefined'?globalThis:this);
