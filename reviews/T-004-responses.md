# T-004 responses to reviews/T-003-verdict.md and corrected T-001 disposition ledger

Method: findings checked against requirements/source/worldgen-hard-list-1202.md (S), AGENTS.md (G) and reviews/T-003-verdict.md. Only requirements/traceability.md was edited (46 IDs kept, every row UNVERIFIED, no technology decision). All claims here are DEDUCED textual comparisons.

## T-003 findings

| Finding | Disposition | Change |
|---|---|---|
| T003-01 | accept | E7/F10 now cite AGENTS.md rule 9 (line 19: never kill processes you did not start, bracketed pgrep patterns) and the 'Invariant-first method' section (lines 31-34: design note first, line 32; second substantive repair round triggers root-cause reassessment, line 33; owned-PID tracking, line 34). They state these are REQUIRED; effectiveness stays UNVERIFIED; F10 exemption kept. |
| T003-02 | accept | Every row has a Source line with S<line> range; Root cause lines carry S refs; conventions say text outside BNE-reported is DEDUCED/HYPOTHESIS, never source fact, and sequence is not causation. B2 (T165): fine mesh parked after lag/flicker reported as sequence, causation HYPOTHESIS. E5 (T342): 'readiness policy' relabelled HYPOTHESIS with no source basis in S258-263. |
| T003-03 | accept | A5 validation: wide corpus (S78, S290-291) is a general baseline, not specific BR-381/shortfall fixtures; specific fixtures to be named. 1 m wording (B1, A8, open-items): historical direction decided (S106-107, S132-133), default listed as open work (S293). A3: portal-data sparsity marked unsupported by S50-64 (HYPOTHESIS). |
| T003-04 | accept | D1/D2: overall status 'unspecified in source for the issue overall', subfeature history listed separately. F2-F9 headings unified to 'BNE legacy status (as of source date): unspecified in source'; F1 keeps mitigated (S276); F10 labelled unspecified/tooling. Conventions updated. |
| T003-05 | accept | Recount below: one entry per prior T-001 finding, 55 total. |
| T003-06 | deferred to T-005 | Draft acceptance-criteria completeness (Phase 2). Only minimal F1-F9 vs F10 scope wording touched where it affects T003-04 labels. |
| T003-07 | deferred to T-005 | Row-level criteria linkage and paired-run observables. |
| T003-08 | deferred to T-005 | Historical-representation vs project-outcome acceptance; D4/D5 fixtures. |

## Corrected tally (T003-05)

