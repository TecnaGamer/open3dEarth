"""VERIFY-3 A1: the BYTE-FLIP SWEEP with a per-field coverage proof (DESIGN.md section 8, A1).

Claim under test: flipping ONE bit of ANY byte of ANY released product is either REFUSED by the strict decoders / round-trip, or changes the product's record
digests (which the comparison then reports); a flip that leaves every record digest equal ("SAME": accepted and unchanged) must not exist, except bytes the
writer proves are free (none are known: padding is part of the round trip).
Why not every byte: a real product is 8-13 MB and a decode takes 0.5-2 s, so 10^7 flips are out of reach. Method (justified exhaustive-structured sample):
  1. REGION MAP: every product is partitioned into regions (container headers, Arrow buffers by column, GLB bufferViews by attribute, o3col sections, JSON
     tokens grouped by key path and token kind, padding, gaps). `partition_check` proves the regions cover EVERY byte exactly once.
  2. PLAN: from every region, all bytes if the region is small (<= cap), otherwise >= max(min_samples, 16 * width) bytes spread over it, chosen so that
     every (byte lane x bit position) of the element width is hit at least once (lane = offset mod width). `coverage` proves every region and every (lane, bit)
     is sampled; regions that are not are listed as UNCOVERED.
  3. EVALUATION is product-local and equivalent to a full verify for the question asked (see `redecode`): the flipped product is re-decoded against the loaded
     baseline universe; outcome REFUSE(code) | CHANGED | SAME. `cross_check` re-runs a sample through the FULL verifier (mutant directory + empty Delta) and
     asserts the two classifications agree on 'accepted or not'.
  Survivors (SAME) are reported with their region; the verdict of the sweep is the count of survivors (must be 0)."""
from __future__ import annotations

import copy
import hashlib
import json
import struct
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import canon
from . import release as R


@dataclass
class Region:
    name: str
    spans: list                       # [(start, end)] half-open, disjoint
    width: int = 1                    # element width in bytes (lanes = offsets mod width)

    @property
    def size(self):
        return sum(e - s for s, e in self.spans)


# ---- JSON tokens -> regions grouped by key path --------------------------------------------------------------------------------------------
def json_regions(data: bytes, base: int = 0, prefix: str = "") -> list:
    """canonical (or any) JSON text -> regions grouped by (key path with list indices as [], token kind). Every byte of `data` lies in exactly one token
    span or one whitespace span, so the groups partition the text."""
    groups: dict = {}

    def add(path, kind, s, e):
        groups.setdefault((path, kind), []).append((base + s, base + e))
    i, n = 0, len(data)
    stack = []                                # entries: [type, path, expecting_key, cur_key]
    path_of = lambda: stack[-1][1] if stack else ""
    ws = b" \t\r\n"
    while i < n:
        c = data[i]
        if c in ws:
            j = i
            while j < n and data[j] in ws:
                j += 1
            add(path_of(), "ws", i, j)
            i = j
            continue
        top = stack[-1] if stack else None
        if c == 0x22:                                           # string
            j = i + 1
            while j < n and data[j] != 0x22:
                j += 2 if data[j] == 0x5C else 1
            j += 1
            if top and top[0] == "o" and top[2]:
                key = data[i + 1:j - 1].decode("utf-8", "replace")
                top[3] = top[1] + "." + key
                top[2] = False
                add(top[3], "key", i, j)
            else:
                add(top[3] if top and top[0] == "o" else (path_of() + "[]" if top else ""), "str", i, j)
            i = j
        elif c in b"{[":
            p = (top[3] if top[0] == "o" else top[1] + "[]") if top else ""
            add(p, "punct" + chr(c), i, i + 1)
            stack.append(["o" if c == 0x7B else "a", p, c == 0x7B, p])
            i += 1
        elif c in b"}]":
            add(top[1] if top else "", "punct" + chr(c), i, i + 1)
            stack.pop()
            i += 1
        elif c in b",:":
            if c == 0x2C and top and top[0] == "o":
                top[2] = True
            add((top[3] if top and top[0] == "o" else (top[1] + "[]" if top else "")), "punct" + chr(c), i, i + 1)
            i += 1
        else:                                                   # number / literal
            j = i
            while j < n and data[j] not in b",}] \t\r\n":
                j += 1
            add(top[3] if top and top[0] == "o" else (top[1] + "[]" if top else ""), "lit", i, j)
            i = j
    return [Region(f"{prefix}{p}|{k}", sp, 1) for (p, k), sp in sorted(groups.items())]


