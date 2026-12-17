# City run instructions

DEDUCED from the city version lock and R2-56_PLAN §17. Use a **separate, clean checkout pinned to one commit**
for the entire chunk run. Launch Python from that checkout, including every restart. Keep the region, inputs,
configuration, work path and flags fixed. Save the logged HEAD with the run log. Do development and commits
in the main tree. The plan digest includes HEAD, the overlay and code file hashes, so even an unrelated commit
in the run checkout prevents resume. Never edit the table to bypass a plan mismatch. Use a fresh work directory
for a changed plan. A stitch-only change belongs in a separate checkout after checking store compatibility.

DEDUCED operating procedure once the chunk gates in §17 pass. Run
`python -m compiler.web city-build --region REGION --work WORK --data-root DATA` with WORK under DATA.
Use one work tree on a single local filesystem, without nested mounts. Do not run another build or stitch
against it concurrently. On exit 3 (`disk_floor`), restore headroom and repeat exactly the same command.
Done stores are hash-checked on restart. The owner floor is 100,000,000,000 available bytes on /home.
There is no aggregate city cap. Independent writers can consume the margin between samples.

ESTIMATE the guard as worker count × poll seconds × configured bytes per second per worker. A held
reservation covers child steps until they exit. Long conversions and child shutdown can delay draining.
The stitch batch hook is for C-2b. City publication and crash-safe site replacement still require that slice.
