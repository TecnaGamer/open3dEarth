# R2-3j design before implementation

LOCAL-MEASURED (3h, 3i, 3i-win handoffs). Street82 V9 had 35/33/38
late frames. The isolated 3h arrivals under R1 costs left nine tiles due
at 24 draws and seven at 96. No Windows SMS arrival trace available.

DEDUCED (R2-3 design B5/T-R5, 3gi review F2, reader and R1 sim).
streamStep rotates texture/build/warm once, boosting class zero only.
warmRun charges chunkBuild's entire buffer on draw one. The rate includes
traversal and draws, ignores zero-byte samples, and cannot bound free
continuations. Isolation further wastes service. Raising only the cap
misses both costs. Timing individual draws would require extra renders.

DEDUCED decision. One admission test in warmRun for default core SMS
chunks. Reserve scissor time plus draws times learned ms/draw plus
bytes/rate against remaining time. Keep 1 MiB and 96 ceilings. Train draw
cost on continuation-only batches to avoid confusing uploads or first-use
programs with VAO cost. Clamp samples, ignore empty/tiny measurements.
After four queued frames permit up to min(2,smsnow) ms for warm only,
never reduce sms or wanted-now smsnow. Subtract earlier work. Retain
one forced first draw alone when indivisible. No hard wall-clock guarantee.
Explicit numeric warmn selects the old fixed-cap path including rate,
24 isolation, warmiso override. No changes to no-SMS or core-off scheduling.
Keep absolute fix lists (empty/all/off included). Support additive +14
(URL-encoded %2B or raw +), keep implied 10 and warn on absolute lists
omitting 10. Preserve core-off parsing and fallback precedence.

DEDUCED ownership. load stamps each enqueue including reload after eviction,
urgent owns priority, evict removes stale entries, warmFinish/waitStep own
readiness. No persisted state, ID lookup, worker protocol or version change.
Selection is synchronous. Partial work resumes at warmI, renderer failure
still aborts the frame. Profiling observes the same unit. Cold shaders,
timer precision, changing costs, other stages and sustained overload can
still defeat deadlines.

ESTIMATE acceptance. Replay actual 13 charge lists with R1 0.15 ms fixed,
0.002 ms/draw at 4 ms/MiB (stress) and 1 ms/MiB (capacity sensitivity,
not a hardware fit). Require smaller maximum completion age and peak than
HEAD, zero due in capacity case, check each modeled frame against allowance
or a single indivisible draw, EMA limits, override equivalence, additive
boot compile plus freeze, raw core-off regression and eight behavioral kills.

## LOCAL-MEASURED capacity reassessment

The 13 lists total 33.431 MiB. At 4 ms/MiB the uploads alone need
133.72 ms before overhead, versus at most 45 x 2 = 90 ms pre-deadline.
At 1 ms/MiB keeping the 1 MiB ceiling took 50 units (four tiles due,
age 24). Whole-buffer packing wastes headroom even after learning.

DEDUCED revision before changing admission. Keep 1 MiB normally and
on explicit warmn. Permit up to two MiB only in aged adaptive batches,
still within the same joint time estimate. Price the upload from measured
time less the fixed reserve and minimum draw cost to avoid charging
these twice, keeping the R1 rate clamps. Test the normal, aged, explicit
and time ceilings separately. No second render or deadline relaxation.

## DEDUCED final policy and limits

Only core=1 with sms>0 and no finite nonempty warmn uses adaptive
admission. A numeric warmn is floored with minimum one and disables both
age and time adaptation, retaining the historical byte-rate check.
warmiso=1 isolates uploads above 524288 bytes, warmiso=0 permits sharing,
otherwise isolate only at 24. Default max 96. Aged means at least four
frame increments since any queued chunk tile entered warmQ. Time available
is max(current budget, min(2,smsnow)) less prior work, with smsnow at least
sms. No age boost for subsequent stages. Byte ceiling 1 MiB or 2 MiB
aged. The original forced first mesh remains the sole oversized exception.

ESTIMATE. Initial draw reserve 4 microseconds, continuation-only EMA
70% previous plus 30% sample clamped to 2–250 microseconds. Reserve
0.15 ms per scissor from R1. Byte samples subtract this and the draw
floor only, so excess draw cost can also reduce the learned byte rate.
Tiny samples (<=0.02 ms) ignored. Cold compilation or timing changes
can still overrun. Aging raises capacity without changing priority,
so it cannot prevent starvation under unbounded higher-priority traffic.

