// EDIT-24 headless driver (CDP, node built-in WebSocket; adapted from research/places/edit19/drive.mjs).
// usage: node drive.mjs <ui url> <out dir> [building key] [port]
// Drives the REAL page with real pointer events: select by click, drag the height handle, undo/redo, Save (the compile must start by
// itself), saves during a running compile (the newest replaces the waiting one), a refused save (stale base), the generic refusal card,
// paint, light theme, plan view, the ? sheet. Writes screenshots and log.json.
import {spawn} from 'node:child_process';import fs from 'node:fs';
const [url,out,bkey='way/101',port='9343']=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const tok=new URL(url).searchParams.get('t'),base=new URL(url).origin,HD={'X-O3E-Token':tok};
const feats=(await (await fetch(base+'/api/features',{headers:HD})).json()).features;
const bld=feats.find(f=>f.class==='building'&&f.key===bkey),bld2=feats.find(f=>f.class==='building'&&f.key!==bkey);
const prof=fs.mkdtempSync('/tmp/o3e-chrome-');
const ch=spawn('/usr/bin/chromium',['--headless=new','--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--window-size=1500,900','--remote-debugging-port='+port,'--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={},log={key:bkey,errors:[],foreign:[],compilePosts:0,batchPosts:0};
ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];return;}
  if(d.method==='Runtime.exceptionThrown')log.errors.push(JSON.stringify(d.params.exceptionDetails).slice(0,400));
  if(d.method==='Log.entryAdded'&&d.params.entry.level==='error')log.errors.push(d.params.entry.text.slice(0,300)+' '+(d.params.entry.url||''));
  if(d.method==='Network.requestWillBeSent'){const u=d.params.request.url;if(!u.startsWith(base)&&!u.startsWith('about:')&&!u.startsWith('data:'))log.foreign.push(u.slice(0,120));
    if(d.params.request.method==='POST'&&u.includes('/api/compile'))log.compilePosts++;if(d.params.request.method==='POST'&&u.includes('/api/batch'))log.batchPosts++;}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.result.exceptionDetails)throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0,500));return r.result.result.value;};
const shot=async n=>{const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(`${out}/${n}.png`,Buffer.from(r.result.data,'base64'));};
const until=async(cond,ms=600000)=>{const t0=Date.now();while(Date.now()-t0<ms){if(await ev(cond))return true;await sleep(300);}throw new Error('timeout '+cond);};
const mouse=(type,x,y,extra={})=>send('Input.dispatchMouseEvent',Object.assign({type,x,y,button:type==='mouseMoved'&&!extra.buttons?'none':'left',buttons:type==='mouseReleased'?0:(extra.buttons??(type==='mousePressed'?1:0)),clickCount:type==='mouseMoved'?0:1},extra));
const click=async(x,y)=>{await mouse('mouseMoved',x,y);await mouse('mousePressed',x,y);await mouse('mouseReleased',x,y);};
const clickEl=async sel=>{const r=JSON.parse(await ev(`(function(){const b=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return JSON.stringify([b.left+b.width/2,b.top+b.height/2]);})()`));await click(r[0],r[1]);};
const key=async(k,code,mods=0)=>{await send('Input.dispatchKeyEvent',{type:'keyDown',key:k,code,modifiers:mods,text:mods?undefined:(k.length===1?k:undefined)});await send('Input.dispatchKeyEvent',{type:'keyUp',key:k,code,modifiers:mods});};
const E="window.O3E_EDITOR";
const state=()=>ev(`(function(){const E=${E},t=function(i){const e=document.getElementById(i);return e?e.textContent:null;};
  return JSON.stringify({badge:t('ed-badge'),badgeClass:document.getElementById('ed-badge').className,counts:t('ed-counts'),hdr:t('ed-selhdr'),msg:t('ed-msg'),job:t('ed-result').split('\\n')[0],
    chips:Array.from(document.querySelectorAll('#ed-tl .tlc')).map(function(b){return b.title.split(' ')[0]+': '+b.textContent;}),undo:E.state.undo.length,pending:E.state.pending,
    saveDisabled:document.getElementById('ed-save').disabled,compileShown:!document.getElementById('ed-cert').hidden,
    saysFinal:/Final/.test(document.body.innerText),saysApprox:/Approximate/.test(document.body.innerText),theme:document.documentElement.getAttribute('data-theme')});})()`).then(JSON.parse);
