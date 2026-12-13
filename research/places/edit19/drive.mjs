// EDIT-19 headless driver (adapted from EDIT-12) (CDP, node built-in WebSocket). usage: node drive.mjs <ui url> <out dir> <building key> [port]
// Selects one building through the editor API, applies roof shapes through the REAL editor functions (E.setRoofShape / setRoofField /
// rotateRoof), waits for the server preview, screenshots each; then saves, compiles and screenshots the compiled result.
import {spawn} from 'node:child_process';import fs from 'node:fs';
const [url,out,bkey,port='9335']=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const tok=new URL(url).searchParams.get('t'),base=new URL(url).origin;
const feats=(await (await fetch(base+'/api/features',{headers:{'X-O3E-Token':tok}})).json()).features;
const bld=feats.find(f=>f.class==='building'&&f.key===bkey);
const prof=fs.mkdtempSync('/tmp/o3e-chrome-');
const ch=spawn('/usr/bin/chromium',['--headless=new','--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--window-size=1500,900','--remote-debugging-port='+port,'--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.result.exceptionDetails)throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0,500));return r.result.result.value;};
const shot=async n=>{const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(`${out}/${n}.png`,Buffer.from(r.result.data,'base64'));};
const until=async(cond,ms=600000)=>{const t0=Date.now();while(Date.now()-t0<ms){if(await ev(cond))return true;await sleep(500);}throw new Error('timeout '+cond);};
const E="window.O3E_EDITOR",log={key:bkey};
const msg=()=>ev(`document.getElementById('ed-msg').textContent`);
try{
await send('Page.enable');await send('Page.navigate',{url:url+'&tab=3d'});
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,180000);await sleep(2500);
await ev(`window.__f=${JSON.stringify(bld)};${E}.onSelect(window.__f);${E}.focusOn(window.__f,45);true`);await sleep(800);
await shot('0_release');
await ev(`${E}.setHeight(15000);true`);await sleep(500);await shot('1_pending_height');
// save while ANOTHER edit is attempted in the same tick: the second edit must be refused (pending frozen during the save)
log.race=await ev(`(async function(){const p=${E}.save();${E}.setHeight(30000);const during=${E}.state.pending[window.__f.key]&&${E}.state.pending[window.__f.key].height_mm;await p;return JSON.stringify({during:during,msgAfter:document.getElementById('ed-msg').textContent,pendingAfter:${E}.state.pending,ops:window.__ops&&0})})()`);
await sleep(800);log.afterSave=await msg();await shot('2_saved');
log.ops1=await ev(`fetch('/api/ops',{headers:{'X-O3E-Token':'${tok}'}}).then(r=>r.json()).then(j=>JSON.stringify(j.ops.map(o=>[o.id,o.op,o.set])))`);
// a second pending edit, save, then undo the last save (exact postimage)
await ev(`${E}.setMaterial('walls',{material:'o3e.mat.timber'});true`);await sleep(300);
await ev(`${E}.save();true`);await sleep(2500);log.afterSave2=await msg();
await ev(`${E}.undoSave();true`);await sleep(2500);log.afterUndo=await msg();await shot('3_undo_save');
log.ops2=await ev(`fetch('/api/ops',{headers:{'X-O3E-Token':'${tok}'}}).then(r=>r.json()).then(j=>JSON.stringify(j.ops.map(o=>[o.id,o.op,o.set])))`);
// roof NaN input is ignored (roofs are off in the toy region, so this only proves no exception and no pending change)
log.nan=await ev(`${E}.setRoofField('pitch_deg',NaN);JSON.stringify(Object.keys(${E}.state.pending))`);
await ev(`${E}.compile();true`);
await until(`/compiled OK/.test(document.getElementById('ed-result').textContent)||/FAILED|refused|error|not started/i.test(document.getElementById('ed-result').textContent)`,900000).catch(()=>{});await sleep(4000);
log.badge=await ev(`document.getElementById('ed-badge').textContent`);log.result=await ev(`document.getElementById('ed-result').textContent`);
await shot('4_compiled_after');
}catch(e){log.error=String(e).slice(0,600);}
fs.writeFileSync(`${out}/log.json`,JSON.stringify(log,null,1));ws.close();ch.kill();console.log(JSON.stringify(log));process.exit(0);
