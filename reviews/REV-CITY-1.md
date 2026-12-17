# REV-CITY-1: independent adversarial review of the city-build prerequisites (C-0/C-2a, C-2b, C-3a)

TASK: REV-CITY-1 | role REVIEWER (read-only) | model Fable 5.2 (implementer family: Codex) | 2026-12-17, about 11:55 AM EST
Reviewed at HEAD 9959fee (all file:line references are HEAD lines). Commits: 794388f (C-0/C-2a), e3ed4e5 (C-2b), 9959fee (C-3a); abd3eaa (C-1b) read only where the three depend on it.
Design reference: research/places/r2/R2-CITY_PREREQ_NOTE.md sections 3, 4, 6, 7; R2-56_PLAN.md section 17 (floor 100,000,000,000 B on /home, no 250 GB cap, separate pinned checkout).
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.

## Verdict: ACCEPT-WITH-RESIDUALS

No finding lets the build cross the floor through its own checked writes, lose the old site, or accept a stale or
edited manifest. Two residuals (F1, F2) should be closed or explicitly accepted BEFORE the chunk phase starts,
because they can stop or mis-guard a multi-day run. F3 and F4 before the city stitch. The rest are followers.

## Evidence I produced (LOCAL-MEASURED, nice 19, core 15, logs in /tmp/claude-1000/rev1/)

| Check | Result |
|---|---|
| compiler/tests/test_diskbudget.py | 19 passed |
| compiler/tests/test_stitch_publish.py | 15 passed |
| compiler/tests/test_web_manifest.py | 11 passed |
| compiler/tests/test_city1.py | 27 passed, 1 warning |
| Probe 2 (job outgrows its claim, 1 TB above the floor) | run stops with `disk_floor` three times out of three, attempt not counted, second job never starts |
| Probe 3 (canonical form against Node `JSON.stringify` + UTF-16 key sort) | byte-equal on 200,015 numbers and 13 difficult keys (3,678,424 bytes) |
| Filesystem layout | /home, the data root and the repository are one btrfs subvolume `@home`, st_dev 56; free 464,643,457,024 B (89 % used) |

Working-tree caveat, LOCAL-MEASURED: during this review another job left uncommitted edits in
compiler/web/build.py, scan.py and stream.py (C-4a in progress; not reviewed here). The four test files were
therefore run twice: in the working tree and in a scratch clone of clean HEAD 9959fee (since deleted). The pass
counts above are the same in both. Probes 1, 2 and 4 use only diskbudget.py and chunks.py, probe 3 only
manifest.py; none of those files has uncommitted changes.

Probe scripts are in the session scratchpad (`.../scratchpad/rev1/probe1.py` to `probe4.py`); they may expire.
Not run: the three process-fixture tests the implementer skipped, any real out-of-space or power-loss case,
any city or Fells build, any browser test.

## Findings, by severity

### F1 (MEDIUM, fix before the chunk phase). A job that outgrows its reservation stops the whole run as "disk floor", whatever the free space, and the same stop repeats on every rerun
- LOCAL-MEASURED (probe 2). `DiskBudget.check` raises `DiskFloor("write exceeds its reservation")` when the
  owner's next bounded write is larger than what is left of its claim (compiler/web/diskbudget.py:126-128).
  The store write calls this for every section (compiler/web/chunks.py:1588-1591). `run_jobs` treats any
  `DiskFloor` as a disk stop: all jobs are stopped, the attempt is not counted, the status is `disk_floor`
  (chunks.py worker/halt in `run_jobs`), and `build_run` raises `DiskStop()` with the fixed text
  "stopped at the disk floor (rerun the same command to resume)" (chunks.py:48-50, 1652). The real reason is lost.