const ops=async()=>(await (await fetch(base+'/api/ops',{headers:HD})).json());
try{
await send('Page.enable');await send('Runtime.enable');await send('Log.enable');await send('Network.enable');
await send('Page.navigate',{url});                                   // no &tab=3d: the 3D view must be the default
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,180000);await sleep(2500);
log.start=await state();log.rail=await ev(`JSON.stringify(Array.from(document.querySelectorAll('#rail button')).map(function(b){return [b.id,b.hidden,b.disabled,b.className];}))`);
await shot('0_start_dark');
// 1 select: a real click on the building in the view
await ev(`window.__f=${JSON.stringify(bld)};${E}.focusOn(window.__f,60);true`);await sleep(600);
let p=JSON.parse(await ev(`JSON.stringify(${E}.screenPos(window.__f))`));await click(p.x,p.y);await sleep(600);
log.select=await state();log.selectedKey=await ev(`${E}.state.feat&&${E}.state.feat.key`);await shot('1_select');
// 2 drag the height handle with the pointer: many samples, ONE change
let h=JSON.parse(await ev(`JSON.stringify(${E}.handlePos())`));log.handle=h;
await mouse('mouseMoved',h.x,h.y);await mouse('mousePressed',h.x,h.y);
for(let i=1;i<=12;i++){await mouse('mouseMoved',h.x,h.y-5*i,{buttons:1});await sleep(30);}
log.dragTag=await ev(`document.getElementById('ed-tag').hidden?null:document.getElementById('ed-tag').textContent`);await shot('2_drag_height');
await mouse('mouseReleased',h.x,h.y-60);await sleep(500);
log.afterDrag=await state();await shot('2b_pending');
// Esc during a drag restores the shape exactly and leaves no step
h=JSON.parse(await ev(`JSON.stringify(${E}.handlePos())`));await mouse('mouseMoved',h.x,h.y);await mouse('mousePressed',h.x,h.y);
for(let i=1;i<=6;i++)await mouse('mouseMoved',h.x,h.y-6*i,{buttons:1});await key('Escape','Escape');await mouse('mouseReleased',h.x,h.y-36);await sleep(300);
log.afterEscDrag=await state();
// undo / redo through the keyboard
await key('z','KeyZ',2);await sleep(300);log.afterUndo=await state();await key('z','KeyZ',10);await sleep(300);log.afterRedo=await state();
// a refused gesture-level action: Ctrl+Z with nothing pending is a message, never a write
// 3 Save: one click; the compile must start by itself
log.opsBefore=(await ops()).ops.length;
await clickEl('#ed-save');await until(`${E}.state.saving===false&&Object.keys(${E}.state.pending).length===0`,60000);await sleep(400);
log.afterSave=await state();log.jobRunning=await ev(`!!${E}.state.job`);await shot('3_saved_compiling');
// while that compile runs: two more saves. Only ONE further compile may follow (the newest replaces the waiting one)
log.during=JSON.parse(await ev(`(async function(){const E=${E};const r=[];E.setHeight(21000);await E.save();r.push(!!E.state.job);E.setHeight(24000);await E.save();r.push(!!E.state.job);return JSON.stringify(r);})()`));
await sleep(300);log.afterSaves=await state();await shot('3b_saved_twice_more');
await until(`/^Final/.test(document.getElementById('ed-badge').textContent)||!${E}.state.job`,900000);await sleep(1500);
log.final=await state();log.compiled=await ev(`JSON.stringify(${E}.state.compiled)`);await shot('4_compiled_final');
log.opsAfter=(await ops()).ops.map(o=>[o.op,o.set]);
await clickEl('#ed-tl .tlc');await sleep(300);log.chipPop=await ev(`document.getElementById('ed-pop').hidden?null:document.getElementById('ed-pop').innerText`);await shot('4b_timeline_chip');await key('Escape','Escape');await sleep(200);
// an edit after Final: the badge must leave Final at once AND the preview must be what is on screen
await ev(`${E}.stepLevels(1);true`);await sleep(300);log.editAfterFinal=await state();log.rootsAfterEdit=await ev(`JSON.stringify([${E}.state.root.visible,${E}.state.compiledRoot.visible])`);await key('z','KeyZ',2);await sleep(300);log.backToFinal=await state();
// 5 refusal: another writer appends an op, so this page's base is stale; a save must be refused whole, pending kept, a card shown
const o0=await ops(),sb=(await (await fetch(base+'/api/session',{headers:HD})).json()).bbox_mm,cx=Math.round((sb[0]+sb[2])/2),cy=Math.round((sb[1]+sb[3])/2);
const ap=await (await fetch(base+'/api/append',{method:'POST',headers:Object.assign({'Content-Type':'application/json'},HD),body:JSON.stringify({op:'review-mark',area:{bbox:[cx,cy,cx+4000,cy+4000]},confidence:'observed',base_sha:o0.sha256})})).json();
log.otherWriter=[ap.status,ap.code,ap.message];const n1=(await ops()).ops.length;
await ev(`${E}.setHeight(30000);true`);await clickEl('#ed-save');await sleep(1500);
log.refused=await state();log.card=await ev(`document.getElementById('ed-card').hidden?null:document.getElementById('ed-card').innerText`);
log.refusedOpsUnchanged=((await ops()).ops.length===n1);await shot('5_refusal');
// the generic card: same element, same class, only the sentence; compared with an unknown code
log.generic=JSON.parse(await ev(`(function(){const E=${E},c=document.getElementById('ed-card');const g=function(code){E.showRefusal(code);return {cls:c.className,attrs:Array.from(c.attributes).map(function(a){return a.name+'='+a.value;}).sort(),text:c.innerText,tags:Array.from(c.querySelectorAll('*')).map(function(x){return x.tagName+'.'+x.className;})};};
  return JSON.stringify({generic:g('OPS_NOT_ENABLED'),unknown:g('SOMETHING_ELSE'),again:g('OPS_NOT_ENABLED')});})()`));
