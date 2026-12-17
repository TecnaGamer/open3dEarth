// R0-hitch headless check (compiler/tests/test_reader0_fly.py HeadlessFly): the REAL reader in headless Chromium (software
// GL, 480 x 270 window) on a temporary site = the INSTR-5 tiles + this checkout's reader files, served by r0_serve.py.
// Three short oracle runs on the street path: clean, an injected 40 ms stall, a forced late tile. Prints ONE JSON line
// {clean, stall, late: fly.js flags of each run, errors}. usage: node r0_fly_drive.mjs <instr5 site dir>
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import net from 'node:net';
const SRC=process.argv[2],REPO=path.resolve(path.dirname(new URL(import.meta.url).pathname),'../../..');
const td=fs.mkdtempSync(path.join(os.tmpdir(),'o3e-r0-')),site=path.join(td,'site'),out=path.join(td,'out');fs.mkdirSync(path.join(site,'instr'),{recursive:true});
for(const f of ['tiles','materials','vendor','index.html','reader.css'])fs.symlinkSync(path.join(SRC,f),path.join(site,f));
for(const f of ['reader.js','view.js','fly.js'])fs.symlinkSync(path.join(REPO,'compiler/web/static',f),path.join(site,f));
for(const f of fs.readdirSync(path.join(SRC,'instr')))fs.symlinkSync(path.join(REPO,'compiler/instr/js',f),path.join(site,'instr',f));
const port=await new Promise(r=>{const s=net.createServer();s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>r(p));});});
const srv=spawn('python3',['-I','-B',path.join(REPO,'research/places/r0/tools/r0_serve.py'),'--dir',site,'--out',out,'--port',String(port)],{stdio:'ignore'});
const prof=path.join(td,'prof');
const ch=spawn(process.env.O3E_CHROMIUM||'chromium',['--headless=new','--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
  '--window-size=480,270','--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const log={errors:[]};
try{
  let dport=null;for(let i=0;i<100&&!dport;i++){try{dport=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
  let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${dport}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
  const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
  let id=0;const pend={};
  ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];return;}
    if(d.method==='Runtime.exceptionThrown')log.errors.push(JSON.stringify(d.params.exceptionDetails).slice(0,300));};
  const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
  const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,returnByValue:true});return r.result&&r.result.result?r.result.result.value:undefined;};
  await send('Runtime.enable');
  const F=(await import(path.join(REPO,'compiler/web/static/fly.js'))).default;
  for(const [name,inj] of [['clean',''],['stall','&inject=stall@2'],['late','&inject=late@2']]){
    await send('Page.navigate',{url:`http://127.0.0.1:${port}/index.html?core=0&bake=0&warmup=0&fix=1,2&fly=street&speed=30&flymode=oracle&dur=5${inj}`});
    let r=null;for(let i=0;i<1200&&!r;i++){await sleep(250);r=await ev('window.__flyResult?JSON.stringify(window.__flyResult):null');}
    if(!r)throw new Error('no result for '+name);
    const res=JSON.parse(r),fl=F.flags(res);
    const sf=res.inject&&res.inject.stall?res.inject.stall.frame:null;
    log[name]={injWork:sf==null?null:res.t.work[sf],injStallFlagged:sf!=null&&fl.stallFrames.includes(sf),late:fl.late,lateFrames:fl.lateFrames,stall:fl.stall,stallFrames:fl.stallFrames.slice(0,20),frames:res.t.dt.length,inject:res.inject,errors:res.load.errors};
    log.errors.push(...res.load.errors);}
}finally{ch.kill();srv.kill();await sleep(300);fs.rmSync(td,{recursive:true,force:true});}
console.log(JSON.stringify(log));
