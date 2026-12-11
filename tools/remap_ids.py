# GROUND-5 / GROUND-8: needed whenever the opt-in `ramp_merge` is used. Merging ramp sites changes the sequential feature ids of
# a release (merged clusters are renamed `<key>~<n>`), so every id-keyed derived document (building shapes, height facts,
# facade observations, tree evidence) must be re-keyed from the release it was made on to the new release through the
# stable external key. Fails on any id without a counterpart. Pavilion and roof observations are re-measured, not re-keyed.
"""Re-key feature-id documents from release A to release B through the stable external key (+class). Fails on any id
that has no counterpart. usage: remap_ids.py REL_A REL_B OUT_DIR doc1.json [doc2.json ...]"""
import sys, re, json, hashlib
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent)]
from compiler import product_formats as pf
def idmap(p):
    return {f["feature_id"]: (f["class"], tuple(map(tuple, f["external_keys"])) if f.get("external_keys") else None) for f in pf.read_features(p)}
A, B = idmap(sys.argv[1]), idmap(sys.argv[2])
newid = {v: k for k, v in B.items() if v[1] is not None}
assert len(newid) == len([1 for v in B.values() if v[1] is not None]), "external keys not unique in B"
out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
rx = re.compile(r"f-o3e-default-\d{10}")
for doc in sys.argv[4:]:
    t = Path(doc).read_text(); miss = []; n = 0
    def sub(m):
        global n
        old = m.group(0)
        v = A.get(old)
        if v is not None and v not in newid:           # GROUND-5: a merged ramp cluster key is "<first key>~<n>"
            k = v[1][0][1]; base, sfx = (k[:-5], "#kerb") if k.endswith("#kerb") else (k, "")
            c = [x for x in newid if x[0] == v[0] and x[1][0][1].startswith(base + "~") and x[1][0][1].endswith(sfx)
                 and x[1][0][1][len(base) + 1:len(x[1][0][1]) - len(sfx)].isdigit()]
            if len(c) == 1:
                n += 1; return newid[c[0]]
        if v is None or v not in newid:
            ls = m.string.rfind("\n", 0, m.start()) + 1
            if m.string[ls:m.start()].lstrip().startswith('"note"'):
                return old                  # GROUND-10: historical free text ("carried from release X, f-o3e-...") is not a reference
            miss.append(old); return old
        n += 1
        return newid[v]
    r = rx.sub(sub, t)
    if miss: sys.exit(f"{doc}: {len(set(miss))} ids without counterpart, e.g. {sorted(set(miss))[:3]}")
    json.loads(r)
    dst = out / Path(doc).name; dst.write_text(r)
    (out / (dst.name + ".sha256")).write_text(hashlib.sha256(r.encode()).hexdigest() + "  " + dst.name + "\n")
    print(doc, "refs remapped", n, "changed" if r != t else "unchanged")
