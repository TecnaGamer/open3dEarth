"""WEB-1: browser tiles, packs and a minimal static reader for a built level (research/places/web1/DESIGN_NOTES.md).

New code path only: reads a finished BeamNG-adapter build (DAE tiles, materials, textures, build report), the release it was
built from and the owner's private-zone denylist; writes a static site (no backend). Nothing in compiler/real, compiler/verify,
compiler/rules or the adapter is changed or called with new behaviour.
"""
