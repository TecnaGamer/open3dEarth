// R2-3e scratch driver (not a repo tool; derived from results_r2_3_win/tools/win_drive.mjs): ONE fly run of the reader
// page (top-level, no suite iframe) with the V8 CPU profiler (CDP Profiler, sampling interval 100 us) on for the whole
// boot + settle + run. Fresh Chrome and user-data-dir per invocation (cold GPU program cache every run).
// Writes <tag>.cpuprofile and <tag>.meta.json (fly result, tile states, profile/page clock mapping) to <ROOT>/results.
// usage (from the project folder on the Windows PC): node cpuprof_drive.mjs <port> <tag> <query>
import {spawn,spawnSync} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const ROOT=path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1'));
const [portS,tag,query,MODE='profile']=process.argv.slice(2);   // MODE: profile | repeat (cold run unprofiled, then the profiled run in the same browser) | trace (Chrome trace, no profiler)
if(!/^[A-Za-z0-9_.-]+$/.test(tag||'')||!query){console.log('usage: node cpuprof_drive.mjs <port> <tag> <query>');process.exit(2);}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL);
const say=s=>console.log(new Date().toTimeString().slice(0,8)+' '+s);const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const PY='C:\\Users\\'+os.userInfo().username+'\\AppData\\Local\\Programs\\Python\\Python312\\python.exe';
const OUT=path.join(ROOT,'results');
const srv=spawn(PY,['-I','-B',path.join(ROOT,'repo','research','places','r0','tools','r0_serve.py'),'--dir',path.join(ROOT,'site'),
  '--out',OUT,'--port',portS],{stdio:['ignore','ignore',fs.openSync(path.join(ROOT,'serve.log'),'a')]});
