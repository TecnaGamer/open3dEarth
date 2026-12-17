// DEDUCED. Shipped-path campaign. Historical reducer is immutable.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {lstatSync,readFileSync,writeFileSync,readdirSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import F from '../../../../compiler/web/static/fly.js';
import {fit,vaoFit,placeboGate} from './analyse_r24pre.mjs';

const read=name=>readFileSync(new URL(name,import.meta.url),'utf8');
const corpus=JSON.parse(read('r24d-uv.json')).tiles;
const manifest=read('r24d-site.sha256').trim().split(/\r?\n/);
const pins=Object.fromEntries(manifest.map(line=>[line.split('  r24d/')[1],line.slice(0,64)]));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const siteHash=sha(manifest.join('\n'));
export function verify(site){
  assert.equal(Object.keys(pins).length,273);
  for(const [file,digest] of Object.entries(pins)){
    const path=join(site,file);
    assert(lstatSync(path).isFile()&&sha(readFileSync(path))===digest,file);
  }
}
const arms=['classic','bake','upload'];
const flags=arm=>arm==='classic'||arm==='repeat'?'&bake=0':'&bake=1'+(arm==='upload'?'&warmup=1':arm==='perDraw'?'&perDraw=1':'');
const views={pendry:'107.0,-199.0,4.0,107.0,-226.0,10.0',overview:'',
  street1:'223.37,217.41,7.82,183.42,215.34,7.32',terrain:'301.61,-100.0,150.0,100.0,-200.0,0.0',
  road:'-20.03,147.87,6.03,-18.42,107.9,5.53'};
export function plan(){
  const entries=[];
  function add(id,arm,page,q,more={}){
    entries.push({id:'r24d_'+id+'_'+arm,arm,page:page+'.html',q:'core=1'+flags(arm)+q,
      kind:'fly',timeout:400,siteHash,...more});
  }
  for(const arm of ['classic','repeat','perDraw','bake','upload'])add('pixel',arm,'pixel','',{w:500,h:177});
  const rotate=i=>arms.slice(i).concat(arms.slice(0,i));
  for(let i=0;i<3;i++)for(const [view,v] of Object.entries(views))for(const arm of rotate(i))
    add(view+'_'+(i+1),arm,'index','&fix=10,14',{kind:'shot',hash:v?'v='+v:'',w:2226,h:1125});
  function fly(rep,speed,mode,arm){
    add([rep,speed,mode].join('_'),arm,'observed','&fix=10,14&prof=1&fly=street&speed='+speed+
      '&flymode='+mode+(speed===82?'&pop=1':''),{rep,speed,mode});
  }
  for(const arm of arms)fly(0,30,'stream',arm);
  for(const speed of [30,82,13.9])for(let i=0;i<3;i++)for(const arm of rotate(i)){
    fly(i+1,speed,'oracle',arm);
    fly(i+1,speed,'stream',arm);
  }
  return entries;
}

export function unique(rows,refusals){
  const byId=new Map(),counts=new Map(),refused=new Set();
  for(const [id,load,layout] of rows){
    assert(/^[012]_-?\d+_-?\d+$/.test(id)&&[0,2].includes(layout),'bad tile');
    assert.equal(load,(counts.get(id)||0)+1,'load sequence');
    assert(!byId.has(id)||byId.get(id)===layout,'changed layout');
    byId.set(id,layout);counts.set(id,load);
  }
  for(const {tile,code} of refusals){
    assert(code===208&&byId.get(tile)===0,'refusal');refused.add(tile);
  }
  const ids=layout=>[...byId.keys()].filter(id=>byId.get(id)===layout).sort();
  const layout2=ids(2),layout0=ids(0);
  return {tiles2:layout2.length,tiles0:layout0.length,refused:refused.size,
    layout2,layout0,refusedIds:[...refused].sort(),loads:rows.length};
}

