// DEDUCED — R2-56 §3.2. node r24e0_shift.mjs <pinned r24d child> [output.json]
// Fixed before the first comparison. Level metres (east, north, up), Z up.
import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync,renameSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {brotliDecompressSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {checkFrame} from '../../../../compiler/instr/js/frame_check.mjs';

const width=2541,height=1055,focal=height/(2*Math.tan(Math.PI/8));
const cameras=[
  ['F1','Street 7',[-14.796738286,-80.579883571,4.038208],[-18.791243768,-80.789468765,4.038208],4],
  ['F2','Street 7',[-18.304006294,-76.819254709,4.038208],[-18.791243768,-80.789468765,4.038208],4],
  ['F3','Street 2',[180.202665558,219.355276707,7.378893],[179.899917561,224.346102656,7.378893],5],
  ['F4','Street 2',[185.74,215.45,7.381209],[175.726,215.054,5.736333333]],
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x];
const unit=a=>a.map(x=>x/Math.hypot(...a));
function camera([id,start,eye,target,d=Math.hypot(...sub(target,eye))]){
  const forward=unit(sub(target,eye)),right=unit(cross(forward,[0,0,1])),up=cross(right,forward);
  function project(p){
    const v=sub(p,eye),z=dot(v,forward);
    return [focal*dot(v,right)/z,focal*dot(v,up)/z,z];
  }
  return {id,start,eye,target,d,project,facade:stats(),geometry:stats()};
}
const comparisons=['classicSource','bakeSource','classicBake'];
function stats(){
  return {pixels:[[],[],[]],peakDepthM:[],peak:[-1,-1,-1],maxTexels:[0,0,0],normalBytes:0,changedBytes:0,
    texturedTriangles:0,singular:0,paintVertices:0,depthMaxPxAt4m:[0,0,0]};
}
function sample(cam,s,points){
  const [x,y,z]=cam.project(points[0]);
  if(z<.5||z>9000||Math.abs(x)>width/2||Math.abs(y)>height/2)return false;
  const [a,b]=cam.project(points[1]),[c,d]=cam.project(points[2]);
  const shifts=[Math.hypot(x-a,y-b),Math.hypot(x-c,y-d),Math.hypot(a-c,b-d)];
  shifts.forEach((v,i)=>{
    assert(Number.isFinite(v));
    if(v>s.peak[i]){s.peak[i]=v;s.peakDepthM[i]=z;}
    s.pixels[i].push(v);
    s.depthMaxPxAt4m[i]=Math.max(s.depthMaxPxAt4m[i],v*z/4);
  });
  return true;
}
function finish(s,d){
  const {pixels,peak,peakDepthM,maxTexels,depthMaxPxAt4m,...out}=s;
  out.vertices=pixels[0].length;
  assert(out.vertices,'empty class');
  for(const [i,key] of comparisons.entries()){
    const a=pixels[i].sort((a,b)=>a-b),rank=p=>a[Math.ceil(p*a.length)-1];
    const r=out[key]={max:rank(1),peakDepthM:peakDepthM[i],p99:rank(.99),p50:rank(.5),maxTexels:maxTexels[i],depthMaxPxAt4m:depthMaxPxAt4m[i]};
    if(i){
      r.limit=1.1*4/d*i;
      r.pass=r.max<=r.limit;
      r.depthPass=r.depthMaxPxAt4m<=1.1*i;
    }
  }
  out.pass=out.bakeSource.pass&&out.classicBake.pass;
  return out;
}
// Rows of the left inverse of the two source edges. Compose with UV edges,
// then apply to each displacement. The affine norm peaks at a corner.
function jacobian(points,uv,maps,mm=false){
  // GEO2 is integral millimetres. Form the cross product in those exact units
  // so collinear points stay singular after adding the tile origin.
  if(mm)points=points.map(p=>p.map(x=>Math.round(x*1000)));
  const e=sub(points[1],points[0]),f=sub(points[2],points[0]),n=cross(e,f),det=dot(n,n);
  if(!det)return null;
  const r=cross(f,n),s=cross(n,e);
  return delta=>{
    const scale=(mm?1000:1)/det,a=dot(r,delta)*scale,b=dot(s,delta)*scale;
    const u=a*(uv[2]-uv[0])+b*(uv[4]-uv[0]),v=a*(uv[3]-uv[1])+b*(uv[5]-uv[1]);
    const shift=Math.max(...maps.map(([w,h])=>Math.hypot(w*u,h*v)));
    assert(Number.isFinite(shift));
    return shift;
  };
}
function fixture(mm){
  const cam=camera(['fixture','',[0,0,0],[0,4,0],4]),p=cam.target;
  sample(cam,cam.facade,[p,p,[mm/1000,4,0]]);
  return finish(cam.facade,4);
}
if(process.argv[2]==='--shifted'){
  const result=fixture(10);
  console.log(JSON.stringify(result));
  process.exit(result.pass?0:1);
}
assert.equal(jacobian([[0,0,0],[.1,.3,0],[.3,.9,0]],[],[],true),null);
assert(fixture(0).pass);
assert(!fixture(5).bakeSource.pass&&fixture(5).classicBake.pass);
assert(!fixture(10).classicBake.pass);
assert.equal(jacobian([[0,0,0],[2,0,0],[1,1,0]],[0,0,1,0,0,1],[[512,128]])([1,1,9]),128);

const base=pathToFileURL(resolve(process.argv[2])+'/');
const file=name=>read(new URL(name,base));
const pins=read(new URL('r24d-site.sha256',import.meta.url),'utf8').trim().split(/\r?\n/);
for(const line of pins){
  const [hash,name]=line.split('  r24d/');
  assert.equal(createHash('sha256').update(file(name)).digest('hex'),hash,name);
}
const area='tiles/fellspoint/11d01dc0870ed760/';
const index=JSON.parse(file(area+'index.json')),lib=JSON.parse(file(area+'materials.json'));
const tables=JSON.parse(file('instr/facade_tables.json'));
const installed=name=>import(new URL('instr/'+name+'.mjs',base));
const {readO3I}=await installed('o3i_read'),{decodeGeo2}=await installed('geo2_decode');
const {facadeMeshes}=await installed('reader_hook'),{hgrdDecode}=await installed('geom_l0');
const dimensions=new Map();
function size(path){
  if(!dimensions.has(path)){
    const b=file(path);
    assert.equal(b.toString('ascii',8,16),'WEBPVP8 ');
    assert.equal(b.readUIntLE(23,3),0x2a019d);
    dimensions.set(path,[26,28].map(i=>b.readUInt16LE(i)&16383));
  }
  return dimensions.get(path);
}
const {readBlob}=await import(new URL('instr/core_glue.mjs',base));
globalThis.fetch=async name=>{
  assert.equal(name,index.objects.tables);
  return new Response(file(name));
};
globalThis.self={};
await import(new URL('instr/core_worker.mjs',base));
function send(data){
  return new Promise((ok,fail)=>{
    self.postMessage=m=>m.type==='error'||m.fallback?fail(Error(JSON.stringify(m.fallback||m.error))):ok(m);
    self.onmessage({data});
  });
}
const module=await WebAssembly.compile(file('instr/o3e_reader.wasm'));
const maxGroups=index.objects.bake.max_groups;
const ready=await send({type:'init',core:{module,maxGroups,chunkLimit:524288,webgl2:true},
  tablesUrl:index.objects.tables,tablesSha256:index.objects.tables_sha256});
assert(ready.core);
function half(bits){
  const exp=bits>>10&31,m=bits&1023;
  assert(exp!==31,'nonfinite half');
  return (bits&32768?-1:1)*(exp?1024+m:m)*2**((exp||1)-25);
}
async function decode(n,buf,layout){
  const m=await send({type:'tile',id:n.id,buf,root:n.obj.root,facOrigin:n.fac?.origin,quant:true,half:true,layout});
  const {chunks,draws,names}=readBlob(m.blob,{layout,maxGroups});
  const rows=new Map();
  for(const d of draws){
    const c=chunks[d.chunk],name=names[d.material],v=d.vtxBase,count=d.vtxCount;
    const Type=c.fmt&4?Uint16Array:Float32Array,Index=c.is===4?Uint32Array:Uint16Array;
    const uv=c.fmt&2?new Type(m.blob,c.uvOff+2*v*Type.BYTES_PER_ELEMENT,2*count):[];
    const normal=c.fmt&1?new Uint8Array(m.blob,c.nrmOff+4*v,4*count):[];
    const pos=new Uint16Array(m.blob,c.posOff+8*v,4*count);
    const idx=new Index(m.blob,c.idxOff+d.idxStart*c.is,d.idxCount);
    rows.set(d.class+'/'+d.src,{d,name,pos,normal,uv,idx,fmt:c.fmt});
  }
  assert.equal(rows.size,draws.length);
  return rows;
}
const views=cameras.map(camera);
for(const cam of views){
  const start=index.views.find(v=>v.name===cam.start);
  assert(Math.hypot(...sub(start.eye,cam.eye))<10);
}
const totals={tiles:0,draws:0,normalBytes:0,changedBytes:0,maxAxisM:[0,0]};
function measure(n,ref,a,b){
  const {name,d,uv,fmt}=a,{source,index:idx}=ref;
  assert.equal(name,b.name);
  assert.equal(fmt,b.fmt);
  assert.deepEqual(uv,b.uv);
  assert.equal(a.normal.length,b.normal.length);
  assert.equal(source.length,3*d.vtxCount);
  const [east,north,up]=(d.class===2?n.fac:n.geo).origin;
  const cls=d.class===2?'facade':'geometry',maps=Object.values(lib[name].maps||{}).map(size);
  assert(!maps.length||uv.length);
  for(const row of [a,b]){
    assert.equal(row.d.vtxCount,d.vtxCount);
    assert.equal(row.idx.length,idx.length);
    for(let j=0;j<idx.length;j++)assert.equal(row.idx[j]-row.d.vtxBase,idx[j]);
  }
  const points=[],mask=new Uint8Array(d.vtxCount);
  const world=(x,y,z)=>[east+x,north-z,up+y];
  for(let j=0;j<d.vtxCount;j++){
    const k=3*j,p=[world(source[k],source[k+1],source[k+2])];
    for(const row of [a,b]){
      const axis=t=>Math.fround(row.pos[4*j+t]*row.d.step+row.d.lo[t]);
      const q=world(axis(0),axis(1),axis(2)),i=p.length-1;
      totals.maxAxisM[i]=Math.max(totals.maxAxisM[i],...sub(q,p[0]).map(Math.abs));
      p.push(q);
    }
    points.push(p);
    let changed=0;
    if(a.normal.length)for(let t=4*j;t<4*j+4;t++)changed+=a.normal[t]!==b.normal[t];
    totals.changedBytes+=changed;
    for(let h=0;h<views.length;h++){
      const cam=views[h],s=cam[cls];
      if(!sample(cam,s,p))continue;
      mask[j]|=1<<h;
      if(name.includes('marking'))s.paintVertices++;
      s.normalBytes+=a.normal.length?4:0;
      s.changedBytes+=changed;
    }
  }
  totals.normalBytes+=a.normal.length;
  totals.draws++;
  if(!maps.length)return;
  const value=i=>fmt&4?half(uv[i]):uv[i];
  for(let j=0;j<idx.length;j+=3){
    const i=idx[j],k=idx[j+1],l=idx[j+2],seen=mask[i]|mask[k]|mask[l];
    if(!seen)continue;
    const ids=[i,k,l],shift=jacobian(ids.map(t=>points[t][0]),ids.flatMap(t=>[value(2*t),value(2*t+1)]),maps,d.class===0);
    const maxima=[0,0,0];
    if(shift)for(const t of ids){
      const [p,x,y]=points[t];
      maxima[0]=Math.max(maxima[0],shift(sub(x,p)));
      maxima[1]=Math.max(maxima[1],shift(sub(y,p)));
      maxima[2]=Math.max(maxima[2],shift(sub(x,y)));
    }
    for(let h=0;h<views.length;h++)if(seen&(1<<h)){
      const s=views[h][cls];
      s.texturedTriangles++;
      if(!shift)s.singular++;
      maxima.forEach((v,t)=>s.maxTexels[t]=Math.max(s.maxTexels[t],v));
    }
  }
}
for(const n of index.nodes.filter(n=>n.lvl===2)){
  const buf=brotliDecompressSync(file(area+n.obj.file));
  const obj=await readO3I(buf,new Set(['GEO2','HGRD','GMAT','FACD','FMAT','BSHL']),n.obj.root);
  const by=Object.fromEntries(obj.chunks.map(c=>[c.type,c.payload])),refs=[];
  if(by.GEO2){
    const g=decodeGeo2(by.GEO2);
    refs[0]=checkFrame(0,2,g.meshes,{qUm:g.qUm,uvUnits:g.uvUnits,strict:true}).meshes;
  }
  if(by.HGRD)refs[1]=checkFrame(1,2,hgrdDecode(by.HGRD),{strict:true}).meshes;
  if(n.fac)refs[2]=checkFrame(2,2,facadeMeshes(by.FACD,by.BSHL,by.FMAT,tables,n.fac.origin).meshes,{strict:true}).meshes;
  const a=await decode(n,buf,0),b=await decode(n,buf,2);
  assert.equal(a.size,b.size);
  assert.equal(a.size,refs.flat().length);
  for(const [key,row] of a)measure(n,refs[row.d.class][row.d.src],row,b.get(key));
  totals.tiles++;
}
assert.equal(totals.tiles,25);
assert(views[3].geometry.paintVertices>0);
for(const cam of views){
  for(const cls of ['facade','geometry'])cam[cls]=finish(cam[cls],cam.d);
  cam.pass=cam.facade.pass&&cam.geometry.pass;
}
const pass=views.every(c=>c.pass)&&!totals.changedBytes&&totals.maxAxisM.every(v=>v<=.002);
const report=JSON.stringify({label:'LOCAL-MEASURED',area,pins:pins.length,width,height,verticalFov:45,
  rule:'max bakeSource <= 1.1*4/d, max classicBake <= 2.2*4/d (target distance in metres)',
  totals,views,pass},null,2)+'\n';
if(process.argv[3]){
  const tmp=process.argv[3]+'.'+process.pid+'.tmp';
  writeFileSync(tmp,report,{flag:'wx'});
  renameSync(tmp,process.argv[3]);
}
console.log(report);
if(!pass)process.exitCode=1;
