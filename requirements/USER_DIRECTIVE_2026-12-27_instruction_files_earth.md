# Owner directives 2026-12-27: one source in both projects, and the whole Earth

Given in the cloud session that compares open3dEarth and BeamNG.Earth.

## Verbatim
1. "Also i think the biggest thing Id want both projects to utilize is the instruction files."
2. "yes, drop the pack and start on the instruction files the idea is id eventualy store the entire earth using the
   instruction files, they would store ultra high levels of detail in an ultra compact format so i can store it an a
   reasinaoa amount of storage."
3. "start building once the plan is ready also calculate how much it would cost to store all that data"

## Reading
- BeamNG.Earth reads the instruction files directly, with this repository's Rust reader. Fells Point buildings first,
  then ground and roads. Off by default until checked in the game.
- The building pack (BNEPACK-1, commit c00339d) is dropped. It was a second format, against the one-source rule of
  2026-12-15 (USER_DIRECTIVE_2026-12-14_baltimore_demo.md).
- Long goal: the entire Earth as instruction files, very high detail, a reasonable amount of storage. This widens the
  earlier goal (all of Maryland).
- Not decided by these words, and still separate approvals: downloads, publishing, hosting, spending.
