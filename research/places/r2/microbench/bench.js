// R2-3d WebGL2 upload microbenchmark (standalone, no repo imports, no network beyond the local page server).
// Every cell is measured from an idle GL pipeline (gl.finish + 1 px readPixels before t0). Segments per sample (ms):
//   up    main-thread time of the upload call(s) (createBuffer/bufferData/bufferSubData/texImage...)
//   vao   main-thread time of createVertexArray + vertexAttribPointer setup (0 if the cell has none)
//   draw  main-thread time of the first draw(s) that use the new data (0 if none)
//   ret   up+vao+draw: what the JS main thread pays before it can return to the frame loop
//   fin   t0 -> return of gl.finish() (GPU process + GPU done with everything issued)
//   rp    t0 -> return of a 1 px readPixels after the finish (sanity: finish really waited if rp-fin is ~ a round trip)
//   rd    main-thread time of drawing the same thing again (warm draw, for first-use overhead = draw - rd)
//   rdfin rd start -> return of a 1 px readPixels after the warm draw (true sync)
//   NOTE: gl.finish() returned without waiting in this Chrome (fin ~= ret in the smoke run): rp is the real 'GPU done' time
//   maxcall  longest single upload call inside the cell
//   prep  (bitmap cells only) wall time of await createImageBitmap(blob) before t0 (decode is off the main thread)
// Cells run in a seeded shuffled order every round (interleaved); WARM rounds are discarded.
'use strict';
const Q=new URLSearchParams(location.search);
const ROUNDS=+(Q.get('rounds')||40),WARM=+(Q.get('warm')||3),SEED=+(Q.get('seed')||1),ONLY=Q.get('only')?new RegExp(Q.get('only')):null;
const TAG=Q.get('tag')||'run';
const ST=window.__mb={phase:'init',round:0,rounds:ROUNDS,warm:WARM,cell:'',error:null,done:false,posted:false};
const logEl=document.getElementById('log');const log=s=>{logEl.textContent+=s+'\n';};
function rng(seed){let s=(seed>>>0)||1;return()=>{s^=s<<13;s>>>=0;s^=s>>>17;s^=s<<5;s>>>=0;return s/4294967296;};}
const R=rng(SEED*2654435761);
const cv=document.getElementById('c');
const gl=cv.getContext('webgl2',{antialias:false,depth:false,stencil:false,alpha:false,preserveDrawingBuffer:false,powerPreference:'high-performance'});
const TRACE=[];const chk=l=>TRACE.push(l+':'+(gl?gl.isContextLost():'nogl'));chk('ctx');
const now=()=>performance.now();
cv.addEventListener('webglcontextlost',e=>{ST.lost=(ST.lost||[]).concat([ST.cell+' @'+ST.round]);log('CONTEXT LOST in '+ST.cell);});
const PX=new Uint8Array(4);
function idle(){gl.finish();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);}
const MB=1e6;

// ---------- shaders ----------
function prog(vs,fs){const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const sh=gl.createShader(t);
  gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(sh));gl.attachShader(p,sh);}
  gl.bindAttribLocation(p,0,'a0');gl.bindAttribLocation(p,1,'a1');gl.bindAttribLocation(p,2,'a2');gl.bindAttribLocation(p,3,'a3');
  gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(p));return p;}
const FS1='#version 300 es\nprecision mediump float;out vec4 o;void main(){o=vec4(1.0);}';
// vertices collapse to ~0: every vertex is fetched and shaded, (almost) no fragments are produced
const P_BUF=prog('#version 300 es\nin vec4 a0;void main(){gl_Position=vec4(a0.xyz*1e-20+vec3(a0.w*1e-20),1.0);gl_PointSize=1.0;}',FS1);
const P_TILE=prog('#version 300 es\nin vec4 a0;in vec4 a1;in vec2 a2;in vec2 a3;void main(){gl_Position=vec4((a0.xyz+a1.xyz+vec3(a2+a3,0.0))*1e-20,1.0);}',FS1);
const P_TEX=prog('#version 300 es\nout vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.0-1.0,0.0,1.0);}',
  '#version 300 es\nprecision mediump float;uniform sampler2D t;in vec2 uv;out vec4 o;void main(){o=texture(t,uv*0.7+0.1);}');
