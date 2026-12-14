"""Local edit UI server (UI-1; research/places/ui1/DESIGN.md). 127.0.0.1 only, random per-session token, fixed route table,
the only thing it can ever write is the o3e.ops/1 layer, and only through `compiler.ops.api`. No outward contact."""
from __future__ import annotations

import hmac
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .. import api
from .. import schema as S
from .. import sculpt as _SC
from . import privacy
from .compile_job import CompileJobs

STATIC = Path(__file__).resolve().parent / "static"
MAX_BODY = 64 * 1024
THREE_FILES = {"/vendor/three.min.js": "build/three.min.js",
               "/vendor/GLTFLoader.js": "examples/js/loaders/GLTFLoader.js",
               "/vendor/OrbitControls.js": "examples/js/controls/OrbitControls.js"}
STATIC_ROUTES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/app.css": ("app.css", "text/css; charset=utf-8"),
                 "/editor3d.js": ("editor3d.js", "text/javascript; charset=utf-8"),
                 "/core/derive.js": ("core/derive.js", "text/javascript; charset=utf-8"), "/core/ops.js": ("core/ops.js", "text/javascript; charset=utf-8"),
                 "/core/frame.js": ("core/frame.js", "text/javascript; charset=utf-8"),
                 "/core/session.js": ("core/session.js", "text/javascript; charset=utf-8"),
                 "/core/refusals.js": ("core/refusals.js", "text/javascript; charset=utf-8"),
                 "/core/terrain.js": ("core/terrain.js", "text/javascript; charset=utf-8")}
GET_API = ("/api/session", "/api/features", "/api/ops", "/api/diff", "/api/glb", "/api/materials", "/api/compile", "/api/compiled-glb", "/api/terrain")
POST_API = ("/api/validate", "/api/append", "/api/batch", "/api/remove", "/api/check", "/api/compile", "/api/roof-preview")
MAX_BATCH = 50
REQ_KEYS = {"op", "id", "part", "kind", "target", "set", "at", "area", "text", "why", "source", "confidence", "on_conflict", "intent",
            "ekey", "date", "geom", "base_sha", "author", "author_class"}
# EDIT-32: the Sculpt ground tool. The request allowlist grows by EXACTLY the fields of the terrain.sculpt op (compiler/ops/sculpt.py FIELDS); they
# are accepted on a terrain.sculpt request only, which is closed-world on its own (SCULPT_REQ) and passes the op validator's own check
# (sculpt.check_op) before anything is built. zone.set / rule.set stay out (api._editor_channel; no REQ_KEYS for a knob, an index or a scope).
SCULPT_KEYS = frozenset(_SC.FIELDS)
REQ_KEYS = REQ_KEYS | SCULPT_KEYS
SCULPT_REQ = frozenset({"op", "id", "why", "intent", "confidence", "base_sha", "author", "author_class"}) | SCULPT_KEYS
SCULPT_WHY = ("SCULPT_OFF", "SCULPT_MODE", "SCULPT_NO_SURVEY")       # why the tool is off in a region; the page chooses the sentence by code
DEFERRED = ("Footprint changes (move a corner, add, replace or delete a building) are shelved (deferred) and not available: the check that "
            "such an edit changes nothing outside the edited area did not pass review, so the feature was set aside. Height, levels, "
            "roof colour, materials (buildings, roads, footways, water, ground tiles) and trees (add, move, resize, delete) can be edited here. "
            "Geometry of roads, water boundaries, kerbs and terrain is not editable.")
CSP = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


class _QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):      # a client that hangs up mid-response is not worth a traceback
        pass


class UiRefusal(S.OpsError):
    """a refusal of THIS server (not of the op schema, whose code list is closed): same shape on the wire, its own code"""

    def __init__(self, code: str, message: str):
        ValueError.__init__(self, f"{code}: {message}")
        self.code, self.op_id = code, None
        self.problems = [{"code": code, "op": None, "message": message}]


class StartError(Exception):
    """the server refuses to start; message contains no private data"""


