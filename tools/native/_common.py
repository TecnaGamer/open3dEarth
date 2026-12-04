"""Shared helpers for the RUST-1 differential harness (tools/native/diff_*.py).

Run from the repo root:  PYTHONPATH=. <python> -B tools/native/diff_coords.py [--seed N] [--mutate]
Each script compares the native (Rust, via ctypes) result with the Python reference byte for byte, including the
accept/reject decision, prints a JSON summary (incl. a digest of every native output, for run-to-run determinism) and
exits 1 on any mismatch. --mutate runs the self-test: deliberately wrong references/fixtures MUST be detected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for _p in (ROOT, os.path.dirname(os.path.abspath(__file__))):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def args(desc: str):
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--n", type=int, default=200_000, help="random batch size")
    ap.add_argument("--mutate", action="store_true", help="self-test: deliberately wrong references must be caught")
    return ap.parse_args()


def category(exc: BaseException) -> str:
    """Map a Python reference exception to the native status vocabulary (fail-closed decisions must agree)."""
    m = str(exc)
    if "non-finite" in m:
        return "NON_FINITE"
    if "not exactly representable" in m:
        return "NOT_REPRESENTABLE"
    if "outside strict domain" in m:
        return "OUT_OF_DOMAIN"
    if "outside frame extent" in m:
        return "OUT_OF_EXTENT"
    if "expected shape" in m:
        return "BAD_SHAPE"
    if isinstance(exc, (UnicodeEncodeError, UnicodeDecodeError)):
        return "UNICODE"
    return "ERROR:" + type(exc).__name__


class Checker:
    def __init__(self, name: str):
        self.name = name
        self.results: dict = {}
        self.h = hashlib.sha256()
        self.notes: list = []

    def feed(self, *objs):
        """Fold native outputs into the determinism digest."""
        for o in objs:
            if hasattr(o, "tobytes"):
                self.h.update(str(o.dtype).encode() + str(o.shape).encode() + o.tobytes())
            else:
                self.h.update(repr(o).encode("utf-8", "surrogatepass"))

    def check(self, case: str, n: int, mismatches: int, example=None):
        r = self.results.setdefault(case, {"n": 0, "mismatches": 0, "examples": []})
        r["n"] += int(n)
        r["mismatches"] += int(mismatches)
        if mismatches and example is not None and len(r["examples"]) < 3:
            r["examples"].append(repr(example)[:300])

    def eq_arrays(self, case: str, a, b, example_inputs=None):
        """Byte-for-byte array equality (dtype, shape and bits)."""
        a, b = np.ascontiguousarray(a), np.ascontiguousarray(b)
        same_meta = a.dtype == b.dtype and a.shape == b.shape
        if same_meta:
            bad = (a.reshape(len(a), -1).view(np.uint8) != b.reshape(len(b), -1).view(np.uint8)).any(axis=1) \
                if a.ndim and len(a) else np.zeros(0, bool)
            k = int(bad.sum()) if a.ndim else int(a.tobytes() != b.tobytes())
            ex = None
            if k and a.ndim:
                i = int(np.flatnonzero(bad)[0])
                ex = {"row": i, "native": a[i].tolist(), "python": b[i].tolist(),
                      "input": None if example_inputs is None else example_inputs[i].tolist()}
            self.check(case, max(len(a), 1) if a.ndim else 1, k, ex)
        else:
            self.check(case, 1, 1, {"native": (a.dtype, a.shape), "python": (b.dtype, b.shape)})

    def eq(self, case: str, native, python, inp=None):
        self.check(case, 1, int(native != python), {"native": native, "python": python, "input": inp})

    def note(self, s: str):
        self.notes.append(s)

    def report(self, expect_mismatch: bool = False) -> int:
        total = sum(r["mismatches"] for r in self.results.values())
        out = {"suite": self.name, "native_output_digest": self.h.hexdigest(), "cases": self.results,
               "total_comparisons": sum(r["n"] for r in self.results.values()), "total_mismatches": total,
               "notes": self.notes}
        print(json.dumps(out, indent=1, sort_keys=True, default=str))
        if expect_mismatch:
            caught = all(r["mismatches"] > 0 for r in self.results.values())
            print(f"MUTATION SELF-TEST: {'PASS (every mutant detected)' if caught else 'FAIL (a mutant went undetected)'}")
            return 0 if caught else 1
        print(f"RESULT {self.name}: {'PASS' if total == 0 else 'FAIL'} ({total} mismatches)")
        return 0 if total == 0 else 1


import numpy as np  # noqa: E402  (after sys.path setup on purpose)


def run_both(native_fn, python_fn):
    """Call both; return (native_value_or_status, python_value_or_category)."""
    from o3e_native import NativeError
    try:
        n = native_fn()
    except NativeError as e:
        n = e.status
    try:
        p = python_fn()
    except Exception as e:  # noqa: BLE001 - every reference failure is a fail-closed decision to compare
        p = category(e)
    return n, p


def same(n, p) -> bool:
    if isinstance(n, str) or isinstance(p, str):
        return n == p
    if isinstance(n, np.ndarray):
        return n.dtype == p.dtype and n.shape == p.shape and n.tobytes() == p.tobytes()
    return n == p
