// Scratch (R2-3h-diagnose, not reviewed): analysis of runs from the instrumented site (r.diag, see make_diag_reader.py).
// usage: node analyse_r23h.mjs <results dir> <run id> [<run id> ...]      (oracle of the same rep/core is found by name)
// Prints per run: summary (dt/work/late), late episodes with the frame timeline around each (30 frames before to 5 after),
// the late tiles' lifecycle (frames from load issue to fetch, worker, build, warm start, ready, shown), and the per-tile
// stage latency distribution over the whole run.
import fs from 'node:fs';import path from 'node:path';
import F from '/home/tecnagamer/Documents/open3dearth/compiler/web/static/fly.js';
const [dir,...ids]=process.argv.slice(2);
const read=id=>JSON.parse(fs.readFileSync(path.join(dir,id+'.json'),'utf8'));
const C=['i','fno','dt','work','sin','sw','late','wQ','wLeft','bQ','tQ','waitT','infl','busy','wMesh','wBytes','big','wMs','tMs','loaded','ring','want','canc','evict','tex','prog','lateL'];
const ix=Object.fromEntries(C.map((c,i)=>[c,i]));
const r1=x=>Math.round(x*10)/10;
function pct(a,p){return a.length?F.pct(a,p):null;}
function dist(a){return a.length?`n ${a.length} p50 ${r1(pct(a,0.5))} p90 ${r1(pct(a,0.9))} max ${r1(Math.max(...a))}`:'n 0';}
function lifecycle(t){ // last load cycle that has an L; returns frames/ms of each stage
  const ev=t.ev;let k=-1;for(let i=0;i<ev.length;i++)if(ev[i][0][0]==='L')k=i;
  const cycles=[];for(let i=0;i<ev.length;i++)if(ev[i][0][0]==='L'){const c={L:ev[i]};for(let j=i+1;j<ev.length&&ev[j][0][0]!=='L';j++){const e=ev[j],key=e[0][0]==='P'?'P':e[0];if(!c[key])c[key]=e;if(e[0][0]==='P')c.busy=+e[0].slice(1);}cycles.push(c);}
  return cycles;}
