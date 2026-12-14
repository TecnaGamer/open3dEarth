// open3dearth editor core: terrain (the terrain.sculpt op: integer evaluator, schema check, node windows, pre-flight, brush -> op)
// DOM-free: names no page object, no 3D library, no network call, no storage. Runs alone under node; the page, a headless agent and any
// other host load the same file. Region millimetres and op-schema field names only. Load order (index.html): derive, ops, frame,
// session, refusals, terrain. Every file attaches to the ONE namespace object globalThis.O3E_CORE.
//
// EDIT-32. This is a PORT of compiler/ops/sculpt.py (check_op, plan_windows, evaluate), not a second design: every height is an integer
// millimetre, every weight an integer ppm, every distance an integer micrometre, and every result is the exact floor of the real-number
// formula (the Python computes a float estimate and corrects it; this file does the same, with BigInt where a product leaves 2^53).
// The compiler stays the judge: compiler/tests/test_edit32.py runs both on the same vectors and compares every node.
(function(G){
'use strict';
const C=G.O3E_CORE=G.O3E_CORE||{};
const T=C.terrain={};
// ---------- limits (compiler/ops/sculpt.py; compared name by name in the parity test)
T.MODES=['offset','level','smooth','ramp'];
T.FIELDS=['mode','path','radius_mm','hardness_permille','dz_mm','z_mm','passes','z0_mm','z1_mm'];
T.MODE_FIELDS={offset:['dz_mm'],level:['z_mm'],smooth:['passes'],ramp:['z0_mm','z1_mm']};
T.MODE_REQUIRED={offset:['dz_mm'],level:['z_mm'],smooth:[],ramp:['z0_mm','z1_mm']};
T.DEFAULT_HARDNESS=300;T.MAX_PATH_POINTS=64;T.RADIUS_MM=[1000,100000];T.MAX_DZ_MM=50000;T.Z_MM=[-500000,9000000];T.MAX_PASSES=8;
T.MAX_STROKES=2000;T.MAX_TOUCHED_NODES=4000000;T.MAX_EVALUATIONS=20000000;T.MAX_GRID_NODES=50000000;T.MAX_EXTENT_MM=33554432;
T.DEFAULT_CELL_MM=2000;T.PPM=1000000;T.COORD_LIMIT=68719476736;T.QUAD_SEGS=16;
T.CIRC=(1.0+1e-9)/Math.cos(Math.PI/(4*T.QUAD_SEGS));
const PPM=T.PPM,UM=1000,AMBIG=1e-6;
function isInt(v){return typeof v==='number'&&Number.isInteger(v);}
function isPt(v){return Array.isArray(v)&&v.length===2&&isInt(v[0])&&isInt(v[1])&&Math.abs(v[0])<T.COORD_LIMIT&&Math.abs(v[1])<T.COORD_LIMIT;}
// ---------- schema check of ONE op: [[code, message]] in the order sculpt.check_op reports them
T.checkOp=function(op){const out=[];let mode=op.mode;
  if(!(typeof mode==='string'&&T.MODES.indexOf(mode)>=0)){out.push(['OPS_BAD_VALUE','mode']);mode=null;}
  const mine=mode?T.MODE_FIELDS[mode]:[];
  Object.keys(op).filter(function(k){return ['dz_mm','z_mm','passes','z0_mm','z1_mm'].indexOf(k)>=0&&mine.indexOf(k)<0;}).sort().forEach(function(k){out.push(['OPS_UNKNOWN_FIELD',k]);});
  (mode?T.MODE_REQUIRED[mode]:[]).slice().sort().forEach(function(k){if(!(k in op))out.push(['OPS_BAD_VALUE',k]);});
  const p=op.path;
  if(!(Array.isArray(p)&&p.length>=1&&p.length<=T.MAX_PATH_POINTS&&p.every(isPt)))out.push(['OPS_BAD_VALUE','path']);
  else{const ex=[0,1].map(function(k){const v=p.map(function(q){return q[k];});return Math.max.apply(null,v)-Math.min.apply(null,v);});
    if(Math.max(ex[0],ex[1])>T.MAX_EXTENT_MM)out.push(['OPS_BAD_VALUE','path extent']);
    else if(mode==='ramp'&&!(p.length===2&&(p[0][0]!==p[1][0]||p[0][1]!==p[1][1])))out.push(['OPS_BAD_VALUE','ramp path']);}
  const r=op.radius_mm;if(!(isInt(r)&&r>=T.RADIUS_MM[0]&&r<=T.RADIUS_MM[1]))out.push(['OPS_BAD_VALUE','radius_mm']);
  const h=op.hardness_permille===undefined?T.DEFAULT_HARDNESS:op.hardness_permille;if(!(isInt(h)&&h>=0&&h<=1000))out.push(['OPS_BAD_VALUE','hardness_permille']);
  if('dz_mm' in op&&!(isInt(op.dz_mm)&&Math.abs(op.dz_mm)<=T.MAX_DZ_MM))out.push(['OPS_BAD_VALUE','dz_mm']);
  ['z_mm','z0_mm','z1_mm'].forEach(function(k){if(k in op&&!(isInt(op[k])&&op[k]>=T.Z_MM[0]&&op[k]<=T.Z_MM[1]))out.push(['OPS_BAD_VALUE',k]);});
  if('passes' in op&&!(isInt(op.passes)&&op.passes>=1&&op.passes<=T.MAX_PASSES))out.push(['OPS_BAD_VALUE','passes']);
  return out;};
T.reachMm=function(op,cell){return op.radius_mm+(op.mode==='smooth'?(op.passes===undefined?1:op.passes)*cell:0)+2*cell;};
T.outsideRegion=function(op,bbox,cell){const xs=op.path.map(function(q){return q[0];}),ys=op.path.map(function(q){return q[1];}),m=T.reachMm(op,cell);
  return Math.min.apply(null,xs)-m<bbox[0]||Math.min.apply(null,ys)-m<bbox[1]||Math.max.apply(null,xs)+m>bbox[2]||Math.max.apply(null,ys)+m>bbox[3];};
T.strokeRadiusMm=function(op,cell){return op.radius_mm+(op.mode==='smooth'?(op.passes===undefined?1:op.passes)*cell:0);};
T.marginMmUp=function(cell,extra){return Math.floor((1414214*cell+999999)/1000000)+1000+(extra||0)+1;};
T.privateBoxMm=function(op,cell,extra){const xs=op.path.map(function(q){return q[0];}),ys=op.path.map(function(q){return q[1];}),m=T.strokeRadiusMm(op,cell)+T.marginMmUp(cell,extra);
  return [Math.min.apply(null,xs)-m,Math.min.apply(null,ys)-m,Math.max.apply(null,xs)+m,Math.max.apply(null,ys)+m];};
// ---------- exact integer helpers. a, b are integers with |a| < 2^53, b > 0.
function fdiv(a,b){let q=Math.floor(a/b);const r=a-q*b;if(r<0)q-=1;else if(r>=b)q+=1;return q;}
function cdiv(a,b){return -fdiv(-a,b);}
function isqrtBig(N){if(N<2n)return N;let k=BigInt(Math.floor(Math.sqrt(Number(N))));while(k*k>N)k-=1n;while((k+1n)*(k+1n)<=N)k+=1n;return k;}
function ambiguous(x){const fr=x-Math.floor(x),eps=Math.max(AMBIG,Math.abs(x)*1e-13);return fr<eps||fr>1-eps;}
// exact floor(sqrt(n) * 1000) for an integer 0 <= n < 2^53
function sqrtUm(n){const x=Math.sqrt(n*1e6);if(!ambiguous(x))return Math.floor(x);return Number(isqrtBig(BigInt(n)*1000000n));}
// exact floor(|cross| / sqrt(den) * 1000)
function lineUm(cross,den){const c=Math.abs(cross),x=c*1000.0/Math.sqrt(den);if(!ambiguous(x))return Math.floor(x);
  const cb=BigInt(c);return Number(isqrtBig(cb*cb*1000000n/BigInt(den)));}
// exact floor((2ab + c) / 2c) = round-half-up(ab/c), 0 <= b <= c
function fdivRound(a,b,c){const y=a*b/c+0.5;if(!ambiguous(y)&&Math.abs(a)*b<9007199254740992)return Math.floor(y);
  const cb=BigInt(c);return Number((2n*BigInt(a)*BigInt(b)+cb)/(2n*cb));}
T._int={fdiv:fdiv,cdiv:cdiv,sqrtUm:sqrtUm,lineUm:lineUm,fdivRound:fdivRound};
// integer ppm weight of an integer distance (micrometres): 1 inside hardness * r, smoothstep 3u^2 - 2u^3 to 0 at r
T.weightPpm=function(dq,r,h){const rum=r*UM,inner=r*h;if(dq<=inner)return PPM;if(dq>=rum)return 0;
  let u=fdiv((rum-dq)*PPM,r*(1000-h));u=Math.max(0,Math.min(PPM,u));const U=BigInt(u),P=1000000n;return Number((3n*U*U*P-2n*U*U*U)/(P*P));};
// exact integer distance (micrometres, floor) of the node (x, y) to the polyline: one value per node, whatever the number of samples
T.distanceUm=function(x,y,path){let best=null;const n=path.length;
  for(let s=0;s<Math.max(1,n-1);s++){const a=path[s],b=n>1?path[s+1]:path[s];
    const px=x-a[0],py=y-a[1],vx=b[0]-a[0],vy=b[1]-a[1],den=vx*vx+vy*vy;let d;
    if(den===0)d=sqrtUm(px*px+py*py);
    else{const num=px*vx+py*vy;
      if(num<=0)d=sqrtUm(px*px+py*py);else if(num>=den){const qx=x-b[0],qy=y-b[1];d=sqrtUm(qx*qx+qy*qy);}else d=lineUm(px*vy-py*vx,den);}
    if(best===null||d<best)best=d;}
  return best;};
function byId(a,b){const x=String(a.id),y=String(b.id);return x<y?-1:x>y?1:0;}     // ids are ASCII (schema ID_RE): code-unit order = byte order
// ---------- node windows and budgets, before anything is evaluated. Throws Error('OUT_OF_REGION') or Error('BUDGET').
T.planWindows=function(ops,x0,y0,cell,nx,ny){
  if(nx*ny>T.MAX_GRID_NODES||ops.length>T.MAX_STROKES)throw new Error('BUDGET');
  const out=[];let touched=0,evals=0;
  ops.slice().sort(byId).forEach(function(op){if(T.checkOp(op).length)throw new Error('BUDGET');
    const r=op.radius_mm,xs=op.path.map(function(q){return q[0];}),ys=op.path.map(function(q){return q[1];});
    const i0=cdiv(Math.min.apply(null,xs)-r-x0,cell),i1=fdiv(Math.max.apply(null,xs)+r-x0,cell),j0=cdiv(Math.min.apply(null,ys)-r-y0,cell),j1=fdiv(Math.max.apply(null,ys)+r-y0,cell);
    if(i0<1||j0<1||i1>nx-2||j1>ny-2)throw new Error('OUT_OF_REGION');
    const wi=i1-i0+1,wj=j1-j0+1,passes=op.mode==='smooth'?(op.passes===undefined?1:op.passes):1;
    touched+=wi*wj;evals+=wi*wj*(op.path.length+passes);
    if(touched>T.MAX_TOUCHED_NODES||evals>T.MAX_EVALUATIONS)throw new Error('BUDGET');
    out.push({op:op,i0:i0,i1:i1,j0:j0,j1:j1,passes:passes});});
  return out;};
// ---------- THE evaluator. ops: terrain.sculpt dicts (any order; evaluated by ascending id). zmm: base node heights, integer millimetres,
// row 0 = south, node (j, i) at index j*nx+i and position (x0 + i*cell, y0 + j*cell). delta0 (optional): the delta of strokes already
// evaluated, which the new ones see (the same as evaluating them all in one call; tested). -> {delta: Int32Array, stats}.
T.evaluate=function(ops,zmm,x0,y0,cell,nx,ny,delta0){
  const plan=T.planWindows(ops,x0,y0,cell,nx,ny),delta=new Int32Array(nx*ny);if(delta0)delta.set(delta0);
  let touched=0,evals=0;const per={};
  plan.forEach(function(w){const op=w.op,r=op.radius_mm,h=op.hardness_permille===undefined?T.DEFAULT_HARDNESS:op.hardness_permille;
    const wi=w.i1-w.i0+1,wj=w.j1-w.j0+1,mode=op.mode;touched+=wi*wj;evals+=wi*wj*(op.path.length+w.passes);
    const wt=new Int32Array(wi*wj),before=new Int32Array(wi*wj);
    for(let j=0;j<wj;j++)for(let i=0;i<wi;i++){const k=j*wi+i,g=(w.j0+j)*nx+w.i0+i;before[k]=delta[g];
      wt[k]=T.weightPpm(T.distanceUm(x0+(w.i0+i)*cell,y0+(w.j0+j)*cell,op.path),r,h);}
    if(mode==='offset'){for(let j=0;j<wj;j++)for(let i=0;i<wi;i++){const k=j*wi+i;if(wt[k])delta[(w.j0+j)*nx+w.i0+i]+=fdiv(op.dz_mm*wt[k],PPM);}}
    else if(mode==='level'||mode==='ramp'){let A=null,vx=0,vy=0,den=0;if(mode==='ramp'){A=op.path[0];vx=op.path[1][0]-A[0];vy=op.path[1][1]-A[1];den=vx*vx+vy*vy;}
      for(let j=0;j<wj;j++)for(let i=0;i<wi;i++){const k=j*wi+i,g=(w.j0+j)*nx+w.i0+i;let zt;
        if(mode==='level')zt=op.z_mm;
        else{const num=Math.max(0,Math.min(den,(x0+(w.i0+i)*cell-A[0])*vx+(y0+(w.j0+j)*cell-A[1])*vy));
          zt=op.z1_mm>=op.z0_mm?op.z0_mm+fdivRound(op.z1_mm-op.z0_mm,num,den):op.z0_mm-fdivRound(op.z0_mm-op.z1_mm,num,den);}
        delta[g]+=fdiv((zt-(zmm[g]+delta[g]))*wt[k],PPM);}}
    else{const hi=wi+2,cur=new Float64Array(hi*(wj+2));            // smooth: Jacobi passes toward the 3x3 mean, window + a 1-node halo
      for(let p=0;p<w.passes;p++){
        for(let j=0;j<wj+2;j++)for(let i=0;i<hi;i++){const g=(w.j0-1+j)*nx+w.i0-1+i;cur[j*hi+i]=zmm[g]+delta[g];}
        for(let j=0;j<wj;j++)for(let i=0;i<wi;i++){const c=(j+1)*hi+i+1;
          const s9=cur[c-hi-1]+cur[c-hi]+cur[c-hi+1]+cur[c-1]+cur[c]+cur[c+1]+cur[c+hi-1]+cur[c+hi]+cur[c+hi+1];
          delta[(w.j0+j)*nx+w.i0+i]+=fdiv((fdiv(s9,9)-cur[c])*wt[j*wi+i],PPM);}}}
    let changed=0,mx=0;for(let j=0;j<wj;j++)for(let i=0;i<wi;i++){const d=delta[(w.j0+j)*nx+w.i0+i]-before[j*wi+i];if(d!==0)changed++;if(Math.abs(d)>mx)mx=Math.abs(d);}
    per[op.id]={nodes_window:wi*wj,nodes_changed:changed,max_abs_dz_mm:mx,window:[w.i0,w.j0,w.i1,w.j1]};});
  let nz=0,ma=0;for(let g=0;g<delta.length;g++){if(delta[g]!==0)nz++;if(Math.abs(delta[g])>ma)ma=Math.abs(delta[g]);}
  return {delta:delta,stats:{touched_nodes:touched,evaluations:evals,per_op:per,nodes_changed:nz,max_abs_delta_mm:ma}};};
// bilinear read of a node grid (heights or deltas) at a region position; null outside the grid
T.sample=function(grid,x0,y0,cell,nx,ny,x,y){const fx=(x-x0)/cell,fy=(y-y0)/cell;if(!(fx>=0&&fy>=0&&fx<=nx-1&&fy<=ny-1))return null;
  const i=Math.min(nx-2,Math.floor(fx)),j=Math.min(ny-2,Math.floor(fy)),u=fx-i,v=fy-j,g=j*nx+i;
  return (grid[g]*(1-u)+grid[g+1]*u)*(1-v)+(grid[g+nx]*(1-u)+grid[g+nx+1]*u)*v;};
// ---------- geometry for the pre-flight (advisory floats; the compile is the judge and this errs on the refusing side)
function segPt(a,b,p){const vx=b[0]-a[0],vy=b[1]-a[1],d=vx*vx+vy*vy;let t=d?((p[0]-a[0])*vx+(p[1]-a[1])*vy)/d:0;t=Math.max(0,Math.min(1,t));return Math.hypot(a[0]+t*vx-p[0],a[1]+t*vy-p[1]);}
function cross(o,a,b){return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]);}
function segSeg(a,b,c,d){const d1=cross(c,d,a),d2=cross(c,d,b),d3=cross(a,b,c),d4=cross(a,b,d);
  if(((d1>0&&d2<0)||(d1<0&&d2>0))&&((d3>0&&d4<0)||(d3<0&&d4>0)))return 0;return Math.min(segPt(a,b,c),segPt(a,b,d),segPt(c,d,a),segPt(c,d,b));}