- DEDUCED. The claim is `max(disk_min_job_bytes, 1.5 x modelled scratch + store)` (compiler/web/city/__init__.py:262)
  and is the same on every rerun, and that job is the first pending one in table order, so the run cannot pass
  that chunk. On failure the build and truth directories are removed and only `compile` is kept
  (chunks.py:1615-1624), so the retry starts from nearly the same baseline. The operator sees exit 3 with
  hundreds of GB free. Recovery exists but is not written anywhere: raise `disk_min_job_bytes` (it is outside
  the plan digest, city/__init__.py:340-342) and rerun.
- ESTIMATE of likelihood: low. The saved Fells runs show compile + build of 170 to 380 MB per chunk
  (data root city1/f2x2, f3x3 run.json) against a 4,194,304,000 B minimum claim, a margin above 10 times.
  But those are retained sizes, not peaks, and the peak of the compile and adapter steps is UNMEASURED
  (handoffs/C-2a-1.md says so itself).
- Not a floor breach: this is fail-stop. It is a progress and diagnosis defect for an unattended multi-day run.
- Suggested repair (one rule): on overrun, under the table lock, try to enlarge the claim by the missing
  amount through the normal admission test; stop only if that fails; and give the overrun its own reason
  text and its own log line with the sampled peak. Add the test: overrun with ample space completes; overrun
  with no space stops once and resumes after space returns.

### F2 (MEDIUM, decide before the chunk phase). A filesystem is identified by `st_dev`; on btrfs that is a subvolume, not the space pool
- DEDUCED from source. The floor applies only where `st_dev` equals that of /home (diskbudget.py:94-101), and
  job reservations are charged only to the work directory's `st_dev` (diskbudget.py:106-139). /home is btrfs
  (LOCAL-MEASURED). Every btrfs subvolume and snapshot has its own `st_dev` but shares the same free space.
  If the work directory or `--out` ever sits in another subvolume of the same disk, its writes get floor 0 on
  their own check, and the /home check runs with 0 extra bytes: reservations and the write size are not
  counted against the 100 GB floor. Only the "already under floor + guard" case would still stop.
- LOCAL-MEASURED. Today's layout is safe: /home, the data root and the repository all report st_dev 56.
- The README rule "one work tree on a single local filesystem, without nested mounts"
  (compiler/web/city/README.md:12) is not checked by code and does not mention subvolumes.
- Suggested repair: refuse to start when the work or output directory has an `st_dev` different from /home
  but the same `f_blocks` and `f_bfree` as /home (same pool), or simply apply the /home floor and the
  reservations to every volume whose statvfs totals equal /home's. Add one line to the README.
- Related, LOW, DEDUCED: `st_dev` of a btrfs subvolume is not stable across reboots. A stored claim with the
  old number raises "work volume changed" (diskbudget.py:120-121) only for a live owner; after a reboot the
  owner is dead and recovered first (chunks.py:903-905), so I found no failing path.

### F3 (MEDIUM, before the city stitch). The floor arithmetic has never met the real filesystem
- LOCAL-MEASURED (source). Every disk test replaces `statvfs` with a fake, and most also replace the device
  function with `lambda p: 1` (compiler/tests/test_diskbudget.py:18-27). With that fake device the growth
  credit of `_allocated` is switched off, because no real file has st_dev 1 (diskbudget.py:68-69): my probe 1
  accepted a write far above its claim under the fake device and refused it under the real one. Only two
  tests (`test_guarded_batch_refusal_and_owner_growth`, `test_existing_scratch_and_duplicate_token`) use real
  devices. B2 and B4 therefore prove the ledger logic, not the accounting against real files.
- HYPOTHESIS. On btrfs, `f_bavail` can lag buffered writes until the next commit, compressed or reflinked
  files make `st_blocks` differ from pool usage, and metadata exhaustion gives ENOSPC with data space left.
  If the lag is longer than the 5 s poll, the 2,000,000,000 B guard is the only cover. Not measured by anyone.
- DEDUCED. The stitch runs with a guard of 0 (`DiskBudget(a.work)`, compiler/web/__main__.py:155), so it may
  stop exactly at the floor; any lag or rounding goes under it by that amount.