DEDUCED. Under core=1 a leading plus before a numeric list retains 10.
URLSearchParams decodes raw plus to space, so a leading encoded space
also qualifies. Plain fix=14 is absolute with S.core.notes, fix=+14
or fix=%2B14 requests 10 and 14, fix=10,14 equivalent. fix=all keeps
1–9, empty keeps 1,2, off suppresses core defaults. No implicit 14.

## R2-3j-fix design gate

DEDUCED from review F1–F8 and B5. Keep warmRun as sole admission owner.
Prefer a lower prior to inferring two unknown costs from one mixed sample.
Compare constant headroom with headroom on variable uploads. Constant
headroom risks losing whole buffers on stable traces. Keep raw R1 timing
for fallback and a separate adaptive byte estimate. Stamps belong to load,
including reload, and service age to actual accepted draws, never a peek.
Expose session counters through the existing core result. Ignore malformed
repeated signs in core mode before numeric coercion. No persisted state,
new queues, async work or changes to failure recovery.

ESTIMATE gates. Retain street82 age, deadline and frame limits. Require
sustained urgent age and peak and both noisy shapes' multi-draw overruns
at most explicit 24 on identical inputs. Verify mixed cap, load versus
fallback stamps, parser precedence, rate isolation and counter semantics.

## R2-3j-fix policy and experimental limits

DEDUCED. A raw or encoded single plus still adds to defaults. With
core requested, two leading plus/space characters make that token junk
before Number conversion. Thus fix=++14 and fix=%2B%2B14 give [1,2]
with the missing-10 note, while fix=+14,off gives [14] without core.
Other valid comma-separated tokens still apply. Core-off retains Number.

DEDUCED. S.core.uploadRate prices adaptive draws only. S.r1.warmRate
continues to sample bytes divided by the entire unit time, including
after adaptive service. Fallback-only draws use that raw estimate and
the original 1 MiB ceiling. After a chunk, time and count checks stay
active until the selection ends. In the existing result.core (also
present with prof=1), warmAuto indicates configured mode, agedFrames
counts warm stages whose time budget actually increased, warmAgeMax
is the largest frame age of an admitted chunk draw, and drawMs is
the final continuation estimate. Counters initialize only in automatic
mode. An urgent 3 ms frame gets no time increase even with aged work.
A reload replaces the previous stamp, including on JS fallback.

ESTIMATE. Compare the last eight valid adaptive upload samples. When
the fastest exceeds the slowest by more than 15%, reserve 15% of
remaining time. For batches over 512 KiB also scale this allowance by
min(1, slowest rate / EMA rate). This guards against a fast sample
making a costly upload look cheap. Old samples expire on subsequent
uploads. Single forced draws remain exempt. An outlier can temporarily
reduce throughput. No windows or timing data persist across sessions.

LOCAL-MEASURED. The review did not include the scratch generator or
seed. Reconstructed deterministic fixtures use seed 42 per size and
jitter stream, 64 urgent arrivals four frames apart or 13 street82
offsets, 12 groups of five draws at 110–330 KiB or five groups of
twelve at 510–550 KiB. Each group uploads once. Noise multiplies
the full unit time by 0.5–1.5. Compare multi-draw overruns against
the same 1.5/2/3 ms allowance in both runs. These are synthetic
scenarios, not an exact reproduction of the review's random sequence.

| LOCAL-MEASURED scenario | explicit 24 age / peak / over | automatic age / peak / over |
|---|---|---|
| Sustained urgent | 34 / 485 / 0 | 32 / 455 / 0 |
| Noise A | 50 / 605 / 18 | 72 / 590 / 9 |
| Noise B | 100 / 612 / 0 | 100 / 612 / 0 |

LOCAL-MEASURED. The 5 µs candidate missed the street82 stress age
bound by one frame. At 4 µs, stress returned to 41 frames, 681 peak
and seven due. At 1 ms/MiB the same policy gave seven frames, 275
peak and none due. Removing just the 15% reserve gave two noisy B
overruns. The extra margin costs 22 frames of maximum age versus
explicit 24 in noisy A. Real hardware timing remains unmeasured.
