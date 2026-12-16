// R2-3i scratch copy (output results_r23i) of the R2-3h scratch copy (site dir as 2nd arg) of results_r2_3_win/tools/win_drive.mjs, itself a Scratch Windows port of research/places/r0/tools/r0_suite_drive.mjs (R2-3-win-gpu, not a repo file). Same CDP protocol
// and Chromium flags; differences: chrome.exe from the project folder, BelowNormal priority class (inherited by children)
// instead of nice 19, the r0_serve.py server is started and stopped here, busy check = BeamNG process via tasklist or a
// STOP file in the project folder, renderer string printed and SwiftShader/software rejected before any plan.
// usage: node r23i_drive.mjs <port> <site dir name> <plan> [plan ...]   (run from the project folder)
import {spawn,spawnSync} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const ROOT=path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1'));
const [portS,siteS,...plans]=process.argv.slice(2);if(!/^[A-Za-z0-9_]+$/.test(siteS||''))throw new Error('site');
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL);
const say=s=>console.log(new Date().toTimeString().slice(0,8)+' '+s);const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const PY='C:\\Users\\'+os.userInfo().username+'\\AppData\\Local\\Programs\\Python\\Python312\\python.exe';
const srv=spawn(PY,['-I','-B',path.join(ROOT,'repo','research','places','r0','tools','r0_serve.py'),'--dir',path.join(ROOT,siteS),
  '--out',path.join(ROOT,'results_r23i'),'--port',portS],{stdio:['ignore','ignore',fs.openSync(path.join(ROOT,'serve.log'),'a')]});
const prof=fs.mkdtempSync(path.join(ROOT,'prof-'));
const ch=spawn(path.join(ROOT,'app','chrome-win64','chrome.exe'),['--headless=new','--no-sandbox','--enable-gpu','--window-size=2226,1125',
  '--force-device-scale-factor=1.15','--disable-background-timer-throttling','--disable-renderer-backgrounding',
  '--disable-backgrounding-occluded-windows','--no-first-run','--no-default-browser-check',
  '--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
fs.writeFileSync(path.join(ROOT,'pids.txt'),`server ${srv.pid}\nchrome ${ch.pid}\nnode ${process.pid}\n`);
say(`pids server ${srv.pid} chrome ${ch.pid} node ${process.pid}`);
let stop=false;
function cleanup(){for(const p of [ch.pid,srv.pid])spawnSync('taskkill',['/PID',String(p),'/T','/F'],{stdio:'ignore'});}
process.on('SIGINT',()=>{cleanup();process.exit(2);});process.on('SIGTERM',()=>{cleanup();process.exit(2);});
function busyNow(){if(fs.existsSync(path.join(ROOT,'STOP')))return 'STOP file';
  const r=spawnSync('tasklist',['/FI','IMAGENAME eq BeamNG*','/NH'],{encoding:'utf8'});return /beamng/i.test(r.stdout||'')?'BeamNG process':null;}
let ok=false;
try{
  let port=null;for(let i=0;i<300&&!port;i++){try{port=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
  let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
  const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
  let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}
    if(d.method==='Runtime.exceptionThrown')say('EXCEPTION '+JSON.stringify(d.params.exceptionDetails).slice(0,200));};
  const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
  const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,returnByValue:true});return r.result&&r.result.result?r.result.result.value:undefined;};
  await send('Runtime.enable');
  await send('Page.navigate',{url:`http://127.0.0.1:${portS}/suite.html?plan=__none`});await sleep(1500);
  const rend=await ev(`(()=>{const g=document.createElement('canvas').getContext('webgl2');if(!g)return 'NO WEBGL2';const x=g.getExtension('WEBGL_debug_renderer_info');
    return [g.getParameter(x?x.UNMASKED_VENDOR_WEBGL:g.VENDOR),g.getParameter(x?x.UNMASKED_RENDERER_WEBGL:g.RENDERER),navigator.userAgent,devicePixelRatio,innerWidth+'x'+innerHeight].join(' | ');})()`);
  say('RENDERER '+rend);
  if(!rend||/swiftshader|basic render|llvmpipe|software|NO WEBGL2/i.test(rend)){say('STOP software renderer');stop=true;}
  let lastBusy=0;
  for(const p of stop?[]:plans){await send('Page.navigate',{url:`http://127.0.0.1:${portS}/suite.html?plan=${p}`});say('plan '+p+' started');let last='';
    for(;;){await sleep(2000);
      if(Date.now()-lastBusy>20000){lastBusy=Date.now();const b=busyNow();if(b){say('STOP '+b);stop=true;break;}}
      const s=await ev('window.__suite?JSON.stringify(window.__suite):null');if(!s)continue;const st=JSON.parse(s);
      const line=`${p} ${st.done}/${st.total} ${st.current||''} try${st.attempt||1} retries ${st.retries||0} errors ${st.errors.length}`;
      if(line!==last){say(line);last=line;}
      if(st.finished)break;}
    if(stop)break;say('plan '+p+' finished');}
  ok=!stop;
}finally{cleanup();await sleep(1500);try{fs.rmSync(prof,{recursive:true,force:true});}catch(e){say('profile cleanup '+e.message);}
  say(stop?'stopped':'all done');process.exit(ok?0:3);}
