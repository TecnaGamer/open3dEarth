// DEDUCED. One plan definition for the suite and offline validation.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {lstatSync,readFileSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import F from '../../../../compiler/web/static/fly.js';

const reader='c12a00c293b6d436e2c99319276749f6a147fb791ca01e14b119c71ecd6d7506';
const legacyReader='b486b5c905bfacc78b25d268117ac96efd798faa55d688935b354276f6efb0f9';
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
    const q='fly=street&speed='+speed+'&flymode='+mode+'&core=1&bake=0&fix=10,14&prof=1&probe='+arm+(speed===82?'&pop=1':'');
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

// Deterministic independent streams for permutation, bootstrap and historical placebo.
function random(seed){
  return n=>{
    seed=(Math.imul(1664525,seed)+1013904223)>>>0;
    return Math.floor(n*seed/4294967296);
  };
}
function shuffle(a,n,rand){
  for(let i=0;i<n;i++){
    const j=i+rand(a.length-i);
    [a[i],a[j]]=[a[j],a[i]];
  }
}

// Centering eliminates the intercept. Sample contiguous blocks in original
// run time, preserving holes left by the visibility mask.
export function vaoFit(run,seed){
  const rows=run.filter(x=>!x.masked);
  assert(rows.length>=40,'too few regression frames');
  const v=rows.map(x=>x.vao);
  if(seed)shuffle(v,v.length,random(seed));
  const mean=k=>sum(rows.map(x=>x[k]))/rows.length;
  const dx=mean('draws'),dv=mean('vao'),dy=mean('y');
  let index=0;
  const data=run.map(x=>x.masked?null:[x.draws-dx,v[index++]-dv,x.y-dy]);
  const rand=random(32711);
  function slope(sample){
    let n=0,x=0,z=0,y=0,xx=0,zz=0,xz=0,xy=0,zy=0;
    for(let i=0,start=0;i<data.length;i++){
      if(!(i%20))start=sample?rand(data.length):i;
      const r=data[(start+i%20)%data.length];
      if(!r)continue;
      const [a,b,c]=r;
      n++;x+=a;z+=b;y+=c;xx+=a*a;zz+=b*b;xz+=a*b;xy+=a*c;zy+=b*c;
    }
    xx-=x*x/n;zz-=z*z/n;xz-=x*z/n;xy-=x*y/n;zy-=z*y/n;
    const det=xx*zz-xz*xz;
    if(!(xx>1e-9&&zz>1e-9&&det>1e-10*xx*zz))return null;
    return (zy*xx-xy*xz)/det;
  }
  const cHat=slope(false);
  assert(cHat!==null,'singular VAO design');
  const samples=[];
  for(let i=0;i<1100&&samples.length<1000;i++){
    const c=slope(true);
    if(c!==null)samples.push(c);
  }
  assert.equal(samples.length,1000,'unstable VAO bootstrap');
  return {frames:rows.length,cHat,low:F.pct(samples,.025),high:F.pct(samples,.975)};
}

// Integrate the normal density via its positive series, then invert by bisection.
function biasLimit(m){
  let lo=0,hi=6;
  for(let i=0;i<50;i++){
    const x=(lo+hi)/2;
    let term=x,total=x;
    for(let j=3;term>1e-16;j+=2){term*=x*x/j;total+=term;}
    if(total*Math.exp(-x*x/2)/Math.sqrt(2*Math.PI)<.5-.005/m)lo=x;
    else hi=x;
  }
  return hi;
}

export function placeboGate(list){
  const N=list.length,groups=new Map();
  assert(N,'no stream runs');
  let F=0;
  for(const {arm,permuted:{pass,z}} of list){
    assert(Number.isFinite(z),'undefined placebo z');
    if(!pass)F++;
    if(!groups.has(arm))groups.set(arm,[]);
    groups.get(arm).push(z);
  }
  // Subtract successive binomial masses starting at P(X=0).
  let k=0,mass=.95**N,tail=1;
  while(tail>.01){
    tail-=mass;
    mass*=(N-k)*.05/((k+1)*.95);
    k++;
  }
  assert(F<k,'permuted placebo '+F+' of '+N);
  const limit=biasLimit(groups.size),Z={};
  for(const [arm,z] of groups){
    Z[arm]=sum(z)/Math.sqrt(z.length);
    assert(Math.abs(Z[arm])<=limit,'placebo bias '+arm);
  }
  return {F,N,k,Z,limit};
}

