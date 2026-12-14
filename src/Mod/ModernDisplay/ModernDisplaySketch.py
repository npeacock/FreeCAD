# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern sketch S1 — Guided sketch entry + Sketch Palette shell.
S2 added in-canvas dimension boxes + the Dimension tool flow; S3
Line/Rectangle/Point/Midpoint Line; S4 Circle/Arc; S5 Ellipse/Slot/
Polygon/Text; S6 Fit-Point + Control-Point splines with tangent
handles; S7 the missing three constraints (emulation first); S8
inferred constraints + constraint UI (snap / inference engine,
hover-suggest + snap legend, grey-out, tangent line, glyph delete)
— see the S8 section in the file; S8b the assumption log + decline
levels (this piece) — see the S8b section in the file; S9b named
parameters + expressions + rebuild on change — see the S9b section
in the file; SK-H1 one-click cleanup of extra constraints + the
plain-words solver readout (this piece) — see the SK-H1 section in
the file (cleanup_sketch + the Sketch health palette section).

Gui Python only. Drives the stock Sketcher App calls (``create_sketch``,
``Sketcher`` geometry/constraints) and the stock sketch edit mode — no
stock command is intercepted or replaced, no C++, no App change.

What S1 builds (Modern-Sketch-Clone-Plan.md §4, piece S1):

* ``Modern_CreateSketch`` — guided sketch creation: pick an origin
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
  a prompt, not enforcement: Modern itself only has the habit),
  a per-tool Feature Options section that appears while a tool is
  active and vanishes on exit, grid + snap controls in one row
  (defaults = Modern's shipped defaults: grid on, snap on, plan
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

Grid/snap mapping (stock splits what Modern unifies — the row
unifies it, documented here): the Grid checkbox drives the
sketch's own ``ViewObject.ShowGrid`` (default True); the Snap
checkbox drives BOTH the ``Snap`` parameter (general snapping,
default True) and ``SnapToGrid`` (default False) together, so a
checked Snap really snaps to grid points. Entering a Modern
sketch applies Modern's snap default (``SnapToGrid`` False → True)
and records the previous value; leaving restores it unless the
user touched the Snap row in the session — stock behaviour outside
a Modern sketch is unchanged (plan D5). ``Snap`` itself is never
forced: a user who turned general snapping off keeps it off and
the row shows it off.

Layering: Gui Python only. New module + one line in the
ModernDisplay CMakeLists ``_SRCS`` (copy/install only, no
``*_LIBS`` — the workbench has no C++ target). The module imports
headless (guarded ``FreeCADGui``/``PySide`` imports, the
``ModernDisplayGuided`` pattern); all Qt code lives behind those
guards and the lazy ``ModernDisplayGuided`` import in GUI-only
functions.
"""

import re as _re
import time

import FreeCAD as App

import ModernDisplayAssumptions as _Assumptions
import ModernDisplayRegistry as _Registry

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets, QtGui
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None


def _warn_dangerous_swallow(action, exc):
    """Warn instead of silently swallowing a failed delete /
    expression write (R-10 C-S5): the caller still continues
    best-effort, but the failure leaves a trail."""
    try:
        App.Console.PrintWarning(
            "ModernDisplay: %s failed (%s)\n" % (action, exc))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Headless-safe core: status, plane picks, grid/snap
# ---------------------------------------------------------------------------

SKETCH_PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/Sketcher"

ORIGIN_PLANE_ROLES = ("XY_Plane", "XZ_Plane", "YZ_Plane")


def sketch_status(sketch):
    """(status, DoF, solve_rc) — Modern's palette status in App terms.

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
        import ModernDisplayGuided as _Guided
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
    """(snap, snap_to_grid) — the two stock params behind one Modern Snap."""
    grp = sketcher_params()
    return (grp.GetBool("Snap", True), grp.GetBool("SnapToGrid", False))


def set_snap(snap_on):
    """Set BOTH snap params together (one Modern Snap concept).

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


def apply_modern_sketch_defaults(sketch):
    """Apply Modern's shipped grid/snap defaults to a sketch session.

    Sets ``SnapToGrid`` True (the one stock default that differs
    from Modern's: stock False, Modern snap-on means grid snap on)
    and the sketch's ``ShowGrid`` True (per-sketch, default True
    anyway). ``Snap`` is deliberately NOT forced: a user who turned
    general snapping off keeps it off. Returns the previous values
    so the session can restore them on close.
    """
    prev = {"snap": None, "snap_to_grid": None, "show_grid": None,
            "edit_colors": None}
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
    # HX-1 (a): geometry being drawn must contrast the canvas
    # background for the session (white-on-white drew invisibly
    # on a light theme).  Session-scoped like SnapToGrid: the
    # user's colour preferences are restored on close.
    try:
        prev["edit_colors"] = apply_sketch_edit_contrast()
    except Exception:
        pass
    try:
        ensure_sketch_contrast(sketch)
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
    if prev is None:
        return False
    restored = False
    # HX-1 (a): the session colour override always restores,
    # even when the user touched Snap in the session.
    try:
        restored = restore_sketch_edit_contrast(
            prev.get("edit_colors")) or restored
    except Exception:
        pass
    if snap_touched:
        return restored
    try:
        old = prev.get("snap_to_grid")
        if old is None:
            return restored
        sketcher_params().SetBool("SnapToGrid", bool(old))
        return True
    except Exception:
        return restored


# ---------------------------------------------------------------------------
# HX-1 (a)/(b) — sketch geometry must contrast the canvas background.
#
# Neal's hands-on test (2026-12-12): dimension boxes showed while
# drawing, the line/arc/rectangle did not, and the eye toggle after
# Revolve appeared not to restore the sketch.  Root cause measured
# live: his canvas background is white and the sketch colours are
# the dark-theme whites (stock EditedEdgeColor / SketchEdgeColor
# default white; ViewObject.LineColor (1,1,1) with AutoColor on) —
# white geometry on a white canvas, in edit mode and out of it.
# The eye toggle itself worked and stuck; the geometry it showed
# was invisible.  The fix never rewrites the user's colour
# preferences permanently: edit-mode colours are overridden for
# the sketch session only (the SnapToGrid pattern above, restored
# on close), and the non-edit LineColor/PointColor are set
# per-sketch (AutoColor off) only when they would be invisible on
# the current background.  A colour that already contrasts is
# never touched, on light or dark backgrounds.
# ---------------------------------------------------------------------------

VIEW_PARAM_GROUP = "User parameter:BaseApp/Preferences/View"

# Edit-mode colour parameters (View group) -> stock default packed
# RGBA, used only to read the current value when unset.
_SKETCH_EDIT_COLOR_DEFAULTS = {
    "EditedEdgeColor": 0xFFFFFFFF,
    "EditedVertexColor": 0xFFFFFFFF,
    "FullyConstraintElementColor": 0x80D0A0FF,
    "ConstructionColor": 0x0000DCFF,
}

# Candidate replacement colours, best min-contrast wins: black on
# light, white on dark, a mid blue when a gradient spans both.
_CONTRAST_CANDIDATES = (
    (0.0, 0.0, 0.0),
    (1.0, 1.0, 1.0),
    (0.0, 0.34, 0.72),
    (0.40, 0.70, 1.0),
    (0.85, 0.10, 0.10),
)

# WCAG contrast floor for a drawn line (large/graphical objects).
SKETCH_CONTRAST_MINIMUM = 3.0


def _packed_to_rgb(packed):
    packed = int(packed)
    return (((packed >> 24) & 0xFF) / 255.0,
            ((packed >> 16) & 0xFF) / 255.0,
            ((packed >> 8) & 0xFF) / 255.0)


def _rgb_to_packed(rgb):
    r, g, b = (max(0, min(255, int(round(c * 255.0)))) for c in rgb[:3])
    return (r << 24) | (g << 16) | (b << 8) | 0xFF


def _relative_luminance(rgb):
    def _lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (_lin(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb_a, rgb_b):
    """WCAG contrast ratio between two (r, g, b) colours, 1..21."""
    lum_a = _relative_luminance(rgb_a)
    lum_b = _relative_luminance(rgb_b)
    hi, lo = max(lum_a, lum_b), min(lum_a, lum_b)
    return (hi + 0.05) / (lo + 0.05)


def canvas_backgrounds():
    """The canvas background colour(s) as [(r, g, b), ...].

    Reads the View preferences the viewer itself reads
    (View3DSettings): BackgroundColor always, plus the gradient
    colours when a gradient is on.  Defaults are the stock ones.
    """
    grp = App.ParamGet(VIEW_PARAM_GROUP)
    backgrounds = [_packed_to_rgb(
        grp.GetUnsigned("BackgroundColor", 3940932863))]
    try:
        gradient = bool(grp.GetBool("Gradient", True))
        simple = bool(grp.GetBool("Simple", False))
    except Exception:
        gradient, simple = True, False
    if gradient and not simple:
        backgrounds.append(_packed_to_rgb(
            grp.GetUnsigned("BackgroundColor2", 859006463)))
        backgrounds.append(_packed_to_rgb(
            grp.GetUnsigned("BackgroundColor3", 2880160255)))
        if grp.GetBool("UseBackgroundColorMid", False):
            backgrounds.append(_packed_to_rgb(
                grp.GetUnsigned("BackgroundColor4", 1869583359)))
    return backgrounds


def contrasting_rgb(backgrounds=None):
    """The candidate colour with the best worst-case contrast
    against ``backgrounds`` (default: the canvas backgrounds)."""
    if backgrounds is None:
        backgrounds = canvas_backgrounds()
    best = None
    best_score = -1.0
    for cand in _CONTRAST_CANDIDATES:
        score = min(contrast_ratio(cand, bg) for bg in backgrounds)
        if score > best_score:
            best, best_score = cand, score
    return best


def color_contrasts_canvas(rgb, backgrounds=None,
                           minimum=SKETCH_CONTRAST_MINIMUM):
    """True when ``rgb`` contrasts every canvas background."""
    if backgrounds is None:
        backgrounds = canvas_backgrounds()
    return all(contrast_ratio(rgb, bg) >= minimum
               for bg in backgrounds)


def apply_sketch_edit_contrast():
    """Session override of edit-mode sketch colours that would be
    invisible on the canvas background.  Returns the previous
    packed values {param: packed} for the overridden parameters
    only, so restore puts the user's preferences back exactly."""
    grp = App.ParamGet(VIEW_PARAM_GROUP)
    backgrounds = canvas_backgrounds()
    replacement = None
    prev = {}
    for param, default in _SKETCH_EDIT_COLOR_DEFAULTS.items():
        packed = grp.GetUnsigned(param, default)
        if color_contrasts_canvas(_packed_to_rgb(packed), backgrounds):
            continue
        if replacement is None:
            replacement = _rgb_to_packed(contrasting_rgb(backgrounds))
        prev[param] = packed
        grp.SetUnsigned(param, replacement)
    return prev


def restore_sketch_edit_contrast(prev):
    """Undo apply_sketch_edit_contrast.  True when anything was
    restored."""
    if not prev:
        return False
    grp = App.ParamGet(VIEW_PARAM_GROUP)
    for param, packed in prev.items():
        grp.SetUnsigned(param, int(packed))
    return True


def ensure_sketch_contrast(sketch):
    """Make a sketch's non-edit geometry visible on the canvas.

    When LineColor/PointColor would be invisible on the current
    background, set them per-sketch (AutoColor off) to a
    contrasting colour.  Colours that already contrast — and
    sketches with no ViewObject (headless) — are untouched.
    Returns True when a colour was changed."""
    try:
        vobj = sketch.ViewObject
    except Exception:
        return False
    if vobj is None:
        return False
    backgrounds = canvas_backgrounds()
    replacement = None
    changed = False
    for prop in ("LineColor", "PointColor"):
        try:
            current = tuple(getattr(vobj, prop))[:3]
        except Exception:
            continue
        if color_contrasts_canvas(current, backgrounds):
            continue
        if replacement is None:
            replacement = contrasting_rgb(backgrounds)
        try:
            # AutoColor on makes LineColor follow the (invisible)
            # preference; the per-sketch colour must own it.
            if getattr(vobj, "AutoColor", False):
                vobj.AutoColor = False
            setattr(vobj, prop, replacement)
            changed = True
        except Exception:
            pass
    return changed


def ensure_visible_sketch_contrast(objects):
    """ensure_sketch_contrast for every visible sketch in
    ``objects``.  Returns how many sketches were recoloured.
    Cheap and idempotent — the timeline poll calls it so the eye
    toggle (and a theme flip) can never show invisible geometry."""
    count = 0
    for obj in objects or ():
        try:
            if not obj.isDerivedFrom("Sketcher::SketchObject"):
                continue
            vobj = obj.ViewObject
            if vobj is None or not vobj.Visibility:
                continue
        except Exception:
            continue
        if ensure_sketch_contrast(obj):
            count += 1
    return count


# ---------------------------------------------------------------------------
# S14 per-category visibility (plan §S14, E2 remainder; headless-safe
# except the layer move, which needs the SketcherGui extension type).
#
# Stock measurements (2026-12-08, 26.3 binary — probes s14_probe1/2/3):
# - The sketch ViewObject has NO per-category visibility property:
#   PropertiesList is [... ShowGrid, GridSize ...] — no
#   ShowConstraints, no dimension / construction / projected toggle.
# - Geometry hides through the stock visual-layer mechanism: each
#   geometry carries a layer id (SketcherGui.ViewProviderSketchGeometryExtension
#   .VisualLayerId, default 0); EditModeGeometryCoinManager::processGeometry
#   enables the Points/Curves switchboard per layer from
#   VisualLayerList[l].isVisible(); layer 2 ("Hidden") ships
#   Visible=False. Moving geometry to layer 2 is exactly the stock
#   Elements-panel Hide path (ElementView::changeLayer: clone the
#   geometry, set the layer id, Geometry.setValues, solve) — the
#   clone reuses it from Python (probe3 round-trip 0 -> 2 -> 1 -> 0,
#   construction flag preserved; the GUI gate pixel-verifies the
#   hide end to end).
# - Constraints hide through the stock virtual-space mechanism:
#   isInVirtualSpace=True constraints are not drawn while the view
#   provider's isShownVirtualSpace is False (the default);
#   TaskSketcherConstraints::changeFilteredVisibility moves selected
#   constraints there (Python: sk.setVirtualSpace / getVirtualSpace,
#   probed: set -> True, other constraints untouched, restore works).
# - Projected (external) geometry has NO such mechanism: it is
#   rebuilt from its link on every recompute
#   (SketchObject::rebuildExternalGeometry), carries no layer
#   assignment Python can reach, and the stock Elements panel
#   refuses layer moves for it — so the Projected row is shown
#   disabled with that reason, never silently dropped.
# ---------------------------------------------------------------------------

_VIS_HIDDEN_LAYER = 2
_VIS_NORMAL_LAYER = 0
_VIS_LAYER_EXTENSION = \
    "SketcherGui::ViewProviderSketchGeometryExtension"
_VIS_CATEGORIES = ("Profile", "Points", "Dimensions", "Constraints",
                   "Projected", "Construction")


def geometry_visual_layer(sketch, geo_id):
    """The visual-layer id of internal geometry ``geo_id`` (0 when
    it carries no layer extension — the stock default)."""
    try:
        geo = sketch.Geometry[int(geo_id)]
    except Exception:
        return 0
    try:
        if not geo.hasExtensionOfType(_VIS_LAYER_EXTENSION):
            return 0
        ext = geo.getExtensionOfType(_VIS_LAYER_EXTENSION)
        return int(ext.VisualLayerId)
    except Exception:
        return 0


def set_geometry_visual_layer(sketch, geo_id, layer):
    """Move internal geometry ``geo_id`` to visual layer ``layer``
    (the stock Elements-panel Hide path, from Python: clone the
    geometry, set the layer extension, write the Geometry list back,
    solve). Returns True when the layer round-trips. Gui-only: the
    extension type lives in SketcherGui, which headless FreeCADCmd
    cannot load — returns False there (the headless core asserts
    exactly that; the GUI gate covers the real path)."""
    try:
        import SketcherGui as _SG
    except Exception:
        return False
    try:
        geos = list(sketch.Geometry)
        geo = geos[int(geo_id)]
        ext = _SG.ViewProviderSketchGeometryExtension()
        ext.VisualLayerId = int(layer)
        geo.setExtension(ext)
        geos[int(geo_id)] = geo
        sketch.Geometry = geos
    except Exception:
        return False
    try:
        sketch.solve()
    except Exception:
        pass
    try:
        return geometry_visual_layer(sketch, geo_id) == int(layer)
    except Exception:
        return False


def geometry_stable_id(sketch, geo_id):
    """The stable (element-map) id for positional geometry ``geo_id``,
    or the positional id when the map is unavailable. The restore map
    is keyed by this so a hide/show survives other geometry being
    added or deleted in between."""
    try:
        return int(sketch.getGeometryId(int(geo_id)))
    except Exception:
        return int(geo_id)


def category_geo_ids(sketch, category):
    """Positional geometry ids of one visibility category.

    Profile = regular non-construction curves; Points = regular
    GeomPoints; Construction = anything construction-flagged (any
    type — the flag wins over the type); Projected = [] (external
    geometry is not in ``sketch.Geometry`` and has no hide path)."""
    out = []
    try:
        geos = sketch.Geometry
    except Exception:
        return out
    for gid, geo in enumerate(geos):
        try:
            construction = bool(sketch.getConstruction(gid))
        except Exception:
            construction = False
        try:
            type_id = geo.TypeId
        except Exception:
            type_id = ""
        if category == "Construction":
            if construction:
                out.append(gid)
        elif category == "Profile":
            if not construction and type_id != "Part::GeomPoint":
                out.append(gid)
        elif category == "Points":
            if not construction and type_id == "Part::GeomPoint":
                out.append(gid)
    return out


def category_constraint_indices(sketch, category):
    """Constraint indices of one visibility category: Dimensions =
    dimensional constraints (driving or driven); Constraints = every
    other constraint."""
    try:
        all_dim = set(all_dimensional_constraint_indices(sketch))
    except Exception:
        all_dim = set()
    out = []
    try:
        n = len(sketch.Constraints)
    except Exception:
        return out
    for i in range(n):
        if category == "Dimensions":
            if i in all_dim:
                out.append(i)
        elif category == "Constraints":
            if i not in all_dim:
                out.append(i)
    return out


def sketch_category_visible(sketch, category):
    """True when the category is currently visible: no geometry of
    the category sits on the Hidden layer, or no constraint of the
    category sits in virtual space. Vacuously True for an empty
    category; Projected is always True (no hide path exists)."""
    if category in ("Profile", "Points", "Construction"):
        for gid in category_geo_ids(sketch, category):
            if geometry_visual_layer(sketch, gid) == _VIS_HIDDEN_LAYER:
                return False
        return True
    if category in ("Dimensions", "Constraints"):
        for i in category_constraint_indices(sketch, category):
            try:
                if sketch.getVirtualSpace(i):
                    return False
            except Exception:
                continue
        return True
    return True


def sketch_visibility_state(sketch):
    """{category: visible} for every visibility category."""
    return {cat: sketch_category_visible(sketch, cat)
            for cat in _VIS_CATEGORIES}


def set_sketch_category_visible(sketch, category, visible,
                                restore=None):
    """Hide or show one geometry category (Profile / Points /
    Construction) by moving its geometry to / from the Hidden layer.

    ``restore`` is the caller's dict {stable_geo_id: layer}, updated
    on hide (the layer each geometry came from) and consulted on
    show — a geometry the user deliberately put on the Discontinuous
    layer (1) comes back to layer 1, not to layer 0. Without a
    record the geometry returns to the Normal layer (0). Returns
    True when every move round-tripped (False headless — the layer
    move needs SketcherGui; see set_geometry_visual_layer)."""
    if category not in ("Profile", "Points", "Construction"):
        return False
    if restore is None:
        restore = {}
    ok = True
    for gid in category_geo_ids(sketch, category):
        layer = geometry_visual_layer(sketch, gid)
        if visible:
            if layer != _VIS_HIDDEN_LAYER:
                continue
            target = _VIS_NORMAL_LAYER
            try:
                target = int(restore.get(
                    geometry_stable_id(sketch, gid),
                    _VIS_NORMAL_LAYER))
            except Exception:
                target = _VIS_NORMAL_LAYER
        else:
            if layer == _VIS_HIDDEN_LAYER:
                continue
            try:
                restore[geometry_stable_id(sketch, gid)] = layer
            except Exception:
                pass
            target = _VIS_HIDDEN_LAYER
        if not set_geometry_visual_layer(sketch, gid, target):
            ok = False
    return ok


def set_constraint_category_visible(sketch, category, visible):
    """Hide or show one constraint category (Dimensions /
    Constraints) through the stock virtual-space mechanism. Returns
    True when every constraint's virtual-space flag reads back as
    set. Headless-safe (App-level API)."""
    if category not in ("Dimensions", "Constraints"):
        return False
    ok = True
    for i in category_constraint_indices(sketch, category):
        try:
            sketch.setVirtualSpace(i, not visible)
        except Exception:
            ok = False
            continue
        try:
            if bool(sketch.getVirtualSpace(i)) == bool(visible):
                ok = False
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return ok


# --- Slice / Look At (GUI only) -------------------------------------------

def slice_active():
    """True when a clipping plane is active in the active view."""
    if Gui is None:
        return False
    try:
        view = Gui.ActiveDocument.ActiveView
        if view is None:
            return False
        return bool(view.hasClippingPlane())
    except Exception:
        return False


def set_slice(sketch, on):
    """Modern Slice: cut away the solid above the sketch plane, the
    sketch itself staying visible.

    Stock path: ``View3DInventor.toggleClippingPlane`` (Python
    API) — the plane is the sketch plane (placement normal (0,0,-1),
    base at the sketch origin), so the kept half-space is z <= 0 in
    sketch-local coordinates. ``beforeEditing=False`` inserts the
    clip AFTER the editing root, so the sketch being edited is never
    clipped — only the solid is. Any pre-existing plane is removed
    first (toggle-on is a no-op when a plane already exists, so a
    stale manipulator plane would otherwise win). Probed 2026-12-08
    (probe3): pad-top pixels 8174 -> 0 with the slice on, the base
    sketch's face showing through instead, 8174 -> back on off.
    Returns True when the resulting state matches ``on``.
    """
    if Gui is None:
        return False
    try:
        view = Gui.ActiveDocument.ActiveView
        if view is None:
            return False
        if view.hasClippingPlane():
            view.toggleClippingPlane(0, False, True, App.Placement())
        if not on:
            return not view.hasClippingPlane()
        pla = App.Placement()
        try:
            if sketch is not None:
                pla = sketch.Placement
        except Exception:
            pass
        view.toggleClippingPlane(1, False, True, pla)
        return bool(view.hasClippingPlane())
    except Exception:
        return False



# ---------------------------------------------------------------------------
# S2 dimension engine (headless-safe): kinds, specs, apply/edit, anchors,
# drag values. The GUI (overlay, Dimension tool, double-click editor)
# calls these; nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

import math as _math


def parse_dimension_value(text):
    """float millimetres from typed text, or None when unparsable.

    Accepts bare numbers ("50.8"), numbers with a unit ("50.8 mm",
    "2 in"), and angles ("45 deg"). ``App.Units.Quantity`` does the
    parsing; a bare number is millimetres. Negative and zero are
    rejected (a dimension value must be positive).
    """
    if text is None:
        return None
    try:
        txt = str(text).strip()
    except Exception:
        return None
    if not txt:
        return None
    try:
        qty = App.Units.Quantity(txt)
    except Exception:
        return None
    try:
        value = float(qty.Value)
    except Exception:
        return None
    if not _math.isfinite(value) or value <= 0.0:
        return None
    return value


def _parse_signed_value(text):
    """float from typed text, sign and zero allowed (S12 dx/dy: a
    displacement is signed, unlike a dimension value — the stock
    dimension parser rejects zero and negatives)."""
    if text is None:
        return None
    try:
        txt = str(text).strip()
    except Exception:
        return None
    if not txt:
        return None
    try:
        qty = App.Units.Quantity(txt)
    except Exception:
        return None
    try:
        value = float(qty.Value)
    except Exception:
        return None
    if not _math.isfinite(value):
        return None
    return value


def parse_angle_value(text):
    """float degrees from typed text, or None. Accepts "45", "45 deg"."""
    if text is None:
        return None
    try:
        txt = str(text).strip()
    except Exception:
        return None
    if not txt:
        return None
    try:
        qty = App.Units.Quantity(txt)
    except Exception:
        return None
    try:
        value = float(qty.Value)
    except Exception:
        return None
    if not _math.isfinite(value) or value <= 0.0 or value >= 360.0:
        return None
    return value


def format_dimension_value(value, unit="mm"):
    """Display text for a dimension value: 4 decimals, as Modern shows."""
    try:
        if unit == "text":
            # S5 Text tool: the field holds raw text, not a number.
            return str(value)
        if unit == "deg":
            return "%.2f deg" % float(value)
        if unit in ("count", "factor"):
            # S12: counts and scale factors are plain numbers,
            # not millimetres.
            return "%g" % float(value)
        return "%.4f mm" % float(value)
    except Exception:
        return str(value)


# A dimension spec: {"kind", "refs", "unit"} where refs is a list of
# (geo_id, pos_id) with pos_id 0 for "the whole geometry".
# kinds: distance (length / point-point / point-line), diameter,
# radius, angle, distance_x, distance_y.
def dimension_spec_for_edge(sketch, geo_id):
    """Spec for a whole-edge pick, or None for an undimensionable type."""
    try:
        geo = sketch.Geometry[geo_id]
    except Exception:
        return None
    try:
        type_id = geo.TypeId
    except Exception:
        return None
    if type_id == "Part::GeomLineSegment":
        return {"kind": "distance", "refs": [(geo_id, 1), (geo_id, 2)],
                "unit": "mm", "label": "Length"}
    if type_id == "Part::GeomCircle":
        return {"kind": "diameter", "refs": [(geo_id, 0)],
                "unit": "mm", "label": "Diameter"}
    if type_id == "Part::GeomArcOfCircle":
        return {"kind": "radius", "refs": [(geo_id, 0)],
                "unit": "mm", "label": "Radius"}
    return None


def dimension_spec_for_point(sketch, geo_id, pos_id):
    """Spec for a vertex pick: distance from the sketch origin."""
    try:
        sketch.getPoint(geo_id, pos_id)
    except Exception:
        return None
    return {"kind": "distance", "refs": [(geo_id, pos_id), (-1, 1)],
            "unit": "mm", "label": "Distance from origin"}


def _point_of_ref(sketch, ref):
    """App.Vector for a (geo_id, pos_id) ref, or None."""
    try:
        return sketch.getPoint(ref[0], ref[1])
    except Exception:
        return None


def _geo_type(sketch, geo_id):
    try:
        return sketch.Geometry[geo_id].TypeId
    except Exception:
        return None


def dimension_spec_for_pair(sketch, spec_a, spec_b):
    """Combined spec for a second pick, or None when the pair is invalid.

    Two points -> distance between them; two lines -> angle between
    them; a point + a line -> point-to-line distance. Anything else
    (circle/arc pairs, point + circle, ...) is None: the tool stays
    in pick mode and says so.
    """
    if spec_a is None or spec_b is None:
        return None
    def _point_ref(spec):
        """The real point ref of a point spec, or None."""
        try:
            refs = spec["refs"]
        except Exception:
            return None
        if spec.get("kind") != "distance" or len(refs) != 2:
            return None
        real = [r for r in refs if r != (-1, 1)]
        if len(real) == 1:
            return real[0]
        return None

    def _line_geo(spec):
        """The geo id of a line-length spec, or None."""
        try:
            refs = spec["refs"]
        except Exception:
            return None
        if (spec.get("kind") == "distance" and len(refs) == 2
                and refs[0][0] == refs[1][0]
                and refs[0][1] == 1 and refs[1][1] == 2
                and _geo_type(sketch, refs[0][0])
                == "Part::GeomLineSegment"):
            return refs[0][0]
        return None

    pa = _point_ref(spec_a)
    pb = _point_ref(spec_b)
    if pa is not None and pb is not None:
        if pa == pb:
            return None
        return {"kind": "distance", "refs": [pa, pb],
                "unit": "mm", "label": "Distance"}
    ga = _line_geo(spec_a)
    gb = _line_geo(spec_b)
    if ga is not None and gb is not None:
        if ga == gb:
            return None
        return {"kind": "angle", "refs": [(ga, 0), (gb, 0)],
                "unit": "deg", "label": "Angle"}
    for point_ref, line_geo in ((pa, gb), (pb, ga)):
        if point_ref is not None and line_geo is not None:
            return {"kind": "distance",
                    "refs": [(line_geo, 0), point_ref],
                    "unit": "mm", "label": "Distance"}
    return None


def spec_measured_value(sketch, spec):
    """(value, unit) the spec measures on the current geometry."""
    if spec is None:
        return (None, "mm")
    kind = spec.get("kind")
    refs = spec.get("refs") or []
    unit = spec.get("unit", "mm")
    try:
        if kind in ("distance_x", "distance_y"):
            # S9: signed second-minus-first (per the S0 corpus note).
            # The distance branch never handled these kinds, so a
            # DistanceX/Y spec measured None.
            pa = _point_of_ref(sketch, refs[0])
            pb = _point_of_ref(sketch, refs[1])
            if pa is None or pb is None:
                return (None, unit)
            if kind == "distance_x":
                return (float(pb.x - pa.x), unit)
            return (float(pb.y - pa.y), unit)
        if kind == "distance":
            if len(refs) == 2 and refs[0][1] == 0:
                # Point-to-line: refs are [(line_geo, 0), (pt_geo, pos)].
                line = sketch.Geometry[refs[0][0]]
                pt = _point_of_ref(sketch, refs[1])
                if pt is None:
                    return (None, unit)
                try:
                    dist = line.distanceToPoint(pt)
                except Exception:
                    # Fallback: perpendicular distance by hand.
                    a = line.StartPoint
                    b = line.EndPoint
                    ab = b.sub(a)
                    dist = abs(ab.cross(pt.sub(a)).z) / ab.Length
                return (float(dist), unit)
            pa = _point_of_ref(sketch, refs[0])
            pb = _point_of_ref(sketch, refs[1])
            if pa is None or pb is None:
                return (None, unit)
            return (float((pb.sub(pa)).Length), unit)
        if kind == "diameter":
            return (float(sketch.Geometry[refs[0][0]].Radius) * 2.0, unit)
        if kind == "radius":
            return (float(sketch.Geometry[refs[0][0]].Radius), unit)
        if kind == "angle":
            ga = sketch.Geometry[refs[0][0]]
            gb = sketch.Geometry[refs[1][0]]
            da = ga.EndPoint.sub(ga.StartPoint)
            db = gb.EndPoint.sub(gb.StartPoint)
            cosv = da.dot(db) / (da.Length * db.Length)
            cosv = max(-1.0, min(1.0, cosv))
            return (_math.degrees(_math.acos(cosv)), unit)
    except Exception:
        return (None, unit)
    return (None, unit)


def _constraint_for_spec(spec, value):
    """Sketcher.Constraint for the spec + value, or None."""
    try:
        import Sketcher
    except Exception:
        return None
    kind = spec.get("kind")
    refs = spec.get("refs") or []
    try:
        if kind == "distance":
            if len(refs) == 2 and refs[0][1] == 0:
                # Point-to-line.
                return Sketcher.Constraint(
                    "Distance", refs[0][0], refs[1][0], refs[1][1],
                    float(value))
            return Sketcher.Constraint(
                "Distance", refs[0][0], refs[0][1],
                refs[1][0], refs[1][1], float(value))
        if kind == "diameter":
            return Sketcher.Constraint(
                "Diameter", refs[0][0], float(value))
        if kind == "radius":
            return Sketcher.Constraint(
                "Radius", refs[0][0], float(value))
        if kind == "angle":
            return Sketcher.Constraint(
                "Angle", refs[0][0], refs[1][0],
                _math.radians(float(value)))
        if kind == "distance_x":
            return Sketcher.Constraint(
                "DistanceX", refs[0][0], refs[0][1],
                refs[1][0], refs[1][1], float(value))
        if kind == "distance_y":
            return Sketcher.Constraint(
                "DistanceY", refs[0][0], refs[0][1],
                refs[1][0], refs[1][1], float(value))
    except Exception:
        return None
    return None


def apply_dimension(sketch, spec, value):
    """Add the driving constraint for the spec + value; returns its index.

    Raises on failure (bad spec, conflicting/redundant constraint).
    The caller owns the transaction; the geometry re-solves at once —
    a placed dimension drives the geometry immediately.
    """
    con = _constraint_for_spec(spec, value)
    if con is None:
        raise ValueError("no constraint for spec %r" % (spec,))
    idx = sketch.addConstraint(con)
    if idx is None or idx < 0:
        raise ValueError("addConstraint refused spec %r" % (spec,))
    sketch.solve()
    return int(idx)


def edit_dimension(sketch, index, value):
    """Set a placed datum to ``value`` (mm, or degrees for an angle).

    Returns the datum's new value. Live-reshapes dependents: the
    solve runs at once.

    Raises on a driven (reference) dimension: stock ``setDatum`` on
    a driven constraint is a silent no-op (the datum is the measured
    value, probe 2026-12-07), so the clone must not pretend to edit
    it — make it driving first (see ``set_dimension_driving``).
    """
    try:
        ctype = sketch.Constraints[index].Type
    except Exception:
        raise ValueError("no constraint %r" % (index,))
    try:
        if not dimension_is_driving(sketch, index):
            raise ValueError(
                "constraint %d is a driven (reference) dimension — "
                "make it driving before editing its value" % index)
    except ValueError:
        raise
    except Exception:
        pass
    if ctype == "Angle":
        qty = App.Units.Quantity("%s deg" % float(value))
    else:
        qty = App.Units.Quantity("%s mm" % float(value))
    sketch.setDatum(index, qty)
    sketch.solve()
    return dimension_current_value(sketch, index)


def dimension_current_value(sketch, index):
    """(value, unit) of a placed dimensional constraint."""
    try:
        con = sketch.Constraints[index]
    except Exception:
        return (None, "mm")
    try:
        datum = sketch.getDatum(index)
    except Exception:
        return (None, "mm")
    try:
        if con.Type == "Angle":
            return (float(datum.Value), "deg")
        return (float(datum.Value), "mm")
    except Exception:
        return (None, "mm")


def dimensional_constraint_indices(sketch):
    """Indices of the driving dimensional constraints (the datum set).

    S9 fix: this used to read ``con.isDriving`` — which does not
    exist on a ``Sketcher.Constraint`` (probe 2026-12-07: the
    attribute access raises), so ``getattr(..., True)`` returned True
    for every constraint and driven dimensions were listed as
    driving. The driving state lives on the sketch
    (``sketch.getDriving(i)``), not on the constraint object.
    """
    out = []
    try:
        for i, con in enumerate(sketch.Constraints):
            try:
                if con.Type in ("Distance", "DistanceX", "DistanceY",
                                "Diameter", "Radius", "Angle"):
                    if dimension_is_driving(sketch, i):
                        out.append(i)
            except Exception:
                continue
    except Exception:
        pass
    return out


def all_dimensional_constraint_indices(sketch):
    """Indices of every dimensional constraint, driving or driven."""
    out = []
    try:
        for i, con in enumerate(sketch.Constraints):
            try:
                if con.Type in ("Distance", "DistanceX", "DistanceY",
                                "Diameter", "Radius", "Angle"):
                    out.append(i)
            except Exception:
                continue
    except Exception:
        pass
    return out


def dimension_is_driving(sketch, index):
    """True when the dimensional constraint is driving, False when
    it is a driven (reference) dimension. Raises ValueError on a bad
    index."""
    try:
        return bool(sketch.getDriving(int(index)))
    except Exception:
        raise ValueError("no constraint %r" % (index,))


# ---------------------------------------------------------------------------
# S9 driving/driven + over-constrain (headless-safe).
#
# Stock solver status, from src/Mod/Sketcher/App/SketchAnalysis.h
# (enum SketchSolveStatus): Success 0, SolverError -1,
# RedundantConstraints -2, ConflictingConstraints -3, Overconstrained
# -4, MalformedConstraints -5, InvalidGeometry -6. Two probes shape
# this section (2026-12-07, stock 26.3, FreeCADCmd):
# - ``addConstraint`` does NOT raise for a redundant or conflicting
#   dimension — it returns the index and the failure surfaces in
#   ``solve()``'s return code plus ``RedundantConstraints`` /
#   ``ConflictingConstraints``. (``apply_dimension``'s old docstring
#   claimed it raises; it does not.)
# - ``RedundantConstraints`` / ``ConflictingConstraints`` are
#   1-based: a redundant constraint at index 5 is listed as 6, a
#   conflicting pair at indices 4,5 as [5, 6]. Map with -1.
# - ``setDriving(idx, False)`` clears a redundancy (solve back to 0)
#   and a driven datum reads the MEASURED value (``getDatum`` returns
#   the geometry's value, not the typed one); ``setDatum`` on a driven
#   constraint is a silent no-op. ``setDriving(idx, True)`` never
#   raises when another dimension already drives — the failure
#   surfaces as solve rc -2/-3/-4 afterwards, so the toggle must
#   check and revert.
# - Overconstrained (-4) is DoF < 0: more constraints than parameters
#   where the extra ones are not redundant (e.g. 60 mm against a
#   driving 50 mm) — it names NO conflicting constraints, so the
#   message falls back to the ref-overlap scan.
# ---------------------------------------------------------------------------

_SOLVE_OK = 0
_SOLVE_ERROR = -1
_SOLVE_REDUNDANT = -2
_SOLVE_CONFLICTING = -3
_SOLVE_OVERCONSTRAINED = -4
_SOLVE_MALFORMED = -5
_SOLVE_INVALID_GEOMETRY = -6

_DIMENSIONAL_TYPES = ("Distance", "DistanceX", "DistanceY",
                      "Diameter", "Radius", "Angle")


def solver_state(sketch):
    """(rc, redundant, conflicting) after a solve.

    ``redundant`` / ``conflicting`` are 0-based constraint indices
    (the stock lists are 1-based; out-of-range entries are dropped).
    """
    try:
        rc = int(sketch.solve())
    except Exception:
        rc = _SOLVE_ERROR
    red = set()
    conf = set()
    try:
        for cid in sketch.RedundantConstraints:
            i = int(cid) - 1
            if 0 <= i < len(sketch.Constraints):
                red.add(i)
    except Exception:
        pass
    try:
        for cid in sketch.ConflictingConstraints:
            i = int(cid) - 1
            if 0 <= i < len(sketch.Constraints):
                conf.add(i)
    except Exception:
        pass
    return (rc, red, conf)


def check_dimension_overconstrains(sketch, spec, value):
    """Would adding this dimension (driving) over-constrain the sketch?

    Tentatively adds the constraint, solves, and deletes it again —
    the sketch is left exactly as found (same constraint count,
    same solve state). Returns a verdict dict:

    - ``{"verdict": "ok", "measured": (value, unit)}`` — safe to add
      driving.
    - ``{"verdict": "redundant" | "conflicting" | "overconstrained"
      | "solver-error", "measured": ..., "other": [indices]}`` — the
      dimension would over-constrain. ``measured`` is what the
      geometry measures now (what a driven dimension would show);
      ``other`` names the existing constraints the solver implicates
      (0-based, the new one excluded; empty when the solver names
      nobody, which the -4 state sometimes does).

    Attribution is by DELTA: only redundant/conflicting entries that
    appear because of this constraint count. A sketch that is
    already redundant before the check does not make every new
    dimension "over-constraining" — the new constraint is judged on
    what it adds.
    """
    con = _constraint_for_spec(spec, value)
    if con is None:
        raise ValueError("no constraint for spec %r" % (spec,))
    measured, unit = spec_measured_value(sketch, spec)
    before_rc, before_red, before_conf = solver_state(sketch)
    before_count = len(sketch.Constraints)
    idx = sketch.addConstraint(con)
    if idx is None or idx < 0:
        raise ValueError("addConstraint refused spec %r" % (spec,))
    idx = int(idx)
    after_rc, after_red, after_conf = solver_state(sketch)
    new_red = after_red - before_red
    new_conf = after_conf - before_conf
    caused = (idx in new_red) or (idx in new_conf) \
        or (after_rc in (_SOLVE_REDUNDANT, _SOLVE_CONFLICTING,
                         _SOLVE_OVERCONSTRAINED)
            and (new_red or new_conf or before_rc == _SOLVE_OK))
    # The add+delete leaves the sketch as found; the caller owns the
    # transaction (or none — a scratch doc is fine).
    try:
        sketch.delConstraint(idx)
    except Exception:
        pass
    try:
        sketch.solve()
    except Exception:
        pass
    if len(sketch.Constraints) != before_count:
        raise ValueError("over-constrain check left the sketch changed")
    if not caused:
        return {"verdict": "ok", "measured": (measured, unit),
                "other": []}
    # The verdict follows the solver's own status (-2 redundant, -3
    # conflicting, -4 overconstrained); ``other`` names the existing
    # constraints the solver implicates, the new one excluded. Note
    # -4 CAN name a conflicting pair (probe 2026-12-07: conf={4, 6}
    # for the 60-vs-50 DistanceX) — the earlier "empty lists" reading
    # came from a probe that only printed the redundant list.
    other = sorted((new_conf | new_red) - {idx})
    if after_rc == _SOLVE_REDUNDANT:
        verdict = "redundant"
    elif after_rc == _SOLVE_CONFLICTING:
        verdict = "conflicting"
    elif after_rc == _SOLVE_OVERCONSTRAINED:
        verdict = "overconstrained"
    else:
        verdict = "solver-error"
    return {"verdict": verdict, "measured": (measured, unit),
            "other": other}


def apply_dimension_driven(sketch, spec, value):
    """Add the constraint as a DRIVEN (reference) dimension.

    Returns its index. The datum shows the measured value after the
    solve — the typed value does not drive the geometry (probe
    2026-12-07: a driven DistanceX typed 60 reads back 50.0, the
    geometry's value). The caller owns the transaction.
    """
    con = _constraint_for_spec(spec, value)
    if con is None:
        raise ValueError("no constraint for spec %r" % (spec,))
    idx = sketch.addConstraint(con)
    if idx is None or idx < 0:
        raise ValueError("addConstraint refused spec %r" % (spec,))
    idx = int(idx)
    try:
        sketch.setDriving(idx, False)
    except Exception:
        try:
            sketch.delConstraint(idx)
        except Exception:
            pass
        raise
    sketch.solve()
    return idx


def _dimension_ref_geos(sketch, index):
    """Geo ids a dimensional constraint touches (First/Second)."""
    try:
        con = sketch.Constraints[index]
    except Exception:
        return set()
    out = set()
    try:
        for g in (con.First, con.Second):
            if g is not None and int(g) >= 0:
                out.add(int(g))
    except Exception:
        pass
    return out


def _driving_dimension_conflicts(sketch, index):
    """Driving dimensional constraints sharing geometry with ``index``.

    The "other dimension already drives this" candidates for the
    toggle error: stock's over-constrained state (-4) names no
    conflicting constraints, so the message falls back to this
    ref-overlap scan. Sorted 0-based indices, ``index`` excluded.
    """
    try:
        geos = _dimension_ref_geos(sketch, index)
    except Exception:
        return []
    out = []
    try:
        for i in dimensional_constraint_indices(sketch):
            if i == index:
                continue
            try:
                if _dimension_ref_geos(sketch, i) & geos:
                    out.append(i)
            except Exception:
                continue
    except Exception:
        pass
    return sorted(out)


def _describe_constraint(sketch, index):
    """Short text for a constraint, for messages ("#5 DistanceX
    50.0000 mm")."""
    try:
        con = sketch.Constraints[index]
    except Exception:
        return "#%d" % (index + 1)
    try:
        value, unit = dimension_current_value(sketch, index)
        if value is None:
            return "#%d %s" % (index + 1, con.Type)
        return "#%d %s %s" % (index + 1, con.Type,
                              format_dimension_value(value, unit))
    except Exception:
        return "#%d %s" % (index + 1, con.Type)


def set_dimension_driving(sketch, index, driving):
    """Set a dimensional constraint driving (True) or driven (False).

    Returns ``(ok, error)``. Driving -> driven always succeeds.
    Driven -> driving follows Lars's rule: if another dimension
    already drives that DoF, the toggle is reverted and the error
    names the other constraint — the dimension stays driven
    (reference). ``setDriving`` itself never raises for this (probe
    2026-12-07), so the check is the post-toggle solve state.
    """
    try:
        index = int(index)
        con = sketch.Constraints[index]
    except Exception:
        return (False, "no dimension %r" % (index,))
    if con.Type not in _DIMENSIONAL_TYPES:
        return (False, "#%d is a %s constraint, not a dimension"
                % (index + 1, con.Type))
    try:
        current = dimension_is_driving(sketch, index)
    except Exception:
        return (False, "no dimension %r" % (index,))
    if bool(driving) == current:
        return (True, None)
    if not driving:
        try:
            sketch.setDriving(index, False)
            sketch.solve()
        except Exception as exc:
            return (False, "could not make #%d driven (%s)"
                    % (index + 1, exc))
        return (True, None)
    # Driven -> driving: attempt, then check the solve state.
    before_rc, before_red, before_conf = solver_state(sketch)
    try:
        sketch.setDriving(index, True)
    except Exception as exc:
        return (False, "could not make #%d driving (%s)"
                % (index + 1, exc))
    after_rc, after_red, after_conf = solver_state(sketch)
    new_red = after_red - before_red
    new_conf = after_conf - before_conf
    bad = (index in new_red) or (index in new_conf) \
        or (after_rc in (_SOLVE_REDUNDANT, _SOLVE_CONFLICTING,
                         _SOLVE_OVERCONSTRAINED)
            and (new_red or new_conf or before_rc == _SOLVE_OK))
    if not bad:
        return (True, None)
    try:
        sketch.setDriving(index, False)
        sketch.solve()
    except Exception:
        pass
    others = _driving_dimension_conflicts(sketch, index)
    if others:
        names = ", ".join(_describe_constraint(sketch, o)
                          for o in others)
        return (False,
                "Another dimension already drives this (%s) — "
                "constraint #%d stays driven (reference)."
                % (names, index + 1))
    return (False,
            "Another dimension already drives this — constraint #%d "
            "stays driven (reference)." % (index + 1))


def toggle_dimension_driving(sketch, index):
    """Flip a dimension's driving state. Returns
    ``(new_driving, error)`` — ``new_driving`` is None on failure."""
    try:
        con = sketch.Constraints[int(index)]
    except Exception:
        return (None, "no dimension %r" % (index,))
    if con.Type not in _DIMENSIONAL_TYPES:
        return (None, "#%d is a %s constraint, not a dimension"
                % (int(index) + 1, con.Type))
    try:
        current = dimension_is_driving(sketch, index)
    except Exception:
        return (None, "no dimension %r" % (index,))
    ok, error = set_dimension_driving(sketch, index, not current)
    if not ok:
        return (None, error)
    return (not current, None)


# --- SK-H1: one-click sketch-health cleanup (Neal, 2026-12-09) -----------
#
# Neal, hands-on testing, hit the Sketcher's hidden rules: a sketch
# with 12 redundant constraints renders ALL geometry orange (the
# stock invalid colour), he deleted a random constraint and the
# sketch went under-constrained, and Validate Sketch was greyed out.
# This section is the one-click fix: remove only what the solver
# itself reports as extra, say what was removed and why in plain
# words, and read the solver state back in plain words instead of a
# colour code.
#
# The stock solver already knows which constraints are extra:
# SketchObject.autoRemoveRedundants() deletes exactly
# getLastRedundant() (C++, SketchObjectConstraints.cpp). The cleanup
# wires that call into the UI; it invents no removal algorithm. One
# call does not remove everything (the redundant list is a pivot
# choice — 6 extras needed 3 passes in the scoping probes), so the
# cleanup is a bounded loop. Deleting an extra can never add DoF;
# deleting a load-bearing one adds exactly +1 — DoF is the invariant,
# checked every pass. Conflicting sketches are refused out loud (the
# stock call silently no-ops on them); partials are never deleted,
# only listed.
#
# Layering: Gui Python only. The stock autoRemoveRedundants is
# CALLED, not reimplemented — a call into the existing Sketcher App
# Python API (the same call the existing solver_state helper makes),
# not a new dependency.

_SK_H1_MAX_PASSES = 10
_SK_H1_UNUSED_REF = -2000  # Sketcher's "no geometry" sentinel for refs
_SKETCH_HEALTH_PARAM_KEY = _Registry.toggle("sketch_health")["param"]


def sketch_health_enabled():
    """Whether the SK-H1 Sketch health section is on (D8 switch).

    User parameter BaseApp/Preferences/Mod/ModernDisplay,
    key SketchHealthEnabled, default True. Never raises.
    """
    try:
        grp = App.ParamGet(S8B_PARAM_GROUP)
        return bool(grp.GetBool(_SKETCH_HEALTH_PARAM_KEY, True))
    except Exception:
        return True


def set_sketch_health_enabled(enabled):
    """Write the SK-H1 D8 switch (flushed). Returns the new value."""
    try:
        grp = App.ParamGet(S8B_PARAM_GROUP)
        grp.SetBool(_SKETCH_HEALTH_PARAM_KEY, bool(enabled))
        try:
            App.saveParameter()
        except Exception:
            pass
        return sketch_health_enabled()
    except Exception:
        return True


def sketch_health_state(sketch, solve=True):
    """Solver state for the health readout (never raises).

    Returns {"rc", "dof", "redundant", "conflicting", "partial",
    "malformed", "fully_constrained", "n_constraints"} — the
    redundant/conflicting/partial/malformed lists are 1-based
    constraint indices, as the stock properties report them.
    ``solve=False`` skips the solve() call (the caller just solved).
    """
    state = {"rc": _SOLVE_ERROR, "dof": None, "redundant": [],
             "conflicting": [], "partial": [], "malformed": [],
             "fully_constrained": False, "n_constraints": 0}
    if sketch is None:
        return state
    if solve:
        try:
            state["rc"] = int(sketch.solve())
        except Exception:
            state["rc"] = _SOLVE_ERROR
    try:
        state["dof"] = int(sketch.DoF)
    except Exception:
        pass
    try:
        state["fully_constrained"] = bool(sketch.FullyConstrained)
    except Exception:
        pass
    try:
        state["n_constraints"] = len(sketch.Constraints)
    except Exception:
        pass
    for key, prop in (("redundant", "RedundantConstraints"),
                      ("conflicting", "ConflictingConstraints"),
                      ("partial", "PartiallyRedundantConstraints"),
                      ("malformed", "MalformedConstraints")):
        try:
            state[key] = [int(c) for c in getattr(sketch, prop)]
        except Exception:
            pass
    if not solve:
        # No fresh solve: derive rc from the lists the caller's
        # solve just refreshed (the codes mirror the lists).
        if state["conflicting"]:
            state["rc"] = _SOLVE_CONFLICTING
        elif state["malformed"]:
            state["rc"] = _SOLVE_MALFORMED
        elif state["redundant"]:
            state["rc"] = _SOLVE_REDUNDANT
        else:
            state["rc"] = _SOLVE_OK
    return state


def _conflict_pair(sketch, conf):
    """(1-based index, 1-based index) of the disagreeing pair, or None.

    Two dimensional constraints with identical refs but different
    values are the pair that actually disagrees. The solver's
    conflict list can blame nearly everything for one bad dimension
    (a broad list on an under-constrained sketch), so the pair is
    found by content, not by position in the list.
    """
    try:
        cons = sketch.Constraints
    except Exception:
        return None
    seen = {}
    for idx in conf:
        try:
            con = cons[int(idx) - 1]
        except Exception:
            continue
        if str(con.Type) not in _DIMENSIONAL_TYPES:
            continue
        key = (str(con.Type), int(con.First), int(con.FirstPos),
               int(con.Second), int(con.SecondPos),
               int(con.Third), int(con.ThirdPos))
        try:
            value = float(con.Value)
        except Exception:
            continue
        if key in seen:
            prev_idx, prev_value = seen[key]
            if abs(value - prev_value) > 1e-9:
                return (prev_idx, int(idx))
        else:
            seen[key] = (int(idx), value)
    return None


def cleanup_refusal(sketch, state=None):
    """Refusal text for a sketch the cleanup must not touch, or None.

    Conflicts, malformed constraints and solver errors refuse out
    loud — the stock autoRemoveRedundants silently no-ops on a
    conflicting sketch, which would look like success. The conflict
    refusal names the disagreeing pair by content (the solver's
    conflict list blames nearly everything for one bad dimension,
    so the whole list is never dumped).
    """
    if state is None:
        state = sketch_health_state(sketch)
    rc = state.get("rc")
    try:
        conf = list(state.get("conflicting") or [])
    except Exception:
        conf = []
    try:
        malformed = list(state.get("malformed") or [])
    except Exception:
        malformed = []
    if conf or rc in (_SOLVE_CONFLICTING, _SOLVE_OVERCONSTRAINED):
        pair_idx = _conflict_pair(sketch, conf)
        if pair_idx is not None:
            a, b = pair_idx
        elif len(conf) >= 2:
            a, b = conf[0], conf[1]
        elif len(conf) == 1:
            a, b = conf[0], None
        else:
            a, b = None, None
        if a is not None and b is not None:
            pair = "%s and %s" % (
                _describe_constraint(sketch, a - 1),
                _describe_constraint(sketch, b - 1))
        elif a is not None:
            pair = "%s" % _describe_constraint(sketch, a - 1)
        else:
            pair = "two dimensions"
        return ("I can't clean this up — %s disagree. Fix one of "
                "those first. Close the sketch, select it, then "
                "Sketch → Validate sketch to find the gap." % pair)
    if malformed or rc == _SOLVE_MALFORMED:
        return ("I can't clean this up — a constraint is broken (it "
                "points at geometry that isn't there any more). "
                "Delete it by hand.")
    if rc in (_SOLVE_ERROR, _SOLVE_INVALID_GEOMETRY):
        if rc == _SOLVE_INVALID_GEOMETRY:
            why = "the sketch has invalid geometry"
        else:
            why = "the solver reported an error"
        return "I can't clean this up — %s." % why
    return None


def _short_refusal_reason(sketch, state):
    """Short button reason for a refusal ("Can't clean up — ...")."""
    try:
        conf = list(state.get("conflicting") or [])
    except Exception:
        conf = []
    try:
        malformed = list(state.get("malformed") or [])
    except Exception:
        malformed = []
    rc = state.get("rc")
    if conf or rc in (_SOLVE_CONFLICTING, _SOLVE_OVERCONSTRAINED):
        return "Can't clean up — 2 dimensions disagree."
    if malformed or rc == _SOLVE_MALFORMED:
        return "Can't clean up — a constraint is broken."
    return "Can't clean up — the solver failed."


def _constraint_record(sketch, index):
    """Constructor record for the constraint at 0-based ``index``.

    The tuple the per-row Undo rebuilds from (Type, First, FirstPos,
    Second, SecondPos, Third, ThirdPos, Value, Driving) plus the
    saved Constraint object (the fallback re-add) and the plain-words
    description. Value is recorded only for dimensional types —
    Constraint.Value reads 0.0 even for a Horizontal, which would
    poison the rebuild. The record is a plain dict (log-safe).
    """
    con = sketch.Constraints[int(index)]
    if con.Type in _DIMENSIONAL_TYPES:
        try:
            value = float(con.Value)
        except Exception:
            value = None
    else:
        value = None
    try:
        driving = bool(con.Driving)
    except Exception:
        driving = True
    return {"type": str(con.Type), "first": int(con.First),
            "first_pos": int(con.FirstPos), "second": int(con.Second),
            "second_pos": int(con.SecondPos), "third": int(con.Third),
            "third_pos": int(con.ThirdPos), "value": value,
            "driving": driving,
            "description": _describe_constraint(sketch, int(index)),
            "saved": con}


def _constraint_args_from_record(record):
    """Sketcher.Constraint positional args for a recorded constraint.

    Probed on the 26.3 binary for every stock type (SK-H1 re-add
    probes v1–v3): the unused-ref sentinel is -2000, not -1 —
    external geometry refs (-1 X axis, -2 Y axis) are real refs.
    Third != -2000 takes the 7-arg form (Symmetric); a point first
    + whole second takes the 4-arg form (PointOnObject); a whole
    first + point second takes the 5-arg form (point-to-line
    Distance).
    """
    t = record["type"]
    f = record["first"]
    fp = record["first_pos"]
    s = record["second"]
    sp = record["second_pos"]
    th = record["third"]
    tp = record["third_pos"]
    v = record.get("value")
    if th != _SK_H1_UNUSED_REF:
        return (t, f, fp, s, sp, th, tp)
    if s != _SK_H1_UNUSED_REF:
        if fp != 0 and sp != 0:
            if v is not None:
                return (t, f, fp, s, sp, v)
            return (t, f, fp, s, sp)
        if fp != 0 and sp == 0:
            return (t, f, fp, s)
        if fp == 0 and sp != 0:
            if v is not None:
                return (t, f, s, sp, v)
            return (t, f, s, sp)
        if v is not None:
            return (t, f, s, v)
        return (t, f, s)
    if v is not None:
        return (t, f, v)
    return (t, f)


def _constraint_record_matches(sketch, index, record):
    """True when the constraint at 0-based ``index`` is the recorded one.

    Field-by-field (value to 1e-9); the rebuild is verified against
    the record, never trusted on construction alone (D6).
    """
    try:
        con = sketch.Constraints[int(index)]
    except Exception:
        return False
    try:
        if str(con.Type) != record["type"]:
            return False
        if int(con.First) != record["first"]:
            return False
        if int(con.FirstPos) != record["first_pos"]:
            return False
        if int(con.Second) != record["second"]:
            return False
        if int(con.SecondPos) != record["second_pos"]:
            return False
        if int(con.Third) != record["third"]:
            return False
        if int(con.ThirdPos) != record["third_pos"]:
            return False
        if record.get("value") is not None:
            if abs(float(con.Value) - float(record["value"])) > 1e-9:
                return False
        return True
    except Exception:
        return False


def _readd_constraint(sketch, record):
    """Re-add a recorded constraint. Returns (new 0-based index,
    method) or (None, None).

    Method "tuple" first: rebuild from the recorded constructor
    tuple, then set Driving when the record is non-driving
    (Constraint.Driving is read-only — setDriving after add).
    Method "saved-object" second: re-add the saved Constraint
    object itself. Both paths verify the rebuilt constraint
    field-by-field against the record (and the Driving flag); a
    mismatch is deleted again and the next path is tried — a wrong
    constraint is never left behind (D6, never-guess).
    """
    def _try_add(con):
        idx = int(sketch.addConstraint(con))
        if not record.get("driving", True):
            try:
                sketch.setDriving(idx, False)
            except Exception:
                pass
        try:
            driving_ok = (bool(sketch.Constraints[idx].Driving)
                          == bool(record.get("driving", True)))
        except Exception:
            driving_ok = False
        if driving_ok and _constraint_record_matches(sketch, idx, record):
            return idx
        try:
            sketch.delConstraint(idx)
        except Exception:
            pass
        return None

    try:
        import Sketcher
    except Exception:
        return (None, None)
    try:
        idx = _try_add(
            Sketcher.Constraint(*_constraint_args_from_record(record)))
        if idx is not None:
            return (idx, "tuple")
    except Exception:
        pass
    try:
        saved = record.get("saved")
        if saved is not None:
            idx = _try_add(saved)
            if idx is not None:
                return (idx, "saved-object")
    except Exception:
        pass
    return (None, None)


def _find_cleanup_twin(sketch, record):
    """(1-based index, description) of a KEPT driving twin, or None.

    A twin is a constraint in the sketch NOW with identical
    (Type, First, FirstPos, Second, SecondPos, Third, ThirdPos,
    value) that is driving — only a driving twin actually holds
    the size. The twin must exist in the final sketch: a twin that
    was itself removed in a later pass cannot be named as still
    holding the size (that is why the search runs after the loop,
    not per pass).
    """
    try:
        cons = sketch.Constraints
    except Exception:
        return None
    for idx, con in enumerate(cons):
        try:
            if str(con.Type) != record["type"]:
                continue
            if int(con.First) != record["first"]:
                continue
            if int(con.FirstPos) != record["first_pos"]:
                continue
            if int(con.Second) != record["second"]:
                continue
            if int(con.SecondPos) != record["second_pos"]:
                continue
            if int(con.Third) != record["third"]:
                continue
            if int(con.ThirdPos) != record["third_pos"]:
                continue
            if record.get("value") is not None:
                if abs(float(con.Value) - float(record["value"])) > 1e-9:
                    continue
            if not bool(con.Driving):
                continue
            return (idx + 1, _describe_constraint(sketch, idx))
        except Exception:
            continue
    return None


def cleanup_sketch(sketch, max_passes=_SK_H1_MAX_PASSES):
    """Remove the solver-reported extra constraints, in one transaction.

    Loop: snapshot the redundant list (1-based) → record each
    constraint (description + constructor tuple + saved object) →
    sk.autoRemoveRedundants(True) → solve → assert DoF unchanged.
    Stops when the redundant list is empty; bounded at
    ``max_passes``. The whole loop runs in ONE transaction
    ("Clean up sketch") so Ctrl+Z undoes all passes at once; any
    failure (DoF moved, count mismatch, cap reached) aborts the
    transaction and the sketch is left exactly as found.
    Conflicts / malformed / solver errors refuse before the first
    pass (no deletion). Returns the result dict; never raises.
    """
    result = {"ok": False, "removed": [], "passes": 0,
              "dof_before": None, "dof_after": None,
              "partial": [], "refusal": None, "notice": ""}
    if sketch is None:
        result["refusal"] = {"kind": "no-sketch",
                             "text": "No sketch is in edit."}
        result["notice"] = result["refusal"]["text"]
        return result
    try:
        doc = sketch.Document
    except Exception:
        doc = None
    if doc is None:
        result["refusal"] = {"kind": "no-document",
                             "text": "I can't clean this up — the "
                                     "sketch has no document."}
        result["notice"] = result["refusal"]["text"]
        return result
    state = sketch_health_state(sketch)
    result["dof_before"] = state.get("dof")
    result["dof_after"] = state.get("dof")
    try:
        result["partial"] = list(state.get("partial") or [])
    except Exception:
        result["partial"] = []
    refusal = cleanup_refusal(sketch, state)
    if refusal is not None:
        kind = "conflict"
        if state.get("malformed") or state.get("rc") == _SOLVE_MALFORMED:
            kind = "malformed"
        elif state.get("rc") in (_SOLVE_ERROR, _SOLVE_INVALID_GEOMETRY):
            kind = "solver-error"
        result["refusal"] = {"kind": kind, "text": refusal}
        result["notice"] = refusal
        return result
    if not state.get("redundant"):
        result["ok"] = True
        result["notice"] = "Nothing to clean up."
        return result
    try:
        doc.openTransaction("Clean up sketch")
    except Exception as exc:
        result["refusal"] = {"kind": "transaction",
                             "text": "I can't clean this up — couldn't "
                                     "start (%s)." % exc}
        result["notice"] = result["refusal"]["text"]
        return result
    committed = False
    try:
        dof_before = state.get("dof")
        for p in range(1, int(max_passes) + 1):
            before = sketch_health_state(sketch)
            red = list(before.get("redundant") or [])
            if not red:
                break
            records = []
            for cid in red:
                try:
                    records.append(_constraint_record(sketch, cid - 1))
                except Exception:
                    continue
            n_before = len(sketch.Constraints)
            try:
                sketch.autoRemoveRedundants(True)
            except Exception as exc:
                raise RuntimeError(
                    "I stopped — the cleanup call failed (%s), so I "
                    "put everything back." % exc)
            try:
                sketch.solve()
            except Exception:
                pass
            after = sketch_health_state(sketch)
            if after.get("dof") != dof_before:
                raise RuntimeError(
                    "I stopped — the sketch changed while cleaning "
                    "up, so I put everything back.")
            removed_here = n_before - len(sketch.Constraints)
            if removed_here != len(records):
                raise RuntimeError(
                    "I stopped — the cleanup removed %d constraints "
                    "but I recorded %d, so I put everything back."
                    % (removed_here, len(records)))
            # A pass counts only when it removed something — the
            # empty check that ends the loop is not a pass (the
            # scoping probe counts 3 removal passes, not 4).
            result["passes"] = p
            for rec in records:
                result["removed"].append(rec)
            result["dof_after"] = after.get("dof")
        final = sketch_health_state(sketch)
        if final.get("redundant"):
            raise RuntimeError(
                "I couldn't finish — %d extra constraints are still "
                "left." % len(final.get("redundant")))
        result["dof_after"] = final.get("dof")
        # Twins are named against the FINAL sketch (see
        # _find_cleanup_twin): a twin removed in a later pass is
        # not named as still holding the size.
        for rec in result["removed"]:
            twin = _find_cleanup_twin(sketch, rec)
            gloss = _constraint_gloss(sketch, rec)
            label = rec["description"]
            if gloss:
                label = "%s (%s)" % (label, gloss)
            if twin is not None:
                rec["twin_index"], rec["twin_description"] = twin
                rec["note"] = ("Removed %s — the same size is still "
                               "held by %s."
                               % (label, twin[1]))
            else:
                rec["twin_index"] = None
                rec["twin_description"] = None
                rec["note"] = ("Removed %s — already fixed by the "
                               "other constraints together."
                               % label)
        result["ok"] = True
        n = len(result["removed"])
        result["notice"] = ("Removed %d extra constraint%s."
                            % (n, "s" if n != 1 else ""))
        try:
            doc.commitTransaction()
            committed = True
        except Exception:
            pass
    except Exception as exc:
        result["ok"] = False
        result["removed"] = []
        result["refusal"] = {"kind": "unfinished",
                             "text": str(exc)}
        result["notice"] = result["refusal"]["text"]
        result["dof_after"] = result["dof_before"]
    finally:
        if not committed:
            try:
                doc.abortTransaction()
            except Exception:
                pass
    return result


def _fmt_num(value):
    """Compact number for plain-words geometry text ("44", "12.5")."""
    try:
        return "%g" % float(value)
    except Exception:
        return str(value)


_GEOMETRY_FREE_DOF = {"LineSegment": 4, "Circle": 3, "ArcOfCircle": 5,
                      "Ellipse": 5, "Point": 2}


def _describe_geometry(sketch, index, capital=True):
    """Plain-words description of one geometry ("The circle, radius
    12 mm"). Construction geometry is named as such. ``capital=False``
    gives the lowercase form for a parenthetical gloss ("circle,
    radius 12 mm")."""
    try:
        geo = sketch.Geometry[int(index)]
    except Exception:
        return "The geometry" if capital else "geometry"
    try:
        construction = bool(sketch.getConstruction(int(index)))
    except Exception:
        construction = False
    if capital:
        prefix = "The construction " if construction else "The "
    else:
        prefix = "construction " if construction else ""
    try:
        import Part as _Part
        if isinstance(geo, _Part.LineSegment):
            a = geo.StartPoint
            b = geo.EndPoint
            return ("%sline from (%s, %s) to (%s, %s)"
                    % (prefix, _fmt_num(a.x), _fmt_num(a.y),
                       _fmt_num(b.x), _fmt_num(b.y)))
        if isinstance(geo, _Part.Circle):
            return "%scircle, radius %s mm" % (prefix, _fmt_num(geo.Radius))
        if isinstance(geo, _Part.ArcOfCircle):
            return "%sarc, radius %s mm" % (prefix, _fmt_num(geo.Radius))
        if isinstance(geo, _Part.Ellipse):
            return "%sellipse" % prefix
        if isinstance(geo, _Part.BSplineCurve):
            return "%sspline" % prefix
        if isinstance(geo, _Part.Point):
            return "%spoint" % prefix
    except Exception:
        pass
    return "%sgeometry" % prefix


def _constraint_gloss(sketch, record):
    """Short parenthetical for a removed constraint's note ("line
    from (0, 0) to (44, 0)") — the geometry the constraint sits on,
    so two removals with the same description stay distinguishable
    (the pass-2 / pass-3 "#15 DistanceX" rows). External first refs
    read as the axis name."""
    try:
        first = int(record.get("first"))
    except Exception:
        return ""
    if first == -1:
        return "X axis"
    if first == -2:
        return "Y axis"
    if first < 0:
        return "external geometry"
    try:
        return _describe_geometry(sketch, first, capital=False)
    except Exception:
        return ""


def _geometry_free_dof(sketch, index):
    """Parameter count of one geometry (its free DoF when nothing
    holds it). Unknown types contribute 0 — the readout then errs
    toward 'partly free', never toward hiding free motion."""
    try:
        geo = sketch.Geometry[int(index)]
    except Exception:
        return 0
    try:
        return _GEOMETRY_FREE_DOF.get(geo.__class__.__name__, 0)
    except Exception:
        return 0


def _unconstrained_geometries(sketch):
    """0-based indices of geometries held by NO driving constraint.

    Only driving constraints count: a driven (reference) dimension
    measures, it does not hold — a geometry held by driven
    constraints alone can still move.
    """
    try:
        cons = sketch.Constraints
        geos = sketch.Geometry
    except Exception:
        return []
    held = set()
    for con in cons:
        try:
            if not bool(con.Driving):
                continue
        except Exception:
            pass
        for ref in (con.First, con.Second, con.Third):
            try:
                if int(ref) >= 0:
                    held.add(int(ref))
            except Exception:
                continue
    return [i for i in range(len(geos)) if i not in held]


def health_readout(sketch, solve=True):
    """(status_text, button_enabled, button_reason) — the plain-words
    solver readout for the Sketch health section. Never raises.

    The status line never shows a bare "Under-constrained: N Degrees
    of Freedom" and never asks the user to decode a colour: DoF is
    "N things can still move. That's fine — this sketch will still
    build as-is."; the orange is named once, in words; geometries
    with no driving constraint are named; the rest of the free DoF
    is counted as partly-free pieces.
    """
    try:
        state = sketch_health_state(sketch, solve=solve)
    except Exception:
        state = sketch_health_state(sketch, solve=False)
    return health_readout_for_state(sketch, state)


def health_readout_for_state(sketch, state):
    """Readout for a pre-read state (the palette's solve already ran)."""
    parts = []
    try:
        dof = state.get("dof")
    except Exception:
        dof = None
    try:
        n_red = len(state.get("redundant") or [])
    except Exception:
        n_red = 0
    try:
        partial = list(state.get("partial") or [])
    except Exception:
        partial = []
    refusal = cleanup_refusal(sketch, state)
    if refusal is not None:
        parts.append(refusal)
        return (" ".join(parts), False,
                _short_refusal_reason(sketch, state))
    if n_red:
        parts.append("This sketch is orange because %d constraint%s %s "
                     "extra — not because anything is broken."
                     % (n_red, "s" if n_red != 1 else "",
                        "are" if n_red != 1 else "is"))
    if dof is None:
        parts.append("I can't tell whether this sketch can move.")
    elif dof == 0:
        parts.append("Fully fixed — nothing in this sketch can move.")
    else:
        parts.append("%d things can still move. That's fine — this "
                     "sketch will still build as-is." % dof)
        try:
            free = _unconstrained_geometries(sketch)
        except Exception:
            free = []
        for idx in free[:3]:
            parts.append("%s has no constraints holding it — it can "
                         "move anywhere."
                         % _describe_geometry(sketch, idx))
        if len(free) > 3:
            parts.append("And %d more pieces have no constraints."
                         % (len(free) - 3))
        if free:
            try:
                accounted = sum(_geometry_free_dof(sketch, i)
                                for i in free)
            except Exception:
                accounted = 0
            remaining = dof - accounted
            if remaining > 0:
                if remaining == 1:
                    parts.append("And 1 more piece is partly free.")
                else:
                    parts.append("And %d more pieces are partly free."
                                 % remaining)
    if partial:
        try:
            names = ", ".join(
                _describe_constraint(sketch, int(c) - 1) for c in partial)
        except Exception:
            names = ""
        if names:
            parts.append("%s %s partly held by another constraint — "
                         "left alone."
                         % (names, "is" if len(partial) == 1 else "are"))
    if n_red:
        return (" ".join(parts), True, "")
    return (" ".join(parts), False, "Nothing to clean up")


def dimension_anchor(sketch, index):
    """App.Vector anchor of a placed dimensional constraint.

    The datum label is drawn next to this point (line midpoint,
    circle/arc centre, midpoint between two points, line
    intersection for an angle, the point itself for a point-to-line
    distance) — the double-click editor opens on a click near it.
    Returns None when the anchor cannot be computed.
    """
    try:
        con = sketch.Constraints[index]
    except Exception:
        return None
    try:
        if con.Type in ("Distance", "DistanceX", "DistanceY"):
            g1, p1, g2, p2 = con.First, con.FirstPos, con.Second, \
                con.SecondPos
            if g2 == -2000:
                # Stock single-geometry datum (e.g.
                # Constraint("Distance", geo, value)): no second
                # geometry — the two-point branch below would return
                # None and the menu/editor could never find it. The
                # datum label sits on the geometry; anchor there.
                try:
                    geo = sketch.Geometry[g1]
                    return geo.StartPoint.add(geo.EndPoint).multiply(0.5)
                except Exception:
                    return None
            if g1 == g2:
                geo = sketch.Geometry[g1]
                try:
                    return geo.StartPoint.add(geo.EndPoint).multiply(0.5)
                except Exception:
                    return None
            pa = _point_of_ref(sketch, (g1, p1))
            pb = _point_of_ref(sketch, (g2, p2))
            if pa is None or pb is None:
                return None
            if g1 < 0 or g2 < 0:
                # One end is the origin: anchor on the real point.
                return pa if g2 < 0 else pb
            return pa.add(pb).multiply(0.5)
        if con.Type in ("Diameter", "Radius"):
            geo = sketch.Geometry[con.First]
            try:
                return geo.Center
            except Exception:
                return None
        if con.Type == "Angle":
            ga = sketch.Geometry[con.First]
            gb = sketch.Geometry[con.Second]
            try:
                a1, a2 = ga.StartPoint, ga.EndPoint
                b1, b2 = gb.StartPoint, gb.EndPoint
                da = a2.sub(a1)
                db = b2.sub(b1)
                denom = da.x * db.y - da.y * db.x
                if abs(denom) < 1e-12:
                    return a1
                t = ((b1.x - a1.x) * db.y - (b1.y - a1.y) * db.x) / denom
                return a1.add(da.multiply(t))
            except Exception:
                return None
    except Exception:
        return None
    return None


# --- parameters (S9b, headless-safe) -----------------------------------------
#
# Modern's Change Parameters: named user parameters (a stock
# App::VarSet named "Parameters") + expressions. The clone wires
# values through the stock expression engine underneath — no new App
# code. A sketch dimension is bound with
# sketch.setExpression("Constraints[i]", expr); a parameter change
# recomputes the document and the geometry follows.
#
# A bad expression fails LOUD with the parameter named:
# setExpression itself never raises (probe 2026-12-07), so every
# bind validates first with evalExpression — which raises
# RuntimeError naming the missing property — and checks the
# recompute state after ("Invalid" in the object's State). A bind
# that fails the post-check is removed again, never left half-bound.
# setDatum on an expression-bound datum is a silent no-op in effect
# (it shows until the next recompute restores the expression value,
# probe 2026-12-07) — so any plain-value edit of a bound dimension
# unbinds it first; see _on_box_live_change.
#
# Expression text the user types: a leading "=" marks an expression
# ("=width * 2", "=length / 2"); a bare parameter name alone
# ("width") is the same as "=width". Bare names inside an expression
# are normalized to the "Parameters.<name>" form the engine needs —
# names already qualified ("Parameters.width") are left alone.

PARAMETERS_OBJECT_NAME = "Parameters"
PARAMETERS_GROUP = "Parameters"
PARAMETER_UNITS = ("mm", "deg", "")
_PARAMETER_NAME_RE = _re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PARAMETER_TOKEN_RE = _re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PARAMETER_REF_RE_TEMPLATE = r"(?<![\w.])Parameters\.%s(?![\w])"

_PARAMETER_PROPERTY_TYPES = {
    "mm": "App::PropertyLength",
    "deg": "App::PropertyAngle",
    "": "App::PropertyFloat",
}


def expression_is_shaped(text):
    """True when typed text is expression-shaped, not a plain value.

    A leading "=" marks an expression; a bare identifier alone is a
    parameter name. Used by the dimension box so expression text is
    not red-marked as an unparsable number — the commit path resolves
    it (and fails loud there when the name does not exist).
    """
    try:
        txt = str(text).strip()
    except Exception:
        return False
    if not txt:
        return False
    if txt.startswith("="):
        return True
    return _PARAMETER_NAME_RE.match(txt) is not None


def get_parameters_object(doc, create=False):
    """The document's VarSet ("Parameters"), or None.

    Prefers the VarSet actually named "Parameters"; falls back to any
    VarSet in the document (a stock-created one); creates one only
    when ``create`` is set. The caller owns the transaction.
    """
    if doc is None:
        return None
    try:
        objects = list(doc.Objects)
    except Exception:
        return None
    for obj in objects:
        try:
            if obj.Name == PARAMETERS_OBJECT_NAME \
                    and obj.TypeId == "App::VarSet":
                return obj
        except Exception:
            continue
    for obj in objects:
        try:
            if obj.TypeId == "App::VarSet":
                return obj
        except Exception:
            continue
    if not create:
        return None
    try:
        vs = doc.addObject("App::VarSet", PARAMETERS_OBJECT_NAME)
    except Exception:
        return None
    try:
        vs.Label = PARAMETERS_OBJECT_NAME
    except Exception:
        pass
    return vs


def _parameter_unit_of(vs, name):
    """("mm" | "deg" | "", type) for a VarSet property, or None."""
    try:
        tid = vs.getTypeIdOfProperty(name)
    except Exception:
        return None
    if tid == "App::PropertyLength":
        return ("mm", "length")
    if tid == "App::PropertyAngle":
        return ("deg", "angle")
    if tid == "App::PropertyFloat":
        return ("", "number")
    return None


def list_parameters(doc):
    """[{name, value, unit, type, expression, comment}] for the doc.

    Only properties in the "Parameters" group count — the VarSet's
    built-ins (Label, Visibility, ExpressionEngine) are not user
    parameters. Sorted by name.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        return []
    try:
        engine = dict(vs.ExpressionEngine or [])
    except Exception:
        engine = {}
    out = []
    try:
        names = list(vs.PropertiesList)
    except Exception:
        return []
    for name in sorted(names):
        try:
            if vs.getGroupOfProperty(name) != PARAMETERS_GROUP:
                continue
        except Exception:
            continue
        unit_of = _parameter_unit_of(vs, name)
        if unit_of is None:
            continue
        unit, ptype = unit_of
        try:
            raw = getattr(vs, name)
        except Exception:
            continue
        try:
            value = float(raw.Value) if hasattr(raw, "Value") \
                else float(raw)
        except Exception:
            continue
        try:
            comment = vs.getDocumentationOfProperty(name) or ""
        except Exception:
            comment = ""
        out.append({"name": name, "value": value, "unit": unit,
                    "type": ptype, "expression": engine.get(name, ""),
                    "comment": comment})
    return out


def is_valid_parameter_name(name):
    """A parameter name is a plain identifier (no spaces, no digits first)."""
    try:
        return _PARAMETER_NAME_RE.match(str(name)) is not None
    except Exception:
        return False


def _set_parameter_property_value(vs, name, unit, value):
    """Assign a plain float to a VarSet property (length/angle/float)."""
    try:
        setattr(vs, name, float(value))
    except Exception as exc:
        raise ValueError("could not set parameter '%s': %s"
                         % (name, exc))


def _invalid_object_names(doc):
    """Names of objects whose State contains "Invalid" after a recompute."""
    out = []
    try:
        objects = list(doc.Objects)
    except Exception:
        return out
    for obj in objects:
        try:
            if "Invalid" in (obj.State or []):
                out.append(obj.Name)
        except Exception:
            continue
    return out


def normalize_expression(text, doc):
    """User-typed expression text -> the engine form.

    Strips a leading "="; bare parameter names become
    "Parameters.<name>". Names already qualified (preceded by ".")
    are left alone, so "=Parameters.width * 2" is unchanged and
    "=width * 2" becomes "Parameters.width * 2". Raises ValueError
    on empty text.
    """
    try:
        txt = str(text).strip()
    except Exception:
        raise ValueError("empty expression")
    if txt.startswith("="):
        txt = txt[1:].strip()
    if not txt:
        raise ValueError("empty expression")
    try:
        known = {p["name"] for p in list_parameters(doc)} \
            if doc is not None else set()
    except Exception:
        known = set()

    def _sub(match):
        word = match.group(0)
        start = match.start()
        if start > 0 and txt[start - 1] == ".":
            return word
        if word in known:
            return "Parameters." + word
        return word

    return _PARAMETER_TOKEN_RE.sub(_sub, txt)


def display_expression(expression, doc):
    """Engine-form expression -> the user form ("Parameters.width" -> "width").

    Only names that are parameters of this document are shortened.
    """
    try:
        txt = str(expression)
    except Exception:
        return ""
    if not txt:
        return ""
    try:
        known = {p["name"] for p in list_parameters(doc)} \
            if doc is not None else set()
    except Exception:
        known = set()
    if not known:
        return txt

    def _sub(match):
        name = match.group(1)
        if name in known:
            return name
        return match.group(0)

    return _re.sub(r"Parameters\.([A-Za-z_][A-Za-z0-9_]*)", _sub, txt)


def _expression_float_value(result, unit, expression):
    """float value of an evalExpression result, with a unit check.

    ``unit`` is the datum's unit ("mm" or "deg"). A length result is
    accepted for a length datum, an angle result for an angle datum;
    a dimensionless result (plain number, or a Quantity with an empty
    unit) is accepted as the datum's unit. Anything else fails loud,
    naming the expression and the expected unit.
    """
    try:
        import FreeCAD as _App
    except Exception:
        _App = App
    if isinstance(result, (int, float)):
        return float(result)
    try:
        qty = result.Value
    except Exception:
        raise ValueError(
            "expression %r did not evaluate to a number" % (expression,))
    try:
        result_unit = result.Unit
    except Exception:
        result_unit = None
    if result_unit is not None:
        try:
            if unit == "mm":
                ok = result_unit == _App.Units.Unit("mm") \
                    or result_unit == _App.Units.Unit("")
            else:
                ok = result_unit == _App.Units.Unit("deg") \
                    or result_unit == _App.Units.Unit("")
        except Exception:
            ok = True
        if not ok:
            raise ValueError(
                "expression %r evaluates to %s, but this dimension "
                "needs %s" % (expression, result_unit, unit))
    return float(qty)


def resolve_dimension_text(text, sketch, unit):
    """Typed dimension-box text -> ("value", float) or
    ("expression", normalized, float).

    A plain number parses as a value (mm, or degrees for an angle
    datum). Expression-shaped text ("=width * 2", "width") is
    normalized and validated with evalExpression — a missing
    parameter raises ValueError naming it — and its unit is checked
    against the datum. Raises ValueError on anything unusable.
    """
    try:
        txt = str(text).strip()
    except Exception:
        raise ValueError("empty dimension value")
    if not txt:
        raise ValueError("empty dimension value")
    if not expression_is_shaped(txt):
        if unit == "deg":
            value = parse_angle_value(txt)
        else:
            value = parse_dimension_value(txt)
        if value is None:
            raise ValueError("could not read %r as a %s value"
                             % (text, "degrees" if unit == "deg"
                                else "millimetres"))
        return ("value", float(value))
    normalized = normalize_expression(txt, sketch.Document)
    try:
        result = sketch.evalExpression(normalized)
    except Exception as exc:
        raise ValueError("expression %r failed: %s" % (txt, exc))
    return ("expression", normalized,
            _expression_float_value(result, unit, txt))


def dimension_expression(sketch, index):
    """The expression bound to a dimensional constraint, or None."""
    try:
        engine = sketch.ExpressionEngine or []
    except Exception:
        return None
    path = "Constraints[%d]" % int(index)
    for entry_path, expr in engine:
        try:
            if entry_path == path:
                return expr
        except Exception:
            continue
    return None


def _dimensional_constraint_type(sketch, index):
    """The constraint's Type when it is dimensional, else None."""
    try:
        ctype = sketch.Constraints[index].Type
    except Exception:
        return None
    if ctype in ("Distance", "DistanceX", "DistanceY",
                 "Diameter", "Radius", "Angle"):
        return ctype
    return None


def bind_dimension_to_expression(sketch, index, expression):
    """Bind a driving dimensional constraint to an expression.

    ``expression`` is user text ("=width * 2") or the engine form;
    it is normalized and validated (evalExpression + unit check)
    before anything is written. A driven (reference) dimension
    refuses — stock setExpression raises "Reference constraints
    cannot be set!" there (probe 2026-12-07). On a post-recompute
    Invalid the binding is removed again and ValueError is raised
    with the expression named. Returns the evaluated value.
    The caller owns the transaction.
    """
    ctype = _dimensional_constraint_type(sketch, index)
    if ctype is None:
        raise ValueError(
            "constraint %d is not a dimensional constraint" % index)
    try:
        if not dimension_is_driving(sketch, index):
            raise ValueError(
                "constraint %d is a driven (reference) dimension — "
                "expressions bind to driving dimensions only" % index)
    except ValueError:
        raise
    unit = "deg" if ctype == "Angle" else "mm"
    normalized = normalize_expression(expression, sketch.Document)
    try:
        result = sketch.evalExpression(normalized)
    except Exception as exc:
        raise ValueError("expression %r failed: %s"
                         % (expression, exc))
    value = _expression_float_value(result, unit, expression)
    path = "Constraints[%d]" % int(index)
    sketch.setExpression(path, normalized)
    try:
        sketch.Document.recompute()
    except Exception:
        pass
    if "Invalid" in (sketch.State or []):
        try:
            sketch.setExpression(path, None)
        except Exception as _exc:  # noqa: BLE001 - warn (R-10)
            _warn_dangerous_swallow('setExpression', _exc)
        try:
            sketch.Document.recompute()
        except Exception:
            pass
        raise ValueError(
            "expression %r did not recompute for constraint %d — "
            "the binding was removed" % (expression, index))
    return value


def unbind_dimension(sketch, index):
    """Clear a dimension's expression binding, keeping its value.

    The datum keeps its current value as a plain static value.
    Returns the value, or None when there was no binding.
    The caller owns the transaction.
    """
    if dimension_expression(sketch, index) is None:
        try:
            value, _unit = dimension_current_value(sketch, index)
        except Exception:
            value = None
        return value
    try:
        value, _unit = dimension_current_value(sketch, index)
    except Exception:
        value = None
    path = "Constraints[%d]" % int(index)
    try:
        sketch.setExpression(path, None)
    except Exception as _exc:  # noqa: BLE001 - warn (R-10)
        _warn_dangerous_swallow('setExpression', _exc)
    if value is not None:
        try:
            edit_dimension(sketch, index, float(value))
        except Exception:
            pass
    try:
        sketch.Document.recompute()
    except Exception:
        pass
    return value


def _check_expression_result_unit(result, unit, name, expression):
    """The eval result of a parameter expression must fit the
    parameter's unit: a length result (or a plain number) for a
    length parameter, an angle result (or a plain number) for an
    angle parameter, a plain number only for a unitless one. A
    mismatched unit fails loud naming the parameter — assigning a
    length to a plain number would silently drop the unit.
    """
    try:
        import FreeCAD as _App
    except Exception:
        _App = App
    if isinstance(result, (int, float)):
        return
    try:
        result_unit = result.Unit
    except Exception:
        return
    try:
        if unit == "mm":
            ok = result_unit == _App.Units.Unit("mm") \
                or result_unit == _App.Units.Unit("")
        elif unit == "deg":
            ok = result_unit == _App.Units.Unit("deg") \
                or result_unit == _App.Units.Unit("")
        else:
            ok = result_unit == _App.Units.Unit("")
    except Exception:
        return
    if not ok:
        raise ValueError(
            "expression %r for parameter '%s' evaluates to %s, "
            "but '%s' is a %s parameter"
            % (expression, name, result_unit, name,
               "length" if unit == "mm"
               else "angle" if unit == "deg" else "unitless"))


def add_parameter(doc, name, value, unit="mm", expression=None,
                  comment=""):
    """Add a user parameter; returns its list_parameters() dict.

    ``expression`` (user text, "=" optional) makes the parameter
    itself expression-driven; otherwise ``value`` is the static
    value. A bad name, a duplicate, a bad expression, or a failed
    recompute raises ValueError naming the parameter — a failed add
    removes the property again, so the document is left as it was.
    The caller owns the transaction.
    """
    if not is_valid_parameter_name(name):
        raise ValueError(
            "'%s' is not a valid parameter name — use letters, "
            "digits and _, not starting with a digit" % (name,))
    if unit not in PARAMETER_UNITS:
        raise ValueError("unknown unit %r for parameter '%s'"
                         % (unit, name))
    vs = get_parameters_object(doc, create=True)
    if vs is None:
        raise ValueError(
            "could not create the Parameters object for '%s'" % name)
    if name in (vs.PropertiesList or []):
        raise ValueError("parameter '%s' already exists" % name)
    expr_text = None
    if expression is not None and str(expression).strip() != "":
        expr_text = normalize_expression(expression, doc)
        try:
            result = vs.evalExpression(expr_text)
        except Exception as exc:
            raise ValueError(
                "expression %r for parameter '%s' failed: %s"
                % (expression, name, exc))
        _check_expression_result_unit(result, unit, name, expression)
    try:
        vs.addProperty(_PARAMETER_PROPERTY_TYPES[unit], name,
                       PARAMETERS_GROUP, comment or "")
    except Exception as exc:
        raise ValueError("could not add parameter '%s': %s"
                         % (name, exc))
    try:
        if expr_text is not None:
            vs.setExpression(name, expr_text)
        else:
            _set_parameter_property_value(vs, name, unit, float(value))
        doc.recompute()
    except Exception as exc:
        try:
            vs.removeProperty(name)
        except Exception:
            pass
        try:
            doc.recompute()
        except Exception:
            pass
        if isinstance(exc, ValueError):
            raise
        raise ValueError("could not add parameter '%s': %s"
                         % (name, exc))
    if "Invalid" in (vs.State or []):
        try:
            vs.removeProperty(name)
        except Exception:
            pass
        try:
            doc.recompute()
        except Exception:
            pass
        raise ValueError(
            "parameter '%s' did not recompute — it was not added"
            % name)
    for entry in list_parameters(doc):
        if entry["name"] == name:
            return entry
    raise ValueError("parameter '%s' was not added" % name)


def set_parameter_value(doc, name, value):
    """Set a parameter's static value and rebuild the document.

    Refuses when the parameter is expression-driven (edit the
    expression instead — a plain set would be silently overwritten
    on recompute, probe 2026-12-07). On a failed rebuild the old
    value is restored and ValueError names the parameter and the
    objects left invalid. Returns the new value.
    The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    params = {p["name"]: p for p in list_parameters(doc)}
    if name not in params:
        raise ValueError("no parameter '%s'" % name)
    entry = params[name]
    if entry["expression"]:
        raise ValueError(
            "parameter '%s' is driven by the expression %r — edit "
            "the expression instead of its value"
            % (name, entry["expression"]))
    old = entry["value"]
    _set_parameter_property_value(vs, name, entry["unit"], float(value))
    doc.recompute()
    invalid = _invalid_object_names(doc)
    if invalid:
        try:
            _set_parameter_property_value(vs, name, entry["unit"], old)
        except Exception:
            pass
        try:
            doc.recompute()
        except Exception:
            pass
        raise ValueError(
            "setting '%s' to %s left %s invalid — the old value "
            "%s was restored"
            % (name, value, ", ".join(invalid), old))
    return float(value)


def set_parameter_expression(doc, name, expression):
    """Set (or clear) a parameter's expression and rebuild.

    An empty expression clears the binding and keeps the current
    value. A bad expression raises ValueError naming the parameter
    before anything is written; a failed rebuild restores the old
    expression and value. Returns the parameter's dict.
    The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    params = {p["name"]: p for p in list_parameters(doc)}
    if name not in params:
        raise ValueError("no parameter '%s'" % name)
    entry = params[name]
    old_expr = entry["expression"]
    old_value = entry["value"]
    expr_text = None
    if expression is not None and str(expression).strip() != "":
        expr_text = normalize_expression(expression, doc)
        try:
            result = vs.evalExpression(expr_text)
        except Exception as exc:
            raise ValueError(
                "expression %r for parameter '%s' failed: %s"
                % (expression, name, exc))
        _check_expression_result_unit(result, entry["unit"], name,
                                      expression)
    try:
        vs.setExpression(name, expr_text)
        if expr_text is None:
            _set_parameter_property_value(vs, name, entry["unit"],
                                          old_value)
        doc.recompute()
    except Exception as exc:
        try:
            vs.setExpression(name, old_expr if old_expr else None)
            if not old_expr:
                _set_parameter_property_value(vs, name, entry["unit"],
                                              old_value)
        except Exception as _exc:  # noqa: BLE001 - warn (R-10)
            _warn_dangerous_swallow('setExpression', _exc)
        try:
            doc.recompute()
        except Exception:
            pass
        if isinstance(exc, ValueError):
            raise
        raise ValueError(
            "could not set the expression for '%s': %s" % (name, exc))
    invalid = _invalid_object_names(doc)
    if invalid:
        try:
            vs.setExpression(name, old_expr if old_expr else None)
            if not old_expr:
                _set_parameter_property_value(vs, name, entry["unit"],
                                              old_value)
        except Exception as _exc:  # noqa: BLE001 - warn (R-10)
            _warn_dangerous_swallow('setExpression', _exc)
        try:
            doc.recompute()
        except Exception:
            pass
        raise ValueError(
            "expression %r for '%s' left %s invalid — the old "
            "expression was restored"
            % (expression, name, ", ".join(invalid)))
    for item in list_parameters(doc):
        if item["name"] == name:
            return item
    raise ValueError("parameter '%s' was not updated" % name)


def rename_parameter(doc, old_name, new_name):
    """Rename a parameter; stock rewrites referencing expressions.

    Raises ValueError on a bad or duplicate new name. Returns the
    parameter's dict under its new name.
    The caller owns the transaction.
    """
    if not is_valid_parameter_name(new_name):
        raise ValueError(
            "'%s' is not a valid parameter name — use letters, "
            "digits and _, not starting with a digit" % (new_name,))
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    if old_name not in (vs.PropertiesList or []):
        raise ValueError("no parameter '%s'" % old_name)
    if new_name in (vs.PropertiesList or []):
        raise ValueError("parameter '%s' already exists" % new_name)
    try:
        vs.renameProperty(old_name, new_name)
    except Exception as exc:
        raise ValueError("could not rename '%s' to '%s': %s"
                         % (old_name, new_name, exc))
    try:
        doc.recompute()
    except Exception:
        pass
    for entry in list_parameters(doc):
        if entry["name"] == new_name:
            return entry
    raise ValueError("parameter '%s' was not renamed" % old_name)


def find_parameter_references(doc, name):
    """[(object Name, expression path)] referencing a parameter.

    Scans every object's ExpressionEngine for the
    "Parameters.<name>" token (the form the clone always stores).
    A stock binding written as "<<Parameters>>.<name>" is not
    matched — the clone never writes that form.
    """
    if doc is None:
        return []
    try:
        pattern = _re.compile(
            _PARAMETER_REF_RE_TEMPLATE % _re.escape(name))
    except Exception:
        return []
    refs = []
    try:
        objects = list(doc.Objects)
    except Exception:
        return []
    for obj in objects:
        try:
            engine = obj.ExpressionEngine or []
        except Exception:
            continue
        for path, expr in engine:
            try:
                if pattern.search(str(expr)):
                    refs.append((obj.Name, str(path)))
            except Exception:
                continue
    return refs


def delete_parameter(doc, name):
    """Delete a parameter — refuses when anything references it.

    The refusal names the referring objects, so the user can unbind
    them first. Returns True. The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    if name not in (vs.PropertiesList or []):
        raise ValueError("no parameter '%s'" % name)
    refs = find_parameter_references(doc, name)
    if refs:
        who = ", ".join("%s (%s)" % (obj, path) for obj, path in refs)
        raise ValueError(
            "parameter '%s' is used by %s — remove those bindings "
            "first" % (name, who))
    try:
        vs.removeProperty(name)
    except Exception as exc:
        raise ValueError("could not delete parameter '%s': %s"
                         % (name, exc))
    try:
        doc.recompute()
    except Exception:
        pass
    return True


# --- drag values (headless-safe geometry) ----------------------------------

DRAG_TOOLS = ("Rectangle", "Line", "Arc")

# S14 (N1): the create tools the X construction toggle applies to.
# Modify tools (Trim / Offset / Mirror / Patterns / Move / Scale /
# Copy) and the Dimension / constraint modes are NOT here — X while
# one of those is active does nothing, and the toggle resets when a
# create tool ends, so a tool switch never inherits it.
_S14_CREATE_TOOLS = ("Line", "Rectangle", "Point", "MidpointLine",
                     "Circle", "Arc", "Ellipse", "Slot", "Polygon",
                     "Text", "Spline", "Centreline")


def drag_live_values(tool, first_pt, cursor_pt):
    """[(key, label, value, unit, editable)] for the live drag box.

    ``first_pt`` / ``cursor_pt`` are sketch-plane App.Vectors (z = 0).
    Rectangle: W/H from the corner extents. Line: length + angle.
    Arc (rim phase, one point set): chord to the cursor; the apex
    phase (two points set) is covered by drag_arc_apex_values().
    """
    try:
        f = App.Vector(first_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    dx = c.x - f.x
    dy = c.y - f.y
    if tool == "Rectangle":
        return [("width", "W", abs(dx), "mm", True),
                ("height", "H", abs(dy), "mm", True)]
    if tool == "Line":
        length = _math.hypot(dx, dy)
        angle = _math.degrees(_math.atan2(dy, dx)) % 360.0
        return [("length", "Length", length, "mm", True),
                ("angle", "Angle", angle, "deg", True)]
    if tool == "Arc":
        return [("chord", "Chord", _math.hypot(dx, dy), "mm", True)]
    return []


def drag_arc_apex_values(rim1, rim2, cursor_pt):
    """[(key, label, value, unit, editable)] for the arc apex drag.

    The chord is fixed by the two rim points (shown read-only); the
    radius follows the cursor as the apex. Typing a radius in v1 is
    NOT offered — a radius alone does not fix the apex point (two
    mirror positions), so the field is display-only.
    """
    try:
        a = App.Vector(rim1)
        b = App.Vector(rim2)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    chord = (b.sub(a)).Length
    try:
        # Circumradius of the triangle rim1/rim2/cursor.
        ab = (b.sub(a)).Length
        bc = (c.sub(b)).Length
        ca = (a.sub(c)).Length
        area2 = abs((b.x - a.x) * (c.y - a.y)
                    - (c.x - a.x) * (b.y - a.y))
        # R = a*b*c / (4*Area); area2 above is 2*Area, so R = abc/(2*area2).
        radius = (ab * bc * ca / (2.0 * area2)) if area2 > 1e-12 else None
    except Exception:
        radius = None
    out = [("chord", "Chord", chord, "mm", False)]
    if radius is not None:
        out.append(("radius", "Radius", radius, "mm", False))
    return out


def drag_commit_point(tool, first_pt, typed, cursor_pt):
    """Sketch-plane point the completing click should land on.

    ``typed`` maps field key -> value (only the fields the user
    typed); untyped fields follow the cursor. Rectangle: the typed
    W/H from the first corner, keeping the drag's quadrant. Line:
    the typed length along the drag angle (or the typed angle at
    the drag length). Arc (rim phase): the typed chord along the
    drag direction.
    """
    try:
        f = App.Vector(first_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return None
    dx = c.x - f.x
    dy = c.y - f.y
    typed = typed or {}
    if tool == "Rectangle":
        sx = 1.0 if dx >= 0 else -1.0
        sy = 1.0 if dy >= 0 else -1.0
        w = float(typed.get("width", abs(dx)))
        h = float(typed.get("height", abs(dy)))
        return App.Vector(f.x + sx * w, f.y + sy * h, 0.0)
    if tool == "Line":
        angle = _math.radians(float(typed.get(
            "angle", _math.degrees(_math.atan2(dy, dx)))))
        length = float(typed.get("length", _math.hypot(dx, dy)))
        return App.Vector(f.x + length * _math.cos(angle),
                          f.y + length * _math.sin(angle), 0.0)
    if tool == "Arc":
        dist = _math.hypot(dx, dy)
        if dist < 1e-12:
            return App.Vector(c)
        chord = float(typed.get("chord", dist))
        return App.Vector(f.x + chord * dx / dist,
                          f.y + chord * dy / dist, 0.0)
    return None


def nearest_point_ref(sketch, target, tolerance=1.0):
    """(geo_id, pos_id) of the sketch point nearest ``target`` (mm).

    Searches every geometry endpoint (and the origin, (-1, 1)).
    Returns None beyond ``tolerance``.
    """
    best = None
    best_d = None
    try:
        target = App.Vector(target)
    except Exception:
        return None
    try:
        if target.Length < tolerance:
            return (-1, 1)
    except Exception:
        pass
    try:
        for geo_id, geo in enumerate(sketch.Geometry):
            for pos_id in (1, 2):
                try:
                    pt = sketch.getPoint(geo_id, pos_id)
                except Exception:
                    continue
                try:
                    d = (pt.sub(target)).Length
                except Exception:
                    continue
                if best_d is None or d < best_d:
                    best_d = d
                    best = (geo_id, pos_id)
    except Exception:
        return None
    if best is not None and best_d is not None and best_d <= tolerance:
        return best
    return None


def apply_rect_exact_dims(sketch, first_pt, second_pt, width, height):
    """Pin a placed rectangle to the exact typed W/H.

    Finds the corner points nearest the two drag corners and adds
    driving DistanceX (width) + DistanceY (height) between them.
    Returns the [x_index, y_index] constraint indices (either may
    be None when that extent is already exact or unconstrainable).
    """
    out = [None, None]
    # The placed corners can sit a few mm from the drag corners
    # (snap, solver drift); a fixed 1 mm search silently gave up
    # and left the typed size unpinned.  Scale the search with
    # the typed size and say so when it still fails.
    tol = max(2.0, 0.3 * max(abs(width), abs(height)))
    try:
        ref_a = nearest_point_ref(sketch, first_pt, tolerance=tol)
        ref_b = nearest_point_ref(sketch, second_pt, tolerance=tol)
    except Exception:
        ref_a = ref_b = None
    if ref_a is None or ref_b is None or ref_a == ref_b:
        try:
            App.Console.PrintWarning(
                "Modern rect: could not pin exact size %sx%s "
                "(corner search failed)" % (width, height))
        except Exception:
            pass
        return out
    # DistanceX/Y are signed (second-minus-first, per the S0 corpus
    # note): keep the drag's quadrant, the typed W/H are magnitudes.
    try:
        sx = 1.0 if App.Vector(second_pt).x >= App.Vector(first_pt).x \
            else -1.0
        sy = 1.0 if App.Vector(second_pt).y >= App.Vector(first_pt).y \
            else -1.0
    except Exception:
        sx = sy = 1.0
    for i, (kind, value) in enumerate(
            (("distance_x", sx * width), ("distance_y", sy * height))):
        try:
            spec = {"kind": kind, "refs": [ref_a, ref_b],
                    "unit": "mm", "label": kind}
            out[i] = apply_dimension(sketch, spec, float(value))
        except Exception:
            out[i] = None
    sketch.solve()
    return out


def apply_line_exact_length(sketch, geo_id, length):
    """Pin a placed line to the exact typed length. Returns the index."""
    spec = {"kind": "distance", "refs": [(geo_id, 1), (geo_id, 2)],
            "unit": "mm", "label": "Length"}
    idx = apply_dimension(sketch, spec, float(length))
    sketch.solve()
    return idx


def apply_arc_exact_chord(sketch, geo_id, chord):
    """Pin a placed arc's chord to the exact typed value. Index or None."""
    try:
        spec = {"kind": "distance", "refs": [(geo_id, 1), (geo_id, 2)],
                "unit": "mm", "label": "Chord"}
        idx = apply_dimension(sketch, spec, float(chord))
        sketch.solve()
        return idx
    except Exception:
        return None


# ---------------------------------------------------------------------------
# S3 create tools (headless-safe): Line chain, Rectangles, Point,
# Midpoint Line. The GUI (manager + commands below) calls these; nothing
# here touches Qt or the view.
#
# Two probes shape this section (2026-12-07, stock 26.3, Xvfb):
# - A left-drag starting ON a line endpoint moves the endpoint (35.7 mm
#   on a 30 mm drag) — the stock drag-move runs under any click-drag
#   with no tool active. The tangent-arc gesture therefore RESTORES the
#   chain tail (delete + re-add, see restore_chain_tail) before placing
#   the arc; it never trusts the endpoint to have stayed put.
#   setGeometry/movePoint do NOT exist in this build (the P9 finding),
#   so delete + re-add is the restore path.
# - `Sketcher_CreateRectangle3Points` does NOT exist as a command in
#   26.3 (the stock-measurement doc's C4 command name is wrong): the
#   3-point rectangle is a MODE of `Sketcher_CreateRectangle`
#   (ConstructionMethod::ThreePoints, chosen in the tool widget). The
#   clone therefore implements all three rectangle variants itself
#   (add_rectangle) instead of driving the stock mode combo — the S2
#   finding that stock tool widgets cannot be driven applies here too.
# ---------------------------------------------------------------------------

import Part
import Sketcher

# Snap tolerances (sketch mm / degrees). The line axis snap mirrors the
# stock line handler's auto H/V suggestion; the origin snap mirrors the
# S1 E9 prompt ("snap the first point to the origin"). Both are
# inferences the S8b assumption log will surface; S3 records them here.
ORIGIN_SNAP_MM = 2.0
AXIS_SNAP_DEG = 3.0


def snap_to_origin(pt, tolerance=ORIGIN_SNAP_MM):
    """App.Vector(pt) snapped to the origin when within tolerance."""
    try:
        p = App.Vector(pt)
    except Exception:
        return None
    if p.Length <= tolerance:
        return App.Vector(0.0, 0.0, 0.0)
    return p


def snap_line_axis(start_pt, end_pt, tol_deg=AXIS_SNAP_DEG):
    """(snapped_end, kind) for a line start -> end.

    When the segment is within ``tol_deg`` of an axis, the end is
    snapped exactly onto that axis through the start point and kind is
    "horizontal" or "vertical"; otherwise the end is unchanged and kind
    is None.
    """
    try:
        s = App.Vector(start_pt)
        e = App.Vector(end_pt)
    except Exception:
        return None, None
    dx = e.x - s.x
    dy = e.y - s.y
    if abs(dx) < 1e-12 and abs(dy) < 1e-12:
        return e, None
    angle = _math.degrees(_math.atan2(dy, dx)) % 180.0
    d_h = min(angle, 180.0 - angle)
    d_v = abs(angle - 90.0)
    if d_h <= tol_deg and d_h <= d_v:
        return App.Vector(e.x, s.y, 0.0), "horizontal"
    if d_v <= tol_deg:
        return App.Vector(s.x, e.y, 0.0), "vertical"
    return e, None


def add_chain_segment(sketch, start_pt, end_pt, prev_geo=None):
    """Add one line segment of a chain.

    Returns {"geo", "start", "end", "axis", "origin"} or None for a
    zero-length segment. Axis snap (see snap_line_axis) adds the H/V
    constraint; origin snap places a start within ORIGIN_SNAP_MM of
    the origin exactly at the origin with a Coincident to (-1, 1);
    Coincident(prev end, this start) joins the chain when prev_geo is
    given. "kind" is "line" (the restore path's discriminator).
    """
    try:
        s = App.Vector(start_pt)
        e = App.Vector(end_pt)
    except Exception:
        return None
    if (e.sub(s)).Length < 1e-9:
        return None
    origin_snapped = False
    if s.Length <= ORIGIN_SNAP_MM:
        s = App.Vector(0.0, 0.0, 0.0)
        origin_snapped = True
    e, axis_kind = snap_line_axis(s, e)
    if (e.sub(s)).Length < 1e-9:
        return None
    try:
        geo = sketch.addGeometry(
            Part.LineSegment(App.Vector(s), App.Vector(e)), False)
    except Exception:
        return None
    if origin_snapped:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", geo, 1, -1, 1))
        except Exception:
            pass
    if prev_geo is not None:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", prev_geo, 2, geo, 1))
        except Exception:
            pass
    if axis_kind == "horizontal":
        try:
            sketch.addConstraint(Sketcher.Constraint("Horizontal", geo))
        except Exception:
            pass
    elif axis_kind == "vertical":
        try:
            sketch.addConstraint(Sketcher.Constraint("Vertical", geo))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "line", "geo": geo, "start": App.Vector(s),
            "end": App.Vector(e), "axis": axis_kind,
            "origin": origin_snapped, "prev_geo": prev_geo}


def tangent_arc_params(start_pt, tangent_dir, end_pt):
    """(center, radius, a1, a2) for the arc starting at start_pt,
    tangent to tangent_dir there, ending at end_pt — or None when the
    end lies on the tangent line (degenerate, no arc) or coincides
    with the start. Angles in radians; the arc is CCW from a1 to a2
    (a2 > a1), the centre on the left of the travel direction.
    """
    try:
        s = App.Vector(start_pt)
        d = App.Vector(tangent_dir)
        e = App.Vector(end_pt)
    except Exception:
        return None
    try:
        dl = d.Length
        if dl < 1e-12:
            return None
        d = d.multiply(1.0 / dl)
    except Exception:
        return None
    v = e.sub(s)
    if v.Length < 1e-9:
        return None
    # Normal to the tangent, pointing toward the end point.
    n = App.Vector(-d.y, d.x, 0.0)
    if n.dot(v) < 0.0:
        n = n.multiply(-1.0)
    nv = n.dot(v)
    if nv <= 1e-9:
        return None
    t = (v.dot(v)) / (2.0 * nv)
    center = s.add(n.multiply(t))
    radius = abs(t)
    a1 = _math.atan2(s.y - center.y, s.x - center.x)
    a2 = _math.atan2(e.y - center.y, e.x - center.x)
    span = (a2 - a1) % (2.0 * _math.pi)
    if span < 1e-12:
        return None
    return (center, radius, a1, a1 + span)


def add_tangent_arc(sketch, prev_geo, end_pt):
    """Arc from the end of prev_geo, tangent to it, ending at end_pt.

    The chain-tail wrapper of add_tangent_arc_at (pos 2). Endpoint
    Tangent ONLY — no separate Coincident: the endpoint Tangent
    already implies the joint (the stock Polyline adds Tangent XOR
    Coincident, never both, and Coincident + Tangent together solve
    RedundantConstraints, rc -2 — probed 2026-12-07). Returns the
    segment record (kind "arc") or None when degenerate.
    """
    return add_tangent_arc_at(sketch, prev_geo, 2, end_pt)


def restore_chain_tail(sketch, record):
    """Undo a stock drag-move of the chain's tail geometry.

    Deletes the moved geometry and re-adds it at its recorded
    endpoints with its constraints rebuilt (the record is a segment
    dict from add_chain_segment / add_tangent_arc). The record must
    be the NEWEST geometry — deleting it removes only its own
    constraints, and the re-add takes the same geo id. Returns the
    new geo id, or None.
    """
    if record is None:
        return None
    try:
        geo = record["geo"]
        prev_geo = record.get("prev_geo")
        sketch.delGeometry(geo)
    except Exception:
        return None
    try:
        if record["kind"] == "arc":
            arc = Part.ArcOfCircle(
                Part.Circle(record["center"], App.Vector(0, 0, 1),
                            record["radius"]),
                record["a1"], record["a2"])
            new_geo = sketch.addGeometry(arc, False)
            try:
                sketch.addConstraint(
                    Sketcher.Constraint("Tangent", prev_geo, 2,
                                        new_geo, 1))
            except Exception:
                pass
        else:
            new_geo = sketch.addGeometry(
                Part.LineSegment(App.Vector(record["start"]),
                                 App.Vector(record["end"])), False)
            if record.get("origin"):
                try:
                    sketch.addConstraint(
                        Sketcher.Constraint("Coincident", new_geo, 1,
                                            -1, 1))
                except Exception:
                    pass
            if prev_geo is not None:
                try:
                    sketch.addConstraint(
                        Sketcher.Constraint("Coincident", prev_geo, 2,
                                            new_geo, 1))
                except Exception:
                    pass
            if record.get("axis") == "horizontal":
                try:
                    sketch.addConstraint(
                        Sketcher.Constraint("Horizontal", new_geo))
                except Exception:
                    pass
            elif record.get("axis") == "vertical":
                try:
                    sketch.addConstraint(
                        Sketcher.Constraint("Vertical", new_geo))
                except Exception:
                    pass
    except Exception:
        return None
    try:
        sketch.solve()
    except Exception:
        pass
    return new_geo


def rect_corners_2point(p1, p2):
    """Ordered corners [p1, (p2.x, p1.y), p2, (p1.x, p2.y)], or None."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
    except Exception:
        return None
    if (b.sub(a)).Length < 1e-9:
        return None
    return [App.Vector(a),
            App.Vector(b.x, a.y, 0.0),
            App.Vector(b),
            App.Vector(a.x, b.y, 0.0)]


def rect_corners_3point(p1, p2, p3):
    """Ordered corners for the 3-point rectangle: p1 -> p2 is the
    width edge; p3 sets the height on its side of that edge.
    Returns None when p3 is colinear with p1-p2 (no height) or the
    width edge is degenerate.
    """
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        c = App.Vector(p3)
    except Exception:
        return None
    edge = b.sub(a)
    el = edge.Length
    if el < 1e-9:
        return None
    u = edge.multiply(1.0 / el)
    n = App.Vector(-u.y, u.x, 0.0)
    h = (c.sub(a)).dot(n)
    if abs(h) < 1e-9:
        return None
    off = n.multiply(h)
    return [App.Vector(a), App.Vector(b),
            b.add(off), a.add(off)]


def rect_corners_center(center, corner):
    """Ordered corners for the centre rectangle, or None when the
    corner shares the centre's x or y (no width / no height).
    """
    try:
        c = App.Vector(center)
        k = App.Vector(corner)
    except Exception:
        return None
    dx = k.x - c.x
    dy = k.y - c.y
    if abs(dx) < 1e-9 or abs(dy) < 1e-9:
        return None
    return [App.Vector(c.x - dx, c.y - dy, 0.0),
            App.Vector(c.x + dx, c.y - dy, 0.0),
            App.Vector(c.x + dx, c.y + dy, 0.0),
            App.Vector(c.x - dx, c.y + dy, 0.0)]


def add_rectangle(sketch, corners, snap=None, center_point=False):
    """Create a 4-line rectangle from ordered corners + the stock
    alignment constraints (the DrawSketchHandlerRectangle rule: 2H+2V
    when the edges are axis-aligned, else 2 Parallel + 1
    Perpendicular). snap: None | "corner0" (Coincident corners[0] to
    the origin) | "center" (the centre point is Coincident to the
    origin). center_point: the Center variant always creates a
    construction point at the centre + Symmetric(diagonal corners,
    point) — that is what makes the rectangle centre-anchored and
    parametric; snap="center" implies center_point. The origin
    Coincident is only added when the centre is origin-snapped.
    Returns (geo_ids, extra_constraint_indices) or None when
    degenerate.
    """
    if corners is None or len(corners) != 4:
        return None
    try:
        pts = [App.Vector(c) for c in corners]
    except Exception:
        return None
    for i in range(4):
        if (pts[(i + 1) % 4].sub(pts[i])).Length < 1e-9:
            return None
    try:
        geos = []
        for i in range(4):
            geos.append(sketch.addGeometry(
                Part.LineSegment(pts[i], pts[(i + 1) % 4]), False))
    except Exception:
        return None
    for i in range(4):
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Coincident", geos[i], 2, geos[(i + 1) % 4], 1))
        except Exception:
            pass
    # Alignment: axis-aligned edges take H/V, a rotated rectangle
    # takes the Parallel + Perpendicular set (3 constraints — a 4th
    # perpendicular would be redundant: 3 right angles imply the 4th).
    axis_aligned = True
    for i in range(4):
        d = pts[(i + 1) % 4].sub(pts[i])
        if abs(d.x) >= 1e-9 and abs(d.y) >= 1e-9:
            axis_aligned = False
            break
    if axis_aligned:
        for g in geos:
            try:
                gg = sketch.Geometry[g]
                d = gg.EndPoint.sub(gg.StartPoint)
                if abs(d.y) < 1e-9:
                    sketch.addConstraint(
                        Sketcher.Constraint("Horizontal", g))
                elif abs(d.x) < 1e-9:
                    sketch.addConstraint(
                        Sketcher.Constraint("Vertical", g))
            except Exception:
                continue
    else:
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Parallel", geos[0], geos[2]))
        except Exception:
            pass
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Parallel", geos[1], geos[3]))
        except Exception:
            pass
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Perpendicular", geos[0], geos[1]))
        except Exception:
            pass
    extra = []
    if snap == "corner0":
        try:
            extra.append(sketch.addConstraint(
                Sketcher.Constraint("Coincident", geos[0], 1, -1, 1)))
        except Exception:
            pass
    # Centre anchor: the construction centre point + Symmetric are
    # what make a Center-variant rectangle centre-anchored (moving
    # the point moves the rectangle); they are created whether or
    # not the centre is origin-snapped. snap="center" implies
    # center_point. The origin Coincident is only added when the
    # centre is origin-snapped.
    if snap == "center" or center_point:
        try:
            cx = sum(p.x for p in pts) / 4.0
            cy = sum(p.y for p in pts) / 4.0
            pt_geo = sketch.addGeometry(
                Part.Point(App.Vector(cx, cy, 0.0)), True)
            extra.append(sketch.addConstraint(
                Sketcher.Constraint("Symmetric", geos[0], 1, geos[2], 1,
                                    pt_geo, 1)))
            if snap == "center":
                extra.append(sketch.addConstraint(
                    Sketcher.Constraint("Coincident", pt_geo, 1, -1, 1)))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return (geos, extra)


def add_point(sketch, pt):
    """Add a sketch point; origin snap + Coincident when within
    ORIGIN_SNAP_MM of the origin. Returns (geo_id, actual_pt) or None.
    """
    try:
        p = App.Vector(pt)
    except Exception:
        return None
    snapped = p.Length <= ORIGIN_SNAP_MM
    if snapped:
        p = App.Vector(0.0, 0.0, 0.0)
    try:
        geo = sketch.addGeometry(Part.Point(App.Vector(p)), False)
    except Exception:
        return None
    if snapped:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", geo, 1, -1, 1))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return (geo, App.Vector(p))


def midpoint_line_endpoints(mid_pt, end_pt):
    """(a, b): the line through mid_pt and end_pt, symmetric about
    mid_pt — or None when the two points coincide.
    """
    try:
        m = App.Vector(mid_pt)
        e = App.Vector(end_pt)
    except Exception:
        return None
    d = e.sub(m)
    if d.Length < 1e-9:
        return None
    return (m.sub(d), m.add(d))


def add_midpoint_line(sketch, mid_pt, end_pt):
    """Line centred on mid_pt through end_pt: a construction point at
    the midpoint + Symmetric(endpoints, midpoint). When the midpoint
    is origin-snapped the symmetry point is the origin itself
    ((-1, 1)) and no construction point is needed. Returns
    (line_geo, mid_geo_or_None, [constraint indices]) or None.
    """
    ends = midpoint_line_endpoints(mid_pt, end_pt)
    if ends is None:
        return None
    a, b = ends
    try:
        m = App.Vector(mid_pt)
    except Exception:
        return None
    mid_snapped = m.Length <= ORIGIN_SNAP_MM
    if mid_snapped:
        m = App.Vector(0.0, 0.0, 0.0)
    try:
        line_geo = sketch.addGeometry(
            Part.LineSegment(App.Vector(a), App.Vector(b)), False)
    except Exception:
        return None
    idxs = []
    mid_geo = None
    try:
        if mid_snapped:
            idxs.append(sketch.addConstraint(
                Sketcher.Constraint("Symmetric", line_geo, 1,
                                    line_geo, 2, -1, 1)))
        else:
            mid_geo = sketch.addGeometry(
                Part.Point(App.Vector(m)), True)
            idxs.append(sketch.addConstraint(
                Sketcher.Constraint("Symmetric", line_geo, 1,
                                    line_geo, 2, mid_geo, 1)))
    except Exception:
        pass
    try:
        sketch.solve()
    except Exception:
        pass
    return (line_geo, mid_geo, idxs)


# --- S3 live-box values for the clone create tools --------------------------
# The manager's drag overlay reuses drag_live_values() for Line (length +
# angle) and Rectangle 2-point (W/H); the helpers below cover the cases
# drag_live_values does not: 3-point rectangle phases, centre rectangle
# (full W/H), and Midpoint Line (full length).

def rect_3point_phase1_fields(p1, cursor_pt):
    """[(key, label, value, unit, editable)] while the width edge is
    being placed: its length + angle."""
    try:
        a = App.Vector(p1)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    d = c.sub(a)
    return [("length", "Length", d.Length, "mm", True),
            ("angle", "Angle",
             _math.degrees(_math.atan2(d.y, d.x)) % 360.0, "deg", True)]


def rect_3point_phase1_point(p1, typed, cursor_pt):
    """The width-edge end from typed length/angle (untyped fields
    follow the cursor)."""
    try:
        a = App.Vector(p1)
        c = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = c.sub(a)
    angle = _math.radians(float(typed.get(
        "angle", _math.degrees(_math.atan2(d.y, d.x)))))
    length = float(typed.get("length", d.Length))
    return App.Vector(a.x + length * _math.cos(angle),
                      a.y + length * _math.sin(angle), 0.0)


def rect_3point_phase2_fields(p1, p2, cursor_pt):
    """[(key, label, value, unit, editable)] while the height is being
    placed: the perpendicular distance of the cursor from the p1-p2
    edge."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    edge = b.sub(a)
    el = edge.Length
    if el < 1e-12:
        return []
    n = App.Vector(-edge.y / el, edge.x / el, 0.0)
    return [("height", "Height", abs((c.sub(a)).dot(n)), "mm", True)]


def rect_3point_phase2_point(p1, p2, typed, cursor_pt):
    """The height point from a typed height: the cursor projected onto
    the width edge, offset by the typed height on the cursor's side."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        c = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    edge = b.sub(a)
    el = edge.Length
    if el < 1e-12:
        return None
    u = edge.multiply(1.0 / el)
    n = App.Vector(-u.y, u.x, 0.0)
    side = 1.0 if (c.sub(a)).dot(n) >= 0.0 else -1.0
    h = float(typed.get("height", abs((c.sub(a)).dot(n))))
    foot = a.add(u.multiply((c.sub(a)).dot(u)))
    return foot.add(n.multiply(side * h))


def rect_center_fields(center, cursor_pt):
    """[(key, label, value, unit, editable)] for the centre rectangle:
    the FULL width/height (twice the centre-to-corner extents)."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    return [("width", "W", 2.0 * abs(p.x - c.x), "mm", True),
            ("height", "H", 2.0 * abs(p.y - c.y), "mm", True)]


def rect_center_corner(center, typed, cursor_pt):
    """The corner from typed full W/H, keeping the drag quadrant."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    sx = 1.0 if p.x >= c.x else -1.0
    sy = 1.0 if p.y >= c.y else -1.0
    w = float(typed.get("width", 2.0 * abs(p.x - c.x)))
    h = float(typed.get("height", 2.0 * abs(p.y - c.y)))
    return App.Vector(c.x + sx * w / 2.0, c.y + sy * h / 2.0, 0.0)


def midline_fields(mid_pt, cursor_pt):
    """[(key, label, value, unit, editable)] for the Midpoint Line:
    the FULL length (twice the midpoint-to-cursor distance)."""
    try:
        m = App.Vector(mid_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    return [("length", "Length", 2.0 * (c.sub(m)).Length, "mm", True)]


def midline_end(mid_pt, typed, cursor_pt):
    """The endpoint from a typed full length, along the drag
    direction from the midpoint."""
    try:
        m = App.Vector(mid_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = c.sub(m)
    dl = d.Length
    if dl < 1e-12:
        return None
    length = float(typed.get("length", 2.0 * dl))
    u = d.multiply(1.0 / dl)
    return m.add(u.multiply(length / 2.0))


# ---------------------------------------------------------------------------
# S4 create tools (headless-safe): Circles + Arcs. The GUI (manager +
# commands below) calls these; nothing here touches Qt or the view.
#
# Diameter semantics (Autodesk help, SKT-CREATE-CIRCLES, verified
# 2026-12-07): the Center-Diameter circle's second click IS a rim
# point (the radius is the click distance), but the value shown and
# typed is the DIAMETER — typing a value adds a driving Diameter
# dimension, clicking places the circle unconstrained. The 2-point
# circle's two clicks are the diameter endpoints; the 3-point
# circle's first two clicks are the width, the third the height
# (circumcircle through all three); the 2-tangent circle picks two
# lines and a radius (click to place, or type the radius).
# ---------------------------------------------------------------------------

def _add_circle_geo(sketch, center, radius, origin_snap=True):
    """Add a Part.Circle; Coincident to the origin when the centre is
    origin-snapped (the S1 E9 / S3 snap rule). Returns the geo id or
    None."""
    try:
        c = App.Vector(center)
        r = float(radius)
    except Exception:
        return None
    if r < 1e-9:
        return None
    snapped = origin_snap and c.Length <= ORIGIN_SNAP_MM
    if snapped:
        c = App.Vector(0.0, 0.0, 0.0)
    try:
        geo = sketch.addGeometry(
            Part.Circle(App.Vector(c), App.Vector(0, 0, 1), r), False)
    except Exception:
        return None
    if snapped:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", geo, 3, -1, 1))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return geo


def circle_center_diameter_params(center, rim_pt):
    """(center, radius) for a Center-Diameter circle, or None when
    the rim point coincides with the centre. The radius IS the click
    distance; the DIAMETER is what the box shows and what a typed
    value sets."""
    try:
        c = App.Vector(center)
        r = App.Vector(rim_pt)
    except Exception:
        return None
    radius = (r.sub(c)).Length
    if radius < 1e-9:
        return None
    return (c, radius)


def add_circle_center_diameter(sketch, center, rim_pt, diameter=None):
    """Center-Diameter circle. diameter=None: the rim click places
    the circle unconstrained (Autodesk: click to place, no
    dimension). diameter given (typed): radius = diameter/2 and a
    driving Diameter dimension is added (Autodesk: typing a value
    adds the dimension automatically). Returns the record
    {"kind", "geo", "center", "radius", "diameter", "origin"} or
    None."""
    if diameter is not None:
        try:
            d = float(diameter)
        except Exception:
            return None
        if d < 1e-9:
            return None
        try:
            c = App.Vector(center)
        except Exception:
            return None
        radius = d / 2.0
    else:
        params = circle_center_diameter_params(center, rim_pt)
        if params is None:
            return None
        c, radius = params
    origin = c.Length <= ORIGIN_SNAP_MM
    geo = _add_circle_geo(sketch, c, radius)
    if geo is None:
        return None
    if diameter is not None:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Diameter", geo, float(diameter)))
            sketch.solve()
        except Exception:
            pass
    try:
        actual = App.Vector(sketch.Geometry[geo].Center)
    except Exception:
        actual = App.Vector(c)
    return {"kind": "circle", "geo": geo, "center": actual,
            "radius": radius, "diameter": 2.0 * radius,
            "origin": origin}


def circle_2point_params(p1, p2):
    """(center, radius) for a 2-point circle: the clicks are the
    diameter endpoints. None when they coincide."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
    except Exception:
        return None
    d = b.sub(a)
    if d.Length < 1e-9:
        return None
    # NOTE: Vector.multiply() mutates in place — use * (new vector)
    # whenever the operand is read again afterwards.
    return (a.add(d * 0.5), d.Length / 2.0)


def add_circle_2point(sketch, p1, p2, diameter=None):
    """2-point circle (diameter endpoints). diameter given (typed):
    the same circle, plus a driving Diameter dimension (the typed
    value already fixed the diameter by construction — the dimension
    pins it parametrically). Returns the record or None."""
    params = circle_2point_params(p1, p2)
    if params is None:
        return None
    center, radius = params
    if diameter is not None:
        try:
            if abs(float(diameter) - 2.0 * radius) > 1e-6:
                return None
        except Exception:
            return None
    origin = center.Length <= ORIGIN_SNAP_MM
    geo = _add_circle_geo(sketch, center, radius)
    if geo is None:
        return None
    if diameter is not None:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Diameter", geo, float(diameter)))
            sketch.solve()
        except Exception:
            pass
    try:
        actual = App.Vector(sketch.Geometry[geo].Center)
    except Exception:
        actual = App.Vector(center)
    return {"kind": "circle", "geo": geo, "center": actual,
            "radius": radius, "diameter": 2.0 * radius,
            "origin": origin}


def circle_3point_params(p1, p2, p3):
    """(center, radius) of the circumcircle through three points, or
    None when they are colinear (the S0 corpus lib's arc3 formula).
    """
    try:
        ax, ay = float(p1.x), float(p1.y)
        bx, by = float(p2.x), float(p2.y)
        cx, cy = float(p3.x), float(p3.y)
    except Exception:
        return None
    d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax ** 2 + ay ** 2) * (by - cy)
          + (bx ** 2 + by ** 2) * (cy - ay)
          + (cx ** 2 + cy ** 2) * (ay - by)) / d
    uy = ((ax ** 2 + ay ** 2) * (cx - bx)
          + (bx ** 2 + by ** 2) * (ax - cx)
          + (cx ** 2 + cy ** 2) * (bx - ax)) / d
    center = App.Vector(ux, uy, 0.0)
    radius = _math.hypot(ax - ux, ay - uy)
    if radius < 1e-9:
        return None
    return (center, radius)


def add_circle_3point(sketch, p1, p2, p3):
    """3-point circle: the circumcircle through the three rim clicks.
    Returns the record or None."""
    params = circle_3point_params(p1, p2, p3)
    if params is None:
        return None
    center, radius = params
    origin = center.Length <= ORIGIN_SNAP_MM
    geo = _add_circle_geo(sketch, center, radius)
    if geo is None:
        return None
    try:
        actual = App.Vector(sketch.Geometry[geo].Center)
    except Exception:
        actual = App.Vector(center)
    return {"kind": "circle", "geo": geo, "center": actual,
            "radius": radius, "diameter": 2.0 * radius,
            "origin": origin}


def line_point_dir(sketch, geo_id):
    """(point, unit_dir) of a sketch LineSegment, or None for any
    other geometry."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        return None
    try:
        if g.TypeId != "Part::GeomLineSegment":
            return None
        d = g.EndPoint.sub(g.StartPoint)
        dl = d.Length
        if dl < 1e-12:
            return None
        return (App.Vector(g.StartPoint), d.multiply(1.0 / dl))
    except Exception:
        return None


def _line_intersection(p1, u1, p2, u2):
    """Intersection of two infinite lines (point + unit dir), or None
    when parallel."""
    try:
        cross = u1.x * u2.y - u1.y * u2.x
        if abs(cross) < 1e-12:
            return None
        d = p2.sub(p1)
        t = (d.x * u2.y - d.y * u2.x) / cross
        return p1.add(u1 * t)
    except Exception:
        return None


def tangent_circle_candidates(line1, line2, radius):
    """Candidate centres of a circle of the given radius tangent to
    both infinite lines (line = (point, unit_dir)). Intersecting
    lines: up to 4 (the offset-line intersections); parallel lines:
    [] here — the parallel case is a midline, handled in
    tangent_circle_center. Deduped within 1e-9."""
    try:
        r = float(radius)
    except Exception:
        return []
    if r < 1e-9:
        return []
    try:
        (p1, u1), (p2, u2) = line1, line2
        n1 = App.Vector(-u1.y, u1.x, 0.0)
        n2 = App.Vector(-u2.y, u2.x, 0.0)
    except Exception:
        return []
    out = []
    for s1 in (1.0, -1.0):
        for s2 in (1.0, -1.0):
            # * returns a new vector; multiply() would mutate the
            # normals across loop iterations (2026-12-07 probe).
            q1 = p1.add(n1 * (s1 * r))
            q2 = p2.add(n2 * (s2 * r))
            c = _line_intersection(q1, u1, q2, u2)
            if c is None:
                continue
            if all((c.sub(o)).Length > 1e-9 for o in out):
                out.append(c)
    return out


def tangent_circle_center(line1, line2, radius, near_pt):
    """The centre of the radius-r circle tangent to both lines,
    nearest near_pt — or None when no such circle exists. Parallel
    lines: the centre is the projection of near_pt onto the midline,
    and only when radius is half the line separation."""
    try:
        r = float(radius)
        near = App.Vector(near_pt)
    except Exception:
        return None
    if r < 1e-9:
        return None
    cands = tangent_circle_candidates(line1, line2, r)
    if cands:
        return min(cands, key=lambda c: (c.sub(near)).Length)
    # No offset intersection: the lines are parallel (or the radius
    # is degenerate). The centre lies on the midline.
    try:
        (p1, u1), (p2, u2) = line1, line2
    except Exception:
        return None
    try:
        n1 = App.Vector(-u1.y, u1.x, 0.0)
        gap = (p2.sub(p1)).dot(n1)
        if abs(abs(gap) - 2.0 * r) > 1e-6:
            return None
        mid = p1.add(n1 * (gap / 2.0))
        t = (near.sub(mid)).dot(u1)
        return mid.add(u1 * t)
    except Exception:
        return None


def tangent_circle_preview(line1, line2, cursor_pt):
    """(center, radius) of the tangent-circle preview following the
    cursor, or None. Intersecting lines: the centre is the cursor's
    projection onto the nearest angle bisector (centres of tangent
    circles lie on the bisectors), the radius its distance to line 1.
    Parallel lines: the centre is the cursor's projection onto the
    midline, the radius half the separation."""
    try:
        near = App.Vector(cursor_pt)
        (p1, u1), (p2, u2) = line1, line2
    except Exception:
        return None
    try:
        x = _line_intersection(p1, u1, p2, u2)
    except Exception:
        return None
    if x is None:
        # Parallel: midline + half separation.
        try:
            n1 = App.Vector(-u1.y, u1.x, 0.0)
            gap = (p2.sub(p1)).dot(n1)
            if abs(gap) < 1e-9:
                return None
            mid = p1.add(n1 * (gap / 2.0))
            t = (near.sub(mid)).dot(u1)
            center = mid.add(u1 * t)
            return (center, abs(gap) / 2.0)
        except Exception:
            return None
    try:
        # The two bisectors through the intersection.
        best = None
        for b in (u1.add(u2), u1.sub(u2)):
            bl = b.Length
            if bl < 1e-12:
                continue
            bu = b * (1.0 / bl)
            t = (near.sub(x)).dot(bu)
            center = x.add(bu * t)
            n1 = App.Vector(-u1.y, u1.x, 0.0)
            radius = abs((center.sub(p1)).dot(n1))
            if radius < 1e-9:
                continue
            d = (center.sub(near)).Length
            if best is None or d < best[0]:
                best = (d, center, radius)
        if best is None:
            return None
        return (best[1], best[2])
    except Exception:
        return None


def add_circle_2tangent(sketch, geo1, geo2, center, radius):
    """Circle tangent to two sketch lines. Adds the circle plus a
    Tangent constraint to each line (curve-curve tangency: geo ids
    only, no PosId). Returns the record or None."""
    try:
        c = App.Vector(center)
        r = float(radius)
    except Exception:
        return None
    if r < 1e-9:
        return None
    try:
        l1 = line_point_dir(sketch, geo1)
        l2 = line_point_dir(sketch, geo2)
    except Exception:
        return None
    if l1 is None or l2 is None:
        return None
    geo = _add_circle_geo(sketch, c, r, origin_snap=False)
    if geo is None:
        return None
    for other in (geo1, geo2):
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Tangent", geo, other))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    try:
        actual = App.Vector(sketch.Geometry[geo].Center)
    except Exception:
        actual = App.Vector(c)
    return {"kind": "circle", "geo": geo, "center": actual,
            "radius": r, "diameter": 2.0 * r, "origin": False,
            "tangent_to": [geo1, geo2]}


def nearest_line_ref(sketch, target, tolerance=2.0):
    """(geo_id, distance) of the nearest sketch LineSegment to the
    target point, or None when none is within tolerance. The
    2-tangent circle's line picker."""
    try:
        t = App.Vector(target)
        tol = float(tolerance)
    except Exception:
        return None
    best = None
    try:
        geos = sketch.Geometry
    except Exception:
        return None
    for gid, g in enumerate(geos):
        try:
            if g.TypeId != "Part::GeomLineSegment":
                continue
            a = App.Vector(g.StartPoint)
            b = App.Vector(g.EndPoint)
            ab = b.sub(a)
            l2 = ab.dot(ab)
            if l2 < 1e-18:
                d = (t.sub(a)).Length
            else:
                s = max(0.0, min(1.0, (t.sub(a)).dot(ab) / l2))
                d = (t.sub(a.add(ab.multiply(s)))).Length
            if d <= tol and (best is None or d < best[1]):
                best = (gid, d)
        except Exception:
            continue
    return best


# --- S4 arcs ---------------------------------------------------------------

def arc_3point_params(p1, p2, apex):
    """(center, radius, a1, a2, start, end) for the arc through
    p1/p2 with apex on it — or None when degenerate (coincident
    points, colinear). A CCW arc from p1 to p2 is unique, so when
    the apex lies on the major side the geometry starts at p2 (the
    CCW span containing the apex wins) — the same rule the S0 corpus
    lib's arc3() uses, and the same as the stock 3-point arc. start
    / end are the GEOMETRY endpoints (p1/p2 in the winning order)."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        c = App.Vector(apex)
    except Exception:
        return None
    if (b.sub(a)).Length < 1e-9 or (c.sub(a)).Length < 1e-9 \
            or (c.sub(b)).Length < 1e-9:
        return None
    circ = circle_3point_params(a, b, c)
    if circ is None:
        return None
    center, radius = circ
    a1 = _math.atan2(a.y - center.y, a.x - center.x)
    a2 = _math.atan2(b.y - center.y, b.x - center.x)
    a3 = _math.atan2(c.y - center.y, c.x - center.x)
    span12 = (a2 - a1) % (2.0 * _math.pi)
    if span12 < 1e-12:
        return None
    span13 = (a3 - a1) % (2.0 * _math.pi)
    if span13 <= span12 + 1e-9:
        return (center, radius, a1, a1 + span12, App.Vector(a),
                App.Vector(b))
    span21 = (a1 - a2) % (2.0 * _math.pi)
    return (center, radius, a2, a2 + span21, App.Vector(b),
            App.Vector(a))


def add_arc_3point(sketch, p1, p2, apex, snap_ref=None):
    """3-point arc (start, end, apex). snap_ref (geo, pos): an
    existing sketch point the apex snaps to — recorded as a
    PointOnObject (the apex is a point ON the arc, not an endpoint,
    so Coincident would be wrong). Returns the record
    {"kind", "geo", "center", "radius", "a1", "a2", "start", "end",
    "snap"} or None."""
    params = arc_3point_params(p1, p2, apex)
    if params is None:
        return None
    center, radius, a1, a2, _s, _e = params
    try:
        arc = Part.ArcOfCircle(
            Part.Circle(center, App.Vector(0, 0, 1), radius), a1, a2)
        geo = sketch.addGeometry(arc, False)
    except Exception:
        return None
    snapped = None
    if snap_ref is not None:
        try:
            sgeo, spos = snap_ref
            sketch.addConstraint(Sketcher.Constraint(
                "PointOnObject", sgeo, spos, geo))
            snapped = (sgeo, spos)
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    try:
        g = sketch.Geometry[geo]
        start = App.Vector(g.StartPoint)
        end = App.Vector(g.EndPoint)
    except Exception:
        start = App.Vector(p1)
        end = App.Vector(p2)
    return {"kind": "arc", "geo": geo, "center": App.Vector(center),
            "radius": radius, "a1": a1, "a2": a2, "start": start,
            "end": end, "snap": snapped}


def arc_3point_end(start_pt, typed, cursor_pt):
    """The arc end from a typed chord (along the cursor direction),
    or the cursor point. The 3-point arc's phase-1 commit."""
    try:
        s = App.Vector(start_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = c.sub(s)
    dl = d.Length
    if dl < 1e-12:
        return None
    chord = float(typed.get("chord", dl))
    u = d.multiply(1.0 / dl)
    return s.add(u.multiply(chord))


def arc_apex_from_radius(p1, p2, radius, cursor_pt):
    """The apex point for a 3-point arc of the given radius through
    p1/p2, on the cursor's side of the chord — or None when the
    radius is smaller than half the chord. The typed-radius commit
    for the arc's apex phase."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        c = App.Vector(cursor_pt)
        r = float(radius)
    except Exception:
        return None
    chord = b.sub(a)
    cl = chord.Length
    if cl < 1e-9 or r < cl / 2.0 - 1e-9:
        return None
    # * returns a new vector: chord.multiply(0.5) would halve chord
    # in place and the normal below (built from chord.x/chord.y)
    # would come out half-length.
    mid = a.add(chord * 0.5)
    n = App.Vector(-chord.y / cl, chord.x / cl, 0.0)
    if (c.sub(mid)).dot(n) < 0.0:
        n = n * -1.0
    sag = r - _math.sqrt(max(0.0, r * r - (cl / 2.0) ** 2))
    return mid.add(n * sag)


def arc_center_params(center, start_pt, sweep):
    """(center, radius, a1, a2) for a center-point arc: radius from
    the start point, sweep in radians (signed — positive CCW,
    negative CW, the drag direction). a1 < a2 always. None when the
    start coincides with the centre or |sweep| is ~0 or ~2*pi (a
    full circle is not an arc)."""
    try:
        c = App.Vector(center)
        s = App.Vector(start_pt)
        sw = float(sweep)
    except Exception:
        return None
    radius = (s.sub(c)).Length
    if radius < 1e-9:
        return None
    if abs(sw) < 1e-9 or abs(sw) >= 2.0 * _math.pi - 1e-9:
        return None
    a_start = _math.atan2(s.y - c.y, s.x - c.x)
    if sw > 0.0:
        return (c, radius, a_start, a_start + sw)
    return (c, radius, a_start + sw, a_start)


def add_arc_centerpoint(sketch, center, start_pt, sweep):
    """Center-point arc. Returns the record or None."""
    params = arc_center_params(center, start_pt, sweep)
    if params is None:
        return None
    c, radius, a1, a2 = params
    try:
        arc = Part.ArcOfCircle(
            Part.Circle(c, App.Vector(0, 0, 1), radius), a1, a2)
        geo = sketch.addGeometry(arc, False)
    except Exception:
        return None
    try:
        sketch.solve()
    except Exception:
        pass
    try:
        g = sketch.Geometry[geo]
        start = App.Vector(g.StartPoint)
        end = App.Vector(g.EndPoint)
    except Exception:
        start = App.Vector(start_pt)
        end = App.Vector(start_pt)
    return {"kind": "arc", "geo": geo, "center": App.Vector(c),
            "radius": radius, "a1": a1, "a2": a2, "start": start,
            "end": end}


def arc_center_end(center, start_pt, sweep):
    """The arc end from a signed sweep (radians), or None."""
    params = arc_center_params(center, start_pt, sweep)
    if params is None:
        return None
    c, radius, a1, a2 = params
    return App.Vector(c.x + radius * _math.cos(a2),
                      c.y + radius * _math.sin(a2), 0.0)


def tangent_arc_start_dir(sketch, geo, pos_id):
    """(start, tangent_dir) for a tangent arc leaving the picked
    endpoint (pos 1 or 2) of a line or arc, or None. The tangent
    leaves the endpoint away from the geometry: for a line at pos 1
    the direction is start-minus-end; for an arc at pos 1 it is the
    CCW travel direction reversed."""
    try:
        g = sketch.Geometry[geo]
    except Exception:
        return None
    try:
        if g.TypeId == "Part::GeomLineSegment":
            if pos_id == 1:
                start = App.Vector(g.StartPoint)
                tangent = g.StartPoint.sub(g.EndPoint)
            elif pos_id == 2:
                start = App.Vector(g.EndPoint)
                tangent = g.EndPoint.sub(g.StartPoint)
            else:
                return None
        elif g.TypeId == "Part::GeomArcOfCircle":
            if pos_id == 1:
                start = App.Vector(g.StartPoint)
                radial = g.StartPoint.sub(g.Center)
                # CCW travel at the start is radial +90; leaving
                # past the start is the reverse.
                tangent = App.Vector(radial.y, -radial.x, 0.0)
            elif pos_id == 2:
                start = App.Vector(g.EndPoint)
                radial = g.EndPoint.sub(g.Center)
                tangent = App.Vector(-radial.y, radial.x, 0.0)
            else:
                return None
        else:
            return None
    except Exception:
        return None
    return (App.Vector(start), App.Vector(tangent))


def arc_center_sweep(center, start_pt, end_pt, direction=1.0):
    """Signed sweep (radians) from the start ray to the end ray, in
    the given direction (+1 CCW, -1 CW). None when the end lies on
    the start ray (sweep 0 or a full turn)."""
    try:
        c = App.Vector(center)
        s = App.Vector(start_pt)
        e = App.Vector(end_pt)
    except Exception:
        return None
    a1 = _math.atan2(s.y - c.y, s.x - c.x)
    a2 = _math.atan2(e.y - c.y, e.x - c.x)
    ccw = (a2 - a1) % (2.0 * _math.pi)
    if ccw < 1e-9 or ccw > 2.0 * _math.pi - 1e-9:
        return None
    if direction >= 0.0:
        return ccw
    return ccw - 2.0 * _math.pi


def add_tangent_arc_at(sketch, geo, pos_id, end_pt):
    """Tangent arc from the picked endpoint (pos 1 or 2) of a line
    or arc, ending at end_pt — the dedicated Tangent Arc tool (the
    S3 chain's add_tangent_arc is the pos-2 wrapper of this).
    Endpoint Tangent ONLY (no separate Coincident — the S3 probe:
    Tangent implies the joint, Coincident + Tangent solves
    redundant). Returns the segment record (kind "arc") or None."""
    got = tangent_arc_start_dir(sketch, geo, pos_id)
    if got is None:
        return None
    start, tangent = got
    params = tangent_arc_params(start, tangent, end_pt)
    if params is None:
        return None
    center, radius, a1, a2 = params
    try:
        arc = Part.ArcOfCircle(
            Part.Circle(center, App.Vector(0, 0, 1), radius), a1, a2)
        new_geo = sketch.addGeometry(arc, False)
    except Exception:
        return None
    try:
        sketch.addConstraint(Sketcher.Constraint(
            "Tangent", geo, pos_id, new_geo, 1))
    except Exception:
        pass
    try:
        sketch.solve()
    except Exception:
        pass
    try:
        end = App.Vector(sketch.Geometry[new_geo].EndPoint)
    except Exception:
        end = App.Vector(end_pt)
    return {"kind": "arc", "geo": new_geo, "center": App.Vector(center),
            "radius": radius, "a1": a1, "a2": a2,
            "start": App.Vector(start), "end": end,
            "prev_geo": geo}


# --- S4 live-box values for the clone create tools --------------------------
# The manager's create overlay shows these while a Circle/Arc tool is
# active; the commit helpers turn typed values into the next click
# point (same pattern as the S3 rect/midline helpers).

def circle_center_fields(center, cursor_pt):
    """[(key, label, value, unit, editable)] for the Center-Diameter
    circle: Diameter (live = 2x the click distance, editable — the
    value Modern shows) + Radius (read-only)."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    r = (p.sub(c)).Length
    return [("diameter", "Diameter", 2.0 * r, "mm", True),
            ("radius", "Radius", r, "mm", False)]


def circle_center_point(center, typed, cursor_pt):
    """The rim point from a typed diameter (preferred) or radius,
    along the cursor direction; the cursor point when nothing is
    typed."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = p.sub(c)
    dl = d.Length
    if dl < 1e-12:
        return None
    u = d.multiply(1.0 / dl)
    if "diameter" in typed:
        try:
            return c.add(u.multiply(float(typed["diameter"]) / 2.0))
        except Exception:
            return None
    if "radius" in typed:
        try:
            return c.add(u.multiply(float(typed["radius"])))
        except Exception:
            return None
    return App.Vector(p)


def circle_2point_fields(p1, cursor_pt):
    """[(key, label, value, unit, editable)] for the 2-point circle:
    the Diameter is the distance between the two clicks."""
    try:
        a = App.Vector(p1)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    return [("diameter", "Diameter", (p.sub(a)).Length, "mm", True)]


def circle_2point_second(p1, typed, cursor_pt):
    """The second diameter endpoint from a typed diameter (along the
    cursor direction), or the cursor point."""
    try:
        a = App.Vector(p1)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = p.sub(a)
    dl = d.Length
    if dl < 1e-12:
        return None
    u = d.multiply(1.0 / dl)
    if "diameter" in typed:
        try:
            return a.add(u.multiply(float(typed["diameter"])))
        except Exception:
            return None
    return App.Vector(p)


def circle_3point_phase2_fields(p1, p2, cursor_pt):
    """[(key, label, value, unit, editable)] while the third rim
    point is being placed: the circumcircle's Diameter + Radius
    (read-only — the third point is a free click)."""
    try:
        params = circle_3point_params(p1, p2, cursor_pt)
    except Exception:
        return []
    if params is None:
        return []
    _c, r = params
    return [("diameter", "Diameter", 2.0 * r, "mm", False),
            ("radius", "Radius", r, "mm", False)]


def circle_2tangent_fields(line1, line2, cursor_pt):
    """[(key, label, value, unit, editable)] while a 2-tangent
    circle is being placed: the preview Radius (editable — typing
    it places the circle at the candidate centre nearest the
    cursor)."""
    try:
        preview = tangent_circle_preview(line1, line2, cursor_pt)
    except Exception:
        return []
    if preview is None:
        return []
    _c, r = preview
    return [("radius", "Radius", r, "mm", True)]


def arc_3point_phase1_fields(start_pt, cursor_pt):
    """[(key, label, value, unit, editable)] while the arc end is
    being placed: the Chord (editable)."""
    try:
        s = App.Vector(start_pt)
        c = App.Vector(cursor_pt)
    except Exception:
        return []
    return [("chord", "Chord", (c.sub(s)).Length, "mm", True)]


def arc_center_phase1_fields(center, cursor_pt):
    """[(key, label, value, unit, editable)] while the arc start is
    being placed: the Radius (editable)."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    return [("radius", "Radius", (p.sub(c)).Length, "mm", True)]


def arc_center_start(center, typed, cursor_pt):
    """The arc start from a typed radius (along the cursor
    direction), or the cursor point."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = p.sub(c)
    dl = d.Length
    if dl < 1e-12:
        return None
    u = d.multiply(1.0 / dl)
    if "radius" in typed:
        try:
            return c.add(u.multiply(float(typed["radius"])))
        except Exception:
            return None
    return App.Vector(p)


def arc_center_phase2_fields(center, start_pt, sweep):
    """[(key, label, value, unit, editable)] while the arc end is
    being placed: Radius (read-only) + sweep Angle (editable, in
    the drag's direction)."""
    try:
        c = App.Vector(center)
        s = App.Vector(start_pt)
        sw = float(sweep)
    except Exception:
        return []
    r = (s.sub(c)).Length
    if r < 1e-9:
        return []
    return [("radius", "Radius", r, "mm", False),
            ("angle", "Angle", _math.degrees(abs(sw)), "deg", True)]


def arc_tangent_fields(start_pt, tangent_dir, cursor_pt):
    """[(key, label, value, unit, editable)] while a tangent arc's
    end is being placed: Chord (editable) + the tangent-arc Radius
    (read-only)."""
    try:
        s = App.Vector(start_pt)
        p = App.Vector(cursor_pt)
        params = tangent_arc_params(s, tangent_dir, p)
    except Exception:
        return []
    out = [("chord", "Chord", (p.sub(s)).Length, "mm", True)]
    if params is not None:
        out.append(("radius", "Radius", params[1], "mm", False))
    return out


def tangent_arc_end(start_pt, tangent_dir, typed, cursor_pt):
    """The tangent-arc end from a typed chord (along the cursor
    direction from the start), or the cursor point."""
    try:
        s = App.Vector(start_pt)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    typed = typed or {}
    d = p.sub(s)
    dl = d.Length
    if dl < 1e-12:
        return None
    u = d.multiply(1.0 / dl)
    if "chord" in typed:
        try:
            return s.add(u.multiply(float(typed["chord"])))
        except Exception:
            return None
    return App.Vector(p)


# --- S5: Ellipse, Slot, Polygon, Text --------------------------------------
# Headless App builders + live-box value helpers for the S5 create tools.
# The GUI state machine (SketchDimensionManager._create) drives these;
# the core gates (s5_core.py) exercise them headless via FreeCADCmd.
# Vector rule (S4): Vector.multiply() mutates in place — use * whenever
# the operand is read again afterwards.

# --- Ellipse ---
def ellipse_minor_radius(center, major_pt, minor_pt):
    """Minor radius of the ellipse through minor_pt, or None when the
    point cannot define one (on the major axis, or at the centre).
    The stock handler's formula (DrawSketchHandlerEllipse.h:394-403):
    project the point onto the major axis (x) and its perpendicular
    (y); b = |y| / sin(acos(x / a)); when the point is beyond the
    major vertex (x > a) the handler takes b = |y|."""
    try:
        c = App.Vector(center)
        m = App.Vector(major_pt)
        p = App.Vector(minor_pt)
    except Exception:
        return None
    d = m.sub(c)
    a = d.Length
    if a < 1e-9:
        return None
    u = d * (1.0 / a)
    rel = p.sub(c)
    x = rel.x * u.x + rel.y * u.y
    y = rel.x * (-u.y) + rel.y * u.x
    if abs(y) < 1e-9:
        return None
    if abs(x) >= a:
        return abs(y)
    try:
        s = _math.sin(_math.acos(max(-1.0, min(1.0, x / a))))
    except Exception:
        return None
    if abs(s) < 1e-9:
        return None
    return abs(y) / abs(s)


def _ellipse_raw_params(center, major_pt, minor_pt):
    """(center, a, b, angle_deg) for the ellipse through the three
    points, BEFORE the axis swap: a is the centre -> major_pt
    distance, b the handler-formula minor radius, angle the
    major-point direction from +X, in (-180, 180]. None when the
    points cannot define an ellipse."""
    try:
        c = App.Vector(center)
        m = App.Vector(major_pt)
    except Exception:
        return None
    d = m.sub(c)
    a = d.Length
    if a < 1e-9:
        return None
    b = ellipse_minor_radius(center, major_pt, minor_pt)
    if b is None or b < 1e-9:
        return None
    angle = _math.degrees(_math.atan2(d.y, d.x))
    return (c, a, b, angle)


def ellipse_params(center, major_pt, minor_pt):
    """(center, major, minor, angle_deg) for the ellipse through the
    three points, or None. The major axis is the centre -> major_pt
    direction; the angle is measured from +X, in (-180, 180]. When
    the computed minor exceeds the major, the axes swap (the stock
    handler does the same — DrawSketchHandlerEllipse.h:430-433) so
    major is always the longer axis."""
    raw = _ellipse_raw_params(center, major_pt, minor_pt)
    if raw is None:
        return None
    c, a, b, angle = raw
    if b > a:
        a, b = b, a
        angle += 90.0
        if angle > 180.0:
            angle -= 360.0
    return (c, a, b, angle)


def _add_ellipse_axes(sketch, ellipse_geo, center, major, minor,
                      angle_deg):
    """The ellipse's two auto construction lines — Modern: an ellipse
    naturally includes a construction line (Moore video, frame
    f_470: both axes, full spans through the centre). They are tied
    to the ellipse with InternalAlignment constraints (the stock
    ellipse handler's own mechanism — DrawSketchHandlerEllipse.h
    references firstCurve+1/+2 as the major/minor lines), so the
    lines ARE the axes: they follow the centre, the radii and the
    rotation. Returns (major_line, minor_line) or (None, None)."""
    try:
        c = App.Vector(center)
        ang = _math.radians(float(angle_deg))
        u = App.Vector(_math.cos(ang), _math.sin(ang), 0)
        v = App.Vector(-u.y, u.x, 0)
        maj = sketch.addGeometry(
            Part.LineSegment(c - u * float(major),
                             c + u * float(major)), True)
        mino = sketch.addGeometry(
            Part.LineSegment(c - v * float(minor),
                             c + v * float(minor)), True)
    except Exception:
        return (None, None)
    try:
        # NOTE the argument order: addInternalAlignmentEllipseMajor-
        # Diameter swaps its two ids and then requires geoId1 to be
        # the ellipse — so First is the LINE and Second the ellipse.
        # (ellipse, line) is malformed (probed 2026-12-07).
        sketch.addConstraint(Sketcher.Constraint(
            "InternalAlignment:EllipseMajorDiameter", maj, ellipse_geo))
    except Exception:
        pass
    try:
        sketch.addConstraint(Sketcher.Constraint(
            "InternalAlignment:EllipseMinorDiameter", mino, ellipse_geo))
    except Exception:
        pass
    try:
        sketch.solve()
    except Exception:
        pass
    return (maj, mino)


def add_ellipse(sketch, center, major_pt, minor_pt, major=None,
                minor=None):
    """Ellipse through the three clicks + its auto construction
    lines. major/minor (typed): driving Distance dimensions from the
    centre to the major/minor line's start point (= the radius, the
    stock ellipse handler's own dimension — DSHEllipseController).
    Click-placed (no typed values): unconstrained, like the circle.
    Returns {"kind", "geo", "major_line", "minor_line", "center",
    "major", "minor", "angle"} or None."""
    params = _ellipse_raw_params(center, major_pt, minor_pt)
    if params is None:
        return None
    c, a, b, angle = params
    # The typed values replace the CLICK-derived radii (the
    # major-point distance and the minor-point radius), BEFORE the
    # axis swap: a typed major smaller than the minor point's radius
    # swaps the axes and the typed value becomes the minor radius
    # (the swap-aware dimension targeting below follows it).
    if major is not None:
        try:
            a = float(major)
        except Exception:
            return None
        if a < 1e-9:
            return None
    if minor is not None:
        try:
            b = float(minor)
        except Exception:
            return None
        if b < 1e-9:
            return None
    if b > a:
        a, b = b, a
        angle += 90.0
        if angle > 180.0:
            angle -= 360.0
    origin = c.Length <= ORIGIN_SNAP_MM
    if origin:
        c = App.Vector(0.0, 0.0, 0.0)
    try:
        el = Part.Ellipse(App.Vector(c), float(a), float(b))
        if abs(angle) > 1e-9:
            # rotate() rotates about the placement's base point —
            # probed: Placement(center, Rotation) keeps the centre.
            el.rotate(App.Placement(
                App.Vector(c),
                App.Rotation(App.Vector(0, 0, 1), float(angle))))
        geo = sketch.addGeometry(el, False)
    except Exception:
        return None
    if origin:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", geo, 3, -1, 1))
        except Exception:
            pass
    maj, mino = _add_ellipse_axes(sketch, geo, c, a, b, angle)
    if major is not None:
        # The typed value dimensions the line whose length it IS:
        # after an axis swap the typed major is the minor radius.
        try:
            target = maj if abs(float(major) - a) <= 1e-9 else mino
            sketch.addConstraint(Sketcher.Constraint(
                "Distance", geo, 3, target, 1, float(major)))
            sketch.solve()
        except Exception:
            pass
    if minor is not None:
        try:
            target = mino if abs(float(minor) - b) <= 1e-9 else maj
            sketch.addConstraint(Sketcher.Constraint(
                "Distance", geo, 3, target, 1, float(minor)))
            sketch.solve()
        except Exception:
            pass
    try:
        actual = App.Vector(sketch.Geometry[geo].Center)
    except Exception:
        actual = App.Vector(c)
    return {"kind": "ellipse", "geo": geo, "major_line": maj,
            "minor_line": mino, "center": actual, "major": a,
            "minor": b, "angle": angle, "origin": origin}


def ellipse_phase1_fields(center, cursor_pt):
    """Live box while the major point is placed: Major editable,
    Angle read-only (the direction the major axis will take)."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    d = p.sub(c)
    if d.Length < 1e-9:
        return []
    return [("major", "Major", d.Length, "mm", True),
            ("angle", "Angle",
             _math.degrees(_math.atan2(d.y, d.x)), "deg", False)]


def ellipse_phase1_point(center, typed, cursor_pt):
    """Major point at the typed Major along the cursor direction, or
    the cursor point."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    d = p.sub(c)
    if d.Length < 1e-9:
        return None
    u = d * (1.0 / d.Length)
    typed = typed or {}
    if "major" in typed:
        try:
            return c.add(u * float(typed["major"]))
        except Exception:
            return None
    return App.Vector(p)


def ellipse_phase2_fields(center, major_pt, cursor_pt):
    """Live box while the minor point is placed: Minor editable."""
    try:
        b = ellipse_minor_radius(center, major_pt, cursor_pt)
    except Exception:
        return []
    if b is None:
        return []
    return [("minor", "Minor", b, "mm", True)]


def ellipse_phase2_point(center, major_pt, typed, cursor_pt):
    """Third point for the typed Minor: the minor-axis endpoint on
    the cursor's side of the major axis — or the cursor point."""
    try:
        c = App.Vector(center)
        m = App.Vector(major_pt)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    d = m.sub(c)
    a = d.Length
    if a < 1e-9:
        return None
    u = d * (1.0 / a)
    v = App.Vector(-u.y, u.x, 0)
    typed = typed or {}
    if "minor" in typed:
        try:
            b = float(typed["minor"])
        except Exception:
            return None
        if b < 1e-9:
            return None
        rel = p.sub(c)
        side = 1.0 if (rel.x * v.x + rel.y * v.y) >= 0.0 else -1.0
        return c.add(v * (side * b))
    return App.Vector(p)


# --- Slot ---
def slot_centers(variant, p1, p2, radius):
    """(c1, c2) arc centres for the slot variant, or None when the
    clicks cannot make one: overall-length needs the length to
    exceed the width (the centres would cross), center-to-end needs
    the end beyond the second centre. Center-to-center takes any
    positive radius (a fat slot is still a closed stadium)."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        r = float(radius)
    except Exception:
        return None
    if r < 1e-9:
        return None
    d = b.sub(a)
    length = d.Length
    if length < 1e-9:
        return None
    u = d * (1.0 / length)
    if variant == "center-to-center":
        return (a, b)
    if variant == "overall":
        if length <= 2.0 * r:
            return None
        return (a.add(u * r), b.sub(u * r))
    if variant == "center-to-end":
        if length <= r:
            return None
        return (a, b.sub(u * r))
    return None


def slot_arcs(sketch, c1, c2, radius):
    """The slot's two arcs + two lines from the arc centres. Returns
    {"arc1", "arc2", "l1", "l2"} geo ids, or None. The arcs are the
    semicircles facing away from each other; the lines join their
    endpoints (the stock slot handler's layout)."""
    try:
        a = App.Vector(c1)
        b = App.Vector(c2)
        r = float(radius)
    except Exception:
        return None
    d = b.sub(a)
    length = d.Length
    if length < 1e-9 or r < 1e-9:
        return None
    u = d * (1.0 / length)
    ang = _math.atan2(u.y, u.x)
    try:
        arc1 = Part.ArcOfCircle(
            Part.Circle(a, App.Vector(0, 0, 1), r),
            ang + _math.pi / 2, ang + 3 * _math.pi / 2)
        arc2 = Part.ArcOfCircle(
            Part.Circle(b, App.Vector(0, 0, 1), r),
            ang - _math.pi / 2, ang + _math.pi / 2)
        g1 = sketch.addGeometry(arc1, False)
        g2 = sketch.addGeometry(arc2, False)
        p11 = sketch.Geometry[g1].StartPoint
        p12 = sketch.Geometry[g1].EndPoint
        p21 = sketch.Geometry[g2].StartPoint
        p22 = sketch.Geometry[g2].EndPoint
        l1 = sketch.addGeometry(Part.LineSegment(p11, p22), False)
        l2 = sketch.addGeometry(Part.LineSegment(p12, p21), False)
    except Exception:
        return None
    return {"arc1": g1, "arc2": g2, "l1": l1, "l2": l2}


def _slot_joint_constraints(sketch, g):
    """The slot's joints: endpoint Tangent at all four arc/line
    joints (Tangent implies the coincidence — the S3 rule) + Equal
    on the two arcs. NO Parallel on the lines: with Equal + the four
    tangents the lines are parallel as a consequence, and adding
    Parallel solves RedundantConstraints (rc -2, probed)."""
    try:
        sketch.addConstraint([
            Sketcher.Constraint("Tangent", g["arc1"], 1, g["l1"], 1),
            Sketcher.Constraint("Tangent", g["arc1"], 2, g["l2"], 1),
            Sketcher.Constraint("Tangent", g["arc2"], 1, g["l2"], 2),
            Sketcher.Constraint("Tangent", g["arc2"], 2, g["l1"], 2),
            Sketcher.Constraint("Equal", g["arc1"], g["arc2"]),
        ])
    except Exception:
        pass


def add_slot(sketch, variant, p1, p2, radius, length=None,
             width=None):
    """A slot from the two clicks + the radius. length/width (typed):
    driving dimensions — Distance on the construction centreline for
    the length, Radius on the first arc for the width (Sketcher has
    no line-to-line Distance: the two-geo Distance form only takes
    circle/arc first — Sketch.cpp addDistanceConstraint — so the
    width is dimensioned the stock slot's way, as a Radius).
    The construction centreline is centre-to-centre, edge-to-edge
    (overall) or centre-to-end, matching the variant. Returns the
    slot record or None."""
    centers = slot_centers(variant, p1, p2, radius)
    if centers is None:
        return None
    c1, c2 = centers
    try:
        r = float(radius)
    except Exception:
        return None
    if r < 1e-9:
        return None
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
    except Exception:
        return None
    # Construction centreline, per variant.
    try:
        if variant == "center-to-center":
            cl = sketch.addGeometry(Part.LineSegment(a, b), True)
        elif variant == "overall":
            cl = sketch.addGeometry(Part.LineSegment(a, b), True)
        else:  # center-to-end
            cl = sketch.addGeometry(Part.LineSegment(a, b), True)
    except Exception:
        return None
    g = slot_arcs(sketch, c1, c2, r)
    if g is None:
        return None
    _slot_joint_constraints(sketch, g)
    try:
        if variant == "center-to-center":
            sketch.addConstraint([
                Sketcher.Constraint("Coincident", cl, 1, g["arc1"], 3),
                Sketcher.Constraint("Coincident", cl, 2, g["arc2"], 3),
            ])
        elif variant == "overall":
            sketch.addConstraint([
                Sketcher.Constraint("PointOnObject", g["arc1"], 3, cl),
                Sketcher.Constraint("PointOnObject", g["arc2"], 3, cl),
                Sketcher.Constraint("Distance", cl, 1, g["arc1"], 3, r),
                Sketcher.Constraint("Distance", cl, 2, g["arc2"], 3, r),
            ])
        else:  # center-to-end
            sketch.addConstraint([
                Sketcher.Constraint("Coincident", cl, 1, g["arc1"], 3),
                Sketcher.Constraint("PointOnObject", g["arc2"], 3, cl),
                Sketcher.Constraint("Distance", cl, 2, g["arc2"], 3, r),
            ])
    except Exception:
        pass
    if length is not None:
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Distance", cl, float(length)))
            sketch.solve()
        except Exception:
            pass
    if width is not None:
        try:
            sketch.addConstraint(Sketcher.Constraint(
                "Radius", g["arc1"], float(width) / 2.0))
            sketch.solve()
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "slot", "variant": variant, "arc1": g["arc1"],
            "arc2": g["arc2"], "l1": g["l1"], "l2": g["l2"],
            "centreline": cl, "c1": c1, "c2": c2, "radius": r}


def slot_phase2_fields(p1, cursor_pt):
    """Live box while the second point is placed: Length editable."""
    try:
        a = App.Vector(p1)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    d = p.sub(a)
    if d.Length < 1e-9:
        return []
    return [("length", "Length", d.Length, "mm", True)]


def slot_phase2_point(p1, typed, cursor_pt):
    """Second point at the typed Length along the cursor direction,
    or the cursor point."""
    try:
        a = App.Vector(p1)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    d = p.sub(a)
    if d.Length < 1e-9:
        return None
    u = d * (1.0 / d.Length)
    typed = typed or {}
    if "length" in typed:
        try:
            return a.add(u * float(typed["length"]))
        except Exception:
            return None
    return App.Vector(p)


def slot_phase3_radius(p1, p2, cursor_pt):
    """The slot radius from the cursor: perpendicular distance from
    the centreline to the cursor point, or None on the line."""
    try:
        a = App.Vector(p1)
        b = App.Vector(p2)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    d = b.sub(a)
    length = d.Length
    if length < 1e-9:
        return None
    u = d * (1.0 / length)
    rel = p.sub(a)
    perp = rel.sub(u * (rel.x * u.x + rel.y * u.y))
    if perp.Length < 1e-9:
        return None
    return perp.Length


def slot_phase3_fields(p1, p2, cursor_pt):
    """Live box while the width is placed: Width editable (the full
    slot width; the radius is half of it)."""
    r = slot_phase3_radius(p1, p2, cursor_pt)
    if r is None:
        return []
    return [("width", "Width", 2.0 * r, "mm", True)]


# --- Polygon ---
def polygon_points(center, radius, sides, inscribed, angle=0.0):
    """Vertex list for a regular polygon. Inscribed (Autodesk: the
    polygon is inscribed in the circle): radius is the circumradius
    and the first vertex sits at ``angle``. Circumscribed (the circle
    is inscribed in the polygon): radius is the apothem and the first
    vertex sits at angle + pi/sides. Returns [] for sides < 3."""
    try:
        c = App.Vector(center)
        r = float(radius)
        n = int(sides)
    except Exception:
        return []
    if n < 3 or r < 1e-9:
        return []
    step = 2.0 * _math.pi / n
    off = 0.0 if inscribed else _math.pi / n
    rad = r if inscribed else r / _math.cos(_math.pi / n)
    pts = []
    for i in range(n):
        a = float(angle) + off + i * step
        pts.append(App.Vector(c.x + rad * _math.cos(a),
                              c.y + rad * _math.sin(a), 0))
    return pts


def add_polygon(sketch, center, point, sides, inscribed,
                radius=None):
    """Regular polygon from the centre click + the corner/midpoint
    click: N lines + the construction circumcircle, with Coincident
    joints + Equal sides + PointOnObject on the circle — the stock
    ProfileLib.RegularPolygon structure, built directly (that module
    imports FreeCADGui, so it cannot run headless). radius (typed):
    a driving dimension — Radius on the construction circle for
    Inscribed (the typed value IS the circumradius), or a
    point-to-line Distance from the centre to the first side for
    Circumscribed (the typed value is the apothem). Returns the
    record or None."""
    try:
        c = App.Vector(center)
        p = App.Vector(point)
        n = int(sides)
    except Exception:
        return None
    if n < 3:
        return None
    d = p.sub(c)
    drag = d.Length
    if drag < 1e-9:
        return None
    angle = _math.atan2(d.y, d.x)
    if radius is not None:
        try:
            drag = float(radius)
        except Exception:
            return None
        if drag < 1e-9:
            return None
    origin = c.Length <= ORIGIN_SNAP_MM
    if origin:
        c = App.Vector(0.0, 0.0, 0.0)
    pts = polygon_points(c, drag, n, inscribed, angle)
    if not pts:
        return None
    try:
        geos = []
        for i in range(n):
            geos.append(sketch.addGeometry(
                Part.LineSegment(pts[i], pts[(i + 1) % n]), False))
        circ = sketch.addGeometry(
            Part.Circle(App.Vector(c), App.Vector(0, 0, 1),
                        pts[0].sub(c).Length), False)
        sketch.setConstruction(circ, True)
    except Exception:
        return None
    try:
        cons = []
        for i in range(n):
            cons.append(Sketcher.Constraint(
                "Coincident", geos[i], 2, geos[(i + 1) % n], 1))
        for i in range(1, n):
            cons.append(Sketcher.Constraint("Equal", geos[0], geos[i]))
        for i in range(n):
            cons.append(Sketcher.Constraint(
                "PointOnObject", geos[i], 2, circ))
        sketch.addConstraint(cons)
    except Exception:
        pass
    if origin:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", circ, 3, -1, 1))
        except Exception:
            pass
    if radius is not None:
        try:
            if inscribed:
                sketch.addConstraint(Sketcher.Constraint(
                    "Radius", circ, float(radius)))
            else:
                sketch.addConstraint(Sketcher.Constraint(
                    "Distance", circ, 3, geos[0], float(radius)))
            sketch.solve()
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "polygon", "geos": geos, "circle": circ,
            "center": c, "radius": drag, "sides": n,
            "inscribed": bool(inscribed), "origin": origin}


def polygon_fields(center, cursor_pt):
    """Live box while the corner/midpoint is placed: Radius editable
    (circumradius for Inscribed, apothem for Circumscribed — in both
    cases the drag distance)."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return []
    d = p.sub(c)
    if d.Length < 1e-9:
        return []
    return [("radius", "Radius", d.Length, "mm", True)]


def polygon_point(center, typed, cursor_pt):
    """Corner/midpoint at the typed Radius along the cursor
    direction, or the cursor point."""
    try:
        c = App.Vector(center)
        p = App.Vector(cursor_pt)
    except Exception:
        return None
    d = p.sub(c)
    if d.Length < 1e-9:
        return None
    u = d * (1.0 / d.Length)
    typed = typed or {}
    if "radius" in typed:
        try:
            return c.add(u * float(typed["radius"]))
        except Exception:
            return None
    return App.Vector(p)


# --- Text ---
def default_text_font():
    """The stock text tool's default font, headless-safe (no Gui):
    osifont-lgpl3fe under the FreeCAD home first, then DejaVu Sans
    from the system fonts, then the first .ttf found. None when no
    font file exists at all."""
    try:
        home = App.getHomePath()
    except Exception:
        home = ""
    if home:
        try:
            import glob as _glob
            hits = _glob.glob(
                home + "**/osifont-lgpl3fe.ttf", recursive=True)
            if hits:
                return sorted(hits)[0]
        except Exception:
            pass
    try:
        import glob as _glob
        for pat in ("/usr/share/fonts/**/DejaVuSans.ttf",
                    "/usr/share/fonts/**/*.ttf"):
            hits = _glob.glob(pat, recursive=True)
            if hits:
                if "DejaVuSans" in pat:
                    return sorted(hits)[0]
                for h in sorted(hits):
                    if "DejaVuSans.ttf" in h:
                        return h
                return sorted(hits)[0]
    except Exception:
        pass
    return None


def add_text(sketch, anchor, text, height=10.0, font=None):
    """Sketch text at the anchor: a construction handle line
    (vertical, anchor -> anchor + height) + a Text constraint +
    setTextAndFont — the stock text tool's own flow
    (DrawSketchHandlerText). isHeight=True, so the handle length IS
    the text height and the text reads left-to-right from the
    anchor. Empty text, no font, or a non-positive height -> None.
    Returns {"kind", "handle", "constraint", "text", "height",
    "font"} or None."""
    try:
        txt = str(text)
    except Exception:
        return None
    if not txt.strip():
        return None
    try:
        h = float(height)
    except Exception:
        return None
    if h < 1e-9:
        return None
    if font is None:
        font = default_text_font()
    if not font:
        return None
    try:
        a = App.Vector(anchor)
    except Exception:
        return None
    origin = a.Length <= ORIGIN_SNAP_MM
    if origin:
        a = App.Vector(0.0, 0.0, 0.0)
    try:
        handle = sketch.addGeometry(
            Part.LineSegment(App.Vector(a),
                             App.Vector(a.x, a.y + h, 0)), True)
    except Exception:
        return None
    try:
        ci = sketch.addConstraint(Sketcher.Constraint(
            "Text", [handle, 0], txt, font, True))
    except Exception:
        return None
    try:
        sketch.setTextAndFont(ci, txt, font, True, False)
    except Exception:
        return None
    try:
        count = len(sketch.Geometry)
    except Exception:
        count = 0
    if count <= handle + 1:
        # setTextAndFont added no text wires (bad font?): drop the
        # handle + constraint rather than stranding an empty Text.
        try:
            sketch.delConstraint(ci)
            sketch.delGeometry(handle)
        except Exception:
            pass
        return None
    if origin:
        try:
            sketch.addConstraint(
                Sketcher.Constraint("Coincident", handle, 1, -1, 1))
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "text", "handle": handle, "constraint": ci,
            "text": txt, "height": h, "font": font,
            "origin": origin}


# ---------------------------------------------------------------------------
# S6 Splines — Fit-Point + Control-Point (headless-safe builders)
# ---------------------------------------------------------------------------
# Modern's two spline types, as stock Sketcher geometry underneath:
# a fit-point spline is an interpolating BSplineCurve (the stock
# Sketcher_CreateBSplineByInterpolation geometry, without its tool
# widget); a control-point spline is a BSplineCurve built from its
# poles (the stock Sketcher_CreateBSpline geometry). Neither stock
# tool has tangent handles — the clone adds them as a transient coin
# overlay in the manager (below); the builders only carry the
# tangent data the handles edit.
#
# Tangent model. Fit-point: the tangent at each fit point is a
# vector (direction + magnitude = intensity) fed to
# BSplineCurve.interpolate — the curve passes exactly through every
# fit point and the tangent vectors reshape it. Control-point: the
# endpoint tangent is the direction from the endpoint pole to the
# adjacent pole; the handle swings that pole around the endpoint,
# keeping its distance (a pure tangent-direction control — dragging
# the pole itself, in the stock editor, changes the distance too).
# A rebuild is delGeometry + addGeometry: setGeometry/movePoint do
# not exist in this build (S3), and a rebuild is 0.7 ms (probed) —
# cheap enough to run on every handle-drag mouse move. addGeometry
# reuses the freed geo id, and the only constraint a rebuild can
# drop is the origin Coincident, which the rebuild re-adds.

SPLINE_HANDLE_FRAC = 1.0 / 3.0
SPLINE_HANDLE_EXTEND = 1.6


def _spline_points_ok(points):
    """>= 2 points, no two consecutive (near-)duplicates."""
    try:
        pts = [App.Vector(p) for p in points]
    except Exception:
        return None
    if len(pts) < 2:
        return None
    for i in range(1, len(pts)):
        if (pts[i].sub(pts[i - 1])).Length < 1e-9:
            return None
    return pts


def fit_spline_curve(points, tangents=None):
    """Interpolating BSplineCurve through the points, or None.

    ``tangents`` maps a point index to a tangent Vector: 0 and
    len(points)-1 are the endpoint tangents, interior keys are
    per-point tangents. A tangent is honoured exactly — direction
    AND magnitude (magnitude is the intensity, Modern-style).

    Two binding facts shape this (probed, BSplineCurvePyImp.cpp
    interpolate): (1) when InitialTangent/FinalTangent are both
    given, the per-point Tangents list is IGNORED — so tangents
    always go through the Tangents/TangentFlags list, one entry
    per point; (2) the list is only honoured with Scale=False —
    with the default Scale=True OCC rescales every tangent and
    the magnitude (intensity) is lost. Unset entries take the
    natural direction at that point at 1/3 of the adjacent chord
    (the Modern default handle length). No tangents at all returns
    the plain interpolation."""
    pts = _spline_points_ok(points)
    if pts is None:
        return None
    try:
        plain = Part.BSplineCurve()
        plain.interpolate(pts)
    except Exception:
        return None
    tan = dict(tangents or {})
    if not tan:
        return plain
    n = len(pts)
    try:
        knots = plain.getKnots()
        nat_dir = []
        for i in range(n):
            d = plain.tangent(knots[i])[0]
            if d.Length < 1e-12:
                return plain
            nat_dir.append(d * (1.0 / d.Length))
    except Exception:
        return plain
    for i, t in tan.items():
        try:
            if App.Vector(t).Length < 1e-12:
                return plain
        except Exception:
            return plain
    try:
        tlist = []
        flags = []
        for i in range(n):
            if i in tan:
                tlist.append(App.Vector(tan[i]))
            else:
                if i == 0:
                    chord = (pts[1].sub(pts[0])).Length
                elif i == n - 1:
                    chord = (pts[-1].sub(pts[-2])).Length
                else:
                    chord = min((pts[i].sub(pts[i - 1])).Length,
                                (pts[i + 1].sub(pts[i])).Length)
                tlist.append(nat_dir[i] * (chord * SPLINE_HANDLE_FRAC))
            flags.append(True)
        out = Part.BSplineCurve()
        out.interpolate(Points=pts, PeriodicFlag=False,
                        Tolerance=1e-6, Tangents=tlist,
                        TangentFlags=flags, Scale=False)
        return out
    except Exception:
        return plain


def control_spline_curve(poles):
    """BSplineCurve built from control poles, or None. Degree is
    min(3, n-1): cubic for 4+ poles, quadratic for 3, linear for 2."""
    pts = _spline_points_ok(poles)
    if pts is None:
        return None
    try:
        out = Part.BSplineCurve()
        out.buildFromPoles(pts, False, min(3, len(pts) - 1))
        return out
    except Exception:
        return None


def spline_natural_tangents(points):
    """(start_dir, end_dir) unit tangents of the plain interpolation
    through the points, or None."""
    pts = _spline_points_ok(points)
    if pts is None:
        return None
    try:
        curve = Part.BSplineCurve()
        curve.interpolate(pts)
        s = curve.tangent(curve.FirstParameter)[0]
        e = curve.tangent(curve.LastParameter)[0]
        if s.Length < 1e-12 or e.Length < 1e-12:
            return None
        return (s * (1.0 / s.Length), e * (1.0 / e.Length))
    except Exception:
        return None


def spline_handle_points_fitpoint(points, tangents=None):
    """{"start": (anchor, handle), "end": (anchor, handle)} for a
    fit-point spline. A set tangent keeps its own magnitude
    (intensity); an unset one takes the natural direction at 1/3
    of the adjacent chord — the Illustrator/Modern default."""
    pts = _spline_points_ok(points)
    if pts is None:
        return None
    tan = dict(tangents or {})
    nat = spline_natural_tangents(pts)
    if nat is None:
        return None
    t0 = tan.get(0)
    if t0 is None:
        t0 = nat[0] * ((pts[1].sub(pts[0])).Length
                       * SPLINE_HANDLE_FRAC)
    else:
        try:
            t0 = App.Vector(t0)
        except Exception:
            return None
    t1 = tan.get(len(pts) - 1)
    if t1 is None:
        t1 = nat[1] * ((pts[-1].sub(pts[-2])).Length
                       * SPLINE_HANDLE_FRAC)
    else:
        try:
            t1 = App.Vector(t1)
        except Exception:
            return None
    if t0.Length < 1e-12 or t1.Length < 1e-12:
        return None
    return {"start": (App.Vector(pts[0]), App.Vector(pts[0]).add(t0)),
            "end": (App.Vector(pts[-1]), App.Vector(pts[-1]).add(t1))}


def spline_handle_points_controlpoint(poles):
    """{"start": (anchor, handle), "end": (anchor, handle)} for a
    control-point spline. The handle end sits beyond the adjacent
    pole on the endpoint-tangent ray (1.6x the pole distance), so
    the handle is a distinct grab target from the pole itself."""
    pts = _spline_points_ok(poles)
    if pts is None:
        return None
    try:
        d0 = pts[1].sub(pts[0])
        d1 = pts[-2].sub(pts[-1])
        if d0.Length < 1e-12 or d1.Length < 1e-12:
            return None
        h0 = App.Vector(pts[0]).add(d0 * SPLINE_HANDLE_EXTEND)
        h1 = App.Vector(pts[-1]).add(d1 * SPLINE_HANDLE_EXTEND)
    except Exception:
        return None
    return {"start": (App.Vector(pts[0]), h0),
            "end": (App.Vector(pts[-1]), h1)}


def spline_passes_through(curve, points, tol=1e-6):
    """True when the curve passes through every point (within tol).
    Uses Curve.parameter() — the parameter of the point projected
    on the curve — falling back to a dense discretisation."""
    try:
        pts = [App.Vector(p) for p in points]
    except Exception:
        return False
    try:
        for p in pts:
            u = curve.parameter(p)
            if (curve.value(u).sub(p)).Length > tol:
                return False
        return True
    except Exception:
        pass
    try:
        samples = curve.discretize(Number=200)
        for p in pts:
            if min((s.sub(p)).Length for s in samples) > 1e-3:
                return False
        return True
    except Exception:
        return False


def _add_spline_origin(sketch, geo):
    """Coincident the spline's start point to the origin. Best
    effort — a failure never blocks the placement."""
    try:
        sketch.addConstraint(Sketcher.Constraint(
            "Coincident", geo, 1, -1, 1))
    except Exception:
        pass


def add_spline_fitpoint(sketch, points, tangents=None,
                        origin_snap=False):
    """Place a fit-point spline: interpolating BSpline + solve.
    origin_snap pins the start point to the origin. Returns
    {"kind", "geo", "points", "tangents", "origin"} or None."""
    curve = fit_spline_curve(points, tangents)
    if curve is None:
        return None
    pts = [App.Vector(p) for p in points]
    try:
        geo = sketch.addGeometry(curve, False)
    except Exception:
        return None
    origin = False
    if origin_snap:
        try:
            if pts[0].Length < 1e-9:
                _add_spline_origin(sketch, geo)
                origin = True
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "fit-point", "geo": geo, "points": pts,
            "tangents": dict(tangents or {}), "origin": origin}


def add_spline_controlpoint(sketch, poles, origin_snap=False):
    """Place a control-point spline: BSpline from poles + solve.
    origin_snap pins the first pole to the origin. Returns
    {"kind", "geo", "points", "tangents", "origin"} or None."""
    curve = control_spline_curve(poles)
    if curve is None:
        return None
    pts = [App.Vector(p) for p in poles]
    try:
        geo = sketch.addGeometry(curve, False)
    except Exception:
        return None
    origin = False
    if origin_snap:
        try:
            if pts[0].Length < 1e-9:
                _add_spline_origin(sketch, geo)
                origin = True
        except Exception:
            pass
    try:
        sketch.solve()
    except Exception:
        pass
    return {"kind": "control-point", "geo": geo, "points": pts,
            "tangents": {}, "origin": origin}


def rebuild_spline_fitpoint(sketch, geo_id, points, tangents=None,
                            origin_snap=False):
    """Rebuild a fit-point spline in place: delGeometry + addGeometry
    (the freed geo id is reused, and the origin Coincident is
    re-added when the start point is origin-snapped — a rebuild
    drops the constraints on the deleted geometry). Returns the new
    record or None."""
    try:
        sketch.delGeometry(geo_id)
    except Exception:
        return None
    return add_spline_fitpoint(sketch, points, tangents,
                               origin_snap)


def rebuild_spline_controlpoint(sketch, geo_id, poles,
                                origin_snap=False):
    """Rebuild a control-point spline in place (same del+add
    pattern as rebuild_spline_fitpoint). Returns the new record
    or None."""
    try:
        sketch.delGeometry(geo_id)
    except Exception:
        return None
    return add_spline_controlpoint(sketch, poles, origin_snap)


# ---------------------------------------------------------------------------
# S7 constraints I: the missing three (emulation first). Headless-safe.
#
# Modern's 12 sketch constraints against stock Sketcher (plan §2,
# rows K1–K12): 9 exist as stock types, 3 are missing. The clone
# ships emulations for two of the three and records the third as an
# App piece:
#   Concentric  -> Coincident on the two centers (PointPos 3)
#   Colinear    -> Parallel + PointOnObject
#   Curvature (G2) -> NO emulation; App piece C-SK1, shown disabled
#                     with the reason in the panel, never claimed.
# Fixed is stock Block under a Modern name; Midpoint is 3-point
# Symmetric (the stock line-center hover suggestion is the GUI
# half, in the manager below).
#
# Hard rule (probed 2026-12-07, S7): an INVALID Sketcher.Constraint
# construction — an unknown type string ("HorVer" is NOT a type, it
# is a command-level 45-degree rule) or a wrong arity — raises a C++
# exception that escapes `except BaseException` and aborts the whole
# FreeCADCmd script / session. It does NOT raise a catchable Python
# error. Every apply function below therefore validates the key, the
# geo ids, the geo types and the point positions in Python BEFORE
# constructing anything; a bad input is a ValueError from the
# validation, never a constructor call. The same rule applies to
# getPoint: pos 3 is only a point on circle/arc/ellipse (S5 finding)
# — never ask for it on a line.
# ---------------------------------------------------------------------------

# PointPos 3 (mid/center) is a real point only on these geometry
# types (S5 finding: on a LineSegment it is malformed, rc -5).
_S7_CENTER_TYPES = ("Part::GeomCircle", "Part::GeomArcOfCircle",
                    "Part::GeomEllipse")
_S7_LINE_TYPE = "Part::GeomLineSegment"

# Solver return codes (SketchAnalysis.h:43-51, probed S5).
_S7_RC_TEXT = {
    -1: "solver error",
    -2: "redundant",
    -3: "conflicting",
    -4: "over-constrained",
    -5: "malformed",
    -6: "invalid geometry",
}

CURVATURE_UNAVAILABLE = (
    "Curvature is not available yet \u2014 sketches cannot hold "
    "a curvature (G2) constraint in this version.")

# What each pick kind means in a prompt ("pick a ...").
_S7_PICK_WHAT = {
    "point": "a point",
    "line": "a line",
    "geo": "geometry",
    "point_or_line": "a point, or a line",
    "geo_or_point": "geometry, or a point",
}


def modern_constraint_catalog():
    """The 12 Modern sketch constraints as the clone presents them.

    One entry per Modern constraint (plan §S7 DoD). "stock" is the
    stock Sketcher type the entry maps to (None = emulation or
    unavailable); "emulation" is the label shown in the panel for
    the emulated ones — never hidden; "unavailable" is the reason
    shown for Curvature. "picks" is the pick plan the manager
    follows: "point" = a point ref, "line" = a LineSegment,
    "geo" = any geometry, "point_or_line" / "geo_or_point" = a
    point ref first, else the nearest geometry. A fresh list per
    call, so callers cannot mutate shared state.
    """
    return [
        {"key": "horver", "modern": "Horizontal / Vertical",
         "stock": "Horizontal|Vertical", "emulation": None,
         "picks": ("line",),
         "hint": "Pick a line — Horizontal or Vertical by the 45° rule."},
        {"key": "coincident", "modern": "Coincident",
         "stock": "Coincident", "emulation": None,
         "picks": ("point", "point_or_line"),
         "hint": "Pick two points — or a point, then a line "
                 "(point on line)."},
        {"key": "tangent", "modern": "Tangent",
         "stock": "Tangent", "emulation": None,
         "picks": ("geo_or_point", "geo_or_point"),
         "hint": "Pick two curves — or two endpoints for endpoint "
                 "tangency."},
        {"key": "equal", "modern": "Equal",
         "stock": "Equal", "emulation": None,
         "picks": ("geo", "geo"),
         "hint": "Pick two curves of equal length / radius."},
        {"key": "perpendicular", "modern": "Perpendicular",
         "stock": "Perpendicular", "emulation": None,
         "picks": ("geo", "geo"),
         "hint": "Pick two lines."},
        {"key": "parallel", "modern": "Parallel",
         "stock": "Parallel", "emulation": None,
         "picks": ("geo", "geo"),
         "hint": "Pick two lines."},
        {"key": "fixed", "modern": "Fixed",
         "stock": "Block", "emulation": None,
         "picks": ("geo",),
         "hint": "Pick geometry to lock in place."},
        {"key": "midpoint", "modern": "Midpoint",
         "stock": None, "emulation": "3-point Symmetric",
         "picks": ("point_or_line", "point_or_line"),
         "hint": "Pick a point, then a line — the point becomes the "
                 "line's midpoint (3-point Symmetric). Either order "
                 "works."},
        {"key": "concentric", "modern": "Concentric",
         "stock": None, "emulation": "Coincident on centers",
         "picks": ("geo", "geo"),
         "hint": "Pick two circles, arcs or ellipses — their centers "
                 "coincide."},
        {"key": "colinear", "modern": "Colinear",
         "stock": None, "emulation": "Parallel + PointOnObject",
         "picks": ("geo", "geo"),
         "hint": "Pick two lines — Parallel plus a point-on-line."},
        {"key": "symmetric", "modern": "Symmetry",
         "stock": "Symmetric", "emulation": None,
         "picks": ("point", "point", "line"),
         "hint": "Pick two points, then the symmetry line."},
        {"key": "curvature", "modern": "Curvature (G2)",
         "stock": None, "emulation": None,
         "unavailable": CURVATURE_UNAVAILABLE,
         "picks": (),
         "hint": "Not available yet."},
    ]


# S14b: stock pixmap per constraint key for the palette buttons.
# Curvature has none — no G2 icon exists in stock (C-SK1) and the
# row is disabled with the reason, so it stays text-only; that is
# the one documented exception to the S14b DoD.  Midpoint and
# concentric take the icon of the stock type their emulation uses
# (Symmetric / Coincident); colinear takes Parallel.
_S14B_CONSTRAINT_ICONS = {
    "horver": "Constraint_Horizontal",
    "coincident": "Constraint_PointOnPoint",
    "tangent": "Constraint_Tangent",
    "equal": "Constraint_EqualLength",
    "perpendicular": "Constraint_Perpendicular",
    "parallel": "Constraint_Parallel",
    "fixed": "Constraint_Block",
    "midpoint": "Constraint_Symmetric",
    "concentric": "Constraint_PointOnPoint",
    "colinear": "Constraint_Parallel",
    "symmetric": "Constraint_Symmetric",
}


def _s14b_icon(name):
    """QIcon for a stock pixmap name, or None (no Gui, or the name
    does not resolve).  Headless-safe."""
    if not name or Gui is None:
        return None
    try:
        icon = Gui.getIcon(name)
        if icon is None or icon.isNull():
            return None
        return icon
    except Exception:
        return None


def _s14b_constraint_icon(key):
    """QIcon for a palette constraint button, or None (no Gui, or
    no icon exists for the key — Curvature)."""
    return _s14b_icon(_S14B_CONSTRAINT_ICONS.get(key))


def _s7_catalog_entry(key):
    """Catalogue entry for ``key``; ValueError on an unknown key."""
    for entry in modern_constraint_catalog():
        if entry["key"] == key:
            return entry
    raise ValueError("unknown Modern constraint %r" % (key,))


def _s7_geo(sketch, geo_id):
    """Geometry object for ``geo_id``; ValueError when it is not
    a geometry of this sketch."""
    try:
        geos = sketch.Geometry
    except Exception:
        raise ValueError("no sketch geometry")
    if not isinstance(geo_id, int) or isinstance(geo_id, bool) \
            or geo_id < 0 or geo_id >= len(geos):
        raise ValueError("no geometry %r" % (geo_id,))
    return geos[geo_id]


def _s7_geo_type(sketch, geo_id):
    return _s7_geo(sketch, geo_id).TypeId


def _s7_point_ok(sketch, geo_id, pos_id):
    """Whether (geo, pos) is a real sketch point. pos 1/2 are the
    endpoints of any geometry; pos 3 is a point only on
    circle/arc/ellipse; (-1, 1) is the origin."""
    if geo_id == -1 and pos_id == 1:
        return True
    if pos_id in (1, 2):
        _s7_geo(sketch, geo_id)
        return True
    if pos_id == 3:
        return _s7_geo_type(sketch, geo_id) in _S7_CENTER_TYPES
    return False


def _s7_pick_point(sketch, pick):
    """(geo, pos) from a ("point", (geo, pos)) pick, validated."""
    if not isinstance(pick, tuple) or len(pick) != 2 \
            or pick[0] != "point":
        raise ValueError("expected a point pick, got %r" % (pick,))
    ref = pick[1]
    if not isinstance(ref, tuple) or len(ref) != 2:
        raise ValueError("bad point ref %r" % (ref,))
    geo_id, pos_id = ref
    if not _s7_point_ok(sketch, geo_id, pos_id):
        raise ValueError("not a sketch point: %r" % (ref,))
    return (geo_id, pos_id)


def _s7_pick_geo(sketch, pick, types=None):
    """geo id from a ("geo", gid) pick, optionally type-checked."""
    if not isinstance(pick, tuple) or len(pick) != 2 \
            or pick[0] != "geo":
        raise ValueError("expected a geometry pick, got %r" % (pick,))
    geo_id = pick[1]
    t = _s7_geo_type(sketch, geo_id)
    if types is not None and t not in types:
        raise ValueError("geometry %d is %s, not %s"
                         % (geo_id, t, " / ".join(types)))
    return geo_id


def _s7_line_angle_deg(sketch, geo_id):
    """Direction of a LineSegment in [0, 180) degrees (a line has
    no direction, so 10° and 190° are the same line)."""
    g = _s7_geo(sketch, geo_id)
    try:
        d = App.Vector(g.EndPoint).sub(App.Vector(g.StartPoint))
    except Exception:
        raise ValueError("geometry %d has no endpoints" % geo_id)
    if d.Length < 1e-9:
        raise ValueError("geometry %d is a zero-length line" % geo_id)
    ang = _math.degrees(_math.atan2(d.y, d.x)) % 180.0
    return ang


def _s7_rollback(sketch, indices):
    """Delete the just-added constraints (reverse order) and
    re-solve. Best effort — never raises."""
    try:
        for idx in sorted(indices, reverse=True):
            try:
                sketch.delConstraint(idx)
            except Exception:
                pass
        sketch.solve()
    except Exception:
        pass


def _s7_rc_message(key, rc):
    """Human reason for a non-zero solve rc after an apply."""
    text = _S7_RC_TEXT.get(rc, "solver rc %d" % rc)
    return ("%s — %s; nothing added" % (key, text))


def _s7_build_constraints(sketch, key, refs):
    """The Sketcher.Constraint objects for one Modern constraint.

    Every input is validated in Python before anything is
    constructed (see the hard rule above). Returns the list of
    constraints to add (one for the direct types, two for the
    Colinear emulation). Raises ValueError with the reason on any
    bad input; constructs nothing in that case.
    """
    entry = _s7_catalog_entry(key)
    if key == "curvature":
        raise ValueError(CURVATURE_UNAVAILABLE)
    plan = entry.get("picks") or ()
    if len(refs) != len(plan):
        raise ValueError("%s needs %d picks, got %d"
                         % (entry["modern"], len(plan), len(refs)))
    if key == "horver":
        gid = _s7_pick_geo(sketch, refs[0], (_S7_LINE_TYPE,))
        ang = _s7_line_angle_deg(sketch, gid)
        # The stock HorVer command's 45-degree rule (plan §2 K1):
        # within 45° of horizontal -> Horizontal, else Vertical;
        # exactly 45° goes Horizontal (documented tie-break).
        ctype = "Horizontal" if (ang <= 45.0 or ang >= 135.0) \
            else "Vertical"
        return [Sketcher.Constraint(ctype, gid)]
    if key == "coincident":
        p1 = _s7_pick_point(sketch, refs[0])
        if refs[1][0] == "point":
            p2 = _s7_pick_point(sketch, refs[1])
            return [Sketcher.Constraint("Coincident",
                                        p1[0], p1[1], p2[0], p2[1])]
        gid = _s7_pick_geo(sketch, refs[1])
        # Point-on-line is its own stock type (PointOnObject);
        # Coincident has no (geo, pos, geo) constructor form.
        return [Sketcher.Constraint("PointOnObject",
                                    p1[0], p1[1], gid)]
    if key == "tangent":
        a, b = refs
        if a[0] == "point" and b[0] == "point":
            p1 = _s7_pick_point(sketch, a)
            p2 = _s7_pick_point(sketch, b)
            if p1[0] == p2[0]:
                raise ValueError(
                    "endpoint tangency needs two different geometries")
            return [Sketcher.Constraint("Tangent",
                                        p1[0], p1[1], p2[0], p2[1])]
        g1 = _s7_pick_geo(sketch, a) if a[0] == "geo" \
            else _s7_pick_point(sketch, a)[0]
        g2 = _s7_pick_geo(sketch, b) if b[0] == "geo" \
            else _s7_pick_point(sketch, b)[0]
        if g1 == g2:
            raise ValueError("tangent needs two different geometries")
        return [Sketcher.Constraint("Tangent", g1, g2)]
    if key == "equal":
        g1 = _s7_pick_geo(sketch, refs[0])
        g2 = _s7_pick_geo(sketch, refs[1])
        if g1 == g2:
            raise ValueError("equal needs two different geometries")
        return [Sketcher.Constraint("Equal", g1, g2)]
    if key == "perpendicular":
        g1 = _s7_pick_geo(sketch, refs[0], (_S7_LINE_TYPE,))
        g2 = _s7_pick_geo(sketch, refs[1], (_S7_LINE_TYPE,))
        if g1 == g2:
            raise ValueError(
                "perpendicular needs two different lines")
        return [Sketcher.Constraint("Perpendicular", g1, g2)]
    if key == "parallel":
        g1 = _s7_pick_geo(sketch, refs[0], (_S7_LINE_TYPE,))
        g2 = _s7_pick_geo(sketch, refs[1], (_S7_LINE_TYPE,))
        if g1 == g2:
            raise ValueError("parallel needs two different lines")
        return [Sketcher.Constraint("Parallel", g1, g2)]
    if key == "fixed":
        gid = _s7_pick_geo(sketch, refs[0])
        return [Sketcher.Constraint("Block", gid)]
    if key == "midpoint":
        # Either order: one point pick + one line pick.
        point_ref = None
        line_geo = None
        for pick in refs:
            if pick[0] == "point":
                point_ref = _s7_pick_point(sketch, pick)
            else:
                line_geo = _s7_pick_geo(sketch, pick, (_S7_LINE_TYPE,))
        if point_ref is None or line_geo is None:
            raise ValueError(
                "midpoint needs one point and one line")
        if point_ref[0] == line_geo and point_ref[1] in (1, 2):
            raise ValueError(
                "the point is the line's own endpoint — it cannot "
                "be its midpoint")
        return [Sketcher.Constraint("Symmetric",
                                    line_geo, 1, line_geo, 2,
                                    point_ref[0], point_ref[1])]
    if key == "concentric":
        g1 = _s7_pick_geo(sketch, refs[0], _S7_CENTER_TYPES)
        g2 = _s7_pick_geo(sketch, refs[1], _S7_CENTER_TYPES)
        if g1 == g2:
            raise ValueError(
                "concentric needs two different geometries")
        return [Sketcher.Constraint("Coincident", g1, 3, g2, 3)]
    if key == "colinear":
        g1 = _s7_pick_geo(sketch, refs[0], (_S7_LINE_TYPE,))
        g2 = _s7_pick_geo(sketch, refs[1], (_S7_LINE_TYPE,))
        if g1 == g2:
            raise ValueError("colinear needs two different lines")
        return [Sketcher.Constraint("Parallel", g1, g2),
                Sketcher.Constraint("PointOnObject", g1, 1, g2)]
    if key == "symmetric":
        p1 = _s7_pick_point(sketch, refs[0])
        p2 = _s7_pick_point(sketch, refs[1])
        line_geo = _s7_pick_geo(sketch, refs[2], (_S7_LINE_TYPE,))
        return [Sketcher.Constraint("Symmetric",
                                    p1[0], p1[1], p2[0], p2[1],
                                    line_geo)]
    raise ValueError("unknown Modern constraint %r" % (key,))


def _s7_note(key, cons):
    """Status note for a successful apply (what was applied, and
    the emulation label where one was used)."""
    entry = _s7_catalog_entry(key)
    name = entry["modern"]
    if entry.get("emulation"):
        return "%s applied" % name
    if key == "horver":
        return "%s applied (45° rule)" % cons[0].Type
    if key == "fixed":
        return "Fixed applied"
    if key == "coincident" and cons[0].Type == "PointOnObject":
        return "Point on line applied"
    return "%s applied" % name


def apply_modern_constraint(sketch, key, refs):
    """Apply one Modern constraint (or its emulation) to ``refs``.

    ``refs``: list of ("point", (geo, pos)) | ("geo", geo_id)
    picks, in the catalogue's pick order (midpoint is
    order-insensitive). Returns {"indices", "rc", "note"} on
    success (solve rc 0). Raises ValueError with the reason on any
    failure — and leaves the sketch unchanged: constraints added
    by a failed apply are deleted in reverse order and the sketch
    is re-solved, so a redundant / conflicting / invalid apply is
    a no-op with a reason, never a half-applied constraint.
    """
    cons = _s7_build_constraints(sketch, key, refs)
    added = []
    try:
        for con in cons:
            idx = sketch.addConstraint(con)
            if idx is None or idx < 0:
                raise ValueError("addConstraint refused %s"
                                 % (key,))
            added.append(idx)
    except Exception as exc:
        _s7_rollback(sketch, added)
        if isinstance(exc, ValueError):
            raise
        raise ValueError("%s — could not add (%s)"
                         % (key, exc))
    rc = sketch.solve()
    if rc != 0:
        _s7_rollback(sketch, added)
        raise ValueError(_s7_rc_message(key, rc))
    return {"indices": added, "rc": 0,
            "note": _s7_note(key, cons)}


def constraint_phase_prompt(key, picks):
    """Prompt text for a constraint-apply mode at ``picks`` so far."""
    entry = _s7_catalog_entry(key)
    plan = entry.get("picks") or ()
    n = len(picks)
    if n == 0:
        return entry["hint"]
    if n < len(plan):
        kind = plan[n]
        return ("Picked %d of %d — now pick %s."
                % (n, len(plan), _S7_PICK_WHAT.get(kind, "geometry")))
    return entry["hint"]


def nearest_geo_ref(sketch, target, tolerance=2.0):
    """(geo_id, distance) of the nearest sketch geometry to
    ``target`` (mm), by point-to-curve distance (distToShape) —
    lines, circles, arcs, ellipses, splines. None beyond
    tolerance. Degenerate (empty) shapes are skipped: an empty
    BSpline's toShape reports distance 0.0 (probed S7) and must
    not win every pick."""
    try:
        t = App.Vector(target)
        tol = float(tolerance)
    except Exception:
        return None
    try:
        geos = sketch.Geometry
    except Exception:
        return None
    best = None
    for gid, g in enumerate(geos):
        try:
            sh = g.toShape()
        except Exception:
            continue
        try:
            if sh is None or sh.isNull() or not sh.Edges:
                continue
        except Exception:
            continue
        try:
            d = Part.Vertex(t).distToShape(sh)[0]
        except Exception:
            continue
        if d <= tol and (best is None or d < best[1]):
            best = (gid, d)
    return best


def nearest_center_ref(sketch, target, tolerance=1.0):
    """(geo_id, 3) of the circle/arc/ellipse whose CENTER is
    nearest ``target`` (mm), or None. The constraint tools'
    center pick: clicking near a circle's center picks the
    center point (nearest_point_ref only sees endpoints)."""
    try:
        t = App.Vector(target)
        tol = float(tolerance)
    except Exception:
        return None
    try:
        geos = sketch.Geometry
    except Exception:
        return None
    best = None
    for gid, g in enumerate(geos):
        try:
            if g.TypeId not in _S7_CENTER_TYPES:
                continue
            c = App.Vector(g.Center)
        except Exception:
            continue
        try:
            d = (c.sub(t)).Length
        except Exception:
            continue
        if d <= tol and (best is None or d < best[1]):
            best = ((gid, 3), d)
    return best[0] if best is not None else None


def line_center_point(sketch, geo_id):
    """Midpoint of a LineSegment, or None."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        return None
    if g.TypeId != _S7_LINE_TYPE:
        return None
    try:
        a = App.Vector(g.StartPoint)
        b = App.Vector(g.EndPoint)
        return a.add(b) * 0.5
    except Exception:
        return None


def nearest_line_center(sketch, target, tolerance=2.0):
    """(geo_id, distance) of the LineSegment whose CENTRE is
    nearest ``target`` (mm), or None. The Midpoint tool's
    line-center hover suggestion (stock DrawSketchHandler.cpp
    suggests Symmetric when hovering a line centre)."""
    try:
        t = App.Vector(target)
        tol = float(tolerance)
    except Exception:
        return None
    try:
        geos = sketch.Geometry
    except Exception:
        return None
    best = None
    for gid, g in enumerate(geos):
        try:
            if g.TypeId != _S7_LINE_TYPE:
                continue
            c = line_center_point(sketch, gid)
            if c is None:
                continue
            d = (c.sub(t)).Length
        except Exception:
            continue
        if d <= tol and (best is None or d < best[1]):
            best = (gid, d)
    return best


# ---------------------------------------------------------------------------
# S10: modify tools — Trim / Extend / Break (headless-safe)
# ---------------------------------------------------------------------------
# Plan §S10 (M1/M2/M6): Trim and Break match stock (verify + wire in);
# Extend differs — stock is drag-only, the clone adds
# click-to-extend-to-next-geometry. All three drive the stock App
# methods (sketch.trim / .extend / .split) through the clone's own
# pick + transaction pattern (S3 precedent: the clone never drives
# stock handlers). No recompute here; the caller recomputes.
# Stock facts (probed 2026-12-07 on the 26.3 binary):
# - trim(geo, point) removes the segment containing the point, up to
#   the nearest intersections; a lone edge is removed whole; trimming
#   at an endpoint removes up to the first intersection; a middle trim
#   splits the edge (original id keeps the first piece, the second
#   piece is appended).
# - extend(geo, increment, end_pos) extends BY a length from start
#   (1) / end (2) — there is no extend-to-target in App, so the clone
#   computes the increment from the next intersecting geometry.
# - split(geo, point) splits at the point but RAISES at an endpoint
#   (CADKernelError U1 == U2) — Break guards endpoints.
# - extend works even with a coincident-constrained endpoint (probe:
#   the end moved to the target, solve 0, sketch Up-to-date).

S10_PICK_TOL_MM = 2.0
S10_BREAK_ENDPOINT_TOL_MM = 1.0
S10_EXTEND_TARGET_EPS_MM = 1e-4
S10_EXTEND_TYPES = ("Part::GeomLineSegment", "Part::GeomArcOfCircle")


def _s10_geo_endpoints(sketch, geo_id):
    """(start, end) App.Vectors of a LineSegment / ArcOfCircle, or
    None for closed or endpoint-less geometry."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        return None
    try:
        if g.TypeId not in ("Part::GeomLineSegment",
                            "Part::GeomArcOfCircle"):
            return None
        return (App.Vector(g.StartPoint), App.Vector(g.EndPoint))
    except Exception:
        return None


def _s10_nearest_end(sketch, geo_id, point):
    """(end_pos, distance) of the nearer endpoint of geo_id to
    point (end_pos 1 = start, 2 = end, Sketcher PointPos), or None
    for endpoint-less geometry."""
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is None:
        return None
    try:
        t = App.Vector(point)
        d0 = (t.sub(ends[0])).Length
        d1 = (t.sub(ends[1])).Length
    except Exception:
        return None
    return (1, d0) if d0 <= d1 else (2, d1)


def trim_edge(sketch, geo_id, point):
    """Trim geo_id at point (App trim semantics: the segment
    containing the point is removed up to the nearest
    intersections; a lone edge is removed whole). Returns (True,
    projected_point) or (False, reason). Raises ValueError for a
    bad geo id or a point off the geometry. Caller owns the
    transaction."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        raise ValueError("no geometry %r" % (geo_id,))
    try:
        sh = g.toShape()
    except Exception:
        raise ValueError("geometry %d has no shape" % geo_id)
    dist, closest = _s8_closest_point_on_shape(sh, point)
    if dist is None or closest is None or dist > S10_PICK_TOL_MM:
        raise ValueError("point is not on the edge")
    try:
        sketch.trim(geo_id, closest)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "trim failed (%s)" % exc
    return True, closest


def extend_target(sketch, geo_id, end_pos):
    """The next geometry the picked end of geo_id extends to.
    end_pos: 1 = start, 2 = end (Sketcher PointPos). Returns
    ({"increment", "point", "target_geo", "end_pos"}, None) or
    (None, reason). Lines and arcs only.
    Lines: the ray is the edge's outward direction at the picked
    end, and the increment is the length to the nearest real
    intersection with another geometry's bounded shape (the
    infinite-curve intersection is validated with distToShape, and
    anything at the endpoint itself — e.g. the corner the end
    already sits on — is skipped).
    Arcs: App extend is ANGLE-based (setRange(start - inc, end) /
    (start, end + inc) — probed 2026-12-07: extend(arc, 20, start)
    moved the start by 20 rad, i.e. 65.9 deg), so the target is
    where the arc's full CIRCLE meets another geometry, and the
    increment is the angular delta from the picked end to that
    point in the extension direction (CCW past the end, CW before
    the start). A point on the tangent line but off the circle is
    NOT a target — the arc grows along its own curvature."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        return None, "no geometry %r" % (geo_id,)
    if g.TypeId not in S10_EXTEND_TYPES:
        return None, "Extend works on lines and arcs"
    if end_pos not in (1, 2):
        return None, "bad end position %r" % (end_pos,)
    if g.TypeId == "Part::GeomLineSegment":
        return _s10_extend_target_line(sketch, geo_id, end_pos)
    return _s10_extend_target_arc(sketch, geo_id, end_pos)


def _s10_extend_target_line(sketch, geo_id, end_pos):
    """Line half of extend_target: tangent-ray search."""
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is None:
        return None, "no endpoints on geometry %d" % geo_id
    start, end = ends
    if end_pos == 1:
        origin = App.Vector(start)
        direction = start.sub(end)
    else:
        origin = App.Vector(end)
        direction = end.sub(start)
    try:
        length = direction.Length
        if length < 1e-12:
            return None, "zero-length edge"
        direction = direction * (1.0 / length)
    except Exception:
        return None, "no extension direction"
    try:
        # Part.Line takes TWO POINTS, not (point, direction): the
        # second argument is a point on the line. The old
        # Part.Line(origin, direction) built the line through the
        # origin and the unit-direction vector read as a point — a
        # diagonal that coincides with the true ray only when the
        # edge sits on the x-axis (which is why the headless core,
        # whose extend fixtures are all on y=0, passed while the
        # GUI fixture at y=140 picked the nearby circle instead
        # of the vertical target). Probed 2026-12-07:
        # Line((-70,140),(1,0,0)).Direction is (0.45,-0.89).
        ray = Part.Line(origin, origin + direction)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "no extension ray (%s)" % exc
    best = None
    for other_id, other in enumerate(sketch.Geometry):
        if other_id == geo_id:
            continue
        try:
            other_shape = other.toShape()
            curve = other_shape.Curve
        except Exception:
            continue
        try:
            hits = curve.intersect(ray)
        except Exception:
            continue
        for hit in hits or []:
            try:
                # Curve.intersect returns Part.Point objects (X/Y/Z,
                # no .Point attribute and no Vector conversion) —
                # read the coordinates, don't convert the object.
                p = App.Vector(hit.X, hit.Y, hit.Z)
            except Exception:
                continue
            along = (p.sub(origin)).dot(direction)
            if along <= S10_EXTEND_TARGET_EPS_MM:
                continue
            # The hit must lie ON the ray, not merely ahead of the
            # origin: Curve.intersect can return points on the
            # target curve that are off the ray (probed 2026-12-07:
            # a non-touching circle returned two of its own points
            # for the line). The perpendicular distance is the
            # check; along alone is not.
            try:
                if (p.sub(origin)).cross(direction).Length > 1e-4:
                    continue
            except Exception:
                continue
            try:
                d = other_shape.distToShape(Part.Vertex(p))[0]
            except Exception:
                continue
            if d > 1e-4:
                continue
            if best is None or along < best[0]:
                best = (along, App.Vector(p), other_id)
    if best is None:
        return None, "No geometry to extend to"
    return ({"increment": best[0], "point": best[1],
             "target_geo": best[2], "end_pos": end_pos}, None)


def _s10_extend_target_arc(sketch, geo_id, end_pos):
    """Arc half of extend_target: full-circle search. The increment
    is the angular delta (radians) from the picked end to the
    target point, in the extension direction."""
    try:
        g = sketch.Geometry[geo_id]
        center = App.Vector(g.Center)
        radius = float(g.Radius)
        axis = App.Vector(g.Axis)
        start_angle = float(g.FirstParameter)
        end_angle = float(g.LastParameter)
    except Exception:
        return None, "no circle on geometry %d" % geo_id
    if radius < 1e-12:
        return None, "zero-radius arc"
    try:
        circle = Part.Circle(center, axis, radius)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "no extension circle (%s)" % exc
    best = None
    for other_id, other in enumerate(sketch.Geometry):
        if other_id == geo_id:
            continue
        try:
            other_shape = other.toShape()
            curve = other_shape.Curve
        except Exception:
            continue
        try:
            hits = circle.intersect(curve)
        except Exception:
            continue
        for hit in hits or []:
            try:
                p = App.Vector(hit.X, hit.Y, hit.Z)
            except Exception:
                continue
            try:
                d = other_shape.distToShape(Part.Vertex(p))[0]
            except Exception:
                continue
            if d > 1e-4:
                continue
            ang = _math.atan2(p.y - center.y, p.x - center.x)
            if end_pos == 2:
                delta = (ang - end_angle) % (2.0 * _math.pi)
            else:
                delta = (start_angle - ang) % (2.0 * _math.pi)
            if delta <= 1e-9:
                continue
            if best is None or delta < best[0]:
                best = (delta, App.Vector(p), other_id)
    if best is None:
        return None, "No geometry to extend to"
    return ({"increment": best[0], "point": best[1],
             "target_geo": best[2], "end_pos": end_pos}, None)


def extend_edge(sketch, geo_id, end_pos):
    """Extend geo_id from end_pos to the next geometry. Returns
    (True, target_point) or (False, reason). Caller owns the
    transaction."""
    target, reason = extend_target(sketch, geo_id, end_pos)
    if target is None:
        return False, reason
    try:
        sketch.extend(geo_id, target["increment"], end_pos)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "extend failed (%s)" % exc
    # Verify the endpoint landed on the target (constraints can move
    # things; a miss is reported, not silently kept).
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is None:
        return False, "endpoints lost after extend"
    landed = ends[0] if end_pos == 1 else ends[1]
    if (landed.sub(target["point"])).Length > 0.01:
        return False, "the endpoint did not reach the target"
    return True, target["point"]


def break_edge(sketch, geo_id, point):
    """Split geo_id at point. Returns (True, split_point) or
    (False, reason). Raises ValueError for a bad geo id or a point
    off the geometry. The endpoint guard is load-bearing: App
    split RAISES at an endpoint. Caller owns the transaction."""
    try:
        g = sketch.Geometry[geo_id]
    except Exception:
        raise ValueError("no geometry %r" % (geo_id,))
    try:
        sh = g.toShape()
    except Exception:
        raise ValueError("geometry %d has no shape" % geo_id)
    dist, closest = _s8_closest_point_on_shape(sh, point)
    if dist is None or closest is None or dist > S10_PICK_TOL_MM:
        raise ValueError("point is not on the edge")
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is not None:
        for end_pt in ends:
            if (closest.sub(end_pt)).Length \
                    < S10_BREAK_ENDPOINT_TOL_MM:
                return False, ("pick a point along the edge, not "
                               "near an endpoint")
    try:
        sketch.split(geo_id, closest)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "break failed (%s)" % exc
    return True, closest


# ---------------------------------------------------------------------------
# S11: Offset / Sketch Fillet / Sketch Chamfer (headless-safe)
# ---------------------------------------------------------------------------
# Stock App API facts measured 2026-12-07 (26.3 binary, FreeCADCmd):
# - SketchObject has NO offset method and NO chamfer method. The
#   stock offset is DrawSketchHandlerOffset (Gui C++): it groups the
#   selection into connected wires and runs BRepOffsetAPI_MakeOffset
#   (join Arc or Intersection), then converts the result edges back
#   to sketch geometry (line/circle/arc/ellipse; B-spline TODO —
#   dropped). The clone mirrors that in Gui Python via
#   Shape.makeOffset2D(offset, join, openResult). Probed: closed
#   rect +5 -> 8 edges (join 0, Arc) / 4 lines (join 1 or 2);
#   open L-wire +5 openResult=True -> the single-sided offset
#   (3 edges join 0, 2 lines join 1/2); openResult=False -> a
#   7-edge ribbon (both sides). A single line does NOT offset via
#   makeOffset2D (BRepLib_FindSurface finds no plane for one line
#   — the same reason stock passes an explicit working plane) —
#   the clone offsets a lone line analytically. A lone arc/circle
#   DOES offset via makeOffset2D. makeOffset2D's sign is
#   wire-orientation dependent, so the clone offsets BOTH ways and
#   keeps the result nearer the cursor point. Join 2
#   (Intersection) is the Modern behaviour (sharp corners); 0
#   (Arc) is stock's default — the toggle is a follow-up, not v1.
# - sketch.fillet(g1, g2, p1, p2, radius, trim, create_corner,
#   chamfer) takes NO keyword arguments (positional only). It
#   REQUIRES a directly coincident point between the two
#   geometries (probed: two lines touching geometrically but with
#   no Coincident constraint raise ValueError) — the clone adds
#   the missing Coincident first (the fillet's own trim then
#   deletes the endpoint constraint, so the added one is
#   transient). chamfer=True keeps the fillet arc as CONSTRUCTION
#   geometry and adds the chamfer line between the tangent points
#   (probed: the arc and the line share endpoints; the arc is
#   construction, not a duplicate). For a chamfer distance d at a
#   corner of angle theta the fillet radius is d*tan(theta/2)
#   (tangent distance = radius/tan(theta/2)). An oversized fillet
#   radius does NOT fail in App — it EXTENDS the lines past the
#   corner (probed: r=30 on a 40x20 rect extended a line to
#   y=30) — so the clone validates the radius against the
#   available edge length first and refuses with the max.
# - Part.Wire reorients edges as needed (probed: a reversed
#   second edge still builds the right wire); Part.Line takes TWO
#   POINTS, not (point, direction) (the S10 lesson, again).

S11_PICK_TOL_MM = 2.0
S11_CHAIN_TOL_MM = 1e-3
S11_CORNER_TOL_MM = 0.01
S11_OFFSET_TYPES = ("Part::GeomLineSegment", "Part::GeomArcOfCircle",
                    "Part::GeomCircle")
S11_OFFSET_JOIN = 2
S11_OFFSET_MIN_MM = 0.01


def chain_walk(sketch, geo_id):
    """Walk the connected chain containing geo_id. Returns
    ({"geos": [ids in walk order], "closed": bool,
      "legs": [(geo, entry, exit), ...]}, None) or (None, reason).
    Legs are in walk order; entry/exit are App.Vectors in the walk
    direction. Lines and arcs only; a lone circle is its own closed
    chain. Endpoints meet within S11_CHAIN_TOL_MM. At a branching
    junction the nearest endpoint wins."""
    try:
        seed = sketch.Geometry[geo_id]
    except Exception:
        return None, "no geometry %r" % (geo_id,)
    if seed.TypeId not in S11_OFFSET_TYPES:
        return None, "Offset works on lines, arcs and circles"
    if seed.TypeId == "Part::GeomCircle":
        return ({"geos": [geo_id], "closed": True, "legs": []}, None)
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is None:
        return None, "no endpoints on geometry %d" % geo_id
    try:
        geos = sketch.Geometry
    except Exception:
        return None, "no geometry"

    def _nearest_at(junction, visited):
        """(geo, entry, exit) of the unvisited line/arc with an
        endpoint nearest junction, or None."""
        best = None
        for gid, g in enumerate(geos):
            if gid in visited:
                continue
            if g.TypeId not in ("Part::GeomLineSegment",
                                "Part::GeomArcOfCircle"):
                continue
            e = _s10_geo_endpoints(sketch, gid)
            if e is None:
                continue
            for k in (0, 1):
                d = (App.Vector(e[k]).sub(junction)).Length
                if d <= S11_CHAIN_TOL_MM \
                        and (best is None or d < best[0]):
                    other = App.Vector(e[1 - k])
                    best = (d, gid, App.Vector(e[k]), other)
        if best is None:
            return None
        return (best[1], best[2], best[3])

    visited = {geo_id}
    legs_f = [(geo_id, App.Vector(ends[0]), App.Vector(ends[1]))]
    junction = App.Vector(ends[1])
    while True:
        nxt = _nearest_at(junction, visited)
        if nxt is None:
            break
        visited.add(nxt[0])
        legs_f.append(nxt)
        junction = App.Vector(nxt[2])
    back = []
    junction = App.Vector(ends[0])
    while True:
        nxt = _nearest_at(junction, visited)
        if nxt is None:
            break
        visited.add(nxt[0])
        # Walk order runs from the far end toward the seed: the
        # leg's entry is the far endpoint, its exit the junction.
        back.append((nxt[0], App.Vector(nxt[2]), App.Vector(nxt[1])))
        junction = App.Vector(nxt[2])
    legs = back[::-1] + legs_f
    closed = False
    if len(legs) > 1:
        if (App.Vector(legs[-1][2]).sub(
                App.Vector(legs[0][1]))).Length <= S11_CHAIN_TOL_MM:
            closed = True
    return ({"geos": [leg[0] for leg in legs], "closed": closed,
             "legs": legs}, None)


def _s11_chain_wire(sketch, chain):
    """Part.Wire for the chain, or (None, reason). The legs are
    already in walk order; Part.Wire reorients edges as needed.
    Joints must be exactly connected (constrained coincidences
    are); hand-drawn joints ~1e-4 mm apart fail here with a
    message naming the fix — the same failure stock's MakeWire
    hits."""
    legs = chain.get("legs") or []
    geos = chain.get("geos") or []
    if not legs:
        if len(geos) != 1:
            return None, "empty chain"
        try:
            g = sketch.Geometry[geos[0]]
            sh = g.toShape()
        except Exception as exc:  # noqa: BLE001 - report, stay live
            return None, "no shape for the circle (%s)" % exc
        if not sh.Edges:
            return None, "no shape for the circle"
        try:
            return Part.Wire([sh.Edges[0]]), None
        except Exception as exc:  # noqa: BLE001 - report, stay live
            return None, "no wire for the circle (%s)" % exc
    edges = []
    for gid, _entry, _exit in legs:
        try:
            g = sketch.Geometry[gid]
            sh = g.toShape()
        except Exception as exc:  # noqa: BLE001 - report, stay live
            return None, "no shape for geometry %d (%s)" % (gid, exc)
        if not sh.Edges:
            return None, "no shape for geometry %d" % gid
        edges.append(sh.Edges[0])
    try:
        return Part.Wire(edges), None
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, ("the chain's joints are not exactly connected "
                      "— add coincident constraints at the joints "
                      "(%s)" % exc)


def _s11_offset_edges_to_geometry(shape):
    """[Part.Geometry] for the edges of an offset wire, or raise
    ValueError for an unconvertible edge (ellipse / spline /
    offset-curve — stock drops those too, its B-spline TODO)."""
    try:
        edges = shape.Edges
    except Exception:
        raise ValueError("the offset has no edges")
    geos = []
    for e in edges:
        try:
            curve = e.Curve
        except Exception:
            raise ValueError("an offset edge has no curve")
        if isinstance(curve, Part.Line):
            geos.append(Part.LineSegment(
                App.Vector(e.Vertexes[0].Point),
                App.Vector(e.Vertexes[-1].Point)))
        elif isinstance(curve, Part.Circle):
            try:
                c = Part.Circle(App.Vector(curve.Center),
                                App.Vector(curve.Axis),
                                float(curve.Radius))
                if (App.Vector(e.Vertexes[0].Point).sub(
                        App.Vector(e.Vertexes[-1].Point))).Length \
                        < 1e-7:
                    geos.append(c)
                else:
                    geos.append(Part.ArcOfCircle(
                        c, float(e.FirstParameter),
                        float(e.LastParameter)))
            except Exception as exc:  # noqa: BLE001 - report
                raise ValueError(
                    "a circular offset edge could not be converted "
                    "(%s)" % exc)
        else:
            raise ValueError(
                "offset of %s is not supported"
                % type(curve).__name__)
    return geos


def _s11_add_offset_geos(sketch, new_geos):
    """Add the offset geometry + joint constraints. Returns (True,
    {"geos": [ids], "warnings": [...]}) or (False, reason). Joints:
    coincident endpoints between new geos; Tangent where an arc is
    involved (stock's jointOffsetCurves rule)."""
    if not new_geos:
        return False, "the offset produced no geometry"
    try:
        ids = []
        for g in new_geos:
            ids.append(sketch.addGeometry(g, False))
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "offset geometry could not be added (%s)" % exc
    warnings = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            try:
                gi = sketch.Geometry[ids[i]]
                gj = sketch.Geometry[ids[j]]
            except Exception:
                continue
            ei = _s10_geo_endpoints(sketch, ids[i])
            ej = _s10_geo_endpoints(sketch, ids[j])
            if ei is None or ej is None:
                continue
            match = None
            for pi, p in ((1, ei[0]), (2, ei[1])):
                for pj, q in ((1, ej[0]), (2, ej[1])):
                    if (App.Vector(p).sub(App.Vector(q))).Length \
                            <= 1e-4:
                        match = (pi, pj)
                        break
                if match is not None:
                    break
            if match is None:
                continue
            arc_involved = (gi.TypeId == "Part::GeomArcOfCircle"
                            or gj.TypeId == "Part::GeomArcOfCircle")
            ctype = "Tangent" if arc_involved else "Coincident"
            try:
                sketch.addConstraint(Sketcher.Constraint(
                    ctype, ids[i], match[0], ids[j], match[1]))
            except Exception as exc:  # noqa: BLE001 - report
                warnings.append("joint %s-%s: %s"
                                % (ids[i], ids[j], exc))
    return True, {"geos": ids, "warnings": warnings}


def _s11_offset_single_line(sketch, geo_id, distance, side_point):
    """Analytic offset of one line: both normals, keep the side
    nearer side_point. makeOffset2D finds no plane for one line,
    so there is no OCC route here. Returns (True, {...}) /
    (False, reason)."""
    ends = _s10_geo_endpoints(sketch, geo_id)
    if ends is None:
        return False, "no endpoints on geometry %d" % geo_id
    start, end = App.Vector(ends[0]), App.Vector(ends[1])
    direction = end.sub(start)
    length = direction.Length
    if length < 1e-12:
        return False, "zero-length edge"
    direction = direction * (1.0 / length)
    normal = App.Vector(-direction.y, direction.x, 0)
    best = None
    for sign in (1.0, -1.0):
        off = normal * (sign * distance)
        p0 = start + off
        p1 = end + off
        try:
            dist = Part.Vertex(side_point).distToShape(
                Part.LineSegment(p0, p1).toShape())[0]
        except Exception:
            continue
        if best is None or dist < best[0]:
            best = (dist, p0, p1)
    if best is None:
        return False, "offset failed"
    return _s11_add_offset_geos(
        sketch, [Part.LineSegment(best[1], best[2])])


def offset_chain(sketch, chain, distance, side_point):
    """Offset the chain by distance (> 0) to the side of
    side_point. Returns (True, {"geos": [new ids], "warnings":
    [...]}) or (False, reason). Caller owns the transaction. The
    offset is computed BOTH ways and the result nearer the side
    point is kept (makeOffset2D's sign is wire-orientation
    dependent). The originals are kept (copy semantics,
    Modern-like)."""
    try:
        d = float(distance)
    except Exception:
        return False, "bad offset distance %r" % (distance,)
    if d <= S11_OFFSET_MIN_MM:
        return False, "offset distance must be positive"
    try:
        side = App.Vector(side_point)
    except Exception:
        return False, "bad side point"
    geos = chain.get("geos") or []
    if not geos:
        return False, "empty chain"
    if len(geos) == 1:
        try:
            g = sketch.Geometry[geos[0]]
        except Exception:
            return False, "no geometry %r" % (geos[0],)
        if g.TypeId == "Part::GeomLineSegment":
            return _s11_offset_single_line(sketch, geos[0], d, side)
    wire, reason = _s11_chain_wire(sketch, chain)
    if wire is None:
        return False, reason
    best = None
    errs = []
    for sign in (1.0, -1.0):
        try:
            res = wire.makeOffset2D(
                sign * d, join=S11_OFFSET_JOIN,
                openResult=not chain.get("closed"))
        except Exception as exc:  # noqa: BLE001 - report, stay live
            errs.append(str(exc))
            continue
        try:
            dist = Part.Vertex(side).distToShape(res)[0]
        except Exception:
            continue
        if best is None or dist < best[0]:
            best = (dist, res)
    if best is None:
        return False, "offset failed (%s)" % ("; ".join(errs)
                                              or "unknown error")
    try:
        new_geos = _s11_offset_edges_to_geometry(best[1])
    except ValueError as exc:
        return False, str(exc)
    return _s11_add_offset_geos(sketch, new_geos)


def offset_distance_to_chain(sketch, chain, point):
    """Shortest distance from point to the chain (mm), or None.
    The live Distance the box shows while dragging (stock's
    findOffsetLength: distance to the nearest wire point)."""
    try:
        t = App.Vector(point)
    except Exception:
        return None
    best = None
    for gid in chain.get("geos") or []:
        try:
            sh = sketch.Geometry[gid].toShape()
        except Exception:
            continue
        try:
            dist = Part.Vertex(t).distToShape(sh)[0]
        except Exception:
            continue
        if best is None or dist < best:
            best = dist
    return best


def find_corner(sketch, point, tolerance=S11_PICK_TOL_MM):
    """The line corner nearest point: {"g1", "g2", "corner",
    "pos1", "pos2"} or (None, reason). Lines only (v1); the two
    lines must share an endpoint within S11_CORNER_TOL_MM. The
    corner must be within tolerance of the click."""
    try:
        t = App.Vector(point)
    except Exception:
        return None, "bad point"
    try:
        geos = sketch.Geometry
    except Exception:
        return None, "no geometry"
    best = None
    for i, gi in enumerate(geos):
        if gi.TypeId != "Part::GeomLineSegment":
            continue
        ei = _s10_geo_endpoints(sketch, i)
        if ei is None:
            continue
        for j in range(i + 1, len(geos)):
            gj = geos[j]
            if gj.TypeId != "Part::GeomLineSegment":
                continue
            ej = _s10_geo_endpoints(sketch, j)
            if ej is None:
                continue
            for pi, p in ((1, ei[0]), (2, ei[1])):
                for pj, q in ((1, ej[0]), (2, ej[1])):
                    if (App.Vector(p).sub(App.Vector(q))).Length \
                            <= S11_CORNER_TOL_MM:
                        corner = (App.Vector(p)
                                  + App.Vector(q)) * 0.5
                        dist = (App.Vector(t).sub(corner)).Length
                        if dist <= tolerance \
                                and (best is None or dist < best[0]):
                            best = (dist, {"g1": i, "g2": j,
                                           "corner": corner,
                                           "pos1": pi, "pos2": pj})
    if best is None:
        return None, "no line corner near the click"
    return best[1], None


def _s11_corner_geometry(sketch, corner):
    """(angle, len1, len2) for a corner dict: angle between the two
    lines' directions away from the corner (radians), and the
    available length along each line from the corner to its far
    end. None when degenerate (collinear)."""
    try:
        c = App.Vector(corner["corner"])
        e1 = _s10_geo_endpoints(sketch, corner["g1"])
        e2 = _s10_geo_endpoints(sketch, corner["g2"])
        if e1 is None or e2 is None:
            return None
        # The corner must actually be the pos endpoint of both
        # lines — find_corner guarantees it; a hand-built dict
        # must not be trusted (a parallel pair with a fake corner
        # would otherwise fillet garbage).
        if (App.Vector(c).sub(App.Vector(
                e1[0] if corner["pos1"] == 1 else e1[1]))).Length \
                > S11_CORNER_TOL_MM:
            return None
        if (App.Vector(c).sub(App.Vector(
                e2[0] if corner["pos2"] == 1 else e2[1]))).Length \
                > S11_CORNER_TOL_MM:
            return None
        far1 = App.Vector(e1[1] if corner["pos1"] == 1 else e1[0])
        far2 = App.Vector(e2[1] if corner["pos2"] == 1 else e2[0])
        d1 = far1.sub(c)
        d2 = far2.sub(c)
        l1 = d1.Length
        l2 = d2.Length
        if l1 < 1e-9 or l2 < 1e-9:
            return None
        d1 = d1 * (1.0 / l1)
        d2 = d2 * (1.0 / l2)
        dot = max(-1.0, min(1.0, d1.dot(d2)))
        angle = _math.acos(dot)
        if angle < 1e-6 or _math.pi - angle < 1e-6:
            return None
        return angle, l1, l2
    except Exception:
        return None


def _s11_ensure_coincident(sketch, g1, pos1, g2, pos2):
    """True when a Coincident already joins (g1,pos1)-(g2,pos2),
    or one was just added. False when the add failed (the caller
    reports it; the fillet would raise anyway)."""
    try:
        for c in sketch.Constraints:
            if c.Type != "Coincident":
                continue
            try:
                a = (int(c.First), int(c.FirstPos))
                b = (int(c.Second), int(c.SecondPos))
            except Exception:
                continue
            if (a == (g1, pos1) and b == (g2, pos2)) or \
                    (a == (g2, pos2) and b == (g1, pos1)):
                return True
    except Exception:
        pass
    try:
        sketch.addConstraint(Sketcher.Constraint(
            "Coincident", g1, pos1, g2, pos2))
        return True
    except Exception:
        return False


def _s11_corner_ref_points(sketch, corner):
    """(ref1, ref2): points on each line 1 mm from the corner
    toward the far end — the fillet's disambiguation points."""
    try:
        c = App.Vector(corner["corner"])
        geom = _s11_corner_geometry(sketch, corner)
        if geom is None:
            return None
        _angle, l1, l2 = geom
        e1 = _s10_geo_endpoints(sketch, corner["g1"])
        e2 = _s10_geo_endpoints(sketch, corner["g2"])
        far1 = App.Vector(e1[1] if corner["pos1"] == 1 else e1[0])
        far2 = App.Vector(e2[1] if corner["pos2"] == 1 else e2[0])
        d1 = far1.sub(c)
        d2 = far2.sub(c)
        s1 = min(1.0, 0.25 * l1) / d1.Length
        s2 = min(1.0, 0.25 * l2) / d2.Length
        return (c + d1 * s1, c + d2 * s2)
    except Exception:
        return None


def fillet_corner(sketch, corner, radius):
    """Fillet the corner with radius. Returns (True, {"arc": id,
    "tangent_points": (p1, p2)}) or (False, reason). Caller owns
    the transaction."""
    try:
        r = float(radius)
    except Exception:
        return False, "bad radius %r" % (radius,)
    if r <= 0:
        return False, "radius must be positive"
    geom = _s11_corner_geometry(sketch, corner)
    if geom is None:
        return False, "the lines do not form a filletable corner"
    angle, l1, l2 = geom
    t = r / _math.tan(angle / 2.0)
    t_max = min(l1, l2) - 0.01
    if t > t_max:
        max_r = t_max * _math.tan(angle / 2.0)
        return False, ("radius too large for this corner "
                       "(max %.2f mm)" % max(0.0, max_r))
    refs = _s11_corner_ref_points(sketch, corner)
    if refs is None:
        return False, "no reference points for the corner"
    if not _s11_ensure_coincident(sketch, corner["g1"],
                                  corner["pos1"], corner["g2"],
                                  corner["pos2"]):
        return False, ("the corner's lines need a coincident "
                       "constraint")
    before = len(sketch.Geometry)
    try:
        sketch.fillet(corner["g1"], corner["g2"], refs[0], refs[1],
                      r, True, False, False)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "fillet failed (%s)" % exc
    try:
        new = sketch.Geometry[before:]
    except Exception:
        return False, "fillet left no geometry"
    arc_id = None
    for k, g in enumerate(new):
        if g.TypeId == "Part::GeomArcOfCircle" \
                and abs(float(g.Radius) - r) < 1e-6:
            arc_id = before + k
            break
    if arc_id is None:
        return False, "fillet produced no arc"
    try:
        if sketch.solve() != 0 or "Invalid" in str(sketch.State):
            return False, "fillet left the sketch unsolved"
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "fillet solve failed (%s)" % exc
    arc = sketch.Geometry[arc_id]
    return True, {"arc": arc_id,
                  "tangent_points": (App.Vector(arc.StartPoint),
                                     App.Vector(arc.EndPoint))}


def chamfer_corner(sketch, corner, distance):
    """Chamfer the corner with edge distance. Returns (True,
    {"line": id, "arc": id, "tangent_points": (p1, p2)}) or
    (False, reason). Caller owns the transaction. The fillet arc
    stays as construction geometry (stock behaviour); the chamfer
    line is the real geometry."""
    try:
        d = float(distance)
    except Exception:
        return False, "bad distance %r" % (distance,)
    if d <= 0:
        return False, "distance must be positive"
    geom = _s11_corner_geometry(sketch, corner)
    if geom is None:
        return False, "the lines do not form a chamferable corner"
    angle, l1, l2 = geom
    t_max = min(l1, l2) - 0.01
    if d > t_max:
        return False, ("distance too large for this corner "
                       "(max %.2f mm)" % max(0.0, t_max))
    r = d * _math.tan(angle / 2.0)
    refs = _s11_corner_ref_points(sketch, corner)
    if refs is None:
        return False, "no reference points for the corner"
    if not _s11_ensure_coincident(sketch, corner["g1"],
                                  corner["pos1"], corner["g2"],
                                  corner["pos2"]):
        return False, ("the corner's lines need a coincident "
                       "constraint")
    before = len(sketch.Geometry)
    try:
        sketch.fillet(corner["g1"], corner["g2"], refs[0], refs[1],
                      r, True, False, True)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "chamfer failed (%s)" % exc
    try:
        new = sketch.Geometry[before:]
    except Exception:
        return False, "chamfer left no geometry"
    line_id = None
    arc_id = None
    for k, g in enumerate(new):
        if g.TypeId == "Part::GeomLineSegment" and line_id is None:
            line_id = before + k
        elif g.TypeId == "Part::GeomArcOfCircle" and arc_id is None:
            arc_id = before + k
    if line_id is None or arc_id is None:
        return False, "chamfer produced unexpected geometry"
    try:
        if sketch.solve() != 0 or "Invalid" in str(sketch.State):
            return False, "chamfer left the sketch unsolved"
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "chamfer solve failed (%s)" % exc
    line = sketch.Geometry[line_id]
    return True, {"line": line_id, "arc": arc_id,
                  "tangent_points": (App.Vector(line.StartPoint),
                                     App.Vector(line.EndPoint))}


# ---------------------------------------------------------------------------
# S12: Mirror, Patterns, Move, Scale, Copy (headless-safe)
# ---------------------------------------------------------------------------
# Plan §S12: Mirror via stock addSymmetric (about a line — the App
# method silently no-ops on a non-line ref, so the clone validates
# first); Rectangular Pattern via stock addRectangularArray (a real
# parametric array: the clone drives it in-canvas, rows to the
# clockwise perpendicular of the column vector, negative
# perpendicular_scale flips the side); Circular Pattern as Gui-Python
# computed copies in v1 (no stock API — the parametric version is
# C-SK2 in the deferred backlog, and the panel says so); Move via
# stock addMove (commit) + moveGeometries (live drag); Copy via
# stock addCopy (which always adds a parametric construction
# displacement line in this build — the clone flag makes no
# difference, probed 2026-12-07); Scale has no stock API — the clone
# replaces geometry with scaled copies (delete + add) and reports
# the constraints it drops (dimensional constraints would fight the
# new size, so they go by design; coincident joints between the
# scaled copies are re-added, the _s11 joint rule).

S12_PICK_TOL_MM = 2.0
S12_CIRCPAT_TYPES = ("Part::GeomLineSegment",
                     "Part::GeomArcOfCircle", "Part::GeomCircle")
S12_SCALE_TYPES = ("Part::GeomLineSegment",
                   "Part::GeomArcOfCircle", "Part::GeomCircle")
S12_MIRROR_REF = "Part::GeomLineSegment"


def _s12_valid_ids(sketch, geo_ids):
    """[int] for a usable selection, or (None, reason)."""
    try:
        ids = [int(g) for g in geo_ids]
    except Exception:
        return None, "bad geometry selection %r" % (geo_ids,)
    if not ids:
        return None, "nothing selected"
    try:
        n = len(sketch.Geometry)
    except Exception:
        return None, "no sketch geometry"
    for gid in ids:
        if gid < 0 or gid >= n:
            return None, "geometry %d does not exist" % gid
    return ids, None


def mirror_geometries(sketch, geo_ids, ref_geo_id):
    """Mirror geo_ids about ref_geo_id. Returns ([new ids], None)
    or (None, reason). ref is a line geo id, or -1 (X axis) / -2
    (Y axis). Caller owns the transaction. addSymmetric silently
    no-ops on a non-line ref (probed 2026-12-07: an arc ref
    returned the ref id and added nothing), so the ref is
    validated here first."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return None, err
    try:
        ref = int(ref_geo_id)
    except Exception:
        return None, "bad mirror line %r" % (ref_geo_id,)
    if ref not in (-1, -2):
        try:
            rgeo = sketch.Geometry[ref]
        except Exception:
            return None, "mirror line %d does not exist" % ref
        if rgeo.TypeId != S12_MIRROR_REF:
            return None, ("the mirror line must be a line "
                          "(that is a %s)" % rgeo.TypeId)
    if ref in ids:
        return None, "cannot mirror the mirror line itself"
    try:
        new_ids = sketch.addSymmetric(ids, ref)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "mirror failed (%s)" % exc
    try:
        new_ids = list(new_ids)
    except Exception:
        return None, "mirror returned an unexpected result"
    if len(new_ids) != len(ids):
        return None, ("mirror added %d geometries for %d selected"
                      % (len(new_ids), len(ids)))
    return new_ids, None


def add_symmetric_constraints(sketch, orig_ids, new_ids, ref_geo_id):
    """Symmetric constraints between each original and its mirror
    about ref_geo_id. Lines/arcs constrain both endpoints
    (pos 1/2); circles/ellipses constrain the centre (pos 3).
    Returns (count, [warnings]). The constraints only anchor the
    mirror when the ref line itself is fixed — a free ref line
    drifts under the solver (probed 2026-12-07: moving the
    original moved the ref line, not just the mirror) — so the
    caller tells the user to constrain the mirror line."""
    if len(orig_ids) != len(new_ids):
        return 0, ["mismatched mirror pairs"]
    added = 0
    warnings = []
    # The constraints only anchor the mirror when the ref line
    # itself is fixed — a free ref line drifts under the solver
    # (probed 2026-12-07: moving the original moved the ref line,
    # not just the mirror) — so a ref line no constraint touches
    # earns a warning here (the axes -1/-2 are fixed by
    # definition).
    if ref_geo_id not in (-1, -2):
        try:
            anchored = any(ref_geo_id in (c.First, c.Second,
                                          c.Third)
                           for c in sketch.Constraints)
        except Exception:
            anchored = False
        if not anchored:
            warnings.append(
                "the mirror line is not constrained — constrain "
                "it to anchor the mirror")
    for o, n in zip(orig_ids, new_ids):
        try:
            go = sketch.Geometry[o]
            gn = sketch.Geometry[n]
        except Exception:
            warnings.append("mirror pair %s/%s: geometry gone"
                            % (o, n))
            continue
        if (go.TypeId in ("Part::GeomCircle", "Part::GeomEllipse")
                or gn.TypeId in ("Part::GeomCircle",
                                 "Part::GeomEllipse")):
            positions = (3,)
        elif (go.TypeId in ("Part::GeomLineSegment",
                            "Part::GeomArcOfCircle")
                and gn.TypeId in ("Part::GeomLineSegment",
                                  "Part::GeomArcOfCircle")):
            positions = (1, 2)
        else:
            warnings.append("mirror pair %s/%s: no symmetric "
                            "constraint form for %s"
                            % (o, n, go.TypeId))
            continue
        for pos in positions:
            try:
                sketch.addConstraint(Sketcher.Constraint(
                    "Symmetric", o, pos, n, pos, ref_geo_id))
                added += 1
            except Exception as exc:  # noqa: BLE001 - report
                warnings.append("symmetric %s/%s pos %d: %s"
                                % (o, n, pos, exc))
    return added, warnings


def rectangular_pattern(sketch, geo_ids, vector, rows, cols,
                        perpendicular_scale=1.0, clone=True,
                        constrain_displacement=True):
    """Rectangular pattern via stock addRectangularArray (the
    parametric array: copies + a construction displacement line
    with Distance/Angle constraints). vector is the column
    direction and spacing; rows go to the clockwise perpendicular
    of the vector, spaced |vector| * perpendicular_scale apart —
    a negative scale flips the rows to the other side (probed
    2026-12-07). NOTE the stock arg order: addRectangularArray
    takes (rows, cols) but counts its "rows" ALONG the vector —
    so the helper passes (cols, rows) to get cols along the
    vector and rows perpendicular (probed 2026-12-07: rows=2,
    cols=3 gave 2 instances along the vector, 3 across it).
    Returns (True, info) or (False, reason). The clone /
    constrain_displacement flags made no difference to the
    geometry in the probe — they are passed through as given.
    Caller owns the transaction."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return False, err
    try:
        rows = int(rows)
        cols = int(cols)
    except Exception:
        return False, "bad row/column count"
    if rows < 1 or cols < 1:
        return False, "rows and columns must be at least 1"
    try:
        vec = App.Vector(vector)
    except Exception:
        return False, "bad direction %r" % (vector,)
    if vec.Length < 1e-9:
        return False, "spacing must be positive"
    try:
        ps = float(perpendicular_scale)
    except Exception:
        return False, "bad row spacing scale %r" \
            % (perpendicular_scale,)
    if ps == 0:
        return False, "row spacing scale must not be zero"
    before = len(sketch.Geometry)
    try:
        sketch.addRectangularArray(ids, vec, bool(clone), cols,
                                   rows, bool(constrain_displacement),
                                   ps)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "rectangular pattern failed (%s)" % exc
    try:
        if sketch.solve() != 0 or "Invalid" in str(sketch.State):
            return False, ("rectangular pattern left the sketch "
                           "unsolved")
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "rectangular pattern solve failed (%s)" % exc
    return True, {"rows": rows, "cols": cols,
                  "new_geos": len(sketch.Geometry) - before}


def _s12_rotate_point(point, center, angle):
    """point rotated angle (radians) about center (Z axis)."""
    d = App.Vector(point).sub(App.Vector(center))
    cos_a = _math.cos(angle)
    sin_a = _math.sin(angle)
    return App.Vector(center) + App.Vector(
        d.x * cos_a - d.y * sin_a, d.x * sin_a + d.y * cos_a, d.z)


def _s12_rotate_geometry(geo, center, angle_deg):
    """[Part.Geometry] for geo rotated angle_deg about center
    (Z axis). Lines, arcs and circles only; anything else raises
    ValueError. Rotates the geometry parameters directly — the
    shape route (_s11_offset_edges_to_geometry) drops the
    rotation for arcs: an edge's First/LastParameter are in the
    curve's local frame, so a rotated arc came back unrotated
    (probed 2026-12-07: a 180-degree arc copy kept the original
    endpoints while the circle copy rotated fine)."""
    try:
        angle = _math.radians(float(angle_deg))
    except Exception:
        raise ValueError("bad rotation angle %r" % (angle_deg,))
    c = App.Vector(center)
    try:
        t = geo.TypeId
    except Exception:
        raise ValueError("geometry has no type")
    try:
        if t == "Part::GeomLineSegment":
            return [Part.LineSegment(
                _s12_rotate_point(geo.StartPoint, c, angle),
                _s12_rotate_point(geo.EndPoint, c, angle))]
        if t == "Part::GeomCircle":
            return [Part.Circle(
                _s12_rotate_point(geo.Center, c, angle),
                App.Vector(geo.Axis), float(geo.Radius))]
        if t == "Part::GeomArcOfCircle":
            circ = Part.Circle(
                _s12_rotate_point(geo.Center, c, angle),
                App.Vector(geo.Axis), float(geo.Radius))
            return [Part.ArcOfCircle(
                circ, float(geo.FirstParameter) + angle,
                float(geo.LastParameter) + angle)]
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001 - report
        raise ValueError("rotation failed (%s)" % exc)
    raise ValueError("geometry %s cannot be rotated yet" % t)


def circular_pattern(sketch, geo_ids, center, angle_deg, count):
    """Circular pattern as computed copies in v1 (no stock API).
    angle_deg is the TOTAL spread; the step is angle/count for a
    full 360 degrees, angle/(count-1) otherwise. Returns
    ([new ids], None) or (None, reason). The copies are plain
    geometry — count is NOT a live parameter (C-SK2 in the
    deferred backlog); the panel says so. Caller owns the
    transaction."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return None, err
    try:
        count = int(count)
    except Exception:
        return None, "bad count %r" % (count,)
    if count < 2:
        return None, "count must be at least 2"
    try:
        angle = float(angle_deg)
    except Exception:
        return None, "bad angle %r" % (angle_deg,)
    if angle == 0 or abs(angle) > 360:
        return None, "angle must be between -360 and 360, not zero"
    try:
        c = App.Vector(center)
    except Exception:
        return None, "bad centre %r" % (center,)
    try:
        geos = sketch.Geometry
    except Exception:
        return None, "no sketch geometry"
    for gid in ids:
        if geos[gid].TypeId not in S12_CIRCPAT_TYPES:
            return None, ("geometry %d is a %s — circular pattern "
                          "supports lines, arcs and circles only"
                          % (gid, geos[gid].TypeId))
    if abs(angle) == 360.0:
        step = angle / count
    else:
        step = angle / (count - 1)
    new_ids = []
    for k in range(1, count):
        for gid in ids:
            try:
                rotated = _s12_rotate_geometry(geos[gid], c,
                                               step * k)
            except ValueError as exc:
                return None, str(exc)
            for g in rotated:
                try:
                    new_ids.append(sketch.addGeometry(g, False))
                except Exception as exc:  # noqa: BLE001 - report
                    return None, ("pattern copy could not be added "
                                  "(%s)" % exc)
    return new_ids, None


def move_geometries(sketch, geo_ids, vector):
    """Move geo_ids by vector via stock addMove. Returns
    (True, None) or (False, reason). Caller owns the
    transaction."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return False, err
    try:
        vec = App.Vector(vector)
    except Exception:
        return False, "bad displacement %r" % (vector,)
    try:
        sketch.addMove(ids, vec)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return False, "move failed (%s)" % exc
    return True, None


def copy_geometries(sketch, geo_ids, vector, clone=False):
    """Copy geo_ids displaced by vector via stock addCopy.
    Returns ([new ids], None) or (None, reason). addCopy always
    adds a parametric construction displacement line in this
    build (probed 2026-12-07) — the clone flag makes no
    difference to the result. The tuple addCopy returns does
    NOT reliably identify the copies (probed 2026-12-07: one
    geo returned just the displacement line's id; two geos
    returned one copy id plus the displacement line's id), so
    the copies are found by a before/after snapshot, filtering
    out the displacement line — the construction line that
    starts on a source point and spans exactly the displacement
    vector. Caller owns the transaction."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return None, err
    try:
        vec = App.Vector(vector)
    except Exception:
        return None, "bad displacement %r" % (vector,)
    if vec.Length < 1e-9:
        return None, "copy displacement must not be zero"
    try:
        before = len(sketch.Geometry)
        source_pts = []
        for gid in ids:
            try:
                for p in _s10_geo_endpoints(sketch, gid):
                    source_pts.append(App.Vector(p))
            except Exception:
                continue
    except Exception:
        before = None
        source_pts = []
    try:
        sketch.addCopy(ids, vec, bool(clone))
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "copy failed (%s)" % exc
    if before is None:
        return None, "copy could not be verified"
    try:
        copies = []
        for gid in range(before, len(sketch.Geometry)):
            try:
                g = sketch.Geometry[gid]
            except Exception:
                continue
            if g.TypeId == "Part::GeomLineSegment" \
                    and sketch.getConstruction(gid):
                try:
                    span = App.Vector(g.EndPoint).sub(
                        App.Vector(g.StartPoint))
                except Exception:
                    span = None
                if span is not None \
                        and (span.sub(vec)).Length < 1e-6 \
                        and any((App.Vector(g.StartPoint).sub(p))
                               .Length < 1e-6 for p in source_pts):
                    continue
            copies.append(gid)
    except Exception as exc:  # noqa: BLE001 - report
        return None, "copy could not be verified (%s)" % exc
    if len(copies) != len(ids):
        return None, ("copy added %d geometries for %d selected"
                      % (len(copies), len(ids)))
    return copies, None


def _s12_scale_point(point, center, factor):
    """point scaled about center by factor."""
    return center + (App.Vector(point) - center) * factor


def _s12_scaled_geometry(geo, center, factor):
    """The scaled copy of one geometry object, or ValueError.
    Lines, circles and arcs in v1 — ellipses and splines are
    refused (no exact scale primitive for them here)."""
    t = geo.TypeId
    c = App.Vector(center)
    if t == "Part::GeomLineSegment":
        return Part.LineSegment(
            _s12_scale_point(geo.StartPoint, c, factor),
            _s12_scale_point(geo.EndPoint, c, factor))
    if t == "Part::GeomCircle":
        return Part.Circle(
            _s12_scale_point(geo.Center, c, factor),
            App.Vector(geo.Axis), float(geo.Radius) * factor)
    if t == "Part::GeomArcOfCircle":
        circ = Part.Circle(
            _s12_scale_point(geo.Center, c, factor),
            App.Vector(geo.Axis), float(geo.Radius) * factor)
        return Part.ArcOfCircle(circ, float(geo.FirstParameter),
                                float(geo.LastParameter))
    raise ValueError("geometry %s cannot be scaled yet" % t)


def _s12_joint_constraints(sketch, ids):
    """Coincident/Tangent joints between the given geos (the
    _s11_add_offset_geos joint rule, reused for scaled copies).
    Returns (count, [warnings])."""
    added = 0
    warnings = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            try:
                gi = sketch.Geometry[ids[i]]
                gj = sketch.Geometry[ids[j]]
            except Exception:
                continue
            ei = _s10_geo_endpoints(sketch, ids[i])
            ej = _s10_geo_endpoints(sketch, ids[j])
            if ei is None or ej is None:
                continue
            match = None
            for pi, p in ((1, ei[0]), (2, ei[1])):
                for pj, q in ((1, ej[0]), (2, ej[1])):
                    if (App.Vector(p).sub(App.Vector(q))).Length \
                            <= 1e-4:
                        match = (pi, pj)
                        break
                if match is not None:
                    break
            if match is None:
                continue
            arc_involved = (gi.TypeId == "Part::GeomArcOfCircle"
                            or gj.TypeId == "Part::GeomArcOfCircle")
            ctype = "Tangent" if arc_involved else "Coincident"
            try:
                sketch.addConstraint(Sketcher.Constraint(
                    ctype, ids[i], match[0], ids[j], match[1]))
                added += 1
            except Exception as exc:  # noqa: BLE001 - report
                warnings.append("joint %s-%s: %s"
                                % (ids[i], ids[j], exc))
    return added, warnings


def scale_geometries(sketch, geo_ids, center, factor):
    """Scale geo_ids about center by factor. No stock API exists,
    so the clone replaces the geometry with scaled copies
    (delete + add, preserving the construction flag). Constraints
    on the scaled geometry are dropped by the delete — by design,
    a dimensional constraint would fight the new size — and the
    count is reported; coincident joints between the scaled
    copies are re-added (the _s11 joint rule). Deletes run in
    descending id order (ids shift on delete). Returns
    ([new ids], {"dropped": n, "rejoined": m}) or (None, reason).
    Caller owns the transaction."""
    ids, err = _s12_valid_ids(sketch, geo_ids)
    if err is not None:
        return None, err
    try:
        factor = float(factor)
    except Exception:
        return None, "bad factor %r" % (factor,)
    if factor <= 0:
        return None, "factor must be positive"
    try:
        c = App.Vector(center)
    except Exception:
        return None, "bad base point %r" % (center,)
    try:
        geos = sketch.Geometry
    except Exception:
        return None, "no sketch geometry"
    scaled = []
    for gid in ids:
        if geos[gid].TypeId not in S12_SCALE_TYPES:
            return None, ("geometry %d is a %s — scale supports "
                          "lines, arcs and circles in v1"
                          % (gid, geos[gid].TypeId))
        try:
            g = _s12_scaled_geometry(geos[gid], c, factor)
        except ValueError as exc:
            return None, str(exc)
        try:
            # Part geometry objects carry no Construction flag
            # (probed 2026-12-07: geo.Construction raises
            # AttributeError) — the flag lives on the sketch.
            construction = bool(sketch.getConstruction(gid))
        except Exception:
            construction = False
        scaled.append((gid, g, construction))
    try:
        cons = sketch.Constraints
    except Exception:
        cons = []
    dropped = 0
    for con in cons:
        try:
            if (con.First in ids or con.Second in ids
                    or con.Third in ids):
                dropped += 1
        except Exception:
            continue
    try:
        for gid, _g, _c in sorted(scaled, reverse=True):
            sketch.delGeometry(gid)
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "scale delete failed (%s)" % exc
    new_ids = []
    try:
        for _gid, g, construction in scaled:
            new_ids.append(sketch.addGeometry(g, construction))
    except Exception as exc:  # noqa: BLE001 - report, stay live
        return None, "scale add failed (%s)" % exc
    try:
        rejoined, _warn = _s12_joint_constraints(sketch, new_ids)
    except Exception:
        rejoined = 0
    return new_ids, {"dropped": dropped, "rejoined": rejoined}


# ---------------------------------------------------------------------------
# S8: snap / inference engine (headless-safe)
# ---------------------------------------------------------------------------
# Neal's stickiness (S0): stock never snaps — every snap target costs a
# manual constraint afterwards (1 op each, 2 for intersection; grid has
# no manual equivalent at App level). This engine closes that gap: given
# a cursor point (and the line start, when one exists) it finds the snap
# target Modern would snap to, and the inference that follows from it.
# Every candidate carries a rule id ("snap-endpoint", ...) and every
# applied inference carries one ("infer-coincident", ...) so S8b's
# assumption log can list them. Nothing here touches the GUI.
#
# Snap targets (S0 ST-1..ST-8): endpoint, midpoint, center,
# intersection, tangent, perpendicular, on-curve, grid (+ origin, the
# S3 snap). best_snap ranks by tier — point snaps beat on-curve,
# which beats grid; within a tier the nearest wins and the order
# below breaks ties. Tangent / perpendicular need a from-point (the
# line start): the tangent points from it to a circle, resp. the foot
# of the perpendicular from it onto a line. Grid needs a grid size
# (GUI: the sketch ViewObject's GridSize; headless callers pass it in).

SNAP_TOL_MM = 2.0
_S8_SNAP_PRIORITY = ("endpoint", "midpoint", "center", "intersection",
                     "tangent", "perpendicular", "oncurve", "origin",
                     "grid")
_S8_SNAP_RULE = {kind: "snap-%s" % kind
                 for kind in _S8_SNAP_PRIORITY}
_S8_GEO_LABEL = {"Part::GeomLineSegment": "Line",
                 "Part::GeomCircle": "Circle",
                 "Part::GeomArcOfCircle": "Arc",
                 "Part::GeomEllipse": "Ellipse",
                 "Part::GeomBSpline": "Spline",
                 "Part::GeomPoint": "Point"}


def _s8_geo_label(sketch, geo_id):
    """Friendly name for a geometry: "Line 2", "Circle 1"."""
    try:
        t = _s7_geo_type(sketch, geo_id)
    except Exception:
        return "Geometry %d" % (geo_id + 1)
    return "%s %d" % (_S8_GEO_LABEL.get(t, "Geometry"), geo_id + 1)


def tangent_points_from_point(center, radius, from_pt):
    """The 0 or 2 tangent points on a circle (center, radius) seen
    from ``from_pt`` — or [] when the point is inside / on the circle
    (no tangent exists). Pure geometry."""
    try:
        c = App.Vector(center)
        p = App.Vector(from_pt)
        r = float(radius)
    except Exception:
        return []
    if r < 1e-9:
        return []
    d = p.sub(c)
    dist = d.Length
    if dist <= r:
        return []
    theta = _math.atan2(d.y, d.x)
    phi = _math.acos(r / dist)
    out = []
    for sgn in (1.0, -1.0):
        a = theta + sgn * phi
        out.append(App.Vector(c.x + r * _math.cos(a),
                              c.y + r * _math.sin(a), 0.0))
    return out


def perpendicular_foot(point, line_start, line_end):
    """Foot of the perpendicular from ``point`` onto the segment
    line_start -> line_end — or None when the foot falls outside the
    segment (a perpendicular snap only exists on the segment)."""
    try:
        p = App.Vector(point)
        a = App.Vector(line_start)
        b = App.Vector(line_end)
    except Exception:
        return None
    ab = b.sub(a)
    length = ab.Length
    if length < 1e-9:
        return None
    u = ab * (1.0 / length)
    t = (p.sub(a)).dot(u)
    if t < 0.0 or t > length:
        return None
    return a.add(u * t)


def snap_to_grid(pt, grid_size):
    """``pt`` snapped to the nearest grid intersection (grid_size mm
    spacing, grid lines through the origin)."""
    try:
        p = App.Vector(pt)
        gs = float(grid_size)
    except Exception:
        return None
    if gs < 1e-9:
        return None
    return App.Vector(round(p.x / gs) * gs, round(p.y / gs) * gs, 0.0)


def _s8_closest_point_on_shape(shape, target):
    """(distance, point) of the closest point on ``shape`` to
    ``target`` — or (None, None). distToShape returns
    (distance, [(from, to), ...], info); the closest point ON the
    shape is the second element of the first solution pair."""
    try:
        res = Part.Vertex(target).distToShape(shape)
    except Exception:
        return None, None
    try:
        dist = float(res[0])
        sols = res[1]
        if not sols:
            return None, None
        pt = sols[0][1]
        return dist, App.Vector(pt)
    except Exception:
        return None, None


def snap_candidates(sketch, target, from_pt=None, exclude_geo=None,
                    tolerance=2.0, grid_size=None, grid_tolerance=2.0):
    """All snap candidates for ``target`` (sketch-plane point).

    ``from_pt`` is the line start when one exists (enables the
    tangent / perpendicular candidates); ``exclude_geo`` is the
    geometry being drawn into (its own points are not snap targets).
    ``grid_size`` (mm) enables the grid candidate. Returns a list of
    {"kind", "rule", "point", "distance", "refs"} — "refs" is
    kind-specific and is what the inference consumes:
    endpoint {"point": (geo, pos)}, midpoint {"line": geo},
    center {"point": (geo, 3)}, intersection {"lines": (g1, g2)},
    tangent {"circle": geo}, perpendicular {"line": geo},
    oncurve {"geo": geo}, origin {"point": (-1, 1)}, grid {}.
    """
    try:
        t = App.Vector(target)
        tol = float(tolerance)
    except Exception:
        return []
    try:
        geos = sketch.Geometry
    except Exception:
        return []
    from_vec = None
    if from_pt is not None:
        try:
            from_vec = App.Vector(from_pt)
        except Exception:
            from_vec = None
    out = []

    def _excluded(gid):
        return exclude_geo is not None and gid == exclude_geo

    # Endpoint: the nearest geometry endpoint within tolerance.
    # nearest_point_ref returns the origin (-1, 1) first when the
    # target is near it — the origin is NOT an endpoint, it has its
    # own candidate below. When the origin wins, fall back to the
    # nearest real geometry endpoint (a line starting at the origin
    # is both: the endpoint label wins on priority); when there is
    # none, the origin candidate below covers the snap.
    try:
        ref = nearest_point_ref(sketch, t, tolerance=tol)
    except Exception:
        ref = None
    if ref == (-1, 1):
        ref = None
        try:
            best_ep = None
            best_d = None
            for geo_id, geo in enumerate(sketch.Geometry):
                if _excluded(geo_id):
                    continue
                for pos_id in (1, 2):
                    try:
                        pt = sketch.getPoint(geo_id, pos_id)
                    except Exception:
                        continue
                    try:
                        d = (pt.sub(t)).Length
                    except Exception:
                        continue
                    if d <= tol and (best_d is None or d < best_d):
                        best_d = d
                        best_ep = (geo_id, pos_id)
            ref = best_ep
        except Exception:
            ref = None
    if ref is not None and not _excluded(ref[0]):
        try:
            pt = App.Vector(sketch.getPoint(ref[0], ref[1]))
            out.append({"kind": "endpoint",
                        "rule": _S8_SNAP_RULE["endpoint"],
                        "point": pt,
                        "distance": (pt.sub(t)).Length,
                        "refs": {"point": ref}})
        except Exception:
            pass
    # Midpoint: the nearest line centre.
    try:
        mid = nearest_line_center(sketch, t, tolerance=tol)
    except Exception:
        mid = None
    if mid is not None and not _excluded(mid[0]):
        try:
            pt = line_center_point(sketch, mid[0])
            if pt is not None:
                out.append({"kind": "midpoint",
                            "rule": _S8_SNAP_RULE["midpoint"],
                            "point": App.Vector(pt),
                            "distance": (App.Vector(pt).sub(t)).Length,
                            "refs": {"line": mid[0]}})
        except Exception:
            pass
    # Center: the nearest circle/arc/ellipse centre.
    try:
        cref = nearest_center_ref(sketch, t, tolerance=tol)
    except Exception:
        cref = None
    if cref is not None and not _excluded(cref[0]):
        try:
            pt = App.Vector(sketch.getPoint(cref[0], cref[1]))
            out.append({"kind": "center",
                        "rule": _S8_SNAP_RULE["center"],
                        "point": pt,
                        "distance": (pt.sub(t)).Length,
                        "refs": {"point": cref}})
        except Exception:
            pass
    # Intersection: crossings of two line segments (not pairs that
    # share an endpoint — the endpoint candidate covers those).
    try:
        lines = [(gid, g) for gid, g in enumerate(geos)
                 if g.TypeId == _S7_LINE_TYPE and not _excluded(gid)]
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                g1, a = lines[i]
                g2, b = lines[j]
                try:
                    a1 = App.Vector(a.StartPoint)
                    a2 = App.Vector(a.EndPoint)
                    b1 = App.Vector(b.StartPoint)
                    b2 = App.Vector(b.EndPoint)
                except Exception:
                    continue
                shared = False
                for pa in (a1, a2):
                    for pb in (b1, b2):
                        if (pa.sub(pb)).Length < 1e-9:
                            shared = True
                if shared:
                    continue
                try:
                    d1 = a2.sub(a1)
                    d2 = b2.sub(b1)
                    u1 = d1 * (1.0 / d1.Length)
                    u2 = d2 * (1.0 / d2.Length)
                    x = _line_intersection(a1, u1, b1, u2)
                except Exception:
                    continue
                if x is None:
                    continue
                # The crossing must lie on both segments.
                try:
                    t1 = (x.sub(a1)).dot(u1)
                    t2 = (x.sub(b1)).dot(u2)
                    if t1 < 0.0 or t1 > d1.Length:
                        continue
                    if t2 < 0.0 or t2 > d2.Length:
                        continue
                except Exception:
                    continue
                dist = (x.sub(t)).Length
                if dist <= tol:
                    out.append({"kind": "intersection",
                                "rule": _S8_SNAP_RULE["intersection"],
                                "point": App.Vector(x),
                                "distance": dist,
                                "refs": {"lines": (g1, g2)}})
    except Exception:
        pass
    # Tangent / perpendicular: need a from-point (the line start).
    if from_vec is not None:
        # Tangent: the tangent points from from_pt to each circle/arc.
        try:
            for gid, g in enumerate(geos):
                if g.TypeId not in _S7_CENTER_TYPES:
                    continue
                if _excluded(gid):
                    continue
                try:
                    c = App.Vector(g.Center)
                    r = float(g.Radius)
                except Exception:
                    continue
                for tp in tangent_points_from_point(c, r, from_vec):
                    dist = (tp.sub(t)).Length
                    if dist <= tol:
                        out.append({"kind": "tangent",
                                    "rule": _S8_SNAP_RULE["tangent"],
                                    "point": App.Vector(tp),
                                    "distance": dist,
                                    "refs": {"circle": gid}})
        except Exception:
            pass
        # Perpendicular: the foot from from_pt onto each line.
        try:
            for gid, g in enumerate(geos):
                if g.TypeId != _S7_LINE_TYPE:
                    continue
                if _excluded(gid):
                    continue
                try:
                    foot = perpendicular_foot(
                        from_vec, App.Vector(g.StartPoint),
                        App.Vector(g.EndPoint))
                except Exception:
                    foot = None
                if foot is None:
                    continue
                dist = (foot.sub(t)).Length
                if dist <= tol:
                    out.append({"kind": "perpendicular",
                                "rule": _S8_SNAP_RULE["perpendicular"],
                                "point": App.Vector(foot),
                                "distance": dist,
                                "refs": {"line": gid}})
        except Exception:
            pass
    # On-curve: the closest point on any geometry.
    try:
        best = None
        for gid, g in enumerate(geos):
            if _excluded(gid):
                continue
            try:
                sh = g.toShape()
            except Exception:
                continue
            try:
                if sh is None or sh.isNull() or not sh.Edges:
                    continue
            except Exception:
                continue
            dist, pt = _s8_closest_point_on_shape(sh, t)
            if dist is None or pt is None:
                continue
            if dist <= tol and (best is None or dist < best[0]):
                best = (dist, pt, gid)
        if best is not None:
            out.append({"kind": "oncurve",
                        "rule": _S8_SNAP_RULE["oncurve"],
                        "point": App.Vector(best[1]),
                        "distance": best[0],
                        "refs": {"geo": best[2]}})
    except Exception:
        pass
    # Origin.
    try:
        if t.Length <= ORIGIN_SNAP_MM:
            out.append({"kind": "origin",
                        "rule": _S8_SNAP_RULE["origin"],
                        "point": App.Vector(0.0, 0.0, 0.0),
                        "distance": t.Length,
                        "refs": {"point": (-1, 1)}})
    except Exception:
        pass
    # Grid.
    if grid_size is not None:
        try:
            gp = snap_to_grid(t, grid_size)
            if gp is not None:
                dist = (gp.sub(t)).Length
                if dist <= float(grid_tolerance):
                    out.append({"kind": "grid",
                                "rule": _S8_SNAP_RULE["grid"],
                                "point": App.Vector(gp),
                                "distance": dist,
                                "refs": {}})
        except Exception:
            pass
    return out


def best_snap(sketch, target, from_pt=None, exclude_geo=None,
              tolerance=2.0, grid_size=None, grid_tolerance=2.0):
    """The winning snap candidate for ``target`` — or None when
    nothing is within tolerance.

    Tiers, Modern-style: point snaps (endpoint / midpoint / centre /
    intersection / tangent / perpendicular / origin) beat on-curve,
    which beats grid. Within a tier the nearest wins, ties broken by
    the snap priority (endpoint first, grid last). The tiers matter:
    a cursor near a line's middle is also near the line itself, so
    a pure nearest-wins would offer the on-curve point where Modern
    offers the midpoint."""
    cands = snap_candidates(sketch, target, from_pt=from_pt,
                            exclude_geo=exclude_geo,
                            tolerance=tolerance, grid_size=grid_size,
                            grid_tolerance=grid_tolerance)
    if not cands:
        return None
    _tier = {"endpoint": 0, "midpoint": 0, "center": 0,
             "intersection": 0, "tangent": 0, "perpendicular": 0,
             "origin": 0, "oncurve": 1, "grid": 2}

    def _rank(cand):
        try:
            prio = _S8_SNAP_PRIORITY.index(cand["kind"])
        except Exception:
            prio = len(_S8_SNAP_PRIORITY)
        return (_tier.get(cand["kind"], 2), cand["distance"], prio)

    return sorted(cands, key=_rank)[0]


def snap_create_point(sketch, pt, from_pt=None, exclude_geo=None,
                      tolerance=2.0, grid_size=None, grid_tolerance=2.0):
    """(snapped_point, candidate_or_None) for a create-tool click:
    the click point moved onto the winning snap target, or the raw
    point when nothing is within tolerance."""
    try:
        raw = App.Vector(pt)
    except Exception:
        return None, None
    snap = best_snap(sketch, raw, from_pt=from_pt,
                     exclude_geo=exclude_geo, tolerance=tolerance,
                     grid_size=grid_size, grid_tolerance=grid_tolerance)
    if snap is None:
        return raw, None
    return App.Vector(snap["point"]), snap


def _s8_snap_target_text(sketch, snap):
    """Human text for a snap target: "midpoint of Line 2",
    "endpoint of Circle 1", "intersection of Line 1 + Line 3",
    "origin", "grid point"."""
    kind = snap["kind"]
    refs = snap.get("refs") or {}
    try:
        if kind == "endpoint":
            geo, pos = refs["point"]
            if (geo, pos) == (-1, 1):
                return "origin"
            return "endpoint of %s" % _s8_geo_label(sketch, geo)
        if kind == "midpoint":
            return "midpoint of %s" % _s8_geo_label(sketch, refs["line"])
        if kind == "center":
            geo, _pos = refs["point"]
            return "centre of %s" % _s8_geo_label(sketch, geo)
        if kind == "intersection":
            g1, g2 = refs["lines"]
            return "intersection of %s + %s" % (
                _s8_geo_label(sketch, g1), _s8_geo_label(sketch, g2))
        if kind == "tangent":
            return "tangent point on %s" % _s8_geo_label(
                sketch, refs["circle"])
        if kind == "perpendicular":
            return "perpendicular foot on %s" % _s8_geo_label(
                sketch, refs["line"])
        if kind == "oncurve":
            return "point on %s" % _s8_geo_label(sketch, refs["geo"])
        if kind == "origin":
            return "origin"
        if kind == "grid":
            return "grid point"
    except Exception:
        pass
    return kind


def _s8_snap_hint_text(sketch, snap, suppressed=False):
    """Prompt text for a snap: what it is and what it infers, e.g.
    "Snap: midpoint of Line 2 — Midpoint inferred". With
    ``suppressed`` (S8b) the inference is named but marked as not
    happening, so the prompt never promises a constraint the log
    will not add."""
    kind = snap["kind"]
    infer = {"endpoint": "Coincident",
             "midpoint": "Midpoint",
             "center": "Coincident",
             "intersection": "Coincident",
             "tangent": "Tangent",
             "perpendicular": "Perpendicular",
             "oncurve": "Point on object",
             "origin": "Coincident",
             "grid": None}.get(kind)
    text = "Snap: %s" % _s8_snap_target_text(sketch, snap)
    if infer is not None:
        if suppressed:
            text += " — %s suppressed (see Assumptions)" % infer
        else:
            text += " — %s inferred" % infer
    return text


def apply_snap_inference(sketch, snap, new_geo, new_pos,
                         is_suppressed=None):
    """Apply the constraint(s) a snap infers for a newly placed
    point (``new_geo``, ``new_pos``) — via apply_modern_constraint,
    so each step is validated before it is built and the sketch is
    unchanged on any failure (earlier steps are rolled back too).
    Returns {"snap_rule", "kind", "applied", "note"}; "applied" is
    one dict per constraint: {"rule", "key", "refs", "indices",
    "signatures", "note"} — "signatures" are the constraint
    identities (see _constraint_signature) recorded at apply time,
    so S8b's Undo can find them after later additions shift the
    indices. Raises ValueError with the reason when nothing could
    be applied (the sketch is unchanged). Grid snaps carry no
    inference. ``is_suppressed`` (S8b) is an optional callable
    taking a rule id; when it says the snap rule is suppressed the
    inference is skipped entirely — the sketch is untouched and
    the result carries "suppressed": True with an empty "applied"
    (the positional snap already happened at click time; only the
    constraint is gated, never the point's landing)."""
    kind = snap["kind"]
    refs = snap.get("refs") or {}
    if is_suppressed is not None:
        try:
            if is_suppressed(snap["rule"]):
                return {"snap_rule": snap["rule"], "kind": kind,
                        "applied": [], "suppressed": True,
                        "note": "Snap: %s — suppressed, no "
                                "constraint added"
                                % _s8_snap_target_text(sketch, snap)}
        except Exception:
            pass
    new_ref = ("point", (new_geo, new_pos))
    steps = []
    if kind == "endpoint":
        steps = [("infer-coincident", "coincident",
                  [new_ref, ("point", refs["point"])])]
    elif kind == "midpoint":
        steps = [("infer-midpoint", "midpoint",
                  [new_ref, ("geo", refs["line"])])]
    elif kind == "center":
        steps = [("infer-coincident", "coincident",
                  [new_ref, ("point", refs["point"])])]
    elif kind == "intersection":
        g1, g2 = refs["lines"]
        steps = [("infer-intersection", "coincident",
                  [new_ref, ("geo", g1)]),
                 ("infer-intersection", "coincident",
                  [new_ref, ("geo", g2)])]
    elif kind == "tangent":
        # Tangent ALONE — probed 2026-12-07: PointOnObject(end,
        # circle) + Tangent(line, circle) is redundant in EITHER
        # order (rc -2 on the second), because this solver's
        # line-circle tangency already anchors the tangency at the
        # endpoint when it lies on the circle. Tangent alone keeps
        # the placed end at the tangent point (verified: end stays
        # within 0.002 mm of it when the start is driven elsewhere)
        # and keeps the line tangent; the end can still slide along
        # the tangent line, which is the same freedom Modern leaves.
        steps = [("infer-tangent", "tangent",
                  [("geo", new_geo), ("geo", refs["circle"])])]
    elif kind == "perpendicular":
        steps = [("infer-point-on-object", "coincident",
                  [new_ref, ("geo", refs["line"])]),
                 ("infer-perpendicular", "perpendicular",
                  [("geo", new_geo), ("geo", refs["line"])])]
    elif kind == "oncurve":
        steps = [("infer-point-on-object", "coincident",
                  [new_ref, ("geo", refs["geo"])])]
    elif kind == "origin":
        steps = [("infer-coincident", "coincident",
                  [new_ref, ("point", (-1, 1))])]
    elif kind == "grid":
        steps = []
    else:
        raise ValueError("unknown snap kind %r" % (kind,))
    applied = []
    for rule, key, step_refs in steps:
        try:
            res = apply_modern_constraint(sketch, key, step_refs)
        except Exception:
            _s7_rollback(
                sketch,
                [i for a in applied for i in a["indices"]])
            raise
        applied.append({"rule": rule, "key": key, "refs": step_refs,
                        "indices": res["indices"],
                        "signatures": _constraint_signatures(
                            sketch, res["indices"]),
                        "note": res["note"]})
    if kind == "grid":
        note = "Snapped to grid point"
    elif applied:
        note = "%s — %s" % (
            _s8_snap_target_text(sketch, snap).capitalize(),
            "; ".join(a["note"] for a in applied))
    else:
        note = "Snapped to %s" % _s8_snap_target_text(sketch, snap)
    return {"snap_rule": snap["rule"], "kind": kind,
            "applied": applied, "suppressed": False, "note": note}


# --- S8b: assumption log + decline levels (Neal's idea, 2026-12-06) ------
# Every inferred action carries a rule id (the snap rule, e.g.
# "snap-midpoint"). Declining one writes a suppression at one of four
# scopes: "once" (this instance only — no store), "feature" (the
# current sketch-edit session — a plain set owned by the manager,
# cleared when the session ends, so the suppression lifts when the
# operation closes), "document" (this part — an
# App::PropertyStringList on the document, so it survives save/load
# of the part), "never" (the user's settings — one comma-separated
# string parameter under Mod/ModernDisplay, so it survives a
# restart). Suppression gates the INFERENCE (the constraint), never
# the positional snap: the point still lands on the target — the
# user aimed there — but no constraint is added, and no log entry is
# made. Suppressed rules show greyed-out in the log with a way to
# re-enable them. All of this section is headless-safe (the GUI log
# widget lives in the manager, below).

# R-14: the engine (levels, suppression stores, scope resolution,
# the operation log) lives in the leaf ModernDisplayAssumptions
# module, shared with the guided panels.  These names stay as the
# sketch-side spelling; the constraint-signature revert below is
# sketch-specific and stays here.
S8B_DOC_PROP = _Assumptions.DOC_PROP
S8B_PARAM_GROUP = _Assumptions.PARAM_GROUP
S8B_PARAM_KEY = _Assumptions.PARAM_KEY
S8B_LEVELS = _Assumptions.LEVELS
S8B_LEVEL_LABELS = _Assumptions.LEVEL_LABELS


def _constraint_signature(con):
    """(Type, First, FirstPos, Second, SecondPos, Third, ThirdPos)
    — the identity of one sketch constraint. Unused refs report
    GeoUndef (-2000) / 0, so the tuple is total for every type;
    it never changes when the solver moves geometry, only when the
    constraint itself is deleted."""

    def _get(name, default):
        try:
            return con.__getattribute__(name)
        except Exception:
            return default

    return (str(_get("Type", "")),
            int(_get("First", -2000)), int(_get("FirstPos", 0)),
            int(_get("Second", -2000)), int(_get("SecondPos", 0)),
            int(_get("Third", -2000)), int(_get("ThirdPos", 0)))


def _constraint_signatures(sketch, indices):
    """[_constraint_signature for each index] — best effort: an
    index that no longer exists contributes nothing."""
    out = []
    try:
        cons = sketch.Constraints
    except Exception:
        return out
    for idx in (indices or []):
        try:
            out.append(_constraint_signature(cons[int(idx)]))
        except Exception:
            continue
    return out


def find_constraint_by_signature(sketch, sig, hint=None):
    """Index of the constraint matching ``sig`` in ``sketch`` now,
    or None. The recorded index is tried first (the common case —
    nothing else changed); otherwise the whole list is scanned. A
    signature matches at most once in practice: the solver rejects
    a redundant duplicate (rc -2), so the apply path can never add
    two identical constraints."""
    try:
        cons = sketch.Constraints
    except Exception:
        return None
    try:
        sig = tuple(sig)
    except Exception:
        return None
    if hint is not None:
        try:
            hint = int(hint)
            if 0 <= hint < len(cons) \
                    and _constraint_signature(cons[hint]) == sig:
                return hint
        except Exception:
            pass
    for idx, con in enumerate(cons):
        try:
            if _constraint_signature(con) == sig:
                return idx
        except Exception:
            continue
    return None


def revert_inference(sketch, action, txn_name="Modern Assumption Undo"):
    """Delete exactly the constraints one inferred action added —
    nothing else. The action's applied steps carry the constraint
    signatures recorded at apply time, so later additions/removals
    shifting the indices do not matter. Runs in its own
    transaction, so the revert is itself undoable. Returns
    {"removed": n, "missing": n}; never raises. A step whose
    constraint is already gone (the user deleted it, or undid the
    geometry) counts as missing, not an error. A step with no
    recorded signature cannot be identified safely and counts as
    missing — it is never deleted by bare index."""
    removed = 0
    missing = 0
    try:
        targets = []
        for step in (action or {}).get("applied") or []:
            sigs = step.get("signatures") or []
            idxs = step.get("indices") or []
            for j, sig in enumerate(sigs):
                hint = idxs[j] if j < len(idxs) else None
                found = find_constraint_by_signature(sketch, sig, hint)
                if found is None:
                    missing += 1
                else:
                    targets.append(found)
            if not sigs and idxs:
                # No signature to identify by — never guess.
                missing += len(idxs)
        targets = sorted(set(targets), reverse=True)
        if not targets:
            return {"removed": 0, "missing": missing}
        try:
            sketch.Document.openTransaction(txn_name)
        except Exception:
            pass
        try:
            for idx in targets:
                try:
                    sketch.delConstraint(idx)
                    removed += 1
                except Exception:
                    pass
            sketch.solve()
        finally:
            try:
                sketch.Document.commitTransaction()
            except Exception:
                pass
    except Exception:
        pass
    return {"removed": removed, "missing": missing}


def doc_suppressed_rules(doc):
    """The document-level (No++) suppressed rules (leaf engine)."""
    return _Assumptions.doc_suppressed_rules(doc)


def doc_suppress_rule(doc, rule):
    """Add ``rule`` to the document's No++ list (leaf engine)."""
    return _Assumptions.doc_suppress_rule(doc, rule)


def doc_unsuppress_rule(doc, rule):
    """Remove ``rule`` from the document's No++ list (leaf)."""
    return _Assumptions.doc_unsuppress_rule(doc, rule)


def never_suppressed_rules():
    """The never-again (No+++) rules from user parameters (leaf)."""
    return _Assumptions.never_suppressed_rules(App)


def never_suppress_rule(rule):
    """Add ``rule`` to the never-again list, flushed (leaf)."""
    return _Assumptions.never_suppress_rule(App, rule)


def never_unsuppress_rule(rule):
    """Remove ``rule`` from the never-again list, flushed (leaf)."""
    return _Assumptions.never_unsuppress_rule(App, rule)


def suppression_scopes(rule, doc=None, session_suppressed=None):
    """The scopes suppressing ``rule`` right now, widest first:
    subset of ["never", "document", "feature"] (leaf engine)."""
    return _Assumptions.suppression_scopes(
        App, rule, doc=doc, session_suppressed=session_suppressed)


def suppression_scope(rule, doc=None, session_suppressed=None):
    """The widest scope suppressing ``rule``, or None."""
    return _Assumptions.suppression_scope(
        App, rule, doc=doc, session_suppressed=session_suppressed)


def is_rule_suppressed(rule, doc=None, session_suppressed=None):
    """Whether ``rule`` is suppressed at any scope."""
    return suppression_scope(rule, doc, session_suppressed) is not None


# --- constraint applicability / grey-out (I5, headless) -------------------
def constraint_applicable(sketch, key, refs):
    """Whether Modern constraint ``key`` can be applied to ``refs``
    (a list of ("point", (geo, pos)) | ("geo", geo_id) picks, in any
    order — permutations are tried). Pure: it builds the
    Sketcher.Constraint objects (validated in Python first, the S7
    rule) without adding anything. Curvature is never applicable
    (C-SK1)."""
    try:
        entry = _s7_catalog_entry(key)
    except Exception:
        return False
    if entry.get("unavailable"):
        return False
    plan = entry.get("picks") or ()
    if len(refs) != len(plan):
        return False
    import itertools
    for perm in itertools.permutations(refs):
        try:
            _s7_build_constraints(sketch, key, list(perm))
            return True
        except Exception:
            continue
    return False


def selection_refs_from_subelements(sketch, subelements):
    """Gui selection subelement names -> pick refs: "EdgeN" is
    geometry N-1; "VertexN" is the point getGeoVertexIndex(N-1)
    maps to (invalid -> GeoUndef, skipped); "RootPoint" is the
    origin (-1, 1). ConstraintN / ExternalEdgeN / axis names are
    not geometry picks and are ignored."""
    refs = []
    for sub in (subelements or []):
        try:
            name = str(sub)
        except Exception:
            continue
        if name.startswith("Edge") and name[4:].isdigit():
            gid = int(name[4:]) - 1
            try:
                _s7_geo(sketch, gid)
            except Exception:
                continue
            refs.append(("geo", gid))
        elif name.startswith("Vertex") and name[6:].isdigit():
            try:
                geo_id, pos_id = sketch.getGeoVertexIndex(
                    int(name[6:]) - 1)
            except Exception:
                continue
            if geo_id is None or geo_id < 0:
                continue
            if not _s7_point_ok(sketch, geo_id, pos_id):
                continue
            refs.append(("point", (geo_id, pos_id)))
        elif name == "RootPoint":
            refs.append(("point", (-1, 1)))
    return refs


def constraint_greyout(sketch, subelements):
    """{constraint key: enabled} for the current selection (I5).
    No selection: every constraint is available (arm-then-pick) —
    only Curvature is ever off. With a selection, a constraint is
    enabled exactly when the selection can satisfy its pick plan.
    A selection that satisfies NOTHING (the origin alone, three
    edges, ...) falls back to arm-then-pick instead of disabling
    the whole section: drawing near the origin leaves RootPoint
    selected, and a fully greyed palette with no hint is a dead
    end the user can only escape by guessing to clear it."""
    refs = selection_refs_from_subelements(sketch, subelements)
    out = {}
    for entry in modern_constraint_catalog():
        key = entry["key"]
        if entry.get("unavailable"):
            out[key] = False
            continue
        if not refs:
            out[key] = True
            continue
        out[key] = constraint_applicable(sketch, key, refs)
    if refs and not any(out.values()):
        return {entry["key"]: not entry.get("unavailable")
                for entry in modern_constraint_catalog()}
    return out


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


def session_identity(sk):
    """Live identity of a sketch-edit session (R-15): the document
    and sketch wrappers themselves. Sessions were keyed by sketch
    NAME, so closing a document and opening another whose sketch
    has the same name — before a poll tick saw no sketch in edit —
    carried the old session's defaults, suppressions and tool
    state into the wrong document. Identity comparison restarts
    the session instead. The name is kept beside it for the gates
    and diagnostics that read it."""
    if sk is None:
        return None
    try:
        return (sk.Document, sk)
    except Exception:
        return (None, sk)


def same_session(identity, sk):
    """True when ``identity`` (from session_identity) is exactly
    the session for the live sketch ``sk``."""
    if identity is None or sk is None:
        return False
    doc, stored = identity
    if stored is not sk:
        return False
    try:
        return doc is sk.Document
    except Exception:
        return False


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
        # ADJUST_CAMERA: the renderer scales by the SMALLER
        # viewport dimension (stock getProjectingLine adjusts the
        # normalised coords the same way).  height/vp_h is only
        # right when the GL widget is landscape; in a portrait
        # widget (narrow window, big docks) every clone-tool
        # click landed offset from the visual cursor by
        # vp_h/vp_w and typed sizes placed scaled by that ratio.
        denom = min(float(vp_w), float(vp_h)) if vp_w and vp_h else 0.0
        s = height / denom if denom else 0.0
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

SKETCH_PALETTE_DOCK_OBJECT_NAME = "ModernSketchPaletteDock"
SKETCH_PALETTE_DOCK_TITLE = "Sketch Palette — Modern"

_PALETTE_WIDGET = None
_PALETTE_DOCK = None

# R-5: the palette's shown tool subset (Neal's shown-subset model,
# same as the strip and quick bar).  Persisted as a comma list;
# "-" is the explicit empty subset, an unset/empty value means the
# registry defaults.  Stale or hand-edited names are sanitised out.
_SKETCH_PALETTE_TOOLS_PARAM = "SketchPaletteTools"


def _sanitised_palette_tools(names):
    known = set(name for _label, name, _icon
                in _Registry.sketch_palette_tools())
    out = []
    for name in names or ():
        if name in known and name not in out:
            out.append(name)
    return tuple(out)


def sketch_palette_shown_tools():
    """The palette's shown tool commands, in shown order."""
    try:
        grp = App.ParamGet(S8B_PARAM_GROUP)
        raw = grp.GetString(_SKETCH_PALETTE_TOOLS_PARAM, "")
    except Exception:
        raw = ""
    if not raw:
        return _Registry.sketch_palette_default_shown()
    if raw.strip() == "-":
        return ()
    return _sanitised_palette_tools(
        part.strip() for part in raw.split(","))


def set_sketch_palette_shown_tools(names):
    """Persist the palette's shown subset; returns the stored tuple."""
    shown = _sanitised_palette_tools(names)
    try:
        grp = App.ParamGet(S8B_PARAM_GROUP)
        grp.SetString(_SKETCH_PALETTE_TOOLS_PARAM,
                      ",".join(shown) if shown else "-")
        try:
            App.saveParameter()
        except Exception:
            pass
    except Exception:
        pass
    return sketch_palette_shown_tools()


def reset_sketch_palette_shown_tools():
    """Restore the registry default shown subset."""
    return set_sketch_palette_shown_tools(
        _Registry.sketch_palette_default_shown())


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
            self._session_identity = None  # R-15 live (doc, sketch)
            self._prev_defaults = None
            self._snap_touched = False
            self._last_signature = None
            self._last_solve = 0.0
            self._last_summary = None
            self._last_health = None  # SK-H1: last health readout
            self._health_notice = None  # SK-H1: (text, signature)
            self._last_selection_sig = None
            self._options_owner = None  # None | "stock" | "clone"
            self._options_widget = None
            # S14: id(sketch) -> (sketch, {stable geo id: layer});
            # R-15 identity-keyed, not name-keyed (a same-named
            # sketch in another document must not inherit it).
            self._vis_restore = {}
            self._slice_on = False  # S14: this palette turned Slice on
            self._build()
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(self._POLL_MS)

        # -- layout ---------------------------------------------------------
        def _build(self):
            # R-5: status stays pinned at the top and Finish Sketch
            # pinned at the bottom; everything between scrolls, so
            # the palette fits a 1080p window instead of forcing it
            # taller than the screen (minimum height was 1236 px).
            # Keep the dock at its pre-scroll readable width: with
            # only a height minimum the dock shrank to 322 px and
            # the 354 px content clipped horizontally (measured:
            # constraint labels and checkbox indicators off-viewport,
            # clicks lost).  380 = content + margins + scrollbar.
            self.setMinimumWidth(380)
            outer_layout = QtWidgets.QVBoxLayout(self)
            outer_layout.setContentsMargins(8, 8, 8, 8)
            outer_layout.setSpacing(6)
            # Status readout (live, pinned).
            self.status_label = QtWidgets.QLabel("No sketch in edit", self)
            self.status_label.setObjectName("ModernSketchStatusLabel")
            font = self.status_label.font()
            font.setBold(True)
            font.setPointSize(font.pointSize() + 2)
            self.status_label.setFont(font)
            self.status_label.setWordWrap(True)
            outer_layout.addWidget(self.status_label)
            self.detail_label = QtWidgets.QLabel("", self)
            self.detail_label.setObjectName("ModernSketchDetailLabel")
            self.detail_label.setWordWrap(True)
            outer_layout.addWidget(self.detail_label)
            # R-12: visible reasons for disabled rows + D-confirm
            # teaching, pinned with the status (not hover-only).
            self.unavailable_label = QtWidgets.QLabel("", self)
            self.unavailable_label.setObjectName(
                "ModernSketchUnavailableNotes")
            self.unavailable_label.setWordWrap(True)
            # Fixed geometry: notes changing length must not
            # resize the dock (and with it the canvas) mid-tool.
            self.unavailable_label.setMaximumWidth(260)
            self.unavailable_label.setFixedHeight(96)
            outer_layout.addWidget(self.unavailable_label)
            self.d_hint_label = QtWidgets.QLabel(
                "Press D to raise the \u2713 check at the "
                "cursor, then click \u2713 to finish the sketch "
                "\u2014 or click Finish Sketch.", self)
            self.d_hint_label.setObjectName("ModernSketchDHint")
            self.d_hint_label.setWordWrap(True)
            self.d_hint_label.setMaximumWidth(260)
            self.d_hint_label.setFixedHeight(48)
            outer_layout.addWidget(self.d_hint_label)
            self.scroll_area = QtWidgets.QScrollArea(self)
            self.scroll_area.setObjectName("ModernSketchPaletteScroll")
            self.scroll_area.setWidgetResizable(True)
            self.scroll_area.setFrameShape(QtWidgets.QFrame.NoFrame)
            self.scroll_area.setHorizontalScrollBarPolicy(
                QtCore.Qt.ScrollBarAlwaysOff)
            self.scroll_area.setMinimumHeight(0)
            self.scroll_content = QtWidgets.QWidget(self.scroll_area)
            self.scroll_content.setObjectName(
                "ModernSketchPaletteScrollContent")
            layout = QtWidgets.QVBoxLayout(self.scroll_content)
            layout.setContentsMargins(0, 0, 4, 0)
            layout.setSpacing(6)
            self.scroll_area.setWidget(self.scroll_content)
            outer_layout.addWidget(self.scroll_area, 1)
            # Origin-snap prompt (E9): visible while the sketch is empty.
            self.origin_hint = QtWidgets.QLabel(
                "First geometry: snap the first point to the origin "
                "(red dot) to anchor the sketch.", self)
            self.origin_hint.setObjectName("ModernSketchOriginHint")
            self.origin_hint.setWordWrap(True)
            layout.addWidget(self.origin_hint)
            # Per-tool Feature Options (appears while a tool is active).
            self.options_group = QtWidgets.QGroupBox("Feature Options", self)
            self.options_group.setObjectName("ModernSketchFeatureOptions")
            self._options_layout = QtWidgets.QVBoxLayout(self.options_group)
            self._options_title = QtWidgets.QLabel("", self.options_group)
            self._options_title.setObjectName("ModernSketchOptionsTitle")
            self._options_title.setWordWrap(True)
            self._options_layout.addWidget(self._options_title)
            self._options_note = QtWidgets.QLabel("", self.options_group)
            self._options_note.setObjectName("ModernSketchOptionsNote")
            self._options_note.setWordWrap(True)
            self._options_layout.addWidget(self._options_note)
            self.options_group.hide()
            layout.addWidget(self.options_group)
            # Grid + snap in one row (Modern's shipped defaults: on/on).
            grid_snap_row = QtWidgets.QHBoxLayout()
            self.grid_check = QtWidgets.QCheckBox("Grid", self)
            self.grid_check.setObjectName("ModernSketchGridCheck")
            self.grid_check.setToolTip(
                "Show the layout grid for this sketch.")
            self.grid_check.toggled.connect(self._on_grid_toggled)
            grid_snap_row.addWidget(self.grid_check)
            self.snap_check = QtWidgets.QCheckBox("Snap", self)
            self.snap_check.setObjectName("ModernSketchSnapCheck")
            self.snap_check.setToolTip(
                "Snap points to grid points and geometry while "
                "drawing.")
            self.snap_check.toggled.connect(self._on_snap_toggled)
            grid_snap_row.addWidget(self.snap_check)
            grid_snap_row.addStretch(1)
            layout.addLayout(grid_snap_row)
            # R-5 Tools section: every create / modify / dimension
            # tool reachable in sketch context (H-S2: 21 of 29 were
            # command-palette-only while sketching).  Shown subset
            # first, the rest behind More tools; right-click pins or
            # unpins (persisted), Reset restores the defaults.
            self.tools_group = QtWidgets.QGroupBox("Tools", self)
            self.tools_group.setObjectName("ModernSketchTools")
            self._tools_layout = QtWidgets.QVBoxLayout(self.tools_group)
            self.tools_hint = QtWidgets.QLabel(
                "Shown tools — More tools for the rest. "
                "Right-click a tool to pin or unpin it.",
                self.tools_group)
            self.tools_hint.setObjectName("ModernSketchToolsHint")
            self.tools_hint.setWordWrap(True)
            self._tools_layout.addWidget(self.tools_hint)
            # Pin/unpin/reset feedback lives here, not detail_label:
            # the 250 ms poll rewrites detail_label with the geometry
            # readout and would clobber it (the R-4 lesson).
            self.tools_status = QtWidgets.QLabel("", self.tools_group)
            self.tools_status.setObjectName("ModernSketchToolsStatus")
            self.tools_status.setWordWrap(True)
            self._tools_layout.addWidget(self.tools_status)
            self._tools_shown_grid = QtWidgets.QGridLayout()
            self._tools_layout.addLayout(self._tools_shown_grid)
            self.tools_empty_label = QtWidgets.QLabel(
                "No tools shown — open More tools and right-click "
                "one to pin it.", self.tools_group)
            self.tools_empty_label.setObjectName(
                "ModernSketchToolsEmpty")
            self.tools_empty_label.setWordWrap(True)
            self._tools_layout.addWidget(self.tools_empty_label)
            _tools_row = QtWidgets.QHBoxLayout()
            self.tools_more_btn = QtWidgets.QPushButton(
                "More tools", self.tools_group)
            self.tools_more_btn.setObjectName("ModernSketchToolsMore")
            self.tools_more_btn.setCheckable(True)
            self.tools_more_btn.setToolTip(
                "Show every other sketch tool. Right-click one to "
                "pin it into the shown list.")
            self.tools_more_btn.toggled.connect(
                self._on_tools_more_toggled)
            _tools_row.addWidget(self.tools_more_btn)
            self.tools_reset_btn = QtWidgets.QPushButton(
                "Reset", self.tools_group)
            self.tools_reset_btn.setObjectName("ModernSketchToolsReset")
            self.tools_reset_btn.setToolTip(
                "Restore the default shown tools.")
            self.tools_reset_btn.clicked.connect(
                self._on_tools_reset)
            _tools_row.addWidget(self.tools_reset_btn)
            _tools_row.addStretch(1)
            self._tools_layout.addLayout(_tools_row)
            self._tools_overflow = QtWidgets.QWidget(self.tools_group)
            self._tools_overflow.setObjectName(
                "ModernSketchToolsOverflow")
            self._tools_overflow_grid = QtWidgets.QGridLayout(
                self._tools_overflow)
            self._tools_overflow_grid.setContentsMargins(0, 0, 0, 0)
            self._tools_layout.addWidget(self._tools_overflow)
            self._tools_overflow.hide()
            self._tool_buttons = {}
            for _label, _name, _icon in \
                    _Registry.sketch_palette_tools():
                # Short button text for the narrow dock; the tooltip
                # keeps the full registry label.
                _short = _label
                if _short.startswith("Sketch "):
                    _short = _short[len("Sketch "):]
                _short = {
                    "Toggle Dimension Driving": "Driving toggle",
                    "Rectangular Pattern": "Rect. pattern",
                    "Circular Pattern": "Circ. pattern",
                }.get(_short, _short)
                _btn = QtWidgets.QPushButton(_short, self.tools_group)
                _btn.setObjectName("ModernSketchTool_%s" % _name)
                _btn.setToolTip(
                    "%s — right-click to pin or unpin it in the "
                    "shown tools." % _label)
                _ticon = _s14b_icon(_icon)
                if _ticon is not None:
                    _btn.setIcon(_ticon)
                _btn.setMinimumWidth(0)
                _btn.setSizePolicy(
                    QtWidgets.QSizePolicy.Expanding,
                    QtWidgets.QSizePolicy.Fixed)
                _btn.setContextMenuPolicy(
                    QtCore.Qt.CustomContextMenu)
                _btn.clicked.connect(
                    lambda _checked=False, n=_name:
                    self._on_tool_button(n))
                _btn.customContextMenuRequested.connect(
                    lambda _pos, n=_name: self._on_tool_pin_toggle(n))
                self._tool_buttons[_name] = _btn
            self._refresh_tool_buttons()
            layout.addWidget(self.tools_group)
            # S7 Constraints section: one row per Modern constraint
            # (plan §S7 DoD). Emulations carry their label in the
            # button text — never hidden; Curvature is disabled with
            # the reason (C-SK1, no emulation). Clicking a button
            # arms the constraint-apply mode in the manager; the
            # button stays checked while armed, Esc or re-click
            # disarms.
            self.constraints_group = QtWidgets.QGroupBox(
                "Constraints", self)
            self.constraints_group.setObjectName(
                "ModernSketchConstraints")
            self._constraints_layout = QtWidgets.QVBoxLayout(
                self.constraints_group)
            self._constraint_buttons = {}
            for _entry in modern_constraint_catalog():
                _key = _entry["key"]
                _text = _entry["modern"]
                _btn = QtWidgets.QPushButton(_text,
                                             self.constraints_group)
                _btn.setObjectName(
                    "ModernSketchConstraint_%s" % _key)
                _btn.setCheckable(True)
                # S14b: text + icon (Curvature has no icon — see
                # _S14B_CONSTRAINT_ICONS — and stays text-only).
                _cicon = _s14b_constraint_icon(_key)
                if _cicon is not None:
                    _btn.setIcon(_cicon)
                _tip = _entry["hint"]
                if _entry.get("unavailable"):
                    _tip = _entry["unavailable"]
                    _btn.setEnabled(False)
                    _btn.setProperty(
                        "modernUnavailableReason", _tip)
                _btn.setToolTip(_tip)
                _btn.clicked.connect(
                    lambda _checked, k=_key:
                    self._on_constraint_button(k))
                self._constraints_layout.addWidget(_btn)
                self._constraint_buttons[_key] = _btn
            self.constraint_prompt = QtWidgets.QLabel(
                "Pick a constraint, then click geometry in the canvas.",
                self.constraints_group)
            self.constraint_prompt.setObjectName(
                "ModernSketchConstraintPrompt")
            self.constraint_prompt.setWordWrap(True)
            self._constraints_layout.addWidget(self.constraint_prompt)
            layout.addWidget(self.constraints_group)
            # S13 workflow guidance (B1): constraints before
            # dimensions — guide text, never enforcement. The tick
            # rewrites it when dimensions are placed while DoF
            # remains (see _refresh); dimensioning first stays
            # allowed.
            self.workflow_guidance = QtWidgets.QLabel(
                "Work in order: constrain the sketch first, then "
                "add dimensions.",
                self)
            self.workflow_guidance.setObjectName(
                "ModernSketchWorkflowGuidance")
            self.workflow_guidance.setWordWrap(True)
            layout.addWidget(self.workflow_guidance)
            # S8 snap legend (I2): the Modern glyph vocabulary as
            # text. The canvas glyphs themselves (lock / triangle)
            # are C++ scenegraph rendering (C-SK4); the palette
            # shows the legend instead, and the prompt names the
            # live snap while drawing.
            self.snap_legend = QtWidgets.QLabel(
                "Snap — lock: endpoint · triangle: midpoint · "
                "circle: centre · cross: intersection · square: "
                "grid point. Tangent / perpendicular are inferred "
                "while drawing.",
                self)
            self.snap_legend.setObjectName("ModernSketchSnapLegend")
            self.snap_legend.setWordWrap(True)
            layout.addWidget(self.snap_legend)
            # S8b mounting point (NO content in S1): a named, empty
            # section the assumption log attaches to after S8.
            # Hidden until something is mounted. See
            # mount_assumption_log() below.
            self.assumption_group = QtWidgets.QGroupBox("Assumptions", self)
            self.assumption_group.setObjectName(
                "ModernSketchAssumptionLogSection")
            self._assumption_layout = QtWidgets.QVBoxLayout(
                self.assumption_group)
            self.assumption_group.hide()
            layout.addWidget(self.assumption_group)
            # SK-H1 Sketch health: one-click cleanup of extra
            # constraints + the plain-words solver readout. The
            # toggle is the D8 off-switch (persisted
            # SketchHealthEnabled, default on): off hides the status
            # line + the Clean up button and no cleanup runs; the
            # toggle itself stays so it can be turned back on.
            self.health_group = QtWidgets.QGroupBox("Sketch health", self)
            self.health_group.setObjectName("ModernSketchHealth")
            self._health_layout = QtWidgets.QVBoxLayout(self.health_group)
            self.health_toggle = QtWidgets.QCheckBox(
                "Enable sketch health", self.health_group)
            self.health_toggle.setObjectName("ModernSketchHealthToggle")
            self.health_toggle.setToolTip(
                "Sketch health cleanup: remove extra constraints and "
                "read the solver state in plain words. Off hides the "
                "status line and the Clean up button; nothing is "
                "removed automatically either way.")
            self.health_toggle.setChecked(True)
            self.health_toggle.toggled.connect(self._on_health_toggled)
            self._health_layout.addWidget(self.health_toggle)
            self.health_status = QtWidgets.QLabel("", self.health_group)
            self.health_status.setObjectName("ModernSketchHealthStatus")
            self.health_status.setWordWrap(True)
            self._health_layout.addWidget(self.health_status)
            self.health_cleanup_button = QtWidgets.QPushButton(
                "Clean up", self.health_group)
            self.health_cleanup_button.setObjectName(
                "ModernSketchCleanupButton")
            self.health_cleanup_button.setToolTip(
                "Remove the extra constraints the solver reports.")
            self.health_cleanup_button.clicked.connect(
                self._on_cleanup_clicked)
            self._health_layout.addWidget(self.health_cleanup_button)
            layout.addWidget(self.health_group)
            # S9b mounting point: a named, empty Parameters section
            # the manager's panel attaches to when a sketch session
            # starts. Hidden until something is mounted. See
            # mount_parameters_panel() below. Always shows Add — an
            # empty parameter list is the normal starting state.
            self.parameters_group = QtWidgets.QGroupBox("Parameters", self)
            self.parameters_group.setObjectName(
                "ModernSketchParametersSection")
            self._parameters_layout = QtWidgets.QVBoxLayout(
                self.parameters_group)
            self.parameters_group.hide()
            layout.addWidget(self.parameters_group)
            # S14 Visibility (E2 remainder): one checkbox per
            # category. Profile / Points / Construction move geometry
            # to / from the stock Hidden visual layer (layer 2);
            # Dimensions / Constraints move constraints to / from
            # virtual space. Projected has no stock hide path
            # (external geometry is rebuilt from its link on every
            # recompute) — the row stays, disabled, with the reason
            # in its tooltip. The tick syncs the boxes from the
            # sketch (see _refresh) and hides new geometry that
            # lands in a hidden category, so the rows are live
            # filters, not one-shot moves.
            self.visibility_group = QtWidgets.QGroupBox("Visibility",
                                                        self)
            self.visibility_group.setObjectName(
                "ModernSketchVisibility")
            self._visibility_layout = QtWidgets.QVBoxLayout(
                self.visibility_group)
            self._visibility_checks = {}
            for _cat in _VIS_CATEGORIES:
                _box = QtWidgets.QCheckBox(_cat, self.visibility_group)
                _box.setObjectName("ModernSketchVis%s" % _cat)
                if _cat == "Projected":
                    _box.setEnabled(False)
                    _box.setChecked(True)
                    _reason = (
                        "Projected geometry cannot be hidden "
                        "\u2014 it is rebuilt from its link "
                        "whenever the sketch updates, so it "
                        "always shows.")
                    _box.setToolTip(_reason)
                    _box.setProperty(
                        "modernUnavailableReason", _reason)
                else:
                    _box.setChecked(True)
                    if _cat in ("Profile", "Points", "Construction"):
                        _tip = ("Show / hide %s geometry."
                                % _cat.lower())
                    elif _cat == "Dimensions":
                        _tip = "Show / hide dimensions."
                    else:
                        _tip = "Show / hide constraint icons."
                    _box.setToolTip(_tip)
                    _box.toggled.connect(
                        lambda _checked, c=_cat:
                        self._on_visibility_toggled(c, _checked))
                self._visibility_layout.addWidget(_box)
                self._visibility_checks[_cat] = _box
            layout.addWidget(self.visibility_group)
            # S14 View rows: Slice, Look At, 3D Sketch.
            self.view_group = QtWidgets.QGroupBox("View", self)
            self.view_group.setObjectName("ModernSketchView")
            self._view_layout = QtWidgets.QVBoxLayout(self.view_group)
            self.slice_check = QtWidgets.QCheckBox("Slice", self.view_group)
            self.slice_check.setObjectName("ModernSketchSliceCheck")
            self.slice_check.setToolTip(
                "Slice: cut away the solid above the sketch plane "
                "so the sketch is easier to see. The sketch "
                "itself stays visible.")
            self.slice_check.toggled.connect(self._on_slice_toggled)
            self._view_layout.addWidget(self.slice_check)
            self.look_at_btn = QtWidgets.QPushButton("Look At",
                                                     self.view_group)
            self.look_at_btn.setObjectName("ModernSketchLookAtButton")
            # S14b: text + icon (stock Sketcher_ViewSketch).
            _look_icon = _s14b_icon("Sketcher_ViewSketch")
            if _look_icon is not None:
                self.look_at_btn.setIcon(_look_icon)
            self.look_at_btn.setToolTip(
                "Look At: face the sketch plane straight on.")
            self.look_at_btn.clicked.connect(self._on_look_at)
            self._view_layout.addWidget(self.look_at_btn)
            self.sketch3d_check = QtWidgets.QCheckBox(
                "3D Sketch", self.view_group)
            self.sketch3d_check.setObjectName("ModernSketch3DSketchCheck")
            self.sketch3d_check.setEnabled(False)
            _reason_3d = (
                "3D sketch is not available yet \u2014 sketches "
                "are flat, on one plane.")
            self.sketch3d_check.setToolTip(_reason_3d)
            self.sketch3d_check.setProperty(
                "modernUnavailableReason", _reason_3d)
            self._view_layout.addWidget(self.sketch3d_check)
            layout.addWidget(self.view_group)
            layout.addStretch(1)
            # Finish Sketch (returns to the flow via P5/P9), pinned
            # below the scroll area so it is always visible (R-5).
            self.finish_btn = QtWidgets.QPushButton("Finish Sketch", self)
            self.finish_btn.setObjectName("ModernSketchFinishButton")
            # S14b: text + icon (stock Sketcher_CloseSketch).
            _fin_icon = _s14b_icon("Sketcher_CloseSketch")
            if _fin_icon is not None:
                self.finish_btn.setIcon(_fin_icon)
            self.finish_btn.setToolTip(
                "Close the sketch and return to the feature flow.")
            self.finish_btn.clicked.connect(self._on_finish)
            outer_layout.addWidget(self.finish_btn)

        def ensure_visible(self, widget):
            """Scroll ``widget`` into the palette viewport (R-5).

            The palette sections live in a scroll area now; callers
            that click a section widget (the gates, future guided
            flows) scroll first, exactly as a user would.  Returns
            True when the widget is in the scroll content."""
            try:
                if widget is None or not self.scroll_area.isAncestorOf(
                        widget):
                    return False
                self.scroll_area.ensureWidgetVisible(widget, 60, 60)
                Gui.updateGui()
                QtWidgets.QApplication.processEvents()
                return True
            except Exception:
                return False

        # -- R-5 Tools section ---------------------------------------------
        def _refresh_tool_buttons(self):
            """Re-grid the tool buttons: shown subset first, the
            rest in the overflow, both from the registry list."""
            shown = sketch_palette_shown_tools()
            for grid in (self._tools_shown_grid,
                         self._tools_overflow_grid):
                while grid.count():
                    grid.takeAt(0)
            shown_set = set(shown)
            for index, name in enumerate(shown):
                btn = self._tool_buttons[name]
                btn.setParent(self.tools_group)
                self._tools_shown_grid.addWidget(
                    btn, index // 2, index % 2)
                btn.show()
            overflow = [name for _label, name, _icon
                        in _Registry.sketch_palette_tools()
                        if name not in shown_set]
            for index, name in enumerate(overflow):
                btn = self._tool_buttons[name]
                btn.setParent(self._tools_overflow)
                self._tools_overflow_grid.addWidget(
                    btn, index // 2, index % 2)
                btn.show()
            self.tools_empty_label.setVisible(not shown)
            expanded = self.tools_more_btn.isChecked()
            self._tools_overflow.setVisible(expanded)
            self.tools_more_btn.setText(
                "Fewer tools" if expanded
                else "More tools (%d)" % len(overflow))

        def _on_tools_more_toggled(self, _checked):
            self._refresh_tool_buttons()

        def _on_tools_reset(self):
            reset_sketch_palette_shown_tools()
            self._refresh_tool_buttons()
            self.tools_status.setText(
                "Shown tools reset to the defaults.")

        def _on_tool_pin_toggle(self, name):
            shown = list(sketch_palette_shown_tools())
            entry = _Registry.command(name)
            label = entry["label"] if entry else name
            if name in shown:
                shown.remove(name)
                set_sketch_palette_shown_tools(shown)
                self._refresh_tool_buttons()
                self.tools_status.setText(
                    "Unpinned %s — find it under More tools." % label)
            else:
                shown.append(name)
                set_sketch_palette_shown_tools(shown)
                self._refresh_tool_buttons()
                self.tools_status.setText(
                    "Pinned %s to the shown tools." % label)

        def _on_tool_button(self, name):
            entry = _Registry.command(name)
            label = entry["label"] if entry else name
            try:
                Gui.runCommand(name)
            except Exception as exc:  # noqa: BLE001 - say it, don't die
                self.tools_status.setText(
                    "Could not start %s: %s" % (label, exc))
                App.Console.PrintWarning(
                    "ModernDisplay: sketch tool %s failed (%s)\n"
                    % (name, exc))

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
                    "This tool's options are in the sketch task "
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

        def mount_parameters_panel(self, widget):
            """Attach the S9b Parameters panel to the palette.

            S1 leaves the section empty and hidden; S9b calls this
            with its panel widget, which makes the section visible.
            Returns True. No panel content is built here.
            """
            try:
                widget.setParent(self.parameters_group)
            except Exception:
                pass
            self._parameters_layout.addWidget(widget)
            try:
                widget.show()
            except Exception:
                pass
            self.parameters_group.show()
            return True

        def unmount_parameters_panel(self):
            """Detach any mounted Parameters panel; hide the section."""
            while self._parameters_layout.count():
                item = self._parameters_layout.takeAt(0)
                try:
                    w = item.widget()
                    if w is not None:
                        w.setParent(None)
                except Exception:
                    pass
            self.parameters_group.hide()
            return True

        # -- S7 Constraints section ----------------------------------------
        def _on_constraint_button(self, key):
            """A constraint button: arm the apply mode, or disarm
            when the armed one is re-clicked."""
            try:
                manager = dimension_manager()
            except Exception:
                manager = None
            if manager is None:
                return
            try:
                if manager.constraint_tool_active() \
                        and manager.constraint_tool_key() == key:
                    manager.cancel_constraint_tool()
                else:
                    manager.start_constraint_tool(key)
            except Exception:
                pass

        def set_constraint_prompt(self, text):
            """Set the Constraints section's prompt line."""
            try:
                self.constraint_prompt.setText(text)
            except Exception:
                pass

        def set_constraint_active(self, key):
            """Check the armed constraint's button, uncheck the rest."""
            try:
                for k, btn in self._constraint_buttons.items():
                    try:
                        btn.setChecked(k == key)
                    except Exception:
                        pass
            except Exception:
                pass

        def clear_constraint_active(self):
            self.set_constraint_active(None)

        # -- controls -------------------------------------------------------
        def _on_grid_toggled(self, checked):
            sk = sketch_in_edit()
            if sk is None:
                return
            set_grid_visible(sk, bool(checked))

        # -- SK-H1: Sketch health section ---------------------------------
        def set_health_notice(self, text):
            """Sticky SK-H1 notice, shown with the readout until the
            sketch changes (signature-keyed)."""
            try:
                sk = sketch_in_edit()
                if sk is not None:
                    sig = (len(sk.Geometry), len(sk.Constraints))
                else:
                    sig = None
            except Exception:
                sig = None
            try:
                self._health_notice = (str(text), sig)
            except Exception:
                pass

        def _refresh_health(self, sk, signature):
            """Sync the SK-H1 health section from the last readout."""
            try:
                enabled = sketch_health_enabled()
            except Exception:
                enabled = True
            try:
                self.health_toggle.blockSignals(True)
                try:
                    self.health_toggle.setChecked(bool(enabled))
                finally:
                    self.health_toggle.blockSignals(False)
            except Exception:
                pass
            if not enabled:
                try:
                    self.health_status.hide()
                except Exception:
                    pass
                try:
                    self.health_cleanup_button.hide()
                except Exception:
                    pass
                return
            try:
                self.health_status.show()
            except Exception:
                pass
            try:
                self.health_cleanup_button.show()
            except Exception:
                pass
            health = getattr(self, "_last_health", None)
            if health is None:
                return
            text, can_clean, reason = health
            notice = getattr(self, "_health_notice", None)
            if notice is not None:
                try:
                    notice_text, notice_sig = notice
                    if notice_sig == signature:
                        text = ("%s %s" % (notice_text, text)
                                if text else notice_text)
                except Exception:
                    pass
            try:
                self.health_status.setText(text)
            except Exception:
                pass
            try:
                self.health_cleanup_button.setEnabled(bool(can_clean))
            except Exception:
                pass
            try:
                self.health_cleanup_button.setToolTip(
                    reason if reason else
                    "Remove the extra constraints the solver reports.")
            except Exception:
                pass

        def _on_cleanup_clicked(self):
            """SK-H1: run the cleanup on the session sketch (the only
            entry point besides the Modern_SketchCleanup command)."""
            try:
                if not sketch_health_enabled():
                    return
            except Exception:
                pass
            try:
                mgr = dimension_manager()
            except Exception:
                mgr = None
            if mgr is None:
                return
            try:
                mgr.cleanup_sketch_health()
            except Exception:
                return
            try:
                sk = sketch_in_edit()
                if sk is not None:
                    self._refresh(sk)
            except Exception:
                pass

        def _on_health_toggled(self, checked):
            """SK-H1 D8 switch: persist + refresh the section."""
            try:
                set_sketch_health_enabled(bool(checked))
            except Exception:
                pass
            try:
                sk = sketch_in_edit()
                if sk is not None:
                    self._refresh(sk)
            except Exception:
                pass

        def _on_snap_toggled(self, checked):
            self._snap_touched = True
            set_snap(bool(checked))

        # -- S14 Visibility / View --------------------------------------
        def _on_visibility_toggled(self, category, checked):
            """A Visibility checkbox: hide / show the category for
            the sketch in edit, inside one undo step. Geometry
            categories move to / from the Hidden layer (the restore
            map remembers where each geometry came from, per
            sketch); constraint categories move to / from virtual
            space. Projected has no handler (the row is disabled)."""
            sk = sketch_in_edit()
            if sk is None:
                return
            try:
                doc = sk.Document
                if doc is not None:
                    doc.openTransaction(
                        "Modern %s %s"
                        % ("Show" if checked else "Hide", category))
            except Exception:
                pass
            try:
                if category in ("Profile", "Points", "Construction"):
                    restore = self._vis_restore_for(sk)
                    set_sketch_category_visible(
                        sk, category, bool(checked), restore)
                elif category in ("Dimensions", "Constraints"):
                    set_constraint_category_visible(
                        sk, category, bool(checked))
            except Exception:
                pass
            try:
                if sk.Document is not None:
                    sk.Document.commitTransaction()
            except Exception:
                pass

        def _on_slice_toggled(self, checked):
            """The Slice checkbox: the clipping plane on / off."""
            sk = sketch_in_edit()
            if sk is None:
                return
            try:
                if set_slice(sk, bool(checked)):
                    self._slice_on = bool(checked)
            except Exception:
                pass

        def _on_look_at(self):
            """The Look At button: camera normal to the sketch
            plane (stock Sketcher_ViewSketch — the same call S1's
            snap_view_face_on makes on sketch entry). The stock
            command animates the orientation, so the change lands
            over the next event-loop passes, not synchronously."""
            try:
                snap_view_face_on()
            except Exception:
                pass

        def _sync_visibility(self, sk):
            """Sync the Visibility checkboxes + Slice checkbox from
            the live sketch/view state (signals blocked, so the sync
            never re-fires the toggles). Called from _refresh on
            signature change / heartbeat."""
            try:
                state = sketch_visibility_state(sk)
                for cat, box in self._visibility_checks.items():
                    try:
                        box.blockSignals(True)
                        try:
                            box.setChecked(bool(state.get(cat, True)))
                        finally:
                            box.blockSignals(False)
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                active = slice_active()
                self.slice_check.blockSignals(True)
                try:
                    self.slice_check.setChecked(bool(active))
                finally:
                    self.slice_check.blockSignals(False)
            except Exception:
                pass

        def _apply_hidden_categories(self, sk):
            """Hide new geometry / constraints that landed in a
            hidden category (so the Visibility rows are live filters:
            a line drawn while Profile is hidden stays hidden).
            Pre-scans what needs moving, then applies it in one undo
            step; a no-op tick touches nothing."""
            try:
                state = sketch_visibility_state(sk)
            except Exception:
                return
            try:
                to_hide_geo = []
                restore = self._vis_restore_for(sk)
                for cat in ("Profile", "Points", "Construction"):
                    if state.get(cat, True):
                        continue
                    # Hidden: any category geometry not already on
                    # the Hidden layer is new geometry drawn while
                    # the category was hidden (it lands on layer 0).
                    for gid in category_geo_ids(sk, cat):
                        if geometry_visual_layer(
                                sk, gid) != _VIS_HIDDEN_LAYER:
                            to_hide_geo.append((cat, gid))
                to_hide_con = []
                for cat in ("Dimensions", "Constraints"):
                    if state.get(cat, True):
                        continue
                    for i in category_constraint_indices(sk, cat):
                        try:
                            if not sk.getVirtualSpace(i):
                                to_hide_con.append(i)
                        except Exception:
                            continue
                if not to_hide_geo and not to_hide_con:
                    return
                try:
                    if sk.Document is not None:
                        sk.Document.openTransaction(
                            "Modern Hide in hidden category")
                except Exception:
                    pass
                try:
                    for cat, gid in to_hide_geo:
                        try:
                            restore[geometry_stable_id(sk, gid)] = \
                                geometry_visual_layer(sk, gid)
                        except Exception:
                            pass
                        set_geometry_visual_layer(
                            sk, gid, _VIS_HIDDEN_LAYER)
                    for i in to_hide_con:
                        try:
                            sk.setVirtualSpace(i, True)
                        except Exception:
                            pass
                finally:
                    try:
                        if sk.Document is not None:
                            sk.Document.commitTransaction()
                    except Exception:
                        pass
                try:
                    sk.solve()
                except Exception:
                    pass
            except Exception:
                pass

        def _vis_restore_for(self, sk):
            """The visibility-restore map for exactly this live
            sketch (R-15), pruning entries whose document closed."""
            for key, (stored, _restore) in \
                    list(self._vis_restore.items()):
                try:
                    live = any(
                        d is stored.Document
                        for d in App.listDocuments().values())
                except Exception:
                    live = False
                if not live:
                    self._vis_restore.pop(key, None)
            entry = self._vis_restore.get(id(sk))
            if entry is None or entry[0] is not sk:
                entry = (sk, {})
                self._vis_restore[id(sk)] = entry
            return entry[1]

        def _on_finish(self):
            if not finish_sketch():
                App.Console.PrintWarning(
                    "Modern Sketch Palette: Finish Sketch could not "
                    "close the sketch edit\\n")

        # -- poll -----------------------------------------------------------
        def _tick(self):
            try:
                self._poll()
            except Exception as exc:  # noqa: BLE001 - poll never breaks UI
                App.Console.PrintWarning(
                    "Modern Sketch Palette: poll failed (%s)\\n" % exc)

        def _poll(self):
            sk = sketch_in_edit()
            if sk is None:
                if self._session_sketch is not None:
                    self._end_session()
                return
            if not same_session(
                    getattr(self, "_session_identity", None), sk):
                self._begin_session(sk)
            self._refresh(sk)

        def _begin_session(self, sk):
            """A sketch entered edit: apply Modern defaults, arm the
            P9 flow return (unless P5 owns it), show the palette."""
            self._session_sketch = sk.Name
            self._session_identity = session_identity(sk)
            self._snap_touched = False
            self._slice_on = False
            self._last_signature = None
            self._last_solve = 0.0
            self._last_summary = None
            self._last_health = None  # SK-H1: fresh sketch, fresh readout
            self._health_notice = None
            self._last_selection_sig = None
            self._prev_defaults = apply_modern_sketch_defaults(sk)
            try:
                import ModernDisplayGuided as _Guided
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
            the poll owned, hide the palette. The Slice plane is
            view-global, so a palette-turned-on slice is removed
            here — it must not keep clipping the model after the
            sketch closes. Visibility hides are document state the
            user chose (layer / virtual-space moves); they persist
            like any stock Elements-panel hide."""
            restore_sketch_defaults(self._prev_defaults, self._snap_touched)
            self._prev_defaults = None
            self._session_sketch = None
            self._session_identity = None
            self._last_signature = None
            self._last_summary = None
            if self._slice_on:
                try:
                    set_slice(None, False)
                except Exception:
                    pass
                self._slice_on = False
            self.clear_feature_options(owner="stock")
            dock = sketch_palette_dock()
            if dock is not None:
                try:
                    dock.hide()
                except Exception:
                    pass

        def _refresh_r12_notes(self):
            """R-12: pinned visible reasons for disabled rows and
            the D-confirm hint (hidden when the D switch is off)."""
            try:
                import ModernDisplayPanelBase as _PanelBase
                notes = _PanelBase.unavailable_notes(self)
                text = " ".join(notes)
                if self.unavailable_label.text() != text:
                    self.unavailable_label.setText(text)
                self.unavailable_label.setVisible(bool(text))
            except Exception:
                pass
            try:
                import ModernDisplayQuickBar as _QuickBar
                self.d_hint_label.setVisible(
                    bool(_QuickBar.confirm_key_enabled()))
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
            # S14: capture the change flags BEFORE the solve block
            # below updates them — _sync_visibility /
            # _apply_hidden_categories use the same gating.
            sig_changed = (signature != self._last_signature)
            heartbeat_due = (now - self._last_solve
                             >= self._SOLVE_HEARTBEAT_S)
            if (sig_changed
                    or self._last_summary is None
                    or heartbeat_due):
                summary = sketch_summary(sk)
                self._last_signature = signature
                self._last_solve = now
                self._last_summary = summary
                # SK-H1: health readout follows the same gating —
                # it needs the solver state the summary's solve
                # just refreshed (solve=False: no second solve).
                try:
                    self._last_health = health_readout(sk, solve=False)
                except Exception:
                    self._last_health = None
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
                    "Under-constrained \u2014 %d degree%s of freedom left"
                    % (dof, "" if dof == 1 else "s"))
            detail = []
            if summary.get("geometry") is not None:
                detail.append("%d geometry" % summary["geometry"])
            if summary.get("constraints") is not None:
                detail.append("%d constraints" % summary["constraints"])
            if summary.get("solve_rc"):
                detail.append("the solver could not fully solve this sketch")
            if summary.get("error"):
                detail.append("error: %s" % summary["error"])
            self.detail_label.setText(" \u00b7 ".join(detail))
            self._refresh_r12_notes()
            # SK-H1: Sketch health section follows the live solver
            # state (same gating as the summary above). The sticky
            # notice (post-cleanup / per-row Undo) overlays the
            # readout while the signature it was set for still holds.
            try:
                self._refresh_health(sk, signature)
            except Exception:
                pass
            # Origin hint (E9): only while the sketch is empty.
            try:
                self.origin_hint.setVisible(
                    (summary.get("geometry") or 0) == 0)
            except Exception:
                pass
            # S13 workflow guidance (B1): when driving dimensions
            # exist while DoF remains, name the counts — the advice
            # matters exactly then. Otherwise the neutral text.
            # Never enforcement: dimensioning first stays allowed.
            try:
                n_driving = len(dimensional_constraint_indices(sk))
                _dof = summary.get("dof")
                if n_driving > 0 and _dof:
                    self.workflow_guidance.setText(
                        "Tip: %d dimension%s placed with %d DoF "
                        "still open — constrain first, then "
                        "dimension." % (
                            n_driving,
                            "s" if n_driving != 1 else "",
                            _dof))
                else:
                    self.workflow_guidance.setText(
                        "Work in order: constrain the sketch "
                        "first, then add dimensions.")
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
            # S14: Visibility + Slice rows follow the live state, and
            # new geometry landing in a hidden category is hidden
            # (the rows are live filters). Only on signature change
            # or the heartbeat — the same gating as the solve above —
            # so a steady-state tick touches nothing.
            if sig_changed or heartbeat_due:
                try:
                    self._sync_visibility(sk)
                except Exception:
                    pass
                try:
                    self._apply_hidden_categories(sk)
                except Exception:
                    pass
            # S8 grey-out (I5): the constraint buttons follow the
            # current selection — a button is enabled exactly when
            # the selection can satisfy that constraint's pick plan
            # (constraint_greyout). No selection: everything is
            # available (arm-then-pick); Curvature is always off.
            # Only recomputed when the selection signature moves, and
            # never while a constraint tool is armed (the armed
            # button stays checked and the mode owns the picks).
            try:
                mgr = dimension_manager()
                armed = bool(mgr is not None
                             and mgr.constraint_tool_active())
            except Exception:
                armed = False
            if not armed:
                try:
                    subs = []
                    if Gui is not None:
                        for sel in Gui.Selection.getSelectionEx():
                            try:
                                if sel.ObjectName == sk.Name:
                                    subs.extend(sel.SubElementNames)
                            except Exception:
                                continue
                    sig = tuple(sorted(subs))
                    if sig != getattr(self, "_last_selection_sig",
                                      None):
                        self._last_selection_sig = sig
                        grey = constraint_greyout(sk, subs)
                        for _k, _btn in self._constraint_buttons.items():
                            try:
                                _btn.setEnabled(bool(grey.get(_k, True)))
                            except Exception:
                                pass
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
                "ModernDisplay: sketch palette created (right dock, "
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
        # S2 dimension manager (drag overlay + Dimension tool +
        # double-click datum editor): self-polling, started on
        # activation; harmless when no sketch is in edit.
        try:
            _mgr = dimension_manager()
            if _mgr is not None:
                _mgr.start()
        except Exception:
            pass
        return dock
    except Exception as exc:  # noqa: BLE001 - dock never breaks activation
        App.Console.PrintWarning(
            "ModernDisplay: sketch palette could not be created (%s)\\n"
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
# S2 GUI: floating value box, dimension manager (drag overlay + Dimension
# tool + double-click datum editor). Gui Python only.
#
# What the probes established (2026-12-07, stock 26.3, Xvfb):
# - The stock tools' task-panel QuantitySpinBoxes DO show live drag
#   values, but they lag, freeze, accumulate stale siblings across
#   tool activations, and a programmatic setValue() corrupts the tool
#   (probe_s2_override: the rect never completed afterwards). The
#   clone therefore NEVER writes the stock spinboxes. Live values
#   come from the clone's own geometry (camera_ray + the drag start),
#   and a typed value is applied by clicking the computed point
#   (the public click path) and then pinning the exact value with a
#   driving dimension (the S2 engine) — the value the user typed is
#   exact, not click-quantised.
# - Datum labels are NOT getObjectInfo-pickable (scans find nothing
#   even on the geometry itself), so the double-click editor locates
#   the datum by its anchor (dimension_anchor) instead.
# - Clicking exactly on the origin as a rectangle's first corner
#   breaks the stock rect tool (probe_s2_shot vs probe_s2_stock3);
#   the gates start rect drags off-origin.
# ---------------------------------------------------------------------------

def _sketch_plane_hit(sketch, ray_origin, ray_dir):
    """Sketch-local (x, y) point where the ray meets the sketch plane."""
    try:
        placement = sketch.Placement
        normal = placement.Rotation.multVec(App.Vector(0, 0, 1))
        hit = ray_plane_hit(ray_origin, ray_dir, placement.Base, normal)
        if hit is None:
            return None
        local = placement.inverse().multVec(hit[1])
        return App.Vector(local.x, local.y, 0.0)
    except Exception:
        return None


def _sketch_local_to_global(sketch, local_pt):
    """Global 3D point for a sketch-local (x, y, 0) point."""
    try:
        return sketch.Placement.multVec(App.Vector(local_pt))
    except Exception:
        return None


def _gl_widget():
    """The 3D view's QOpenGLWidget, or None (S1 _viewport_size pattern)."""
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
                    return w
    except Exception:
        return None
    return None


def _project_to_raw_viewport(view, vec3d):
    """Raw viewport pixels (Y from bottom) where vec3d renders.

    getPointOnViewport projects with the view volume at the
    viewport aspect, which overstates offsets from the centre by
    vp_h/vp_w when the GL widget is portrait; the renderer (and
    stock picking) scale by the smaller dimension instead.
    Correct the offset-from-centre so the result is the pixel the
    point actually draws at, in both aspects.  Returns (x, y)
    floats, or None.
    """
    try:
        px = view.getPointOnViewport(vec3d)
        try:
            x, y = float(px[0]), float(px[1])
        except Exception:
            x, y = float(px.x), float(px.y)
        vp = _viewport_size()
        if vp is not None and vp[0] > 0 and vp[1] > vp[0]:
            k = float(vp[0]) / float(vp[1])
            x = vp[0] / 2.0 + (x - vp[0] / 2.0) * k
            y = vp[1] / 2.0 + (y - vp[1] / 2.0) * k
        return (x, y)
    except Exception:
        return None


def _to_gl_local(vec3d):
    """Qt coords (Y from top) in the GL widget for a global 3D point.

    The S1 corrected mapping: raw viewport pixels (Y from the
    bottom, portrait-corrected by _project_to_raw_viewport);
    divide by the device pixel ratio and flip Y for Qt.
    """
    if Gui is None:
        return None
    try:
        view = Gui.ActiveDocument.ActiveView
        proj = _project_to_raw_viewport(view, vec3d)
        if proj is None:
            return None
        x, y = proj
        gl = _gl_widget()
        try:
            dpr = gl.devicePixelRatio() or 1.0 if gl is not None else 1.0
        except Exception:
            dpr = 1.0
        height = gl.height() if gl is not None else 0
        return QtCore.QPoint(int(round(x / dpr)),
                             int(round(height - y / dpr - 1)))
    except Exception:
        return None


def _qt_to_raw_viewport(qt_point):
    """Raw viewport coords (Y from bottom) for a GL-local Qt point."""
    try:
        gl = _gl_widget()
        dpr = gl.devicePixelRatio() or 1.0 if gl is not None else 1.0
        height = gl.height() if gl is not None else 0
        return (qt_point.x() * dpr, (height - qt_point.y() - 1) * dpr)
    except Exception:
        return None


def _live_cursor_qt(recorded=None):
    """GL-local Qt point for the LIVE system cursor, or ``recorded``.

    The live system cursor is the source for real-mouse hover —
    real mice move it. Under QTest it does NOT move (disproved by
    the S8 GUI gate: the hover showed the sacrificial move's grid
    point until the overlay switched to the recorded pair), so
    tick-based hover reads use the recorded (position, viewport)
    pair first (see _recorded_cursor_sketch_point) and this
    function only as a live-mouse fallback. The recorded MouseMove
    position is only a fallback for when the system cursor is not
    over the GL widget. A recorded position goes stale the moment
    the tool that produced it stops delivering moves (the 3-point
    arc handler grabs them — the filter never fires during an arc
    drag), so it must never override the live cursor: a stale
    recorded point once made the arc chord read 64.31 mm for a
    27.94 mm drag.
    """
    try:
        gl = _gl_widget()
        if gl is not None:
            pos = gl.mapFromGlobal(QtGui.QCursor.pos())
            if 0 <= pos.x() <= gl.width() \
                    and 0 <= pos.y() <= gl.height():
                return pos
    except Exception:
        pass
    return recorded


def _cursor_sketch_point(sketch, qt_pos=None):
    """Sketch-local point under the mouse cursor, or None.

    ``qt_pos`` is the last recorded GL-local Qt mouse position (the
    manager's event filter records every MouseMove it sees). It is
    only a fallback — the live system cursor wins whenever it is
    over the GL widget (see _live_cursor_qt). The cursor must be
    over the GL widget; otherwise None (the poll keeps the last
    values instead of jumping).
    """
    if Gui is None or QtWidgets is None:
        return None
    try:
        gl = _gl_widget()
        if gl is None:
            return None
        pos = _live_cursor_qt(qt_pos)
        if pos is None:
            return None
        if pos.x() < 0 or pos.y() < 0:
            return None
        if pos.x() > gl.width() or pos.y() > gl.height():
            return None
        raw = _qt_to_raw_viewport(pos)
        vp = _viewport_size()
        if raw is None or vp is None:
            return None
        view = Gui.ActiveDocument.ActiveView
        ray = camera_ray(view, raw[0], raw[1], vp[0], vp[1])
        if ray is None:
            return None
        return _sketch_plane_hit(sketch, ray[0], ray[1])
    except Exception:
        return None


def _sketch_point_from_qt(sketch, qt_pos, vp=None):
    """Sketch-local point under a GL-local Qt position — no live
    cursor involved. For event-driven handlers (a drag move), the
    event's own position IS the current mouse position, and it is
    the accurate source: probed S6, during a press+move drag
    QCursor.pos() stays frozen at the press point while the
    event.pos() tracks every move (the live cursor is only
    reliable for hover moves). _cursor_sketch_point prefers the
    live cursor and must not be used here.

    ``vp`` is the (width, height) viewport in device pixels to
    convert with — the one recorded at the same event as
    ``qt_pos`` (S7). When omitted, the current viewport is read.
    A viewport recorded with the position is required for
    tick-based reads: a dock resize between the move and the
    tick shifts the viewport centre, and converting with the
    current viewport misplaces the point (see _last_mouse_vp).
    """
    if Gui is None or QtWidgets is None or qt_pos is None:
        return None
    try:
        if vp is None:
            raw = _qt_to_raw_viewport(qt_pos)
            vp = _viewport_size()
        else:
            gl = _gl_widget()
            dpr = gl.devicePixelRatio() or 1.0 if gl is not None else 1.0
            raw = (qt_pos.x() * dpr, (vp[1] - qt_pos.y() - 1) * dpr)
        if raw is None or vp is None:
            return None
        view = Gui.ActiveDocument.ActiveView
        ray = camera_ray(view, raw[0], raw[1], vp[0], vp[1])
        if ray is None:
            return None
        return _sketch_plane_hit(sketch, ray[0], ray[1])
    except Exception:
        return None


def _recorded_cursor_sketch_point(sketch, qt_pos, vp):
    """Sketch-local point under the last recorded mouse position,
    converted with the viewport recorded at the same event (S7).

    This is the correct source for tick-based hover reads: the
    live cursor has no viewport attached to it, and the viewport
    can resize (palette dock) between a mouse move and the tick
    that reads it. Both arguments None (no move recorded yet)
    returns None; a missing viewport falls back to the current
    one via _sketch_point_from_qt.
    """
    if qt_pos is None:
        return None
    try:
        return _sketch_point_from_qt(sketch, qt_pos, vp)
    except Exception:
        return None


def _point_near_sketch_geometry(sketch, pt, tol_mm):
    """True when a sketch-plane point is within tol of any geometry."""
    try:
        pt = App.Vector(pt)
    except Exception:
        return False
    try:
        for geo in sketch.Geometry:
            try:
                if geo.TypeId == "Part::GeomLineSegment":
                    a, b = geo.StartPoint, geo.EndPoint
                    ab = b.sub(a)
                    denom = ab.Length ** 2
                    if denom < 1e-18:
                        d = (pt.sub(a)).Length
                    else:
                        t = max(0.0, min(1.0, (pt.sub(a)).dot(ab) / denom))
                        d = (pt.sub(a.add(ab.multiply(t)))).Length
                    if d <= tol_mm:
                        return True
                elif geo.TypeId in ("Part::GeomCircle",
                                    "Part::GeomArcOfCircle"):
                    d = abs((pt.sub(geo.Center)).Length - geo.Radius)
                    if d <= tol_mm:
                        return True
                else:
                    for end in (geo.StartPoint, geo.EndPoint):
                        if (pt.sub(end)).Length <= tol_mm:
                            return True
            except Exception:
                continue
    except Exception:
        pass
    return False


_coin = None
_coin_tried = False


def _coin_module():
    """pivy.coin, imported lazily once (S6 spline tangent handles).

    Mirrors the P4 gap-marker pattern in ModernDisplayGuided: returns
    None when pivy is unavailable — the handles are then simply not
    drawn, and the spline tools still place geometry."""
    global _coin, _coin_tried
    if _coin_tried:
        return _coin
    _coin_tried = True
    try:
        from pivy import coin as _c
        _coin = _c
    except Exception:
        _coin = None
    return _coin


if QtWidgets is not None:

    class DimensionValueBox(QtWidgets.QWidget):
        """Floating in-canvas value box (S2): live drag values, the
        Dimension tool's value entry, and the double-click datum
        editor — one widget, three modes.

        A child of the GL widget, positioned near the cursor. Fields
        are (key, label, value, unit, editable) rows; typing in a
        field marks it user-typed (live updates never overwrite a
        typed or focused field). Return commits, Esc cancels. In
        "edit" mode every valid keystroke applies live (setDatum +
        solve) through on_live_change.
        """

        def __init__(self, parent=None):
            super().__init__(parent)
            self._fields = {}  # key -> (label_widget, line_edit)
            self._typed = set()
            self._mode = None
            self.on_commit = None
            self.on_cancel = None
            self.on_live_change = None
            self._build()

        def _build(self):
            self.setObjectName("ModernDimensionValueBox")
            self.setWindowFlags(QtCore.Qt.Widget)
            self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, False)
            # S13 (ep-4 fix): mouse tracking on, so moves over the
            # box reach mouseMoveEvent below (QWidget tracking
            # defaults off — without this the forward never fires).
            self.setMouseTracking(True)
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(6, 4, 6, 4)
            self.title_label = QtWidgets.QLabel("", self)
            self.title_label.setObjectName("ModernDimBoxTitle")
            self.title_label.setWordWrap(True)
            layout.addWidget(self.title_label)
            self.fields_layout = QtWidgets.QHBoxLayout()
            layout.addLayout(self.fields_layout)
            self.hint_label = QtWidgets.QLabel("", self)
            self.hint_label.setObjectName("ModernDimBoxHint")
            self.hint_label.setWordWrap(True)
            layout.addWidget(self.hint_label)
            self.actions_layout = QtWidgets.QHBoxLayout()
            layout.addLayout(self.actions_layout)
            self._action_buttons = {}
            self.setStyleSheet(
                "ModernDimensionValueBox, #ModernDimensionValueBox {"
                " background: palette(window);"
                " border: 1px solid palette(mid);"
                " border-radius: 4px; }")
            self.hide()

        def _clear_fields(self):
            while self.fields_layout.count():
                item = self.fields_layout.takeAt(0)
                try:
                    w = item.widget()
                    if w is not None:
                        w.setParent(None)
                        w.deleteLater()
                except Exception:
                    pass
            while self.actions_layout.count():
                item = self.actions_layout.takeAt(0)
                try:
                    w = item.widget()
                    if w is not None:
                        w.setParent(None)
                        w.deleteLater()
                except Exception:
                    pass
            self._fields = {}
            self._typed = set()
            self._action_buttons = {}

        def set_hint(self, text):
            """Replace the hint line (S9: the toggle error lands here)."""
            try:
                self.hint_label.setText(text)
            except Exception:
                pass

        def show_for(self, fields, title, hint, at_qt_point, mode,
                     actions=None):
            """Show the box with ``fields`` at a GL-local Qt point.

            ``fields``: [(key, label, value, unit, editable)].
            ``mode``: "drag" | "dimension" | "edit".
            ``actions`` (S9, optional): [(label, callback)] rendered
            as buttons under the hint — the datum editor's
            driving/driven toggle. Callers that pass none get no row.
            """
            self._mode = mode
            self._clear_fields()
            self.title_label.setText(title)
            self.hint_label.setText(hint)
            for key, label, value, unit, editable in fields:
                lab = QtWidgets.QLabel("%s:" % label, self)
                edit = QtWidgets.QLineEdit(self)
                edit.setObjectName("ModernDimBoxField_%s" % key)
                edit.setText(format_dimension_value(value, unit))
                edit.setReadOnly(not editable)
                edit.setMinimumWidth(90)
                # Return/Escape must work while a field has focus: a
                # QLineEdit consumes Return itself, so the box's own
                # keyPressEvent never sees it — the fields are filtered
                # here instead (the box-level keyPressEvent stays as a
                # fallback for when no field has focus).
                edit.installEventFilter(self)
                if editable:
                    edit.textEdited.connect(
                        lambda _t, k=key: self._on_text_edited(k))
                    edit.textChanged.connect(
                        lambda _t, k=key: self._on_text_changed(k))
                self.fields_layout.addWidget(lab)
                self.fields_layout.addWidget(edit)
                self._fields[key] = (lab, edit)
            for label, callback in (actions or []):
                try:
                    btn = QtWidgets.QPushButton(label, self)
                    btn.setObjectName(
                        "ModernDimBoxAction_%s"
                        % "".join(c for c in label if c.isalnum()))
                    btn.clicked.connect(callback)
                    self.actions_layout.addWidget(btn)
                    self._action_buttons[label] = btn
                except Exception:
                    continue
            self.adjustSize()
            try:
                gl = self.parent()
                if gl is not None:
                    x = max(0, min(at_qt_point.x() + 16,
                                   gl.width() - self.width() - 4))
                    y = max(0, min(at_qt_point.y() - 8,
                                   gl.height() - self.height() - 4))
                    self.move(x, y)
            except Exception:
                pass
            self.show()
            self.raise_()
            self.focus_first_field()

        def focus_first_field(self):
            for _key, (_lab, edit) in self._fields.items():
                try:
                    if not edit.isReadOnly():
                        edit.setFocus()
                        edit.selectAll()
                        return True
                except Exception:
                    continue
            return False

        def move_near(self, at_qt_point):
            """Follow the cursor (drag mode); keeps the box on-screen."""
            try:
                gl = self.parent()
                if gl is None or not self.isVisible():
                    return
                x = max(0, min(at_qt_point.x() + 16,
                               gl.width() - self.width() - 4))
                y = max(0, min(at_qt_point.y() - 8,
                               gl.height() - self.height() - 4))
                self.move(x, y)
            except Exception:
                pass

        def set_live_values(self, values):
            """Refresh non-typed fields with live values.

            Only a field the user has TYPED in is skipped. A field
            that merely HAS FOCUS still shows the live drag value —
            that is the Modern behaviour (the box follows the drag
            until the user types over it; the first keystroke marks
            the field typed via _on_text_edited, so there is no race
            with the 100 ms tick). Skipping focused fields as well
            froze the arc's single chord field permanently: show_for
            focuses it, the user has typed nothing, and the live
            value never appears.
            """
            for key, _label, value, unit, _editable in values:
                try:
                    _lab, edit = self._fields[key]
                except Exception:
                    continue
                try:
                    if key in self._typed:
                        continue
                    if unit == "text":
                        # S5 Text tool: a text field has no live
                        # value — never overwrite what the user typed.
                        continue
                    edit.blockSignals(True)
                    try:
                        edit.setText(format_dimension_value(value, unit))
                    finally:
                        edit.blockSignals(False)
                except Exception:
                    continue

        def _on_text_edited(self, key):
            self._typed.add(key)
            self._mark_valid(key, True)

        def _on_text_changed(self, key):
            if self._mode != "edit" or self.on_live_change is None:
                return
            values = self.read_typed()
            if key in values:
                try:
                    self.on_live_change(values)
                except Exception:
                    pass

        def _mark_valid(self, key, valid):
            try:
                _lab, edit = self._fields[key]
                edit.setStyleSheet(
                    "" if valid else "QLineEdit { border: 1px solid red; }")
            except Exception:
                pass

        def read_typed(self):
            """{key: float} for user-typed fields that parse; marks bad ones."""
            out = {}
            all_valid = True
            for key, (_lab, edit) in self._fields.items():
                if key not in self._typed:
                    continue
                try:
                    text = edit.text()
                except Exception:
                    continue
                # Angle fields parse as degrees; the rest as mm.
                # S5 Text tool: the "text" field is a raw string —
                # an empty string is invalid (the tool refuses it).
                value = None
                try:
                    if key == "angle":
                        value = parse_angle_value(text)
                    elif key in ("dx", "dy", "row_spacing"):
                        # S12: displacements are signed (and may be
                        # zero) — the dimension parser rejects both.
                        value = _parse_signed_value(text)
                    elif key == "text":
                        value = text if text.strip() else None
                    else:
                        value = parse_dimension_value(text)
                except Exception:
                    value = None
                if value is None:
                    # S9b: expression-shaped text ("=width * 2" or a
                    # bare parameter name) is not a plain value — it
                    # is valid, but it is not a float. Mark it valid
                    # and leave it out of the numbers; the commit path
                    # reads the raw text and resolves it (failing loud
                    # there when the name does not exist).
                    try:
                        if expression_is_shaped(text):
                            self._mark_valid(key, True)
                            continue
                    except Exception:
                        pass
                    self._mark_valid(key, False)
                    all_valid = False
                else:
                    self._mark_valid(key, True)
                    out[key] = value
            return out if all_valid else None

        def read_typed_raw(self):
            """{key: text} for user-typed fields, unparsed (S9b).

            The commit path resolves expression-shaped text from
            here; read_typed() only carries plain numbers.
            """
            out = {}
            for key, (_lab, edit) in self._fields.items():
                if key not in self._typed:
                    continue
                try:
                    out[key] = edit.text()
                except Exception:
                    continue
            return out

        def read_all(self):
            """{key: float} for every editable field that parses."""
            out = {}
            for key, (_lab, edit) in self._fields.items():
                try:
                    if edit.isReadOnly():
                        continue
                    text = edit.text()
                except Exception:
                    continue
                if key == "angle":
                    value = parse_angle_value(text)
                elif key in ("dx", "dy", "row_spacing"):
                    # S12: displacements are signed (and may be
                    # zero) — the dimension parser rejects both.
                    value = _parse_signed_value(text)
                elif key == "text":
                    value = text if text.strip() else None
                else:
                    value = parse_dimension_value(text)
                if value is not None:
                    out[key] = value
            return out


        def keyPressEvent(self, event):
            try:
                if event.key() in (QtCore.Qt.Key_Return,
                                   QtCore.Qt.Key_Enter):
                    self._commit()
                    return
                if event.key() == QtCore.Qt.Key_Escape:
                    self._cancel()
                    return
            except Exception:
                pass
            super().keyPressEvent(event)

        def _forward_mouse_move(self, event, source=None):
            """Forward a move to the manager's recorder, in
            GL-local coordinates (the box's parent is the GL
            widget). ``source`` is the widget the event was
            delivered to — the box itself for mouseMoveEvent, a
            child for eventFilter — so the point is mapped from
            that widget's coordinates, not the box's."""
            src = source if source is not None else self
            try:
                mgr = dimension_manager()
                if mgr is not None:
                    try:
                        pt = src.mapTo(self, event.pos())
                        mgr._last_mouse_qt = self.mapToParent(pt)
                        mgr._last_mouse_vp = _viewport_size()
                    except Exception:
                        pass
            except Exception:
                pass

        def mouseMoveEvent(self, event):
            """S13 (ep-4 fix): the box is a child of the GL widget,
            so moves over it never reach the manager's GL event
            filter — the recorded cursor went stale and the tick's
            live values froze (probed S11/S12: a move to a
            box-covered point left _last_mouse_qt unchanged).
            Forward the move to the manager's recorder, in
            GL-local coordinates (the box's parent is the GL
            widget). Position only — the box keeps its own key
            handling (Esc in a field still cancels just the
            input), and drag-move handlers still fire only from
            the GL filter (a drag over the box does not live-move
            geometry — known limitation, recorded in the S13
            results doc)."""
            self._forward_mouse_move(event)
            super().mouseMoveEvent(event)

        def childEvent(self, event):
            # S13 (ep-4 fix, part 2): a move over a CHILD of the
            # box (a label, a field, a button) never reaches the
            # box's own mouseMoveEvent — the child swallows it
            # (probed 2026-12-07: the box-centre move left
            # _last_mouse_qt unchanged even with the mouseMoveEvent
            # forward, because the point was over a child widget).
            # Install the box as an event filter on every child as
            # it is added, so eventFilter below sees those moves
            # first. Fields are rebuilt by show_for, so the
            # install must follow additions, not just __init__.
            try:
                if event.type() == QtCore.QEvent.ChildAdded:
                    child = event.child()
                    if isinstance(child, QtWidgets.QWidget):
                        child.installEventFilter(self)
            except Exception:
                pass
            super().childEvent(event)

        def eventFilter(self, obj, event):
            # S13 (ep-4 fix, part 2): moves over a child reach
            # here before the child's own handler. Forward them
            # and return False — the child still handles the move
            # itself (typing, selection, hover), so this never
            # swallows anything.
            if event.type() == QtCore.QEvent.MouseMove:
                self._forward_mouse_move(event, source=obj)
            return False

        def _commit(self):
            if self.on_commit is None:
                self.hide()
                return
            try:
                values = self.read_typed()
                if values is None:
                    # A typed field is invalid: refuse, say so.
                    try:
                        self.hint_label.setText(
                            "Fix the red value, then press Enter.")
                    except Exception:
                        pass
                    return
                if not values:
                    values = self.read_all()
                self.on_commit(values)
            except Exception:
                pass

        def _cancel(self):
            try:
                if self.on_cancel is not None:
                    self.on_cancel()
            except Exception:
                pass
            self.hide()

        def hide_box(self):
            try:
                self.hide()
            except Exception:
                pass


    class _DimensionPickObserver:
        """Selection observer for the Dimension tool (S1 pick pattern).

        Only the selection path: a canvas click on geometry selects
        it, and addSelection queues the pick deferred (singleShot(0))
        — no document work inside the notification. The view-button
        callback (the manager's) handles commit clicks on empty
        space; the two never race because the commit checks whether
        the click landed near geometry.
        """

        def __init__(self, manager):
            self._manager = manager

        def addSelection(self, doc, obj, sub, pnt):
            try:
                manager = self._manager
                if manager is None or not manager.dim_tool_active():
                    return
                doc_obj = (App.getDocument(doc)
                           if isinstance(doc, str) else doc)
                target = (doc_obj.getObject(obj)
                          if doc_obj is not None and isinstance(obj, str)
                          else obj)
                if target is None:
                    return
                session = manager.session_sketch()
                if session is None:
                    return
                if target is not session:
                    return
                manager.queue_dim_pick(
                    sub if isinstance(sub, str) else "",
                    App.Vector(pnt) if pnt is not None else None)
            except Exception:
                pass

        def removeSelection(self, doc, obj, sub):
            pass

        def clearSelection(self, doc):
            pass

        def setSelection(self, doc):
            pass


    class SketchDimensionManager(QtCore.QObject):
        """Owns S2's live behaviour for one sketch session: the drag
        overlay (stock Rectangle/Line/Arc tools), the Modern_Dimension
        tool, and the double-click datum editor.

        Self-polling (100 ms, the palette pattern): the poll detects
        session start/end, follows the active stock tool, updates the
        overlay's live values from the cursor, and applies pending
        exact dimensions when the geometry they belong to appears.
        Clicks come from the view's SoMouseButtonEvent callback (the
        S1 pattern: DOWN records, UP within 5 px is a click); Esc and
        double-click come from an event filter on the GL widget.
        """

        _POLL_MS = 100
        _CLICK_TOL_SQ = 25  # 5 px squared
        _DATUM_PICK_PX = 30  # double-click radius around a datum anchor
        _GEOM_PICK_MM = 1.0  # click-near-geometry tolerance, sketch mm

        def __init__(self, parent=None):
            super().__init__(parent)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick_safe)
            self._session_sketch = None
            self._session_identity = None  # R-15 live (doc, sketch)
            self._gl = None
            self._view = None
            self._view_cb = None
            self._down_pos = None
            self._box = None
            self._drag = None  # {tool, first_pt, clicks, phase}
            self._tool_last = None
            self._pending_exact = None  # {tool, typed, first_pt,
            #   commit_pt, geo_count}
            self._geo_count = 0
            self._dim = None  # {spec, spec_a, box_open, qt_pos}
            self._dim_observer = None
            self._dim_pick_queue = []
            self._dim_pick_scheduled = False
            self._dim_commit_scheduled = False
            self._synthetic_click = False
            self._last_mouse_qt = None
            # S7: the viewport (w, h) in device pixels recorded at
            # the same MouseMove event as _last_mouse_qt. The two
            # must travel together: the palette dock can resize
            # (a prompt change grows it ~31 px) between a mouse
            # move and the tick that reads the hover, and the
            # viewport centre moves with it — converting the
            # recorded position with the CURRENT viewport puts the
            # cursor ~9 mm off in x and the hover hint never fires
            # (probed 2026-12-07: vp 1247 -> 1216 across a hover
            # move+settle, cursor read 29.31 mm for a 20.00 mm
            # target). Recorded at event time, the pair is always
            # self-consistent.
            self._last_mouse_vp = None
            # S3 clone create tools: None, or the active tool's state:
            # {"tool": "Line"|"Rectangle"|"Point"|"MidpointLine",
            #  "variant": "2-point"|"3-point"|"center" (Rectangle only),
            #  "phase": 0|1|2 (Rectangle 3-point),
            #  "pts": [sketch-plane App.Vector, ...],
            #  "segments": [record dicts from add_chain_segment /
            #               add_tangent_arc, ...],
            #  "first_pt": App.Vector (the first click, for the box),
            #  "geo_count": int (geometry count at tool start)}.
            # Create tools and the Dimension tool are mutually exclusive;
            # starting one ends the other. Stock-tool drags (_drag) are a
            # separate path and never run while a create tool is active.
            self._create = None
            # Last good canvas cursor point (sketch-plane Vector), for
            # the typed-commit fallback: when the mouse is not over
            # the canvas at Enter time, _cursor_sketch_point returns
            # None and the commit would otherwise fall back to the
            # anchor itself — a zero direction, and the typed value
            # silently does nothing. Reset on every tool start so one
            # tool never inherits another tool's cursor.
            self._last_cursor_pt = None
            # Double-click detection for the create tools (the Qt
            # DblClick event is the primary path — see eventFilter —
            # this is the fallback for when it arrives out of order):
            # (time, raw px) of the last canvas click.
            self._last_click_time = 0.0
            self._last_click_pos = None
            # Tangent-arc drags: the DOWN position (raw px + sketch
            # point + time) of the current press, for the drag test.
            self._down_sketch_pt = None
            self._down_time = 0.0
            # S6 spline tangent handles: the drag in progress
            # ({"which": "start"|"end"}), and the transient coin
            # overlay node showing the handles (P4 gap-marker
            # pattern — a scene-graph node, never document geometry).
            self._handle_drag = None
            # S10 Trim hold-and-drag: the drag in progress
            # ({"trimmed": set(geo_id), "txn": bool}) — armed on
            # DOWN with the Trim tool, live-trims on MouseMove,
            # commits on UP.
            self._trim_drag = None
            # S12 Move/Copy drag: the drag in progress ({"tool":
            # "Move"|"Copy", "geos": [ids], "start": Vector,
            # "last": Vector, "txn": bool, "moved": bool}) — armed
            # on DOWN with the Move/Copy tool, live-moves (Move)
            # or live-updates the box delta (Copy) on MouseMove,
            # commits on UP.
            self._move_drag = None
            self._spline_handle_node = None
            self._spline_handle_sketch = None
            # S7 constraint-apply mode: None, or {"key", "picks",
            # "entry"} — the catalogue entry being applied and the
            # picks so far. Mutually exclusive with the Dimension
            # and create tools. _constraint_hover_hint is the last
            # line-centre hint text shown, so the 100 ms tick only
            # rewrites the prompt when it changes.
            self._constraint = None
            self._constraint_hover_hint = None
            # S8 snap / inference: the applied inference actions of
            # this session, in order — one dict per snap, {"snap_rule",
            # "kind", "applied": [...], "note"} (see
            # apply_snap_inference). S8b's assumption log reads this
            # list; S8 itself only records it. _create_snap_hint is
            # the last hover-suggest text shown in the create prompt,
            # so the tick only rewrites it when it changes.
            self._inferred_actions = []
            self._create_snap_hint = None
            # S8b assumption log: the feature-scope (No+)
            # suppressions of this session — a plain set, cleared
            # when the session ends (the suppression lifts when the
            # operation closes); the sequence id for log entries;
            # the log widget (built lazily) and the palette it was
            # mounted into (the dock can be re-created between
            # sessions, so the mount follows the palette).
            self._assumption_engine = _Assumptions.AssumptionLog()
            self._action_seq = 0
            self._assumption_log = None
            self._assumption_log_palette = None
            # S9b Parameters panel: the panel widget (built lazily),
            # its table + message line, and the palette it was
            # mounted into (the dock can be re-created between
            # sessions, so the mount follows the palette).
            self._parameters_panel = None
            self._parameters_palette = None
            self._parameters_table = None
            self._parameters_message = None
            # S14 construction mode (N1): X toggles construction for
            # the geometry the active create tool is placing. False
            # by default; reset whenever the create tool ends (see
            # cancel_create_tool). _s14_x_toggled is the S11
            # press/release dedup flag (a press records it, the
            # release consumes it; a release arriving alone — the
            # press consumed upstream, S4 — toggles on its own).
            self._construction_mode = False
            self._s14_x_toggled = False

        @property
        def _suppressed_feature(self):
            """Feature-scope (No+) suppressions of this session --
            the leaf engine's operation set (R-14)."""
            engine = self.__dict__.get("_assumption_engine")
            if engine is None:
                engine = _Assumptions.AssumptionLog()
                self.__dict__["_assumption_engine"] = engine
            return engine.suppressed

        @_suppressed_feature.setter
        def _suppressed_feature(self, value):
            engine = self.__dict__.get("_assumption_engine")
            if engine is None:
                engine = _Assumptions.AssumptionLog()
                self.__dict__["_assumption_engine"] = engine
            engine.suppressed = set(value or ())

        def create_tool_active(self):
            return self._create is not None

        def create_tool_name(self):
            try:
                return self._create["tool"] if self._create else None
            except Exception:
                return None

        # -- lifecycle ------------------------------------------------------
        def start(self):
            if not self._timer.isActive():
                self._timer.start(self._POLL_MS)

        def session_sketch(self):
            # R-15: the stored live sketch, never a same-named
            # sketch resolved in whatever document is active now.
            # A closed document ends the session's claim.
            identity = getattr(self, "_session_identity", None)
            if identity is None:
                return None
            doc, sk = identity
            try:
                if not any(d is doc
                           for d in App.listDocuments().values()):
                    return None
                if doc.getObject(sk.Name) is not sk:
                    return None
            except Exception:
                return None
            return sk

        def dim_tool_active(self):
            return self._dim is not None

        def _tick_safe(self):
            try:
                self._tick()
            except Exception as exc:  # noqa: BLE001 - poll never breaks UI
                App.Console.PrintWarning(
                    "Modern Dimension: poll failed (%s)\\n" % exc)

        def _tick(self):
            sk = sketch_in_edit()
            if sk is None:
                if self._session_sketch is not None:
                    self._end_session()
                return
            if not same_session(
                    getattr(self, "_session_identity", None), sk):
                self._begin_session(sk)
            if self._dim is not None:
                return  # pick-driven; the poll stays out of the way
            tool = active_sketch_tool()
            if tool != self._tool_last:
                self._tool_last = tool
                if tool not in DRAG_TOOLS:
                    self._end_drag()
            if tool in DRAG_TOOLS and self._drag is not None:
                self._update_drag_overlay(sk)
            if self._create is not None:
                self._update_create_overlay(sk)
            if self._constraint is not None:
                self._update_constraint_overlay(sk)
            if self._pending_exact is not None:
                try:
                    if len(sk.Geometry) > self._pending_exact["geo_count"]:
                        self._apply_pending_exact(sk)
                except Exception:
                    self._pending_exact = None

        def _begin_session(self, sk):
            if self._session_sketch is not None and not same_session(
                    getattr(self, "_session_identity", None), sk):
                self._end_session()
            self._session_sketch = sk.Name
            self._session_identity = session_identity(sk)
            self._drag = None
            self._tool_last = None
            self._pending_exact = None
            self._dim = None
            self._create = None
            self._constraint = None
            self._constraint_hover_hint = None
            # S8: a new session clears the inference record and the
            # hover-suggest text.
            self._inferred_actions = []
            self._create_snap_hint = None
            self._last_click_time = 0.0
            self._last_click_pos = None
            self._down_sketch_pt = None
            try:
                self._geo_count = len(sk.Geometry)
            except Exception:
                self._geo_count = 0
            self._install_view_handlers()
            # S8b: a new session is a new feature — the No+
            # suppressions of the last session lift, the log starts
            # empty, and the log widget (re)mounts into the live
            # palette (S1's mounting point).
            self._assumption_engine.reset()
            self._action_seq = 0
            try:
                self._mount_assumption_log()
            except Exception:
                pass
            try:
                self._refresh_assumption_log()
            except Exception:
                pass
            # S9b: the Parameters panel mounts into the live palette
            # and refreshes from the document's parameter list.
            try:
                self._mount_parameters_panel()
            except Exception:
                pass
            try:
                self._refresh_parameters_panel()
            except Exception:
                pass

        def _end_session(self):
            self._end_drag()
            self.cancel_dimension_tool()
            self.cancel_create_tool()
            self.cancel_constraint_tool()
            self._remove_view_handlers()
            # S8b: the session (the operation) ended — the No+
            # suppressions lift.
            self._assumption_engine.close()
            self._session_sketch = None
            self._session_identity = None
            self._tool_last = None
            self._pending_exact = None
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass

        def _install_view_handlers(self):
            try:
                gl = _gl_widget()
                if gl is not None and gl is not self._gl:
                    try:
                        if self._gl is not None:
                            self._gl.removeEventFilter(self)
                    except Exception:
                        pass
                    self._gl = gl
                    try:
                        # Hover moves must reach the event filter (the
                        # drag overlay follows the cursor): enable
                        # mouse tracking on the GL widget. Harmless —
                        # it only increases event delivery.
                        gl.setMouseTracking(True)
                    except Exception:
                        pass
                    try:
                        gl.installEventFilter(self)
                    except Exception:
                        pass
                elif gl is None:
                    self._gl = None
            except Exception:
                pass
            try:
                view = Gui.ActiveDocument.ActiveView
                if view is not None and self._view_cb is None:
                    self._view = view
                    self._view_cb = self._on_view_button
                    view.addEventCallback("SoMouseButtonEvent",
                                          self._view_cb)
            except Exception:
                self._view_cb = None

        def _remove_view_handlers(self):
            try:
                if self._gl is not None:
                    self._gl.removeEventFilter(self)
            except Exception:
                pass
            self._gl = None
            if self._view is not None and self._view_cb is not None:
                try:
                    self._view.removeEventCallback(
                        "SoMouseButtonEvent", self._view_cb)
                except Exception:
                    pass
            self._view = None
            self._view_cb = None

        # -- event filter: mouse-move record + double-click datum edit + Esc
        def eventFilter(self, obj, event):
            try:
                if event.type() == QtCore.QEvent.MouseMove:
                    # Record every mouse move (Qt-level, so QTest
                    # moves count too — QCursor.pos() does NOT move
                    # under QTest). The drag overlay reads this, not
                    # the system cursor. Never swallowed. The
                    # viewport is recorded with the position (S7):
                    # a dock resize between the move and the tick
                    # that reads it shifts the viewport centre, so
                    # the position is only convertible with the
                    # viewport from the same event.
                    try:
                        self._last_mouse_qt = event.pos()
                        self._last_mouse_vp = _viewport_size()
                    except Exception:
                        pass
                    # S6: a MouseMove during a handle drag updates
                    # the spline live and is swallowed, so stock
                    # never rubber-bands or drags geometry under the
                    # same moves.
                    if getattr(self, "_handle_drag", None) is not None:
                        self._on_handle_drag_move()
                        return True
                    # S10: a MouseMove during a Trim drag trims the
                    # edge under the cursor live (swallowed, like a
                    # handle drag, so stock never drags geometry
                    # under the same moves).
                    if getattr(self, "_trim_drag", None) is not None:
                        self._on_trim_drag_move()
                        return True
                    # S12: a MouseMove during a Move/Copy drag
                    # live-moves the geometry (Move) or updates the
                    # box delta (Copy) — swallowed, like a handle
                    # drag, so stock never drags geometry under the
                    # same moves.
                    if getattr(self, "_move_drag", None) is not None:
                        self._on_move_drag_move()
                        return True
                    return False
                if event.type() == QtCore.QEvent.MouseButtonPress:
                    # S12: a press IS a cursor position — record it
                    # like a move. start_create_tool clears the
                    # recorded pair, and clicks generate no
                    # MouseMove, so without this the tick's live
                    # values after a click follow the stale (or,
                    # under QTest, frozen) cursor instead of the
                    # click point: the CircPattern angle read 296
                    # degrees after two clicks with no intervening
                    # move (probed 2026-12-07).
                    try:
                        self._last_mouse_qt = event.pos()
                        self._last_mouse_vp = _viewport_size()
                    except Exception:
                        pass
                    # S9: right-click near a datum anchor opens the
                    # dimension menu (Modern's right-click driving/
                    # driven toggle, adapted to the clone's anchor
                    # hit-test — datum labels are not pickable, so
                    # the menu is hit-tested, not selection-based).
                    # Idle state only: while a tool runs, the
                    # right-click belongs to that tool (stock tools
                    # end on right-click; the clone's tools own it).
                    # Anywhere else the event passes through to stock.
                    try:
                        if event.button() != QtCore.Qt.RightButton:
                            return False
                    except Exception:
                        return False
                    # S13: right-click with Project active quits the
                    # stock handler (its documented exit) — end the
                    # clone tool too, and pass the event through so
                    # stock sees it.
                    if self._create is not None \
                            and self._create.get("tool") == "Project":
                        self._end_create_tool()
                        return False
                    if self._dim is not None or self._drag is not None \
                            or self._create is not None \
                            or self._constraint is not None:
                        return False
                    try:
                        if active_sketch_tool() is not None:
                            return False
                    except Exception:
                        pass
                    try:
                        if self._show_dimension_menu(event.pos()):
                            return True
                    except Exception:
                        return False
                    return False
                if event.type() == QtCore.QEvent.MouseButtonDblClick:
                    try:
                        if event.button() != QtCore.Qt.LeftButton:
                            return False
                    except Exception:
                        return False
                    # S3: a double-click ends the Line chain (the Modern
                    # way) — and never opens the datum editor mid-chain.
                    # S6: a double-click finishes the spline (the tool
                    # stays active; the finished spline's handles stay
                    # live). For the other create tools the second click
                    # of the pair is swallowed by the view callback's own
                    # double-click detection, so the datum editor stays
                    # out of the way there too.
                    if self._create is not None:
                        if self._create.get("tool") == "Line":
                            self._end_create_tool()
                        elif self._create.get("tool") == "Spline":
                            self._finish_spline()
                        return True
                    if self._try_open_datum_editor(event.pos()):
                        return True
                    return False
                # S14 (N1): X toggles construction mode while a
                # create tool is active — the geometry the tool is
                # placing becomes construction (or normal again).
                # Same press/release shape as Esc (S4): a KeyPress
                # can be consumed upstream before it reaches this
                # filter, so a release arriving alone toggles on its
                # own; a press records the dedup flag (_s14_x_toggled)
                # and its release consumes it, so one keypress
                # toggles exactly once. Bare X only (no modifiers);
                # keys typed in the value box never reach this filter
                # (it is installed on the GL widget only). X with no
                # create tool active, or with a modify / Dimension /
                # constraint mode active, falls through untouched.
                if event.type() in (QtCore.QEvent.KeyPress,
                                    QtCore.QEvent.KeyRelease):
                    try:
                        if event.key() == QtCore.Qt.Key_X \
                                and event.modifiers() \
                                == QtCore.Qt.NoModifier \
                                and not event.isAutoRepeat() \
                                and self._create is not None \
                                and self._create.get("tool") \
                                in _S14_CREATE_TOOLS:
                            if event.type() == QtCore.QEvent.KeyRelease \
                                    and getattr(self, "_s14_x_toggled",
                                                False):
                                self._s14_x_toggled = False
                                return True
                            self._toggle_construction_mode()
                            if event.type() == QtCore.QEvent.KeyPress:
                                self._s14_x_toggled = True
                            return True
                    except Exception:
                        pass
                # S4: Escape on KeyPress AND KeyRelease. A KeyPress
                # delivered to the GL widget can be consumed upstream
                # (FreeCAD's own Escape handling) before it reaches
                # this filter — the KeyRelease does reach it — so
                # ending the tool on release as well is what makes
                # Esc reliable for both real users and the gate. The
                # second end is a no-op (cancel is idempotent).
                if event.type() in (QtCore.QEvent.KeyPress,
                                    QtCore.QEvent.KeyRelease):
                    try:
                        if event.key() != QtCore.Qt.Key_Escape:
                            return False
                    except Exception:
                        return False
                    if self._dim is not None:
                        self.cancel_dimension_tool()
                        return True
                    # S7: Esc ends the armed constraint-apply mode.
                    if self._constraint is not None:
                        self.cancel_constraint_tool()
                        return True
                    # S3: Esc with the GL focused ends the active create
                    # tool (the Line chain, or the current Rectangle /
                    # Point / Midpoint Line). Esc inside the value box
                    # only cancels the input — that path is the box's
                    # own cancel dispatcher, not this filter.
                    if self._create is not None:
                        # S13: Project — the stock external handler
                        # owns the picks, and Esc must reach stock:
                        # ViewProviderSketch delegates Esc to the
                        # handler and quits it without leaving edit
                        # mode. End the clone tool and pass the press
                        # through; on release (press consumed
                        # upstream, S4) just end the tool.
                        if self._create.get("tool") == "Project":
                            self._end_create_tool()
                            return (event.type()
                                    == QtCore.QEvent.KeyRelease)
                        # S11: Esc first disarms an armed Offset /
                        # Fillet / Chamfer (the chain/corner is
                        # dropped, the tool stays active); Esc again
                        # ends the tool. A keypress delivers press +
                        # release: the release must not end the tool
                        # the press just disarmed, so the press
                        # records it (_s11_esc_disarmed) and the
                        # release consumes it. A release that arrives
                        # alone (the S4 case — the press was consumed
                        # upstream) disarms without setting the flag.
                        if event.type() == QtCore.QEvent.KeyRelease \
                                and getattr(self, "_s11_esc_disarmed",
                                            False):
                            self._s11_esc_disarmed = False
                            return True
                        if self._disarm_s11():
                            if event.type() == QtCore.QEvent.KeyPress:
                                self._s11_esc_disarmed = True
                            return True
                        self._end_create_tool()
                        return True
                    # S3: Esc during a stock-tool drag also ends the
                    # manager's drag state. The stock tool cancels
                    # the drag but stays active, and without this the
                    # overlay box keeps showing live values for a
                    # cancelled drag — and worse, the next click
                    # would be treated as the drag's completing click
                    # from the stale first point. The event still goes
                    # through to the tool (False).
                    if self._drag is not None:
                        self._end_drag()
                    return False
            except Exception:
                return False
            return False

        # -- view button callback: drag clicks + dim commit clicks ---------
        def _on_view_button(self, event):
            try:
                if self._session_sketch is None:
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
                # S6: an UP ends a handle drag (the DOWN that started
                # it never set _down_pos, so the normal UP path would
                # return early without ending the drag).
                if getattr(self, "_handle_drag", None) is not None:
                    if state == "UP":
                        self._end_handle_drag()
                    return
                if state == "DOWN":
                    # S6: a DOWN near a spline handle marker starts a
                    # handle drag instead of a click.
                    if self._try_start_handle_drag(int(pos[0]),
                                                   int(pos[1])):
                        return
                    self._down_pos = (int(pos[0]), int(pos[1]))
                    # S3: record the DOWN sketch point + time for the
                    # tangent-arc drag test (Line chain only — a drag
                    # starting on the chain end is a tangent arc, not
                    # a click). The point is recomputed at UP if the
                    # DOWN record is missing (a press before the
                    # session started is the only way that happens).
                    self._down_sketch_pt = None
                    self._down_time = time.time()
                    if self._create is not None:
                        try:
                            sk = self.session_sketch()
                            vp = _viewport_size()
                            if sk is not None and vp is not None:
                                view = Gui.ActiveDocument.ActiveView
                                ray = camera_ray(
                                    view, int(pos[0]), int(pos[1]),
                                    vp[0], vp[1])
                                if ray is not None:
                                    self._down_sketch_pt = \
                                        _sketch_plane_hit(
                                            sk, ray[0], ray[1])
                        except Exception:
                            self._down_sketch_pt = None
                    # S10: a DOWN with the Trim tool arms the
                    # hold-and-drag trim (the MouseMove filter trims
                    # edges as the cursor crosses them; UP commits
                    # the drag's transaction).
                    if self._create is not None \
                            and self._create.get("tool") == "Trim":
                        self._trim_drag = {"trimmed": set(),
                                           "txn": False}
                    # S12: a DOWN with the Move/Copy tool arms the
                    # drag (the MouseMove filter live-moves the
                    # geometry for Move, or live-updates the box
                    # delta for Copy; UP commits). A DOWN on empty
                    # space arms nothing — the click path runs.
                    if self._create is not None \
                            and self._create.get("tool") in ("Move",
                                                            "Copy"):
                        self._arm_move_drag()
                    return
                if state != "UP":
                    return
                if self._down_pos is None:
                    return
                dx = int(pos[0]) - self._down_pos[0]
                dy = int(pos[1]) - self._down_pos[1]
                down_pos = self._down_pos
                self._down_pos = None
                # S10: a Trim drag that already trimmed live ends
                # here — commit its transaction and do not also run
                # the click path (this also covers a drag that
                # returned home: the release is a drag, not a click).
                if getattr(self, "_trim_drag", None) is not None \
                        and self._trim_drag.get("txn"):
                    self._end_trim_drag(commit=True)
                    return
                self._trim_drag = None
                # S12: a Move/Copy drag that moved ends here —
                # commit it (Move: the drag's transaction; Copy:
                # create the copy at the total delta) and do not
                # also run the click path. A press that did not
                # move falls through to the click path, which
                # selects (Move) or toggles the selection (Copy).
                if getattr(self, "_move_drag", None) is not None:
                    drag = self._move_drag
                    if drag.get("moved"):
                        self._commit_move_drag()
                        return
                    self._move_drag = None
                if dx * dx + dy * dy > self._CLICK_TOL_SQ:
                    # A drag, not a click. For the clone Line tool a
                    # drag from the chain end is the tangent-arc
                    # gesture; every other drag belongs to stock.
                    if self._create is not None:
                        self._on_create_drag(int(pos[0]), int(pos[1]),
                                             down_pos)
                    return
                self._on_canvas_click(int(pos[0]), int(pos[1]))
            except Exception:
                pass

        def _on_canvas_click(self, px, py):
            sk = self.session_sketch()
            if sk is None:
                return
            # The Dimension tool owns clicks while it is active.
            if self._dim is not None:
                self._on_dim_canvas_click(px, py)
                return
            # S7: the constraint-apply mode owns clicks while active.
            if self._constraint is not None:
                self._on_constraint_click(px, py)
                return
            # S3: the clone create tools own clicks while active.
            if self._create is not None:
                self._on_create_click(px, py)
                return
            tool = active_sketch_tool()
            if tool not in DRAG_TOOLS:
                return
            if self._synthetic_click:
                # The overlay's own Enter-click: the drag ends on it
                # like any click (the tick applies the exact dims).
                self._synthetic_click = False
            vp = _viewport_size()
            if vp is None:
                return
            try:
                view = Gui.ActiveDocument.ActiveView
                ray = camera_ray(view, px, py, vp[0], vp[1])
                if ray is None:
                    return
                pt = _sketch_plane_hit(sk, ray[0], ray[1])
                if pt is None:
                    return
            except Exception:
                return
            if self._drag is None:
                self._begin_drag(tool, pt)
                return
            # A second (or later) click while dragging.
            if tool == "Line":
                # Chain mode: this click ends one segment and starts
                # the next at the same point.
                self._drag["first_pt"] = pt
                self._drag["clicks"] += 1
                self._refresh_drag_box(sk, pt)
                return
            if tool == "Arc":
                if self._drag.get("phase") == "rim":
                    self._drag["rim2"] = pt
                    self._drag["phase"] = "apex"
                    self._drag["clicks"] += 1
                    self._refresh_drag_box(sk, pt)
                    return
                self._end_drag()
                return
            # Rectangle: the click completes the drag.
            self._end_drag()

        # -- S3 clone create tools -------------------------------------------
        # Line chain, Rectangles (2-point / 3-point / Center), Point,
        # Midpoint Line — observer-driven clone tools that create
        # geometry via the S3 App builders (add_chain_segment,
        # add_rectangle, add_point, add_midpoint_line). They do NOT
        # drive the stock tools: the stock Line ends after one segment,
        # the stock Polyline ends on right-click (not double-click) and
        # its tangent arc is an M-key cycle (not click-drag), and the
        # 3-point rectangle is a stock tool-widget mode (the S2 finding
        # that stock widgets cannot be driven). The tools stay active
        # until Esc or a tool switch (Modern-like); the Line chain ends
        # on double-click or Esc.
        def start_create_tool(self, tool, variant=None):
            sk = self.session_sketch()
            if sk is None:
                App.Console.PrintWarning(
                    "Modern %s: no sketch in edit\n" % tool)
                return False
            self.cancel_dimension_tool()
            self.cancel_create_tool()
            self.cancel_constraint_tool()
            self._end_drag()
            try:
                geo_count = len(sk.Geometry)
            except Exception:
                geo_count = 0
            self._create = {"tool": tool,
                            "variant": variant or "2-point",
                            "phase": 0, "pts": [], "segments": [],
                            "current_pt": None, "first_pt": None,
                            "geo_count": geo_count,
                            "txn_open": False,
                            "lines": [], "tangent_pick": None,
                            "arc_sweep": 0.0, "arc_last_angle": None,
                            "sides": 6,
                            # S6 spline state: the placed spline's geo
                            # id, the endpoint tangents (index -> Vector,
                            # fit-point only), whether the first point
                            # was origin-snapped, and whether the
                            # current spline is finished (its handles
                            # stay live until the next spline starts).
                            "spline_geo": None, "tangents": {},
                            "origin_snap": False, "finished": False,
                            "handle_txn": False,
                            # S11 Offset / Fillet / Chamfer state:
                            # whether click 1 has armed a chain /
                            # corner, the armed chain dict / corner
                            # dict, and the live value the box shows
                            # (None until armed).
                            "armed": False, "chain": None,
                            "corner": None, "live": None,
                            # S12 Mirror / Patterns / Move / Scale /
                            # Copy state: "selection" is the picked
                            # geometry (toggled by clicks);
                            # "mirror_line" the picked mirror line;
                            # "center" the circular-pattern centre;
                            # "base" the scale base point; "anchor"
                            # the first selection click (the drag
                            # origin for live spacing / factor);
                            # "symmetry" the Mirror Feature Options
                            # checkbox (default on); "ref_dist" the
                            # base-to-first-pick distance the live
                            # scale factor divides by; "drag_delta"
                            # the Move/Copy drag displacement so far.
                            "selection": [], "mirror_line": None,
                            "center": None, "base": None,
                            "anchor": None, "symmetry": True,
                            "ref_dist": None, "drag_delta": None,
                            # S8 snap / inference: pending snaps are
                            # {"point", "snap", "geo_count"} recorded
                            # at click time; the inference applies
                            # once geometry lands on the point.
                            # tangent_geo/tangent_near are the I3
                            # tangent-line mode state (None outside
                            # it); "snap" is the current click's snap
                            # (read by the Line tool for the tangent
                            # arm check).
                            "pending_snaps": [], "tangent_geo": None,
                            "tangent_near": None, "snap": None}
            self._last_click_time = 0.0
            self._last_click_pos = None
            self._last_mouse_qt = None
            self._last_cursor_pt = None
            self._create_prompt_label = None
            if tool == "Rectangle":
                widget = self._rect_variant_widget()
                try:
                    pal = sketch_palette()
                    if pal is not None and widget is not None:
                        pal.show_feature_options(
                            "Rectangle", widget=widget, owner="clone")
                except Exception:
                    pass
            elif tool == "Polygon":
                widget = self._polygon_variant_widget()
                try:
                    pal = sketch_palette()
                    if pal is not None and widget is not None:
                        pal.show_feature_options(
                            "Polygon", widget=widget, owner="clone")
                except Exception:
                    pass
            elif tool in ("Circle", "Arc", "Slot", "Spline"):
                widget = self._create_variant_widget(tool)
                try:
                    pal = sketch_palette()
                    if pal is not None and widget is not None:
                        pal.show_feature_options(
                            tool, widget=widget, owner="clone")
                except Exception:
                    pass
            elif tool == "Mirror":
                # S12: the symmetry-constraints offer — a checkbox
                # in Feature Options, default on (the plan's
                # "symmetry constraints offered").
                widget = self._mirror_options_widget()
                try:
                    pal = sketch_palette()
                    if pal is not None and widget is not None:
                        pal.show_feature_options(
                            "Mirror", widget=widget, owner="clone")
                except Exception:
                    pass
            elif tool == "Project":
                # S13: Project / Include geometry — the stock
                # external-geometry handler owns the picks (it
                # installs the ExternalSelection gate and calls
                # addExternal on each selection change). The clone
                # arms the mode and shows the options; clicks go to
                # stock, never to _on_create_click.
                self._create["project_mode"] = "Projection"
                widget = self._project_options_widget()
                try:
                    pal = sketch_palette()
                    if pal is not None and widget is not None:
                        pal.show_feature_options(
                            "Project", widget=widget, owner="clone")
                except Exception:
                    pass
                self._invoke_stock_project("Projection")
            else:
                self._set_create_prompt(self._create_prompt_text())
            return True

        def cancel_create_tool(self):
            # S14 (N1): the construction toggle resets with the tool
            # — a tool switch never inherits it, and a fresh tool
            # always starts in normal mode.
            self._construction_mode = False
            self._s14_x_toggled = False
            if self._create is None:
                return
            # S6: a handle drag never outlives the tool, and the
            # transient handle overlay is removed with it.
            self._handle_drag = None
            self._hide_spline_handles()
            # S10: a Trim drag never outlives the tool; its open
            # transaction is aborted (Esc / tool switch discards
            # the in-progress drag).
            self._end_trim_drag(commit=False)
            # S12: a Move drag never outlives the tool either — its
            # open transaction is aborted (the geometry returns to
            # where the drag started). A Copy drag holds no
            # transaction (the copy is only created on UP), so
            # ending it just clears the state.
            self._end_move_drag(commit=False)
            # A Line chain holds one open transaction (one undo step
            # for the whole chain); commit it so the chain survives
            # the tool end — Esc ends the tool, it never discards
            # geometry.
            if self._create.get("txn_open"):
                try:
                    doc = App.ActiveDocument
                    if doc is not None:
                        doc.commitTransaction()
                except Exception:
                    pass
            self._create = None
            self._create_prompt_label = None
            self._last_click_time = 0.0
            self._last_click_pos = None
            self._down_sketch_pt = None
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.clear_feature_options(owner="clone")
            except Exception:
                pass

        # -- S7 constraint-apply mode --------------------------------------
        # One Modern constraint at a time, armed from the palette's
        # Constraints section: the user picks geometry in the canvas
        # (the P3/S3 click pattern), the mode applies the constraint
        # (or its emulation) via apply_modern_constraint, and stays
        # armed for the next application until Esc or a tool switch.
        def start_constraint_tool(self, key):
            """Arm a Modern constraint-apply mode (S7).

            Mutually exclusive with the Dimension and create tools.
            The palette button stays checked while armed; Esc or
            re-clicking the button disarms. Returns True when armed.
            Curvature has no emulation and cannot be armed.
            """
            try:
                entry = _s7_catalog_entry(key)
            except Exception:
                return False
            if entry is None or entry.get("unavailable"):
                return False
            sk = self.session_sketch()
            if sk is None:
                return False
            self.cancel_dimension_tool()
            self.cancel_create_tool()
            self._end_drag()
            self._constraint = {"key": key, "picks": [], "entry": entry}
            self._constraint_hover_hint = None
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.set_constraint_active(key)
                    pal.set_constraint_prompt(
                        constraint_phase_prompt(key, []))
            except Exception:
                pass
            return True

        def cancel_constraint_tool(self):
            if self._constraint is None:
                return
            self._constraint = None
            self._constraint_hover_hint = None
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.clear_constraint_active()
                    pal.set_constraint_prompt(
                        "Pick a constraint, then click geometry in "
                        "the canvas.")
            except Exception:
                pass

        def constraint_tool_active(self):
            return self._constraint is not None

        def constraint_tool_key(self):
            try:
                return self._constraint["key"] \
                    if self._constraint else None
            except Exception:
                return None

        def _set_constraint_prompt(self, text):
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.set_constraint_prompt(text)
            except Exception:
                pass

        def _resolve_constraint_pick(self, sketch, kind, pt):
            """A click (sketch-plane point) -> a pick tuple for the
            kind, or None. ("point", (geo, pos)) | ("geo", geo_id).
            Point picks try endpoints + the origin first, then a
            circle/arc/ellipse CENTER (nearest_center_ref —
            nearest_point_ref only sees endpoints, so a click on a
            center would otherwise miss). Geometry picks use
            point-to-curve distance (nearest_geo_ref)."""
            if kind == "point":
                ref = nearest_point_ref(sketch, pt, tolerance=1.0)
                if ref is not None:
                    return ("point", ref)
                ref = nearest_center_ref(sketch, pt, tolerance=1.0)
                return ("point", ref) if ref is not None else None
            if kind == "line":
                ref = nearest_line_ref(sketch, pt, tolerance=2.0)
                return ("geo", ref[0]) if ref is not None else None
            if kind == "geo":
                ref = nearest_geo_ref(sketch, pt, tolerance=2.0)
                return ("geo", ref[0]) if ref is not None else None
            if kind in ("point_or_line", "geo_or_point"):
                ref = nearest_point_ref(sketch, pt, tolerance=1.0)
                if ref is not None:
                    return ("point", ref)
                ref = nearest_center_ref(sketch, pt, tolerance=1.0)
                if ref is not None:
                    return ("point", ref)
                ref = nearest_geo_ref(sketch, pt, tolerance=2.0)
                return ("geo", ref[0]) if ref is not None else None
            return None

        def _on_constraint_click(self, px, py):
            sk = self.session_sketch()
            if sk is None or self._constraint is None:
                return
            pt = self._create_click_point(px, py)
            if pt is None:
                return
            key = self._constraint["key"]
            entry = self._constraint["entry"]
            picks = self._constraint["picks"]
            plan = entry.get("picks") or ()
            if len(picks) >= len(plan):
                return
            kind = plan[len(picks)]
            pick = self._resolve_constraint_pick(sk, kind, pt)
            if pick is None:
                self._set_constraint_prompt(
                    "Nothing there — click %s."
                    % _S7_PICK_WHAT.get(kind, "geometry"))
                return
            # A repeated pick of the same ref is a no-op (the second
            # half of a double-click must not count as a second pick).
            if pick in picks:
                self._set_constraint_prompt(
                    "Already picked — pick a different one.")
                return
            picks.append(pick)
            if len(picks) < len(plan):
                self._set_constraint_prompt(
                    constraint_phase_prompt(key, picks))
                return
            self._apply_constraint_picks(sk)

        def _apply_constraint_picks(self, sk):
            key = self._constraint["key"]
            entry = self._constraint["entry"]
            picks = list(self._constraint["picks"])
            self._constraint["picks"] = []
            label = "Modern %s" % entry["modern"]
            try:
                sk.Document.openTransaction(label)
                try:
                    res = apply_modern_constraint(sk, key, picks)
                except Exception:
                    try:
                        sk.Document.abortTransaction()
                    except Exception:
                        pass
                    raise
                sk.Document.commitTransaction()
            except ValueError as exc:
                # Validation / redundant / conflicting: the sketch
                # is unchanged (apply_modern_constraint rolls back);
                # say why and stay armed.
                self._set_constraint_prompt(
                    "%s — not applied: %s" % (entry["modern"], exc))
                return
            except Exception as exc:  # noqa: BLE001 - stay live
                App.Console.PrintWarning(
                    "Modern %s: apply failed (%s)\n"
                    % (entry["modern"], exc))
                self._set_constraint_prompt(
                    "%s — not applied." % entry["modern"])
                return
            self._set_constraint_prompt(
                "%s — pick again, or Esc to end."
                % res.get("note", entry["modern"]))

        def _update_constraint_overlay(self, sk):
            """Live hover hint for the constraint mode. Only the
            Midpoint tool has one: near a line centre the prompt
            suggests the line-centre pick (the stock Symmetric
            hover suggestion). The prompt is rewritten only when
            the hint text changes, so the 100 ms tick never churns
            the label."""
            if self._constraint is None:
                return
            key = self._constraint["key"]
            if key != "midpoint":
                return
            # S7: the hover point comes from the RECORDED
            # (position, viewport) pair, not the live cursor — the
            # palette dock can resize between the mouse move and
            # this tick, and the live cursor has no viewport
            # attached to it (see _last_mouse_vp). If no move
            # ever reached the filter (a covering widget — e.g.
            # the task panel — ate the MouseMove), fall back to
            # the live system cursor + current viewport: the
            # cursor is the ground truth for where the mouse is
            # now, whatever widget is on top.
            try:
                pt = _recorded_cursor_sketch_point(
                    sk, self._last_mouse_qt, self._last_mouse_vp)
            except Exception:
                pt = None
            if pt is None:
                try:
                    pt = _cursor_sketch_point(sk)
                except Exception:
                    pt = None
            hint = None
            if pt is not None:
                try:
                    near = nearest_line_center(sk, pt, tolerance=2.0)
                except Exception:
                    near = None
                if near is not None:
                    if not self._constraint["picks"]:
                        hint = ("Line centre — click the line, then "
                                "the point to centre on it.")
                    else:
                        hint = ("Line centre — click to finish: the "
                                "picked point becomes this line's "
                                "midpoint.")
            if hint == self._constraint_hover_hint:
                return
            self._constraint_hover_hint = hint
            if hint is not None:
                self._set_constraint_prompt(hint)
            else:
                self._set_constraint_prompt(
                    constraint_phase_prompt(
                        key, self._constraint["picks"]))

        def _toggle_construction_mode(self):
            """S14 (N1): flip the X construction toggle for the
            active create tool and refresh the prompt so the mode is
            visible (the prompt carries the note — see
            _create_prompt_text). Returns the new mode."""
            self._construction_mode = not self._construction_mode
            try:
                self._set_create_prompt(self._create_prompt_text())
            except Exception:
                pass
            return self._construction_mode

        def construction_mode(self):
            """True when the X construction toggle is on."""
            return bool(getattr(self, "_construction_mode", False))

        def _mark_new_construction(self, sk, before_count, force=False):
            """S14 (N1): mark every geometry added since
            ``before_count`` as construction (sk.setConstruction —
            the stock ToggleConstruction primitive, post-hoc). Runs
            when the X toggle is on (``force`` covers the click path,
            where the tool may already have ended and reset the flag
            by the time the marking runs), and only for create
            tools: the helpers add their auto construction geometry
            (slot centreline, ellipse axes, rectangle centre point)
            with the flag already set, so this only touches the
            user-visible profile geometry. Geometry the tool rebuilt
            in place (spline rebuilds, drag-restored chain tails) is
            marked at its own call site, not here — the count does
            not move for a rebuild."""
            if sk is None or not (force or self._construction_mode):
                return
            try:
                count = len(sk.Geometry)
            except Exception:
                return
            for gid in range(int(before_count), count):
                try:
                    if not sk.getConstruction(gid):
                        sk.setConstruction(gid, True)
                except Exception:
                    continue

        def _end_create_tool(self):
            # S11: clear the Esc-disarm flag with the tool — a stale
            # flag must never swallow a later tool's Esc release.
            try:
                self._s11_esc_disarmed = False
            except Exception:
                pass
            self.cancel_create_tool()

        def _set_create_prompt(self, text):
            try:
                label = getattr(self, "_create_prompt_label", None)
                if label is not None:
                    try:
                        label.objectName()
                        label.setText(text)
                        return
                    except Exception:
                        self._create_prompt_label = None
            except Exception:
                pass
            try:
                pal = sketch_palette()
                if pal is not None and self._create is not None:
                    pal.show_feature_options(self._create["tool"],
                                             note=text, owner="clone")
            except Exception:
                pass

        def _create_prompt_text(self):
            """The create prompt, plus the S14 construction-mode note
            when the X toggle is on."""
            text = self._create_prompt_text_base()
            if getattr(self, "_construction_mode", False) \
                    and self._create is not None:
                if text:
                    text = ("%s (Construction — X for normal "
                            "geometry.)" % text)
                else:
                    text = "Construction — X for normal geometry."
            return text

        def _create_prompt_text_base(self):
            create = self._create
            if create is None:
                return ""
            tool = create["tool"]
            if tool == "Line":
                if not create.get("segments") \
                        and create.get("current_pt") is None:
                    return "Click the start point."
                return ("Click the next point — the chain continues. "
                        "Double-click or Esc to end; drag from the "
                        "last point for a tangent arc.")
            if tool == "Rectangle":
                variant = create.get("variant", "2-point")
                pts = create.get("pts") or []
                if variant == "2-point":
                    if not pts:
                        return "Click the first corner."
                    return "Click the second corner, or type W x H."
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Click the first corner."
                    if len(pts) == 1:
                        return "Click the width point (second corner)."
                    return "Click the height point, or type a height."
                if not pts:
                    return "Click the centre."
                return "Click a corner, or type W x H."
            if tool == "Point":
                return ("Click to place a point. The tool stays "
                        "active — Esc to exit.")
            if tool == "Centreline":
                # S14 (N2): a centreline is a construction line,
                # click-click, always construction.
                pts = create.get("pts") or []
                if not pts:
                    return ("Click the first point of the centreline.")
                return ("Click the second point of the centreline — "
                        "it is construction geometry, usable as a "
                        "reference.")
            if tool == "MidpointLine":
                pts = create.get("pts") or []
                if not pts:
                    return "Click the midpoint."
                return "Click an end point, or type a length."
            if tool == "Circle":
                variant = create.get("variant", "center-diameter")
                pts = create.get("pts") or []
                if variant == "center-diameter":
                    if not pts:
                        return "Click the centre."
                    return "Click a rim point, or type a Diameter."
                if variant == "2-point":
                    if not pts:
                        return "Click the first diameter point."
                    return ("Click the second diameter point, "
                            "or type a Diameter.")
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Click the first rim point."
                    if len(pts) == 1:
                        return "Click the second rim point."
                    return "Click the third rim point."
                lines = create.get("lines") or []
                if len(lines) == 0:
                    return "Click the first tangent line."
                if len(lines) == 1:
                    return "Click the second tangent line."
                return "Click to place the circle, or type a Radius."
            if tool == "Arc":
                variant = create.get("variant", "3-point")
                pts = create.get("pts") or []
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Click the arc start point."
                    if len(pts) == 1:
                        return ("Click the arc end point, "
                                "or type a Chord.")
                    return "Click the apex point."
                if variant == "center-point":
                    if len(pts) == 0:
                        return "Click the centre."
                    if len(pts) == 1:
                        return ("Click the arc start point, "
                                "or type a Radius.")
                    return ("Click the arc end point, "
                            "or type an Angle.")
                if create.get("tangent_pick") is None:
                    return ("Click the endpoint to start the "
                            "tangent arc from.")
                return ("Click the arc end point, "
                        "or type a Chord.")
            if tool == "Ellipse":
                pts = create.get("pts") or []
                if len(pts) == 0:
                    return "Click the centre."
                if len(pts) == 1:
                    return ("Click the major-axis point, "
                            "or type a Major.")
                return ("Click the minor-axis point, "
                        "or type a Minor.")
            if tool == "Slot":
                variant = create.get("variant", "center-to-center")
                pts = create.get("pts") or []
                if len(pts) == 0:
                    if variant == "center-to-center":
                        return "Click the first arc centre."
                    if variant == "overall":
                        return "Click the first outer end."
                    return "Click the arc centre."
                if len(pts) == 1:
                    if variant == "center-to-center":
                        return ("Click the second arc centre, "
                                "or type a Length.")
                    if variant == "overall":
                        return ("Click the second outer end, "
                                "or type a Length.")
                    return ("Click the far outer end, "
                            "or type a Length.")
                return "Click to set the width, or type a Width."
            if tool == "Polygon":
                variant = create.get("variant", "inscribed")
                pts = create.get("pts") or []
                if not pts:
                    return "Click the centre."
                if variant == "inscribed":
                    return ("Click a corner, or type a Radius.")
                return ("Click an edge midpoint, or type a Radius.")
            if tool == "Text":
                return ("Click to place the text anchor, then type "
                        "the text in the box at the cursor.")
            if tool == "Spline":
                variant = create.get("variant", "fit-point")
                pts = create.get("pts") or []
                if create.get("finished"):
                    return ("Spline placed — drag a handle to adjust "
                            "the tangent, or click to start a new "
                            "spline.")
                if variant == "fit-point":
                    if not pts:
                        return "Click the first fit point."
                    return ("Click the next fit point — double-click "
                            "or Enter to finish; drag a handle to "
                            "adjust the tangent.")
                if not pts:
                    return "Click the first control point."
                return ("Click the next control point — double-click "
                        "or Enter to finish; drag a handle to adjust "
                        "the tangent.")
            if tool == "Trim":
                return ("Click an edge to trim it, or hold and drag "
                        "across edges.")
            if tool == "Extend":
                return ("Click an edge near the end to extend it to "
                        "the next geometry.")
            if tool == "Break":
                return ("Click a point on an edge to split it there.")
            if tool == "Offset":
                if create.get("armed"):
                    return ("Drag to set the distance — click to "
                            "apply, or type a Distance and press "
                            "Enter. Esc cancels the offset.")
                return "Click an edge of the chain to offset."
            if tool == "Fillet":
                # S13 (B2): Lars's rule of thumb, as guidance in the
                # prompt — sketch fillet only if the radius must
                # never change, otherwise the feature fillet.
                _guide = (" Sketch fillet only if the radius must "
                          "never change — otherwise use the feature "
                          "fillet.")
                if create.get("armed"):
                    return ("Drag to set the radius — click to "
                            "apply, or type a Radius and press "
                            "Enter. Esc cancels the fillet." + _guide)
                return "Click a corner to fillet." + _guide
            if tool == "Chamfer":
                if create.get("armed"):
                    return ("Drag to set the distance — click to "
                            "apply, or type a Distance and press "
                            "Enter. Esc cancels the chamfer.")
                return "Click a corner to chamfer."
            # S12: Mirror, Patterns, Move, Scale, Copy.
            if tool == "Mirror":
                n = len(create.get("selection") or [])
                if create.get("mirror_line") is None:
                    return "Click a line to mirror about."
                if n == 0:
                    return ("Click geometry to mirror, or press "
                            "Enter to mirror the selection.")
                return ("Click more geometry to mirror, or press "
                        "Enter to mirror the %d selected."
                        % n)
            if tool == "RectPattern":
                n = len(create.get("selection") or [])
                if n == 0:
                    return ("Click geometry to pattern, or press "
                            "Enter to pattern the selection.")
                return ("Drag to set the spacing and direction, "
                        "then press Enter to pattern the %d "
                        "selected. Columns, Rows and Spacing are "
                        "in the box." % n)
            if tool == "CircPattern":
                n = len(create.get("selection") or [])
                if create.get("center") is None:
                    return "Click the centre of the pattern."
                if n == 0:
                    return ("Click geometry to pattern, or press "
                            "Enter to pattern the selection. Copies "
                            "are computed, not parametric — count is "
                            "not a live parameter.")
                return ("Drag to sweep the total angle, then press "
                        "Enter to pattern the %d selected. Copies "
                        "are computed, not parametric — count is "
                        "not a live parameter." % n)
            if tool == "Move":
                n = len(create.get("selection") or [])
                if n == 0:
                    return ("Drag geometry to move it, or click "
                            "one, then type dX/dY and press Enter.")
                return ("Drag the selection to move it, or type dX/"
                        "dY and press Enter to move the %d "
                        "selected." % n)
            if tool == "Scale":
                n = len(create.get("selection") or [])
                if create.get("base") is None:
                    return "Click the base point."
                if n == 0:
                    return ("Click geometry to scale, or press "
                            "Enter to scale the selection.")
                return ("Drag to set the factor, then press Enter "
                        "to scale the %d selected." % n)
            if tool == "Copy":
                n = len(create.get("selection") or [])
                if n == 0:
                    return ("Click geometry to copy, or press "
                            "Enter to copy the selection.")
                return ("Drag to place the copy, or type dX/dY and "
                        "press Enter to copy the %d selected."
                        % n)
            if tool == "Project":
                # S13: the stock handler owns the picks; the prompt
                # names the mode and the exit. (The snap hint is
                # suppressed for Project — see _update_create_overlay
                # — so this prompt stays stable.)
                mode = create.get("project_mode", "Projection")
                return ("Project — click an edge, face or vertex of "
                        "the solid or another sketch (%s). Esc to "
                        "finish." % mode)
            return ""

        def _create_variant_widget(self, tool):
            """Feature Options widget for the Circle/Arc tools: prompt
            label + the variant radios (the Rectangle widget's
            pattern, generalised). Changing variant resets any
            partial geometry.
            """
            try:
                if tool == "Circle":
                    options = (("center-diameter", "Center Diameter"),
                               ("2-point", "2-Point"),
                               ("3-point", "3-Point"),
                               ("2-tangent", "2-Tangent"))
                elif tool == "Slot":
                    options = (("center-to-center", "Center to Center"),
                               ("overall", "Overall Length"),
                               ("center-to-end", "Center to End"))
                elif tool == "Spline":
                    options = (("fit-point", "Fit-Point"),
                               ("control-point", "Control-Point"))
                else:
                    options = (("3-point", "3-Point"),
                               ("center-point", "Center Point"),
                               ("tangent", "Tangent"))
                w = QtWidgets.QWidget()
                layout = QtWidgets.QVBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                label = QtWidgets.QLabel(self._create_prompt_text(), w)
                label.setWordWrap(True)
                layout.addWidget(label)
                self._create_prompt_label = label
                self._variant_radios = {}
                for key, text in options:
                    radio = QtWidgets.QRadioButton(text, w)
                    radio.setObjectName("Modern%sVariant_%s"
                                        % (tool, key))
                    radio.setChecked(
                        (self._create or {}).get("variant", "") == key)
                    radio.toggled.connect(
                        lambda checked, k=key:
                        self._on_create_variant_changed(k)
                        if checked else None)
                    layout.addWidget(radio)
                    self._variant_radios[key] = radio
                return w
            except Exception:
                return None

        def _on_create_variant_changed(self, variant):
            if self._create is None \
                    or self._create.get("tool") not in ("Circle", "Arc",
                                                       "Slot", "Spline"):
                return
            if self._create.get("variant") == variant:
                return
            # S6: a spline mid-placement already has geometry in an
            # open transaction — switching variant resets the partial
            # spline, so abort that transaction (the geometry goes
            # with it) rather than stranding a half-built spline.
            if self._create.get("tool") == "Spline" \
                    and self._create.get("txn_open"):
                try:
                    doc = App.ActiveDocument
                    if doc is not None:
                        doc.abortTransaction()
                except Exception:
                    pass
                self._create["txn_open"] = False
                self._create["handle_txn"] = False
            self._create["variant"] = variant
            self._create["pts"] = []
            self._create["phase"] = 0
            self._create["lines"] = []
            self._create["tangent_pick"] = None
            self._create["arc_sweep"] = 0.0
            self._create["arc_last_angle"] = None
            self._create["spline_geo"] = None
            self._create["tangents"] = {}
            self._create["origin_snap"] = False
            self._create["finished"] = False
            self._handle_drag = None
            self._hide_spline_handles()
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())

        def _rect_variant_widget(self):
            """Feature Options widget for the Rectangle tool: prompt
            label + the three variant radios (2-Point / 3-Point /
            Center). Changing variant resets any partial rectangle.
            """
            try:
                w = QtWidgets.QWidget()
                layout = QtWidgets.QVBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                label = QtWidgets.QLabel(self._create_prompt_text(), w)
                label.setWordWrap(True)
                layout.addWidget(label)
                self._create_prompt_label = label
                self._rect_radios = {}
                for key, text in (
                        ("2-point", "2-Point Rectangle"),
                        ("3-point", "3-Point Rectangle"),
                        ("center", "Center Rectangle")):
                    radio = QtWidgets.QRadioButton(text, w)
                    radio.setObjectName("ModernRectVariant_%s" % key)
                    radio.setChecked(
                        (self._create or {}).get("variant", "2-point")
                        == key)
                    radio.toggled.connect(
                        lambda checked, k=key:
                        self._on_rect_variant_changed(k)
                        if checked else None)
                    layout.addWidget(radio)
                    self._rect_radios[key] = radio
                return w
            except Exception:
                return None

        def _on_rect_variant_changed(self, variant):
            if self._create is None \
                    or self._create.get("tool") != "Rectangle":
                return
            if self._create.get("variant") == variant:
                return
            self._create["variant"] = variant
            self._create["pts"] = []
            self._create["phase"] = 0
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())

        def _polygon_variant_widget(self):
            """Feature Options widget for the Polygon tool: prompt
            label + Inscribed/Circumscribed radios + a Sides
            spinbox. Changing variant resets any partial polygon;
            changing the side count does not (the centre stays, the
            corner is re-placed)."""
            try:
                w = QtWidgets.QWidget()
                layout = QtWidgets.QVBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                label = QtWidgets.QLabel(self._create_prompt_text(), w)
                label.setWordWrap(True)
                layout.addWidget(label)
                self._create_prompt_label = label
                self._polygon_radios = {}
                for key, text in (
                        ("inscribed", "Inscribed"),
                        ("circumscribed", "Circumscribed")):
                    radio = QtWidgets.QRadioButton(text, w)
                    radio.setObjectName("ModernPolygonVariant_%s" % key)
                    radio.setChecked(
                        (self._create or {}).get("variant", "inscribed")
                        == key)
                    radio.toggled.connect(
                        lambda checked, k=key:
                        self._on_polygon_variant_changed(k)
                        if checked else None)
                    layout.addWidget(radio)
                    self._polygon_radios[key] = radio
                row = QtWidgets.QHBoxLayout()
                sides_label = QtWidgets.QLabel("Sides:", w)
                row.addWidget(sides_label)
                sides = QtWidgets.QSpinBox(w)
                sides.setObjectName("ModernPolygonSides")
                sides.setRange(3, 64)
                try:
                    sides.setValue(int((self._create or {}).get(
                        "sides", 6)))
                except Exception:
                    sides.setValue(6)
                sides.valueChanged.connect(self._on_polygon_sides_changed)
                row.addWidget(sides)
                self._polygon_sides = sides
                layout.addLayout(row)
                return w
            except Exception:
                return None

        def _on_polygon_variant_changed(self, variant):
            if self._create is None \
                    or self._create.get("tool") != "Polygon":
                return
            if self._create.get("variant") == variant:
                return
            self._create["variant"] = variant
            self._create["pts"] = []
            self._create["phase"] = 0
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())

        def _on_polygon_sides_changed(self, sides):
            if self._create is None \
                    or self._create.get("tool") != "Polygon":
                return
            try:
                self._create["sides"] = int(sides)
            except Exception:
                return
            # The side count changes the shape, not the state: the
            # centre stays and the live box refreshes.
            try:
                sk = self.session_sketch()
                if sk is not None:
                    cursor = self._last_cursor_pt
                    if cursor is not None:
                        self._refresh_create_box(sk, cursor)
            except Exception:
                pass

        def _create_click_point(self, px, py):
            """Sketch-plane point under a canvas click (raw px)."""
            sk = self.session_sketch()
            if sk is None:
                return None
            vp = _viewport_size()
            if vp is None:
                return None
            try:
                view = Gui.ActiveDocument.ActiveView
                ray = camera_ray(view, px, py, vp[0], vp[1])
                if ray is None:
                    return None
                return _sketch_plane_hit(sk, ray[0], ray[1])
            except Exception:
                return None

        # -- S8 snap / inference -------------------------------------------
        # The snap engine (headless, see snap_candidates) runs at two
        # places: the click path (_on_create_click snaps the click
        # point and records the pending snap for the inference after
        # placement) and the hover path (_update_create_overlay shows
        # the snap suggestion in the prompt). Both read the same
        # _query_snap, so what the prompt promises is what the click
        # does. Snapping is gated on the palette Snap row: snap off
        # means no snapping at all (Modern's snap toggle). The
        # tolerance is 10 raw px in sketch mm at the current zoom
        # (Modern's snap radius is a screen distance, not a model
        # one); the headless engine's 2.0 mm default is the fallback
        # when the projection fails.
        def inferred_actions(self):
            """The applied snap-inference actions of this session, in
            order (S8b's assumption log reads this list)."""
            try:
                return list(self._inferred_actions)
            except Exception:
                return []

        # -- S8b assumption log + decline levels ---------------------------
        # The log entries ARE _inferred_actions (one dict per
        # constraint-bearing inference, with "id" + "status" added
        # at record time — see _apply_pending_snap_inferences and
        # the tangent path). The widget is built lazily and mounted
        # into the palette's Assumptions section (S1's mount point)
        # at session begin; the tables are rebuilt on every
        # refresh — entries are few per session, and rebuilding
        # keeps the buttons' enabled state honest.

        def suppression_scope(self, rule):
            """The widest scope suppressing ``rule`` right now, or
            None (S8b)."""
            try:
                sk = self.session_sketch()
                doc = sk.Document if sk is not None else None
            except Exception:
                doc = None
            return suppression_scope(rule, doc=doc,
                                     session_suppressed=self._suppressed_feature)

        def is_suppressed(self, rule):
            """Whether ``rule`` is suppressed at any scope (S8b)."""
            return self.suppression_scope(rule) is not None

        def _snap_rule_suppressed(self, rule):
            """Suppression callable for apply_snap_inference: the
            snap rule is suppressed at any scope (never / document
            / feature)."""
            return self.is_suppressed(rule)

        def suppressed_rules(self):
            """[(rule, scope)] suppressed right now, one row per
            (rule, scope) — a rule suppressed at two scopes lists
            twice, so each scope can be re-enabled on its own."""
            out = []
            try:
                rules = set(never_suppressed_rules())
            except Exception:
                rules = set()
            try:
                sk = self.session_sketch()
                doc = sk.Document if sk is not None else None
            except Exception:
                doc = None
            try:
                rules |= set(doc_suppressed_rules(doc))
            except Exception:
                pass
            try:
                rules |= set(self._suppressed_feature)
            except Exception:
                pass
            for rule in sorted(rules):
                for scope in suppression_scopes(
                        rule, doc=doc,
                        session_suppressed=self._suppressed_feature):
                    out.append((rule, scope))
            return out

        def _find_action(self, entry_id):
            """The logged action with ``entry_id``, or None."""
            try:
                for a in self._inferred_actions:
                    try:
                        if a.get("id") == entry_id:
                            return a
                    except Exception:
                        continue
            except Exception:
                pass
            return None

        def undo_assumption(self, entry_id):
            """Revert one logged assumption (S8b): delete exactly
            the constraints its inference added — the geometry
            stays. Marks the entry undone. Returns True when the
            entry was found and reverted (or was already gone)."""
            entry = self._find_action(entry_id)
            if entry is None or entry.get("status") != "active":
                return False
            if entry.get("kind") == "cleanup":
                # A cleanup row re-ADDS its constraint — the
                # opposite direction from an inference revert.
                return self.undo_cleanup(entry_id)
            sk = self.session_sketch()
            if sk is None:
                return False
            try:
                revert_inference(sk, entry)
            except Exception:
                pass
            try:
                entry["status"] = "undone"
            except Exception:
                pass
            try:
                self._refresh_assumption_log()
            except Exception:
                pass
            return True

        def decline_assumption(self, entry_id, level):
            """Decline one logged assumption at ``level`` (S8b):
            "once" (this instance only), "feature" (not again for
            this feature — the current sketch session), "document"
            (not again for this part), "never" (never again, saved
            in the user's settings). The instance itself is always
            reverted first — a decline never leaves the constraint
            in place. Returns True when the entry was found."""
            if level not in S8B_LEVELS:
                return False
            entry = self._find_action(entry_id)
            if entry is None or entry.get("status") != "active":
                return False
            rule = entry.get("snap_rule")
            sk = self.session_sketch()
            if sk is not None:
                try:
                    revert_inference(sk, entry)
                except Exception:
                    pass
            try:
                if level == "feature" and rule is not None:
                    self._suppressed_feature.add(rule)
                elif level == "document" and rule is not None:
                    doc = sk.Document if sk is not None else None
                    doc_suppress_rule(doc, rule)
                elif level == "never" and rule is not None:
                    never_suppress_rule(rule)
            except Exception:
                pass
            try:
                entry["status"] = "declined-" + level
            except Exception:
                pass
            try:
                self._refresh_assumption_log()
            except Exception:
                pass
            return True

        def reenable_rule(self, rule, scope):
            """Lift one suppression (S8b): remove ``rule`` from the
            store at ``scope``. Returns True when the rule is no
            longer suppressed at that scope."""
            ok = False
            try:
                if scope == "feature":
                    self._suppressed_feature.discard(rule)
                    ok = rule not in self._suppressed_feature
                elif scope == "document":
                    sk = self.session_sketch()
                    doc = sk.Document if sk is not None else None
                    ok = doc_unsuppress_rule(doc, rule)
                elif scope == "never":
                    ok = never_unsuppress_rule(rule)
            except Exception:
                ok = False
            try:
                self._refresh_assumption_log()
            except Exception:
                pass
            return ok

        # -- SK-H1: one-click sketch-health cleanup ----------------------
        def cleanup_sketch_health(self):
            """Run the one-click cleanup on the session sketch.

            User-invoked only (the palette button / the
            Modern_SketchCleanup command) — never automatic. The
            loop itself runs in one "Clean up sketch" transaction;
            each removed constraint becomes one log row (kind
            "cleanup") with its constructor record for per-row Undo.
            Returns the cleanup result dict (never raises).
            """
            sk = self.session_sketch()
            if sk is None:
                return {"ok": False, "removed": [], "passes": 0,
                        "dof_before": None, "dof_after": None,
                        "partial": [],
                        "refusal": {"kind": "no-sketch",
                                    "text": "No sketch is in edit."},
                        "notice": ""}
            result = cleanup_sketch(sk)
            try:
                if result.get("ok") and result.get("removed"):
                    for rec in result["removed"]:
                        try:
                            self._action_seq += 1
                            entry = {"id": self._action_seq,
                                     "kind": "cleanup",
                                     "note": rec.get("note") or
                                             rec.get("description") or "",
                                     "status": "active",
                                     "cleanup_record": rec}
                            self._inferred_actions.append(entry)
                        except Exception:
                            continue
                    try:
                        self._refresh_assumption_log()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                pal = sketch_palette()
                if pal is not None and result.get("notice"):
                    pal.set_health_notice(result["notice"])
            except Exception:
                pass
            return result

        def undo_cleanup(self, entry_id):
            """Per-row Undo for a cleanup log row — re-add exactly
            that constraint from its recorded constructor tuple
            (fallback: the saved Constraint object), in its own
            transaction, so the re-add is itself undoable. Marks
            the row undone; the status line says the constraint is
            extra again. Returns True when the row was found and
            the constraint is back."""
            entry = self._find_action(entry_id)
            if entry is None or entry.get("status") != "active":
                return False
            if entry.get("kind") != "cleanup":
                return False
            rec = entry.get("cleanup_record") or {}
            sk = self.session_sketch()
            if sk is None:
                return False
            try:
                doc = sk.Document
            except Exception:
                doc = None
            try:
                if doc is not None:
                    doc.openTransaction("Clean up undo")
            except Exception:
                pass
            committed = False
            idx = None
            method = None
            try:
                idx, method = _readd_constraint(sk, rec)
                if idx is None:
                    raise RuntimeError("could not put it back")
                try:
                    sk.solve()
                except Exception:
                    pass
                try:
                    if doc is not None:
                        doc.commitTransaction()
                        committed = True
                except Exception:
                    pass
            except Exception:
                idx = None
                method = None
            finally:
                if not committed:
                    try:
                        if doc is not None:
                            doc.abortTransaction()
                    except Exception:
                        pass
            if idx is None:
                return False
            try:
                entry["status"] = "undone"
                entry["cleanup_readd_method"] = method
            except Exception:
                pass
            try:
                self._refresh_assumption_log()
            except Exception:
                pass
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.set_health_notice(
                        "%s is back — it's extra again, that's fine."
                        % rec.get("description", "The constraint"))
            except Exception:
                pass
            return True

        def _mount_assumption_log(self):
            """Mount the S8b log widget into the live palette's
            Assumptions section (S1's mount point), once per
            palette object — the dock can be re-created between
            sessions, so the mount follows the palette."""
            try:
                pal = sketch_palette()
            except Exception:
                pal = None
            if pal is None:
                return False
            try:
                widget = self._assumption_log_widget()
            except Exception:
                return False
            if widget is None:
                return False
            try:
                if self._assumption_log_palette is pal:
                    return True
                pal.mount_assumption_log(widget)
                self._assumption_log_palette = pal
                return True
            except Exception:
                return False

        def _assumption_log_widget(self):
            """The S8b log widget (built once): an entries table
            (one row per inferred action, with Undo + the four
            decline buttons) above a suppressed-rules table (one
            row per suppressed rule, with Re-enable)."""
            if QtWidgets is None:
                return None
            if self._assumption_log is not None:
                try:
                    self._assumption_log.objectName()
                    return self._assumption_log
                except Exception:
                    self._assumption_log = None
            widget = QtWidgets.QWidget()
            widget.setObjectName("ModernSketchAssumptionLog")
            layout = QtWidgets.QVBoxLayout(widget)
            layout.setContentsMargins(0, 0, 0, 0)
            entries = QtWidgets.QTableWidget(0, 6, widget)
            entries.setObjectName("ModernSketchAssumptionEntries")
            # R-5: never widen the palette scroll content past the
            # viewport (the table's size hint is 640 px).
            entries.setMinimumWidth(0)
            entries.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                                  QtWidgets.QSizePolicy.Expanding)
            entries.setHorizontalHeaderLabels(
                ["Assumption", "Undo", "No", "No+", "No++", "No+++"])
            try:
                entries.horizontalHeader().setSectionResizeMode(
                    0, QtWidgets.QHeaderView.Stretch)
            except Exception:
                pass
            entries.verticalHeader().setVisible(False)
            entries.setSelectionMode(
                QtWidgets.QAbstractItemView.NoSelection)
            entries.setEditTriggers(
                QtWidgets.QAbstractItemView.NoEditTriggers)
            layout.addWidget(entries)
            self._assumption_entries = entries
            suppressed_label = QtWidgets.QLabel(
                "Suppressed rules:", widget)
            suppressed_label.setObjectName(
                "ModernSketchSuppressedLabel")
            layout.addWidget(suppressed_label)
            suppressed = QtWidgets.QTableWidget(0, 3, widget)
            suppressed.setMinimumWidth(0)
            suppressed.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                                     QtWidgets.QSizePolicy.Expanding)
            suppressed.setObjectName("ModernSketchSuppressedRules")
            suppressed.setHorizontalHeaderLabels(
                ["Rule", "Scope", ""])
            try:
                suppressed.horizontalHeader().setSectionResizeMode(
                    0, QtWidgets.QHeaderView.Stretch)
            except Exception:
                pass
            suppressed.verticalHeader().setVisible(False)
            suppressed.setSelectionMode(
                QtWidgets.QAbstractItemView.NoSelection)
            suppressed.setEditTriggers(
                QtWidgets.QAbstractItemView.NoEditTriggers)
            layout.addWidget(suppressed)
            self._assumption_suppressed = suppressed
            self._assumption_log = widget
            return widget

        def _refresh_assumption_log(self):
            """Rebuild the log tables from the session's inferred
            actions + the current suppressions (S8b). The section
            shows when there is anything to show (entries or
            suppressed rules) and hides when there is not. Never
            raises — the poll must not break the UI."""
            try:
                widget = self._assumption_log_widget()
            except Exception:
                widget = None
            try:
                pal = sketch_palette()
            except Exception:
                pal = None
            if widget is None or pal is None:
                return
            try:
                entries = getattr(self, "_assumption_entries", None)
                suppressed = getattr(self, "_assumption_suppressed",
                                     None)
                if entries is None or suppressed is None:
                    return
                actions = [a for a in self._inferred_actions]
                entries.setRowCount(len(actions))
                for row, a in enumerate(actions):
                    try:
                        note = str(a.get("note") or a.get("kind") or "")
                        status = str(a.get("status") or "active")
                        if status != "active":
                            note = "%s [%s]" % (note, status)
                        item = QtWidgets.QTableWidgetItem(note)
                        if status != "active":
                            try:
                                item.setForeground(QtGui.QBrush(
                                    QtGui.QColor(128, 128, 128)))
                            except Exception:
                                pass
                        entries.setItem(row, 0, item)
                        active = (status == "active")
                        eid = a.get("id")
                        # SK-H1: a cleanup row has no rule to
                        # decline — its Undo re-adds the constraint
                        # (undo_cleanup), and the decline buttons
                        # stay disabled.
                        is_cleanup = (a.get("kind") == "cleanup")
                        buttons = [
                            ("Undo", "undo",
                             "Put this constraint back"
                             if is_cleanup else
                             "Revert this assumption only"),
                            ("No", "once",
                             "Cleanup rows have no rule to decline"
                             if is_cleanup else
                             "Revert this one only — the rule "
                             "stays on"),
                            ("No+", "feature",
                             "Cleanup rows have no rule to decline"
                             if is_cleanup else
                             "Revert, and not again for this "
                             "feature"),
                            ("No++", "document",
                             "Cleanup rows have no rule to decline"
                             if is_cleanup else
                             "Revert, and not again for this part"),
                            ("No+++", "never",
                             "Cleanup rows have no rule to decline"
                             if is_cleanup else
                             "Revert, and never again (saved in "
                             "settings)"),
                        ]
                        for col, (label, level, tip) in enumerate(
                                buttons, start=1):
                            btn = QtWidgets.QPushButton(label, widget)
                            btn.setEnabled(bool(active)
                                           and not (is_cleanup
                                                    and level != "undo"))
                            try:
                                btn.setToolTip(tip)
                            except Exception:
                                pass
                            if level == "undo":
                                if is_cleanup:
                                    btn.clicked.connect(
                                        lambda _c=False, _e=eid:
                                            self.undo_cleanup(_e))
                                else:
                                    btn.clicked.connect(
                                        lambda _c=False, _e=eid:
                                            self.undo_assumption(_e))
                            else:
                                btn.clicked.connect(
                                    lambda _c=False, _e=eid, _l=level:
                                        self.decline_assumption(_e, _l))
                            entries.setCellWidget(row, col, btn)
                    except Exception:
                        continue
                rules = self.suppressed_rules()
                suppressed.setRowCount(len(rules))
                for row, (rule, scope) in enumerate(rules):
                    try:
                        suppressed.setItem(
                            row, 0,
                            QtWidgets.QTableWidgetItem(str(rule)))
                        suppressed.setItem(
                            row, 1,
                            QtWidgets.QTableWidgetItem(
                                S8B_LEVEL_LABELS.get(scope, scope)))
                        btn = QtWidgets.QPushButton("Re-enable", widget)
                        try:
                            btn.setToolTip(
                                "Allow %s again at this scope" % rule)
                        except Exception:
                            pass
                        btn.clicked.connect(
                            lambda _c=False, _r=rule, _s=scope:
                                self.reenable_rule(_r, _s))
                        suppressed.setCellWidget(row, 2, btn)
                    except Exception:
                        continue
                try:
                    entries.resizeColumnsToContents()
                except Exception:
                    pass
                try:
                    suppressed.resizeColumnsToContents()
                except Exception:
                    pass
                if actions or rules:
                    try:
                        pal.assumption_group.show()
                    except Exception:
                        pass
                else:
                    try:
                        pal.assumption_group.hide()
                    except Exception:
                        pass
            except Exception:
                pass

        # -- S9b: Parameters panel (Change Parameters) ----------------------
        def _mount_parameters_panel(self):
            """Mount the S9b Parameters panel into the live palette's
            Parameters section (S1's mount point, made visible by the
            palette's mount_parameters_panel), once per palette object
            — the dock can be re-created between sessions, so the
            mount follows the palette."""
            try:
                pal = sketch_palette()
            except Exception:
                pal = None
            if pal is None:
                return False
            try:
                widget = self._parameters_widget()
            except Exception:
                return False
            if widget is None:
                return False
            try:
                if self._parameters_palette is pal:
                    return True
                pal.mount_parameters_panel(widget)
                self._parameters_palette = pal
                return True
            except Exception:
                return False

        def _parameters_widget(self):
            """The S9b panel widget (built once): a parameters table
            (Name / Value / Unit / Expression / Comment) above an
            Add / Edit / Delete row and a message line."""
            if QtWidgets is None:
                return None
            if self._parameters_panel is not None:
                try:
                    self._parameters_panel.objectName()
                    return self._parameters_panel
                except Exception:
                    self._parameters_panel = None
            widget = QtWidgets.QWidget()
            widget.setObjectName("ModernSketchParametersPanel")
            layout = QtWidgets.QVBoxLayout(widget)
            layout.setContentsMargins(0, 0, 0, 0)
            table = QtWidgets.QTableWidget(0, 5, widget)
            table.setObjectName("ModernSketchParametersTable")
            table.setMinimumWidth(0)
            table.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                                QtWidgets.QSizePolicy.Expanding)
            table.setHorizontalHeaderLabels(
                ["Name", "Value", "Unit", "Expression", "Comment"])
            try:
                table.horizontalHeader().setSectionResizeMode(
                    0, QtWidgets.QHeaderView.Stretch)
                table.horizontalHeader().setSectionResizeMode(
                    3, QtWidgets.QHeaderView.Stretch)
            except Exception:
                pass
            table.verticalHeader().setVisible(False)
            table.setSelectionBehavior(
                QtWidgets.QAbstractItemView.SelectRows)
            table.setSelectionMode(
                QtWidgets.QAbstractItemView.SingleSelection)
            table.setEditTriggers(
                QtWidgets.QAbstractItemView.NoEditTriggers)
            table.itemDoubleClicked.connect(
                lambda _item: self._on_parameter_edit())
            layout.addWidget(table)
            self._parameters_table = table
            buttons = QtWidgets.QHBoxLayout()
            for label, slot, icon_name in (
                    ("Add…", self._on_parameter_add, "list-add"),
                    ("Edit…", self._on_parameter_edit, "edit-edit"),
                    ("Delete", self._on_parameter_delete,
                     "edit-delete")):
                btn = QtWidgets.QPushButton(label, widget)
                # S14b: text + icon (FreeCAD-shipped theme icons).
                _picon = _s14b_icon(icon_name)
                if _picon is not None:
                    btn.setIcon(_picon)
                btn.setObjectName(
                    "ModernSketchParameters%s"
                    % "".join(c for c in label if c.isalnum()))
                try:
                    btn.clicked.connect(slot)
                except Exception:
                    pass
                buttons.addWidget(btn)
            buttons.addStretch(1)
            layout.addLayout(buttons)
            message = QtWidgets.QLabel("", widget)
            message.setObjectName("ModernSketchParametersMessage")
            message.setWordWrap(True)
            layout.addWidget(message)
            self._parameters_message = message
            self._parameters_panel = widget
            return widget

        def _set_parameters_message(self, text):
            try:
                if self._parameters_message is not None:
                    self._parameters_message.setText(text or "")
            except Exception:
                pass

        def _refresh_parameters_panel(self):
            """Rebuild the Parameters table from the document's
            parameter list. Never raises — the poll must not break
            the UI. The section stays visible whenever a sketch
            session is active (Add is always available); the rows
            show the live values after any rebuild."""
            try:
                sk = self.session_sketch()
                if sk is None:
                    return
                doc = sk.Document
            except Exception:
                return
            try:
                table = getattr(self, "_parameters_table", None)
                if table is None:
                    return
                params = list_parameters(doc)
                table.setRowCount(len(params))
                for row, entry in enumerate(params):
                    try:
                        table.setItem(
                            row, 0, QtWidgets.QTableWidgetItem(
                                str(entry["name"])))
                        unit = entry["unit"]
                        if unit == "deg":
                            shown = format_dimension_value(
                                entry["value"], "deg")
                        elif unit == "mm":
                            shown = format_dimension_value(
                                entry["value"], "mm")
                        else:
                            shown = "%.4f" % float(entry["value"])
                        table.setItem(row, 1,
                                      QtWidgets.QTableWidgetItem(shown))
                        table.setItem(
                            row, 2, QtWidgets.QTableWidgetItem(unit))
                        expr = entry["expression"]
                        shown_expr = ("=" + display_expression(expr, doc)
                                      if expr else "")
                        table.setItem(
                            row, 3, QtWidgets.QTableWidgetItem(shown_expr))
                        table.setItem(
                            row, 4, QtWidgets.QTableWidgetItem(
                                str(entry["comment"] or "")))
                    except Exception:
                        continue
                try:
                    table.resizeColumnsToContents()
                except Exception:
                    pass
            except Exception:
                pass

        def _selected_parameter_name(self):
            """Name of the table's selected row, or None."""
            try:
                table = getattr(self, "_parameters_table", None)
                if table is None:
                    return None
                rows = table.selectionModel().selectedRows()
                if not rows:
                    return None
                item = table.item(int(rows[0].row()), 0)
                if item is None:
                    return None
                return str(item.text())
            except Exception:
                return None

        def _parameter_dialog(self, existing=None):
            """Add/Edit dialog; returns the field dict on accept, None
            on cancel. Validation happens in the apply step, not here
            — the dialog only collects. ``existing`` is a
            list_parameters() dict for edits, None for adds."""
            if QtWidgets is None:
                return None
            try:
                sk = self.session_sketch()
                if sk is None:
                    return None
                doc = sk.Document
            except Exception:
                return None
            dialog = QtWidgets.QDialog()
            dialog.setObjectName("ModernParameterDialog")
            dialog.setWindowTitle(
                "Edit parameter" if existing is not None
                else "Add parameter")
            form = QtWidgets.QFormLayout(dialog)
            name_edit = QtWidgets.QLineEdit(dialog)
            name_edit.setObjectName("ModernParameterDialogName")
            if existing is not None:
                name_edit.setText(str(existing["name"]))
            form.addRow("Name:", name_edit)
            value_edit = QtWidgets.QLineEdit(dialog)
            value_edit.setObjectName("ModernParameterDialogValue")
            if existing is not None:
                if existing["unit"] == "deg":
                    value_edit.setText("%.2f"
                                       % float(existing["value"]))
                elif existing["unit"] == "mm":
                    value_edit.setText("%.4f"
                                       % float(existing["value"]))
                else:
                    value_edit.setText("%.4f"
                                       % float(existing["value"]))
                if existing["expression"]:
                    value_edit.setReadOnly(True)
                    value_edit.setToolTip(
                        "Driven by the expression below — edit the "
                        "expression to change the value.")
            form.addRow("Value:", value_edit)
            unit_box = QtWidgets.QComboBox(dialog)
            unit_box.setObjectName("ModernParameterDialogUnit")
            unit_box.addItems(["mm", "deg", "unitless"])
            if existing is not None:
                unit_box.setCurrentText(
                    existing["unit"] if existing["unit"] else "unitless")
            form.addRow("Unit:", unit_box)
            expr_edit = QtWidgets.QLineEdit(dialog)
            expr_edit.setObjectName("ModernParameterDialogExpression")
            expr_edit.setPlaceholderText(
                "Optional — e.g. =width * 2. Leave empty for a plain value.")
            if existing is not None and existing["expression"]:
                expr_edit.setText(
                    "=" + display_expression(existing["expression"], doc))
            form.addRow("Expression:", expr_edit)
            comment_edit = QtWidgets.QLineEdit(dialog)
            comment_edit.setObjectName("ModernParameterDialogComment")
            if existing is not None:
                comment_edit.setText(str(existing["comment"] or ""))
            form.addRow("Comment:", comment_edit)
            error_label = QtWidgets.QLabel("", dialog)
            error_label.setObjectName("ModernParameterDialogError")
            error_label.setWordWrap(True)
            form.addRow(error_label)
            buttons = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.Ok
                | QtWidgets.QDialogButtonBox.Cancel, dialog)
            form.addRow(buttons)
            result = {}

            def _accept():
                result["name"] = name_edit.text().strip()
                result["value"] = value_edit.text().strip()
                result["unit"] = unit_box.currentText()
                if result["unit"] == "unitless":
                    result["unit"] = ""
                result["expression"] = expr_edit.text().strip()
                result["comment"] = comment_edit.text().strip()
                try:
                    self._apply_parameter_dialog(existing, result)
                except Exception as exc:
                    try:
                        error_label.setText(str(exc))
                    except Exception:
                        pass
                    return
                dialog.accept()

            try:
                buttons.accepted.connect(_accept)
                buttons.rejected.connect(dialog.reject)
            except Exception:
                pass
            if dialog.exec_() != QtWidgets.QDialog.Accepted:
                return None
            return result

        def _apply_parameter_dialog(self, existing, fields):
            """Apply an Add/Edit dialog result via the headless
            parameter functions, inside one transaction. Raises
            ValueError (shown in the dialog) on any failure — the
            document is left as it was."""
            try:
                sk = self.session_sketch()
                if sk is None:
                    raise ValueError("no sketch session is active")
                doc = sk.Document
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError("no document: %s" % exc)
            name = fields.get("name") or ""
            if not is_valid_parameter_name(name):
                raise ValueError(
                    "'%s' is not a valid parameter name — use "
                    "letters, digits and _, not starting with a digit"
                    % name)
            unit = fields.get("unit") or "mm"
            expr_text = (fields.get("expression") or "").strip()
            comment = fields.get("comment") or ""
            value_text = (fields.get("value") or "").strip()
            if existing is None:
                if expr_text:
                    value = 0.0
                else:
                    value = parse_angle_value(value_text) \
                        if unit == "deg" \
                        else parse_dimension_value(value_text)
                    if value is None:
                        raise ValueError(
                            "could not read %r as a %s value"
                            % (value_text, "degrees" if unit == "deg"
                               else "millimetres"))
                doc.openTransaction("Modern Add Parameter")
                try:
                    add_parameter(doc, name, value, unit,
                                  expression=expr_text or None,
                                  comment=comment)
                    doc.commitTransaction()
                except Exception:
                    try:
                        doc.abortTransaction()
                    except Exception:
                        pass
                    raise
                self._set_parameters_message(
                    "Parameter '%s' added." % name)
            else:
                old_name = existing["name"]
                old_expr = existing["expression"]
                doc.openTransaction("Modern Edit Parameter")
                try:
                    if name != old_name:
                        rename_parameter(doc, old_name, name)
                        old_name = name
                    if expr_text:
                        set_parameter_expression(doc, old_name, expr_text)
                    else:
                        if old_expr:
                            set_parameter_expression(doc, old_name, "")
                        value = parse_angle_value(value_text) \
                            if unit == "deg" \
                            else parse_dimension_value(value_text)
                        if value is None:
                            raise ValueError(
                                "could not read %r as a %s value"
                                % (value_text,
                                   "degrees" if unit == "deg"
                                   else "millimetres"))
                        set_parameter_value(doc, old_name, value)
                    try:
                        vs = get_parameters_object(doc)
                        if vs is not None:
                            vs.setDocumentationOfProperty(old_name,
                                                          comment)
                    except Exception:
                        pass
                    doc.commitTransaction()
                except Exception:
                    try:
                        doc.abortTransaction()
                    except Exception:
                        pass
                    raise
                self._set_parameters_message(
                    "Parameter '%s' updated — the document was "
                    "rebuilt." % name)
            try:
                doc.recompute()
            except Exception:
                pass
            self._refresh_parameters_panel()

        def _on_parameter_add(self):
            try:
                self._parameter_dialog(existing=None)
            except Exception:
                pass
            self._refresh_parameters_panel()

        def _on_parameter_edit(self):
            try:
                sk = self.session_sketch()
                if sk is None:
                    return
                name = self._selected_parameter_name()
                if name is None:
                    self._set_parameters_message(
                        "Select a parameter row first.")
                    return
                params = {p["name"]: p
                          for p in list_parameters(sk.Document)}
                if name not in params:
                    return
                self._parameter_dialog(existing=params[name])
            except Exception:
                pass
            self._refresh_parameters_panel()

        def _on_parameter_delete(self):
            try:
                sk = self.session_sketch()
                if sk is None:
                    return
                doc = sk.Document
                name = self._selected_parameter_name()
                if name is None:
                    self._set_parameters_message(
                        "Select a parameter row first.")
                    return
                try:
                    answer = QtWidgets.QMessageBox.question(
                        None, "Delete parameter",
                        "Delete parameter '%s'?" % name,
                        QtWidgets.QMessageBox.Yes
                        | QtWidgets.QMessageBox.No,
                        QtWidgets.QMessageBox.No)
                except Exception:
                    answer = None
                if answer != QtWidgets.QMessageBox.Yes:
                    return
                doc.openTransaction("Modern Delete Parameter")
                try:
                    delete_parameter(doc, name)
                    doc.commitTransaction()
                except Exception:
                    try:
                        doc.abortTransaction()
                    except Exception:
                        pass
                    raise
                self._set_parameters_message(
                    "Parameter '%s' deleted." % name)
            except Exception as exc:
                self._set_parameters_message(str(exc))
            self._refresh_parameters_panel()

        def _snap_grid_size(self, sk):
            """The sketch's grid spacing in mm (ViewObject.GridSize),
            or None when it cannot be read."""
            try:
                vo = sk.ViewObject
                if vo is None:
                    return None
                return float(vo.GridSize)
            except Exception:
                return None

        def _mm_per_px(self, sk):
            """Sketch mm per raw viewport px at the current zoom, from
            projecting two points 10 mm apart; None when the
            projection fails."""
            try:
                view = Gui.ActiveDocument.ActiveView
                if view is None:
                    return None
                a = _sketch_local_to_global(sk, App.Vector(0, 0, 0))
                b = _sketch_local_to_global(sk, App.Vector(10, 0, 0))
                if a is None or b is None:
                    return None
                pa = _project_to_raw_viewport(view, a)
                pb = _project_to_raw_viewport(view, b)
                if pa is None or pb is None:
                    return None
                dx = pb[0] - pa[0]
                dy = pb[1] - pa[1]
                px = _math.hypot(dx, dy)
                if px < 1e-9:
                    return None
                return 10.0 / px
            except Exception:
                return None

        def _snap_tol_mm(self, sk):
            """Snap radius in sketch mm: 10 raw px at the current
            zoom, falling back to the headless 2.0 mm."""
            try:
                mpp = self._mm_per_px(sk)
                if mpp is not None:
                    return 10.0 * mpp
            except Exception:
                pass
            return SNAP_TOL_MM

        def _create_anchor(self):
            """(from_pt, exclude_geo) for the active create tool's
            snap query. from_pt is the line start for the tangent /
            perpendicular candidates: the Line chain's current end,
            else the tool's first recorded point. exclude_geo is the
            Line chain's last segment (its endpoints are already
            joined by the chain Coincident); other tools place no
            geometry until the final click, so nothing is excluded.
            In tangent-line mode there is no line start yet: the
            placement computes the tangent point itself, so from_pt
            is None there."""
            if self._create is None:
                return None, None
            create = self._create
            if create.get("tangent_geo") is not None:
                return None, None
            tool = create.get("tool")
            from_pt = None
            exclude_geo = None
            if tool == "Line":
                try:
                    from_pt = create.get("current_pt")
                except Exception:
                    from_pt = None
                try:
                    segs = create.get("segments") or []
                    if segs:
                        exclude_geo = segs[-1].get("geo")
                except Exception:
                    exclude_geo = None
            else:
                try:
                    pts = create.get("pts") or []
                    if pts:
                        from_pt = pts[0]
                except Exception:
                    from_pt = None
            return from_pt, exclude_geo


        def _query_snap(self, sk, pt):
            """(snapped_point, candidate_or_None) for a cursor/click
            point in the active create tool — the shared query for
            the click path and the hover path. Snap off (the palette
            Snap row) means no snapping."""
            try:
                raw = App.Vector(pt)
            except Exception:
                return None, None
            try:
                if not snap_checkbox_state():
                    return raw, None
            except Exception:
                pass
            from_pt, exclude_geo = self._create_anchor()
            try:
                tol = self._snap_tol_mm(sk)
            except Exception:
                tol = SNAP_TOL_MM
            try:
                grid_size = self._snap_grid_size(sk)
            except Exception:
                grid_size = None
            try:
                return snap_create_point(
                    sk, raw, from_pt=from_pt, exclude_geo=exclude_geo,
                    tolerance=tol, grid_size=grid_size,
                    grid_tolerance=tol)
            except Exception:
                return raw, None

        def _snap_create_point(self, sk, pt):
            """The click-path snap: (snapped_point, candidate)."""
            return self._query_snap(sk, pt)

        def _apply_pending_snap_inferences(self, sk):
            """Apply the inference for every pending snap whose point
            now matches a newly placed geometry point.

            A pending snap is {"point", "snap", "geo_count"} — the
            geometry count when the click was recorded. Only geometry
            added since then is scanned (scanning older geometry
            would match the snap TARGET itself). The match is the
            first new geometry with a start/end/centre point within
            0.5 mm of the snap point. The inference runs inside the
            tool's open transaction when one is open (the Line chain
            — one undo step for chain + inference) and in its own
            "Modern Snap" transaction otherwise: a constraint added
            with no open transaction is NOT undoable (probed
            2026-12-07). A failed inference (redundant, or the new
            geometry cannot take it — e.g. a Tangent on a Point) is
            reported in the prompt and dropped; the geometry stays.
            Unmatched snaps stay pending for a later placement click.
            """
            if self._create is None:
                return
            pending = self._create.get("pending_snaps") or []
            if not pending:
                return
            try:
                n_geo = len(sk.Geometry)
            except Exception:
                return
            remaining = []
            for entry in pending:
                try:
                    snap = entry["snap"]
                    point = App.Vector(entry["point"])
                    since = int(entry.get("geo_count") or 0)
                except Exception:
                    continue
                match = None
                for gid in range(since, n_geo):
                    try:
                        gtype = _s7_geo_type(sk, gid)
                    except Exception:
                        continue
                    positions = (1, 2)
                    if gtype in _S7_CENTER_TYPES:
                        positions = (1, 2, 3)
                    for pos in positions:
                        try:
                            p = App.Vector(sk.getPoint(gid, pos))
                        except Exception:
                            continue
                        if (p.sub(point)).Length <= 0.5:
                            match = (gid, pos)
                            break
                    if match is not None:
                        break
                if match is None:
                    remaining.append(entry)
                    continue
                gid, pos = match
                own_txn = bool(self._create.get("txn_open"))
                try:
                    if not own_txn:
                        sk.Document.openTransaction("Modern Snap")
                except Exception:
                    pass
                try:
                    res = apply_snap_inference(
                        sk, snap, gid, pos,
                        is_suppressed=self._snap_rule_suppressed)
                except Exception as exc:
                    try:
                        if not own_txn:
                            sk.Document.abortTransaction()
                    except Exception:
                        pass
                    # The geometry stays (it landed on the snap
                    # point); the constraint could not be added.
                    # Reported on the console — the prompt is owned
                    # by the tick's hover-suggest, which would
                    # overwrite a prompt note within 100 ms anyway.
                    # S8b's assumption log is the feedback channel
                    # for inferences.
                    App.Console.PrintMessage(
                        "Modern Snap: %s could not be constrained "
                        "(%s)\n"
                        % (_s8_snap_target_text(sk, snap), exc))
                    continue
                try:
                    if not own_txn:
                        sk.Document.commitTransaction()
                except Exception:
                    pass
                try:
                    App.Console.PrintMessage(
                        "Modern Snap: %s\n" % res.get("note", ""))
                except Exception:
                    pass
                try:
                    # S8b: a suppressed inference adds no
                    # constraint and makes no log entry (the rule
                    # itself shows in the log's suppressed
                    # section); a snap with no inference (grid)
                    # likewise has nothing to log, undo, or
                    # decline. Only a constraint-bearing inference
                    # becomes an assumption entry.
                    if res.get("suppressed") or not res.get("applied"):
                        continue
                    self._action_seq += 1
                    res["id"] = self._action_seq
                    res["status"] = "active"
                    self._inferred_actions.append(res)
                except Exception:
                    pass
            self._create["pending_snaps"] = remaining
            try:
                self._refresh_assumption_log()
            except Exception:
                pass

        def _on_create_click(self, px, py):
            sk = self.session_sketch()
            if sk is None or self._create is None:
                return
            # S13: Project — the stock external handler owns the
            # picks (selection gate + addExternal). The clone never
            # touches these clicks: no double-click fallback, no
            # snap, no dispatch. Esc / right-click end the tool
            # (see the eventFilter).
            if self._create.get("tool") == "Project":
                return
            now = time.time()
            # Double-click fallback (the Qt DblClick event is the
            # primary path — see eventFilter — this covers it arriving
            # out of order): a second click within 350 ms and 5 px of
            # the previous one is the second half of a double-click,
            # not a new point. For the Line chain it ends the chain;
            # for the other tools it is swallowed (one gesture = one
            # point). S8: not while tangent-line mode is armed — the
            # escape hatch IS a second click on the same spot, and
            # ending the tool there would eat it.
            if (self._last_click_pos is not None
                    and self._create.get("tangent_geo") is None
                    and (now - self._last_click_time) <= 0.35
                    and (px - self._last_click_pos[0]) ** 2
                    + (py - self._last_click_pos[1]) ** 2
                    <= self._CLICK_TOL_SQ):
                if self._create.get("tool") == "Line":
                    self._end_create_tool()
                elif self._create.get("tool") == "Spline":
                    # S6: the second half of a double-click finishes
                    # the spline (the Qt DblClick event is the primary
                    # path — this covers it arriving out of order).
                    self._finish_spline()
                self._last_click_time = 0.0
                self._last_click_pos = None
                return
            self._last_click_time = now
            self._last_click_pos = (px, py)
            pt = self._create_click_point(px, py)
            if pt is None:
                return
            tool = self._create["tool"]
            # S10: modify tools act on existing geometry — the click
            # point is a pick location on an edge, not a new point,
            # so no S8 snap applies (snapping would move the pick
            # off the edge, e.g. onto an endpoint). S11: Offset /
            # Fillet / Chamfer are modify tools too. S12: Mirror /
            # Patterns / Move / Scale / Copy are modify tools too —
            # except the CircPattern centre and the Scale base point,
            # which ARE new points: those two phases snap the point
            # value inside their own click handlers (via
            # _snap_create_point), without recording a pending
            # inference — the centre/base is not geometry, so there
            # is nothing to constrain.
            snap = None
            if tool not in ("Trim", "Extend", "Break", "Offset",
                            "Fillet", "Chamfer", "Mirror",
                            "RectPattern", "CircPattern", "Move",
                            "Scale", "Copy"):
                try:
                    pt, snap = self._snap_create_point(sk, pt)
                except Exception:
                    snap = None
            if pt is None:
                return
            # S8: record the pending snap — the inference (the
            # constraint the snap implies) is applied after the
            # handler places geometry, against the new geometry
            # point that lands on the snap point.
            try:
                self._create["snap"] = snap
                if snap is not None:
                    try:
                        geo_count = len(sk.Geometry)
                    except Exception:
                        geo_count = 0
                    self._create.setdefault("pending_snaps", []).append(
                        {"point": App.Vector(pt), "snap": snap,
                         "geo_count": geo_count})
            except Exception:
                pass
            # S14 (N1): the construction marking counts geometry
            # added by this click — capture the count and the toggle
            # before the dispatch (the tool may end during it).
            before_count = 0
            was_construction = False
            try:
                before_count = len(sk.Geometry)
                was_construction = bool(self._construction_mode)
            except Exception:
                pass
            try:
                if tool == "Line":
                    self._create_line_click(sk, pt)
                elif tool == "Rectangle":
                    self._create_rect_click(sk, pt)
                elif tool == "Point":
                    self._create_point_click(sk, pt)
                elif tool == "MidpointLine":
                    self._create_midline_click(sk, pt)
                elif tool == "Circle":
                    self._create_circle_click(sk, pt)
                elif tool == "Arc":
                    self._create_arc_click(sk, pt)
                elif tool == "Ellipse":
                    self._create_ellipse_click(sk, pt)
                elif tool == "Slot":
                    self._create_slot_click(sk, pt)
                elif tool == "Polygon":
                    self._create_polygon_click(sk, pt)
                elif tool == "Text":
                    self._create_text_click(sk, pt)
                elif tool == "Spline":
                    self._create_spline_click(sk, pt)
                elif tool == "Centreline":
                    self._create_centreline_click(sk, pt)
                elif tool == "Trim":
                    self._create_trim_click(sk, pt)
                elif tool == "Extend":
                    self._create_extend_click(sk, pt)
                elif tool == "Break":
                    self._create_break_click(sk, pt)
                elif tool == "Offset":
                    self._create_offset_click(sk, pt)
                elif tool == "Fillet":
                    self._create_fillet_click(sk, pt)
                elif tool == "Chamfer":
                    self._create_chamfer_click(sk, pt)
                elif tool == "Mirror":
                    self._create_mirror_click(sk, pt)
                elif tool == "RectPattern":
                    self._create_rectpattern_click(sk, pt)
                elif tool == "CircPattern":
                    self._create_circpattern_click(sk, pt)
                elif tool == "Move":
                    self._create_move_click(sk, pt)
                elif tool == "Scale":
                    self._create_scale_click(sk, pt)
                elif tool == "Copy":
                    self._create_copy_click(sk, pt)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern %s: click failed (%s)\n" % (tool, exc))
            # S8: apply the inference for any pending snap whose point
            # now matches a newly placed geometry point.
            try:
                self._apply_pending_snap_inferences(sk)
            except Exception:
                pass
            # S14 (N1): construction mode — mark what this click
            # added (create tools only; the count does not move for
            # a spline rebuild, which marks at its own call site).
            try:
                if tool in _S14_CREATE_TOOLS and was_construction:
                    self._mark_new_construction(sk, before_count,
                                                force=True)
            except Exception:
                pass
            try:
                self._create["snap"] = None
            except Exception:
                pass

        def _on_create_drag(self, px, py, down_pos):
            """A drag while a create tool is active. Only the Line
            chain has a drag gesture: a drag starting on the chain end
            is a tangent arc to the release point. Every other drag
            belongs to stock (rubber-band / geometry move) and is
            ignored here.
            """
            if self._create is None \
                    or self._create.get("tool") != "Line":
                return
            segments = self._create.get("segments") or []
            if not segments:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            down_pt = self._down_sketch_pt
            if down_pt is None:
                try:
                    vp = _viewport_size()
                    view = Gui.ActiveDocument.ActiveView
                    ray = camera_ray(view, down_pos[0], down_pos[1],
                                     vp[0], vp[1])
                    if ray is not None:
                        down_pt = _sketch_plane_hit(sk, ray[0], ray[1])
                except Exception:
                    down_pt = None
            if down_pt is None:
                return
            tail = segments[-1]
            chain_end = App.Vector(tail["end"])
            if (down_pt.sub(chain_end)).Length > 2.0:
                return  # the drag did not start on the chain end
            up_pt = self._create_click_point(px, py)
            if up_pt is None:
                return
            if (up_pt.sub(chain_end)).Length < 1e-9:
                return
            # The stock drag-move has moved the tail endpoint by now
            # (probed 2026-12-07: 35.7 mm on a 30 mm drag): restore
            # it (delete + re-add — setGeometry/movePoint do not exist
            # in this build) and place the arc from the RECORDED chain
            # end, inside the chain's open transaction.
            try:
                new_geo = restore_chain_tail(sk, tail)
                if new_geo is None:
                    raise RuntimeError("tail restore failed")
                tail = dict(tail)
                tail["geo"] = new_geo
                segments[-1] = tail
                arc = add_tangent_arc(sk, new_geo, up_pt)
                if arc is None:
                    # Degenerate: the drag stayed on the tangent line.
                    # The chain is restored; nothing is added.
                    self._set_create_prompt(
                        "Drag off the line direction for a tangent arc.")
                else:
                    segments.append(arc)
                    self._create["current_pt"] = App.Vector(arc["end"])
                # S14 (N1): the restore is a delete + re-add, so a
                # construction tail comes back regular — re-mark it,
                # and the new arc too. The count does not move for
                # the restore, so the click path's marking cannot see
                # it; the records are in hand here.
                if self._construction_mode:
                    try:
                        if not sk.getConstruction(new_geo):
                            sk.setConstruction(new_geo, True)
                    except Exception:
                        pass
                    if arc is not None:
                        try:
                            arc_geo = arc.get("geo")
                            if arc_geo is not None \
                                    and not sk.getConstruction(arc_geo):
                                sk.setConstruction(arc_geo, True)
                        except Exception:
                            pass
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Line: tangent arc failed (%s)\n" % exc)
            self._refresh_create_box(sk, up_pt)

        def _place_rectangle(self, sk, corners, snap, center_point=False):
            """One rectangle, one undo step. Returns the
            add_rectangle output or None."""
            try:
                sk.Document.openTransaction("Modern Rectangle")
            except Exception:
                pass
            out = None
            try:
                out = add_rectangle(sk, corners, snap=snap,
                                    center_point=center_point)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Rectangle: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            return out

        def _create_tangent_line_click(self, sk, pt):
            """The tangent-mode direction click (I3). The Line tool
            is in tangent mode (a circle/arc rim was clicked first);
            ``pt`` is the direction point. Returns True when the click
            was consumed (tangent line placed, or the mode ended with
            a prompt); False only for the escape hatch — the click
            landed on the same spot again, so the caller falls through
            to a plain line start on the circle."""
            create = self._create
            geo = create.get("tangent_geo")
            near = create.get("tangent_near")
            if geo is None or near is None:
                create["tangent_geo"] = None
                create["tangent_near"] = None
                return True
            try:
                d = App.Vector(pt)
                n = App.Vector(near)
            except Exception:
                return True
            if (d.sub(n)).Length <= 2.0:
                # Escape hatch: plain line start on the circle rim.
                create["tangent_geo"] = None
                create["tangent_near"] = None
                return False
            try:
                g = sk.Geometry[geo]
                center = App.Vector(g.Center)
                radius = float(g.Radius)
            except Exception:
                create["tangent_geo"] = None
                create["tangent_near"] = None
                self._set_create_prompt(
                    "The tangent circle is gone — pick a circle "
                    "again.")
                return True
            cands = tangent_points_from_point(center, radius, d)
            if not cands:
                self._set_create_prompt(
                    "That point is inside the circle — click a "
                    "direction point outside it.")
                return True
            tpoint = min(cands, key=lambda p: (p.sub(n)).Length)
            if not create.get("txn_open"):
                try:
                    sk.Document.openTransaction("Modern Line")
                    create["txn_open"] = True
                except Exception:
                    pass
            rec = add_chain_segment(sk, tpoint, d)
            if rec is None:
                self._set_create_prompt(
                    "That direction makes a zero-length line — click "
                    "another direction point.")
                return True
            create["segments"].append(rec)
            create["current_pt"] = App.Vector(rec["end"])
            create["first_pt"] = App.Vector(tpoint)
            # The Tangent constraint between the line and the circle.
            # The line is geometrically tangent by construction, so
            # if the constraint cannot be added the line stays and
            # the prompt says so. S8b: a suppressed snap-tangent
            # adds no constraint and makes no log entry.
            tidx = None
            try:
                if self._snap_rule_suppressed("snap-tangent"):
                    note = ("Tangent line placed (Tangent constraint "
                            "suppressed — see Assumptions)")
                else:
                    tidx = sk.addConstraint(Sketcher.Constraint(
                        "Tangent", rec["geo"], geo))
                    sk.solve()
                    note = "Tangent line placed"
            except Exception as exc:
                tidx = None
                note = ("Tangent line placed (Tangent constraint "
                        "could not be added: %s)" % exc)
            if tidx is not None and tidx >= 0:
                try:
                    self._action_seq += 1
                    self._inferred_actions.append(
                        {"id": self._action_seq,
                         "status": "active",
                         "snap_rule": "snap-tangent", "kind": "tangent",
                         "applied": [{"rule": "infer-tangent",
                                      "key": "tangent",
                                      "indices": [tidx],
                                      "signatures": [_constraint_signature(
                                          sk.Constraints[tidx])],
                                      "note": note}],
                         "note": note})
                except Exception:
                    pass
                try:
                    self._refresh_assumption_log()
                except Exception:
                    pass
            create["tangent_geo"] = None
            create["tangent_near"] = None
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(
                "%s — continue drawing, or Esc to end." % note)
            return True

        def _create_line_click(self, sk, pt):
            create = self._create
            segments = create["segments"]
            if create.get("current_pt") is None:
                # S8 tangent-line mode, second click (I3): the
                # direction point. True = consumed; False = the
                # escape hatch (same spot again) — fall through to
                # a plain line start.
                escaped = False
                if create.get("tangent_geo") is not None:
                    if self._create_tangent_line_click(sk, pt):
                        return
                    escaped = True
                # S8 tangent-line mode, first click (I3): a click on
                # a circle/arc rim (an on-curve snap, no higher snap
                # winning) arms tangent mode instead of starting a
                # plain line. The pending on-curve snap for this
                # click is dropped: the line starts at the tangent
                # point, not the clicked rim point.
                snap = create.pop("snap", None)
                if not escaped and snap is not None \
                        and snap.get("kind") == "oncurve":
                    geo = (snap.get("refs") or {}).get("geo")
                    try:
                        gtype = _s7_geo_type(sk, geo) \
                            if geo is not None else None
                    except Exception:
                        gtype = None
                    if gtype in _S7_CENTER_TYPES:
                        create["tangent_geo"] = geo
                        create["tangent_near"] = App.Vector(pt)
                        try:
                            pending = create.get("pending_snaps") or []
                            create["pending_snaps"] = [
                                e for e in pending
                                if e.get("snap") is not snap]
                        except Exception:
                            pass
                        self._refresh_create_box(sk, pt)
                        self._set_create_prompt(
                            "Tangent line — click the direction for "
                            "the line (or click the same spot again "
                            "for a plain line start).")
                        return
                # Snap at record time (not placement): the box's live
                # values and any typed commit are then measured from
                # the snapped start, and add_chain_segment's own snap
                # is a no-op.
                create["current_pt"] = snap_to_origin(pt)
                create["first_pt"] = App.Vector(create["current_pt"])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            start = create["current_pt"]
            prev_geo = segments[-1]["geo"] if segments else None
            if not segments and not create.get("txn_open"):
                try:
                    sk.Document.openTransaction("Modern Line")
                    create["txn_open"] = True
                except Exception:
                    pass
            rec = add_chain_segment(sk, start, pt, prev_geo=prev_geo)
            if rec is None:
                return  # zero-length: stay in the tool, no geometry
            segments.append(rec)
            create["current_pt"] = App.Vector(rec["end"])
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_rect_click(self, sk, pt):
            create = self._create
            variant = create.get("variant", "2-point")
            pts = create["pts"]
            if variant == "2-point":
                if not pts:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                p1 = snap_to_origin(pts[0])
                snap = "corner0" if p1.Length < 1e-12 else None
                corners = rect_corners_2point(p1, pt)
                if corners is None:
                    return
                self._place_rectangle(sk, corners, snap)
                create["pts"] = []
                create["phase"] = 0
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if variant == "3-point":
                if len(pts) == 0:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                if len(pts) == 1:
                    if (pt.sub(pts[0])).Length < 1e-9:
                        return  # degenerate width edge: stay
                    create["pts"].append(App.Vector(pt))
                    create["phase"] = 1
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                p1 = snap_to_origin(pts[0])
                snap = "corner0" if p1.Length < 1e-12 else None
                corners = rect_corners_3point(p1, pts[1], pt)
                if corners is None:
                    self._set_create_prompt(
                        "The third point must be off the width edge — "
                        "pick a height point.")
                    return
                self._place_rectangle(sk, corners, snap)
                create["pts"] = []
                create["phase"] = 0
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            # Center variant.
            if not pts:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            c = snap_to_origin(pts[0])
            snap = "center" if c.Length < 1e-12 else None
            corners = rect_corners_center(c, pt)
            if corners is None:
                return
            # The Center variant always gets its construction centre
            # point + Symmetric; the origin Coincident only when the
            # centre is origin-snapped (snap="center").
            self._place_rectangle(sk, corners, snap, center_point=True)
            create["pts"] = []
            create["phase"] = 0
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_point_click(self, sk, pt):
            try:
                sk.Document.openTransaction("Modern Point")
            except Exception:
                pass
            try:
                add_point(sk, pt)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Point: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())

        def _create_centreline_click(self, sk, pt):
            """S14 (N2): centreline — a construction line, click-click.
            No stock centreline command exists (probed 2026-12-08:
            no Sketcher_CreateCentreLine; only slot centrelines as
            construction geometry), so the clone builds it from the
            Line tool's patterns: snap applies (the generic dispatch
            already snapped the point), the live box shows the length,
            the line is always construction, and the tool stays active
            for the next centreline — Esc to exit. Returns the new
            geo id or None."""
            create = self._create
            pts = create.get("pts") or []
            if not pts:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return None
            p1 = App.Vector(pts[0])
            if (App.Vector(pt).sub(p1)).Length < 1e-9:
                return None  # degenerate: stay in the tool
            try:
                sk.Document.openTransaction("Modern Centreline")
            except Exception:
                pass
            geo = None
            try:
                geo = sk.addGeometry(
                    Part.LineSegment(App.Vector(p1), App.Vector(pt)),
                    True)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Centreline: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["pts"] = []
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())
            return geo

        # -- S10 modify tools: Trim / Extend / Break -----------------
        # One undo step per click (one per drag for Trim — see
        # _on_trim_drag_move). The tools stay active until Esc or a
        # tool switch, like the create tools.
        def _trim_one(self, sk, geo_id, pt):
            """Trim geo_id at pt inside the caller's transaction.
            Returns (True, projected_point) or (False, reason)."""
            try:
                return trim_edge(sk, geo_id, pt)
            except ValueError as exc:
                return False, str(exc)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                return False, "trim failed (%s)" % exc

        def _create_trim_click(self, sk, pt):
            pick = nearest_geo_ref(sk, pt, tolerance=S10_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click an edge to trim it, or hold and drag "
                    "across edges.")
                return
            try:
                sk.Document.openTransaction("Modern Trim")
            except Exception:
                pass
            ok, info = self._trim_one(sk, pick[0], pt)
            if ok:
                try:
                    sk.Document.commitTransaction()
                except Exception:
                    pass
                self._set_create_prompt(self._create_prompt_text())
            else:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Trim: %s" % info)

        def _create_extend_click(self, sk, pt):
            pick = nearest_geo_ref(sk, pt, tolerance=S10_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click an edge near the end to extend it to the "
                    "next geometry.")
                return
            geo_id = pick[0]
            end = _s10_nearest_end(sk, geo_id, pt)
            if end is None:
                self._set_create_prompt(
                    "Extend works on lines and arcs.")
                return
            end_pos, _dist = end
            try:
                sk.Document.openTransaction("Modern Extend")
            except Exception:
                pass
            try:
                ok, info = extend_edge(sk, geo_id, end_pos)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                ok, info = False, "extend failed (%s)" % exc
            if ok:
                try:
                    sk.Document.commitTransaction()
                except Exception:
                    pass
                self._set_create_prompt(self._create_prompt_text())
            else:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Extend: %s" % info)

        def _create_break_click(self, sk, pt):
            pick = nearest_geo_ref(sk, pt, tolerance=S10_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click a point on an edge to split it there.")
                return
            try:
                sk.Document.openTransaction("Modern Break")
            except Exception:
                pass
            try:
                ok, info = break_edge(sk, pick[0], pt)
            except ValueError as exc:
                ok, info = False, str(exc)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                ok, info = False, "break failed (%s)" % exc
            if ok:
                try:
                    sk.Document.commitTransaction()
                except Exception:
                    pass
                self._set_create_prompt(self._create_prompt_text())
            else:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Break: %s" % info)

        # -- S11: Offset / Sketch Fillet / Sketch Chamfer -----------------
        # Click 1 arms (Offset: the chain under the click;
        # Fillet/Chamfer: the corner under the click) and the box
        # shows the live value — the drag manipulator is the box
        # itself, fed by the tick from the live cursor. Click 2
        # commits at the cursor's live value; Enter commits the
        # typed value (or the live value at the current cursor);
        # Esc disarms first (the eventFilter hooks _disarm_s11
        # before _end_create_tool), Esc again exits the tool. The
        # tool stays active after a commit for the next pick.
        # No live geometry preview in v1 — the box's live distance
        # is the drag manipulator (a follow-up in the results doc).
        # The S2 Dimension tool's click-to-place pattern is the
        # model; the S10 modify-tool click path (one transaction
        # per click, prompt reporting) is the transaction model.

        def _disarm_s11(self):
            """Esc first press while an S11 tool is armed: drop the
            armed chain/corner, hide the box, restore the pick
            prompt. True when it disarmed (the event is consumed);
            False otherwise (the caller ends the tool)."""
            create = getattr(self, "_create", None)
            if create is None \
                    or create.get("tool") not in ("Offset", "Fillet",
                                                  "Chamfer"):
                return False
            if not create.get("armed"):
                return False
            create["armed"] = False
            create["chain"] = None
            create["corner"] = None
            create["live"] = None
            try:
                box = self._box_widget()
                if box is not None:
                    box.hide_box()
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())
            return True

        def _corner_live_value(self, sk, corner, cursor_pt):
            """Live radius (Fillet) or distance (Chamfer) for the
            cursor, clamped to the corner's valid range. Fillet:
            radius = dist(cursor, corner) * tan(angle/2);
            Chamfer: distance = dist(cursor, corner). Within 1 mm
            of the corner the stored default holds (no zero)."""
            try:
                tool = self._create["tool"]
                c = App.Vector(corner["corner"])
                dist = (App.Vector(cursor_pt).sub(c)).Length
                if dist <= 1.0:
                    return self._create.get("live")
                if tool == "Chamfer":
                    geom = _s11_corner_geometry(sk, corner)
                    if geom is None:
                        return None
                    _angle, l1, l2 = geom
                    return max(S11_OFFSET_MIN_MM,
                               min(dist, min(l1, l2) - 0.01))
                geom = _s11_corner_geometry(sk, corner)
                if geom is None:
                    return None
                angle, l1, l2 = geom
                t_max = min(l1, l2) - 0.01
                if t_max <= 0:
                    return None
                return max(S11_OFFSET_MIN_MM,
                           min(dist * _math.tan(angle / 2.0),
                               t_max * _math.tan(angle / 2.0)))
            except Exception:
                return None

        def _s11_moved_since_arm(self):
            """True once the mouse has moved since the current S11
            arm. The recorded Qt position is compared with the one
            stored at arm time (both None counts as unmoved). Once
            moved it stays moved until the next arm."""
            create = getattr(self, "_create", None)
            if create is None:
                return False
            if create.get("moved"):
                return True
            try:
                arm = create.get("arm_qt")
                cur = self._last_mouse_qt
                if arm is None and cur is None:
                    return False
                if arm is None or cur is None:
                    moved = True
                else:
                    moved = (int(arm.x()) != int(cur.x())
                             or int(arm.y()) != int(cur.y()))
            except Exception:
                moved = False
            if moved:
                create["moved"] = True
            return moved

        def _create_offset_click(self, sk, pt):
            create = self._create
            if create.get("armed"):
                self._commit_offset(sk, pt)
                return
            pick = nearest_geo_ref(sk, pt, tolerance=S10_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click an edge of the chain to offset.")
                return
            chain, reason = chain_walk(sk, pick[0])
            if chain is None:
                self._set_create_prompt("Offset: %s" % reason)
                return
            create["chain"] = chain
            create["armed"] = True
            # The arm click is ON the chain, so the distance from
            # it is ~0 — the default is 5.0 until the cursor moves
            # away (the same <= 1 mm rule _create_fields uses).
            live = offset_distance_to_chain(sk, chain, pt)
            create["live"] = live if live is not None and live > 1.0 \
                else 5.0
            # S11 live-value gating (probed 2026-12-07): the tick
            # recomputes the live value from the cursor on every
            # poll — but a click never records _last_mouse_qt, so
            # right after arming the tick would read the stale live
            # cursor (its Xvfb default position, ~114 mm from the
            # chain here) and overwrite the default. Record the
            # mouse position at arm time; _create_fields only
            # follows the cursor once it has moved since arming.
            create["arm_qt"] = self._last_mouse_qt
            create["moved"] = False
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_fillet_click(self, sk, pt):
            self._create_corner_click(sk, pt, "Fillet")

        def _create_chamfer_click(self, sk, pt):
            self._create_corner_click(sk, pt, "Chamfer")

        def _create_corner_click(self, sk, pt, tool):
            create = self._create
            if create.get("armed"):
                self._commit_corner(sk, pt)
                return
            corner, reason = find_corner(sk, pt)
            if corner is None:
                self._set_create_prompt("%s: %s" % (tool, reason))
                return
            geom = _s11_corner_geometry(sk, corner)
            if geom is None:
                self._set_create_prompt(
                    "%s: the lines do not form a %sable corner."
                    % (tool, tool.lower()))
                return
            create["corner"] = corner
            create["armed"] = True
            angle, l1, l2 = geom
            # Default = min(5.0, 0.5 * max radius/distance) — or
            # 0.5 * max when the corner is tiny.
            if tool == "Fillet":
                default = min(5.0, 0.5 * (min(l1, l2) - 0.01)
                              * _math.tan(angle / 2.0))
            else:
                default = min(5.0, 0.5 * (min(l1, l2) - 0.01))
            create["live"] = max(S11_OFFSET_MIN_MM, default)
            # S11 live-value gating — see _create_offset_click:
            # the live value only follows the cursor once the
            # mouse has moved since arming.
            create["arm_qt"] = self._last_mouse_qt
            create["moved"] = False
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _commit_offset(self, sk, cursor_pt):
            """Click 2 / Enter for Offset: commit at the typed value
            when one was typed, else the live distance at the
            cursor. The side point is the cursor — the offset goes
            to the side the cursor is on."""
            create = self._create
            chain = create.get("chain")
            if chain is None:
                create["armed"] = False
                self._set_create_prompt(self._create_prompt_text())
                return
            live = create.get("live")
            if live is None:
                live = offset_distance_to_chain(sk, chain, cursor_pt)
            if live is None or live <= S11_OFFSET_MIN_MM:
                self._set_create_prompt(
                    "Offset: move the mouse away from the chain, "
                    "or type a distance.")
                return
            try:
                sk.Document.openTransaction("Modern Offset")
            except Exception:
                pass
            try:
                ok, info = offset_chain(sk, chain, live, cursor_pt)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                ok, info = False, "offset failed (%s)" % exc
            if ok:
                try:
                    sk.Document.commitTransaction()
                except Exception:
                    pass
                create["armed"] = False
                create["chain"] = None
                create["live"] = None
                self._set_create_prompt(self._create_prompt_text())
            else:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Offset: %s" % info)

        def _commit_corner(self, sk, cursor_pt):
            """Click 2 / Enter for Fillet and Chamfer: commit at the
            typed value when one was typed, else the live value at
            the cursor."""
            create = self._create
            tool = create["tool"]
            corner = create.get("corner")
            if corner is None:
                create["armed"] = False
                self._set_create_prompt(self._create_prompt_text())
                return
            live = create.get("live")
            if live is None:
                live = self._corner_live_value(sk, corner, cursor_pt)
            if live is None or live <= 0:
                self._set_create_prompt(
                    "%s: move the mouse away from the corner, "
                    "or type a value." % tool)
                return
            try:
                sk.Document.openTransaction("Modern %s" % tool)
            except Exception:
                pass
            try:
                if tool == "Fillet":
                    ok, info = fillet_corner(sk, corner, live)
                else:
                    ok, info = chamfer_corner(sk, corner, live)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                ok, info = False, "%s failed (%s)" % (tool.lower(),
                                                      exc)
            if ok:
                try:
                    sk.Document.commitTransaction()
                except Exception:
                    pass
                create["armed"] = False
                create["corner"] = None
                create["live"] = None
                self._set_create_prompt(self._create_prompt_text())
            else:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("%s: %s" % (tool, info))

        # -- S12: Mirror, Patterns, Move, Scale, Copy -----------------
        # Selection model (shared by Mirror / RectPattern /
        # CircPattern / Scale / Copy): clicks toggle geometry in
        # create["selection"]; Enter commits; Esc ends the tool.
        # Mirror picks its line first, CircPattern its centre,
        # Scale its base point. Move is drag-first (DOWN arms the
        # drag, UP commits) with click-to-select for typed moves;
        # Copy toggles a selection and drags it to place the copy.
        # The S10 modify-tool click path (one transaction per
        # commit, prompt reporting) is the transaction model; the
        # S11 arm + live-value pattern is the box model.

        def _s12_toggle_selection(self, sk, pt):
            """Toggle the geometry under pt in the selection.
            Returns the geo id toggled, or None on an empty click.
            The first selection click sets the drag anchor (the
            RectPattern spacing origin) and the arm position for
            the live-value gating; for Scale it also sets the
            reference distance the live factor divides by (once a
            base point exists, and only from a pick away from it).
            """
            create = self._create
            pick = nearest_geo_ref(sk, pt, tolerance=S12_PICK_TOL_MM)
            if pick is None:
                return None
            gid = pick[0]
            sel = create.setdefault("selection", [])
            if gid in sel:
                sel.remove(gid)
            else:
                sel.append(gid)
                if create.get("anchor") is None:
                    create["anchor"] = App.Vector(pt)
                    create["arm_qt"] = self._last_mouse_qt
                    create["moved"] = False
                base = create.get("base")
                if base is not None:
                    try:
                        d = (App.Vector(pt).sub(
                            App.Vector(base))).Length
                    except Exception:
                        d = None
                    ref = create.get("ref_dist")
                    if d is not None and d > 1e-9 \
                            and (ref is None or ref < 1e-9):
                        create["ref_dist"] = d
            return gid

        def _mirror_options_widget(self):
            """Feature Options for Mirror: the symmetry-constraints
            offer — a checkbox, default on (plan §S12)."""
            try:
                if QtWidgets is None:
                    return None
                w = QtWidgets.QWidget()
                layout = QtWidgets.QVBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                label = QtWidgets.QLabel(self._create_prompt_text(), w)
                label.setWordWrap(True)
                layout.addWidget(label)
                self._create_prompt_label = label
                box = QtWidgets.QCheckBox(
                    "Add Symmetric constraints", w)
                box.setObjectName("ModernMirrorSymmetry")
                box.setChecked(
                    (self._create or {}).get("symmetry", True))
                box.toggled.connect(self._on_mirror_symmetry_changed)
                layout.addWidget(box)
                return w
            except Exception:
                return None

        def _on_mirror_symmetry_changed(self, checked):
            try:
                if self._create is not None:
                    self._create["symmetry"] = bool(checked)
            except Exception:
                pass

        # -- S13 Project / Include geometry ------------------------------
        # The clone arms the mode and shows the options; the stock
        # DrawSketchHandlerExternal owns the picking (selection gate
        # + addExternal per selection change). The clone never
        # reimplements that pick loop: it has no Python access to
        # the selection gate, and in sketch edit the viewer has
        # selection disabled until a handler enables it
        # (ViewProviderSketch::purgeHandler restores
        # "sketch only selection mode").
        def _invoke_stock_project(self, mode):
            """Run the stock external-geometry command for ``mode``.

            "Projection" -> Sketcher_Projection,
            "Intersection" -> Sketcher_Intersection. Both activate
            DrawSketchHandlerExternal (the second with
            intersection=True). Re-running while a handler is
            active replaces it (ActivateHandler deactivates the
            old one first). Returns True when invoked.
            """
            cmd = ("Sketcher_Projection" if mode == "Projection"
                   else "Sketcher_Intersection")
            try:
                if Gui is None:
                    return False
                Gui.runCommand(cmd)
                return True
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Project: could not start %s (%s)\n"
                    % (cmd, exc))
                return False

        def _project_options_widget(self):
            """Feature Options for Project: mode radios + note."""
            try:
                if QtWidgets is None:
                    return None
                w = QtWidgets.QWidget()
                layout = QtWidgets.QVBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                label = QtWidgets.QLabel(self._create_prompt_text(), w)
                label.setWordWrap(True)
                layout.addWidget(label)
                self._create_prompt_label = label
                mode = (self._create or {}).get("project_mode",
                                               "Projection")
                for _key, _text in (
                        ("Projection", "External Projection"),
                        ("Intersection", "External Intersection")):
                    _rb = QtWidgets.QRadioButton(_text, w)
                    _rb.setObjectName("ModernProjectMode_%s" % _key)
                    _rb.setChecked(_key == mode)
                    _rb.toggled.connect(self._on_project_mode_toggled)
                    layout.addWidget(_rb)
                note = QtWidgets.QLabel(
                    "Projected geometry stays linked to its source "
                    "and is shown magenta — defining (usable as "
                    "profile geometry) by default.",
                    w)
                note.setWordWrap(True)
                layout.addWidget(note)
                return w
            except Exception:
                return None

        def _on_project_mode_toggled(self, checked):
            """A mode radio flipped: re-invoke the stock command
            for the newly checked mode. The unchecked radio's
            signal is ignored."""
            if not checked:
                return
            try:
                btn = self.sender()
                mode = btn.objectName().replace(
                    "ModernProjectMode_", "")
            except Exception:
                return
            self._on_project_mode_changed(mode)

        def _on_project_mode_changed(self, mode):
            """Switch the stock handler to ``mode``. No-op when
            Project is not the active tool or the mode is already
            current."""
            try:
                if self._create is None \
                        or self._create.get("tool") != "Project":
                    return
                if self._create.get("project_mode") == mode:
                    return
                self._create["project_mode"] = mode
                self._invoke_stock_project(mode)
                self._set_create_prompt(self._create_prompt_text())
            except Exception:
                pass

        def _create_mirror_click(self, sk, pt):
            create = self._create
            if create.get("mirror_line") is None:
                pick = nearest_geo_ref(sk, pt,
                                       tolerance=S12_PICK_TOL_MM)
                if pick is None:
                    self._set_create_prompt(
                        "Click a line to mirror about.")
                    return
                g = sk.Geometry[pick[0]]
                if g.TypeId != S12_MIRROR_REF:
                    self._set_create_prompt(
                        "Mirror needs a line — that is a %s."
                        % g.TypeId.replace("Part::Geom", ""))
                    return
                create["mirror_line"] = pick[0]
                self._set_create_prompt(self._create_prompt_text())
                return
            pick = nearest_geo_ref(sk, pt, tolerance=S12_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click geometry to mirror, or press Enter to "
                    "mirror the selection.")
                return
            if pick[0] == create["mirror_line"]:
                self._set_create_prompt(
                    "That is the mirror line — click geometry to "
                    "mirror.")
                return
            self._s12_toggle_selection(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _commit_mirror(self, sk):
            """Enter for Mirror: mirror the selection about the
            picked line in one transaction, with Symmetric
            constraints when the option is on."""
            create = self._create
            ref = create.get("mirror_line")
            sel = list(create.get("selection") or [])
            if ref is None:
                self._set_create_prompt(
                    "Click a line to mirror about first.")
                return
            if not sel:
                self._set_create_prompt(
                    "Click geometry to mirror first.")
                return
            try:
                sk.Document.openTransaction("Modern Mirror")
            except Exception:
                pass
            try:
                new_ids, err = mirror_geometries(sk, sel, ref)
            except Exception as exc:  # noqa: BLE001 - report
                new_ids, err = None, "mirror failed (%s)" % exc
            if new_ids is None:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Mirror: %s" % err)
                return
            added = 0
            warnings = []
            if create.get("symmetry", True):
                try:
                    added, warnings = add_symmetric_constraints(
                        sk, sel, new_ids, ref)
                except Exception as exc:  # noqa: BLE001 - report
                    warnings = ["symmetric constraints failed (%s)"
                                % exc]
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["selection"] = []
            msg = ("Mirrored %d geometr%s"
                   % (len(sel), "y" if len(sel) == 1 else "ies"))
            if added:
                msg += (" (+%d Symmetric constraints — constrain "
                        "the mirror line to anchor the mirror)"
                        % added)
            if warnings:
                msg += " (%s)" % "; ".join(warnings)
            self._set_create_prompt(msg)

        def _create_rectpattern_click(self, sk, pt):
            gid = self._s12_toggle_selection(sk, pt)
            if gid is None:
                self._set_create_prompt(
                    "Click geometry to pattern, or press Enter to "
                    "pattern the selection.")
                return
            self._set_create_prompt(self._create_prompt_text())

        def _rectpattern_live(self, sk, cursor_pt):
            """(spacing, unit_direction) for the cursor, or None.
            The spacing is the cursor's distance from the anchor
            (the first selection click); the direction is anchor
            -> cursor. Within 1 mm of the anchor the stored
            default holds (the S11 <= 1 mm rule)."""
            create = self._create
            anchor = create.get("anchor")
            if anchor is None or cursor_pt is None:
                return None
            try:
                vec = App.Vector(cursor_pt).sub(App.Vector(anchor))
            except Exception:
                return None
            if vec.Length <= 1.0:
                return None
            spacing = vec.Length
            direction = App.Vector(vec.x / spacing, vec.y / spacing,
                                   0)
            return spacing, direction

        def _commit_rectpattern(self, sk, cursor_pt, typed=None):
            """Enter for Rectangular Pattern: commit the selection
            as a parametric stock array. The column direction and
            spacing come from the drag (anchor -> cursor); typed
            values win. The row spacing is signed — a negative
            value flips the rows to the other side of the column
            direction (the stock perpendicular_scale rule)."""
            create = self._create
            sel = list(create.get("selection") or [])
            if not sel:
                self._set_create_prompt(
                    "Click geometry to pattern first.")
                return
            typed = dict(typed or {})
            try:
                columns = int(typed.get("columns")
                              or create.get("columns") or 2)
            except Exception:
                columns = 2
            try:
                rows = int(typed.get("rows")
                           or create.get("rows") or 1)
            except Exception:
                rows = 1
            live = self._rectpattern_live(sk, cursor_pt)
            spacing = None
            direction = None
            if live is not None:
                spacing, direction = live
                create["spacing"] = spacing
            try:
                if "spacing" in typed:
                    spacing = float(typed["spacing"])
            except Exception:
                pass
            if spacing is None:
                spacing = create.get("spacing") or 10.0
            row_spacing = None
            try:
                if "row_spacing" in typed:
                    row_spacing = float(typed["row_spacing"])
            except Exception:
                pass
            if row_spacing is None:
                row_spacing = create.get("row_spacing") or spacing
            if direction is None:
                # No cursor direction (typed-only commit with the
                # mouse off the canvas): +X, documented in the
                # results doc.
                direction = App.Vector(1, 0, 0)
            if spacing <= 0 or columns < 1 or rows < 1:
                self._set_create_prompt(
                    "Pattern: columns and rows must be at least 1, "
                    "spacing positive.")
                return
            try:
                vec = App.Vector(direction).multiply(spacing)
            except Exception:
                vec = App.Vector(direction.x * spacing,
                                 direction.y * spacing, 0)
            try:
                sk.Document.openTransaction("Modern RectPattern")
            except Exception:
                pass
            try:
                ok, info = rectangular_pattern(
                    sk, sel, vec, rows, columns,
                    perpendicular_scale=row_spacing / spacing,
                    clone=True, constrain_displacement=True)
            except Exception as exc:  # noqa: BLE001 - report
                ok, info = False, "pattern failed (%s)" % exc
            if not ok:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Pattern: %s" % info)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["selection"] = []
            create["anchor"] = None
            self._set_create_prompt(
                "Pattern: %d rows x %d columns (+%d geometries)"
                % (rows, columns, info.get("new_geos", 0)))

        def _create_circpattern_click(self, sk, pt):
            create = self._create
            if create.get("center") is None:
                # A new point — snap it (value only, no inference:
                # the centre is not geometry).
                try:
                    snapped, _snap = self._snap_create_point(sk, pt)
                    if snapped is not None:
                        pt = snapped
                except Exception:
                    pass
                create["center"] = App.Vector(pt)
                create["arm_qt"] = self._last_mouse_qt
                create["moved"] = False
                self._set_create_prompt(self._create_prompt_text())
                return
            gid = self._s12_toggle_selection(sk, pt)
            if gid is None:
                self._set_create_prompt(
                    "Click geometry to pattern, or press Enter to "
                    "pattern the selection.")
                return
            self._set_create_prompt(self._create_prompt_text())

        def _circpattern_live_angle(self, sk, cursor_pt):
            """Total spread in degrees for the cursor, or None. The
            sweep runs from the anchor direction (first selection
            click, from the centre) to the cursor direction; a
            sweep under 1 degree holds the stored default."""
            create = self._create
            center = create.get("center")
            anchor = create.get("anchor")
            if center is None or anchor is None \
                    or cursor_pt is None:
                return None
            try:
                a0 = App.Vector(anchor).sub(App.Vector(center))
                a1 = App.Vector(cursor_pt).sub(App.Vector(center))
            except Exception:
                return None
            if a0.Length <= 1.0 or a1.Length <= 1.0:
                return None
            try:
                t0 = _math.atan2(a0.y, a0.x)
                t1 = _math.atan2(a1.y, a1.x)
                sweep = _math.degrees(t1 - t0) % 360.0
            except Exception:
                return None
            if sweep < 1.0:
                return None
            return sweep

        def _commit_circpattern(self, sk, cursor_pt, typed=None):
            """Enter for Circular Pattern: commit the selection as
            computed copies. The count is NOT a live parameter
            (C-SK2) — the prompt says so."""
            create = self._create
            center = create.get("center")
            sel = list(create.get("selection") or [])
            if center is None:
                self._set_create_prompt(
                    "Click the centre first.")
                return
            if not sel:
                self._set_create_prompt(
                    "Click geometry to pattern first.")
                return
            typed = dict(typed or {})
            try:
                count = int(typed.get("count")
                            or create.get("count") or 4)
            except Exception:
                count = 4
            angle = None
            try:
                if "spread" in typed:
                    angle = float(typed["spread"])
            except Exception:
                pass
            if angle is None:
                angle = self._circpattern_live_angle(sk, cursor_pt)
            if angle is None:
                angle = create.get("angle") or 360.0
            try:
                sk.Document.openTransaction("Modern CircPattern")
            except Exception:
                pass
            try:
                new_ids, err = circular_pattern(sk, sel, center,
                                                angle, count)
            except Exception as exc:  # noqa: BLE001 - report
                new_ids, err = None, "pattern failed (%s)" % exc
            if new_ids is None:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Pattern: %s" % err)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["selection"] = []
            create["anchor"] = None
            self._set_create_prompt(
                "Circular pattern: %d copies (+%d geometries) — "
                "computed, not parametric (count is not a live "
                "parameter)" % (count, len(new_ids)))

        def _create_move_click(self, sk, pt):
            # Click-to-select for typed moves: one geometry.
            pick = nearest_geo_ref(sk, pt, tolerance=S12_PICK_TOL_MM)
            if pick is None:
                self._set_create_prompt(
                    "Click geometry to move — drag it, or type dX/"
                    "dY and press Enter.")
                return
            self._create["selection"] = [pick[0]]
            self._create["drag_delta"] = App.Vector(0, 0, 0)
            self._set_create_prompt(self._create_prompt_text())

        def _commit_move(self, sk, typed=None):
            """Enter for Move: move the selection by the typed
            (or live-drag) displacement."""
            create = self._create
            sel = list(create.get("selection") or [])
            if not sel:
                self._set_create_prompt(
                    "Click geometry to move first.")
                return
            typed = dict(typed or {})
            delta = create.get("drag_delta")
            dx = None
            dy = None
            try:
                if "dx" in typed:
                    dx = float(typed["dx"])
                if "dy" in typed:
                    dy = float(typed["dy"])
            except Exception:
                pass
            if dx is None and delta is not None:
                try:
                    dx = float(delta.x)
                except Exception:
                    dx = None
            if dy is None and delta is not None:
                try:
                    dy = float(delta.y)
                except Exception:
                    dy = None
            if dx is None:
                dx = 0.0
            if dy is None:
                dy = 0.0
            if abs(dx) < 1e-9 and abs(dy) < 1e-9:
                self._set_create_prompt(
                    "Move: type a displacement, or drag the "
                    "geometry.")
                return
            try:
                sk.Document.openTransaction("Modern Move")
            except Exception:
                pass
            try:
                ok, err = move_geometries(sk, sel,
                                          App.Vector(dx, dy, 0))
            except Exception as exc:  # noqa: BLE001 - report
                ok, err = False, "move failed (%s)" % exc
            if not ok:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Move: %s" % err)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["drag_delta"] = App.Vector(0, 0, 0)
            self._set_create_prompt(
                "Moved %d geometr%s by (%.2f, %.2f) mm"
                % (len(sel), "y" if len(sel) == 1 else "ies",
                   dx, dy))

        def _create_scale_click(self, sk, pt):
            create = self._create
            if create.get("base") is None:
                # A new point — snap it (value only, no inference:
                # the base point is not geometry).
                try:
                    snapped, _snap = self._snap_create_point(sk, pt)
                    if snapped is not None:
                        pt = snapped
                except Exception:
                    pass
                create["base"] = App.Vector(pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            gid = self._s12_toggle_selection(sk, pt)
            if gid is None:
                self._set_create_prompt(
                    "Click geometry to scale, or press Enter to "
                    "scale the selection.")
                return
            self._set_create_prompt(self._create_prompt_text())

        def _scale_live_factor(self, sk, cursor_pt):
            """Live scale factor for the cursor, or None. The
            factor is the cursor's distance from the base divided
            by the reference distance (base to first selection
            click). Within 1 mm of the base the stored default
            holds (the S11 <= 1 mm rule)."""
            create = self._create
            base = create.get("base")
            ref = create.get("ref_dist")
            if base is None or ref is None or ref <= 1e-9 \
                    or cursor_pt is None:
                return None
            try:
                d = (App.Vector(cursor_pt).sub(
                    App.Vector(base))).Length
            except Exception:
                return None
            if d <= 1.0:
                return None
            return d / ref

        def _commit_scale(self, sk, cursor_pt, typed=None):
            """Enter for Scale: replace the selection with scaled
            copies. Reports the constraints the delete dropped."""
            create = self._create
            base = create.get("base")
            sel = list(create.get("selection") or [])
            if base is None:
                self._set_create_prompt(
                    "Click the base point first.")
                return
            if not sel:
                self._set_create_prompt(
                    "Click geometry to scale first.")
                return
            typed = dict(typed or {})
            factor = None
            try:
                if "factor" in typed:
                    factor = float(typed["factor"])
            except Exception:
                pass
            if factor is None:
                factor = self._scale_live_factor(sk, cursor_pt)
            if factor is None:
                factor = create.get("live") or 2.0
            if factor <= 0:
                self._set_create_prompt(
                    "Scale: factor must be positive.")
                return
            try:
                sk.Document.openTransaction("Modern Scale")
            except Exception:
                pass
            try:
                new_ids, info = scale_geometries(sk, sel, base,
                                                 factor)
            except Exception as exc:  # noqa: BLE001 - report
                new_ids, info = None, "scale failed (%s)" % exc
            if new_ids is None:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Scale: %s" % info)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["selection"] = []
            create["anchor"] = None
            create["ref_dist"] = None
            self._set_create_prompt(
                "Scaled %d geometr%s by %.3f (dropped %d "
                "constraints, rejoined %d)"
                % (len(sel), "y" if len(sel) == 1 else "ies",
                   factor, info.get("dropped", 0),
                   info.get("rejoined", 0)))

        def _create_copy_click(self, sk, pt):
            gid = self._s12_toggle_selection(sk, pt)
            if gid is None:
                self._set_create_prompt(
                    "Click geometry to copy, or press Enter to "
                    "copy the selection.")
                return
            self._set_create_prompt(self._create_prompt_text())

        def _commit_copy(self, sk, typed=None, delta=None):
            """Enter for Copy: copy the selection by the typed (or
            live-drag) displacement. The selection is kept, so
            repeated copies from the same selection work."""
            create = self._create
            sel = list(create.get("selection") or [])
            if not sel:
                self._set_create_prompt(
                    "Click geometry to copy first.")
                return
            typed = dict(typed or {})
            if delta is None:
                dd = create.get("drag_delta")
                dx = None
                dy = None
                try:
                    if "dx" in typed:
                        dx = float(typed["dx"])
                    if "dy" in typed:
                        dy = float(typed["dy"])
                except Exception:
                    pass
                if dx is None and dd is not None:
                    try:
                        dx = float(dd.x)
                    except Exception:
                        dx = None
                if dy is None and dd is not None:
                    try:
                        dy = float(dd.y)
                    except Exception:
                        dy = None
                if dx is None:
                    dx = 0.0
                if dy is None:
                    dy = 0.0
                delta = App.Vector(dx, dy, 0)
            try:
                dlen = App.Vector(delta).Length
            except Exception:
                dlen = 0.0
            if dlen < 1e-9:
                self._set_create_prompt(
                    "Copy: type a displacement, or drag to place "
                    "the copy.")
                return
            try:
                sk.Document.openTransaction("Modern Copy")
            except Exception:
                pass
            try:
                new_ids, err = copy_geometries(sk, sel, delta)
            except Exception as exc:  # noqa: BLE001 - report
                new_ids, err = None, "copy failed (%s)" % exc
            if new_ids is None:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Copy: %s" % err)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["drag_delta"] = App.Vector(0, 0, 0)
            self._set_create_prompt(
                "Copied %d geometr%s by (%.2f, %.2f) mm"
                % (len(sel), "y" if len(sel) == 1 else "ies",
                   delta.x, delta.y))

        def _arm_move_drag(self):
            """Arm a Move/Copy drag from the DOWN point: the
            geometry under the press (or the current selection,
            when the press lands on it) is what the drag moves.
            Nothing arms on empty space — the click path runs."""
            create = self._create
            if create is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            pt = getattr(self, "_down_sketch_pt", None)
            if pt is None:
                return
            pick = nearest_geo_ref(sk, pt, tolerance=S12_PICK_TOL_MM)
            if pick is None:
                return
            sel = list(create.get("selection") or [])
            geos = sel if pick[0] in sel else [pick[0]]
            self._move_drag = {"tool": create["tool"], "geos": geos,
                               "start": App.Vector(pt),
                               "last": App.Vector(pt),
                               "txn": False, "moved": False}
            create["drag_delta"] = App.Vector(0, 0, 0)

        def _on_move_drag_move(self):
            """A MouseMove during a Move/Copy drag (S6 handle-drag
            / S10 trim-drag pattern). Only once the pointer has
            moved past the click tolerance is this a drag. Move
            applies relative moveGeometries steps live (one
            transaction for the whole drag); Copy moves nothing —
            the box shows the live delta and the copy is created
            on UP."""
            drag = getattr(self, "_move_drag", None)
            if drag is None or self._create is None:
                return
            down = getattr(self, "_down_pos", None)
            cur = getattr(self, "_last_mouse_qt", None)
            if down is None or cur is None:
                return
            try:
                dx = cur.x() - down[0]
                dy = cur.y() - down[1]
            except Exception:
                return
            if dx * dx + dy * dy <= self._CLICK_TOL_SQ:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            # The recorded pair is the accurate source for a drag
            # move (the live cursor is frozen under QTest — the
            # S10 trim-drag finding).
            pt = _sketch_point_from_qt(
                sk, self._last_mouse_qt, self._last_mouse_vp)
            if pt is None:
                return
            try:
                step = App.Vector(pt).sub(App.Vector(drag["last"]))
            except Exception:
                return
            if step.Length < 1e-9:
                return
            drag["moved"] = True
            drag["last"] = App.Vector(pt)
            try:
                self._create["drag_delta"] = (
                    App.Vector(pt).sub(App.Vector(drag["start"])))
            except Exception:
                pass
            if drag["tool"] != "Move":
                return
            if not drag["txn"]:
                try:
                    sk.Document.openTransaction("Modern Move")
                except Exception:
                    pass
                drag["txn"] = True
            try:
                sk.moveGeometries([(g, 0) for g in drag["geos"]],
                                  step, True)
            except Exception as exc:  # noqa: BLE001 - report
                self._set_create_prompt("Move: drag failed (%s)"
                                        % exc)

        def _end_move_drag(self, commit=True):
            """Close a Move/Copy drag: commit (release) or abort
            (Esc / tool switch) its transaction, and clear the
            state. A Copy drag holds no transaction (the copy is
            only created on UP)."""
            drag = getattr(self, "_move_drag", None)
            self._move_drag = None
            if drag is None or not drag.get("txn"):
                return
            try:
                sk = self.session_sketch()
                doc = sk.Document if sk is not None \
                    else App.ActiveDocument
                if doc is not None:
                    if commit:
                        doc.commitTransaction()
                    else:
                        doc.abortTransaction()
            except Exception:
                pass

        def _commit_move_drag(self):
            """UP after a moved Move/Copy drag: commit it and do
            not run the click path (the caller returns). The
            dragged geometry becomes the selection, so a typed
            move/copy can follow it."""
            drag = getattr(self, "_move_drag", None)
            if drag is None:
                return
            if drag["tool"] == "Move":
                self._end_move_drag(commit=True)
                try:
                    if self._create is not None:
                        self._create["selection"] = \
                            list(drag["geos"])
                        self._create["drag_delta"] = \
                            App.Vector(0, 0, 0)
                    self._set_create_prompt(
                        self._create_prompt_text())
                except Exception:
                    pass
                return
            # Copy: create the copy at the total delta.
            self._move_drag = None
            sk = self.session_sketch()
            if sk is None:
                return
            try:
                delta = App.Vector(drag["last"]).sub(
                    App.Vector(drag["start"]))
            except Exception:
                return
            if delta.Length < 1e-9:
                return
            try:
                sk.Document.openTransaction("Modern Copy")
            except Exception:
                pass
            try:
                new_ids, err = copy_geometries(sk, drag["geos"],
                                               delta)
            except Exception as exc:  # noqa: BLE001 - report
                new_ids, err = None, "copy failed (%s)" % exc
            if new_ids is None:
                try:
                    sk.Document.abortTransaction()
                except Exception:
                    pass
                self._set_create_prompt("Copy: %s" % err)
                return
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            try:
                if self._create is not None:
                    self._create["selection"] = list(drag["geos"])
                    self._create["drag_delta"] = App.Vector(0, 0, 0)
            except Exception:
                pass
            self._set_create_prompt(
                "Copied %d geometr%s by (%.2f, %.2f) mm"
                % (len(drag["geos"]),
                   "y" if len(drag["geos"]) == 1 else "ies",
                   delta.x, delta.y))

        def _on_trim_drag_move(self):
            """A MouseMove during a Trim drag: trim the edge under
            the cursor live (S6 handle-drag pattern). Only once the
            pointer has moved past the click tolerance is this a drag
            — a click with a 1 px wobble must not trim twice (the
            click path trims once). One transaction for the whole
            drag; already-trimmed edges are skipped."""
            drag = getattr(self, "_trim_drag", None)
            if drag is None or self._create is None:
                return
            down = getattr(self, "_down_pos", None)
            cur = getattr(self, "_last_mouse_qt", None)
            if down is None or cur is None:
                return
            try:
                dx = cur.x() - down[0]
                dy = cur.y() - down[1]
            except Exception:
                return
            if dx * dx + dy * dy <= self._CLICK_TOL_SQ:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            # Event-driven handler: the event's own recorded
            # position IS the current mouse position. The live
            # system cursor is frozen under QTest — and the
            # module's own rule (see _sketch_point_from_qt) says
            # the recorded pair is the accurate source for a drag
            # move — so _cursor_sketch_point (live-cursor-first)
            # reads a stale point and the drag trims nothing
            # (probed 2026-12-07: every move recorded, geo1/geo2
            # untouched). Use the recorded pair, as S6 does.
            pt = _sketch_point_from_qt(
                sk, self._last_mouse_qt, self._last_mouse_vp)
            if pt is None:
                return
            pick = nearest_geo_ref(sk, pt, tolerance=S10_PICK_TOL_MM)
            if pick is None:
                return
            geo_id = pick[0]
            if geo_id in drag["trimmed"]:
                return
            if not drag["txn"]:
                try:
                    sk.Document.openTransaction("Modern Trim")
                except Exception:
                    pass
                drag["txn"] = True
            ok, info = self._trim_one(sk, geo_id, pt)
            if ok:
                drag["trimmed"].add(geo_id)
            else:
                self._set_create_prompt("Trim: %s" % info)

        def _end_trim_drag(self, commit=True):
            """Close a Trim drag: commit (release) or abort (Esc /
            tool switch) its transaction, and clear the state."""
            drag = getattr(self, "_trim_drag", None)
            self._trim_drag = None
            if drag is None or not drag.get("txn"):
                return
            try:
                sk = self.session_sketch()
                doc = sk.Document if sk is not None \
                    else App.ActiveDocument
                if doc is not None:
                    if commit:
                        doc.commitTransaction()
                    else:
                        doc.abortTransaction()
            except Exception:
                pass

        def _place_circle(self, sk, variant, a, b, c=None, d=None,
                          diameter=None):
            """One circle, one undo step. center-diameter: (a=center,
            b=rim); 2-point: (a, b = diameter ends); 3-point: (a, b,
            c = rim points); 2-tangent: (a, b = line geos, c=center,
            d=radius). diameter (typed): the driving Diameter
            dimension is added (Autodesk: typing a value adds the
            dimension; clicking places unconstrained)."""
            try:
                sk.Document.openTransaction("Modern Circle")
            except Exception:
                pass
            try:
                if variant == "center-diameter":
                    add_circle_center_diameter(sk, a, b,
                                               diameter=diameter)
                elif variant == "2-point":
                    add_circle_2point(sk, a, b, diameter=diameter)
                elif variant == "3-point":
                    add_circle_3point(sk, a, b, c)
                elif variant == "2-tangent":
                    add_circle_2tangent(sk, a, b, c, d)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Circle: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass

        def _create_circle_click(self, sk, pt):
            create = self._create
            variant = create.get("variant", "center-diameter")
            pts = create["pts"]
            if variant == "center-diameter":
                if not pts:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                self._place_circle(sk, "center-diameter",
                                   create["pts"][0], pt)
                create["pts"] = []
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if variant == "2-point":
                if not pts:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                self._place_circle(sk, "2-point",
                                   create["pts"][0], pt)
                create["pts"] = []
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if variant == "3-point":
                if len(pts) == 0:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                if len(pts) == 1:
                    if (pt.sub(pts[0])).Length < 1e-9:
                        return  # degenerate: stay
                    create["pts"].append(App.Vector(pt))
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                self._place_circle(sk, "3-point", pts[0], pts[1], pt)
                create["pts"] = []
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            # 2-tangent: pick two lines, then place by click (the
            # preview centre/radius follow the cursor).
            lines = create.setdefault("lines", [])
            if len(lines) < 2:
                ref = nearest_line_ref(sk, pt)
                if ref is None:
                    self._set_create_prompt(
                        "Click on a line to pick it as a tangent.")
                    return
                if ref[0] in lines:
                    self._set_create_prompt(
                        "That line is already picked — click the "
                        "other tangent line.")
                    return
                lines.append(ref[0])
                # Refresh the box: with two lines picked it shows
                # the live Radius; with one it stays hidden (no
                # fields yet) — without this the tick's
                # _update_create_overlay returns early on a hidden
                # box and the Radius never appears.
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            l1 = line_point_dir(sk, lines[0])
            l2 = line_point_dir(sk, lines[1])
            if l1 is None or l2 is None:
                self._set_create_prompt(
                    "The picked lines are gone — pick two lines again.")
                create["lines"] = []
                return
            preview = tangent_circle_preview(l1, l2, pt)
            if preview is None:
                self._set_create_prompt(
                    "Move the cursor to place the tangent circle.")
                return
            center, radius = preview
            self._place_circle(sk, "2-tangent", lines[0], lines[1],
                               center, radius)
            create["lines"] = []
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _place_arc(self, sk, variant, a, b, c=None):
            """One arc, one undo step. 3-point: (a, b = start/end,
            c = apex — with the apex snap: an apex click near an
            existing point other than the arc's own endpoints snaps
            PointOnObject to it). center-point: (a = center,
            b = start, c = signed sweep radians). tangent: (a, b =
            picked geo/pos, c = end point)."""
            try:
                sk.Document.openTransaction("Modern Arc")
            except Exception:
                pass
            try:
                if variant == "3-point":
                    snap = None
                    try:
                        ref = nearest_point_ref(sk, c)
                    except Exception:
                        ref = None
                    if ref is not None:
                        try:
                            p = sk.getPoint(ref[0], ref[1])
                            if (App.Vector(p).sub(App.Vector(a))).Length > 1e-9 \
                                    and (App.Vector(p).sub(
                                        App.Vector(b))).Length > 1e-9:
                                snap = ref
                        except Exception:
                            snap = None
                    add_arc_3point(sk, a, b, c, snap_ref=snap)
                elif variant == "center-point":
                    add_arc_centerpoint(sk, a, b, c)
                elif variant == "tangent":
                    add_tangent_arc_at(sk, a, b, c)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Arc: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass

        def _create_arc_click(self, sk, pt):
            create = self._create
            variant = create.get("variant", "3-point")
            pts = create["pts"]
            if variant == "3-point":
                if len(pts) == 0:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                if len(pts) == 1:
                    if (pt.sub(pts[0])).Length < 1e-9:
                        return  # degenerate: stay
                    create["pts"].append(App.Vector(pt))
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                self._place_arc(sk, "3-point", pts[0], pts[1], pt)
                create["pts"] = []
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if variant == "center-point":
                if len(pts) == 0:
                    create["pts"] = [snap_to_origin(pt)]
                    create["first_pt"] = App.Vector(create["pts"][0])
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                if len(pts) == 1:
                    if (pt.sub(pts[0])).Length < 1e-9:
                        return  # degenerate radius: stay
                    create["pts"].append(App.Vector(pt))
                    create["arc_sweep"] = 0.0
                    create["arc_last_angle"] = _math.atan2(
                        pt.y - pts[0].y, pt.x - pts[0].x)
                    self._refresh_create_box(sk, pt)
                    self._set_create_prompt(self._create_prompt_text())
                    return
                sweep = create.get("arc_sweep") or 0.0
                direction = 1.0 if sweep >= 0.0 else -1.0
                sw = arc_center_sweep(pts[0], pts[1], pt, direction)
                if sw is None:
                    # No drag tracked and the click is on the start
                    # ray: try the other direction before giving up.
                    sw = arc_center_sweep(pts[0], pts[1], pt, -direction)
                if sw is None:
                    self._set_create_prompt(
                        "Pick an end point off the start direction.")
                    return
                self._place_arc(sk, "center-point", pts[0], pts[1], sw)
                create["pts"] = []
                create["arc_sweep"] = 0.0
                create["arc_last_angle"] = None
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            # Tangent variant: pick an endpoint, then the end point.
            pick = create.get("tangent_pick")
            if pick is None:
                ref = nearest_point_ref(sk, pt)
                if ref is None:
                    self._set_create_prompt(
                        "Click an endpoint of a line or arc.")
                    return
                geo, pos = ref
                try:
                    gtype = sk.Geometry[geo].TypeId
                except Exception:
                    return
                if gtype not in ("Part::GeomLineSegment",
                                 "Part::GeomArcOfCircle"):
                    self._set_create_prompt(
                        "Tangent arcs start from a line or arc "
                        "endpoint — pick one of those.")
                    return
                create["tangent_pick"] = (geo, pos)
                self._set_create_prompt(self._create_prompt_text())
                self._refresh_create_box(sk, pt)
                return
            self._place_arc(sk, "tangent", pick[0], pick[1], pt)
            create["tangent_pick"] = None
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_midline_click(self, sk, pt):
            create = self._create
            pts = create["pts"]
            if not pts:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            mid = pts[0]
            if (pt.sub(mid)).Length < 1e-9:
                return  # degenerate: stay in the tool
            try:
                sk.Document.openTransaction("Modern Midpoint Line")
            except Exception:
                pass
            try:
                add_midpoint_line(sk, mid, pt)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Midpoint Line: placement failed (%s)\n"
                    % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            create["pts"] = []
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        # -- S5 clone create tools ----------------------------------------
        # Ellipse, Slot, Polygon, Text — the S5 App builders
        # (add_ellipse, add_slot, add_polygon, add_text), the same
        # click-click + in-canvas box pattern as S3/S4. The Ellipse
        # carries its two auto construction axes; the Slot's three
        # variants share the same three clicks with the centres
        # derived per variant; the Polygon's side count lives in the
        # Feature Options spinbox; Text commits from the box itself
        # (the click only places the anchor).
        def _place_ellipse(self, sk, center, major_pt, minor_pt,
                           major=None, minor=None):
            """One ellipse, one undo step. Returns the add_ellipse
            record or None."""
            try:
                sk.Document.openTransaction("Modern Ellipse")
            except Exception:
                pass
            out = None
            try:
                out = add_ellipse(sk, center, major_pt, minor_pt,
                                  major=major, minor=minor)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Ellipse: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            return out

        def _create_ellipse_click(self, sk, pt):
            create = self._create
            pts = create["pts"]
            if len(pts) == 0:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if len(pts) == 1:
                if (pt.sub(pts[0])).Length < 1e-9:
                    return  # degenerate major: stay
                create["pts"].append(App.Vector(pt))
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if ellipse_minor_radius(pts[0], pts[1], pt) is None:
                # On the major axis (or at the centre): no minor
                # radius exists — stay in the tool and say so.
                self._set_create_prompt(
                    "The third point must be off the major axis — "
                    "pick a point that gives the ellipse a width.")
                return
            self._place_ellipse(sk, pts[0], pts[1], pt,
                                major=create.get("typed_major"))
            create["pts"] = []
            create["typed_major"] = None
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _place_slot(self, sk, variant, p1, p2, radius,
                        length=None, width=None):
            """One slot, one undo step. Returns the add_slot record
            or None."""
            try:
                sk.Document.openTransaction("Modern Slot")
            except Exception:
                pass
            out = None
            try:
                out = add_slot(sk, variant, p1, p2, radius,
                               length=length, width=width)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Slot: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            return out

        def _create_slot_click(self, sk, pt):
            create = self._create
            variant = create.get("variant", "center-to-center")
            pts = create["pts"]
            if len(pts) == 0:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if len(pts) == 1:
                if (pt.sub(pts[0])).Length < 1e-9:
                    return  # degenerate length: stay
                create["pts"].append(App.Vector(pt))
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            r = slot_phase3_radius(pts[0], pts[1], pt)
            if r is None:
                self._set_create_prompt(
                    "The width point must be off the centreline — "
                    "pick a point away from it.")
                return
            if slot_centers(variant, pts[0], pts[1], r) is None:
                # Overall-length with the length inside the width, or
                # center-to-end with the end inside the radius.
                self._set_create_prompt(
                    "That width is too large for this length — "
                    "pick a smaller width or a longer slot.")
                return
            self._place_slot(sk, variant, pts[0], pts[1], r)
            create["pts"] = []
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _place_polygon(self, sk, center, point, sides, inscribed,
                           radius=None):
            """One polygon, one undo step. Returns the add_polygon
            record or None."""
            try:
                sk.Document.openTransaction("Modern Polygon")
            except Exception:
                pass
            out = None
            try:
                out = add_polygon(sk, center, point, sides, inscribed,
                                  radius=radius)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Polygon: placement failed (%s)\n" % exc)
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            return out

        def _create_polygon_click(self, sk, pt):
            create = self._create
            pts = create["pts"]
            if len(pts) == 0:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if (pt.sub(pts[0])).Length < 1e-9:
                return  # degenerate radius: stay
            sides = create.get("sides", 6)
            inscribed = create.get("variant", "inscribed") == "inscribed"
            self._place_polygon(sk, pts[0], pt, sides, inscribed)
            create["pts"] = []
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _place_text(self, sk, anchor, text, height=10.0, font=None):
            """One text, one undo step. Returns the add_text record
            or None."""
            try:
                sk.Document.openTransaction("Modern Text")
            except Exception:
                pass
            out = None
            try:
                before = len(sk.Geometry)
            except Exception:
                before = 0
            try:
                out = add_text(sk, anchor, text, height=height,
                               font=font)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Text: placement failed (%s)\n" % exc)
            # S14 (N1): the text commits from the box, not from a
            # canvas click, so the click path's marking never sees
            # it — mark what the commit added here.
            try:
                if out is not None and self._construction_mode:
                    self._mark_new_construction(sk, before)
            except Exception:
                pass
            try:
                sk.Document.commitTransaction()
            except Exception:
                pass
            return out

        def _create_text_click(self, sk, pt):
            """The Text click only places the anchor: the box opens
            with the text + height fields and the user types there —
            Enter commits. The tool stays active after the commit
            (like Point)."""
            create = self._create
            create["pts"] = [snap_to_origin(pt)]
            create["first_pt"] = App.Vector(create["pts"][0])
            create["phase"] = 1
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        # -- S6 clone create tools ----------------------------------------
        # Fit-Point + Control-Point splines — the S6 App builders
        # (add_spline_fitpoint / add_spline_controlpoint, rebuild_*
        # on every click and every handle-drag move). The spline is
        # rebuilt live as points are added (one open transaction
        # for the whole spline, like the Line chain), and its two
        # endpoint tangent handles are a transient coin overlay —
        # never document geometry — dragged through the manager's
        # event filter. Double-click or Enter finishes the spline;
        # the tool stays active and the finished spline's handles
        # stay live until the next spline starts. Esc ends the tool
        # and keeps the geometry (cancel commits the open
        # transaction, S3 pattern).
        def _rebuild_spline(self, sk):
            """Rebuild the in-progress spline from create["pts"]
            (+ tangents for fit-point). Returns True on success."""
            create = self._create
            pts = create.get("pts") or []
            if len(pts) < 2:
                return False
            variant = create.get("variant", "fit-point")
            geo = create.get("spline_geo")
            origin_snap = create.get("origin_snap", False)
            try:
                if variant == "fit-point":
                    if geo is None:
                        rec = add_spline_fitpoint(
                            sk, pts,
                            tangents=create.get("tangents") or None,
                            origin_snap=origin_snap)
                    else:
                        rec = rebuild_spline_fitpoint(
                            sk, geo, pts,
                            tangents=create.get("tangents") or None,
                            origin_snap=origin_snap)
                else:
                    if geo is None:
                        rec = add_spline_controlpoint(
                            sk, pts, origin_snap=origin_snap)
                    else:
                        rec = rebuild_spline_controlpoint(
                            sk, geo, pts, origin_snap=origin_snap)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern Spline: rebuild failed (%s)\n" % exc)
                return False
            if rec is None:
                return False
            create["spline_geo"] = rec["geo"]
            # S14 (N1): a rebuild is a delete + re-add, so a
            # construction spline comes back regular — re-mark it.
            # The count does not move for a rebuild, so the click
            # path's marking cannot see it.
            if self._construction_mode:
                try:
                    geo_id = rec["geo"]
                    if geo_id is not None \
                            and not sk.getConstruction(geo_id):
                        sk.setConstruction(geo_id, True)
                except Exception:
                    pass
            return True

        def _create_spline_click(self, sk, pt):
            create = self._create
            if create.get("finished"):
                # Starting a new spline: clear the finished state.
                # The finished spline's geometry stays in the sketch;
                # only the tool state resets.
                create["pts"] = []
                create["tangents"] = {}
                create["spline_geo"] = None
                create["origin_snap"] = False
                create["finished"] = False
                self._hide_spline_handles()
            pts = create["pts"]
            if not pts:
                create["pts"] = [snap_to_origin(pt)]
                create["first_pt"] = App.Vector(create["pts"][0])
                create["origin_snap"] = \
                    create["pts"][0].Length < 1e-9
                self._refresh_create_box(sk, pt)
                self._set_create_prompt(self._create_prompt_text())
                return
            if (pt.sub(pts[-1])).Length < 0.5:
                # Duplicate point: stay. 0.5 mm, not 1e-9 — a click
                # quantises ~0.1 mm through the viewport, so the
                # first click of a double-click to finish lands just
                # off the last point and must not append a spurious
                # near-duplicate point (the S3/S4 0.5 mm click
                # tolerance). A deliberate sub-0.5 mm pair of fit
                # points is not a meaningful spline input.
                return
            pts.append(App.Vector(pt))
            if not create.get("txn_open"):
                try:
                    sk.Document.openTransaction("Modern Spline")
                    create["txn_open"] = True
                except Exception:
                    pass
            if not self._rebuild_spline(sk):
                # Degenerate rebuild: drop the point, stay in the tool.
                pts.pop()
                self._set_create_prompt(
                    "That point does not change the spline — "
                    "pick another point.")
                return
            self._refresh_spline_handles()
            self._refresh_create_box(sk, pt)
            self._set_create_prompt(self._create_prompt_text())

        def _finish_spline(self):
            """Double-click / Enter: commit the in-progress spline.
            The tool stays active and the finished spline's handles
            stay live until the next spline starts."""
            create = self._create
            if create is None or create.get("tool") != "Spline":
                return
            if len(create.get("pts") or []) < 2:
                self._set_create_prompt(
                    "Click at least two points for a spline.")
                return
            if create.get("txn_open"):
                try:
                    doc = App.ActiveDocument
                    if doc is not None:
                        doc.commitTransaction()
                except Exception:
                    pass
                create["txn_open"] = False
                create["handle_txn"] = False
            create["finished"] = True
            self._refresh_spline_handles()
            try:
                sk = self.session_sketch()
                if sk is not None:
                    self._refresh_create_box(
                        sk, self._last_cursor_pt
                        or (create["pts"] or [None])[-1])
            except Exception:
                pass
            self._set_create_prompt(self._create_prompt_text())

        # -- S6 tangent handles (transient coin overlay) -------------------
        def _spline_handle_points(self):
            """{"start": (anchor, handle), "end": (anchor, handle)}
            for the current spline, or None. The handle end is the
            drag target: fit-point, the tangent vector's tip;
            control-point, a point beyond the adjacent pole."""
            create = self._create
            if create is None or create.get("tool") != "Spline":
                return None
            pts = create.get("pts") or []
            if len(pts) < 2:
                return None
            try:
                if create.get("variant", "fit-point") == "fit-point":
                    return spline_handle_points_fitpoint(
                        pts, create.get("tangents") or {})
                return spline_handle_points_controlpoint(pts)
            except Exception:
                return None

        def _show_spline_handles(self):
            """Draw the two endpoint tangent handles as a transient
            coin overlay on the sketch's root node (the P4
            gap-marker pattern). Rebuilt, never mutated in place."""
            self._hide_spline_handles()
            sk = self.session_sketch()
            if sk is None:
                return
            handles = self._spline_handle_points()
            if handles is None:
                return
            coin = _coin_module()
            if coin is None:
                return
            try:
                root = sk.ViewObject.RootNode
                if root is None:
                    return
            except Exception:
                return
            try:
                a0, h0 = handles["start"]
                a1, h1 = handles["end"]
                group = coin.SoGroup()
                coords = coin.SoCoordinate3()
                coords.point.setValues([
                    (float(a0.x), float(a0.y), float(a0.z)),
                    (float(h0.x), float(h0.y), float(h0.z)),
                    (float(a1.x), float(a1.y), float(a1.z)),
                    (float(h1.x), float(h1.y), float(h1.z)),
                ])
                line_col = coin.SoBaseColor()
                line_col.rgb.setValue(1.0, 0.5, 0.0)
                lines = coin.SoLineSet()
                lines.numVertices.setValues([2, 2])
                group.addChild(coords)
                group.addChild(line_col)
                group.addChild(lines)
                mark_col = coin.SoBaseColor()
                mark_col.rgb.setValue(1.0, 1.0, 0.0)
                marker = coin.SoMarkerSet()
                try:
                    marker.markerIndex = coin.SoMarkerSet.SQUARE_9_9
                except Exception:
                    try:
                        marker.markerIndex = \
                            coin.SoMarkerSet.PLUS_9_9
                    except Exception:
                        pass
                # The markers share the coordinate node: they sit on
                # the handle ends (indices 1 and 3 of the coords).
                mark_coords = coin.SoCoordinate3()
                mark_coords.point.setValues([
                    (float(h0.x), float(h0.y), float(h0.z)),
                    (float(h1.x), float(h1.y), float(h1.z)),
                ])
                mark_sep = coin.SoSeparator()
                mark_sep.addChild(mark_col)
                mark_sep.addChild(mark_coords)
                mark_sep.addChild(marker)
                group.addChild(mark_sep)
                root.addChild(group)
                self._spline_handle_node = group
                self._spline_handle_sketch = sk
            except Exception:
                self._spline_handle_node = None
                self._spline_handle_sketch = None

        def _hide_spline_handles(self):
            node = getattr(self, "_spline_handle_node", None)
            sk = getattr(self, "_spline_handle_sketch", None)
            self._spline_handle_node = None
            self._spline_handle_sketch = None
            if node is None or sk is None:
                return
            try:
                root = sk.ViewObject.RootNode
                if root is not None:
                    root.removeChild(node)
            except Exception:
                pass

        def _refresh_spline_handles(self):
            """Rebuild the handle overlay from the current spline
            state (after a click, a drag move, or a finish)."""
            if self._create is None \
                    or self._create.get("tool") != "Spline":
                self._hide_spline_handles()
                return
            self._show_spline_handles()

        def _try_start_handle_drag(self, px, py):
            """A DOWN near a handle marker starts a handle drag.
            Returns True when the drag started (the DOWN is then
            swallowed — it is not a click). The drag's MouseMoves
            are swallowed by the event filter, so stock never
            receives a move and cannot drag geometry under the
            drag — no geometry guard is needed on the press."""
            if getattr(self, "_handle_drag", None) is not None:
                return False
            create = self._create
            if create is None or create.get("tool") != "Spline":
                return False
            pts = create.get("pts") or []
            if len(pts) < 2 or create.get("spline_geo") is None:
                return False
            sk = self.session_sketch()
            if sk is None:
                return False
            try:
                view = Gui.ActiveDocument.ActiveView
                handles = self._spline_handle_points()
                if handles is None:
                    return False
                # Nearest handle within 10 raw px wins (not first
                # match): two handles can sit close together on
                # screen — a tent-shaped control polygon puts both
                # ends near the top — and first-match would always
                # favour "start".
                best = None
                best_d2 = None
                for which in ("start", "end"):
                    h = handles[which][1]
                    proj = _project_to_raw_viewport(view, h)
                    if proj is None:
                        continue
                    hx, hy = proj
                    d2 = (px - hx) ** 2 + (py - hy) ** 2
                    if d2 <= 100.0 and (best_d2 is None
                                        or d2 < best_d2):
                        best = which
                        best_d2 = d2
                if best is not None:
                    which = best
                    # No geometry guard is needed here: the press is
                    # on the handle marker (a coin node, not sketch
                    # geometry), and every MouseMove of the drag is
                    # swallowed by the event filter — so even if stock
                    # also noticed the press, it never receives a move
                    # and cannot drag anything under the drag.
                    # A finished spline has no open transaction — the
                    # drag gets its own (one undo step per drag).
                    if not create.get("txn_open"):
                        try:
                            sk.Document.openTransaction(
                                "Modern Spline Handle")
                            create["txn_open"] = True
                            create["handle_txn"] = True
                        except Exception:
                            pass
                    self._handle_drag = {"which": which}
                    return True
            except Exception:
                return False
            return False

        def _on_handle_drag_move(self):
            """A MouseMove during a handle drag: update the tangent
            (fit-point) or swing the adjacent pole (control-point)
            and rebuild the spline live. Swallowed by the event
            filter so stock never rubber-bands or drags geometry
            under the same moves."""
            drag = getattr(self, "_handle_drag", None)
            if drag is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            cursor_pt = _sketch_point_from_qt(sk, self._last_mouse_qt)
            if cursor_pt is None:
                return
            create = self._create
            if create is None:
                return
            pts = create.get("pts") or []
            if len(pts) < 2:
                return
            which = drag.get("which")
            variant = create.get("variant", "fit-point")
            try:
                if variant == "fit-point":
                    tangents = dict(create.get("tangents") or {})
                    if which == "start":
                        vec = App.Vector(cursor_pt).sub(pts[0])
                        if vec.Length < 1e-6:
                            return
                        tangents[0] = vec
                    else:
                        vec = App.Vector(cursor_pt).sub(pts[-1])
                        if vec.Length < 1e-6:
                            return
                        tangents[len(pts) - 1] = vec
                    create["tangents"] = tangents
                else:
                    if which == "start":
                        r = (pts[1].sub(pts[0])).Length
                        vec = App.Vector(cursor_pt).sub(pts[0])
                        if vec.Length < 1e-6 or r < 1e-9:
                            return
                        unit = vec * (1.0 / vec.Length)
                        pts[1] = pts[0].add(unit * r)
                    else:
                        r = (pts[-2].sub(pts[-1])).Length
                        vec = App.Vector(cursor_pt).sub(pts[-1])
                        if vec.Length < 1e-6 or r < 1e-9:
                            return
                        unit = vec * (1.0 / vec.Length)
                        pts[-2] = pts[-1].add(unit * r)
            except Exception:
                return
            if not self._rebuild_spline(sk):
                return
            self._refresh_spline_handles()
            try:
                self._refresh_create_box(sk, cursor_pt)
            except Exception:
                pass
            try:
                if Gui is not None:
                    Gui.updateGui()
            except Exception:
                pass

        def _end_handle_drag(self):
            """An UP ends the handle drag: commit the drag's own
            transaction when it has one (a drag on a finished
            spline), and refresh the handles."""
            drag = getattr(self, "_handle_drag", None)
            if drag is None:
                return
            self._handle_drag = None
            create = self._create
            if create is not None and create.get("handle_txn"):
                try:
                    doc = App.ActiveDocument
                    if doc is not None:
                        doc.commitTransaction()
                except Exception:
                    pass
                create["txn_open"] = False
                create["handle_txn"] = False
            self._refresh_spline_handles()

        def _create_fields(self, sk, cursor_pt):
            """Box fields for the active create state, or []."""
            create = self._create
            if create is None:
                return []
            tool = create["tool"]
            try:
                if tool == "Line":
                    start = create.get("current_pt")
                    if start is None:
                        return []
                    return drag_live_values("Line", start, cursor_pt)
                if tool == "Centreline":
                    # S14 (N2): the live box is the Line's length
                    # box from the first point.
                    pts = create.get("pts") or []
                    if not pts:
                        return []
                    return drag_live_values("Line", pts[0], cursor_pt)
                if tool == "Rectangle":
                    variant = create.get("variant", "2-point")
                    pts = create.get("pts") or []
                    if variant == "2-point":
                        if not pts:
                            return []
                        return drag_live_values("Rectangle", pts[0],
                                                cursor_pt)
                    if variant == "3-point":
                        if len(pts) == 0:
                            return []
                        if len(pts) == 1:
                            return rect_3point_phase1_fields(
                                pts[0], cursor_pt)
                        return rect_3point_phase2_fields(
                            pts[0], pts[1], cursor_pt)
                    if not pts:
                        return []
                    return rect_center_fields(pts[0], cursor_pt)
                if tool == "MidpointLine":
                    pts = create.get("pts") or []
                    if not pts:
                        return []
                    return midline_fields(pts[0], cursor_pt)
                if tool == "Circle":
                    variant = create.get("variant", "center-diameter")
                    pts = create.get("pts") or []
                    if variant == "center-diameter":
                        if not pts:
                            return []
                        return circle_center_fields(pts[0], cursor_pt)
                    if variant == "2-point":
                        if not pts:
                            return []
                        return circle_2point_fields(pts[0], cursor_pt)
                    if variant == "3-point":
                        if len(pts) == 0:
                            return []
                        if len(pts) == 1:
                            return circle_2point_fields(pts[0],
                                                        cursor_pt)
                        return circle_3point_phase2_fields(
                            pts[0], pts[1], cursor_pt)
                    lines = create.get("lines") or []
                    if len(lines) < 2:
                        return []
                    l1 = line_point_dir(sk, lines[0])
                    l2 = line_point_dir(sk, lines[1])
                    if l1 is None or l2 is None:
                        return []
                    return circle_2tangent_fields(l1, l2, cursor_pt)
                if tool == "Arc":
                    variant = create.get("variant", "3-point")
                    pts = create.get("pts") or []
                    if variant == "3-point":
                        if len(pts) == 0:
                            return []
                        if len(pts) == 1:
                            return arc_3point_phase1_fields(
                                pts[0], cursor_pt)
                        return drag_arc_apex_values(pts[0], pts[1],
                                                    cursor_pt)
                    if variant == "center-point":
                        if len(pts) == 0:
                            return []
                        if len(pts) == 1:
                            return arc_center_phase1_fields(
                                pts[0], cursor_pt)
                        return arc_center_phase2_fields(
                            pts[0], pts[1],
                            create.get("arc_sweep") or 0.0)
                    pick = create.get("tangent_pick")
                    if pick is None:
                        return []
                    got = tangent_arc_start_dir(sk, pick[0], pick[1])
                    if got is None:
                        return []
                    start, tangent = got
                    return arc_tangent_fields(start, tangent, cursor_pt)
                if tool == "Ellipse":
                    pts = create.get("pts") or []
                    if len(pts) == 0:
                        return []
                    if len(pts) == 1:
                        return ellipse_phase1_fields(pts[0], cursor_pt)
                    return ellipse_phase2_fields(pts[0], pts[1],
                                                 cursor_pt)
                if tool == "Slot":
                    pts = create.get("pts") or []
                    if len(pts) == 0:
                        return []
                    if len(pts) == 1:
                        return slot_phase2_fields(pts[0], cursor_pt)
                    return slot_phase3_fields(pts[0], pts[1], cursor_pt)
                if tool == "Polygon":
                    pts = create.get("pts") or []
                    if not pts:
                        return []
                    return polygon_fields(pts[0], cursor_pt)
                if tool == "Text":
                    pts = create.get("pts") or []
                    if create.get("phase") != 1 or not pts:
                        return []
                    return [("text", "Text", "", "text", True),
                            ("height", "Height", 10.0, "mm", True)]
                if tool == "Spline":
                    # A spline has no typed per-phase value — the box
                    # shows the live Length (read-only) once the
                    # curve exists, so the user sees the curve grow
                    # as points are added and handles are dragged.
                    pts = create.get("pts") or []
                    if len(pts) < 2:
                        return []
                    geo = create.get("spline_geo")
                    if geo is None:
                        return []
                    try:
                        length = sk.Geometry[geo].length()
                    except Exception:
                        return []
                    return [("length", "Length", length, "mm", False)]
                if tool == "Offset":
                    # The drag manipulator: the live distance from
                    # the cursor to the chain (stock's
                    # findOffsetLength rule). Within 1 mm of the
                    # chain the stored default holds. The live value
                    # only follows the cursor once the mouse has
                    # moved since arming (see _s11_moved_since_arm)
                    # — before that the tick's stale-cursor read
                    # would overwrite the arm default.
                    chain = create.get("chain")
                    if not create.get("armed") or chain is None:
                        return []
                    if cursor_pt is None \
                            or not self._s11_moved_since_arm():
                        live = create.get("live")
                    else:
                        live = offset_distance_to_chain(sk, chain,
                                                        cursor_pt)
                        if live is None or live <= 1.0:
                            live = create.get("live")
                        else:
                            create["live"] = live
                    if live is None:
                        return []
                    return [("distance", "Distance", live, "mm", True)]
                if tool in ("Fillet", "Chamfer"):
                    corner = create.get("corner")
                    if not create.get("armed") or corner is None:
                        return []
                    if cursor_pt is None \
                            or not self._s11_moved_since_arm():
                        live = create.get("live")
                    else:
                        live = self._corner_live_value(sk, corner,
                                                       cursor_pt)
                        if live is not None:
                            create["live"] = live
                    if live is None:
                        return []
                    key = "radius" if tool == "Fillet" else "distance"
                    label = "Radius" if tool == "Fillet" \
                        else "Distance"
                    return [(key, label, live, "mm", True)]
                # S12: Mirror, Patterns, Move, Scale, Copy.
                if tool == "Mirror":
                    n = len(create.get("selection") or [])
                    if create.get("mirror_line") is None:
                        return []
                    return [("selected", "Selected", float(n),
                             "count", False)]
                if tool == "RectPattern":
                    n = len(create.get("selection") or [])
                    if n == 0:
                        return []
                    live = self._rectpattern_live(sk, cursor_pt)
                    if live is not None:
                        create["spacing"] = live[0]
                    spacing = create.get("spacing") or 10.0
                    row_spacing = create.get("row_spacing")
                    if row_spacing is None:
                        row_spacing = spacing
                    return [
                        ("columns", "Columns",
                         float(create.get("columns") or 2),
                         "count", True),
                        ("rows", "Rows",
                         float(create.get("rows") or 1),
                         "count", True),
                        ("spacing", "Spacing", spacing, "mm", True),
                        ("row_spacing", "Row Spacing", row_spacing,
                         "mm", True)]
                if tool == "CircPattern":
                    n = len(create.get("selection") or [])
                    if create.get("center") is None or n == 0:
                        return []
                    angle = self._circpattern_live_angle(sk,
                                                         cursor_pt)
                    if angle is not None:
                        create["angle"] = angle
                    return [
                        ("count", "Count",
                         float(create.get("count") or 4),
                         "count", True),
                        ("spread", "Angle",
                         float(create.get("angle") or 360.0),
                         "deg", True)]
                if tool == "Move":
                    n = len(create.get("selection") or [])
                    if n == 0:
                        return []
                    delta = create.get("drag_delta")
                    dx = 0.0
                    dy = 0.0
                    if delta is not None:
                        try:
                            dx = float(delta.x)
                            dy = float(delta.y)
                        except Exception:
                            pass
                    return [("dx", "dX", dx, "mm", True),
                            ("dy", "dY", dy, "mm", True)]
                if tool == "Scale":
                    n = len(create.get("selection") or [])
                    if create.get("base") is None or n == 0:
                        return []
                    factor = self._scale_live_factor(sk, cursor_pt)
                    if factor is not None:
                        create["live"] = factor
                    return [("factor", "Factor",
                             float(create.get("live") or 2.0),
                             "factor", True)]
                if tool == "Copy":
                    n = len(create.get("selection") or [])
                    if n == 0:
                        return []
                    delta = create.get("drag_delta")
                    dx = 0.0
                    dy = 0.0
                    if delta is not None:
                        try:
                            dx = float(delta.x)
                            dy = float(delta.y)
                        except Exception:
                            pass
                    return [("dx", "dX", dx, "mm", True),
                            ("dy", "dY", dy, "mm", True)]
                return []
            except Exception:
                return []

        def _create_title(self):
            create = self._create
            if create is None:
                return ""
            tool = create["tool"]
            if tool == "Line":
                if not create.get("segments") \
                        and create.get("current_pt") is None:
                    return "Line — click the start point"
                return "Line — click the next point, or type a length"
            if tool == "Rectangle":
                variant = create.get("variant", "2-point")
                pts = create.get("pts") or []
                if variant == "2-point":
                    if not pts:
                        return "Rectangle — click the first corner"
                    return ("Rectangle — drag the second corner, "
                            "or type W x H")
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Rectangle (3-point) — click the " \
                            "first corner"
                    if len(pts) == 1:
                        return "Rectangle (3-point) — click the " \
                            "width point"
                    return ("Rectangle (3-point) — click the height "
                            "point, or type a height")
                if not pts:
                    return "Rectangle (Center) — click the centre"
                return ("Rectangle (Center) — drag the corner, "
                        "or type W x H")
            if tool == "Point":
                return "Point — click to place a point"
            if tool == "Centreline":
                pts = create.get("pts") or []
                if not pts:
                    return "Centreline — click the first point"
                return ("Centreline — click the second point, "
                        "or type a length")
            if tool == "MidpointLine":
                pts = create.get("pts") or []
                if not pts:
                    return "Midpoint Line — click the midpoint"
                return ("Midpoint Line — click an end point, "
                        "or type a length")
            if tool == "Circle":
                variant = create.get("variant", "center-diameter")
                pts = create.get("pts") or []
                if variant == "center-diameter":
                    if not pts:
                        return "Circle — click the centre"
                    return ("Circle — click a rim point, "
                            "or type a Diameter")
                if variant == "2-point":
                    if not pts:
                        return "Circle (2-point) — click the first point"
                    return ("Circle (2-point) — click the second point, "
                            "or type a Diameter")
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Circle (3-point) — click the first point"
                    if len(pts) == 1:
                        return ("Circle (3-point) — click the "
                                "second point")
                    return "Circle (3-point) — click the third point"
                lines = create.get("lines") or []
                if len(lines) < 2:
                    return "Circle (2-tangent) — click a tangent line"
                return ("Circle (2-tangent) — click to place, "
                        "or type a Radius")
            if tool == "Arc":
                variant = create.get("variant", "3-point")
                pts = create.get("pts") or []
                if variant == "3-point":
                    if len(pts) == 0:
                        return "Arc — click the start point"
                    if len(pts) == 1:
                        return ("Arc — click the end point, "
                                "or type a Chord")
                    return "Arc — click the apex point"
                if variant == "center-point":
                    if len(pts) == 0:
                        return "Arc (Center) — click the centre"
                    if len(pts) == 1:
                        return ("Arc (Center) — click the start point, "
                                "or type a Radius")
                    return ("Arc (Center) — click the end point, "
                            "or type an Angle")
                if create.get("tangent_pick") is None:
                    return "Arc (Tangent) — click an endpoint"
                return ("Arc (Tangent) — click the end point, "
                        "or type a Chord")
            if tool == "Ellipse":
                pts = create.get("pts") or []
                if len(pts) == 0:
                    return "Ellipse — click the centre"
                if len(pts) == 1:
                    return ("Ellipse — click the major-axis point, "
                            "or type a Major")
                return ("Ellipse — click the minor-axis point, "
                        "or type a Minor")
            if tool == "Slot":
                variant = create.get("variant", "center-to-center")
                pts = create.get("pts") or []
                if len(pts) == 0:
                    if variant == "center-to-center":
                        return "Slot — click the first arc centre"
                    if variant == "overall":
                        return "Slot — click the first outer end"
                    return "Slot — click the arc centre"
                if len(pts) == 1:
                    return ("Slot — click the second point, "
                            "or type a Length")
                return ("Slot — click to set the width, "
                        "or type a Width")
            if tool == "Polygon":
                variant = create.get("variant", "inscribed")
                pts = create.get("pts") or []
                if not pts:
                    return "Polygon — click the centre"
                if variant == "inscribed":
                    return ("Polygon — click a corner, "
                            "or type a Radius")
                return ("Polygon — click an edge midpoint, "
                        "or type a Radius")
            if tool == "Text":
                return "Text — type the text, then Enter to place"
            if tool == "Spline":
                variant = create.get("variant", "fit-point")
                pts = create.get("pts") or []
                if variant == "fit-point":
                    if not pts:
                        return "Fit-Point Spline — click the first point"
                    return ("Fit-Point Spline — click the next point, "
                            "double-click or Enter to finish")
                if not pts:
                    return "Control-Point Spline — click the first point"
                return ("Control-Point Spline — click the next point, "
                        "double-click or Enter to finish")
            if tool == "Trim":
                return "Trim — click an edge, or drag across edges"
            if tool == "Extend":
                return "Extend — click an edge near the end"
            if tool == "Break":
                return "Break — click a point on an edge"
            if tool == "Offset":
                if create.get("armed"):
                    return ("Offset — drag to set the distance, "
                            "click or Enter to apply")
                return "Offset — click an edge of the chain"
            if tool == "Fillet":
                if create.get("armed"):
                    return ("Fillet — drag to set the radius, "
                            "click or Enter to apply")
                return "Fillet — click a corner"
            if tool == "Chamfer":
                if create.get("armed"):
                    return ("Chamfer — drag to set the distance, "
                            "click or Enter to apply")
                return "Chamfer — click a corner"
            if tool == "Project":
                # S13: the stock handler owns the picks; the prompt
                # names the mode and the exit.
                mode = create.get("project_mode", "Projection")
                return ("Project — click an edge, face or vertex of "
                        "the solid or another sketch (%s). Esc to "
                        "finish." % mode)
            # S12: Mirror, Patterns, Move, Scale, Copy.
            if tool == "Mirror":
                if create.get("mirror_line") is None:
                    return "Mirror — click a line to mirror about"
                return "Mirror — click geometry, Enter to mirror"
            if tool == "RectPattern":
                return ("Rectangular Pattern — click geometry, "
                        "drag for spacing, Enter to pattern")
            if tool == "CircPattern":
                if create.get("center") is None:
                    return "Circular Pattern — click the centre"
                return ("Circular Pattern — click geometry, drag "
                        "for the angle, Enter to pattern")
            if tool == "Move":
                return "Move — drag geometry, or type dX/dY"
            if tool == "Scale":
                if create.get("base") is None:
                    return "Scale — click the base point"
                return "Scale — click geometry, drag for the factor"
            if tool == "Copy":
                return "Copy — drag geometry, or type dX/dY"
            return tool

        def _refresh_create_box(self, sk, cursor_pt, qt_pos=None):
            box = self._box_widget()
            if box is None:
                return
            if self._create is None:
                box.hide_box()
                return
            fields = self._create_fields(sk, cursor_pt) \
                if sk is not None else []
            if not fields:
                # No live values yet (no point placed, or the Point
                # tool): hide — the box reappears on the next click.
                box.hide_box()
                return
            if qt_pos is None:
                qt_pos = _live_cursor_qt(self._last_mouse_qt)
                if qt_pos is None:
                    qt_pos = QtCore.QPoint(0, 0)
            try:
                qpt = QtCore.QPoint(int(qt_pos[0]), int(qt_pos[1]))
            except Exception:
                qpt = QtCore.QPoint(0, 0)
            box.show_for(fields, self._create_title(),
                         "Enter applies the typed value; Esc cancels "
                         "the input.",
                         qpt, "drag")

        def _update_arc_sweep(self, sk, cursor_pt):
            """Accumulate the signed sweep of a center-point arc drag:
            the arc follows the drag direction (CW or CCW). Called on
            every overlay refresh while the end is being placed; the
            click handler recomputes the sweep from the click point
            in the tracked direction, so a stale accumulator can
            never place a wrong arc."""
            create = self._create
            if create is None or create.get("tool") != "Arc" \
                    or create.get("variant") != "center-point":
                return
            pts = create.get("pts") or []
            if len(pts) != 2:
                return
            try:
                ang = _math.atan2(cursor_pt.y - pts[0].y,
                                  cursor_pt.x - pts[0].x)
                last = create.get("arc_last_angle")
                if last is None:
                    create["arc_last_angle"] = ang
                    return
                delta = (ang - last + _math.pi) % (2.0 * _math.pi) \
                    - _math.pi
                create["arc_sweep"] = \
                    (create.get("arc_sweep") or 0.0) + delta
                create["arc_last_angle"] = ang
            except Exception:
                pass

        def _update_snap_hint(self, sk, snap):
            """The hover-suggest prompt (I2/I3): what the cursor
            would snap to, and what it infers — appended to the
            phase prompt. In tangent-line mode the prompt is the
            mode prompt instead. Only rewrites the prompt when the
            text changes (the S7 pattern), so the 100 ms tick never
            churns the label."""
            if self._create is None:
                return
            hint = None
            try:
                if self._create.get("tangent_geo") is not None:
                    hint = ("Tangent line — click the direction for "
                            "the line (or click the same spot again "
                            "for a plain line start).")
                    if self._snap_rule_suppressed("snap-tangent"):
                        hint += (" The Tangent constraint is "
                                 "suppressed (see Assumptions).")
                elif snap is not None:
                    if (self._create.get("tool") == "Line"
                            and not (self._create.get("segments") or [])
                            and self._create.get("current_pt") is None
                            and snap.get("kind") == "oncurve"):
                        refs = snap.get("refs") or {}
                        gtype = None
                        try:
                            gtype = _s7_geo_type(sk, refs.get("geo")) \
                                if refs.get("geo") is not None else None
                        except Exception:
                            gtype = None
                        if gtype in _S7_CENTER_TYPES:
                            hint = ("Tangent line — click the circle, "
                                    "then click the direction")
                    if hint is None:
                        try:
                            suppressed = self._snap_rule_suppressed(
                                snap.get("rule"))
                        except Exception:
                            suppressed = False
                        hint = _s8_snap_hint_text(sk, snap,
                                                  suppressed=suppressed)
            except Exception:
                hint = None
            try:
                base = self._create_prompt_text()
            except Exception:
                base = ""
            if hint is not None and self._create.get(
                    "tangent_geo") is not None:
                text = hint
            elif hint is not None:
                text = ("%s — %s" % (base, hint)) if base else hint
            else:
                text = base
            if text == self._create_snap_hint:
                return
            self._create_snap_hint = text
            try:
                self._set_create_prompt(text)
            except Exception:
                pass

        def _update_create_overlay(self, sk):
            if self._create is None:
                return
            box = self._box_widget()
            if box is None:
                return
            # S8: the hover point comes from the RECORDED
            # (position, viewport) pair first — the S7 constraint
            # hover's pattern. _cursor_sketch_point prefers the live
            # system cursor, which does NOT move under QTest (and
            # has no viewport attached, so a dock resize between
            # the move and this tick shifts it ~9 mm); the recorded
            # pair is the accurate source for tick-based reads. The
            # live cursor is the fallback when no move ever reached
            # the filter (a covering widget ate the MouseMove).
            cursor_pt = None
            try:
                cursor_pt = _recorded_cursor_sketch_point(
                    sk, self._last_mouse_qt, self._last_mouse_vp)
            except Exception:
                cursor_pt = None
            if cursor_pt is None:
                try:
                    cursor_pt = _cursor_sketch_point(
                        sk, self._last_mouse_qt)
                except Exception:
                    cursor_pt = None
            if cursor_pt is None:
                return
            try:
                self._last_cursor_pt = App.Vector(cursor_pt)
            except Exception:
                pass
            # S8: snap the cursor for the live values (what the box
            # shows is what a click would place) and the hover
            # suggestion in the prompt. S11: modify tools measure a
            # drag distance from the RAW cursor — snapping the
            # cursor onto the chain/corner would zero the
            # measurement (probed 2026-12-07: the midpoint snap
            # pulled an Offset drag onto the chain). The click path
            # already skips snap for these tools; the hover path
            # matches it. S12: the modify tools measure a drag
            # from the raw cursor too (pattern spacing, sweep
            # angle, scale factor) — same rule.
            snap = None
            try:
                if self._create.get("tool") not in (
                        "Offset", "Fillet", "Chamfer", "Mirror",
                        "RectPattern", "CircPattern", "Move",
                        "Scale", "Copy", "Project"):
                    # S13: Project is in the no-snap list — the
                    # stock handler owns the picks, so the clone's
                    # snap inference (and its hint in the prompt)
                    # is meaningless there; the Project prompt
                    # stays stable instead.
                    snapped, snap = self._query_snap(sk, cursor_pt)
                    if snapped is not None:
                        cursor_pt = snapped
            except Exception:
                snap = None
            self._update_snap_hint(sk, snap)
            self._update_arc_sweep(sk, cursor_pt)
            fields = self._create_fields(sk, cursor_pt)
            try:
                if not box.isVisible():
                    # S4: the box hides on a degenerate click-time
                    # refresh (the cursor == the anchor, e.g. the
                    # 3-point circle's 2nd click) and the tick could
                    # never re-show it. Re-show once the live cursor
                    # gives non-empty fields.
                    if fields:
                        self._refresh_create_box(sk, cursor_pt)
                    return
                # S4: the field SET can change mid-phase (the 3-point
                # arc gains its Radius once the cursor leaves the 2nd
                # point) but set_live_values only updates fields
                # already shown — rebuild when the key set differs,
                # unless the user is typing in a field right now.
                try:
                    shown = set(getattr(box, "_fields", {}) or {})
                except Exception:
                    shown = set()
                live_keys = {f[0] for f in (fields or [])}
                if shown != live_keys:
                    fw = QtWidgets.QApplication.focusWidget()
                    typing = False
                    try:
                        for _ent in (getattr(box, "_fields", {})
                                     or {}).values():
                            if fw is not None and fw is _ent[1]:
                                typing = True
                                break
                    except Exception:
                        typing = False
                    if not typing:
                        self._refresh_create_box(sk, cursor_pt)
                        return
            except Exception:
                pass
            try:
                box.set_live_values(fields)
            except Exception:
                pass
            try:
                qpt = _live_cursor_qt(self._last_mouse_qt)
                if qpt is not None:
                    box.move_near(qpt)
            except Exception:
                pass

        def _on_create_box_commit(self, values):
            """Enter in the create-tool overlay: place the geometry
            from the typed values directly (no synthetic click — the
            clone tools create geometry via the App API, unlike the
            stock-tool drag overlay)."""
            if self._create is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            create = self._create
            tool = create["tool"]
            # S12: prefer the recorded (position, viewport) pair —
            # the tick's source — over the live cursor: under QTest
            # the live cursor is frozen at the last move, and after
            # a click with no intervening move the recorded pair IS
            # the click point (recorded on press, above). The live
            # cursor is the fallback when no move or press was ever
            # recorded; _last_cursor_pt is the last resort.
            cursor_pt = None
            try:
                cursor_pt = _recorded_cursor_sketch_point(
                    sk, self._last_mouse_qt, self._last_mouse_vp)
            except Exception:
                cursor_pt = None
            if cursor_pt is None:
                cursor_pt = _cursor_sketch_point(
                    sk, self._last_mouse_qt)
            if cursor_pt is None:
                # The mouse is not over the canvas (over a dock, or
                # the move never landed — e.g. an off-screen QTest
                # move): fall back to the last good canvas cursor
                # point, so a typed commit still has a direction.
                # Only when there is no last point either does it
                # fall back to the anchor itself — which gives a zero
                # direction, caught below.
                cursor_pt = self._last_cursor_pt
                if cursor_pt is None:
                    cursor_pt = create.get("current_pt")
                    if cursor_pt is None:
                        pts = create.get("pts") or []
                        cursor_pt = pts[0] if pts else None
                if cursor_pt is None:
                    return
            # A cursor point equal to the anchor gives a zero
            # direction: the commit cannot place anything. Warn
            # instead of silently doing nothing.
            # S6: Enter in the spline box finishes the spline — it
            # takes no typed value and needs no cursor direction,
            # so it runs before the anchor check below.
            if tool == "Spline":
                self._finish_spline()
                return
            anchor = create.get("current_pt")
            if anchor is None:
                _pts = create.get("pts") or []
                anchor = _pts[0] if _pts else None
            if anchor is not None and cursor_pt is not None:
                try:
                    if (App.Vector(cursor_pt).sub(
                            App.Vector(anchor))).Length < 1e-9:
                        self._set_create_prompt(
                            "Move the mouse over the canvas to set the "
                            "direction, then press Enter.")
                        return
                except Exception:
                    pass
            typed = dict(values or {})
            try:
                if tool == "Line":
                    start = create.get("current_pt")
                    if start is None:
                        return
                    end = drag_commit_point("Line", start, typed,
                                            cursor_pt)
                    if end is None:
                        return
                    self._create_line_click(sk, end)
                elif tool == "Centreline":
                    # S14 (N2): typed length commits like a Line.
                    pts = create.get("pts") or []
                    if not pts:
                        return
                    end = drag_commit_point("Line", pts[0], typed,
                                            cursor_pt)
                    if end is None:
                        return
                    self._create_centreline_click(sk, end)
                elif tool == "Rectangle":
                    self._create_rect_commit(sk, typed, cursor_pt)
                elif tool == "MidpointLine":
                    pts = create.get("pts") or []
                    if not pts:
                        return
                    end = midline_end(pts[0], typed, cursor_pt)
                    if end is None:
                        return
                    self._create_midline_click(sk, end)
                elif tool == "Circle":
                    self._create_circle_commit(sk, typed, cursor_pt)
                elif tool == "Arc":
                    self._create_arc_commit(sk, typed, cursor_pt)
                elif tool == "Ellipse":
                    self._create_ellipse_commit(sk, typed, cursor_pt)
                elif tool == "Slot":
                    self._create_slot_commit(sk, typed, cursor_pt)
                elif tool == "Polygon":
                    self._create_polygon_commit(sk, typed, cursor_pt)
                elif tool == "Text":
                    self._create_text_commit(sk, typed, cursor_pt)
                elif tool == "Offset":
                    # Enter in the Offset box: the typed Distance
                    # wins; otherwise the live distance at the
                    # cursor. The cursor is also the side point.
                    if create.get("armed") \
                            and create.get("chain") is not None:
                        typed_dist = None
                        try:
                            if "distance" in typed:
                                typed_dist = float(typed["distance"])
                        except Exception:
                            typed_dist = None
                        if typed_dist is not None \
                                and typed_dist > S11_OFFSET_MIN_MM:
                            create["live"] = typed_dist
                        self._commit_offset(sk, cursor_pt)
                elif tool in ("Fillet", "Chamfer"):
                    # Enter in the Fillet/Chamfer box: the typed
                    # Radius/Distance wins; otherwise the live
                    # value at the cursor.
                    if create.get("armed") \
                            and create.get("corner") is not None:
                        key = "radius" if tool == "Fillet" \
                            else "distance"
                        typed_val = None
                        try:
                            if key in typed:
                                typed_val = float(typed[key])
                        except Exception:
                            typed_val = None
                        if typed_val is not None and typed_val > 0:
                            create["live"] = typed_val
                        self._commit_corner(sk, cursor_pt)
                # S12: Mirror, Patterns, Move, Scale, Copy — Enter
                # commits the selection from the typed values (or
                # the live drag values at the cursor).
                elif tool == "Mirror":
                    self._commit_mirror(sk)
                elif tool == "RectPattern":
                    self._commit_rectpattern(sk, cursor_pt, typed)
                elif tool == "CircPattern":
                    self._commit_circpattern(sk, cursor_pt, typed)
                elif tool == "Move":
                    self._commit_move(sk, typed)
                elif tool == "Scale":
                    self._commit_scale(sk, cursor_pt, typed)
                elif tool == "Copy":
                    self._commit_copy(sk, typed)
            except Exception as exc:  # noqa: BLE001 - report, stay live
                App.Console.PrintWarning(
                    "Modern %s: typed value failed (%s)\n" % (tool, exc))

        def _create_circle_commit(self, sk, typed, cursor_pt):
            """Enter in the Circle overlay: complete the current phase
            from the typed values."""
            create = self._create
            variant = create.get("variant", "center-diameter")
            pts = create.get("pts") or []
            typed = dict(typed or {})

            def _typed_diameter():
                try:
                    if "diameter" in typed:
                        return float(typed["diameter"])
                except Exception:
                    pass
                return None

            if variant == "center-diameter":
                if not pts:
                    return
                rim = circle_center_point(pts[0], typed, cursor_pt)
                if rim is None:
                    return
                self._place_circle(sk, "center-diameter", pts[0], rim,
                                   diameter=_typed_diameter())
                create["pts"] = []
            elif variant == "2-point":
                if not pts:
                    return
                p2 = circle_2point_second(pts[0], typed, cursor_pt)
                if p2 is None:
                    return
                self._place_circle(sk, "2-point", pts[0], p2,
                                   diameter=_typed_diameter())
                create["pts"] = []
            elif variant == "3-point":
                if len(pts) == 0:
                    return
                if len(pts) == 1:
                    p2 = circle_2point_second(pts[0], typed, cursor_pt)
                    if p2 is None:
                        return
                    self._create_circle_click(sk, p2)
                else:
                    # No editable fields in the third-point phase:
                    # Enter places the third point at the cursor.
                    self._create_circle_click(sk, cursor_pt)
            else:  # 2-tangent
                lines = create.get("lines") or []
                if len(lines) < 2:
                    return
                l1 = line_point_dir(sk, lines[0])
                l2 = line_point_dir(sk, lines[1])
                if l1 is None or l2 is None:
                    return
                if "radius" in typed:
                    try:
                        r = float(typed["radius"])
                    except Exception:
                        return
                    center = tangent_circle_center(l1, l2, r, cursor_pt)
                    if center is None:
                        self._set_create_prompt(
                            "No tangent circle of that radius exists "
                            "for these lines.")
                        return
                else:
                    preview = tangent_circle_preview(l1, l2, cursor_pt)
                    if preview is None:
                        return
                    center, r = preview
                self._place_circle(sk, "2-tangent", lines[0], lines[1],
                                   center, r)
                create["lines"] = []
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_arc_commit(self, sk, typed, cursor_pt):
            """Enter in the Arc overlay: complete the current phase
            from the typed values."""
            create = self._create
            variant = create.get("variant", "3-point")
            pts = create.get("pts") or []
            typed = dict(typed or {})
            if variant == "3-point":
                if len(pts) == 0:
                    return
                if len(pts) == 1:
                    end = arc_3point_end(pts[0], typed, cursor_pt)
                    if end is None:
                        return
                    self._create_arc_click(sk, end)
                else:
                    if "radius" in typed:
                        try:
                            apex = arc_apex_from_radius(
                                pts[0], pts[1], float(typed["radius"]),
                                cursor_pt)
                        except Exception:
                            apex = None
                        if apex is None:
                            self._set_create_prompt(
                                "That radius is smaller than half the "
                                "chord — pick a larger radius.")
                            return
                        self._create_arc_click(sk, apex)
                    else:
                        self._create_arc_click(sk, cursor_pt)
            elif variant == "center-point":
                if len(pts) == 0:
                    return
                if len(pts) == 1:
                    start = arc_center_start(pts[0], typed, cursor_pt)
                    if start is None:
                        return
                    self._create_arc_click(sk, start)
                else:
                    if "angle" in typed:
                        try:
                            ang = float(typed["angle"])
                        except Exception:
                            return
                        sweep = create.get("arc_sweep") or 0.0
                        sign = 1.0 if sweep >= 0.0 else -1.0
                        end = arc_center_end(
                            pts[0], pts[1],
                            sign * _math.radians(ang))
                        if end is None:
                            return
                        self._create_arc_click(sk, end)
                    else:
                        self._create_arc_click(sk, cursor_pt)
            else:  # tangent
                pick = create.get("tangent_pick")
                if pick is None:
                    return
                got = tangent_arc_start_dir(sk, pick[0], pick[1])
                if got is None:
                    return
                start, tangent = got
                end = tangent_arc_end(start, tangent, typed, cursor_pt)
                if end is None:
                    return
                self._create_arc_click(sk, end)
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_rect_commit(self, sk, typed, cursor_pt):
            """Enter in the Rectangle overlay: complete the current
            phase from the typed values."""
            create = self._create
            variant = create.get("variant", "2-point")
            pts = create.get("pts") or []
            if variant == "2-point":
                if not pts:
                    return
                end = drag_commit_point("Rectangle", pts[0], typed,
                                        cursor_pt)
                if end is None:
                    return
                self._create_rect_click(sk, end)
            elif variant == "3-point":
                if len(pts) == 0:
                    return
                if len(pts) == 1:
                    p2 = rect_3point_phase1_point(pts[0], typed,
                                                  cursor_pt)
                    if p2 is None:
                        return
                    self._create_rect_click(sk, p2)
                else:
                    p3 = rect_3point_phase2_point(pts[0], pts[1],
                                                  typed, cursor_pt)
                    if p3 is None:
                        return
                    self._create_rect_click(sk, p3)
            else:  # center
                if not pts:
                    return
                corner = rect_center_corner(pts[0], typed, cursor_pt)
                if corner is None:
                    return
                self._create_rect_click(sk, corner)

        def _create_ellipse_commit(self, sk, typed, cursor_pt):
            """Enter in the Ellipse overlay: complete the current
            phase from the typed values."""
            create = self._create
            pts = create.get("pts") or []
            typed = dict(typed or {})
            if len(pts) == 0:
                return
            if len(pts) == 1:
                major_pt = ellipse_phase1_point(pts[0], typed,
                                                cursor_pt)
                if major_pt is None:
                    return
                # Remember a typed Major: the phase-2 click places
                # the ellipse, and the dimension must survive it
                # (the click path alone cannot know it was typed).
                if "major" in typed:
                    try:
                        create["typed_major"] = float(typed["major"])
                    except Exception:
                        create["typed_major"] = None
                self._create_ellipse_click(sk, major_pt)
            else:
                if "minor" in typed:
                    minor_pt = ellipse_phase2_point(
                        pts[0], pts[1], typed, cursor_pt)
                    if minor_pt is None:
                        return
                    out = self._place_ellipse(
                        sk, pts[0], pts[1], minor_pt,
                        major=create.get("typed_major"),
                        minor=float(typed["minor"]))
                    if out is None:
                        return
                    create["pts"] = []
                    create["typed_major"] = None
                else:
                    self._create_ellipse_click(sk, cursor_pt)
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_slot_commit(self, sk, typed, cursor_pt):
            """Enter in the Slot overlay: complete the current phase
            from the typed values."""
            create = self._create
            variant = create.get("variant", "center-to-center")
            pts = create.get("pts") or []
            typed = dict(typed or {})
            if len(pts) == 0:
                return
            if len(pts) == 1:
                p2 = slot_phase2_point(pts[0], typed, cursor_pt)
                if p2 is None:
                    return
                self._create_slot_click(sk, p2)
            else:
                if "width" in typed:
                    try:
                        w = float(typed["width"])
                    except Exception:
                        return
                    if w < 1e-9:
                        return
                    r = w / 2.0
                    if slot_centers(variant, pts[0], pts[1], r) is None:
                        self._set_create_prompt(
                            "That width is too large for this length "
                            "— type a smaller width or a longer slot.")
                        return
                    self._place_slot(sk, variant, pts[0], pts[1], r,
                                     width=w)
                    create["pts"] = []
                else:
                    self._create_slot_click(sk, cursor_pt)
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_polygon_commit(self, sk, typed, cursor_pt):
            """Enter in the Polygon overlay: complete the placement
            from the typed Radius."""
            create = self._create
            pts = create.get("pts") or []
            typed = dict(typed or {})
            if not pts:
                return
            sides = create.get("sides", 6)
            inscribed = create.get("variant", "inscribed") == "inscribed"
            if "radius" in typed:
                try:
                    r = float(typed["radius"])
                except Exception:
                    return
                if r < 1e-9:
                    return
                point = polygon_point(pts[0], typed, cursor_pt)
                if point is None:
                    return
                out = self._place_polygon(sk, pts[0], point, sides,
                                          inscribed, radius=r)
                if out is None:
                    return
                create["pts"] = []
            else:
                self._create_polygon_click(sk, cursor_pt)
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        def _create_text_commit(self, sk, typed, cursor_pt):
            """Enter in the Text overlay: commit the typed text at
            the anchor. Empty text is refused (read_typed marks it
            invalid, so the box refuses the commit itself — this is
            the fallback). The tool stays active for the next text."""
            create = self._create
            pts = create.get("pts") or []
            typed = dict(typed or {})
            if create.get("phase") != 1 or not pts:
                return
            text = typed.get("text")
            if text is None or not str(text).strip():
                self._set_create_prompt(
                    "Type the text first, then press Enter.")
                return
            height = typed.get("height")
            try:
                height = float(height) if height is not None else 10.0
            except Exception:
                height = 10.0
            out = self._place_text(sk, pts[0], str(text),
                                   height=height)
            if out is None:
                self._set_create_prompt(
                    "Could not place that text — the font may be "
                    "unavailable. Try again or pick another text.")
                return
            create["pts"] = []
            create["phase"] = 0
            self._refresh_create_box(sk, cursor_pt)
            self._set_create_prompt(self._create_prompt_text())

        # -- drag overlay ---------------------------------------------------
        def _box_widget(self):
            try:
                if self._box is not None:
                    self._box.objectName()
                    return self._box
            except Exception:
                self._box = None
            try:
                gl = _gl_widget()
                if gl is None:
                    return None
                self._box = DimensionValueBox(gl)
                self._box.on_commit = _dimension_box_commit_from_gui
                self._box.on_cancel = _dimension_box_cancel_from_gui
                self._box.on_live_change = self._on_box_live_change
                return self._box
            except Exception:
                return None

        def _begin_drag(self, tool, pt):
            self._drag = {"tool": tool, "first_pt": pt, "clicks": 1,
                          "phase": "rim" if tool == "Arc" else None}
            # A new drag starts with no recorded mouse position — a
            # stale one from the previous drag would override the
            # live cursor (see _live_cursor_qt).
            self._last_mouse_qt = None
            self._last_mouse_vp = None
            self._refresh_drag_box(None, pt)

        def _drag_fields(self, sk, cursor_pt):
            drag = self._drag
            if drag is None:
                return []
            tool = drag["tool"]
            try:
                if tool == "Arc" and drag.get("phase") == "apex":
                    rim1 = drag["first_pt"]
                    rim2 = drag.get("rim2")
                    if rim2 is None:
                        return []
                    return drag_arc_apex_values(rim1, rim2, cursor_pt)
                return drag_live_values(tool, drag["first_pt"], cursor_pt)
            except Exception:
                return []

        def _drag_title(self):
            drag = self._drag
            if drag is None:
                return ""
            tool = drag["tool"]
            if tool == "Rectangle":
                return "Rectangle — drag the second corner, or type W x H"
            if tool == "Line":
                return "Line — drag the end point, or type a length"
            if tool == "Arc":
                if drag.get("phase") == "apex":
                    return "Arc — click the apex (chord is set)"
                return "Arc — drag the second rim point, or type a chord"
            return tool

        def _refresh_drag_box(self, sk, cursor_pt, qt_pos=None):
            box = self._box_widget()
            if box is None:
                return
            if self._drag is None:
                box.hide_box()
                return
            fields = self._drag_fields(sk, cursor_pt) \
                if sk is not None else []
            if not fields and sk is None:
                # First click: no cursor value yet — show the fields
                # with the drag start as the live value (0.0).
                drag = self._drag
                fields = drag_live_values(
                    drag["tool"], drag["first_pt"], drag["first_pt"])
            if qt_pos is None:
                qt_pos = _live_cursor_qt(self._last_mouse_qt)
                if qt_pos is None:
                    qt_pos = QtCore.QPoint(0, 0)
            try:
                qpt = QtCore.QPoint(int(qt_pos[0]), int(qt_pos[1]))
            except Exception:
                qpt = QtCore.QPoint(0, 0)
            box.show_for(fields, self._drag_title(),
                         "Enter applies the typed value; Esc leaves "
                         "the drag alone.",
                         qpt, "drag")

        def _drag_cursor_pt(self, sk):
            """Cursor sketch point for the drag overlay/commit.

            Recorded (position, viewport) pair first, live cursor
            fallback -- the S7/S8 pattern the create and constraint
            overlays already use.  Live-first here meant a stale
            system cursor (covering dock ate the move, or the
            cursor simply had not moved since the drag start)
            drove the live W/H and the typed-commit direction.
            _begin_drag clears the recorded pair, so a previous
            drag cannot leak in."""
            try:
                pt = _recorded_cursor_sketch_point(
                    sk, self._last_mouse_qt, self._last_mouse_vp)
            except Exception:
                pt = None
            if pt is None:
                try:
                    pt = _cursor_sketch_point(sk, self._last_mouse_qt)
                except Exception:
                    pt = None
            return pt

        def _update_drag_overlay(self, sk):
            if self._drag is None:
                return
            box = self._box_widget()
            if box is None or not box.isVisible():
                return
            cursor_pt = self._drag_cursor_pt(sk)
            if cursor_pt is None:
                return
            fields = self._drag_fields(sk, cursor_pt)
            try:
                box.set_live_values(fields)
            except Exception:
                pass
            try:
                qpt = _live_cursor_qt(self._last_mouse_qt)
                if qpt is not None:
                    box.move_near(qpt)
            except Exception:
                pass

        def _end_drag(self):
            self._drag = None
            # S7: _end_drag must NOT clear _last_mouse_qt /
            # _last_mouse_vp. The tick calls _end_drag on EVERY
            # tool change (not just when a drag was active), so
            # clearing here wipes the hover position whenever a
            # tool transition lands near a mouse move — the
            # constraint overlay's line-centre hint then never
            # fires (probed 2026-12-07: the Line->None transition
            # after move_to cleared the just-recorded position).
            # The recorded position is independent hover state,
            # not drag state; the _begin_drag clear (drag-start
            # freshness) is the one that guards the drag overlay.
            try:
                if self._box is not None and self._box._mode == "drag":
                    self._box.hide_box()
            except Exception:
                pass

        def _on_box_commit(self, values):
            """Enter in the drag overlay: click the computed point,
            then pin the exact typed values with dimensions."""
            if self._drag is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            drag = dict(self._drag)
            tool = drag["tool"]
            cursor_pt = self._drag_cursor_pt(sk)
            if cursor_pt is None:
                cursor_pt = drag["first_pt"]
            try:
                geo_count = len(sk.Geometry)
            except Exception:
                geo_count = 0
            commit_pt = drag_commit_point(tool, drag["first_pt"], values,
                                          cursor_pt)
            if commit_pt is None:
                return
            global_pt = _sketch_local_to_global(sk, commit_pt)
            qpt = _to_gl_local(global_pt) if global_pt is not None else None
            # Arm the exact dims BEFORE the click: the tick applies
            # them when the geometry appears. Only typed values are
            # pinned (an untyped Enter just clicks at the cursor).
            typed = dict(values or {})
            if typed:
                self._pending_exact = {
                    "tool": tool, "typed": typed,
                    "first_pt": drag["first_pt"],
                    "commit_pt": commit_pt, "geo_count": geo_count}
            else:
                self._pending_exact = None
            self._synthetic_click = True
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass
            if qpt is not None:
                try:
                    from PySide6.QtTest import QTest
                    gl = _gl_widget()
                    if gl is not None:
                        QTest.mouseClick(gl, QtCore.Qt.LeftButton,
                                         QtCore.Qt.NoModifier, qpt)
                except Exception:
                    self._synthetic_click = False
                    self._pending_exact = None
            # The drag ends on the click (the view callback ends it);
            # the Line chain restarts it at the commit point, which is
            # the stock chain behaviour.

        def _on_box_cancel(self):
            # Esc in the overlay: leave the drag alone (the stock tool
            # keeps its own Esc behaviour); just hide the box.
            try:
                if self._box is not None:
                    self._box.hide_box()
            except Exception:
                pass

        def _on_box_live_change(self, values):
            # Edit mode only: every valid keystroke re-solves.
            try:
                edit = getattr(self, "_edit_state", None)
                if edit is None:
                    return
                sk = self.session_sketch()
                if sk is None:
                    return
                value = values.get("value")
                if value is None:
                    return
                # S9b: typing a plain value over a bound dimension
                # unbinds it first — stock setDatum on an
                # expression-bound datum is a silent no-op in effect
                # (the next recompute restores the expression value,
                # probe 2026-12-07), so without the unbind the typed
                # value would look live and then snap back.
                try:
                    if dimension_expression(sk, edit["index"]) is not None:
                        unbind_dimension(sk, edit["index"])
                except Exception:
                    pass
                edit_dimension(sk, edit["index"], float(value))
                try:
                    Gui.updateGui()
                except Exception:
                    pass
            except Exception:
                pass

        def _apply_pending_exact(self, sk):
            pending = self._pending_exact
            self._pending_exact = None
            if pending is None:
                return
            try:
                tool = pending["tool"]
                typed = pending["typed"]
                if tool == "Rectangle":
                    try:
                        w = float(typed.get("width"))
                    except Exception:
                        w = None
                    try:
                        h = float(typed.get("height"))
                    except Exception:
                        h = None
                    if w is None and h is None:
                        return
                    # Only pin the extents the user typed; the other
                    # follows the click. Use the live extent for the
                    # untyped one so the rect is not half-pinned.
                    try:
                        live = drag_live_values(
                            "Rectangle", pending["first_pt"],
                            pending["commit_pt"])
                        live_map = {k: v for k, _l, v, _u, _e in live}
                    except Exception:
                        live_map = {}
                    w = w if w is not None else live_map.get("width")
                    h = h if h is not None else live_map.get("height")
                    if w is not None and h is not None:
                        sk.Document.openTransaction(
                            "Modern Rect Exact Size")
                        try:
                            apply_rect_exact_dims(
                                sk, pending["first_pt"],
                                pending["commit_pt"], float(w), float(h))
                            sk.Document.commitTransaction()
                        except Exception:
                            try:
                                sk.Document.abortTransaction()
                            except Exception:
                                pass
                elif tool == "Line":
                    try:
                        length = float(typed.get("length"))
                    except Exception:
                        return
                    try:
                        geo_id = len(sk.Geometry) - 1
                        if sk.Geometry[geo_id].TypeId \
                                != "Part::GeomLineSegment":
                            return
                    except Exception:
                        return
                    sk.Document.openTransaction("Modern Line Exact Length")
                    try:
                        apply_line_exact_length(sk, geo_id, length)
                        sk.Document.commitTransaction()
                    except Exception:
                        try:
                            sk.Document.abortTransaction()
                        except Exception:
                            pass
                elif tool == "Arc":
                    try:
                        chord = float(typed.get("chord"))
                    except Exception:
                        return
                    try:
                        geo_id = len(sk.Geometry) - 1
                        if sk.Geometry[geo_id].TypeId \
                                != "Part::GeomArcOfCircle":
                            return
                    except Exception:
                        return
                    sk.Document.openTransaction("Modern Arc Exact Chord")
                    try:
                        apply_arc_exact_chord(sk, geo_id, chord)
                        sk.Document.commitTransaction()
                    except Exception:
                        try:
                            sk.Document.abortTransaction()
                        except Exception:
                            pass
            except Exception as exc:  # noqa: BLE001 - report, don't break
                App.Console.PrintWarning(
                    "Modern Dimension: exact value could not be applied "
                    "(%s)\\n" % exc)

        # -- Dimension tool -------------------------------------------------
        def start_dimension_tool(self):
            sk = self.session_sketch()
            if sk is None:
                App.Console.PrintWarning(
                    "Modern Dimension: no sketch in edit\\n")
                return False
            if self._dim is not None:
                return True
            self.cancel_constraint_tool()
            self._end_drag()
            self._dim = {"spec": None, "spec_a": None, "box_open": False,
                         "qt_pos": None, "click_consumed": False}
            try:
                if self._dim_observer is None:
                    self._dim_observer = _DimensionPickObserver(self)
                    Gui.Selection.addObserver(self._dim_observer)
            except Exception:
                pass
            self._set_dim_prompt(
                "Select geometry to dimension — click a line, circle, "
                "arc or point.")
            return True

        def cancel_dimension_tool(self):
            if self._dim is None:
                return
            self._dim = None
            self._dim_pick_queue = []
            try:
                if self._dim_observer is not None:
                    Gui.Selection.removeObserver(self._dim_observer)
            except Exception:
                pass
            self._dim_observer = None
            try:
                if self._box is not None and self._box._mode == "dimension":
                    self._box.hide_box()
            except Exception:
                pass
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.clear_feature_options(owner="clone")
            except Exception:
                pass

        def _set_dim_prompt(self, text):
            try:
                pal = sketch_palette()
                if pal is not None:
                    pal.show_feature_options("Dimension", note=text,
                                             owner="clone")
            except Exception:
                pass

        def queue_dim_pick(self, sub, pnt):
            self._dim_pick_queue.append((sub, pnt))
            if not self._dim_pick_scheduled:
                self._dim_pick_scheduled = True
                try:
                    QtCore.QTimer.singleShot(0, self._process_dim_picks)
                except Exception:
                    self._process_dim_picks()

        def _process_dim_picks(self):
            self._dim_pick_scheduled = False
            while self._dim_pick_queue:
                sub, pnt = self._dim_pick_queue.pop(0)
                try:
                    self._handle_dim_pick(sub, pnt)
                except Exception:
                    continue

        def _handle_dim_pick(self, sub, pnt):
            if self._dim is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            spec = None
            try:
                if isinstance(sub, str) and sub.startswith("Edge"):
                    geo_id = int(sub[4:]) - 1
                    spec = dimension_spec_for_edge(sk, geo_id)
                elif isinstance(sub, str) and sub.startswith("Vertex"):
                    # The pick point is global; nearest_point_ref works
                    # in sketch-local coords.
                    try:
                        local_pnt = sk.Placement.inverse().multVec(
                            App.Vector(pnt)) if pnt is not None else None
                    except Exception:
                        local_pnt = None
                    ref = nearest_point_ref(sk, local_pnt, tolerance=2.0) \
                        if local_pnt is not None else None
                    if ref is not None and ref != (-1, 1):
                        spec = dimension_spec_for_point(sk, ref[0], ref[1])
                    elif ref == (-1, 1):
                        spec = None
            except Exception:
                spec = None
            if spec is None:
                self._set_dim_prompt(
                    "That can't be dimensioned — pick a line, circle, "
                    "arc or point.")
                return
            if self._dim.get("spec_a") is None:
                self._dim["spec_a"] = spec
                self._dim["spec"] = spec
                self._show_dim_box(sk, spec, pnt)
                return
            # Second pick: try a pair; a bad pair keeps the first.
            pair = dimension_spec_for_pair(sk, self._dim["spec_a"], spec)
            if pair is None:
                self._set_dim_prompt(
                    "Those two can't be dimensioned together — pick "
                    "one thing, or two points / two lines.")
                return
            self._dim["spec"] = pair
            self._dim["click_consumed"] = True
            self._show_dim_box(sk, pair, pnt)

        def _show_dim_box(self, sk, spec, pnt):
            box = self._box_widget()
            if box is None:
                return
            value, unit = spec_measured_value(sk, spec)
            if value is None:
                self._set_dim_prompt(
                    "Could not measure that — pick something else.")
                self._dim["spec_a"] = None
                self._dim["spec"] = None
                return
            # Box position: at the pick point (or the cursor).
            qpt = None
            try:
                if pnt is not None:
                    qpt = _to_gl_local(App.Vector(pnt))
                if qpt is None:
                    gl = _gl_widget()
                    qpt = gl.mapFromGlobal(QtGui.QCursor.pos()) \
                        if gl is not None else QtCore.QPoint(100, 100)
            except Exception:
                qpt = QtCore.QPoint(100, 100)
            self._dim["box_open"] = True
            self._dim["qt_pos"] = qpt
            label = spec.get("label", "Dimension")
            box.show_for([("value", label, value, unit, True)],
                         "Dimension — %s" % label,
                         "Type the value, then Enter or click empty "
                         "space to place. Click a second entity for a "
                         "two-entity dimension.",
                         qpt, "dimension")
            self._set_dim_prompt(
                "Type the value, then Enter or click empty space to "
                "place it.")

        def _on_dim_canvas_click(self, px, py):
            """A canvas click while the Dimension tool is active."""
            if self._dim is None:
                return
            if not self._dim.get("box_open"):
                return  # the pick observer owns clicks before the box
            sk = self.session_sketch()
            if sk is None:
                return
            # Clicked near geometry? The selection path owns it (a
            # second pick for a pair). Only empty-space clicks commit.
            try:
                vp = _viewport_size()
                view = Gui.ActiveDocument.ActiveView
                ray = camera_ray(view, px, py, vp[0], vp[1])
                pt = _sketch_plane_hit(sk, ray[0], ray[1]) \
                    if ray is not None else None
                if pt is not None:
                    try:
                        cam_h = None
                        import re as _re
                        m = _re.search(r"height\s+([-+0-9.eE]+)",
                                       view.getCamera())
                        if m:
                            cam_h = float(m.group(1))
                        tol = 5.0 * cam_h / vp[1] if cam_h else 1.0
                    except Exception:
                        tol = 1.0
                    if _point_near_sketch_geometry(sk, pt, tol):
                        return
            except Exception:
                pass
            # Commit, deferred (the pick dispatch runs first).
            if not self._dim_commit_scheduled:
                self._dim_commit_scheduled = True
                try:
                    QtCore.QTimer.singleShot(0, self._process_dim_commit)
                except Exception:
                    self._process_dim_commit()

        def _process_dim_commit(self):
            self._dim_commit_scheduled = False
            if self._dim is None or not self._dim.get("box_open"):
                return
            if self._dim.get("click_consumed"):
                self._dim["click_consumed"] = False
                return
            self._commit_dimension()

        def _offer_driven_dimension(self, verdict, value, spec):
            """Ask whether an over-constraining dimension should be
            created driven instead (S9, Lars's over-constrain offer).

            Returns True when the user picks "Create driven dimension".
            Modern shows the same notification; the dialog is the one
            place the clone uses a modal — the dimension tool cannot
            proceed without the answer. ``verdict`` is the
            ``check_dimension_overconstrains`` dict; ``value`` is the
            typed value.
            """
            try:
                measured, munit = verdict.get("measured", (None, "mm"))
                typed_txt = format_dimension_value(
                    value, spec.get("unit", "mm"))
                if measured is None:
                    measured_txt = "the current value"
                else:
                    measured_txt = format_dimension_value(measured, munit)
                kind = verdict.get("verdict", "overconstrained")
                if kind == "redundant":
                    reason = ("This dimension is already determined by "
                              "the sketch's other constraints — it adds "
                              "nothing new.")
                elif kind == "conflicting":
                    others = verdict.get("other") or []
                    try:
                        sk = self.session_sketch()
                        names = ", ".join(
                            _describe_constraint(sk, o) for o in others)
                    except Exception:
                        names = ""
                    reason = ("This dimension conflicts with %s."
                              % (names if names else
                                 "a dimension that already drives it"))
                elif kind == "overconstrained":
                    reason = ("This dimension over-constrains the "
                              "sketch — the value disagrees with a "
                              "dimension that already drives it.")
                else:
                    reason = ("The solver cannot accept this dimension "
                              "as a driving dimension.")
                text = ("%s\n\nCreate it as a driven (reference) "
                        "dimension instead? It will show the measured "
                        "value %s — your typed %s will not drive the "
                        "geometry."
                        % (reason, measured_txt, typed_txt))
                parent = None
                try:
                    parent = Gui.getMainWindow()
                except Exception:
                    pass
                box = QtWidgets.QMessageBox(parent)
                box.setWindowTitle("Dimension over-constrains the sketch")
                box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
                box.setText(text)
                box.setObjectName("ModernOverconstrainOffer")
                accept = box.addButton(
                    "Create driven dimension",
                    QtWidgets.QMessageBox.ButtonRole.AcceptRole)
                box.addButton("Cancel",
                              QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.setDefaultButton(accept)
                box.exec()
                return box.clickedButton() is accept
            except Exception:
                return False

        def _commit_dimension(self):
            if self._dim is None:
                return
            sk = self.session_sketch()
            if sk is None:
                return
            spec = self._dim.get("spec")
            if spec is None:
                return
            box = self._box_widget()
            value = None
            expr_text = None
            try:
                if box is not None:
                    # S9b: read the raw text first — an expression
                    # ("=width * 2", "width") parses as no number,
                    # so read_typed() alone would silently fall back
                    # to the measured value. Expression-shaped text
                    # is resolved here, before any transaction, and
                    # fails loud when the name does not exist.
                    try:
                        raw = box.read_typed_raw()
                        if raw is not None and "value" in raw:
                            text = raw["value"]
                            if expression_is_shaped(text):
                                expr_text = text
                    except Exception:
                        expr_text = None
                    typed = box.read_typed()
                    if typed is not None and "value" in typed:
                        value = typed["value"]
                    elif typed is None:
                        self._set_dim_prompt(
                            "Fix the red value, then press Enter.")
                        return
            except Exception:
                pass
            if expr_text is not None:
                try:
                    _kind, _normalized, eval_value = \
                        resolve_dimension_text(
                            expr_text, sk, spec.get("unit", "mm"))
                    value = eval_value
                except Exception as exc:
                    self._set_dim_prompt(
                        "Could not use %r: %s — pick something else."
                        % (expr_text, exc))
                    self._dim["spec_a"] = None
                    self._dim["spec"] = None
                    self._dim["box_open"] = False
                    try:
                        if box is not None:
                            box.hide_box()
                    except Exception:
                        pass
                    return
            if value is None:
                value, _unit = spec_measured_value(sk, spec)
            if value is None:
                return
            # S9: check BEFORE opening the transaction, so the
            # tentative add+delete in the check leaves no undo step.
            try:
                verdict = check_dimension_overconstrains(
                    sk, spec, float(value))
            except Exception as exc:  # noqa: BLE001 - report, stay live
                self._set_dim_prompt(
                    "Could not place that dimension (%s) — pick "
                    "something else." % exc)
                self._dim["spec_a"] = None
                self._dim["spec"] = None
                self._dim["box_open"] = False
                try:
                    if box is not None:
                        box.hide_box()
                except Exception:
                    pass
                return
            driven = False
            if verdict.get("verdict") != "ok":
                if not self._offer_driven_dimension(
                        verdict, float(value), spec):
                    self._set_dim_prompt(
                        "Dimension not placed — it would over-constrain "
                        "the sketch. Pick something else, or Esc to "
                        "finish.")
                    self._dim["spec_a"] = None
                    self._dim["spec"] = None
                    self._dim["box_open"] = False
                    try:
                        if box is not None:
                            box.hide_box()
                    except Exception:
                        pass
                    return
                driven = True
            try:
                sk.Document.openTransaction(
                    "Modern Dimension (driven)" if driven
                    else "Modern Dimension")
                try:
                    if driven:
                        idx = apply_dimension_driven(
                            sk, spec, float(value))
                    else:
                        idx = apply_dimension(sk, spec, float(value))
                    # S9b: bind the expression inside the same
                    # transaction, so one undo removes the dimension
                    # and its binding together. A bind failure aborts
                    # the whole placement — nothing is left half-bound.
                    if expr_text is not None and not driven:
                        bind_dimension_to_expression(sk, idx, expr_text)
                    sk.Document.commitTransaction()
                except Exception:
                    try:
                        sk.Document.abortTransaction()
                    except Exception:
                        pass
                    raise
            except Exception as exc:  # noqa: BLE001 - report, stay live
                self._set_dim_prompt(
                    "Could not place that dimension (%s) — pick "
                    "something else." % exc)
                self._dim["spec_a"] = None
                self._dim["spec"] = None
                self._dim["box_open"] = False
                try:
                    if box is not None:
                        box.hide_box()
                except Exception:
                    pass
                return
            try:
                if box is not None:
                    box.hide_box()
            except Exception:
                pass
            self._dim["spec_a"] = None
            self._dim["spec"] = None
            self._dim["box_open"] = False
            if driven:
                measured, munit = verdict.get("measured", (value, "mm"))
                driven_note = ""
                if expr_text is not None:
                    # A driven (reference) dimension cannot be bound
                    # to a parameter — stock refuses it. The dimension
                    # was placed with the evaluated value; say so.
                    driven_note = (" The %r binding was dropped: a "
                                   "driven dimension cannot be bound "
                                   "to a parameter." % expr_text)
                self._set_dim_prompt(
                    "Driven (reference) dimension placed: %s — it "
                    "shows the measured value.%s Select the next "
                    "geometry, or Esc to finish."
                    % (format_dimension_value(measured, munit)
                       if measured is not None
                       else format_dimension_value(
                           value, spec.get("unit", "mm")),
                       driven_note))
            elif expr_text is not None:
                self._set_dim_prompt(
                    "Dimension placed, bound to %s: %s — select the "
                    "next geometry, or Esc to finish."
                    % (expr_text,
                       format_dimension_value(value,
                                              spec.get("unit", "mm"))))
            else:
                self._set_dim_prompt(
                    "Dimension placed: %s — select the next geometry, or "
                    "Esc to finish."
                    % format_dimension_value(value, spec.get("unit", "mm")))

        # -- double-click datum editor --------------------------------------
        def _nearest_datum_anchor(self, qt_pos):
            """(index, distance_px) of the nearest dimensional datum
            anchor to a GL-local Qt point, driving or driven — or
            (None, None). Shared by the double-click editor, the
            right-click menu and the toggle command (S9)."""
            sk = self.session_sketch()
            if sk is None:
                return (None, None)
            try:
                raw = _qt_to_raw_viewport(qt_pos)
                view = Gui.ActiveDocument.ActiveView
                best = None
                best_d = None
                for idx in all_dimensional_constraint_indices(sk):
                    anchor = dimension_anchor(sk, idx)
                    if anchor is None:
                        continue
                    proj = _project_to_raw_viewport(view, anchor)
                    if proj is None:
                        continue
                    ax, ay = proj
                    d = ((ax - raw[0]) ** 2 + (ay - raw[1]) ** 2) ** 0.5
                    if best_d is None or d < best_d:
                        best_d = d
                        best = idx
                return (best, best_d)
            except Exception:
                return (None, None)

        def _toggle_datum_driving(self, index, qt_pos):
            """Toggle a dimension's driving state from the editor or
            the right-click menu (S9). On success the editor re-opens
            in its new state; on Lars's error the message lands in
            the box hint and the editor stays open. Returns True on
            success."""
            sk = self.session_sketch()
            if sk is None:
                return False
            try:
                new_driving, error = toggle_dimension_driving(sk, index)
            except Exception as exc:
                new_driving, error = None, str(exc)
            if new_driving is None:
                try:
                    box = self._box_widget()
                    if box is not None and box.isVisible():
                        box.set_hint(
                            "Could not make it %s: %s"
                            % ("driving"
                               if not dimension_is_driving(sk, index)
                               else "driven",
                               error or "unknown error"))
                except Exception:
                    pass
                try:
                    self._set_dim_prompt(
                        "Could not toggle driving: %s" % (error or ""))
                except Exception:
                    pass
                return False
            try:
                self._close_datum_editor(restore=False, commit=False)
            except Exception:
                pass
            try:
                Gui.updateGui()
            except Exception:
                pass
            try:
                if qt_pos is not None:
                    self._try_open_datum_editor(qt_pos)
            except Exception:
                pass
            try:
                self._set_dim_prompt(
                    "Dimension #%d is now %s."
                    % (index + 1,
                       "driving" if new_driving
                       else "driven (reference)"))
            except Exception:
                pass
            return True

        def toggle_driving_at_cursor(self):
            """Toggle the dimension nearest the recorded cursor
            position (S9, the Modern_ToggleDimensionDriving command).
            Returns (index, new_driving, error); the caller reports.
            """
            sk = self.session_sketch()
            if sk is None:
                return (None, None, "no sketch in edit")
            try:
                qt_pos = getattr(self, "_last_mouse_qt", None)
                if qt_pos is None:
                    return (None, None,
                            "move the cursor over a dimension first")
                index, dist = self._nearest_datum_anchor(qt_pos)
                if index is None or dist is None \
                        or dist > self._DATUM_PICK_PX:
                    return (None, None,
                            "no dimension under the cursor — move it "
                            "over a dimension and try again")
                new_driving, error = toggle_dimension_driving(sk, index)
                return (index, new_driving, error)
            except Exception as exc:
                return (None, None, str(exc))

        def _show_dimension_menu(self, qt_pos):
            """Right-click dimension menu at a GL-local Qt point (S9).

            Returns True when the menu was shown (the event is then
            swallowed). The menu offers the driving/driven toggle for
            the dimension under the cursor plus Edit dimension; it
            only appears near a datum anchor.
            """
            sk = self.session_sketch()
            if sk is None:
                return False
            index, dist = self._nearest_datum_anchor(qt_pos)
            if index is None or dist is None \
                    or dist > self._DATUM_PICK_PX:
                return False
            try:
                driving = dimension_is_driving(sk, index)
            except Exception:
                driving = True
            try:
                value, unit = dimension_current_value(sk, index)
                label = ("%s %s" % (
                    _describe_constraint(sk, index),
                    format_dimension_value(value, unit)
                    if value is not None else "")).strip()
            except Exception:
                label = "Dimension #%d" % (index + 1)
            menu = QtWidgets.QMenu()
            menu.setObjectName("ModernDimensionMenu")
            title = menu.addAction(label)
            title.setEnabled(False)
            menu.addSeparator()
            toggle = menu.addAction(
                "Make driven (reference)" if driving else "Make driving")
            toggle.setObjectName("ModernDimensionMenuToggle")
            edit = menu.addAction("Edit dimension")
            edit.setObjectName("ModernDimensionMenuEdit")
            try:
                gl = _gl_widget()
                global_pos = gl.mapToGlobal(qt_pos) \
                    if gl is not None else QtGui.QCursor.pos()
            except Exception:
                global_pos = QtGui.QCursor.pos()
            picked = menu.exec(global_pos)
            if picked is toggle:
                self._toggle_datum_driving(index, qt_pos)
            elif picked is edit:
                self._try_open_datum_editor(qt_pos)
            return True

        def _try_open_datum_editor(self, qt_pos):
            sk = self.session_sketch()
            if sk is None:
                return False
            if self._dim is not None:
                return False
            if self._drag is not None:
                return False
            try:
                if active_sketch_tool() is not None:
                    return False
            except Exception:
                pass
            try:
                best, best_d = self._nearest_datum_anchor(qt_pos)
                if best is None or best_d is None \
                        or best_d > self._DATUM_PICK_PX:
                    return False
                value, unit = dimension_current_value(sk, best)
                if value is None:
                    return False
                box = self._box_widget()
                if box is None:
                    return False
                # S9: a driven dimension renders as reference and its
                # value is read-only — stock setDatum on a driven
                # constraint is a silent no-op, so the editor must
                # not pretend to edit it. It offers "Make driving"
                # instead; a driving dimension offers "Make driven".
                try:
                    driving = dimension_is_driving(sk, best)
                except Exception:
                    driving = True
                # S9b: record the binding the editor opened on, so
                # Esc restores it and Enter can change it.
                try:
                    original_expr = dimension_expression(sk, best)
                except Exception:
                    original_expr = None
                self._edit_state = {"index": best, "original": value,
                                    "unit": unit, "driven": not driving,
                                    "original_expr": original_expr}
                if driving:
                    if original_expr:
                        hint = (
                            "Bound to %s — edit the expression, or "
                            "type a plain value to unbind. Enter "
                            "commits, Esc restores the binding."
                            % display_expression(original_expr,
                                                 sk.Document))
                    else:
                        hint = (
                            "Type a value — it applies live. Enter "
                            "commits, Esc restores %s. Type =name or "
                            "=expression to bind a parameter."
                            % format_dimension_value(value, unit))
                    box.show_for(
                        [("value", "Value", value, unit, True)],
                        "Edit dimension",
                        hint,
                        qt_pos, "edit",
                        actions=[("Make driven (reference)",
                                  lambda: self._toggle_datum_driving(
                                      best, qt_pos))])
                    # S9b: show the expression as the field text, not
                    # the evaluated value — the user edits the binding.
                    # setText clears the select-all show_for() did, so
                    # select it again: without this the user's first
                    # keystroke appends to "=width" instead of
                    # replacing it (gate run 1: "=width=nosuch * 2").
                    if original_expr:
                        try:
                            _lab, edit = box._fields["value"]
                            edit.setText(
                                "=" + display_expression(
                                    original_expr, sk.Document))
                            edit.setFocus()
                            edit.selectAll()
                        except Exception:
                            pass
                else:
                    box.show_for(
                        [("value", "Value (reference)", value, unit,
                          False)],
                        "Reference dimension",
                        "Driven (reference) — it shows the measured "
                        "value %s. Make it driving to edit it."
                        % format_dimension_value(value, unit),
                        qt_pos, "edit",
                        actions=[("Make driving",
                                  lambda: self._toggle_datum_driving(
                                      best, qt_pos))])
                return True
            except Exception:
                return False

        def _close_datum_editor(self, restore, commit=True):
            """Close the datum editor.

            ``restore`` (Esc): put back the original value AND the
            original binding. ``commit`` (Enter): apply the field's
            expression binding, if it holds one. The driving toggle
            closes with commit=False — it re-opens the editor itself
            in the new state, and a bind there would fight the
            toggle (a driven dimension cannot hold an expression).
            """
            try:
                edit = getattr(self, "_edit_state", None)
                # S9: a driven dimension has no editable value to
                # restore — the datum is the measured value.
                if edit is not None:
                    sk = self.session_sketch()
                    if sk is not None:
                        if restore:
                            # S9b: restore the original value AND the
                            # original binding (Esc undoes a rebind
                            # too, not just a value change).
                            orig_expr = edit.get("original_expr")
                            if orig_expr:
                                try:
                                    bind_dimension_to_expression(
                                        sk, edit["index"], orig_expr)
                                except Exception:
                                    pass
                            elif not edit.get("driven"):
                                try:
                                    edit_dimension(
                                        sk, edit["index"],
                                        float(edit["original"]))
                                except Exception:
                                    pass
                        else:
                            # S9b: commit — the field may hold an
                            # expression. A plain value was already
                            # applied live (unbinding first); an
                            # expression binds now. A bind failure
                            # restores the original state and says so
                            # in the prompt — the dimension is left
                            # exactly as the editor found it. Skipped
                            # when commit=False (the driving toggle's
                            # close-and-reopen).
                            if not commit:
                                pass
                            else:
                                try:
                                    box = self._box
                                    raw = box.read_typed_raw() \
                                        if box is not None else {}
                                    text = (raw or {}).get("value")
                                except Exception:
                                    text = None
                                if text is not None \
                                        and str(text).strip() != "" \
                                        and expression_is_shaped(text):
                                    try:
                                        bind_dimension_to_expression(
                                            sk, edit["index"], text)
                                    except Exception as exc:
                                        try:
                                            orig_expr = edit.get(
                                                "original_expr")
                                            if orig_expr:
                                                bind_dimension_to_expression(
                                                    sk, edit["index"],
                                                    orig_expr)
                                            elif not edit.get("driven"):
                                                edit_dimension(
                                                    sk, edit["index"],
                                                    float(edit["original"]))
                                        except Exception:
                                            pass
                                        try:
                                            self._set_dim_prompt(
                                                "Could not bind %r: %s — "
                                                "the dimension is unchanged."
                                                % (text, exc))
                                        except Exception:
                                            pass
                self._edit_state = None
            except Exception:
                pass
            try:
                if self._box is not None and self._box._mode == "edit":
                    self._box.hide_box()
            except Exception:
                pass


_DIMENSION_MANAGER = None


def dimension_manager():
    """The live S2 manager (singleton, created on first use)."""
    global _DIMENSION_MANAGER
    if _DIMENSION_MANAGER is None and QtWidgets is not None:
        _DIMENSION_MANAGER = SketchDimensionManager()
    return _DIMENSION_MANAGER


def _dimension_box_commit_from_gui(values):
    """Box commit dispatcher: routes to the create, drag or dimension flow."""
    try:
        manager = dimension_manager()
        if manager is None:
            return
        if manager._create is not None:
            manager._on_create_box_commit(values)
            return
        if manager._drag is not None:
            manager._on_box_commit(values)
            return
        if manager._dim is not None and manager._dim.get("box_open"):
            manager._commit_dimension()
            return
        if getattr(manager, "_edit_state", None) is not None:
            manager._close_datum_editor(restore=False)
    except Exception:
        pass


def _dimension_box_cancel_from_gui():
    """Box cancel dispatcher (Esc in the box)."""
    try:
        manager = dimension_manager()
        if manager is None:
            return
        if getattr(manager, "_edit_state", None) is not None:
            manager._close_datum_editor(restore=True)
            return
        if manager._dim is not None and manager._dim.get("box_open"):
            # Esc cancels the current pick, the tool stays active.
            manager._dim["spec_a"] = None
            manager._dim["spec"] = None
            manager._dim["box_open"] = False
            try:
                if manager._box is not None:
                    manager._box.hide_box()
            except Exception:
                pass
            manager._set_dim_prompt(
                "Select geometry to dimension — click a line, circle, "
                "arc or point.")
            return
        manager._on_box_cancel()
    except Exception:
        pass


class ModernDimensionCommand:
    """Modern Dimension tool (S2): pick an entity, type the value
    in the box at the cursor, Enter or click empty space to place —
    the placed dimension drives the geometry at once. No modal."""

    def GetResources(self):
        return {
            "MenuText": "Modern Dimension…",
            "Pixmap": "Constraint_Distance",
            "ToolTip": "Dimension a sketch entity in-canvas: pick a "
                       "line, circle, arc or point (or two for a "
                       "distance / angle), type the value at the "
                       "cursor, Enter or click empty space to place. "
                       "Double-click a placed dimension to edit it.",
        }

    def IsActive(self):
        if Gui is None:
            return False
        try:
            if sketch_in_edit() is None:
                return False
        except Exception:
            return False
        # NOTE: no activeTaskDialog check here, unlike
        # ModernCreateSketchCommand — the sketch edit itself IS a task
        # dialog, and this tool runs inside it. Guided panels are the
        # only dialogs that block it.
        try:
            import ModernDisplayGuided as _Guided
            if _Guided.guided_panel_open():
                return False
        except Exception:
            pass
        try:
            manager = dimension_manager()
            if manager is not None and manager.dim_tool_active():
                return False
        except Exception:
            pass
        return True

    def Activated(self):
        try:
            manager = dimension_manager()
            if manager is None:
                return
            manager.start()
            manager.start_dimension_tool()
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintError(
                "Modern Dimension: could not start (%s)\\n" % exc)


class ModernToggleDimensionDrivingCommand:
    """Toggle a dimension driving/driven (S9): the dimension under
    the cursor flips between driving and driven (reference). The
    driven -> driving flip follows Lars's rule — when another
    dimension already drives that DoF the toggle is refused and the
    dimension stays driven. Same handler as the right-click menu
    and the datum editor's toggle button."""

    def GetResources(self):
        return {
            "MenuText": "Modern Toggle Dimension Driving…",
            "Pixmap": "Sketcher_ToggleConstraint",
            "ToolTip": "Toggle the dimension under the cursor between "
                       "driving and driven (reference). A driven "
                       "dimension shows the measured value; making it "
                       "driving again is refused when another dimension "
                       "already drives it.",
        }

    def IsActive(self):
        if Gui is None:
            return False
        try:
            if sketch_in_edit() is None:
                return False
        except Exception:
            return False
        try:
            import ModernDisplayGuided as _Guided
            if _Guided.guided_panel_open():
                return False
        except Exception:
            pass
        return True

    def Activated(self):
        try:
            manager = dimension_manager()
            if manager is None:
                return
            manager.start()
            index, new_driving, error = \
                manager.toggle_driving_at_cursor()
            if index is None:
                App.Console.PrintWarning(
                    "Modern Toggle Driving: %s\\n" % (error or ""))
                try:
                    manager._set_dim_prompt(
                        "Toggle driving: %s" % (error or ""))
                except Exception:
                    pass
                return
            if new_driving is None:
                App.Console.PrintWarning(
                    "Modern Toggle Driving: %s\\n" % (error or ""))
                try:
                    manager._set_dim_prompt(
                        "Could not toggle driving: %s" % (error or ""))
                except Exception:
                    pass
                return
            try:
                manager._set_dim_prompt(
                    "Dimension #%d is now %s."
                    % (index + 1,
                       "driving" if new_driving
                       else "driven (reference)"))
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintError(
                "Modern Toggle Driving: could not toggle (%s)\\n" % exc)


# ---------------------------------------------------------------------------
# S3 clone create tools — Line, Rectangle, Point, Midpoint Line (GUI only)
# ---------------------------------------------------------------------------

class _ModernCreateToolCommand:
    """Base for the S3 clone create-tool commands. The command only
    starts the tool in the manager; the manager owns the clicks, the
    value box, and the geometry (S3 App builders). Re-activating a
    tool while another create tool runs switches tools (the current
    tool's transaction is committed first); the Dimension tool is
    ended on switch. Guided panels are the only dialogs that block
    these commands — the sketch edit itself is expected.
    """

    _tool = None
    _variant = None
    _menu_text = ""
    _tooltip = ""
    # S14b: the stock pixmap name for this tool (the command owns its
    # icon; the strip and palette read it via the registry).  "" keeps
    # the old text-only menu entry for a tool that sets no icon.
    _pixmap = ""

    def GetResources(self):
        return {"MenuText": self._menu_text, "ToolTip": self._tooltip,
                "Pixmap": self._pixmap}

    def IsActive(self):
        if Gui is None:
            return False
        try:
            if sketch_in_edit() is None:
                return False
        except Exception:
            return False
        try:
            import ModernDisplayGuided as _Guided
            if _Guided.guided_panel_open():
                return False
        except Exception:
            pass
        return True

    def Activated(self):
        try:
            manager = dimension_manager()
            if manager is None:
                return
            manager.start()
            manager.start_create_tool(self._tool, self._variant)
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintError(
                "Modern %s: could not start (%s)\n" % (self._tool, exc))


class ModernLineCommand(_ModernCreateToolCommand):
    _tool = "Line"
    _menu_text = "Modern Line…"
    _pixmap = "Sketcher_CreateLine"
    _tooltip = ("Line chain, click-click: each click adds a segment "
                "and the chain continues. Double-click or Esc ends "
                "the chain. Drag from the last point for a tangent "
                "arc. Near-horizontal/vertical segments snap to the "
                "axis; a start near the origin snaps to it.")


class ModernRectangleCommand(_ModernCreateToolCommand):
    _tool = "Rectangle"
    _variant = "2-point"
    _menu_text = "Modern Rectangle…"
    _pixmap = "Sketcher_CreateRectangle"
    _tooltip = ("Rectangle with 2-Point, 3-Point and Center variants "
                "(Feature Options): click-click, values typed "
                "in-canvas. Auto H/V constraints; a first corner "
                "near the origin snaps to it.")


class ModernPointCommand(_ModernCreateToolCommand):
    _tool = "Point"
    _menu_text = "Modern Point…"
    _pixmap = "Sketcher_CreatePoint"
    _tooltip = ("Place a sketch point with a click. A point near the "
                "origin snaps to it. The tool stays active — Esc to "
                "exit.")


class ModernCentrelineCommand(_ModernCreateToolCommand):
    # S14 (N2): no stock centreline command exists, so the clone
    # builds it as a construction line, click-click.
    _tool = "Centreline"
    _menu_text = "Modern Sketch Centreline…"
    _pixmap = "Sketcher_CreateLine_Constr"
    _tooltip = ("Centreline: click-click a construction line, usable "
                "as a reference for constraints and dimensions. The "
                "tool stays active — Esc to exit.")


class ModernMidpointLineCommand(_ModernCreateToolCommand):
    _tool = "MidpointLine"
    _menu_text = "Modern Midpoint Line…"
    _pixmap = "Sketcher_CreateLine"
    _tooltip = ("Line centred on its midpoint: click the midpoint, "
                "then click an end point — the other end mirrors "
                "about the midpoint (Symmetric). A midpoint near the "
                "origin snaps to it.")


class ModernCircleCommand(_ModernCreateToolCommand):
    _tool = "Circle"
    _variant = "center-diameter"
    _menu_text = "Modern Circle…"
    _pixmap = "Sketcher_CreateCircle"
    _tooltip = ("Circle with Center Diameter, 2-Point, 3-Point and "
                "2-Tangent variants (Feature Options): click-click, "
                "values typed in-canvas. The live value is the "
                "Diameter for Center Diameter / 2-Point; typing a "
                "Diameter adds the dimension automatically.")


class ModernArcCommand(_ModernCreateToolCommand):
    _tool = "Arc"
    _variant = "3-point"
    _menu_text = "Modern Arc…"
    _pixmap = "Sketcher_CreateArc"
    _tooltip = ("Arc with 3-Point, Center Point and Tangent variants "
                "(Feature Options): click-click, values typed "
                "in-canvas. The 3-point apex snaps to an existing "
                "point; the Tangent arc starts from a line or arc "
                "endpoint.")


class ModernEllipseCommand(_ModernCreateToolCommand):
    _tool = "Ellipse"
    _menu_text = "Modern Ellipse…"
    _pixmap = "Sketcher_CreateEllipseByCenter"
    _tooltip = ("Ellipse: click the centre, then the major-axis "
                "point, then the minor-axis point — values typed "
                "in-canvas. The ellipse carries its two construction "
                "axes automatically; the centre snaps to the origin "
                "when near it.")


class ModernSlotCommand(_ModernCreateToolCommand):
    _tool = "Slot"
    _variant = "center-to-center"
    _menu_text = "Modern Slot…"
    _pixmap = "Sketcher_CreateSlot"
    _tooltip = ("Slot with Center to Center, Overall Length and "
                "Center to End variants (Feature Options): click the "
                "two points, then set the width — values typed "
                "in-canvas. The arcs and lines are joined with "
                "tangent constraints.")


class ModernPolygonCommand(_ModernCreateToolCommand):
    _tool = "Polygon"
    _variant = "inscribed"
    _menu_text = "Modern Polygon…"
    _pixmap = "Sketcher_CreateRegularPolygon"
    _tooltip = ("Regular polygon with Inscribed and Circumscribed "
                "variants and a Sides count (Feature Options): click "
                "the centre, then a corner (Inscribed) or an edge "
                "midpoint (Circumscribed) — values typed in-canvas.")


class ModernTextCommand(_ModernCreateToolCommand):
    _tool = "Text"
    _menu_text = "Modern Text…"
    _pixmap = "Sketcher_CreateText"
    _tooltip = ("Sketch text: click the anchor, type the text in "
                "the box at the cursor, Enter to place. The text "
                "height is typed in the same box. The tool stays "
                "active — Esc to exit.")


class ModernSplineCommand(_ModernCreateToolCommand):
    _tool = "Spline"
    _variant = "fit-point"
    _menu_text = "Modern Spline…"
    _pixmap = "Sketcher_CreateBSpline"
    _tooltip = ("Spline with Fit-Point and Control-Point variants "
                "(Feature Options): click-click points, double-click "
                "or Enter to finish. Fit-point splines pass through "
                "every point; control-point splines sit inside the "
                "control polygon. Both have draggable tangent handles "
                "at the endpoints — the handles stay live on the "
                "finished spline until the next spline starts.")


class ModernTrimCommand(_ModernCreateToolCommand):
    _tool = "Trim"
    _menu_text = "Modern Trim…"
    _pixmap = "Sketcher_Trimming"
    _tooltip = ("Trim: click an edge to trim it to the nearest "
                "intersections (a lone edge is removed whole), or "
                "hold and drag across edges to trim each one the "
                "drag crosses. The tool stays active — Esc to exit.")


class ModernExtendCommand(_ModernCreateToolCommand):
    _tool = "Extend"
    _menu_text = "Modern Extend…"
    _pixmap = "Sketcher_Extend"
    _tooltip = ("Extend: click a line or arc near the end to extend "
                "it to the next geometry it meets. The tool stays "
                "active — Esc to exit.")


class ModernBreakCommand(_ModernCreateToolCommand):
    _tool = "Break"
    _menu_text = "Modern Break…"
    _pixmap = "Sketcher_Split"
    _tooltip = ("Break: click a point on an edge to split it there. "
                "The tool stays active — Esc to exit.")


class ModernOffsetCommand(_ModernCreateToolCommand):
    _tool = "Offset"
    _menu_text = "Modern Offset…"
    _pixmap = "Sketcher_Offset"
    _tooltip = ("Offset: click an edge of a connected chain — the "
                "whole chain offsets in one gesture. Drag to set the "
                "distance (the box at the cursor shows it live), "
                "click or Enter to apply, or type a Distance. "
                "Sharp corners by default (Intersection join). "
                "The tool stays active — Esc cancels the offset, "
                "Esc again exits.")


class ModernFilletCommand(_ModernCreateToolCommand):
    _tool = "Fillet"
    # The command name is Modern_SketchFillet, not Modern_Fillet:
    # the guided solid Fillet (P6c) already owns Modern_Fillet,
    # and registering this one under the same name made
    # Gui.runCommand("Modern_Fillet") run the guided panel — which
    # fails with "Active task dialog found" during a sketch edit.
    _menu_text = "Modern Sketch Fillet…"
    _pixmap = "Sketcher_CreateFillet"
    _tooltip = ("Sketch fillet: click a corner between two lines — "
                "drag to set the radius (the box at the cursor shows "
                "it live), click or Enter to apply, or type a "
                "Radius. Lines only in this version; an oversized "
                "radius is refused with the maximum. The tool stays "
                "active — Esc cancels the fillet, Esc again exits.")


class ModernChamferCommand(_ModernCreateToolCommand):
    _tool = "Chamfer"
    # See ModernFilletCommand: the guided solid Chamfer (P6d)
    # owns Modern_Chamfer, so this sketch tool registers as
    # Modern_SketchChamfer.
    _menu_text = "Modern Sketch Chamfer…"
    _pixmap = "Sketcher_CreateChamfer"
    _tooltip = ("Sketch chamfer: click a corner between two lines — "
                "drag to set the distance (the box at the cursor "
                "shows it live), click or Enter to apply, or type a "
                "Distance. Lines only in this version; an oversized "
                "distance is refused with the maximum. The tool "
                "stays active — Esc cancels the chamfer, Esc again "
                "exits.")


# ---------------------------------------------------------------------------
# S12: Mirror, Patterns, Move, Scale, Copy — modify tools III
# ---------------------------------------------------------------------------

class ModernSketchMirrorCommand(_ModernCreateToolCommand):
    _tool = "Mirror"
    _menu_text = "Modern Sketch Mirror…"
    _pixmap = "Sketcher_MirrorSketch"
    _tooltip = ("Mirror: click a line to mirror about, click "
                "geometry to mirror, Enter mirrors the selection. "
                "Add Symmetric constraints is on by default — the "
                "mirror then follows the original, so long as the "
                "mirror line itself is constrained. The tool stays "
                "active — Esc exits.")


class ModernSketchRectPatternCommand(_ModernCreateToolCommand):
    _tool = "RectPattern"
    _menu_text = "Modern Sketch Rectangular Pattern…"
    _pixmap = "Sketcher_RectangularArray"
    _tooltip = ("Rectangular pattern: click geometry to pattern, "
                "drag to set the column spacing and direction, "
                "Enter patterns the selection as a live parametric "
                "array (Columns, Rows and Spacing in the box; a "
                "negative Row Spacing flips the rows to the other "
                "side). The tool stays active — Esc exits.")


class ModernSketchCircPatternCommand(_ModernCreateToolCommand):
    _tool = "CircPattern"
    _menu_text = "Modern Sketch Circular Pattern…"
    _pixmap = "Sketcher_PolarArray"
    _tooltip = ("Circular pattern: click the centre, click "
                "geometry to pattern, drag to sweep the total "
                "angle, Enter patterns the selection. Copies are "
                "fixed once placed \u2014 the count cannot be "
                "edited later. The tool stays active \u2014 Esc "
                "exits.")


class ModernSketchMoveCommand(_ModernCreateToolCommand):
    _tool = "Move"
    _menu_text = "Modern Sketch Move…"
    _pixmap = "Sketcher_Move"
    _tooltip = ("Move: drag geometry to move it, or click one and "
                "type dX/dY and press Enter. Constrained ends "
                "resist the move. The tool stays active \u2014 Esc "
                "exits.")


class ModernSketchScaleCommand(_ModernCreateToolCommand):
    _tool = "Scale"
    _menu_text = "Modern Sketch Scale…"
    _pixmap = "Sketcher_Scale"
    _tooltip = ("Scale: click the base point, click geometry to "
                "scale, drag to set the factor, Enter scales the "
                "selection. Scaling deletes and re-adds the "
                "geometry, so constraints on it are dropped (the "
                "box reports how many) and joints between scaled "
                "copies are re-added. The tool stays active — Esc "
                "exits.")


class ModernSketchCopyCommand(_ModernCreateToolCommand):
    _tool = "Copy"
    _menu_text = "Modern Sketch Copy…"
    _pixmap = "Sketcher_Copy"
    _tooltip = ("Copy: click geometry to copy, drag to place the "
                "copy, or type dX/dY and press Enter. The selection "
                "is kept, so repeated copies from the same "
                "selection work. The tool stays active — Esc exits.")


class ModernSketchProjectCommand(_ModernCreateToolCommand):
    _tool = "Project"
    _menu_text = "Modern Sketch Project…"
    _pixmap = "Sketcher_Projection"
    _tooltip = ("Project: click an edge, face or vertex of the "
                "solid or another sketch to project it in as "
                "reference (magenta) geometry that stays linked "
                "to its source. Choose External Projection "
                "(default) or External Intersection in Feature "
                "Options. Esc or right-click exits.")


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
                    "Modern Create Sketch: dropping failed pick "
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
        self.plane_list.setObjectName("ModernCreateSketchPlaneList")
        for label, _support in self._entries:
            self.plane_list.addItem(label)
        self.plane_list.itemClicked.connect(self._on_list_pick)
        layout.addWidget(self.plane_list)
        self.status_label = QtWidgets.QLabel("", self.form)
        self.status_label.setObjectName("ModernCreateSketchStatus")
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
            import ModernDisplayGuided as _Guided
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintWarning(
                "Modern Create Sketch: could not load the guided "
                "helpers (%s)\\n" % exc)
            self._picked = False
            return
        try:
            self.doc.openTransaction("Modern New Sketch")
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
                "Modern Create Sketch: could not open sketch edit "
                "(%s)\\n" % exc)
            return
        snap_view_face_on()


class ModernCreateSketchCommand:
    """Guided Create Sketch — plane pick in the canvas (S1)."""

    def GetResources(self):
        return {
            "MenuText": "Modern Create Sketch…",
            "Pixmap": "Sketcher_NewSketch",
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
            import ModernDisplayGuided as _Guided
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
            import ModernDisplayGuided as _Guided
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintError(
                "Modern Create Sketch: could not load the guided "
                "helpers (%s)\\n" % exc)
            return
        import ModernDisplayPanelBase as _PanelBase
        if _Guided.guided_panel_open():
            _PanelBase.visible_refusal(
                "A panel is already open \u2014 finish or cancel "
                "it before starting a new sketch.")
            return
        if sketch_in_edit() is not None:
            _PanelBase.visible_refusal(
                "A sketch is already being edited \u2014 finish "
                "it before starting a new sketch.")
            return
        try:
            if Gui.Control.activeTaskDialog() is not None:
                _PanelBase.visible_refusal(
                    "Another dialog is open \u2014 finish or "
                    "cancel it before starting a new sketch.")
                return
        except Exception:
            pass
        doc = _Guided.ensure_document()
        body = _Guided.ensure_body(doc)
        entries = plane_entries(doc, body)
        if not entries:
            App.Console.PrintWarning(
                "Modern Create Sketch: no plane is available to "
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
                "Modern Create Sketch: could not watch picks (%s)\\n"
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
                "Modern Create Sketch: canvas click pick unavailable "
                "(%s); the list still works\\n" % exc)
        try:
            Gui.Control.showDialog(dialog)
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            App.Console.PrintWarning(
                "Modern Create Sketch: could not open the pick dialog "
                "(%s)\\n" % exc)
            dialog._teardown()
            return


class SketchCleanupCommand:
    """SK-H1: one-click cleanup of extra constraints (palette button
    entry point — the button, the palette and the gates all invoke
    the manager's cleanup_sketch_health through here)."""

    def GetResources(self):
        return {
            "MenuText": "Clean up sketch",
            "ToolTip": "Remove the extra constraints the solver "
                       "reports — only those, never a constraint "
                       "that holds the sketch together — and say "
                       "what was removed in plain words.",
        }

    def IsActive(self):
        if Gui is None:
            return False
        try:
            if not sketch_health_enabled():
                return False
        except Exception:
            pass
        try:
            return sketch_in_edit() is not None
        except Exception:
            return False

    def Activated(self):
        try:
            mgr = dimension_manager()
        except Exception:
            mgr = None
        if mgr is None:
            return
        try:
            mgr.cleanup_sketch_health()
        except Exception:
            pass
