// EDIT-11 headless driver (CDP over node's built-in WebSocket, REAL mouse and key events). usage: node drive.mjs <ui url> <out dir> <toy|fells> [port]
import {spawn} from 'node:child_process';import fs from 'node:fs';
const [url,out,mode,port='9334']=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const tok=new URL(url).searchParams.get('t'),base=new URL(url).origin;
const feats=(await (await fetch(base+'/api/features',{headers:{'X-O3E-Token':tok}})).json()).features;
const by=c=>feats.filter(f=>f.class===c);
const trees=by('tree').filter(f=>f.at),T1=trees[Math.floor(trees.length/2)],T2=trees[Math.floor(trees.length/2)+1]||trees[0];
const road=by('road')[0],terr=by('terrain')[0],bld=by('building')[Math.floor(by('building').length/2)],water=by('water')[0];
const prof=fs.mkdtempSync('/tmp/o3e-chrome-');
const ch=spawn('/usr/bin/chromium',['--headless=new','--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--window-size=1500,900','--remote-debugging-port='+port,'--user-data-dir='+prof,'about:blank'],{stdio:'ignore'});
const SX=mode==='toy'?12:-6,SY=mode==='toy'?6:-3;   // fells: a short pull the other way (a long one lands on a road or the water and the site rules drop the tree: reported as OPS_NOT_REALISED)
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let tabs;for(let i=0;i<50;i++){try{tabs=await (await fetch(`http://127.0.0.1:${port}/json`)).json();if(tabs.length)break;}catch(e){}await sleep(200);}
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pend={};ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&pend[d.id]){pend[d.id](d);delete pend[d.id];}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}));});
const ev=async e=>{const r=await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.result.exceptionDetails)throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0,500));return r.result.result.value;};
const shot=async n=>{const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(`${out}/${n}.png`,Buffer.from(r.result.data,'base64'));};
const until=async(cond,ms=600000)=>{const t0=Date.now();while(Date.now()-t0<ms){if(await ev(cond))return true;await sleep(500);}throw new Error('timeout '+cond);};
const mouse=(type,x,y,extra={})=>send('Input.dispatchMouseEvent',Object.assign({type,x,y,button:type==='mouseMoved'?'none':'left',clickCount:1},extra));
const key=async(k,code,extra={})=>{await send('Input.dispatchKeyEvent',Object.assign({type:'keyDown',key:k,code:code||k,windowsVirtualKeyCode:extra.vk||0},extra));await send('Input.dispatchKeyEvent',{type:'keyUp',key:k,code:code||k});};
const E="window.O3E_EDITOR";
const state=()=>ev(`JSON.stringify({hdr:document.getElementById('ed-selhdr').textContent,sel:document.getElementById('ed-sel').textContent,status:document.getElementById('ed-status').textContent,
  badge:document.getElementById('ed-badge').textContent,msg:document.getElementById('ed-msg').textContent,tool:${E}.state.tool,pending:${E}.state.pending,err:document.getElementById('error').textContent,hint:document.getElementById('hint').textContent})`).then(JSON.parse);
const scr=k=>ev(`(function(){let n=null;${E}.state.root.traverse(o=>{if(!n&&o.userData&&o.userData.key==='${k}')n=o;});if(!n)return null;const f=Object.values(window.__f||{});return null;})()`);
const pos=async f=>{const r=await ev(`(function(){const S=window.__S;return JSON.stringify(${E}.screenPos(window.__byId['${f.id}']))})()`);return JSON.parse(r);};
const focus=async(f,d)=>{await ev(`${E}.focusOn(window.__byId['${f.id}'],${d})`);await sleep(600);};
const click=async(x,y)=>{await mouse('mouseMoved',x,y);await sleep(150);await mouse('mousePressed',x,y);await mouse('mouseReleased',x,y);await sleep(500);};
const log={keys:{tree:T1&&T1.veg_key,tree2:T2&&T2.veg_key,road:road&&road.key,terrain:terr&&terr.key,building:bld&&bld.key,water:water&&water.key}};
await send('Page.enable');await send('Page.navigate',{url:url+'&tab=3d'});
await until(`!!document.getElementById('tool-tree')&&window.O3E_3D_READY===true`,180000);
await ev(`window.__byId=(function(){return ${JSON.stringify(Object.fromEntries(feats.map(f=>[f.id,f])))};})()`);await sleep(2500);
log.frame=await ev(`JSON.stringify(${E}.state.frame)`);
await shot('0_initial');log.s0=await state();
// ---- hover + select a tree with the pointer, then the Move tree tool and a ground drag
await focus(T1,mode==='toy'?60:70);let p=await pos(T1);await mouse('mouseMoved',p.x-40,p.y-40);await mouse('mouseMoved',p.x,p.y);await sleep(600);log.hover=await state();await shot('1_hover_tree');
await click(p.x,p.y);log.sel_tree=await state();await shot('2_selected_tree_select_tool');
await key('t','KeyT',{text:'t',vk:84});await sleep(300);log.tool_after_T=(await state()).tool;
p=await pos(T1);await mouse('mouseMoved',p.x,p.y);await mouse('mousePressed',p.x,p.y);for(let i=1;i<=8;i++){await mouse('mouseMoved',p.x+i*SX,p.y+i*SY,{buttons:1});await sleep(60);}
await mouse('mouseReleased',p.x+8*SX,p.y+8*SY);await sleep(500);log.after_drag=await state();await shot('3_tree_dragged_pending');
// height buttons
await ev(`document.getElementById('ed-thp').click()`);await ev(`document.getElementById('ed-tcp').click()`);await sleep(300);log.after_size=await state();
await key('z','KeyZ',{modifiers:2,vk:90});await sleep(300);log.after_undo=await state();   // Ctrl+Z undoes the crown step
// save
await ev(`document.getElementById('ed-save').click()`);await sleep(1500);log.after_save_tree=await state();
// ---- delete a second tree by key, undo, delete again
if(T2&&T2.id!==T1.id){await focus(T2,mode==='toy'?60:70);p=await pos(T2);await click(p.x,p.y);await key('Delete','Delete',{vk:46});await sleep(400);log.deleted=await state();await shot('4_tree_deleted_pending');
 await key('z','KeyZ',{modifiers:2,vk:90});await sleep(300);log.undeleted=await state();await key('Delete','Delete',{vk:46});await sleep(300);}
