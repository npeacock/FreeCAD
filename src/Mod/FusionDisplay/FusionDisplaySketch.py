# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fusion sketch S1 — Guided sketch entry + Sketch Palette shell.

Gui Python only. Drives the stock Sketcher App calls (``create_sketch``,
``Sketcher`` geometry/constraints) and the stock sketch edit mode — no
stock command is intercepted or replaced, no C++, no App change.

What S1 builds (Fusion-Sketch-Clone-Plan.md §4, piece S1):

* ``Fusion_CreateSketch`` — guided sketch creation: pick an origin
  plane or a planar face IN THE CANVAS (a pick dialog + a pick
  observer that hit-tests the click itself — stock datum-plane
  faces do not ray-pick, probes s1_click10–13 — plus a selection
  observer for the paths that do select), never the stock
  attachment dialog; the view snaps face-on on entry (stock
  ``setEdit`` already does — probed 2026-12-06, camera position
  0 0 1, orientation identity — and S1 also runs
  ``Sketcher_ViewSketch`` explicitly).
* The Sketch Palette — a right dock that opens when a sketch enters
  edit and hides when it leaves, with the live status readout
  (``Constrained`` / ``Under-Constrained — N DoF``, the same App
  calls the S0 corpus uses: ``solve()`` + ``FullyConstrained`` +
  ``DoF``), an origin-snap prompt while the sketch is empty (E9 —
  a prompt, not enforcement: Fusion itself only has the habit),
  a per-tool Feature Options section that appears while a tool is
  active and vanishes on exit, grid + snap controls in one row
  (defaults = Fusion's shipped defaults: grid on, snap on, plan
  Q-S8), and Finish Sketch, which closes the edit and returns to
  the flow through the P5/P9 wiring (the palette arms the P9 flow
  return when no P5 watcher owns it).
* An S8b mounting point: a named, empty ``Assumptions`` section in
  the palette plus a ``mount_assumption_log`` hook. NO log content
  is built here — S8b wires its content in after S8.

Tool detection (probed 2026-12-06, Xvfb, stock 26.3): the active
stock tool IS observable from Python — while ``Sketcher_CreateLine``
is active the task-view widget tree gains a visible
``QSint::ActionLabel`` reading ``Line Parameters`` (plus a
``Mode (M)`` label); idle and after Esc it is gone. The palette
poll reads that label, so the Feature Options section follows the
stock tool without touching the stock handler. Clone tools (S3+)
do not produce that label; they drive the section through the
explicit ``show_feature_options`` API instead (``owner="clone"``),
which the poll never overrides.

Grid/snap mapping (stock splits what Fusion unifies — the row
unifies it, documented here): the Grid checkbox drives the
sketch's own ``ViewObject.ShowGrid`` (default True); the Snap
checkbox drives BOTH the ``Snap`` parameter (general snapping,
default True) and ``SnapToGrid`` (default False) together, so a
checked Snap really snaps to grid points. Entering a Fusion
sketch applies Fusion's snap default (``SnapToGrid`` False → True)
and records the previous value; leaving restores it unless the
user touched the Snap row in the session — stock behaviour outside
a Fusion sketch is unchanged (plan D5). ``Snap`` itself is never
forced: a user who turned general snapping off keeps it off and
the row shows it off.

