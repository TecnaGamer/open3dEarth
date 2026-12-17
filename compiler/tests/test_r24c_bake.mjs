import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {readBlob} from '../instr/js/core_glue.mjs';

import {brotliDecompressSync} from 'node:zlib';
import {readO3I} from '../instr/js/o3i_read.mjs';
import {decodeGeo2} from '../instr/js/geo2_decode.mjs';
import {hgrdDecode} from '../instr/js/geom_l0.mjs';
import {facadeMeshes} from '../instr/js/reader_hook.mjs';
import {oracle} from './r26e_oracle.mjs';
import {decodeRecords} from '../instr/js/o3i_facade.mjs';
import {setMath} from '../instr/js/facade_expand.mjs';
import {checkFrame} from '../instr/js/frame_check.mjs';

const [site,build]=process.argv.slice(2);
const tables=JSON.parse(readFileSync(site+'/instr/facade_tables.json'));
async function reference(n){
  const bytes=brotliDecompressSync(readFileSync(site+'/tiles/fellspoint/'+build+'/'+n.ob.file));
  const obj=await readO3I(bytes,new Set(['GEO2','HGRD','GMAT','FACD','FMAT','BSHL','IDS ']),n.ob.root);
  const by=Object.fromEntries(obj.chunks.map(c=>[c.type,c.payload])),refs=[];
  if(by.GEO2){
    const g=decodeGeo2(by.GEO2);assert.equal(g.qUm,1000);
    refs[0]=checkFrame(0,n.lvl,g.meshes,{uvUnits:g.uvUnits});
  }
  if(by.HGRD)refs[1]=checkFrame(1,n.lvl,hgrdDecode(by.HGRD));
  if(n.fac)refs[2]=checkFrame(2,n.lvl,facadeMeshes(by.FACD,by.BSHL,by.FMAT,tables,n.fac.origin).meshes);
  if(n.fac){
    const args=[by.FACD,by.BSHL,by.FMAT],ids=decodeRecords(by['IDS ']);
    const draws=oracle(args,tables,n.fac.origin);
    refs.features=new Map(draws.map(d=>[d.src,d.rows.map(row=>ids[row])]));
  }
  return refs;
}

