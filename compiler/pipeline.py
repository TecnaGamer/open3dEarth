"""Compile orchestration: adapter -> observations -> identity -> feature records -> ownership gate ->
independent products -> manifest -> atomic release. Commit order: blobs, release dir, CURRENT, registry."""
from __future__ import annotations

import json
from pathlib import Path

from . import COMPILER_VERSION, canon, products
from .adapters import SyntheticAdapter
from .build import Builder, RELEASE_FILES, check_stale, current_release, publish_release, verify_release
from .coordinates import FrameError
from .identity import IdentityError, Registry
from .ownership import Claim, Crossing, OwnershipError, VALIDATOR_VERSION, validate
from .store import OutputLock, purge_tmp, atomic_write_bytes

def _builders() -> dict:
    # read at call time so a version bump (or a test monkeypatch) is picked up
    return {"feature": products.FEATURE_BUILDER_VERSION, "features": products.FEATURES_BUILDER_VERSION,
            "ownership": VALIDATOR_VERSION, "visual": products.VISUAL_BUILDER_VERSION,
            "collision": products.COLLISION_BUILDER_VERSION, "provenance": products.PROVENANCE_BUILDER_VERSION}


def dependency_identity(adapter, builder: Builder, namespace: str) -> dict:
    return {"compiler": COMPILER_VERSION, "tools": builder.tools,
            "adapter": {"id": adapter.adapter_id, "version": adapter.adapter_version},
            "inputs": sorted(adapter.declared_inputs(), key=lambda d: d["name"]),
            "builders": _builders(), "config": {"registry_namespace": namespace}}


