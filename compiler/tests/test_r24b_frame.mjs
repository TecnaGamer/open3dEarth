import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {brotliDecompressSync} from "node:zlib";
import {readO3I} from "../instr/js/o3i_read.mjs";
import {hgrdDecode} from "../instr/js/geom_l0.mjs";
import {instantiate,readBlob} from "../instr/js/core_glue.mjs";

import {module,e,bytes,sha,index,site,mode,expand,scope,begin,stage,stagePacked,pack,nativeHash,fixture} from "./test_r24a_facade.mjs";
import {decodeGeo2} from "../instr/js/geo2_decode.mjs";
import {decodeNames} from "../instr/js/geom_decode.mjs";
import {quantise} from "../instr/js/facade_quant.mjs";
import {checkFrame,tileFrames} from "../instr/js/frame_check.mjs";
import {geometry} from "../instr/js/r2_tile_fixture.mjs";
import {checkHold} from "../instr/js/bench_kernels.mjs";
const objectBytes=n=>brotliDecompressSync(readFileSync(site+"/"+n.obj.file),{maxOutputLength:64<<20});
const known=new Set(["FACD","FMAT","BSHL","GEO2","GMAT","HGRD"]);
async function decoded(obj,root){
  const {chunks}=await readO3I(obj,known,root);
  return Object.fromEntries(chunks.map(c=>[c.type,c.payload]));
}
function lattice(blob,{chunks,draws},cls,sources){
  // For each axis all samples in one quantum must precede every higher bin.
  // Equal coordinates cannot straddle bins, which also proves vector K5.
  for(let a=0;a<3;a++){
    const lo=new Float64Array(65536).fill(Infinity),hi=new Float64Array(65536).fill(-Infinity);
    const seen=new Map();
    for(const d of draws.filter(d=>d.class===cls)){
      const p=sources[d.src], q=new Uint16Array(blob,chunks[d.chunk].posOff+8*d.vtxBase,d.vtxCount*4);
      assert.equal(p.length,3*d.vtxCount);
      for(let i=0;i<d.vtxCount;i++){
        const x=p[i*3+a],k=q[i*4+a];
        if(seen.has(x))assert.equal(k,seen.get(x),"T-B5 K5");
        seen.set(x,k);
        lo[k]=Math.min(lo[k],x);hi[k]=Math.max(hi[k],x);
      }
    }
    let last=-Infinity;
    for(let k=0;k<65536;k++)if(lo[k]!==Infinity){
      assert.ok(last<lo[k],"T-B5 K6");last=hi[k];
    }
  }
}
async function controls(){
  const n=index.nodes.find(n=>n.id==="0_0_-1"),obj=objectBytes(n);
  const grid=hgrdDecode((await decoded(obj,n.obj.root)).HGRD);
  const blob=instantiate(module).decode(obj,n.obj.root),old=readBlob(blob);
  const src=grid.map(m=>m.P.map((_,i)=>m.P[i-i%3+[0,2,1][i%3]]*(i%3===2?-.001:.001)));
  // Verify the negative control has an actual shared xyz seam. Repeating
  // one coordinate on otherwise unrelated vertices would be insufficient.
  const seen=new Map();
  assert.throws(()=>{
    for(const d of old.draws.filter(d=>d.class===1)){
      const source=src[d.src],q=new Uint16Array(blob,old.chunks[d.chunk].posOff+8*d.vtxBase,d.vtxCount*4);
      for(let i=0;i<d.vtxCount;i++){
        const key=Buffer.from(source.buffer,i*24,24).toString("hex");
        const xyz=q.slice(i*4,i*4+3);
        if(seen.has(key))assert.deepEqual(xyz,seen.get(key),"T-B5 shared xyz");
        seen.set(key,xyz);
      }
    }
  },/T-B5 shared xyz/);
  assert.throws(()=>lattice(blob,old,1,src),/T-B5 K5/);
  const max=Math.max(...old.draws.filter(d=>d.class===1).map(d=>d.step));
  const ext=[0,1,2].map(a=>{
    let l=Infinity,h=-Infinity;
    for(const p of src)for(let i=a;i<p.length;i+=3){l=Math.min(l,p[i]);h=Math.max(h,p[i]);}
    return h-l;
  });
  const ratio=Math.max(...ext)/65535/max;
  assert.throws(()=>assert.ok(ratio<=1.05,"T-B6 old ratio"),/T-B6 old ratio/);
  console.log(n.id,"layout 0 failed K5 and old ratio",ratio);
}
await controls();

