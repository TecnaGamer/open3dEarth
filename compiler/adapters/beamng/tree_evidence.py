"""FELLS-1 (DESIGN_FELLS1.md): leave released trees out of a package when their existence is not credible.

A release may carry tree instances whose existence is INFERRED from a rule (e.g. leaf-off lidar without a building
class: many candidates are vehicles, roof parts or masts). Two modes, both opt-in:
  "all"          every released tree instance is left out;
  "unconfirmed"  only trees confirmed by an evidence file (kind o3e-tree-evidence@1, written by
                 tools/beamng/place_evidence.py trees) stay; every other released tree is left out.
A left-out tree loses its visual instance AND its released trunk-proxy collision (the build drops both; one id set).
The evidence file must be for this release's frame and may only name tree features of this release (fail closed).
"""
from __future__ import annotations

from pathlib import Path

from . import spec as SP

KIND = "o3e-tree-evidence@1"
MODES = ("all", "unconfirmed")


def _tree_ids(rel) -> set:
    return {r["feature_id"] for r in rel.instances["rows"] if r["class"] == "tree"}


def dropped_trees(rel, mode, evidence=None) -> dict:
    """-> {"ids": set of left-out tree feature ids, "report": dict}."""
    if mode not in MODES:
        raise ValueError(f"unknown tree drop mode {mode!r} (one of {MODES})")
    trees = _tree_ids(rel)
    rep = {"mode": mode, "released": len(trees)}
    if mode == "all":
        if evidence is not None:
            raise ValueError("--drop-trees all takes no evidence file")
        keep = set()
        rep["rule"] = "every released tree left out (existence not credible enough for this build)"
    else:
        if evidence is None:
            raise ValueError("--drop-trees unconfirmed needs --tree-evidence")
        doc = SP.parse(SP.read_bytes(evidence), Path(evidence).name)
        if not isinstance(doc, dict) or doc.get("kind") != KIND:
            raise ValueError(f"not an {KIND} file")
        if doc.get("frame") != rel.frame_digest:
            raise ValueError(f"tree evidence is for frame {doc.get('frame')!r}, not {rel.frame_digest!r}")
        conf = doc.get("confirmed")
        if not isinstance(conf, dict) or not all(isinstance(k, str) for k in conf):
            raise ValueError("tree evidence 'confirmed' must be an object keyed by feature id")
        unknown = set(conf) - trees
        if unknown:
            raise ValueError(f"tree evidence confirms features that are not released trees: {sorted(unknown)[:5]}")
        keep = set(conf)
        rep["rule"] = str(doc.get("rule", ""))[:400]
        rep["evidence_file"] = Path(evidence).name
    gone = trees - keep
    rep.update(kept=len(keep), left_out=len(gone))
    return {"ids": gone, "report": rep}


def readme_lines(rep) -> list:
    return ["", "## Released trees left out (FELLS-1, opt-in `--drop-trees`)",
            f"- {rep['left_out']} of {rep['released']} released trees are NOT in this package (mode `{rep['mode']}`: "
            f"{rep['rule']}). Their trunk-proxy collision is removed too ({rep.get('collision_tris_removed', 0)} "
            "triangles), so real trees among them are missing and cannot be hit.",
            f"- Kept: {rep['kept']}. Why: the release's trees are leaf-off lidar candidates whose existence is "
            "INFERRED; many are vehicles, roof parts or masts (see the place handoff)."]
