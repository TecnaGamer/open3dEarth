// R2-3a. node analyse_r2.mjs RESULTS r2smoke|r2ff|r2m1 [js]
import fs from 'node:fs';
import path from 'node:path';
import F from '../../../../compiler/web/static/fly.js';

const [dir,tag,arm]=process.argv.slice(2);
const plans={r2smoke:['r2_smoke','30_oracle_base','30_stream_base','30_stream_prof'],
  r2ff:['r2_failfirst','30_oracle_base','30_stream_base'],
  r2m1:['r2_m1_js','13.9_stream_js','30_stream_js','82_stream_js']};
function requireRun(ok,msg){if(!ok)throw new Error(msg);}
requireRun(Object.hasOwn(plans,tag)&&(tag==='r2m1'?arm==='js':!arm),'expected RESULTS r2smoke|r2ff|r2m1 js');
const [plan,...ids]=plans[tag],read=id=>JSON.parse(fs.readFileSync(path.join(dir,id+'.json'),'utf8'));
const done=read(plan+'__done');
requireRun(done.plan===plan&&done.finished&&done.done===ids.length&&done.total===ids.length&&!done.errors.length,
  plan+' incomplete or failed '+JSON.stringify(done.errors));
const runs=ids.map(suffix=>{
  const id=tag+'_street'+suffix,r=read(id),q=new URLSearchParams(r.entry?.q);
  const [speed,mode,variant]=suffix.split('_');
  requireRun(r.id===id&&r.entry.id===id&&q.get('core')==='0'&&r.path==='street'&&r.speed===+speed&&r.mode===mode&&
    !r.error&&r.t?.dt.length&&r.load.tilesLoaded>0&&!r.load.errors.length&&!r.hiddenDuringRun&&r.stats.dt.max<=400,
    id+' invalid control '+JSON.stringify(r.error||r.load?.errors));
  if(variant!=='base'){
    const p=r.prof;
    requireRun(r.core?.on===false&&!r.core.badBlob&&!r.core.fallbacks.length&&q.get('prof')==='1'&&
      r.sms===(variant==='js'?1.5:1)&&p?.units.length&&!p.dropped&&p.frames.length&&
      p.units.length===Object.values(r.r1.units).reduce((n,u)=>n+u.n,0)&&
      [...p.units,...p.frames].every(u=>u.length===18&&u.slice(4).every(Number.isFinite))&&
      p.units.some(u=>u[0]==='warm'&&u[7]>0&&u[8]>0),id+' invalid or incomplete M1 counters');
  }else requireRun(!r.prof,id+' unexpected profiler');
  console.log(id,'core off | tiles',r.load.tilesLoaded,'dt',r.stats.dt,'work',r.stats.work,'flags',F.flags(r),'R1',F.r1(r));
  return r;
});

