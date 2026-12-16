// R2-3e scratch: self time by event name on the page's renderer main thread (CrRendererMain) of a Chrome trace written by
// cpuprof_drive.mjs (mode trace). Complete ('X') and begin/end ('B'/'E') slices; self = duration minus child slices.
// Window: the last <sec> seconds before the last FunctionCall on that thread (the run phase, dur=10 runs).
// usage: node trace_main.mjs <trace.json> [sec=10]
import fs from 'node:fs';
const [f,secS]=process.argv.slice(2);const SEC=+(secS||10);
const raw=JSON.parse(fs.readFileSync(f,'utf8'));const ev=Array.isArray(raw)?raw:raw.traceEvents;
const names=new Map();for(const e of ev)if(e.ph==='M'&&e.name==='thread_name')names.set(e.pid+':'+e.tid,e.args.name);
// the renderer main thread with the most FunctionCall time is the page's
const fc=new Map();for(const e of ev)if(e.ph==='X'&&e.name==='FunctionCall')fc.set(e.pid+':'+e.tid,(fc.get(e.pid+':'+e.tid)||0)+(e.dur||0));
const main=[...fc].filter(([k])=>names.get(k)==='CrRendererMain').sort((a,b)=>b[1]-a[1])[0][0];
const T=ev.filter(e=>e.pid+':'+e.tid===main&&(e.ph==='X'||e.ph==='B'||e.ph==='E')&&e.ts);
T.sort((a,b)=>a.ts-b.ts||(a.ph==='E'?-1:1));
// window end: the last rAF callback that rendered (> 1 ms; after the run the reader's frame returns at once)
let lastFC=0;for(const e of T)if(e.name==='FireAnimationFrame'&&e.ph==='X'&&(e.dur||0)>1000)lastFC=Math.max(lastFC,e.ts+e.dur);
const A=lastFC-SEC*1e6,B=lastFC;
// build slices
const sl=[];const open=[];
for(const e of T){if(e.ph==='X')sl.push({n:e.name,c:e.cat,a:e.ts,b:e.ts+(e.dur||0)});else if(e.ph==='B')open.push({n:e.name,c:e.cat,a:e.ts});
  else{for(let i=open.length-1;i>=0;i--)if(open[i].n===e.name||!e.name){const o=open.splice(i,1)[0];o.b=e.ts;sl.push(o);break;}}}
sl.sort((x,y)=>x.a-y.a||y.b-x.b);
const self=new Map(),top=new Map(),chain=new Map();let topSum=0;const st=[];
function clip(a,b){return Math.max(0,Math.min(b,B)-Math.max(a,A));}
for(const s of sl){while(st.length&&st[st.length-1].b<=s.a)st.pop();
  const p=st[st.length-1];const d=clip(s.a,s.b);
  if(p&&s.b<=p.b){const k=p.n;self.set(k,(self.get(k)||0)-d);}else{topSum+=d;top.set(s.n,(top.get(s.n)||0)+d);}
  self.set(s.n,(self.get(s.n)||0)+d);if(p&&/WaitForGetOffset|ReadPixels|DoUpdateLayers|FunctionCall/.test(s.n)){const k=st.slice(-4).map(x=>x.n).join(' > ')+' > '+s.n;chain.set(k,(chain.get(k)||0)+d);}st.push(s);}
const ms=x=>(x/1000).toFixed(1);
console.log(`main thread ${main} (${names.get(main)}), window ${SEC} s before the end of the last rendering rAF callback; top-level slices cover ${ms(topSum)} ms (${(100*topSum/(B-A)).toFixed(1)} % of wall)`);
console.log('top-level slices by name (ms):');[...top].sort((a,b)=>b[1]-a[1]).slice(0,12).forEach(([k,v])=>console.log(`  ${ms(v).padStart(8)}  ${k}`));
console.log('self time by name (ms), top 40:');[...self].sort((a,b)=>b[1]-a[1]).slice(0,40).forEach(([k,v])=>console.log(`  ${ms(v).padStart(8)}  ${k}`));
console.log('ancestry of the big ones (ms):');[...chain].sort((a,b)=>b[1]-a[1]).slice(0,10).forEach(([k,v])=>console.log(`  ${ms(v).padStart(8)}  ${k}`));
// frames: rAF callbacks in the window
let n=0;for(const s of sl)if(s.n==='FireAnimationFrame'&&s.a>=A&&s.a<B)n++;console.log(`FireAnimationFrame slices in window: ${n}`);
