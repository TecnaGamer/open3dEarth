// Scratch (R2-3h-diagnose, not reviewed): one line per stream run (against the oracle of the same rep and core) for the
// mitigation plans r3h_m / r3h_m30 and the diag plan r3h_d. usage: node compare_r23h.mjs <results dir>
import fs from 'node:fs';import path from 'node:path';
import F from '/home/tecnagamer/Documents/open3dearth/compiler/web/static/fly.js';
const dir=process.argv[2];
const files=fs.readdirSync(dir).filter(f=>/^r3h(d\d|m\d|m30)_.*_stream_.*\.json$/.test(f)).sort();
const read=f=>JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'));
const rows=[];
for(const f of files){const r=read(f),core=r.core&&r.core.on?1:0;
  if(r.error||!r.t||r.load.errors.length||(r.core&&r.core.fallbacks&&r.core.fallbacks.length)||(r.core&&r.core.badBlob)){console.log('INVALID',f);continue;}
  const o=read(f.replace(/_stream_.*$/,'_oracle_core'+core+'.json')),a=F.analyse(o,r),fr=r.diag.frames;
  const warm=fr.filter(x=>x[14]>0);
  const v=f.replace(/^r3h(d\d|m\d|m30)_street[0-9.]+_stream_/,'').replace('.json','');
  rows.push({v,f,speed:r.speed,late:a.late.frames,ep:a.late.longestMs,pop:a.pop.maxPct,dtp99:a.dt.stream.p99,odt:a.dt.oracle.p99,dtmax:a.dt.stream.max,
    dt20:fr.filter(x=>x[2]>20).length,work99:a.work.stream.p99,workmax:a.work.stream.max,sw99:a.mainWork.p99,
    warmFrames:warm.length,warmMsMax:Math.max(0,...warm.map(x=>x[17])),warmMsP99:F.pct(warm.map(x=>x[17]),0.99),wMeshMax:Math.max(0,...fr.map(x=>x[14])),wLeftMax:Math.max(0,...fr.map(x=>x[8])),
    fallbacks:r.core?r.core.fallbacks.length:null,programs:r.programs});}
for(const x of rows)console.log(`${x.f.padEnd(42)} late ${String(x.late).padStart(3)} longest ${String(x.ep).padStart(6)} pop ${x.pop} | dt p99 ${x.dtp99} (oracle ${x.odt}) max ${x.dtmax} dt>20 ${x.dt20} | work p99/max ${x.work99}/${x.workmax} streamWork p99 ${x.sw99} | warm frames ${x.warmFrames} warm ms p99/max ${x.warmMsP99}/${Math.round(x.warmMsMax*100)/100} meshes/frame max ${x.wMeshMax} queue meshes max ${x.wLeftMax}`);
const g={};for(const x of rows){const k=x.speed+' '+x.v;(g[k]=g[k]||[]).push(x);}
console.log('\nper variant (reps): late frames | longest ms | pop | dt>20 | work p99 | streamWork p99 | warm ms max');
for(const [k,xs] of Object.entries(g))console.log(`${k.padEnd(18)} n ${xs.length}: late ${xs.map(x=>x.late).join('|')} | longest ${xs.map(x=>x.ep).join('|')} | pop ${xs.map(x=>x.pop).join('|')} | dt>20 ${xs.map(x=>x.dt20).join('|')} | work p99 ${xs.map(x=>x.work99).join('|')} | sw p99 ${xs.map(x=>x.sw99).join('|')} | warm max ${xs.map(x=>Math.round(x.warmMsMax*10)/10).join('|')}`);
