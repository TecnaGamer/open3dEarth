# EDIT-27 GUARANTEE: what a shared package promises, and what it does not

Owner decision (question UI, after EDIT-26 round 5): the export promises NO denied identifiers and NO private records' content in the package.
Full-source digests are replaced by PUBLIC-PROJECTION digests and observation ids are derived after projection. Geometry that merely passes
near or through a private zone is allowed and is documented here as NOT independent of private inputs. No claim of independence is made anywhere
(the CLI help `compiler ops export --help` and the module docstring of `compiler/ops/export_package.py` say the same).

## Promised (and tested; label DEDUCED from the design plus LOCAL-MEASURED by compiler/tests/test_edit27.py and test_edit25.py)
P1. No denied key in any byte of the three files: the denylist is folded (NFKC, format/control characters removed, full case fold) and applied to
    every string of the manifest, every attribute/external key of the table and every string of the GLB. A denied key of the OSM shape
    (way/N) is found as a SUBSTRING of the folded and of the whitespace-squashed text (way/424242suffix, way/42<newline>4242), its bare number
    (6+ digits) as a digit run in any string and as an integer value (424242).
P2. No identifier of a source record outside typed external keys. Attributes are an ALLOWLIST per feature class (`CLASS_ATTRS`, 23 classes, derived
    from the union of every release product compiled so far, 802,063 features): keys that name records (nvdb_bru, nvdb_bru_members,
    refline_site, refline_owner, nvdb_bridge, nvdb_brutusnummer, coastline_ways, corridor_v1, removed_on_structures, nvdb_portal_structures,
    bag3d_part_ids, detect_key, sources, src_jte_id_beg/end, src_bag_pnd, osm_ref_bygningsnr, deck_fit_group, part_lineage, roof_part_ids)
    are on no list. Each allowed value is typed (int, colour, sha256 digest, numeric range list, token, or name with a character class, a
    length cap, no way/node/relation reference in any spelling and no run of 6+ digits). The builder DROPS what fails; the scanner REFUSES it.
    External keys must be of a registered source with a registered key shape (`EXTERNAL_KEY_SHAPES`, 29 sources); the same identifier rule runs
    on the manifest strings and on every GLB string except a node's typed key.