const query='core=1&bake=1',key=d=>d.class+'/'+d.src;
async function checkTile(T,plain,baked,parsed,n){
  const refs=await reference(n),errors=refs.map(()=>[0,0,0]);
  const {chunks,draws,names,frames}=parsed;
  assert.equal(baked.length,chunks.length,'one mesh per chunk');
  assert.equal(new Set(baked.map(x=>x.geometry)).size,chunks.length);
  const old=new Map(plain.map(x=>[key(x.userData.draw),x]));
  assert.equal(old.size,draws.length);
  const point=new T.Vector3();
  for(const [i,x] of baked.entries()){
    const c=chunks[i],g=x.geometry,f=frames[c.frame];
    assert.equal(x.scale.x,f.step);
    assert.equal(x.userData.wb,c.bytes);
    assert.equal(x.material.length,c.nDraws,'dense materials');
    assert.equal(g.groups.length,c.nDraws,'group count');
    assert.equal(x.userData.ng,c.nDraws);
    for(const [k,group] of g.groups.entries()){
      const d=draws[c.firstDraw+k],y=old.get(key(d)),h=y.geometry,p=y.userData.draw;
      assert.deepEqual(group,{start:d.idxStart,count:d.idxCount,materialIndex:k},'group ordinal');
      assert.equal(x.material[k],y.material,'base identity');
      assert.equal(y.material.name,names[d.material]);
      assert.equal(key(x.userData.draws[k]),key(d));
      if(y.material.aoMap&&g.attributes.uv)assert.equal(g.attributes.uv2,g.attributes.uv);
      assert.equal(d.vtxCount,p.vtxCount);assert.equal(d.idxCount,p.idxCount);
      for(let j=0;j<d.idxCount;j++)
        assert.equal(g.index.array[d.idxStart+j]-d.vtxBase,h.index.array[p.idxStart+j]-p.vtxBase);
      for(const name of ['normal','uv']){
        const a=g.attributes[name],b=h.attributes[name];
        if(!b){assert.ok(!a);continue;}
        assert.equal(a.array.constructor,b.array.constructor);
        const slice=(attr,v)=>attr.array.subarray(v*attr.itemSize,(v+d.vtxCount)*attr.itemSize);
        assert.deepEqual(slice(a,d.vtxBase),slice(b,p.vtxBase));
      }
      const source=refs[d.class].meshes[d.src].source,e=errors[d.class];
      assert.equal(source.length,3*d.vtxCount);
      const [east,north,up]=(d.class===2?n.fac:n.geo).origin;
      for(const [mesh,record] of [[x,d],[y,p]]){
        assert.deepEqual(mesh.position.toArray(),record.lo.map((v,i)=>v+[east,up,-north][i]));
        assert.deepEqual(mesh.scale.toArray(),Array(3).fill(record.step));
      }
      for(let j=0;j<d.vtxCount;j++){
        point.fromBufferAttribute(g.attributes.position,d.vtxBase+j);
        assert.ok(g.boundingBox.containsPoint(point)&&point.distanceTo(g.boundingSphere.center)<=g.boundingSphere.radius,'chunk enclosure');
        for(let a=0;a<3;a++){
          const exact=source[3*j+a];
          const v0=Math.fround(h.attributes.position.array[4*(p.vtxBase+j)+a]*p.step+p.lo[a]);
          const v2=Math.fround(g.attributes.position.array[4*(d.vtxBase+j)+a]*f.step+f.lo[a]);
          e[0]=Math.max(e[0],Math.abs(v0-exact));
          e[1]=Math.max(e[1],Math.abs(v2-exact));
          e[2]=Math.max(e[2],Math.abs(v0-v2));
        }
      }
    }
  }
  errors.forEach(([e0,e2,cross],cls)=>{
    const {limit,max_err_um}=refs[cls].report;
    assert.equal(Math.ceil(e2*1e6),max_err_um);
    assert.ok(Math.max(e0,e2)*1e6<=limit,'D2 '+n.id+' '+cls+' '+[e0,e2]);
    assert.ok(cross<=e0+e2,'derived difference');
  });
  return {errors:errors.map(row=>row.map(x=>x*1000)),features:refs.features};
}

