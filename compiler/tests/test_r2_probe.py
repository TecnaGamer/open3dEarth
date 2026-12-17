"""R2-4-pre, r147 scene objects with a deterministic GL recorder. No browser."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
GEN = ROOT / "research/places/r2/tools/make_probe_site.py"
READER = ROOT / "compiler/web/static/reader.js"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    base = tmp_path_factory.mktemp("probe")
    (base / "instr5").symlink_to(DATA / "instr5")
    out = base / "r2/probe"
    # No WASM execution in this fixture. The generator only links this path.
    wasm = base / "fixture.wasm"
    wasm.write_bytes(b"\0asm\1\0\0\0")
    cmd = [sys.executable, "-B", GEN, out, wasm]
    env = dict(os.environ, O3E_DATA_ROOT=str(base))
    head = subprocess.check_output(["git", "show", "093e794:compiler/web/static/reader.js"], cwd=ROOT)
    assert READER.read_bytes() == head
    subprocess.run(cmd, check=True, env=env)
    assert not (out / "reader.js").is_symlink()
    assert subprocess.run(cmd, env=env, capture_output=True).returncode != 0
    assert READER.read_bytes() == head
    return out


JS = r"""
const assert=require('node:assert/strict'),fs=require('node:fs');
const [site,reader,variant]=process.argv.slice(1);
const T=require(site+'/vendor/three.min.js');
assert.equal(T.REVISION,'147');
T.GLTFLoader=class {};
const source=fs.readFileSync(0,'utf8'),base=fs.readFileSync(reader,'utf8');
function run(src,arm,fail=false,heavy=false,flags=null){
  const trace=[],win={O3E_VIEW:{}};
  const query=flags??('?core=1&bake=0&fix=10,14&prof=1'+(arm?'&probe='+arm:''));
  let time=0;
  const body=src.replace('start();\n})();',`
    root=new THREE.Group();Lk={scene:new THREE.Scene(),sky:new THREE.Object3D()};
    Lk.scene.add(root);cam=new THREE.PerspectiveCamera();ctl={update(){}};
    motionStep=ringStep=evictRing=cancelStep=shadowStep=()=>{};
    const gl={createVertexArray(){},bufferData(){},drawElements(){}};
    const uploaded=new Set(),vaos=new Set();
    let scissor=false,compiled=null;
    gl.getExtension=()=>null;
    lib={};
    
    renderer={info:{programs:[],render:{}},getContext:()=>gl,
      compile(scene){
        scene.traverse(x=>{
          if(x.material?.isShaderMaterial){
            assert.equal(x.geometry.attributes.position.count,3);
            compiled=x.material;this.info.programs.push(compiled);
          }
        });
      },shadowMap:{needsUpdate:true},domElement:{},setScissor(){},setScissorTest(v){scissor=v;},
      render(scene){
        if(scene===WS)return;
        if(scissor&&!this.info.programs.length)this.info.programs.push('real');
        if(injectFailure&&scissor)throw Error('injected');
        const calls=[];
        scene.traverseVisible(x=>{
          if(!x.isMesh)return;
          const g=x.geometry,a=x.material;
          assert.equal(x.frustumCulled,!scissor);
          for(const b of new Set([g.index,...Object.values(g.attributes)]))if(!uploaded.has(b)){
            uploaded.add(b);gl.bufferData(0,b.array);
          }
          const key=g.id+'/'+(a.isShaderMaterial?'upload':'real');
          if(!vaos.has(key)){gl.createVertexArray();vaos.add(key);}
          for(const group of Array.isArray(a)?g.groups:[g.drawRange]){
            const m=Array.isArray(a)?a[group.materialIndex]:a;
            assert(m);
            if(m.isShaderMaterial){
              assert.equal(m,compiled);assert(scissor&&scene.overrideMaterial===m&&m.vertexShader.includes('normal+vec3(uv'));
            }
            const range=g.drawRange,start=Math.max(range.start,group.start);
            const count=Math.min(range.start+range.count,group.start+group.count,g.index.count)-start;
            if(count<=0)continue;
            gl.drawElements();
            calls.push([start,count,m.isShaderMaterial?'upload':m.name]);
          }
        });
        this.info.render={calls:calls.length,triangles:calls.reduce((s,r)=>s+r[1]/3,0)};
        trace.push(calls);
      }};
    installProfile(gl);bootCompile();
    const o=new THREE.Group();root.add(o);o.visible=false;
    const n={id:'2_0_0',loads:1,lvl:2,geo:{origin:[0,0,0]},kidsN:[],obj:o,state:'warm',warmI:0};
    const draws=[],chunks=[],blob=new ArrayBuffer(heavyFixture?6000000:8192);
    let baseOff=0;
    for(const size of (heavyFixture?[24,12,12]:[49,48])){
      const nv=heavyFixture?(chunks.length?65530:111400):size*3;
      chunks.push({firstDraw:draws.length,nDraws:size,fmt:7,is:2,nv,ni:size*3,
        posOff:baseOff,nrmOff:baseOff+nv*8,uvOff:baseOff+nv*12,idxOff:baseOff+nv*16,bytes:nv*16+size*6});
      const xyz=new Uint16Array(blob,baseOff,4*nv),indices=new Uint16Array(blob,baseOff+nv*16,size*3);
      for(let v=0;v<size*3;v++){
        xyz.set([1+v%3,4-v%3,5+v%3,99+v],4*v);
        indices[v]=v;
      }
      baseOff+=Math.ceil(chunks.at(-1).bytes/8)*8;
      for(let i=0;i<size;i++)draws.push({vtxBase:i*3,class:0,material:i%2,idxStart:3*i,idxCount:3,
        lo:[i*(chunks.length===1?10:10000),-i,7],step:i%2?3:2,qmin:[1,2,5],qmax:[3,4,7],rad2x4:12});
    }
    mats={o3e_v_asphalt:{name:'asphalt',aoMap:{}},a:{name:'a'},b:{name:'b',aoMap:{}}};
    const j={m:{core:{draws,chunks,names:['a','b']},blob},n,o,ci:0,gb:0};
    while(j.ci<chunks.length)chunkBuild(j);
    n.warmM=o.children.slice();warmQ.push(n);
    const before=n.warmM.map(x=>[x.material,{...x.geometry.drawRange}]);
    select=()=>{if(n.state==='ready'){curShow=[n];o.visible=true;}};
    if(injectFailure)assert.throws(()=>warmStep(),/injected/);
    else{
      for(let i=0;warmQ.length&&i<10;i++)frame(i);
      assert.equal(n.state,'ready');frame(12);
    }
    assert.equal(Lk.scene.overrideMaterial,null);assert(renderer.shadowMap.needsUpdate);
    n.warmM.forEach((x,i)=>{
      assert(x.frustumCulled&&x.material===before[i][0]);
      assert.deepEqual(x.geometry.drawRange,before[i][1]);
    });
    if(heavyFixture){
      n.obj=new THREE.Group();n.loads++;frame(13);
      assert.equal(S.prof.main.at(-1)[3][0]?.[2],2,'reused node');
    }
    window.result={p:S.prof,meshes:n.warmM,trace,stats:S.r0};
  })();`);
  Function('window','location','THREE','performance','requestAnimationFrame','assert','trace','injectFailure','navigator','heavyFixture',
    body)(win,{search:query},T,{now:()=>++time},()=>{},assert,trace,fail,{userAgent:''},heavy);
  return win.result;
}
const {p,meshes,trace,stats}=run(source,variant);
const grouped=!['P0','P4'].includes(variant),upload=['P3','P4'].includes(variant);
const builds=p.units.filter(r=>r[0]==='build'),warms=p.units.filter(r=>r[0]==='warm');
assert.equal(p.arm,variant);
assert.equal(p.bootPrograms,upload?1:0);
assert.deepEqual(p.programs,[[+upload,+upload],[+upload,+upload],...warms.map((_,i)=>[+(upload||i>0),1])]);
assert.equal(p.bufferData.length,p.units.length);
assert.deepEqual(p.parts.slice(0,2).map(a=>a[0][5]),[2646,2592]);
assert.deepEqual(p.parts.slice(2).map(a=>a[0][5]),variant==='P1b'?[2646,0,2592,0]:[5238,0]);
if(variant==='P1b'||variant==='P3'){
  const big=run(source,variant,false,true).p;
  if(variant==='P1b')assert.deepEqual(big.parts.slice(3).map(a=>a[0].slice(3)),
    [[1,24,1782544],[1,12,1048552],[1,12,1048552]]);
}
if(variant==='P2')assert.equal(new Set(meshes.flatMap(x=>x.material)).size,1);
assert.deepEqual(builds.map(r=>r[5]),grouped?[3,2]:[49,48],'build rows');
assert(builds.every(r=>r[4]===1+(grouped?r[5]:0)&&r[2]==='2_0_0'));
assert.equal(p.parts.length,p.units.length);
assert.deepEqual(p.requant,[...(grouped?[3,2]:[0,0]),...warms.map(()=>0)]);
assert.deepEqual(p.main.at(-1).slice(5),[97,97]);
assert.equal(p.createBuffer.length,p.units.length);
assert.deepEqual(p.parts.slice(2).map(a=>a[0][4]),variant==='P1b'?[24,25,24,24]:grouped?[73,24]:[96,1],'units');
assert.equal(warms.reduce((s,r)=>s+r[8],0),5238,'bytes');
assert.equal(warms.reduce((s,r)=>s+r[12],0),upload&&grouped?5:97,'draws');
assert.equal(stats.warmBytes,5238);
assert.equal(p.main.flatMap(r=>r[3]).length,1,'show');
assert.equal(p.main.at(-2)[3][0][0],'2_0_0');
assert(p.main.every(r=>r[1]>r[2]&&r[2]>0));
assert.equal(p.frames.find(r=>r[1]===p.main.at(-2)[0])[10],upload?meshes.length:0);
const visible=trace.at(-1);
assert.equal(visible.length,97);
assert.equal(new Set(visible.map(r=>r[2])).size,variant==='P2'?1:2,'materials');
for(let i=0;i<97;i++)assert.deepEqual(visible[i].slice(0,2),[3*(i<49?i:i-49),3]);
if(grouped){
  const g=meshes[0].geometry;
  assert.equal(g.groups.length,24,'split');
  assert.deepEqual(g.boundingBox.min.toArray(),[0,0,0]);assert.equal(g.boundingBox.max.x,79,'bounds');
  assert(g.boundingSphere.containsPoint(g.boundingBox.getCenter(new T.Vector3())));
  assert(g.attributes.uv2===g.attributes.uv&&g.attributes.uv.isFloat16BufferAttribute);
  assert(g.index===meshes[1].geometry.index);
}
if(variant==='P1a'){
  const control=run(source,'P0');
  assert.deepEqual(visible,control.trace.at(-1));
  let draw=0;
  for(const mesh of meshes){
    const g=mesh.geometry,step=mesh.scale.x;
    const originals=control.meshes.slice(draw,draw+g.groups.length);
    const bounds=originals.map(x=>x.geometry.boundingBox.clone().applyMatrix4(x.matrix));
    const union=bounds.reduce((b,x)=>b.union(x),new T.Box3());
    const extent=union.getSize(new T.Vector3()).toArray();
    assert.equal(step,Math.max(...originals.map(x=>x.scale.x),...extent.map(v=>v/65535)));
    assert.deepEqual(mesh.position.toArray(),union.min.toArray());
    assert(g.boundingBox.clone().applyMatrix4(mesh.matrix).max.distanceTo(union.max)<1e-8);
    for(const group of g.groups){
      const ref=control.meshes[draw++];
      for(let j=group.start;j<group.start+group.count;j++){
        const decode=x=>{
          const geom=x.geometry,v=geom.index.array[j],a=geom.attributes.position.array;
          return [new T.Vector3().fromArray(a,4*v).applyMatrix4(x.matrix),a[4*v+3]];
        };
        const [actual,w]=decode(mesh),[expected,pad]=decode(ref);
        assert.equal(w,pad);
        assert(actual.sub(expected).toArray().every(d=>Math.abs(d)<=step/2+1e-9),'placement');
      }
    }
  }
  assert.equal(draw,97);
}
if(upload){
  assert(trace[0].every(r=>r[1]===3&&r[2]==='upload'),'upload');
  run(source,variant,true);
}
if(variant==='P0'){
  for(const bad of ['probe=P5','core=0','sms=1','warmn=24','fix=10','prof=0','fade=1','warmiso=1','warmmb=3']){
    const q=new URLSearchParams('core=1&bake=0&fix=10,14&prof=1&probe=P0');
    q.set(...bad.split('='));
    assert.throws(()=>run(source,variant,false,false,'?'+q),/probe needs/);
  }
  const old=run(base,'');
  const bytes=(a,b)=>assert.equal(JSON.stringify(a),JSON.stringify(b));
  bytes(trace,old.trace);bytes(stats,old.stats);bytes(warms,old.p.units);
  bytes(p.frames,old.p.frames);bytes(p.methods,old.p.methods);
  const shape=x=>[x.matrix.elements,x.geometry.drawRange,x.geometry.boundingSphere,x.material.name,x.userData];
  bytes(meshes.map(shape),old.meshes.map(shape));
}
"""


def simulate(site, arm, source):
    return subprocess.run(["node", "-e", JS, site, READER, arm], input=source,
                          text=True, capture_output=True, timeout=20)


@pytest.mark.parametrize("arm", ["P0", "P1a", "P1b", "P2", "P3", "P4"])
def test_arm(site, arm):
    result = simulate(site, arm, (site / "reader.js").read_text())
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("arm,old,new", [
    ("P1a", "a.idxCount,mats.length", "a.idxCount,0"),
    ("P1a", "setDrawRange(d.idxStart,count)", "setDrawRange(d.idxStart,count-3)"),
    ("P1a", "if(uv&&selected.aoMap)", "if(false)"),
    ("P1b", "0.28*(bytes+", "0.028*(bytes+"),
    ("P1a", "next>WARM_N", "next>WARM_N+50"),
    ("P0", "chunkBuild=function(j)", "if(grouped)chunkBuild=function(j)"),
    ("P4", "scene.overrideMaterial=cheap;", ""),
    ("P1a", "end-start-h", "end-renderStart"),
    ("P2", "(shared ||= material('o3e_v_asphalt'))", "({...material('o3e_v_asphalt')})"),
    ("P1a", "[a.qmin,a.qmax]", "[a.qmax]"),
    ("P1a", "meshes,groups,bytes]", "meshes,groups,0]"),
    ("P0", "!CORE || !PROF", "!PROF"),
    ("P3", "shownOnce.has(n.obj)", "shownOnce.has(n)"),
    ("P3", "wb:i?0:c.bytes", "wb:c.bytes"),
    ("P3", "if(upload)WS.add", "if(false)WS.add"),
    ("P0", "p.programs.push([beforeWarm,", "p.programs.push([1,"),
    ("P0", "r[0]='build'", "r[0]='lost'"),
    ("P1a", "Math.min(i+24,", "Math.min(i+23,"),
    ("P1a", "a.lo[k]+q[k]*a.step-L0[k]", "q[k]*a.step"),
    ("P1a", "v<end", "v<end-1"),
    ("P1a", "Math.round((a.lo", "Math.floor((a.lo"),
    ("P1a", "4*v+k", "4*v+k+1"),
    ("P1a", "qpos[at]*a.step", "qpos[at]*step"),
    ("P1a", "hi[k]-L0[k]", "0"),
    ("P1a", "og.y+L0[1]", "og.y"),
    ("P1a", "-t-j.requant", "-t"),
    ("P1a", "p.requant.push(j.requant)", "p.requant.push(0)"),
    ("P0", "phase,renderer.info.render.calls", "phase,0"),
    ("P4", "renderer.info.render.triangles]", "0]"),
    ("P1b", "predicted>0.8", "predicted>8"),
    ("P2", "(shared ||= material('o3e_v_asphalt'))", "mat"),
    ("P3", "x.material=cheap;", ""),
    ("P4", "setDrawRange(r.start,3)", "setDrawRange(r.start,6)"),
    ("P4", "x.material=m;x.geometry.setDrawRange", "x.geometry.setDrawRange"),
    ("P0", "shownOnce.add(n.obj)", "void 0"),
])
def test_mutation(site, arm, old, new):
    source = (site / "reader.js").read_text()
    assert source.count(old) == 1
    mutant = source.replace(old, new)
    if new == "shownOnce.has(n)":
        mutant = mutant.replace("shownOnce.add(n.obj)", "shownOnce.add(n)")
    result = simulate(site, arm, mutant)
    assert result.returncode and "AssertionError" in result.stderr, result.stderr


def test_site_integrity(site, tmp_path):
    import hashlib
    import shutil
    reader = site / "reader.js"
    recipe = GEN.with_name("R2-4pre_RUN.md").read_text()
    assert reader.stat().st_mode & 0o777 == 0o644
    assert hashlib.sha256(reader.read_bytes()).hexdigest() == "c12a00c293b6d436e2c99319276749f6a147fb791ca01e14b119c71ecd6d7506"
    assert "c12a00c293b6d436e2c99319276749f6a147fb791ca01e14b119c71ecd6d7506" in recipe
    assert "8b4a47b928f650cb86f3ab7a42ba956f84ada1d485c88e703f5d8fe3d3d24444" in recipe
    base = site.parents[1]
    failed = site.with_name("failed")
    (tmp_path / "node").symlink_to(shutil.which("false"))
    env = dict(os.environ, O3E_DATA_ROOT=str(base), PATH=str(tmp_path) + ":" + os.environ["PATH"])
    result = subprocess.run([sys.executable, "-B", GEN, failed, base / "fixture.wasm"],
                            env=env, text=True, capture_output=True)
    assert result.returncode and "--check" in result.stderr and not failed.exists()
    tool = GEN.with_name("analyse_r24pre.mjs")
    copy = tmp_path / "site"
    (copy / "instr").mkdir(parents=True)
    (copy / "plans").mkdir()
    shutil.copy(DATA / "r2win/bin/o3e_reader.wasm", copy / "instr")
    for src, link in [(READER, False), (reader, True), (reader, False)]:
        target = copy / "reader.js"
        target.unlink(missing_ok=True)
        if link:
            target.symlink_to(src)
        else:
            shutil.copy(src, target)
        plan = subprocess.run(["node", tool, "plan", copy, "A"], capture_output=True)
        assert (plan.returncode == 0) == (src == reader and not link), plan.stderr


ANALYSIS = r"""
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const {plan,reduceRun,stageReport,fit,decide,vaoFit}=await import(pathToFileURL(process.argv.pop()));
const close=(a,b)=>assert(Math.abs(a-b)<1e-8,a+' != '+b);
for(const [s,n] of [['A',15],['B',54]]){
  const entries=plan(s);
  assert.equal(entries.length,n);
  assert.equal(new Set(entries.map(e=>e.id)).size,n);
  const quick=entries.filter(e=>e.id.includes('_82_'));
  assert.equal(quick.length,s==='A'?0:24);
  for(let j=0;j<quick.length;j+=2)assert.equal(quick[j].id.replace('_oracle_','_stream_'),quick[j+1].id);
  const orders=[];
  for(let rep=1;rep<=3;rep++){
    const arms=entries.filter(e=>e.id.includes('_'+rep+'_30_')).map(e=>e.id.split('_').at(-1));
    assert.equal(arms.length,s==='A'?4:8);
    for(let i=0;i<arms.length;i+=2)assert.equal(arms[i+(rep===2?1:0)],'P0');
    const order=arms.filter(x=>x!=='P0');
    orders.push(order.join());
    assert.deepEqual(order.sort(),s==='A'?['P1a','P4']:['P1a','P1b','P2','P3']);
  }
  assert.equal(new Set(orders).size,s==='A'?2:3);
}
const data=[[1,1,1],[2,1,1],[1,2,1],[1,1,2],[2,3,4]].map(([objects,groups,m])=>
  ({objects,groups,bytes:m*1048576,raw:objects*.3+groups*.2+m*.4}));