function deferredMetric(run,shows,methods,id){
  const yes=run.filter(x=>x.vao),no=run.filter(x=>!x.vao);
  const baseline=med(no.map(x=>x.outside));
  assert(baseline!==null,'no outside baseline');
  const describe=a=>({frames:a.length,nDraw:med(a.map(x=>x.draws)),drawMs:med(a.map(x=>x.drawMs))});
  const seed=parseInt(createHash('sha256').update(id).digest('hex').slice(0,8),16)||1;
  const fit=vaoFit(run),permuted=vaoFit(run,seed);
  permuted.seed=seed;
  permuted.pass=permuted.low<=1e-12&&permuted.high>=-1e-12;
  permuted.z=permuted.cHat/((permuted.high-permuted.low)/3.92);
  const outsideVao=sum(run.map(x=>x.show?0:x.vao)),scale=outsideVao/shows;
  const deferred=Math.max(0,fit.cHat)*scale;
  // Old positive part is diagnostic only. Sample without replacement where possible.
  const excess=x=>Math.max(0,x.outside-baseline);
  const old=sum(yes.map(excess))/shows,pool=no.map(excess),rand=random(15731);
  const trials=Array.from({length:1000},()=>{
    if(yes.length<=pool.length){
      shuffle(pool,yes.length,rand);
      return sum(pool.slice(0,yes.length))/shows;
    }
    let total=0;
    for(let i=0;i<yes.length;i++)total+=pool[rand(pool.length)];
    return total/shows;
  });
  const randomFrames={mean:sum(trials)/trials.length,p95:F.pct(trials,.95),replacement:yes.length>pool.length};
  const {createVertexArray,vertexAttribPointer}=methods;
  assert(natural(createVertexArray.calls)&&createVertexArray.calls>0&&valid(createVertexArray.ms)&&valid(vertexAttribPointer.ms),'GL methods');
  return {baseline,vao:describe(yes),nonVao:describe(no),shows,totalVao:sum(yes.map(x=>x.vao)),outsideVao,
    vaoFit:fit,permuted,randomFrames,old,artifact:old>0&&(randomFrames.mean>=old/2||deferred<old/2),
    methods:{createVertexArray,vertexAttribPointer,msPerVao:(createVertexArray.ms+vertexAttribPointer.ms)/createVertexArray.calls},
    deferred,deferredLow:Math.max(0,fit.low)*scale,deferredHigh:Math.max(0,fit.high)*scale};
}

function showMetrics(shown,deferred){
  const frames=new Map();
  for(const t of shown){
    const cost=Math.max(0,t.show);
    frames.set(t.frame,cost);
    t.charged=t.raw+cost/t.simultaneous+deferred;
  }
  return {showFrame:med([...frames.values()]),stats:summarize(shown)};
}

