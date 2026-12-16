// R1-stream: pair every streaming result with its oracle (same tag, path, speed and variant, else that tag's "base"
// oracle) and apply fly.js analyse() (REVIEW 8.4 + R1 additions). usage: node analyse_r1.mjs <results dir> [tag]
// Prints one line per pair and writes <results dir>/analysis_r1_<tag|all>.json.
import fs from 'node:fs';import path from 'node:path';import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const F=require(path.resolve(path.dirname(new URL(import.meta.url).pathname),'../../../../compiler/web/static/fly.js'));
const dir=process.argv[2],only=process.argv[3]||null,runs={};
for(const f of fs.readdirSync(dir)){if(!f.endsWith('.json')||f.includes('__')||f.startsWith('analysis')||f.startsWith('shot'))continue;
  const r=JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'));if(!r.id||r.error||!r.t)continue;
  const m=/^([a-z0-9]+)_([a-z]+)([0-9.]+)_(oracle|stream)_(.+)$/.exec(r.id);if(!m)continue;if(only&&m[1]!==only)continue;
  runs[r.id]={r,tag:m[1],path:m[2],speed:m[3],mode:m[4],v:m[5]};}
const out=[],b=x=>x===true?'ok':x===false?'FAIL':'-';
for(const k of Object.keys(runs).sort()){const s=runs[k];if(s.mode!=='stream')continue;
  const o=runs[`${s.tag}_${s.path}${s.speed}_oracle_${s.v}`]||runs[`${s.tag}_${s.path}${s.speed}_oracle_base`];
  if(!o){console.log(k+': no oracle');continue;}
  const a=F.analyse(o.r,s.r);a.id=k;a.oracle=o.r.id;a.errors=s.r.load.errors;a.r0=s.r.r0;a.hz=s.r.env&&s.r.env.hz;a.calls=s.r.stats.calls;out.push(a);
  const u=a.r1?a.r1.units:{};
  console.log(`${k} | dt p99/max ${a.dt.stream.p99}/${a.dt.stream.max} (oracle ${a.dt.oracle.p99}/${a.dt.oracle.max}) p99 ${b(a.p99.pass)} worst ${b(a.worst.pass)}`+
    ` | work p99 ${a.mainWork.p99} max ${a.mainWork.max} ${b(a.mainWork.pass)} | late ${a.late.frames} (${(a.late.frac*100).toFixed(2)} %, ${a.late.episodes} ep, longest ${a.late.longestMs} ms) ${b(a.late.pass)}`+
    ` | pop ${a.pop.maxPct}${a.pop.perFrame?' per frame':''} hard ${a.pop.hardMaxPct} fade ${a.pop.fadeMs} ${b(a.pop.pass)} | 8.4 ${b(a.pass84)}${a.gated?' GATED':''}`+
    (a.r1?` | ring ${a.r1.ringIssued} req ${(a.r1.ringBytes/1048576).toFixed(2)} MB, want ${a.r1.wantIssued} req, cancels ${a.r1.ringCancels}, boost ${a.r1.boostFrames} f, snaps ${a.r1.fadeSnaps}, shader miss ${a.r1.fadeShaderMiss}`+
      ` | units over budget tex ${u.tex.over}/${u.tex.n} (max ${u.tex.max}) build ${u.build.over}/${u.build.n} warm ${u.warm.over}/${u.warm.n} (max ${u.warm.max})`:'')+
    (a.errors.length?' | ERRORS '+JSON.stringify(a.errors):''));}
fs.writeFileSync(path.join(dir,`analysis_r1_${only||'all'}.json`),JSON.stringify(out,null,1));
