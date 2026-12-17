"""R1-stream: prefetch ring, LOD cross-fade and streaming work budget of the browser reader (research/places/r1/DESIGN.md).

CPU only. The REAL compiler/web/static/reader.js and fly.js run in node against three r147 with a simulated GPU, network
and worker clock (research/places/r1/tools/sim.cjs; costs are estimates, so these tests prove the streaming LOGIC, not GPU
timing: that is research/places/r1/RUN_PLAN.md). Acceptance is fly.js analyse() (REVIEW 8.4) on the reader's own
harness output, plus invariants checked from outside the reader on every frame.

Fail-first that stands on its own: the late-tile line (the R0 reader and ring=0 are late in the simulation AND on the
GPU, HITCH_NOTES 2.3), the eviction, cancel, teleport, reserve, cap and fade invariants, the injected stall and late tile.
SIM-ONLY (tests named test_sim_only_*): everything about frame time and main-thread work. The simulation does not
reproduce the R0 GPU data there (R0 reader, fix=all, street 30: 14 long frames and work p99 0 in the simulation; 0 long
frames and work p99 8 ms on the GPU), so those tests check the budget LOGIC against the model and are no evidence that
the budget (?sms, default off) helps or is needed on a GPU.
Needs node and three.min.js (O3E_THREE or <data>/instr5/site/vendor/three.min.js).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from compiler.tests.reader_sim import simulation

REPO = Path(__file__).resolve().parents[2]
STATIC = REPO / "compiler" / "web" / "static"
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
THREE = Path(os.environ.get("O3E_THREE") or DATA / "instr5" / "site" / "vendor" / "three.min.js")
NODE = shutil.which("node")
R0_COMMIT = "0031753"
STEP = 1000 / 60 / 250          # alpha change of one 60 Hz frame at fade = 250 ms
BUD = "&sms=1.5&smsnow=4"       # the streaming budget and its wanted-now boost: OFF by default until a GPU run
FELLS = {"nmat": 208, "maps3": True}      # the real library size: 208 materials, 3 maps each (default model: 40, 1 map)
_cache: dict[str, dict] = {}


def sim(**opt) -> dict:
    key = json.dumps(opt, sort_keys=True)
    if key not in _cache:
        with tempfile.TemporaryDirectory() as td:
            driver = Path(td) / "sim.cjs"
            driver.write_text(simulation().replace("path.resolve(__dirname,'../../../..')", json.dumps(str(REPO))))
            r = subprocess.run([NODE, str(driver), json.dumps(dict(opt, three=str(THREE)))], capture_output=True, text=True,
                               timeout=240, cwd=REPO)
        if r.returncode:
            raise AssertionError(r.stderr[-3000:])
        _cache[key] = json.loads(r.stdout.strip().splitlines()[-1])
    return _cache[key]


def pair(q: str, **opt) -> dict:
    return sim(pair=True, q=q, **opt)


@unittest.skipUnless(NODE and THREE.is_file(), "needs node and three.min.js (O3E_THREE or <data>/instr5/site/vendor)")
class StreamSim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory(prefix="o3e_t_r1_")
        cls.r0 = None
        g = subprocess.run(["git", "show", f"{R0_COMMIT}:compiler/web/static/reader.js"], capture_output=True, text=True, cwd=REPO)
        if g.returncode == 0 and "R0-hitch" in g.stdout:
            cls.r0 = Path(cls.td.name) / "reader_r0.js"
            cls.r0.write_text(g.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    # ---- flags (goal 1)
    def test_defaults_and_escape_hatch(self):
        d = sim(scenario="static", q="core=1&bake=0", seconds=2)
        self.assertEqual(d["fix"], [1, 2, 10])
        self.assertEqual((d["r1"]["ring"], d["r1"]["sms"], d["r1"]["fade"]), (2, 0, 0))      # budget and fade off until a GPU run
        old = sim(scenario="static", q="core=1&bake=0&fix=off", seconds=2)
        self.assertEqual(old["fix"], [])
        self.assertEqual((old["r1"]["ring"], old["r1"]["sms"], old["r1"]["fade"]), (0, 0, 0))
        self.assertEqual(sim(scenario="static", q="core=1&bake=0&fix=off,6", seconds=2)["fix"], [6])
        self.assertEqual(sim(scenario="static", q="core=1&bake=0&fix=all", seconds=2)["fix"], list(range(1, 10)))
        self.assertEqual(sim(scenario="static", q="core=1&bake=0&fix=6", seconds=2)["fix"], [1, 2, 6])
        for x in (d, old):
            self.assertEqual(x["errors"], [])
            self.assertGreater(x["tilesShown"], 0)

    def test_camera_at_rest_downloads_no_more_than_without_the_ring(self):
        a, b = sim(scenario="static", q="core=1&bake=0"), sim(scenario="static", q="core=1&bake=0&ring=0")
        self.assertEqual(a["net"]["tileBytes"], b["net"]["tileBytes"])
        self.assertEqual(a["firstTiles"][:4], b["firstTiles"][:4])
        self.assertTrue(all(t.startswith("0_") for t in a["firstTiles"][:4]), a["firstTiles"])   # coarsest first (class 0 order)
        self.assertIsNotNone(a["viewCompleteMs"])
        self.assertLessEqual(a["viewCompleteMs"], b["viewCompleteMs"] + 50)

    # ---- the ring (default ON): the late-tile line of REVIEW 8.4
    def test_defaults_street_and_flight_have_no_late_frame(self):
        for q in ("core=1&bake=0&fly=street&speed=30", "core=1&bake=0&fly=street&speed=13.9",
                  "core=1&bake=0&fly=flight&speed=250&dur=20", "core=1&bake=0&fly=flight&speed=70&dur=20"):
            a = pair(q)
            an = a["analysis"]
            self.assertEqual(an["late"]["frames"], 0, q)
            self.assertTrue(an["late"]["pass"], q)
            self.assertEqual(a["stream"]["errors"] + a["oracle"]["errors"], [], q)
            self.assertGreater(an["r1"]["ringIssued"], 0, q)
            self.assertEqual(an["r1"]["ringCancels"], 0, q)
        self.assertTrue(pair("core=1&bake=0&fly=street&speed=30")["analysis"]["gated"])

    def test_fail_first_r0_reader_and_ring_off_are_late(self):
        ring0 = pair("core=1&bake=0&fly=street&speed=30&ring=0")["analysis"]
        self.assertFalse(ring0["late"]["pass"])
        self.assertGreater(ring0["late"]["frames"], 20)
        off = pair("core=1&bake=0&fly=street&speed=30&fix=off")["analysis"]
        self.assertFalse(off["late"]["pass"])
        if not self.r0:
            self.skipTest(f"git show {R0_COMMIT} not available")
        for q in ("core=1&bake=0&fly=street&speed=30&fix=all", "core=1&bake=0&fly=street&speed=30"):     # GPU: 72 and 57 late frames (HITCH_NOTES 2.3)
            an = pair(q, reader=str(self.r0))["analysis"]
            self.assertFalse(an["late"]["pass"], q)
            self.assertGreater(an["late"]["frames"], 10, q)

    def test_street_82_reported_better_than_without_ring(self):
        new, ring0 = pair("core=1&bake=0&fly=street&speed=82")["analysis"], pair("core=1&bake=0&fly=street&speed=82&ring=0")["analysis"]
        self.assertLess(new["late"]["frames"], ring0["late"]["frames"] / 2)

    def test_slow_network_still_no_late_frame_at_30(self):
        an = pair("core=1&bake=0&fly=street&speed=30", net={"base": 150, "msPerMB": 160, "texBase": 150})["analysis"]   # about 50 Mbit/s, 40 ms RTT x 3 round trips
        self.assertEqual(an["late"]["frames"], 0, an)

    def test_fail_first_forced_late_tile_is_flagged(self):
        an = pair("core=1&bake=0&fly=street&speed=30&dur=10&inject=late@6", qOracle="core=1&bake=0&fly=street&speed=30&dur=10")["analysis"]
        self.assertTrue(an["flags"]["late"], an)
        self.assertGreaterEqual(an["late"]["frames"], 55)              # held 1 s at 60 Hz
        self.assertEqual(an["late"]["episodes"], 1)
        self.assertFalse(an["pass"])

    def test_prefetch_keeps_two_request_slots_for_wanted_tiles(self):
        # fail-first: without RING_RESERVE prefetch holds all 6 slots on this run
        d = sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream&dur=12", net={"base": 600, "msPerMB": 160})
        self.assertEqual(d["inv"]["maxRingInflight"], 4)
        self.assertEqual(d["inv"]["maxInflight"], 6)
        self.assertEqual(d["result"]["flags"]["lateFrames"], 0)

    def test_request_nobody_needs_is_cancelled_after_300_ms_without_a_teleport(self):
        # the camera drives west at 60 m/s and turns straight back: tiles requested for the old heading lose their need
        d = sim(scenario="reverse", q="core=1&bake=0", net={"base": 900, "msPerMB": 160})
        self.assertEqual(d["r1"]["teleports"], 0)
        self.assertGreater(d["r0"]["cancels"], 0)
        self.assertEqual(d["net"]["aborted"], d["r0"]["cancels"])
        self.assertEqual(d["errors"], [])

    def test_all_around_prefetch_is_capped(self):
        q = "core=1&bake=0&fly=street&speed=82&flymode=stream&warmmb=0.25"            # slow uploads: class 3 tiles pile up unseen
        free, capped = sim(q=q), sim(q=q + "&ring3mb=3")
        self.assertGreater(free["inv"]["maxMem3MB"], 6)                 # default cap 64 MB: not reached on Fells
        self.assertLessEqual(free["inv"]["maxMem3MB"], 64)
        self.assertLessEqual(capped["inv"]["maxMem3MB"], 3)
        self.assertLess(capped["r1"]["c3Issued"], free["r1"]["c3Issued"])
        self.assertEqual(sim(scenario="static", q="core=1&bake=0")["r1"]["c3Issued"], 0)         # at rest: none at all

    def test_wanted_tile_uploads_before_prefetched_ones(self):
        # fail-first: with the queues in arrival order the far view completes after about 7.9 s instead of 2.6 s
        d = sim(scenario="teleport", q="core=1&bake=0&warmmb=0.1", cost={"uploadMsPerMB": 20}, times=[3, 20, 21])
        self.assertIsNotNone(d["farMs"])
        self.assertLessEqual(d["farMs"], 4500)
        self.assertEqual(d["errors"], [])

    # ---- SIM-ONLY: the streaming budget (?sms, default OFF). Model checks of the logic, no GPU evidence (module docstring)
    def test_sim_only_budget_run_passes_all_lines_and_bounds_modelled_work(self):
        an = pair("core=1&bake=0&fly=street&speed=30" + BUD)["analysis"]
        self.assertTrue(an["pass"], an)
        self.assertLessEqual(an["mainWork"]["p99"], 2.0)
        self.assertLessEqual(an["mainWork"]["max"], 2.5)                # budget 1.5 ms + at most one unit
        self.assertEqual(an["worst"]["framesOver"], 0)
        sms0 = pair("core=1&bake=0&fly=street&speed=30")["analysis"]                  # R0 budgets: 4 MB of modelled uploads in one frame
        self.assertGreater(sms0["mainWork"]["max"], 10)
        self.assertFalse(sms0["worst"]["pass"])                         # model artefact: the GPU run of R0 had no such frame

    def test_sim_only_r0_reader_model_frame_times(self):
        if not self.r0:
            self.skipTest(f"git show {R0_COMMIT} not available")
        an = pair("core=1&bake=0&fly=street&speed=30&fix=all", reader=str(self.r0))["analysis"]
        self.assertFalse(an["worst"]["pass"])                           # contradicts the GPU (0 frames over): model only
        self.assertGreater(an["mainWork"]["max"], 10)

    def test_sim_only_injected_stall_is_flagged(self):
        a = pair("core=1&bake=0&fly=street&speed=30&dur=10&inject=stall@4" + BUD, qOracle="core=1&bake=0&fly=street&speed=30&dur=10" + BUD)["analysis"]
        self.assertTrue(a["flags"]["stall"], a)
        self.assertFalse(a["worst"]["pass"])
        self.assertTrue(pair("core=1&bake=0&fly=street&speed=30&dur=10" + BUD)["analysis"]["pass"])

    def test_sim_only_boost_trades_work_for_lateness_at_82(self):
        boost, strict = pair("core=1&bake=0&fly=street&speed=82" + BUD)["analysis"], pair("core=1&bake=0&fly=street&speed=82&sms=1.5")["analysis"]
        self.assertTrue(strict["mainWork"]["pass"])
        self.assertGreater(strict["late"]["frames"], boost["late"]["frames"])
        self.assertGreater(boost["r1"]["boostFrames"], 0)
        self.assertEqual(strict["r1"]["boostFrames"], 0)

    def test_sim_only_warm_unit_is_capped_whatever_the_measured_rate(self):
        # uploads that look free (work deferred to the GPU process): the rate estimate climbs, the unit must not
        q = "core=1&bake=0&fly=street&speed=30&flymode=stream" + BUD
        # Fixed service retains the original 1 MiB ceiling. Adaptive service
        # may double it only after a chunk has waited at least four frames.
        for extra, limit in (("&warmn=96", 1048576), ("", 2097152)):
            d = sim(q=q + extra, cost={"uploadMsPerMB": 0.05})
            core = d["result"]["core"]
            self.assertTrue(core["on"])
            self.assertEqual(core["warmAuto"], not extra)
            self.assertGreater(d["r1"]["warmRate"], 2 * 1048576)
            self.assertLessEqual(d["r1"]["warmUnitMax"], limit)
            self.assertGreater(d["r1"]["warmUnitMax"], limit // 2)
            if not extra:
                self.assertGreaterEqual(core["warmAgeMax"], 4)

    def test_sim_only_texture_gate_with_the_real_library_size(self):
        # B2 (on with ?sms only): a tile that replaces something on screen waits for its textures. 208 materials x 3 maps,
        # textures 400 ms late. Fail-first: without the gate 178 frames show an untextured tile (41 with it).
        net = {"texBase": 400}
        gate = sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream" + BUD, net=net, **FELLS)
        nogate = sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream", net=net, **FELLS)
        self.assertGreater(gate["r1"]["texWaits"], 0)
        self.assertGreater(gate["r1"]["texWaitMs"], 0)
        self.assertEqual(nogate["r1"]["texWaits"], 0)                   # default (sms=0): gate off
        self.assertLess(gate["inv"]["shownFramesMissingTex"], 0.6 * nogate["inv"]["shownFramesMissingTex"])
        self.assertEqual(gate["result"]["flags"]["lateFrames"], 0)
        self.assertEqual(gate["errors"] + nogate["errors"], [])

    # ---- failure cases (DESIGN 5)
    def test_small_budget_reload_after_eviction_without_thrash(self):
        new, lru = sim(scenario="backforth", q="core=1&bake=0&budget=24"), sim(scenario="backforth", q="core=1&bake=0&budget=24&ring=0")
        for d in (new, lru):
            self.assertEqual(d["errors"], [])
            self.assertEqual(d["inv"]["memNeg"], 0)
        self.assertGreater(new["r0"]["evictions"], 0)
        self.assertGreater(new["r0"]["refetches"], 0)                   # evicted tiles do load again (R0 bug fix n.ob)
        self.assertLess(new["r0"]["refetches"], lru["r0"]["refetches"] / 3)
        self.assertLessEqual(new["r0"]["refetches"], 40)                # 2 round trips over 12 L2 tiles; LRU: about 176
        self.assertLessEqual(max(n[6] for n in new["nodes"]), 6)        # no tile loaded more than 6 times
        self.assertLessEqual(new["state"]["mem"], new["state"]["budget"] * 1.25)
        self.assertGreater(new["tilesShown"], 0)

    def test_prefetch_never_pushes_memory_into_eviction(self):
        d = sim(scenario="backforth", q="core=1&bake=0&budget=48")                    # the view needs about 43 MB: the ring must stay under 0.8 x
        self.assertEqual(d["r0"]["evictions"], 0)
        self.assertEqual(d["r1"]["ringEvictedUnshown"], 0)
        self.assertLessEqual(d["inv"]["maxMemMB"], 48)

    def test_prefetch_under_a_tight_budget_does_not_loop(self):
        # R3 fail-first: without the 0.8 x budget rule this run reloads tiles about 830 times (load, evict, load ...)
        d = sim(scenario="backforth", q="core=1&bake=0&budget=36")
        self.assertEqual(d["r1"]["ringEvictedUnshown"], 0)
        self.assertLessEqual(d["r0"]["refetches"], 30)
        self.assertLessEqual(d["r1"]["ringIssued"], 12)
        self.assertEqual(d["errors"], [])

    def test_teleport_cancels_requests_and_recovers(self):
        d = sim(scenario="teleport", q="core=1&bake=0", net={"base": 600, "msPerMB": 160}, times=[1.6, 12, 24])
        before, far, back = d["log"]
        self.assertGreater(before["st"]["inflight"], 0)
        self.assertGreater(far["r0"]["cancels"], 0)
        self.assertEqual(far["aborted"], far["r0"]["cancels"])          # every cancel aborted its fetch
        self.assertEqual((far["st"]["inflight"], far["st"]["loading"], far["nodes"]), (0, 0, 0))
        self.assertFalse(far["pending"])
        self.assertGreater(far["shown"], 0)
        self.assertFalse(back["pending"])
        self.assertGreater(back["shown"], 0)
        self.assertGreaterEqual(back["r0"]["refetches"], far["r0"]["cancels"])      # cancelled tiles are ordinary candidates again
        self.assertEqual(d["errors"], [])
        self.assertEqual(d["r1"]["teleports"], 2)
        self.assertEqual(d["state"]["speed"], 0)

    def test_cancel_reaches_a_job_inside_the_worker(self):
        d = sim(scenario="teleport", q="core=1&bake=0", exp={"2": 1500}, times=[1.0, 12, 24])
        self.assertGreater(d["log"][1]["r0"]["cancels"], 0)
        self.assertEqual(d["errors"], [])
        self.assertEqual(d["state"]["inflight"], 0)
        self.assertGreater(d["log"][2]["shown"], 0)

    # ---- fade (A4); off by default, so every run names fade=250
    def _fade_ok(self, d, name, step=50 / 250):
        inv = d["inv"]
        self.assertEqual(d["errors"], [], name)
        self.assertEqual(inv["f2"], 0, (name, inv["f2ids"]))            # F2: a tile with alpha < 1 always has a cover at alpha 1
        self.assertLessEqual(inv["maxStep"], step + 1e-6, name)         # F3: alpha is continuous in time (dt is capped at 50 ms)
        self.assertEqual((inv["swLeak"], inv["alphaMismatch"], inv["mixedAlpha"]), (0, 0, 0), name)
        self.assertGreater(d["r1"]["fades"], 0, name)
        self.assertEqual((d["r1"]["fadeSnaps"], d["r1"]["fadeShaderMiss"]), (0, 0), name)
        st = d["state"]
        self.assertEqual((st["fades"], st["slots"] - st["slotsFree"]), (0, 0), name)     # every slot returned

    def test_fade_invariants_on_a_street_run_and_per_frame_pop(self):
        # R2-4g moves a refinement from frame 718 to 710. With a single top
        # tile all three replayed fades are masked. Sample each root separately
        # on the same street run, keeping the sample minimum and per-frame limits.
        d = sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream&fade=250&pop=1" + BUD, popRoots=True)
        self._fade_ok(d, "street", STEP)
        r = d["result"]
        self.assertEqual(r["fadeMs"], 250)
        self.assertEqual(r["flags"]["lateFrames"], 0)
        pop = r["pop"]
        # swaps that were faded and changed the simulated picture (one top tile per root)
        faded = [(m, h, s) for m, h, s in zip(pop["list"], pop["hard"], pop["steps"]) if s > 1 and h > 0]
        self.assertGreaterEqual(len(faded), 2, pop)
        for m, h, s in faded:
            self.assertLessEqual(m, h * 16.7 / 250 + 0.01, pop)         # one frame flips at most dt / fade of what differs
            self.assertGreaterEqual((s - 1) * 1000 / 60, 250 - 17)      # the transition lasts at least the fade time
        off = sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream" + BUD)         # fail-first: without the fade every swap is hard
        self.assertGreater(off["inv"]["hardSwaps"], 3 * d["inv"]["hardSwaps"])
        self.assertEqual(off["r1"]["fades"], 0)

    def test_fade_reverted_mid_way_stays_continuous(self):
        d = sim(scenario="jitter", q="core=1&bake=0&fade=250" + BUD, period=0.7)
        self._fade_ok(d, "jitter", STEP)
        self.assertGreaterEqual(d["r1"]["fades"], 8)

    def test_fade_with_eviction_pressure(self):
        for d, name in ((sim(scenario="backforth", q="core=1&bake=0&budget=24&fade=250"), "backforth"),
                        (sim(q="core=1&bake=0&fly=street&speed=82&flymode=stream&fade=250&budget=30"), "street 82")):
            self._fade_ok(d, name)
            self.assertGreater(d["r0"]["evictions"], 0, name)
            self.assertEqual(d["inv"]["memNeg"], 0, name)

    def test_fade_with_every_r0_fix(self):
        self._fade_ok(sim(q="core=1&bake=0&fly=street&speed=30&flymode=stream&fade=250&fix=all&dur=14"), "fix=all")


@unittest.skipUnless(NODE, "node not found")
class Analyse(unittest.TestCase):
    """fly.js analyse(), R1 additions (pure)"""
    CODE = r"""
