// DEDUCED. One plan definition for the suite and offline validation.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {lstatSync,readFileSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import F from '../../../../compiler/web/static/fly.js';

const reader='b486b5c905bfacc78b25d268117ac96efd798faa55d688935b354276f6efb0f9';
const wasm='6c9e5281c462d2699e823eaf863d0e85c56f95155c143b35c725de31ce8cdac1';
const slow={A:['P4','P1a'],B:['P1a','P2','P3','P1b']},fast=['P4','P1b','P3'];
const name=s=>'r24'+s;
const sum=a=>a.reduce((x,y)=>x+y,0),med=a=>F.pct(a,.5);
const natural=n=>Number.isSafeInteger(n)&&n>=0,valid=n=>Number.isFinite(n)&&n>=0;
const MiB=1048576;
export function plan(stage){
  assert(['A','B'].includes(stage));
  const entries=[];
  function add(pair,rep,speed,arm,mode='stream'){
    const id=[name(stage),pair,rep,speed,mode,arm].join('_');
    const q='fly=street&speed='+speed+'&flymode='+mode+'&core=1&fix=10,14&prof=1&probe='+arm+(speed===82?'&pop=1':'');
    entries.push({id,q,kind:'fly',timeout:400,siteHash:reader,wasmHash:wasm});
  }
  for(const arm of ['P0',...slow[stage],...(stage==='B'?['P4']:[])])add('prime',0,30,arm);
  for(const speed of stage==='A'?[30]:[30,82]){
    const arms=speed===30?slow[stage]:['P0',...fast];
    for(let i=0;i<3;i++){
      for(const pair of [...arms.slice(i),...arms.slice(0,i)]){
        for(const arm of speed===82?[pair]:i%2?[pair,'P0']:['P0',pair]){
          if(speed===82)add(pair,i+1,speed,arm,'oracle');
          add(pair,i+1,speed,arm);
        }
      }
    }
  }
  return entries;
}

export function prepare(site,stage){
  for(const [file,hash] of [['reader.js',reader],['instr/o3e_reader.wasm',wasm]]){
    const path=join(site,file);
    assert(lstatSync(path).isFile()&&createHash('sha256').update(readFileSync(path)).digest('hex')===hash,file);
  }
  writeFileSync(join(site,'plans',name(stage)+'.json'),JSON.stringify(plan(stage),null,1),{flag:'wx'});
}

// Normal equations with pivoting. P0/P4 have identical object and group columns.
export function fit(tiles){
  const rows=tiles.map(t=>[t.objects,t.groups,t.bytes/MiB,t.raw]);
  const a=[0,1,2].map(i=>[0,1,2,3].map(j=>sum(rows.map(r=>r[i]*r[j]))));
  for(let i=0;i<3;i++){
    for(let j=i+1;j<3;j++)if(Math.abs(a[j][i])>Math.abs(a[i][i]))[a[i],a[j]]=[a[j],a[i]];
    const pivot=a[i][i];
    if(Math.abs(pivot)<1e-9)return {rankDeficient:true};
    a[i]=a[i].map(x=>x/pivot);
    for(let j=0;j<3;j++)if(i!==j)a[j]=a[j].map((x,k)=>x-a[j][i]*a[i][k]);
  }
  const [b,g,u]=a.map(r=>r[3]),predicted=sum(a.map((r,i)=>r[3]*med(rows.map(x=>x[i]))));
  const measured=med(rows.map(x=>x[3]));
  return {b,g,u,predicted,measured,disagreement:Math.abs(predicted-measured)>.15*measured};
}

const metrics=['build','warm','raw','show','main','charged','low','high','showLow','showHigh'];
const stats=values=>({p50:med(values),min:Math.min(...values),max:Math.max(...values)});
function summarize(tiles){
  return Object.fromEntries(metrics.map(k=>[k,stats(tiles.map(t=>t[k]))]));
}