const STG=[['L','F','fetch'],['F','W','worker(+queue)'],['W','B','build'],['B','w0','warmWait'],['w0','R','warm'],['R','S','readyToShown'],['L','S','issueToShown']];
for(const id of ids){
  const r=read(id),d=r.diag;if(!d){console.log(id,'no diag');continue;}
  const fl=F.flags(r),ep=F.lateEpisodes(r);
  const oid=id.replace(/_stream_v\d+.*$/,'_oracle_core'+(r.core&&r.core.on?1:0));let o=null;try{o=read(oid);}catch(e){}
  const a=o?F.analyse(o,r):null;
  console.log(`\n=== ${id} core ${r.core?r.core.on:'-'} fixes ${JSON.stringify(r.fixes)} frames ${r.t.dt.length} dt ${JSON.stringify(r.stats.dt)} work ${JSON.stringify(r.stats.work)} late ${fl.lateFrames} episodes ${ep.episodes} longest ${ep.longestMs} pop ${r.pop?.maxPct}`+
    (a?` | vs ${oid}: dt p99 ${a.dt.stream.p99} vs ${a.dt.oracle.p99}, streamWork p99 ${a.mainWork.p99}`:''));
  const fr=d.frames;
  // dt > 20 frames: what was in them
  const slow=fr.filter(x=>x[ix.dt]>20);
  console.log(`  frames dt>20: ${slow.length}; of them work>8: ${slow.filter(x=>x[ix.work]>8).length}, wMs>2: ${slow.filter(x=>x[ix.wMs]>2).length}, big: ${slow.filter(x=>x[ix.big]).length}, newProg: ${slow.filter(x=>x[ix.prog]>0).length}; prev-frame work>8: ${slow.filter(x=>x[ix.i]>0&&fr[x[ix.i]-1]&&fr[x[ix.i]-1][ix.work]>8).length}`);
  console.log(`  work dist all ${dist(fr.map(x=>x[ix.work]))}; warm ms dist (frames that warmed) ${dist(fr.filter(x=>x[ix.wMesh]>0).map(x=>x[ix.wMs]))}; warm frames ${fr.filter(x=>x[ix.wMesh]>0).length}, big frames ${fr.filter(x=>x[ix.big]).length}, new programs ${fr.reduce((s,x)=>s+x[ix.prog],0)}`);
  console.log(`  max warm queue: tiles ${Math.max(...fr.map(x=>x[ix.wQ]))} meshes ${Math.max(...fr.map(x=>x[ix.wLeft]))}; max inflight ${Math.max(...fr.map(x=>x[ix.infl]))}; max busy workers ${Math.max(...fr.map(x=>x[ix.busy]))}; texQ max ${Math.max(...fr.map(x=>x[ix.tQ]))}`);
  // episodes
  const eps=[];let s=-1;for(let i=0;i<=fr.length;i++){const L=i<fr.length&&fr[i][ix.late]>0;if(L&&s<0)s=i;if(!L&&s>=0){eps.push([s,i-1]);s=-1;}}
  for(const [s0,e0] of eps){
    const ms=fr.slice(s0,e0+1).reduce((t,x)=>t+x[ix.dt],0);
    const lateIds=new Set();fr.slice(s0,e0+1).forEach(x=>x[ix.lateL].forEach(l=>lateIds.add(l.split(':')[0])));
    console.log(`  EPISODE frames ${s0}-${e0} (${e0-s0+1} frames, ${r1(ms)} ms) at s=${r.t.s[s0]} m; late tiles ${[...lateIds].join(' ')}`);
    console.log('   '+['i','dt','work','sin','sw','late','wQ','wLeft','bQ','tQ','infl','busy','wMesh','wKB','big','wMs','tMs','load','ring','want','canc','evic','tex','prog','lateL'].join('\t'));
    for(let i=Math.max(0,s0-30);i<=Math.min(fr.length-1,e0+5);i++){const x=fr[i];
      console.log('   '+[x[ix.i],x[ix.dt],x[ix.work],x[ix.sin],x[ix.sw],x[ix.late],x[ix.wQ],x[ix.wLeft],x[ix.bQ],x[ix.tQ],x[ix.infl],x[ix.busy],x[ix.wMesh],Math.round(x[ix.wBytes]/1024),x[ix.big],x[ix.wMs],x[ix.tMs],x[ix.loaded],x[ix.ring],x[ix.want],x[ix.canc],x[ix.evict],x[ix.tex],x[ix.prog],x[ix.lateL].join(' ')].join('\t'));}
    const f0=fr[s0][ix.fno];
    for(const tid of lateIds){const t=d.tiles[tid];if(!t){console.log(`   tile ${tid}: no events (never issued)`);continue;}
      console.log(`   tile ${tid} lvl ${t.lvl} events (frame rel. to episode start, ms rel.): `+t.ev.map(e=>`${e[0]}@${e[1]-f0}`).join(' '));}
  }
  // stage latencies over all tiles (frames and ms), cycles that reached S
  const st={};for(const [a,b,n] of STG)st[n]={f:[],ms:[]};
  const runF0=fr[0][ix.fno];
  for(const [tid,t] of Object.entries(d.tiles))for(const c of lifecycle(t)){if(c.L[1]<runF0)continue;for(const [a,b,n] of STG)if(c[a]&&c[b]){st[n].f.push(c[b][1]-c[a][1]);st[n].ms.push(c[b][2]-c[a][2]);}}
  console.log('  stage latencies, load cycles issued during the run:');
  for(const [a,b,n] of STG)console.log(`  stage ${n.padEnd(16)} frames ${dist(st[n].f)} | ms ${dist(st[n].ms)}`);
}
