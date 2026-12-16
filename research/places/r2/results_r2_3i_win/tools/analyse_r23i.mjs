// Scratch (not reviewed) analyser for the R2-3i-win-run on the Windows PC. Based on results_r2_3f_win/tools/analyse_r23f.mjs.
// usage: node analyse_r23i.mjs RESULTS valid|t|p|cold
//   valid: every result file: load errors, retries, core on/fallbacks/badBlob, requested fixes, warmN/warmIso per variant
//   t    : timing (r3i_t1, r3i_t2 at 13.9/30/82, r3i_t3 at 82): each stream run against the oracle of its core arm, same rep
//   p    : prof pass (r3i_p1, street 30): warm/build units, per-L2-tile sums, largest warm unit, boot compile, fixesEffective
//   cold : fresh-browser runs (r3i_c<k>_v6|v8 and r3icold v6prof) against the same query in r3i_p1
import fs from 'node:fs';import path from 'node:path';
import F from '/home/tecnagamer/Documents/open3dearth/compiler/web/static/fly.js';
const [dir,mode]=process.argv.slice(2);
const VS=['v0','v6','v7','v8','v9','v10','v11'];
// expected per variant: core, fix 10 on, fix 14 on, warmN, warmIso (reader 055769c defaults; v6s = v6 + sms=1.5)
const EXP={v0:[0,0,0],v6:[1,1,0,96,false],v7:[1,1,0,24,true],v8:[1,0,1,96,false],v9:[1,1,0,24,true],v10:[1,1,0,96,true],
  v11:[1,1,1,96,false],v6s:[1,1,0,24,true],core0:[0,0,0],core1:[1,1,0,96,false],v6prof:[1,1,0,96,false],v0prof:[0,0,0]};
function need(ok,msg){if(!ok)throw new Error(msg);}
const read=id=>JSON.parse(fs.readFileSync(path.join(dir,id+'.json'),'utf8'));
const r2=x=>x==null?x:Math.round(x*100)/100;
function done(plan,n){const d=read(plan+'__done');need(d.plan===plan&&d.finished&&d.done===n&&d.total===n&&!d.errors.length,plan+' incomplete '+JSON.stringify(d.errors));return d;}
function check(id){
  const r=read(id),q=new URLSearchParams(r.entry?.q),c=r.core,v=id.split('_').pop(),e=EXP[v],prof=q.get('prof')==='1';
  need(e,id+' unknown variant');
  need(r.id===id&&!r.error&&r.t?.dt.length&&r.load.tilesLoaded>0&&!r.load.errors.length&&!r.hiddenDuringRun,id+' invalid run '+JSON.stringify(r.error||r.load?.errors));
  need((q.get('core')==='1')===!!e[0],id+' core query');
  if(e[0])need(c&&c.on===true&&!c.badBlob&&c.workers.every(w=>w.on)&&c.fallbacks.length===0&&c.tiles===r.load.tilesLoaded&&c.warmN===e[3]&&c.warmIso===e[4],
    id+' core arm invalid '+JSON.stringify(c).slice(0,300));
  else need(!c||c.on===false,id+' core unexpectedly on');
  need(r.fixes.includes(10)===!!e[1]&&r.fixes.includes(14)===!!e[2],id+' fixes '+JSON.stringify(r.fixes));
  if(prof){const p=r.prof;need(p?.units.length&&!p.dropped&&p.units.length===Object.values(r.r1.units).reduce((n,u)=>n+u.n,0)&&
      [...p.units,...p.frames].every(u=>u.length===18&&u.slice(4).every(Number.isFinite)),id+' invalid prof');
    if(e[1]||e[2]){const fe=p.fixesEffective||[];need(fe.includes(10)===!!e[1]&&fe.includes(14)===!!e[2],id+' fixesEffective '+JSON.stringify(fe));}}
  else need(!r.prof,id+' unexpected profiler');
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
  const top=warm.slice().sort((a,b)=>b[4]-a[4]).slice(0,3).map(u=>`${r2(u[4])}ms ${u[2]} f${u[1]} meshes ${u[5]} chunks ${u[6]} bytes ${u[8]}`);
  const pt=pertile(r),fr=p.frames.map(u=>u[4]),mo=p.matrixAutoUpdateOff;
  return [`${r.id} fixes ${JSON.stringify(r.fixes)} effective ${JSON.stringify(p.fixesEffective??null)} programs ${r.programs} bootCompileMs ${r2(p.bootCompileMs??null)} bootPrograms ${p.bootPrograms??null} r0.shaderWarmMs ${r2(r.r0.shaderWarmMs)} bootToRunMs ${r.bootToRunMs} tiles ${r.load.tilesLoaded} core ${r.core?JSON.stringify({on:r.core.on,chunks:r.core.chunks,draws:r.core.draws,oversize:r.core.oversize,warmN:r.core.warmN,warmIso:r.core.warmIso}):'off'}`,
    `  work/frame ${JSON.stringify(r.stats.work)} dt ${JSON.stringify(r.stats.dt)} late ${F.flags(r).lateFrames}`,
    `  warm units ${st(warm.map(u=>u[4]))} sum ${r2(warm.reduce((s,u)=>s+u[4],0))} ms, meshes ${warm.reduce((s,u)=>s+u[5],0)}, >1ms ${warm.filter(u=>u[4]>1).length}, >2ms ${warm.filter(u=>u[4]>2).length}, >10ms ${warm.filter(u=>u[4]>10).length}, >20ms ${warm.filter(u=>u[4]>20).length} (sum ${r2(warm.filter(u=>u[4]>20).reduce((s,u)=>s+u[4],0))})`,
    `  largest warm units: ${top.join(' | ')}`,
    `  build units ${st(build.map(u=>u[4]))} sum ${r2(build.reduce((s,u)=>s+u[4],0))}; tex units ${st(tex.map(u=>u[4]))} sum ${r2(tex.reduce((s,u)=>s+u[4],0))}`,
    `  L2 tiles ${pt.n}: warm ms/tile ${pt.warm}; build ms/tile ${pt.build}; warm+build ms/tile ${pt.warmPlusBuild}; warm units/tile ${pt.warmUnits}; meshes/tile ${pt.meshes}`,
    `  outside-unit GL ms/frame ${st(fr)}; r1 units ${JSON.stringify(F.r1(r).units)}`,
    `  matrixAutoUpdateOff ${mo?`frames ${mo.length}, frozen objects last ${mo.length?mo[mo.length-1][1]:null}`:'n/a'}`].join('\n');}
