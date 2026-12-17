"""DEDUCED — derive a fresh E bundle from the installed, immutable D child."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
RESULT = HERE.parent / 'results_r24e0'
edit = runpy.run_path(str(HERE / 'make_r24d.py'))['edit']
OPS = {'r23i_drive.mjs': 'c2199e1997c4ea4df37770dadbf8deeccbe17510c7ba3f0d9a5fc0d6d1927985',
       'r0_serve.py': 'bb16f94e6898e14dd66f1cf18456942072a11f5767f53def50e8fcf5c18d5381'}
SIZE = """
    renderer.setPixelRatio(1);renderer.setSize(2541,1055,false);
    cam.aspect=2541/1055;cam.updateProjectionMatrix();
"""
GPU = """
function gpuName(){
  const g=renderer.getContext(),x=g.getExtension('WEBGL_debug_renderer_info');
  if(g.isContextLost()||g.getError()||!x)throw Error('GL or renderer identity');
  return g.getParameter(x.UNMASKED_RENDERER_WEBGL);
}
"""


def digest(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if path.is_symlink() or digest(data) != expected:
        raise ValueError('pin failed ' + path.name)
    return data


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def plan(poses, base, child):
    entries = []

    def add(step, rep, arm, views):
        street = not views
        view = 'street' if street else 'static' if step == 'C' else views[0]['id']
        q = 'core=1&bake=' + ('1' if arm in ('perDraw', 'bake') else '0') + '&warmup=0&fix=10'
        if arm == 'perDraw':
            q += '&perDraw=1'
        if street:
            q += ',14&prof=1&fly=street&speed=30&flymode=stream'
        else:
            q += '&static=1' if step == 'C' else '&view=' + view
        entry = dict(id=f'r24e0_{step}_{rep}_{view}_{arm}', step=step, rep=rep, arm=arm,
                     page='observed.html' if street else 'pixel.html', q=q, kind='fly',
                     timeout=65 if street else 90 if step == 'C' else 22, siteHash=base, childHash=child)
        if street:
            entry.update(speed=30, mode='stream')
        else:
            entry.update(views=views, frames=300 if step == 'C' else 0)
        entries.append(entry)

    for rep in (1, 2):
        for pose in poses[:4]:
            for arm in ('classic', 'perDraw', 'bake', 'repeat'):
                add('B', rep, arm, [pose])
    for rep in (1, 2, 3):
        for arm in ('classic', 'bake'):
            add('C', rep, arm, [])
    for arm in ('classic', 'bake'):
        add('C', 1, arm, poses)
    return json.dumps(entries, indent=1).encode()


def instrument(files, poses):
    pixel = files['pixel.js'].decode()
    a = pixel.index('  let mark;', pixel.index('async function oracle()'))
    b = pixel.index('\n}\n\noracle().then', a)
    pixel = pixel[:a] + (HERE / 'r24e0_fixture.js').read_text() + pixel[b:]
    pixel = edit(pixel, 'async function oracle(){', GPU + """
