// Scratch (not reviewed) analyser for the R2-3f variant run on the Windows PC. Based on results_r2_3_win/tools/analyse_r2w.mjs.
// usage: node analyse_r23f.mjs RESULTS t|p|cold
//   t    : timing pass (r3f_t1, r3f_t2; no prof): per speed/variant/rep, each stream run against the oracle of its core arm
//          from the SAME rep (F.analyse), plus R1 units for V5.
//   p    : attribution pass (r3f_p1; prof=1): warm/build units, per-L2-tile sums, fixesEffective, matrixAutoUpdateOff.
//   cold : first-use runs in a fresh browser (r3fcold) against the same query later in the session (r3fp1 street30).
import fs from 'node:fs';import path from 'node:path';
import F from '/home/tecnagamer/Documents/open3dearth/compiler/web/static/fly.js';
const [dir,mode]=process.argv.slice(2);
const SP=['13.9','30','82'],VS=['v0','v1','v2','v3','v4','v5'],CORE={v0:0,v1:0,v2:1,v3:1,v4:1,v5:1};
function need(ok,msg){if(!ok)throw new Error(msg);}
const read=id=>JSON.parse(fs.readFileSync(path.join(dir,id+'.json'),'utf8'));
const r2=x=>x==null?x:Math.round(x*100)/100;
function done(plan,n){const d=read(plan+'__done');need(d.plan===plan&&d.finished&&d.done===n&&d.total===n&&!d.errors.length,plan+' incomplete '+JSON.stringify(d.errors));}
function check(id,profExpected){
  const r=read(id),q=new URLSearchParams(r.entry?.q),c=r.core;
  need(r.id===id&&!r.error&&r.t?.dt.length&&r.load.tilesLoaded>0&&!r.load.errors.length&&!r.hiddenDuringRun,id+' invalid run '+JSON.stringify(r.error||r.load?.errors));
  if(q.get('core')==='1')need(c&&c.on===true&&!c.badBlob&&c.workers.every(w=>w.on)&&c.fallbacks.length===0&&c.tiles===r.load.tilesLoaded,id+' core arm invalid '+JSON.stringify(c).slice(0,300));
  else need(!c||c.on===false,id+' core unexpectedly on');
  if(profExpected){const p=r.prof;need(p?.units.length&&!p.dropped&&p.units.length===Object.values(r.r1.units).reduce((n,u)=>n+u.n,0)&&
      [...p.units,...p.frames].every(u=>u.length===18&&u.slice(4).every(Number.isFinite)),id+' invalid prof');}
  else need(!r.prof,id+' unexpected profiler');
  const fx=(q.get('fix')||'').split(',').filter(Boolean).map(Number);need(fx.every(k=>r.fixes.includes(k)),id+' fixes not requested '+JSON.stringify(r.fixes));
  if(r.attempt>1)console.log('NOTE',id,'attempt',r.attempt);
  return r;}
const st=a=>{const s=F.stats(a);return s.n?`n ${s.n} p50 ${r2(F.pct(a,0.5))} p99 ${r2(F.pct(a,0.99))} max ${r2(s.max)}`:'n 0';};
function pertile(r){
  const p=r.prof,t=new Map(),b=new Map();
  p.units.forEach(u=>{if(u[3]!==2)return;
    if(u[0]==='warm'){const x=t.get(u[2])||{ms:0,units:0,meshes:0};x.ms+=u[4];x.units++;x.meshes+=u[5];t.set(u[2],x);}
    if(u[0]==='build'){b.set(u[2],(b.get(u[2])||0)+u[4]);}});
  const v=[...t.values()],keys=[...new Set([...t.keys(),...b.keys()])],both=keys.map(k=>(t.get(k)?.ms||0)+(b.get(k)||0));
  return {n:v.length,warm:st(v.map(x=>x.ms)),warmUnits:st(v.map(x=>x.units)),meshes:st(v.map(x=>x.meshes)),build:st([...b.values()]),warmPlusBuild:st(both)};}
