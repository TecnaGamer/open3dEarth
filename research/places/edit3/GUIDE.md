# Edit layers (o3e.ops/1), Milestone A guide

Status: local only. An edit layer is a text file of operations on top of a region's SOURCE records. The compiler merges it
before meshing, so an edited building or tree is built by the same code, checked by the same exact ownership gate, and
shipped in the same release files as any other. Without an ops file nothing changes (the product bytes are identical).

## Commands

Run from the repo root with the project Python. `<data>` = the data root (default `~/open3dearth-data`).
All commands print one JSON line; exit 0 OK, 2 invalid.

| Command | What it does |
|---|---|
| `python -B -m compiler ops new FILE --layer L --region-name R --created YYYY-MM-DD --author HANDLE [--coords region_mm\|wgs84_e7]` | write an empty canonical layer |
| `python -B -m compiler ops fmt FILE [--check]` | rewrite in canonical form (idempotent); `--check` only reports (exit 2 if not canonical) |
| `python -B -m compiler ops check FILE [--region REGION.json --data-root <data>]` | validate; with `--region` also bind every target against the region's real source records (orphan, stale, ambiguous) without compiling |
| `python -B -m compiler ops diff A B` | ops added, removed or changed by id between two layer files |
| `python -B -m compiler ops review-mark FILE --id ID --bbox X0 Y0 X1 Y1 --author H --author-class owner\|generator_agent [--intent I]` | append "this area was reviewed, nothing changed" (geometry-neutral) |
| `python -B -m compiler ops pin FILE --region REGION.json --data-root <data> --out NEW_REGION.json` | write the acquisition sidecar (`FILE.provenance.json`) and a NEW region JSON with the layer pinned as input `ops` (kind `ops`, source id `local.ops.<layer>`, sha256). The original region file is never edited |
| `python -B -m compiler ops apply FILE --region REGION.json --data-root <data> --out BUILD_DIR [--region-out PATH]` | pin, then compile: the build integration. Writes the report to `BUILD_DIR/ops_reports/<scene digest hex>.json` (a side output next to the release, written before CURRENT advances; never in the release; a build without ops ignores it) |

The layer file must live under the data root (the compile opens it like any pinned input and verifies its sha256).
Compile a pinned region with the ordinary `compile-region`, `verify-region`, `validate`, `package`; they need no change.

## File format

JSON Lines. Line 1 is the header, the rest are ops sorted by `id`. `ops fmt` produces the canonical bytes (compact, sorted
keys, integers only: millimetres, or 1e-7 degrees for `wgs84_e7`; rings are open, no repeated first point).

```
{"authors":["alice"],"coords":"region_mm","created":"2026-12-12","layer":"mylayer","region":"fellspoint_place3","schema":"o3e.ops","schema_version":1,"terms":"local.ops@1"}
{"author":"alice","author_class":"owner","confidence":"observed","id":"b1","intent":"correct","op":"building.set","set":{"height_mm":15000},"target":{"fp":[362580000,4349474000],"key":"way/123"},"why":"survey"}
```

Every op needs `id`, `op`, `author` (handle) and `author_class` (`owner` or `generator_agent`). Optional: `why`, `source`,
`date`, `confidence` (`observed` or `inferred`, default `inferred`), `on_conflict` (`fail` default or `warn_skip`),
`intent` (`correct|enrich|style|revert|test|unknown`; provenance for later tuning, never changes geometry, never ships).

| Op | Fields | Effect |
|---|---|---|
| `building.set` | `target`, `set{height_mm \| levels, roof_colour}` | change attributes (edited height wins over measured lidar; both are recorded in the report) |
| `tree.add` | `at[x,y]`, `set{height_mm,crown_diameter_mm}`, `ekey?` | new tree, key `tree:e:<layer>/<16 hex>`: a content hash of the optional `ekey` else of `at`; never the op id; two adds with the same content or `ekey` are `OPS_CONFLICT` |
| `tree.delete` / `tree.set` | `target{key,fp?,radius_mm?}`, `set{height_mm,crown_diameter_mm}` | tree edit; a tree whose key vanished rebinds to the single same-class tree within `radius_mm` (default 1500, max 3000) |
| `review-mark` | `area{bbox:[x0,y0,x1,y1]}` | reviewed with no change; counted in the report |
| `note` | `text` | free text; ignored by the build |

**Footprint ops are deferred.** `building.add`, `building.replace` and `building.delete` (anything that changes a footprint) are rejected by the schema with `OPS_FOOTPRINT_DEFERRED`, also under `warn_skip`: a footprint change re-cuts the terrain tiles under it, and the terrain gate that would have to judge that is redesigned in a later milestone (owner item 20 stays open). Milestone A edits are exactly the ones that cannot change terrain: `building.set`, tree ops, `review-mark`, `note`.