const F=require('./compiler/web/static/fly.js');
function run(o){o=o||{};const n=1800,dt=[],work=[],sw=[],sin=[],late=[];
  for(let i=0;i<n;i++){dt.push(16.7);work.push(4);sw.push(0);sin.push(o.sin||0.2);late.push(0);}
  for(const [a,b] of o.late||[])for(let i=a;i<b;i++)late[i]=1;
  return {path:o.path||'street',speed:o.speed||30,fixes:[1,2],t:{dt,work,sw,sin,late},pop:o.pop||null,fadeMs:o.fadeMs||0,ring:2,sms:1.5,
    r1:o.r1===null?undefined:{wantIssued:9,ringIssued:20,wantBytes:1,ringBytes:2,ringCancels:0,ringEvictedUnshown:0,teleports:0,boostFrames:3,fades:5,fadeSnaps:0,fadeShaderMiss:0,texWaits:1,
      units:{tex:{n:4,ms:3.2,max:0.8,over:0},build:{n:0,ms:0,max:0,over:0},warm:{n:10,ms:14,max:2.6,over:1}}}};}
const o=run();
console.log(JSON.stringify({
  fadeOk:F.analyse(o,run({fadeMs:250,pop:{n:30,maxPct:0.11,hardMaxPct:1.6,over05:0,fade:true}})),
  fadeShort:F.analyse(o,run({fadeMs:100,pop:{n:30,maxPct:0.11,hardMaxPct:1.6,fade:true}})),
  hard:F.analyse(o,run({pop:{n:30,maxPct:0.9}})),
  noPop:F.analyse(o,run()),
  late:F.analyse(o,run({late:[[100,130],[500,505]]})),
  work:F.analyse(o,run({sin:2.4})),
  fast:F.analyse(o,run({speed:82})),r0:F.analyse(o,run({r1:null})),
  ep:F.lateEpisodes(run({late:[[100,130],[500,505]]}))}));
