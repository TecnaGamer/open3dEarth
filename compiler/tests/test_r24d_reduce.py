"""DEDUCED. Run the real Node reducer against boundary and corruption fixtures."""
from pathlib import Path
import subprocess

TOOLS = Path(__file__).resolve().parents[2] / 'research/places/r2/tools'


def node(script):
    subprocess.run(['node', '--input-type=module', '-e', """
import assert from 'node:assert/strict';
import * as D from './analyse_r24d.mjs';
""" + script], cwd=TOOLS, check=True)


def test_unique():
    node("""
const rows=[['2_1_1',1,2],['2_1_1',2,2],['0_0_0',1,0],['0_0_0',2,0]];
const refused=Array(2).fill({tile:'0_0_0',code:208});
const r=D.unique(rows,refused);
assert.deepEqual([r.tiles2,r.tiles0,r.refused],[1,1,1]);
for(const [extra,why] of [[rows[0],/load sequence/],[['2_1_1',3,0],/changed layout/],
  [['unknown',1,2],/bad tile/],[['2_1_1',4,2],/load sequence/]])
  assert.throws(()=>D.unique([...rows,extra],refused),why);
assert.throws(()=>D.unique(rows,[{tile:'2_1_1',code:208}]),/refusal/);
""")


def test_speed():
    node("""
const s=(p50,min=p50,max=p50)=>({p50,min,max});
const t={charged:s(3),showFrame:s(.9),low:s(2),high:s(3.4)};
assert(D.line(t,s(.99),0).speedPass);
assert(D.line(t,s(.99),0).uncertain);
assert(!D.line({...t,charged:s(3.00001)},s(0),0).speedPass);
assert(!D.line(t,s(1),0).uploadEligible);
assert(!D.line(t,s(.9),1).uploadEligible);
assert(!D.line({...t,showFrame:s(1.1)},s(.9),0).showPass);
assert(D.line({...t,charged:s(2.9,2.8,3.1)},s(.9),0).repeat);
""")


def test_campaign():
    node("""
const entries=D.plan();
assert.equal(entries.length,107);
assert.equal(new Set(entries.map(x=>x.id)).size,107);
for(const [i,e] of entries.entries()){
  const q=new URLSearchParams(e.q);
  assert(!q.has('probe'));
  assert.equal(q.has('warmup'),e.arm==='upload');
  assert.equal(q.get('core'),'1');
  assert.equal(q.get('bake'),['classic','repeat'].includes(e.arm)?'0':'1');
  if(e.rep&&e.mode==='stream')assert.equal(entries[i-1].id,e.id.replace('_stream_','_oracle_'));
}
for(const n of [1,2,3])for(const s of [13.9,30,82]){
  const arms=entries.filter(e=>e.rep===n&&e.speed===s&&e.mode==='stream').map(e=>e.arm);
  assert.deepEqual(arms.sort(),['bake','classic','upload']);
}
assert.throws(()=>D.report(()=>({plan:'r24d',finished:true,done:106,total:107,errors:[]})),/incomplete/);
""")


def test_g2_and_bootstrap_source():
    old = (TOOLS / 'analyse_r24pre.mjs').read_text()
    new = (TOOLS / 'analyse_r24d.mjs').read_text()
    for start, end in [('function deferredMetric', 'export function reduceRun'),
                       ('const shown=events.map', 'const timed=units.filter')]:
        assert old[old.index(start):old.index(end)].strip() in new
    node("""
const run=Array.from({length:100},(_,distance)=>({distance,outside:1,render:2,calls:10,triangles:100}));
const b=structuredClone(run);
b[0].calls=9;b[0].triangles=97;
assert.equal(D.steady([{run},{run:b}]).underDraw,1);
b[1].triangles=98;
assert.throws(()=>D.steady([{run},{run:b}]),/under-draw/);
""")


