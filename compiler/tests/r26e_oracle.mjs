// JS-only reference. Expand once for building boundaries and separately for
// the unchanged reader_hook f32 arrays. Follow the JS quantiser's triangle
// ordinals, never infer an owner from a welded vertex or the Rust runs.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {expandTile} from "../instr/js/o3i_facade.mjs";
import {facadeMeshes} from "../instr/js/reader_hook.mjs";

const source=readFileSync(new URL("../instr/js/facade_quant.mjs",import.meta.url),"utf8");
const hook="const q = part(";
assert.equal(source.split(hook).length,2);
const {quantise}=await import("data:text/javascript;base64,"+Buffer.from(
  source.replace(hook,"opts.observe(m.material,tris,h); "+hook)).toString("base64"));

export function oracle(args,tables,origin){
  const owners=new Map(),draws=[];
  const buildings=expandTile(...args,tables);
  for(const [i,b] of buildings.entries())for(const [name,d] of b.mats){
    if(!d.nv)continue;
    if(!owners.has(name))owners.set(name,[]);
    const rows=owners.get(name);
    for(let j=0;j<d.T.length;j+=3)rows.push(i);
  }
  const {meshes,triangles}=facadeMeshes(...args,tables,origin);
  quantise(meshes,{observe(name,tris,half){
    const source=owners.get(name);
    draws.push({name,src:draws.length,fmt:half?7:3,rows:tris.map(t=>source[t])});
  }});
  assert.equal(draws.reduce((n,d)=>n+d.rows.length,0),triangles);
  return draws.sort((a,b)=>a.fmt-b.fmt||a.src-b.src);
}
