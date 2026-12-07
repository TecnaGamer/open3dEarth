# Working with uneven data (decision AC)

Status: direction and design rules. Most of the fallback ladder is NOT built yet.

## Rule
Looks and accuracy are separate. A place with poor data should look as good as a place with rich data; it is only less
true to the real place. Missing data lowers accuracy, never finish: no blank walls, untextured ground or empty streets.

## How
1. Choose **per object and per layer**, not per city: one building may have a photo mesh and its neighbour only a
   footprint.
2. Each layer has an ordered ladder of sources; the compiler takes the best rung that passes its quality check and
   falls through when it does not (as the facade fit already does with its "usable" test).
3. The bottom rung of every ladder needs no data beyond what is nearly everywhere, and still looks finished.
4. Every object records which rung it got, so a build can report how much of an area is observed, derived or invented
   (the evidence classes of decision V).
5. No pipeline step may require a source that only one country or city has.

## What counts as input
Lidar and other point clouds, 3D scans and city models, aerial and satellite imagery, street photography, elevation
models, OSM and related community data, national and municipal registers, and data a user supplies for their own area
(photos, scans, survey files). Anything found is a candidate; it is used when its licence allows the intended use
(private build or distribution are recorded separately) and it passes the layer's quality check.

## Ladders (best first)
| Layer | Rungs |
|---|---|
| Ground height | user or local survey; national lidar; global elevation model (Copernicus GLO-30, about 30 m) |
| Roads | surveyed carriageway outlines; OSM centreline with width tags; OSM centreline with width by road class |
| Building shape | 3D scan or city model; lidar roof model; footprint with height or floor count; footprint with height inferred from surroundings |
| Walls | user 3D scan; cleared photo mesh; street photos; generated facade by age, use and height |
| Roofs | aerial photo; satellite imagery (colour and type only); generated roof by shape and region |
| Trees | surveyed tree register; canopy heights from lidar; OSM; rule-based planting |
| Street details | national large-scale topography; OSM; street photos; rules by road class |

Not covered yet: places with no building footprints or roads at all (satellite-derived footprints are a candidate,
licences unchecked).

## Where the demo stands
The facade photos, aerial roofs and trees are opt-in layers over a build that works without them. Walls and roofs have a
generated fallback (one repeated texture, too uniform). Other layers have little or no fallback, and the Dutch sources
are wired in for Rotterdam only.

## How to test it
Build the same Rotterdam block with sources switched off one at a time, down to OSM plus global elevation, and look at
the same camera views. Then build a place with poor data. A rung is done when the weakest build still looks finished.
