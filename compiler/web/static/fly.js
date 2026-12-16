// R0-hitch fly harness, pure part (research/places/r0/HITCH_NOTES.md): named scripted camera paths, deterministic poses
// (a pose is a function of path and arc length only; no randomness, no clock), percentiles and the oracle-relative
// acceptance of research/places/reader2/REVIEW.md 8.4. Loaded by reader.js only when the page has ?fly=; node tests
// require() it. Coordinates are level metres (east, north, up), the frame of index.json views.
(function(G){
'use strict';
const F={};
// street: the Fells route lane (Eastern Avenue -> Broadway -> Thames Street, 942 m, lane offset 1.5 m), resampled every
// 4 m from the build's route.json (web5/build_look); eye 1.7 m above the lane (route cameras: 1.2 m + the 0.5 m the
// start views add), looking at the lane 40 m ahead, 1.2 m up. Open path: the run ends at its end.
const STREET=[[242.19,218.38,6.27],[238.19,218.17,6.23],[234.2,217.97,6.2],[230.2,217.76,6.16],[226.21,217.56,6.13],[222.21,217.35,6.09],[218.22,217.14,6.05],[214.22,216.93,6.03],[210.23,216.73,5.99],[206.23,216.52,5.96],[202.24,216.31,5.92],[198.24,216.1,5.9],[194.25,215.89,5.86],[190.25,215.69,5.84],[186.26,215.48,5.79],[182.27,215.27,5.75],[178.27,215.06,5.72],[174.28,214.85,5.69],[170.28,214.64,5.67],[166.29,214.43,5.66],[162.29,214.22,5.66],[158.3,214.01,5.65],[154.3,213.81,5.65],[150.31,213.6,5.67],[146.31,213.39,5.69],[142.32,213.18,5.72],[138.33,212.97,5.75],[134.33,212.76,5.77],[130.34,212.55,5.79],[126.34,212.34,5.83],[122.35,212.14,5.85],[118.35,211.93,5.88],[114.36,211.72,5.91],[110.36,211.51,5.93],[106.37,211.3,5.97],[102.38,211.09,5.99],[98.38,210.88,6.02],[94.39,210.67,6.04],[90.39,210.47,6.06],[86.4,210.26,6.06],[82.4,210.05,6.05],[78.41,209.83,6.01],[74.41,209.6,5.97],[70.42,209.38,5.96],[66.43,209.15,5.91],[62.43,208.93,5.86],[58.44,208.7,5.81],[54.45,208.48,5.76],[50.45,208.25,5.71],[46.46,208.02,5.66],[42.46,207.8,5.61],[38.47,207.57,5.56],[34.48,207.35,5.51],[30.48,207.12,5.47],[26.49,206.9,5.4],[22.5,206.67,5.36],[18.5,206.44,5.3],[14.51,206.22,5.24],[10.52,205.99,5.16],[6.52,205.77,5.06],[2.53,205.54,4.93],[-1.46,205.31,4.94],[-5.46,205.09,5.0],[-9.45,204.83,5.05],[-13.43,204.43,5.07],[-17.38,203.82,5.04],[-21.33,203.21,5.0],[-22.31,200.12,4.97],[-21.99,196.13,4.91],[-21.82,192.14,4.86],[-21.66,188.14,4.85],[-21.5,184.14,4.81],[-21.33,180.15,4.79],[-21.17,176.15,4.71],[-21.01,172.15,4.65],[-20.85,168.16,4.59],[-20.69,164.16,4.55],[-20.53,160.16,4.49],[-20.37,156.17,4.44],[-20.21,152.17,4.39],[-20.05,148.17,4.33],[-19.88,144.18,4.29],[-19.72,140.18,4.24],[-19.56,136.18,4.18],[-19.4,132.19,4.13],[-19.24,128.19,4.07],[-19.08,124.19,4.01],[-18.92,120.2,3.94],[-18.76,116.2,3.88],[-18.6,112.2,3.84],[-18.43,108.21,3.77],[-18.27,104.21,3.68],[-18.11,100.21,3.63],[-17.95,96.22,3.59],[-18.34,92.24,3.57],[-18.75,88.26,3.54],[-19.16,84.28,3.52],[-19.64,80.33,3.52],[-19.41,76.34,3.53],[-19.17,72.35,3.52],[-18.94,68.35,3.46],[-18.71,64.36,3.42],[-18.48,60.37,3.39],[-18.25,56.37,3.34],[-18.01,52.38,3.31],[-17.78,48.39,3.33],[-17.55,44.39,3.26],[-17.32,40.4,3.21],[-17.09,36.41,3.18],[-16.85,32.41,3.15],[-16.62,28.42,3.13],[-16.39,24.43,3.14],[-16.16,20.43,3.08],[-15.93,16.44,3.03],[-15.69,12.45,3.01],[-15.46,8.45,2.99],[-15.23,4.46,2.95],[-15.0,0.47,2.92],[-14.77,-3.53,2.89],[-14.53,-7.52,2.86],[-14.3,-11.51,2.84],[-14.07,-15.51,2.84],[-13.98,-19.5,2.8],[-13.96,-23.5,2.79],[-13.96,-27.5,2.77],[-14.01,-31.5,2.68],[-13.95,-35.5,2.64],[-13.77,-39.5,2.62],[-13.59,-43.49,2.61],[-13.41,-47.49,2.58],[-13.23,-51.49,2.56],[-13.05,-55.48,2.59],[-12.87,-59.48,2.53],[-12.68,-63.47,2.5],[-12.5,-67.47,2.47],[-12.32,-71.47,2.45],[-12.14,-75.46,2.44],[-11.96,-79.46,2.41],[-11.78,-83.45,2.38],[-11.6,-87.45,2.35],[-11.42,-91.45,2.35],[-11.24,-95.44,2.32],[-11.06,-99.44,2.29],[-10.88,-103.43,2.26],[-10.7,-107.43,2.25],[-10.52,-111.42,2.23],[-10.34,-115.42,2.21],[-10.16,-119.42,2.17],[-9.98,-123.41,2.18],[-10.2,-127.38,2.17],[-11.49,-131.14,2.15],[-13.06,-134.82,2.1],[-13.81,-138.65,2.08],[-13.62,-142.65,2.08],[-13.42,-146.64,2.06],[-13.15,-150.63,2.05],[-12.88,-154.63,2.03],[-12.62,-158.62,2.02],[-12.35,-162.61,2.01],[-12.09,-166.6,1.98],[-11.82,-170.59,1.97],[-11.56,-174.58,1.97],[-11.29,-178.57,1.99],[-11.0,-182.56,1.98],[-10.71,-186.55,2.0],[-10.4,-190.54,2.0],[-10.1,-194.53,1.97],[-9.8,-198.52,1.93],[-9.5,-202.51,1.91],[-9.23,-206.5,1.89],[-8.87,-210.48,1.86],[-7.09,-213.48,1.88],[-3.56,-215.36,1.9],[0.24,-215.54,1.86],[4.22,-215.11,1.79],[8.15,-214.72,1.73],[12.14,-214.46,1.7],[16.13,-214.27,1.69],[20.13,-214.09,1.68],[24.12,-213.9,1.66],[28.12,-213.72,1.63],[32.11,-213.53,1.63],[36.11,-213.36,1.64],[40.11,-213.18,1.64],[44.1,-213.01,1.64],[48.1,-212.85,1.65],[52.1,-212.7,1.64],[56.09,-212.54,1.66],[60.09,-212.39,1.66],[64.09,-212.23,1.67],[68.08,-212.08,1.69],[72.08,-211.92,1.7],[76.08,-211.77,1.72],[80.08,-211.62,1.73],[84.07,-211.46,1.74],[88.07,-211.28,1.76],[92.06,-211.07,1.77],[96.06,-210.85,1.77],[100.05,-210.63,1.76],[104.05,-210.41,1.76],[108.04,-210.2,1.75],[112.03,-209.98,1.75],[116.03,-209.77,1.74],[120.03,-209.64,1.73],[124.02,-209.51,1.73],[128.02,-209.36,1.72],[132.02,-209.19,1.71],[136.01,-208.99,1.7],[140.01,-208.8,1.7],[144.0,-208.61,1.7],[148.0,-208.42,1.69],[151.99,-208.22,1.69],[155.99,-208.03,1.69],[159.98,-207.84,1.7],[163.98,-207.64,1.71],[167.98,-207.45,1.71],[171.97,-207.26,1.7],[175.96,-207.04,1.71],[179.95,-206.66,1.73],[183.93,-206.27,1.73],[187.9,-205.79,1.75],[191.86,-205.26,1.76],[195.8,-204.55,1.77],[199.74,-203.86,1.76],[203.71,-203.42,1.73],[207.69,-202.99,1.72],[211.68,-202.69,1.69],[215.67,-202.43,1.66],[219.66,-202.17,1.62],[223.65,-201.91,1.6],[227.64,-201.65,1.58],[231.64,-201.39,1.56],[235.63,-201.13,1.52],[239.62,-200.87,1.49],[243.61,-200.61,1.44],[247.6,-200.38,1.43],[249.67,-200.26,1.41]];
// flight: a closed 500 m x 2,800 m loop at 300 m over the site (it spans about 510 x 760 m around the origin), looking at
// the ground 400 m ahead along the loop (about 37 degrees down).
const FLIGHT=[[-250,-1400,300],[-250,1400,300],[250,1400,300],[250,-1400,300],[-250,-1400,300]];
const DEFS={
  street:{pts:STREET,closed:false,eyeUp:1.7,look:40,lookUp:1.2,groundTarget:false},
  flight:{pts:FLIGHT,closed:true,eyeUp:0,look:400,lookUp:0,groundTarget:true}};
F.names=Object.keys(DEFS);
F.path=function(name){const d=DEFS[name];if(!d)throw new Error('unknown fly path '+name+' (known: '+F.names.join(', ')+')');
  const s=[0];for(let i=1;i<d.pts.length;i++){const a=d.pts[i-1],b=d.pts[i];s.push(s[i-1]+Math.hypot(b[0]-a[0],b[1]-a[1],b[2]-a[2]));}
  return {name:name,pts:d.pts,s:s,length:s[s.length-1],closed:d.closed,eyeUp:d.eyeUp,look:d.look,lookUp:d.lookUp,groundTarget:d.groundTarget};};
// point at arc length s: closed paths wrap, open paths extrapolate along the end segments
function at(P,s){const n=P.pts.length;
  if(P.closed){s=((s%P.length)+P.length)%P.length;}
  let i;if(s<=0)i=1;else if(s>=P.length)i=n-1;else{let lo=1,hi=n-1;while(lo<hi){const m=(lo+hi)>>1;if(P.s[m]<s)lo=m+1;else hi=m;}i=lo;}
  const a=P.pts[i-1],b=P.pts[i],t=(s-P.s[i-1])/((P.s[i]-P.s[i-1])||1);
  return [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t];}
F.at=at;
// pose at arc length s: {eye, target} in level metres
F.pose=function(P,s){const e=at(P,s),t=at(P,s+P.look);
  return {eye:[e[0],e[1],e[2]+P.eyeUp],target:[t[0],t[1],P.groundTarget?0:t[2]+P.lookUp]};};
// how long a run lasts: an open path ends at its end; a closed one runs for cap seconds (default 40)
F.duration=function(P,speed,cap){const c=cap>0?cap:40;return P.closed?c:Math.min(P.length/speed,cap>0?cap:Infinity);};

// nearest-rank percentile of a numeric array (copy sorted; deterministic)
F.pct=function(a,p){if(!a.length)return null;const b=Float64Array.from(a).sort();return b[Math.min(b.length-1,Math.max(0,Math.ceil(p*b.length)-1))];};
F.stats=function(a){if(!a||!a.length)return {n:0};let m=0,mx=-Infinity;for(const v of a){m+=v;if(v>mx)mx=v;}
  const r=function(x){return Math.round(x*100)/100;};
  return {n:a.length,p50:r(F.pct(a,0.5)),p90:r(F.pct(a,0.9)),p99:r(F.pct(a,0.99)),max:r(mx),mean:r(m/a.length)};};

// within-run flags: frames that showed a tile coarser than ideal; stall = a frame whose main-thread work in the frame
// callback reached 35 ms (the injected stall is 40 ms; a vsync frame is 16.7 ms), or a frame interval over 2.5 x the
// run's median and over 33.4 ms
F.flags=function(r){const dt=r.t.dt,work=r.t.work,late=r.t.late,med=F.pct(dt,0.5)||16.7,out={lateFrames:0,stallFrames:[]};
  for(let i=0;i<dt.length;i++){if(late[i]>0)out.lateFrames++;
    if(work[i]>=35||(dt[i]>2.5*med&&dt[i]>33.4))out.stallFrames.push(i);}
  out.late=out.lateFrames>0;out.stall=out.stallFrames.length>0;return out;};

// late episodes: runs of consecutive late frames (how often a tile came late, and for how long at worst)
F.lateEpisodes=function(r){const late=r.t.late,dt=r.t.dt;let n=0,cur=0,longest=0;
  for(let i=0;i<late.length;i++){if(late[i]>0){if(!cur)n++;cur+=dt[i];if(cur>longest)longest=cur;}else cur=0;}
  return {episodes:n,longestMs:Math.round(longest*10)/10};};
// R1 counters of a run (reader.js S.r1; null for results of the R0 reader): what the prefetch ring requested and wasted,
// and per streaming stage the number of work units, the largest one and how many exceeded the frame budget
F.r1=function(s){const x=s.r1;if(!x)return null;const u=x.units||{},o={ring:s.ring,sms:s.sms,fadeMs:s.fadeMs||0,wantIssued:x.wantIssued,ringIssued:x.ringIssued,
    wantBytes:x.wantBytes,ringBytes:x.ringBytes,ringCancels:x.ringCancels,ringEvictedUnshown:x.ringEvictedUnshown,teleports:x.teleports,
    boostFrames:x.boostFrames,c3Issued:x.c3Issued,c3Bytes:x.c3Bytes,texWaitMs:x.texWaitMs==null?null:Math.round(x.texWaitMs),warmRate:x.warmRate==null?null:Math.round(x.warmRate),fades:x.fades,fadeSnaps:x.fadeSnaps,fadeShaderMiss:x.fadeShaderMiss,texWaits:x.texWaits,units:{}};
  for(const k of Object.keys(u))o.units[k]={n:u[k].n,max:Math.round(u[k].max*100)/100,over:u[k].over,mean:u[k].n?Math.round(u[k].ms/u[k].n*1000)/1000:0};
  return o;};
// REVIEW 8.4 acceptance, streaming run against the oracle run on the same path in the same session. R1: pop.maxPct of a
// run with the fade on is the per-frame change (reader.js flyPopFade), hardMaxPct the old-set-against-new-set change;
// gated = the paths R1 is accepted on (street, up to 30 m/s; the rest is reported); pass84 = pass and the pop line
// (null when the run recorded no pop data).
F.analyse=function(o,s){const od=F.stats(o.t.dt),sd=F.stats(s.t.dt),ow=F.stats(o.t.work),sw=F.stats(s.t.work),
  ss=F.stats(s.t.sw.map(function(v,i){return v+(s.t.sin?s.t.sin[i]:0);})),fl=F.flags(s),of=F.flags(o);
  let over=0;for(const v of s.t.dt)if(v>od.max+16)over++;
  const lateFrac=s.t.dt.length?fl.lateFrames/s.t.dt.length:0,fast=s.speed>30.5;
  const pop=s.pop||{},opop=o.pop||{};
  const a={path:s.path,speed:s.speed,fixes:s.fixes,frames:sd.n,
    dt:{oracle:od,stream:sd},work:{oracle:ow,stream:sw},streamWork:ss,
    p99:{delta:Math.round((sd.p99-od.p99)*100)/100,pass:sd.p99<=od.p99+2},
    worst:{limit:Math.round((od.max+16)*100)/100,framesOver:over,pass:over===0},
    mainWork:{p99:ss.p99,pass:ss.p99<=2},
    late:{frames:fl.lateFrames,frac:Math.round(lateFrac*1e5)/1e5,oracleFrames:of.lateFrames,pass:fast?lateFrac<=0.005:fl.lateFrames===0},
    pop:{swaps:pop.n||0,maxPct:pop.maxPct==null?null:pop.maxPct,oracleMaxPct:opop.maxPct==null?null:opop.maxPct,fadeMs:s.fadeMs||0,
      pass:pop.n?(pop.maxPct<=0.5&&(s.fadeMs||0)>=250):null},
    flags:{stall:over>0||fl.stall,late:fl.late}};
  const le=F.lateEpisodes(s);a.late.episodes=le.episodes;a.late.longestMs=le.longestMs;
  a.mainWork.outsideP99=F.stats(s.t.sw).p99;a.mainWork.insideP99=s.t.sin?F.stats(s.t.sin).p99:null;a.mainWork.max=ss.max;
  a.pop.hardMaxPct=pop.hardMaxPct==null?(pop.fade?null:a.pop.maxPct):pop.hardMaxPct;a.pop.perFrame=!!pop.fade;a.pop.over05=pop.over05==null?null:pop.over05;
  a.r1=F.r1(s);a.gated=s.path==='street'&&s.speed<=30.5;
  a.pass=a.p99.pass&&a.worst.pass&&a.mainWork.pass&&a.late.pass;a.pass84=a.pop.pass==null?null:a.pass&&a.pop.pass;return a;};

if(typeof module==='object'&&module.exports)module.exports=F;else G.O3E_FLY=F;
})(typeof window!=='undefined'?window:globalThis);
