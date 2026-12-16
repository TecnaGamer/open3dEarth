// R0-hitch: run suite plans in ONE headless Chromium on the real GPU (--enable-gpu; Wayland desktop windows are throttled
// when covered, headless is not). Window 2226 x 1125 CSS px at device scale 1.15 = the INSTR-5b canvas (2559 x 1293).
// Every 20 s <busy script> is run; exit 0 (busy) kills Chromium and stops (GPU sharing rule). Prints one line per event.
// usage: node r0_suite_drive.mjs <suite base url> <busy script> <pidfile> <plan> [plan ...]
import {spawn,spawnSync} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const [base,busy,pidfile,...plans]=process.argv.slice(2);
const prof=fs.mkdtempSync(path.join(os.tmpdir(),'o3e-r0s-'));
const ch=spawn('nice',['-n','19','chromium','--headless=new','--no-sandbox','--enable-gpu','--window-size=2226,1125','--force-device-scale-factor=1.15',
  '--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows',
  '--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
fs.writeFileSync(pidfile,String(ch.pid));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const say=s=>console.log(new Date().toTimeString().slice(0,8)+' '+s);
let stop=false;
function cleanup(){try{ch.kill('SIGTERM');}catch(e){}spawnSync('pkill',['-TERM','-f','user-data-dir='+prof]);}
process.on('SIGTERM',()=>{cleanup();process.exit(2);});
let port=null;for(let i=0;i<150&&!port;i++){try{port=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}
  if(d.method==='Runtime.exceptionThrown')say('EXCEPTION '+JSON.stringify(d.params.exceptionDetails).slice(0,200));};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,returnByValue:true});return r.result&&r.result.result?r.result.result.value:undefined;};
await send('Runtime.enable');
let lastBusy=0;
function busyNow(){const r=spawnSync('sh',[busy],{encoding:'utf8'});return r.status===0?(r.stdout||'busy').trim():null;}
try{
  for(const p of plans){await send('Page.navigate',{url:`${base}/suite.html?plan=${p}`});say('plan '+p+' started');let last='';
    for(;;){await sleep(2000);
      if(Date.now()-lastBusy>20000){lastBusy=Date.now();const b=busyNow();if(b){say('STOP '+b);stop=true;break;}}
      const s=await ev('window.__suite?JSON.stringify(window.__suite):null');if(!s)continue;const st=JSON.parse(s);
      const line=`${p} ${st.done}/${st.total} ${st.current||''} try${st.attempt||1} retries ${st.retries||0} errors ${st.errors.length}`;
      if(line!==last){say(line);last=line;}
      if(st.finished)break;}
    if(stop)break;say('plan '+p+' finished');}
}finally{cleanup();await sleep(500);fs.rmSync(prof,{recursive:true,force:true});say(stop?'stopped (busy)':'all done');}