// Uniform surface-area sampling on the classic mesh. No filtering on either raycast result.
function rays(T,a,b,n,m,parsed,old,features){
  const {frames}=parsed;
  let seed=0x2468ace,area=0,ambiguous=0,max=0;
  const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
  const tri=new T.Triangle(),normal=new T.Vector3(),origin=new T.Vector3(),bc=new T.Vector3();
  const step=cls=>frames.find(f=>f.class===cls).step;
  function triangle(x,j){
    const g=x.geometry,ii=g.index.array;
    tri.setFromAttributeAndIndices(g.attributes.position,ii[j],ii[j+1],ii[j+2]);
    for(const p of [tri.a,tri.b,tri.c])p.applyMatrix4(x.matrixWorld);
    return tri;
  }
  // Independent lookup by triangle interval, never by hit.face.materialIndex.
  function lookup(tile,blob){
    const byMesh=new Map(),byKey=new Map();
    blob.draws.forEach((d,i)=>{
      const x=tile.warmM[blob.header.layout?d.chunk:i];
      if(!byMesh.has(x))byMesh.set(x,[]);
      byMesh.get(x).push(d);byKey.set(key(d),{x,d});
    });
    return {byKey,identify(hit,stats){
      const j=hit.faceIndex*3;
      const d=byMesh.get(hit.object).find(r=>j>=r.idxStart&&j<r.idxStart+r.idxCount);
      const feature=d.class===2?features.get(d.src)[(j-d.idxStart)/3]:null;
      if(d.class===2)assert.ok(feature);
      const id={tile:tile.id,class:d.class,src:d.src,material:blob.names[d.material],feature};
      assert.deepEqual(stats.pick(hit),id,'pick interval');
      return d;
    }};
  }
  const left=lookup(n,old),right=lookup(m,parsed);
  const flips={};
  const counts={edge:0,tie:0,reverse:0,seam:0,origin:0,changed:0,stable:0,wrong:0,far:0};
  function nearEdge(h){
    triangle(h.object,h.faceIndex*3).getBarycoord(h.point,bc);
    return Math.min(bc.x,bc.y,bc.z)<.02;
  }
  // Compare corresponding triangles in world space. Only a measured
  // crossing of the ray origin or a projected edge can excuse a lost face.
  function crossing(ray,h,d,to){
    const j=h.faceIndex*3,{x,d:p}=to.byKey.get(key(d));
    const u=triangle(h.object,j).clone(),v=triangle(x,p.idxStart+j-d.idxStart);
    const movement=Math.max(u.a.distanceTo(v.a),u.b.distanceTo(v.b),u.c.distanceTo(v.c));
    if(ray.intersectTriangle(v.a,v.b,v.c,false,new T.Vector3()))return null;
    if(v.closestPointToPoint(ray.origin,new T.Vector3()).distanceTo(ray.origin)<=movement)return 'origin';
    for(const [a,b] of [[u.a,u.b],[u.b,u.c],[u.c,u.a]])
      if(ray.distanceSqToSegment(a,b)<=movement*movement)return 'seam';
    return null;
  }
  const surfaces=n.warmM.map(x=>{
    const {start,count}=x.geometry.drawRange,ends=new Float64Array(count/3);
    for(let j=0;j<count;j+=3)ends[j/3]=area+=triangle(x,start+j).getArea();
    return {x,start,ends};
  });
  assert.ok(area>0);
  for(let i=0;i<1000;i++){
    const target=rand()*area,{x,start,ends}=surfaces.find(s=>s.ends.at(-1)>target);
    let lo=0,hi=ends.length;
    while(lo<hi){const mid=(lo+hi)>>1;if(ends[mid]<=target)lo=mid+1;else hi=mid;}
    triangle(x,start+3*lo);
    const unit=step(x.userData.draw.class);
    tri.getNormal(normal);tri.getMidpoint(origin).addScaledVector(normal,4*unit);
    const ray=new T.Raycaster(origin,normal.negate());
    const hits=ray.intersectObject(n.obj),other=ray.intersectObject(m.obj);
    assert.equal(!!hits.length,!!other.length,'hit/miss '+n.id);
    const h=hits[0],r=other[0];
    assert.ok(h,'classic interior');
    const d=left.identify(h,a),p=right.identify(r,b),scale=step(d.class);
    const changed=key(d)!==key(p),distance=h.point.distanceTo(r.point)/scale;
    if(changed)counts.changed++;
    let reason;
    if(nearEdge(h))reason='edge';
    else if(hits[1]?.distance-h.distance<=3*scale)reason='tie';
    else if(nearEdge(r)||other[1]?.distance-r.distance<=3*step(p.class))reason='reverse';
    else reason=crossing(ray.ray,h,d,right)||crossing(ray.ray,r,p,left);
    if(reason){counts[reason]++;if(changed)flips[reason]=(flips[reason]||0)+1;ambiguous++;continue;}
    counts.stable++;
    if(changed||distance>2){
      console.log('unstable',n.id,i,key(d),key(p),distance,h.distance,r.distance);
      if(changed)counts.wrong++;
      if(distance>2)counts.far++;
    }
    max=Math.max(max,distance);
  }
  return {...counts,flips,ambiguous,max};
}