chk('progs');
gl.useProgram(P_TEX);gl.uniform1i(gl.getUniformLocation(P_TEX,'t'),0);
chk('uniform');
const VAO_EMPTY=gl.createVertexArray();const VAO_UP=gl.createVertexArray(); // VAO_UP is bound while uploading ELEMENT_ARRAY data

// ---------- source data (built once, outside all timings) ----------
const PAT_BYTES=8*1024*1024;
const PATF=new Float32Array(PAT_BYTES/4);for(let i=0;i<PATF.length;i++)PATF[i]=((i*2654435761)>>>0)/4294967296;
chk('patf');
const PATH=new Uint16Array(PAT_BYTES/2);for(let i=0;i<PATH.length;i++)PATH[i]=0x3000|(i*40503&0x3ff); // valid finite halfs
const PATB=new Uint8Array(PAT_BYTES);for(let i=0;i<PATB.length;i++)PATB[i]=(i*167+(i>>>9))&255;
const IDX16=new Uint16Array(4*1024*1024);for(let i=0;i<IDX16.length;i++)IDX16[i]=i&0xffff;
const IDX32=new Uint32Array(2*1024*1024);for(let i=0;i<IDX32.length;i++)IDX32[i]=i&0xffff;
const RGBA=new Uint8Array(1024*1024*4);for(let i=0;i<RGBA.length;i++)RGBA[i]=(i*31+(i>>>12)*7)&255;
const fview=(bytes)=>new Uint8Array(PATF.buffer,0,bytes);
const SIZES=[['16K',16384],['64K',65536],['256K',262144],['512K',524288],['1M',1048576],['1.7M',1700000],['3.6M',3600000]];

// ---------- persistent pools (allocated once; ring offsets aligned to 256) ----------
const POOL_V_BYTES=64*1024*1024,POOL_I_BYTES=16*1024*1024;
function mkPool(target,bytes,usage){const b=gl.createBuffer();if(target===gl.ELEMENT_ARRAY_BUFFER)gl.bindVertexArray(VAO_UP);
  gl.bindBuffer(target,b);gl.bufferData(target,bytes,usage);gl.bindVertexArray(null);return{b,target,bytes,off:0};}
const POOLS={vDYN:mkPool(gl.ARRAY_BUFFER,POOL_V_BYTES,gl.DYNAMIC_DRAW),vSTA:mkPool(gl.ARRAY_BUFFER,POOL_V_BYTES,gl.STATIC_DRAW),
  iDYN:mkPool(gl.ELEMENT_ARRAY_BUFFER,POOL_I_BYTES,gl.DYNAMIC_DRAW)};
chk('pools');
function ring(p,bytes){if(p.off+bytes>p.bytes)p.off=0;const o=p.off;p.off=Math.ceil((o+bytes)/256)*256;return o;}
// touch the pools once with a draw so their first-ever use is not inside a sample
function warmPools(){gl.useProgram(P_BUF);const v=gl.createVertexArray();gl.bindVertexArray(v);gl.bindBuffer(gl.ARRAY_BUFFER,POOLS.vDYN.b);
  gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,4,gl.FLOAT,false,16,0);gl.drawArrays(gl.TRIANGLES,0,3);
  gl.bindBuffer(gl.ARRAY_BUFFER,POOLS.vSTA.b);gl.vertexAttribPointer(0,4,gl.FLOAT,false,16,0);gl.drawArrays(gl.TRIANGLES,0,3);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,POOLS.iDYN.b);gl.drawElements(gl.TRIANGLES,3,gl.UNSIGNED_SHORT,0);gl.bindVertexArray(null);gl.deleteVertexArray(v);idle();}

