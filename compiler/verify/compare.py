"""VERIFY-2 V2: the comparison engine verify(baseline_release, layered_release, delta) -> Verdict (DESIGN.md 3.5).

Statuses: ACCEPT (every record of every product is bit-equal outside the Delta and every covered change satisfies its law),
REJECT (a decoded comparison found violations), REFUSE (a release or the Delta could not be decoded/validated: never a pass). There is no skip path:
every decoder exception, unsupported structure, owner-set difference, unknown file or exceeded time cap ends in REFUSE/REJECT. The engine reads ONLY
the released bytes (through release.py) and the Delta; it never reads compiler internals and never derives expected values."""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

import numpy as np

from .. import canon
from . import release as R
from .delta import Delta, DeltaError
from .laws import LAWS, Ctx, Violation

TIME_CAP_S = 600.0


def mechanism_digest() -> str:
    """V4: the structural import-closure digest of the ONE ENTRYPOINTS list (admission.py) + runtime identity; no hand list, no package-source hash"""
    from . import admission
    return admission.mechanism_digest()


# ---- manifest: what is compared, what is free, and why --------------------------------------------------------------------------------------
# config keys that differ BY CONSTRUCTION between a baseline and an experimental build: `ops` and `step_effects` (code digests of the ops layer's own
# steps, bound by the product comparison), the `ops` entry of `declarations`, and the region switches that enable an experimental family.
CONFIG_BY_CONSTRUCTION = frozenset({"ops", "step_effects"})
SWITCH_PARAMS = frozenset({"terrain_sculpt"})
MANIFEST_FREE_DOC = {
    "scene.digest": "CAS key of the encoded scene: a function of the ops; the scene's content is the product set, which is compared",
    "scene.report(rest)": "build-internal report (the in-memory twin of the products; only feature_counts is derivable and is checked per release)",
    "identity.ledger": "workspace history (obs -> feature id serials); ledger.json is re-hashed; ids are normalised away (identity = source key)",
    "adapter.version.code": "code digest of the adapters/steps of this build (the mechanism that produced it is pinned elsewhere: the verdict's mechanism digest)",
    "terms.step_effects": "evidence effect table of the ops steps; equals config.step_effects (checked per release)",
    "config.ops": "code digest of ops/merge.py + its closure at build time",
    "products.action_key": "build-action cache key of each product (a function of the action's inputs and code, not a property of the bytes); the bytes are compared",
    "inputs.ops": "the ops input entry (the layer itself; its digest is reported and bound to Delta.layer when that is a digest)",
}


def manifest_violations(m0: dict, m1: dict) -> list:
    """config / inputs / identity.namespace+selections of the two builds: every key equal except the declared by-construction set."""
    out = []

    def add(field, detail):
        out.append(Violation("MANIFEST_CONFIG", "manifest.json", ("G", "manifest"), field, detail))
    c0, c1 = dict(m0["config"]), dict(m1["config"])
    for k in CONFIG_BY_CONSTRUCTION:
        c0.pop(k, None)
        c1.pop(k, None)
    for part, drop in (("params", SWITCH_PARAMS), ("declarations", {"ops"})):
        d0, d1 = dict(c0.pop(part, {}) or {}), dict(c1.pop(part, {}) or {})
        for k in drop:
            d0.pop(k, None)
            d1.pop(k, None)
        for k in sorted(set(d0) | set(d1)):
            if (k in d0) != (k in d1) or canon.digest_obj(d0.get(k)) != canon.digest_obj(d1.get(k)):
                add(f"config.{part}.{k}", "differs between the builds (only the experimental switches and the ops entry may differ)")
    for k in sorted(set(c0) | set(c1)):
        if canon.digest_obj(c0.get(k)) != canon.digest_obj(c1.get(k)):
            add(f"config.{k}", "differs between the builds")
    i0 = {str(i.get("name", "?" + canon.digest_obj(i))): i for i in m0["inputs"] if i.get("name") != "ops"}
    i1 = {str(i.get("name", "?" + canon.digest_obj(i))): i for i in m1["inputs"] if i.get("name") != "ops"}
    for k in sorted(set(i0) | set(i1)):
        if i0.get(k) != i1.get(k):
            add(f"inputs.{k}", "input differs between the builds (different source data, or an input added/dropped)")
    for k in ("namespace", "selections"):
        if m0["identity"].get(k) != m1["identity"].get(k):
            add(f"identity.{k}", "differs between the builds")
    return out


