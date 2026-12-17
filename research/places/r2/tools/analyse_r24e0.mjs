// DEDUCED — R2-56 §§3.3–3.4. No GPU or browser dependency.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,readdirSync,mkdirSync,lstatSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {crc32,deflateSync} from 'node:zlib';
import F from '../../../../compiler/web/static/fly.js';
import {reduceRun,steady} from './analyse_r24d2.mjs';

const local=name=>readFileSync(new URL(name,import.meta.url));
const parse=b=>JSON.parse(b.toString().replace(/^\uFEFF/,''));
const sha=b=>createHash('sha256').update(b).digest('hex');
const tiles=parse(local('r24d-uv.json')).tiles;
const W=2541,H=1055;
const pins=local('r24e0-site.sha256');
const planHash='5dc2f9bb38debcb335ee645775a9e19d7e4708d25c2a5de04af78613801522cb';
export function validateEntries(entries){
  const B=entries.filter(e=>e.step==='B'),street=entries.filter(e=>e.mode==='stream');
  const fixed=entries.filter(e=>e.frames===300);
  assert(entries.length===40&&B.length===32&&street.length===6&&fixed.length===2&&
    new Set(entries.map(e=>e.id)).size===40,'entry inventory');
  for(let i=0;i<6;i+=2){
    const [a,b]=street.slice(i,i+2);
    assert(a.arm==='classic'&&b.arm==='bake'&&a.rep===b.rep&&a.rep===1+i/2,'same rep required');
  }
  assert(fixed[0].arm==='classic'&&fixed[1].arm==='bake'&&fixed.every(e=>e.views.length===7),'static pair');
  assert([...entries,...dryEntries(entries)].reduce((s,e)=>s+e.timeout,0)<=35*60,'timeout sum');
}
function dryEntries(entries){
  return [entries[0],entries[38]].map(e=>({...e,id:'dry_'+e.id}));
}
export function checkedPlan(bytes){
  assert.equal(sha(bytes),planHash,'plan hash mismatch');
  const entries=parse(bytes);
  validateEntries(entries);
  assert(entries.every(e=>e.childHash===sha(pins)));
  return entries;
}
function verify(site){
  const names=['plans/plan_r24e0.json'];
  const entries=checkedPlan(readFileSync(join(site,names[0])));
  names.push('plans/dry_r24e0.json');
  const dry=readFileSync(join(site,names[1]));
  assert.equal(sha(dry),'116fe27277ee13358595d02ac5068e3369f7ff6c5fe41a156aa68c1c5595ef31','dry hash');
  assert.deepEqual(parse(dry),dryEntries(entries));
  for(const line of pins.toString().trim().split('\n')){
    const [hash,name]=line.split('  r24e0/');
    names.push(name);
    assert.equal(sha(readFileSync(join(site,name))),hash,name);
  }
  const files=readdirSync(site,{recursive:true}).filter(name=>{
    const st=lstatSync(join(site,name));
    assert(st.isFile()||st.isDirectory());
    return st.isFile();
  }).map(n=>n.replaceAll('\\','/'));
  assert.deepEqual(files.sort(),names.sort());
  console.log('LOCAL-MEASURED verified',files.length,planHash);
}

