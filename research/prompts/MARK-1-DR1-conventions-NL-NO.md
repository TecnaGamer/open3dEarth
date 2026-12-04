# Deep Research prompt MARK-1-DR1: road-marking conventions, Netherlands and Norway (primary sources only)

Context: an offline compiler builds an engine-independent 3D road model. Road markings are semantic features on
lane boundaries (type, width, dash line/gap, colour, material) placed in reference-line (s, t) coordinates. We need
the official national rules, with dimensions, for the Netherlands and Norway. Prior secondary notes exist but must not
be trusted. Do not invent numbers; for every figure give the document, edition/date, clause or table, page, and
whether the document is legally binding or a guideline. If a document is paywalled, say so and list which figures it
would contain without guessing them.

Questions:
1. Netherlands: (a) RVV 1990 Bijlage 1 (wetten.overheid.nl), the marking items (L-series? haaientanden, doorgetrokken
   streep, onderbroken streep, blokmarkering, fietsstrook, busbaan text, zebra) and their legal meaning; (b) BABW
   (Besluit administratieve bepalingen inzake het wegverkeer) requirements on markings; (c) CROW "Richtlijnen voor de
   bebakening en markering van wegen" (latest edition) and CROW publication on Essentiele Herkenbaarheidskenmerken
   (EHK): line widths, dash patterns (3-9, 9-3, 1-3, 1-1, 3-3 ...), edge-line offset from the paved edge, stop line and
   haaientanden dimensions (triangle base/height/spacing), zebra stripe width/gap, arrow sizes by speed; which
   figures differ for erftoegangsweg / gebiedsontsluitingsweg / stroomweg; (d) any free official source (Rijkswaterstaat
   "Richtlijnen 1991" PDF on open.rijkswaterstaat.nl, provincial/municipal handbooks, Rijkswaterstaat ROA/RONA) that
   states the same figures; note which edition is in force.
2. Norway: Statens vegvesen Handbok N302 Vegoppmerking, CURRENT edition N302:2025 (vegnorm web viewer): table of
   line types (1000 kjorefeltlinje, 1002 varsellinje, 1004 sperrelinje, 1006.x combinations, 1008, 1010, 1012.1/2,
   1014, 1020 stopplinje, 1022 vikelinje, 1024 gangfelt, 1034 arrows), widths, line/gap per speed limit, colour rules
   (yellow vs white), edge-line placement, stop-line width and position; differences from the 2015 hearing draft
   (table 3.1 pp. 22-23 gave 1/3 m <= 50 km/h and 3/9 m >= 60 km/h lane lines, 0.10/0.15 m widths). Also the legal
   basis: Skiltforskriften (FOR-2005-10-07-1219) oppmerking chapter.
3. For both: rules for markings at junctions (lines stop before conflict areas? guide lines through junctions?),
   at bridges/tunnels (any change?), and minimum carriageway width for a centre line.
Output: two tables (NL, NO) of marking type -> legal meaning, width, pattern, colour, placement, source+clause+page,
binding/guideline, access (free/paid); plus a list of open questions.
