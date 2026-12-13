"""UI-1 screenshots on the synthetic toy region (non-private): builds the toy release, starts the real server in-process,
adds a few ops through the HTTP API (as the page would), and takes headless-Chromium (SwiftShader) screenshots of the real page.
Run under the heavy lock:  TMPDIR=build/tmp/ui1 <venv python> -B research/places/ui1/screenshots.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import http.client
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.ops import api, toy                       # noqa: E402
from compiler.ops.ui import server                      # noqa: E402
from compiler.real import pipeline_real as PR           # noqa: E402
from compiler.tests.test_ui1 import write_deny, FAR_DISC, THREE   # noqa: E402

OUT = REPO / "research/places/ui1/screens"
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")


def post(sess, path, body):
    c = http.client.HTTPConnection("127.0.0.1", sess.port, timeout=60)
    c.request("POST", path, json.dumps(body), {"Content-Type": "application/json", "X-O3E-Token": sess.token})
    r = c.getresponse()
    return r.status, json.loads(r.read())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR") or DATA / "build/tmp/ui1", prefix="shot_"))
    try:
        rp = toy.make_toy(tmp)
        PR.compile_region(rp, tmp / "out", tmp)
        write_deny(tmp, discs=[FAR_DISC])
        layer = tmp / "toy" / "shots.ops.jsonl"
        api.new_layer(layer, "ui", "o3e_toy", "2026-12-12", ["owner1"])
        sess = server.Session(rp, layer, tmp / "out", tmp, "owner1", "owner", None, THREE)
        threading.Thread(target=sess.httpd.serve_forever, daemon=True).start()
        X0, Y0 = toy.X0 * 1000, toy.Y0 * 1000
        print(post(sess, "/api/append", {"op": "building.set", "id": "b-h101", "target": {"key": "way/101", "fp": [X0 + 46000, Y0 + 107000]},
                                         "set": {"height_mm": 15000}, "intent": "correct", "confidence": "observed", "why": "survey"}))
        print(post(sess, "/api/append", {"op": "building.set", "id": "b-rc103", "target": {"key": "way/103"}, "set": {"roof_colour": "#aa5522"}, "intent": "style"}))
        print(post(sess, "/api/append", {"op": "review-mark", "id": "r-mark", "area": {"bbox": [X0 + 30000, Y0 + 90000, X0 + 100000, Y0 + 130000]}, "intent": "test"}))
        print(post(sess, "/api/append", {"op": "tree.add", "id": "t-add", "at": [X0 + 100000, Y0 + 100000], "set": {"height_mm": 9000, "crown_diameter_mm": 6000}}))
        print(post(sess, "/api/check", {}))
        exe = shutil.which("chromium") or shutil.which("google-chrome")
        for name, qs in (("plan_selected", "sel=way/101"), ("preview_3d", "tab=3d&sel=way/101")):
            png = OUT / f"{name}.png"
            cmd = [exe, "--headless=new", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--use-angle=swiftshader",
                   "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--window-size=1500,900", "--virtual-time-budget=20000",
                   f"--user-data-dir={tmp / 'chromium'}", f"--screenshot={png}", sess.url + "&shot=1&" + qs]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            print(name, p.returncode, png.exists() and png.stat().st_size)
        shutil.copy(layer, OUT / "shots.ops.jsonl")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