export async function run(ctx){
  const {T,open,meshes,view}=ctx;
  const {instance:{exports:e}}=await WebAssembly.instantiate(readFileSync(site+'/instr/o3e_reader.wasm'));
  setMath({sin:e.o3e_sin,cos:e.o3e_cos,atan2:e.o3e_atan2,hypot:e.o3e_hypot,sqrt:Math.sqrt});
  const cache=new Map(),textures=new Map();
  function material(name,r){
    if(!cache.has(name))cache.set(name,view.material(name,r,url=>{
      if(!textures.has(url))textures.set(url,new T.Texture());
      return textures.get(url);
    }));
    return cache.get(name);
  }
  const checkLayout=layout=>m=>{if(m.type==='tile')assert.equal(m.layout,layout,'request layout');};
  const a=await open('core=1&bake=0&fix=8,10,11','',{material,request:checkLayout(0)});
  const b=await open(query+'&sms=1.5&prof=1&fade=200','',{material,request:checkLayout(2)});
  assert.ok(!a.S.fix.includes(11));
  const counts=[[],[],[]];
  let triangles=0;const report=[];
  for(let i=0;i<33;i++){
    const n=await a.load(i),m=await b.load(i);
    const parsed=readBlob(b.blobs.get(i+1)),old=readBlob(a.blobs.get(i+1));
    const {header:h}=parsed;
    assert.equal(h.layout,2);assert.equal(h.triangles,old.header.triangles);
    triangles+=h.triangles;counts[n.lvl].push(h.nChunks);
    const {errors,features}=await checkTile(T,meshes(n),meshes(m),parsed,n);
    const picks=rays(T,a.S,b.S,n,m,parsed,old,features);
    report.push(picks);
    console.log('tile',JSON.stringify({id:n.id,errors,picks}));
  }
  console.log({counts,triangles,objects:b.S.core.objects});
  for(const arm of [a,b]){
    assert.deepEqual([arm.api.mem,arm.S.gpu().total,arm.bytes,arm.S.core.draws],[80507314,80507314,80507314,2251]);
    assert.equal(arm.S.core.badBlob,0);assert.deepEqual(arm.S.core.fallbacks,[]);
  }
  assert.equal(a.S.core.objects,2251);
  assert.equal(b.S.core.objects,b.S.core.chunks);
  assert.equal(b.vaos.size,b.S.core.objects);
  assert.deepEqual(b.S.core.bake,{on:true,ok:true,tiles2:33,tiles0:0,refused:[],noVerdict:0,demoted:0,transparent:0,groups:2251});
  const p=b.S.prof;
  assert.equal(p.groups.length,p.units.length);
  for(const stage of ['build','warm'])assert.equal(p.groups.reduce((s,g,i)=>s+(p.units[i][0]===stage?g:0),0),2251);
  await a.close();await b.close();
  await extras(ctx,b);
  // Original classic ambiguity is a property of the frozen corpus, even
  // without rendering layout 2. Pin coverage so it cannot silently drift.
  assert.deepEqual(report.map(p=>p.edge+p.tie),
    [218,173,187,226,275,237,226,307,11,0,2,3,0,5,0,4,0,0,2,2,1,1,0,2,3,2,5,4,0,2,6,1,0]);
  assert.deepEqual(report.map(p=>p.ambiguous),
    [218,173,187,226,275,237,226,307,17,0,2,3,0,7,0,4,0,0,3,2,1,2,0,2,3,4,5,4,1,2,8,1,0]);
  assert.equal(report.reduce((sum,p)=>sum+p.changed,0),13,'all changes accounted for');
  assert.ok(report.every(p=>p.wrong===0&&p.far===0&&p.max<=2),'stable ray identity and distance');
}

function fade(api,n){
  const slot=api.slotGet(),base=n.warmM.map(x=>x.material);
  api.fadeSet(n,slot);
  n.warmM.forEach((x,i)=>{
    const originals=[].concat(base[i]),clones=[].concat(x.material);
    assert.equal(clones.length,originals.length);
    originals.forEach((m,k)=>{
      assert.notEqual(clones[k],m);assert.equal(clones[k],slot.mats[m.name]);
      assert.equal(x.customDepthMaterial,m.alphaTest>0?undefined:slot.depth);
    });
  });
  api.fadeClear(n);
  n.warmM.forEach((x,i)=>assert.equal(x.material,base[i],'restore base array'));
}