function core(c,arm){
  const b=c.bake,baked=!['classic','repeat'].includes(arm);
  assert(c.on===true&&c.badBlob===0&&c.fallbacks.length===0&&c.workers.length===4&&
    c.workers.every(w=>w.on===true)&&c.warmN===96&&c.warmIso===false&&!c.warmAuto,'core');
  assert(b.on===baked&&b.ok===true&&c.warmup===(arm==='upload')&&b.transparent===0&&
    b.noVerdict===0&&b.demoted===0&&b.refused.length===0&&b.tiles0===(baked?0:c.tiles)&&
    b.tiles2===(baked?c.tiles:0)&&b.groups===(baked?c.draws:0)&&c.tiles>0,'bake evidence');
}
const sum=a=>a.reduce((x,y)=>x+y,0),med=a=>F.pct(a,.5);
const natural=n=>Number.isSafeInteger(n)&&n>=0,valid=n=>Number.isFinite(n)&&n>=0;
const MiB=1048576;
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

// Shared G1, G3 and G4 arithmetic is regression-checked against the frozen reducer.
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


export function reduceRun(r,e){
  const {prof:p,core:c,t}=r,arm=e.arm;
  assert.deepEqual(r.entry,e,'plan or site hash');
  assert(e.siteHash===siteHash&&r.id===e.id&&p.arm===arm&&r.path==='street'&&
    r.speed===e.speed&&r.mode===e.mode&&r.sms===0&&r.fadeMs===0,'arm or route');
  assert(r.attempt===1&&!r.error&&r.hiddenDuringRun===0&&!r.load.errors.length,'invalid run');
  core(c,arm);
  const counts=unique(p.completed,c.bake.refused);
  assert(counts.tiles2===c.bake.tiles2&&counts.tiles0===c.bake.tiles0&&counts.loads===c.tiles&&
    r.load.tilesLoaded===c.tiles&&c.tiles===33,'reload or lost load invalidates speed comparison');
  assert.deepEqual([...counts.layout2,...counts.layout0].sort(),Object.keys(corpus).sort(),'tile identity');
  assert(c.draws===2251&&c.objects===(arm==='classic'?2251:221),'object count');
  assert(p.groups.length===p.units.length&&p.groups.every((g,i)=>g===sum(p.parts[i].map(a=>a[4]))),'groups');
  assert.deepEqual(r.fixes,[1,2,10,14]);
  assert([10,14].every(k=>p.fixesEffective.includes(k))&&natural(p.bootPrograms)&&p.bootPrograms>0,'boot');
  assert(t.dt.length&&['dt','work','sw','sin','late'].every(k=>t[k].length===t.dt.length&&t[k].every(valid)),'timings');
  assert(t.s.length===t.dt.length&&t.s.every((v,i)=>valid(v)&&(!i||v>=t.s[i-1])),'route distances');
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
        tile.chunks=(tile.chunks||0)+1;tile.objects+=objects;tile.groups+=groups;tile.bytes+=u.bytes;tile.build+=ms;
      }else{
        tile.warm+=ms*a[4]/groups;
        tile[parts.length===1?'single':'shared']+=ms;
      }
    }
  }
  assert.deepEqual(mixed,p.multi,'mixed membership');
  const all=[...tiles.values()],l2=all.filter(t=>t.lvl===2);
  for(const tile of all){
    const ref=corpus[tile.key.split('/')[0]],classic=arm==='classic';
    assert(ref&&tile.groups===ref.draws&&tile.bytes===ref.bytes&&
      tile.chunks===(classic?ref.chunks0:ref.chunks2)&&tile.objects===(classic?ref.draws:ref.chunks2),'tile manifest');
  }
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
    assert(natural(calls)&&natural(triangles),'render counters');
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
    return {id:r.id,oracle:true,counts};
  }
  let through=-1;
  run.forEach((x,i)=>{
    if(x.show)through=i+5;
    x.masked=i<=through;
  });
  const metric=deferredMetric(run,events.length,p.methods,r.id);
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
  const warm=units.filter(u=>u.row[0]==='warm');
  const warmEvidence={bytes:sum(warm.map(u=>u.row[8])),draws:sum(warm.map(u=>u.row[12])),
    uploads:sum(warm.map(u=>u.uploads)),objects:sum(warm.map(u=>u.row[5])),
    programsAfter:r.programs};
  assert(warmEvidence.bytes>=80507314&&warmEvidence.uploads>0,'missing GL warm uploads');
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
  return {id:r.id,arm,speed:r.speed,bootPrograms:p.bootPrograms,early,shown,mixed,...metric,run,layouts:counts,warmEvidence,
    ...showMetrics(shown,deferred),fit:fit(l2),rate,u1,maxima,over2:noncompile?.row[4]>2,regular,oversize:largest(big),
    noncompile,largest:largest(units),compile:units.filter(u=>u.compile),counts:Object.fromEntries(
      ['build','warm','tex'].map(k=>{const a=units.filter(u=>u.row[0]===k);return [k,{n:a.length,max:largest(a)}];}))};
}

