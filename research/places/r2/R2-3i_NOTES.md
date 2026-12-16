# R2-3i warm scheduling

## DEDUCED design before edits

Inputs are the R2-3 design B5 and T-R5, 3c review F2/F5, 3f review,
3g notes and 3h Windows handoff. Keep reader warmRun as the only admission
point. load enqueues built tiles, urgent orders them, evict removes them,
warmFinish and waitStep own readiness. chunkBuild charges each upload on
its first draw and zero on continuations. Profiling, fake GL, visibility,
fly and texture waits depend on exactly-once consumption. No change to
worker, storage, ordering, draw restoration or lifecycle. Synchronous
selection cannot race a worker callback. Eviction discards partial progress
and reload creates fresh meshes even for reused IDs. No persisted counters
or version migration. A render exception still aborts the frame.

Compare raising just the cap (3h mitigation), removing it (unbounded VAO
work on zero-byte draws) and sharing within existing limits. Choose sharing
and 96, with effective 24 restoring both legacy gates. Preserve JS fallback.
One warm call per frame. Keep sms=0 at warmmb (4 MiB), sms>0 at the smaller
of 1 MiB and remaining ms times learned rate. No reliable intra-draw clock
cutoff. A forced first draw may exceed the limit alone. Keep progress at
zero budget. Test before changing either SMS guard.

Acceptance requires old-default failure, reduced peak remaining meshes and
completion age with no remaining work at the 82 m/s episode for sms=0,
legacy equivalence, exact byte and mesh boundaries, forced progress,
multi-oversize sharing, SMS comparison, six mutation kills and byte-identical
flags-off R1 stdout against 282980f. Keep legacy corpus assertions on the
explicit legacy arm. Synthetic costs cannot establish GPU timings or pop.

## LOCAL-MEASURED R1 cross-check

Ran test_reader2_prof.simulate with fly=street&speed=82&dur=12&sms=1.5&smsnow=3&core=1,
with and without warmn=24. R1 has synthetic JS workers. In a scratch copy
of the reader at warmQ.push, greedily grouped successive simulated draws
up to 524288 bytes, marked them chunk and charged geoBytes to the first
draw of each group. Stamped frameNo at enqueue and sampled remaining draws
and oldest age at entry to streamStep, including settle. Both drained.

| cap | peak draws | oldest frames | units | boosted frames | longest modeled unit ms |
|---|---:|---:|---:|---:|---:|
| 24 | 878 | 54 | 158 | 73 | 4.26 |
| 96 | 878 | 52 | 155 | 71 | 6.22 |

ESTIMATE. R1 still bills simulated GL per geometry on first use, builds
one JS mesh per unit and uses synthetic arrivals. Its spread of upload
cost across draws differs from shared buffers. The separate 3h replay
uses real worker charges and bills all bytes at the first draw.

DEDUCED. streamStep rotates texture, build and warm, calls warmRun at most
once, and forces progress only when no earlier stage did work. The initial
262144 B/ms allows 384 KiB at 1.5 ms or 768 KiB at 3 ms before contention.
Positive bytes update a smoothed rate, zero-byte continuations still take
time. At R1's assumed 4 ms/MiB the 1 MiB ceiling may already cost more
than the entire frame's streaming allowance. Raising that ceiling or
forcing a second unit lacks timing support. Keep the shared cap and
sharing rule only. The 3h warmn=96 Windows trials still isolated oversize
draws. Recheck on hardware for both modes before inferring pop or p99.

## LOCAL-MEASURED isolated queue replay

test_reader2_chunks.mjs reads the 13 L2 draw-charge lists from the offline
Fells corpus after JS/WASM comparison. Arrival offsets are B in the first
episode of results_r2_3h_win/analysis_diag.txt. The test executes reader
warmStep or streamStep with a fake scissor clock. Peak counts remaining
meshes after service. Age is the largest frame difference from arrival to
final service. Due counts unfinished tiles just before frame zero service.
The old default failed the reduction assertion. In each mode the explicit
24 replay matches the 282980f default including per-unit draw counts.

ESTIMATE. Service can start in the arrival frame. Equal priorities keep
FIFO order, then all remaining tiles become wanted at frame zero. This
isolates the 13 tiles without other work or evictions. R1 costs are
0.15 ms per scissor, 0.002 ms per draw and 4 ms/MiB. A zero due count
does not guarantee a stall-free flight or bounded queues under sustained
overload. SMS uses the same arrivals to compare service capacity. The
Windows trace supplied no SMS build timestamps.

LOCAL-MEASURED. Isolated replay results follow.

| SMS ms | warmn | peak meshes | max age frames | tiles due | warm units |
|---|---:|---:|---:|---:|---:|
| 0 | 24 | 681 | 43 | 7 | 71 |
| 0 | 96 | 128 | 2 | 0 | 17 |
| 1.5 / 3 | 24 | 756 | 58 | 9 | 86 |
| 1.5 / 3 | 96 | 638 | 41 | 7 | 69 |

DEDUCED. Both models retain significant SMS queueing.

HYPOTHESIS. The isolated replay
improves more because it includes real oversized uploads and excludes
competing work.

DEDUCED. The small change leaves the SMS controls intact. No
additional rate tuning is justified by these simulations.

## R2-3gi-fix design and coordinator table text (DEDUCED)

Replace the previous default policy above. In the knobs row use
`WARM_N=Math.max(1,Math.floor(qn('warmn',SMS>0?24:96)))` and
`WARM_ISO=Q.has('warmiso')?Q.get('warmiso')==='1':WARM_N===24`.
Only CORE applies these gates. Record warmN and warmIso on S.core so
fallback comparisons can still strip the core record. warmRun alone
admits draws. Keep all existing byte, forced-progress and lifetime rules.
Use warmn=96&warmiso=1 for the 3h configuration, warmn=24&warmiso=0 for
sharing at 24. A cap of 12 shares by default. SMS defaults to legacy
24 with isolation because the byte rate cannot price continuations and
a new cost estimator would mix upload and draw times. This is a cap,
not an elapsed-time guarantee. Retain the explicit 96 SMS comparison.
Require exact legacy SMS replay, both overrides, 12/24/96 boundaries,
and the original no-SMS backlog result. F3 remains a hardware question.
