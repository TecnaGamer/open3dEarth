// LOCAL-MEASURED. Layout-0 oracle, same object and table validation as r2_blob_dump.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {homedir} from 'node:os';
import {brotliDecompressSync} from 'node:zlib';
import {tile,loadTables} from '../../../../compiler/instr/js/tile_worker.mjs';
import {readO3I} from '../../../../compiler/instr/js/o3i_read.mjs';
import {hgrdDecode} from '../../../../compiler/instr/js/geom_l0.mjs';
import {checkHold} from '../../../../compiler/instr/js/bench_kernels.mjs';

const site=process.argv[2] || (process.env.O3E_DATA_ROOT || homedir()+'/open3dearth-data')+'/instr5/site';
const build='5b04c17b6c86582b', dir=site+'/tiles/fellspoint/'+build+'/';
const index=JSON.parse(read(dir+'index.json')), lib=JSON.parse(read(dir+'materials.json'));
assert.equal(index.build,build);
assert.equal(index.nodes.length,33);
assert.equal(new Set(index.nodes.map(n=>n.id)).size,33);
await loadTables(read(site+'/'+index.objects.tables),index.objects.tables_sha256);
const levels=[0,0,0], classes=[0,0,0], used=new Set(), l2=[], steps={}, extents={};
let bytes=0, total=0, groups=0, pairs=0, promotion=0, large=0, largest=0;
for(const {obj,id,lvl,fac} of index.nodes){
  checkHold();
  assert.equal(+id.split('_')[0],lvl);
  const b=brotliDecompressSync(read(dir+obj.file),{maxOutputLength:64<<20});
  const [out]=await tile({type:'tile',id,root:obj.root,facOrigin:fac?.origin,
    buf:b.buffer.slice(b.byteOffset,b.byteOffset+b.length),quant:true,half:true});
  const file=await readO3I(b,new Set(['FACD','BSHL','FMAT','GEO2','GMAT','HGRD']),obj.root);
  const grid=file.chunks.find(c=>c.type==='HGRD'), geo=out.geo?.meshes??[];
  const split=geo.length-(grid?hgrdDecode(grid.payload).length:0);
  const names=new Set(), byClass=[], parts=[geo.slice(0,split),geo.slice(split),out.fac?.meshes??[]];
  for(const [k,draws] of parts.entries()){
    const mats=new Map(), key=lvl+'/'+k, lo=[Infinity,Infinity,Infinity], hi=lo.map(v=>-v);
    for(const m of draws){
      levels[lvl]++; classes[k]++; used.add(m.material);
      total+=m.bytes;
      if(lvl===2) bytes+=m.bytes;
      const formats=mats.get(m.material)??new Map();
      assert(!formats.has(!!m.uvHalf),id+' duplicate '+m.material);
      formats.set(!!m.uvHalf,m);
      mats.set(m.material,formats);
      steps[lvl]=Math.max(steps[lvl]||0,m.step*1000);
      for(let i=0;i<m.pos.length;i+=4)for(let a=0;a<3;a++){
        const v=m.lo[a]+m.pos[i+a]*m.step;
        lo[a]=Math.min(lo[a],v); hi[a]=Math.max(hi[a],v);
      }
    }
    if(draws.length)extents[key]=Math.max(extents[key]||0,...hi.map((v,a)=>v-lo[a]));
    byClass.push(mats.size);
    for(const [name,f] of mats){
      assert(!names.has(name),id+' shared '+name);
      names.add(name);
      if(f.size===2){
        assert.equal(lvl,2); assert.equal(k,2);
        assert(f.get(false).uv instanceof Float32Array && f.get(true).uv instanceof Uint16Array);
        pairs++; promotion+=f.get(true).uv.length*2;
      }
      const meshes=[...f.values()], nv=meshes.reduce((n,m)=>n+m.pos.length/4,0);
      if(nv>65535){large++;assert(meshes.some(m=>m.index.BYTES_PER_ELEMENT===4));}
      largest=Math.max(largest,nv);
    }
  }
  if(lvl===2){
    groups+=names.size;
    l2.push([geo.length+parts[2].length,names.size,byClass[2],byClass[0]]);
  }
}
const median=l2[0].map((_,i)=>l2.map(t=>t[i]).sort((a,b)=>a-b)[12]);
const flagsFor=names=>['alpha_test','transparent','overlay','under','double'].map(k=>[...names].filter(n=>lib[n][k]).length);
const draws=levels.reduce((a,b)=>a+b), increase='+'+(100*promotion/bytes).toFixed(2)+'%';
const result={tiles:index.nodes.length,l2:l2.length,draws,levels,classes,groups,pairs,median,
  max:[0,1].map(i=>Math.max(...l2.map(t=>t[i]))),materials:used.size,usedFlags:flagsFor(used),library:Object.keys(lib).length,libraryFlags:flagsFor(Object.keys(lib)),total,bytes,promotion,increase,large,largest};
console.log('LOCAL-MEASURED',JSON.stringify(result),{steps_mm:steps,extents_m:extents});
assert.deepEqual(result,{tiles:33,l2:25,draws:2251,levels:[26,36,2189],classes:[443,18,1790],
  groups:1319,pairs:870,median:[99,59,42,15],max:[135,81],materials:205,usedFlags:[0,0,6,9,11],library:208,libraryFlags:[0,0,6,11,14],
  total:80507314,bytes:75453872,promotion:5339168,increase:'+7.08%',large:6,largest:77051});
assert(extents['2/2']<=160.1 && extents['2/2']*1000/65535<=2.443);
assert.deepEqual(Object.values(steps).map(v=>+v.toFixed(3)),[6.113,5.952,2.439]);
const unions={'0/0':400.612,'0/1':368.001,'1/0':390.388,'2/0':156.557,'2/2':160.084};
assert.deepEqual(Object.fromEntries(Object.entries(extents).map(([k,v])=>[k,+v.toFixed(3)])),unions);
const unionSteps=Object.keys(unions).map(k=>+(extents[k]*1000/65535).toFixed(3));
assert.deepEqual(unionSteps,[6.113,5.615,5.957,2.389,2.443]);
assert.equal(+extents['2/2'].toFixed(1),160.1);
console.log('LOCAL-MEASURED union steps mm',unionSteps);