@dataclass
class Verdict:
    status: str
    violations: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    delta_digest: str = ""
    timing_s: float = 0.0
    load_s: float = 0.0
    meta: dict = field(default_factory=dict)        # run facts that are NOT part of the verdict digest (cache hit/miss, timings)

    @property
    def ok(self):
        return self.status == "ACCEPT"

    def to_record(self, with_timing=True):
        r = {"status": self.status, "violations": [v.to_record() for v in self.violations], "stats": self.stats, "delta": self.delta_digest,
             "mechanism": mechanism_digest()}
        r["digest"] = canon.digest_obj(r)
        if with_timing:
            r["timing_s"] = round(self.timing_s, 3)
            r["load_s"] = round(self.load_s, 3)
            r["meta"] = self.meta
        return r

    def digest(self):
        return self.to_record(False)["digest"]


def _load(x, cache_dir=None, stats=None):
    if isinstance(x, R.Release):
        return x
    if cache_dir is not None:
        from . import cache
        return cache.load(x, cache_dir, stats=stats)
    return R.load_release(x)


def _array_loc(rec0, rec1, f):
    v0, v1 = rec0.values.get(f), rec1.values.get(f)
    if isinstance(v0, np.ndarray) and isinstance(v1, np.ndarray):
        if v0.shape != v1.shape:
            return f"shape {v0.shape} -> {v1.shape}"
        a, b = np.ascontiguousarray(v0), np.ascontiguousarray(v1)
        d = (a.view(np.uint8).reshape(len(a), -1) != b.view(np.uint8).reshape(len(b), -1)).any(axis=1) if a.ndim >= 1 and len(a) else np.zeros(0, bool)
        if d.any():
            i = int(np.flatnonzero(d)[0])
            return f"first differing index {i} ({int(d.sum())} of {len(d)} rows): {a[i].tolist()} -> {b[i].tolist()}"
    return ""


def _resolve(delta, r0, ctx):
    """-> {(product, owner): entry index}; refuses (DeltaError) when two entries cover one (owner, product)"""
    cover = {}
    for i, e in enumerate(delta.entries):
        law = LAWS[e.law]
        prods = e.products or tuple(sorted(law.free_products))
        s = e.selector
        if "report" in s:
            owners = {o for (p_, o) in r0.records if p_ == s["report"] and o[:2] in (("R", "stacked"), ("R", "stats"))}
        elif "keys" in s:
            owners = {("F", c, f"{src}\x1f{k}") for c, src, k in s["keys"]}
            owners = {o for o in owners if ("features.arrow", o) in r0.records}
        else:
            import shapely
            poly = shapely.polygons(np.asarray(s["polygon_mm"], float) / 1000.0)
            owners = set()
            for o in r0.owners("features.arrow"):
                if o[1] not in s["classes"]:
                    continue
                q = r0.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)
                if len(q):
                    e3 = ctx.enu("features.arrow", q)
                    if shapely.intersects_xy(poly, e3[:, 0], e3[:, 1]).any():
                        owners.add(o)
        for o in owners:
            for p in prods:
                if (p, o) in cover:
                    raise DeltaError(f"owner {R.owner_str(o)} product {p} is covered by entries {cover[(p, o)]} and {i} (overlap)")
                cover[(p, o)] = i
    return cover