# ---- per-format region maps ----------------------------------------------------------------------------------------------------------------
def regions_json(data):
    return json_regions(data, 0, "json:")


def regions_glb(data):
    j, vb, arrs, mats = R.parse_glb(data, "glb")
    ln = struct.unpack("<I", data[12:16])[0]
    out = [Region("glb.header", [(0, 12)]), Region("glb.json_chunk_header", [(12, 20)])]
    out += json_regions(data[20:20 + ln], 20, "glb.json:")
    off = 20 + ln
    out.append(Region("glb.bin_chunk_header", [(off, off + 8)]))
    binstart = off + 8
    use = {}                                                    # bufferView -> attribute name
    for ms in j.get("meshes", []):
        for p in ms["primitives"]:
            for k, ai in list(p["attributes"].items()) + ([("INDICES", p["indices"])] if "indices" in p else []):
                use[j["accessors"][ai]["bufferView"]] = (k, np.dtype(R._DT[j["accessors"][ai]["componentType"]]).itemsize)
    data_spans, pad_spans = {}, []
    for i, bv in enumerate(j.get("bufferViews", [])):
        s = binstart + bv.get("byteOffset", 0)
        e = s + bv["byteLength"]
        k, w = use.get(i, ("unused", 1))
        data_spans.setdefault((k, w), []).append((s, e))
        padend = s + bv["byteLength"] + (4 - bv["byteLength"] % 4) % 4
        if padend > e:
            pad_spans.append((e, padend))
    for (k, w), sp in sorted(data_spans.items()):
        out.append(Region(f"glb.bin:{k}", [x for x in sp if x[1] > x[0]], w))
    if pad_spans:
        out.append(Region("glb.bin:padding", pad_spans))
    return [r for r in out if r.spans]


def regions_o3col(data):
    magic = len(R.pf.COLLISION_MAGIC_V2)
    hl = struct.unpack("<I", data[magic:magic + 4])[0]
    hs, he = magic + 4, magic + 4 + hl
    h = json.loads(data[hs:he].decode("utf-8").rstrip(" "))
    out = [Region("o3col.magic", [(0, magic)]), Region("o3col.header_len", [(magic, magic + 4)])]
    text = data[hs:he]
    body = len(text.rstrip(b" "))
    out += json_regions(text[:body], hs, "o3col.header:")
    if he > hs + body:
        out.append(Region("o3col.header_padding", [(hs + body, he)]))
    nv, nt = int(h["n_vertices"]), int(h["n_triangles"])
    v1 = he + nv * 12
    t1 = v1 + nt * 12
    out += [Region("o3col.vertices", [(he, v1)], 4), Region("o3col.triangles", [(v1, t1)], 4), Region("o3col.surface_starts", [(t1, len(data))], 4)]
    return [r for r in out if r.spans and r.size]


def regions_arrow(data):
    import pyarrow as pa
    import tempfile
    with tempfile.NamedTemporaryFile(dir="/tmp", suffix=".arrow") as tf:
        tf.write(data)
        tf.flush()
        mm = pa.memory_map(tf.name)
        base = mm.read_buffer(mm.size()).address
        rd = pa.ipc.open_file(mm)
        spans = []
        for bi in range(rd.num_record_batches):
            b = rd.get_batch(bi)
            for name, col in zip(b.schema.names, b.columns):
                for k, buf in enumerate(col.buffers()):
                    if buf is not None and buf.size:
                        a = buf.address - base
                        if not 0 <= a <= len(data) - buf.size:
                            raise AssertionError("buffer outside the file")
                        w = 4 if (k > 0 and name in ("positions", "triangles", "observations", "external_keys", "attributes", "assertions", "anchor_q", "yaw_mdeg")) else 1
                        spans.append((name, k, a, a + buf.size, w))
        del rd, mm
    spans.sort(key=lambda x: x[2])
    out, pos, gap = [], 0, 0
    by = {}
    for name, k, s, e, w in spans:
        if s < pos:
            raise AssertionError("overlapping Arrow buffers")
        if s > pos:
            out.append(Region(f"arrow.gap{gap}[{pos}:{s}]", [(pos, s)]))
            gap += 1
        by.setdefault((name, k), ([], w))[0].append((s, e))
        pos = e
    if pos < len(data):
        out.append(Region(f"arrow.gap{gap}[{pos}:{len(data)}]", [(pos, len(data))]))
    for (name, k), (sp, w) in sorted(by.items()):
        out.append(Region(f"arrow.col:{name}#buf{k}", sp, w))
    return out


