import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
import sys; sys.argv = [sys.argv[0], "prov", "tol", "region"]
exec(open(os.path.join(HERE, "probes.py")).read())
from compiler.real import terrain as T
# same mutants, judged under the REAL producer's ceiling ("terrain.sculpt"), not "test"
def e(f):
    fa, _ = M._features(f); recs = M._recs(fa); r1 = R.load_release(B1)
    for r in recs:
        o = r1.fid_owner[r["feature_id"]]
        a0 = r0.records.get(("features.arrow", o)); a1 = r1.records[("features.arrow", o)]
        if a0 and a0.fields["positions_q"] != a1.fields["positions_q"]:
            r["attributes"] = [a if a[0] != "material" else ["material", "water"] for a in r["attributes"]]
            print("   material -> water on", r["class"]); break
    M._write_features(f, fa, recs)
d = mk(B1, "mat", e)
out("P2f material->water on covered moved owner, attrs = HEIGHT_DERIVED + material (terrain.sculpt producer)",
    C.verify(r0, d, sculpt_delta(attrs=sorted(T.HEIGHT_DERIVED) + ["material"], producer="terrain.sculpt")))
out("P2b' 3 m sideways, tol_um=5e6, terrain.sculpt producer", C.verify(r0, W / "tol", sculpt_delta(tol=5_000_000, producer="terrain.sculpt")))
out("P2d' far vertex +5 m, region x1000, terrain.sculpt producer", C.verify(r0, W / "region", sculpt_delta(region_scale=1000.0, producer="terrain.sculpt")))
out("P1' provenance laundering, terrain.sculpt producer", C.verify(r0, W / "prov", sculpt_delta(producer="terrain.sculpt")))