function profLine(r){
  const p=r.prof,warm=p.units.filter(u=>u[0]==='warm'),build=p.units.filter(u=>u[0]==='build'),tex=p.units.filter(u=>u[0]==='tex');
  const big=warm.slice().sort((a,b)=>b[4]-a[4])[0],mo=p.matrixAutoUpdateOff;
  const pt=pertile(r),fr=p.frames.map(u=>u[4]);
  return [`${r.id} fixes ${JSON.stringify(r.fixes)} effective ${JSON.stringify(p.fixesEffective??null)} programs ${r.programs} tiles ${r.load.tilesLoaded} core ${r.core?JSON.stringify({on:r.core.on,chunks:r.core.chunks,draws:r.core.draws,oversize:r.core.oversize}):'off'}`,
    `  work/frame ${JSON.stringify(r.stats.work)} dt ${JSON.stringify(r.stats.dt)} late ${F.flags(r).lateFrames}`,
    `  warm units ${st(warm.map(u=>u[4]))} sum ${r2(warm.reduce((s,u)=>s+u[4],0))} ms, meshes ${warm.reduce((s,u)=>s+u[5],0)}, >1ms ${warm.filter(u=>u[4]>1).length}, >2ms ${warm.filter(u=>u[4]>2).length}, >20ms ${warm.filter(u=>u[4]>20).length}`,
    `  largest warm unit ${JSON.stringify(big)}`,
    `  build units ${st(build.map(u=>u[4]))} sum ${r2(build.reduce((s,u)=>s+u[4],0))}; tex units ${st(tex.map(u=>u[4]))} sum ${r2(tex.reduce((s,u)=>s+u[4],0))}`,
    `  L2 tiles ${pt.n}: warm ms/tile ${pt.warm}; build ms/tile ${pt.build}; warm+build ms/tile ${pt.warmPlusBuild}; warm units/tile ${pt.warmUnits}; meshes/tile ${pt.meshes}`,
    `  outside-unit GL ms/frame ${st(fr)}; r1 units ${JSON.stringify(F.r1(r).units)}`,
    `  matrixAutoUpdateOff ${mo?`frames ${mo.length}, frozen objects last ${mo.length?mo[mo.length-1][1]:null} max ${Math.max(0,...mo.map(x=>x[1]))}`:'n/a'}`].join('\n');}
if(mode==='t'){
  for(const [plan,tag] of [['r3f_t1','r3ft1'],['r3f_t2','r3ft2']]){done(plan,24);
    for(const s of SP){const O=[0,1].map(c=>check(`${tag}_street${s}_oracle_core${c}`,false));
      for(const c of [0,1])console.log(`${O[c].id}: dt ${JSON.stringify(O[c].stats.dt)} work ${JSON.stringify(O[c].stats.work)} late ${F.flags(O[c]).lateFrames} pop ${O[c].pop?.maxPct}`);
      for(const v of VS){const r=check(`${tag}_street${s}_stream_${v}`,false),a=F.analyse(O[CORE[v]],r);
        console.log(`${r.id} | work p50/p99/max ${a.work.stream.p50}/${a.work.stream.p99}/${a.work.stream.max} | streamWork p99/max ${a.mainWork.p99}/${a.mainWork.max} (<=2: ${a.mainWork.pass}) | dt p99/max ${a.dt.stream.p99}/${a.dt.stream.max} vs oracle ${a.dt.oracle.p99}/${a.dt.oracle.max} (p99<=o+2: ${a.p99.pass}) | late ${a.late.frames} eps ${a.late.episodes} longest ${a.late.longestMs} | worstOver ${a.worst.framesOver} | pop ${a.pop.maxPct} | frames ${a.frames} | programs ${r.programs}`+
          (v==='v5'?` | r1 units ${JSON.stringify(a.r1.units)}`:''));}}}}
if(mode==='p'){done('r3f_p1',18);for(const s of SP)for(const v of VS)console.log(profLine(check(`r3fp1_street${s}_stream_${v}`,true)));}
if(mode==='cold'){for(const v of ['v2','v0']){const c=check(`r3fcold_street30_stream_${v}prof`,true),w=check(`r3fp1_street30_stream_${v}`,true);
  console.log('COLD (first run of a fresh browser)\n'+profLine(c)+'\nWARM (same query later in the session)\n'+profLine(w));}}