// ---------- generic buffer cells (1)(2)(3) ----------
const USAGE={STATIC:gl.STATIC_DRAW,DYNAMIC:gl.DYNAMIC_DRAW,STREAM:gl.STREAM_DRAW};
function bufCell(mode,usageName,lab,size,draw){
  return{name:`buf/${mode}/${usageName}/${lab}/${draw?'draw':'up'}`,group:mode==='fresh'?'buf-fresh':'buf-pool',bytes:size,run(){
    const nv=Math.floor(size/16/3)*3,view=fview(size);let b=null,vao=null,off=0;const pool=mode==='pool'?POOLS[usageName==='STATIC'?'vSTA':'vDYN']:null;
    if(pool)off=ring(pool,size);gl.useProgram(P_BUF);gl.bindVertexArray(null);idle();
    const t0=now();
    if(pool){gl.bindBuffer(gl.ARRAY_BUFFER,pool.b);gl.bufferSubData(gl.ARRAY_BUFFER,off,view);}
    else{b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,view,USAGE[usageName]);}
    const t1=now();let t2=t1,t3=t1;
    if(draw){vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,4,gl.FLOAT,false,16,off);t2=now();
      gl.drawArrays(gl.TRIANGLES,0,nv);t3=now();}
    gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
    let rd=0,rdfin=0;if(draw){const a=now();gl.drawArrays(gl.TRIANGLES,0,nv);const c=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const d=now();rd=c-a;rdfin=d-a;}
    gl.bindVertexArray(null);if(vao)gl.deleteVertexArray(vao);if(b)gl.deleteBuffer(b);
    return{up:t1-t0,vao:t2-t1,draw:t3-t2,ret:t3-t0,fin:t4-t0,rp:t5-t0,rd,rdfin,maxcall:t1-t0};}};}

// ---------- (5) index upload ----------
const VB65=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,VB65);gl.bufferData(gl.ARRAY_BUFFER,fview(65536*16),gl.STATIC_DRAW);
chk('vb65');
function idxCell(type,lab,size){return{name:`idx/${type}/${lab}/draw`,group:'idx',bytes:size,run(){
  const u16=type==='u16',cnt=Math.floor(size/(u16?2:4)/3)*3,src=u16?new Uint16Array(IDX16.buffer,0,size/2):new Uint32Array(IDX32.buffer,0,size/4);
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,VB65);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,4,gl.FLOAT,false,16,0);
  gl.useProgram(P_BUF);idle();
  const t0=now();const b=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,src,gl.STATIC_DRAW);const t1=now();
  gl.drawElements(gl.TRIANGLES,cnt,u16?gl.UNSIGNED_SHORT:gl.UNSIGNED_INT,0);const t3=now();
  gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
  const a=now();gl.drawElements(gl.TRIANGLES,cnt,u16?gl.UNSIGNED_SHORT:gl.UNSIGNED_INT,0);const c=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const d=now();
  gl.bindVertexArray(null);gl.deleteVertexArray(vao);gl.deleteBuffer(b);
  return{up:t1-t0,vao:0,draw:t3-t1,ret:t3-t0,fin:t4-t0,rp:t5-t0,rd:c-a,rdfin:d-a,maxcall:t1-t0};}};}

// ---------- vertex formats (tile + VAO cells) ----------
// attr: [location, components, GL type, normalized, bytes per vertex, pattern]
const T={F:gl.FLOAT,H:gl.HALF_FLOAT,US:gl.UNSIGNED_SHORT,B:gl.BYTE};
const FMTS={
  q16:[[0,4,T.US,false,8,'B'],[1,4,T.B,true,4,'B'],[2,2,T.H,false,4,'H']],   // today's reader format (pos u16x4, nrm i8x4n, uv half2)
  q20:[[0,4,T.US,false,8,'B'],[1,4,T.B,true,4,'B'],[2,2,T.F,false,8,'F']],   // same with float uv
  pf20:[[0,3,T.F,false,12,'F'],[1,4,T.B,true,4,'B'],[2,2,T.H,false,4,'H']],  // float pos instead of u16x4
  f32:[[0,3,T.F,false,12,'F'],[1,3,T.F,false,12,'F'],[2,2,T.F,false,8,'F']], // all float32 (32 B/v)
  h3:[[0,3,T.F,false,12,'F'],[1,3,T.H,false,6,'H'],[2,2,T.H,false,4,'H']],   // half x3 normal (6 B stride, not 4-aligned)
};
const UV2=[3,2,T.F,false,8,'F'];
const PATS={F:PATF,H:PATH,B:PATB};
const patView=(p,bytes)=>new Uint8Array(PATS[p].buffer,0,bytes);

