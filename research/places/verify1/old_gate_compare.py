# HISTORICAL (VERIFY-7): compiler/ops/release_diff.py was deleted; this script needs git revision fbdfce9 and no longer runs on HEAD. Kept as the record of the OLD gate.
"""fail-first evidence: judge every mutant of the harness (toy region) with the OLD gate (compiler/ops/release_diff.verify, stroke = test_terrain1.fstroke)
and with the new verifier. Prints which mutants the old gate ACCEPTS (a false accept) vs the new verifier's verdict. usage: python -B old_gate_compare.py"""
import json, sys, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.tests import test_verify as TV
from compiler.verify import mutations as M
from compiler.ops import release_diff as RD
from compiler.tests.test_terrain1 import fstroke

TV.ToyBase.setUpClass()
C = TV.ToyBase
conv = __import__("compiler.real.pipeline_real", fromlist=["x"]).make_converter(C.region)


def old(m, dest):
    try:
        r = RD.verify(C.b0, dest, conv, [fstroke()], C.region["params"])
        return "ACCEPT" if r["ok"] else "REFUSE"
    except Exception as e:                                           # noqa: BLE001
        return "REFUSE(" + type(e).__name__ + ")"


res = M.run(C.b0, C.root / "mutk", base_release=C.r0, keep=False, hook=old)
rows = []
for r in res:
    if r["status"] == "SKIP":
        continue
    rows.append((r["name"], r["expect"], r["hook"], r["status"]))
    print("%-38s expect=%-10s OLD=%-24s NEW=%s" % rows[-1])
print("old gate false accepts (expected NOT_ACCEPT but old ACCEPT):", [x[0] for x in rows if x[1] == "NOT_ACCEPT" and x[2] == "ACCEPT"])
print("new verifier misses:", [x[0] for x in rows if x[1] == "NOT_ACCEPT" and x[3] == "ACCEPT"])
TV.ToyBase.tearDownClass()