T.inRing=function(ring,p){let r=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[i],b=ring[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])r=!r;}return r;};
// poly = [outer ring, hole, ...] in region mm
T.inPolygon=function(poly,p){if(!T.inRing(poly[0],p))return false;for(let h=1;h<poly.length;h++)if(T.inRing(poly[h],p))return false;return true;};
T.pathPolygonDistance=function(path,poly){if(path.some(function(p){return T.inPolygon(poly,p);}))return 0;let best=Infinity;
  poly.forEach(function(ring){for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    if(path.length===1)best=Math.min(best,segPt(ring[j],ring[i],path[0]));else for(let s=0;s<path.length-1;s++)best=Math.min(best,segSeg(path[s],path[s+1],ring[j],ring[i]));}});
  return best;};
// ---------- pre-flight: would the compile refuse this stroke for a reason that is public knowledge? -> null | refusal code.
// info = the server's /api/terrain answer: {x0_mm, y0_mm, cell_mm, nx, ny, reach_mm, clear_mm, no_sculpt: [polygon], coverage_mm}.
// bbox = the edit window; this never says anything about a protected place: the server sends none and this function knows none.
T.preflight=function(op,info,bbox){
  if(T.checkOp(op).length)return 'OPS_BAD_VALUE';
  const cell=info.cell_mm;
  if(op.path.some(function(p){return p[0]<bbox[0]||p[1]<bbox[1]||p[0]>bbox[2]||p[1]>bbox[3];})||T.outsideRegion(op,bbox,cell))return 'OPS_OUTSIDE_REGION';
  try{T.planWindows([op],info.x0_mm,info.y0_mm,cell,info.nx,info.ny);}catch(e){return e.message==='OUT_OF_REGION'?'OPS_OUTSIDE_REGION':'OPS_BAD_VALUE';}
  const cv=info.coverage_mm,b=T.privateBoxMm(op,cell,info.reach_mm),c=info.clear_mm;
  if(!cv||b[0]-c<cv[0]||b[1]-c<cv[1]||b[2]+c>cv[2]||b[3]+c>cv[3])return 'OPS_TERRAIN_REFUSED';
  const R=T.strokeRadiusMm(op,cell)*T.CIRC+1;
  if((info.no_sculpt||[]).some(function(poly){return T.pathPolygonDistance(op.path,poly)<=R;}))return 'OPS_TERRAIN_REFUSED';
  return null;};