const prof=fs.mkdtempSync(path.join(ROOT,'prof-'));
const ch=spawn(path.join(ROOT,'app','chrome-win64','chrome.exe'),['--headless=new','--no-sandbox','--enable-gpu','--window-size=2226,1125',
  '--force-device-scale-factor=1.15','--disable-background-timer-throttling','--disable-renderer-backgrounding',
  '--disable-backgrounding-occluded-windows','--no-first-run','--no-default-browser-check',
  '--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
fs.writeFileSync(path.join(ROOT,'pids.txt'),`server ${srv.pid}\nchrome ${ch.pid}\nnode ${process.pid}\n`);
say(`pids server ${srv.pid} chrome ${ch.pid} node ${process.pid}`);
function cleanup(){for(const p of [ch.pid,srv.pid])spawnSync('taskkill',['/PID',String(p),'/T','/F'],{stdio:'ignore'});}
process.on('SIGINT',()=>{cleanup();process.exit(2);});process.on('SIGTERM',()=>{cleanup();process.exit(2);});
function busyNow(){if(fs.existsSync(path.join(ROOT,'STOP')))return 'STOP file';
  const r=spawnSync('tasklist',['/FI','IMAGENAME eq BeamNG*','/NH'],{encoding:'utf8'});return /beamng/i.test(r.stdout||'')?'BeamNG process':null;}
let ok=false,traceDone=()=>{};
try{
  let port=null;for(let i=0;i<300&&!port;i++){try{port=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
  let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
  const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);ws.binaryType='arraybuffer';await new Promise(r=>ws.onopen=r);
  let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(typeof m.data==='string'?m.data:Buffer.from(m.data).toString('utf8'));if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}
    if(d.method==='Tracing.tracingComplete')traceDone(d.params);
    if(d.method==='Runtime.exceptionThrown')say('EXCEPTION '+JSON.stringify(d.params.exceptionDetails).slice(0,200));};
  const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
  const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,returnByValue:true});return r.result&&r.result.result?r.result.result.value:undefined;};
  await send('Runtime.enable');
  // throwaway page + WebGL context first (a fresh headless Chrome once lost its first context, R2-3d); renderer check
  await send('Page.navigate',{url:`http://127.0.0.1:${portS}/suite.html?plan=__none`});await sleep(1500);
  const rend=await ev(`(()=>{const g=document.createElement('canvas').getContext('webgl2');if(!g)return 'NO WEBGL2';const x=g.getExtension('WEBGL_debug_renderer_info');
    return [g.getParameter(x?x.UNMASKED_VENDOR_WEBGL:g.VENDOR),g.getParameter(x?x.UNMASKED_RENDERER_WEBGL:g.RENDERER),navigator.userAgent,devicePixelRatio,innerWidth+'x'+innerHeight].join(' | ');})()`);
  say('RENDERER '+rend);
  if(!rend||/swiftshader|basic render|llvmpipe|software|NO WEBGL2/i.test(rend))throw new Error('STOP software renderer');
  const b0=busyNow();if(b0)throw new Error('STOP '+b0);
  let lastBusy=Date.now();
  async function waitDone(){let t0=Date.now(),phase='';
    for(;;){await sleep(1000);
      if(Date.now()-lastBusy>20000){lastBusy=Date.now();const b=busyNow();if(b)throw new Error('STOP '+b);}
      const ph=await ev('window.O3E_STATS&&O3E_STATS.fly?O3E_STATS.fly.phase:null');if(ph!==phase){say('phase '+ph);phase=ph;}
      const e=await ev('window.O3E_STATS&&O3E_STATS.errors.length?O3E_STATS.errors.slice(0,3):null');if(e){say('ERRORS '+JSON.stringify(e));}
      if(ph==='done')break;if(Date.now()-t0>300000)throw new Error('timeout');}}
  if(MODE==='repeat'){await send('Page.navigate',{url:`http://127.0.0.1:${portS}/index.html?${query}`});say('cold run (not profiled)');await waitDone();
    await send('Page.navigate',{url:'about:blank'});await sleep(1500);}
  if(MODE==='trace'){
    const cats=['toplevel','blink','cc','gpu','viz','v8.execute','renderer.scheduler','devtools.timeline','disabled-by-default-devtools.timeline','blink.user_timing'];
    const tr=await send('Tracing.start',{traceConfig:{includedCategories:cats,recordMode:'recordAsMuchAsPossible'},transferMode:'ReturnAsStream'});
    if(tr.error)throw new Error('Tracing.start '+JSON.stringify(tr.error));
    await send('Page.navigate',{url:`http://127.0.0.1:${portS}/index.html?${query}`});say(`trace ${tag} started (${query})`);await waitDone();
    const done=new Promise(r=>{traceDone=r;});await send('Tracing.end');const tc=await done;
    const fd=fs.openSync(path.join(OUT,tag+'.trace.json'),'w');let n=0;
    for(;;){const r=await send('IO.read',{handle:tc.stream,size:1<<20});const x=r.result;fs.writeSync(fd,x.base64Encoded?Buffer.from(x.data,'base64'):x.data);n+=x.data.length;if(x.eof)break;}
    fs.closeSync(fd);await send('IO.close',{handle:tc.stream});
    const extra=await ev(`(()=>{const f=O3E_STATS.fly;return {flyT0:f.t0,frames:f.t.dt.length,r0:O3E_STATS.r0};})()`);const result=await ev('JSON.stringify(window.__flyResult)');
    fs.writeFileSync(path.join(OUT,tag+'.meta.json'),JSON.stringify({tag,query,mode:MODE,renderer:rend,extra,fly:JSON.parse(result)}));
    say(`saved trace ${tag}: ${(n/1048576).toFixed(1)} MB`);ok=true;throw 'ok';}
  await send('Profiler.enable');
  const si=await send('Profiler.setSamplingInterval',{interval:100});if(si.error)say('setSamplingInterval '+JSON.stringify(si.error));
  const nav=await send('Page.navigate',{url:`http://127.0.0.1:${portS}/index.html?${query}`});
  const st=await send('Profiler.start');if(st.error)throw new Error('Profiler.start '+JSON.stringify(st.error));
  const pnow0=await ev('performance.now()');say(`plan ${tag} started (${query}) mode ${MODE} loader ${nav.result&&nav.result.loaderId} pnow0 ${pnow0}`);
  await waitDone();
  const stop=await send('Profiler.stop');const pnow1=await ev('performance.now()');
  const extra=await ev(`(()=>{const S=O3E_STATS,f=S.fly;const lv={};for(const r of S.debugNodes()){if(!r[1])continue;const l=r[0].split('_')[0];lv[l]=lv[l]||{};lv[l][r[1]]=(lv[l][r[1]]||0)+1;}
    return {flyT0:f.t0,bootT:f.bootT,frames:f.t.dt.length,levels:lv,tilesLoaded:S.tilesLoaded,r0:S.r0,r1units:S.r1.units,core:S.core,gpu:S.gpu()};})()`);
  const result=await ev('JSON.stringify(window.__flyResult)');
  const p=stop.result.profile;
  fs.writeFileSync(path.join(OUT,tag+'.cpuprofile'),JSON.stringify(p));
  fs.writeFileSync(path.join(OUT,tag+'.meta.json'),JSON.stringify({tag,query,mode:MODE,renderer:rend,pnow0,pnow1,profStart:p.startTime,profEnd:p.endTime,
    nodes:p.nodes.length,samples:p.samples.length,extra,fly:JSON.parse(result)}));
  say(`saved ${tag}: ${p.nodes.length} nodes ${p.samples.length} samples, ${(p.endTime-p.startTime)/1e6} s`);
  ok=true;
}catch(e){if(e!=='ok')say('FAILED '+(e&&e.message||e));}
finally{cleanup();await sleep(1500);try{fs.rmSync(prof,{recursive:true,force:true});}catch(e){say('profile cleanup '+e.message);}
  say(ok?'done':'stopped');process.exit(ok?0:3);}
