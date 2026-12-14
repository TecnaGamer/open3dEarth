// EDIT-31 real-window drive: derived from compiler/tests/browser/edit30_drive.mjs helpers. usage: node drive.mjs <ui url> <out dir>
// Used by compiler/tests/test_edit30.py (asserts on the log) and by the runs recorded in research/places/edit30.
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const [url,outArg='-',only='']=process.argv.slice(2);const out=outArg==='-'?null:outArg;if(out)fs.mkdirSync(out,{recursive:true});
const tok=new URL(url).searchParams.get('t'),base=new URL(url).origin,HD={'X-O3E-Token':tok};
const prof=fs.mkdtempSync(path.join(os.tmpdir(),'o3e-chrome-'));
const ch=spawn(process.env.O3E_CHROMIUM||'chromium',['--headless=new','--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--window-size=1500,900',
  '--remote-debugging-port=0','--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let port=null;for(let i=0;i<100&&!port;i++){try{port=fs.readFileSync(path.join(prof,'DevToolsActivePort'),'utf8').split('\n')[0];}catch(e){await sleep(100);}}
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={},log={errors:[],foreign:[],batchPosts:0,removePosts:0};
// answers the harness puts in place of the server's for chosen GET routes (the page gets a real HTTP response with this status and body)
let fake={};
ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];return;}
  if(d.method==='Runtime.exceptionThrown')log.errors.push(JSON.stringify(d.params.exceptionDetails).slice(0,400));
  if(d.method==='Network.requestWillBeSent'){const u=d.params.request.url;if(!u.startsWith(base)&&!u.startsWith('about:')&&!u.startsWith('data:')&&!u.startsWith('chrome-extension:'))log.foreign.push(u.slice(0,120));   // chrome-extension: the browser's own component script, not a request of the page
    if(d.params.request.method==='POST'&&u.includes('/api/batch'))log.batchPosts++;if(d.params.request.method==='POST'&&u.includes('/api/remove'))log.removePosts++;}
  if(d.method==='Fetch.requestPaused'){const p=new URL(d.params.request.url).pathname,f=d.params.request.method==='GET'?fake[p]:null,rid=d.params.requestId;
    if(!f)send('Fetch.continueRequest',{requestId:rid});
    else if(f.fail)send('Fetch.failRequest',{requestId:rid,errorReason:'ConnectionRefused'});
    else send('Fetch.fulfillRequest',{requestId:rid,responseCode:f.status,responseHeaders:[{name:'Content-Type',value:'application/json'}],body:Buffer.from(f.body).toString('base64')});}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.result.exceptionDetails)throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0,500));return r.result.result.value;};
const evj=async e=>JSON.parse(await ev(`JSON.stringify(${e})`));
const shot=async n=>{if(!out)return;const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(`${out}/${n}.png`,Buffer.from(r.result.data,'base64'));};
const until=async(cond,ms=600000)=>{const t0=Date.now();while(Date.now()-t0<ms){if(await ev(cond))return true;await sleep(250);}throw new Error('timeout '+cond);};
const mouse=(type,x,y,extra={})=>send('Input.dispatchMouseEvent',Object.assign({type,x,y,button:type==='mouseMoved'?'none':'left',buttons:type==='mousePressed'?1:0,clickCount:type==='mouseMoved'?0:1},extra));
const click=async(x,y)=>{await mouse('mouseMoved',x,y);await mouse('mousePressed',x,y);await mouse('mouseReleased',x,y);};
const clickEl=async sel=>{const r=await evj(`(function(){const e=document.querySelector(${JSON.stringify(sel)});e.scrollIntoView({block:'nearest',inline:'nearest'});const b=e.getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2];})()`);await click(r[0],r[1]);await sleep(250);};
// real key events. modifiers: Alt 1, Ctrl 2, Meta 4, Shift 8
const VK={Tab:9,Enter:13,Escape:27,ArrowLeft:37,ArrowUp:38,ArrowRight:39,ArrowDown:40};
const kev=(type,k,mods,rep)=>{const ch1=k.length===1,plain=(ch1&&!(mods&7))||k==='Enter';           // Enter needs its character: a button is pressed by the keypress
  return send('Input.dispatchKeyEvent',{type:type==='down'?(plain?'keyDown':'rawKeyDown'):'keyUp',key:k,code:ch1?'Key'+k.toUpperCase():k,windowsVirtualKeyCode:VK[k]||k.toUpperCase().charCodeAt(0),
    modifiers:mods,autoRepeat:!!rep,text:type==='down'&&plain?(k==='Enter'?'\r':k):undefined});};
