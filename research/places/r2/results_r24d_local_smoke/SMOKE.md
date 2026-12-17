# R2-4d local schema smoke, 2026-12-16

**LOCAL-MEASURED — Chromium smoke BLOCKED before navigation. No browser or GPU verdict.**

LOCAL-MEASURED — The installed r2/r24d passed all 273 hashes. The local runner prepared the two 13.9 m/s bake entries from the pinned plan. Creating a local listening socket failed with PermissionError (EPERM). The isolated namespace setup also failed at netlink socket creation. Headless Chromium with software GL stopped on a denied socket option, and the alternate startup without crash reporting stopped on denied socket shutdown. No observed.html browser output exists from these attempts. No remote machine was used.

## Supplementary Node check

LOCAL-MEASURED — A scratch adaptation of compiler/tests/test_reader2_chunks.mjs ran the installed observed.js, fly.js, four real Node worker threads, ABI-3 module and r147 scene objects. It exposed the reader closure for the existing test harness, provided DOM and animation-frame callbacks, mocked texture transport, and recorded simulated GL operations, with separate warm and visible VAO tracking and camera frustum checks. This was a schema exercise. It cannot validate actual GL behavior, a browser network stack, or measurement quality.

LOCAL-MEASURED — An initial fixture lacked canvas client dimensions and loaded only four tiles. Setting the simulated CSS viewport to 2210 × 918 restored coverage. Accelerating the mock frame clock allowed the oracle to complete but the stream missed show coverage and was rejected. Repeating the stream at wall-clock pace passed reduceRun without changing the reducer or relaxing assertions. The two accepted observations were separate simulations, not a paired browser run.

| LOCAL-MEASURED schema item | Oracle | Stream |
|---|---:|---:|
| Distinct completed layout-2 IDs | 33 | 33 |
| Chunks / objects | 221 / 221 | 221 / 221 |
| Aligned group rows | 256 | 252 |
| Warm buffer bytes recorded | 80,507,314 | 80,507,314 |
| reduceRun | accepted | accepted |

LOCAL-MEASURED — Stream had 4,400 matching run and frame rows, 25 L2 IDs with 19 run-first. The real per-ID chunk, object, group, byte, first-show and warm conservation assertions passed. The oracle exits before the stream-only VAO, upload and charge checks. No simulated timings are reported.

## Outstanding local operation

DEDUCED — Run from the repository root in an environment that permits the existing local isolated browser test. The runner serves the installed child unchanged, supplies a two-entry suite plan in memory, uses a fresh profile and passes both results through reduceRun. Require two accepted records, preserve failures separately and keep raw JSON and profile outside the repository. Use only one run at a time with an 8 GiB resident limit. Do not impose a virtual memory limit.

```sh
set -eu
data="$HOME/open3dearth-data"
out=$(mktemp -d)
nice -n 19 taskset -c 15 unshare --map-current-user --keep-caps --net sh -ec \
  'ip link set lo up; exec setpriv --bounding-set=-all "$@"' run \
  "$data/envs/py/bin/python" -I -B research/places/r2/tools/r24d_smoke.py \
  "$data/r2/r24d" "$out/smoke"
```
