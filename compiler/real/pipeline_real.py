"""Region compile: declared inputs -> [scene action] -> observations -> identity -> per-feature records ->
ownership gate (scaled validator) -> independent products -> manifest -> atomic release (M0 build/store machinery).

Incremental rebuild: the scene action (all adapters + composition) is keyed by input digests, params, region bbox,
frame and every module version, so an unchanged rerun loads one cached blob and executes 0 actions. A changed input
re-runs the scene action; downstream per-feature actions re-execute only for features whose observation changed.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from .. import COMPILER_VERSION, canon, products
from ..build import Builder, RELEASE_FILES, check_stale, current_release, publish_release, verify_release
from ..identity import IdentityError, Registry
from ..observations import Kind, Observation, Provenance, Relation
from ..ownership import Claim, Crossing, OwnershipError
from ..store import OutputLock, atomic_write_bytes, purge_tmp
from . import REAL_VERSION, meshing, ownership_scaled, products_real, rd, scene, sources, terrain

SCENE_MAGIC = b"O3ESCN\x00\x01"
DEFAULT_DATA_ROOT = Path("/home/tecnagamer/open3dearth-data")


def code_digest() -> str:
    """Digest of the scene-producing source files: a code change invalidates the scene action even if a developer
    forgets to bump a version string (cache correctness must not depend on discipline)."""
    h = []
    for p in sorted(q for q in Path(__file__).resolve().parent.glob("*.py") if q.name != "viewer.py"):
        h.append([p.name, canon.digest_bytes(p.read_bytes())])
    for name in ("coordinates.py", "observations.py", "adapters.py", "products.py", "ownership.py"):
        p = Path(__file__).resolve().parent.parent / name
        h.append([name, canon.digest_bytes(p.read_bytes())])
    return canon.digest_obj(h)


def _versions():
    return {"real": REAL_VERSION, "code": code_digest(), "scene": scene.SCENE_VERSION, "terrain": terrain.TERRAIN_VERSION,
            "mesh": meshing.MESH_VERSION, "rd": rd.RD_VERSION, "adapters": dict(sorted(sources.ADAPTER_VERSIONS.items())),
            "builders": _builders()}


def _builders():
    return {"feature": products.FEATURE_BUILDER_VERSION, "features": products.FEATURES_BUILDER_VERSION,
            "ownership": ownership_scaled.VALIDATOR_VERSION, "visual": products_real.VISUAL_BUILDER_VERSION,
            "collision": products_real.COLLISION_BUILDER_VERSION, "provenance": products.PROVENANCE_BUILDER_VERSION}


def load_region(path) -> dict:
    return json.loads(Path(path).read_bytes())


def declared_inputs(region: dict, data_root: Path) -> list:
    out = []
    for n, s in sorted(region["inputs"].items()):
        inp = sources.open_input(n, s, data_root)
        out.append({"name": n, "source_id": inp.source_id, "digest": inp.digest, "size": inp.size,
                    "licence_id": inp.sidecar["licence_id"]})
    return out


def region_frame(region: dict, conv: rd.RDConverter):
    b = region["bbox_rd_mm"]
    return conv.frame((b[0] + b[2]) / 2000.0, (b[1] + b[3]) / 2000.0, 0.0)


# ---- scene blob (deterministic binary container) ----------------------------------------------------------------------
def encode_scene(feats, rels, report, conv) -> bytes:
    allv = np.concatenate([f.verts for f in feats]) if feats else np.zeros((0, 3))
    q = conv.to_ecef_q(allv)
    meta, tri_parts = [], []
    for f in feats:
        meta.append({"source": f.source_id, "key": f.key, "cls": f.cls, "kind": f.kind.value,
                     "attrs": [[k, v] for k, v in sorted(f.attrs.items())], "prov": f.prov.to_record(),
                     "nv": int(len(f.verts)), "nt": int(len(f.tris))})
        tri_parts.append(np.asarray(f.tris, np.int64).reshape(-1, 3))
    tris = np.concatenate(tri_parts) if tri_parts else np.zeros((0, 3), np.int64)
    header = canon.canonical_bytes({"schema": "o3e.scene_blob", "features": meta,
                                    "relations": [r.to_record() for r in rels], "report": report})
    return (SCENE_MAGIC + struct.pack("<Q", len(header)) + header + q.astype("<i8").tobytes()
            + tris.astype("<i8").tobytes())


def _prov(r: dict) -> Provenance:
    return Provenance(r["source_id"], r["source_version"], r["vintage"], r["retrieved"], r["licence_id"],
                      r["attribution"], tuple(r["processing"]))


def decode_scene(data: bytes, frame):
    if data[:8] != SCENE_MAGIC:
        raise ValueError("not a scene blob")
    (hl,) = struct.unpack_from("<Q", data, 8)
    h = json.loads(data[16:16 + hl])
    off = 16 + hl
    nv = sum(m["nv"] for m in h["features"])
    nt = sum(m["nt"] for m in h["features"])
    q = np.frombuffer(data, "<i8", nv * 3, off).reshape(nv, 3)
    t = np.frombuffer(data, "<i8", nt * 3, off + nv * 24).reshape(nt, 3)
    obs, vo, to = [], 0, 0
    for m in h["features"]:
        obs.append(Observation(external_key=m["key"], feature_class=m["cls"], kind=Kind(m["kind"]),
                               frame_digest=frame.digest, positions_q=q[vo:vo + m["nv"]],
                               triangles=t[to:to + m["nt"]], provenance=_prov(m["prov"]),
                               attributes=tuple((k, v) for k, v in m["attrs"])))
        if m["source"] != obs[-1].provenance.source_id:
            raise ValueError("scene blob source/provenance mismatch")
        vo += m["nv"]
        to += m["nt"]
    rels = [Relation(r["kind"], tuple(r["over"]), tuple(r["under"]), r["min_clearance_mm"], Kind(r["evidence"]),
                     _prov(r["provenance"])) for r in h["relations"]]
    return obs, rels, h["report"]


def dependency_identity(region, inputs, builder, namespace, frame, conv) -> dict:
    return {"compiler": COMPILER_VERSION, "tools": builder.tools,
            "adapter": {"id": "real-region", "version": _versions()}, "inputs": inputs,
            "builders": _builders(), "config": {"registry_namespace": namespace, "region": region["name"],
                                                "bbox_rd_mm": region["bbox_rd_mm"], "params": region["params"],
                                                "frame": frame.digest, "coordinate_conversion": conv.record}}


def compile_region(region_path, out, data_root=DEFAULT_DATA_ROOT, namespace="o3e-default") -> dict:
    out = Path(out)
    region = load_region(region_path)
    with OutputLock(out):
        purge_tmp(out)
        b = Builder(out)
        conv = rd.RDConverter(region["params"]["geoid_offset_mm"])
        frame = region_frame(region, conv)
        inputs = declared_inputs(region, data_root)
        scene_inputs = {"inputs": [[i["name"], i["digest"]] for i in inputs], "params": region["params"],
                        "bbox": region["bbox_rd_mm"], "versions": _versions(), "frame": frame.digest,
                        "conversion": conv.record}

        def run_scene():
            feats, rels, report = scene.SceneBuilder(region, data_root).run()
            return encode_scene(feats, rels, report, conv)
        scene_d, _ = b.run("scene", scene.SCENE_VERSION, scene_inputs, run_scene)
        obs, rels, report = decode_scene(b.cas.get(scene_d), frame)

        reg_path = out / "state" / "registry.json"
        registry = Registry.load(reg_path, namespace)
        assignment = registry.assign(obs)
        by_fid = {}
        for o in obs:
            fid = assignment[o.observation_id]
            if fid in by_fid:
                raise IdentityError(f"UNRESOLVED_MULTI_OBSERVATION: {fid}")
            by_fid[fid] = o

        def fid_of(k):
            fid = registry.extmap.get(tuple(k))
            if fid is None or fid not in by_fid:
                raise IdentityError(f"relation references unknown feature {k}")
            return fid
        resolved = sorted(((r, fid_of(r.over), fid_of(r.under)) for r in rels), key=lambda x: x[0].relation_id)

        feat_d = {}
        for fid in sorted(by_fid):
            o = by_fid[fid]
            feat_d[fid], _ = b.run(f"feature:{fid}", products.FEATURE_BUILDER_VERSION,
                                   {"feature_id": fid, "observation": o.observation_id, "frame": frame.digest},
                                   lambda o=o, fid=fid: products.feature_record(fid, o, frame.digest))
        cache = {}

        def load_features():
            if "v" not in cache:
                cache["v"] = [products.parse_feature(b.cas.get(feat_d[f])) for f in sorted(feat_d)]
            return cache["v"]

        def attr(o, k):
            return dict(o.attributes).get(k, "")
        geo = {f: {"g": by_fid[f].geometry_digest, "c": by_fid[f].feature_class, "k": by_fid[f].kind.value,
                   "m": attr(by_fid[f], "material"), "z": attr(by_fid[f], "z_rule"),
                   "s": list(by_fid[f].source_key)} for f in by_fid}
        crossings = [Crossing(of, uf, r.min_clearance_mm, r.relation_id) for r, of, uf in resolved]

        def run_ownership():
            claims = [Claim(f["feature_id"], f["class"], frame.ecef_q_to_local(f["positions_q"])[f["triangles"]])
                      for f in load_features() if len(f["triangles"])]
            return canon.canonical_bytes(ownership_scaled.validate(claims, crossings))
        own_in = [[f, geo[f]["g"], geo[f]["c"]] for f in sorted(geo)]
        x_in = [[c.relation_id, c.over, c.under, c.min_clearance_mm] for c in crossings]
        own_d, own_k = b.run("ownership", ownership_scaled.VALIDATOR_VERSION,
                             {"features": own_in, "crossings": x_in, "frame": frame.digest}, run_ownership)
        own = json.loads(b.cas.get(own_d))
        if own["status"] != "OK":
            raise OwnershipError(own)

        prod = {"ownership.json": (own_d, own_k)}
        prod["features.json"] = b.run("features", products.FEATURES_BUILDER_VERSION,
                                      {"features": [[f, feat_d[f]] for f in sorted(feat_d)]},
                                      lambda: products.features_doc([b.cas.get(feat_d[f]) for f in sorted(feat_d)]))
        vis_in = [[f, geo[f]["g"], geo[f]["c"], geo[f]["k"], geo[f]["m"], geo[f]["z"], geo[f]["s"]] for f in sorted(geo)]
        prod["visual.glb"] = b.run("visual", products_real.VISUAL_BUILDER_VERSION,
                                   {"features": vis_in, "frame": frame.digest, "palette": products_real.PALETTE},
                                   lambda: products_real.visual_glb(load_features(), frame))
        col_in = [[f, geo[f]["g"], geo[f]["c"], geo[f]["k"], geo[f]["m"]] for f in sorted(geo)]
        prod["collision.o3col"] = b.run("collision", products_real.COLLISION_BUILDER_VERSION,
                                        {"features": col_in, "frame": frame.digest, "physics": products_real.PHYSICS},
                                        lambda: products_real.collision_o3col(load_features(), frame))
        prov_in = {"features": [[f, by_fid[f].observation_id] for f in sorted(by_fid)],
                   "relations": [[r.relation_id, of, uf] for r, of, uf in resolved]}
        prod["provenance.json"] = b.run("provenance", products.PROVENANCE_BUILDER_VERSION, prov_in,
                                        lambda: products.provenance_doc(list(by_fid.items()), resolved))

        manifest = dependency_identity(region, inputs, b, namespace, frame, conv)
        manifest.update({
            "schema": "o3e.manifest", "schema_version": 1, "region": region["name"],
            "frame": {"digest": frame.digest, "record": frame.to_record()},
            "scene": {"digest": scene_d, "report": report},
            "identity": {"namespace": namespace, "registry_digest": registry.digest,
                         "assignment": [[o.observation_id, assignment[o.observation_id]]
                                        for o in sorted(obs, key=lambda o: o.observation_id)]},
            "observations": sorted(o.observation_id for o in obs),
            "relations": [r.relation_id for r, _, _ in resolved],
            "products": {n: {"digest": d, "size": b.cas.path(d).stat().st_size, "action_key": k}
                         for n, (d, k) in sorted(prod.items())},
        })
        assert set(manifest["products"]) == set(RELEASE_FILES)
        mhex = publish_release(b, manifest)
        registry.save(reg_path)
        purge_tmp(out)
        return {"release": mhex, "release_dir": str(out / "releases" / mhex), "executed": len(b.executed),
                "skipped": len(b.skipped), "executed_names": sorted(set(n.split(":")[0] for n in b.executed)),
                "features": len(by_fid), "relations": len(resolved), "stacked": len(own["stacked"]),
                "feature_counts": report["feature_counts"], "kind_counts": report["kind_counts"]}


def verify_region(region_path, out, data_root=DEFAULT_DATA_ROOT, namespace="o3e-default") -> dict:
    out = Path(out)
    rel = current_release(out)
    if rel is None or not rel.exists():
        return {"status": "MISSING", "problems": ["no CURRENT release"]}
    integ = verify_release(rel)
    if integ["status"] != "OK":
        return {"status": "CORRUPT", "problems": integ["problems"], "release": rel.name}
    region = load_region(region_path)
    conv = rd.RDConverter(region["params"]["geoid_offset_mm"])
    dep = dependency_identity(region, declared_inputs(region, data_root), Builder(out), namespace,
                              region_frame(region, conv), conv)
    diffs = check_stale(integ["manifest"], dep)
    reg = Registry.load(out / "state" / "registry.json", namespace)
    if reg.digest != integ["manifest"]["identity"]["registry_digest"]:
        diffs.append("registry")
    return {"status": "STALE" if diffs else "OK", "problems": diffs, "release": rel.name}


def write_run_log(out: Path, info: dict):
    atomic_write_bytes(Path(out) / "runs" / "last_run.json", json.dumps(info, sort_keys=True, indent=1).encode())