const key=async(k,mods=0)=>{await kev('down',k,mods);await kev('up',k,mods);await sleep(120);};
const E='window.O3E_EDITOR';
const state=()=>evj(`(function(){const E=${E},t=function(i){const e=document.getElementById(i);return e?e.textContent:null;},a=document.activeElement;
  return {badge:t('ed-badge'),counts:t('ed-counts'),hdr:t('ed-selhdr'),msg:t('ed-msg'),status:t('ed-status'),feat:E.state.feat?[E.state.feat.class,E.state.feat.key||E.state.feat.veg_key]:null,
    chips:Array.from(document.querySelectorAll('#ed-tl .tlc')).map(function(b){return b.title.split(' ')[0]+': '+b.textContent;}),undo:E.state.undo.length,redo:E.state.redo.length,pending:E.state.pending,
    active:a?(a.id||a.tagName):null,coach:document.getElementById('ed-coach').hidden?null:document.getElementById('ed-coach').innerText,stored:(function(){try{return localStorage.getItem('o3e.coach');}catch(e){return 'ERR';}})(),
    storedKeys:(function(){try{return Object.keys(localStorage);}catch(e){return ['ERR'];}})(),card:document.getElementById('ed-card').hidden?null:document.getElementById('ed-card').innerText,
    theme:document.documentElement.getAttribute('data-theme'),saysFinal:/Final/.test(document.body.innerText)};})()`);
// everything the page shows of its three snapshots (session, features, change log) plus the editor's own state
const snap=()=>evj(`(function(){const E=${E},t=function(i){return document.getElementById(i).textContent;};
  return {sha:t('sha'),ops:t('ops'),place:t('place'),win:t('win'),hdr:t('hdr'),deferred:t('deferred'),badge:t('ed-badge'),counts:t('ed-counts'),selhdr:t('ed-selhdr'),rows:t('ed-sel'),
    chips:Array.from(document.querySelectorAll('#ed-tl .tlc')).map(function(b){return b.title+b.textContent;}),pending:E.state.pending,saved:E.state.saved,undo:E.state.undo.length,
    feat:E.state.feat?E.state.feat.id:null,title:document.title};})()`);
const ops=async()=>(await (await fetch(base+'/api/ops',{headers:HD})).json());
const focusView=async()=>{await ev(`document.activeElement&&document.activeElement.blur();true`);const seq=[];
  for(let i=0;i<60;i++){await key('Tab');const a=await evj(`(function(){const a=document.activeElement;return [a.id||a.tagName,a.tagName==='CANVAS'&&!!a.closest('#three')];})()`);seq.push(a[0]);if(a[1])break;}return seq;};
const waitFinal=async()=>{await until(`/^Final/.test(document.getElementById('ed-badge').textContent)`,900000);await sleep(800);};
const waitSaved=async()=>{await until(`${E}.state.saving===false&&Object.keys(${E}.state.pending).length===0`,60000);await sleep(300);};
const heightOf=()=>ev(`(function(){const E=${E},f=E.state.feat;if(!f)return null;const p=E.state.pending[f.key];return p&&typeof p.height_mm==='number'?p.height_mm:null;})()`);
try{
await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
await send('Page.navigate',{url});
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,300000);await sleep(2500);
log.start=await state();await shot('0_start');
await focusView();
let st=null;for(let i=0;i<40;i++){await key('Tab');st=await state();if(st.feat&&st.feat[0]==='building')break;}
log.selected=st.feat;await shot('1_building_selected');
const h0=await ev(`(function(){const f=${E}.state.feat;return JSON.stringify(f)&&f.height_mm;})()`);
for(let i=0;i<4;i++)await key('ArrowUp',8);
log.pendingHeight=await heightOf();await shot('2_height_dragged');
await key('s',2);await waitSaved();log.afterSave=await state();
const o=await ops();log.ops=o.ops.map(x=>[x.op,x.target&&x.target.key,x.set]);
await shot('3_saved');
await waitFinal();log.final=(await state()).badge;await shot('4_compiled_final');
log.end=await state();
}catch(e){log.fatal=String(e);await shot('fatal');}
console.log(JSON.stringify(log));ch.kill();process.exit(0);
