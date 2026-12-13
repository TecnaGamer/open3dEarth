// EDIT-22 screenshot + interaction driver (CDP, node built-in WebSocket). usage: node shoot.mjs <abs path to mockup/index.html> <out dir> [port]
import {spawn} from 'node:child_process';import fs from 'node:fs';
const [page,out,port='9347']=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const prof=fs.mkdtempSync('/tmp/o3e-edit22-');
const ch=spawn('/usr/bin/chromium',['--headless=new','--no-sandbox','--disable-gpu','--window-size=1500,900','--remote-debugging-port='+port,'--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={},errors=[],net=[];
ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}
  if(d.method==='Runtime.exceptionThrown')errors.push(d.params.exceptionDetails.text+' '+(d.params.exceptionDetails.exception?.description||'').slice(0,300));
  if(d.method==='Runtime.consoleAPICalled'&&d.params.type==='error')errors.push('console.error '+JSON.stringify(d.params.args).slice(0,200));
  if(d.method==='Network.requestWillBeSent'&&!d.params.request.url.startsWith('file://'))net.push(d.params.request.url);};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.result.exceptionDetails)throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0,400));return r.result.result.value;};
const shot=async n=>{await sleep(250);const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(`${out}/${n}.png`,Buffer.from(r.result.data,'base64'));};
const mouse=(type,x,y,extra={})=>send('Input.dispatchMouseEvent',{type,x,y,button:'left',buttons:type==='mouseReleased'?0:1,clickCount:1,...extra});
const drag=async(pts)=>{await mouse('mouseMoved',pts[0][0],pts[0][1],{buttons:0});await mouse('mousePressed',...pts[0]);for(const p of pts.slice(1)){await mouse('mouseMoved',...p);await sleep(30);}};
const up=p=>mouse('mouseReleased',...p);
const go=async h=>{await send('Page.navigate',{url:'about:blank'});await sleep(100);await send('Page.navigate',{url:'file://'+page+(h?'#shot='+h:'')});await sleep(500);};
const log={};
try{
await send('Emulation.setDeviceMetricsOverride',{width:1500,height:900,deviceScaleFactor:1,mobile:false});await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
// A. scripted states
for(const s of ['onboard','select','brush','mask','stack','rules','material','refusal','privacy','compile','final','light','keys']){await go(s);await shot('state_'+s);}
// B. real pointer interaction on a fresh page (no scripted state)
await go('');await ev(`V.coach=-1;renderCoach();true`);
const P=k=>ev(`(function(){const d=CORE.derive(),b=d.b.find(b=>b.key==='${k}');const r=cv.getBoundingClientRect();const p=proj(b.x+b.w-1,b.y+b.d/2,b.z+b.h/2);return [p[0]+r.left,p[1]+r.top];})()`);
const G=(x,y)=>ev(`(function(){const d=CORE.derive(),r=cv.getBoundingClientRect(),p=proj(${x},${y},d.hAt(${x},${y}));return [p[0]+r.left,p[1]+r.top];})()`);
let p=await P('b5');await mouse('mouseMoved',p[0],p[1],{buttons:0});await mouse('mousePressed',...p);await up(p);
log.selected=await ev('V.sel');
const hh=await ev(`(function(){const r=cv.getBoundingClientRect(),h=V.handles.find(h=>h.kind==='height');return [h.p[0]+r.left,h.p[1]+r.top];})()`);
await drag([hh,[hh[0],hh[1]-20],[hh[0],hh[1]-45]]);log.tagDuringDrag=await ev(`$('tag').textContent`);await shot('live_1_height_drag');await up([hh[0],hh[1]-45]);
log.afterHeight=await ev(`JSON.stringify({h:CORE.derive().b.find(b=>b.key==='b5').h,ops:CORE.ops.map(o=>[o.id,o.kind,o.state])})`);
const ch2=await ev(`(function(){const r=cv.getBoundingClientRect(),h=V.handles.find(h=>h.kind==='corner'&&h.k===2);return [h.p[0]+r.left,h.p[1]+r.top];})()`);
await drag([ch2,[ch2[0]+10,ch2[1]+12],[ch2[0]+22,ch2[1]+26]]);await up([ch2[0]+22,ch2[1]+26]);
log.afterCorner=await ev(`JSON.stringify(CORE.ops.map(o=>o.label))`);
await send('Input.dispatchKeyEvent',{type:'keyDown',key:'b',text:'b'});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'b'});
const a=await G(150,180),b=await G(168,170),c=await G(186,176);await drag([a,b,c]);await shot('live_2_brush_stroke');await up(c);
log.afterStroke=await ev(`JSON.stringify(CORE.ops.map(o=>[o.kind,o.state]))`);
const r1=await G(196,114),r2=await G(204,116);await drag([r1,r2]);await up(r2);log.refusal=await ev(`V.refuse+' | '+$('refusal').textContent`);log.opsAfterRefusal=await ev('CORE.ops.length');await shot('live_3_refused_stroke');
await ev(`CORE.undo();CORE.undo();CORE.redoOp();true`);log.afterUndoUndoRedo=await ev(`JSON.stringify({ops:CORE.ops.length,redo:CORE.redo.length})`);
await ev(`$('b-save').click();true`);await sleep(400);log.duringCompile=await ev(`JSON.stringify({c:CORE.count(),job:!!CORE.job,truth:$('truth-t').textContent})`);await shot('live_4_saved_compiling');
await sleep(4000);log.afterCompile=await ev(`JSON.stringify({c:CORE.count(),job:!!CORE.job,truth:$('truth-t').textContent})`);await shot('live_5_compiled_final');
// zone by clicks then close with Enter
await send('Input.dispatchKeyEvent',{type:'keyDown',key:'z',text:'z'});
for(const q of [[20,90],[70,90],[80,125],[30,128]]){const s=await G(...q);await mouse('mouseMoved',s[0],s[1],{buttons:0});await mouse('mousePressed',...s);await up(s);}
await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter'});log.zone=await ev(`JSON.stringify({zones:Object.keys(CORE.derive().zones),tab:V.tab})`);
await ev(`[...document.querySelectorAll('#pane button')].find(b=>b.textContent==='+ Terraces').click();true`);await sleep(200);log.mods=await ev(`JSON.stringify(CORE.derive().mods.map(m=>[m.name,m.zone]))`);await shot('live_6_zone_and_layer');
await ev(`V.zmode='paint';renderOpts();true`);const z1=await G(40,170),z2=await G(60,180),z3=await G(84,176);await drag([z1,z2,z3]);await shot('live_7_painting_a_mask');await up(z3);log.zones2=await ev(`JSON.stringify(Object.values(CORE.derive().zones).map(z=>[z.id,z.ring?'ring':'painted']))`);
log.errors=errors;log.nonFileRequests=net;
}catch(e){log.fatal=String(e);log.errors=errors;}
fs.writeFileSync(`${out}/log.json`,JSON.stringify(log,null,1));console.log(JSON.stringify(log,null,1));
ws.close();ch.kill();