Layering: Gui Python only. New module + one line in the
FusionDisplay CMakeLists ``_SRCS`` (copy/install only, no
``*_LIBS`` — the workbench has no C++ target). The module imports
headless (guarded ``FreeCADGui``/``PySide`` imports, the
``FusionDisplayGuided`` pattern); all Qt code lives behind those
guards and the lazy ``FusionDisplayGuided`` import in GUI-only
functions.
"""

import time

import FreeCAD as App

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None

# ---------------------------------------------------------------------------
# Headless-safe core: status, plane picks, grid/snap
# ---------------------------------------------------------------------------

SKETCH_PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/Sketcher"

ORIGIN_PLANE_ROLES = ("XY_Plane", "XZ_Plane", "YZ_Plane")


def sketch_status(sketch):
    """(status, DoF, solve_rc) — Fusion's palette status in App terms.

    The same calls the S0 corpus uses (``sketch_lib.status``):
    ``solve()`` then ``Constrained`` iff ``FullyConstrained``.
    """
    rc = sketch.solve()
    status = ("Constrained" if sketch.FullyConstrained
              else "Under-Constrained")
    return status, int(sketch.DoF), int(rc)


def sketch_summary(sketch):
    """Status dict for the palette + gates (never raises)."""
    try:
        status, dof, rc = sketch_status(sketch)
    except Exception as exc:  # noqa: BLE001 - report, don't crash the poll
        return {"status": "Unknown", "dof": None, "solve_rc": None,
                "geometry": None, "constraints": None, "error": str(exc)}
    try:
        n_geo = len(sketch.Geometry)
    except Exception:
        n_geo = None
    try:
        n_con = len(sketch.Constraints)
    except Exception:
        n_con = None
    return {"status": status, "dof": dof, "solve_rc": rc,
            "geometry": n_geo, "constraints": n_con, "error": None}


def is_origin_plane(obj):
    """True for a Body origin plane (App::Plane, Role XY/XZ/YZ)."""
    if obj is None:
        return False
    try:
        if not obj.isDerivedFrom("App::Plane"):
            return False
    except Exception:
        return False
    try:
        return getattr(obj, "Role", "") in ORIGIN_PLANE_ROLES
    except Exception:
        return False


def planar_face_support(obj, sub):
    """(obj, sub) when ``sub`` is a planar face of ``obj``, else None.

    The face check is geometric (``Surface.TypeId ==
    "Part::GeomPlane"``), not a name match — any solid feature's flat
    face qualifies, not only the Body Tip's (the panel's
    ``planar_faces`` list is Tip-only; the canvas pick is not).
    """
    if obj is None or not isinstance(sub, str):
        return None
    if not sub.startswith("Face"):
        return None
    try:
        idx = int(sub[4:])
    except (ValueError, TypeError):
        return None
    try:
        shape = obj.Shape
        if shape is None or shape.isNull():
            return None
        faces = shape.Faces
    except Exception:
        return None
    if idx < 1 or idx > len(faces):
        return None
    try:
        if faces[idx - 1].Surface.TypeId == "Part::GeomPlane":
            return (obj, sub)
    except Exception:
        return None
    return None


def resolve_plane_pick(obj, sub):
    """Support tuple for a canvas/tree pick, or None.

    Accepts an origin plane (any subelement — the pick names the
    whole object) or a planar face. Everything else — edges,
    vertices, non-planar faces, datum planes, sketches — is None:
    the pick dialog says so and stays in pick mode.
    """
    if obj is None:
        return None
    if is_origin_plane(obj):
        return (obj, "")
    return planar_face_support(obj, sub if isinstance(sub, str) else "")


def plane_entries(doc, body):
    """[(label, support)] for the pick dialog's list fallback.

    Origin planes first, then the Tip's planar faces — the same
    sources the guided panels' plane combo uses (``origin_planes``
    + ``planar_faces``), wrapped as ``create_sketch`` supports.
    """
    try:
        import FusionDisplayGuided as _Guided
    except Exception:
        return []
    entries = []
    try:
        for label, obj in _Guided.origin_planes(body):
            entries.append((label, (obj, "")))
    except Exception:
        pass
    try:
        entries.extend(_Guided.planar_faces(body))
    except Exception:
        pass
    return entries


# --- canvas plane hit-test (manual ray pick) ------------------------------
#
# Stock datum-plane faces do NOT ray-pick in this build (probes
# s1_click10–13, 2026-12-06): an 81-point ray grid over the XY
# quad returned nothing but the single corner vertex, the four
# border midpoints and the label returned nothing at any radius,
# while the datum axes pick fine — so a canvas click on an origin
# plane never reaches a selection observer. The pick observer
# therefore hit-tests the click itself: it builds the camera ray
# through the click pixel and intersects it with each candidate
# plane's rendered quad / face. Solid planar faces DO select
# (P-gates), so the selection observer stays as a second path.

# Rendered origin-plane quad (ViewProviderPlane::updatePlaneSize):
# [offset, size]^2 in the plane's local coords; size =
# DatumPlaneSize (62.0) * DatumScale (100% -> 1.0) per ViewParams.
DATUM_PLANE_SIZE = 62.0
DATUM_PLANE_OFFSET = 8.0
# Click tolerance around the quad edges (mm).
DATUM_PLANE_TOL = 1.0


def ray_plane_hit(origin, direction, point, normal):
    """(t, hit_point) where the ray meets the plane, or None.

    ``direction`` need not be unit length; ``t`` is in units of
    ``direction``. None when the ray is parallel to the plane or
    the plane is behind the ray origin.
    """
    try:
        nrm = App.Vector(normal)
        d = App.Vector(direction)
        denom = d.dot(nrm)
        if abs(denom) < 1e-12:
            return None
        t = (App.Vector(point) - App.Vector(origin)).dot(nrm) / denom
        if t <= 0:
            return None
        return (t, App.Vector(origin) + d * t)
    except Exception:
        return None


def _origin_plane_hit(obj, ray_origin, ray_dir):
    """Hit point on an origin plane's rendered quad, or None."""
    try:
        placement = obj.Placement
        normal = placement.Rotation.multVec(App.Vector(0, 0, 1))
        base = placement.Base
    except Exception:
        return None
    hit = ray_plane_hit(ray_origin, ray_dir, base, normal)
    if hit is None:
        return None
    try:
        local = placement.inverse().multVec(hit[1])
    except Exception:
        return None
    lo = DATUM_PLANE_OFFSET - DATUM_PLANE_TOL
    hi = DATUM_PLANE_SIZE + DATUM_PLANE_TOL
    if lo <= local.x <= hi and lo <= local.y <= hi:
        return hit[1]
    return None


def _planar_face_hit(obj, sub, ray_origin, ray_dir):
    """Hit point inside a planar face, or None."""
    try:
        face = obj.getSubObject(sub)
    except Exception:
        return None
    if face is None:
        return None
    try:
        surf = face.Surface
        if surf.TypeId != "Part::GeomPlane":
            return None
        hit = ray_plane_hit(ray_origin, ray_dir, surf.Position, surf.Axis)
        if hit is None:
            return None
        if face.isInside(hit[1], 1e-7, True):
            return hit[1]
    except Exception:
        return None
    return None


def hit_test_plane_pick(entries, ray_origin, ray_dir):
    """Nearest (label, support, hit_point) the ray hits, or None.

    ``entries`` is the ``plane_entries`` list. Origin planes are
    tested against their rendered [8, 62]^2 quad (local coords);
    solid faces against the face boundary itself. Edge-on planes
    never hit: their normal is perpendicular to the ray, so the
    ray/plane test returns None.
    """
    best = None
    best_t = None
    for label, support in entries:
        try:
            obj, sub = support
        except Exception:
            continue
        hit_point = None
        t = None
        if is_origin_plane(obj):
            hp = _origin_plane_hit(obj, ray_origin, ray_dir)
            if hp is not None:
                try:
                    t = (hp - App.Vector(ray_origin)).Length
                except Exception:
                    t = 0.0
                hit_point = hp
        elif isinstance(sub, str) and sub.startswith("Face"):
            hp = _planar_face_hit(obj, sub, ray_origin, ray_dir)
            if hp is not None:
                try:
                    t = (hp - App.Vector(ray_origin)).Length
                except Exception:
                    t = 0.0
                hit_point = hp
        if hit_point is not None and (best_t is None or t < best_t):
            best = (label, support, hit_point)
            best_t = t
    return best


# --- grid + snap ------------------------------------------------------------

def sketcher_params():
    """The Sketcher preference group (``Snap`` / ``SnapToGrid`` live here)."""
    return App.ParamGet(SKETCH_PARAM_GROUP)


def snap_params():
    """(snap, snap_to_grid) — the two stock params behind one Fusion Snap."""
    grp = sketcher_params()
    return (grp.GetBool("Snap", True), grp.GetBool("SnapToGrid", False))


def set_snap(snap_on):
    """Set BOTH snap params together (one Fusion Snap concept).

    Headless-safe (parameters are App-level). Returns the new
    (snap, snap_to_grid) pair.
    """
    grp = sketcher_params()
    grp.SetBool("Snap", bool(snap_on))
    grp.SetBool("SnapToGrid", bool(snap_on))
    return (bool(snap_on), bool(snap_on))


