// R2-4e0-F, DEDUCED. node tools/r24e0_bias.mjs <r24d child> > results_r24e0/bias.json
// As in r24e0_shift, source is post-weld, before packing. No site or feature names in output.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {createHash} from 'node:crypto';
import {brotliDecompressSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {checkFrame} from '../../../../compiler/instr/js/frame_check.mjs';

const axes=[0,1,2], pairs=['classicSource','bakeSource','bakeClassic'];
const columns=pairs.flatMap(p=>axes.map(a=>p+'.'+'xyz'[a]));
const zeros=()=>columns.map(()=>0);
const bins=[-2,-1.5,-1,-.75,-.5,-.25,-.1,0,.1,.25,.5,.75,1,1.5,2];
const round=x=>Math.round(x*1e6)/1e6;
export function stats(){
  return {n:0,sum:zeros(),sq:zeros(),min:zeros().fill(Infinity),max:zeros().fill(-Infinity),
    hist:columns.map(()=>new Array(bins.length+1).fill(0))};
}
function add(s,k,d){
  s.sum[k]+=d; s.sq[k]+=d*d;
  s.min[k]=Math.min(s.min[k],d); s.max[k]=Math.max(s.max[k],d);
  let b=0;
  while(b<bins.length && d>=bins[b]) b++;
  s.hist[k][b]++;
}
export function addVertex(s,p,c,b,i){
  s.n++;
  for(let a=0;a<3;a++){
    const x=p[i+a],y=c[i+a],z=b[i+a];
    add(s,a,1000*(y-x)); add(s,a+3,1000*(z-x)); add(s,a+6,1000*(z-y));
  }
}
function merge(s,t){
  s.n+=t.n;
  for(let k=0;k<columns.length;k++){
    s.sum[k]+=t.sum[k]; s.sq[k]+=t.sq[k];
    s.min[k]=Math.min(s.min[k],t.min[k]); s.max[k]=Math.max(s.max[k],t.max[k]);
    t.hist[k].forEach((v,j)=>s.hist[k][j]+=v);
  }
  return s;
}
function summary(s){
  if(!s.n)return {n:0};
  const mean=s.sum.map(v=>v/s.n);
  return {n:s.n,mean:mean.map(round),min:s.min.map(round),max:s.max.map(round),
    signedPeak:s.min.map((x,k)=>round(-x>s.max[k]?x:s.max[k])),
    sd:s.sq.map((v,k)=>round(Math.sqrt(Math.max(0,v/s.n-mean[k]**2)))),hist:s.hist};
}
// Descriptive cluster-robust standard error of a vertex-weighted mean.
// No independence assumption for draws, axes or repeated positions inside a tile.
export function screen(tiles){
  const s=tiles.reduce(merge,stats()),m=tiles.length;
  assert(m>=2 && tiles.every(t=>t.n));
  const mean=s.sum.map(v=>v/s.n);
  const se=mean.map((v,k)=>Math.sqrt(m/(m-1)*tiles.reduce((a,t)=>a+(t.sum[k]-v*t.n)**2,0))/s.n);
  return {tiles:m,mean:mean.map(round),se:se.map(round),
    flagged:columns.filter((_,k)=>Math.abs(mean[k])>Math.max(1e-9,3*se[k]))};
}

async function load(child){
  const base=pathToFileURL(resolve(child)+'/');
  const file=name=>read(new URL(name,base));
  const pins=read(new URL('r24d-site.sha256',import.meta.url),'utf8').trim().split(/\r?\n/);
  assert.equal(pins.length,273);
  const names=pins.map(line=>{
    const [hash,path]=line.split('  r24d/');
    assert(createHash('sha256').update(file(path)).digest('hex')===hash,'child pin mismatch');
    return path;
  });
  const indexes=names.filter(p=>p.endsWith('/index.json'));
  assert.equal(indexes.length,1);
  const area=indexes[0].slice(0,-10),index=JSON.parse(file(indexes[0]));
  const lib=JSON.parse(file(area+'materials.json')),tables=JSON.parse(file('instr/facade_tables.json'));
  const installed=name=>import(new URL('instr/'+name+'.mjs',base));
  const {readO3I}=await installed('o3i_read'),{decodeGeo2}=await installed('geo2_decode');
  const {facadeMeshes}=await installed('reader_hook'),{hgrdDecode}=await installed('geom_l0');
  const {readBlob}=await installed('core_glue');
  globalThis.fetch=async name=>{
    assert(name===index.objects.tables);
    return new Response(file(name));
  };
  globalThis.self={};
  await installed('core_worker');
  function send(data){
    return new Promise((ok,fail)=>{
      self.postMessage=m=>m.type==='error'||m.fallback?fail(Error('worker failed')):ok(m);
      self.onmessage({data});
    });
  }
  const module=await WebAssembly.compile(file('instr/o3e_reader.wasm'));
  const maxGroups=index.objects.bake.max_groups;
  const ready=await send({type:'init',core:{module,maxGroups,chunkLimit:524288,webgl2:true},
    tablesUrl:index.objects.tables,tablesSha256:index.objects.tables_sha256});
  assert(ready.core);
  async function decode(n,buf,layout){
    const m=await send({type:'tile',id:n.id,buf,root:n.obj.root,facOrigin:n.fac?.origin,quant:true,half:true,layout});
    const {blob}=m,{chunks,draws,names,frames}=readBlob(blob,{layout,maxGroups}),rows=new Map();
    for(const d of draws){
      const c=chunks[d.chunk],v=d.vtxBase,count=d.vtxCount;
      if(layout===2){
        const f=frames[c.frame];
        assert(f.class===d.class && f.step===d.step && axes.every(a=>d.lo[a]===f.lo[a]));
      }
      const size=c.fmt&4?2:4,Index=c.is===4?Uint32Array:Uint16Array;
      const uv=c.fmt&2?new Uint8Array(blob,c.uvOff+2*v*size,2*count*size):null;
      const pos=new Uint16Array(blob,c.posOff+8*v,4*count);
      const idx=new Index(blob,c.idxOff+d.idxStart*c.is,d.idxCount);
      rows.set(d.class+'/'+d.src,{d,name:names[d.material],pos,uv,idx,fmt:c.fmt});
    }
    assert.equal(rows.size,draws.length);
    return rows;
  }
  const draws=[],tiles=[];
  for(const n of index.nodes.filter(n=>n.lvl===2)){
    assert(!n.fac?.frame);
    const buf=brotliDecompressSync(file(area+n.obj.file));
    const obj=await readO3I(buf,new Set(['GEO2','HGRD','GMAT','FACD','FMAT','BSHL']),n.obj.root);
    const by=Object.fromEntries(obj.chunks.map(c=>[c.type,c.payload])),refs=[];
    if(by.GEO2){
      const g=decodeGeo2(by.GEO2);
      refs[0]=checkFrame(0,2,g.meshes,{qUm:g.qUm,uvUnits:g.uvUnits,strict:true}).meshes;
    }
    if(by.HGRD)refs[1]=checkFrame(1,2,hgrdDecode(by.HGRD),{strict:true}).meshes;
    if(n.fac)refs[2]=checkFrame(2,2,facadeMeshes(by.FACD,by.BSHL,by.FMAT,tables,n.fac.origin).meshes,{strict:true}).meshes;
    const classic=await decode(n,buf,0),bake=await decode(n,buf,2);
    assert(classic.size===bake.size && classic.size===refs.flat().length);
    const tile=[];
    for(const [cls,meshes] of refs.entries()){
      if(!meshes)continue;
      const frame=bounds(meshes.map(m=>m.source)),group={cls,total:stats(),draws:[],
        snapMm:frame.lo.map(x=>cls===2?round(Math.floor(x*1000)-x*1000):0),
        sharedStepMm:round(meshes[0].step*1000),unsnappedStepMm:round(frame.step*1000)};
      for(const [j,mesh] of meshes.entries()){
        const key=cls+'/'+j,a=classic.get(key),b=bake.get(key);
        assert(a.name===b.name && a.fmt===b.fmt);
        assert.deepEqual(a.uv,b.uv);
        for(const r of [a,b]){
          assert(r.d.vtxCount*3===mesh.source.length && r.idx.length===mesh.index.length);
          for(let i=0;i<r.idx.length;i++)assert(r.idx[i]-r.d.vtxBase===mesh.index[i]);
        }
        const mat=lib[a.name],origin=(cls===2?n.fac:n.geo).origin;
        const draw=measure(mesh,a,b,frame);
        Object.assign(draw,{cls,origin,sharedStepMm:group.sharedStepMm,double:!!mat.double,alpha:!!mat.alpha_test});
        draws.push(draw); group.draws.push(draw); merge(group.total,draw.total);
      }
      tile.push(group);
    }
    tiles.push(tile);
  }
  assert(tiles.length===25 && draws.length===2189);
  return {tiles,draws};
}
function bounds(sources){
  const lo=axes.map(()=>Infinity),hi=axes.map(()=>-Infinity);
  for(const p of sources)for(let i=0;i<p.length;i++){
    const a=i%3;
    lo[a]=Math.min(lo[a],p[i]); hi[a]=Math.max(hi[a],p[i]);
  }
  return {lo,step:Math.max(.001,...hi.map((v,k)=>v-lo[k]))/65535};
}
const nearest=(v,lo,step)=>Math.max(0,Math.min(65535,Math.round((v-lo)/step)));
function measure({source:p,index,step,lo},a,b,frame){
  const own=bounds([p]),total=stats(),c=new Float32Array(p.length),z=new Float32Array(p.length);
  const unsnapped=new Float32Array(p.length);
  assert(a.d.step===own.step && b.d.step===step);
  assert(axes.every(k=>a.d.lo[k]===own.lo[k] && b.d.lo[k]===lo[k]));
  const diagnostics={ties:[0,0],maxFloatMm:[0,0],snapEffectSum:axes.map(()=>0)};
  for(const [l,row] of [a,b].entries()){
    const {step,lo}=row.d,out=l?z:c;
    for(let i=0;i<p.length;i++){
      const k=i%3,x=p[i],q=row.pos[4*Math.floor(i/3)+k];
      assert(q===nearest(x,lo[k],step),'non-nearest code');
      if((x-lo[k])/step%1===.5)diagnostics.ties[l]++;
      const exact=q*step+lo[k];
      out[i]=exact;
      diagnostics.maxFloatMm[l]=Math.max(diagnostics.maxFloatMm[l],1000*Math.abs(exact-out[i]));
      if(l){
        unsnapped[i]=nearest(x,frame.lo[k],frame.step)*frame.step+frame.lo[k];
        diagnostics.snapEffectSum[k]+=1000*(z[i]-unsnapped[i]);
      }
    }
  }
  for(let i=0;i<p.length;i+=3)addVertex(total,p,c,z,i);
  return {p,c,b:z,unsnapped,index,total,diagnostics,stepMm:round(own.step*1000),
    originDeltaMm:lo.map((x,k)=>round(1000*(x-own.lo[k])))};
}

function diagnostics(draws){
  const n=draws.reduce((s,d)=>s+d.total.n,0);
  return {ties:[0,1].map(l=>draws.reduce((s,d)=>s+d.diagnostics.ties[l],0)),
    maxFloatMm:[0,1].map(l=>round(Math.max(...draws.map(d=>d.diagnostics.maxFloatMm[l])))),
    meanSnapEffectMm:axes.map(k=>round(draws.reduce((s,d)=>s+d.diagnostics.snapEffectSum[k],0)/n))};
}
function census({draws,tiles}){
  const byClass=axes.filter(k=>draws.some(d=>d.cls===k)).map(cls=>{
    const groups=tiles.flat().filter(g=>g.cls===cls),rows=groups.flatMap(g=>g.draws);
    return {cls,draws:rows.length,...diagnostics(rows),...summary(groups.map(g=>g.total).reduce(merge,stats())),
      screen:screen(groups.map(g=>g.total))};
  });
  const clusters=tiles.map(t=>t.map(g=>g.total).reduce(merge,stats()));
  return {draws:draws.length,byClass,screen:screen(clusters),...diagnostics(draws),
    ...summary(clusters.reduce(merge,stats())),
    tiles:tiles.map(t=>t.map(({total,draws,...frame})=>({...frame,...diagnostics(draws),...summary(total),
      draws:draws.map(d=>({stepMm:d.stepMm,originDeltaMm:d.originDeltaMm,...summary(d.total)}))})))};
}

const W=2541,H=1055,F=H/(2*Math.tan(Math.PI/8)),stride=8,offset=4.5;
const nx=Math.ceil((W-offset)/stride),ny=Math.ceil((H-offset)/stride);
const unit=p=>p.map(v=>v/Math.hypot(...p));
export function camera({eye,target}){
  const [x,y,z]=unit(target.map((v,i)=>v-eye[i])),[r,s]=unit([y,-x,0]);
  // Homogeneous screen coordinates. Input axes are east, up, south.
  return (p,i,o,out,j)=>{
    const e=o[0]-eye[0]+p[i],n=o[1]-eye[1]-p[i+2],u=o[2]-eye[2]+p[i+1];
    const depth=x*e+y*n+z*u;
    out[j]=W*.5*depth+F*(r*e+s*n);
    out[j+1]=H*.5*depth-F*(z*s*e-z*r*n+(y*r-x*s)*u);
    out[j+2]=depth;
  };
}
function inside(v,i){
  const x=v[i],y=v[i+1],z=v[i+2];
  return z>=.5 && z<=9000 && x>=0 && x<=W*z && y>=0 && y<=H*z;
}
export function projectVertices(draws,project,arm){
  for(const d of draws){
    d.positions=d[arm];
    const p=d.positions,v=d.v??=new Float64Array(p.length);
    for(let i=0;i<p.length;i+=3)project(p,i,d.origin,v,i);
  }
}
function stepA(draws,project,view){
  const peak={facade:0,geometry:0},q=new Float64Array(9);
  for(const d of draws){
    const cls=d.cls===2?'facade':'geometry';
    for(let j=0;j<d.p.length;j+=3){
      project(d.p,j,d.origin,q,0);
      if(!inside(q,0))continue;
      project(d.c,j,d.origin,q,3); project(d.b,j,d.origin,q,6);
      peak[cls]=Math.max(peak[cls],Math.hypot(q[3]/q[5]-q[6]/q[8],q[4]/q[5]-q[7]/q[8]));
    }
  }
  for(const cls in peak)assert(Math.abs(peak[cls]-view[cls].classicBake.max)<1e-8,'Step A discrepancy');
  return peak;
}
// A point (x,y,1) on the screen has world barycentrics proportional to
// dot(point, B cross C), dot(point, C cross A), dot(point, A cross B).
// These work across the eye plane too. Test depth in metres after intersection.
export function raster(draws,vertices=null){
  const grid=!vertices,hits=grid?new Array(nx*ny).fill(null):null;
  const scale=grid?stride:1,shift=grid?offset:0,width=grid?nx:W,height=grid?ny:H;
  for(const d of draws){
    const {v,index}=d;
    for(let t=0;t<index.length;t+=3){
      const i=index[t]*3,j=index[t+1]*3,k=index[t+2]*3;
      const ax=v[i],ay=v[i+1],az=v[i+2],bx=v[j],by=v[j+1],bz=v[j+2],cx=v[k],cy=v[k+1],cz=v[k+2];
      if(Math.max(az,bz,cz)<.5 || Math.min(az,bz,cz)>9000 ||
         Math.max(ax,bx,cx)<0 || Math.max(ay,by,cy)<0 ||
         Math.min(ax-W*az,bx-W*bz,cx-W*cz)>0 || Math.min(ay-H*az,by-H*bz,cy-H*cz)>0)continue;
      // Reject collapsed lattice triangles before perspective roundoff can
      // give them a spurious orientation or mark an isolated corner visible.
      const p=d.positions;
      const ex=p[j]-p[i],ey=p[j+1]-p[i+1],ez=p[j+2]-p[i+2];
      const fx=p[k]-p[i],fy=p[k+1]-p[i+1],fz=p[k+2]-p[i+2];
      if(ey*fz===ez*fy && ez*fx===ex*fz && ex*fy===ey*fx)continue;
      const ux=by*cz-bz*cy,uy=bz*cx-bx*cz,uz=bx*cy-by*cx;
      const det=ax*ux+ay*uy+az*uz;
      if(!det || (!d.double && det>0))continue;
      if(grid && d.front)d.front[index[t]]=d.front[index[t+1]]=d.front[index[t+2]]=1;
      const vx=cy*az-cz*ay,vy=cz*ax-cx*az,vz=cx*ay-cy*ax;
      const wx=ay*bz-az*by,wy=az*bx-ax*bz,wz=ax*by-ay*bx;
      let left=0,top=0,right=width-1,bottom=height-1;
      if(Math.min(az,bz,cz)>0){
        const x=ax/az,y=ay/az,X=bx/bz,Y=by/bz,h=cx/cz,l=cy/cz;
        left=Math.max(0,Math.floor((Math.min(x,X,h)-shift)/scale));
        right=Math.min(right,Math.floor((Math.max(x,X,h)-shift)/scale));
        top=Math.max(0,Math.floor((Math.min(y,Y,l)-shift)/scale));
        bottom=Math.min(bottom,Math.floor((Math.max(y,Y,l)-shift)/scale));
      }
      for(let row=top;row<=bottom;row++)for(let col=left;col<=right;col++){
        const cell=row*width+col;
        for(let a=grid?0:vertices.head[cell];a>=0;a=grid?-1:vertices.next[a]){
          if(!grid && vertices.hidden[a])continue;
          const x=grid?col*scale+shift:vertices.x[a],y=grid?row*scale+shift:vertices.y[a];
          const u=ux*x+uy*y+uz,vv=vx*x+vy*y+vz,w=wx*x+wy*y+wz;
          if(det<0?Math.max(u,vv,w)>0:Math.min(u,vv,w)<0)continue;
          const sum=u+vv+w,depth=det/sum;
          if(!(depth>=.5 && depth<=9000))continue;
          if(grid){
            if(!hits[cell]||depth<hits[cell].depth)hits[cell]={d,t,depth,weights:[u/sum,vv/sum,w/sum]};
          }else if(depth<vertices.z[a]-1e-6)vertices.hidden[a]=1;
        }
      }
    }
  }
  return hits;
}
// Bin the exact rays through front-facing classic vertices by pixel to prune
// triangle tests. Do not substitute the pixel-centre depth for the vertex depth.
export function visible(draws){
  let n=0;
  for(const d of draws)for(let j=0;j<d.front.length;j++)if(d.front[j] && inside(d.v,j*3))n++;
  const head=new Int32Array(W*H).fill(-1),next=new Int32Array(n),hidden=new Uint8Array(n);
  const x=new Float64Array(n),y=new Float64Array(n),z=new Float64Array(n);
  let a=0;
  for(const d of draws)for(let j=0;j<d.front.length;j++){
    const i=3*j;
    if(!d.front[j] || !inside(d.v,i))continue;
    z[a]=d.v[i+2]; x[a]=d.v[i]/z[a]; y[a]=d.v[i+1]/z[a];
    const cell=Math.min(H-1,Math.floor(y[a]))*W+Math.min(W-1,Math.floor(x[a]));
    next[a]=head[cell]; head[cell]=a++;
  }
  raster(draws,{head,next,hidden,x,y,z});
  a=0;
  const total=stats(),rows=[];
  for(const d of draws){
    const s=stats(),vertices=[];
    for(let j=0;j<d.front.length;j++){
      const i=3*j;
      if(!d.front[j] || !inside(d.v,i) || hidden[a++])continue;
      addVertex(s,d.p,d.c,d.b,i);
      const delta=[];
      for(const [p,q] of [[d.c,d.p],[d.b,d.p],[d.b,d.c]])for(const k of axes)delta.push(round(1000*(p[i+k]-q[i+k])));
      vertices.push(delta);
    }
    d.front=null;
    if(s.n){
      merge(total,s);
      rows.push({cls:d.cls,stepMm:d.stepMm,allMean:d.total.sum.map(v=>round(v/d.total.n)),...summary(s),vertices});
    }
  }
  assert(a===n && total.n>0);
  return {frontInFrustum:n,...summary(total),draws:rows};
}
// E review regions in full-frame pixels, right and bottom exclusive.
const regions=[
  [[1573,245,1829,757],[1573,245,1653,757],[1749,245,1829,757]],
  [[2029,108,2541,620],[2029,108,2109,620],[2461,108,2541,620],[2029,0,2541,H]],
  [[1839,502,1871,765],[1855,502,2111,765]],
  [[1790,345,2302,857],[392,799,904,H]]
];
function transport({d,t,weights,depth},project,cell){
  const x=(cell%nx)*stride+offset,y=Math.floor(cell/nx)*stride+offset;
  const points=[d.p,d.c,d.b,d.unsnapped].map(p=>axes.map(a=>
    weights.reduce((s,w,j)=>s+w*p[3*d.index[t+j]+a],0)));
  const q=points.map(p=>{
    const v=[];
    project(p,0,d.origin,v,0);
    return [v[0]/v[2],v[1]/v[2],v[2]];
  });
  const [p,c,b,u]=q;
  assert(Math.hypot(c[0]-x,c[1]-y,c[2]-depth)<1e-5,'classic round trip');
  const dx=b[0]-c[0],dy=b[1]-c[1];
  return {x,y,depth,dx,dy,px:Math.hypot(dx,dy),classicDx:c[0]-p[0],classicDy:c[1]-p[1],
    bakeDx:b[0]-p[0],bakeDy:b[1]-p[1],noSnapDx:u[0]-c[0],noSnapDy:u[1]-c[1],
    ...Object.fromEntries(axes.map(k=>['mm'+'XYZ'[k],1000*(points[2][k]-points[1][k])]))};
}
function distribution(rows){
  if(!rows.length)return {n:0};
  const result={n:rows.length};
  for(const k of Object.keys(rows[0])){
    if(k==='x'||k==='y')continue;
    const values=rows.map(r=>r[k]).sort((a,b)=>a-b);
    result[k]=[0,.1,.5,.9,1].map(p=>round(values[Math.max(0,Math.ceil(p*values.length)-1)]));
  }
  return result;
}
function evidence(hit,row,project){
  const {d,t,weights}=hit;
  const corners=axes.map(k=>{
    const i=3*d.index[t+k],v=[];
    project(d.p,i,d.origin,v,0);
    const delta=p=>axes.map(a=>round((p[i+a]-d.p[i+a])*1000));
    return {sourceDepth:round(v[2]),sourceInFrustum:inside(v,0),weight:round(weights[k]),
      classicMm:delta(d.c),bakeMm:delta(d.b)};
  });
  return {...Object.fromEntries(Object.entries(row).map(([k,v])=>[k,round(v)])),
    cls:d.cls,corners,drawMean:d.total.sum.map(x=>round(x/d.total.n)),stepMm:d.stepMm,
    sharedStepMm:d.sharedStepMm,originDeltaMm:d.originDeltaMm};
}
function surfaces(draws,classic,bake,project,regions){
  const stable=[],hits=[],all=[];
  let alpha=0,bakeHits=0;
  const covered=new Map();
  for(const [cell,h] of classic.entries()){
    const b=bake[cell];
    if(b)bakeHits++;
    if(!h)continue;
    const row=transport(h,project,cell);
    all.push(row);
    if(!covered.has(h.d))covered.set(h.d,[]);
    covered.get(h.d).push(row);
    if(!b || h.d!==b.d || h.t!==b.t)continue;
    if(h.d.alpha)alpha++;
    stable.push(row); hits.push(h);
  }
  function sample(rect){
    const [l,t,r,b]=rect,rows=[],owners=new Set();
    let peak=-1;
    for(const [i,p] of stable.entries()){
      if(p.x<l||p.x>=r||p.y<t||p.y>=b)continue;
      rows.push(p); owners.add(hits[i].d);
      if(peak<0 || p.px>stable[peak].px)peak=i;
    }
    assert(rows.length);
    return {rect,...distribution(rows),draws:owners.size,peak:evidence(hits[peak],stable[peak],project)};
  }
  return {rays:classic.length,bakeHits,classic:distribution(all),alphaStable:alpha,
    stable:sample([0,0,W,H]),regions:regions.map(sample),
    coveredDraws:draws.filter(d=>covered.has(d)).map(d=>({cls:d.cls,stepMm:d.stepMm,
      sharedStepMm:d.sharedStepMm,...summary(d.total),surface:distribution(covered.get(d))}))};
}
function viewReport(draws,view,i){
  const project=camera(view),vertexMaxPx=stepA(draws,project,view);
  projectVertices(draws,project,'c');
  for(const d of draws)d.front=new Uint8Array(d.total.n);
  const classic=raster(draws),vertices=visible(draws);
  projectVertices(draws,project,'b');
  const surface=surfaces(draws,classic,raster(draws),project,regions[i]);
  return {vertexMaxPx,vertices,surface};
}

async function main(){
  const data=await load(process.argv[2]),report=census(data);
  const ref=JSON.parse(read(new URL('../results_r24e0/shift.json',import.meta.url)));
  assert(ref.width===W && ref.height===H && ref.verticalFov===45 && ref.views.length===4);
  const views=ref.views.map((v,i)=>viewReport(data.draws,v,i));
  const output={label:'LOCAL-MEASURED',method:{
    columns,units:'mm, tile-local Three x east, y up, z south. Differences left minus right. min/max signed, signedPeak retains the sign at greatest magnitude, sd population.',
    histLowerEdges:bins,hist:'below first edge, then lower inclusive bins ending with overflow',
    order:'L2 index order, class, source draw, local vertex. Views F1 to F4. Filtered arrays omit empty rows.',
    frames:'cls 0 geometry, 2 facade. originDeltaMm = shared minus classic minimum. snapMm = shared minus unsnapped class minimum. meanSnapEffectMm includes step recomputation.',
    screen:'Vertex-weighted mean, tile cluster sandwich SE with m/(m-1) correction. Flag absolute mean above 3 SE and 1e-9 mm. Descriptive only.',
    checks:'273 pins, matching topology and UV bytes, frame and nearest codes for both layouts, Step A maxima, classic ray reprojection.',
    vertices:'Classic in-frustum front or double-sided vertices. Exact ray at each vertex, nearest triangle, 1e-6 m tie tolerance. Raw rows follow columns.',
    surface:'8 px grid from (4.5,4.5). Nearest hits independently per layout, .5 to 9000 m, material sidedness. No alpha discard, polygon offset or MSAA. Stable = same triangle at same ray. Reproject classic hit with fixed barycentrics.',
    ranges:'Surface arrays min, p10, p50, p90, max. Depth metres. dx right, dy down in px, bake minus classic. classic/bake Dx,Dy relative to source. noSnap relative to classic. Rectangles half-open.',
    diagnostics:'ties and maxFloatMm (final f32 decode error) in layout order 0,2. All stats computed before rounding.'},
    ...report,views};
  const json=JSON.stringify(output,(_,v)=>{
    if(typeof v==='number')assert(Number.isFinite(v));
    return v;
  });
  // Keep one record per line for long lists of anonymous samples and draws.
  process.stdout.write(json.replaceAll('},{','},\n{').replaceAll('],[','],\n[')+'\n');
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)await main();