FIXTURE = """
import {readFileSync} from 'node:fs';
const corpus=JSON.parse(readFileSync('r24d-uv.json')).tiles;
const plan=D.plan(),fix=[1,2,10,14];
function fixture(e){
  if(!e)return {plan:'r24d',finished:true,total:107,done:107,errors:[]};
  const baked=!['classic','repeat'].includes(e.arm);
  const core={on:true,badBlob:0,fallbacks:[],workers:Array(4).fill({on:true}),warmN:96,warmIso:false,
    warmAuto:false,warmup:e.arm==='upload',tiles:33,chunks:0,draws:2251,
    objects:baked&&e.arm!=='perDraw'?221:2251,bake:{on:baked,ok:true,transparent:0,noVerdict:0,
      demoted:0,refused:[],tiles2:baked?33:0,tiles0:baked?0:33,groups:baked?2251:0}};
  const r={id:e.id,entry:structuredClone(e),attempt:1,core,env:{w:800,h:600,dpr:1,ua:'test'}};
  if(e.kind==='shot')return {...r,w:e.w,h:e.h,png:'data:image/png;base64,AA==',
    stats:{fix,errors:[],firstFrameMs:10,viewCompleteMs:20}};
  if(e.page==='pixel.html')return {...r,errors:[],picks:[1,2,3,null,null],checks:Array(4).fill({error:0,triangles:1,calls:1}),
    views:Array(3).fill({w:1,h:1}),shots:Array(3).fill(baked?'AQAAAA==':'AAAAAA=='),
    digests:Object.keys(corpus).map(id=>[id,...Array(32).fill(+baked)])};
  const p={arm:e.arm,completed:[],groups:[],units:[],parts:[],programs:[],createBuffer:[],bufferData:[],
    fixesEffective:[10,14],bootPrograms:2,dropped:0,frames:[],main:[],multi:[],
    methods:{createVertexArray:{calls:32,ms:1},vertexAttribPointer:{ms:2}}};
  const t={s:[],dt:[],work:[],sw:[],sin:[],late:[]};
  const row=(kind,f,id,lvl,ms)=>[kind,f,id,lvl,ms,...Array(13).fill(0)];
  for(let i=0;i<300;i++){
    const frame=row('frame',i,null,null,1);
    frame[12]=10+i%7;
    if(i>=160&&i%5===Math.floor(i/5)**2%5){frame[10]=2;frame[4]+=.125;}
    p.frames.push(frame);p.main.push([i,4,3,[],'run',100,1000]);
    t.s.push(i);t.dt.push(16);t.work.push(4);t.sw.push(1);t.sin.push(0);t.late.push(0);
  }
  let j=0;
  for(const [id,x] of Object.entries(corpus)){
    const lvl=+id[0],n=baked?x.chunks2:x.chunks0;
    core.chunks+=n;p.completed.push([id,1,baked?2:0]);
    if(lvl===2){
      p.main[j][3].push([id,lvl,1]);p.main[j][2]+=.25;j+=6;
    }
    for(let i=0;i<n;i++){
      const split=v=>Math.floor(v/n)+(i<v%n?1:0);
      const groups=split(x.draws),objects=baked?1:groups,bytes=split(x.bytes);
      for(const stage of ['build','warm']){
        const u=row(stage,0,id,lvl,.1);u[5]=objects;u[6]=1;
        if(stage==="warm")u[8]=bytes;
        p.units.push(u);p.groups.push(groups);p.parts.push([[id,lvl,1,objects,groups,bytes]]);
        p.programs.push([2,2]);p.createBuffer.push(0);p.bufferData.push(1);
      }
    }
  }
  return {...r,prof:p,t,path:'street',speed:e.speed,mode:e.mode,sms:0,fadeMs:0,hiddenDuringRun:0,
    load:{tilesLoaded:33,errors:[]},fixes:fix,pop:{n:1,maxPct:.1}};
}
"""


def test_full_report():
    node(FIXTURE + """
const r=D.report(id=>fixture(plan.find(e=>e.id===id)));
assert.equal(r.placebo.N,30);
assert.equal(r.summary.bake.classic.treatment.showFrame.p50,.25);
assert.equal(r.summary.upload.bake.showFrameIncrease,0);
assert.equal(r.summary.upload.u1.claimed,false);
assert.equal(r.visual[0].changed,1);
assert.equal(Object.keys(r.runs).length,27);
assert.equal(r.runs.r24d_1_30_stream_bake.layouts.tiles2,33);
assert.equal(r.runs.r24d_1_30_stream_classic.layouts.tiles0,33);
""")