// ---------- brush -> op. The brush speaks the artist's four verbs; the op has the schema's modes.
// brush = {mode: 'raise' | 'lower' | 'level' | 'smooth', radius_mm, hardness_permille, strength_mm, passes, z_mm (level: the target height)}
T.BRUSH_MODES=[['raise','Raise'],['lower','Lower'],['level','Flatten'],['smooth','Smooth']];
T.BRUSH_DEFAULT={mode:'raise',radius_mm:8000,hardness_permille:300,strength_mm:500,passes:2,z_mm:null};
T.clampBrush=function(b){const o=Object.assign({},T.BRUSH_DEFAULT,b);
  o.radius_mm=Math.max(T.RADIUS_MM[0],Math.min(T.RADIUS_MM[1],Math.round(o.radius_mm/100)*100));
  o.hardness_permille=Math.max(0,Math.min(1000,Math.round(o.hardness_permille/10)*10));
  o.strength_mm=Math.max(10,Math.min(T.MAX_DZ_MM,Math.round(o.strength_mm/10)*10));
  o.passes=Math.max(1,Math.min(T.MAX_PASSES,Math.round(o.passes)));
  if(!T.BRUSH_MODES.some(function(m){return m[0]===o.mode;}))o.mode='raise';return o;};
// the pointer samples of one drag -> at most MAX_PATH_POINTS integer points: duplicates dropped, then Douglas-Peucker with a growing tolerance.
// The stroke is ONE capsule along this path with ONE weight per node, so a slow drag and a fast one over the same line give the same op.
function dp(pts,tol){if(pts.length<3)return pts.slice();let far=0,idx=0;const a=pts[0],b=pts[pts.length-1];
  for(let i=1;i<pts.length-1;i++){const d=segPt(a,b,pts[i]);if(d>far){far=d;idx=i;}}
  if(far<=tol)return [a,b];return dp(pts.slice(0,idx+1),tol).slice(0,-1).concat(dp(pts.slice(idx),tol));}