def grid_visible(sketch):
    """The sketch's layout-grid display state, or None with no ViewObject."""
    try:
        vobj = sketch.ViewObject
        if vobj is None:
            return None
        return bool(vobj.ShowGrid)
    except Exception:
        return None


def set_grid_visible(sketch, show):
    """Set the sketch's layout-grid display. False with no ViewObject."""
    try:
        vobj = sketch.ViewObject
        if vobj is None:
            return False
        vobj.ShowGrid = bool(show)
        return True
    except Exception:
        return False


def snap_checkbox_state(sketch=None):
    """The palette Snap row's state: snap works only when BOTH params are on."""
    snap, snap_to_grid = snap_params()
    return bool(snap and snap_to_grid)


def apply_fusion_sketch_defaults(sketch):
    """Apply Fusion's shipped grid/snap defaults to a sketch session.

    Sets ``SnapToGrid`` True (the one stock default that differs
    from Fusion's: stock False, Fusion snap-on means grid snap on)
    and the sketch's ``ShowGrid`` True (per-sketch, default True
    anyway). ``Snap`` is deliberately NOT forced: a user who turned
    general snapping off keeps it off. Returns the previous values
    so the session can restore them on close.
    """
    prev = {"snap": None, "snap_to_grid": None, "show_grid": None}
    try:
        snap, snap_to_grid = snap_params()
        prev["snap"] = snap
        prev["snap_to_grid"] = snap_to_grid
        if not snap_to_grid:
            sketcher_params().SetBool("SnapToGrid", True)
    except Exception:
        pass
    try:
        prev["show_grid"] = grid_visible(sketch)
        set_grid_visible(sketch, True)
    except Exception:
        pass
    return prev


def restore_sketch_defaults(prev, snap_touched):
    """Restore the pre-session ``SnapToGrid`` value on session close.

    Only when the user did NOT touch the Snap row in the session —
    a touched row is the user's explicit choice and persists, like
    any preference change. ``Snap`` and ``ShowGrid`` are never
    restored (``Snap`` was never forced; ``ShowGrid`` is per-sketch).
    """
    if prev is None or snap_touched:
        return False
    try:
        old = prev.get("snap_to_grid")
        if old is None:
            return False
        sketcher_params().SetBool("SnapToGrid", bool(old))
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# GUI-only helpers: sketch in edit, active tool, view, finish
# ---------------------------------------------------------------------------

def sketch_in_edit():
    """The sketch currently in edit, or None (GUI only)."""
    if Gui is None:
        return None
    try:
        gui_doc = Gui.ActiveDocument
        in_edit = gui_doc.getInEdit() if gui_doc is not None else None
        if in_edit is None:
            return None
        obj = getattr(in_edit, "Object", None)
        if obj is None:
            return None
        if not obj.isDerivedFrom("Sketcher::SketchObject"):
            return None
        return obj
    except Exception:
        return None


def active_sketch_tool():
    """Name of the active stock sketch tool, or None (GUI only).

    Probed 2026-12-06: while a stock draw tool is active the
    task-view tree holds a visible ``QSint::ActionLabel`` reading
    ``"<Tool> Parameters"`` (``Line Parameters`` + ``Mode (M)`` for
    the Line tool); idle and after Esc it is gone. The poll reads
    that label — no stock handler is touched. Clone tools (S3+)
    never produce this label; they drive the section via the
    palette API instead.

    NOTE (fixed 2026-12-07, gate probe s1_s4): ``ActionLabel``
    derives from ``QToolButton``, NOT ``QLabel`` — the first
    version of this scan looked for ``QLabel`` only and never saw
    the tool. Both classes are scanned now.
    """
    if Gui is None or QtWidgets is None:
        return None
    try:
        mw = Gui.getMainWindow()
        if mw is None:
            return None
        suffix = " Parameters"
        for cls in (QtWidgets.QLabel, QtWidgets.QAbstractButton):
            for w in mw.findChildren(cls):
                try:
                    if not w.isVisible():
                        continue
                    text = (w.text() or "").strip()
                except Exception:
                    continue
                if text.endswith(suffix) and len(text) > len(suffix):
                    return text[:-len(suffix)]
    except Exception:
        return None
    return None


def snap_view_face_on():
    """Snap the view face-on to the active sketch (GUI only)."""
    if Gui is None:
        return False
    try:
        Gui.runCommand("Sketcher_ViewSketch")
        return True
    except Exception:
        return False


def finish_sketch():
    """Close the sketch edit (Finish Sketch, GUI only).

    The stock LeaveSketch path first (the task dialog's Close
    button); ``resetEdit`` as the fallback. Returns True when no
    sketch is in edit afterwards. The P5/P9 return wiring owns
    what happens next (panel re-open, or the flow return).
    """
    if Gui is None:
        return False
    if sketch_in_edit() is None:
        return False
    try:
        Gui.runCommand("Sketcher_LeaveSketch")
    except Exception:
        pass
    end = time.time() + 1.0
    while time.time() < end:
        if sketch_in_edit() is None:
            return True
        try:
            Gui.updateGui()
        except Exception:
            pass
        time.sleep(0.05)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    try:
        Gui.updateGui()
    except Exception:
        pass
    time.sleep(0.2)
    return sketch_in_edit() is None


def _viewport_size():
    """(width, height) of the 3D view in device pixels, or None.

    The GL widget size x devicePixelRatio — the same pixel space
    the SoMouseButtonEvent ``Position`` and ``getPointOnViewport``
    use (raw viewport coords, Y from the bottom).
    """
    if Gui is None or QtWidgets is None:
        return None
    try:
        mw = Gui.getMainWindow()
        if mw is None:
            return None
        for area in mw.findChildren(QtWidgets.QMdiArea):
            sub = area.activeSubWindow()
            if sub is None or sub.widget() is None:
                continue
            for w in sub.widget().findChildren(QtWidgets.QWidget):
                if w.metaObject().className() == "QOpenGLWidget":
                    try:
                        dpr = w.devicePixelRatio() or 1.0
                    except Exception:
                        dpr = 1.0
                    return (w.width() * dpr, w.height() * dpr)
    except Exception:
        return None
    return None