- ESTIMATE in the code, stated honestly by the implementer: the 100,000,000 B/s per worker rate
  (diskbudget.py:18); the busiest measured 5 s window was 13,281,098.8 B/s for the store step only.
- Suggested: one permitted measurement on /home (write 1 to 2 GB in a scratch directory, sample `f_bavail`
  every 0.5 s until it settles; record the lag), then set the guard for both phases from it.

### F4 (LOW-MEDIUM). The outer 4,000 MiB gate runs before publish recovery
- DEDUCED. `city-stitch` first requires floor + 4,194,304,000 B (compiler/web/__main__.py:155-156) and only
  then enters `stitch_streamed`, where the interrupted-publication journal is reconciled
  (compiler/web/stitch_cache.py:98-101, 204-221). After a crash just after the exchange, with free space
  near the floor, the unverified new site stays live and the old one stays parked until space is freed.
  The implementer lists this as a residual (handoffs/C-2b-1.md, last section); I confirm it. Recovery itself
  writes nothing large, so it could run before the gate.

### F5 (LOW). Whatever directory already exists at `--out` is retired and deleted
- LOCAL-MEASURED (their own test `test_disk_status_and_rollback` starts from a directory holding a foreign
  file and ends with it gone). `publisher` refuses only symlinks and non-directories (stitch_cache.py:25-26);
  the guards are "outside the repository" and "not inside or around the work tree"
  (compiler/web/stream.py:316, 323). A mistyped `--out` naming a real directory is exchanged, verified and
  then removed by `discard_stage` (stitch_cache.py:105-107, 259). The old rmtree path had the same behaviour,
  so this is not a regression. Suggested: accept an existing `--out` only if it is empty or holds `tiles/`.

### F6 (LOW). The single-region publish in build.py has no journal and no post-exchange check
- DEDUCED. compiler/web/build.py:1301-1308 exchanges the stage with the old site and relies on the `finally`
  to remove the retired generation. A kill between the exchange and the `finally` leaves the old site as a
  hidden `.web1_*` directory beside the output for ever (disk leak, no wrong bytes), and the installed tree
  is not re-verified as the stitch path does (stitch_cache.py:250-251). Not the city path.

### F7 (LOW). A journal left by another work tree blocks for ever and keeps the old site on disk
- DEDUCED. The checkpoint root is keyed by the work path (stitch_cache.py:91). If work tree A dies after its
  exchange and work tree B later publishes to the same `--out`, A's next start sees an inode pair matching no
  recorded case and raises "ambiguous interrupted stitch publication" (stitch_cache.py:219-220) on every run,
  while A's stage still holds a full old site. Fail-closed and correct, but the manual cleanup is undocumented.

### F8 (LOW). Owner identity has no boot identity
- DEDUCED. An owner is host + pid + start ticks since boot (chunks.py:773-782). After a reboot another
  process with the same pid and the same start tick would count as the live owner: the row stays "building"
  with its reservation until that process exits. SPECULATION on likelihood: very small for a build started by
  hand. The same identity is used by the older `kill_orphans` path. Adding `/proc/sys/kernel/random/boot_id`
  to the owner record closes it.

### F9 (LOW, for C-3b). The canonical form is sound here, but only this one implementation exists
- LOCAL-MEASURED (probe 3). `manifest._encode` equals Node's `JSON.stringify` with keys sorted by UTF-16 code
  unit on 200,015 numbers (random bit patterns, decades from 1e-12 to 1e15, rounded values, -0, 5e-324, 1e-6,
  1e-7) and on keys including U+0000, U+007F, U+2028, U+E000, U+FFFF, an emoji, and composed against
  decomposed "e" with accent.
- LOCAL-MEASURED (source). Fail-closed cases: NaN, infinities, magnitude 2^53 or more, non-string keys, lone
  surrogates, numpy scalars that are not Python floats (compiler/web/manifest.py:17-43); duplicate keys at
  load (manifest.py:56-62). Only the top-level `build` is exempt (manifest.py:46-48); `test_binds_every_leaf`
  mutates every leaf and I read it as a real test. Covered identity fields: area, axes, per-node id, lvl, err,
  bbox, children, origins, frame, bake, object root + sha256 + bytes + raw, reader file digests, tables digest,
  frame digest, CRS, cell sizes, materials digest, daylight digest, store-plan digest
  (build.py:843-867, manifest.py:70-79, objects5.py:69-77). I found no omitted field that defines a tile's place.
