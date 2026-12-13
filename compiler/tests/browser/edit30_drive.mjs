// EDIT-30 browser harness (CDP over node's built-in WebSocket; headless Chromium, software GL). Drives the REAL page with real key and
// pointer events: tab order, feature walk by Tab, arrow-key nudge, coach card, revert of an arbitrary saved change from the timeline,
// manual Reload after refused / unknown answers, light theme. Prints ONE JSON log on stdout; screenshots when an out dir is given.
// usage: node edit30_drive.mjs <ui url> [out dir | -] [only-reload]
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
// Reload after an answer that is not a snapshot: the page must stay exactly as it was
async function reloadScenario(){
  await send('Fetch.enable',{patterns:[{urlPattern:base+'/api/*'}]});
  const ERR=JSON.stringify({status:'ERROR',code:'BAD_TOKEN',message:'missing or wrong session token'});
  const cases={features_403:{'/api/features':{status:403,body:ERR}},session_500:{'/api/session':{status:500,body:JSON.stringify({status:'ERROR',code:'INTERNAL'})}},
    ops_error_body_200:{'/api/ops':{status:200,body:JSON.stringify({status:'ERROR',code:'OPS_BAD_JSON'})}},ops_403_all:{'/api/session':{status:403,body:ERR},'/api/features':{status:403,body:ERR},'/api/ops':{status:403,body:ERR}},
    features_unknown_200:{'/api/features':{status:200,body:'{}'}},session_half_200:{'/api/session':{status:200,body:JSON.stringify({region:'x'})}},network_down:{'/api/ops':{fail:true}}};
  const r={before:await snap(),cases:{}};
  for(const name of Object.keys(cases)){fake=cases[name];
    if(await ev(`document.getElementById('sheet').hidden`))await clickEl('#b-help');
    await clickEl('#btn-reload');await sleep(900);
    const after=await snap();
    r.cases[name]={same:JSON.stringify(after)===JSON.stringify(r.before),diff:Object.keys(after).filter(k=>JSON.stringify(after[k])!==JSON.stringify(r.before[k])),
      card:await ev(`document.getElementById('ed-card').hidden?null:document.getElementById('ed-card').innerText`),error:(await ev(`document.getElementById('error').textContent`)).slice(0,200)};
    if(name==='features_403'){await clickEl('#sheet-x');await shot('8_reload_refused_card');}
    if(await ev(`!document.getElementById('ed-card').hidden`)){if(await ev(`!document.getElementById('sheet').hidden`))await clickEl('#sheet-x');await clickEl('#ed-card-x');}}
  fake={};await send('Fetch.disable');
  if(await ev(`document.getElementById('sheet').hidden`))await clickEl('#b-help');
  await clickEl('#btn-reload');await sleep(1200);r.afterGoodReload=await snap();r.goodSame=JSON.stringify(r.afterGoodReload)===JSON.stringify(r.before);
  await shot('8b_reload_ok_sheet');await clickEl('#sheet-x');
  return r;}