def camera_ray(view, px_raw, py_raw, vp_w, vp_h):
    """(origin, direction) of the ray through viewport pixel (px, py).

    ``px_raw``/``py_raw`` are RAW viewport coords (Y from the
    bottom — what ``getPointOnViewport`` and the SoMouseButtonEvent
    ``Position`` carry; the C++ ``toQPoint`` flips them for Qt).
    ``vp_w``/``vp_h`` are the viewport size in the same device
    pixels. Both the orthographic and the perspective camera are
    handled; the camera string is parsed from ``view.getCamera()``.
    Returns None when the camera cannot be parsed.
    """
    import math as _math
    import re as _re
    try:
        cam = view.getCamera()
    except Exception:
        return None
    try:
        m = _re.search(
            r"position\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)",
            cam)
        pos = App.Vector(float(m.group(1)), float(m.group(2)),
                         float(m.group(3)))
        m = _re.search(
            r"orientation\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+"
            r"([-+0-9.eE]+)\s+([-+0-9.eE]+)", cam)
        axis = App.Vector(float(m.group(1)), float(m.group(2)),
                          float(m.group(3)))
        angle = float(m.group(4))
        m = _re.search(r"height\s+([-+0-9.eE]+)", cam)
        height = float(m.group(1))
        m = _re.search(r"focalDistance\s+([-+0-9.eE]+)", cam)
        focal = float(m.group(1)) if m else 0.0
        is_ortho = "OrthographicCamera" in cam
    except Exception:
        return None
    try:
        rot = App.Rotation(axis, _math.degrees(angle))
        right = rot.multVec(App.Vector(1, 0, 0))
        up = rot.multVec(App.Vector(0, 1, 0))
        view_dir = rot.multVec(App.Vector(0, 0, -1))
        s = height / float(vp_h) if vp_h else 0.0
        dx = (px_raw - vp_w / 2.0) * s
        dy = (py_raw - vp_h / 2.0) * s
        if is_ortho:
            origin = pos + right * dx + up * dy
            return (origin, view_dir)
        focal_d = focal if focal > 0 else 1.0
        direction = rot.multVec(App.Vector(dx, dy, -focal_d))
        if direction.Length < 1e-12:
            return None
        return (pos, direction.normalize())
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Sketch Palette dock (GUI only)
# ---------------------------------------------------------------------------

SKETCH_PALETTE_DOCK_OBJECT_NAME = "FusionSketchPaletteDock"
SKETCH_PALETTE_DOCK_TITLE = "Sketch Palette — Fusion"

_PALETTE_WIDGET = None
_PALETTE_DOCK = None