async function extras(ctx,b){
  const {T,open,reader,boundaries,replay}=ctx;
  const n=b.api.nodes[8],sample=n.warmM.find(x=>x.material.length>1);
  // pickAt uses only visible tile roots, even though THREE raycasts hidden objects.
  const {cam}=b.api,g=sample.geometry,j=g.groups[0].start;
  const tri=new T.Triangle().setFromAttributeAndIndices(g.attributes.position,...g.index.array.subarray(j,j+3));
  const center=tri.getMidpoint(new T.Vector3()).applyMatrix4(sample.matrixWorld);
  const normal=tri.getNormal(new T.Vector3()).transformDirection(sample.matrixWorld);
  cam.position.copy(center).addScaledVector(normal,1);cam.lookAt(center);cam.updateMatrixWorld();
  assert.equal(b.S.pickAt(0,0),null);
  n.obj.visible=true;
  const ray=new T.Raycaster();ray.setFromCamera(new T.Vector2(),cam);
  const expected=b.S.pick(ray.intersectObject(n.obj)[0]);
  assert.ok(expected);assert.deepEqual(b.S.pickAt(0,0),expected);
  n.obj.visible=false;
  fade(b.api,n);
  const maps=sample.material.map(m=>{const t=m.map=new T.Texture();t.userData.o3=0;return t;});
  const tile={warmM:[sample]};b.api.texNeed(tile);
  assert.deepEqual(tile.warmT,maps,'all textures');
  const initial=sample.position.clone(),part=readBlob(b.blobs.get(9));
  const c=part.chunks[n.warmM.indexOf(sample)];
  // Valid blobs have bit-identical frame and draw values. Poison only the parsed
  // draw here to test which record controls the grouped transform.
  part.draws[c.firstDraw].lo=[1e9,0,0];
  const o=new T.Group();
  b.api.chunkBuild({m:{core:part,blob:b.blobs.get(9)},o,n,ci:n.warmM.indexOf(sample),fb:0,gb:0});
  assert.ok(o.children[0].position.equals(initial),'frame authority');

  boundaries(reader);
  const grouped=replay(reader,'&sms=0.18',[[0,[0,0,0]]],4,w=>{
    const tick=w.tick;
    w.tick=f=>{for(const x of w.queue[0].warmM)x.userData.ng=5;tick(f);};
  });
  assert.equal(grouped.frames[0],1,'adaptive group cost');
  for(const flag of [0,1]){
    let cheap,seen=0;
    const arm=await open('core=1&bake='+flag+'&warmup=1&fix=10,13,14','',{
      source:s=>s.replace('renderer.compile(WS,cam);','globalThis.bootCheap=WS.children.find(x=>x.material===cheap);renderer.compile(WS,cam);'),
      render(x,scene){
        assert.ok(scene.overrideMaterial?.isShaderMaterial);
        assert.equal(x.material,scene.overrideMaterial,'collapse materials');
        assert.equal(x.geometry.drawRange.count,3,'warm triangle');cheap=x.material;seen++;
      }
    });
    const m=await arm.load(8),api=arm.api;
    assert.equal(seen,m.warmM.length);assert.equal(bootCheap.material,cheap);
    assert.equal(bootCheap.geometry.attributes.position.count,3);
    const previous=api.Lk.scene.overrideMaterial=new T.MeshBasicMaterial();
    const saved=m.warmM.map(x=>[x.material,{...x.geometry.drawRange}]);
    api.renderer.render=()=>{throw Error('warm fault');};
    assert.throws(()=>api.warmRender(m.warmM),/warm fault/);
    assert.equal(api.Lk.scene.overrideMaterial,previous);
    m.warmM.forEach((x,i)=>{
      assert.equal(Array.isArray(x.material),!!flag);
      assert.equal(x.material,saved[i][0]);assert.deepEqual(x.geometry.drawRange,saved[i][1]);
      assert.equal(x.geometry.drawRange.count,flag?Infinity:x.userData.draw.idxCount);
    });
    await arm.close();
  }
  for(const [suffix,webgl1] of [['&fq=0',false],['',true]]){
    const arm=await open(query+suffix,'',{webgl1,request(m){if(m.type==='tile')assert.equal(m.layout,0);}});
    await arm.advance(arm.api.nodes[0]);
    assert.equal(arm.api.nodes[0].state,'failed');
    assert.match(arm.S.errors.join(),/unsupported/);
    assert.deepEqual([arm.S.core.fallbacks,arm.S.tilesLoaded,arm.api.mem],[[],0,0]);
    await arm.close();
  }
  await failures(ctx,b);
  await mixedScene(ctx);
}