- DEDUCED residuals: (a) 1 and 1.0 hash the same, by design; (b) the digest is over the re-serialised form,
  not the file bytes, so every reader must re-implement this encoder exactly, and JavaScript `JSON.parse`
  silently accepts duplicate keys that Python refuses; (c) no golden vector file exists in the repository for
  the JS and Rust readers. Suggested for C-3b: commit a vector file (the probe 3 set is a start) and consider
  adding the sha256 of the raw index.json bytes to the pointer as a cheap first check.

### F10 (LOW). Test strength notes
- LOCAL-MEASURED (source). `test_placement_refusals` (compiler/tests/test_web_manifest.py:19-68) counts any
  `ScanError` as a refusal and has no intact control on its framed fixture. All 14 mutants are in fact stopped
  by the same first check (pointer digest), so it shows the digest, not the 14 individual rules. The separate
  rules are shown only for four cases in `test_resigned_invalid`. A re-signed mutant per rule (frame, bbox
  order, err, level under wrong parent) would complete design criterion C2.
- LOCAL-MEASURED (source). B6 is real: 20 forked self-SIGKILLs around the exchange with byte comparison of the
  public path, plus torn-pointer recovery (compiler/tests/test_stitch_publish.py:118-146).
- LOCAL-MEASURED (source). B2 uses threads with separate table handles; `flock` is per open file, so the
  exclusion is real. Separate processes are covered only by the implementer's scratch probe, not by a test.
- DEDUCED, minor: `JobTable.done` re-checks the budget for its own table rewrite (chunks.py:838-844, 924-931).
  A finished job whose rewrite is refused at floor + guard is put back to pending and redone later; the
  transition frees a reservation, so it could use the same `releasing` path as a cancelled job.

## What I tried to break and could not (DEDUCED from source unless marked)

- Two claimers on one free-space snapshot: claim, dead-owner recovery and reservation are one locked
  transition written atomically (chunks.py:901-917). The watchdog's "would it fit without the newest job"
  projection never grants space (chunks.py:864-873).
- Waiting for ever at the floor: admission refusal closes admission, drains and returns `disk_floor`; exit 3.
- Lock leaks to children: Python opens the lock files close-on-exec, so a dead scheduler frees `city.lock`.
- Publication: old/new inode pair and tree digest are journalled and fsynced before one `renameat2` exchange;
  every crash point I enumerated (before exchange, after exchange, after verify, during cache cleanup, first
  install, failed rollback) lands in a recorded case or fails closed (stitch_cache.py:204-262).
- Cache reuse: a tile is reused only with a record bound to store hashes, code version, library and reader
  files, and after re-hashing the file (stitch_cache.py:119-130, 137). Published files are never rewritten in
  place through a shared hard link.
- Stale or downgraded manifest: missing pointer, old-style pointer, moved build directory, changed materials,
  index stripped of every format-2 marker, pointer changed during the scan: all refused
  (compiler/web/scan.py:732-765, 855-860; tests pass).
- C-0: an input of kind "ops" is refused before planning (city/__init__.py:335); the rule matches how the
  pipeline detects ops inputs. `chunk-build --city-mode` does not go through this guard (not the city command).

## Not verified (insufficient evidence)

Real ENOSPC or quota on btrfs; power loss; `renameat2` on a filesystem other than the local btrfs; the three
skipped process-fixture tests; reservation and stitch estimates on dense city inputs; the cost of the
whole-site hashing (three full reads) and of the per-poll directory walk at city scale; C-1b beyond the lines
the three slices call. AGENTS.md rule 12 checkpoint file not written: my assignment allows this review file only.