const ls=fit(data);close(ls.b,.3);close(ls.g,.2);close(ls.u,.4);assert.equal(ls.disagreement,true);
assert(fit(data.map(t=>({...t,objects:t.groups}))).rankDeficient);

function fixture(e){
  const q=new URLSearchParams(e.q),arm=q.get('probe'),pair=e.id.split('_')[1];
  const p={arm,methods:{createVertexArray:{calls:4,ms:1},vertexAttribPointer:{ms:2}},requant:[],units:[],main:[],frames:[],multi:[],parts:[],programs:[],createBuffer:[],bufferData:[],
    fixesEffective:[14,10],bootPrograms:11,dropped:0};
  const t={s:[],dt:[],work:[],late:[],sw:[],sin:[]};
  const row=(kind,f,id,lvl,ms)=>[kind,f,id,lvl,ms,...Array(13).fill(0)];
  for(let f=0;f<=264;f++){
    const show=f%6===1&&f<145;
    p.main.push([f,show?5.25:5,show?3.25:3,[],f?'run':'boot',100,1000]);
    const outside=row('frame',f,null,null,1);
    outside[12]=10+f%7;
    // Vary the VAO position within blocks of five. A fixed phase aliases the 20-frame bootstrap.
    if(f>144&&(f-145)%5===Math.floor((f-145)/5)**2%5){outside[10]=2;outside[4]=1.125;}
    p.frames.push(outside);
    if(f){t.s.push(f);t.dt.push(16);t.work.push(5);t.late.push(0);t.sw.push(.1);t.sin.push(.1);}
  }
  const warm=({P0:3.5,P1a:2,P1b:.5,P2:.95,P3:.75,P4:3})[arm]+(pair==='P2'?.5:0);
  for(let i=0;i<33;i++){
    const lvl=i<25?2:1,id=lvl+'_'+i+'_0',bytes=i===32?80507314-32*2000000:2000000;
    const a=[id,lvl,1,3,i===32?75:68,bytes];
    for(const stage of ['build','warm']){
      const f=stage==='warm'&&i===25?1:0;
      const u=row(stage,f,id,lvl,stage==='warm'?warm:.25);
      u[5]=3;u[6]=1;
      if(stage==='warm'){u[8]=bytes;u[9]=.2;if(f)p.main[f][1]+=warm;}
      p.requant.push(0);p.units.push(u);p.parts.push([a.slice()]);p.programs.push([11,11]);p.createBuffer.push(0);p.bufferData.push(0);
    }
    if(i<25)p.main[i===24?0:1+i*6][3].push(a.slice(0,3));
  }
  return {id:e.id,entry:structuredClone(e),prof:p,t,path:'street',speed:+q.get('speed'),mode:q.get('flymode'),
    fixes:[1,2,10,14],load:{tilesLoaded:33,errors:[]},hiddenDuringRun:0,attempt:1,pop:{n:2,maxPct:.3},swaps:[],
    core:{on:true,workers:Array(4).fill({on:true}),tiles:33,draws:2251,chunks:33,fallbacks:[],badBlob:0,warmN:96,warmIso:false}};
}
const e=plan('A')[0],r=fixture(e),x=reduceRun(r,e);
const vary=fixture(e);
for(const [i,v] of [7,4,2,1,5].entries())vary.prof.main[i+2][2]=v;
close(reduceRun(vary,e).shown[0].show,-.75);
close(reduceRun(vary,e).shown[0].charged,3.875);
assert.equal(x.early.length,1);assert.equal(x.shown.length,24);
close(x.deferred,.125);assert.equal(x.outsideVao,48);
close(x.shown[0].show,.25);close(x.shown[0].main,.25);close(x.stats.charged.p50,4.125);
assert(x.over2&&!x.u1);
assert.equal(x.vaoFit.frames,120);
close(x.vaoFit.cHat,.0625);close(x.deferredLow,.125);close(x.deferredHigh,.125);
const {createHash}=await import('node:crypto');
const seed=parseInt(createHash('sha256').update(e.id).digest('hex').slice(0,8),16);
assert.equal(x.permuted.seed,seed);
close(x.permuted.cHat,vaoFit(x.run,seed).cHat);
close(x.permuted.z,x.permuted.cHat*3.92/(x.permuted.high-x.permuted.low));
assert(x.permuted.pass&&x.permuted.low<=0&&x.permuted.high>=0);
close(x.randomFrames.mean,0);close(x.randomFrames.p95,0);
const contaminated=fixture(e);
for(const row of contaminated.prof.frames){
  const f=row[1];
  if(f===1||f===6){row[10]=24;row[4]=500;}
  row[9]=row[10]*.1;row[15]=row[10]*.2;row[16]=row[10]*.3;
  row[4]+=row[9]+row[15]+row[16];
}
const clean=reduceRun(contaminated,e);
close(clean.vaoFit.cHat,.0625);close(clean.deferred,.1875);
assert.equal(clean.totalVao,96);assert.equal(clean.outsideVao,72);
const noisy=fixture(e);
for(const row of noisy.prof.frames)if(row[10])row[4]+=row[1]>204?.04:-.04;
const band=reduceRun(noisy,e);
assert(band.deferredLow<band.deferred&&band.deferredHigh>band.deferred);
close(band.shown[0].low,4+band.deferredLow);close(band.shown[0].high,4+band.deferredHigh);
const linear=Array.from({length:80},(_,i)=>({draws:i,vao:i%3,y:4+.1*i-.4*(i%3)}));
close(vaoFit(linear).cHat,-.4);
assert.throws(()=>vaoFit(linear.slice(0,39)),/too few/);
assert.throws(()=>vaoFit(linear.map(x=>({...x,draws:2*x.vao+1}))),/singular/);
assert.throws(()=>vaoFit(linear.map(x=>({...x,vao:0}))),/singular/);
const overlap=fixture(e);
overlap.prof.main[1][3].push(...overlap.prof.main[7][3].splice(0));
close(reduceRun(overlap,e).shown[0].charged,4);
overlap.prof.main[7][3].push(['1_25_0',1,1]);
const both=reduceRun(overlap,e);
close(both.shown[0].charged,4);
close(both.shown[0].high-both.shown[0].low,.25);
const frameCase=fixture(e);
for(let i=1;i<13;i++)frameCase.prof.main[1][3].push(...frameCase.prof.main[1+6*i][3].splice(0));
frameCase.prof.main[1][2]=13;
close(reduceRun(frameCase,e).showFrame,.25);
const compile=fixture(plan('B').find(e=>e.id.endsWith('_P3')));
compile.prof.units[1][4]=4;compile.prof.programs[1]=[11,12];
const good=reduceRun(compile,compile.entry);
assert(good.u1&&!good.over2&&good.compile.length===1);close(good.deferred,.125);
compile.prof.programs[1]=[11,11];assert(!reduceRun(compile,compile.entry).u1);
const oversized=fixture(compile.entry);
oversized.prof.units[0][4]=.8;
assert(!reduceRun(oversized,compile.entry).u1);
for(const u of oversized.prof.units)if(u[0]==='warm')u[9]=.9;
assert(reduceRun(oversized,compile.entry).u1);
const m=fixture(e),p=m.prof;
p.parts[3].push(...p.parts[1]);p.units[3][5]+=3;p.units[3][6]++;
for(const k of ['units','requant','programs','parts','createBuffer','bufferData'])p[k].splice(1,1);
assert.throws(()=>reduceRun(m,e),/mixed/);
p.multi=[2];const mixed=reduceRun(m,e);
close(mixed.shown[0].single,0);close(mixed.shown[0].warm,1.75);
close(mixed.shown[0].low,.625);close(mixed.shown[0].high,4.125);
for(const corrupt of [
  r=>r.core.workers.pop(),r=>r.prof.requant.pop(),r=>r.prof.main[0].pop(),
  r=>delete r.prof.arm,r=>r.prof.arm='P1a',r=>r.entry.siteHash='f9124e06622f0c1910929b7a23bf211baa84990cf54fc27b2082af19ea03b8c0',
  r=>r.prof.dropped++,r=>r.prof.main[1][3]=[],r=>r.prof.programs.pop(),r=>r.prof.frames.splice(3,1),
  r=>r.prof.parts[1][0][5]--,r=>r.prof.units[0][4]=null,r=>r.attempt++,r=>r.core.badBlob++,
  r=>r.prof.main[263][3].push(...r.prof.main[1][3].splice(0)),r=>r.core.workers[0].on=false,
  r=>r.prof.units[1][4]=Infinity,r=>r.prof.parts[0][0][2]++,r=>r.t.dt.pop()
]){
  const bad=fixture(e);corrupt(bad);assert.throws(()=>reduceRun(bad,e));
}
function report(stage,change=()=>{}){
  const entries=plan(stage);
  return stageReport(stage,id=>{
    if(id.endsWith('__done'))return {plan:'r24'+stage,finished:true,errors:[],done:entries.length,total:entries.length};
    const entry=entries.find(e=>e.id===id),r=fixture(entry);
    change(r);return JSON.parse(JSON.stringify(r));
  });
}
assert.throws(()=>reduceRun(undefined,e),/missing arm/);
assert.throws(()=>stageReport('A',()=>({finished:false})),/incomplete plan/);
const stale=fixture(e);stale.entry.siteHash='unpatched';
assert.throws(()=>reduceRun(stale,stale.entry),/unpinned/);
const A=report('A'),B=report('B');
const bindBoundary=report('B',r=>{
  if(r.prof.arm==='P2')for(const u of r.prof.units)if(u[0]==='warm')u[4]=1.5;
});
assert.equal(bindBoundary.bind.adjusted,1);
assert(bindBoundary.bind.noisy);
assert.equal(decide(A,bindBoundary).decision,'A repeat');
assert(Math.abs(A.placebo.limit-2.935)<.001&&Math.abs(B.placebo.limit-3.144)<.001);
assert.equal(A.placebo.N,15);assert.equal(B.placebo.N,42);
assert.equal(A.placebo.k,4);assert.equal(B.placebo.k,7);
assert.equal(Object.keys(B.placebo.Z).length,6);
const submissions=(col,v,count)=>report('A',r=>{
  if(r.id==='r24A_P1a_2_30_stream_P1a')
    for(const row of r.prof.main.slice(1,count+1))row[col]=v;
}).summary.P1a.steadyDelta.perRep[1];
const groups=[{idxCount:2400},{idxCount:600}];
groups[1].idxCount/=2;
for(const [col,v] of [[5,99],[6,989],[6,groups.reduce((s,g)=>s+g.idxCount/3,0)]]){
  assert.throws(()=>submissions(col,v,3),/P1a under-draw/);
}
const boundary=report('A',r=>{
  if(r.prof.arm!=='P1a')return;
  for(let i=200;i<264;i++)r.t.s[i]+=.1;
  for(const row of r.prof.main.slice(1,3)){row[5]=99;row[6]=900;}
}).summary.P1a.steadyDelta.perRep[0];
assert.equal(boundary.matched,200);assert.equal(boundary.underDraw,2);
close(boundary.triangleRatio.min,.9);close(boundary.triangleRatio.p05,1);
assert.equal(submissions(5,99,2).underDraw,2);
assert.equal(submissions(6,990,264).underDraw,0);
const over=submissions(6,1090,264);
for(const k of ['min','p05','p50','p95','max']){
  close(over.triangleRatio[k],1.09);close(over.callRatio[k],1);
}
const noise=report('B',r=>{
  if(!r.id.includes('_1_30_stream_'))return;
  for(const u of r.prof.units)if(u[0]==='warm'){
    if(r.prof.arm==='P1a')u[4]=2.6;
    if(r.prof.arm==='P2'||r.prof.arm==='P3')u[4]=2.5;
  }
});
assert(noise.summary.P1a.noisy&&noise.bind.noisy&&noise.upload.noisy);
assert.equal(decide(A,noise).decision,'A repeat');
const oracle=fixture(plan('B').find(e=>e.id.includes('_oracle_')));
for(const row of oracle.prof.frames)row[10]=0;
assert(reduceRun(oracle,oracle.entry).oracle);
const steady=report('A',r=>{
  if(r.prof.arm==='P1a'){
    r.t.s[1]=1.9;
    r.prof.main[2][5]=1;
    for(const row of r.prof.frames)row[4]+=.2;
    for(const row of r.prof.main){row[2]+=.3;row[5]++;row[6]=1010;}
  }
}).summary.P1a;
assert.deepEqual(steady.steadyDelta.perRep[0].unmatched,[1,1]);
assert.equal(steady.steadyDelta.perRep[0].matched,263);
close(steady.steadyDelta.outside,.2);close(steady.steadyDelta.render,.3);
close(steady.delta.charged.p50,A.summary.P1a.delta.charged.p50);
assert.equal(decide(A).decision,'GO B');assert.equal(decide(A,B).decision,'C + upload');
close(B.bind.raw,.55);close(B.bind.adjusted,1.05);assert.deepEqual(B.u1,{P1b:true,P3:true});
const fail=report('B',r=>{
  if(r.mode==='stream'&&r.speed===82){
    if(r.prof.arm==='P3')r.t.late[0]=1;
    if(r.prof.arm==='P1b')r.pop.maxPct=.4;
  }
});
assert.equal(B.outsideVao['82/P0'],144);
assert.deepEqual(fail.u1,{P1b:false,P3:false});
const line=(p,x)=>{for(const k of ['low','high','charged'])p.treatment[k].p50=x;};
line(A.summary.P4,3);assert.equal(decide(A,B).decision,'B');
A.summary.P4.showFrameIncrease=1;assert.equal(decide(A,B).decision,'C + upload');
B.summary.P3.showFrameIncrease=1;assert.equal(decide(A,B).decision,'C');
B.summary.P3.showFrameIncrease=0;
line(A.summary.P4,3.001);line(B.summary.P1a,3.6);assert.equal(decide(A,B).decision,'D');
line(B.summary.P1a,3.601);assert.equal(decide(A,B).decision,'E design');
B.bind.bounds=[.9,.9];assert.equal(decide(A,B).decision,'E profile');
B.bind.bounds=[.9,1];assert.equal(decide(A,B).decision,'HOLD attribution');
B.summary.P3.noisy=true;assert.equal(decide(A,B).decision,'A repeat');
line(A.summary.P1a,4);assert.equal(decide(A).decision,'STOP');
"""


def test_analysis():
    result = subprocess.run(["node", "--input-type=module", "-e", ANALYSIS, GEN.with_name("analyse_r24pre.mjs")],
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


ARTIFACT = r"""
const old=[],corrected=[];
for(const [arm,period] of [['P0',4],['P1a',20]]){
  const e=plan('A').find(e=>e.id.endsWith('_'+arm)),r=fixture(e);
  for(const row of r.prof.frames){
    const f=row[1],vao=+(f%period===0);
    row[10]=vao;
    row[12]=10+f%3+100*vao;
    row[4]=row[13]=.02*row[12];
  }
  const x=reduceRun(r,e);
  assert(x.artifact&&x.permuted.pass&&x.randomFrames.mean>0&&x.randomFrames.p95>=x.randomFrames.mean);
  old.push(r.prof.frames.slice(1).reduce((s,row)=>s+(row[10]?Math.max(0,row[4]-x.baseline):0),0)/24);
  corrected.push(x.deferred);
}
assert(old[0]-old[1]>2);
close(corrected[0]-corrected[1],0);
"""


def test_deferred_artifact():
    script = ANALYSIS.split("const e=plan('A')[0]")[0] + ARTIFACT
    result = subprocess.run(["node", "--input-type=module", "-e", script, GEN.with_name("analyse_r24pre.mjs")],
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_reframe(tmp_path):
    import json
    tool = GEN.with_name("analyse_r24pre.mjs")
    script = ANALYSIS.split("const e=plan('A')[0]")[0] + r"""
