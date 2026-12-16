"""Scratch (R2-3h-diagnose, not reviewed, NOT a repo source change): writes an instrumented COPY of compiler/web/static/reader.js
for the Windows diagnosis site only. With ?diag=1 the copy records, per run frame, the queue state and what the frame did,
and per tile the lifecycle events; flyEnd adds them to the fly result as r.diag. Without ?diag=1 only a few dead branches
differ. Every anchor must match exactly once (else the script fails).
usage: python3 make_diag_reader.py <reader.js in> <reader.js out>
Per-frame row (r.diag.frames): i, frameNo, dt, work, sin, sw, late, warmQ tiles, warm meshes left, buildQ, texQ, waitT,
  inflight, busy workers, warm meshes this frame, warm bytes this frame, oversize warmed this frame (0/1), warm ms, tex ms,
  tiles loaded this frame, ring issued, want issued, cancels, evictions, tex uploads, new programs, late list
  (id:state[:warmI/warmM][:qPos]).
Tile events (r.diag.tiles[id].ev): [kind, frameNo, ms], kinds: Lw/Lr load issued (wanted/ring), F fetched, P<busy> posted to
  a worker with <busy> jobs already there, W worker result back, B built (meshes made), w0 first mesh warmed, R ready,
  S first shown after this load, X cancelled, E evicted.
"""
import sys
src = open(sys.argv[1], encoding="utf-8").read()
def rep(old, new):
    global src
    k = src.count(old)
    assert k == 1, (k, old[:80])
    src = src.replace(old, new)
rep("const PROF=Q.get('prof')==='1',CORE_REQUESTED=Q.get('core')==='1';",
    "const PROF=Q.get('prof')==='1',CORE_REQUESTED=Q.get('core')==='1';\n"
    "const DIAG=Q.get('diag')==='1',DG={frames:[],tiles:{}};let DGW=0,DGT=0,DGprev=null;\n"
    "function dgT(n,k){if(!DIAG)return;const r=DG.tiles[n.id]||(DG.tiles[n.id]={lvl:n.lvl,ev:[]});if(r.ev.length<400)r.ev.push([k,frameNo,Math.round(performance.now()*10)/10]);}")
# tile lifecycle
rep("async function load(n){n.state='loading';inflight++;", "async function load(n){dgT(n,n.viaRing?'Lr':'Lw');n.state='loading';inflight++;")
rep("    b=await r.arrayBuffer();}finally{netDone(n);}", "    b=await r.arrayBuffer();dgT(n,'F');}finally{netDone(n);}")
rep("  const m=await(FX[9]?expEnqueue(n,b):postJob(objW.reduce(function(a,x){return x.busy<a.busy?x:a;}),n,b));",
    "  if(DIAG&&!FX[9])dgT(n,'P'+objW.reduce(function(a,x){return x.busy<a.busy?x:a;}).busy);\n"
    "  const m=await(FX[9]?expEnqueue(n,b):postJob(objW.reduce(function(a,x){return x.busy<a.busy?x:a;}),n,b));dgT(n,'W');")
rep("    const t3=performance.now();\n    o.visible=false;root.add(o);", "    const t3=performance.now();dgT(n,'B');\n    o.visible=false;root.add(o);")
rep("function cancel(n){if(n.cancelled)return;", "function cancel(n){if(n.cancelled)return;dgT(n,'X');")
rep("function evict(n){if(!n.obj)return;", "function evict(n){if(!n.obj)return;dgT(n,'E');n.dgS=0;")
rep("function warmFinish(n){if(n.state!=='warm')return;\n  if(texDone(n)||!(visAnc(n)||visDesc(n))){n.state='ready';",
    "function warmFinish(n){if(n.state!=='warm')return;\n  if(texDone(n)||!(visAnc(n)||visDesc(n))){dgT(n,'R');n.state='ready';")
rep("{n.state='ready';n.warmT=null;n.inWait=false;dirty=true;S.r1.texWaitMs+=now-n.warmAt;}",
    "{dgT(n,'R');n.state='ready';n.warmT=null;n.inWait=false;dirty=true;S.r1.texWaitMs+=now-n.warmAt;}")