export function reduceRun(r,e){
  assert(r,'missing arm '+e.id);
  const {prof:p,core:c,t}=r,q=new URLSearchParams(e.q),arm=q.get('probe');
  assert.deepEqual(r.entry,e,'plan or site hash');
  assert(e.siteHash===reader&&e.wasmHash===wasm,'unpinned site');
  assert(r.id===e.id&&p?.arm===arm&&r.path==='street'&&r.speed===+q.get('speed')&&r.mode===q.get('flymode'),'arm or route');
  assert(r.attempt===1&&!r.error&&r.hiddenDuringRun===0&&!r.load.errors.length&&r.load.tilesLoaded===33,'invalid run or reload');
  assert(c.on&&c.tiles===33&&c.draws===2251&&!c.fallbacks.length&&c.badBlob===0&&c.workers.length&&
    c.workers.every(w=>w.on)&&c.warmN===96&&c.warmIso===false,'core');
  assert.deepEqual(r.fixes,[1,2,10,14]);
  assert([10,14].every(k=>p.fixesEffective.includes(k))&&natural(p.bootPrograms)&&p.bootPrograms>0,'boot');
  assert(t.dt.length&&['dt','work','sw','sin','late'].every(k=>t[k].length===t.dt.length&&t[k].every(valid)),'timings');
  if(r.speed===82)assert(r.pop?.n>0&&valid(r.pop.maxPct),'pop');
  assert(p.dropped===0&&['parts','programs','createBuffer','bufferData'].every(k=>p[k].length===p.units.length),'dropped/alignment');
  assert([...p.units,...p.frames].every(u=>u.length===18&&natural(u[1])&&u.slice(4).every(valid)),'row');
  const tiles=new Map(),times=new Map(),units=[],mixed=[];
  const key=a=>a.slice(0,3).join('/');
  for(const [i,row] of p.units.entries()){
    const [stage,f,id,lvl,ms,objects,chunks]=row,parts=p.parts[i],programs=p.programs[i];
    assert(programs.length===2&&programs.every(natural)&&programs[1]>=programs[0]&&
      natural(p.createBuffer[i])&&natural(p.bufferData[i]),'program or buffer counters');
    times.set(f,(times.get(f)||0)+ms);
    const u={i,row,parts,programs,compile:programs[1]>programs[0],creates:p.createBuffer[i],uploads:p.bufferData[i]};
    units.push(u);
    if(stage==='tex'){assert(!parts.length);continue;}
    assert(['build','warm'].includes(stage)&&parts.length&&parts[0][0]===id&&parts[0][1]===lvl,'stage');
    assert(parts.every(a=>a.length===6&&a.slice(1).every(natural)&&a[2]===1&&a[3]>0&&a[4]>=a[3]&&
      a[1]===+a[0].split('_')[0])&&new Set(parts.map(key)).size===parts.length,'parts');
    const groups=sum(parts.map(a=>a[4]));
    u.bytes=sum(parts.map(a=>a[5]));
    assert.equal(sum(parts.map(a=>a[3])),objects,'object coverage');
    if(stage==='build')assert(parts.length===1&&chunks===1&&u.bytes>0,'chunk');
    else if(parts.length>1)mixed.push(i);
    for(const a of parts){
      const k=key(a);
      if(!tiles.has(k))tiles.set(k,{key:k,lvl:a[1],objects:0,groups:0,bytes:0,build:0,warm:0,single:0,shared:0,remaining:[0,0,0]});
      const tile=tiles.get(k);
      for(let j=0;j<3;j++)tile.remaining[j]+=(stage==='build'?1:-1)*a[3+j];
      if(stage==='build'){
        tile.objects+=objects;tile.groups+=groups;tile.bytes+=u.bytes;tile.build+=ms;
      }else{
        tile.warm+=ms*a[4]/groups;
        tile[parts.length===1?'single':'shared']+=ms;
      }
    }
  }
  assert.deepEqual(mixed,p.multi,'mixed membership');
  const all=[...tiles.values()],l2=all.filter(t=>t.lvl===2);
  assert(all.length===33&&l2.length===25&&all.every(t=>t.remaining.every(v=>v===0)&&t.objects>0)&&
    sum(all.map(t=>t.groups))===2251&&sum(all.map(t=>t.bytes))===80507314&&
    units.filter(u=>u.row[0]==='build').length===c.chunks,'tile coverage');
  // Preload can flush outside GL while fly.hold keeps the frame number fixed.
  // Only the run-phase join must be one-to-one.
  const frames=new Map();
  for(const row of p.frames){
    assert(row[0]==='frame'&&natural(row[10]),'outside frames');
    frames.set(row[1],frames.has(row[1])?null:row);
  }
  const run=[],early=[],events=[],seen=new Set();
  for(const [i,[f,main,render,first,phase]] of p.main.entries()){
    assert(natural(f)&&(!i||f===p.main[i-1][0]+1)&&valid(main)&&valid(render)&&['boot','prep','settle','run'].includes(phase),'main');
    if(phase==='run'){
      assert(frames.get(f),'missing or duplicate outside frame');
      run.push({f,render,main:main-(times.get(f)||0),outside:frames.get(f)[4],vao:frames.get(f)[10]});
    }
    for(const a of first){
      const k=key(a),tile=tiles.get(k);
      assert(tile&&!seen.has(k),'unknown or duplicate show');seen.add(k);
      if(tile.lvl!==2)continue;
      if(phase==='run')events.push({tile,index:run.length-1,n:first.length});
      else early.push({k,f,phase});
    }
  }
  assert(run.length===t.dt.length&&events.length&&events.length+early.length===25,'missing show or run frame');
  const baseline=med(run.filter(x=>!x.vao).map(x=>x.outside));
  assert(baseline!==null,'no outside baseline');
  const outsideVao=sum(run.map(x=>x.vao));
  const deferred=sum(run.map(x=>x.vao?Math.max(0,x.outside-baseline):0))/events.length;
  for(const tile of l2)tile.raw=tile.build+tile.warm;
  const shown=events.map(({tile,index,n})=>{
    const x=run[index],next=run.slice(index+1,index+6);
    assert.equal(next.length,5,'short show window');
    const show=x.render-med(next.map(y=>y.render)),main=x.main-med(next.map(y=>y.main));
    const cost=Math.max(0,show),base=tile.build+tile.single+deferred;
    return {...tile,frame:x.f,simultaneous:n,unitMs:times.get(x.f)||0,show,main,
      showLow:n>1?Math.min(0,show):show,showHigh:n>1?cost:show,
      charged:tile.raw+cost+deferred,low:base+(n>1?0:cost),high:base+tile.shared+cost};
  });
  const timed=units.filter(u=>u.row[0]!=='tex'&&!u.compile);
  const uploads=timed.filter(u=>u.row[0]==='warm'&&u.row[8]>0);
  const rate=uploads.length?sum(uploads.map(u=>u.row[9]))*MiB/sum(uploads.map(u=>u.row[8])):null;
  const oversize=u=>u.bytes>524288&&u.row[6]===1&&(u.row[0]==='build'||u.row[5]===1);
  const largest=list=>list.reduce((a,b)=>!a||b.row[4]>a.row[4]?b:a,null);
  const regular=largest(timed.filter(u=>!oversize(u))),big=timed.filter(oversize);
  const noncompile=largest(timed);
  const maxima=Object.fromEntries(['build','warm'].map(k=>{
    const list=timed.filter(u=>u.row[0]===k);
    return [k,{regular:largest(list.filter(u=>!oversize(u))),oversize:largest(list.filter(oversize))}];
  }));
  const evidence=['build','warm'].every(k=>timed.some(u=>u.row[0]===k));
  const u1=evidence&&(!regular||regular.row[4]<=1)&&(!big.length||(valid(rate)&&rate>0&&big.every(u=>u.row[4]<=.2+rate*u.bytes/MiB)));
  return {id:r.id,arm,speed:r.speed,bootPrograms:p.bootPrograms,early,shown,mixed,baseline,outsideVao,deferred,
    stats:summarize(shown),fit:fit(l2),rate,u1,maxima,over2:noncompile?.row[4]>2,regular,oversize:largest(big),
    noncompile,largest:largest(units),compile:units.filter(u=>u.compile),counts:Object.fromEntries(
      ['build','warm','tex'].map(k=>{const a=units.filter(u=>u.row[0]===k);return [k,{n:a.length,max:largest(a)}];}))};
}