The T-002 tally (accepted 36, partial 11, disputed 0) was wrong: it counted the F1-F9 group once and used an inconsistent unit. Counting each of the 55 T-001 findings individually (X01-X03, H01, A1-A11, B1-B8, C1-C5, D1-D5, E1-E7, F1-F10, P01-P03, M01-M02) gives author-marked: **accept 42, partial 13, dispute 0** (total 55). Partials: A3, A11, C5, D3, E7, P03 and F1, F2, F3, F6, F7, F8, F9 (F4, F5 accept, per T-002's own 'F4/F5 accept' note).

Separately, the T-003 independent audit: 32 resolved (incl. textual/draft-level), 23 residual. 'Author disposition' is not verified closure.

## Per-finding ledger

| Prior finding | Author disposition (T-002) | Independent status (T-003 audit) | T-004 action |
|---|---|---|---|
| X01 | accept | Resolved | none |
| X02 | accept | Residual | T003-03 addressed (1 m wording: direction decided, default open work S293) |
| X03 | accept | Resolved | none |
| H01 | accept | Residual | T003-01 and T003-04 addressed (AGENTS.md citations; D1/D2/F headings) |
| A1 | accept | Resolved | S refs added |
| A2 | accept | Resolved | S refs added |
| A3 | partial | Residual | portal sparsity qualified (T003-03); multi-process/zoom fixture deferred to T-005 (T003-07) |
| A4 | accept | Resolved | S refs added |
| A5 | accept | Residual | corpus attributed as general baseline; specific fixtures to be named (T003-03) |
| A6 | accept | Resolved | S refs added |
| A7 | accept | Resolved | S refs added |
| A8 | accept | Resolved | S refs added; 1 m wording aligned |
| A9 | accept | Residual | deferred to T-005 (T003-07) |
| A10 | accept | Resolved | S refs added |
| A11 | partial | Resolved (textual) | S refs added |
| B1 | accept | Resolved | 1 m direction wording fixed |
| B2 | accept | Resolved | fine-mesh sequence stated as sequence, not cause (T003-02); F5 test gap deferred (T003-06) |
| B3 | accept | Resolved | S refs added |
| B4 | accept | Resolved | S refs added |
| B5 | accept | Resolved | S refs added |
| B6 | accept | Resolved | S refs added |
| B7 | accept | Resolved | S refs added |
| B8 | accept | Resolved | S refs added |
| C1 | accept | Residual | deferred to T-005 (T003-07) |
| C2 | accept | Resolved | S refs added |
| C3 | accept | Resolved | S refs added |
| C4 | accept | Resolved | S refs added |
| C5 | partial | Resolved (textual) | S refs added |
| D1 | accept | Resolved | heading: overall status unspecified; subfeature history separate (T003-04) |
| D2 | accept | Resolved | heading: overall status unspecified; subfeature history separate (T003-04) |
| D3 | partial | Resolved (textual) | S refs added |
| D4 | accept | Residual | deferred to T-005 (T003-08) |
| D5 | accept | Residual | deferred to T-005 (T003-08) |
| E1 | accept | Resolved | S refs added |
| E2 | accept | Residual | deferred to T-005 (T003-07/08) |
| E3 | accept | Residual | deferred to T-005 (T003-07) |
| E4 | accept | Residual | deferred to T-005 (T003-08) |
| E5 | accept | Resolved | 'readiness policy' reframed as HYPOTHESIS with no source basis (T003-02) |
| E6 | accept | Resolved | S refs added |
| E7 | partial | Residual | T003-01 addressed: AGENTS.md lines 31-34 now REQUIRE design notes, second-repair reassessment, PID tracking; effectiveness UNVERIFIED |
| F1 | partial | Resolved (draft) | heading label unified |
| F2 | partial | Residual | deferred to T-005 (T003-06) |
| F3 | partial | Resolved (draft) | label unified |
| F4 | accept | Residual | deferred to T-005 (T003-06) |
| F5 | accept | Residual | deferred to T-005 (T003-06) |
| F6 | partial | Resolved (draft) | label unified |
| F7 | partial | Resolved (draft) | label unified |
| F8 | partial | Residual | deferred to T-005 (T003-06) |
| F9 | partial | Residual | deferred to T-005 (T003-06) |
| F10 | accept | Residual | T003-01/T003-04 addressed (rule 9 = line 19; PID tracking = line 34; status label); F-scope wording T003-06 deferred |
| P01 | accept | Residual | per-constraint outcomes deferred to T-005 (T003-06) |
| P02 | accept | Residual | deferred to T-005 (T003-08) |
| P03 | partial | Residual | T003-02 addressed: S<line> refs per row/assertion, labels DEDUCED/HYPOTHESIS; T165/T342 fixed |
| M01 | accept | Residual | deferred to T-005 (T003-07) |
| M02 | accept | Residual | deferred to T-005 (T003-07) |

Residuals outside T-004 scope are carried to T-005 (T003-06/07/08). AGENTS.md was not edited; its current lines 31-34 are cited as written.

## T-007 (response to reviews/T-006-verdict.md)
| ID | Response | Change in requirements/traceability.md |
|---|---|---|
| T006-01 | accept | A2 root cause cites S43-44; A7 split into S91-93 (banking) and S95-97 (width/lane causes, user request). All lines verified against the source. |
| T006-02 | accept | F4 adds S153-154 (priority/edge nodes); F5 adds S136-137 (ownership/artifact); S280/S281 retained. |
| T006-03 | accept | B3, B5, B6 carry precise S refs per assertion; Conventions state BNE attribution is DEDUCED from the supplied source while retaining BNE-reported; B2 fine-mesh contribution is HYPOTHESIS alone. |
46 IDs unchanged; all remain UNVERIFIED.