T.simplifyPath=function(pts,tol){const p=[];(pts||[]).forEach(function(q){const v=[Math.round(q[0]),Math.round(q[1])];if(!p.length||p[p.length-1][0]!==v[0]||p[p.length-1][1]!==v[1])p.push(v);});
  let t=tol||100,out=dp(p,t);while(out.length>T.MAX_PATH_POINTS){t*=1.5;out=dp(p,t);}return out;};
T.strokeOp=function(brush,path,id){const b=T.clampBrush(brush),o={op:'terrain.sculpt',mode:b.mode==='level'?'level':b.mode==='smooth'?'smooth':'offset',path:path,radius_mm:b.radius_mm,hardness_permille:b.hardness_permille};
  if(id)o.id=id;
  if(o.mode==='offset')o.dz_mm=b.mode==='lower'?-b.strength_mm:b.strength_mm;else if(o.mode==='level')o.z_mm=Math.round(b.z_mm);else o.passes=b.passes;return o;};
// Stroke ids. The op log is evaluated in ascending id order, so a new stroke must sort after every stroke it was drawn on top of:
// 'ui-s' + 13 digits of milliseconds + '-' + 3 digits. `after` = the ids already in the log and pending.
T.STROKE_ID=/^ui-s(\d{13})-(\d{3})$/;
T.strokeId=function(nowMs,after){let ms=Math.floor(nowMs),seq=0;(after||[]).forEach(function(i){const m=T.STROKE_ID.exec(String(i));if(!m)return;const t=Number(m[1]),s=Number(m[2]);
    if(t>ms||(t===ms&&s>=seq)){ms=t;seq=s+1;}});
  if(seq>999){ms+=1;seq=0;}return 'ui-s'+String(ms).padStart(13,'0')+'-'+String(seq).padStart(3,'0');};
