# TASK CITY-4 | checkpoint 5 | 2026-12-17

LOCAL-MEASURED. Previous serial work concluded at checkpoint 4. New owner
decision recorded in CITY-4-design.md. Used private .scratch-city4/terrain5/src
for design and red tests, then compared source hashes before transferring
the change to the working tree. Seven red failures for missing coverage and
stitch interfaces, one existing worker-error pass. First exercise needed
the real input hash fields in the synthetic fixture. Eight focused passes.

LOCAL-MEASURED. .scratch-city4/terrain5/measure.py against the local CITY-2
products and 824 saved snapped rows verified grid names, cores and counts.
Readback in terrain5/coverage.json and measure.log. 131 outside, 0 void,
3 water-only, 2 no-terrain, 688 active. No active terrain conflicts.
Peak 3,598,476 KiB. Actual chunk crops and shore readers found 356 and
4,184 valid cells respectively before masking and zero afterward.
No production registration, data-root writes, sign-off or commits.

DEDUCED. Keep the existing serial constraints and unapproved smoke fixture.
Finish small.log, site.log and reader.log in terrain5, in order. For the
one-row scratch recheck use final-smoke.py with coverage from terrain5 and
a fresh work name. Keep only the accepted review procedure for production.
Update verification commands and counts, run public text and diff checks.
Assume the signed registration will reopen identical frozen sources. Any
other loss remains a named preflight refusal. Never omit a worker failure.

LOCAL-MEASURED. Finished the continuation. Updated five-class partition,
coordinator commands, exact omission and adjacent-halo checks are in
CITY-4-verification.md. The three serial groups passed 251, 83 and 38.
The c+26+2 smoke using 688 active rows matched the older 18-section store
byte digest. No human approval or production view. DEDUCED. Resume at
the coordinator procedure only after the outstanding review and gates.
