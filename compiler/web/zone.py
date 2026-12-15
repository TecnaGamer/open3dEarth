"""WEB-1 private zone in the level frame. ONE rule (owner decision 2026-12-14: denylist zone = public massing only):

  Z = (every denylist polygon and disc, placed in the release's local frame) grown by BUFFER_M.
  Inside Z a published tile holds ONLY public-base geometry: release features (public sources) drawn with the flat
  o3e_web_base_* materials (no texture, no observed fact, no adapter look). Everything the adapter drew that touches the cut
  region R (Z plus the footprints of the buildings that touch Z, grown by FOOTPRINT_PAD_M) is removed and the release
  features there are drawn instead.

The scanner (scan.py) checks Z only, independently of how R was built. Nothing from the denylist is ever printed, logged or
written: callers get geometry objects and booleans. The denylist is read only through privacy.Denylist.load (pinned sha256,
data root only, no symlink)."""
from __future__ import annotations

import numpy as np

BUFFER_M = 45.0              # = privacy.BUF_POINT_MM: the gate's point buffer
PLACE_MARGIN_M = 0.5         # placement of zone geometry in the local frame (height-0 conversion, disc polygonisation)
FOOTPRINT_PAD_M = 3.0        # facade relief, roof elements, eaves beyond the released footprint
BOOKMARK_CLEAR_M = 135.0     # = privacy.BUF_TILE_MM: no start view, bookmark or label nearer than this
BASE_PREFIX = "o3e_web_base_"


class Zone:
    """Z as a prepared shapely geometry in level metres (x east, y north); `empty` when the denylist has no geometry."""

    def __init__(self, geom):
        import shapely
        self.geom = geom
        self.empty = geom is None or geom.is_empty
        if not self.empty:
            shapely.prepare(self.geom)

    @classmethod
    def from_local_shapes(cls, polys=(), discs=(), buffer_m=BUFFER_M):
        """polys: shapely polygons in level metres; discs: (x, y, r) in level metres. Used by tests and by load()."""
        import shapely
        parts = list(polys) + [shapely.Point(x, y).buffer(r + PLACE_MARGIN_M, quad_segs=64) for x, y, r in discs]
        if not parts:
            return cls(None)
        return cls(shapely.union_all(parts).buffer(buffer_m + PLACE_MARGIN_M, quad_segs=32))

    @classmethod
    def load(cls, denylist_path, region: dict, expect_frame: str):
        """the owner's denylist (pinned) placed in the frame of `region`; refuses when the region frame is not the one the
        level was built in (`expect_frame`, build report `frame`)."""
        import shapely
        from ..ops.ui import privacy
        from ..real import pipeline_real as PR
        deny = privacy.Denylist.load(denylist_path, region["crs_epsg"])
        conv = PR.make_converter(region)
        frame = PR.region_frame(region, conv)
        if frame.digest != expect_frame:
            raise privacy.PrivacyError("the region frame is not the frame the level was built in")

        def to_local(xy):
            xy = np.asarray(xy, np.float64).reshape(-1, 2)
            loc = frame.ecef_q_to_local(conv.to_ecef_q(np.column_stack([xy, np.zeros(len(xy))])))
            return loc[:, :2]

        polys = []
        for z in deny.polys:
            z = shapely.segmentize(z, 1.0)
            polys.append(shapely.Polygon(to_local(np.asarray(z.exterior.coords)[:, :2])).buffer(0))
        discs = [(*to_local([[e, n]])[0], r) for e, n, r in deny.discs]
        return cls.from_local_shapes(polys, discs), deny

    # ---- queries ----------------------------------------------------------------------------------------------------
    def tri_hits(self, tris_xy: np.ndarray, region=None) -> np.ndarray:
        """bool per triangle ((m,3,2) level metres): the closed triangle meets `region` (default Z). A degenerate triangle is
        judged by its vertices and edges as well, so a zero-area sliver cannot slip through."""
        import shapely
        g = self.geom if region is None else region
        m = len(tris_xy)
        out = np.zeros(m, bool)
        if g is None or g.is_empty or not m:
            return out
        x0, y0, x1, y1 = g.bounds
        lo, hi = tris_xy.min(axis=1), tris_xy.max(axis=1)
        cand = np.nonzero((hi[:, 0] >= x0) & (lo[:, 0] <= x1) & (hi[:, 1] >= y0) & (lo[:, 1] <= y1))[0]
        if not len(cand):
            return out
        t = tris_xy[cand]
        ring = np.concatenate([t, t[:, :1]], axis=1)
        lines = shapely.linestrings(ring)
        polys = shapely.polygons(ring)
        hit = shapely.intersects(lines, g) | shapely.intersects(polys, g)
        hit |= shapely.contains_xy(g, t[:, :, 0].ravel(), t[:, :, 1].ravel()).reshape(-1, 3).any(axis=1)
        out[cand] = hit
        return out

    def point_clear(self, x: float, y: float, clear_m=BOOKMARK_CLEAR_M) -> bool:
        import shapely
        return self.empty or self.geom.distance(shapely.Point(x, y)) > clear_m

    def box_touches(self, x0, y0, x1, y1) -> bool:
        import shapely
        return (not self.empty) and self.geom.intersects(shapely.box(x0, y0, x1, y1))