P3. The visual product is REGENERATED from approved fields (frame, material colour/flags, node identity and extras, per mesh the POSITION array and each
    primitive's index list, material and mode). NORMAL arrays are recomputed (area-weighted per feature), unused accessors are omitted, JSON
    and layout are the ones `regen_glb` writes; the scanner requires the canonical bytes. A free-form float channel (normals) or an unused index
    list cannot carry a record id.
P4. The manifest values are pinned: compiler id, builder vocabulary, digest format, input name (must be a region input), source id (must be a registered
    source), licence id (character class).
P5. Input digests are PUBLIC-PROJECTION digests: `input_digest(name, source_id, features)` = digest of the sorted projected-record digests of the
    package's own features that cite that source. Changing only a record that is outside the window (or not cited by a package feature) does not change
    the digest. It is NOT the digest of the source file and cannot be used to verify one.
P6. Observation ids are `obs-<digest(record projection, index)>`: derived after projection, so a dropped attribute or a dropped provenance record
    does not change them.
P7. Publication: the package is staged in a private 0700 directory, the STAGED inode is read back through its descriptor and compared with the
    intended bytes and the scanner, published with an atomic no-replace rename (an empty directory created meanwhile is not replaced), the final
    name must be the staged inode, cleanup is descriptor-relative and only of the staged inode, and a failed directory fsync after the rename is
    reported separately (EXPORT_PUBLISHED_UNCERTAIN, exit 3; the verified package is in place).

## NOT promised (HONEST LIMITS; these remain dependent on private or out-of-window input)
N1. GEOMETRY IS NOT INDEPENDENT OF PRIVATE INPUTS. A road, bridge, terrain or water feature that passes near or through a private zone is exported with
    its vertices; its shape (vertex positions, z values, triangulation) may have been derived from records that are not in the package, from
    terrain in the private zone, or from private-side neighbours. The package proves only that every vertex lies inside the public window and that
    no denied record is a feature of it. The terrain private-zone predicate (TERRAIN-2 finding 4) is still unwired in the compiler.
N2. NVDB whole-line retention: the NVDB loader keeps a whole line when it intersects the window box, and the Norway reference-line fit uses the full
    core+extensions, so an exported road/bridge feature can depend on the part of an NVDB line outside the window. Not changed in this task
    (sources_no/scene_no untouched; byte identity of default compile output therefore trivially holds).
N3. Feature ids (`f-<authority>-<serial>`) are serials allocated by the compile ledger in allocation order; a record that was allocated earlier (including
    one outside the window or in a private zone) shifts later serials. They are opaque but not independent of the ledger's history.
N4. A feature's supporting external keys (the source keys of merged observations) are listed; they name public source records that contributed and
    are not denied, but may name records whose geometry is outside the window.
N5. Sea provenance (`coastline_ways` is NOT shared at all now) and noding: the sea is noded from the clipped coastline records; voting ignores
    segments of 0.7 m or less. They are not literally one list of parts (EDIT-26 note); not shared, so no package consequence. Left as is.
N6. Normals are recomputed per feature, so the cross-feature crease shading of the source (`shading=crease*`) is not reproduced in the shared visual
    product; rendering differs slightly from the compile output. The collision/instances/assets products are not shared.
N7. Attribute values that are numbers (int keys) are accepted by type only: a measurement cannot be told from an identifier by shape. The denylist's
    numeric tails are the only defence for ints; an UNLISTED id stored in an int attribute of an allowlisted key would pass.
N8. A NEW compiler attribute or class is dropped / refused until it is added to `CLASS_ATTRS` (fail closed; export of a new class fails with a fixed text).
N9. Linux only (renameat2 no-replace, /proc/self/fd); a file system without RENAME_NOREPLACE refuses to publish.

## Deferred (outside the allowed files of EDIT-27)
- `ops/ui/server.py`: pass the `--denylist` path to `CompileJobs(deny_paths=...)` (the clone then also skips a custom-location denylist inode; today only
  `<data-root>/private/denylist.json{,.sha256}` is known, plus the "output tree contains it" check).
- `real/terrain.py` / `pipeline_real.py`: the terrain private-zone callback (N1) is not wired; TERRAIN-3 owns it.
- NVDB projection in `sources_no.py` (N2) would need a window-clipped fit; not attempted.

## Threat model (EDIT-29, coordinator decision 2026-12-13)
- The export INPUT is the output of OUR OWN compiler (an honest producer) in a directory only the local owner can write. The sealed package scan is
  DEFENCE IN DEPTH against private identifiers/records leaking through honest compiler outputs. It is NOT a defence against a malicious release
  author, nor against a process that can write or rename entries inside the destination parent directory.
- ACCEPTED RESIDUAL R1 (EDIT-28 finding 1, DEDUCED/LOCAL-MEASURED): a release author who controls the compiler output can encode the ASCII bytes of a
  denied key inside POSITION float data (finite, near-origin values; passes bounds, window, canonical equality) and they are carried by the
  regeneration. Cheap extra added: the binary chunk is searched (bytes.find, lower-cased) for each denied key form of 8+ ASCII characters, which stops
  the literal spelling only; any other encoding (split, XOR, float-coded) is not detected.
- ACCEPTED RESIDUAL R2 (EDIT-28 finding 4, DEDUCED): a process with write access to the destination parent can rename entries (swap the staged name after the
  inode check, or delete between the cleanup check and rmtree) and the swap is visible at the final name before detection. Existing mitigations
  stay (staging 0700 until verified, descriptor-relative checks, no-replace rename, final-name inode check); file modes are not pinned in readback.
- Fixed in EDIT-29: external keys are full-string matched for every registry branch; GLB materials are rebuilt from typed rendering fields only;
  manifest input source/licence labels are pinned to the terms registry; the effective --denylist path reaches CompileJobs; a terminal compile status is
  always set (OSError in the absence check, job directory removal confirmed, no st_nlink shortcut).