async function oracle(){
  const poses=""" + json.dumps(poses) + """;
  const campaign=Q.has('static')?poses:poses.filter(p=>p.id===Q.get('view'));
  for(const k of ['core','bake','warmup','fix'])if(Q.getAll(k).length!==1)throw Error(k);
""")
    files['pixel.js'] = edit(pixel, '  await start();', '  await start();' + SIZE).encode()
    fly = files['observed.js'].decode()
    fly = edit(fly, 'if(FLY){flyInit();flyPose(0);}', SIZE + 'if(FLY){flyInit();flyPose(0);}')
    fly = edit(fly, 'async function flyEnd(){', GPU + 'async function flyEnd(){')
    fly = edit(fly, 'const r={v:2,path:', 'const r={gpuName:gpuName(),v:2,path:')
    fly = edit(fly, 'renderer.info.render.triangles]);', '''renderer.info.render.triangles,
    curShowList().filter(n=>n.lvl===2&&n.obj?.visible).map(n=>n.id)]);''')
    files['observed.js'] = fly.encode()
    suite = files['suite.html'].decode()
    suite = edit(suite, 'const st=window.__suite=', """if(P==='__none')return;
let hidden=document.hidden;
document.addEventListener('visibilitychange',()=>{hidden||=document.hidden;});
const st=window.__suite=""")
    suite = edit(suite, 'out.entry=e;', 'out.hidden=hidden;out.entry=e;')
    suite = edit(suite, 'st.finished=true;st.current=null;', 'st.current=null;')
    files['suite.html'] = edit(suite, "await post(P+'__done.json',st);",
                               "await post(P+'__done.json',{...st,finished:true,hidden});st.finished=true;").encode()


def driver(source):
    # Keep the D driver attached, including its busy poll and private profile.
    # Refuse partial suites, never signal a child already observed to exit.
    src = edit(source, 'for(const p of [ch?.pid,srv?.pid])if(p)',
               'for(const child of [ch,srv])if(child?.pid&&child.exitCode===null&&!child.signalCode)')
    src = edit(src, 'String(p)', 'String(child.pid)')
    src = edit(src, "process.on('SIGINT'", """
function interrupt(){
  cleanup();
  if(prof)fs.rmSync(prof,{recursive:true,force:true,maxRetries:5});
  process.exit(2);
}
// Both launches use the same reservation clock. Leave three minutes for cleanup.
const windowStart=Number(plans.pop()),elapsed=Date.now()-windowStart;
if(!Number.isSafeInteger(windowStart)||elapsed<0||elapsed>=32*60000||
   plans.length!==1||!['dry_r24e0','plan_r24e0'].includes(plans[0]))throw Error('window or plan');
setTimeout(interrupt,32*60000-elapsed);
process.on('SIGINT'""")
    src = edit(src, "()=>{cleanup();process.exit(2);});process.on('SIGTERM',()=>{cleanup();process.exit(2);});",
               "interrupt);process.on('SIGTERM',interrupt);")
    src = edit(src, "if(st.finished)break;", """if(st.finished){
        if(st.plan!==p||checked!==entries.length||st.total!==entries.length||st.errors.length)abort('incomplete');
        break;}""")
    src = edit(src, "if(r?.id!==id||r.error||", """if(r?.id!==id||r.error||r.hidden||r.errors?.length||r.load?.errors?.length||
           r.attempt!==1||c?.badBlob||c?.bake?.refused?.length||r.prof?.dropped||""")
    src = edit(src, "if(d.method==='Runtime.exceptionThrown')", """if(d.method==='Runtime.exceptionThrown'||
      (d.method==='Runtime.consoleAPICalled'&&d.params.type==='error'))""")
    return edit(src, "JSON.stringify(d.params.exceptionDetails).slice(0,200)", "d.method")


def stage(data, out):
    site, ops = out / 'r24e0', out / 'r24e0_operator'
    if site.exists() or ops.exists():
        raise ValueError('fresh child and operator required')
    manifest = (HERE / 'r24d-site.sha256').read_text().strip()
    files = {}
    for line in manifest.splitlines():
        h, name = line.split('  r24d/')
        files[name] = checked(data / 'r24d' / name, h)
    if len(files) != 273:
        raise ValueError('D inventory')
    pair = {k: checked(data / 'r24d_operator' / k, v) for k, v in OPS.items()}
    pair['r23i_drive.mjs'] = driver(pair['r23i_drive.mjs'].decode()).encode()
    shift = json.loads((RESULT / 'shift.json').read_bytes())
    poses = [{k: v[k] for k in ('id', 'eye', 'target')} for v in shift['views']]
    if [p['id'] for p in poses] != ['F1', 'F2', 'F3', 'F4'] or (
            shift['width'], shift['height'], shift['verticalFov']) != (2541, 1055, 45):
        raise ValueError('Step A')
    index = json.loads(files[shift['area'] + 'index.json'])
    for name, v in zip(('overview', 'east'), index['views'][:2], strict=True):
        poses.append(dict(id=name, eye=v['eye'], target=v['target']))
    # D pixel fixture rounded marking midpoint, inverse L of the archived world pose.
    poses.append(dict(id='marking', eye=[-16, -20, 11], target=[-18, -15, 3]))
    instrument(files, poses)
    pins = ''.join(f'{digest(buf)}  r24e0/{name}\n' for name, buf in sorted(files.items())).encode()
    entries = plan(poses, digest(manifest.encode()), digest(pins))
    for path, buf in [(HERE / 'r24e0-site.sha256', pins), (RESULT / 'plan_r24e0.json', entries)]:
        if path.exists():
            checked(path, digest(buf))
        else:
            put(path, buf)
    site.mkdir(parents=True)
    ops.mkdir()
    for name, buf in files.items():
        put(site / name, buf)
    for name, buf in pair.items():
        put(ops / name, buf)
    put(site / 'plans/plan_r24e0.json', entries)
    full = json.loads(entries)
    dry = [dict(e, id='dry_' + e['id']) for e in (full[0], full[38])]
    put(site / 'plans/dry_r24e0.json', json.dumps(dry, indent=1).encode())
    seconds = sum(e['timeout'] for e in full + dry)
    if seconds > 35 * 60:
        raise ValueError('window exceeded')
    print('DEDUCED entry timeout sum including dry run', seconds, 'seconds')
    print('LOCAL-MEASURED plan SHA256', digest(entries))
    minutes = [3, 6, 8, 3, 5]
    print('ESTIMATE R2-56 §3.6 pin/warm, B, street including charge, static, margin', minutes,
          'total', sum(minutes), 'minutes')


if __name__ == '__main__':
    stage(*map(Path, sys.argv[1:]))