async function failures({open,T},b){
  const noFit=await open(query,'',{
    json(url,ix){if(ix.nodes)ix.nodes[8].obj.bake={fits:false,layout:2};return ix;},
    request(m){if(m.type==='tile')assert.equal(m.layout,0,'non-fitting tile');}
  });
  await noFit.load(8);
  assert.equal(noFit.S.core.bake.tiles0,1);
  await noFit.close();
  for(const mode of ['message','downgrade','cap','stale']){
    const arm=await open(query,'',{
      json(url,ix){if(mode==='cap'&&ix.objects)ix.objects.bake.max_groups=1;return ix;},
      request(m){
        if(mode==='downgrade'&&m.type==='tile')m.layout=0;
        if(mode==='cap'&&m.core){assert.equal(m.core.maxGroups,1);return {...m,core:{...m.core,maxGroups:24}};}
      },
      reply(m){
        if(mode==='message'&&m.blob)m.layout=0;
        if(mode==='stale'&&m.blob){
          assert.equal(m.layout,2);
          m.stats.bake={asked:2,got:0,code:208};
        }
      }
    });
    const n=arm.api.nodes[8];await arm.advance(n);
    assert.deepEqual([n.state,arm.S.core.badBlob,arm.api.root.children.length],['failed',1,0],mode);
    await arm.close();
  }
  const {draws,chunks,names}=readBlob(b.blobs.get(9));
  const first=new Set(draws.slice(0,chunks[0].nDraws).map(d=>d.material));
  const late=names[draws.find(d=>!first.has(d.material)).material];
  const alpha=names[draws[chunks.find(c=>c.nDraws>1).firstDraw].material];
  for(const mode of ['transparent','library','alpha','all alpha','late failure']){
    const arm=await open(query+'&sms=1.5&fade=200','',{
      material(name){
        const m=new T.MeshStandardMaterial();m.name=name;
        m.transparent=mode==='transparent'&&name===late;
        if(mode==='all alpha'||(mode==='alpha'&&name===alpha))m.alphaTest=.5;
        return m;
      },
      source:s=>mode==='late failure'?s.replace('function chunkBuild(j){',
        "function chunkBuild(j){if(j.ci===1)throw Error('second chunk');"):s
    });
    const {api,S}=arm,n=api.nodes[8];
    if(mode==='library'){
      assert.equal(api.material(late).transparent,false);
      api.lib[late].transparent=true;
    }
    await arm.advance(n);
    if(mode==='all alpha'){
      assert.equal(n.state,'ready');
      assert.ok(n.warmM.some(x=>Array.isArray(x.material)&&x.material.length>1&&
        x.material.every(m=>m.alphaTest>0)));
      fade(api,n);
    }else if(mode==='alpha'){
      assert.equal(n.state,'ready');
      let mixed=0,i=0;
      for(const c of chunks){
        const mats=draws.slice(c.firstDraw,c.firstDraw+c.nDraws).map(d=>names[d.material]);
        if(mats.includes(alpha)&&mats.some(name=>name!==alpha)){
          mixed++;
          for(const name of mats)assert.equal(n.warmM[i++].material.name,name,'demoted');
        }else assert.deepEqual(n.warmM[i++].material.map(m=>m.name),mats);
      }
      assert.ok(mixed);assert.equal(S.core.bake.demoted,mixed);fade(api,n);
    }else{
      assert.deepEqual([n.state,api.root.children.length,api.mem],['failed',0,0],mode);
      assert.match(S.errors[0],mode==='late failure'?/second chunk/:/transparent-in-chunk/);
      if(mode==='transparent'||mode==='library'){
        assert.equal(S.core.bake.transparent,1);
        api.material(late).transparent=false;
        if(mode==='library')delete api.lib[late].transparent;
        await apiLoadOther(arm);
      }
    }
    await arm.close();
  }
}
async function apiLoadOther(arm){
  const other=arm.api.nodes[0];await arm.advance(other);
  assert.equal(other.state,'ready');assert.equal(arm.api.root.children.length,1);
}