const value=(r,k)=>r.stats[k].p50;
export function steady([a,b]){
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
  assert(underDraw<=.01*left.length,'under-draw');
  function ratios(key){
    const values=left.flatMap((x,i)=>x[key]?[right[i][key]/x[key]]:[]);
    return {n:values.length,min:F.pct(values,0),p05:F.pct(values,.05),p50:med(values),
      p95:F.pct(values,.95),max:F.pct(values,1)};
  }
  const delta=k=>med(treatment.map(x=>x[k]))-med(control.map(x=>x[k]));
  const submissions=r=>({calls:med(r.map(x=>x.calls)),triangles:med(r.map(x=>x.triangles))});
  const steadyRatio=k=>med(control.flatMap((x,i)=>x[k]?[treatment[i][k]/x[k]]:[]));
  const diagnostic={renderDeltaP50:med(control.map((x,i)=>treatment[i].render-x.render)),
    callRatioP50:steadyRatio('calls'),triangleRatioP50:steadyRatio('triangles')};
  return {diagnostic,frames:control.length,outside:delta('outside'),render:delta('render'),
    underDraw,callRatio:ratios('calls'),triangleRatio:ratios('triangles'),
    matched:left.length,unmatched:[a.run.length-left.length,b.run.length-right.length],
    control:submissions(left),treatment:submissions(right),minCallsDelta,maxTriangleError};
}
const spans=({min,max},threshold)=>min<=threshold&&threshold<=max;
export function paired(reps){
  const fields=fn=>Object.fromEntries(metrics.map(k=>[k,stats(reps.map(([a,b])=>fn(value(a,k),value(b,k))))]));
  const treatment=fields((a,b)=>b),control=fields(a=>a),delta=fields((a,b)=>b-a);
  const diffs=(a,b)=>reps.map(([x,y])=>value(y,a)-value(x,b));
  const crossLow=med(diffs('low','high')),crossHigh=med(diffs('high','low'));
  treatment.showFrame=stats(reps.map(([,b])=>b.showFrame));
  control.showFrame=stats(reps.map(([a])=>a.showFrame));
  const showFrames=stats(reps.map(([a,b])=>b.showFrame-a.showFrame));
  const incremental=reps[0][0].arm==='bake'&&reps[0][1].arm==='upload';
  const noisy=spans(treatment.charged,3)||(incremental&&spans(showFrames,1));
  const spread=Math.max(...[control,treatment,delta].map(x=>x.charged.max-x.charged.min));
  return {control,treatment,delta,low:delta.low.p50,high:delta.high.p50,crossLow,crossHigh,spread,noisy,
    showFrames,showFrameIncrease:showFrames.p50,showIncrease:[delta.showLow.p50,delta.showHigh.p50],
    crossShowIncrease:[med(diffs('showLow','showHigh')),med(diffs('showHigh','showLow'))],
    paired:reps.map(([a,b])=>({...Object.fromEntries(metrics.map(k=>[k,value(b,k)-value(a,k)])),
      showFrame:b.showFrame-a.showFrame}))};
}
export function line(t,increase,late82){
  const speedPass=t.charged.p50<=3,showPass=t.showFrame.p50<=1;
  return {speedPass,showPass,
    ...(increase?{uploadEligible:speedPass&&showPass&&increase.p50<1&&late82===0}:{}),
    uncertain:(t.low.p50<=3)!==(t.high.p50<=3),
    repeat:spans(t.charged,3)||spans(t.showFrame,1)||Boolean(increase&&spans(increase,1))};
}

