"""DET-1: markings release bytes must not depend on the ambient BLAS thread count.

The synthetic road is long enough (about 3 km, ~750 spline unknowns) for OpenBLAS to factorise it in parallel. The test
drives the real release.build entry point; only the region walk is replaced by one RefLine on that road."""
from __future__ import annotations

import unittest
from unittest import mock

import numpy as np

from ..real.markings import blas
from ..real.markings import release as R
from ..real import pipeline_real
from ..real.refline.core import RefLine


def _road():
    x = np.arange(0.0, 3000.0, 7.0)
    return np.c_[x - 1500.0, 40.0 * np.sin(x / 90.0) + 3.0 * np.sin(x / 11.0)]


def _coefficients():
    ref = RefLine(_road(), tol_m=0.10)
    return ref.sx.coef.tobytes() + ref.sy.coef.tobytes()


@unittest.skipIf(blas.controls() is None, "no controllable BLAS in this numpy build")
class ThreadCountIndependence(unittest.TestCase):
    def setUp(self):
        self.get, self.set = blas.controls()
        self.before = self.get()
        self.addCleanup(self.set, self.before)

    def _under(self, ambient, fn):
        self.set(ambient)
        return fn()

    def _in_build(self):
        seen = {}

        def walk(*_args):
            seen["threads"], seen["coef"] = self.get(), _coefficients()

        with mock.patch.object(R, "_nl", walk), mock.patch.object(R, "options", lambda region: {}), \
                mock.patch.object(R, "encode_acc", lambda *a: b""):
            R.build({}, {}, [], {}, {}, "", [])
        return seen

    def test_the_defect_is_reachable(self):
        """Premise: without the pin the solve does differ between 1 and 2 threads on this machine / BLAS."""
        if self._under(1, _coefficients) == self._under(2, _coefficients):
            self.skipTest("this BLAS kernel gives equal bytes at 1 and 2 threads: invariant test not discriminating")

    def test_build_is_independent_of_ambient_threads(self):
        a, b = self._under(1, self._in_build), self._under(2, self._in_build)
        self.assertEqual(a["coef"], b["coef"])
        self.assertEqual((a["threads"], b["threads"]), (blas.PINNED_THREADS,) * 2)

    def test_pinned_value_is_the_reg4_count(self):
        self.assertEqual(blas.PINNED_THREADS, 2)

    def test_ambient_setting_restored_also_on_error(self):
        self.set(1)
        with self.assertRaises(KeyError):
            with blas.pinned():
                raise KeyError("x")
        self.assertEqual(self.get(), 1)


class Uncontrollable(unittest.TestCase):
    def test_warns_instead_of_silently_not_pinning(self):
        with mock.patch.object(blas, "controls", lambda: None), self.assertWarns(RuntimeWarning):
            with blas.pinned():
                pass


@unittest.skipIf(blas.controls() is None, "no controllable BLAS in this numpy build")
class WholeCompilePinned(unittest.TestCase):
    """DET-2: every solve reached from compile_region runs at the pinned count, and the ambient count comes back."""
    def test_compile_region_is_pinned(self):
        get, put = blas.controls()
        self.addCleanup(put, get())
        put(1)
        seen = []

        def stop(_path):
            seen.append(get())
            raise KeyError("stop")
        with mock.patch.object(pipeline_real, "load_region", stop), self.assertRaises(KeyError):
            pipeline_real.compile_region("unused", "unused")
        self.assertEqual(seen, [blas.PINNED_THREADS])
        self.assertEqual(get(), 1)


if __name__ == "__main__":
    unittest.main()
