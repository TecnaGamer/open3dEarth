"""RULES-5: the ONE isolation predicate of zone rules (research/places/rules1/DESIGN.md section 11).

A zone rule may change a building only when the permitted output change is EXACTLY that building's own geometry. That holds iff the building is ISOLATED: it
shares no lattice vertex (meshing.lattice_key, the 1 mm weld lattice) with any other building, pier or tunnel portal. The mesher couples buildings through that
one relation: wall columns take the levels of every footprint vertex they share (`_wall_levels`), and detailed roofs are meshed as connected blocks of
footprints sharing a lattice vertex (`buildings_detail.blocks_of`, union-find). This module does not re-derive the relation: it CALLS the mesher's own block
builder on the footprints, so the verdict cannot drift from the mesher's adjacency. A building is isolated iff its block has size 1."""
from __future__ import annotations

STRUCTURE_INPUTS = ("building", "pier", "tunnel_cut")      # level-0 pieces that read or write the shared wall levels (scene_no._wall_levels / _pier_no / portals)


def block_sizes(geoms) -> list:
    """size of the mesher's connected block of each footprint (index-aligned with `geoms`); 1 = shares no lattice vertex with any other footprint"""
    from ..real import buildings_detail as BD
    geoms = list(geoms)
    blocks, excluded = BD.blocks_of(geoms, frozenset())
    size = [1] * len(geoms)
    for g in list(blocks) + list(excluded):
        for i in g:
            size[i] = len(g)
    return size


def level0(pieces) -> dict:
    """{id(piece): block size} for every structure piece of a builder's level-0 list (`builder.L0`); pieces of other inputs (roads, water, ...) take no part"""
    ps = [p for p in pieces if p.inp in STRUCTURE_INPUTS]
    return {id(p): n for p, n in zip(ps, block_sizes([p.geom for p in ps]))}


def isolated(size: int) -> bool:
    return size == 1
