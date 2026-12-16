// R2-3e scratch analyser for V8 .cpuprofile files written by cpuprof_drive.mjs (light compute; run with nice -n 19).
// usage: node cpuprof_analyse.mjs <dir> <tag> [labels.json] [three.min.js]
// Output: text summary on stdout. Sample duration = time to the next sample (DevTools convention); idle and (program)
// are kept apart from main-thread busy time. Phases are found by the nearest reader.js ancestor in each sample's stack.
import fs from 'node:fs';import path from 'node:path';
const [dir,tag,labelsF,threeF]=process.argv.slice(2);
const P=JSON.parse(fs.readFileSync(path.join(dir,tag+'.cpuprofile'),'utf8'));
const M=JSON.parse(fs.readFileSync(path.join(dir,tag+'.meta.json'),'utf8'));
const LAB=labelsF&&fs.existsSync(labelsF)?JSON.parse(fs.readFileSync(labelsF,'utf8')):{};
const THREE=threeF?fs.readFileSync(threeF,'utf8').split('\n'):null;
const byId=new Map(),parent=new Map();
for(const n of P.nodes){byId.set(n.id,n);for(const c of n.children||[])parent.set(c,n.id);}
const base=u=>u?u.split('/').pop().split('?')[0]:'';
function key(n){const f=n.callFrame,b=base(f.url);const k=`${f.functionName||'(anon)'} ${b}:${f.lineNumber+1}:${f.columnNumber+1}`;
  if(b==='three.min.js'){const l=LAB[`${f.lineNumber+1}:${f.columnNumber+1}`];return l?`three:${l}`+(f.functionName?` [${f.functionName}]`:''):`three:? ${f.functionName||'(anon)'} @${f.lineNumber+1}:${f.columnNumber+1}`;}
  if(!b)return f.functionName||'(anon)';return k;}
// time per sample
const N=P.samples.length,ts=new Float64Array(N);let t=P.startTime;
for(let i=0;i<N;i++){t+=P.timeDeltas[i];ts[i]=t;}
const dur=new Float64Array(N);for(let i=0;i<N-1;i++)dur[i]=Math.max(0,ts[i+1]-ts[i]);dur[N-1]=0;
// page time (ms, performance.now) -> profile us
const toP=ms=>M.profStart+(ms-M.pnow0)*1000;
const runA=toP(M.extra.flyT0),runB=toP(M.extra.flyT0+M.fly.dur*1000);
// phase classification: nearest reader.js ancestor wins, mapped to a phase
const PH={warmRun:'warm',warmStep:'warm',buildOne:'build',chunkBuild:'build',facMesh:'build',geoMesh:'build',addFacades:'build',addGeoms:'build',blobDone:'build',
  texOne:'tex',texStep:'tex',shaderStep:'shader',select5:'select',select:'select',ringStep:'ring',evictRing:'evict',cancelStep:'cancel',
  waitStep:'wait',flyBefore:'harness',flyAfter:'harness',idealAt:'harness',motionStep:'motion',shadowStep:'shadow',load:'load',loadObject:'load',
  readBlob:'load',parse:'load',start:'boot',frame:'frame-render'};
const phaseCache=new Map();
function phaseOf(id){if(phaseCache.has(id))return phaseCache.get(id);let p=null;
  const n=byId.get(id),f=n.callFrame,nm=f.functionName;
  if(nm==='(idle)')p='(idle)';else if(nm==='(program)')p='(program)';else if(nm==='(garbage collector)')p='(gc)';else if(nm==='(root)')p='(root)';
  else if(base(f.url)==='reader.js'&&PH[nm]&&nm!=='frame')p=PH[nm];
  else if(base(f.url)==='reader.js'&&nm==='frame')p='frame-render';
  if(!p){const q=parent.get(id);p=q!==undefined?phaseOf(q):'other';if(p==='(root)')p='other';}
  phaseCache.set(id,p);return p;}
