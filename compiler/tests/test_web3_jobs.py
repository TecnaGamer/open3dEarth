"""WEB-3 part C tests: resumable chunk job table and scheduler (compiler/web/chunks.py; research/places/web3/DESIGN_NOTES.md C).

Fake workers only (no compile, no build). Covered: atomic table writes, plan binding, claim order, crash mid-job and restart
(stale owner -> pending), reused pid with another start time, corrupted / missing done output -> rebuilt, retry limit,
soft HOLD (no new job), hard HOLD (running job released, attempt not counted), memory admission, parallel workers, and a
session kill that reaches only the step's own processes.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler.web import chunks as C  # noqa: E402


def quiet(*a, **k):
    pass


class Table(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.d = Path(self.td.name)
        self.t = C.JobTable(self.d / "jobs.json", max_attempts=2, log=quiet)
        self.t.init(["c00", "c10", "c01"], "plan-a")

    def tearDown(self):
        self.td.cleanup()

    def out(self, name, data=b"x"):
        p = self.d / f"{name}.owned.pkl"
        C.atomic_write(p, data)
        return p

    def test_init_is_all_pending_and_bound_to_the_plan(self):
        self.assertEqual(self.t.summary(), {"pending": 3, "building": 0, "done": 0, "failed": 0})
        self.t.init(["c00", "c10", "c01"], "plan-a")                        # reopen: same plan
        with self.assertRaises(C.ChunkError):
            self.t.init(["c00", "c10", "c01"], "plan-b")
        with self.assertRaises(C.ChunkError):
            C.JobTable(self.d / "jobs.json").init(["c00"], "plan-a")

    def test_claim_in_table_order_and_done_records_sha(self):
        self.assertEqual(self.t.claim("tok"), "c00")
        self.t.done("c00", "tok", self.out("c00"), {"build_s": 1})
        j = self.t.read()["jobs"]["c00"]
        self.assertEqual((j["state"], j["sha256"], j["result"]), ("done", C.sha256_file(self.d / "c00.owned.pkl"),
                                                                   {"build_s": 1}))
        self.assertEqual(self.t.claim("tok2"), "c10")

    def test_only_the_owner_token_may_finish_a_job(self):
        self.t.claim("tok")
        with self.assertRaises(C.ChunkError):
            self.t.done("c00", "other", self.out("c00"))

    def test_crash_mid_job_returns_it_to_pending_on_restart(self):
        self.t.claim("tok")
        doc = self.t.read()
        doc["jobs"]["c00"]["owner"].update(pid=2 ** 22 + 12345, start=1)        # a process that does not exist
        C.atomic_write(self.t.path, json.dumps(doc).encode())
        self.assertEqual(self.t.recover(), [("c00", "stale building")])
        j = self.t.read()["jobs"]["c00"]
        self.assertEqual((j["state"], j["attempts"]), ("pending", 1))

    def test_reused_pid_with_another_start_time_is_not_the_owner(self):
        self.t.claim("tok")
        doc = self.t.read()
        doc["jobs"]["c00"]["owner"]["start"] -= 1                                # same pid (ours), other start time
        C.atomic_write(self.t.path, json.dumps(doc).encode())
        self.assertEqual(len(self.t.recover()), 1)

    def test_live_owner_is_left_alone(self):
        self.t.claim("tok")
        self.assertEqual(self.t.recover(), [])
        self.assertEqual(self.t.summary()["building"], 1)

    def test_missing_or_changed_output_is_rebuilt(self):
        self.t.claim("a")
        self.t.done("c00", "a", self.out("c00"))
        self.t.claim("b")
        self.t.done("c10", "b", self.out("c10"))
        (self.d / "c00.owned.pkl").write_bytes(b"truncated")
        (self.d / "c10.owned.pkl").unlink()
        self.assertEqual(sorted(n for n, _ in self.t.recover()), ["c00", "c10"])
        self.assertEqual(self.t.summary()["pending"], 3)

    def test_retry_limit_then_failed(self):
        self.assertEqual(self.t.claim("a"), "c00")
        self.assertEqual(self.t.fail("c00", "a", "boom"), "pending")
        self.assertEqual(self.t.claim("b"), "c00")
        self.assertEqual(self.t.fail("c00", "b", "boom"), "failed")
        self.assertEqual(self.t.claim("c"), "c10")
        self.assertEqual(self.t.retry_failed(), ["c00"])

    def test_atomic_write_leaves_old_or_new_bytes(self):
        p = self.d / "f.json"
        C.atomic_write(p, b"old")
        C.atomic_write(p, b"new")
        self.assertEqual(p.read_bytes(), b"new")
        self.assertEqual([x.name for x in self.d.iterdir() if x.name.endswith(".tmp")], [])


class Scheduler(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.d = Path(self.td.name)
        self.names = [f"c{i}0" for i in range(5)]
        self.t = C.JobTable(self.d / "jobs.json", max_attempts=2, log=quiet)
        self.t.init(self.names, "p")

    def tearDown(self):
        self.td.cleanup()

    def work(self, fail=(), seen=None, conc=None, sleep=0.0):
        lock = threading.Lock()
        state = {"now": 0}

        def fn(name, token, stop):
            with lock:
                state["now"] += 1
                if conc is not None:
                    conc.append(state["now"])
            try:
                time.sleep(sleep)
                if seen is not None:
                    seen.append(name)
                if name in fail:
                    raise RuntimeError("fake failure")
                p = self.d / f"{name}.owned.pkl"
                C.atomic_write(p, name.encode())
                return p, {"n": name}
            finally:
                with lock:
                    state["now"] -= 1
        return fn

    def test_all_done_sequential(self):
        seen = []
        s = C.run_jobs(self.t, self.work(seen=seen), workers=1, poll_s=0.01, log=quiet, mem_fn=lambda: 1e9)
        self.assertEqual(s["done"], 5)
        self.assertEqual(seen, self.names)

    def test_parallel_workers_bounded(self):
        conc = []
        s = C.run_jobs(self.t, self.work(conc=conc, sleep=0.05), workers=3, poll_s=0.005, log=quiet, mem_fn=lambda: 1e9)
        self.assertEqual(s["done"], 5)
        self.assertLessEqual(max(conc), 3)
        self.assertGreaterEqual(max(conc), 2)

    def test_failures_are_retried_then_failed_and_rest_done(self):
        s = C.run_jobs(self.t, self.work(fail={"c20"}), workers=1, poll_s=0.01, log=quiet, mem_fn=lambda: 1e9)
        self.assertEqual((s["done"], s["failed"]), (4, 1))
        self.assertEqual(self.t.read()["jobs"]["c20"]["attempts"], 2)

    def test_resume_after_a_crash_builds_only_the_rest(self):
        a = self.t.claim("x")
        C.atomic_write(self.d / "x.pkl", b"1")
        self.t.done(a, "x", self.d / "x.pkl")
        b = self.t.claim("dead")
        doc = self.t.read()
        doc["jobs"][b]["owner"].update(pid=2 ** 22 + 7, start=1)
        C.atomic_write(self.t.path, json.dumps(doc).encode())
        seen = []
        s = C.run_jobs(self.t, self.work(seen=seen), workers=1, poll_s=0.01, log=quiet, mem_fn=lambda: 1e9)
        self.assertEqual(s["done"], 5)
        self.assertNotIn(a, seen)
        self.assertIn(b, seen)

    def test_soft_hold_starts_nothing(self):
        hold = self.d / "HOLD"
        hold.write_text("soft")
        seen = []
        s = C.run_jobs(self.t, self.work(seen=seen), workers=2, hold_paths=[hold], poll_s=0.01, log=quiet,
                       mem_fn=lambda: 1e9, max_wait_s=0.2)
        self.assertEqual((seen, s["pending"]), ([], 5))

    def test_hard_hold_releases_the_running_job_without_counting(self):
        hold = self.d / "HOLD"

        def fn(name, token, stop):
            hold.write_text("hard")
            for _ in range(200):
                if stop.is_set():
                    raise C.JobStopped()
                time.sleep(0.01)
            raise AssertionError("not stopped")
        s = C.run_jobs(self.t, fn, workers=1, hold_paths=[hold], poll_s=0.01, log=quiet, mem_fn=lambda: 1e9)
        self.assertEqual(s["pending"], 5)
        self.assertEqual(self.t.read()["jobs"]["c00"]["attempts"], 0)

    def test_memory_admission_waits(self):
        seen = []
        s = C.run_jobs(self.t, self.work(seen=seen), workers=2, poll_s=0.01, log=quiet, mem_fn=lambda: 1000.0,
                       mem_job_mb=4500, mem_reserve_mb=6000, max_wait_s=0.2)
        self.assertEqual((seen, s["pending"]), ([], 5))

    def test_hold_state(self):
        h = self.d / "H"
        self.assertIsNone(C.hold_state([h]))
        h.write_text("")
        self.assertEqual(C.hold_state([h]), "soft")
        h.write_text("HARD stop")
        self.assertEqual(C.hold_state([h]), "hard")


class StopStep(unittest.TestCase):
    def test_hard_hold_kills_the_whole_step_session_only(self):
        with tempfile.TemporaryDirectory() as td:
            ev = threading.Event()
            bystander = subprocess.Popen(["sleep", "30"])                # not ours to signal
            try:
                cmd = ["timeout", "60", "sh", "-c", "sleep 60"]           # timeout moves its child to another group
                th = threading.Timer(0.5, ev.set)
                th.start()
                t0 = time.time()
                with self.assertRaises(C.JobStopped):
                    C.run_cmd(cmd, td, Path(td) / "log", stop=ev)
                self.assertLess(time.time() - t0, 10)
                self.assertIsNone(bystander.poll())
            finally:
                bystander.kill()
                bystander.wait()


if __name__ == "__main__":
    unittest.main()