function m1(mm){return (mm/1000).toFixed(Math.abs(mm)%1000===0?0:Math.abs(mm)%100===0?1:2)+' m';}
T.strokeWords=function(o){const r='radius '+m1(o.radius_mm);
  if(o.mode==='offset')return (o.dz_mm<0?'lower ':'raise ')+m1(Math.abs(o.dz_mm))+', '+r;
  if(o.mode==='level')return 'flatten to '+(o.z_mm/1000).toFixed(2)+' m, '+r;
  if(o.mode==='smooth')return 'smooth, '+(o.passes===undefined?1:o.passes)+' pass'+((o.passes===undefined?1:o.passes)===1?'':'es')+', '+r;
  return 'ramp, '+r;};
// ---------- the pending strokes live in the session's pending map under ONE reserved key (no feature key can be it: keys are 'way/1', 'tree:..')
T.KEY='@terrain';
T.pendingStrokes=function(pending){const e=pending&&pending[T.KEY];return e&&Array.isArray(e.strokes)?e.strokes:[];};
T.savedStrokes=function(ops){return (ops||[]).filter(function(o){return o.op==='terrain.sculpt';});};
T.NEUTRAL=['note','review-mark'];
T.isFeatureOp=function(o){return !!o&&o.op!=='terrain.sculpt'&&T.NEUTRAL.indexOf(o.op)<0;};
// A change log with strokes may hold only strokes, notes and review marks (compiler/ops/schema.py experimental_exclusive): the compile compares
// the world with and without the strokes, and can only do that when nothing else rides in the same log.
T.hasFeatureEdits=function(ops,pending){return (ops||[]).some(T.isFeatureOp)||Object.keys(pending||{}).some(function(k){return k!==T.KEY&&Object.keys(pending[k]||{}).length>0;});};
T.hasStrokes=function(ops,pending){return T.savedStrokes(ops).length>0||T.pendingStrokes(pending).length>0;};
// why the tool is off, in plain words; chosen by code (the server sends the code, never a sentence)
T.WHY={SCULPT_OFF:'Ground sculpting is switched off for this region. It is on when the region file sets terrain_sculpt to ops.',
  SCULPT_MODE:'Ground sculpting is not available with this region\'s ground settings (it needs the plain ground grid, without corridor zones).',
  SCULPT_NO_SURVEY:'Ground sculpting is off here: the bridge and tunnel survey does not cover this window, so no stroke could be checked.',
  SCULPT_MIXED:'This change log already holds building, tree or material changes. Ground strokes need a change log of their own for now.',
  SCULPT_LOADING:'The ground is still loading.',SCULPT_NO_GROUND:'The ground of this window could not be read, so the brush has nothing to follow.'};
// -> {ok, code, text}. sc = session.sculpt from the server ({enabled, why}); ready = the view has the ground grid
T.availability=function(sc,ops,pending,ready){
  if(!sc||!sc.enabled){const c=sc&&T.WHY[sc.why]?sc.why:'SCULPT_OFF';return {ok:false,code:c,text:T.WHY[c]};}
  if(T.hasFeatureEdits(ops,pending))return {ok:false,code:'SCULPT_MIXED',text:T.WHY.SCULPT_MIXED};
  if(ready===false)return {ok:false,code:'SCULPT_LOADING',text:T.WHY.SCULPT_LOADING};
  return {ok:true,code:null,text:''};};
// the verification block of a compiled stroke layer, in words. v = {status, records, changed, covered_changed} (the server's typed copy)
T.verifiedText=function(v){if(!v||v.status!=='ACCEPT')return '';
  return 'Verified: only ground inside the strokes changed. '+v.changed+' of '+v.records+' released records changed, '+v.covered_changed+' of them inside the stroke area.';};
})(typeof globalThis!=='undefined'?globalThis:this);