function inSub(id,names){for(let x=id;x!==undefined;x=parent.get(x)){const f=byId.get(x).callFrame;if(base(f.url)==='reader.js'&&names.includes(f.functionName))return true;}return false;}
// buckets for the split: by leaf function and its ancestry inside three
const CAT=[ // first match on the leaf's label or any ancestor label within the sample (leaf first)
  ['gl-call',/^(bufferData|bufferSubData|createBuffer|deleteBuffer|bindBuffer|createVertexArray|bindVertexArray|deleteVertexArray|vertexAttribPointer|vertexAttribIPointer|enableVertexAttribArray|disableVertexAttribArray|drawElements|drawArrays|drawElementsInstanced|uniform\w+|useProgram|bindTexture|activeTexture|texImage2D|texSubImage2D|texStorage2D|generateMipmap|texParameteri|texParameterf|pixelStorei|enable|disable|blendFunc\w*|blendEquation\w*|depthFunc|depthMask|colorMask|cullFace|frontFace|polygonOffset|scissor|viewport|clear|clearColor|clearDepth|clearStencil|stencil\w+|bindFramebuffer|getProgramParameter|getShaderParameter|getProgramInfoLog|getShaderInfoLog|compileShader|linkProgram|shaderSource|attachShader|createShader|createProgram|getUniformLocation|getActiveUniform|getActiveAttrib|getAttribLocation|getExtension|getParameter|readPixels|finish|flush|deleteShader|detachShader|bindAttribLocation|isContextLost|getError|lineWidth)$/],
];
const agg=(m,k,v)=>m.set(k,(m.get(k)||0)+v);
function summarise(sel,label){
  const self=new Map(),total=new Map(),phase=new Map(),file=new Map();let busy=0,all=0,idle=0,prog=0,gc=0;
  for(let i=0;i<N;i++){const d=dur[i];if(!d)continue;if(!sel(i))continue;all+=d;const id=P.samples[i];const n=byId.get(id),nm=n.callFrame.functionName;
    if(nm==='(idle)'){idle+=d;continue;}busy+=d;if(nm==='(program)')prog+=d;if(nm==='(garbage collector)')gc+=d;
    agg(self,key(n),d);agg(phase,phaseOf(id),d);agg(file,base(n.callFrame.url)||(nm.startsWith('(')?nm:'native'),d);
    const seen=new Set();for(let x=id;x!==undefined;x=parent.get(x)){const k=key(byId.get(x));if(seen.has(k))continue;seen.add(k);agg(total,k,d);}}
  return {label,self,total,phase,file,busy,all,idle,prog,gc};}
const ms=us=>(us/1000);
const f1=x=>x.toFixed(1),f2=x=>x.toFixed(2);
const out=[];const say=s=>out.push(s);
const ex=M.extra,tiles=ex.tilesLoaded,meshes=ex.r0.warmMeshes;
say(`# ${tag}  query ${M.query}`);
say(`renderer: ${M.renderer.split(' | ')[1]}`);
say(`profile ${f1((P.endTime-P.startTime)/1e6)} s, ${N} samples, mean interval ${f1((P.endTime-P.startTime)/N)} us (requested 100 us); run window ${f1((runB-runA)/1e6)} s; tiles ${tiles} (levels ${JSON.stringify(ex.levels)}), warm meshes ${meshes}, warm MB ${f1(ex.r0.warmBytes/1048576)}, programs ${M.fly.programs}, core ${JSON.stringify({on:ex.core.on,chunks:ex.core.chunks,draws:ex.core.draws})}`);
say(`fly stats work p50/p99/max ${M.fly.stats.work.p50}/${M.fly.stats.work.p99}/${M.fly.stats.work.max} ms, dt p99/max ${M.fly.stats.dt.p99}/${M.fly.stats.dt.max}, late ${M.fly.flags.lateFrames}; r1 units ${JSON.stringify(ex.r1units)}`);
const W=['warmRun','warmStep'];
const sets=[['FULL profile (boot+settle+run)',i=>true],['RUN window',i=>ts[i]>=runA&&ts[i]<=runB],
  ['WARM subtree (warmRun, whole profile)',i=>inSub(P.samples[i],['warmRun'])],
  ['BUILD subtree (buildOne/chunkBuild/facMesh/geoMesh/addFacades/addGeoms, whole profile)',i=>inSub(P.samples[i],['buildOne','chunkBuild','facMesh','geoMesh','addFacades','addGeoms'])],
  ['MAIN RENDER (frame -> renderer.render, outside warm/tex/build)',i=>phaseOf(P.samples[i])==='frame-render']];
