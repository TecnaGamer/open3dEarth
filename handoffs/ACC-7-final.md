# ACC-7 final (2026-12-11)
Design note: research/places/acc7/DESIGN.md (read-only; no code touched).
Root cause (LOCAL-MEASURED): the 23 drifted shells are exactly the 23 corrected buildings whose observation id differs between the PIER-1 release (producer) and release 88c56ad7 (consumer); the kerb/ramp layer changed the building's conforming edge vertices. Stored footprints equal the producer-release canonical footprint 685/685, so it is not a derivation artefact.
Recommendation M2: bind each shell to the release's exact external_keys + observation ids (strings, no geometry, whole-file reject), producer run on the consumed release; delete the footprint tolerance code; both Codex P1 counterexamples reject by construction.
Legacy @1-@3 accepted only if header release equals the consumed release (demo35 qualifies, unchanged bytes). Owner decisions D1-D5 in DESIGN section 10.
Scratch: <data>/build/tmp/acc7. Not run: producer on 88c56ad7 (size of shell change is ESTIMATE).