if QtWidgets is not None:

    class SketchPalette(QtWidgets.QWidget):
        """The Sketch Palette (S1 shell): status, origin hint, Feature
        Options, grid+snap row, S8b mounting point, Finish Sketch.

        A right dock, created on workbench activation (hidden), shown
        by its 250 ms poll while a sketch is in edit. The poll is the
        same pattern as the timeline strip's 500 ms poll: no stable
        Python signal exists for sketch-edit entry/exit or for the
        solver status, so the poll is the mechanism. Every tick is
        guarded and cheap in steady state (a ``solve()`` only when
        the geometry/constraint counts moved, plus a 2 s heartbeat).
        """

        _POLL_MS = 250
        _SOLVE_HEARTBEAT_S = 2.0

        def __init__(self, parent=None):
            super().__init__(parent)
            self._session_sketch = None  # Name of the sketch in edit
            self._prev_defaults = None
            self._snap_touched = False
            self._last_signature = None
            self._last_solve = 0.0
            self._last_summary = None
            self._options_owner = None  # None | "stock" | "clone"
            self._options_widget = None
            self._build()
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(self._POLL_MS)

        # -- layout ---------------------------------------------------------
        def _build(self):
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(8, 8, 8, 8)
            # Status readout (live).
            self.status_label = QtWidgets.QLabel("No sketch in edit", self)
            self.status_label.setObjectName("FusionSketchStatusLabel")
            font = self.status_label.font()
            font.setBold(True)
            font.setPointSize(font.pointSize() + 2)
            self.status_label.setFont(font)
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)
            self.detail_label = QtWidgets.QLabel("", self)
            self.detail_label.setObjectName("FusionSketchDetailLabel")
            self.detail_label.setWordWrap(True)
            layout.addWidget(self.detail_label)
            # Origin-snap prompt (E9): visible while the sketch is empty.
            self.origin_hint = QtWidgets.QLabel(
                "First geometry: snap the first point to the origin "
                "(red dot) to anchor the sketch.", self)
            self.origin_hint.setObjectName("FusionSketchOriginHint")
            self.origin_hint.setWordWrap(True)
            layout.addWidget(self.origin_hint)
            # Per-tool Feature Options (appears while a tool is active).
            self.options_group = QtWidgets.QGroupBox("Feature Options", self)
            self.options_group.setObjectName("FusionSketchFeatureOptions")
            self._options_layout = QtWidgets.QVBoxLayout(self.options_group)
            self._options_title = QtWidgets.QLabel("", self.options_group)
            self._options_title.setObjectName("FusionSketchOptionsTitle")
            self._options_title.setWordWrap(True)
            self._options_layout.addWidget(self._options_title)
            self._options_note = QtWidgets.QLabel("", self.options_group)
            self._options_note.setObjectName("FusionSketchOptionsNote")
            self._options_note.setWordWrap(True)
            self._options_layout.addWidget(self._options_note)
            self.options_group.hide()
            layout.addWidget(self.options_group)
            # Grid + snap in one row (Fusion's shipped defaults: on/on).
            grid_snap_row = QtWidgets.QHBoxLayout()
            self.grid_check = QtWidgets.QCheckBox("Grid", self)
            self.grid_check.setObjectName("FusionSketchGridCheck")
            self.grid_check.setToolTip(
                "Layout grid display for this sketch "
                "(stock ViewObject ShowGrid).")
            self.grid_check.toggled.connect(self._on_grid_toggled)
            grid_snap_row.addWidget(self.grid_check)
            self.snap_check = QtWidgets.QCheckBox("Snap", self)
            self.snap_check.setObjectName("FusionSketchSnapCheck")
            self.snap_check.setToolTip(
                "Snapping (stock Snap + Snap to grid together — "
                "Fusion's Snap means points snap to grid points).")
            self.snap_check.toggled.connect(self._on_snap_toggled)
            grid_snap_row.addWidget(self.snap_check)
            grid_snap_row.addStretch(1)
            layout.addLayout(grid_snap_row)
            # S8b mounting point (NO content in S1): a named, empty
            # section the assumption log attaches to after S8.
            # Hidden until something is mounted. See
            # mount_assumption_log() below.
            self.assumption_group = QtWidgets.QGroupBox("Assumptions", self)
            self.assumption_group.setObjectName(
                "FusionSketchAssumptionLogSection")
            self._assumption_layout = QtWidgets.QVBoxLayout(
                self.assumption_group)
            self.assumption_group.hide()
            layout.addWidget(self.assumption_group)
            layout.addStretch(1)
            # Finish Sketch (returns to the flow via P5/P9).
            self.finish_btn = QtWidgets.QPushButton("Finish Sketch", self)
            self.finish_btn.setObjectName("FusionSketchFinishButton")
            self.finish_btn.setToolTip(
                "Close the sketch and return to the feature flow.")
            self.finish_btn.clicked.connect(self._on_finish)
            layout.addWidget(self.finish_btn)

        # -- Feature Options API (the shell S3+ plugs tools into) ---------
        def show_feature_options(self, tool_name, widget=None, note=None,
                                 owner="clone"):
            """Show the Feature Options section for ``tool_name``.

            ``widget`` (a QWidget, owned by the caller) replaces the
            section content; otherwise ``note`` (or the stock-tool
            default note) is shown. ``owner`` is "clone" for explicit
            tool calls (the poll never overrides them) or "stock"
            for the poll's own stock-tool mirroring. Returns True.
            """
            self._options_owner = owner
            self.options_group.setTitle(
                "Feature Options — %s" % tool_name)
            self._options_title.setText(tool_name)
            if widget is not None:
                self._set_options_content(widget)
                self._options_note.hide()
                self._options_note.setText("")
            else:
                self._clear_options_content()
                self._options_note.setText(
                    note if note is not None else
                    "Stock tool — its options are in the sketch task "
                    "panel.")
                self._options_note.show()
            self.options_group.show()
            return True

        def clear_feature_options(self, owner=None):
            """Hide the Feature Options section.

            With ``owner`` given, only clears when the current owner
            matches (so a clone tool's options survive a stock-tool
            poll tick). Returns True when the section was hidden.
            """
            if owner is not None and self._options_owner != owner:
                return False
            self._clear_options_content()
            self._options_note.setText("")
            self.options_group.hide()
            self._options_owner = None
            return True

        def _set_options_content(self, widget):
            self._clear_options_content()
            self._options_widget = widget
            try:
                widget.setParent(self.options_group)
            except Exception:
                pass
            self._options_layout.addWidget(widget)
            try:
                widget.show()
            except Exception:
                pass

        def _clear_options_content(self):
            if self._options_widget is not None:
                try:
                    self._options_layout.removeWidget(self._options_widget)
                    self._options_widget.setParent(None)
                except Exception:
                    pass
                self._options_widget = None

        # -- S8b mounting point (hook only — no log content in S1) --------
        def mount_assumption_log(self, widget):
            """Attach the S8b assumption-log widget to the palette.

            S1 leaves the section empty and hidden; S8b calls this
            with its log widget, which makes the section visible.
            Returns True. No log content is built here.
            """
            try:
                widget.setParent(self.assumption_group)
            except Exception:
                pass
            self._assumption_layout.addWidget(widget)
            try:
                widget.show()
            except Exception:
                pass
            self.assumption_group.show()
            return True

        def unmount_assumption_log(self):
            """Detach any mounted assumption-log widget; hide the section."""
            while self._assumption_layout.count():
                item = self._assumption_layout.takeAt(0)
                try:
                    w = item.widget()
                    if w is not None:
                        w.setParent(None)
                except Exception:
                    pass
            self.assumption_group.hide()
            return True

        # -- controls -------------------------------------------------------
        def _on_grid_toggled(self, checked):
            sk = sketch_in_edit()
            if sk is None:
                return
            set_grid_visible(sk, bool(checked))

        def _on_snap_toggled(self, checked):
            self._snap_touched = True
            set_snap(bool(checked))

        def _on_finish(self):
            if not finish_sketch():
                App.Console.PrintWarning(
                    "Fusion Sketch Palette: Finish Sketch could not "
                    "close the sketch edit\\n")

        # -- poll -----------------------------------------------------------
        def _tick(self):
            try:
                self._poll()
            except Exception as exc:  # noqa: BLE001 - poll never breaks UI
                App.Console.PrintWarning(
                    "Fusion Sketch Palette: poll failed (%s)\\n" % exc)

        def _poll(self):
            sk = sketch_in_edit()
            if sk is None:
                if self._session_sketch is not None:
                    self._end_session()
                return
            if self._session_sketch != sk.Name:
                self._begin_session(sk)
            self._refresh(sk)

        def _begin_session(self, sk):
            """A sketch entered edit: apply Fusion defaults, arm the
            P9 flow return (unless P5 owns it), show the palette."""
            self._session_sketch = sk.Name
            self._snap_touched = False
            self._last_signature = None
            self._last_solve = 0.0
            self._last_summary = None
            self._prev_defaults = apply_fusion_sketch_defaults(sk)
            try:
                import FusionDisplayGuided as _Guided
                _Guided.arm_flow_return_if_sketch_editing()
            except Exception:
                pass
            dock = sketch_palette_dock()
            if dock is not None:
                try:
                    dock.show()
                    dock.raise_()
                except Exception:
                    pass

        def _end_session(self):
            """The sketch left edit: restore the pre-session snap
            default (unless the user touched Snap), hide the section
            the poll owned, hide the palette."""
            restore_sketch_defaults(self._prev_defaults, self._snap_touched)
            self._prev_defaults = None
            self._session_sketch = None
            self._last_signature = None
            self._last_summary = None
            self.clear_feature_options(owner="stock")
            dock = sketch_palette_dock()
            if dock is not None:
                try:
                    dock.hide()
                except Exception:
                    pass

        def _refresh(self, sk):
            # Solve ONLY when the cheap signature moved (geometry /
            # constraint counts) or the heartbeat elapsed — a solve()
            # every 250 ms tick would be pure overhead on big sketches.
            try:
                signature = (len(sk.Geometry), len(sk.Constraints))
            except Exception:
                signature = (None, None)
            now = time.time()
            if (signature != self._last_signature
                    or self._last_summary is None
                    or now - self._last_solve >= self._SOLVE_HEARTBEAT_S):
                summary = sketch_summary(sk)
                self._last_signature = signature
                self._last_solve = now
                self._last_summary = summary
            else:
                summary = self._last_summary
            status = summary.get("status") or "Unknown"
            dof = summary.get("dof")
            if dof is None:
                self.status_label.setText(status)
            elif status == "Constrained":
                self.status_label.setText("Constrained")
            else:
                self.status_label.setText(
                    "Under-Constrained — %d DoF" % dof)
            detail = []
            if summary.get("geometry") is not None:
                detail.append("%d geometry" % summary["geometry"])
            if summary.get("constraints") is not None:
                detail.append("%d constraints" % summary["constraints"])
            if summary.get("solve_rc"):
                detail.append("solver rc %s" % summary["solve_rc"])
            if summary.get("error"):
                detail.append("error: %s" % summary["error"])
            self.detail_label.setText(" · ".join(detail))
            # Origin hint (E9): only while the sketch is empty.
            try:
                self.origin_hint.setVisible(
                    (summary.get("geometry") or 0) == 0)
            except Exception:
                pass
            # Grid + snap row reflects the live state (signals blocked
            # so the refresh never re-fires the toggles).
            try:
                gv = grid_visible(sk)
                if gv is not None:
                    self.grid_check.blockSignals(True)
                    try:
                        self.grid_check.setChecked(bool(gv))
                    finally:
                        self.grid_check.blockSignals(False)
                self.snap_check.blockSignals(True)
                try:
                    self.snap_check.setChecked(snap_checkbox_state())
                finally:
                    self.snap_check.blockSignals(False)
            except Exception:
                pass
            # Feature Options follows the active STOCK tool; a clone
            # tool's section (owner "clone") is never overridden here.
            if self._options_owner != "clone":
                tool = active_sketch_tool()
                if tool:
                    if self._options_owner != "stock":
                        self.show_feature_options(tool, owner="stock")
                    else:
                        self.options_group.setTitle(
                            "Feature Options — %s" % tool)
                        self._options_title.setText(tool)
                else:
                    self.clear_feature_options(owner="stock")