// Validate the extension, then project common records onto readBlob's frozen
// layout to reuse all its ordering, padding, count and arena checks.
function parse(blob,cap=24,library={}) {
  const b=Buffer.from(blob),u=i=>b.readUInt32LE(i),s=i=>b.readUInt16LE(i),f=i=>b.readDoubleLE(i);
  const check=x=>assert.ok(x,"badBlob");
  check(b.length>=72 && b.length<=256<<20 && b[6]===2 && u(8)===b.length);
  assert.equal(s(4),3,"badBlob ABI");
  assert.equal(u(60),0,"badBlob feat_off");
  const co=u(44),dr=u(48),data=u(52),fo=u(64),nc=s(20),nd=u(24);
  check(!u(68)&&u(36)===72&&fo===Math.ceil((72+u(40))/8)*8&&fo+8<=co&&
    dr===co+64*nc&&data===dr+88*nd&&data<=b.length);
  const nf=u(fo),frames=[];
  check(nf<=3&&!u(fo+4)&&fo+8+48*nf===co);
  for(let i=0;i<nf;i++){
    const o=fo+8+i*48,cls=b[o],lo=[f(o+8),f(o+16),f(o+24)],step=f(o+32);
    check(cls<=2&&(!i||frames.at(-1).class<cls)&&u(o)===cls&&!u(o+4)&&!u(o+44));
    assert.ok([...lo,step].every(Number.isFinite)&&step>0,"badBlob frame values");
    check(u(o+40)<=(cls===2||b[7]===2?2000:3100));
    frames.push({class:cls,lo,step,max_err_um:u(o+40)});
  }
  const c0=fo-8,d0=c0+40*nc,shift=dr-d0,tmp=Buffer.alloc(b.length-shift);
  b.copy(tmp,0,0,64); b.copy(tmp,64,72,fo); b.copy(tmp,d0,dr);
  for(const [i,x] of [[4,2+b[7]*2**24],[8,tmp.length],[36,64],[44,c0],[48,d0],[52,data-shift]])
    tmp.writeUInt32LE(x,i);
  for(let k=0;k<nc;k++){
    const o=co+k*64,t=c0+k*40;
    b.copy(tmp,t,o,o+40);
    for(let a=16;a<=28;a+=4)if(u(o+a)){
      check(u(o+a)>=data);tmp.writeUInt32LE(u(o+a)-shift,t+a);
    }
  }
  const parsed=readBlob(tmp.buffer),{chunks,draws,names,header}=parsed;
  Object.assign(header,{abi:3,layout:2,totalLen:b.length,namesOff:72,chunksOff:co,drawsOff:dr,dataOff:data});
  check(new Set(draws.map(d=>d.class)).size===nf);
  for(const [k,c] of chunks.entries()){
    const o=co+k*64,id=u(o+52),frame=frames[id];
    assert.ok(frame,"badBlob frame index");
    check(!cap||c.nDraws<=cap);
    for(const key of ["posOff","nrmOff","uvOff","idxOff"])if(c[key])c[key]+=shift;
    const group=draws.slice(c.firstDraw,c.firstDraw+c.nDraws);
    for(const d of group){
      check(d.class===frame.class);
      assert.deepEqual([...d.lo,d.step],[...frame.lo,frame.step],"T-B2 draw frame");
      const m=library[names[d.material]];
      d.alphaTest=m?.alphaTest??m?.alpha_test??0;
      d.transparent=!!m?.transparent;
      if(d.transparent)throw Error("transparent-in-chunk");
      bounds(blob,c.posOff+8*d.vtxBase,d.vtxCount,d.qmin,d.qmax,d.rad2x4);
    }
    const triple=i=>[s(i),s(i+2),s(i+4)];
    bounds(blob,c.posOff,c.nv,triple(o+40),triple(o+46),Number(b.readBigUInt64LE(o+56)));
  }
  return {...parsed,frames};
}
function bounds(blob,off,n,lo,hi,rad){
  const p=new Uint16Array(blob,off,4*n),l=[65535,65535,65535],h=[0,0,0];
  let r=0;
  for(let i=0;i<p.length;i+=4){
    let sum=0;
    for(let a=0;a<3;a++){
      const q=p[i+a];l[a]=Math.min(l[a],q);h[a]=Math.max(h[a],q);
      sum+=(2*q-lo[a]-hi[a])**2;
    }
    r=Math.max(r,sum);
  }
  assert.deepEqual([l,h,r],[lo,hi,rad],"T-B2 bounds");
}
function attributes(blob,c,d){
  const {vtxBase:v,vtxCount:n,idxStart:i,idxCount:k}=d;
  const uv=c.fmt&4?4:8;
  const idx=new (c.is===2?Uint16Array:Uint32Array)(blob,c.idxOff+i*c.is,k);
  assert.ok(idx.every(x=>x>=v&&x<v+n));
  return [Buffer.from(blob,c.posOff+8*v,n*8),c.nrmOff&&Buffer.from(blob,c.nrmOff+4*v,n*4),
    c.uvOff&&Buffer.from(blob,c.uvOff+uv*v,n*uv),bytes(idx.map(x=>x-v))];
}
function compare(blob,p,classic,old,refs,cap){
  assert.deepEqual(p.names,old.names);
  for(const key of ["level","flags","rulesVersion","nMaterials","nDraws","chunkLimit","triangles"])
    assert.equal(p.header[key],old.header[key]);
  const shape=c=>[c.fmt,c.is,c.nDraws,c.firstDraw,c.nv,c.ni,c.bytes];
  if(!cap)assert.deepEqual(p.chunks.map(shape),old.chunks.map(shape),"T-B7");
  for(const [i,d] of p.draws.entries()){
    const prev=old.draws[i],c=p.chunks[d.chunk],oc=old.chunks[prev.chunk];
    for(const key of ["class","material","src","vtxCount","idxCount",...(!cap?["chunk","vtxBase","idxStart"]:[])])
      assert.equal(d[key],prev[key],"T-B2 "+key);
    const m=refs[d.class].meshes[d.src];
    assert.deepEqual([p.names[d.material],c.fmt,c.is,d.lo,d.step],
      [m.material,oc.fmt,oc.is,m.lo,m.step],"T-B1");
    assert.equal(c.is,m.index.BYTES_PER_ELEMENT);
    const a=attributes(blob,c,d),before=attributes(classic,oc,prev);
    for(const [j,key] of ["pos","nrm","uv","index"].entries()){
      assert.ok(m[key]?bytes(m[key]).equals(a[j]):!a[j],"T-B1 "+key);
      if(j)assert.ok(a[j]?a[j].equals(before[j]):!before[j],"T-B2 "+key);
    }
  }
}