// ---- not editable: Delete on a building says so; Esc deselects
if(bld){await focus(bld,mode==='toy'?80:90);p=await pos(bld);await click(p.x,p.y);await key('Delete','Delete',{vk:46});await sleep(300);log.delete_building=await state();await shot('5_building_not_deletable');await key('Escape','Escape',{vk:27});await sleep(300);log.after_esc=await state();}
// ---- surface material: road
const surf=road||terr;
if(surf){await focus(surf,mode==='toy'?120:150);p=await pos(surf);
 // pick a point on the road mesh: aim at its centre, falling back to a ray search
 const hit=JSON.parse(await ev(`(function(){const E=${E};const f=window.__byId['${surf.id}'];const o=(function(){let n=null;E.state.root.traverse(x=>{if(!n&&x.userData&&x.userData.feature_id==='${surf.id}')n=x;});return n;})();
   const T=THREE,r=E.state.renderer.domElement.getBoundingClientRect(),ray=new T.Raycaster();let best=null;
   for(let i=0;i<40&&!best;i++)for(let j=0;j<40&&!best;j++){const x=Math.round(r.left+r.width*(0.1+0.8*i/39)),y=Math.round(r.top+r.height*(0.1+0.8*j/39));
     ray.setFromCamera(new T.Vector2((x-r.left)/r.width*2-1,-((y-r.top)/r.height)*2+1),E.state.cam);const h=ray.intersectObjects(E.state.root.children,true)[0];
     let q=h&&h.object;while(q&&!(q.userData&&q.userData.feature_id))q=q.parent;if(q&&q.userData.feature_id==='${surf.id}')best={x:x,y:y};}
   return JSON.stringify(best);})()`));
 if(hit){await click(hit.x,hit.y);await key('m','KeyM',{text:'m',vk:77});await sleep(300);log.surf_selected=await state();
  const mid=road?'o3e.mat.asphalt_red':'o3e.mat.sand';await ev(`document.getElementById('mat-${mid}').click()`);
  await ev(`(function(){const i=document.getElementById('ed-tint');i.value='#ffd0a0';i.dispatchEvent(new Event('change'))})()`);await sleep(500);
  log.surf_pending=await state();await shot('6_surface_material_pending');
  await ev(`document.getElementById('ed-save').click()`);await sleep(1500);}}
// ---- compile (real, background) and After / Before
await ev(`document.getElementById('ed-cert').click()`);const t0=Date.now();
await until(`/compiled OK|FAILED|error/.test(document.getElementById('ed-result').textContent)`);log.compile_wall_s=(Date.now()-t0)/1000;await sleep(2000);
log.compiled=await state();log.compile_result=await ev(`document.getElementById('ed-result').textContent`);await shot('7_compiled_after');
await ev(`document.getElementById('ed-before').click()`);await sleep(800);await shot('8_before');await ev(`document.getElementById('ed-before').click()`);await sleep(800);
fs.writeFileSync(out+'/drive.json',JSON.stringify(log,null,1));console.log(JSON.stringify(log,null,1));
ch.kill();process.exit(0);
