"""EDIT-15 helper: compile the synthetic toy region, then serve the edit UI on it (prints the URL). usage: serve_toy.py <scratch dir>
The scratch dir must be OUTSIDE the repository (the denylist loader refuses a file inside it)."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from compiler.ops import api, toy
from compiler.ops.ui import server
from compiler.real import pipeline_real as PR
from compiler.tests.test_ui1 import THREE, write_deny, FAR_DISC, CREATED
root = Path(sys.argv[1]); root.mkdir(parents=True, exist_ok=True)
rp = toy.make_toy(root); out = root / "out_base"
PR.compile_region(rp, out, root); write_deny(root, discs=[FAR_DISC])
lay = root / "toy" / "drive.ops.jsonl"; api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"])
s = server.Session(rp, lay, out, root, "tester", "owner", None, THREE)
server.serve(s)
