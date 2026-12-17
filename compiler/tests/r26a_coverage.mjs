// One selection for both writers. Each pair is [part,sub]. Walls and soups
// remain live regardless of which element writers have been implemented.
import assert from "node:assert/strict";
import {readFileSync as read} from "node:fs";

const proj=process.argv.includes("--proj");
const arch=process.argv.includes("--arch");
const archPairs=[[10,1],[11,1],...[20,21,22,23,24,25,26,27].map(p=>[p,0]),
  [23,1],[23,2],[23,3],[23,4],[25,1],[25,2],[27,1]];
const projecting=[[30,0],[31,0],[32,0],[32,1],[33,0],[34,0],[35,0]];
const rectPairs=[10,11,12,13,14,15,16,17,18,19,36,37,38,39,40].map(p=>[p,0]).concat([[37,1]]);
export const pairs=proj?projecting:arch?archPairs:rectPairs;
export const allPairs=[...rectPairs,...archPairs,...projecting];
export const selected=(part,sub)=>pairs.some(([p,s])=>p===part && s===sub);
const csv=read(new URL("../../research/places/r2/tools/R2-5_targets.csv",import.meta.url),"utf8");
const targets=csv.trim().split("\n").slice(1).map(r=>r.split(","));
assert.equal(targets.length,117);
const key=t=>[t.etype,t.part,t.sub].join("/");
const counts={F:new Map(),V:new Map()};
const variants=new Map();
let lowArches=0;
const projectionTargets={
  genGlass:[31,26],slabDefault:[31,11],roundFrench:[31,26],flatRail:[31,2],
  genOriel:[32,27,1],canted3:[32,9,1],round3:[32,72,1],equalSill:[32,6,1],
  edgeBox:[32,9,1],shortBox:[32,0,1],tinyRound:[32,24,1],shortCanted:[32,0,1],
  thin:[34,0],equal:[34,0],noGap:[35,0],brTie:[34,21],
};
export function observe(corpus,label,input,oracle,prefix){
  const seen=new Set(), hits=new Map();
  if(corpus==="V"){
    // Check even the deferred targets on the fully enabled, decoded oracle.
    const all=[];
    const {rejected,mats}=oracle(input,t=>all.push(t));
    assert.equal(rejected,Number(/^(foreign|noCandidate)-/.test(label)));
    const family=label.split("-")[0];
    if(!variants.has(family))variants.set(family,new Set());
    variants.get(family).add(JSON.stringify(input));
    if(proj){
      const e=input.layout.walls[0]?.elements[0];
      if(Object.hasOwn(projectionTargets,family)){
        const [part,n,sub=0]=projectionTargets[family];
        assert.equal(all.filter(t=>t.part===part&&t.sub===sub).length,n,label);
        assert(all.some(t=>t.etype),label);
      }
      if(family==="tie")assert.deepEqual([e.u,e.spacing],[[1,2.25],.5]);
      if(family==="box2")assert.deepEqual(e.windows,[[1.5,1.9],[.8,1.2]]);
      if(family==="genGlass")assert.deepEqual([e.kind,e.shape,e.rail],["glass","round","rail_glass"]);
      if(family==="genOriel")assert.equal(e.windows.length,3);
      if(family==="equalSill")assert(e.windows[0][0]===e.windows[1][0]&&e.windows[0][1]>e.windows[1][1]);
    }
    if(arch && family==="archTop"){
      const e=input.layout.walls[0].elements[0];
      assert.deepEqual([e.u,e.v,e.arch.rise],[[0,.86],[.2,3],.43]);
      assert.equal(all.filter(t=>t.part===10).length,15);
    }
    if((arch||proj) && family==="portalEmpty"){
      assert.equal(all.filter(t=>t.part===23 && t.sub).length,0);
      assert.equal(all.filter(t=>t.part===26).length,5);
    }
    if(arch && family==="portalEdge"){
      assert.deepEqual(all.filter(t=>t.part===23 && t.sub).map(t=>t.sub),[2,2,3]);
    }
    for(const [name,e,p,s,lo,hi] of targets){
      if(name!==family)continue;
      const tag=[e,p,s].join("/");
      const n=all.filter(t=>t.nv>=3&&key(t)===tag).length;
      assert(+lo<=n && n<=+hi,label+" "+tag+" got "+n);
    }
    if(family==="zones")assert.deepEqual([...mats.keys()].map(k=>k.slice(prefix.length)),
      ["brick_brown","brick_dark","brick_orange","brick_charcoal","brick_grey"]);
    if(family==="painted"||family==="portal"||family==="portalZones"){
      const e=input.layout.walls[0].elements[0];
      if(family==="painted"){
        assert(!e.arch && e.v[0]===0 && e.v[1]===2);
        assert.deepEqual(input.layout.wall_zones.map(z=>z.v),[[-1,1],[1,4]]);
      }else{
        const [m]=e.frame.mullions;
        assert(e.u[0]<m && m-e.u[0]<e.frame.width/2);
      }
      const reveals=all.filter(t=>t.part===10);
      assert(reveals.length && reveals.every(t=>t.name===prefix+(family==="portal"?"brick_brown":"brick_grey")));
    }
    for(const t of all)if(!t.etype||selected(t.part,t.sub))hits.set(key(t),(hits.get(key(t))??0)+1);
  }
  return {
    tap(t){
      assert(t.nv>=3 && (!t.etype||selected(t.part,t.sub)));
      const tag=key(t), id=[tag,t.seg,t.wall,t.elem].join("/");
      if(corpus==="V")hits.set(tag,(hits.get(tag)??0)-1);
      const map=counts[corpus];
      if(!map.has(tag))map.set(tag,[0,0]);
      const row=map.get(tag);
      if(!seen.has(id)){
        row[0]++;
        if(arch && corpus==="F" && tag==="1/25/0"){
          const e=input.layout.walls[t.wall].elements[t.elem];
          if(e.arch.rise<.2)lowArches++;
        }
      }
      seen.add(id);
      row[1]++;
    },
    end(){for(const [tag,n] of hits)assert.equal(n,0,label+" "+tag);}
  };
}