function comparePixels(a,b){
  assert(a.views.length===3&&a.shots.length===3&&b.shots.length===3,'pixel coverage');
  assert.deepEqual(a.views,b.views,'camera mismatch');
  const views=a.views.map(({w,h},i)=>{
    const x=Buffer.from(a.shots[i],'base64'),y=Buffer.from(b.shots[i],'base64');
    assert(natural(w)&&natural(h)&&w*h>0&&x.length===4*w*h&&y.length===x.length,'RGBA size');
    assert(x.toString('base64')===a.shots[i]&&y.toString('base64')===b.shots[i],'RGBA encoding');
    const histogram={};
    let changed=0,max=0;
    for(let j=0;j<x.length;j+=4){
      let d=0;
      for(let k=0;k<4;k++)d=Math.max(d,Math.abs(x[j+k]-y[j+k]));
      histogram[d]=(histogram[d]||0)+1;
      if(d)changed++;
      max=Math.max(max,d);
    }
    return {w,h,changed,max,fraction:changed/(w*h),histogram};
  });
  return {status:views.some(v=>v.changed)?'different':'equal',views};
}

export function pixels(frames){
  const unculled={},errors={},pairs={};
  const digest=r=>r.digests.slice().sort(([x],[y])=>x.localeCompare(y));
  const message=e=>e.message.split('\n')[0];
  for(const arm of ['classic','repeat','perDraw','bake','upload']){
    const r=frames[arm],check=r?.checks?.[0];
    unculled[arm]=check?{calls:check.calls,triangles:check.triangles}:null;
    try{
      assert(r,'missing pixel result');
      core(r.core,arm);
      assert(!r.errors.length&&r.core.draws===2251&&r.core.tiles===33&&
        r.core.objects===(['bake','upload'].includes(arm)?221:2251),'pixel path');
      assert(r.checks.length===4&&r.checks.every(c=>c.error===0&&natural(c.triangles)&&c.triangles>0&&natural(c.calls)),'GL');
      assert(r.digests.length===33,'pixel coverage');
      assert.deepEqual(r.digests.map(d=>d[0]).sort(),Object.keys(corpus).sort(),'tile identity');
      assert(r.digests.every(d=>d.length===33&&d.slice(1).every(x=>natural(x)&&x<=255)),'tile digest');
      assert(r.picks.length===5&&r.picks.some(Boolean),'picking');
      assert.deepEqual(r.picks,frames.classic.picks,'picking mismatch');
      assert.deepEqual(r.views,frames.classic.views,'camera mismatch');
      assert.deepEqual(digest(r),digest(['classic','repeat'].includes(arm)?frames.classic:frames.bake),'digest mismatch');
    }catch(e){errors[arm]=message(e);}
  }
  for(const [left,right] of [['classic','repeat'],['perDraw','bake'],['bake','upload'],
    ['classic','perDraw'],['classic','bake'],['classic','upload']]){
    const key=left+right[0].toUpperCase()+right.slice(1);
    try{pairs[key]=comparePixels(frames[left],frames[right]);}
    catch(e){pairs[key]={status:'error',error:message(e)};}
  }
  function verdict(control,arm,pair){
    const reasons=[];
    for(const name of ['classic','repeat',control,arm]){
      if(Object.hasOwn(errors,name))reasons.push(name+' '+errors[name]);
      if(unculled[name]?.triangles!==unculled.classic?.triangles)reasons.push(name+' triangles differ from classic');
    }
    for(const key of ['classicRepeat',pair]){
      const p=pairs[key];
      if(p.status!=='equal')reasons.push(key+' '+(p.error||p.status));
    }
    return {disposition:reasons.length?'HOLD VISUAL':'VISUAL OK',reasons};
  }
  return {unculled,errors,pairs,bake:verdict('perDraw','bake','perDrawBake'),upload:verdict('bake','upload','bakeUpload')};
}