def verify(baseline, layered, delta=None, time_cap_s: float = TIME_CAP_S, cache_dir=None) -> Verdict:
    t0 = time.time()
    delta = delta if delta is not None else Delta.empty()
    v = Verdict("REFUSE", delta_digest=delta.digest())
    viol = []

    def done(status):
        v.status = status
        v.violations = sorted(viol, key=Violation.key)
        v.timing_s = time.time() - t0
        return v

    def timeout():
        if time.time() - t0 > time_cap_s:
            viol.append(Violation("TIME_CAP", "-", ("G", "verify"), "-", f"wall-clock cap {time_cap_s}s exceeded"))
            return True
        return False

    try:
        cstat = {}
        r0 = _load(baseline, cache_dir, cstat)
        c0 = cstat.pop("cache", "-")
        r1 = _load(layered, cache_dir, cstat)
        v.meta["cache"] = {"baseline": c0, "layered": cstat.get("cache", "-")} if cache_dir is not None else "off"
    except R.ReleaseRefusal as e:
        viol.append(Violation(e.code, e.product, ("G", "release"), "-", e.detail))
        return done("REFUSE")
    except Exception as e:                                                   # noqa: BLE001 fail closed: an undecodable release is never a pass
        viol.append(Violation("DECODER_ERROR", "-", ("G", "release"), "-", f"{type(e).__name__}: {e}"))
        return done("REFUSE")
    v.load_s = time.time() - t0
    # structure: products, frame, manifest static part
    if r0.products != r1.products:
        viol.append(Violation("PRODUCT_SET", "-", ("G", "manifest"), "products", f"{sorted(r0.products)} != {sorted(r1.products)}"))
        return done("REJECT")
    if r0.frame_digest != r1.frame_digest or r0.frame_record != r1.frame_record:
        viol.append(Violation("FRAME", "manifest.json", ("G", "manifest"), "frame", f"frame digest {r0.frame_digest} != {r1.frame_digest}"))
        return done("REJECT")
    for k in R.MANIFEST_STATIC:
        if r0.manifest_static[k] != r1.manifest_static[k]:
            viol.append(Violation("MANIFEST", "manifest.json", ("G", "manifest"), k, "differs between the two builds"))
    viol += manifest_violations(r0.manifest, r1.manifest)
    v.stats["manifest_free_changed"] = sorted(k for k in r0.manifest_free if r0.manifest_free[k] != r1.manifest_free[k])
    if delta.layer.startswith("sha256:") and not any(i.get("name") == "ops" and i.get("digest") == delta.layer for i in r1.manifest["inputs"]):
        viol.append(Violation("DELTA_LAYER", "manifest.json", ("G", "manifest"), "inputs.ops", "Delta.layer is a digest that is not the digest of the layered build's ops input"))
    try:
        ctx = Ctx(r0, r1)
        cover = _resolve(delta, r0, ctx)
    except DeltaError as e:
        viol.append(Violation("DELTA_INVALID", "-", ("G", "delta"), "-", str(e)))
        return done("REFUSE")
    keys = set(r0.records) | set(r1.records)
    changed, covered_n = 0, 0
    per_product = {}
    covered_owners = {}
    for (product, owner) in sorted(keys, key=lambda k: (k[0], k[1])):
        a, b = r0.records.get((product, owner)), r1.records.get((product, owner))
        pp = per_product.setdefault(product, {"records": 0, "changed": 0, "covered": 0})
        if a is None or b is None:
            viol.append(Violation("OWNER_SET", product, owner, "-", "owner exists only in the " + ("layered" if a is None else "baseline") + " build"))
            continue
        pp["records"] += 1
        if a.digest() == b.digest():
            continue
        changed += 1
        pp["changed"] += 1
        ei = cover.get((product, owner))
        if ei is None:
            diff = sorted(k for k in set(a.fields) | set(b.fields) if a.fields.get(k) != b.fields.get(k))
            loc = "; ".join(f"{f}: {_array_loc(a, b, f)}" if _array_loc(a, b, f) else f for f in diff[:4])
            viol.append(Violation("UNCOVERED_CHANGE", product, owner, ",".join(diff[:6]), f"changed outside the Delta ({loc})"))
            continue
        covered_n += 1
        pp["covered"] += 1
        e = delta.entries[ei]
        covered_owners.setdefault(ei, []).append(owner)
        try:
            viol += LAWS[e.law].check(ctx, owner, product, a, b, e.params)
        except Exception as ex:                                              # noqa: BLE001 a law that cannot decide refuses
            viol.append(Violation("LAW_ERROR", product, owner, "-", f"{type(ex).__name__}: {ex}"))
        if timeout():
            return done("REFUSE")
    for ei, owners in sorted(covered_owners.items()):
        e = delta.entries[ei]
        try:
            viol += LAWS[e.law].post(ctx, [(o, ei) for o in sorted(set(owners))], None)
        except Exception as ex:                                              # noqa: BLE001
            viol.append(Violation("LAW_ERROR", "-", ("G", "post"), "-", f"{type(ex).__name__}: {ex}"))
    v.stats.update({"records": len(keys), "changed": changed, "covered_changed": covered_n, "per_product": per_product,
                    "roundtrip": sorted(set(r0.roundtrip) & set(r1.roundtrip)), "ledger": "exempt (workspace history, not a product; digest re-hashed)"})
    return done("REJECT" if viol else "ACCEPT")
