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
