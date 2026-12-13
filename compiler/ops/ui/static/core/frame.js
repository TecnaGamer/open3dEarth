// open3dearth editor core: frame (world metres <-> region millimetres)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
const F=C.frame={};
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
})(typeof globalThis!=='undefined'?globalThis:this);