// ---------- (6) simulated L2 tile ----------
// 98 meshes, 3.28 MB in the q16 format, 430 buffers when uploaded one buffer per attribute/index:
// 98 x (pos,nrm,uv,idx) = 392 + 38 meshes with a 5th, unshared float uv2 = 430 (modelling assumption, see README).
const TILE_MESHES=98,TILE_BYTES=3.28e6,N_UV2=38,N_CHUNKS=20;
const MESHES=(()=>{const r=rng(7);const w=[];for(let i=0;i<TILE_MESHES;i++){const g=Math.sqrt(-2*Math.log(r()+1e-9))*Math.cos(2*Math.PI*r());w.push(Math.exp(1.3*g));}
  const uv2=new Set();while(uv2.size<N_UV2)uv2.add(Math.floor(r()*TILE_MESHES));
  const per=(i,nv)=>nv*16+(uv2.has(i)?nv*8:0)+Math.ceil(nv*1.5/3)*3*2;
  let lo=1,hi=1e6;for(let it=0;it<60;it++){const k=(lo+hi)/2;let s=0;w.forEach((x,i)=>{s+=per(i,Math.min(60000,Math.max(24,Math.round(x*k))));});if(s>TILE_BYTES)hi=k;else lo=k;}
  return w.map((x,i)=>{const nv=Math.min(60000,Math.max(24,Math.round(x*lo)));return{nv,ni:Math.ceil(nv*1.5/3)*3,uv2:uv2.has(i)};});})();
const meshAttrs=(fmt,m)=>m.uv2?FMTS[fmt].concat([UV2]):FMTS[fmt];
const MESH_IDX=MESHES.map(m=>{const a=new Uint16Array(m.ni);for(let i=0;i<m.ni;i++)a[i]=(i*7)%m.nv;return a;});
function tileBytes(fmt){let s=0;MESHES.forEach((m,i)=>{for(const a of meshAttrs(fmt,m))s+=m.nv*a[4];s+=m.ni*2;});return s;}
// chunk groups by cumulative q16 bytes
const GROUPS=(n)=>{const tot=tileBytes('q16');const g=[];let cur=[],acc=0,k=1;MESHES.forEach((m,i)=>{cur.push(i);
  acc+=meshAttrs('q16',m).reduce((s,a)=>s+m.nv*a[4],0)+m.ni*2;if(acc>=tot*k/n&&g.length<n-1){g.push(cur);cur=[];k++;}});if(cur.length)g.push(cur);return g;};
// a packed layout: per chunk one vertex blob (attribute sections, 4-aligned) + one index blob
function packLayout(fmt,groups){return groups.map(ids=>{let vo=0;const place=[];
  const sec={};for(const i of ids)for(const a of meshAttrs(fmt,MESHES[i])){vo=Math.ceil(vo/4)*4;(sec[i]=sec[i]||[]).push([a,vo]);vo+=MESHES[i].nv*a[4];}
  const vb=new Uint8Array(Math.ceil(vo/4)*4);for(const i of ids)for(const[a,o]of sec[i])vb.set(patView(a[5],MESHES[i].nv*a[4]),o);
  let io=0;const ioff={};for(const i of ids){io=Math.ceil(io/4)*4;ioff[i]=io;io+=MESHES[i].ni*2;}
  const ib=new Uint8Array(Math.ceil(io/4)*4);for(const i of ids)ib.set(new Uint8Array(MESH_IDX[i].buffer),ioff[i]);
  return{ids,vb,ib,sec,ioff};});}
const LAYOUT={};
for(const f of Object.keys(FMTS))LAYOUT['chunk20/'+f]=packLayout(f,GROUPS(N_CHUNKS));
LAYOUT['giant/q16']=packLayout('q16',[MESHES.map((_,i)=>i)]);
chk('layout');

function buildVaos(list){ // list: [{mesh, attrs:[[a,buf,off]], ib, ioff}]
  const v=[];for(const d of list){const o=gl.createVertexArray();gl.bindVertexArray(o);
    for(const[a,b,off]of d.attrs){gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.enableVertexAttribArray(a[0]);gl.vertexAttribPointer(a[0],a[1],a[2],a[3],0,off);}
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,d.ib);v.push(o);}gl.bindVertexArray(null);return v;}
function drawAll(list,vaos){for(let k=0;k<list.length;k++){gl.bindVertexArray(vaos[k]);gl.drawElements(gl.TRIANGLES,list[k].ni,gl.UNSIGNED_SHORT,list[k].ioff);}gl.bindVertexArray(null);}

