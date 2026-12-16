"""DEDUCED. R2-4-pre only. Create a fresh local site and detach its reader symlink."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
READER = HERE.parents[3] / "compiler/web/static/reader.js"
SHA = "f9124e06622f0c1910929b7a23bf211baa84990cf54fc27b2082af19ea03b8c0"

FLAGS = """
const arm=Q.get('probe');
if(arm!==null && (!['P0','P1a','P1b','P2','P3','P4'].includes(arm) ||
    !CORE || !PROF || SMS || FADE_MS || WARM_N!==96 || WARM_ISO || WARM_MB!==4 ||
    S.fix.join(',')!=='1,2,10,14'))throw Error('probe needs core=1&fix=10,14&prof=1 and defaults');
const grouped=arm && arm!=='P0' && arm!=='P4', upload=arm==='P3'||arm==='P4';
const shownOnce=new WeakSet();
let shared;
const cheap=upload&&new THREE.ShaderMaterial({
    vertexShader:'varying vec3 v; void main(){v=normal+vec3(uv,0.);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'varying vec3 v; void main(){gl_FragColor=vec4(v,1.);}'});
function probeWarm(sel){
  if(!upload)return scissorRender(Lk.scene);
  const scene=Lk.scene,old=scene.overrideMaterial,saved=[];
  try{
    scene.overrideMaterial=cheap;
    for(const x of sel){
      const g=x.geometry,r=g.drawRange;
      saved.push([x,x.material,r.start,r.count]);
      x.material=cheap; // collapse r147's material-array render list too
      g.setDrawRange(r.start,3);
    }
    scissorRender(scene);
  }finally{
    scene.overrideMaterial=old;
    for(const [x,m,start,count] of saved){x.material=m;x.geometry.setDrawRange(start,count);}
  }
}
function probeShow(start,h,renderStart){
  const end=performance.now(),first=[];
  for(const n of curShowList())if(n.obj?.visible&&!shownOnce.has(n.obj)){
    shownOnce.add(n.obj);first.push([n.id,n.lvl,n.loads]);
  }
  S.prof.main.push([frameNo,end-start-h,end-renderStart,first,fly?.phase,renderer.info.render.calls,renderer.info.render.triangles]);
}
"""

GROUPS = """
  if(grouped)for(let i=0;i<c.nDraws;i+=24){
    const ds=draws.slice(c.firstDraw+i,c.firstDraw+Math.min(i+24,c.nDraws)),d=ds[0];
    const g=new THREE.BufferGeometry(),box=new THREE.Box3(),mats=[],point=new THREE.Vector3();
    g.setAttribute('position',pos);if(normal)g.setAttribute('normal',normal);
    if(uv)g.setAttribute('uv',uv);
    g.setIndex(idx);
    const t0=performance.now(),L0=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
    let step=0;
    for(const a of ds){
      step=Math.max(step,a.step);
      for(let k=0;k<3;k++){
        L0[k]=Math.min(L0[k],a.lo[k]+a.qmin[k]*a.step);
        hi[k]=Math.max(hi[k],a.lo[k]+a.qmax[k]*a.step);
      }
    }
    for(let k=0;k<3;k++)step=Math.max(step,(hi[k]-L0[k])/65535);
    const qpos=pos.array;
    for(const [offset,a] of ds.entries()){
      const next=i+offset+1,end=next<c.nDraws?draws[c.firstDraw+next].vtxBase:c.nv;
      for(let v=a.vtxBase;v<end;v++)for(let k=0;k<3;k++){
        const at=4*v+k;
        qpos[at]=Math.min(65535,Math.max(0,Math.round((a.lo[k]+qpos[at]*a.step-L0[k])/step)));
      }
    }
    j.requant+=performance.now()-t0;
    let count=0;
    for(const a of ds){
      const mat=material(names[a.material]);
      if(mat.transparent||mat.alphaTest>0)throw Error('outside Fells probe');
      const selected=arm==='P2'?(shared ||= material('o3e_v_asphalt')):mat;
      if(uv&&selected.aoMap)g.setAttribute('uv2',uv);
      g.addGroup(a.idxStart,a.idxCount,mats.length);
      mats.push(selected);
      count+=a.idxCount;
      for(const q of [a.qmin,a.qmax]){
        for(let k=0;k<3;k++)point.setComponent(k,(a.lo[k]+q[k]*a.step-L0[k])/step);
        box.expandByPoint(point);
      }
    }
    g.setDrawRange(d.idxStart,count);
    g.boundingBox=box;g.boundingSphere=box.getBoundingSphere(new THREE.Sphere());
    const x=new THREE.Mesh(g,mats);
    x.position.set(og.x+L0[0],og.y+L0[1],og.z+L0[2]);x.scale.setScalar(step);
    x.userData={ [fac?'fac':'geo']:true,chunk:true,wb:i?0:c.bytes,ng:ds.length };
    x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();parent.add(x);
    j.built++;
  }else
"""

PROFILE = """
  let beforeWarm;
  if(arm){
    p.arm=arm;p.main=[];p.requant=[];p.parts=[];p.programs=[];
    const texture=texStep;
    texStep=function(){
      row=blank();
      beforeWarm=renderer.info.programs.length;
      const start=performance.now();
      try{texture();unit(U.tex,start);}finally{row=outside;}
    };
    const buildChunk=chunkBuild;
    chunkBuild=function(j){
      j.requant=0;
      const c=j.m.core.chunks[j.ci],before=renderer.info.programs.length,t=performance.now();
      buildChunk(j);
      const ms=performance.now()-t-j.requant,r=blank();
      r[0]='build';r[1]=frameNo;r[2]=j.n.id;r[3]=j.n.lvl;r[4]=ms;r[5]=j.built;r[6]=1;
      if(p.units.length>=20000){p.dropped++;return;}
      p.requant.push(j.requant);
      p.parts.push([[j.n.id,j.n.lvl,j.n.loads,j.built,c.nDraws,c.bytes]]);
      p.programs.push([before,renderer.info.programs.length]);
      p.units.push(r);p.createBuffer.push(0);p.bufferData.push(0);
    };
  }
"""

PARTS = """
      if(arm){
        p.requant.push(0);
        p.programs.push([beforeWarm,renderer.info.programs.length]);
        const parts=[];
        if(st===U.warm)for(const tile of warmTiles){
          let meshes=0,groups=0,bytes=0;
          for(const x of warmSel)if(tile.warmM.includes(x)){
            meshes++;groups+=x.userData.ng||1;bytes+=x.userData.wb;
          }
          if(meshes)parts.push([tile.id,tile.lvl,tile.loads,meshes,groups,bytes]);
        }
        p.parts.push(parts);
      }
"""


def patch(source):
    if hashlib.sha256(source.encode()).hexdigest() != SHA:
        raise ValueError("reader hash mismatch")

    def edit(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(anchor)
        source = source.replace(anchor, replacement)

    edit("const uploadSamples=[];", FLAGS + "const uploadSamples=[];")
    edit("    renderer.compile(WS,cam);", """    if(upload)WS.add(new THREE.Mesh(geometry,cheap));
    renderer.compile(WS,cam);""")
    edit("      try{warm();", "      try{if(arm)beforeWarm=renderer.info.programs.length;warm();")
    edit("  j.built=0;", "  j.built=0;" + GROUPS)
    edit("  let creates=0,uploads=0;", PROFILE + "  let creates=0,uploads=0;")
    edit("      if(multi)p.multi", PARTS + "      if(multi)p.multi")
    edit("let bytes=0,hasChunk=false;", "let groupCount=0,bytes=0,hasChunk=false;")
    edit("        const big=WARM_ISO", """
        if(grouped){
          const next=groupCount+x.userData.ng;
          const predicted=0.1+0.28*(bytes+x.userData.wb)/1048576+0.016*next;
          if(sel.length&&(arm==='P1b'?predicted>0.8:next>WARM_N)){fit=false;break;}
          groupCount=next;
        }
        const big=WARM_ISO""")
    edit("      const sd=renderer.shadowMap.needsUpdate;renderer.shadowMap.needsUpdate=false;scissorRender(Lk.scene);renderer.shadowMap.needsUpdate=sd;",
         """      const sd=renderer.shadowMap.needsUpdate;renderer.shadowMap.needsUpdate=false;
      try{probeWarm(sel);}finally{renderer.shadowMap.needsUpdate=sd;""")
    edit("if(f.wv&&f.obj)f.obj.visible=true;}", "if(f.wv&&f.obj)f.obj.visible=true;}}")
    edit("  renderer.render(Lk.scene,cam);\n  if(S.firstFrameMs",
         """  const renderStart=arm&&performance.now();
  renderer.render(Lk.scene,cam);
  if(arm)probeShow(fa,h,renderStart);
  if(S.firstFrameMs""")
    return source


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("site", type=Path)
    arg.add_argument("wasm", type=Path, help="existing layout-0 o3e_reader.wasm")
    args = arg.parse_args()
    data = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
    if args.site.parent != data / "r2" or not args.site.is_absolute():
        arg.error("use an absolute new direct child of <data>/r2")
    patched = patch(READER.read_bytes().decode())
    subprocess.run(["sh", HERE / "make_site_r2.sh", args.site, args.wasm], check=True)
    target = args.site / "reader.js"
    try:
        if args.site.is_symlink() or not target.is_symlink() or target.resolve() != READER:
            raise ValueError("unexpected reader link")
        with tempfile.NamedTemporaryFile(dir=args.site, suffix=".js", delete=False) as out:
            temp = Path(out.name)
            out.write(patched.encode())
        subprocess.run(["node", "--check", temp], check=True)
        temp.chmod(0o644)
        temp.replace(target)
        if target.is_symlink() or target.read_bytes() != patched.encode():
            raise ValueError("invalid detached reader")
    except BaseException:
        shutil.rmtree(args.site)
        raise


if __name__ == "__main__":
    main()
