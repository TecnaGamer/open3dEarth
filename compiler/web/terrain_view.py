"""Put the viewer beside the terrain layers of a site (compiler/instr/terrain_site.py), so that a browser can show them:

  <venv python> -m compiler.web.terrain_view SITE [--three <three-0.147.0 dir>]
  python3 -I -B compiler/web/serve.py --dir SITE        then open http://127.0.0.1:8731/

For a site that holds only ground. It never touches a site with map tiles: build.py and stream.py write those.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from ..instr import terrain_site
from .build import THREE_FILES

HERE = Path(__file__).resolve().parent
PAGE = ("reader.js", "view.js", "reader.css", "terrain.mjs")
INSTR = ("terrain_worker.mjs", "terrain_mesh.mjs", "o3i_read.mjs", "o3e_terrain.wasm")


def write(site: Path, three: Path) -> list:
    site = Path(site)
    if (site / "tiles").exists():
        raise ValueError("this site has map tiles; its own builder writes the viewer")
    areas = []
    for latest in sorted((site / "terrain").glob("*/latest.json")):
        area = latest.parent.name
        index, _ = terrain_site.read(site, area)            # only layers that can be read are offered
        areas.append({"area": area, "title": index["source"].get("title", area)})
    if not areas:
        raise ValueError("no terrain layer in this site")
    files = {name: (HERE / "static" / name).read_bytes() for name in PAGE}
    page = (HERE / "static" / "index.html").read_text("utf-8")
    start = '<html lang="en">'
    if page.count(start) != 1:
        raise ValueError("index.html has changed")
    files["index.html"] = page.replace(start, f'<html lang="en" data-terrain="{areas[0]["area"]}">').encode()
    files |= {"instr/" + name: (HERE.parent / "instr" / "js" / name).read_bytes() for name in INSTR}
    files |= {"vendor/" + name: (Path(three) / source).read_bytes() for name, source in THREE_FILES.items()}
    files["terrain/areas.json"] = json.dumps(areas, sort_keys=True, ensure_ascii=False).encode()
    for name, data in files.items():
        terrain_site._put(site / name, data)
    return areas


def main(argv=None):
    data = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument("site", type=Path)
    p.add_argument("--three", type=Path, default=data / "cache" / "three-0.147.0")
    a = p.parse_args(argv)
    print(json.dumps(write(a.site, a.three), ensure_ascii=False))


if __name__ == "__main__":
    main()
