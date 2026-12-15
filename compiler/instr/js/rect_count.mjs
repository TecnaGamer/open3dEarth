// Run from the repo root. Only repository JS is imported as code.
import { readFileSync, existsSync } from "node:fs";
import { brotliDecompressSync } from "node:zlib";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";
import { readO3I } from "./o3i_read.mjs";
import { checkHold } from "./bench_kernels.mjs";

function dist(p,a,b) {
  return (p[a]-p[b])**2 + (p[a+1]-p[b+1])**2 + (p[a+2]-p[b+2])**2;
}

// Two right triangles with the same hypotenuse and antipodal third
// corners. Consume each triangle once, within one building and material.
export function paired({P:p,T:t}) {
  const pending = new Map();
  let count = 0;
  const key = i => [p[i],p[i+1],p[i+2]].map(x=>Math.round(x*1e7)).join(",");
  for (let i=0; i<t.length; i+=3) {
    let a=t[i]*3,b=t[i+1]*3,c=t[i+2]*3;
    const ab=dist(p,a,b), bc=dist(p,b,c), ca=dist(p,c,a);
    if (bc>ab && bc>ca) [a,b,c]=[b,c,a];
    else if (ca>ab) [a,b,c]=[c,a,b];
    const u=dist(p,a,c), v=dist(p,b,c);
    if (Math.min(u,v)<1e-16 || Math.abs(dist(p,a,b)-u-v)>2e-7*Math.sqrt(u*v)) continue;
    const opposite = d => Math.abs(p[a]+p[b]-p[c]-p[d])<1e-7 &&
      Math.abs(p[a+1]+p[b+1]-p[c+1]-p[d+1])<1e-7 &&
      Math.abs(p[a+2]+p[b+2]-p[c+2]-p[d+2])<1e-7;
    // Common fan, shared indices and reverse diagonal winding.
    if (i+5<t.length && t[i+3]*3===b && t[i+4]*3===a && opposite(t[i+5]*3)) {
      count+=2; i+=3; continue;
    }
    const k=key(a)+"|"+key(b), other=pending.get(key(b)+"|"+key(a));
    const j=other ? other.findIndex(opposite) : -1;
    if (j>=0) { other.splice(j,1); count+=2; }
    else if (pending.has(k)) pending.get(k).push(c);
    else pending.set(k,[c]);
  }
  return count;
}

function stats() { return {triangles:0, rectangles:0, boxes:0, elements:0, shapes:new Map()}; }
function summary({shapes,...s}) {
  const top20=[...shapes.values()].sort((a,b)=>b-a).slice(0,20).reduce((a,b)=>a+b,0);
  return {...s, distinct:shapes.size, top20, coverage:top20/s.elements,
    rectangleShare:s.rectangles/s.triangles, boxShare:s.boxes/s.triangles};
}

async function main() {
  const root="/home/tecnagamer/open3dearth-data/instr5/site";
  const base=root+"/tiles/fellspoint/540246d32cfcee29/";
  checkHold();
  const index=JSON.parse(readFileSync(base+"index.json"));
  const nodes=index.nodes.filter(n=>n.fac);
  if (index.objects.format!==2 || nodes.length!==24 || new Set(nodes.map(n=>n.obj.file)).size!==24)
    throw Error("expected 24 format-2 facade objects");
  const raw=readFileSync(root+"/"+index.objects.tables);
  if (createHash("sha256").update(raw).digest("hex")!==index.objects.tables_sha256) throw Error("tables");
  const tables=JSON.parse(raw);
  // Expose private prototypes in memory, leaving both modules untouched on disk.
  const source=name=>readFileSync(new URL(name,import.meta.url),"utf8");
  const url=s=>"data:text/javascript;base64,"+Buffer.from(s).toString("base64");
  const exp=url(source("facade_expand.mjs")+"\nexport {Builder,Out};");
  const {Builder,Out}=await import(exp);
  const {expandTile}=await import(url(source("o3i_facade.mjs").replace("./facade_expand.mjs",exp)));
  const total=stats(), tiles=[];
  let tile;
  const emit=Builder.prototype.emit, box=Out.prototype.box;
  Builder.prototype.emit=function(seg,e,wt) {
    const dims=[e.u[1]-e.u[0],e.v[1]-e.v[0],e.depth??0];
    if (!dims.every(Number.isFinite)) throw Error("dimensions");
    const key=dims.map(x=>Math.round(x*1e6)).join(",");
    for (const s of [tile,total]) {
      s.elements++;
      s.shapes.set(key,(s.shapes.get(key)||0)+1);
    }
    return emit.call(this,seg,e,wt);
  };
  Out.prototype.box=function(mat,seg,u,U,v,V,w,W,faces="ftblr",uv) {
    if (/[^ftblr]/.test(faces)) throw Error("unknown box face");
    if (U!==u && V!==v && W!==w) tile.boxes+=2*new Set(faces).size;
    return box.call(this,mat,seg,u,U,v,V,w,W,faces,uv);
  };
  for (const {obj} of nodes) {
    checkHold();
    if (existsSync(root+"/HOLD")) throw Error("HOLD");
    tile=stats();
    const bytes=brotliDecompressSync(readFileSync(base+obj.file));
    const f=await readO3I(new Uint8Array(bytes),new Set(["FACD","BSHL","FMAT","GEO2","GMAT","HGRD"]),obj.root);
    const by=Object.fromEntries(f.chunks.map(e=>[e.type,e.payload]));
    for (const b of expandTile(by.FACD,by.BSHL,by.FMAT,tables))
      for (const mesh of b.mats.values()) {
        tile.triangles+=mesh.T.length/3;
        tile.rectangles+=paired(mesh);
      }
    for (const k of ["triangles","rectangles","boxes"]) total[k]+=tile[k];
    tiles.push({file:obj.file,...summary(tile)});
  }
  const all=summary(total);
  console.log(JSON.stringify({tiles,all,optionC:all.rectangleShare>=.8,templates:all.coverage>=.5}));
}
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) await main();
