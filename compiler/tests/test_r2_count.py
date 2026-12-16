"""LOCAL-MEASURED oracle with corrupt inputs and source substitutions."""
import json
import subprocess
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "research/places/r2/tools/count_draws.mjs"


def test_counts(tmp_path):
    # Reuse decoded objects, never mutate them. Run the production body for each
    # fault, including both input guards whose removal leaves clean counts intact.
    source = TOOL.read_text().replace("../../../../compiler/", (TOOL.parents[4] / "compiler").as_uri() + "/")
    imports, body = source.split("const site=", 1)
    body = "const site=" + body
    body = body.replace("await loadTables(", "await tables(").replace("await tile(", "await cachedTile(")
    body = body.replace("await readO3I(", "await cachedFile(")
    body = body.replace("brotliDecompressSync(read(dir+obj.file),{maxOutputLength:64<<20})", "decoded(dir+obj.file)")
    body = body.replace("assert.equal(index.build", "input(index,lib);assert.equal(index.build")
    body = body.replace("for(const [k,draws]", "inject(parts);for(const [k,draws]")
    script = imports + "const body=" + json.dumps(body) + ";\n" + r"""
const memo=fn=>{
  const cache=new Map();
  return (...args)=>{
    const key=args[0].id??args[2]??args[1];
    if(!cache.has(key))cache.set(key,fn(...args));
    return cache.get(key);
  };
};
const cachedTile=memo(tile),cachedFile=memo(readO3I),tables=memo(loadTables);
const objects=new Map();
function decoded(path){
  if(!objects.has(path))objects.set(path,brotliDecompressSync(read(path),{maxOutputLength:64<<20}));
  return objects.get(path);
}
const run=async(code=body,input=()=>{},inject=()=>{})=>{
  await eval('(async()=>{'+code+'})()');
};
let unused;await run(body+"\n unused=Object.keys(lib).find(k=>!used.has(k));");
for(const [a,b] of [
  ['[12]','[11]'],['if(lvl===2) bytes','if(lvl>=1) bytes'],['pairs++;',''],
  ['uv.length*2','uv.length*4'],['v-lo[a]','(v-lo[a])*0.5'],
  ['geo.slice(0,split),geo.slice(split)','geo,[]'],['byClass[2],byClass[0]','byClass[0],byClass[2]'],
  ['BYTES_PER_ELEMENT===4','BYTES_PER_ELEMENT===2'],['v-lo[a]','(v-lo[a])*0.9995']
]){
  assert.equal(body.split(a).length,2,a);
  await assert.rejects(run(body.replace(a,b)),{name:'AssertionError'},a);
}
for(const input of [
  (i,l)=>l.o3e_v_asphalt.double=true,
  (i,l)=>l[unused].under=!l[unused].under,
  i=>i.nodes.pop(),i=>i.nodes[1].id=i.nodes[0].id,i=>i.build='wrong'
])await assert.rejects(run(body,input),{name:'AssertionError'});
for(const [inject,why] of [
  (p=>{if(p[2].length)p[2]=p[2].concat(p[2][0]);}),
  (p=>{if(p[0].length&&p[2].length)p[0]=[{...p[0][0],material:p[2][0].material}];}),
  (p=>{p[2]=p[2].map(m=>({...m,uvHalf:true}));})
].map((fn,i)=>[fn,i===1?/ shared /:/ duplicate /])){
  const requireGuard=code=>assert.rejects(run(code,undefined,inject),why);
  await requireGuard(body);
  const guard=why.test(' shared ')?'assert(!names.has(name),':'assert(!formats.has(!!m.uvHalf),';
  assert.equal(body.split(guard).length,2);
  await assert.rejects(requireGuard(body.replace(guard,'assert(true,')),{name:'AssertionError'});

}
"""
    path = tmp_path / "counts.mjs"
    path.write_text(script)
    result = subprocess.run(["node", path], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-2000:]
    assert '"increase":"+7.08%"' in result.stdout
