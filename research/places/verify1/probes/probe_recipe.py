import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
from common import *
from compiler.verify import recipe as RP
from compiler.tests.test_terrain3 import Toy3
from compiler.tests.test_terrain1 import fstroke
root = Path(ROOT + "/fx")
Toy3.root = root; Toy3.region = json.loads(Path(ROOT + "/fx/toy/o3e_toy.region.json").read_text())
rp = Toy3.pin.__func__(Toy3, "rcp", [fstroke()])
ws = Path(ROOT + "/ws_recipe"); import shutil; shutil.rmtree(ws, ignore_errors=True)
for lw in (3000, 3100, 3200):
    reg = json.loads(Path(rp).read_text()); reg["params"]["lane_width_mm"] = lw
    p = root / f"rcp_{lw}.region.json"; p.write_text(json.dumps(reg))
    rel, _ = RP.build_baseline(p, root / "rcp.ops.jsonl", ws, root)
    got = json.loads((rel / "manifest.json").read_bytes())["config"]["params"]["lane_width_mm"]
    cur = (ws / "out" / "CURRENT").read_text().strip() if (ws / "out" / "CURRENT").exists() else "?"
    print(f"built baseline with lane_width_mm={lw}: build_baseline returned {rel.name[:12]} whose lane_width_mm={got} {'STALE' if got != lw else 'ok'}; CURRENT={cur[:80]}")
