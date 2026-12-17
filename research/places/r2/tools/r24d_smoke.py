"""DEDUCED. Local isolated browser schema smoke. Only the in-memory plan is new."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import threading
import time

TOOLS = Path(__file__).resolve().parent
Handler = runpy.run_path(str(TOOLS.parents[1] / 'r0/tools/r0_serve.py'))['Handler']
JS = """
import {plan,verify,reduceRun} from './analyse_r24d.mjs';
import {readFileSync} from 'node:fs';
const [site,dir]=process.argv.slice(1);
verify(site);
const entries=plan().filter(e=>e.speed===13.9&&e.rep===1&&e.arm==='bake');
if(entries.map(e=>e.mode).join()!=='oracle,stream')throw Error('plan');
if(!dir)console.log(JSON.stringify(entries.map(e=>({...e,timeout:3000}))));
else for(const e of entries){
  const r=JSON.parse(readFileSync(dir+'/'+e.id+'.json'));
  const output=reduceRun(r,e);
  console.log(JSON.stringify({evidence:'LOCAL-MEASURED',smoke:true,mode:e.mode,accepted:true,
    tiles:r.prof.completed.length,groupRows:r.prof.groups.length,objects:r.core.objects,
    warmBytes:output.warmEvidence?.bytes,shown:output.shown?.length}));
}
"""


def smoke(site, out):
    out.mkdir()
    node = ['node', '--input-type=module', '-e', JS, site]
    plan = subprocess.check_output(node, cwd=TOOLS)

    class Smoke(Handler):
        def do_GET(self):
            if self.path != '/plans/smoke.json':
                return super().do_GET()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(plan)))
            self.end_headers()
            self.wfile.write(plan)

        def log_message(self, *args):
            pass

    Smoke.out = out
    loop = socket.inet_ntoa(socket.INADDR_LOOPBACK.to_bytes(4, 'big'))
    with ThreadingHTTPServer((loop, 0), partial(Smoke, directory=str(site))) as server:
        url = f'http://{loop}:{server.server_port}/suite.html?plan=smoke'
        args = ['chromium', '--headless=new', '--no-sandbox', '--disable-background-networking',
                '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                '--window-size=2226,1125', '--force-device-scale-factor=1.15', '--user-data-dir='+str(out / 'profile'), url]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with subprocess.Popen(args, stderr=subprocess.DEVNULL) as chrome:
                try:
                    deadline = time.monotonic() + 3400
                    while not (out / 'smoke__done.json').exists():
                        if chrome.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError('browser exited or timed out')
                        if any(out.glob('*__try*.json')):
                            raise RuntimeError('suite retry')
                        time.sleep(.2)
                finally:
                    if chrome.poll() is None:
                        chrome.terminate()
                        try:
                            chrome.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            chrome.kill()
        finally:
            server.shutdown()
            thread.join()
    subprocess.run([*node, out], cwd=TOOLS, check=True)


if __name__ == '__main__':
    smoke(*[Path(arg).resolve() for arg in sys.argv[1:]])