def sketch_palette():
    """The live Sketch Palette widget, or None."""
    global _PALETTE_WIDGET
    if _PALETTE_WIDGET is not None:
        try:
            # A deleted Qt widget raises on attribute access; the
            # dock lookup below re-creates when that happens.
            _PALETTE_WIDGET.objectName()
            return _PALETTE_WIDGET
        except Exception:
            _PALETTE_WIDGET = None
    try:
        dock = sketch_palette_dock()
        if dock is not None:
            w = dock.widget()
            if w is not None:
                _PALETTE_WIDGET = w
                return w
    except Exception:
        pass
    return None


def sketch_palette_dock():
    """The live Sketch Palette dock, or None."""
    global _PALETTE_DOCK
    if QtWidgets is None or Gui is None:
        return None
    try:
        mw = Gui.getMainWindow()
        if mw is None:
            return None
        dock = mw.findChild(
            QtWidgets.QDockWidget, SKETCH_PALETTE_DOCK_OBJECT_NAME)
        if dock is not None:
            _PALETTE_DOCK = dock
        return dock
    except Exception:
        return None


def ensure_sketch_palette_dock():
    """Create (if needed) the Sketch Palette dock, hidden.

    Called on every workbench activation (the task-strip / timeline
    pattern: a runtime-added dock is not restored by Qt, so
    re-creation IS the persistence mechanism). The poll shows it
    when a sketch enters edit. Returns the dock, or None with no GUI.
    """
    global _PALETTE_WIDGET, _PALETTE_DOCK
    if QtWidgets is None or Gui is None:
        return None
    try:
        mw = Gui.getMainWindow()
        if mw is None:
            return None
        dock = mw.findChild(
            QtWidgets.QDockWidget, SKETCH_PALETTE_DOCK_OBJECT_NAME)
        if dock is None:
            palette = SketchPalette(mw)
            _PALETTE_WIDGET = palette
            dock = QtWidgets.QDockWidget(SKETCH_PALETTE_DOCK_TITLE, mw)
            dock.setObjectName(SKETCH_PALETTE_DOCK_OBJECT_NAME)
            dock.setWidget(palette)
            dock.setAllowedAreas(
                QtCore.Qt.LeftDockWidgetArea
                | QtCore.Qt.RightDockWidgetArea)
            mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
            _PALETTE_DOCK = dock
            App.Console.PrintMessage(
                "FusionDisplay: sketch palette created (right dock, "
                "hidden until a sketch is edited).\\n")
        else:
            _PALETTE_DOCK = dock
            try:
                w = dock.widget()
                if w is not None:
                    _PALETTE_WIDGET = w
            except Exception:
                pass
        # Hide only when no sketch is in edit — a workbench switch
        # mid-edit must not hide the palette under the user; the
        # poll re-shows it on session start, but an activation
        # mid-session would otherwise leave it hidden until the
        # next sketch.
        if sketch_in_edit() is None:
            dock.hide()
        else:
            dock.show()
        return dock
    except Exception as exc:  # noqa: BLE001 - dock never breaks activation
        App.Console.PrintWarning(
            "FusionDisplay: sketch palette could not be created (%s)\\n"
            % exc)
        return None


def hide_sketch_palette_dock():
    """Hide the Sketch Palette dock (re-created on next activation)."""
    dock = sketch_palette_dock()
    if dock is not None:
        try:
            dock.hide()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Guided Create Sketch — canvas plane pick (GUI only)
# ---------------------------------------------------------------------------