def test_rejections():
    node(FIXTURE + """
const e=plan.find(e=>e.arm==='upload'&&e.mode==='stream');
for(const [mutate,why] of [
  [r=>r.core.bake.on=false,/bake evidence/],[r=>r.core.bake.demoted++,/bake evidence/],
  [r=>r.core.warmup=false,/bake evidence/],[r=>r.core.badBlob++,/core/],
  [r=>r.core.bake.refused.push({tile:'2_0_0',code:208}),/bake evidence/],
  [r=>r.core.workers.pop(),/core/],[r=>r.prof.bufferData.fill(0),/missing GL warm uploads/],
  [r=>r.prof.completed.pop(),/reload or lost load/],[r=>r.prof.completed[0][2]=0,/reload or lost load/],
  [r=>r.prof.groups[0]++,/groups/],[r=>r.prof.parts[0][0][5]++,/tile manifest/],
  [r=>r.prof.programs.pop(),/dropped.alignment/],[r=>r.prof.main[0][3].pop(),/missing show/],
  [r=>r.entry.q+='&bake=0',/plan or site hash/],[r=>r.attempt++,/invalid run/],
  [r=>r.prof.dropped++,/dropped.alignment/],[r=>r.prof.frames.forEach(x=>x[10]=0),/singular VAO/]
]){
  const r=fixture(e);mutate(r);assert.throws(()=>D.reduceRun(r,e),{name:'AssertionError',message:why});
}
const frames=Object.fromEntries(plan.slice(0,5).map(e=>[e.arm,fixture(e)]));
for(const [arm,why] of [['repeat',/repeat noise/],['upload',/warmup/],['perDraw',/grouping/]]){
  const bad=structuredClone(frames);bad[arm].shots[0]='AgAAAA==';assert.throws(()=>D.pixels(bad),why);
}
""")


def test_observation_only():
    import runpy
    make = runpy.run_path(str(TOOLS / 'make_r24d.py'))
    src = (TOOLS.parents[3] / 'compiler/web/static/reader.js').read_text()
    observed = make['observe'](src)
    for start, end in [('function chunkBuild(', 'function blobDone('),
                       ('function warmRender(', 'function effectiveFix('),
                       ('function streamStep(', 'function select(')]:
        assert src[src.index(start):src.index(end, src.index(start))] in observed