const R={};
for(const [lab,sel] of sets){const s=summarise(sel,lab);R[lab]=s;
  say(`\n## ${lab}`);
  say(`busy ${f1(ms(s.busy))} ms (idle ${f1(ms(s.idle))}, (program) ${f1(ms(s.prog))}, gc ${f1(ms(s.gc))}); per tile ${f2(ms(s.busy)/tiles)} ms; per warm mesh ${f1(s.busy/meshes)} us`);
  say('phases: '+[...s.phase].sort((a,b)=>b[1]-a[1]).map(([k,v])=>`${k} ${f1(ms(v))}`).join(', '));
  say('files: '+[...s.file].sort((a,b)=>b[1]-a[1]).map(([k,v])=>`${k} ${f1(ms(v))}`).join(', '));
  say('top self (ms, % of busy, ms/tile, us/mesh):');
  [...s.self].sort((a,b)=>b[1]-a[1]).slice(0,lab.startsWith('WARM')||lab.startsWith('FULL')?25:15).forEach(([k,v])=>say(`  ${f1(ms(v)).padStart(7)}  ${f1(100*v/s.busy).padStart(5)}%  ${f2(ms(v)/tiles).padStart(6)}  ${f1(v/meshes).padStart(6)}  ${k}`));
  if(lab.startsWith('WARM')||lab.startsWith('BUILD')){say('top total (inclusive):');
    [...s.total].sort((a,b)=>b[1]-a[1]).slice(0,30).forEach(([k,v])=>say(`  ${f1(ms(v)).padStart(7)}  ${f1(100*v/s.busy).padStart(5)}%  ${f2(ms(v)/tiles).padStart(6)}  ${f1(v/meshes).padStart(6)}  ${k}`));}
}
// the three.min.js positions seen at the top, with a source snippet, for labelling
if(THREE){say('\n## three.min.js positions (top 40 by self in FULL, plus top 40 inclusive in WARM): snippet');
  const pos=new Map();
  for(const n of P.nodes){const f=n.callFrame;if(base(f.url)!=='three.min.js')continue;pos.set(`${f.lineNumber+1}:${f.columnNumber+1}`,n);}
  const want=new Set();
  const pick=(m)=>[...m].sort((a,b)=>b[1]-a[1]).slice(0,40).forEach(([k])=>{const m2=/@(\d+:\d+)$/.exec(k);if(m2)want.add(m2[1]);});
  pick(R['FULL profile (boot+settle+run)'].self);pick(R['WARM subtree (warmRun, whole profile)'].total);pick(R['WARM subtree (warmRun, whole profile)'].self);
  for(const p of want){const [l,c]=p.split(':').map(Number);say(`  ${p}  ${THREE[l-1].slice(c-1,c+170).replace(/\s+/g,' ')}`);}}
// ---- stage split: nearest stage function from the leaf up; GL natives (url '' and not "(...)") are counted per stage
const STAGE=[['program',/^three:WebGL(Programs\.acquireProgram|Program\.constructor|Programs\.getParameters|Programs\.getUniforms|Program\.getUniforms)/],
  ['pmrem',/^three:(PMREMGenerator|WebGLCubeUVMaps)/],['texture',/^three:WebGLTextures|^texOne |^texStep /],
  ['buffers(attr/geom upload+bookkeeping)',/^three:WebGL(Attributes|Geometries|Objects)\./],
  ['vao(bindingStates)',/^three:WebGLBindingStates/],
  ['uniforms/material(setProgram)',/^three:WebGL(Renderer\.setProgram|Uniforms|Materials|State\.setMaterial|Renderer\.getProgram)/],
  ['draw(renderBufferDirect)',/^three:WebGLRenderer\.renderBufferDirect/],
  ['per-object matrices(renderObject)',/^three:WebGLRenderer\.renderObject\b/],
  ['traversal/list(projectObject,updateMatrixWorld,sort)',/^three:(WebGLRenderer\.projectObject|Object3D\.updateMatrixWorld|Object3D\.traverse|WebGLRenderList|Frustum)/],
  ['render other(lights,shadow,scene setup)',/^three:(WebGLRenderer\.(render|renderScene|renderObjects)|WebGLShadowMap|WebGLLights|WebGLRenderState)/],
  ['reader.js',/ reader\.js:/]];