class _SketchPlanePickObserver:
    """Pick observer for the Create Sketch pick dialog.

    TWO paths feed the same pick, because stock datum-plane faces
    do not ray-pick (probes s1_click10–13): a click on an origin
    plane never reaches a selection observer, so the observer also
    listens to the view's mouse-button events and hit-tests the
    click itself (``camera_ray`` + ``hit_test_plane_pick``). The
    selection observer covers the paths that DO select — solid
    planar faces, the tree, and the plane's pickable corner.

    Dispatch is DEFERRED out of the pick/event traversal (the
    P3/_GuidedPickObserver pattern: the reaction creates a sketch,
    closes a dialog and enters edit — all scene-graph/document
    work that must happen outside any traversal). One click can
    deliver a burst of notifications — only the first is queued.
    A DOWN+UP pair within 5 px is a click; anything wider is a
    drag (orbit/pan) and is ignored.
    """

    _CLICK_TOL_SQ = 25  # 5 px squared

    def __init__(self, dialog):
        self._dialog = dialog
        self._queue = []
        self._scheduled = False
        self._view = None
        self._view_cb = None
        self._down_pos = None
        self._ray_queued = None
        self._ray_scheduled = False

    def install_view_callback(self, view):
        """Listen to the view's mouse-button events for canvas picks."""
        if view is None:
            return
        self._view = view
        self._view_cb = self._on_mouse_button
        try:
            view.addEventCallback("SoMouseButtonEvent", self._view_cb)
        except Exception:
            self._view_cb = None

    def shutdown(self):
        """Remove both pick paths and drop the dialog reference."""
        if self._view is not None and self._view_cb is not None:
            try:
                self._view.removeEventCallback(
                    "SoMouseButtonEvent", self._view_cb)
            except Exception:
                pass
            self._view = None
            self._view_cb = None
        try:
            Gui.Selection.removeObserver(self)
        except Exception:
            pass
        self._dialog = None
        self._queue = []
        self._ray_queued = None

    # -- view-event path (manual ray pick) ---------------------------------
    def _on_mouse_button(self, event):
        try:
            if self._dialog is None or getattr(self._dialog, "_closed", True):
                return
            if event.get("Button") != "BUTTON1":
                return
            if (event.get("ShiftDown") or event.get("CtrlDown")
                    or event.get("AltDown")):
                return
            pos = event.get("Position")
            if pos is None:
                return
            state = event.get("State")
            if state == "DOWN":
                self._down_pos = (int(pos[0]), int(pos[1]))
                return
            if state != "UP":
                return
            if self._down_pos is None:
                return
            dx = int(pos[0]) - self._down_pos[0]
            dy = int(pos[1]) - self._down_pos[1]
            self._down_pos = None
            if dx * dx + dy * dy > self._CLICK_TOL_SQ:
                return  # a drag, not a click
            self._queue_ray_pick(int(pos[0]), int(pos[1]))
        except Exception:
            pass

    def _queue_ray_pick(self, px, py):
        if self._dialog is None or getattr(self._dialog, "_closed", True):
            return
        if getattr(self._dialog, "_picked", False):
            return
        if self._ray_queued is not None:
            return  # one ray pick already pending
        self._ray_queued = (px, py)
        if not self._ray_scheduled:
            self._ray_scheduled = True
            try:
                QtCore.QTimer.singleShot(0, self._process_ray_pick)
            except Exception:
                self._process_ray_pick()

    def _process_ray_pick(self):
        self._ray_scheduled = False
        queued = self._ray_queued
        self._ray_queued = None
        dialog = self._dialog
        if queued is None or dialog is None:
            return
        if getattr(dialog, "_closed", True) or getattr(dialog, "_picked", False):
            return
        px, py = queued
        try:
            view = Gui.ActiveDocument.ActiveView
        except Exception:
            return
        vp = _viewport_size()
        if vp is None:
            return
        ray = camera_ray(view, px, py, vp[0], vp[1])
        if ray is None:
            return
        hit = hit_test_plane_pick(dialog._entries, ray[0], ray[1])
        if hit is None:
            try:
                dialog.status_label.setText(
                    "Nothing to sketch on there — click an origin "
                    "plane or a flat face.")
            except Exception:
                pass
            return
        dialog._finish_pick(hit[1])

    # -- selection path ----------------------------------------------------

    def _queue_notification(self, target, sub):
        if self._dialog is None or getattr(self._dialog, "_closed", True):
            return
        if self._queue:
            return  # burst echo of an already-queued pick
        self._queue.append((target, sub))
        if not self._scheduled:
            self._scheduled = True
            try:
                QtCore.QTimer.singleShot(0, self._process_queued)
            except Exception:
                self._process_queued()

    def _process_queued(self):
        self._scheduled = False
        dialog = self._dialog
        if dialog is None or getattr(dialog, "_closed", True):
            self._queue = []
            return
        while self._queue:
            target, sub = self._queue.pop(0)
            try:
                dialog._on_canvas_pick(target, sub)
            except (RuntimeError, ReferenceError):
                self._queue = []
                try:
                    Gui.Selection.removeObserver(self)
                except Exception:
                    pass
                return
            except Exception:
                import traceback as _tb
                App.Console.PrintWarning(
                    "Fusion Create Sketch: dropping failed pick "
                    "(%r):\\n%s\\n" % (target, _tb.format_exc()))
                continue

    def addSelection(self, doc, obj, sub, pnt):
        if self._dialog is None or self._dialog._closed:
            return
        try:
            doc_obj = (App.getDocument(doc)
                       if isinstance(doc, str) else doc)
            target = (doc_obj.getObject(obj)
                      if doc_obj is not None and isinstance(obj, str)
                      else obj)
        except Exception:
            return
        if target is None:
            return
        self._queue_notification(
            target, sub if isinstance(sub, str) else "")

    def removeSelection(self, doc, obj, sub):
        pass

    def clearSelection(self, doc):
        pass

    def setSelection(self, doc):
        pass