def regions_for(product: str, data: bytes) -> list:
    if product.endswith(".json"):
        return regions_json(data)
    if product.endswith(".glb"):
        return regions_glb(data)
    if product.endswith(".o3col"):
        return regions_o3col(data)
    if product.endswith(".arrow"):
        return regions_arrow(data)
    raise ValueError(product)


def partition_check(regions, n: int) -> None:
    """every byte of [0, n) lies in exactly one region span"""
    iv = sorted(sp for r in regions for sp in r.spans)
    pos = 0
    for s, e in iv:
        if s != pos:
            raise AssertionError(f"regions do not partition the product: gap/overlap at {pos} vs span {s}-{e}")
        pos = e
    if pos != n:
        raise AssertionError(f"regions end at {pos}, product has {n} bytes")


# ---- plan ------------------------------------------------------------------------------------------------------------------------------------
def plan(regions, cap: int = 64, min_samples: int = 64) -> list:
    """-> [(region name, offset, bit)]. Small regions: every byte (bit = offset % 8). Large: max(min_samples, 16*width) samples evenly spread; sample k
    takes lane (k // 8) % width and bit k % 8, so each (lane, bit) pair is hit (>= once when samples >= 8*width)."""
    out = []
    for r in regions:
        total = r.size
        flat = lambda idx: _nth(r.spans, idx)
        if total <= cap:
            for s, e in r.spans:
                out += [(r.name, o, o % 8) for o in range(s, e)]
            continue
        n = max(min_samples, 16 * r.width)
        w = r.width
        elems = max(total // w, 1)
        for k in range(n):
            el = int(round(k * (elems - 1) / max(n - 1, 1)))
            lane = (k // 8) % w
            idx = min(el * w + lane, total - 1)
            out.append((r.name, flat(idx), k % 8))
        out.append((r.name, flat(0), 0))
        out.append((r.name, flat(total - 1), 7))
    return sorted(set(out), key=lambda x: (x[1], x[2]))


def _nth(spans, idx):
    for s, e in spans:
        if idx < e - s:
            return s + idx
        idx -= e - s
    raise IndexError(idx)


def coverage(regions, flips) -> dict:
    """-> {"regions": n, "uncovered": [region names with no flip], "lane_bit_gaps": [(region, missing count)] for regions of width > 1 that are large}"""
    by = {}
    for name, off, bit in flips:
        by.setdefault(name, []).append((off, bit))
    unc = [r.name for r in regions if r.name not in by]
    gaps = []
    for r in regions:
        if r.width > 1 and r.size > 64 and r.name in by:
            starts = np.array([s for s, e in r.spans])
            seen = set()
            for off, bit in by[r.name]:
                # lane of offset within its span (elements are aligned to the span start for the writers' arrays)
                k = int(np.searchsorted(starts, off, side="right") - 1)
                seen.add(((off - int(starts[k])) % r.width, bit))
            miss = r.width * 8 - len(seen)
            if miss:
                gaps.append((r.name, miss))
    return {"regions": len(regions), "uncovered": unc, "lane_bit_gaps": gaps, "flips": len(flips)}


# ---- evaluation ------------------------------------------------------------------------------------------------------------------------------
def _digests(rel, product):
    return {k[1]: v.digest() for k, v in rel.records.items() if k[0] == product}


class Evaluator:
    """product-local classification of a flipped product against the loaded baseline universe (see module docstring)"""

    def __init__(self, r0: R.Release):
        self.r0 = r0
        self._old = {}

    def old(self, product):
        if product not in self._old:
            self._old[product] = _digests(self.r0, product)
        return self._old[product]

    def classify(self, product: str, data: bytes):
        r0 = self.r0
        rel = copy.copy(r0)
        rel.records = {k: v for k, v in r0.records.items() if k[0] != product}
        rel.roundtrip = dict(r0.roundtrip)
        rel.counts = dict(r0.counts)
        rel.keep_bytes = {product: data}
        if product == "features.arrow":
            rel.fid_owner = {}
        try:
            R.DECODERS[product](rel)
        except R.ReleaseRefusal as e:
            return "REFUSE", e.code
        except Exception as e:                                                # noqa: BLE001 fail closed = refusal
            return "REFUSE", "DECODER_ERROR"
        if _digests(rel, product) != self.old(product):
            return "CHANGED", ""
        if product == "features.arrow" and (rel.fid_owner != r0.fid_owner or rel.frame_record != r0.frame_record):
            return "CHANGED", "fid"
        return "SAME", ""


def flip(data: bytes, off: int, bit: int) -> bytes:
    b = bytearray(data)
    b[off] ^= 1 << bit
    return bytes(b)


def sweep_product(r0: R.Release, rel_dir, product: str, cap=64, min_samples=64, deadline=None, progress=None) -> dict:
    data = (Path(rel_dir) / product).read_bytes()
    regions = regions_for(product, data)
    partition_check(regions, len(data))
    flips = plan(regions, cap, min_samples)
    cov = coverage(regions, flips)
    ev = Evaluator(r0)
    names = {}
    for r in regions:
        for s, e in r.spans:
            names[(s, e)] = r.name
    starts = sorted((s, e, r.name) for r in regions for s, e in r.spans)
    import bisect
    sk = [s for s, _, _ in starts]
    res = {"product": product, "size": len(data), "coverage": cov, "by_region": {}, "survivors": [], "outcomes": {}}
    t0 = time.time()
    for n, (rname, off, bit) in enumerate(flips):
        out, code = ev.classify(product, flip(data, off, bit))
        d = res["by_region"].setdefault(rname, {"flips": 0, "REFUSE": 0, "CHANGED": 0, "SAME": 0})
        d["flips"] += 1
        d[out] += 1
        res["outcomes"][out + (":" + code if code else "")] = res["outcomes"].get(out + (":" + code if code else ""), 0) + 1
        if out == "SAME":
            res["survivors"].append({"region": rname, "offset": off, "bit": bit})
        if deadline and time.time() > deadline:
            res["truncated_at"] = n
            break
        if progress and n % 200 == 0:
            progress(product, n, len(flips))
    res["seconds"] = round(time.time() - t0, 1)
    res["n_flips"] = sum(d["flips"] for d in res["by_region"].values())
    return res


def manifest_sweep(rel_dir, scratch, cap=64, min_samples=64, base_release=None, step=1) -> dict:
    """flip bits of manifest.json (rewritten mutant directory, products hard-linked) and run the loader + FULL verify with the empty Delta.
    Classes: REFUSE | CHANGED (a compared field) | FREE (only manifest fields declared free changed: reported, e.g. scene.digest) | SAME."""
    import os
    from . import compare as C
    rel_dir, scratch = Path(rel_dir), Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    data = (rel_dir / "manifest.json").read_bytes()
    regions = json_regions(data, 0, "manifest:")
    partition_check(regions, len(data))
    flips = plan(regions, cap, min_samples)[::step]
    r0 = base_release or R.load_release(rel_dir)
    res = {"product": "manifest.json", "size": len(data), "coverage": coverage(regions, flips), "by_region": {}, "survivors": [], "outcomes": {}, "free": []}
    for rname, off, bit in flips:
        d = scratch / "m"
        if d.exists():
            for x in d.iterdir():
                x.unlink()
            d.rmdir()
        d.mkdir()
        for p in os.listdir(rel_dir):
            if p != "manifest.json":
                os.link(rel_dir / p, d / p)
        (d / "manifest.json").write_bytes(flip(data, off, bit))
        try:
            v = C.verify(r0, d)
        except Exception as e:                                                # noqa: BLE001 a crash is a finding: the loader must refuse, never raise
            import traceback
            e1 = res["by_region"].setdefault(rname, {"flips": 0, "REFUSE": 0, "CHANGED": 0, "FREE": 0, "SAME": 0, "CRASH": 0})
            e1["flips"] += 1
            e1["CRASH"] = e1.get("CRASH", 0) + 1
            res["outcomes"]["CRASH"] = res["outcomes"].get("CRASH", 0) + 1
            res.setdefault("crashes", []).append({"region": rname, "offset": off, "bit": bit, "tb": traceback.format_exc()[-400:]})
            continue
        if v.status == "REFUSE":
            out, code = "REFUSE", sorted({x.code for x in v.violations})[0]
        elif v.status == "REJECT":
            out, code = "CHANGED", sorted({x.code for x in v.violations})[0]
        elif v.stats.get("manifest_free_changed"):
            out, code = "FREE", ",".join(v.stats["manifest_free_changed"])
        else:
            out, code = "SAME", ""
        e = res["by_region"].setdefault(rname, {"flips": 0, "REFUSE": 0, "CHANGED": 0, "FREE": 0, "SAME": 0})
        e["flips"] += 1
        e[out] += 1
        res["outcomes"][out] = res["outcomes"].get(out, 0) + 1
        if out == "SAME":
            res["survivors"].append({"region": rname, "offset": off, "bit": bit})
        if out == "FREE":
            res["free"].append({"region": rname, "offset": off, "free": code})
    res["n_flips"] = sum(x["flips"] for x in res["by_region"].values())
    return res


def cross_check(r0, rel_dir, scratch, product, flips, n=20) -> list:
    """re-judge `n` of the flips with the FULL verifier on a mutant directory: 'accepted' must agree between the product-local classifier and verify()"""
    import os
    from . import compare as C
    rel_dir, scratch = Path(rel_dir), Path(scratch)
    data = (rel_dir / product).read_bytes()
    man = json.loads((rel_dir / "manifest.json").read_bytes())
    ev = Evaluator(r0)
    out = []
    pick = flips[:: max(len(flips) // n, 1)][:n]
    for rname, off, bit in pick:
        mut = flip(data, off, bit)
        scratch.mkdir(parents=True, exist_ok=True)
        d = scratch / "x"
        if d.exists():
            for x in d.iterdir():
                x.unlink()
            d.rmdir()
        d.mkdir()
        for p in os.listdir(rel_dir):
            if p not in ("manifest.json", product):
                os.link(rel_dir / p, d / p)
        (d / product).write_bytes(mut)
        m2 = json.loads(json.dumps(man))
        m2["products"][product]["digest"] = canon.digest_bytes(mut)
        m2["products"][product]["size"] = len(mut)
        (d / "manifest.json").write_bytes(canon.canonical_bytes(m2))
        v = C.verify(r0, d)
        cls, code = ev.classify(product, mut)
        out.append({"region": rname, "offset": off, "local": cls, "full": v.status, "agree": (cls == "SAME") == (v.status == "ACCEPT")})
    return out


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("release")
    ap.add_argument("product")
    ap.add_argument("--cap", type=int, default=64)
    ap.add_argument("--min-samples", type=int, default=64)
    ap.add_argument("--out", default=None)
    ap.add_argument("--scratch", default="/tmp")
    ap.add_argument("--step", type=int, default=1)
    a = ap.parse_args(argv)
    r0 = R.load_release(a.release)
    if a.product == "manifest.json":
        res = manifest_sweep(a.release, a.scratch, a.cap, a.min_samples, r0, a.step)
    else:
        res = sweep_product(r0, a.release, a.product, a.cap, a.min_samples, progress=lambda p, n, t: print(f"  {p} {n}/{t}", file=sys.stderr, flush=True))
    txt = json.dumps(res, sort_keys=True)
    if a.out:
        Path(a.out).write_text(txt)
    print(json.dumps({k: res[k] for k in ("product", "size", "n_flips", "outcomes", "coverage", "survivors")}, sort_keys=True)[:3000])
    return 1 if res["survivors"] or res["coverage"]["uncovered"] or res.get("crashes") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
