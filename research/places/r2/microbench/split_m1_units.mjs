// R2-3d side analysis: split the R2-3 M1 (prof=1) warm-unit time into wrapped GL time and everything else.
// Profiler row ABI (reader.js installProfile): stage, frame, tile, level, ms, meshes, chunks, nBuf, bytes, bufMs, nVao,
// nAttrPtr, nDraw, drawMs, nTex, texMs, mipMs, nDel. "GL" here = bufMs + drawMs + texMs + mipMs (the timed wrappers);
// createVertexArray / vertexAttribPointer are counted but not timed, so they fall into "nonGL" (the microbench bounds
// them at ~1.5 us per VAO with 3 attributes).
// usage: node split_m1_units.mjs r2m1_street13.9_stream_core.json [more.json ...]
import fs from 'node:fs';
const q=(a,p)=>{const s=[...a].sort((x,y)=>x-y);return s[Math.min(s.length-1,Math.ceil(p*s.length)-1)];};
for(const f of process.argv.slice(2)){const r=JSON.parse(fs.readFileSync(f,'utf8'));const U=r.prof.units.filter(x=>x[0]==='warm');
  const gl=x=>x[9]+x[13]+x[15]+x[16];const T={};
  for(const x of U){if(x[3]!==2)continue;const t=T[x[2]]||(T[x[2]]={ms:0,gl:0,me:0,by:0});t.ms+=x[4];t.gl+=gl(x);t.me+=x[5];t.by+=x[8];}
  const v=Object.values(T),small=U.filter(x=>x[4]<=5),big=U.filter(x=>x[4]>5),S=(a,fn)=>a.reduce((s,x)=>s+fn(x),0);
  const tex=r.prof.units.filter(x=>x[0]==='tex');
  console.log(f.split(/[\\/]/).pop(),JSON.stringify({
    warm:{units:U.length,ms:+S(U,x=>x[4]).toFixed(1),glMs:+S(U,gl).toFixed(1)},
    L2:{tiles:v.length,warmMsP50:q(v.map(t=>t.ms),.5),glMsP50:+q(v.map(t=>t.gl),.5).toFixed(2),nonGlMsP50:+q(v.map(t=>t.ms-t.gl),.5).toFixed(2),
      meshesP50:q(v.map(t=>t.me),.5),mbP50:+(q(v.map(t=>t.by),.5)/1e6).toFixed(2)},
    unitsLe5ms:{nonGlUsPerMesh:+(1000*S(small,x=>x[4]-gl(x))/S(small,x=>x[5])).toFixed(1),glUsPerMesh:+(1000*S(small,gl)/S(small,x=>x[5])).toFixed(1)},
    unitsGt5ms:{n:big.length,ms:+S(big,x=>x[4]).toFixed(1),glMs:+S(big,gl).toFixed(1)},
    tex:{units:tex.length,ms:+S(tex,x=>x[4]).toFixed(1),texMs:+S(tex,x=>x[15]).toFixed(1),nTex:S(tex,x=>x[14])}}));}