const e=plan('A')[0];
e.siteHash='b486b5c905bfacc78b25d268117ac96efd798faa55d688935b354276f6efb0f9';
const r=fixture(e);
delete r.prof.requant;
for(const row of r.prof.main)row.length=5;
for(const row of r.prof.frames)row[13]=row[10]?.5:.1;
assert.throws(()=>reduceRun(r,e),/unpinned/);
console.log(JSON.stringify(r));
"""
    raw = subprocess.check_output(["node", "--input-type=module", "-e", script, tool], text=True)
    r = json.loads(raw)
    (tmp_path / (r["id"] + ".json")).write_text(raw)
    bad_id = r["id"][:-2] + "P4"
    r["entry"]["id"] = r["id"] = bad_id
    r["entry"]["q"] = r["entry"]["q"][:-2] + "P4"
    r["prof"]["arm"] = "P4"
    r["core"]["workers"].pop()
    (tmp_path / (bad_id + ".json")).write_text(json.dumps(r))
    report = json.loads(subprocess.check_output(["node", tool, "reframe", tmp_path]))
    assert report["diagnosticOnly"] and report["rejected"] == {bad_id: "core"}
    x, = report["runs"].values()
    assert x["vao"] == {"frames": 24, "nDraw": 13, "drawMs": .5}
    assert x["nonVao"]["frames"] == 240 and x["nonVao"]["drawMs"] == .1
    assert x["methods"]["msPerVao"] == .75
    assert x["vaoFit"]["cHat"] == pytest.approx(.0625)
    assert x["nonShowFit"]["frames"] == 240


GATES = r"""
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [tool,file]=process.argv.splice(1);
const {decide,placeboGate,plan}=await import(pathToFileURL(tool));
const diag=JSON.parse(readFileSync(file,'utf8').trim());
assert.equal(diag.decision,'A repeat');
const result=decide(diag.A);
assert.equal(result.decision,'GO B');
assert.deepEqual(result.bounds,['GO B','GO B']);
assert(Math.abs(result.saving-1.43)<.01);
const arms=plan('A').map(e=>e.id.split('_').at(-1));
const rows=arms.map(arm=>({arm,permuted:{pass:true,z:0}}));
for(let i=0;i<3;i++)rows[i].permuted.pass=false;
assert.equal(placeboGate(rows).F,3);
rows[3].permuted.pass=false;
assert.throws(()=>placeboGate(rows),/permuted placebo 4 of 15/);
for(const r of rows)r.permuted={pass:true,z:r.arm==='P4'?-1.46:0};
assert.equal(placeboGate(rows).Z.P4,-2.92);
for(const r of rows)if(r.arm==='P4')r.permuted.z=-1.47;
assert.throws(()=>placeboGate(rows),/placebo bias P4/);
"""


def test_gate_replay():
    tool = GEN.with_name("analyse_r24pre.mjs")
    diag = GEN.parents[1] / "results_r24pre_win2/report-A_diag.json"
    subprocess.run(["node", "--input-type=module", "-e", GATES, tool, diag], check=True)


def test_placebo_calibration():
    script = r"""
