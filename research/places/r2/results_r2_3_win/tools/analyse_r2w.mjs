// Scratch (not repo) analyser for the R2-3 core arms on the Windows PC. Based on research/places/r2/tools/analyse_r2.mjs.
// node analyse_r2w.mjs RESULTS r2wsmoke|r2wff|r2m1core|r2m1js|r2whead|r2wunits
import fs from 'node:fs';import path from 'node:path';
import F from '/home/tecnagamer/Documents/open3dearth/compiler/web/static/fly.js';
const [dir,tag]=process.argv.slice(2);
const SP=['13.9','30','82'];
const plans={r2wsmoke:['r2w_smoke','r2wsmoke',['30_oracle_base','30_stream_base','30_stream_prof']],
  r2wff:['r2w_failfirst','r2wff',['30_oracle_base','30_stream_coreinject','30_stream_inject']],
  r2m1core:['r2w_m1_core','r2m1',SP.map(s=>s+'_stream_core')],r2m1js:['r2_m1_js','r2m1',SP.map(s=>s+'_stream_js')],
  r2whead:['r2w_head','r2whead',SP.flatMap(s=>['core0','core1'].flatMap(c=>[s+'_oracle_'+c,s+'_stream_'+c]))],
  r2wunits:['r2w_units','r2wunits',SP.flatMap(s=>[s+'_stream_core0',s+'_stream_core1'])]};
