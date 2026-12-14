import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
from common import *
p0 = json.loads((B0/"provenance.json").read_bytes()); p1 = json.loads((B1/"provenance.json").read_bytes())
f0 = {r["feature_id"]: r for r in p0["features"]}; f1 = {r["feature_id"]: r for r in p1["features"]}
for k in f0:
    if f0[k] != f1.get(k):
        print("changed", k, f0[k]["class"]); a, b = f0[k]["observations"], f1[k]["observations"]
        print(" n obs", len(a), len(b))
        print(" obs0 keys", list(a[0].keys()), " body keys", list(a[0]["body"].keys()))
        print(json.dumps(b[-1])[:1500])
        break
print("attribution[0]", json.dumps(p0["attribution"][0])[:300])