import {placeboGate,plan} from './research/places/r2/tools/analyse_r24pre.mjs';
import assert from 'node:assert/strict';
const arms=plan('A').map(e=>e.id.split('_').at(-1));
let old=0,full=0,half=0;
for(const seed of [20261216,32711,15731,9127]){
  let state=seed;
  const uniform=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)+.5)/2**32;
  for(let i=0;i<2500;i++){
    const sample=arms.map(()=>Math.sqrt(-2*Math.log(uniform()))*Math.cos(2*Math.PI*uniform()));
    if(sample.some(z=>Math.abs(z)>1.96))old++;
    for(const scale of [1,2]){
      const rows=sample.map((v,j)=>({arm:arms[j],permuted:{pass:Math.abs(v*scale)<=1.96,z:v*scale}}));
      try{placeboGate(rows);}
      catch(e){
        assert.match(e.message,/^(permuted placebo|placebo bias)/);
        if(scale===1)full++;else half++;
      }
    }
  }
}
console.log({old,full,half});
assert(full<=200&&half>=8000);
"""
    subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, check=True)


def test_attempt_reader(tmp_path):
    tool = GEN.with_name("analyse_r24pre.mjs")
    (tmp_path / "r24A__done.json").write_bytes(b"{}")
    result = subprocess.run(["node", tool, "rereduce", tmp_path], text=True, capture_output=True)
    assert result.returncode and "attempt hash r24A__done" in result.stderr
    script = ANALYSIS.split("const e=plan('A')[0]")[0] + r"""