Targets are source keys (`way/123`, vegetation detection key), never `f-o3e-default-<serial>` ids: the serial ids renumber
when any neighbour changes, source keys do not. Give `fp` (a point inside the footprint / the tree position in region mm)
so a reused key is caught (`OPS_STALE`).

## Outcomes you will see

`ops apply` (and a plain compile) fail closed by default; `ops check` without `--region` reports only the schema codes, and with `--region` additionally binds every target against the source records (`OPS_ORPHAN`, `OPS_STALE`, `OPS_AMBIGUOUS`, `OPS_CONFLICT`) without building, so it cannot see `OPS_NEIGHBOUR_CHANGED`. Failures carry a code and the op id: `OPS_FOOTPRINT_DEFERRED` (a footprint op; see above), `OPS_ORPHAN` (target gone), `OPS_AMBIGUOUS` (several trees in the radius), `OPS_STALE`, `OPS_CONFLICT` (two ops on one field of one target), `OPS_NEIGHBOUR_CHANGED` (found only by a real build, `ops apply` or `compile-region`, never by `ops check`: after the build, a feature no op targets is not bit for bit equal to the layer-free baseline. This includes every terrain tile, which must be byte-identical, no tolerance, and a building whose mesh depends on an edited TOUCHING neighbour; the message names the op), `OPS_NOT_REALISED` (the build dropped the edited tree), plus schema codes (`OPS_BAD_JSON`, `OPS_BAD_HEADER`, `OPS_UNKNOWN_OP`, `OPS_UNKNOWN_FIELD`, `OPS_BAD_ID`, `OPS_DUPLICATE_ID`, `OPS_BAD_VALUE`, `OPS_OUTSIDE_REGION`, `OPS_NOT_CANONICAL`, `OPS_REGION_MISMATCH`, `OPS_UNSUPPORTED_TERRAIN`). `on_conflict: warn_skip` turns an orphan, stale or neighbour-changing op into a reported skip. Skips are decided on a plan before anything is applied: a skipped op changes nothing and never overwrites an earlier edit (a skip that is found only after the build rebuilds the scene without that op). A height edit lands on the 100 mm roof lattice, so the built height can differ from the edit by up to 50 mm. Every height-touching op reports `requested_height_mm`, `realised_height_mm`, `height_delta_mm` and `height_delta_causes` (lattice, slope, shore, other).

`ops_report.json` lists, per op, status, the generated value and the edited value, author, author_class, intent and
confidence. It is a build side output (`ops_reports/`) and is not part of the release; no op id, author or intent reaches any shipped file.

## Terms

Edit layers are ODbL-style and local only (`local.ops@1`, owner item 21(h)). A release that contains edit-layer features
compiles and verifies locally, but `attribution --distributable` refuses it (`NOT_DISTRIBUTABLE_LOCAL_EDITS`).

## Not in Milestone A

No GUI, no multi-layer priority, no GeoJSON or OSM XML import, no hosted layers, no ops for roads, terrain, footprints or arbitrary
shapes (the schema leaves room: new verbs are added to the table; the mechanism, identity and report do not change).

## Rules that remain (Milestone A)
- A height edit of a building that touches another building changes the neighbour's mesh (the shared wall), so it is refused with `OPS_NEIGHBOUR_CHANGED` naming the op; isolated buildings are not affected.
- A JSON object with a repeated member name (`"id"` twice) is refused (`OPS_BAD_JSON`); a lone surrogate escape such as `\ud800` in any string is `OPS_BAD_VALUE`.

## File safety
The layer and its sidecar must be regular files with exactly one hard link, inside the data root, with no symlink in the relative path (opened with O_NOFOLLOW per component, O_NONBLOCK, size checked before the read: a FIFO or a 9 MiB file is refused at once). Every ops write (layer, sidecar, region copy, `ops_reports/`) opens its directory once as a descriptor without following symlinks and creates the file relative to it with a unique O_EXCL temporary name, so a symlink at `<out>/ops_reports` or an ancestor swapped after a check cannot redirect it.

## Not in Milestone A (second list)
Footprint edits (`OPS_FOOTPRINT_DEFERRED`) and terrain editing (an op whose name starts with `terrain` or `ground` is `OPS_UNSUPPORTED_TERRAIN`), both deferred to a later milestone with a redesigned terrain gate. The layer file is read with one reader that refuses symlinks at the last component, FIFOs, hard-linked files and files over 8 MiB; `ops pin`/`apply` refuse an output that is, or hard-links to, an input, decided on the opened destination directory (a swapped parent cannot redirect it).