"""

    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, "-e", cls.CODE], capture_output=True, text=True, timeout=60, cwd=REPO)
        if r.returncode:
            raise AssertionError(r.stderr[-2000:])
        cls.a = json.loads(r.stdout.strip().splitlines()[-1])

    def test_pop_line_needs_a_fade_of_250_ms_and_a_small_per_frame_change(self):
        a = self.a
        self.assertTrue(a["fadeOk"]["pop"]["pass"] and a["fadeOk"]["pass84"])
        self.assertEqual((a["fadeOk"]["pop"]["hardMaxPct"], a["fadeOk"]["pop"]["perFrame"]), (1.6, True))
        self.assertFalse(a["fadeShort"]["pop"]["pass"])
        self.assertFalse(a["fadeShort"]["pass84"])
        self.assertFalse(a["hard"]["pop"]["pass"])                     # 0.9 % in one frame, no fade
        self.assertEqual(a["hard"]["pop"]["hardMaxPct"], 0.9)
        self.assertIsNone(a["noPop"]["pass84"])                         # no pop data: the 8.4 verdict stays open
        self.assertTrue(a["noPop"]["pass"])

    def test_late_episodes_and_work_split(self):
        a = self.a
        self.assertEqual(self.a["ep"], {"episodes": 2, "longestMs": 501.0})
        self.assertEqual((a["late"]["late"]["episodes"], a["late"]["late"]["frames"]), (2, 35))
        self.assertFalse(a["late"]["pass"])
        self.assertFalse(a["work"]["mainWork"]["pass"])
        self.assertEqual(a["work"]["mainWork"]["insideP99"], 2.4)
        self.assertTrue(a["noPop"]["gated"])
        self.assertFalse(a["fast"]["gated"])

    def test_r1_counters_reported_and_absent_for_r0_results(self):
        r1 = self.a["noPop"]["r1"]
        self.assertEqual((r1["ringIssued"], r1["boostFrames"], r1["units"]["warm"]["over"], r1["units"]["warm"]["max"]), (20, 3, 1, 2.6))
        self.assertIsNone(self.a["r0"]["r1"])


class ReaderSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = (STATIC / "reader.js").read_text()

    def test_one_issuer_when_the_ring_is_on(self):
        # R2: the selection's own issue loops are skipped with the ring on; ringStep issues
        self.assertIn("if(!RING_T){               // ring on: ringStep is the only issuer (R2)", self.src)
        self.assertIn("if(RING_T>0)continue;               // ring on: ringStep is the only issuer (R2)", self.src)
        self.assertEqual(self.src.count("load(n);"), 4)      # select and select5 (ring off), ringStep, flyPreload (oracle)

    def test_r0_paths_and_defaults(self):
        self.assertIn("FIX_ON=[1,2]", self.src)
        self.assertIn("qn('fade',0)", self.src)              # the fade stays off until RUN_PLAN.md has been run
        self.assertIn("qn('ring',OLD?0:2)", self.src)
        self.assertIn("qn('sms',0)", self.src)               # budget and texture gate stay off until RUN_PLAN.md has been run
        self.assertIn("qn('smsnow',0)", self.src)
        self.assertIn("if(FX[2]&&SMS>0)texNeed(n);", self.src)
        self.assertIn("if(!RING_T)evictStep();", self.src)   # LRU and #6 eviction kept for ring=0
        self.assertNotIn("Math.random", self.src)

    def test_fade_adds_no_shader_variant(self):
        # F4: base materials and fade clones share one cache key and one hook body
        self.assertIn("function fadeKey(){return 'o3e-fade@1';}", self.src)
        self.assertIn("m=mats[name]=V.material(name,r,tex);if(FADE_MS>0)fadePatch(m,FADE_U0);", self.src)
        self.assertIn("const FADE_U0={value:2}", self.src)


if __name__ == "__main__":
    unittest.main()
