// EDIT-12 headless driver (CDP, node built-in WebSocket). usage: node drive.mjs <ui url> <out dir> <building key> [port]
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
try{
await send('Page.enable');await send('Page.navigate',{url:url+'&tab=3d'});
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,180000);await sleep(2500);
await ev(`window.__f=${JSON.stringify(bld)};${E}.onSelect(window.__f);${E}.focusOn(window.__f,${bld.geom?Math.max(35,Math.round((bld.geom.bbox[2]-bld.geom.bbox[0])/1000*2.6)):45});true`);await sleep(800);
await shot('0_release_flat');
const roofReady=async()=>{await sleep(400);await until(`(function(){const i=${E}.state.roofInfo[window.__f.key];return !!i;})()`,60000);await sleep(500);};
const info=()=>ev(`JSON.stringify(${E}.state.roofInfo[window.__f.key]?{s:${E}.state.roofInfo[window.__f.key].status,r:${E}.state.roofInfo[window.__f.key].reason,e:${E}.state.roofInfo[window.__f.key].eave_mm,rg:${E}.state.roofInfo[window.__f.key].ridge_mm,t:${E}.state.roofInfo[window.__f.key].template}:null)`);
log.enabled=await ev(`JSON.stringify(window.__S&&0||${E}.state.frame!==null)`);
for(const [name,js] of [['1_gable',`${E}.setRoofShape('gable')`],['2_gable_turned',`${E}.rotateRoof(90)`],['3_hip',`${E}.setRoofShape('hip')`],['4_hip_steep',`${E}.setRoofField('pitch_deg',45)`],['5_shed',`${E}.setRoofShape('shed')`],['6_pyramidal',`${E}.setRoofShape('pyramidal')`],['7_gable_again',`${E}.setRoofShape('gable')`]]){
  await ev(js+';true');await roofReady();await sleep(600);log[name]=await info();await shot(name);}
log.pending=await ev(`JSON.stringify(${E}.state.pending)`);
await ev(`${E}.save();true`);await sleep(2500);log.msg=await ev(`document.getElementById('ed-msg').textContent`);
await ev(`${E}.compile();true`);
await until(`/COMPILED/.test(document.getElementById('ed-badge').className+document.getElementById('ed-status').textContent+document.getElementById('ed-badge').textContent)`,900000).catch(()=>{});await sleep(4000);
log.badge=await ev(`document.getElementById('ed-badge').textContent`);log.result=await ev(`document.getElementById('ed-result').textContent`);
await shot('8_compiled_after');
}catch(e){log.error=String(e).slice(0,600);}
fs.writeFileSync(`${out}/log.json`,JSON.stringify(log,null,1));ws.close();ch.kill();console.log(JSON.stringify(log));process.exit(0);
