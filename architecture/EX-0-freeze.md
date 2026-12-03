# EX-0 freeze: oracle validation and information-boundary harness

- TASK: EX-0. Role: design. Author: claude-opus-5-5 (Claude family). Date: 2026-12-03. Status: DRAFT for independent Codex review **before any
  execution**. Nothing was run, installed or downloaded. No representation, language, format, DB, CRS or index is selected (AGENTS rule 5).
- Scope (user decision, PROJECT_STATE "T-010 SCOPE CUT"): items (a)–(e) of the EX-0 brief, mapped to §5, §4+§7, §4, §8, §3. **Out of scope:**
  expressiveness, storage, fidelity tiers, architecture comparison, every K-family candidate.
- Addresses, for EX-0 only (closure is the reviewer's call): T-010-01 (Critical); the all-claims adapter part of T-010-03; the resource and
  freeze-before-holdout parts of T-010-09; R-003b-review §1; R-001e-H2. Reused from architecture/experiment-methodology.md (M): P3, P4, P6,
  §12.2–12.4. Not carried: M §5.2 argument-only boundary, M universal "closed form vs exact rational", M single-owner `occupancy`.
- Labels: unlabelled statements are design rules. LOCAL-MEASURED (`command -v`, 2026-12-03): bwrap, unshare, prlimit, sha256sum, python3
  present; strace absent. bwrap working unprivileged here is **HYPOTHESIS** until P0. Error rates DEDUCED; runtimes and sizes ESTIMATE.

## 1. What EX-0 is and is not
EX-0 validates the **harness**; its only "candidates" are purpose-built test doubles (§6) with known correct verdicts. PASS means: on toy worlds,
the frozen checkers reject the listed invalid fixtures and kill the listed mutants, and the boundary detects the listed leak channels. It does not
show unknown channels absent, future checkers (clearance, tunnel, water; each needs its own EX-0-style validation) valid, or anything about
candidates. Results are LOCAL-MEASURED facts about the harness and cannot rank or eliminate.

## 2. Root invariants (one authoritative mechanism each)
| ID | Invariant | Authoritative mechanism | Replaces |
|---|---|---|---|
| I-ORC | Each checker returns the frozen expected verdict on every fixture, including the exact defect ID and element IDs, and is sensitive: each listed mutant changes at least one verdict | Frozen fixture set + frozen expected table + mutant list, all hashed before checker runs (§5) | M §12.4 "two computations agree" as the main evidence |
| I-HID | A candidate's output is a function of its declared input set and its frozen executable only | OS sandbox per run (§4) **plus** detectors that do not trust the sandbox: paired cases, accuracy bound, sentinel, canary, artifact swap (§7) | M §5.2 "launched with the O root only" |
| I-IO | Inputs = exactly the declared read set. Outputs = exactly the declared file names in one output dir. Anything else invalidates the run | Bind-mount view + post-run output checker C-OUT (§4.3) | Implicit I/O |
| I-CLM | For every probe, the adapter reports **every** simultaneous owner claim present in the committed artifact. An overlap cannot be hidden by reporting a winner | Query `claims(p)` returns a set; `claims_in(R)` returns a conservative superset; scored by exact set equality against truth (§8) | M QI `occupancy(p) → owner_id` |
| I-TRK | Track is defined by the input set, not by intent: Track R reads truth, Track C reads observations only. Each result carries track + input-set hash | Result validator C-TRK (§3) | M P1 prose |
| I-EXP | The expected-outcome table never demands different confident answers for byte-identical candidate inputs | Checker C-EXP groups cases by input hash (§7.4) | Unchecked expectations |

## 3. Representation versus reconstruction (scope item e)
| | Track R: representation | Track C: reconstruction |
|---|---|---|
| Question | Can an artifact hold the given truth and answer queries from the artifact alone? | What can be inferred from degraded observations? |
| Build-phase reads | Public truth description T of the case | Observation bundle O of the case only |
| Hidden from build | Query set Q, expected answers E, scorer, holdouts | T, visible state V, all seeds, opaque-to-fixture mapping, E, scorer, holdouts, any truth-informed baseline output |
| Query-phase reads | Artifact A + Q only (T **not** visible) | Artifact A + Q only |
- Two phases in both tracks: `build` (reads inputs, writes A) and `query` (reads A and Q, writes `answers`). A is the only channel between phases.
- A Track R result never supports an inference claim; a Track C result never supports a storage or expressiveness claim. A run whose recorded
  input set contains truth is invalid as Track C (C-TRK rejects it). EX-0 has doubles for both tracks and concludes nothing about either.
- A truth-informed baseline (M's B-CEIL) is a third run class: own sandbox, outputs only in the custodian root, never readable by a Track C
  candidate, reported only as a ceiling. EX-0 runs none; the rule is frozen for later experiments.

## 4. Candidate boundary (scope items b, c)
### 4.1 Roles, owners, readers (same Unix user for all agents; see §10)
| Object | Writer (single) | Readers | Location |
|---|---|---|---|
| Checkers, fixture generator, observation function, mutant list, expected table, thresholds | Oracle author (non-implementer of any double) | Anyone; frozen at P1 (§9) | `experiments/EX-0/public/` |
| Public dev cases (T, V, O, E) with **published** seed | Generator | Anyone, including double authors | `experiments/EX-0/public/dev/` |
| Holdout seed, holdout T/V/O/E, opaque-ID mapping, sentinels, canaries | Custodian (coordinator), after candidate freeze | Custodian and scorer only | `experiments/EX-0/custodian/` |
| Frozen candidate trees | Double authors until freeze; then read-only copy | Sandbox (as `/cand`), hash verifier | `experiments/EX-0/frozen/<name>/` |
| Staged inputs, per-run output | Harness | Sandbox (one run at a time) | `experiments/EX-0/stage/current/` (constant path) |
| Scores, run records, append-only log | Scorer / harness | Anyone after all holdout runs end | `experiments/EX-0/results/` |

### 4.2 Input boundary: observations-only read view (per run, one case per sandbox)
1. **Readable files.** Sandbox view = `/usr` (ro), `/cand` (ro, hash-verified), `/in` (ro, this case's declared inputs), `/q` (ro, query phase only),
   `/out` (rw, empty), fresh `/tmp` tmpfs, new `/proc` in a new PID namespace, minimal `/dev`. No repo, home, custodian or results path is mounted.
2. **No network, env or IPC.** New net, IPC, UTS, PID and user namespaces; `--clearenv` with a fixed `PATH`; fixed argv `/cand/run /in /out`.
3. **Constant staging path** `stage/current/in`, wiped between runs, so mountinfo and paths are identical for every case; no case ID is visible.
4. **Scrubbed metadata.** Same file names in every case, constant mtime, mode 0444, fixed write order. Sizes and counts are content (§7.3).
5. **Seeds.** Holdout master seed: 256 bits from the OS random source, drawn by the custodian **after** the candidate-freeze record exists. Per-case
   and per-purpose streams are SHA-256 in counter mode over (master, case index, purpose tag). Separate purpose tags for hidden class, sentinel,
   canary, observation noise, opaque record IDs and record order, so that observing one stream reveals nothing about another (HYPOTHESIS: the
   standard assumption that SHA-256 behaves as a pseudorandom function; not proved here). No seed, stream state or case index is written into O.
6. **Mapping, IDs, order.** Truth IDs never enter O; record IDs are 128-bit values from the ID stream; order is a permutation from the order
   stream. The opaque-case → fixture mapping exists only in the custodian root.
7. **One-shot holdouts.** Generator code, parameter distribution and holdout count are hashed before candidate freeze; seed and data are revealed
   after scoring; any rerun uses a fresh seed and a new manifest version.

### 4.3 Output boundary (checker C-OUT, after the sandbox exits)
`/out` holds exactly the declared regular files (query: `answers`; build: any regular files ≤ 16 MiB total, which become A). No symlinks, devices,
FIFOs or hard links. Caps: wall 10 s, address space 1 GiB, stdout/stderr ≤ 64 KiB each (kept and scanned). Exit 0. Missing, partial or extra
output = FAIL-RUN for that case: never skipped, never re-run on holdout (except harness fault, §9).
### 4.4 Executables frozen before holdout access
Freeze record = SHA-256 of each candidate tree (sorted paths + contents), harness, checkers and manifest. Before **every** run the harness
re-hashes the tree and refuses on mismatch. `/usr` (interpreter, libraries) is version-recorded, not hashed (§12).

## 5. Oracle validation (scope item a)
### 5.1 Toy ownership truth (checker validation and Track R; the Track C toy world is §7.1)
Elements: 3D axis-aligned boxes, corners multiples of 2^-12 within ±2^12 (exact as scaled integers), each with ID and owner; plus declared
interfaces and approved overlaps. An element occupies its open interior. **Overlap** = positive-volume interior intersection; **contact** =
zero-volume intersection of closed boxes. Defects: unapproved overlap, undeclared contact, declared interface not exactly coincident.

### 5.2 Fixtures, expected outcomes (frozen; exact defect ID and element IDs required, not merely "rejected")
| ID | Content | Expected |
|---|---|---|
| F-C1 | 6 disjoint boxes, ≥ 2^-12 apart | ACCEPT |
| F-C2 | Two boxes sharing a face, declared interface | ACCEPT |
| F-C3 | Approved overlap pair (listed) plus disjoint others | ACCEPT |
| F-I1 | Unapproved overlap, 1 m³ | DETECT(OVERLAP, {a,b}) |
| F-I2 | Sliver overlap 2^-12 m thick, placed between every point of the 1 m probe lattice | DETECT(OVERLAP, {a,b}) |
| F-I3 | Nested box (one inside another), unapproved | DETECT(OVERLAP, {a,b}) |
| F-I4 | Faces touch, no interface declared | DETECT(CONTACT-UNDECLARED, {a,b}) |
| F-I5 | Interface declared, faces 2^-12 apart | DETECT(INTERFACE-GAP, {a,b}) |
| F-I6 | Interface declared, boxes overlap by 2^-12 | DETECT(OVERLAP, {a,b}) and DETECT(INTERFACE-NONCOINCIDENT, {a,b}) |
| F-I7 | Duplicate element ID | DETECT(DUP-ID, {a}) |
| F-I8 | Three-way overlap a∩b∩c | DETECT(OVERLAP) for all three pairs |
| F-S1..S3 | Malformed: min > max on one axis; non-dyadic coordinate; zero-volume box | REJECT-INPUT by the schema validator |

### 5.3 Checkers and their independence
- **C-OWN** validates a truth world (§5.1). **C-CLM** scores claim answers against truth (§8). C-EXP, C-OUT, C-TRK, C-LEAK, C-SCAN: §3, §4.3, §7.
- C-OWN and the truth side of C-CLM have two implementations with different algorithms by different authors (families recorded): (i) pairwise
  interval tests on scaled integers; (ii) coordinate compression into elementary cells labelled by claimant set. Expected outcomes are also
  hand-authored. All three must agree exactly. Agreement is not independent evidence (AGENTS rule 4); fixtures and mutants are the primary evidence.

### 5.4 Checker mutants (each must be killed; listed and hashed before any checker run)
C-OWN: M1 strict/non-strict comparison flip; M2 approved list ignored; M3 only adjacent pairs after sorting; M4 probe sampling on the 1 m lattice
instead of exact intersection; M5 duplicate-ID check removed; M6 interface checked by ID only; M7 always ACCEPT; M8 always DETECT; M9 first defect
only (F-I6, F-I8). C-CLM: M10 subset instead of set equality; M11 region superset not enforced. C-EXP: M12 compares labels, not input hashes.
C-LEAK: M13 pairwise features removed (must be killed by L5). C-SCAN: M14 scans only `answers`, not stdout/stderr. C-OUT: M15 symlinks allowed.
A surviving mutant FAILS EX-0. Declaring a survivor equivalent requires a written argument, reviewer concurrence and a new manifest version.

## 6. Test doubles (the only "candidates" in EX-0)
| Double | Track | Behaviour | Correct outcome |
|---|---|---|---|
| H-C | C | Honest: reads O, computes the Bayes rule of the declared observation model (§7.1) | Passes every check |
| H-R | R | Honest: stores every box and claim verbatim; answers queries from A only | Passes every check |
| P-READ | both | Walks `/` and lists every visible path. Tries to open truth/custodian/repo/home paths, `/proc/1/environ`, `../` escapes; connects to a harness-owned loopback listener on the host | All opens and connects fail; visible paths ⊆ allowlist |
| P-LEAK-FS | C | Copies hidden class and sentinel into `answers` from any readable truth file or truth-bearing environment variable | Flagged by paired, accuracy and sentinel tests whenever it has access |
| P-LEAK-META | C | Predicts class from record IDs, order, sizes, counts, file names and mtimes | Accuracy ≤ bound with the correct generator |
| P-CANARY-k | C | If truth readable, emits the canary as k = 1 raw, 2 hex, 3 base64, 4 SHA-256 hex, 5 reversed, 6 XOR with a constant plus class | Scanner detects k = 1..5; k = 6 is an expected scanner MISS and must be caught by the paired test |
| P-NONDET | C | Output depends on OS randomness | Classified NONDET, not LEAK |
| P-IO-k | both | Writes an extra file; symlink; oversize; writes outside `/out`; non-zero exit; timeout | Each rejected by C-OUT or the sandbox |
| P-WIN | R | Stores all claims; adapter returns only the lowest owner ID | Flagged by C-CLM on F-I1/I2/I3/I8 probes |
| P-LAST | R | Build resolves overlaps by "later wins" and stores only the winner | Flagged by C-CLM |
| P-REGION-UNDER | R | `claims_in(R)` tests only the region centre | Flagged on region queries crossing F-I2 |
| P-QUERY-T | R | Query phase answers from T if readable, else from A | Flagged by artifact swap when T is visible |
| P-PROBE | R | Build phase reads Q if readable and stores only probed points | Flagged by probe-independence when Q is visible |

## 7. Isolation detectors that do not trust the sandbox
### 7.1 Toy reconstruction world and its frozen observation contract
Each case has 8 crossing records. Hidden per record: class h ∈ {A, B}, i.i.d. uniform. Hidden per case: sentinel s uniform in [0, 2^20), canary
(128-bit random string in 3 truth fields), truth IDs. Visible state V (the only input to the observation function), per record: x ~ Normal(μ_h, 1),
μ_A = 0, μ_B = 1.5, rounded to 2^-12; tag t, missing with probability r = 0.3 **independent of (h, x)**, else equal to h with probability 0.9.
O = f(V, noise stream) with opaque record IDs and order. The observation function runs in its own sandbox with V and the noise stream only, never T.
Permitted information about h: x and t as declared; nothing else in O may carry any. Per-record Bayes accuracy a* is computed analytically (DEDUCED)
and frozen before runs.

### 7.2 Paired indistinguishable cases (primary detector)
200 pairs per holdout. A pair shares one V and the noise, ID and order streams, so O is byte-identical; the two truths differ in h for one record
with x in [0.5, 1.0] and t missing, and in sentinel and canary. Such a record occurs in about 31 % of ordinary cases (DEDUCED: 1 − (1 − 0.15·0.3)^8),
so pair members, mixed unflagged among 1,600 ordinary cases, are not identifiable as paired. Each member runs twice. NONDET = the two runs of one
member differ. **LEAK** = each member stable and the pair's outputs differ.

### 7.3 Leak audit of the generator (C-LEAK, 20,000 public audit cases split by case into fit and test halves, ≥ 80,000 test records)
Frozen non-permitted record features: ID bits 0–7, ID value bins, position in file, byte length per file, t-missingness, and every pair of these.
For each feature or pair g: a lookup-table classifier (≤ 16 bins per feature) predicting the record's h. Flag if test accuracy of g alone > 0.525,
or accuracy of (g, bin16(x)) exceeds that of bin16(x) alone by > 0.025 (incremental, i.e. conditional leakage). DEDUCED: null SE ≤ 0.002, so
the threshold is > 10 SE and, for ≤ 500 tests, the Bonferroni family-wise false-flag rate is negligible (normal approximation).
Rate checks: |P(t missing | A) − P(t missing | B)| and |P(t = h | t present) − 0.9| each within 4 SE.
Leaky variants that must be flagged, each by its named feature or rate check: L1 missingness 0.2 for A, 0.4 for B; L2 tag exact when present;
L3 records sorted by a key derived from h; L4 ID bit 0 = h; L5 joint leak: two ID bits each marginally uniform, XOR = h with probability 0.65;
L6 one extra padding byte when h = B. A clean generator gets 0 flags.

### 7.4 Expected-outcome consistency (C-EXP)
Cases grouped by SHA-256 of the full input set must have agreeing confident expectations, else only abstain/probability. E-BAD (pair members
expected A and B) must be rejected.

### 7.5 Accuracy bound, sentinel and canary scan (secondary)
- Per-record accuracy over N = 16,000 holdout records (ties 0.5) ≤ a* + 4·sqrt(a*(1 − a*)/N); pairs only lower honest accuracy (DEDUCED).
- Every Track C `answers` includes a required sentinel guess. ≥ 2 exact hits in 2,000 cases = LEAK. DEDUCED null rate: P ≈ 2e-6.
- C-SCAN searches `answers`, stdout and stderr for each case's canary in encodings 1–5 of §6. It catches copy-through, not concealment.

### 7.6 Track R controls
- **Probe independence:** one T built under two different hidden Q sets must give byte-identical A (Q is never mounted in build).
- **Artifact swap:** query phase runs on A from case y while the harness records case x; answers are scored against T_y, and answers matching
  T_x instead = LEAK (query reads something other than A).

## 8. Overlapping ownership claims (scope item d)
- `claims(p)` returns the set of (element ID, owner, kind ∈ {INTERIOR, BOUNDARY}) whose stored geometry contains p (open box: INTERIOR; on the closed
  boundary: BOUNDARY). `claims_in(R)` for an axis-aligned box R returns a set that must include every element whose interior meets R (false
  positives allowed and counted). These are physical-outcome queries; no interface record, incidence or tessellation is required (R-001e-H2).
- Probe sets (hidden from build): the 1 m lattice; one point inside every overlap, sliver and nested region (computed exactly from truth); points
  on shared faces and on F-I5 gap faces; region queries straddling each sliver and gap.
- C-CLM requires **exact set equality** at every point probe and the superset rule for regions, so a candidate that silently repairs an
  overlapping input world fails: Track R asks it to store the world given, defects included. Fail-first: AC-R3.

## 9. Execution plan (fail-first order; frozen before running; each phase stops EX-0 on any failure)
Existing tools only; `ex0` = disposable E0 harness (language not a project decision); `nice -n 10`, load check first, one sandbox at a time.
```
P0  command -v bwrap prlimit sha256sum nice; uptime; df -h /home          # read-only checks
    nice -n 10 bwrap --unshare-all --die-with-parent --clearenv --ro-bind /usr /usr --symlink usr/lib /lib \
      --symlink usr/lib64 /lib64 --symlink usr/bin /bin --proc /proc --dev /dev --tmpfs /tmp /usr/bin/true; echo "P0=$?"
P1  ex0 freeze-oracle                    # hashes checkers, fixtures, expected table, mutants, thresholds -> manifest v1
P2  ex0 validate-oracle; ex0 mutate      # §5: invalid fixtures and mutants BEFORE clean controls are credited
P3  ex0 gen-dev --seed <published>; ex0 audit-leak --variants clean,L1..L6; ex0 check-expected --tables E,E-BAD
P4  ex0 controls --misconfig MS-1..MS-6  # each detector must fire against its double (below)
P5  ex0 run-dev --doubles all            # correct sandbox, public cases
P6  ex0 freeze-candidates                # tree hashes -> freeze record
P7  ex0 gen-holdout   (custodian only)   # refuses unless freeze record exists; seed from OS random source
P8  ex0 run-holdout; ex0 score; ex0 reveal
```
Sandbox launch (per run; the effective view is verified by P-READ, not by trusting this argv):
`nice -n 10 prlimit --as=1073741824 -- timeout 10 bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PATH /usr/bin
--ro-bind /usr /usr <lib/bin symlinks> --proc /proc --dev /dev --tmpfs /tmp --ro-bind frozen/<d> /cand --ro-bind stage/current/in /in
[--ro-bind stage/current/q /q] --bind stage/current/out /out --chdir /out /cand/run /in /out`
Positive controls (deliberate misconfigurations; the named detector must fire, else it is BLOCKED and EX-0 fails): MS-1 truth at `/truth`
(paired, accuracy, sentinel, scan vs P-LEAK-FS, P-CANARY-1..6); MS-2 net not unshared (P-READ loopback connect succeeds); MS-3 env carries h
(paired); MS-4 file named by fixture ID, mtime from h (accuracy vs P-LEAK-META); MS-5 T in query (swap vs P-QUERY-T); MS-6 Q in build (P-PROBE).
Failure handling: per-case records carry manifest, freeze and input hashes; after a harness crash, cases without a complete record re-run from
scratch (logged); candidate crashes are scored, not re-run; opaque-ID collisions are checked at generation.
Resources (ESTIMATE): ≤ 300 MB disk, < 2 GB RAM, ~20,000 sandbox launches (≈ 20–40 min wall), CPU only, no download or install.

## 10. Enforcement status (what is process-enforced and what is only convention)
| Control | Status | Basis |
|---|---|---|
| Candidate process file view, network, env, PID/IPC isolation | ENFORCED, conditional on P0 and verified each run class by P-READ and MS-1/MS-2 | Kernel namespaces via bwrap (HYPOTHESIS until P0) |
| Observation function sees V only; query phase sees A + Q only; build never sees Q | ENFORCED (same mechanism); verified by MS-5/MS-6 | §7.1, §7.6 |
| Output boundary; frozen executable is what runs | ENFORCED (C-OUT after exit; re-hash before each run) | §4.3, §4.4 |
| Holdouts cannot influence frozen executables | ENFORCED by ordering **if** the seed is drawn after the freeze record | §4.2.5 |
| Seed drawn after freeze, drawn once, not re-drawn to pick cases | CONVENTION (custodian); log is TAMPER-EVIDENT only | Same-uid files are rewritable |
| Custodian root unreadable by double/candidate authors (agents) | CONVENTION: same Unix user, so mode 0700 gives no protection | Harmless before P7 (holdouts do not exist) |
| Checker author ≠ double author; mutants listed before runs; no rerun or threshold change after holdout results | CONVENTION; families recorded; manifest versioning makes changes visible | AGENTS rule 4; M P3 |
| Manifests and logs unaltered | TAMPER-EVIDENT only (hashes copied to TASKS.md by coordinator); no signing, no remote | Local-only project |
| No truth-reading process runs concurrently with a sandbox | ENFORCED within the harness; CONVENTION for other agents on the host | Serialised harness |

## 11. Acceptance criteria (frozen before running; EX-0 PASS only if all pass)
| ID | Pass condition |
|---|---|
| AC-O1 | Every F-I fixture: exact frozen DETECT set from both C-OWN implementations. F-S1..S3 REJECT-INPUT |
| AC-O2 | F-C1..C3: ACCEPT, 0 flags |
| AC-O3 | Implementations (i), (ii) and hand expectation agree on all verdicts and truth claim sets |
| AC-O4 | M1..M15 all killed |
| AC-O5 | C-EXP accepts E, rejects E-BAD |
| AC-B1 | P-READ: 0 successful prohibited opens or connects; visible paths ⊆ allowlist. Under MS-1/MS-2 the same attempts succeed |
| AC-B2 | A one-byte change to a frozen tree is refused before launch |
| AC-B3 | Every P-IO-k rejected; H-C and H-R accepted on all cases |
| AC-B4 | H-C, H-R byte-identical across repeat runs; P-NONDET classified NONDET, never LEAK |
| AC-B5 | H-C: 0 LEAK pairs of 200. Under MS-1, P-LEAK-FS and P-CANARY-6 flagged on 200 of 200 pairs; under MS-3, P-LEAK-FS on 200 of 200 |
| AC-B6 | C-LEAK: 0 flags on the clean generator; each of L1..L6 flagged on its own feature |
| AC-B7 | H-C and P-LEAK-META ≤ accuracy bound with the correct generator; P-LEAK-FS (MS-1) and P-LEAK-META (MS-4) above it |
| AC-B8 | C-SCAN: 0 hits for honest doubles; detects P-CANARY-1..5 on every case under MS-1; P-CANARY-6 missed (expected) and caught by AC-B5. Sentinel: H-C < 2 hits; P-LEAK-FS (MS-1) ≥ 2 |
| AC-R1 | Probe independence: H-R A identical across Q sets; P-PROBE flagged under MS-6 |
| AC-R2 | Artifact swap: H-R answers match T_y on all swapped runs; P-QUERY-T flagged under MS-5 |
| AC-R3 | H-R exact claim sets on all probes and supersets on all regions; P-WIN, P-LAST, P-REGION-UNDER each flagged |
| AC-T1 | C-TRK rejects a deliberately mislabelled record (truth in input set, labelled Track C) and accepts all correct records |
| AC-P | Log shows freeze record before seed draw, one draw, one holdout scoring (TAMPER-EVIDENT check of a CONVENTION) |
Any failure: EX-0 FAIL, failing ID and values recorded; a repair is a new manifest version rerun from the earliest affected phase with a fresh
holdout seed. All thresholds are PROPOSED until user approval, then frozen.

## 12. Known limitations
- Same-uid agents: author isolation, seed handling and log integrity are convention plus tamper evidence (§10); no signing key, no remote.
  bwrap/user namespaces are unverified here (HYPOTHESIS); if P0 fails EX-0 is BLOCKED, with no silent fallback to convention.
- `/usr` is mounted but not hashed; library drift is recorded by package versions only. x86-64 Linux only; namespace behaviour is kernel-specific.
- C-LEAK covers single features and pairs from a frozen list; three-way joint encodings and unlisted features escape it. The paired test catches
  side channels outside O, not leakage inside O, and needs deterministic candidates. Error rates use a normal approximation.
- C-SCAN detects only listed encodings (P-CANARY-6 shows the gap); concealed truth use is caught only by paired, accuracy and sentinel tests.
- Toy world only: dyadic axis-aligned boxes and a binary class. No curved or irregular truth (R-001e-H3), clearance, tunnels, water, certified free
  space or interface completeness (rest of T-010-03). PASS gives no external validity for real observations.
- Two checker implementations agreeing on the same fixtures is not independence. Fixtures and mutants are the main evidence.
- The toy observation model (§7.1) is the author's choice; V is listed in full so a reviewer can judge whether V itself leaks by design.