// R2-5a Fells census, projected onto the selected writers. Include zero rows.
const expected=[
  [0,1,0,9409],[0,1,1,0],[0,1,2,31],[0,2,0,8348],[0,2,1,0],[0,2,2,27],
  [0,3,0,33],[0,3,1,0],[0,3,2,1],[0,4,0,688],[0,5,0,90],
  ...(proj?[
    [8,30,0,30],[10,31,0,0],[11,32,0,0],[11,32,1,0],[14,33,0,84],[14,34,0,62],[14,35,0,62],
  ]:arch?[
    [1,10,1,203],[1,11,1,0],[1,20,0,203],[1,21,0,2],[1,25,0,203],[1,25,1,203],
    [1,25,2,169],[1,26,0,30],[1,27,0,9],[1,27,1,9],
    [2,10,1,0],[2,11,1,0],[2,20,0,0],[2,25,0,0],[2,25,1,0],[2,25,2,0],[2,26,0,0],
    [3,10,1,5],[3,11,1,5],[3,20,0,5],
    [6,10,1,5],[6,22,0,5],[6,23,0,5],[6,23,1,5],[6,23,2,0],[6,23,3,4],[6,23,4,1],
    [6,26,0,5],[7,24,0,18],
  ]:[
  [1,10,0,27625],[1,11,0,0],[1,12,0,27625],[1,13,0,27813],[1,14,0,21292],[1,15,0,31],
  ...[10,11,12,13,14,15].map(p=>[2,p,0,0]),
  [3,10,0,1641],[3,11,0,1641],[3,16,0,20],[3,17,0,1641],[3,18,0,1466],
  [4,10,0,593],[4,11,0,591],[4,12,0,2],[4,19,0,593],
  [5,10,0,285],[5,11,0,284],[5,12,0,1],[5,19,0,0],
  [9,36,0,11],[12,37,0,19],[12,37,1,6],[13,38,0,94],[15,39,0,10928],[16,40,0,275],
  ]),
];
export function checkCoverage(mode){
  const rows=["etype,part,sub,F_instances,F_records,V_instances,V_records"];
  const extra=new Set([...counts.F.keys(),...counts.V.keys()]);
  for(const [e,p,s,n] of expected){
    const tag=[e,p,s].join("/");
    extra.delete(tag);
    const f=counts.F.get(tag)??[0,0],v=counts.V.get(tag)??[0,0];
    if(mode!=="V")assert.equal(f[0],n,tag);
    if(mode!=="F")assert(v[0]>=3,tag+" missing synthetic instances");
    rows.push([e,p,s,...f,...v].join(","));
  }
  assert.equal(extra.size,0);
  if(proj && mode!=="F"){
    for(const name of Object.keys(projectionTargets))assert.equal(variants.get(name)?.size,3,name);
    assert.equal(variants.get("repeat")?.size,20);
  }
  if(arch && mode!=="V")assert.equal(lowArches,11);
  if(arch && mode!=="F"){
    for(const name of ["archTop","archedPaint","archedBalcony","archedTrim","archedSurround",
                       "portalEmpty","portalEdge","roundPlain"])assert.equal(variants.get(name)?.size,3,name);
  }
  if(mode!=="F")for(const [name] of targets)assert.equal(variants.get(name)?.size,3,name);
  if(mode==="all")console.log(rows.join("\n"));
}
