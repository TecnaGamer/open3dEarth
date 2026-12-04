"""REF-2: region-config switch `params.refline_decks: true` -> the profile's scene builder output is post-processed by
the reference-line integration (compiler/real/refline/integrate.py; design compiler/real/DESIGN_REF2.md).

The base builders (scene.SceneBuilder / scene_no.NorwaySceneBuilder) are not modified: this wrapper runs them, then
replaces every accepted configured deck/approach group by ONE reference-line owner. Groups that the mechanism cannot
own are rejected with a declared reason and keep their M2-c geometry (report.refline.rejected)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .. import canon
from ..observations import Kind, Relation

STEP_EVIDENCE = {
    "refline-plan": "INFERS",       # C2 smoothing of an observed centreline (max deviation recorded per group)
    "refline-profile": "INFERS",    # joint robust fit z(s, t) = a + b t + c t^2 to observations (stats per group)
    "refline-mesh": "INFERS",       # strip mesh on the shared station / lateral node grid
    "refline-slab": "INFERS",       # deck slab: thickness(s) = clip(clearance - gap, 0, max), underside + fascias
    "refline-conform": "INFERS",    # level-0 boundary vertices on the refline outer edge take the edge height
    "refline-cut": "PRESERVES",     # level-0 triangles cut by the contact region; kept part re-triangulated exactly
}


def refline_code_digest() -> str:
    """The refline package is outside compiler/real/*.py (pipeline_real.code_digest): key it explicitly."""
    d = Path(__file__).resolve().parent / "refline"
    return canon.digest_obj([[p.name, canon.digest_bytes(p.read_bytes())] for p in sorted(d.glob("*.py"))])


def enabled(region: dict) -> bool:
    return bool(region.get("params", {}).get("refline_decks"))


def apply(builder, feats, rels, report, data_root):
    """Post-process one base builder's output (its inputs/provenance are read from the live builder)."""
    from .refline import integrate as I
    from .refline import scene_sites as S
    from .scene import SceneFeature
    region = builder.region
    spec = region["params"].get("refline_sites", {})
    data_root = Path(data_root)
    if region.get("profile", "nl") == "no":
        sites, skipped = S.no_sites(builder, feats, spec, data_root)
        deck_t = region["params"].get("deck_thickness_mm", 1000) / 1000.0
    else:
        sites, skipped = S.nl_sites(builder, feats, spec, data_root)
        deck_t = 1.0
    gap = region["params"].get("refline_gap_mm", 200) / 1000.0
    P = I.Params(gap_m=gap, slab_max_m=deck_t, pier_gap_m=region["params"].get("pier_top_gap_mm", 51) / 1000.0,
                 deck_sep_m=deck_t + gap)
    clr = region["params"]["min_gap_mm"] // 2

    def crossing(over, under):
        prov = over.prov.with_step("clearance-policy@1")
        return Relation("crossing", (over.source_id, over.key), (under.source_id, under.key), clr, Kind.INFERRED,
                        prov, (("order", Kind.INFERRED), ("clearance", Kind.INFERRED)))
    gate = window_gate_fn(region)
    feats, rels, report = I.integrate(feats, rels, report, sites, SceneFeature, P, crossing_prov=crossing, gate=gate)
    report["refline"]["skipped"] = skipped
    report["refline"]["mechanism"] = "REF-2 reference-line groups (compiler/real/DESIGN_REF2.md)"
    counts, kinds = {}, {}
    for f in feats:
        counts[f.cls] = counts.get(f.cls, 0) + 1
        kinds[f.kind.value] = kinds.get(f.kind.value, 0) + 1
    report["feature_counts"] = dict(sorted(counts.items()))
    report["kind_counts"] = dict(sorted(kinds.items()))
    report["relations"] = len(rels)
    return feats, rels, report


def window_gate_fn(region):
    """The exact ownership gate on shipped quanta (same converter, frame and degenerate-triangle rule as the
    compile), applied to a window of features: used to reject a group the mechanism cannot own, never to accept a
    release (the release gate runs in pipeline_real on every claim)."""
    from .. import ownership_exact
    from ..ownership_exact import Claim
    from . import pipeline_real as PR
    conv = PR.make_converter(region)
    frame = PR.region_frame(region, conv)
    line = set(PR.scene_module(region).LINE_CLASSES)

    def gate(win):
        claims = []
        for i, f in enumerate(win):
            if f.cls in line or not len(f.tris):
                continue
            q = conv.to_ecef_q(f.verts)
            t = np.asarray(f.tris, np.int64)
            t = t[~PR.exactly_degenerate(q, t)]
            if len(t):
                claims.append(Claim(f"{f.source_id}|{f.key}", f.cls, q, t))
        return ownership_exact.validate(claims, [], frame)
    return gate


def wrap(base_cls, data_root):
    """Builder class with the base's interface: run() -> (features, relations, report)."""
    class RefLineBuilder(base_cls):
        def run(self):
            feats, rels, report = super().run()
            if not enabled(self.region):
                return feats, rels, report
            return apply(self, feats, rels, report, data_root)
    RefLineBuilder.__name__ = "RefLine" + base_cls.__name__
    return RefLineBuilder
