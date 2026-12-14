import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
from common import *
import shutil, numpy as np
from compiler.tests.test_terrain1 import fstroke
from compiler.ops import release_diff as RD, sculpt as SC
from compiler.real import pipeline_real as PR, terrain as T
W = Path(ROOT + "/mut"); shutil.rmtree(W, ignore_errors=True); W.mkdir()
r0 = R.load_release(B0)
region = json.loads(Path(ROOT + "/fx/toy/o3e_toy.region.json").read_text())
def sculpt_delta(tol=500, region_scale=1.0, attrs=None, producer="test"):
    from compiler.coordinates import LocalFrame
    conv = PR.make_converter(region)
    poly = RD.support_local(conv, LocalFrame.from_record(r0.frame_record), SC.support_polygon([fstroke()]), 8.33)
    c = poly.centroid
    pts = [[int(round(x*1000)), int(round(y*1000))] for x, y in list(poly.exterior.coords)[:-1]]
    big = [[int(round((c.x + (x - c.x) * region_scale) * 1000)), int(round((c.y + (y - c.y) * region_scale) * 1000))] for x, y in list(poly.exterior.coords)[:-1]]
    ent = D.Entry({"classes": list(SC.GROUND_CLASSES), "polygon_mm": pts}, (), "L-ZONLY",
                  {"region_mm": big, "classes": list(SC.GROUND_CLASSES), "tol_um": tol, "attrs": sorted(T.HEIGHT_DERIVED) if attrs is None else attrs})
    return D.Delta("sculpt", "flagoff", {"name": producer, "version": "1", "closure_digest": "n/a"}, [ent])
def mk(src, name, fn):
    f = M.Files(src); fn(f); d = W / name; M.write_mutant(f, d); return d
def jedit(f, prod, edit):
    doc = json.loads(f.get(prod)); edit(doc); f.put(prod, canon.canonical_bytes(doc))
sel = sys.argv[1:] or ["all"]
def want(n): return "all" in sel or n in sel

d0 = sculpt_delta()
out("control b0 vs b1 sculpt delta", C.verify(r0, B1, d0))

if want("prov"):
    # P1: licence / attribution / source of a covered, moved ground owner rewritten in provenance.json only
    def e(doc):
        p1 = {r["feature_id"]: r for r in json.loads((B0/"provenance.json").read_bytes())["features"]}
        for r in doc["features"]:
            if r != p1[r["feature_id"]]:
                ob = r["observations"][0]
                ob["body"]["provenance"]["licence_id"] = "PROPRIETARY-NO-REDISTRIBUTION"
                ob["body"]["provenance"]["attribution"] = ""
                ob["body"]["attributes"] = [a if a[0] != "material" else ["material", "water"] for a in ob["body"]["attributes"]]
                ob["provenance"] = "sha256:" + "0" * 64
                print("   rewrote provenance of", r["feature_id"], r["class"]); break
    out("P1 provenance licence/attribution/material laundering on covered owner", C.verify(r0, mk(B1, "prov", lambda f: jedit(f, "provenance.json", e)), d0))

if want("reorder"):
    def sw(key):
        def e(doc):
            doc[key][0], doc[key][1] = doc[key][1], doc[key][0]
        return e
    out("P3a provenance.features order swapped", C.verify(r0, mk(B0, "ro_prov", lambda f: jedit(f, "provenance.json", sw("features")))))
    out("P3b ownership.owners order swapped", C.verify(r0, mk(B0, "ro_own", lambda f: jedit(f, "ownership.json", sw("owners")))))
    out("P3c materials.assignments order swapped", C.verify(r0, mk(B0, "ro_mat", lambda f: jedit(f, "materials.json", sw("assignments")))))
    out("P3d ownership.stacked order swapped", C.verify(r0, mk(B0, "ro_stk", lambda f: jedit(f, "ownership.json", sw("stacked")))))