const stageCache=new Map();
function stageOf(id){if(stageCache.has(id))return stageCache.get(id);let st='other',gl=false;
  const leaf=byId.get(id).callFrame;if(!leaf.url&&!leaf.functionName.startsWith('('))gl=true;
  outer:for(let x=id;x!==undefined;x=parent.get(x)){const k=key(byId.get(x));for(const [nm,re] of STAGE)if(re.test(k)){st=nm;break outer;}}
  const r=[st,gl];stageCache.set(id,r);return r;}
function split(sel){const m=new Map();let tot=0;
  for(let i=0;i<N;i++){const d=dur[i];if(!d||!sel(i))continue;const id=P.samples[i],nm=byId.get(id).callFrame.functionName;if(nm==='(idle)')continue;
    tot+=d;const [st,gl]=stageOf(id);const e=m.get(st)||{js:0,gl:0,glf:new Map()};if(gl){e.gl+=d;agg(e.glf,nm,d);}else e.js+=d;m.set(st,e);}
  return {m,tot};}
function saysplit(lab,sel,meshesN,tilesN){const {m,tot}=split(sel);say(`\n## STAGE SPLIT: ${lab} (busy ${f1(ms(tot))} ms; columns: JS ms, GL-native ms, total ms/tile, us/mesh; top GL calls)`);
  [...m].sort((a,b)=>(b[1].js+b[1].gl)-(a[1].js+a[1].gl)).forEach(([k,e])=>say(`  ${k.padEnd(52)} js ${f1(ms(e.js)).padStart(7)}  gl ${f1(ms(e.gl)).padStart(6)}  ${f2(ms(e.js+e.gl)/tilesN).padStart(6)} ms/tile  ${f1((e.js+e.gl)/meshesN).padStart(6)} us/mesh  ${[...e.glf].sort((a,b)=>b[1]-a[1]).slice(0,4).map(([a,b])=>a+' '+f1(ms(b))).join(', ')}`));}
