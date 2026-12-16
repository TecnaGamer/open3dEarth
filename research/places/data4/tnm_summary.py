"""DATA-4: summarize the TNM listing (tnm_list.py output) by project; print per-project counts, bytes, dates, and
bbox union. Run: python -I tnm_summary.py <tnm_api_dir>   (reads untrusted JSON only)."""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path


def project(it):
    u = it.get("downloadURL") or ""
    m = re.search(r"/Projects/([^/]+)/(?:([^/]+)/)?(?:LAZ|TIFF|las|laz)/", u)
    if m:
        return m.group(1) + ("/" + m.group(2) if m.group(2) else "")
    return "?" + it.get("title", "")


def main(root):
    root = Path(root)
    for tag in ("lpc", "dem1m"):
        items = json.loads((root / tag / "items.json").read_text())
        by = defaultdict(list)
        for it in items:
            by[project(it)].append(it)
        print(f"== {tag}: {len(items)} items, {len(by)} projects")
        for p, L in sorted(by.items(), key=lambda kv: -len(kv[1])):
            b = sum(int(x.get("sizeInBytes") or 0) for x in L)
            bb = [x["boundingBox"] for x in L]
            pub = sorted({x.get("publicationDate") for x in L})
            fmt = sorted({x.get("format") for x in L})
            print(f"  {p}: n={len(L)} bytes={b} ({b / 1e9:.2f} GB) pub={pub[0]}..{pub[-1]} fmt={fmt} "
                  f"bbox=({min(q['minX'] for q in bb):.4f},{min(q['minY'] for q in bb):.4f},"
                  f"{max(q['maxX'] for q in bb):.4f},{max(q['maxY'] for q in bb):.4f}) "
                  f"zero_size={sum(1 for x in L if not x.get('sizeInBytes'))} "
                  f"md5={sum(1 for x in L if x.get('md5') or x.get('checksum'))}")
        print("  keys:", sorted(items[0].keys()))


if __name__ == "__main__":
    main(sys.argv[1])