await shot('5b_generic_refusal');
// the card action re-reads the log; the pending change is still there and the save then goes through
await ev(`${E}.showRefusal('OPS_STALE');true`);await clickEl('#ed-card button:nth-of-type(2)');await sleep(1500);
await clickEl('#ed-save');await until(`/^Final/.test(document.getElementById('ed-badge').textContent)`,900000);await sleep(1200);log.afterRetry=await state();
// 6 paint: M, pick a material
await key('m','KeyM');await sleep(300);await clickEl('#ed-pal button:not([hidden])');await sleep(500);log.paint=await state();await shot('6_paint');
await key('v','KeyV');await sleep(200);
// 7 light theme
await clickEl('#b-theme');await sleep(400);log.light=await state();await shot('7_light');
// 8 the ? sheet and the plan view
await clickEl('#b-help');await sleep(300);await shot('8_sheet_light');await clickEl('#sheet-x');
await clickEl('#tab-plan');await sleep(500);await shot('9_plan_light');await clickEl('#tab-3d');await sleep(300);
await clickEl('#b-theme');await sleep(300);log.end=await state();await shot('10_end_dark_pending_paint');
}catch(e){log.error=String(e).slice(0,600);try{await shot('error');}catch(_){}}
fs.writeFileSync(`${out}/log.json`,JSON.stringify(log,null,1));ws.close();ch.kill();console.log(JSON.stringify(log).slice(0,6000));process.exit(0);