// R2-56 §3.3 rules 1–3. Unnormalised per-channel Sobel magnitude 68
// corresponds to an axis-aligned step of 17. Clamp sampling at the border.
// Only classic can establish an edge. Distance is Euclidean in pixel centres.
const SOBEL=68,RADIUS=2,STRONG=17,AREA=64,MEAN=4;
function nearEdge(a,w,h,i){
  const x=i%w,y=Math.floor(i/w);
  for(let v=Math.max(0,y-RADIUS);v<=Math.min(h-1,y+RADIUS);v++){
    for(let u=Math.max(0,x-RADIUS);u<=Math.min(w-1,x+RADIUS);u++){
      if((x-u)**2+(y-v)**2>RADIUS**2)continue;
      const l=Math.max(0,u-1),r=Math.min(w-1,u+1);
      const t=Math.max(0,v-1)*w,m=v*w,b=Math.min(h-1,v+1)*w;
      for(let c=0;c<4;c++){
        const tl=a[4*(t+l)+c],tr=a[4*(t+r)+c],bl=a[4*(b+l)+c],br=a[4*(b+r)+c];
        const dx=tr-tl+br-bl+2*(a[4*(m+r)+c]-a[4*(m+l)+c]);
        const dy=bl-tl+br-tr+2*(a[4*(b+u)+c]-a[4*(t+u)+c]);
        if(dx*dx+dy*dy>=SOBEL*SOBEL)return true;
      }
    }
  }
  return false;
}
export function pixels({classic:a,repeat,perDraw,bake:b},w,h){
  const n=w*h,delta=new Uint8Array(n),histogram=Array(256).fill(0);
  for(const buf of [a,b,repeat,perDraw])assert(buf.length===4*n&&n>0,'RGBA length');
  let repeatPx=0,groupPx=0,offEdge=0,max=0,peak=null,offEdgePeak=null;
  const bands=[null,null,null];
  const point=(i,d)=>({x:i%w,y:h-1-Math.floor(i/w),delta:d});
  for(let i=0;i<n;i++){
    const j=4*i;
    let d=0,r=0,g=0;
    for(let k=j;k<j+4;k++){
      d=Math.max(d,Math.abs(a[k]-b[k]));
      r|=a[k]^repeat[k];g|=perDraw[k]^b[k];
    }
    if(r)repeatPx++;
    if(g)groupPx++;
    delta[i]=d;histogram[d]++;
    if(d>max){max=d;peak=point(i,d);}
    const band=2-Math.floor(3*Math.floor(i/w)/h);
    if(d>(bands[band]?.delta??0))bands[band]=point(i,d);
    if(d>=STRONG&&!nearEdge(a,w,h,i)){
      offEdge++;
      if(d>(offEdgePeak?.delta??0))offEdgePeak=point(i,d);
    }
  }
  // §3.3 and review 1. Preserve mixed-component failures AND independently
  // find undiluted 8-connected patches. One-step bridges cannot hide a defect.
  const q=new Int32Array(n);
  function componentsAbove(limit){
    const seen=new Uint8Array(n);
    let components=0,patches=0,largest=0,firstFailure=null;
    for(let i=0;i<n;i++)if(delta[i]>limit&&!seen[i]){
      components++;
      let total=delta[i],size=1;
      q[0]=i;seen[i]=1;
      for(let head=0;head<size;head++){
        const k=q[head],x=k%w;
        for(let row=k-w;row<=k+w;row+=w){
          if(row<0||row>=n)continue;
          for(let j=row-(x>0);j<=row+(x<w-1);j++)if(delta[j]>limit&&!seen[j]){
            total+=delta[j];seen[j]=1;q[size++]=j;
          }
        }
      }
      largest=Math.max(largest,size);
      if(size>=AREA&&total>MEAN*size){
        patches++;
        firstFailure??={...point(i,delta[i]),size,mean:total/size};
      }
    }
    return {components,patches,largest,firstFailure};
  }
  const changed=componentsAbove(0),aboveFour=componentsAbove(MEAN);
  const rule1=!repeatPx&&!groupPx,rule2=!offEdge&&!changed.patches&&!aboveFour.patches;
  return {pass:rule1&&rule2,rule1,rule2,repeatPx,groupPx,offEdge,offEdgePeak,peak,bands,
    ...changed,aboveFour,changed:n-histogram[0],share:(n-histogram[0])/n,max,histogram};
}

const stats=a=>({p50:F.pct(a,.5),p95:F.pct(a,.95),max:F.pct(a,1)});
function submissions(rows){
  assert(rows.length&&rows.every(x=>Number.isFinite(x.render)&&x.render>=0&&
    [x.calls,x.triangles].every(n=>Number.isSafeInteger(n)&&n>0)),'invalid render sample');
  return Object.fromEntries(['render','calls','triangles'].map(k=>[k,stats(rows.map(x=>x[k]))]));
}
export function timing(a,b,street){
  assert.equal(a.length,b.length);
  const classic=submissions(a),bake=submissions(b);
  const delta=stats(b.map((x,i)=>x.render-a[i].render));
  const T1=delta.p50<=.5&&delta.p95<=1,T2=street?bake.calls.max<=1000:null;
  return {n:b.length,classic,bake,delta,T1,T2,pass:T1};
}

