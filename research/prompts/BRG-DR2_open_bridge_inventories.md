# Deep Research prompt BRG-DR2: open bridge inventories and clearance data: availability, content, licences
(Prepared by BRG-1, 2026-12-04, for the user to send. It is self-contained and contains no private data.)

---
I am building an offline compiler that produces a redistributable 3D world model from open geodata. For bridges I
need per-structure facts: structure type, number and length of spans, support positions, deck width, vertical
clearance under and over the structure (including navigation clearance over waterways), movable-span type, and year
built or replaced. Each fact will be stored with its source and licence, so licences decide what I can use.

Please research, from primary sources only (the publisher's own pages and the licence texts), and report in a
table per source:
1. National or state bridge inventories that are publicly downloadable or queryable. Include at least: Norway (NVDB
   object type "Bru" and the Brutus bridge management system), the Netherlands (Rijkswaterstaat structure data such
   as DISK/kunstwerken, and the Fairway Information Services bridge clearances on vaarweginformatie.nl), Germany
   (federal/state Bauwerksdaten), France, Denmark, Sweden (Trafikverket NVDB/BaTMan), Finland, the UK, the US (FHWA
   National Bridge Inventory), Canada, Japan and Australia.
   For each give: access route (bulk/API), the fields related to the facts above, coverage, update frequency, and
   the licence or terms (exact name and version, and whether redistribution of derived data and commercial use are
   allowed). Flag anything that requires registration or a contract.
2. Wikidata bridge properties: structure type, span, clearance, start/end time. Report coverage and the licence
   position (CC0 for the data). Also check whether type values are reliable enough to drive geometry, with examples
   of known errors such as replaced bridges.
3. OpenStreetMap bridge:structure / bridge:movable / man_made=bridge tag coverage worldwide (taginfo numbers, date).
4. Official vertical-clearance and navigation-clearance data for waterways in Europe (RIS / ERI / national fairway
   databases): format, licence, and the reference water level used.
5. A short ranking of which sources give the most legally safe structure facts per country, and which countries
   have no usable open source.

Mark every claim as published (link plus access date) or inferred. Say "insufficient evidence" rather than guess.
Include no legal conclusions beyond quoting the licence terms.
---
