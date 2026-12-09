# User decisions 2026-12-09 (morning)

Questions asked (coordinator summary) and verbatim answers:

1. Can facts read from CC BY-SA photos ship in public builds (also resolves DESIGN.md vs AUTO_FACTS.md)? -> "1 yes"
2. Which uses to allow for freely licensed model weights trained on research-only data? -> "2 sure"
3. Size-relative gate for large buildings (G6), needs written design plus independent review? -> "3 sure"

Coordinator reading (limits that stay):
- 1: photo-read facts may be classed OPEN and ship, provided attribution and share-alike handling are recorded per
  source (Mapillary CC BY-SA 4.0 credit) in the terms records; the PRIVATE class stays for Maryland parcel points and
  anything whose own terms forbid it. DESIGN.md and AUTO_FACTS.md must be made consistent.
- 2: weights trained on research-only data may be used for local evaluation and pilots; shipping their outputs is
  decided per exact revision in the G0 rights record (FINAL.md 8.1), never assumed. Non-commercial-licensed weights
  themselves stay out of builds.
- 3: approved to write the design and get an independent review. The gate itself is NOT changed until the written
  design is reviewed by a different model family and accepted (decision AA item 2 procedure).

## Later the same morning (verbatim)

> Also your free to use the other devices on my network to run work/models on

> Also you can launch new Claude sessions to split up your work if needed

Coordinator reading: LAN machines may be used for work and model jobs (project-folder installs only, no sudo, low
priority, data stays on the LAN, addresses never in the repo); additional Claude sessions may be launched to split
work. All other limits unchanged: AGENTS.md rules apply to every session (explicit TASK ids and models, public-repo
hygiene, no spending/accounts/outward contact, gates never weakened, commits only by the coordinator by explicit
paths), and the 4 agents + 2 reviewers concurrency guide stays unless a launched session runs on another machine.

## Image data policy (verbatim, 2026-12-09)

> Also my idea on using image data is to improve the geometry and texture/color data. And not to apply the images directly to the environment because that is a lot of expensive data. Instead we use it to apply from a library of textures and materials. So we don't have to save a unique images for every part of the earth. Only when generating.

Coordinator reading (standing design rule): imagery (aerial, street-level, oblique) is a MEASUREMENT source only. It
may improve geometry (heights, edges, roof planes, openings) and it may select and tune entries of a shared library of
textures and materials (class, colour, roughness, scale, weathering), but the compiled world does NOT ship or store
unique per-place imagery; raw images are used at generation time and not retained in releases. The texture/material
library is open-licensed and shared across places. Where an exception is ever wanted (for example a private local
demo), it needs the user's explicit say-so. This also makes licence handling simpler: derived facts (colour values,
material class) are compact observations with provenance, not copies of the images.

## Maryland iMAP answers (verbatim, 2026-12-09)

> 1 yes
> 2 if their useful yes. If we don't need then delete
> 3 no
>
> Let's assume no mention of commercial means we can use it

Coordinator reading and actions:
- 1: property-assessment (CAMA) facts may ship as OPEN with the credit text the item asks for (State of Maryland).
- 2: the two quarantined 2023 download tiles are not needed (2025 imagery exists, imagery is measurement-only, and their
  tile metadata carries an explicit restriction) so they were DELETED.
- 3: the question to the state GIS office is NOT sent.
- General licence rule: a source whose terms say nothing about commercial use is treated as usable, with the attribution
  its terms ask for. An EXPLICIT restriction (non-commercial, no redistribution, consent required) is not silence and
  still keeps a source out of the main world.