class Session:
    """everything one server instance serves; immutable after construction except the layer file (through api)"""

    def __init__(self, region_path, layer_path, out_dir, data_root, author, author_class="owner", denylist_path=None,
                 three_dir=None, layer_name="ui", port=0):
        from .. import schema as S2
        from ...build import current_release, verify_release
        self.region_path, self.layer = Path(region_path), Path(layer_path)
        self.data_root, self.author, self.author_class = Path(data_root), author, author_class
        if not S2.HANDLE_RE.match(author or "") or author_class not in S2.AUTHOR_CLASSES:
            raise StartError("author must be a handle and author_class one of " + ", ".join(S2.AUTHOR_CLASSES))
        self.region_raw = self.region_path.read_bytes()
        self.region = json.loads(self.region_raw)
        if self.region.get("profile") != "generic":
            raise StartError("ops layers need a generic-profile region (Milestone A)")
        # the sealed public window (EDIT-19; privacy.py): denylist -> window clear of every zone -> the CURRENT release IS the release of
        # that window (identity, input digests, every vertex inside it). Everything served below comes from this one check.
        dpath = Path(denylist_path) if denylist_path else self.data_root / "private" / "denylist.json"
        try:
            self.deny = privacy.Denylist.load(dpath, int(self.region["crs_epsg"]))
            self.seal = privacy.Seal(self.region, self.region_raw, self.data_root, self.deny)
        except privacy.PrivacyError as e:
            raise StartError(str(e)) from None
        rel = current_release(Path(out_dir))
        if rel is None or verify_release(rel)["status"] != "OK":
            raise StartError("no valid CURRENT release in --out")
        self.release = rel
        three = Path(three_dir) if three_dir else self.data_root / "cache" / "three-0.147.0"
        self.vendor = {}
        for route, rel_path in THREE_FILES.items():
            fp = three / rel_path
            if not fp.is_file():
                raise StartError(f"vendored three.js file missing: {rel_path}")
            self.vendor[route] = fp.read_bytes()
        self.static = {r: ((STATIC / n).read_bytes(), ct) for r, (n, ct) in STATIC_ROUTES.items()}
        # layer: created through the library when absent (its header is gated BEFORE the locked write, EDIT-21 4); the header must name this
        # region. Startup text is fixed: a parser message can quote a member name, which may be a private key.
        if not self.layer.exists():
            try:
                api.new_layer(self.layer, layer_name, self.region["name"], time.strftime("%Y-%m-%d", time.gmtime()), [author], gate=self.gate)
            except S.OpsError:
                raise StartError("the new layer cannot be created here (its name or author handle is not allowed)") from None
        try:
            snap = api.load_layer(self.layer, self.region)
        except S.OpsError as e:
            raise StartError("the layer cannot be read (" + (e.code if e.code in privacy.SAFE_COMPILE_CODES else "OPS_BAD_JSON") + ")") from None
        except Exception:
            raise StartError("the layer cannot be read") from None
        if snap["header"].get("region") != self.region["name"]:
            raise StartError("the layer was written for another region (OPS_REGION_MISMATCH)")
        if snap["problems"]:
            raise StartError("the layer has problems: " + ", ".join(sorted({p.get("code", "?") if p.get("code") in privacy.SAFE_COMPILE_CODES else "OPS_BAD_VALUE" for p in snap["problems"]})))
        try:
            self.seal.check_layer(snap["header"], snap["ops"])
        except privacy.PrivacyError as e:
            raise StartError("the existing layer cannot be served: " + str(e)) from None
        # the startup release is the release of this window AND (when it was built with a layer) of THIS layer; then the seal is bound for good
        try:
            ver = self.seal.check_startup(rel, snap["sha256"])
            self.seal.bind_startup(rel.name)
        except privacy.PrivacyError as e:
            raise StartError(str(e)) from None
        self.features = ver.features
        self.glb = ver.glb
        self.manifest_digest = rel.name
        self.baseline_raw = S.read_file(self.layer)
        self.token = secrets.token_urlsafe(32)
        self.write_lock = threading.Lock()
        self.check_lock = threading.Lock()
        self.jobs = CompileJobs(out_dir, self.data_root, self.region, self.layer, self.seal, self.write_lock, self.gate,
                                deny_paths=(dpath,))    # EDIT-10; EDIT-29 5: the effective denylist (and its .sha256 pin) are never cloned (compile_job.py)
        self.httpd = _QuietServer(("127.0.0.1", port), self._handler())
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/?t={self.token}"

    # ---- request-independent helpers ------------------------------------------------------------------------------------
    def gate(self, header, ops):
        """THE op-log gate of this session (privacy.Seal.check_layer): coded OpsError, never a message that depends on private data"""
        try:
            self.seal.check_layer(header, ops)
        except privacy.OutsideWindow as e:
            raise S.OpsError("OPS_OUTSIDE_REGION", str(e)) from None
        except privacy.PrivacyError:
            raise S.OpsError("OPS_NOT_ENABLED", privacy.GENERIC_REFUSAL) from None

    def snap(self) -> dict:
        """the layer as every reader sees it: loaded through the library, then through the privacy gate"""
        snap = api.load_layer(self.layer, self.region)
        self.gate(snap["header"], snap["ops"])
        return snap

    def build_op(self, req: dict, need_base: bool = True) -> tuple:
        """-> (op dict, base_sha). The server, not the browser, supplies author and author_class. A mutation needs the sha the page last read."""
        if not isinstance(req, dict) or not set(req) <= REQ_KEYS:
            raise S.OpsError("OPS_UNKNOWN_FIELD", "request has fields the editor does not accept")
        for k, want in (("author", self.author), ("author_class", self.author_class)):
            if k in req and req[k] != want:
                raise S.OpsError("OPS_BAD_VALUE", f"{k} comes from the session ({want!r}); the page may not set it")
        if str(req.get("op", "")).startswith("building.") and req.get("op") not in ("building.set",):
            raise S.OpsError("OPS_FOOTPRINT_DEFERRED", DEFERRED)         # the UI offers building.set only, whatever the schema allows
        base = req.get("base_sha")
        if (base is None and need_base) or (base is not None and not api.valid_sha(base)):
            raise S.OpsError("OPS_BAD_VALUE", "base_sha is required: the 64 hex digits of the layer the page last read")
        if req.get("op") == "terrain.sculpt":                           # EDIT-32: closed-world, region opt-in, then the op validator's own checks
            if not set(req) <= SCULPT_REQ:
                raise S.OpsError("OPS_UNKNOWN_FIELD", "a ground stroke has fields the editor does not accept")
            if not self.sculpt_state()["enabled"]:
                raise UiRefusal("OPS_TERRAIN_NOT_ENABLED", "ground sculpting is not switched on for this region (params.terrain_sculpt 'ops')")
            probs = _SC.check_op(req)
            if probs:
                raise S.OpsError(probs[0][0], probs[0][1])
        elif set(req) & SCULPT_KEYS:
            raise S.OpsError("OPS_UNKNOWN_FIELD", "ground stroke fields belong to terrain.sculpt only")
        op = {k: v for k, v in req.items() if k not in ("base_sha", "author", "author_class")}
        op.setdefault("id", "ui-" + secrets.token_hex(5))
        op["author"], op["author_class"] = self.author, self.author_class
        return op, base

    def session_json(self) -> dict:
        snap = self.snap()
        return {"region": self.region["name"], "bbox_mm": self.region["bbox_mm"], "release": self.manifest_digest, "seal": self.seal.digest,
                "layer": snap["header"], "sha256": snap["sha256"], "problems": snap["problems"], "author": self.author,
                "author_class": self.author_class, "intents": list(S.INTENT), "confidence": list(S.CONFIDENCE),
                "building_set": S.BUILDING_SET, "tree_set": S.TREE_SET, "surface_materials": {k: list(v) for k, v in sorted(S.SURFACE_MATERIALS.items())},
                "not_editable": dict(sorted(S.NOT_EDITABLE.items())), "classes": self.features["classes"],
                "footprint": {"enabled": False, "notice": DEFERRED},
                "roof": {"enabled": self.region["params"].get("roof_shapes") in ("tags", "ops") and self.region["params"].get("building_detail") != "osm_roof_shape", "shapes": list(S.ROOF_SHAPES),
                         "pitch_deg": list(S.ROOF_FIELDS["pitch_deg"]), "height_mm": list(S.ROOF_FIELDS["height_mm"])}, "features": len(self.features["features"]),
                "compile": {"enabled": self.jobs.enabled, "job": self.jobs.json()}, "compiled_sha": self.jobs.compiled_sha(),
                "sculpt": self.sculpt_state()}

    # ---- EDIT-32: the Sculpt ground tool (read-only facts; the compile stays the judge) -----------------------------------------------
    def sculpt_state(self) -> dict:
        """{"enabled", "why"}: whether a terrain.sculpt stroke can compile in this region at all, by the SAME switches merge.Ctx.apply_terrain refuses on
        (flag, terrain mode, corridor zones) plus the structure survey's coverage of the window. `why` is a code from SCULPT_WHY (the page words it)."""
        return {"enabled": self._terrain()["why"] is None, "why": self._terrain()["why"]}

    def _terrain(self) -> dict:
        """computed once: the node grid of the compile (bbox + drape_cell_mm, as apply_terrain), the affine fit region mm -> the release's local frame
        (the page places the brush with it), and the NO-SCULPT ground: the structure survey of the compile (bridges, tunnels, covered ways, rail
        structures) buffered by clearance + locality margin, CLIPPED to the window. Nothing outside the window and nothing about a denied zone is
        in it: the window is sealed clear of every zone, and a stroke near one is refused at the write gate with the generic sentence only."""
        if getattr(self, "_terrain_cache", None) is not None:
            return self._terrain_cache
        import numpy as np
        import shapely
        from ...real import sources, terrain as T
        from ...real.sources_no import structure_survey
        from .. import coverage as COV
        P = self.region.get("params") or {}
        bb = [int(v) for v in self.region["bbox_mm"]]
        cell = int(P.get("drape_cell_mm", _SC.DEFAULT_CELL_MM))
        reach, clear = T.sculpt_reach_mm(P), T.sculpt_clear_mm(P)
        why = None
        if not T.sculpt_enabled(P):
            why = "SCULPT_OFF"
        elif P.get("terrain_mode", "grid") != "grid" or P.get("corridor_v1"):
            why = "SCULPT_MODE"
        need = clear + _SC.margin_mm_up(cell, reach) + 1000              # how far beyond the window a stroke's structure test can look
        polys, cover = [], None
        if why is None:
            try:
                name = next((n for n, s in sorted(self.region["inputs"].items()) if s.get("kind") == "osm"), None)
                inp = sources.open_input(name, self.region["inputs"][name], self.data_root) if name else None
                geoms, unlocated = structure_survey(inp, int(self.region["crs_epsg"])) if inp is not None else ([], 1)
                c, _ = COV.structure_coverage(getattr(inp, "sidecar", None), int(self.region["crs_epsg"])) if inp is not None else (None, "")
                if c is None or unlocated:
                    why = "SCULPT_NO_SURVEY"
                else:                                                   # only the part of the coverage box a stroke of this window can ask about
                    cover = [max(int(c[0]), bb[0] - need), max(int(c[1]), bb[1] - need), min(int(c[2]), bb[2] + need), min(int(c[3]), bb[3] + need)]
                    if cover[0] > bb[0] - need + 1000 and cover[1] > bb[1] - need + 1000 and cover[2] < bb[2] + need - 1000 and cover[3] < bb[3] + need - 1000 \
                            and (cover[2] - cover[0] < 4 * need or cover[3] - cover[1] < 4 * need):
                        why = "SCULPT_NO_SURVEY"
                    box = shapely.box(*(v / 1000.0 for v in bb))
                    live = [g for g in geoms if not g.is_empty]
                    if live:                                            # +0.2 m, then simplified by <= 0.1 m: never smaller than the compile's refusal zone
                        zone = shapely.simplify(shapely.buffer(shapely.union_all(live), clear / 1000.0 + _SC.locality_margin_m(cell, reach) + 0.2, quad_segs=8), 0.1)
                        for g in shapely.get_parts(shapely.intersection(zone, box)):
                            if g.geom_type == "Polygon" and not g.is_empty:
                                q = lambda ring: [[int(round(x * 1000)), int(round(y * 1000))] for x, y in list(ring.coords)[:-1]]
                                polys.append([q(g.exterior)] + [q(r) for r in g.interiors])
            except Exception:
                why, polys, cover = "SCULPT_NO_SURVEY", [], None
        # region mm -> local frame metres (e, n, u at datum height 0): affine in e and n, quadratic in u (earth curvature), least squares on a 7 x 7 grid
        w = self.seal.window
        cx, cy = (bb[0] + bb[2]) / 2000.0, (bb[1] + bb[3]) / 2000.0
        gx, gy = np.meshgrid(np.linspace(bb[0] / 1000.0, bb[2] / 1000.0, 7), np.linspace(bb[1] / 1000.0, bb[3] / 1000.0, 7))
        x, y = gx.ravel() - cx, gy.ravel() - cy
        loc = np.asarray(w.frame.ecef_q_to_local(w.conv.to_ecef_q(np.column_stack([gx.ravel(), gy.ravel(), np.zeros(x.size)]))), np.float64)
        A1 = np.column_stack([x, y, np.ones(x.size)])
        A2 = np.column_stack([np.ones(x.size), x, y, x * x, x * y, y * y])
        ce, cn, cu = (np.linalg.lstsq(A, loc[:, k], rcond=None)[0] for A, k in ((A1, 0), (A1, 1), (A2, 2)))
        rms = float(np.sqrt(np.mean((A1 @ ce - loc[:, 0]) ** 2 + (A1 @ cn - loc[:, 1]) ** 2 + (A2 @ cu - loc[:, 2]) ** 2)))
        self._terrain_cache = {
            "why": why, "cell_mm": cell, "x0_mm": bb[0], "y0_mm": bb[1], "nx": int(round((bb[2] - bb[0]) / cell)) + 1, "ny": int(round((bb[3] - bb[1]) / cell)) + 1,
            "clear_mm": clear, "reach_mm": reach, "no_sculpt": polys, "coverage_mm": cover,
            "fit": {"cx_mm": int(round(cx * 1000)), "cy_mm": int(round(cy * 1000)), "e": [float(v) for v in ce], "n": [float(v) for v in cn],
                    "u": [float(v) for v in cu], "rms_mm": round(rms * 1000, 3)},
            "limits": {"radius_mm": list(_SC.RADIUS_MM), "max_dz_mm": _SC.MAX_DZ_MM, "max_passes": _SC.MAX_PASSES, "max_path_points": _SC.MAX_PATH_POINTS,
                       "default_hardness_permille": _SC.DEFAULT_HARDNESS, "modes": list(_SC.MODES)}}
        return self._terrain_cache

    def terrain_json(self) -> dict:
        t = self._terrain()
        return dict({k: v for k, v in t.items() if k != "why"}, status="OK", enabled=t["why"] is None, why=t["why"])

    def roof_preview_json(self, req: dict) -> dict:
        """EDIT-12: the compile's own roof functions on ONE building (compiler/ops/roof_preview.py); read-only, nothing is written"""
        from .. import roof_preview
        if set(req) - {"key", "roof", "height_mm", "levels"} or not isinstance(req.get("key"), str):
            raise S.OpsError("OPS_BAD_VALUE", "roof-preview needs {key, roof, height_mm?, levels?}")
        if "roof" in req and not (req["roof"] is None or (isinstance(req["roof"], dict) and isinstance(req["roof"].get("shape"), str))):
            raise S.OpsError("OPS_BAD_VALUE", "roof must be {shape, ...}")
        for k, lo, hi in (("height_mm", *S.BUILDING_SET["height_mm"]), ("levels", *S.BUILDING_SET["levels"])):
            if k in req and not (isinstance(req[k], int) and not isinstance(req[k], bool) and lo <= req[k] <= hi):
                raise S.OpsError("OPS_BAD_VALUE", f"{k} must be an integer in {lo}..{hi}")
        f = next((x for x in self.features["features"] if x["class"] == "building" and x["key"] == req["key"]), None)
        if f is None:
            raise S.OpsError("OPS_ORPHAN", "no such building in this release")
        try:
            return privacy.typed_preview(roof_preview.preview(f, req.get("roof"), req.get("height_mm"), req.get("levels"), self.region["params"]),
                                         self.region["bbox_mm"])
        except privacy.PrivacyError:
            raise S.OpsError("OPS_NOT_ENABLED", privacy.GENERIC_REFUSAL) from None

    def need_sha(self, base):
        if not api.valid_sha(base):
            raise S.OpsError("OPS_BAD_VALUE", "base_sha is required: the 64 hex digits of the layer the page last read")
        return base

    def check_json(self, base: str) -> dict:
        """ops check against the source records, through the gate: the op log first, then the binding diagnostics reduced to vetted fields.
        Pinned: the result is for the layer whose sha is `base` or it is OPS_STALE."""
        snap = self.snap()
        if snap["sha256"] != base:
            raise S.OpsError("OPS_STALE", "the layer changed since this snapshot was read (reload and retry)")
        try:
            res = api.check_layer(self.layer, self.region, self.data_root, self.seal.keep)
        except S.OpsError as e:
            if e.code == "OPS_STALE" or not e.problems:
                raise
            probs = privacy.safe_problems(e.problems)
            raise S.OpsError(probs[0]["code"], probs[0]["message"], probs[0]["op"], probs) from None
        res = privacy.scrub_check(res)
        if res.get("sha256", "").split(":")[-1] != base:
            raise S.OpsError("OPS_STALE", "the layer changed while it was checked (reload and retry)")
        return dict(res, base_sha=base)

    def materials_json(self) -> dict:
        """the neutral palette (compiler/ops/palette/materials.json, the one the op schema validates against): ids, labels, colours, glTF factors"""
        raw = (Path(S.__file__).resolve().parent / "palette" / "materials.json").read_bytes()
        return json.loads(raw)

    def ops_json(self) -> dict:
        snap = self.snap()
        return {"sha256": snap["sha256"], "ops": snap["ops"], "problems": snap["problems"]}

    def diff_json(self) -> dict:
        cur = S.read_file(self.layer)
        da, db = S.parse(self.baseline_raw), S.parse(cur)
        for d in (da, db):
            self.gate(d.header, d.ops)
        d = api.diff_docs(da, db)
        A, B = {o["id"]: o for o in da.ops}, {o["id"]: o for o in db.ops}
        d["added_ops"] = [B[i] for i in d["added"]]
        d["removed_ops"] = [A[i] for i in d["removed"]]
        d["changed_ops"] = [{"before": A[i], "after": B[i]} for i in d["changed"]]
        d["sha256"] = api.sha256_hex(cur)
        return d

    # ---- HTTP ---------------------------------------------------------------------------------------------------------
    def _handler(self):
        sess = self

        class H(BaseHTTPRequestHandler):
            server_version = "o3e-ui"
            sys_version = ""
            timeout = 15

            def log_message(self, *a):            # never log: request lines carry the token
                pass

            # -- responses
            def _send(self, code, body: bytes, ctype="application/json", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Content-Security-Policy", CSP)
                self.send_header("Connection", "close")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def _json(self, code, obj):
                """R5: every JSON body leaves through ONE egress scan (a denied key anywhere in it withholds the whole body)"""
                try:
                    body = sess.seal.egress(json.dumps(obj, sort_keys=True).encode())
                except privacy.PrivacyError:
                    code = 500
                    body = json.dumps({"status": "ERROR", "code": "OPS_NOT_ENABLED", "problems": [
                        {"code": "OPS_NOT_ENABLED", "op": None, "message": privacy.GENERIC_REFUSAL}]}, sort_keys=True).encode()
                self._send(code, body)

            def _err(self, code, status_code, msg, problems=None):
                self._json(code, {"status": "ERROR", "code": status_code,
                                  "problems": problems or [{"code": status_code, "op": None, "message": msg}]})

            def _ops_err(self, e: S.OpsError):
                if e.code == "OPS_WRITE_UNCERTAIN":          # EDIT-15 18: the rename happened; the client reconciles by sha
                    try:
                        cur = api.sha256_hex(S.read_file(sess.layer))
                    except S.OpsError:
                        cur = None
                    return self._json(503, {"status": "UNCERTAIN", "code": e.code, "problems": e.problems,
                                            "intended_sha256": getattr(e, "intended_sha", None), "sha256": cur})
                self._json(409 if e.code == "OPS_STALE" else 400,
                           {"status": "ERROR", "code": e.code, "problems": e.problems})

            # -- gates (order matters, see DESIGN section 4)
            def _gate(self, method) -> str | None:
                host = self.headers.get("Host", "")
                if host not in (f"127.0.0.1:{sess.port}", f"localhost:{sess.port}"):
                    self._err(421, "BAD_HOST", "unexpected Host header")
                    return None
                parts = urlsplit(self.path)
                path = parts.path
                if not self.path.startswith("/") or self.path.startswith("//"):        # origin-form only (no absolute URL)
                    path = ""
                table = GET_API + tuple(STATIC_ROUTES) + tuple(THREE_FILES) if method == "GET" else POST_API
                if parts.fragment or path not in table:           # exact match only: no decoding, no joining, no traversal
                    self._err(404, "NOT_FOUND", "not found")
                    return None
                got = self.headers.get("X-O3E-Token")
                if got is None and method == "GET":
                    got = (parse_qs(parts.query).get("t") or [None])[0]
                if not isinstance(got, str) or not hmac.compare_digest(got.encode(), sess.token.encode()):
                    self._err(403, "BAD_TOKEN", "missing or wrong session token")
                    return None
                if method == "POST":
                    origin = self.headers.get("Origin")
                    if origin is not None and origin not in (f"http://127.0.0.1:{sess.port}", f"http://localhost:{sess.port}"):
                        self._err(403, "BAD_ORIGIN", "cross-origin request refused")
                        return None
                    if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
                        self._err(403, "BAD_ORIGIN", "cross-site request refused")
                        return None
                    if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                        self._err(415, "BAD_CONTENT_TYPE", "application/json required")
                        return None
                return path

            def do_GET(self):
                path = self._gate("GET")
                if path is None:
                    return
                if path in sess.static:
                    body, ct = sess.static[path]
                    if path == "/":                       # the page carries the (URL-safe) token for its sub-resources
                        body = body.replace(b"__T__", sess.token.encode())
                    return self._send(200, body, ct)
                if path in sess.vendor:
                    return self._send(200, sess.vendor[path], "text/javascript; charset=utf-8")
                if path == "/api/materials":
                    return self._json(200, sess.materials_json())
                if path == "/api/glb":
                    return self._send(200, sess.glb, "model/gltf-binary")
                if path == "/api/compile":
                    return self._json(200, {"status": "OK", "enabled": sess.jobs.enabled, "job": sess.jobs.json()})
                if path == "/api/compiled-glb":
                    want = (parse_qs(urlsplit(self.path).query).get("job") or [None])[0]
                    cg = sess.jobs.compiled_glb(want)
                    if not cg:
                        return self._err(404, "NOT_FOUND", "no compiled result for that job")
                    return self._send(200, cg[1], "model/gltf-binary", {"X-O3E-Job": cg[0], "X-O3E-Layer-Sha": cg[2]})
                try:
                    if path == "/api/session":
                        return self._json(200, sess.session_json())
                    if path == "/api/terrain":
                        return self._json(200, sess.terrain_json())
                    if path == "/api/features":
                        return self._json(200, dict(sess.features, sha256=api.sha256_hex(S.read_file(sess.layer))))
                    if path == "/api/ops":
                        return self._json(200, sess.ops_json())
                    if path == "/api/diff":
                        return self._json(200, sess.diff_json())
                except S.OpsError as e:
                    return self._ops_err(e)
                except Exception as e:
                    return self._err(500, "INTERNAL", f"internal error ({type(e).__name__})")

            def do_POST(self):
                path = self._gate("POST")
                if path is None:
                    return
                try:
                    n = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    return self._err(411, "LENGTH_REQUIRED", "Content-Length required")
                if n < 0 or n > MAX_BODY:
                    return self._err(413, "TOO_LARGE", f"request body above {MAX_BODY} bytes")
                try:
                    req = json.loads(self.rfile.read(n), object_pairs_hook=_no_dup)
                except (ValueError, RecursionError):
                    return self._err(400, "OPS_BAD_JSON", "request body is not one JSON object")
                if not isinstance(req, dict):
                    return self._err(400, "OPS_BAD_JSON", "request body is not one JSON object")
                try:
                    if path == "/api/compile":
                        if set(req) - {"base_sha"}:
                            raise S.OpsError("OPS_UNKNOWN_FIELD", "compile takes {base_sha}")
                        base = sess.need_sha(req.get("base_sha"))
                        with sess.check_lock:               # EDIT-21 1: a compile needs a PASSING check of this very layer version (same binding code,
                            sess.check_json(base)           # scoped to the window); a failing or stale check starts nothing
                        return self._json(200, {"status": "OK", "job": sess.jobs.start(base)})
                    if path == "/api/roof-preview":
                        return self._json(200, sess.roof_preview_json(req))
                    if path == "/api/check":
                        if set(req) - {"base_sha"}:
                            raise S.OpsError("OPS_UNKNOWN_FIELD", "check takes {base_sha}")
                        with sess.check_lock:
                            return self._json(200, sess.check_json(sess.need_sha(req.get("base_sha"))))
                    if path == "/api/remove":
                        if set(req) - {"id", "base_sha"} or not isinstance(req.get("id"), str):
                            raise S.OpsError("OPS_BAD_VALUE", "remove needs {id, base_sha}")
                        base = sess.need_sha(req.get("base_sha"))
                        with sess.write_lock:
                            return self._json(200, dict(api.remove_op(sess.layer, req["id"], base, sess.region, sess.gate), status="OK"))
                    if path == "/api/batch":
                        # one gesture = one batch: every op is built and validated by the same gates as /api/append, then the
                        # whole list is written under one lock with one stale check, or nothing is written
                        base = sess.need_sha(req.get("base_sha"))
                        items = req.get("ops")
                        rem = req.get("remove", [])
                        if set(req) - {"ops", "remove", "base_sha"} or not isinstance(items, list) or not isinstance(rem, list) \
                                or not (len(items) + len(rem) >= 1 and len(items) <= MAX_BATCH and len(rem) <= MAX_BATCH) \
                                or not all(isinstance(i, str) for i in rem):
                            raise S.OpsError("OPS_BAD_VALUE", f"batch needs {{ops: [<={MAX_BATCH} ops], remove: [<={MAX_BATCH} op ids]?, base_sha?}} with something to do")
                        built = []
                        for it in items:
                            o, b = sess.build_op(dict(it, base_sha=base) if isinstance(it, dict) else it)
                            built.append(o)
                        with sess.write_lock:
                            r = api.append_ops(sess.layer, built, base, sess.gate, sess.region, remove_ids=rem)
                        return self._json(200, dict(r, status="OK", ids=[o["id"] for o in built]))
                    op, base = sess.build_op(req, need_base=path != "/api/validate")
                    if path == "/api/validate":
                        snap = sess.snap()
                        probs = api.validate_op(op, snap["header"], snap["ops"], sess.region, sess.gate)
                        return self._json(200, {"status": "OK" if not probs else "ERROR", "problems": probs, "op": op})
                    with sess.write_lock:
                        r = api.append_op(sess.layer, op, base, sess.gate, sess.region)
                    return self._json(200, dict(r, status="OK", id=op["id"]))
                except S.OpsError as e:
                    return self._ops_err(e)
                except Exception as e:                   # never a traceback to the browser; the type only
                    return self._err(500, "INTERNAL", f"internal error ({type(e).__name__})")

            def do_PUT(self):
                self._err(405, "METHOD", "method not allowed")

            do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = do_PUT

        return H


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate member")
        d[k] = v
    return d


def serve(session: Session):
    print(f"open3dearth edit UI (local only): {session.url}", flush=True)
    print("Ctrl-C stops it. It writes only the layer file " + str(session.layer), flush=True)
    try:
        session.httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        session.httpd.server_close()