try{
await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
await send('Page.navigate',{url});
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,300000);await sleep(2500);
if(only==='only-reload'){            // fail-first run against an older page: no EDIT-30 control is used here
  log.reload=await reloadScenario();
}else{
log.start=await state();await shot('0_start_coach_dark');
// ---- keyboard: tab order from the top of the page down to the view, then the feature walk inside it
log.tabToView=await focusView();
log.viewFocus=await evj(`(function(){const c=document.activeElement,s=getComputedStyle(c),a=getComputedStyle(document.getElementById('three'),'::after');
  return {visible:c.matches(':focus-visible'),outline:s.outlineStyle+' '+s.outlineWidth+' '+s.outlineColor,inner:a.borderTopStyle+' '+a.borderTopWidth+' '+a.borderTopColor,tabIndex:c.tabIndex,label:c.getAttribute('aria-label')};})()`);
log.viewHint=(await state()).status;await shot('1_keyboard_focus_view');
log.walkHead=JSON.parse(await ev(`(function(){return fetch('/api/features',{headers:{'X-O3E-Token':document.querySelector('meta[name=o3e-token]').content}}).then(function(r){return r.json();}).then(function(j){
  return JSON.stringify(O3E_CORE.derive.walkOrder(j.features).slice(0,3).map(function(f){return [f.class,f.key||f.veg_key];}));});})()`));
await key('Tab');log.walk1=(await state()).feat;await key('Tab');log.walk2=(await state()).feat;await key('Tab',8);log.walkBack=await state();
await shot('2_tab_walk_selected');
// ---- arrow keys: three presses = three changes; one hold with auto-repeat = ONE change; Shift = 1 m; Esc during a hold = no change
const u0=(await state()).undo;
for(let i=0;i<3;i++)await key('ArrowUp');const n3=await state(),h3=await heightOf();
await kev('down','ArrowUp',0);for(let i=0;i<4;i++)await kev('down','ArrowUp',0,true);await sleep(150);const mid=await state();await kev('up','ArrowUp',0);await sleep(200);const nh=await state(),hh=await heightOf();
await key('ArrowUp',8);const nS=await state(),hS=await heightOf();
await kev('down','ArrowDown',0);await kev('down','ArrowDown',0,true);await kev('down','ArrowDown',0,true);const hMid=await heightOf();await key('Escape');await kev('up','ArrowDown',0);await sleep(200);const nE=await state(),hE=await heightOf();
await key('ArrowLeft');const nL=await state();
log.nudge={undo0:u0,undo3:n3.undo,h3:h3,undoHold:nh.undo,hHold:hh,undoMidHold:mid.undo,undoShift:nS.undo,hShift:hS,hMidEsc:hMid,undoEsc:nE.undo,hEsc:hE,undoLeft:nL.undo,chips:nE.chips,status:nS.status,badge:nE.badge};
log.coachAfterChange=nE.coach;await shot('3_arrow_nudge_coach_step2');
await key('z',2);const hz=await heightOf();await key('z',10);log.nudgeUndoRedo=[hz,await heightOf()];
// ---- coach step 2 (paint) and 3 (save)
await key('m');await clickEl('#ed-pal button:not([hidden])');const pa=await state();log.coachAfterPaint=pa.coach;await shot('4_paint_coach_step3');await key('v');
const o0=await ops();
await key('s',2);await waitSaved();const sv=await state();log.afterSave1={coach:sv.coach,stored:sv.stored,storedKeys:sv.storedKeys,chips:sv.chips};
await waitFinal();log.final1=(await state()).badge;await shot('5_saved_final_coach_gone');
const o1=await ops();log.ops1=o1.ops.map(o=>[o.id,o.op,o.target&&o.target.key,o.set]);
// ---- a second save on another feature, so that the change reverted below is NOT the last save
await ev(`document.querySelector('#three canvas').focus();true`);await key('Tab');await key('ArrowUp');await key('ArrowUp');log.second=(await state()).feat;
await clickEl('#ed-save');await waitSaved();await waitFinal();const o2=await ops();log.ops2=o2.ops.map(o=>[o.id,o.op,o.target&&o.target.key]);
// ---- revert the OLDEST saved change of the first feature from the timeline
const key1=log.walkBack.feat[1],victim=o2.ops.find(o=>o.target&&o.target.key===key1&&o.op==='building.set');log.victim=victim?[victim.id,victim.op,victim.set]:null;
const chipIx=await ev(`Array.from(document.querySelectorAll('#ed-tl .tlc')).findIndex(function(b){return b.title.indexOf(${JSON.stringify(victim.id)})>=0;})`);
await clickEl(`#ed-tl .tlc:nth-of-type(${chipIx+1})`);await sleep(300);
log.pop=await evj(`(function(){const p=document.getElementById('ed-pop');return {text:p.hidden?null:p.innerText,buttons:Array.from(p.querySelectorAll('button')).map(function(b){return [b.id,b.textContent,b.disabled];}),active:document.activeElement.id};})()`);
await shot('6_timeline_chip_revert_offered');
await key('Enter');await sleep(400);                              // the Revert button has keyboard focus: Enter presses it
const rp=await state();const o2b=await ops();
log.revertPending={chips:rp.chips,pending:rp.pending,badge:rp.badge,undo:rp.undo,msg:rp.msg,logUnchanged:o2b.sha256===o2.sha256,batchPosts:log.batchPosts,saysFinal:rp.saysFinal,pop:await ev(`document.getElementById('ed-pop').hidden`)};
await shot('6b_revert_pending');
await key('z',2);const ru=await state();await key('z',10);const rr=await state();log.revertUndoRedo=[Object.keys(ru.pending).length,ru.chips.length,Object.keys(rr.pending).length,rr.chips.length];
await clickEl('#ed-save');await waitSaved();const o3=await ops();const sa=await state();
const canon=o=>JSON.stringify(o,Object.keys(o).sort());
log.revertSaved={gone:!o3.ops.some(o=>o.id===victim.id),before:o2.ops.length,after:o3.ops.length,
  othersIdentical:o2.ops.filter(o=>!(o.target&&o.target.key===key1)).every(o=>o3.ops.some(p=>JSON.stringify(p)===JSON.stringify(o))),
  keptOfFeature:o3.ops.filter(o=>o.target&&o.target.key===key1).map(o=>[o.op,o.part,o.set]),wasOfFeature:o2.ops.filter(o=>o.target&&o.target.key===key1).map(o=>[o.op,o.part,o.set]),
  chips:sa.chips,removePosts:log.removePosts,undoSaveShown:await ev(`!document.getElementById('ed-undosave').hidden`)};
await waitFinal();log.final3=(await state()).badge;await shot('7_revert_saved_final');
// ---- manual Reload after refused / unknown answers, with a pending change on the page
await ev(`document.querySelector('#three canvas').focus();true`);await key('ArrowUp');await key('ArrowUp');log.pendingBeforeReload=(await state()).pending;
log.reload=await reloadScenario();
const o4=await ops();await key('s',2);await waitSaved();const o5=await ops();log.saveAfterReload={before:o4.ops.length,after:o5.ops.length,changed:o4.sha256!==o5.sha256,card:(await state()).card};
await waitFinal();
// ---- light theme: the same states
await clickEl('#b-theme');await ev(`document.querySelector('#three canvas').focus();true`);await key('Tab',8);await key('Tab');log.light=await state();
log.lightFocus=await ev(`document.activeElement.matches(':focus-visible')`);await shot('9_light_keyboard_focus');
await clickEl('#ed-tl .tlc:nth-of-type(1)');await shot('9b_light_chip_revert');await key('Escape');
await ev(`${E}.showRefusal('READ_REFUSED');true`);await shot('9c_light_read_refused_card');await clickEl('#ed-card-x');
// ---- a first visit in the light theme: the coach card again (the stored fact removed, as a new browser would be)
await ev(`localStorage.removeItem('o3e.coach');true`);
await send('Page.navigate',{url:url+'&theme=light'});await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,300000);await sleep(2000);
log.lightStart=await state();await shot('10_light_start_coach');
await clickEl('#ed-coach-x');const sk=await state();log.skip={coach:sk.coach,stored:sk.stored};
// ---- A5: one scripted tab-through of the whole page (the view is left with Esc, then Tab)
await ev(`document.activeElement&&document.activeElement.blur();true`);const all=[];
for(let i=0;i<120;i++){await kev('down','Tab',0);await kev('up','Tab',0);const a=await evj(`(function(){const a=document.activeElement;return [a.id||a.className||a.tagName,a.tagName==='CANVAS'];})()`);
  all.push(a[0]);if(a[1]){await key('Tab');all.push('feature:'+((await state()).feat||[])[1]);await key('Escape');await key('Escape');}
  if(all.length>20&&a[0]===all[0])break;}
log.tabAll=all;
await send('Page.navigate',{url});await until(`window.O3E_3D_READY===true`,300000);await sleep(1500);log.afterSkipReload=(await state()).coach;
}
}catch(e){log.error=String(e&&e.stack||e).slice(0,900);try{await shot('error');}catch(_){}}
const scrub=s=>s.split(tok).join('<token>');                 // the session token never goes into a log
if(out)fs.writeFileSync(`${out}/log.json`,scrub(JSON.stringify(log,null,1)));
ws.close();ch.kill();await sleep(300);try{fs.rmSync(prof,{recursive:true,force:true});}catch(e){}
console.log(scrub(JSON.stringify(log)));process.exit(0);
