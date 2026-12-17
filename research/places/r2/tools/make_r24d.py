"""DEDUCED. Freeze a reference child, observation hooks and isolated pixel fixture."""
from pathlib import Path
from hashlib import sha256
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def edit(source, old, new):
    if source.count(old) != 1:
        raise ValueError(old)
    return source.replace(old, new)


def observe(src):
    # Only decorate the non-SMS path. No probe branch or simulated mesh.
    src = edit(src, 'const uploadSamples=[];', '''
const firstObjects=new WeakSet();
function observeShow(start,h,r){
  const end=performance.now(),first=[];
  for(const n of curShowList())if(n.obj?.visible&&!firstObjects.has(n.obj)){
    firstObjects.add(n.obj);first.push([n.id,n.lvl,n.loads]);
  }
  S.prof.main.push([frameNo,end-start-h,end-r,first,fly.phase,renderer.info.render.calls,renderer.info.render.triangles]);
}
const uploadSamples=[];''')
    src = edit(src, '  let creates=0,uploads=0;', '''
  if(!S.core.on||!coreConfig||SMS||!FLY||FADE_MS)throw Error('invalid R2-4d flags');
  Object.assign(p,{arm:WARMUP?'upload':BAKE?'bake':'classic',main:[],parts:[],programs:[],completed:[]});
  let beforeWarm;
  const texture=texStep,buildChunk=chunkBuild,complete=blobDone;
  blobDone=function(j){
    complete(j);
    p.completed.push([j.n.id,j.n.loads,j.m.core.header.layout]);
  };
  texStep=function(){
    row=blank();beforeWarm=renderer.info.programs.length;
    const t=performance.now();
    try{texture();unit(U.tex,t);}finally{row=outside;}
  };
  chunkBuild=function(j){
    const c=j.m.core.chunks[j.ci],before=renderer.info.programs.length,t=performance.now();
    buildChunk(j);
    const ms=performance.now()-t,r=blank();
    if(p.units.length>=20000){p.dropped++;return;}
    r.splice(0,7,'build',frameNo,j.n.id,j.n.lvl,ms,j.built,1);
    p.parts.push([[j.n.id,j.n.lvl,j.n.loads,j.built,c.nDraws,c.bytes]]);
    p.programs.push([before,renderer.info.programs.length]);
    p.units.push(r);p.groups.push(c.nDraws);p.createBuffer.push(0);p.bufferData.push(0);
  };
  let creates=0,uploads=0;''')
    src = edit(src, '      try{warm();', '      try{beforeWarm=renderer.info.programs.length;warm();')
    src = edit(src, '      if(multi)p.multi', '''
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
      if(multi)p.multi''')
    return edit(src, '  renderer.render(Lk.scene,cam);\n  if(S.firstFrameMs',
                '  const rt=performance.now();\n  renderer.render(Lk.scene,cam);\n  observeShow(fa,h,rt);\n  if(S.firstFrameMs')


def stage(ref, wasm, out):
    if out.name != 'r24d':
        raise ValueError('use a fresh r24d child')
    shutil.copytree(ref, out)
    (out / 'plans').mkdir()
    for name in ('core_glue.mjs', 'core_worker.mjs'):
        shutil.copyfile(ROOT / 'compiler/instr/js' / name, out / 'instr' / name)
    shutil.copyfile(wasm, out / 'instr/o3e_reader.wasm')
    index = json.loads((out / 'tiles/fellspoint/11d01dc0870ed760/index.json').read_bytes())
    if len(index['nodes']) != 33 or not all(n['obj']['bake'] == dict(fits=True, layout=2) for n in index['nodes']):
        raise ValueError('wrong corpus')
    reader = (out / 'reader.js').read_bytes()
    if sha256(reader).hexdigest() != '214f377364655fcae262f77c63fe1294f3699a6f9723882b2a9951f335c9e328':
        raise ValueError('wrong reader')
    src = reader.decode()
    (out / 'observed.js').write_text(observe(src))
    fixture = (ROOT / 'compiler/tests/test_r24c_browser.mjs').read_text()
    fixture = fixture[:fixture.index('oracle().catch')] + """
oracle().then(r=>window.__flyResult=r,e=>window.__flyResult={error:String(e)});
"""
    pixel = edit(src, 'await detectMode();requestAnimationFrame(frame);', 'await detectMode();')
    pixel = edit(pixel, 'start();\n})();', fixture + '\n})();')
    pixel = edit(pixel, 'if(baked){\n    ds=', "if(baked&&!Q.has('perDraw')){\n    ds=")
    (out / 'pixel.js').write_text(pixel)
    html = (out / 'index.html').read_text()
    for name in ('observed', 'pixel'):
        page = edit(html, 'src="reader.js"', f'src="{name}.js"')
        if name == 'pixel':
            page = edit(page, '<head>', """<head><script>window.browserErrors=[];
addEventListener('error',e=>browserErrors.push(e.message));
addEventListener('unhandledrejection',e=>browserErrors.push(String(e.reason)));
console.error=(...a)=>browserErrors.push(a.join(' '));</script>""")
        (out / (name + '.html')).write_text(page)
    suite = (HERE.parents[1] / 'r0/tools/suite.html').read_text()
    suite = edit(suite, "'index.html?'+e.q", "e.page+'?'+e.q")
    suite = edit(suite, 'out={id:e.id,stats:', 'out={id:e.id,core:S.core,stats:')
    (out / 'suite.html').write_text(suite)
    for f in sorted(out.rglob('*')):
        if f.is_file():
            print(sha256(f.read_bytes()).hexdigest(), '  ', f.relative_to(out.parent).as_posix(), sep='')


if __name__ == '__main__':
    stage(*map(Path, sys.argv[1:]))