const value=(r,k)=>r.stats[k].p50;
function paired(reps){
  const fields=fn=>Object.fromEntries(metrics.map(k=>[k,stats(reps.map(([a,b])=>fn(value(a,k),value(b,k))))]));
  const treatment=fields((a,b)=>b),control=fields(a=>a),delta=fields((a,b)=>b-a);
  const diffs=(a,b)=>reps.map(([x,y])=>value(y,a)-value(x,b));
  const low=med(diffs('low','high')),high=med(diffs('high','low'));
  const spread=Math.max(...[control,treatment,delta].map(x=>x.charged.max-x.charged.min));
  return {control,treatment,delta,low,high,spread,noisy:spread>Math.abs(delta.charged.p50),
    showIncrease:[med(diffs('showLow','showHigh')),med(diffs('showHigh','showLow'))],
    paired:reps.map(([a,b])=>Object.fromEntries(metrics.map(k=>[k,value(b,k)-value(a,k)])))};
}
function cross(left,right){
  const difference=(x,y)=>med(x.map((v,i)=>v-y[i]));
  const adjustedReps=left.map(([a,b],i)=>value(b,'charged')-value(a,'charged')-
    (value(right[i][1],'charged')-value(right[i][0],'charged')));
  const spread=Math.max(...adjustedReps)-Math.min(...adjustedReps);
  return {adjustedReps,spread,noisy:spread>Math.abs(med(adjustedReps)),raw:difference(left.map(r=>value(r[1],'charged')),right.map(r=>value(r[1],'charged'))),
    adjusted:med(adjustedReps),
    bounds:['low','high'].map((k,i)=>{
      const other=i?'low':'high';
      return difference(left.map(([a,b])=>value(b,k)-value(a,other)),right.map(([a,b])=>value(b,other)-value(a,k)));
    })};
}
export function stageReport(stage,read){
  const entries=plan(stage),done=read(name(stage)+'__done');
  assert(done.plan===name(stage)&&done.finished&&done.done===entries.length&&done.total===entries.length&&
    !done.errors.length&&!done.retries,'incomplete plan');
  const runs={},fastRuns={},pairs={},oracles=new Map();
  for(const e of entries){
    const r=read(e.id),result=reduceRun(r,e);
    const [,pair,rep,speed,mode,arm]=e.id.split('_');
    if(pair==='prime')continue;
    if(mode==='oracle'){oracles.set(arm,r);continue;}
    runs[e.id]=result;
    if(speed==='82'){
      const oracle=oracles.get(arm);
      assert.equal(oracle.id,e.id.replace('_stream_','_oracle_'));
      const comparison=F.analyse(oracle,r);
      comparison.popEqual=r.pop.maxPct===oracle.pop.maxPct;
      comparison.swaps=r.swaps;
      (fastRuns[arm]??=[]).push({id:e.id,comparison,flags:F.flags(r),u1:result.u1});
    }else{
      const reps=pairs[pair]??=[];
      (reps[rep-1]??=[])[arm==='P0'?0:1]=result;
    }
  }
  const summary=Object.fromEntries(Object.entries(pairs).map(([arm,reps])=>[arm,paired(reps)]));
  const outsideVao={};
  for(const r of Object.values(runs)){
    const k=r.speed+'/'+r.arm;
    outsideVao[k]=(outsideVao[k]||0)+r.outsideVao;
  }
  const report={stage,runs,summary,fastRuns,outsideVao,over2:Object.values(runs).filter(r=>r.over2).map(r=>r.id)};
  if(stage==='B'){
    report.bind=cross(pairs.P1a,pairs.P2);
    report.upload=cross(pairs.P1a,pairs.P3);
    report.u1=Object.fromEntries(['P1b','P3'].map(arm=>[arm,pairs[arm].every(([,r])=>r.u1)&&
      fastRuns[arm].every(r=>r.u1&&r.flags.lateFrames===0&&r.comparison.popEqual)]));
  }
  return report;
}

