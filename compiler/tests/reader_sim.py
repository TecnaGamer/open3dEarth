"""Adapt the R1 virtual network to sealed releases, including its pair subprocesses."""
from pathlib import Path

SIM = Path(__file__).resolve().parents[2] / "research/places/r1/tools/sim.cjs"


def simulation():
    src = SIM.read_text()
    # The same 16-byte placeholder body goes to each simulated worker. Model
    # distinct roots and store names and record logical requests in both eras.
    src = src.replace("// mesh descriptors", """
const glue=require(path.join(REPO,'compiler/instr/js/core_glue.mjs'));
const sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const hashes={}, urls={};
const zero=sha('');
INDEX.axes='glTF (x, y, z) = (east, up, -north) metres, level frame';
INDEX.manifest={version:1,frame:'sha256:'+zero,crs_epsg:6347,cell_m:[2048,512,128],
  materials_sha256:sha(JSON.stringify(LIB)),daylight_sha256:zero,store_plan_sha256:null};
const files=Object.fromEntries(['core_glue.mjs','core_worker.mjs','tile_worker.mjs',
  'o3e_reader.wasm','facade_tables.json'].map(name=>['instr/'+name,zero]));
Object.assign(INDEX.objects,{encoding:'br',dir:'o',files,tables_sha256:zero});
for(const n of INDEX.nodes){
  const [l,x,y]=n.id.split('_').map(Number),cell=INDEX.manifest.cell_m[l];
  for(const p of [n.geo,n.fac])if(p)p.origin=[x*cell,y*cell,0];
  const root=sha(n.id),digest=sha(root);
  hashes[root]=n.id;
  urls['objects/'+digest.slice(0,2)+'/'+digest+'.o3i.br']=n.obj.file;
  Object.assign(n.obj,{root,sha256:digest,raw:16});
}
const manifest_sha256=sha(glue.canonicalManifest(INDEX));
INDEX.build=manifest_sha256.slice(0,16);
// Model the already parsed result at the same boundary as the R1 mock
// worker. One draw per chunk preserves its per-mesh service and byte costs.
// Real wasm, transfer and validation are exercised in test_reader2_chunks.
const parsed=new WeakMap();
globalThis.simGlue={...glue,compileReader:async()=>({module:true,tables:true}),
  readBlob:blob=>parsed.get(blob)};
function blobMsg(id,jobId){
  const {fac,geo}=tileMsg(id,jobId),chunks=[],draws=[],names=[];
  let bytes=0;
  for(const [part,cls] of [[fac,2],[geo,0]])for(const d of part?.meshes??[]){
    const nv=d.pos.length/4,ni=d.index.length;
    chunks.push({firstDraw:draws.length,nDraws:1,fmt:7,is:4,nv,ni,bytes:d.bytes,
      posOff:bytes,nrmOff:bytes+8*nv,uvOff:bytes+12*nv,idxOff:bytes+16*nv});
    draws.push({class:cls,material:names.length,lo:d.lo,step:d.step,idxStart:0,idxCount:ni,
      qmin:[0,0,0],qmax:[0,0,0],rad2x4:0});
    names.push(d.material);
    bytes+=d.bytes;
  }
  const blob=new ArrayBuffer(bytes);
  parsed.set(blob,{chunks,draws,names,header:{layout:0,level:byIdx[id].lvl,flags:fac?5:1,
    chunkLimit:524288,nChunks:chunks.length,nDraws:draws.length,nOversize:0}});
  return {type:'tile',id:jobId,stats:{},layout:0,blob};
}
// Real SHA, resolved on this turn so the virtual clock never outruns WebCrypto.
globalThis.crypto.subtle.digest=async (name,b)=>Uint8Array.from(require('node:crypto').createHash(name).update(Buffer.from(b)).digest()).buffer;
// mesh descriptors""")
    src = src.replace("json={build:'sim'}", "json={build:INDEX.build,manifest_sha256}")
    src = src.replace("const rec={url:url,t:T", """url=urls[url]||url.replace('tiles/fellspoint/'+INDEX.build+'/','');
    const rec={url,t:T""")
    src = src.replace("if(m.type==='init'){at", "if(m.type==='init'){w.core=!!m.core;at")
    src = src.replace("data:{type:'ready'}",
                      "data:{type:'ready',frame:m.frame,core:w.core,tablesSha256:m.tablesSha256}")
    src = src.replace("byIdx[m.root]", "byIdx[hashes[m.root]]").replace(
        "tileMsg(m.root,", "(w.core?blobMsg:tileMsg)(hashes[m.root],")
    # The vm has no module loader. Historical readers keep their original
    # unavailable-import behavior. Only the live reader uses the mock core.
    src = src.replace("vm.runInThisContext(src,", """vm.runInThisContext(src.replace(
    "const glue=await import('./instr/core_glue.mjs');","const glue=simGlue;").replace(
    "glue=await import('./instr/core_glue.mjs');","glue=simGlue;"),""")
    # Node spawnSync pipes can be unavailable in a restricted local sandbox.
    # Pair drivers run from a private TemporaryDirectory, one child at a time.
    src = src.replace("const r=cp.spawnSync", """const file=path.join(__dirname,mode+'.json');
    const fd=fs.openSync(file,'wx');
    const r=cp.spawnSync""").replace("{encoding:'utf8',maxBuffer:1<<28});", """
      {stdio:['ignore',fd,'inherit']});
    fs.closeSync(fd);
    if(r.error)throw r.error;
    r.stdout=fs.readFileSync(file,'utf8');r.stderr='';""")
    return src