const inWarm=i=>inSub(P.samples[i],['warmRun']);
saysplit('WARM subtree, whole profile',inWarm,meshes,tiles);
saySplitOnce();
function saySplitOnce(){
  const oneTime=id=>{const [st]=stageOf(id);return st==='program'||st==='pmrem';};
  saysplit('WARM subtree, whole profile, EXCLUDING first-use program compile and PMREM',i=>inWarm(i)&&!oneTime(P.samples[i]),meshes,tiles);
  saysplit('WARM subtree, RUN window only',i=>inWarm(i)&&ts[i]>=runA&&ts[i]<=runB,meshes,tiles);
  saysplit('MAIN RENDER (frame -> render, outside warm/tex/build), RUN window; per frame below',i=>phaseOf(P.samples[i])==='frame-render'&&ts[i]>=runA&&ts[i]<=runB,meshes,tiles);
  say(`  (run frames ${M.extra.frames}; draw calls per frame p50 ${M.fly.stats.calls.p50}, mean ${M.fly.stats.calls.mean})`);
  // warm episodes: maximal runs of consecutive samples inside warmRun (one episode ~ one warm unit or one warmStep)
  const eps=[];let cur=null;
  for(let i=0;i<N;i++){const w=inWarm(i);if(w){if(!cur)cur={i0:i,t0:ts[i],d:0,prog:0,pmrem:0,glBuf:0,n:0};const d=dur[i];cur.d+=d;cur.n++;const [st,gl]=stageOf(P.samples[i]);
      if(st==='program')cur.prog+=d;else if(st==='pmrem')cur.pmrem+=d;}
    else if(cur&&byId.get(P.samples[i]).callFrame.functionName!=='(garbage collector)'){eps.push(cur);cur=null;}}
  if(cur)eps.push(cur);
  const pg=ms=>((ms-M.profStart)/1000+M.pnow0);
  say(`\n## WARM EPISODES (consecutive warmRun samples; ${eps.length} episodes; sampling ~0.5 ms so short units merge or vanish)`);
  const top=[...eps].sort((a,b)=>b.d-a.d).slice(0,14);
  for(const e of top)say(`  t=${f1(pg(e.t0))} ms (${e.t0>=runA?'run':'boot/settle'}) dur ${f1(ms(e.d))} ms: program ${f1(ms(e.prog))}, pmrem ${f1(ms(e.pmrem))}, rest ${f1(ms(e.d-e.prog-e.pmrem))}`);
  const withProg=eps.filter(e=>e.prog>0),over20=eps.filter(e=>e.d>20000);
  say(`  episodes with program compile: ${withProg.length} (sum ${f1(ms(withProg.reduce((a,e)=>a+e.prog,0)))} ms; per episode ${withProg.map(e=>f1(ms(e.prog))).join(', ')}); episodes > 20 ms: ${over20.length}, of which with program compile ${over20.filter(e=>e.prog>0).length}, with pmrem ${over20.filter(e=>e.pmrem>0).length}`);
  const rest=eps.map(e=>ms(e.d-e.prog-e.pmrem)).sort((a,b)=>a-b);const q=p=>rest[Math.min(rest.length-1,Math.floor(p*rest.length))];
  say(`  episode time without program/pmrem: p50 ${f1(q(0.5))} p90 ${f1(q(0.9))} max ${f1(rest[rest.length-1])} ms`);
}
// ---- final tables: top 15 self (a) warm subtree without first-use compile/PMREM, (b) whole main thread in the run window
{const oneTime=id=>{const [st]=stageOf(id);return st==='program'||st==='pmrem';};
 const a=summarise(i=>inWarm(i)&&!oneTime(P.samples[i]),'warm-steady');
 say(`\n## TOP 15 SELF, WARM subtree without first-use program compile and PMREM (busy ${f1(ms(a.busy))} ms = ${f2(ms(a.busy)/tiles)} ms/tile over ${tiles} tiles, ${f1(a.busy/meshes)} us/mesh; x1.44 for a 98-mesh L2 tile)`);
 say('      ms   %warm  ms/tile  us/mesh  function');
 [...a.self].sort((x,y)=>y[1]-x[1]).slice(0,15).forEach(([k,v])=>say(`  ${f1(ms(v)).padStart(6)}  ${f1(100*v/a.busy).padStart(5)}%  ${f2(ms(v)/tiles).padStart(6)}  ${f1(v/meshes).padStart(6)}  ${k}`));
 const b=summarise(i=>ts[i]>=runA&&ts[i]<=runB,'run');const js=b.busy-b.prog,wall=(runB-runA);
 say(`\n## TOP 15 SELF, whole main thread, RUN window (wall ${f1(ms(wall))} ms; JS+GL busy ${f1(ms(js))} ms = ${f1(100*js/wall)}% of wall; (program) ${f1(ms(b.prog))} ms = ${f1(100*b.prog/wall)}% of wall: the per-frame canvas readback, see notes; per frame = /${M.extra.frames})`);
 say('      ms  %JS-busy  %wall  ms/frame  function');
 [...b.self].filter(([k])=>k!=='(program)').sort((x,y)=>y[1]-x[1]).slice(0,15).forEach(([k,v])=>say(`  ${f1(ms(v)).padStart(6)}  ${f1(100*v/js).padStart(6)}%  ${f1(100*v/wall).padStart(5)}%  ${(ms(v)/M.extra.frames).toFixed(3).padStart(6)}  ${k}`));}
// JSON dump for the notes
fs.writeFileSync(path.join(dir,tag+'.summary.json'),JSON.stringify(Object.fromEntries(Object.entries(R).map(([k,s])=>[k,{busyMs:ms(s.busy),idleMs:ms(s.idle),gcMs:ms(s.gc),programMs:ms(s.prog),
  phases:Object.fromEntries([...s.phase].map(([a,b])=>[a,ms(b)])),self:[...s.self].sort((a,b)=>b[1]-a[1]).slice(0,60).map(([a,b])=>[a,ms(b)]),
  total:[...s.total].sort((a,b)=>b[1]-a[1]).slice(0,80).map(([a,b])=>[a,ms(b)])}]).concat([['meta',{tiles,meshes,levels:ex.levels,query:M.query}]]))));
console.log(out.join('\n'));