// Evaluate both ends of the attribution intervals. Keep §3.6 conflicts visible.
export function decide(A,B){
  const p4=A.summary.P4,a=(B||A).summary.P1a,p3=B?.summary.P3;
  const line=(p,k)=>p.treatment[k].p50;
  const saving=-a.delta.charged.p50;
  const flags={build:a.treatment.build.p50>=.6,savingConflict:line(a,'charged')<=3&&saving<1,
    showAbove1:Object.entries({...A.summary,...B?.summary}).filter(([,p])=>line(p,'show')>1).map(([k])=>k),
    smallBind:B&&line(a,'charged')>3&&B.bind.adjusted<.5};
  const noisy=[...Object.values(A.summary),...Object.values(B?.summary||{})].some(p=>p.noisy)||B?.bind.noisy||B?.upload.noisy;
  function branch(i){
    const k=['low','high'][i],p4ok=line(p4,k)<=3&&p4.showIncrease[i]<1;
    if(!B)return p4ok||line(a,k)<=3||(line(a,k)<=3.6&&-a[k]>=1)?'GO B':'STOP';
    if(p4ok&&B.fastRuns.P4.every(r=>!r.flags.lateFrames))return 'B';
    const show=p3.showIncrease[i]<1;
    if(line(a,k)<=3)return B.upload.bounds[1-i]>.5&&show?'C + upload':'C';
    if(line(a,k)<=3.6&&-a[k]>=1&&line(p3,k)<=3&&show)return 'D';
    return B.bind.bounds[1-i]>=1?'E design':'E profile';
  }
  const bounds=[branch(0),branch(1)];
  return {saving,flags,bounds,decision:noisy?'A repeat':bounds[0]!==bounds[1]?'HOLD attribution':bounds[0]};
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [action,dir,stage]=process.argv.slice(2);
  if(action==='plan')prepare(dir,stage);
  else{
    assert(action==='reduce'&&['A','B'].includes(stage),'plan SITE A|B or reduce RESULTS A|B');
    const read=id=>JSON.parse(readFileSync(join(dir,id+'.json'),'utf8'));
    const A=stageReport('A',read);
    if(stage==='B')assert.equal(decide(A).decision,'GO B','stage A gate');
    const B=stage==='B'?stageReport('B',read):undefined;
    console.log(JSON.stringify({A,B,...decide(A,B)},null,2));
  }
}
