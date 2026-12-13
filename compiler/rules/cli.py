"""`python -m compiler registry check|list|explain|pin|harvest`. Exit 0 OK, 1 violations, 2 usage/unknown id."""
from __future__ import annotations

import argparse
import json
import sys

from . import registry as R


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="compiler registry", description="knob registry (EDIT-16 R0)")
    sub = ap.add_subparsers(dest="rc", required=True)
    sub.add_parser("check", help="coverage check: every region param / tuning constant is registered, exempt or legacy; ratchet")
    ls = sub.add_parser("list", help="list registered knobs")
    ls.add_argument("--adapter", default=None, help="only this adapter section (default: core)")
    ls.add_argument("--all", action="store_true", help="core and every adapter")
    ls.add_argument("--json", action="store_true")
    ex = sub.add_parser("explain", help="entry, readers, region-file values for a knob id or a constant file:NAME")
    ex.add_argument("id")
    pn = sub.add_parser("pin", help="show or (--write) update registry.pin after a reviewed edit")
    pn.add_argument("--write", action="store_true")
    sub.add_parser("harvest", help="read-only: what the scan finds that the registry does not cover")
    a = ap.parse_args(argv)
    data = R.load()
    reg, cons = data["registry"], data["constants"]
    if a.rc == "check":
        v = R.check(data=data)
        for m in v:
            print("FAIL " + m)
        sc = R.scan()
        print(f"registry: {len(reg['core'])} core knobs, {sum(len(x) for x in reg['adapters'].values())} adapter knobs; "
              f"constants: {len(sc['constants'])} scanned, {len(cons['exempt'])} exempt, {len(cons['legacy'])} legacy "
              f"(ratchet {data['ratchet']['legacy_count']}); violations: {len(v)}")
        return 1 if v else 0
    if a.rc == "list":
        rows = [(ad, k) for ad, k in R.all_knobs(reg) if a.all or ad == a.adapter]
        if a.json:
            print(json.dumps([dict(k, section=ad or "core") for ad, k in rows], indent=1, sort_keys=True))
        else:
            for ad, k in rows:
                print(f"{(ad or 'core'):8} {k['kind']:8} {k['type']:6} {k['status']:8} {k['id']}  default={json.dumps(k['default'])}")
        return 0
    if a.rc == "explain":
        sc, rk = R.scan(), R.region_keys()
        hit = [(ad, k) for ad, k in R.all_knobs(reg) if k["id"] == a.id or k.get("symbol") == a.id]
        if hit:
            ad, k = hit[0]
            print(json.dumps(dict(k, section=ad or "core"), indent=1, sort_keys=True))
            info = sc["params"].get(k["id"])
            if info:
                print("readers: " + ", ".join(info["readers"]))
                print("code defaults seen: " + json.dumps(info["defaults"]))
            if k["id"] in rk:
                print("set in region files: " + ", ".join(rk[k["id"]]))
            return 0
        if a.id in cons["exempt"]:
            print(f"{a.id}: exempt ({cons['exempt'][a.id]})")
            return 0
        if a.id in cons["legacy"]:
            print(f"{a.id}: legacy-pending (line {sc['constants'].get(a.id)}); not yet a registered knob")
            return 0
        print(f"unknown id {a.id!r}", file=sys.stderr)
        return 2
    if a.rc == "pin":
        d = R.digest(reg, cons)
        if a.write:
            (R.HERE / "registry.pin").write_text(d + "\n")
        print(d)
        return 0
    if a.rc == "harvest":
        sc, rk = R.scan(), R.region_keys()
        have = {k["id"] for _, k in R.all_knobs(reg)}
        miss = sorted((set(sc["params"]) | set(rk)) - have)
        un = sorted(s for s in sc["constants"] if s not in set(cons["legacy"]) | set(cons["exempt"])
                    | {k.get("symbol") for _, k in R.all_knobs(reg)})
        print(f"unregistered params: {miss}\nunclassified constants: {un}")
        return 0
    return 2
