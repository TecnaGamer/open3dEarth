"""The terrain layer in the browser viewer, on invented ground: the pieces against the native program (node), then the page
itself in a real browser. Needs the Rust program (cargo build --release -p o3e-terrain) and node; the browser part also needs
playwright for node and three.js r147 (O3E_THREE or <data>/cache/three-0.147.0). Missing parts are skipped.
"""
from __future__ import annotations

import functools
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np

from compiler.instr import terrain_site as S
from compiler.tests.test_terrain_site import RECORD, ground
from compiler.web import serve, terrain_view

HERE = Path(__file__).resolve().parent
THREE = Path(os.environ.get("O3E_THREE") or Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data") / "cache/three-0.147.0")
PLAYWRIGHT = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


def rough(ny, nx):
    """Smooth in the west, broken from there to the east: tiles of all levels, and wide gaps where near meets far."""
    y, x = np.mgrid[:ny, :nx].astype(float)
    east = np.clip((x / nx - 0.3) * 9, 0, 1)
    return ground(ny, nx) + east * (25 * np.abs(np.sin(x / 7)) * np.sin(y / 9) + 30)


@unittest.skipUnless(Path(S.program()).exists(), "o3e-terrain is not built")
class View(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(prefix="o3e-terrain.")
        cls.site = Path(cls.dir.name) / "site"
        was, S.MAX_K = S.MAX_K, 5                    # small tiles: more levels and two generations of objects
        try:
            S.write(cls.site, "rough", rough(513, 1025), {**RECORD, "source": {"name": "invented", "title": "Rough ground"}}, step_mm=200, tolerance_mm=100)
            S.write(cls.site, "smooth", ground(513, 513), RECORD, step_mm=200, tolerance_mm=100)
        finally:
            S.MAX_K = was

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_pieces(self):
        path = Path(self.dir.name) / "surface.i32"
        path.write_bytes(S.surface(*S.read(self.site, "rough")).astype("<i4").tobytes())
        r = subprocess.run(["node", HERE / "test_terrain_view.mjs", self.site, "rough", path], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertGreater(json.loads(r.stdout)["widest_gap_m"], 0.5)

    def test_refuses_a_map_site(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tiles").mkdir()
            with self.assertRaisesRegex(ValueError, "map tiles"):
                terrain_view.write(Path(d), THREE)

    @unittest.skipUnless(PLAYWRIGHT and THREE.is_dir(), "playwright or three.js is missing")
    def test_page(self):
        site = Path(self.dir.name) / "page"             # the page test damages its files
        shutil.copytree(self.site, site)
        terrain_view.write(site, THREE)
        handler = functools.partial(type("Quiet", (serve.RangeHandler,), {"log_message": lambda *a: None}), directory=str(site))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            r = subprocess.run(["node", HERE / "test_terrain_page.js", f"http://127.0.0.1:{server.server_port}/", site],
                               capture_output=True, text=True, timeout=110)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