if want("tol"):
    # P2: a covered ground owner's moved vertex shifted 3 m sideways (features.arrow only) with an unbounded tol_um
    def e(f):
        fa, _ = M._features(f); recs = M._recs(fa)
        r1 = R.load_release(B1)
        for r in recs:
            o = r1.fid_owner[r["feature_id"]]
            a0 = r0.records.get(("features.arrow", o)); a1 = r1.records[("features.arrow", o)]
            if a0 and a0.fields["positions_q"] != a1.fields["positions_q"]:
                q0 = a0.values["positions_q"].reshape(-1, 3); q1 = np.asarray(r["positions_q"]).reshape(-1, 3)
                i = int(np.flatnonzero((q0 != q1).any(axis=1))[len(np.flatnonzero((q0 != q1).any(axis=1)))//2])
                # 3 m along local east, converted to ECEF quanta via the frame
                from compiler.coordinates import LocalFrame
                fr = LocalFrame.from_record(r0.frame_record)
                e3 = fr.ecef_q_to_local(q1[i:i+1].astype(np.int64))
                e3[0, 0] += 3.0
                qn = fr.local_to_ecef_q(e3) if hasattr(fr, "local_to_ecef_q") else None
                if qn is None: print("   no inverse"); return
                r["positions_q"][3*i:3*i+3] = [int(x) for x in np.asarray(qn).ravel()]
                print("   moved vertex", i, "of", r["class"]); break
        M._write_features(f, fa, recs)
    d = mk(B1, "tol", e)
    out("P2a 3 m sideways, default tol 500 um", C.verify(r0, d, d0))
    out("P2b 3 m sideways, tol_um=5_000_000 (Delta accepted by ceiling)", C.verify(r0, d, sculpt_delta(tol=5_000_000)))

if want("region"):
    def e(f):
        from compiler.coordinates import LocalFrame
        fr = LocalFrame.from_record(r0.frame_record)
        fa, _ = M._features(f); recs = M._recs(fa); r1 = R.load_release(B1)
        for r in recs:
            o = r1.fid_owner[r["feature_id"]]
            a0 = r0.records.get(("features.arrow", o)); a1 = r1.records[("features.arrow", o)]
            if a0 and a0.fields["positions_q"] != a1.fields["positions_q"]:
                q = np.asarray(r["positions_q"]).reshape(-1, 3); e3 = fr.ecef_q_to_local(q.astype(np.int64))
                c = e3.mean(axis=0); i = int(np.argmax(((e3[:, :2] - c[:2]) ** 2).sum(axis=1)))   # the tile vertex farthest from its centre
                e3n = e3[i:i+1].copy(); e3n[0, 2] += 5.0
                r["positions_q"][3*i:3*i+3] = [int(x) for x in np.asarray(fr.local_to_ecef_q(e3n)).ravel()]
                print("   raised far vertex", i, "of", r["class"], "by 5 m at", np.round(e3[i], 1).tolist()); break
        M._write_features(f, fa, recs)
    d = mk(B1, "region", e)
    out("P2c far tile vertex +5 m z, region_mm = selector polygon", C.verify(r0, d, d0))
    out("P2d same, region_mm scaled x1000 (selector polygon unchanged, ceiling passes)", C.verify(r0, d, sculpt_delta(region_scale=1000.0)))
    out("P2e Delta freeing attrs material/level/class_note validates", C.verify(r0, B1, sculpt_delta(attrs=["material", "level", "class_note"])))

if want("base"):
    out("P4 baseline = the layered build itself (contains ops input + terrain_sculpt switch)", C.verify(R.load_release(B1), B1, d0))
    m1 = json.loads((B1/"manifest.json").read_bytes())
    print("   B1 config.params", m1["config"].get("params"), "ops inputs", [i.get("name") for i in m1["inputs"] if i.get("name") == "ops"])

if want("bool"):
    def e(f):
        f.man["schema_version"] = True
    out("P5 manifest schema_version 1 -> true", C.verify(r0, mk(B0, "bool", e)))
    def e2(f):
        osm = [i for i in f.man["inputs"] if i.get("name") == "osm"][0]
        bad = dict(osm, size=osm["size"] + 1, provenance="sha256:" + "1" * 64)
        k = f.man["inputs"].index(osm); f.man["inputs"].insert(k, bad)
    out("P6 extra conflicting duplicate 'osm' input listed before the real one", C.verify(r0, mk(B0, "dupin", e2)))

if want("glb"):
    def e(f):
        j, vb, arrs = M._glb(f, "visual.glb")
        j["meshes"][0]["primitives"][0].pop("mode")
        M._put_glb(f, "visual.glb", j, vb)
    out("P7 glb primitive 'mode':4 removed (implicit default)", C.verify(r0, mk(B0, "glbmode", e)))

if want("ledger"):
    def e(f):
        b = bytearray(f.get("ledger.json")); f.put("ledger.json", bytes(b)); 
        led = json.loads(b); 
        f.data["ledger.json"] = canon.canonical_bytes(led) + b"" 
    print("   (ledger: exempt by design, not probed)")