// Keep charge and show+five / VAO exclusions identical to D2. Do not
// drop an unmatched steady bake frame from the street call ceiling.
export function streetPair(a,b){
  const prior=steady([a,b]);
  const keys=x=>x.shown.map(t=>t.key).sort();
  assert.deepEqual(keys(a),keys(b));
  const dense=x=>x.shown.filter(t=>t.groups>=99);
  const ids=dense(a).map(t=>t.key.split('/')[0]).sort();
  assert.equal(ids.length,8,'dense run coverage');
  const charge=x=>stats(dense(x).map(t=>t.charged));
  const clean=x=>!x.masked&&!x.vao;
  const left=[],right=[],covered=new Set();
  for(let i=0,j=0;i<a.run.length&&j<b.run.length;){
    const x=a.run[i],y=b.run[j];
    if(x.distance<y.distance){i++;continue;}
    if(y.distance<x.distance){j++;continue;}
    i++;j++;
    if(!clean(x)||!clean(y))continue;
    const common=ids.filter(id=>x.visible.includes(id)&&y.visible.includes(id));
    if(!common.length)continue;
    common.forEach(id=>covered.add(id));left.push(x);right.push(y);
  }
  assert.equal(covered.size,8,'dense steady coverage');
  const denseTiming=timing(left,right,true);
  const classic=submissions(a.run.filter(clean)),bake=submissions(b.run.filter(clean));
  const T2=bake.calls.max<=1000;
  return {denseTiming,n:denseTiming.n,classic,bake,T1:denseTiming.T1,T2,pass:denseTiming.T1,
    chargedMs:{classic:charge(a),bake:charge(b)},matched:prior.matched,unmatched:prior.unmatched};
}

function uint(n){const b=Buffer.alloc(4);b.writeUInt32BE(n);return b;}
function chunk(tag,data){
  const body=Buffer.concat([Buffer.from(tag),data]);
  return Buffer.concat([uint(data.length),body,uint(crc32(body))]);
}
// Native pixels, top-left coordinates. Reverse WebGL rows exactly once.
export function png(pair,w,h,y,height,x=0,width=w){
  assert(pair.length===2&&x>=0&&y>=0&&x+width<=w&&y+height<=h&&width<=512);
  const stride=width*4,rows=Buffer.alloc(height*(2*stride+1));
  for(let i=0;i<height;i++)for(let arm=0;arm<2;arm++){
    const start=((h-y-i-1)*w+x)*4,offset=i*(2*stride+1)+1+arm*stride;
    assert.equal(pair[arm].copy(rows,offset,start,start+stride),stride);
  }
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
    chunk('IHDR',Buffer.concat([uint(2*width),uint(height),Buffer.from([8,6,0,0,0])])),
    chunk('IDAT',deflateSync(rows,{level:2})),chunk('IEND',Buffer.alloc(0))]);
}
const origin=(c,bound,size)=>Math.max(0,Math.min(bound-size,c-size/2));
export function focus(pair,w,h,x,y,size=256){
  assert([x,y,size].every(Number.isSafeInteger)&&x>=0&&x<w&&y>=0&&y<h&&
    size>0&&size<=Math.min(w,h)&&size%2===0,'invalid crop');
  return png(pair,w,h,origin(y,h,size),size,origin(x,w,size),size);
}
// Fable can centre a confirmed feature after inspecting the grid. Refuse
// mismatched frames even if the same plan was used in another window.
function recrop(planFile,raw,reportFile,view,rep,x,y,file){
  const entries=checkedPlan(readFileSync(planFile));
  const report=parse(readFileSync(reportFile));
  assert.equal(report.planHash,planHash);
  const row=report.B.find(v=>v.id===view&&v.rep===Number(rep));
  assert(row,'unknown view or rep');
  const pair=['classic','bake'].map((arm,i)=>{
    const e=entries.find(v=>v.step==='B'&&v.rep===row.rep&&v.views[0].id===view&&v.arm===arm);
    const r=parse(readFileSync(join(raw,e.id+'.json')));
    checkRun(r,e,report.gpuName);
    const rgba=fixture(r,e,{});
    assert.equal(sha(rgba),row.imageHashes[i],'different capture');
    return rgba;
  });
  writeFileSync(file,focus(pair,W,H,Number(x),Number(y)),{flag:'wx'});
}
function crops(dir,id,pair,v){
  const list=[];
  function save(feature,x,y,width,height,target=null){
    const file=id+'-'+feature+'.png';
    writeFileSync(join(dir,file),png(pair,W,H,y,height,x,width),{flag:'wx'});
    list.push({id,file,feature,x,y,width,height,target,order:['classic','bake']});
  }
  function center(feature,p,size){
    save(feature,origin(p.x,W,size),origin(p.y,H,size),size,size,p);
  }
  // Search cues only. Fable confirms the actual feature against the complete
  // overlapping grid. A zero-difference third falls back to its centre.
  ['arch-or-cornice','window-reveal','wall-ground'].forEach((name,i)=>{
    center(name,v.bands[i]??{x:Math.floor(W/2),y:Math.floor((i+.5)*H/3),delta:0},512);
  });
  for(const [name,p] of [['peak',v.peak],['off-edge',v.offEdgePeak],
    ['mixed-patch',v.firstFailure],['above-four-patch',v.aboveFour.firstFailure]]){
    if(p)center(name,p,192);
  }
  for(let j=0;j<3;j++)for(let i=0;i<5;i++){
    save('grid-'+j+'-'+i,Math.round(i*(W-512)/4),Math.round(j*(H-400)/2),512,400);
  }
  return list;
}