const {attemptReader}=await import('./research/places/r2/tools/analyse_r24pre.mjs');
const {createHash}=await import('node:crypto');
const {writeFileSync}=await import('node:fs');
const dir=process.argv.pop(),files=new Map(),lines=[];
for(const e of plan('A'))files.set(e.id,fixture(e));
files.set('r24A__done',{plan:'r24A',finished:true,errors:[],done:15,total:15});
for(const [id,r] of files){
  const bytes=JSON.stringify(r);
  writeFileSync(dir+'/'+id+'.json',bytes);
  lines.push(createHash('sha256').update(bytes).digest('hex')+'  '+id+'.json');
}
assert.throws(()=>attemptReader(dir,lines.slice(1).join('\n')),/incomplete/);
assert.throws(()=>attemptReader(dir,[...lines,lines[0]].join('\n')),/duplicate/);
const A=stageReport('A',attemptReader(dir,lines.join('\r\n')));
assert.equal(decide(A).decision,'GO B');
"""
    subprocess.run(["node", "--input-type=module", "-e", script, tmp_path, tool], cwd=ROOT, check=True)


@pytest.mark.parametrize("old,new,replay", [
    ("assert(F<k,", "assert(F<=k,", True),
    ("Math.abs(Z[arm])<=limit", "Z[arm]<=limit", True),
    ("high:delta.high.p50", "high:crossHigh", True),
    ("cost/t.simultaneous", "cost", True),
    ("spans(treatment.charged,3)||", "spans(treatment.charged,3.6)||", True),
    ("y.calls<x.calls||", "false||", False),
    ("y.triangles<.99*x.triangles", "y.triangles!==x.triangles", False),
    ("p4.showFrameIncrease<1", "p4.showIncrease[i]<1", False),
    ("noisy:spans(stats(adjustedReps),threshold)", "noisy:false", False),
])
def test_gate_mutation(tmp_path, old, new, replay):
    source = GEN.with_name("analyse_r24pre.mjs").read_text()
    assert source.count(old) == 1
    mutant = tmp_path / "mutant.mjs"
    fly = (ROOT / "compiler/web/static/fly.js").as_uri()
    mutant.write_text(source.replace(old, new).replace("../../../../compiler/web/static/fly.js", fly))
    args = [mutant]
    if replay:
        args.append(GEN.parents[1] / "results_r24pre_win2/report-A_diag.json")
    result = subprocess.run(["node", "--input-type=module", "-e", GATES if replay else ANALYSIS, *args],
                            text=True, capture_output=True)
    assert result.returncode and "AssertionError" in result.stderr, result.stderr