// burst>1: the same tile is uploaded+drawn `burst` times back to back with no sync (tests command/transfer-buffer back-pressure)
function tileCell(variant,fmt,burst=1){const lay=variant==='sep'?null:LAYOUT[(variant==='giant'||variant==='pool2'||variant==='pool256'?'giant/':'chunk20/')+fmt];
  const bytes=tileBytes(fmt)*burst;
  return{name:`tile/${variant}/${fmt}`+(burst>1?`/burst${burst}`:''),group:burst>1?'burst':'tile',bytes,run(){
    gl.useProgram(P_TILE);gl.bindVertexArray(null);
    const made=[],allL=[],allV=[];let calls=0,maxc=0,sUp=0,sVao=0,sDraw=0,tmax=0;const PV=POOLS.vDYN,PI=POOLS.iDYN;
    const rings=[];for(let k=0;k<burst;k++)if(variant.startsWith('pool'))rings.push([ring(PV,lay.reduce((s,c)=>s+c.vb.byteLength+256,0)),ring(PI,lay.reduce((s,c)=>s+c.ib.byteLength+256,0))]);
    const up=(fn)=>{const a=now();fn();const d=now()-a;if(d>maxc)maxc=d;calls++;};
    idle();
    const t0=now();
    for(let k=0;k<burst;k++){const list=[];const tk=now();gl.bindVertexArray(VAO_UP);
    if(variant==='sep'){
      MESHES.forEach((m,i)=>{const attrs=[];for(const a of meshAttrs(fmt,m)){let b;up(()=>{b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,patView(a[5],m.nv*a[4]),gl.STATIC_DRAW);});made.push(b);attrs.push([a,b,0]);}
        let ib;up(()=>{ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,MESH_IDX[i],gl.STATIC_DRAW);});made.push(ib);
        list.push({attrs,ib,ioff:0,ni:m.ni});});
    }else if(variant==='chunk'||variant==='giant'){
      for(const c of lay){let vb,ib;up(()=>{vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,c.vb,gl.STATIC_DRAW);});
        up(()=>{ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,c.ib,gl.STATIC_DRAW);});made.push(vb,ib);
        for(const i of c.ids)list.push({attrs:c.sec[i].map(([a,o])=>[a,vb,o]),ib,ioff:c.ioff[i],ni:MESHES[i].ni});}
    }else{ // pool2 (giant blob, 2 subData), pool40 (20 chunks, 40 subData), pool256 (giant blob in <=256 KiB subData pieces)
      let[vo,io]=rings[k];const piece=variant==='pool256'?262144:Infinity;
      for(const c of lay){vo=Math.ceil(vo/256)*256;io=Math.ceil(io/256)*256;
        for(let s=0;s<c.vb.byteLength;s+=piece){const n=Math.min(piece,c.vb.byteLength-s);up(()=>{gl.bindBuffer(gl.ARRAY_BUFFER,PV.b);gl.bufferSubData(gl.ARRAY_BUFFER,vo+s,c.vb,s,n);});}
        for(let s=0;s<c.ib.byteLength;s+=piece){const n=Math.min(piece,c.ib.byteLength-s);up(()=>{gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,PI.b);gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER,io+s,c.ib,s,n);});}
        for(const i of c.ids)list.push({attrs:c.sec[i].map(([a,o])=>[a,PV.b,vo+o]),ib:PI.b,ioff:io+c.ioff[i],ni:MESHES[i].ni});
        vo+=c.vb.byteLength;io+=c.ib.byteLength;}
    }
    gl.bindVertexArray(null);const t1=now();
    const vaos=buildVaos(list);const t2=now();
    drawAll(list,vaos);const t3=now();
    sUp+=t1-tk;sVao+=t2-t1;sDraw+=t3-t2;tmax=Math.max(tmax,t3-tk);allL.push(list);allV.push(vaos);}
    const t3=now();
    gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
    const a=now();for(let k=0;k<burst;k++)drawAll(allL[k],allV[k]);const c=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const d=now();
    for(const vs of allV)for(const v of vs)gl.deleteVertexArray(v);for(const b of made)gl.deleteBuffer(b);
    return{up:sUp,vao:sVao,draw:sDraw,ret:t3-t0,fin:t4-t0,rp:t5-t0,rd:c-a,rdfin:d-a,maxcall:maxc,calls,tilemax:tmax};}};}

