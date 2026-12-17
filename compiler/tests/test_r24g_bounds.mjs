// R2-4g. Run directly with node. Only the index and pinned Three math come from the local site.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {homedir} from 'node:os';
import {resolve} from 'node:path';
import test from 'node:test';

const site=resolve(process.env.O3E_DATA_ROOT||homedir()+'/open3dearth-data','r2/r24d');
const build='11d01dc0870ed760', path='tiles/fellspoint/'+build+'/index.json';
function checked(name,sha){
  const bytes=readFileSync(site+'/'+name);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),sha,name);
  return bytes;
}
checked('vendor/three.min.js','f34446bf875b5fb0dcd93819ffe1d9e182d46634ee855f5d904c6c4ac7cdbc95');
const T=createRequire(import.meta.url)(site+'/vendor/three.min.js');
const real=JSON.parse(checked(path,'d3808c670c3d72a7d77f473c843ba0c95b65aa7f169f3683ee4e8b40101bae1e'));
const reader=readFileSync(new URL('../web/static/reader.js',import.meta.url),'utf8');
const height=600, ids=nodes=>nodes.map(n=>n.id).sort();
const synthetic={roots:['root'],nodes:[
  {id:'behind',lvl:2,err:0,bbox:[-1,-1,-6,1,1,-4],children:[]},
  {id:'root',lvl:0,err:16,bbox:[-3,-2,-9,3,2,-7],children:['middle']},
  {id:'front',lvl:2,err:0,bbox:[-1,-1,4,1,1,6],children:[]},
  {id:'middle',lvl:1,err:2,bbox:[-2,-3,-7,2,3,-3],children:['behind','front']}
]};
const front=[[0,0,0],[0,0,5]];
// Shared glTF coordinates. Level (east,north,up) -> (east,up,-north), no second tile translation.
const roof=[[-172.636158,12,10],[-172.636158,9.723672,14.845691]];

// Move along the same ray until Three's conservative near-plane test actually rejects L1.
const closer=[[-172.636158,11.530236657682051,11],roof[1]];

function replaceOnce(src,from,to){
  assert.equal(src.split(from).length,2,from);
  return src.replace(from,to);
}

// Run actual start() through index setup. Stop before renderer creation and expose only CPU paths.
async function boot(input,fast=false,sse=24,source=reader){
  const files={'tiles/fellspoint/latest.json':{build},[path]:{schema:'o3e.web.index',version:1,area:'fellspoint',build,
      roots:input.roots,nodes:input.nodes.map(({id,lvl,bbox,err,children})=>({id,lvl,bbox,err,children})),materials:'materials.json'},
    ['tiles/fellspoint/'+build+'/materials.json']:{}};
  const fetch=async url=>{
    assert.ok(Object.hasOwn(files,url),url);
    return {ok:true,arrayBuffer:async()=>new TextEncoder().encode(JSON.stringify(files[url])).buffer};
  };
  let src=replaceOnce(source,'renderer=V.renderer(',`
    renderer={domElement:{clientHeight:${height}}};
    cam=new THREE.PerspectiveCamera(45,4/3,0.5,9000);
    for(const n of index.nodes){n.state='ready';n.obj={visible:false};}
    return {nodes:index.nodes,cam,covDown,run(eye,target){
      cam.position.fromArray(eye);cam.lookAt(new THREE.Vector3(...target));cam.updateMatrixWorld();
      frameNo++;if(FX[5])select5();else select();
      ringStep(10000);
      return {shown:index.nodes.filter(n=>n.obj.visible),ideal:idealAt([],null),want:wantList(),
              predicted:index.nodes.filter(n=>n.needF===frameNo)};
    }};
    renderer=V.renderer(`);
  src=replaceOnce(src,'start();\n})();','window.ready=start();\n})();');
  const window={},search='?core=0&bake=0'+(fast?'&fix=5':'')+(sse===24?'':'&sse='+sse);
  Function('THREE','window','document','navigator','location','fetch',src)(
    {...T,GLTFLoader:class{}},window,{getElementById:()=>({style:{}})},{userAgent:''},{search},fetch);
  const api=await window.ready;
  assert.deepEqual(window.O3E_STATS.errors,[]);
  return api;
}

