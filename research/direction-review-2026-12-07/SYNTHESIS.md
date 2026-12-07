# Direction review: what both reviewers said (2026-12-07)

Full reports: `codex.md` (gpt-6.2-astra), `fable.md` (Fable 5.2). Brief: `BRIEF.md`. They worked separately, but from the
same brief and repository, so agreement is not independent proof.

## Bottom line
Keep the compiler; no rewrite. Change the target. The geometry work is real, but the output is still flat colours, blank
walls and bare poles for trees, and it has never been loaded into a game. The next milestone should be **one recognisable,
drivable street**.

## Where they agree
- Appearance (materials, facades, vegetation, textures) has barely been started.
- Rotterdam first. Bergen stays as the hard test, not the showcase (little open imagery or building detail).
- Build one thin BeamNG export now: it is the largest unknown.
- Settle early: identity/provenance records, the one ground/road surface, the visual material and UV binding, the engine
  adapter boundary. Defer tiling/LOD/streaming and further Rust porting.
- Hand-written rules + measured data + real/CC0 textures come first. AI later, local, with invented detail labelled.
  Gaussian splats and image-to-3D are a poor fit for drivable game geometry on this hardware now.
- The ownership gate is distorting the design. Checked: bridge piers are held 51 mm below the deck they should touch,
  only to pass the gate (`compiler/real/regions/rotterdam_slice1_int3.json`).
- Review rounds have no stopping rule (34 of 37 review files say CHANGES-REQUIRED).

## Where they differ
| Question | Fable | Codex |
|---|---|---|
| Order | Looks first (materials and lighting in days), then drive | Wheel contact first, then looks |
| Effort (estimates, different units) | 1-2 days for the first visual step | 6-10 person-weeks for a measured demo |
| Gate fix | Only physical surfaces block | Declare bearing contact explicitly; keep gates |
| Alternative city | Amsterdam (open street panoramas) | Helsinki (open textured city mesh) or Lyon |

## Coordinator recommendation
Use BeamNG itself as the renderer: it supplies sky, sun and shadows, so no renderer work is needed and the export risk is
tested at once.
1. Check one block of Rotterdam's textured city model (quality, date, licence): neither reviewer verified it.
2. Export the existing Rotterdam build to BeamNG and drive a 400-800 m route.
3. Add CC0 materials, aerial photo on ground and roofs, real tree crowns, then facades.
4. Fix only road and bridge defects that show up on that route. Park terrain generalisation, Rust and bridge junctions.
5. Judge each step from the same fixed street cameras, plus the drive.

## Limits
- Neither reviewer ran anything. Fable's compile times in section 2.2.4 are wrong (last measured: Bergen 163 s,
  Rotterdam 745 s); its point that the gate is a small share still holds.
- Fable read web pages through a summarising tool. Re-read licences before publishing anything.
- An automatic world indistinguishable from a hand-built game level at shopfront distance is not reachable today
  (Fable ESTIMATE). Accurate layout with convincing library detail is the realistic target.

## Decisions for the owner
1. Make the drivable Rotterdam street in BeamNG the next milestone and park the other work?
2. May the exact gate block only on physical (collidable) surfaces, with bearing contact declared explicitly?
3. Are open-weight models published by companies, run locally, acceptable under "local or custom"?
