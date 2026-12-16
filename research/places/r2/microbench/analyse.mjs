// R2-3d: summarise microbench result JSON(s) into a markdown table set.
// usage: node analyse.mjs <out.md> <mb_run1.json> [mb_run2.json ...]
import fs from 'node:fs';
const [outMd,...files]=process.argv.slice(2);
const runs=files.map(f=>({f:f.split(/[\\/]/).pop(),...JSON.parse(fs.readFileSync(f,'utf8'))}));
const q=(a,p)=>{const s=[...a].sort((x,y)=>x-y);return s[Math.min(s.length-1,Math.max(0,Math.ceil(p*s.length)-1))];};
const st=a=>a&&a.length?{n:a.length,med:q(a,0.5),p95:q(a,0.95),max:Math.max(...a)}:null;
const f2=x=>x==null?'-':(x>=10?x.toFixed(1):x.toFixed(2));
const fs3=s=>s?`${f2(s.med)} / ${f2(s.p95)} / ${f2(s.max)}`:'-';
const L=[];const P=s=>L.push(s);
const M=runs[0].meta;
P(`# R2-3d WebGL2 upload microbenchmark: results`);P('');
P(`LOCAL-MEASURED on the Windows PC (Ryzen 5 3600, RTX 3060, Windows 11), headless Chrome for Testing ${(M.ua.match(/Chrome\/([\d.]+)/)||[])[1]}, `+
  `renderer \`${M.renderer}\` (hardware, not SwiftShader), crossOriginIsolated=${M.crossOriginIsolated}, performance.now resolution ${M.nowResMs.toFixed(3)} ms. `+
  `Single machine. ${runs.length} browser sessions (${runs.map(r=>`${r.f}: seed ${r.meta.seed}, ${r.meta.rounds} rounds + ${r.meta.warm} warm-up, ${r.meta.wallS.toFixed(0)} s`).join('; ')}). `+
  `Each cell is sampled once per round, cells shuffled per round (interleaved). Cells start from an idle pipeline. Values are median / p95 / max in ms.`);P('');
P('Columns: **ret** = main-thread ms of the upload + VAO + first draw calls (what the frame loop pays). **rp** = t0 to the return of a 1 px readPixels, i.e. until the GPU process and the GPU are done (the readPixels round trip from idle is in `null/sync`). **gap** = rp median minus ret median. gl.finish() did NOT block in this Chrome (fin ~= ret in every cell), so rp is the GPU-done time.');P('');
function rows(filter,cols){const names=Object.keys(runs[0].cells).filter(filter);
  P('| cell | MB | '+cols.map(c=>c[0]).join(' | ')+' |');P('|'+'---|'.repeat(cols.length+2));
  for(const n of names){const c0=runs[0].cells[n];
    for(const r of runs){const c=r.cells[n];if(!c)continue;const S=k=>st(c.s[k]);
      P(`| ${n}${runs.length>1?' ('+r.meta.tag+')':''} | ${(c0.bytes/1e6).toFixed(2)} | `+cols.map(([,fn])=>fn(S,c)).join(' | ')+' |');}}
  P('');}
const C={ret:['ret',S=>fs3(S('ret'))],up:['up',S=>fs3(S('up'))],vao:['vao',S=>fs3(S('vao'))],draw:['draw',S=>fs3(S('draw'))],rp:['rp',S=>fs3(S('rp'))],
  gap:['gap (rp-ret, med)',S=>f2(S('rp').med-S('ret').med)],rd:['warm redraw ret',S=>fs3(S('rd'))],rdfin:['warm redraw rp',S=>fs3(S('rdfin'))],
  maxcall:['max single call',S=>fs3(S('maxcall'))],calls:['calls',(S,c)=>c.s.calls?c.s.calls[0]:'-'],tilemax:['max per tile/tex (ret)',S=>fs3(S('tilemax'))],
  prep:['createImageBitmap await',S=>fs3(S('prep'))],mspmb:['ret ms/MB (med)',(S,c)=>c.bytes?f2(S('ret').med/(c.bytes/1e6)):'-'],
  rpmb:['rp ms/MB (med)',(S,c)=>c.bytes?f2(S('rp').med/(c.bytes/1e6)):'-'],mip:['generateMipmap',S=>fs3(S('vao'))]};
P('## 0. Sync floor');rows(n=>n.startsWith('null'),[C.rp]);
P('## 1-3. Single buffer: fresh bufferData vs pooled bufferSubData, usage hints, with and without a first draw');
rows(n=>n.startsWith('buf/'),[C.up,C.ret,C.mspmb,C.rp,C.gap,C.rpmb,C.rdfin]);
P('## 4. VAO creation + first draw vs count (1000-vertex q16 geometries; buffers already resident and drawn once)');
rows(n=>n.startsWith('vao/'),[C.vao,C.draw,C.ret,C.rp,C.rd,C.rdfin]);
P('## 5. Index buffer upload (same bytes, Uint16 vs Uint32) + first drawElements');
rows(n=>n.startsWith('idx/'),[C.up,C.ret,C.rp,C.gap,C.rdfin]);
P(`## 6. Simulated L2 tile (${M.tile.meshes} meshes, ${(M.tile.bytes_q16/1e6).toFixed(2)} MB in q16, ${M.tile.buffers_sep} buffers when separate; ${M.tile.totalNv} vertices)`);
P('Variants: sep = one bufferData per attribute and index (430 calls); chunk = 20 chunks x (vertex blob + index blob) (40 calls); giant = 1 vertex + 1 index bufferData (WebGL forbids one buffer for both); pool2/pool40/pool256 = bufferSubData into preallocated DYNAMIC pools as 2 calls / 40 calls / <=256 KiB pieces. Formats: q16 = reader today (pos u16x4, nrm i8x4n, uv half2, 16 B/v); q20 = uv float; pf20 = pos float3; f32 = all float (32 B/v); h3 = pos float3 + nrm half3 (6 B, not 4-aligned) + uv half2. 98 VAOs and 98 drawElements in every variant.');P('');
rows(n=>n.startsWith('tile/')&&!n.includes('burst'),[C.calls,C.up,C.vao,C.draw,C.ret,C.maxcall,C.rp,C.gap,C.rd,C.rdfin]);
P('## 6b. Back-to-back bursts (N tiles or textures issued with no sync in between)');
rows(n=>n.includes('burst'),[C.ret,C.tilemax,C.rp,C.gap,C.rdfin]);
P('## 7. Textures 1024x1024');
P('rgba = texImage2D RGBA8 from Uint8Array, no mips; rgba_mip = same + generateMipmap; store_mip = texStorage2D(11) + texSubImage2D + generateMipmap; bmp_* = the same from an ImageBitmap decoded from a JPEG blob (reader path: createImageBitmap flipY, then texStorage2D + texSubImage2D + generateMipmap = bmp_store_mip); dxt1/dxt5 = texStorage2D + compressedTexSubImage2D of all 11 levels (S3TC). The "generateMipmap" column is the main-thread time of that call.');P('');
rows(n=>n.startsWith('tex/')&&!n.includes('burst'),[C.up,C.mip,C.ret,C.rp,C.gap,C.rdfin,C.prep]);
fs.writeFileSync(outMd,L.join('\n')+'\n');console.log('wrote '+outMd+' ('+L.length+' lines)');
