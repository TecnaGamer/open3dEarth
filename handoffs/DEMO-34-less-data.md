# DEMO-34: the demo street built from less data (decision AC), 2026-12-08

Build: same release and route as DEMO-33 with only `--materials --trees --facades --daylight` (no aerial roof photo,
street details, furniture, facade observations or building shapes). Local package, not published.

LOCAL-MEASURED: build and package check pass (references, route, obstruction). In game (tester, street level, 10
shots, same cameras): nothing black, pink or stretched; frame rate and shade colour comparable to DEMO-33.
Tester judgement: still looks finished, plainer. One street, one tester; the roof photo was not judged.

What is lost: manholes, tram rails, railings and fences; arches, bay window and ornament; real wall colours.

What is wrong rather than merely missing: unobserved blocks get balconies too freely (more than in the observed
build; a dark glazed block becomes a brick block of flats). Next accuracy step for data-poor places: make the guess
more conservative, using building use, age and size.

Not tested: a place with poorer base data (no good elevation or lidar, sparse OSM). This keeps the Rotterdam release.
