"""WEB-5: derive a facade-observation file that keeps the OPEN facts and the facts of accepted fact-source keys only.

The BeamNG adapter's --facade-observations-open-only is all-or-nothing. The owner accepted the Mapillary photo facts
(requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, "(after WEB-4), owner answers") but not the MD iMAP parcel
facts, so the level is built from this derived file WITHOUT the open-only switch; the open-only gate (scan.py
accept_fact_sources) and attribution.build(accept_fact_sources=...) then judge the build report.
A fact is kept when its effective class is OPEN (as the adapter computes it: facade.fact_class) or when every id it
cites outside the release namespaces names an accepted key (scan.fact_accepted). Source records nobody cites any more
are removed. Pure data step: no adapter import beyond the class rule; output is deterministic.

    python -I -B -m compiler.web.obs_filter IN.json OUT.json --keys mapillary
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .scan import RELEASE_ID_NAMESPACES, fact_accepted


def _cited(f) -> set:
    return {n for n, sep, _ in (str(i).partition(":") for i in f.get("ids") or []) if sep and n not in RELEASE_ID_NAMESPACES}


def filter_doc(doc: dict, keys) -> tuple:
    """-> (new document, counts). Fails closed (ValueError) on a document that is not an observation file."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))   # the adapter's own layout (run.py)
    try:
        from beamng.facade import OBS_KIND, fact_class   # the ONE class rule (DEMO-30), not a copy
    finally:
        sys.path.pop(0)
    keys = tuple(sorted(set(keys)))
    if not isinstance(doc, dict) or doc.get("kind") != OBS_KIND or not isinstance(doc.get("buildings"), dict) \
            or not isinstance(doc.get("sources"), dict):
        raise ValueError(f"not an {OBS_KIND} file")
    for k in keys:
        if k not in doc["sources"]:
            raise ValueError(f"accepted key {k!r} is not a source of the file")
    out_b, n = {}, {"kept_open": 0, "kept_accepted": 0, "dropped": 0}
    for fid, b in doc["buildings"].items():
        facts = {}
        for name, f in (b.get("facts") or {}).items():
            if fact_class(f, doc["sources"]) == "OPEN":
                facts[name] = f
                n["kept_open"] += 1
            elif fact_accepted(f, keys):
                facts[name] = f
                n["kept_accepted"] += 1
            else:
                n["dropped"] += 1
        if facts:
            out_b[fid] = dict(b, facts=facts)
    used = set()
    for b in out_b.values():
        for f in b["facts"].values():
            used |= _cited(f)
    out = dict(doc, buildings=out_b, sources={k: v for k, v in doc["sources"].items() if k in used},
               producer=f"{doc.get('producer', '')} ; WEB-5 obs_filter: OPEN facts + accepted keys {list(keys)}".strip(" ;"))
    n["sources_removed"] = sorted(set(doc["sources"]) - set(out["sources"]))
    return out, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--keys", required=True, help="comma list of accepted fact-source keys")
    a = ap.parse_args(argv)
    keys = [k.strip() for k in a.keys.split(",") if k.strip()]
    doc, n = filter_doc(json.loads(Path(a.src).read_bytes()), keys)
    data = (json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode()
    out = Path(a.out)
    out.write_bytes(data)
    dig = hashlib.sha256(data).hexdigest()
    out.with_name(out.name + ".sha256").write_text(f"{dig}  {out.name}\n")
    print(json.dumps(dict(n, sha256=dig)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