export function report(get){
  const entries=plan(),done=get('r24d__done');
  assert(done.plan==='r24d'&&done.finished===true&&done.total===entries.length&&
    done.done===entries.length&&!done.retries&&!done.errors.length,'incomplete plan');
  const runs={},shots={},frames={},streams=[],comparisons={},layoutCounts={};
  let oracle,env;
  for(const e of entries){
    const r=get(e.id);
    // The pinned campaign predates explicit classic flags. Match one whole plan.
    if(e===entries[0]&&r.entry?.q==='core=1')
      for(const item of entries)item.q=item.q.replace('&bake=0','');
    assert.deepEqual(r.entry,e);
    assert(r.id===e.id&&r.attempt===1&&!r.error,'invalid result '+e.id);
    if(e.page==='pixel.html'){frames[e.arm]=r;continue;}
    core(r.core,e.arm);
    if(e.kind==='shot'){
      const {firstFrameMs,viewCompleteMs,errors,fix}=r.stats;
      assert(!errors.length&&valid(firstFrameMs)&&valid(viewCompleteMs)&&r.w===e.w&&r.h===e.h&&
        r.png.startsWith('data:image/png;base64,'),'static view');
      assert.deepEqual(fix,[1,2,10,14]);
      shots[e.id]={firstFrameMs,viewCompleteMs};continue;
    }
    const {w,h,dpr,ua}=r.env;
    env??={w,h,dpr,ua};
    assert.deepEqual({w,h,dpr,ua},env,'window changed');
    assert(w>0&&h>0&&dpr>0&&ua,'environment');
    const result=reduceRun(r,e);
    layoutCounts[e.id]=result.layouts||result.counts;
    if(e.mode==='oracle'){oracle=r;continue;}
    streams.push({arm:e.arm,permuted:result.permuted});
    if(!e.rep)continue;
    assert.equal(oracle.id,e.id.replace('_stream_','_oracle_'));
    comparisons[e.id]={analysis:F.analyse(oracle,r),flags:F.flags(r),oracleDtMax:Math.max(...oracle.t.dt),dtMax:Math.max(...r.t.dt),
      pop:e.speed===82?{oracle:oracle.pop.maxPct,stream:r.pop.maxPct,delta:r.pop.maxPct-oracle.pop.maxPct}:null};
    runs[e.id]=result;
  }
  const placebo=placeboGate(streams);
  const visual=pixels(frames);
  const reps=[1,2,3],at=(arm,speed)=>reps.map(i=>runs['r24d_'+i+'_'+speed+'_stream_'+arm]);
  const summary={};
  for(const arm of arms){
    const all=[13.9,30,82].flatMap(s=>at(arm,s)),slow=at(arm,30);
    const fast=at(arm,82).map(r=>comparisons[r.id]);
    const late82=sum(fast.map(x=>x.flags.lateFrames));
    const timing=all.map(r=>{
      const ref=runs[r.id.replace(/_[^_]+$/,'_classic')];
      const ids=run=>run.shown.map(tile=>tile.key.split('/')[0]).sort();
      assert.deepEqual(ids(r),ids(ref),'shown L2 IDs '+r.id);
      const {dtMax,oracleDtMax,flags}=comparisons[r.id],classicDtMax=comparisons[ref.id].dtMax;
      return {rep:Number(r.id.split('_')[1]),speed:r.speed,dtMax,classicDtMax,oracleDtMax,
        // Compare in tenths without rounding (33.4 + 16.7 rounds below 50.1 in binary64).
        lateFrames:flags.lateFrames,aboveClassic:10*dtMax>10*classicDtMax+167};
    });
    const charged=slow.map((r,i)=>({rep:i+1,shown:r.shown.length,...r.stats.charged}));
    const first={};
    for(const view of Object.keys(views))for(const field of ['firstFrameMs','viewCompleteMs']){
      const median=a=>med(reps.map(i=>shots['r24d_'+view+'_'+i+'_'+a][field]));
      const base=median('classic'),value=median(arm);
      first[view+'_'+field]={base,value,pass:value<=base+Math.max(50,.05*base)};
    }
    const firstPass=Object.values(first).every(x=>x.pass);
    const flyPass=timing.every(x=>!x.lateFrames&&!x.aboveClassic);
    const formulaPass=slow.every(r=>!r.fit.rankDeficient&&!r.fit.disagreement);
    const u1={claimed:false,units:all.every(r=>r.u1),late82,popDelta:fast.map(x=>x.pop.delta)};
    summary[arm]={charged,timing,first,firstPass,flyPass,formulaPass,u1};
    if(arm!=='classic'){
      const contrast=base=>{
        const pairs=at(base,30).map((r,i)=>[r,slow[i]]);
        return {...paired(pairs),steady:pairs.map(steady)};
      };
      const classic=contrast('classic'),bake=arm==='upload'?contrast('bake'):undefined;
      const decision=line(classic.treatment,bake?.showFrames,late82);
      const eligible=decision.speedPass&&decision.showPass&&firstPass&&flyPass&&formulaPass&&
        (arm!=='upload'||decision.uploadEligible);
      const steadyReps=classic.steady.map((s,i)=>({rep:i+1,...s.diagnostic}));
      const timingDisposition=decision.repeat?'REPEAT':decision.uncertain?'REVIEW BOUNDS':eligible?'REVIEW VISUAL':'FAIL';
      Object.assign(summary[arm],{classic,bake,steady:steadyReps,decision,timingEligible:eligible,timingDisposition,
        eligible:eligible&&visual[arm].disposition==='VISUAL OK',disposition:visual[arm].reasons.length?'HOLD VISUAL':timingDisposition});
    }
  }
  for(const r of Object.values(runs))delete r.run;
  return {siteHash,env,summary,placebo,visual,shots,comparisons,layoutCounts,runs};
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [action,dir]=process.argv.slice(2);
  if(action==='plan'||action==='verify'){
    verify(dir);
    if(action==='plan')writeFileSync(join(dir,'plans/r24d.json'),JSON.stringify(plan(),null,1),{flag:'wx'});
  }else if(action==='inventory'){
    // Diagnostic even when a refusal or reload voided the timing comparison.
    const counts={};
    for(const name of readdirSync(dir).filter(n=>/^r24d_\d+_[.0-9]+_(stream|oracle)_\w+\.json$/.test(n))){
      const r=JSON.parse(readFileSync(join(dir,name),'utf8'));
      counts[name]=unique(r.prof.completed,r.core.bake.refused);
    }
    assert(Object.keys(counts).length,'no fly results');
    console.log(JSON.stringify(counts,null,2));
  }else{
    assert.equal(action,'reduce');
    const expected=[...plan().map(e=>e.id),'r24d__done'].map(id=>id+'.json');
    assert.deepEqual(readdirSync(dir).filter(n=>n.endsWith('.json')).sort(),expected.sort(),'result inventory');
    const result=report(id=>JSON.parse(readFileSync(join(dir,id+'.json'),'utf8')));
    console.log(JSON.stringify(result,null,2));
  }
}