rep("      n.warmI++;sel.push(x);bytes+=x.userData.wb;}", "      if(n.warmI===0)dgT(n,'w0');n.warmI++;sel.push(x);bytes+=x.userData.wb;}")
rep("    if(n.state==='ready')show.push(n);else{n.wantF=frameNo;want.push(n);}}",
    "    if(n.state==='ready'){show.push(n);if(DIAG&&n.dgS!==n.loads){n.dgS=n.loads;dgT(n,'S');}}else{n.wantF=frameNo;want.push(n);}}")
rep("  if(n.state==='ready'){n.showF=frameNo;show.push(n);}else pushWant(n);}",
    "  if(n.state==='ready'){n.showF=frameNo;show.push(n);if(DIAG&&n.dgS!==n.loads){n.dgS=n.loads;dgT(n,'S');}}else pushWant(n);}")
# per-frame warm / tex time (sms=0 path) and streamStep (sms>0 path: all of it counted as warm ms column)
rep("function warmStep(){const t0=performance.now();warmRun(WARM_MB*1048576,true);SIN+=performance.now()-t0;}",
    "function warmStep(){const t0=performance.now();warmRun(WARM_MB*1048576,true);const d=performance.now()-t0;SIN+=d;DGW+=d;}")
rep("  while(texQ.length){texOne();if(performance.now()-t0>=TEX_MS)break;}\n  SIN+=performance.now()-t0;}",
    "  while(texQ.length){texOne();if(performance.now()-t0>=TEX_MS)break;}\n  SIN+=performance.now()-t0;DGT+=performance.now()-t0;}")
# late list and the per-frame row
rep("    for(const n of ideal){if(n.obj&&n.obj.visible&&n.state==='ready')continue;if(!shownBelow(n))late++;}",
    "    const lateL=[];for(const n of ideal){if(n.obj&&n.obj.visible&&n.state==='ready')continue;if(!shownBelow(n)){late++;\n"
    "      if(DIAG)lateL.push(n.id+':'+(n.state||'-')+(n.state==='warm'&&n.warmM?':'+n.warmI+'/'+n.warmM.length+':q'+warmQ.indexOf(n):''));}}")
rep("    f.t.calls.push(renderer.info.render.calls);f.t.s.push(Math.round(f.s*10)/10);",
    "    f.t.calls.push(renderer.info.render.calls);f.t.s.push(Math.round(f.s*10)/10);\n"
    "    if(DIAG){const c=[S.r0.warmMeshes,S.r0.warmBytes,S.tilesLoaded,S.r1.ringIssued,S.r1.wantIssued,S.r0.cancels,S.r0.evictions,S.r0.texUploads,renderer.info.programs.length],p=DGprev||c;\n"
    "      let left=0;for(const n of warmQ)if(n.warmM)left+=n.warmM.length-n.warmI;let busy=0;for(const w of objW)busy+=w.busy;\n"
    "      DG.frames.push([f.t.dt.length-1,frameNo,f.t.dt[f.t.dt.length-1],f.t.work[f.t.work.length-1],r2(SIN),r2(SW),late,warmQ.length,left,buildQ.length,texQ.length,waitT.length,\n"
    "        inflight,busy,c[0]-p[0],c[1]-p[1],oversizeFrame===frameNo?1:0,r2(DGW),r2(DGT),c[2]-p[2],c[3]-p[3],c[4]-p[4],c[5]-p[5],c[6]-p[6],c[7]-p[7],c[8]-p[8],lateL]);DGprev=c;}")
rep("  SW=0;f.prevNow=now;}", "  SW=0;DGW=0;DGT=0;f.prevNow=now;}")
rep("  if(PROF)r.prof=S.prof;if(PROF||CORE)r.core=S.core;", "  if(PROF)r.prof=S.prof;if(PROF||CORE)r.core=S.core;if(DIAG)r.diag=DG;")
open(sys.argv[2], "w", encoding="utf-8").write(src)
print("ok", len(src))