function triangle(width){
  const enc=n=>n<128?[n]:[(n&127)|128,...enc(n>>>7)];
  const rows=[[2,1,1000,10000],[3,1,0,3],[0,0,0],[0,0,0],[0,width*1000,width*2000],
    [0,0,0],[0,0,0],[],[],[],[],[]];
  const bodies=rows.map(r=>r.flatMap(enc));
  return Buffer.from([12,...rows.flatMap((r,i)=>[i+1,r.length,bodies[i].length]),...bodies.flat()]);
}
function fault(t,code,add){
  const h=begin({...t,layout:2});
  assert.ok(h);
  try {
    if(add)assert.equal(scope(a=>add(h,a)),code,"T-B8 add");
    assert.equal(e.o3e_tile_finish(h),add?601:code,"T-B8 finish");
    assert.equal(e.o3e_tile_blob_len(h),0);
    assert.equal(e.o3e_tile_blob(h),0);
  }finally{e.o3e_tile_free(h);}
}
function indexFrames(node,frames){
  const {frameFits}=tileFrames(frames);
  node.frameFits=frameFits;
  node.layout=frameFits?2:0;
}
function fixtures(t){
  // A wide span can fit. This vertex rounds to zero at exactly 2000 µm.
  const edge=decodeGeo2(triangle(300)).meshes;
  edge[0].P[3]=2;
  assert.deepEqual(checkFrame(0,2,edge,{strict:true}).report.verdict,
    {fits:true,errorUm:2000,budgetUm:2000,level:2,extent:300},"inclusive budget");
  assert.throws(()=>instantiate(module).decode(t.obj,t.root,{layout:2}),/opts/);
  fault(t,207,h=>e.o3e_tile_add_packed(h,0));
  fault(t,207,(h,a)=>e.o3e_tile_add_packed(h,stagePacked(quantise([fixture()]).meshes[0],a)));
  const bad=fixture();bad.position[0]=NaN;
  fault(t,209,(h,a)=>e.o3e_tile_add_raw(h,stage(bad,a)));
  assert.throws(()=>checkFrame(2,2,[bad]),/invalid frame/);
  for(const [level,width,fail] of [[2,263,true],[0,407,true],[0,350,false],[1,350,false],[2,250,false]]){
    const g=triangle(width),{buf,root}=geometry(g),obj=new Uint8Array(buf);
    const test={obj,root,level,layout:2,meshes:[]};
    const gate=()=>checkFrame(0,level,decodeGeo2(g).meshes,{strict:true});
    if(fail){assert.throws(gate,/208/);fault(test,208);}
    else assert.equal(parse(pack(test).blob).frames[0].max_err_um,gate().report.max_err_um);
  }
  const a=fixture(),b=fixture();
  a.position.set([0,0,0, 1/2048,0,0, 65535/1024,0,0]);
  b.position.set([1/2048,0,0, 1,0,0, 2,0,0]);b.material="glass";
  const meshes=[a,b],ref=checkFrame(2,2,meshes);
  const blob=pack({...t,layout:2,meshes}).blob;
  const p=parse(blob,24,{glass:{alpha_test:.4}});
  const ds=p.draws.filter(d=>d.class===2);
  assert.deepEqual(ds.map(d=>[d.alphaTest,d.transparent]),[[0,false],[.4,false]]);
  assert.throws(()=>parse(blob,24,{glass:{transparent:true}}),/transparent-in-chunk/);
  assert.throws(()=>readBlob(blob),/badBlob/);
  lattice(blob,p,2,ref.meshes.map(m=>m.source));
  for(const d of ds){
    const pos=attributes(blob,p.chunks[d.chunk],d)[0];
    assert.equal(pos.readUInt16LE(d.src?0:8),1,"T-B5 tie");
    assert.ok(pos.equals(bytes(ref.meshes[d.src].pos)));
  }
  const {drawsOff:dr,chunksOff:co}=p.header;
  const second=dr+88*p.draws.indexOf(ds[1]);
  const split=blob.slice(0);Buffer.from(split)[second+32]^=1;
  assert.throws(()=>parse(split),/draw frame/);
  const reserved={code:601,stage:"badBlob"};
  for(const [edit,expected] of [
    [x=>x[4]=2,/badBlob ABI/],
    [x=>x[dr+32]^=1,/T-B2 draw frame/],
    [x=>x[dr+28]=1,reserved],
    [x=>x[dr+76]=1,reserved],
    [x=>x.writeUInt16LE(65535,co+40),/T-B2 bounds/],
    [x=>x[co+52]=255,/badBlob frame index/],
    [x=>x[60]=1,/badBlob feat_off/],
    [x=>x.writeDoubleLE(NaN,x.readUInt32LE(64)+40),/badBlob frame values/],
  ]){
    const copy=blob.slice(0);edit(Buffer.from(copy));assert.throws(()=>parse(copy),expected);
  }
  for(const cap of [0,1,24]){
    const many=pack({...t,layout:2,groups:cap,meshes:Array(25).fill(a)}).blob;
    const result=parse(many,cap);
    assert.deepEqual(result.chunks.filter(c=>result.draws[c.firstDraw].class===2).map(c=>c.nDraws),
      cap===0?[25]:cap===1?Array(25).fill(1):[24,1],"T-B7 max_groups");
  }
  const zeros=fixture();
  zeros.position.set([0,0,0, -0,0,0, 0,0,0]);
  const signed=parse(pack({...t,layout:2,meshes:[zeros]}).blob).frames.at(-1);
  assert.deepEqual(signed.lo,checkFrame(2,2,[zeros]).report.lo);
  assert.ok(Object.is(signed.lo[0],-0));
  const z=fixture();z.position.fill(0);z.index.fill(0);
  assert.equal(parse(pack({...t,layout:2,meshes:[z]}).blob).frames.at(-1).step,.001/65535);
  // At 1.6 mm, rounding first on 200 m then 250 m yields 3.815 mm.
  // Direct rounding gives zero, well inside the 2 mm absolute budget.
  a.position.set([0,0,0,.0016,0,0,200,0,0]);b.position.fill(250);
  const once=parse(pack({...t,layout:2,meshes}).blob);
  assert.equal(once.frames.at(-1).max_err_um,checkFrame(2,2,meshes).report.max_err_um,"T-B6 single rounding");
  // Each draw alone fits, their union fails at the middle vertex.
  a.position.set([0,0,0,131.5,0,0,1,0,0]);b.position.fill(263);
  const over=checkFrame(2,2,meshes).report;
  assert.equal(over.verdict.fits,false);
  const geo=checkFrame(0,2,edge).report;
  for(const frames of [[geo,over],[over,geo],[]]){
    const node={};
    indexFrames(node,frames);
    assert.deepEqual(node,{frameFits:false,layout:0},"mixed class refusal");
  }
  assert.throws(()=>checkFrame(2,2,meshes,{strict:true}),/^Error: 208 frame over budget/);
  const h=begin(t,3,2);
  for(const m of meshes)assert.equal(scope(alloc=>e.o3e_tile_add_raw(h,stage(m,alloc))),0);
  assert.equal(e.o3e_tile_finish(h),208,"T-B8 facade");
  assert.equal(e.o3e_tile_blob_len(h),0);e.o3e_tile_free(h);
}