// ---------- (4) VAO cost vs count, shared vs per-geometry buffers ----------
const VG_NV=1000,VG_NI=1500;const VG_IDX=new Uint16Array(VG_NI);for(let i=0;i<VG_NI;i++)VG_IDX[i]=(i*7)%VG_NV;
function vaoCell(k,shared){return{name:`vao/${shared?'shared':'pergeo'}/${k}`,group:'vao',bytes:k*(VG_NV*16+VG_NI*2),run(){
  gl.useProgram(P_TILE);const made=[];const list=[];const F=FMTS.q16;gl.bindVertexArray(VAO_UP);
  if(shared){const vb=gl.createBuffer(),ib=gl.createBuffer();made.push(vb,ib);let vo=0;const offs=[];
    gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,k*VG_NV*16,gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,k*VG_NI*2,gl.STATIC_DRAW);
    for(let g=0;g<k;g++){const attrs=[];for(const a of F){gl.bufferSubData(gl.ARRAY_BUFFER,vo,patView(a[5],VG_NV*a[4]));attrs.push([a,vb,vo]);vo+=VG_NV*a[4];}
      gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER,g*VG_NI*2,VG_IDX);list.push({attrs,ib,ioff:g*VG_NI*2,ni:VG_NI});}}
  else{for(let g=0;g<k;g++){const attrs=[];for(const a of F){const b=gl.createBuffer();made.push(b);gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,patView(a[5],VG_NV*a[4]),gl.STATIC_DRAW);attrs.push([a,b,0]);}
      const ib=gl.createBuffer();made.push(ib);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,VG_IDX,gl.STATIC_DRAW);list.push({attrs,ib,ioff:0,ni:VG_NI});}}
  gl.bindVertexArray(null);
  // make the buffers GPU-resident and used once (through a throwaway VAO set) so the sample isolates VAO creation + first draw through a NEW VAO
  {const pre=buildVaos(list);drawAll(list,pre);for(const v of pre)gl.deleteVertexArray(v);}
  idle();
  const t0=now();const vaos=buildVaos(list);const t2=now();drawAll(list,vaos);const t3=now();
  gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
  const a=now();drawAll(list,vaos);const c=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const d=now();
  for(const v of vaos)gl.deleteVertexArray(v);for(const b of made)gl.deleteBuffer(b);
  return{up:0,vao:t2-t0,draw:t3-t2,ret:t3-t0,fin:t4-t0,rp:t5-t0,rd:c-a,rdfin:d-a,maxcall:0};}};}

// ---------- (7) textures ----------
const S3TC=gl.getExtension('WEBGL_compressed_texture_s3tc');
chk('s3tc');
const mipBytes=(blk)=>{const o=[];for(let l=0;l<11;l++){const w=Math.max(1,1024>>l),b=Math.ceil(w/4);o.push(b*b*blk);}return o;};
const DXT={dxt1:{fmt:S3TC&&S3TC.COMPRESSED_RGB_S3TC_DXT1_EXT,lv:mipBytes(8)},dxt5:{fmt:S3TC&&S3TC.COMPRESSED_RGBA_S3TC_DXT5_EXT,lv:mipBytes(16)}};
let JPEG=null;
async function makeJpeg(){const oc=new OffscreenCanvas(1024,1024);const c=oc.getContext('2d');const id=new ImageData(1024,1024);
  for(let y=0;y<1024;y++)for(let x=0;x<1024;x++){const i=(y*1024+x)*4;id.data[i]=x>>2;id.data[i+1]=y>>2;id.data[i+2]=((x*y)>>6)&255;id.data[i+3]=255;
    if(((x>>3)+(y>>3))&1){id.data[i]^=RGBA[i]&63;id.data[i+1]^=RGBA[i+1]&63;}}
  c.putImageData(id,0,0);JPEG=await oc.convertToBlob({type:'image/jpeg',quality:0.9});}