function need(ok,msg){if(!ok)throw new Error(msg);}
need(Object.hasOwn(plans,tag),'tag');
const [plan,prefix,ids]=plans[tag],read=id=>JSON.parse(fs.readFileSync(path.join(dir,id+'.json'),'utf8'));
const done=read(plan+'__done');
need(done.plan===plan&&done.finished&&done.done===ids.length&&done.total===ids.length&&!done.errors.length,plan+' incomplete '+JSON.stringify(done.errors));
const sum=(a,f)=>a.reduce((s,x,i)=>s+f(x,i),0);
const R={};
for(const suffix of ids){
  const id=prefix+'_street'+suffix,r=read(id),q=new URLSearchParams(r.entry?.q),[speed,mode,variant]=suffix.split('_');
  const core=q.get('core'),c=r.core,inj=q.has('coreinject');
  need(r.id===id&&r.speed===+speed&&r.mode===mode&&!r.error&&r.t?.dt.length&&r.load.tilesLoaded>0&&!r.load.errors.length&&!r.hiddenDuringRun,id+' invalid run '+JSON.stringify(r.error||r.load?.errors));
  if(core==='1')need(c&&c.on===true&&!c.badBlob&&c.workers.every(w=>w.on)&&(inj?c.fallbacks.length>0:c.fallbacks.length===0&&c.tiles===r.load.tilesLoaded),
    id+' core arm invalid '+JSON.stringify(c).slice(0,300));
  else need(!c||c.on===false,id+' core unexpectedly on');
  if(q.get('prof')==='1'){const p=r.prof;need(p?.units.length&&!p.dropped&&p.units.length===Object.values(r.r1.units).reduce((n,u)=>n+u.n,0)&&
      [...p.units,...p.frames].every(u=>u.length===18&&u.slice(4).every(Number.isFinite)),id+' invalid prof');}
  else need(!r.prof,id+' unexpected profiler');
  R[suffix]=r;
  console.log(id,'core',c?JSON.stringify({on:c.on,tiles:c.tiles,chunks:c.chunks,draws:c.draws,oversize:c.oversize,fallbacks:c.fallbacks.length,badBlob:c.badBlob,compileMs:c.compileMs}):'off',
    '| tiles',r.load.tilesLoaded,'dt',JSON.stringify(r.stats.dt),'work',JSON.stringify(r.stats.work),'flags',JSON.stringify(F.flags(r)),'units',JSON.stringify(F.r1(r)?.units));
}
function pertile(r){
  const p=r.prof,t=new Map();
  p.units.forEach((u,i)=>{if(u[0]!=='warm'||u[3]!==2)return;const x=t.get(u[2])||{bd:0,cb:0,n7:0,bytes:0,ms:0,units:0,vao:0,draw:0};
    x.n7+=u[7];x.bytes+=u[8];x.ms+=u[4];x.units++;x.vao+=u[10];x.draw+=u[12];
    x.bd+=p.bufferData?p.bufferData[i]:u[7];x.cb+=p.createBuffer?p.createBuffer[i]:NaN;t.set(u[2],x);});
  const v=[...t.values()],st=k=>F.stats(v.map(x=>x[k]));
  const warm=p.units.filter(u=>u[0]==='warm');
  console.log(r.id,'L2 tiles',v.length,'bufferData/tile',JSON.stringify(st('bd')),'createBuffer/tile',JSON.stringify(st('cb')),'col7 (bufferData+SubData)/tile',JSON.stringify(st('n7')),
    'bytes/tile',JSON.stringify(st('bytes')),'VAO/tile',JSON.stringify(st('vao')),'warm units/tile',JSON.stringify(st('units')),'warm ms/tile',JSON.stringify(st('ms')));
  console.log(r.id,'all warm units',warm.length,'sum bufferData',p.bufferData?sum(p.units,(u,i)=>u[0]==='warm'?p.bufferData[i]:0):sum(warm,u=>u[7]),
    'sum createBuffer',p.createBuffer?sum(p.units,(u,i)=>u[0]==='warm'?p.createBuffer[i]:0):'n/a','sum col7',sum(warm,u=>u[7]),'warm bytes',sum(warm,u=>u[8]),
    'warm ms',Math.round(sum(warm,u=>u[4])*10)/10,'warm unit ms',JSON.stringify(F.stats(warm.map(u=>u[4]))),'VAO',sum(warm,u=>u[10]),'draws',sum(warm,u=>u[12]),
    'methods',JSON.stringify(Object.fromEntries(Object.entries(p.methods).map(([k,m])=>[k,m.calls]))));
  const big=p.units.map((u,i)=>[u,i]).filter(([u])=>u[0]==='warm').sort((a,b)=>b[0][4]-a[0][4]).slice(0,5);
  for(const [u,i] of big)console.log('  top warm',JSON.stringify(u),'multi',p.multi.includes(i));
  console.log('  outside-unit GL ms',JSON.stringify(F.stats(p.frames.map(u=>u[4]))));
}
const line=(o,s)=>{const a=F.analyse(o,s);return `${s.id} vs ${o.id}: dt p99/max ${a.dt.stream.p99}/${a.dt.stream.max} (oracle ${a.dt.oracle.p99}/${a.dt.oracle.max}) work p50/p99/max ${a.work.stream.p50}/${a.work.stream.p99}/${a.work.stream.max} streamWork p99/max ${a.mainWork.p99}/${a.mainWork.max} late ${a.late.frames} (eps ${a.late.episodes}, longest ${a.late.longestMs} ms) worstOver ${a.worst.framesOver} pop ${JSON.stringify(a.pop)} flags ${JSON.stringify(a.flags)} pass p99/worst/mainWork/late ${a.p99.pass}/${a.worst.pass}/${a.mainWork.pass}/${a.late.pass}`;};
if(tag==='r2wsmoke'||tag==='r2wff'){const o=R['30_oracle_base'];for(const k of ids.slice(1))console.log(line(o,R[k]));
  if(tag==='r2wff'){const r=R['30_stream_inject'],fl=F.flags(r);need(fl.stallFrames.includes(r.inject.stall.frame)&&r.t.late[r.inject.late.frame]>0,'injected stall/late missed');
    console.log('inject detected: stall frame',r.inject.stall.frame,'late frame',r.inject.late.frame,'| coreinject fallbacks',JSON.stringify(R['30_stream_coreinject'].core.fallbacks));}
  if(tag==='r2wsmoke')pertile(R['30_stream_prof']);}
if(tag.startsWith('r2m1'))for(const k of ids)pertile(R[k]);
if(tag==='r2whead')for(const s of SP)for(const c of ['core0','core1'])console.log(line(R[s+'_oracle_'+c],R[s+'_stream_'+c]));
if(tag==='r2wunits'){const H=JSON.parse;for(const s of SP)for(const c of ['core0','core1']){const r=R[s+'_stream_'+c];let o=null;
  try{o=read('r2whead_street'+s+'_oracle_'+c);}catch(e){}
  console.log(o?line(o,r):r.id+' (no oracle)');const u=F.r1(r).units;
  console.log('  units build max',u.build.max,'warm max',u.warm.max,'tex max',u.tex.max,'over budget build/warm/tex',u.build.over,u.warm.over,u.tex.over,'n',u.build.n,u.warm.n,u.tex.n);}}