class CreateSketchPickDialog:
    """TaskDialog: pick the sketch plane in the canvas.

    Prompt + plane list (origin planes + the Tip's planar faces —
    the list is the fallback; the canvas click is the primary path).
    A canvas/tree pick of an origin plane or a planar face creates
    the sketch at once and enters edit, face-on. Anything else
    reports inline and stays in pick mode. Cancel tears down the
    observer and closes with nothing created.
    """

    def __init__(self, doc, body, entries):
        self.doc = doc
        self.body = body
        self._entries = list(entries)
        self._closed = False
        self._picked = False
        self._observer = None
        self._origin_prev_visible = None
        # Make the Body Origin visible for the pick (recorded and
        # restored on every close path — a hidden Origin makes the
        # canvas planes unpickable).
        try:
            origin = body.Origin
            if origin is not None and origin.ViewObject is not None:
                self._origin_prev_visible = bool(
                    origin.ViewObject.Visibility)
                origin.ViewObject.Visibility = True
        except Exception:
            pass
        self._build_form()

    def _build_form(self):
        self.form = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(self.form)
        prompt = QtWidgets.QLabel(
            "Click an origin plane or a flat face in the canvas to "
            "sketch on — or pick one here:", self.form)
        prompt.setWordWrap(True)
        layout.addWidget(prompt)
        self.plane_list = QtWidgets.QListWidget(self.form)
        self.plane_list.setObjectName("FusionCreateSketchPlaneList")
        for label, _support in self._entries:
            self.plane_list.addItem(label)
        self.plane_list.itemClicked.connect(self._on_list_pick)
        layout.addWidget(self.plane_list)
        self.status_label = QtWidgets.QLabel("", self.form)
        self.status_label.setObjectName("FusionCreateSketchStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

    # -- TaskDialog protocol ------------------------------------------------
    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Cancel

    def isAllowedAlterDocument(self):
        return True

    def accept(self):
        pass  # No OK button: the pick IS the confirm.

    def reject(self):
        self._teardown()
        return True

    # -- teardown -----------------------------------------------------------
    def _teardown(self):
        if self._closed:
            return
        self._closed = True
        if self._observer is not None:
            try:
                self._observer.shutdown()
            except Exception:
                pass
            self._observer = None
        if self._origin_prev_visible is not None:
            try:
                origin = self.body.Origin
                if origin is not None and origin.ViewObject is not None:
                    origin.ViewObject.Visibility = (
                        self._origin_prev_visible)
            except Exception:
                pass
            self._origin_prev_visible = None

    # -- picks ---------------------------------------------------------------
    def _on_list_pick(self, item):
        try:
            row = self.plane_list.row(item)
        except Exception:
            return
        if 0 <= row < len(self._entries):
            self._finish_pick(self._entries[row][1])

    def _on_canvas_pick(self, target, sub):
        if self._closed or self._picked:
            return
        support = resolve_plane_pick(target, sub)
        if support is None:
            try:
                self.status_label.setText(
                    "That isn't a sketch plane — click an origin "
                    "plane or a flat face.")
            except Exception:
                pass
            return
        self._finish_pick(support)

    def _finish_pick(self, support):
        """Create the sketch, close the dialog, enter edit face-on."""
        if self._closed or self._picked:
            return
        self._picked = True
        try:
            import FusionDisplayGuided as _Guided
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintWarning(
                "Fusion Create Sketch: could not load the guided "
                "helpers (%s)\\n" % exc)
            self._picked = False
            return
        try:
            self.doc.openTransaction("Fusion New Sketch")
            sk = _Guided.create_sketch(self.doc, self.body, support)
            self.doc.commitTransaction()
        except Exception as exc:  # noqa: BLE001 - report inline, stay open
            try:
                self.doc.abortTransaction()
            except Exception:
                pass
            self._picked = False
            try:
                self.status_label.setText(
                    "Could not create the sketch: %s" % exc)
            except Exception:
                pass
            return
        try:
            if (hasattr(sk, "ViewObject") and sk.ViewObject is not None):
                sk.ViewObject.Visibility = True
        except Exception:
            pass
        self._teardown()
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        # The dialog MUST be torn down before setEdit (P5: setEdit
        # while a panel is open blocks indefinitely).
        try:
            Gui.ActiveDocument.setEdit(sk.Name)
        except Exception as exc:  # noqa: BLE001 - report, don't crash
            App.Console.PrintWarning(
                "Fusion Create Sketch: could not open sketch edit "
                "(%s)\\n" % exc)
            return
        snap_view_face_on()


class FusionCreateSketchCommand:
    """Guided Create Sketch — plane pick in the canvas (S1)."""

    def GetResources(self):
        return {
            "MenuText": "Fusion Create Sketch…",
            "ToolTip": "Guided sketch creation: click an origin plane "
                       "or a flat face in the canvas (not the "
                       "attachment dialog); the view snaps face-on "
                       "and the Sketch Palette opens. Finish Sketch "
                       "returns to the flow.",
        }

    def IsActive(self):
        if Gui is None:
            return False
        try:
            import FusionDisplayGuided as _Guided
            if _Guided.guided_panel_open():
                return False
        except Exception:
            pass
        try:
            if sketch_in_edit() is not None:
                return False
        except Exception:
            pass
        try:
            if Gui.Control.activeTaskDialog() is not None:
                return False
        except Exception:
            pass
        return True

    def Activated(self):
        try:
            import FusionDisplayGuided as _Guided
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintError(
                "Fusion Create Sketch: could not load the guided "
                "helpers (%s)\\n" % exc)
            return
        if _Guided.guided_panel_open():
            App.Console.PrintWarning(
                "Fusion Create Sketch: a guided panel is already "
                "open\\n")
            return
        if sketch_in_edit() is not None:
            App.Console.PrintWarning(
                "Fusion Create Sketch: a sketch is already in edit\\n")
            return
        try:
            if Gui.Control.activeTaskDialog() is not None:
                App.Console.PrintWarning(
                    "Fusion Create Sketch: another dialog is open\\n")
                return
        except Exception:
            pass
        doc = _Guided.ensure_document()
        body = _Guided.ensure_body(doc)
        entries = plane_entries(doc, body)
        if not entries:
            App.Console.PrintWarning(
                "Fusion Create Sketch: no plane is available to "
                "sketch on — the Body has no origin. This should "
                "not happen; report it.\\n")
            return
        dialog = CreateSketchPickDialog(doc, body, entries)
        observer = _SketchPlanePickObserver(dialog)
        dialog._observer = observer
        try:
            Gui.Selection.addObserver(observer)
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintWarning(
                "Fusion Create Sketch: could not watch picks (%s)\\n"
                % exc)
            dialog._teardown()
            return
        # Canvas clicks on origin planes never reach the selection
        # observer (their faces do not ray-pick), so the observer
        # also listens to the view's mouse events and hit-tests
        # them itself. If that cannot be installed the list and
        # the selection path still work.
        try:
            view = Gui.ActiveDocument.ActiveView
            observer.install_view_callback(view)
        except Exception as exc:  # noqa: BLE001 - list still works
            App.Console.PrintWarning(
                "Fusion Create Sketch: canvas click pick unavailable "
                "(%s); the list still works\\n" % exc)
        try:
            Gui.Control.showDialog(dialog)
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintWarning(
                "Fusion Create Sketch: could not open the pick dialog "
                "(%s)\\n" % exc)
            dialog._teardown()
            return