function texCell(kind,burst=1){const bytes=burst*{rgba:4194304,rgba_mip:4194304,store_mip:4194304,bmp_mip:4194304,bmp_store_mip:4194304,
    dxt1:DXT.dxt1.lv.reduce((a,b)=>a+b,0),dxt5:DXT.dxt5.lv.reduce((a,b)=>a+b,0)}[kind];
  return{name:`tex/${kind}`+(burst>1?`/burst${burst}`:''),group:burst>1?'burst':'tex',bytes,async run(){
    const bmps=[];let prep=0;if(kind.startsWith('bmp')){const a=now();for(let k=0;k<burst;k++)bmps.push(await createImageBitmap(JPEG,{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'default'}));prep=now()-a;}
    gl.useProgram(P_TEX);gl.bindVertexArray(VAO_EMPTY);gl.activeTexture(gl.TEXTURE0);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE);
    const mip=kind!=='rgba',texs=[];let sUp=0,sMip=0,sDraw=0,tmax=0;
    idle();
    const t0=now();
    for(let k=0;k<burst;k++){const tk=now();const t=gl.createTexture();texs.push(t);gl.bindTexture(gl.TEXTURE_2D,t);const bmp=bmps[k];
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,mip?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    if(kind==='rgba'||kind==='rgba_mip')gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,1024,1024,0,gl.RGBA,gl.UNSIGNED_BYTE,RGBA);
    else if(kind==='store_mip'){gl.texStorage2D(gl.TEXTURE_2D,11,gl.RGBA8,1024,1024);gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,1024,1024,gl.RGBA,gl.UNSIGNED_BYTE,RGBA);}
    else if(kind==='bmp_mip')gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,bmp);
    else if(kind==='bmp_store_mip'){gl.texStorage2D(gl.TEXTURE_2D,11,gl.RGBA8,1024,1024);gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,gl.RGBA,gl.UNSIGNED_BYTE,bmp);}
    else{const d=DXT[kind];gl.texStorage2D(gl.TEXTURE_2D,11,d.fmt,1024,1024);
      d.lv.forEach((n,l)=>{const w=Math.max(1,1024>>l);gl.compressedTexSubImage2D(gl.TEXTURE_2D,l,0,0,w,w,d.fmt,new Uint8Array(PATB.buffer,0,n));});}
    const t1=now();
    if(kind==='rgba_mip'||kind==='store_mip'||kind==='bmp_mip'||kind==='bmp_store_mip')gl.generateMipmap(gl.TEXTURE_2D);
    const t2=now();gl.drawArrays(gl.TRIANGLES,0,3);const t3=now();sUp+=t1-tk;sMip+=t2-t1;sDraw+=t3-t2;tmax=Math.max(tmax,t3-tk);}
    const t3=now();
    gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
    const a=now();for(const t of texs){gl.bindTexture(gl.TEXTURE_2D,t);gl.drawArrays(gl.TRIANGLES,0,3);}const c=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const d=now();
    gl.bindTexture(gl.TEXTURE_2D,null);for(const t of texs)gl.deleteTexture(t);gl.bindVertexArray(null);for(const b of bmps)b.close();
    return{up:sUp,vao:sMip /* = generateMipmap here */,draw:sDraw,ret:t3-t0,fin:t4-t0,rp:t5-t0,rd:c-a,rdfin:d-a,maxcall:sUp/burst,prep,tilemax:tmax};}};}

// null cell: cost of the sync itself from idle
const nullCell={name:'null/sync',group:'null',bytes:0,run(){idle();const t0=now();gl.finish();const t4=now();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,PX);const t5=now();
  return{up:0,vao:0,draw:0,ret:0,fin:t4-t0,rp:t5-t0,rd:0,rdfin:0,maxcall:0};}};