export function reduceRun(r,e){return ingest(r,e,false);}
function ingest(r,e,legacy){
  assert(r,'missing arm '+e.id);
  const {prof:p,core:c,t}=r,q=new URLSearchParams(e.q),arm=q.get('probe');
  assert.deepEqual(r.entry,e,'plan or site hash');
  assert(e.siteHash===(legacy?legacyReader:reader)&&e.wasmHash===wasm,'unpinned site');
  assert(r.id===e.id&&p?.arm===arm&&r.path==='street'&&r.speed===+q.get('speed')&&r.mode===q.get('flymode'),'arm or route');
  assert(r.attempt===1&&!r.error&&r.hiddenDuringRun===0&&!r.load.errors.length&&r.load.tilesLoaded===33,'invalid run or reload');
  assert(c.on&&c.tiles===33&&c.draws===2251&&!c.fallbacks.length&&c.badBlob===0&&c.workers.length===4&&
    c.workers.every(w=>w.on)&&c.warmN===96&&c.warmIso===false,'core');
  assert.deepEqual(r.fixes,[1,2,10,14]);
  assert([10,14].every(k=>p.fixesEffective.includes(k))&&natural(p.bootPrograms)&&p.bootPrograms>0,'boot');
  assert(t.dt.length&&['dt','work','sw','sin','late'].every(k=>t[k].length===t.dt.length&&t[k].every(valid)),'timings');
  if(!legacy)assert(t.s.length===t.dt.length&&t.s.every((v,i)=>valid(v)&&(!i||v>=t.s[i-1])),'route distances');
  if(r.speed===82)assert(r.pop?.n>0&&valid(r.pop.maxPct),'pop');
  assert(p.dropped===0&&['parts','programs','createBuffer','bufferData'].every(k=>p[k].length===p.units.length),'dropped/alignment');
  assert([...p.units,...p.frames].every(u=>u.length===18&&natural(u[1])&&u.slice(4).every(valid)),'row');
  if(!legacy)assert(p.requant.length===p.units.length&&p.requant.every((v,i)=>valid(v)&&(p.units[i][0]==='build'||v===0)),'requant');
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
    assert(row[0]==='frame'&&natural(row[10])&&natural(row[12]),'outside frames');
    frames.set(row[1],frames.has(row[1])?null:row);
  }
  const run=[],early=[],events=[],seen=new Set();
  for(const [i,[f,main,render,first,phase,calls,triangles]] of p.main.entries()){
    assert(natural(f)&&(!i||f===p.main[i-1][0]+1)&&valid(main)&&valid(render)&&['boot','prep','settle','run'].includes(phase),'main');
    if(!legacy)assert(natural(calls)&&natural(triangles),'render counters');
    if(phase==='run'){
      assert(frames.get(f),'missing or duplicate outside frame');
      const row=frames.get(f);
      run.push({f,render,distance:t.s?.[run.length],main:main-(times.get(f)||0),outside:row[4],vao:row[10],draws:row[12],drawMs:row[13],
        y:row[4]-row[9]-row[15]-row[16],show:first.length>0,calls,triangles});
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
  // Preloaded oracles can have no run VAOs. They supply only F.analyse and pop.
  if(r.mode==='oracle'){
    assert(events.every(x=>x.index+5<run.length),'short show window');
    return {id:r.id,oracle:true};
  }
  let through=-1;
  run.forEach((x,i)=>{
    if(x.show)through=i+5;
    x.masked=i<=through;
  });
  const metric=deferredMetric(run,events.length,p.methods,r.id);
  if(legacy)return {id:r.id,arm,...metric,nonShowFit:vaoFit(run.map(x=>({...x,masked:x.show})))};
  const {deferred,deferredLow,deferredHigh}=metric;
  for(const tile of l2)tile.raw=tile.build+tile.warm;
  const shown=events.map(({tile,index,n})=>{
    const x=run[index],next=run.slice(index+1,index+6);
    assert.equal(next.length,5,'short show window');
    const show=x.render-med(next.map(y=>y.render)),main=x.main-med(next.map(y=>y.main));
    const cost=Math.max(0,show),base=tile.build+tile.single;
    return {...tile,frame:x.f,simultaneous:n,unitMs:times.get(x.f)||0,show,main,
      showLow:n>1?Math.min(0,show):show,showHigh:n>1?cost:show,
      low:base+deferredLow+(n>1?0:cost),high:base+deferredHigh+tile.shared+cost};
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
  return {id:r.id,arm,speed:r.speed,bootPrograms:p.bootPrograms,early,shown,mixed,...metric,run,requantMs:sum(p.requant),
    ...showMetrics(shown,deferred),fit:fit(l2),rate,u1,maxima,over2:noncompile?.row[4]>2,regular,oversize:largest(big),
    noncompile,largest:largest(units),compile:units.filter(u=>u.compile),counts:Object.fromEntries(
      ['build','warm','tex'].map(k=>{const a=units.filter(u=>u.row[0]===k);return [k,{n:a.length,max:largest(a)}];}))};
}

const value=(r,k)=>r.stats[k].p50;
function steady([a,b]){
  const control=[],treatment=[],left=[],right=[];
  let underDraw=0,minCallsDelta=Infinity,maxTriangleError=0;
  for(let i=0,j=0;i<a.run.length&&j<b.run.length;){
    const x=a.run[i],y=b.run[j];
    if(x.distance<y.distance){i++;continue;}
    if(y.distance<x.distance){j++;continue;}
    left.push(x);right.push(y);
    i++;j++;
    minCallsDelta=Math.min(minCallsDelta,y.calls-x.calls);
    const error=Math.abs(y.triangles-x.triangles);
    maxTriangleError=Math.max(maxTriangleError,error/Math.max(1,x.triangles));
    if(y.calls<x.calls||y.triangles<.99*x.triangles)underDraw++;
    if(!x.masked&&!y.masked&&!x.vao&&!y.vao){control.push(x);treatment.push(y);}
  }
  assert(control.length,'no matched steady frames');
  if(b.arm==='P1a')assert(underDraw<=.01*left.length,'P1a under-draw');
  function ratios(key){
    const values=left.flatMap((x,i)=>x[key]?[right[i][key]/x[key]]:[]);
    return {n:values.length,min:F.pct(values,0),p05:F.pct(values,.05),p50:med(values),
      p95:F.pct(values,.95),max:F.pct(values,1)};
  }
  const delta=k=>med(treatment.map(x=>x[k]))-med(control.map(x=>x[k]));
  const submissions=r=>({calls:med(r.map(x=>x.calls)),triangles:med(r.map(x=>x.triangles))});
  return {frames:control.length,outside:delta('outside'),render:delta('render'),
    underDraw,callRatio:ratios('calls'),triangleRatio:ratios('triangles'),
    matched:left.length,unmatched:[a.run.length-left.length,b.run.length-right.length],
    control:submissions(left),treatment:submissions(right),minCallsDelta,maxTriangleError};
}
const spans=({min,max},threshold)=>min<=threshold&&threshold<=max;
function paired(reps){
  const fields=fn=>Object.fromEntries(metrics.map(k=>[k,stats(reps.map(([a,b])=>fn(value(a,k),value(b,k))))]));
  const treatment=fields((a,b)=>b),control=fields(a=>a),delta=fields((a,b)=>b-a);
  const diffs=(a,b)=>reps.map(([x,y])=>value(y,a)-value(x,b));
  const crossLow=med(diffs('low','high')),crossHigh=med(diffs('high','low'));
  treatment.showFrame=stats(reps.map(([,b])=>b.showFrame));
  control.showFrame=stats(reps.map(([a])=>a.showFrame));
  const showFrames=stats(reps.map(([a,b])=>b.showFrame-a.showFrame));
  // §4.4 uses 3.6 only for P1a. P4 can cross it while missing 3 in every rep.
  const noisy=spans(treatment.charged,3)||spans(showFrames,1)||
    (reps[0][1].arm==='P1a'&&(spans(treatment.charged,3.6)||spans(delta.charged,-1)));
  const spread=Math.max(...[control,treatment,delta].map(x=>x.charged.max-x.charged.min));
  return {control,treatment,delta,low:delta.low.p50,high:delta.high.p50,crossLow,crossHigh,spread,noisy,
    showFrames,showFrameIncrease:showFrames.p50,showIncrease:[delta.showLow.p50,delta.showHigh.p50],
    crossShowIncrease:[med(diffs('showLow','showHigh')),med(diffs('showHigh','showLow'))],
    paired:reps.map(([a,b])=>({...Object.fromEntries(metrics.map(k=>[k,value(b,k)-value(a,k)])),
      showFrame:b.showFrame-a.showFrame}))};
}
function cross(left,right,threshold){
  const difference=(x,y)=>med(x.map((v,i)=>v-y[i]));
  const adjustedReps=left.map(([a,b],i)=>value(b,'charged')-value(a,'charged')-
    (value(right[i][1],'charged')-value(right[i][0],'charged')));
  const spread=Math.max(...adjustedReps)-Math.min(...adjustedReps);
  return {adjustedReps,spread,noisy:spans(stats(adjustedReps),threshold),raw:difference(left.map(r=>value(r[1],'charged')),right.map(r=>value(r[1],'charged'))),
    adjusted:med(adjustedReps),
    bounds:['low','high'].map(k=>difference(left.map(([a,b])=>value(b,k)-value(a,k)),
      right.map(([a,b])=>value(b,k)-value(a,k)))),
    crossBounds:['low','high'].map((k,i)=>{
      const other=i?'low':'high';
      return difference(left.map(([a,b])=>value(b,k)-value(a,other)),right.map(([a,b])=>value(b,other)-value(a,k)));
    })};
}
export function stageReport(stage,read){
  const entries=plan(stage),done=read(name(stage)+'__done');
  assert(done.plan===name(stage)&&done.finished&&done.done===entries.length&&done.total===entries.length&&
    !done.errors.length&&!done.retries,'incomplete plan');
  const runs={},fastRuns={},pairs={},oracles=new Map(),streams=[];
  for(const e of entries){
    const r=read(e.id);
    // Retain byte-exact validation of archived attempts, one plan per campaign.
    if(e===entries[0]&&!r?.entry?.q?.includes('&bake='))
      for(const item of entries)item.q=item.q.replace('&bake=0','');
    const result=reduceRun(r,e);
    const [,pair,rep,speed,mode,arm]=e.id.split('_');
    if(mode==='stream')streams.push({arm,permuted:result.permuted});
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
  const placebo=placeboGate(streams);
  const summary=Object.fromEntries(Object.entries(pairs).map(([arm,reps])=>{
    const perRep=reps.map(steady);
    const steadyDelta={outside:med(perRep.map(x=>x.outside)),render:med(perRep.map(x=>x.render)),perRep};
    return [arm,{...paired(reps),steadyDelta}];
  }));
  const outsideVao={};
  for(const r of Object.values(runs)){
    delete r.run;
    const k=r.speed+'/'+r.arm;
    outsideVao[k]=(outsideVao[k]||0)+r.outsideVao;
  }
  const report={stage,placebo,runs,summary,fastRuns,outsideVao,over2:Object.values(runs).filter(r=>r.over2).map(r=>r.id)};
  if(stage==='B'){
    report.bind=cross(pairs.P1a,pairs.P2,1);
    report.upload=cross(pairs.P1a,pairs.P3,.5);
    report.u1=Object.fromEntries(['P1b','P3'].map(arm=>[arm,pairs[arm].every(([,r])=>r.u1)&&
      fastRuns[arm].every(r=>r.u1&&r.flags.lateFrames===0&&r.comparison.popEqual)]));
  }
  return report;
}

// Evaluate both ends of the attribution intervals. Keep §3.6 conflicts visible.
export function decide(A,B){
  // A2 diagnostic replay only. Rebuild decision inputs without asserting stage validity.
  if(A.summary.P4.showFrameIncrease===undefined&&A.runs){
    const summary={};
    for(const arm of slow.A){
      summary[arm]=paired([1,2,3].map(rep=>['P0',arm].map(which=>{
        const r=A.runs['r24A_'+arm+'_'+rep+'_30_stream_'+which];
        return {arm:which,...showMetrics(structuredClone(r.shown),r.deferred)};
      })));
    }
    A={...A,summary};
  }
  const p4=A.summary.P4,a=(B||A).summary.P1a,p3=B?.summary.P3;
  const line=(p,k)=>p.treatment[k].p50;
  const saving=-a.delta.charged.p50;
  const flags={build:a.treatment.build.p50>=.6,savingConflict:line(a,'charged')<=3&&saving<1,
    showAbove1:Object.entries({...A.summary,...B?.summary}).filter(([,p])=>line(p,'showFrame')>1).map(([k])=>k),
    smallBind:B&&line(a,'charged')>3&&B.bind.adjusted<.5};
  const noisy=[...Object.values(A.summary),...Object.values(B?.summary||{})].some(p=>p.noisy)||B?.bind.noisy||B?.upload.noisy;
  function branch(i){
    const k=['low','high'][i],p4ok=line(p4,k)<=3&&p4.showFrameIncrease<1;
    if(!B)return p4ok||line(a,k)<=3||(line(a,k)<=3.6&&-a[k]>=1)?'GO B':'STOP';
    if(p4ok&&B.fastRuns.P4.every(r=>!r.flags.lateFrames))return 'B';
    const show=p3.showFrameIncrease<1;
    if(line(a,k)<=3)return B.upload.bounds[i]>.5&&show?'C + upload':'C';
    if(line(a,k)<=3.6&&-a[k]>=1&&line(p3,k)<=3&&show)return 'D';
    return B.bind.bounds[i]>=1?'E design':'E profile';
  }
  const bounds=[branch(0),branch(1)];
  return {saving,flags,bounds,decision:noisy?'A repeat':bounds[0]!==bounds[1]?'HOLD attribution':bounds[0]};
}

// Historical diagnostics only. Never infer a complete stage from a subset.
export function reframe(read){
  const runs={},rejected={};
  for(const entry of plan('A')){
    const e={...entry,siteHash:legacyReader};
    const r=read(e.id);
    if(!r)continue;
    if(!r.entry?.q.includes('&bake='))e.q=e.q.replace('&bake=0','');
    try{runs[e.id]=ingest(r,e,true);}
    catch(error){rejected[e.id]=error.message;}
  }
  assert(Object.keys(runs).length,'no valid historical runs '+JSON.stringify(rejected));
  return {diagnosticOnly:true,runs,rejected};
}

// Only the archived A2 attempt 1. Read each expected file once and parse
// those same verified bytes, even if another process replaces the file.
export function attemptReader(dir,manifest){
  const expected=new Set(['r24A__done',...plan('A').map(e=>e.id)]);
  const hashes=new Map();
  for(const line of manifest.trim().split(/\r?\n/)){
    const match=/^([a-f0-9]{64})  (\w+)\.json$/.exec(line);
    assert(match&&expected.delete(match[2]),'unexpected or duplicate attempt file');
    hashes.set(match[2],match[1]);
  }
  assert(!expected.size,'incomplete attempt manifest');
  return id=>{
    const bytes=readFileSync(join(dir,id+'.json'));
    assert.equal(createHash('sha256').update(bytes).digest('hex'),hashes.get(id),'attempt hash '+id);
    return JSON.parse(bytes.toString('utf8'));
  };
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [action,dir,stage]=process.argv.slice(2);
  if(action==='plan')prepare(dir,stage);
  else if(action==='reframe'){
    const report=reframe(id=>{
      try{return JSON.parse(readFileSync(join(dir,id+'.json'),'utf8'));}
      catch(error){if(error.code!=='ENOENT')throw error;}
    });
    console.log(JSON.stringify(report,null,2));
  }else if(action==='rereduce'){
    assert(process.argv.length===4,'rereduce ATTEMPT1');
    const manifest=new URL('../results_r24pre_win2/raw_A2_attempt1_sha256.txt',import.meta.url);
    const A=stageReport('A',attemptReader(dir,readFileSync(manifest,'utf8')));
    console.log(JSON.stringify({A,...decide(A)},null,2));
  }else{
    assert(action==='reduce'&&['A','B'].includes(stage),'plan SITE A|B or reduce RESULTS A|B or reframe VOID2 or rereduce ATTEMPT1');
    const read=id=>JSON.parse(readFileSync(join(dir,id+'.json'),'utf8'));
    const A=stageReport('A',read);
    if(stage==='B')assert.equal(decide(A).decision,'GO B','stage A gate');
    const B=stage==='B'?stageReport('B',read):undefined;
    console.log(JSON.stringify({A,B,...decide(A,B)},null,2));
  }
}