// Independent flat oracle. Enumerate every node and its ancestor chain, with no parent visibility gate.
// Scatter raw corners up each chain for internal LOD distances and the no-visible-child fallback.
// At sse=0 every in-frustum leaf must appear, regardless of any ancestor's bounds.
function reference(input,cam,sse){
  const fr=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse));
  const parents=new Map(), corners=new Map(), paths=new Map(), boxes=new Map();
  for(const n of input.nodes){
    corners.set(n,[]);
    for(const id of n.children)parents.set(id,n);
  }
  for(const n of input.nodes){
    const chain=[];
    for(let p=n;p;p=parents.get(p.id)){corners.get(p).push(...n.bbox);if(p!==n)chain.push(p);}
    paths.set(n,chain);
  }
  const visible=new Set(), refine=new Set();
  for(const n of input.nodes){
    const b=new T.Box3().setFromArray(corners.get(n));
    boxes.set(n.id,b);
    if(fr.intersectsBox(b))visible.add(n.id);
    const d=Math.max(1,b.distanceToPoint(cam.position));
    if(n.err*height>2*d*Math.tan(Math.PI/8)*sse)refine.add(n);
  }
  const selected=input.nodes.filter(n=>visible.has(n.id)&&paths.get(n).every(p=>refine.has(p))&&
    !(refine.has(n)&&n.children.some(id=>visible.has(id))));
  const leaves=input.nodes.filter(n=>!n.children.length&&fr.intersectsBox(new T.Box3().setFromArray(n.bbox)));
  return {selected,leaves,boxes};
}

for(const [label,input,pose,witness] of [['synthetic',synthetic,front,'front'],['real',real,closer,'2_-2_0']]){
  for(const fast of [false,true])test(label+(fast?' select5':' select'),async()=>{
    const api=await boot(input,fast);
    const result=api.run(...pose);
    const expected=reference(input,api.cam,24);
    assert.ok(ids(expected.selected).includes(witness));
    assert.ok(ids(result.shown).includes(witness),'missed visible leaf '+witness);
    assert.deepEqual(ids(result.shown),ids(expected.selected));
    assert.deepEqual(ids(result.ideal),ids(expected.selected));
    assert.ok(ids(result.predicted).includes(witness));
    for(const n of api.nodes){
      assert.deepEqual(n.bbox,input.nodes.find(x=>x.id===n.id).bbox);
      assert.ok(n.box.equals(expected.boxes.get(n.id)),n.id);
    }
    const leaf=api.nodes.find(n=>n.id===witness);
    assert.ok(api.covDown(leaf.parentN.parentN));
    leaf.state='loading';
    const pending=api.run(...pose);
    assert.ok(ids(pending.want).includes(witness));
    assert.ok(pending.shown.includes(leaf.parentN));
    assert.ok(!pending.shown.includes(leaf));
  });
}

test('real index has escaping content at both edges',()=>{
  const counts=[[0,0],[0,0]];
  for(const p of real.nodes)for(const id of p.children){
    const c=real.nodes.find(n=>n.id===id);
    counts[p.lvl][1]++;
    if(!new T.Box3().setFromArray(p.bbox).containsBox(new T.Box3().setFromArray(c.bbox)))counts[p.lvl][0]++;
  }
  assert.deepEqual(counts,[[4,4],[13,25]]);
  const box=id=>new T.Box3().setFromArray(real.nodes.find(n=>n.id===id).bbox);
  const target=new T.Vector3(...roof[1]);
  assert.ok(box('2_-2_0').containsPoint(target));
  for(const [eye] of [roof,closer]){
    const cam=new T.PerspectiveCamera(45,4/3,0.5,9000);
    cam.position.fromArray(eye);cam.lookAt(target);cam.updateMatrixWorld();
    const fr=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse));
    assert.ok(fr.containsPoint(target));
    assert.equal(fr.intersectsBox(box('1_-1_0')),eye===roof[0]);
  }
});

test('sampled cameras, exhaustive leaf scan and replacement LOD',async()=>{
  const gl=([x,y,z])=>[x,z,-y];
  const poses=[roof,closer,...real.views.map(v=>[gl(v.eye),gl(v.target)]),[[0,0,1000],[0,0,2000]]];
  for(const fast of [false,true])for(const sse of [0,24]){
    const api=await boot(real,fast,sse);
    for(const pose of poses){
      const {shown,ideal}=api.run(...pose);
      const {selected,leaves}=reference(real,api.cam,sse);
      if(!sse)assert.deepEqual(ids(shown.filter(n=>!n.children.length)),ids(leaves));
      assert.deepEqual(ids(shown),ids(selected));
      assert.deepEqual(ids(ideal),ids(selected));
    }
  }
});

// In-memory mutants. Require a selection mismatch, not an initialization error or a box-only failure.
const union='for(const c of n.kidsN)n.box.union(subtreeBox(c));';
for(const [label,from,to] of [
  ['omit root union',union,'for(const c of n.kidsN){subtreeBox(c);if(n.lvl)n.box.union(c.box);}'],
  ['first child only',union,'for(const c of n.kidsN.slice(0,1))n.box.union(subtreeBox(c));'],
  ['content-only parent pruning','function visit(n){if(!frustum.intersectsBox(boxOf(n)))',
    'function visit(n){if(!frustum.intersectsBox(n.children.length?new THREE.Box3().setFromArray(n.bbox):boxOf(n)))']
])test('detect '+label,async()=>{
  const api=await boot(synthetic,false,24,replaceOnce(reader,from,to));
  const {shown}=api.run(...front);
  const {selected}=reference(synthetic,api.cam,24);
  assert.deepEqual(ids(selected),['front']);
  assert.ok(!ids(shown).includes('front'));
});
