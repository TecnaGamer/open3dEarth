// R0-hitch: pair every streaming result with its oracle (same plan tag, path and speed; same fixes when that oracle exists,
// else the plan's no-fix oracle) and apply fly.js analyse() (REVIEW 8.4). usage: node analyse.mjs <results dir> [tag]
// Prints one JSON line per pair and writes <results dir>/analysis_<tag|all>.json.
import fs from 'node:fs';import path from 'node:path';import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const F=require(path.resolve(path.dirname(new URL(import.meta.url).pathname),'../../../../compiler/web/static/fly.js'));
const dir=process.argv[2],only=process.argv[3]||null,runs={};
for(const f of fs.readdirSync(dir)){if(!f.endsWith('.json')||f.includes('__')||f.startsWith('analysis')||f.startsWith('shot_'))continue;
  const r=JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'));if(!r.id||r.error)continue;
  const m=/^([a-z]+)_([a-z]+)([0-9.]+)_(oracle|stream)_(.+)$/.exec(r.id);if(!m)continue;if(only&&m[1]!==only)continue;runs[r.id]={r,tag:m[1],path:m[2],speed:m[3],mode:m[4],fix:m[5]};}
const out=[];
for(const k of Object.keys(runs).sort()){const s=runs[k];if(s.mode!=='stream')continue;
  const o=runs[`${s.tag}_${s.path}${s.speed}_oracle_${s.fix}`]||runs[`${s.tag}_${s.path}${s.speed}_oracle_base`];if(!o)continue;
  const a=F.analyse(o.r,s.r);
  const row={id:k,oracle:o.r.id,path:s.path+s.speed,fix:s.fix,frames:a.frames,
    o:[a.dt.oracle.p50,a.dt.oracle.p99,a.dt.oracle.max],s:[a.dt.stream.p50,a.dt.stream.p99,a.dt.stream.max],
    work_o:[a.work.oracle.p50,a.work.oracle.p99,a.work.oracle.max],work_s:[a.work.stream.p50,a.work.stream.p99,a.work.stream.max],
    streamWork_p99:a.streamWork.p99,late:a.late.frames,lateFrac:a.late.frac,oracleLate:a.late.oracleFrames,framesOver:a.worst.framesOver,
    p99pass:a.p99.pass,worstPass:a.worst.pass,workPass:a.mainWork.pass,latePass:a.late.pass,pass:a.pass,
    pop:a.pop,calls:[s.r.stats.calls.p50,s.r.stats.calls.max],r0:s.r.r0,progs:[s.r.r0.programsAfterWarm,s.r.programs],
    loads:s.r.load,hz:s.r.env.hz,size:[s.r.env.w,s.r.env.h],preload:o.r.preload};
  out.push(row);console.log(JSON.stringify({id:row.id,o:row.o,s:row.s,work_s:row.work_s,sw99:row.streamWork_p99,late:row.late,over:row.framesOver,pass:row.pass,pop:a.pop.maxPct,opop:a.pop.oracleMaxPct}));}
fs.writeFileSync(path.join(dir,`analysis_${only||'all'}.json`),JSON.stringify(out,null,1));