def compile_fixture(spec_path: Path, out: Path, namespace: str = "o3e-default", observation_order=None) -> dict:
    """observation_order: optional callable(list) -> list used by tests to permute adapter output."""
    out = Path(out)
    with OutputLock(out):
        purge_tmp(out)
        b = Builder(out)
        adapter = SyntheticAdapter(spec_path)
        frame = adapter.frame()
        obs = adapter.observations()
        rels = adapter.relations()
        if observation_order:
            obs = observation_order(list(obs))
            rels = observation_order(list(rels))
        for o in obs:
            if o.frame_digest != frame.digest:
                raise FrameError(f"observation {o.observation_id} in a different frame (no transformation in M0)")

        reg_path = out / "state" / "registry.json"
        registry = Registry.load(reg_path, namespace)
        assignment = registry.assign(obs)
        by_fid = {}
        for o in obs:
            fid = assignment[o.observation_id]
            if fid in by_fid:
                raise IdentityError(f"UNRESOLVED_MULTI_OBSERVATION: {fid} has several geometry observations "
                                    "(fusion not implemented in M0)")
            by_fid[fid] = o

        def fid_of(source_key):
            fid = registry.extmap.get(tuple(source_key))
            if fid is None or fid not in by_fid:
                raise IdentityError(f"relation references unknown feature {source_key}")
            return fid
        resolved_rels = sorted(((r, fid_of(r.over), fid_of(r.under)) for r in rels), key=lambda x: x[0].relation_id)

        # per-feature authoritative records (fine-grained incremental unit)
        feat_digests = {}
        for fid in sorted(by_fid):
            o = by_fid[fid]
            d, _ = b.run(f"feature:{fid}", products.FEATURE_BUILDER_VERSION,
                         {"feature_id": fid, "observation": o.observation_id, "frame": frame.digest},
                         lambda o=o, fid=fid: products.feature_record(fid, o, frame.digest))
            feat_digests[fid] = d
        feat_inputs = [[fid, feat_digests[fid]] for fid in sorted(feat_digests)]
        # Declared-input projections: a builder may read ONLY the fields its action key covers.
        geo = {fid: {"geometry": by_fid[fid].geometry_digest, "class": by_fid[fid].feature_class,
                     "kind": by_fid[fid].kind.value} for fid in by_fid}
        features_cache = {}

        def load_features(fields):
            if not features_cache:
                features_cache["v"] = [products.parse_feature(b.cas.get(feat_digests[f])) for f in sorted(feat_digests)]
            keep = ("feature_id", "positions_q", "triangles") + tuple(fields)
            return [{k: f[k] for k in keep} for f in features_cache["v"]]

        # ownership gate (reads geometry + class only)
        crossings = [Crossing(of, uf, r.min_clearance_mm, r.relation_id) for r, of, uf in resolved_rels]

        def run_ownership():
            claims = [Claim(f["feature_id"], f["class"], frame.ecef_q_to_local(f["positions_q"])[f["triangles"]])
                      for f in load_features(["class"])]
            return canon.canonical_bytes(validate(claims, crossings))
        x_inputs = [[c.relation_id, c.over, c.under, c.min_clearance_mm] for c in crossings]
        own_in = [[f, geo[f]["geometry"], geo[f]["class"]] for f in sorted(geo)]
        own_d, own_k = b.run("ownership", VALIDATOR_VERSION, {"features": own_in, "crossings": x_inputs,
                                                              "frame": frame.digest}, run_ownership)
        report = json.loads(b.cas.get(own_d))
        if report["status"] != "OK":
            raise OwnershipError(report)

        prod = {}
        prod["features.json"] = b.run("features", products.FEATURES_BUILDER_VERSION, {"features": feat_inputs},
                                      lambda: products.features_doc([b.cas.get(feat_digests[f]) for f in sorted(feat_digests)]))
        prod["ownership.json"] = (own_d, own_k)
        vis_in = [[f, geo[f]["geometry"], geo[f]["class"], geo[f]["kind"]] for f in sorted(geo)]
        prod["visual.glb"] = b.run("visual", products.VISUAL_BUILDER_VERSION,
                                   {"features": vis_in, "frame": frame.digest, "palette": products.PALETTE},
                                   lambda: products.visual_glb(load_features(["class", "kind"]), frame))
        col_in = [[f, geo[f]["geometry"], geo[f]["class"]] for f in sorted(geo)]
        prod["collision.o3col"] = b.run("collision", products.COLLISION_BUILDER_VERSION,
                                        {"features": col_in, "frame": frame.digest, "physics": products.PHYSICS},
                                        lambda: products.collision_o3col(load_features(["class"]), frame))
        prov_inputs = {"features": [[fid, by_fid[fid].observation_id] for fid in sorted(by_fid)],
                       "relations": [[r.relation_id, of, uf] for r, of, uf in resolved_rels]}
        prod["provenance.json"] = b.run("provenance", products.PROVENANCE_BUILDER_VERSION, prov_inputs,
                                        lambda: products.provenance_doc(list(by_fid.items()), resolved_rels))

        dep = dependency_identity(adapter, b, namespace)
        manifest = dict(dep)
        manifest.update({
            "schema": "o3e.manifest", "schema_version": 1, "fixture": adapter.spec["name"],
            "frame": {"digest": frame.digest, "record": frame.to_record()},
            "identity": {"namespace": namespace, "registry_digest": registry.digest,
                         "assignment": [[o.observation_id, assignment[o.observation_id]]
                                        for o in sorted(obs, key=lambda o: o.observation_id)]},
            "observations": sorted(o.observation_id for o in obs),
            "relations": [r.relation_id for r, _, _ in resolved_rels],
            "products": {name: {"digest": d, "size": b.cas.path(d).stat().st_size, "action_key": k}
                         for name, (d, k) in sorted(prod.items())},
        })
        assert set(manifest["products"]) == set(RELEASE_FILES)
        mhex = publish_release(b, manifest)
        registry.save(reg_path)          # after CURRENT: a crash before this replays deterministically
        purge_tmp(out)
        result = {"release": mhex, "release_dir": str(out / "releases" / mhex), "executed": b.executed,
                  "skipped": b.skipped, "features": len(by_fid), "stacked": len(report["stacked"])}
        return result


def verify(spec_path: Path, out: Path, namespace: str = "o3e-default") -> dict:
    rel = current_release(out)
    if rel is None or not rel.exists():
        return {"status": "MISSING", "problems": ["no CURRENT release"]}
    integ = verify_release(rel)
    if integ["status"] != "OK":
        return {"status": "CORRUPT", "problems": integ["problems"], "release": rel.name}
    manifest = integ["manifest"]
    adapter = SyntheticAdapter(spec_path)
    dep = dependency_identity(adapter, Builder(out), namespace)
    diffs = check_stale(manifest, dep)
    reg = Registry.load(Path(out) / "state" / "registry.json", namespace)
    if reg.digest != manifest["identity"]["registry_digest"]:
        diffs.append("registry")
    return {"status": "STALE" if diffs else "OK", "problems": diffs, "release": rel.name}


def write_run_log(out: Path, info: dict):
    """Non-authoritative timing record (never content-addressed)."""
    atomic_write_bytes(Path(out) / "runs" / "last_run.json", json.dumps(info, sort_keys=True, indent=1).encode())