// ---------- cell list ----------
function cells(){const c=[nullCell];
  for(const[lab,sz]of SIZES){for(const draw of[false,true]){c.push(bufCell('fresh','STATIC',lab,sz,draw));c.push(bufCell('pool','DYNAMIC',lab,sz,draw));}
    c.push(bufCell('fresh','DYNAMIC',lab,sz,true));c.push(bufCell('fresh','STREAM',lab,sz,true));}
  for(const lab of['256K','1M','3.6M'])c.push(bufCell('pool','STATIC',lab,SIZES.find(s=>s[0]===lab)[1],true));
  for(const k of[1,10,30,100])for(const sh of[true,false])c.push(vaoCell(k,sh));
  for(const[lab,sz]of[['256K',262144],['1M',1048576],['3.6M',3600000]])for(const ty of['u16','u32'])c.push(idxCell(ty,lab,sz));
  for(const v of['sep','chunk','giant','pool2','pool40','pool256'])c.push(tileCell(v,'q16'));
  for(const f of['q20','pf20','f32','h3'])c.push(tileCell('chunk',f));
  for(const v of['sep','chunk','giant','pool2'])c.push(tileCell(v,'q16',4));c.push(tileCell('giant','q16',8));
  c.push(texCell('rgba_mip',4));c.push(texCell('bmp_store_mip',4));c.push(texCell('dxt1',4));
  for(const k of['rgba','rgba_mip','store_mip','bmp_mip','bmp_store_mip'])c.push(texCell(k));
  if(S3TC)for(const k of['dxt1','dxt5'])c.push(texCell(k));
  return ONLY?c.filter(x=>ONLY.test(x.name)):c;}

function nowRes(){let m=Infinity,a=performance.now();for(let i=0;i<200000;i++){const b=performance.now();if(b>a){m=Math.min(m,b-a);a=b;}}return m;}
function meta(){const x=gl.getExtension('WEBGL_debug_renderer_info');
  return{renderer:x?gl.getParameter(x.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),vendor:x?gl.getParameter(x.UNMASKED_VENDOR_WEBGL):gl.getParameter(gl.VENDOR),
    ua:navigator.userAgent,crossOriginIsolated:self.crossOriginIsolated,nowResMs:nowRes(),dpr:devicePixelRatio,canvas:[cv.width,cv.height],
    s3tc:!!S3TC,timerQuery:!!gl.getExtension('EXT_disjoint_timer_query_webgl2'),hw:navigator.hardwareConcurrency,
    tile:{meshes:TILE_MESHES,bytes_q16:tileBytes('q16'),bytes:Object.fromEntries(Object.keys(FMTS).map(f=>[f,tileBytes(f)])),
      buffers_sep:MESHES.reduce((s,m)=>s+(m.uv2?5:4),0),chunks:N_CHUNKS,maxNv:Math.max(...MESHES.map(m=>m.nv)),minNv:Math.min(...MESHES.map(m=>m.nv)),
      totalNv:MESHES.reduce((s,m)=>s+m.nv,0)},rounds:ROUNDS,warm:WARM,seed:SEED,tag:TAG};}

const yieldT=(ms)=>new Promise(r=>setTimeout(r,ms));
async function main(){
  try{
    if(!gl)throw new Error('NO WEBGL2');
    await yieldT(300);chk('idle0');if(gl.isContextLost())throw new Error('lost before jpeg '+TRACE.join(' '));
    await makeJpeg();if(gl.isContextLost())throw new Error('lost after jpeg '+TRACE.join(' '));warmPools();if(gl.isContextLost()||gl.getError())throw new Error('lost/error after warmPools');
    const M=meta();log(JSON.stringify(M));ST.meta=M;
    const list=cells();ST.ncells=list.length;
    const out={};for(const c of list)out[c.name]={group:c.group,bytes:c.bytes,s:{}};
    const t00=Date.now();
    for(let r=0;r<WARM+ROUNDS;r++){
      ST.round=r;ST.phase=r<WARM?'warm':'measure';
      const order=list.slice();for(let i=order.length-1;i>0;i--){const j=Math.floor(R()*(i+1));[order[i],order[j]]=[order[j],order[i]];}
      for(const c of order){ST.cell=c.name;const v=await c.run();
        if(r>=WARM){const o=out[c.name].s;for(const k in v)(o[k]=o[k]||[]).push(+v[k].toFixed(4));}
        const e=gl.getError();if(e)throw new Error('GL error '+e+' in '+c.name+(gl.isContextLost()?' (context lost; first loss in '+(ST.lost||[]).join(',')+')':''));
        await yieldT(0);}
      await yieldT(20);}
    M.wallS=(Date.now()-t00)/1000;ST.phase='post';
    const body=JSON.stringify({meta:M,cells:out});ST.bytes=body.length;
    const res=await fetch('/result?tag='+encodeURIComponent(TAG),{method:'POST',body});ST.posted=res.ok;ST.phase='done';
  }catch(e){ST.error=String(e&&e.stack||e);log('ERROR '+ST.error);}
  ST.done=true;}
main();
