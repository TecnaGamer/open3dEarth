"""DET-1: the BLAS thread count is part of the numerical definition of a release, never a property of the machine.

np.linalg.solve (LAPACK dgesv in OpenBLAS) factorises systems above about 100 unknowns with a parallel LU whose
partitioning, and so whose rounding, depends on the thread count. RefLine's spline systems are ill-conditioned (large
smoothing weights), so that rounding reaches the 2^-17 m output quantum (Bergen: 868 markings.json values, 1 vs 2
threads). Every release computation that may reach such a solve runs inside pinned(): the count is PINNED_THREADS
whatever the environment, core count or affinity. 2 is the count the REG-3 / REG-4 releases were built with; 1 would be
the obvious choice but changes those bytes.

Scope (not covered): a different BLAS build or CPU kernel (OpenBLAS DYNAMIC_ARCH) may still round differently. With a
BLAS whose thread count cannot be set here (e.g. Accelerate) pinned() warns and does not pin."""
from __future__ import annotations

import ctypes
import functools
import warnings
from contextlib import contextmanager
from pathlib import Path

import numpy as np

PINNED_THREADS = 2


@functools.lru_cache(maxsize=1)
def controls():
    """(get, set) of the thread count of the OpenBLAS bundled with the numpy wheel, or None."""
    pkg = Path(np.__file__).resolve().parent
    for lib in sorted([*pkg.parent.glob("numpy.libs/*openblas*"), *pkg.glob(".dylibs/*openblas*")]):
        try:
            h = ctypes.CDLL(str(lib))              # already loaded by numpy: same library state
        except OSError:
            continue
        for pre, suf in (("scipy_", "64_"), ("scipy_", ""), ("", "64_"), ("", "")):
            get = getattr(h, f"{pre}openblas_get_num_threads{suf}", None)
            put = getattr(h, f"{pre}openblas_set_num_threads{suf}", None)
            if get is not None and put is not None:
                get.restype, get.argtypes = ctypes.c_int, []
                put.restype, put.argtypes = None, [ctypes.c_int]
                return get, put
    return None


@contextmanager
def pinned():
    """Run the block with PINNED_THREADS BLAS threads (process-global setting, restored on exit)."""
    c = controls()
    if c is None:
        warnings.warn("DET-1: BLAS thread count cannot be pinned; release bytes may depend on it", RuntimeWarning)
        yield
        return
    get, put = c
    before = get()
    put(PINNED_THREADS)
    try:
        if get() != PINNED_THREADS:
            raise RuntimeError(f"DET-1: BLAS refused {PINNED_THREADS} threads (has {get()})")
        yield
    finally:
        put(before)