const sample=await expand(index.nodes.find(n=>n.fac));
fixtures(sample);
const library=JSON.parse(readFileSync(site+"/materials.json"));
const hashes={},report={};
let gpu=0,count=0;
async function verify(node){
  checkHold();
  const t=await expand(node),by=await decoded(t.obj,t.root),refs=[];
  if(by.GEO2){
    const g=decodeGeo2(by.GEO2),names=decodeNames(by.GMAT);
    assert.equal(g.qUm,1000);
    g.meshes.forEach((m,i)=>m.material=names[i]);
    refs[0]=checkFrame(0,t.level,g.meshes,{uvUnits:g.uvUnits});
  }
  if(by.HGRD)refs[1]=checkFrame(1,t.level,hgrdDecode(by.HGRD));
  if(t.meshes.length)refs[2]=checkFrame(2,t.level,t.meshes);
  const classic=pack(t).blob,old=readBlob(classic);
  const frames=refs.filter(Boolean).map(r=>r.report);
  indexFrames(node,frames);
  assert.equal(node.layout,2,"Fells bake eligibility");
  report[node.id]={frameFits:node.frameFits,layout:node.layout,frames,ratios:[]};
  for(const groups of [24,0]){
    const input={...t,layout:node.layout,groups},blob=pack(input).blob,p=parse(blob,groups,library);
    for(const f of p.frames){
      const cls=f.class,ref=refs[cls],{limit,verdict,...expected}=ref.report;
      for(const x of f.lo)assert.ok(Math.abs(x*1000-Math.round(x*1000))<1e-7,"T-B5 grid");
      if(groups)lattice(blob,p,cls,ref.meshes.map(m=>m.source));
      assert.deepEqual(f,expected,"T-B6 measured frame");
      assert.equal(verdict.fits,f.max_err_um<=limit);
      const size=r=>r.chunks.reduce((n,c)=>n+(r.draws[c.firstDraw].class===cls?c.bytes:0),0);
      assert.equal(size(p),size(old),"T-B3");
      if(groups){
        gpu+=size(p);
        const max=Math.max(...old.draws.filter(d=>d.class===cls).map(d=>d.step));
        report[node.id].ratios.push([cls,f.max_err_um,+(f.step/max).toFixed(6)]);
      }
    }
    compare(blob,p,classic,old,refs,groups);
    if(groups){
      count+=p.draws.length;
      hashes[node.id]=sha(Buffer.from(blob));
      if(mode!=="mutant")assert.equal(await nativeHash(input),hashes[node.id],"T-B4 "+node.id);
    }
  }
}
if(mode==="mutant"){
  await verify(index.nodes.find(n=>n.fac));
}else if(mode!=="bench"){
  for(const n of index.nodes)await verify(n);
  assert.deepEqual([count,gpu,Object.keys(hashes).length],[2251,80507314,33]);
  assert.equal(sha(JSON.stringify(hashes)),"d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9","T-B4 frozen map");
  console.log(JSON.stringify({count,gpu,key:[index.build,3,2,524288,24],map:sha(JSON.stringify(hashes)),hashes,report}));
}

if(mode==="bench"){
  const control=process.argv[6];
  const baseline=control?(await import("./test_r24a_facade.mjs?control="+encodeURIComponent(control))).pack:pack;
  const tiles=[];
  for(const node of index.nodes.filter(n=>n.lvl===2))tiles.push(await expand(node));
  assert.equal(tiles.length,25);
  const sums=[0,0];
  baseline(sample);pack({...sample,layout:2});
  for(let rep=0;rep<4;rep++)for(const [i,t] of tiles.entries()){
    checkHold();
    for(const layout of ((i+rep)%2?[2,0]:[0,2])){
      const start=performance.now();
      const {blob}=(layout?pack:baseline)({...t,layout});
      sums[layout/2]+=performance.now()-start;
      assert.equal(new Uint8Array(blob)[6],layout);
    }
  }
  const [classic,baked]=sums.map(s=>s/100);
  console.log(JSON.stringify({classic,baked,delta:baked-classic}));
  assert.ok(baked-classic<=2,"T-B8 worker delta");
}