async function mixedScene({open}){
  const wide=readFileSync(process.argv[5]);
  const classic=[0,4,8,9],injected=10;
  const arm=await open(query+'&prof=1&coreinject='+(injected+1),'',{
    wide,json(url,data){
      if(data.nodes){
        for(const i of classic)data.nodes[i].obj.bake.layout=0;
        delete data.nodes[9].obj.bake;
        const n=structuredClone(data.nodes[4]);
        n.id='1_1_1';n.children=[];n.geo.origin=[512,512,0];
        data.nodes.find(p=>p.id==='0_0_0').children.push(n.id);
        n.obj={file:'o/1_1_1.o3i.br',raw:wide.length,bytes:wide.length,sha256:createHash('sha256').update(wide).digest('hex'),root:wide.subarray(32,64).toString('hex'),bake:{layout:2,fits:true}};
        data.nodes.push(n);
      }else for(const name of ['0','256','512'])data[name]={};
      return data;
    }
  });
  const {S,api}=arm;
  let draws=0;
  for(let i=0;i<33;i++){
    if(i===injected){
      const before=api.mem;
      await arm.advance(api.nodes[i]);
      assert.equal(api.nodes[i].state,'failed');
      assert.match(S.errors.pop(),/inject .*901/);
      assert.equal(api.mem,before);
      assert.equal(api.root.children.length,i);
    }
    const n=await arm.load(i);
    for(const x of n.warmM){
      assert.equal(Array.isArray(x.material),!classic.includes(i),'mixed dispatch');
      draws+=x.userData.ng||1;
    }
    if(i===injected){
      const x=n.warmM[0],d=x.userData.draws[0];
      const pick=S.pick({object:x,face:{materialIndex:0},faceIndex:d.idxStart/3});
      assert.deepEqual([pick.tile,pick.class,pick.src,pick.material],[n.id,d.class,d.src,x.material[0].name]);
    }
  }
  assert.deepEqual([draws,S.gpu().total,api.mem],[2251,80507314,80507314]);
  await arm.load(33);
  assert.deepEqual(S.core.fallbacks,[]);
  assert.deepEqual(S.core.bake.refused,[{tile:'1_1_1',code:208}]);
  assert.deepEqual([S.core.bake.tiles2,S.core.bake.tiles0,S.core.bake.noVerdict,S.core.badBlob],[29,5,1,0]);
  const total=S.gpu().total;
  for(let k=0;k<100;k++){
    const i=k%2?1:0;api.evict(api.nodes[i]);await arm.load(i);
    assert.equal(S.gpu().total,total);arm.blobs.clear();
  }
  for(const n of api.nodes)api.evict(n);
  assert.equal(S.gpu().total+api.mem+arm.buffers.size+arm.vaos.size,0);
  const p=S.prof.methods;
  for(const name of ['Buffer','VertexArray'])assert.equal(p['create'+name].calls,p['delete'+name].calls);
  await arm.close();
  for(const version of [null,2]){
    const old=await open(query,'',{json(url,data){
      if(data.objects){if(version)data.objects.bake.v=version;else delete data.objects.bake;}
      return data;
    }});
    await old.load(0);assert.equal(old.S.core.bake.noVerdict,33);assert.equal(old.S.core.bake.tiles0,1);
    await old.close();
  }
}
