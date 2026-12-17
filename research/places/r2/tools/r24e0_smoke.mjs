// LOCAL-MEASURED — offline only. Historical pixels and charged cost can be
// replayed. New poses, visibility, renderer label and static samples below
// are synthetic. Never retain the mixed report as campaign evidence.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {plan,reduceRun} from './analyse_r24d2.mjs';
import {checkedPlan,pixels,report,stream,dryRun} from './analyse_r24e0.mjs';
import F from '../../../../compiler/web/static/fly.js';

const [raw,scratch]=process.argv.slice(2);
const local=file=>readFileSync(new URL('../'+file,import.meta.url));
const entries=checkedPlan(local('results_r24e0/plan_r24e0.json'));
const hashes=new Map(local('results_r24d_win/raw_D_sha256.txt').toString().trim().split(/\r?\n/)
  .map(l=>l.split('  ').reverse()));
function get(id){
  const buf=readFileSync(join(raw,id+'.json'));
  assert.equal(createHash('sha256').update(buf).digest('hex'),hashes.get(id+'.json'));
  return JSON.parse(buf);
}
const images=['classic','repeat','perDraw','bake'].map(arm=>get('r24d_pixel_'+arm));
for(let i=0;i<3;i++){
  const arms=Object.fromEntries(images.map(r=>[r.entry.arm,Buffer.from(r.shots[i],'base64')]));
  const p=pixels(arms,574,203);
  assert(p.rule1);
  assert.equal(p.changed,[1230,4262,16150][i]);
  assert.equal(p.offEdge,[0,0,4][i]);
  console.log('LOCAL-MEASURED D changed, off edge',p.changed,p.offEdge);
}
const w=2541,h=1055;
function camera({id,eye,target}){
  const [a,b,c]=eye.map((x,i)=>x-target[i]);
  const yaw=Math.atan2(a,-b),pitch=Math.atan2(c,Math.hypot(a,b));
  const s=Math.sin(yaw),t=Math.sin(pitch),u=Math.cos(yaw),v=Math.cos(pitch);
  const f=1+Math.SQRT2;
  return {id,w,h,world:[u,0,-s,0,-s*t,v,-u*t,0,s*v,t,u*v,0,eye[0],eye[2],-eye[1],1],
    projection:[f*h/w,0,0,0,0,f,0,0,0,0,-9000.5/8999.5,-1,0,0,-9000/8999.5,0]};
}
const black=Buffer.alloc(w*h*4).toString('base64');
const spot=Buffer.alloc(w*h*4);
spot[4*((h-1-234)*w+608)]=16;
const marked=spot.toString('base64');
const read=id=>{
  if(id==='plan_r24e0__done')return {plan:'plan_r24e0',finished:true,done:40,total:40,
    errors:[],attempt:1,current:null,hidden:false};
  const e=entries.find(x=>x.id===id);
  const meta={id,entry:e,hidden:false,gpuName:'synthetic 3060'};
  if(e.mode){
    const old=plan().find(x=>x.rep===e.rep&&x.speed===30&&x.mode==='stream'&&x.arm===e.arm);
    const r=get(old.id),d=reduceRun(r,old);
    const dense=d.shown.filter(x=>x.groups>=99);
    assert.equal(dense.length,8);
    console.log('LOCAL-MEASURED D rep, arm, charged median, steady max calls',e.rep,e.arm,
      F.pct(dense.map(x=>x.charged),.5),Math.max(...d.run.filter(x=>!x.masked&&!x.vao).map(x=>x.calls)));
    assert.throws(()=>stream(r,old),/visible L2/);
    const seen=new Set();
    for(const row of r.prof.main){
      for(const [key,lvl] of row[3])if(lvl===2)seen.add(key);
      row.push([...seen]);
    }
    return {...r,...meta};
  }
  const src=images.find(r=>r.entry.arm===e.arm);
  const frames=e.frames?e.views.map(()=>Array(300).fill({calls:100,render:1,triangles:900})):[];
  return {...src,...meta,views:e.views.map(camera),picks:e.views.map(()=>src.picks),
    checks:[src.checks[0],...e.views.map(()=>src.checks[1])],shots:e.frames?[]:[
      e.views[0].id==='F1'&&['perDraw','bake'].includes(e.arm)?marked:black],frames};
};
const dir=mkdtempSync(join(scratch,'synthetic-'));
try{
  const dry=id=>{
    if(id==='dry_r24e0__done')return {...read('plan_r24e0__done'),done:2,total:2,plan:'dry_r24e0'};
    const r=read(id.slice(4));
    return {...r,id,entry:{...r.entry,id},gpuName:'synthetic 3060 D3D11'};
  };
  dryRun(entries,dry);
  assert.throws(()=>dryRun(entries,id=>{
    const r=dry(id);
    if(r.frames?.length)r.frames[6].pop();
    return r;
  }));
  const result=report(entries,read,join(dir,'temporary'));
  assert(result.Bnumeric&&result.Cnumeric===result.street.every(s=>s.T1)&&result.street.every(s=>!s.T2));
  assert(!result.T2.gate&&!result.T2.pass&&result.T1.gate);
  console.log('LOCAL-MEASURED synthetic membership n and p95',result.street.map(s=>[s.n,s.denseTiming.delta.p95]));
  assert(result.fixed.length===7&&result.cropList.length===73&&result.flip==='HOLD');
  const index=JSON.parse(readFileSync(join(dir,'temporary',result.cropIndex)));
  assert.deepEqual(index,result.cropList);
  const peak=index.find(x=>x.feature==='peak');
  assert.deepEqual([peak.x,peak.y,peak.width,peak.height],[512,138,192,192]);
  for(const item of index){
    const png=readFileSync(join(dir,'temporary',item.file));
    assert(png.readUInt32BE(16)===item.width*2&&item.width<=512&&png.readUInt32BE(20)===item.height);
  }
  console.log('LOCAL-MEASURED synthetic campaign controls passed');
}finally{rmSync(dir,{recursive:true});}
