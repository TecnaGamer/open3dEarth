"""R2-4c-2. Real workers and three r147, CPU raycasts, simulated GL."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from compiler.tests.r25_lint import preflight
from compiler.tests import test_reader2_chunks as chunks, test_reader2_prof as prof
from compiler.tests.test_r24c_index import STAMP, TOOLS, wide  # noqa: F401

ROOT, DATA, BUILD, TARGET = chunks.ROOT, chunks.DATA, chunks.BUILD, chunks.TARGET


@pytest.fixture(scope="module")
def baked_site(tmp_path_factory):
    if not all(shutil.which(tool) for tool in ("node", "rustc", "cargo")) or not prof.THREE.exists():
        pytest.skip("requires local three, node and rust")
    if not (DATA / "instr5/site/tiles/fellspoint" / BUILD / "index.json").exists():
        pytest.skip("requires pinned Fells site")
    lib = subprocess.check_output(["rustc", "--print", "target-libdir", "--target", TARGET], text=True)
    if not list(Path(lib.strip()).glob("libstd-*.rlib")):
        pytest.skip("requires installed wasm32 target")
    tmp = tmp_path_factory.mktemp("bake")
    target = Path(os.environ.get("CARGO_TARGET_DIR", tmp / "target")).resolve()
    preflight(ROOT / "native")
    subprocess.run(["nice", "-n", "19", "cargo", "build", "--offline", "--locked", "-j1", "--release",
                    "-p", "o3e-reader", "--lib", "--target", TARGET, "--target-dir", target],
                   cwd=ROOT / "native", check=True)
    (tmp / "instr5").symlink_to(DATA / "instr5")
    child = tmp / "r2/site"
    subprocess.run(["sh", TOOLS / "make_site_r2.sh", child, target / TARGET / "release/o3e_reader.wasm"],
                   env=dict(os.environ, O3E_DATA_ROOT=str(tmp)), check=True)
    subprocess.run([*STAMP, child], check=True)
    return child


def test_bake(baked_site, wide):
    subprocess.run(["nice", "-n", "19", "node", "--max-old-space-size=4096", "--disable-wasm-trap-handler",
                    "--wasm-max-mem-pages=8192", Path(chunks.__file__).with_suffix(".mjs"),
                    baked_site, BUILD, "bake", wide], cwd=ROOT, timeout=1200, check=True)


@pytest.mark.parametrize("core", [0, 1])
@pytest.mark.parametrize("opts", ["", "&speed=30&sms=1.5", "&speed=30&sms=1.5&prof=1",
                                  "&speed=30&sms=0&prof=1&fix=8"])
def test_default_replay(core, opts):
    if not shutil.which("node") or not prof.THREE.is_file():
        pytest.skip("requires node and three")
    old = subprocess.check_output(["git", "show", "04648f0:compiler/web/static/reader.js"], cwd=ROOT, text=True)
    query = f"fly=street&dur=2&core={core}" + opts
    # R2-4g. Both core arms retain the same extra L1 child from frame 94 at
    # speed 30. Enclose the historical input so the bake comparison stays exact.
    assert prof.simulate(query, raw=True) == prof.simulate(query, old, raw=True, historical_bounds=True)


ARMS = {
    "classic": "/index.html?core=1&bake=0&warmup=0&fix=10,14",
    "repeat": "/index.html?core=1&bake=0&warmup=0&fix=10,14",
    "baked": "/index.html?core=1&bake=1&warmup=0&fix=10,14",
    "per_draw": "/index.html?core=1&bake=1&warmup=0&fix=10,14",
    "upload": "/index.html?core=1&bake=1&warmup=1&fix=10,14",
}


@pytest.fixture(scope="module")
def browser(request, tmp_path_factory):
    from compiler.tests.test_r0bench_browser import _netns_ok
    if not shutil.which("chromium") or not _netns_ok():
        pytest.skip("requires Chromium and isolated loopback network namespace")
    site = request.getfixturevalue("baked_site")
    scratch = tmp_path_factory.mktemp("browser")
    subprocess.run(["unshare", "--map-current-user", "--keep-caps", "--net", "sh", "-ec",
                    'ip link set lo up; exec setpriv --bounding-set=-all "$@"', "run",
                    sys.executable, "-I", "-B", Path(__file__), site, scratch], cwd=ROOT, check=True, timeout=1500)
    import json
    arms = {name: json.loads((scratch / name / "result").read_bytes()) for name in ARMS}
    for name, arm in arms.items():
        assert not arm["errors"], (name, arm["errors"])
        core = arm["core"]
        layout2 = name in ("baked", "upload", "per_draw")
        assert not core["fallbacks"] and not core["badBlob"]
        assert not core["bake"]["refused"] and core["bake"]["tiles2" if layout2 else "tiles0"] == 33
        assert core["draws"] == 2251
        assert core["objects"] == (221 if name in ("baked", "upload") else 2251)
        assert len(arm["checks"]) == 4 and len(arm["shots"]) == len(arm["views"]) == 3
        assert all(c["error"] == 0 and c["triangles"] > 0 for c in arm["checks"])
        assert arm["views"] == arms["classic"]["views"], name
        assert len(arm["digests"]) == 33
        assert arm["digests"] == arms["baked" if layout2 else "classic"]["digests"], name
    return arms


def test_browser_oracle(browser):
    a, b = [browser[name]["checks"][0] for name in ("classic", "baked")]
    assert a["triangles"] == b["triangles"] and b["calls"] <= a["calls"]


def pixel_report(left, right, w, h):
    """Bottom-left origin, inclusive bounds. Contrast is diagnostic only."""
    import base64
    import numpy as np

    a, b = [np.frombuffer(base64.b64decode(s, validate=True), np.uint8).reshape(h, w, 4).astype(int)
            for s in (left, right)]
    delta = np.abs(a - b).max(axis=2)
    ys, xs = np.nonzero(delta)

    # Any difference from a neighbour, including a single code value.
    def edge(image):
        padded = np.pad(image, ((1, 1), (1, 1), (0, 0)), mode="edge")
        return np.logical_or.reduce([(image != padded[i:i+h, j:j+w]).any(axis=2)
                                     for i in range(3) for j in range(3)])

    interior = (delta > 0) & ~(edge(a) | edge(b))
    pending = set(zip(xs.tolist(), ys.tolist()))
    components = []
    while pending:
        todo = [pending.pop()]
        for x, y in todo:
            for i in range(x-1, x+2):
                for j in range(y-1, y+2):
                    if (i, j) in pending:
                        pending.remove((i, j))
                        todo.append((i, j))
        cx, cy = zip(*todo)
        components.append((len(todo), min(cx), min(cy), max(cx), max(cy)))
    return dict(changed=len(xs), fraction=len(xs)/(w*h), interior=int(interior.sum()),
                histogram={i: int(n) for i, n in enumerate(np.bincount(delta.ravel())) if n},
                bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None,
                components=len(components), singletons=sum(c[0] == 1 for c in components),
                largest=sorted(components, reverse=True)[:5])


def test_pixel_report():
    import base64

    black = bytes(4 * 5 * 4)
    altered = bytearray(black)
    altered[0] = 255
    altered[4 * 6 + 3] = 1  # diagonal, alpha only
    altered[-2] = 32
    a, b = map(base64.b64encode, (black, altered))
    report = pixel_report(a, b, 5, 4)
    assert report["histogram"] == {0: 17, 1: 1, 32: 1, 255: 1}
    assert report["largest"] == [(2, 0, 0, 1, 1), (1, 4, 3, 4, 3)]
    assert report["fraction"] == 3 / 20
    assert pixel_report(a, a, 5, 4)["changed"] == 0
    assert pixel_report(a, base64.b64encode(bytes([1]) * len(black)), 5, 4)["interior"] == 20
    with pytest.raises(ValueError):
        pixel_report(a, b, 4, 4)


def test_browser_pixels(browser):
    reports = {}
    for left, right in [("classic", "repeat"), ("per_draw", "baked"), ("classic", "per_draw"), ("classic", "baked")]:
        results = []
        for view, a, b in zip(browser[left]["views"], browser[left]["shots"], browser[right]["shots"]):
            results.append(pixel_report(a, b, view["w"], view["h"]))
        reports[left, right] = results
        print(left, right, results)
    assert all(r["changed"] == 0 for r in reports["classic", "repeat"])
    assert all(r["changed"] == 0 for r in reports["per_draw", "baked"])
    # Corrected invariant (coordinator, 2026-12-16): the bake path must add NOTHING over the per-draw path on the
    # same layout-2 geometry (strict zero above). The classic (layout 0) vs layout 2 difference is a property of the
    # two quantised geometries, each inside its D2 budget (test T-C2), not of the chunk-mesh path, so it is reported
    # and tied to the per-draw control instead of being held to an absolute pixel fraction. Any bake-path defect
    # would show as per_draw != baked.
    assert [r["changed"] for r in reports["classic", "baked"]] == [r["changed"] for r in reports["classic", "per_draw"]]


def test_browser_upload_and_pick(browser):
    a, b, c = [browser[name] for name in ("classic", "baked", "upload")]
    assert b["shots"] == c["shots"]
    assert len(a["picks"]) == 5 and any(a["picks"])
    assert a["picks"] == b["picks"] == c["picks"]


def browser_run(site, scratch):
    import time
    # Private sibling tree so neither the reader nor the stamped site's links change.
    local = scratch / "site"
    local.mkdir()
    for f in ("tiles", "materials", "vendor", "instr", "view.js", "reader.css"):
        (local / f).symlink_to(site / f)
    script = Path(__file__).with_name("test_r24c_browser.mjs").read_text()
    src = (site / "reader.js").read_text()
    schedule = "await detectMode();requestAnimationFrame(frame);"
    assert src.count(schedule) == 1
    src = src.replace(schedule, "await detectMode();")
    assert src.count("start();\n})();") == 1
    src = src.replace("start();\n})();", script + "\n})();")
    # Only the private per_draw arm takes the existing single-draw loop
    # on layout 2. Leave the worker, validation, preflight and frames intact.
    branch = "if(baked){\n    ds=draws.slice("
    assert src.count(branch) == 1
    hook = """<script>window.browserErrors=[];
    addEventListener('error',e=>browserErrors.push(e.message));
    addEventListener('unhandledrejection',e=>browserErrors.push(String(e.reason)));
    console.error=(...args)=>browserErrors.push(args.join(' '));</script>"""
    (local / "index.html").write_text((site / "index.html").read_text().replace("<head>", "<head>"+hook))
    for name, path in ARMS.items():
        url = "http://127.0.0.1:8961" + path
        reader = src.replace(branch, branch.replace("if(baked)", "if(false)")) if name == "per_draw" else src
        (local / "reader.js").write_text(reader)
        out = scratch / name
        with subprocess.Popen([sys.executable, "-I", "-B", ROOT / "research/places/r0/tools/r0_serve.py",
                               "--dir", local, "--out", out], stderr=subprocess.DEVNULL) as server:
            try:
                import urllib.request
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(url, timeout=1):
                            break
                    except OSError:
                        time.sleep(.05)
                with subprocess.Popen(["chromium", "--headless=new", "--no-sandbox", "--use-gl=angle",
                                       "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=480,320",
                                       "--user-data-dir="+str(out / "profile"),
                                       url]) as chrome:
                    try:
                        for _ in range(2400):
                            if (out / "result").exists():
                                break
                            assert chrome.poll() is None
                            time.sleep(.1)
                        assert (out / "result").exists()
                    finally:
                        chrome.terminate()
            finally:
                server.terminate()


if __name__ == "__main__":
    browser_run(*map(Path, sys.argv[1:]))