// Reorthogonalized modified Gram-Schmidt. VAOs can be exactly proportional to meshes.
// Report singular designs instead of assigning arbitrary costs to collinear columns.
const sum=(a,f)=>a.reduce((s,x,i)=>s+f(x,i),0),dot=(a,b)=>sum(a,(x,i)=>x*b[i]);
function fit(rows,columns){
  const xs=Object.values(columns).map(fn=>rows.map(fn)),y=rows.map(u=>u[4]),Q=[],R=[],beta=[];
  for(const x of xs){
    const v=x.slice(),r=Q.map(()=>0);
    for(let pass=0;pass<2;pass++)Q.forEach((q,i)=>{
      const k=dot(v,q);r[i]+=k;
      for(let j=0;j<v.length;j++)v[j]-=k*q[j];
    });
    const length=Math.sqrt(dot(v,v));
    if(length<=1e-10*Math.max(1,Math.sqrt(dot(x,x))))return {singular:Object.keys(columns)};
    Q.push(v.map(t=>t/length));R.push([...r,length]);
  }
  for(let i=Q.length-1;i>=0;i--){
    let b=dot(Q[i],y);
    for(let j=i+1;j<Q.length;j++)b-=R[j][i]*beta[j];
    beta[i]=b/R[i][i];
  }
  const residual=y.map((t,i)=>t-sum(beta,(b,j)=>b*xs[j][i]));
  const mean=sum(y,t=>t)/y.length,ss=sum(y,t=>(t-mean)**2);
  return {...Object.fromEntries(Object.keys(columns).map((k,i)=>[k,beta[i]])),
    R2:ss?1-dot(residual,residual)/ss:null,residualP95:F.pct(residual,.95),absResidualP95:F.pct(residual.map(Math.abs),.95)};
}
function report(group){
  const units=group.flatMap(r=>r.prof.units),frames=group.flatMap(r=>r.prof.frames);
  const warm=units.filter(u=>u[0]==='warm'),tex=units.filter(u=>u[0]==='tex');
  const time=sum(warm,u=>u[4]),buf=sum(warm,u=>u[9]),draw=sum(warm,u=>u[13]);
  const base={msPerMB:u=>u[8]/1e6,msPerMesh:u=>u[5],msPerUnit:()=>1};
  const separate={msPerBuffer:u=>u[7],msPerVAO:u=>u[10]};
  const model=fit(warm,base);
  console.log(group.length===1?group[0].id:'pooled','warm units',warm.length,'GL buffer uploads',sum(warm,u=>u[7]),
    'warm bytes',sum(warm,u=>u[8]),'R0 bytes',sum(group,r=>r.r0.warmBytes));
  console.log('a,b,c (decimal MB)',model);
  if(!model.singular)console.log('median tile a*3.28, b*98 ms',model.msPerMB*3.28,model.msPerMesh*98);
  console.log('separate GL costs',fit(warm,{msPerMB:base.msPerMB,...separate,msPerUnit:base.msPerUnit}),
    'with meshes',fit(warm,{...base,...separate}));
  console.log('warm ms',time,'bufferData + bufferSubData %, drawElements %, remainder %',
    [buf,draw,time-buf-draw].map(x=>time?100*x/time:null));
  console.log('texture units',tex.length,'total, image/storage, mip ms',sum(tex,u=>u[4]),sum(tex,u=>u[15]),sum(tex,u=>u[16]));
  const l2=[],largest=[];
  for(const r of group){
    const tiles=new Map(),mixed=new Set(r.prof.multi);
    r.prof.units.forEach((u,i)=>{
      if(u[0]==='warm')largest.push({id:r.id,multi:mixed.has(i),row:u});
      if(u[3]===2&&(u[0]==='warm'||u[0]==='build'))tiles.set(u[2],(tiles.get(u[2])||0)+u[4]);
    });
    l2.push(...tiles.values());
  }
  console.log('L2 build + warm ms by run and tile (mixed units charged to first tile)',F.stats(l2),
    'mixed units',largest.filter(x=>x.multi).length);
  console.log('stage frame tile level ms meshes chunks nBuf bufBytes bufMs nVao nAttrPtr nDraw drawMs textureCalls texMs mipMs nDel');
  for(const x of largest.sort((a,b)=>b.row[4]-a.row[4]).slice(0,10))console.log(x.id,x.multi?'mixed':'single',JSON.stringify(x.row));
  console.log('outside units, active frames GL ms',F.stats(frames.map(u=>u[4])),
    'buffer, draw, image/storage, mip ms',[9,13,15,16].map(i=>sum(frames,u=>u[i])),
    'worst frame',JSON.stringify(frames.reduce((a,b)=>a[4]>=b[4]?a:b)));
  for(const name of Object.keys(group[0].prof.methods)){
    const m=group.map(r=>r.prof.methods[name]);
    console.log(name,'all calls, bytes, ms',sum(m,x=>x.calls),sum(m,x=>x.bytes),sum(m,x=>x.ms));
  }
}
if(tag==='r2m1'){
  console.log('LOCAL-MEASURED for real runs only. Single runs. Timer resolution estimate ~100 us in non-isolated Chromium,',
    'coarse call sums. Fits use unit totals. bufferData returns before GPU completion. Wrapper overhead included.');
  for(const r of runs)report([r]);
  report(runs);
}else{
  for(const r of runs.slice(1)){
    const a=F.analyse(runs[0],r);
    console.log(r.id,'vs oracle',JSON.stringify(a));
    if(tag==='r2ff'){
      const flags=F.flags(r);
      requireRun(flags.stallFrames.includes(r.inject.stall.frame)&&r.t.late[r.inject.late.frame]>0,
        'injected stall or late tile missed');
    }
  }
}