def test_pins():
    from hashlib import sha256
    for line in (TOOLS / 'r24d-tools.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        assert sha256((TOOLS.parents[3] / name).read_bytes()).hexdigest() == digest
    assert sha256((TOOLS / 'analyse_r24pre.mjs').read_bytes()).hexdigest() == (
        'd84972752b776e8d1f53d37bc6c6a94d20b7c68f6440c5c8581365b30549e4c5')


def test_timing_accounting():
    node(FIXTURE + """
const e=plan.find(e=>e.arm==='bake'&&e.rep===1&&e.speed===30&&e.mode==='stream');
const r=fixture(e),p=r.prof;
p.main[0][3].push(p.main[6][3].pop());
const out=D.reduceRun(r,e);
assert.equal(out.shown.length,25);
assert.equal(out.showFrame,.25);
assert.equal(out.shown[0].simultaneous,2);
assert(Math.abs(out.shown[0].charged-out.shown[0].raw-.125-out.deferred)<1e-9);
assert(Math.abs(out.vaoFit.cHat-.0625)<1e-9);
assert.equal(out.shown[0].low,out.shown[0].build+out.shown[0].single+out.deferredLow);
assert.equal(out.shown[0].high,out.shown[0].raw+out.deferredHigh+.25);
""")


def test_upload_and_first_view_failures():
    node(FIXTURE + """
const r=D.report(id=>{
  const row=fixture(plan.find(e=>e.id===id));
  if(row.entry?.arm==='upload'){
    if(row.speed===82&&row.mode==='stream')row.t.late[3]=1;
    if(row.entry.kind==='shot')row.stats.viewCompleteMs=71;
  }
  return row;
});
assert.equal(r.summary.upload.u1.late82,3);
assert.equal(r.summary.upload.decision.uploadEligible,false);
assert.equal(r.summary.upload.firstPass,false);
assert.equal(r.summary.upload.eligible,false);
assert.equal(r.summary.bake.firstPass,true);
""")


CAMPAIGN = FIXTURE + """
function campaign(change){
  return D.report(id=>{
    const e=plan.find(x=>x.id===id),r=fixture(e);
    if(e)change(r,e);
    return r;
  });
}
"""


def test_dt_and_pop_rules():
    node(CAMPAIGN + """
const {summary}=campaign((r,e)=>{
  if(e.speed===82){
    r.t.dt[0]=e.mode==='oracle'?60:e.arm==='classic'?50:e.rep===1?66.7:67;
    if(e.mode==='stream')r.pop.maxPct+=.01;
  }else if(e.speed)r.t.dt[0]=16.8;
});
for(const arm of ['classic','upload','bake']){
  const s=summary[arm];
  assert.equal(s.flyPass,true);
  const fast=s.timing.filter(x=>x.speed===82);
  assert.deepEqual(fast.map(x=>x.aboveClassic),[false,arm!=='classic',arm!=='classic']);
  assert(fast.every(x=>x.classicDtMax===50&&x.oracleDtMax===60));
  assert(s.u1.popDelta.every(d=>Math.abs(d-.01)<1e-9));
}
const bad=campaign((r,e)=>{
  if(e.mode!=='stream')return;
  if(e.arm==='classic'&&e.speed===13.9||e.arm==='bake'&&e.speed===30)r.t.dt[1]=16.81;
  if(e.arm==='upload'&&e.speed===82)r.t.late[0]=1;
});
for(const s of Object.values(bad.summary))assert.equal(s.flyPass,false);
""")


def test_speed_dispositions():
    node(CAMPAIGN + """
for(const [n,expected] of [[3,'FAIL'],[1,'REPEAT']]){
  const {summary}=campaign((r,e)=>{
    if(e.arm==='bake'&&e.speed===30&&e.rep<=n&&e.rep)
      for(const u of r.prof.units)if(u[0]==='build')u[4]=2;
  });
  assert.equal(summary.bake.decision.speedPass,n===1);
  assert.equal(summary.bake.disposition,expected);
}
const bounds=campaign((r,e)=>{
  if(!e.rep||e.speed!==30)return;
  const p=r.prof;
  for(let i=0;i<144;i+=12){
    p.main[i][3].push(p.main[i+6][3].pop());
    p.main[i][2]=5;
  }
});
assert.equal(bounds.summary.bake.disposition,'REVIEW BOUNDS');
""")


def test_visual_hold():
    node(CAMPAIGN + """
const r=campaign((r,e)=>{
  if(e.page==='pixel.html'&&e.arm==='perDraw')r.shots[0]='AwAAAA==';
  if(e.arm==='upload'&&e.speed===30)for(const u of r.prof.units)u[4]=3;
});
assert.match(r.visual.error,/grouping/);
for(const arm of ['bake','upload']){
  assert.equal(r.summary[arm].disposition,'HOLD VISUAL');
  assert.equal(r.summary[arm].decision.speedPass,arm==='bake');
}
assert.equal(r.summary.upload.timingDisposition,'FAIL');
""")


def test_shown_and_steady_diagnostics():
    node(CAMPAIGN + """
const early=(r,i)=>r.prof.main.unshift([0,4,3,r.prof.main[i][3].splice(0),'boot',100,1000]);
function shift(r,i){
  early(r,i);
  r.prof.main.forEach((row,j)=>row[0]=j);
  r.prof.frames.forEach(row=>row[1]++);
}
assert.throws(()=>campaign((r,e)=>{
  if(e.rep===2&&e.speed===30&&e.mode==='stream')shift(r,e.arm==='upload'?6:0);
}),/shown L2 IDs/);
const s=campaign((r,e)=>{
  if(!e.speed)return;
  shift(r,0);
  if(e.arm!=='classic')for(const row of r.prof.main){
    row[2]+=1;row[5]*=2;row[6]*=3;
  }
}).summary.bake;
assert.equal(s.charged.length,3);
assert(s.charged.every(x=>x.max>x.p50&&x.shown===24));
assert(s.steady.every(x=>x.renderDeltaP50===1&&x.callRatioP50===2&&x.triangleRatioP50===3));
assert(!('uploadEligible' in s.decision));
""")


def test_mixed_warm_texture_compile():
    node(FIXTURE + """
const e=plan.find(e=>e.speed===30&&e.arm==='bake'&&e.rep===1&&e.mode==='stream');
const r=fixture(e),p=r.prof;
const a=1,b=p.parts.findIndex((parts,i)=>i>a&&p.units[i][0]==='warm'&&parts[0][0]!==p.parts[a][0][0]);
p.parts[a].push(...p.parts[b]);p.multi=[a];p.groups[a]+=p.groups[b];
for(const k of [4,5,6,8])p.units[a][k]+=p.units[b][k];
p.units[b]=['tex',0,null,null,.01,...Array(13).fill(0)];p.groups[b]=0;p.parts[b]=[];
p.programs[a]=[2,3];
const out=D.reduceRun(r,e);
assert.deepEqual(out.mixed,[a]);assert.equal(out.compile.length,1);assert.equal(out.counts.tex.n,1);
""")


def test_bake_increase_does_not_gate():
    node("""
const t={charged:{min:2,max:2,p50:2},showFrame:{min:.2,max:.4,p50:.3},low:{p50:1},high:{p50:2}};
assert.equal(D.line(t,null,0).repeat,false);
assert.equal(D.line(t,{min:.9,max:1.1,p50:.95},0).repeat,true);
""")


def test_d2_relative_dt():
    node(CAMPAIGN.replace('D.report', 'D2.report') + """
import * as D2 from './analyse_r24d2.mjs';
for(const speed of [13.9,30,82]){
  const {summary}=campaign((r,e)=>{
    if(!e.speed)return;
    r.t.dt[0]=e.mode==='oracle'?90:e.rep===2?50:60;
    if(e.rep===2&&e.mode==='stream'&&e.speed===speed){
      if(e.arm==='bake')r.t.dt[0]=66.7;
      if(e.arm==='upload')r.t.dt[0]=66.701;
      if(e.arm==='classic')r.t.late[0]=1;
    }
  });
  assert.equal(summary.bake.flyPass,true,'inclusive one-frame limit');
  assert.equal(summary.upload.flyPass,false,'over same-rep limit');
  assert.equal(summary.classic.flyPass,false,'late frame');
  const row=summary.upload.timing.find(x=>x.rep===2&&x.speed===speed);
  assert.deepEqual([row.aboveClassic,row.classicDtMax,row.oracleDtMax],[true,50,90]);
}
""")


def test_d2_split_visual():
    node(CAMPAIGN.replace('D.report', 'D2.report') + """
import * as D2 from './analyse_r24d2.mjs';
const {visual:v,summary}=campaign((r,e)=>{
  if(e.id==='r24d_pixel_upload')r.checks[0]={error:0,calls:1,triangles:2};
});
assert.notEqual(summary.bake.disposition,'HOLD VISUAL','upload isolated');
assert.equal(summary.upload.disposition,'HOLD VISUAL');
assert.equal(v.bake.disposition,'VISUAL OK');
assert.match(v.upload.reasons.join(),/upload.*triangles/);
assert.equal(v.unculled.upload.triangles,2);
assert.equal(Object.keys(v.pairs).length,6);
assert.equal(v.pairs.bakeUpload.status,'equal');
assert.deepEqual(v.pairs.bakeUpload.views[0].histogram,{0:1});
assert.deepEqual(v.pairs.classicBake.views[0],{w:1,h:1,changed:1,max:1,fraction:1,histogram:{1:1}});
const frames=Object.fromEntries(plan.slice(0,5).map(e=>[e.arm,fixture(e)]));
for(const [arm,why] of [['repeat',/classicRepeat/],['perDraw',/perDrawBake/],['upload',/bakeUpload/]]){
  const bad=structuredClone(frames);bad[arm].shots[0]='AQAA/w==';
  const x=D2.pixels(bad);
  assert.match(x[arm==='upload'?'upload':'bake'].reasons.join(),why);
  assert.equal(x.upload.disposition,arm==='perDraw'?'VISUAL OK':'HOLD VISUAL');
}
frames.upload.shots[0]='AA==';
frames.perDraw.core.badBlob++;
const x=D2.pixels(frames);
assert.match(x.pairs.bakeUpload.error,/RGBA size/);
assert.match(x.bake.reasons.join(),/perDraw.*core/);
assert.equal(x.pairs.classicBake.status,'different');
assert.equal(x.pairs.perDrawBake.status,'equal');
assert.equal(x.upload.disposition,'HOLD VISUAL');
""")


def test_d2_decimal_boundary():
    node(CAMPAIGN.replace('D.report', 'D2.report') + """
import * as D2 from './analyse_r24d2.mjs';
const {summary}=campaign((r,e)=>{
  if(e.mode==='stream')r.t.dt[0]=e.arm==='classic'?33.4:e.arm==='bake'?50.1:50.100001;
});
assert.equal(summary.bake.flyPass,true,'33.4 plus 16.7 is inclusive');
assert.equal(summary.upload.flyPass,false,'strictly over decimal boundary');
""")