if(mode==='valid'){const files=fs.readdirSync(dir).filter(f=>f.endsWith('.json'));let n=0,core=0;const bad=[];
  for(const f of files){if(f.includes('__done')){const d=JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'));
      console.log(`${d.plan}: done ${d.done}/${d.total} finished ${d.finished} errors ${d.errors.length} retries ${d.retries||0}`);continue;}
    try{const r=check(f.slice(0,-5));n++;if(r.core?.on)core++;}catch(e){bad.push(e.message.slice(0,200));}}
  console.log(`valid runs ${n} (core=1 ${core}): every check passed (0 load errors, core fallbacks 0, badBlob 0, fixes and warmN/warmIso as expected)`);
  console.log(`INVALID runs ${bad.length}: ${bad.join(' || ')}`);}
if(mode==='t'){
  for(const [plan,tag,SP,n] of [['r3i_t1','r3it1',['13.9','30','82'],27],['r3i_t2','r3it2',['13.9','30','82'],27],['r3i_t3','r3it3',['82'],9]]){done(plan,n);
    for(const s of SP){const O=[0,1].map(c=>check(`${tag}_street${s}_oracle_core${c}`));
      for(const c of [0,1])console.log(`${O[c].id}: dt ${JSON.stringify(O[c].stats.dt)} work ${JSON.stringify(O[c].stats.work)} late ${F.flags(O[c]).lateFrames} pop ${O[c].pop?.maxPct}`);
      for(const v of VS){const r=check(`${tag}_street${s}_stream_${v}`),a=F.analyse(O[EXP[v][0]],r);
        console.log(`${r.id} | work p50/p99/max ${a.work.stream.p50}/${a.work.stream.p99}/${a.work.stream.max} | streamWork p99/max ${a.mainWork.p99}/${a.mainWork.max} (<=2: ${a.mainWork.pass}) | dt p99/max ${a.dt.stream.p99}/${a.dt.stream.max} vs oracle ${a.dt.oracle.p99}/${a.dt.oracle.max} (p99<=o+2: ${a.p99.pass}) | late ${a.late.frames} eps ${a.late.episodes} longest ${a.late.longestMs} | worstOver ${a.worst.framesOver} | pop ${a.pop.maxPct} (oracle ${a.pop.oracleMaxPct}, fade ${a.pop.fadeMs}, pass ${a.pop.pass}) | frames ${a.frames} | programs ${r.programs}`+
          (v==='v9'?` | r1 units ${JSON.stringify(a.r1.units)}`:''));}}}}
if(mode==='p'){done('r3i_p1',8);for(const v of ['v0','v6','v6s','v7','v8','v9','v10','v11'])console.log(profLine(check(`r3ip1_street30_stream_${v}`)));}
if(mode==='cold'){
  try{const c0=check('r3icold_street30_stream_v6prof');console.log('COLD main-session first run (fresh browser, V6)\n'+profLine(c0));}
  catch(e){console.log('COLD main-session first run (V6): INVALID, '+e.message.slice(0,160));}
  for(const v of ['v6','v8'])for(const k of [1,2,3]){done(`r3i_c${k}_${v}`,1);console.log(`COLD fresh browser ${k} ${v}\n`+profLine(check(`r3ic${k}_street30_stream_${v}`)));}
  for(const v of ['v6','v8'])console.log(`WARM same query later in the main session ${v}\n`+profLine(check(`r3ip1_street30_stream_${v}`)));}
