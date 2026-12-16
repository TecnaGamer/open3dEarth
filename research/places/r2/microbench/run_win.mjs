// R2-3d microbenchmark driver for the Windows PC (portable Node 22 + Chrome for Testing, no installs, no puppeteer).
// Serves this folder on 127.0.0.1 with COOP/COEP (crossOriginIsolated -> fine performance.now), starts ONE headless Chrome
// at BelowNormal priority (inherited by children), drives it over CDP, receives the result JSON by POST /result, kills only
// its own pids (taskkill /T on the pid it spawned) and removes its temporary profile.
// Stops early on a BeamNG process (tasklist, checked every 20 s) or a STOP file next to this script.
// Rejects software WebGL (SwiftShader / Basic Render / llvmpipe) before measuring.
// usage: node run_win.mjs --chrome <chrome.exe> --out <dir> [--port 8791] [--rounds 40] [--warm 3] [--seed 1] [--tag run1] [--only regex] [--headed]
import http from 'node:http';import fs from 'node:fs';import path from 'node:path';import os from 'node:os';
import {spawn,spawnSync} from 'node:child_process';
const HERE=path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1'));
const A={port:'8791',rounds:'40',warm:'3',seed:'1',tag:'run1',only:'',headed:false};
for(let i=2;i<process.argv.length;i++){const k=process.argv[i].replace(/^--/,'');if(k==='headed')A.headed=true;else A[k]=process.argv[++i];}
if(!A.chrome||!A.out){console.error('need --chrome and --out');process.exit(1);}
fs.mkdirSync(A.out,{recursive:true});
try{os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL);}catch(e){}
const say=s=>console.log(new Date().toTimeString().slice(0,8)+' '+s);const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const TYPES={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8'};
let resultFile=null;
const srv=http.createServer((q,s)=>{const u=new URL(q.url,'http://x');
  const H={'Cross-Origin-Opener-Policy':'same-origin','Cross-Origin-Embedder-Policy':'require-corp','Cross-Origin-Resource-Policy':'same-origin','Cache-Control':'no-store'};
  if(q.method==='POST'&&u.pathname==='/result'){const tag=(u.searchParams.get('tag')||'run').replace(/[^\w.-]/g,'_');const ch=[];
    q.on('data',d=>ch.push(d));q.on('end',()=>{resultFile=path.join(A.out,`mb_${tag}.json`);fs.writeFileSync(resultFile,Buffer.concat(ch));s.writeHead(200,H);s.end('ok');});return;}
  const f=path.join(HERE,path.basename(u.pathname==='/'?'index.html':u.pathname));
  if(!fs.existsSync(f)||!TYPES[path.extname(f)]){s.writeHead(404,H);s.end();return;}
  s.writeHead(200,{...H,'Content-Type':TYPES[path.extname(f)]});s.end(fs.readFileSync(f));});
await new Promise(r=>srv.listen(+A.port,'127.0.0.1',r));
const prof=fs.mkdtempSync(path.join(A.out,'prof-'));
const flags=[A.headed?null:'--headless=new','--no-sandbox','--enable-gpu','--window-size=1280,900','--force-device-scale-factor=1',
  '--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows',
  '--no-first-run','--no-default-browser-check','--disable-extensions','--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'].filter(Boolean);
const ch=spawn(A.chrome,flags,{stdio:'ignore'});
say(`pids chrome ${ch.pid} node ${process.pid}`);
function cleanup(){try{spawnSync('taskkill',['/PID',String(ch.pid),'/T','/F'],{stdio:'ignore'});}catch(e){}try{srv.close();}catch(e){}}
process.on('SIGINT',()=>{cleanup();process.exit(2);});process.on('SIGTERM',()=>{cleanup();process.exit(2);});
function busyNow(){if(fs.existsSync(path.join(HERE,'STOP')))return 'STOP file';
  const r=spawnSync('tasklist',['/FI','IMAGENAME eq BeamNG*','/NH'],{encoding:'utf8'});return /beamng/i.test(r.stdout||'')?'BeamNG process':null;}
let code=3;
try{
  let b0=busyNow();if(b0)throw new Error('busy before start: '+b0);
  let port=null;for(let i=0;i<300&&!port;i++){try{port=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
  let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
  const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
  let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}
    if(d.method==='Log.entryAdded')say('LOG '+d.params.entry.level+' '+String(d.params.entry.text).slice(0,300));
    if(d.method==='Runtime.consoleAPICalled')say('CONSOLE '+d.params.type+' '+JSON.stringify(d.params.args.map(a=>a.value??a.description)).slice(0,300));
    if(d.method==='Runtime.exceptionThrown')say('EXCEPTION '+JSON.stringify(d.params.exceptionDetails).slice(0,300));};
  const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
  const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,returnByValue:true,awaitPromise:true});return r.result&&r.result.result?r.result.result.value:undefined;};
  await send('Runtime.enable');await send('Log.enable');
  // The first WebGL context of a fresh headless Chrome on this PC is lost about 0.4 s after creation (LOCAL-MEASURED probe,
  // later contexts are fine), so a throwaway context is made and dropped first.
  await send('Page.navigate',{url:`http://127.0.0.1:${A.port}/nonexistent-warmup`});await sleep(500);
  for(let i=0;i<3;i++){const w=await ev(`new Promise(r=>{const c=document.createElement('canvas');const g=c.getContext('webgl2');setTimeout(()=>r(g?String(g.isContextLost()):'null'),1500);})`.replace('new Promise','(async()=>await new Promise')+')()');
    say('warmup context '+i+' lost='+w);if(w==='false')break;}
  const qs=`rounds=${A.rounds}&warm=${A.warm}&seed=${A.seed}&tag=${encodeURIComponent(A.tag)}`+(A.only?`&only=${encodeURIComponent(A.only)}`:'');
  await send('Page.navigate',{url:`http://127.0.0.1:${A.port}/index.html?${qs}`});
  let meta=null;for(let i=0;i<120&&!meta;i++){await sleep(500);meta=await ev('window.__mb&&window.__mb.meta?JSON.stringify(window.__mb.meta):null');
    const er=await ev('window.__mb&&window.__mb.error');if(er)throw new Error('page error: '+er);}
  if(!meta)throw new Error('no meta from page');const M=JSON.parse(meta);
  say(`RENDERER ${M.vendor} | ${M.renderer} | coi=${M.crossOriginIsolated} nowRes=${M.nowResMs} s3tc=${M.s3tc}`);
  if(/swiftshader|basic render|llvmpipe|software/i.test(M.renderer+' '+M.vendor)){say('STOP software renderer');throw new Error('software renderer');}
  let last='',lastBusy=Date.now();const T0=Date.now();
  for(;;){await sleep(2000);
    if(Date.now()-lastBusy>20000){lastBusy=Date.now();const b=busyNow();if(b){say('STOP '+b);throw new Error('stopped: '+b);}}
    if(Date.now()-T0>40*60000)throw new Error('timeout');
    const s=JSON.parse(await ev('JSON.stringify({p:__mb.phase,r:__mb.round,n:__mb.ncells,c:__mb.cell,d:__mb.done,e:__mb.error,posted:__mb.posted})'));
    const line=`${s.p} round ${s.r}/${+A.rounds+ +A.warm} cells ${s.n}`;if(line!==last){say(line);last=line;}
    if(s.e)throw new Error('page error: '+s.e);
    if(s.d){if(!s.posted)throw new Error('result not posted');break;}}
  say('result '+resultFile);code=0;
}catch(e){say('FAIL '+e.message);}
finally{cleanup();await sleep(1500);try{fs.rmSync(prof,{recursive:true,force:true});}catch(e){say('profile cleanup '+e.message);}
  say(code?'stopped':'all done');process.exit(code);}