const L=([x,y,z])=>[x,z,-y];
const unit=v=>v.map(x=>x/Math.hypot(...v));
const cross=([a,b,c],[d,e,f])=>[b*f-c*e,c*d-a*f,a*e-b*d];
function camera(v,pose){
  assert(v.w===W&&v.h===H&&v.id===pose.id,'camera');
  const eye=L(pose.eye),target=L(pose.target);
  const z=unit(eye.map((x,i)=>x-target[i])),x=unit(cross([0,1,0],z)),y=cross(z,x);
  const f=1/Math.tan(Math.PI/8),n=.5,far=9000;
  const check=(actual,expected)=>assert(actual.length===16&&actual.every((a,i)=>
    Number.isFinite(a)&&Math.abs(a-expected[i])<1e-9),'camera matrix');
  check(v.world,[...x,0,...y,0,...z,0,...eye,1]);
  check(v.projection,[f*H/W,0,0,0,0,f,0,0,0,0,-(far+n)/(far-n),-1,0,0,-2*far*n/(far-n),0]);
}
function fixture(r,e,reference){
  const c=r.core,b=c.bake,layout=e.arm==='bake'||e.arm==='perDraw',count=e.views.length;
  assert(c.on===true&&c.tiles===33&&c.draws===2251&&c.objects===(e.arm==='bake'?221:2251)&&
    c.badBlob===0&&!c.fallbacks.length&&c.workers.length===4&&c.workers.every(w=>w.on===true)&&
    c.warmN===96&&c.warmIso===false&&!c.warmAuto&&c.warmup===false&&b.on===layout&&b.ok===true&&
    b.transparent===0&&b.noVerdict===0&&b.demoted===0&&!b.refused.length&&
    b.tiles0===(layout?0:33)&&b.tiles2===(layout?33:0)&&b.groups===(layout?2251:0),'layout');
  assert(!r.errors.length&&r.views.length===count&&r.checks.length===count+1&&
    r.checks.every(x=>x.error===0&&x.calls>0&&x.triangles>0),'GL');
  assert.equal(r.checks[0].triangles,2568445,'unculled triangles');
  assert.equal(r.picks.length,count);
  assert(r.picks.every(p=>p.length===5&&p.some(Boolean)),'pick coverage');
  assert.deepEqual(r.digests.map(d=>d[0]).sort(),Object.keys(tiles).sort());
  assert(r.digests.every(d=>d.length===33&&d.slice(1).every(v=>Number.isInteger(v)&&v>=0&&v<=255)));
  const key=layout?'layout2':'layout0';
  reference[key]??=r.digests;
  assert.deepEqual(r.digests,reference[key],'blob mismatch');
  r.views.forEach((v,i)=>{
    camera(v,e.views[i]);
    const item={view:v,picks:r.picks[i]};
    reference[v.id]??=item;
    assert.deepEqual(item,reference[v.id],'view or pick mismatch');
  });
  if(e.frames){
    assert(!r.shots.length&&r.frames.length===count&&r.frames.every(a=>a.length===300));
    return r.frames;
  }
  assert(!r.frames.length&&r.shots.length===1);
  const rgba=Buffer.from(r.shots[0],'base64');
  assert(rgba.length===W*H*4&&rgba.toString('base64')===r.shots[0],'RGBA');
  return rgba;
}
export function stream(r,e){
  const reduced=reduceRun(r,e);
  assert(r.env.w===W&&r.env.h===H&&r.t.s[0]===0&&Math.abs(r.t.s.at(-1)-F.path('street').length)<1&&
    r.t.calls.length===reduced.run.length&&r.stats.dt.max<=400,'street extent');
  const rows=r.prof.main.filter(x=>x[4]==='run');
  const seen=new Set();
  for(const row of r.prof.main){
    for(const [id] of row[3])seen.add(id);
    const ids=row[7];
    assert(Array.isArray(ids)&&new Set(ids).size===ids.length&&
      ids.every(id=>seen.has(id)&&id.startsWith('2_')),'visible L2');
  }
  reduced.run.forEach((x,i)=>{
    assert.equal(x.calls,r.t.calls[i]);
    x.visible=rows[i][7];
  });
  return reduced;
}
function inventory(raw,entries,plan){
  const names=[...entries.map(e=>e.id),plan+'__done'].map(s=>s+'.json');
  assert.deepEqual(readdirSync(raw).sort(),names.sort(),'inventory');
  return id=>parse(readFileSync(join(raw,id+'.json')));
}
function complete(d,plan,count){
  assert(d.plan===plan&&d.finished===true&&d.done===count&&d.total===count&&d.attempt===1&&
    !d.errors.length&&!d.retries&&d.hidden===false&&d.current===null,'suite incomplete');
}
function checkRun(r,e,gpu){
  // the driver echoes the entry through JSON, which turns -0 into 0; compare on that same footing
  assert.deepEqual(r.entry,JSON.parse(JSON.stringify(e)),'entry');
  assert(r.id===e.id&&r.attempt===1&&!r.error&&r.hidden===false&&r.wallMs>0&&r.wallMs<=e.timeout*1000,'run');
  assert(r.gpuName===(gpu??r.gpuName)&&typeof r.gpuName==='string'&&/3060|7900.*XTX/i.test(r.gpuName)&&
    !/swiftshader|software|llvmpipe|basic render/i.test(r.gpuName),'renderer');
  return r.gpuName;
}
export function dryRun(entries,read){
  complete(read('dry_r24e0__done'),'dry_r24e0',2);
  const reference={};
  let gpu;
  for(const e of dryEntries(entries)){
    const r=read(e.id);
    gpu=checkRun(r,e,gpu);
    const samples=fixture(r,e,reference);
    if(e.frames)samples.forEach(submissions);
  }
  assert(/3060/.test(gpu)&&/D3D11|Direct3D11/i.test(gpu),'dry renderer');
}
function dry(planFile,raw){
  const entries=checkedPlan(readFileSync(planFile));
  dryRun(entries,inventory(raw,dryEntries(entries),'dry_r24e0'));
  console.log('LOCAL-MEASURED dry capture and seven-view static batch accepted');
}
function reduce(planFile,raw,out){
  const entries=checkedPlan(readFileSync(planFile));
  printReport(report(entries,inventory(raw,entries,'plan_r24e0'),out));
}
const T2Label='T2 (ESTIMATE, predicted FAIL; classic baseline also exceeds it)';
export function verdict(B,street,fixed){
  assert(B.length===8&&street.length===3&&fixed.length===7,'result coverage');
  const rows=[...street,...fixed];
  return {Bnumeric:B.every(x=>x.pass&&x.stable),Cnumeric:rows.every(x=>x.T1),
    T1:{gate:true,pass:rows.every(x=>x.T1)},
    T2:{label:T2Label,gate:false,limit:1000,pass:rows.every(x=>x.T2!==false),
      reason:'DEDUCED — pre-window amendment. No integrated-device measurement and D classic also exceeds the estimate.'}};
}
export function report(entries,read,out){
  validateEntries(entries);
  complete(read('plan_r24e0__done'),'plan_r24e0',40);
  mkdirSync(out);
  const reference={},B=[],street=[],fixed=[],cropList=[],first={};
  let gpuName,arms={},control,staticControl,env;
  for(const e of entries){
    const r=read(e.id);
    gpuName=checkRun(r,e,gpuName);
    if(e.mode==='stream'){
      const {w,h,dpr,ua}=r.env;
      env??={w,h,dpr,ua};
      assert.deepEqual({w,h,dpr,ua},env);
      const run=stream(r,e);
      if(e.arm==='classic')control={rep:e.rep,run};
      else {
        assert.equal(control?.rep,e.rep,'same rep required');
        street.push({rep:e.rep,...streetPair(control.run,run)});
        control=null;
      }
    }else{
      const result=fixture(r,e,reference);
      if(e.step==='B'){
        const id=e.views[0].id;
        arms[e.arm]=result;
        if(e.arm==='repeat'){
          const verdict=pixels(arms,W,H);
          const hashes=[sha(arms.classic),sha(arms.bake)];
          first[id]??=hashes;
          const stable=hashes.every((h,i)=>h===first[id][i]);
          B.push({id,rep:e.rep,...verdict,stable,imageHashes:hashes});
          if(e.rep===1||!stable)cropList.push(...crops(out,id+'-r'+e.rep,[arms.classic,arms.bake],verdict));
          arms={};
        }
      }else if(e.arm==='classic')staticControl=result;
      else e.views.forEach(({id},i)=>fixed.push({id,...timing(staticControl[i],result[i],!['overview','east'].includes(id))}));
    }
  }
  const windows=/Windows/i.test(env.ua)&&/3060/.test(gpuName)&&/D3D11|Direct3D11/i.test(gpuName);
  const report={label:'LOCAL-MEASURED',planHash,gpuName,env,B,street,fixed,
    denseChargedMedianMs:Object.fromEntries(['classic','bake'].map(arm=>
      [arm,F.pct(street.map(s=>s.chargedMs[arm].p50),.5)])),
    ...verdict(B,street,fixed),
    cropIndex:'crops-E.json',
    orderResidual:'DEDUCED — classic always first, ABABAB street and one static pair. Order and drift are not balanced.',
    streetPrior:'HYPOTHESIS — street T1 p95 may be borderline. D replay used synthetic membership.',
    Cscope:windows?'Windows gate':'report only, Windows gate pending',
    F2:'HOLD — Step A fixed gate failed, 1.3493 px > 1.1000 px',
    visual:'PENDING — native-scale review required',cropList,flip:'HOLD'};
  writeFileSync(join(out,report.cropIndex),JSON.stringify(cropList,null,2)+'\n',{flag:'wx'});
  writeFileSync(join(out,'report-E.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
  return report;
}
function printReport(report){
  console.log(T2Label,'report only',report.T2.pass?'PASS':'FAIL');
  for(const x of [...report.street,...report.fixed]){
    console.log(x.id??'street rep '+x.rep,'T1',x.T1?'PASS':'FAIL','n',x.n,
      'p50/p95 ms',(x.denseTiming??x).delta.p50,(x.denseTiming??x).delta.p95,
      'T2',x.T2===null?'exempt':x.T2?'PASS':'FAIL','max calls classic',x.classic.calls.max,'bake',x.bake.calls.max);
  }
  console.log('LOCAL-MEASURED B numeric',report.Bnumeric,'C numeric',report.Cnumeric,report.Cscope,'flip HOLD');
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [action,...args]=process.argv.slice(2);
  if(action==='verify'&&args.length===1)verify(args[0]);
  else if(action==='dry'&&args.length===2)dry(...args);
  else if(action==='focus'&&args.length===8)recrop(...args);
  else if(action==='reduce'&&args.length===3)reduce(...args);
  else throw Error('verify SITE | dry PLAN RAW | focus PLAN RAW REPORT VIEW REP X Y NEW.png | reduce PLAN RAW NEW_OUTPUT');
}
