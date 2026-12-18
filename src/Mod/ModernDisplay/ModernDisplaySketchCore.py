# SPDX-License-Identifier: LGPL-2.1-or-later
"""Headless sketch helpers: spline, contrast, status, dimension,
modify, offset, mirror/patterns, constraints, snap, S5 create,
S3 live-box values, constraint grey-out, tangent-arc helpers,
S3 create, S4 circles/arcs,
S4 live-box values, S8b assumption log,
parameters / drag values, SK-H1 sketch-health cleanup,
plane entries, S14 visibility helpers.

Split out of ModernDisplaySketch.py in R-18 slices 6-25, 28 and 41 (file
splits, sliced as touched).  ModernDisplaySketch re-exports
every name defined here, so existing ModernDisplaySketch.<name>
paths keep resolving to the same objects; new code may import
this module directly.  Shim direction is Sketch -> SketchCore
only: this module must never import ModernDisplaySketch.

Slice 6 is the S6 fit-point / control-point spline core:
curve builders, natural tangents, tangent-handle points, the
passes-through check, and the add/rebuild sketch builders.
Slice 7 is the HX-1 sketch-contrast cluster: canvas
backgrounds, WCAG contrast maths, the session edit-colour
override/restore, and the per-sketch visibility contrast
ensure.  Slice 8 is the headless core status / plane-pick /
grid+snap cluster (status + summary, origin-plane and planar-
face picks, the canvas plane hit-test, sketcher snap params,
grid visibility, and the session defaults apply/restore);
``plane_entries`` stayed in ModernDisplaySketch then
because it locally imported ModernDisplayGuided; it joined
this module in slice 28 (below).  Slice 9 is the S2 dimension parse/spec
cluster: typed-value parsing (dimension / signed / angle),
display formatting, dimension specs for edge / point / pair
picks, the spec measured value, and the Sketcher constraint
built for a spec.  Slice 10 is the rest of the
S2/S9 dimension engine: apply/edit, the dimensional index
helpers, solver state, the over-constrain check and the
driving/driven toggle (with the solver-status constants).
Slice 11 is the S10 modify cluster: Trim / Extend / Break
(pick tolerances, endpoint helpers, extend-target search),
plus ``_s8_closest_point_on_shape``, the closest-point
helper Trim/Break share with the S8 snap code (which
joined this module in slice 15).
Slice 12 is the S11 offset / fillet / chamfer cluster:
chain walk, offset wire/edges/single-line helpers, offset
and distance-to-chain, corner find/geometry/ref-points,
and the fillet/chamfer corner tools.  Slice 13 is the
S12 mirror / patterns / move / scale / copy cluster:
selection validation, mirror + symmetric constraints,
rectangular and circular patterns, move, copy, and scale
with its joint re-adding.  Slice 14 is the S7
constraint engine: the constraint catalogue, pick
validation, constraint building + apply with rollback,
phase prompts, and the nearest geometry / centre /
line-centre picks.  The S14b palette icon helpers stay
in ModernDisplaySketch: they read the Gui global.
Slice 15 is the S8 snap / inference engine: snap
candidates, ranking, create-point, target/hint text
and inference apply, plus its origin snap tolerance
and nearest-point / line-intersection /
constraint-signature helpers.  Slice 16 is the S5
ellipse / slot / polygon / text create cluster:
headless builders plus their live-box value helpers.
Slice 17 is the S3 live-box values cluster: the
3-point rectangle phase, centre rectangle and
Midpoint Line field lists and typed-point helpers.
Slice 18 is the constraint applicability / grey-out
cluster: whether a constraint fits a selection, the
selection-subelement to pick-ref mapping, and the
per-constraint enabled map for the palette.
Slice 19 is the tangent-arc helper trio shared by the
S3 chain and the S4 circles/arcs tools: the arc
parameters for a tangent start, the endpoint tangent
direction, and tangent-arc placement.  Moving the
helpers first breaks the S3/S4 mutual dependency, so
each create cluster can follow as its own slice.
Slice 20 is the S3 create cluster itself: the axis
snap tolerance and snap helpers, the Line chain
segment / tangent-arc wrapper / chain-tail restore,
the rectangle corners and builder, the point builder,
and the Midpoint Line endpoints and builder.  Its
Part / Sketcher imports stay in ModernDisplaySketch
(the GUI resolves those globals there); this module
already imports both at the top.  Slice 21 is the
S4 circles/arcs create cluster: the circle
parameters and builders (centre-diameter, 2-point,
3-point, 2-tangent), the line point/direction and
nearest-line helpers, the tangent-circle
candidates/centre/preview, and the arc parameters,
builders and end/apex/sweep helpers.  Slice 22 is
the S4 live-box values cluster: the Circle/Arc field
lists the create overlay shows and the typed-value
commit helpers that turn typed values into the next
click point.  The GUI create tools in Sketch resolve
them through the shim.  Slice 23 is the S8b
assumption-log cluster: the decline-level constants,
find-by-signature, inference revert and the
suppression-store wrappers.  It reads the leaf
ModernDisplayAssumptions engine, so this module now
imports that leaf directly -- deliberate: the leaf
imports nothing at all, so SketchCore -> Assumptions
cannot cycle back, and SketchCore-first still pulls
in neither Sketch nor Guided (gate-proven both
orders).  The manager's log widget/engine in Sketch
resolves the moved names through the shim.  Slice 24
is the parameters / drag cluster: the parameter-engine
re-exports, the sketch dimension binding wrappers
(resolve typed text, bind/unbind a dimension
expression), the drag live/apex/commit values and the
exact-dimension appliers.  It reads the leaf
ModernDisplayParameters engine, so this module now
imports that leaf directly -- deliberate: the leaf
imports only FreeCAD (App layer) and the standard
library, so SketchCore -> Parameters cannot cycle
back, and SketchCore-first still pulls in neither
Sketch nor Guided (gate-proven both orders).  The
manager / palette code in Sketch resolves the moved
names through the shim; the re-exported aliases are
the leaf's own objects, exactly as before the move.
Slice 25 is the SK-H1 sketch-health cleanup cluster:
the health toggle/state, the bounded cleanup loop and
its refusal wording, the constraint record / re-add
helpers, the plain-words readout and the dimension
anchor.  Its health-toggle parameter key reads the
leaf ModernDisplayRegistry, so this module now imports
that leaf directly -- deliberate: the leaf imports
nothing at all, so SketchCore -> Registry cannot cycle
back, and SketchCore-first still pulls in neither
Sketch nor Guided (gate-proven both orders).  Sketch
keeps its own _Registry import; the palette / manager
code in Sketch resolves the moved names through the
shim, and the registry's toggle accessors keep naming
the Sketch path.  The cluster's inner Sketcher / Part
imports move verbatim (both already top-level imports
here, so the exact-import set gains only the registry
leaf).
Slice 28 is the plane-entries helper: the pick dialog's
origin-plane / planar-face list.  It reads origin_planes /
planar_faces, which live in the headless
ModernDisplayGuidedCore since slice 26, so this module now
imports GuidedCore directly instead of Sketch locally
importing Guided -- deliberate: GuidedCore imports only
FreeCAD (App), Part, Sketcher and the Parameters leaf, and never
Sketch, SketchCore or Guided, so SketchCore -> GuidedCore
cannot cycle back, and SketchCore-first pulls in GuidedCore
but neither Sketch nor Guided (gate-proven both orders).
The pick dialog in Sketch resolves plane_entries through
the shim.
Slice 41 is the S14 visibility helpers-first subset:
the four _VIS_* constants and the nine category /
layer helpers.  slice_active / set_slice stay in
Sketch (they read the Gui global).
set_sketch_category_visible calls
set_geometry_visual_layer, whose guarded inner
``import SketcherGui`` moved verbatim with it --
deliberate: a Gui-layer import inside this Gui
workbench, attempted only when called; headless it
fails and the function returns False, exactly as
before, so import-time and headless behaviour is
unchanged and only the exact-import witness set
gains the inner SketcherGui entry.
category_constraint_indices resolves
all_dimensional_constraint_indices here.  The
palette visibility rows in Sketch resolve the
moved names through the shim.
No rebound
state: the constants are never rebound and the rest is
functions only, so the re-exported objects are the same
objects on both paths.  Headless by construction: the only
imports are the standard-library ``math`` (plus ``glob``,
imported inside the S5 default-font search, and
``itertools``, imported inside the constraint
applicability check) plus FreeCAD
(App), Part and Sketcher (App-level) and the leaves
ModernDisplayAssumptions (slice 23; imports nothing),
ModernDisplayParameters (slice 24; FreeCAD +
standard library only), ModernDisplayRegistry
(slice 25; imports nothing) and ModernDisplayGuidedCore
(slice 28; FreeCAD / Part / Sketcher / Parameters leaf only, never
Sketch / SketchCore / Guided), plus the guarded inner
SketcherGui import inside set_geometry_visual_layer
(slice 41; attempted only when called, fails headless
and returns False), so this module imports
cleanly from FreeCADCmd and does not pull Sketch in.
"""

import math as _math

import FreeCAD as App
import Part
import Sketcher

import ModernDisplayAssumptions as _Assumptions
import ModernDisplayParameters as _Parameters
import ModernDisplayRegistry as _Registry
import ModernDisplayGuidedCore as _GuidedCore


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
# S2 dimension parse/spec (headless-safe): typed-value parsing,
# display formatting, dimension specs, measured values and the
# constraint built for a spec.  Moved verbatim from
# ModernDisplaySketch in R-18 slice 9; the apply/edit/driving
# engine stays there and resolves these through the shim.  The
# GUI (overlay, Dimension tool, double-click editor) calls
# these; nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# S2/S9 dimension apply/edit/driving engine (headless-safe):
# apply/edit a placed dimension, the dimensional index helpers,
# solver state, the over-constrain check, driven apply, and the
# driving/driven toggle.  Moved verbatim from
# ModernDisplaySketch in R-18 slice 10; it resolves the slice-9
# parse/spec helpers (_constraint_for_spec, spec_measured_value,
# format_dimension_value) in this module's globals.  The GUI
# (overlay, Dimension tool, double-click editor) calls these
# through the Sketch shim; nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# S10 modify cluster (headless-safe): Trim / Extend / Break,
# moved verbatim from ModernDisplaySketch in R-18 slice 11,
# together with _s8_closest_point_on_shape, the closest-point
# helper Trim/Break share with the S8 snap code
# (which resolves it through the Sketch shim).  The GUI
# modify click path calls these through the shim; nothing
# here touches Qt or the view.
# ---------------------------------------------------------------------------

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
# S11 offset / fillet / chamfer cluster (headless-safe),
# moved verbatim from ModernDisplaySketch in R-18 slice 12.
# The GUI offset/fillet/chamfer click paths call these
# through the Sketch shim; nothing here touches Qt or the
# view.
# ---------------------------------------------------------------------------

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
# S12 mirror / patterns / move / scale / copy cluster
# (headless-safe), moved verbatim from
# ModernDisplaySketch in R-18 slice 13.  The GUI
# mirror/pattern/move/scale/copy click paths call these
# through the Sketch shim; nothing here touches Qt or the
# view.
# ---------------------------------------------------------------------------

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
# S7 constraint engine cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 14.
# The snap code, the constraint grey-out code
# and the GUI constraint click paths call these through
# the Sketch shim; nothing here touches Qt or the view.
# The S14b palette icon helpers that sat between the
# catalogue and the validation helpers stay in
# ModernDisplaySketch (they read the Gui global).
# ---------------------------------------------------------------------------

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
# S8 snap / inference cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 15.
# First the helpers the engine reads that used to sit in
# other sections (origin snap tolerance, nearest point,
# line intersection, constraint signatures), then the
# S8 engine itself.  The S8b assumption log, the snap
# legend / hover code and the GUI create-tool click
# paths call these through the Sketch shim; nothing
# here touches Qt or the view.
# ---------------------------------------------------------------------------

ORIGIN_SNAP_MM = 2.0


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


# _s8_closest_point_on_shape lives above in this module
# (R-18 slice 11, with the S10 modify cluster that shares
# it); the snap code below calls it directly.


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


# ---------------------------------------------------------------------------
# S5 ellipse / slot / polygon / text create cluster
# (headless-safe), moved verbatim from
# ModernDisplaySketch in R-18 slice 16.  The GUI state
# machine (SketchDimensionManager._create) calls these
# through the Sketch shim; nothing here touches Qt or
# the view.  The text default-font search imports the
# standard-library ``glob`` locally, as it did in
# Sketch.
# ---------------------------------------------------------------------------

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
# S3 live-box values cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 17.
# The GUI state machine (SketchDimensionManager) calls
# these through the Sketch shim; nothing here touches
# Qt or the view.
# ---------------------------------------------------------------------------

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
# Constraint applicability / grey-out cluster
# (headless-safe), moved verbatim from
# ModernDisplaySketch in R-18 slice 18.  The GUI
# constraint palette calls constraint_greyout through
# the Sketch shim; nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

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
# Tangent-arc helpers (headless-safe), moved verbatim
# from ModernDisplaySketch in R-18 slice 19.  The S3
# chain wrapper, the S4 live-box fields and the GUI
# tangent-arc placement resolve these through the
# Sketch shim; nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# S3 create cluster (headless-safe), moved verbatim
# from ModernDisplaySketch in R-18 slice 20.  The GUI
# Line / Rectangle / Point / Midpoint Line tools
# resolve these through the Sketch shim; nothing here
# touches Qt or the view.
# ---------------------------------------------------------------------------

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

# Snap tolerances (sketch mm / degrees). The line axis snap mirrors the
# stock line handler's auto H/V suggestion; the origin snap mirrors the
# S1 E9 prompt ("snap the first point to the origin"). Both are
# inferences the S8b assumption log will surface; S3 records them here.
# ORIGIN_SNAP_MM is defined in this module (R-18
# slice 15); snap_to_origin's default below binds it
# directly.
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


# tangent_arc_params is defined in this module (R-18
# slice 19, with the other tangent-arc helpers);
# add_tangent_arc below resolves it through
# add_tangent_arc_at, and the S4 live-box
# arc_tangent_fields in Sketch resolves it through
# the shim.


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


# ---------------------------------------------------------------------------
# S4 circles/arcs cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 21.
# The GUI circle/arc tools and the S4 live-box values
# in Sketch resolve these through the Sketch shim;
# nothing here touches Qt or the view.
# ---------------------------------------------------------------------------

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


# _line_intersection is defined in this module (R-18
# slice 15, an S8 snap prerequisite); the
# tangent-circle helpers below resolve it directly.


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


# tangent_arc_start_dir is defined in this module
# (R-18 slice 19, with the other tangent-arc
# helpers); the GUI tangent-arc placement in Sketch
# resolves it through the shim.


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


# add_tangent_arc_at is defined in this module (R-18
# slice 19, with the other tangent-arc helpers); the
# S3 chain wrapper add_tangent_arc above and the GUI
# tangent-arc placement in Sketch resolve it
# directly / through the shim.


# ---------------------------------------------------------------------------
# S4 live-box values cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 22.
# The manager's create overlay in Sketch resolves
# these through the Sketch shim; nothing here touches
# Qt or the view.
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# S8b assumption-log cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 23.
# The manager's assumption-log code in Sketch resolves
# these through the Sketch shim; nothing here touches
# Qt or the view.  The suppression stores delegate to
# the leaf ModernDisplayAssumptions engine imported
# above (deliberate leaf import: it imports nothing,
# so no cycle in either import order).
# ---------------------------------------------------------------------------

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


# _constraint_signature / _constraint_signatures moved
# verbatim to ModernDisplaySketchCore in R-18 slice 15
# (S8 snap prerequisites) and are re-exported above.
# find_constraint_by_signature stays here and resolves
# them through the shim.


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


# ---------------------------------------------------------------------------
# Parameters / drag cluster (headless-safe), moved
# verbatim from ModernDisplaySketch in R-18 slice 24.
# The manager / palette code in Sketch resolves these
# through the Sketch shim; nothing here touches Qt or
# the view.  The parameter names delegate to the leaf
# ModernDisplayParameters engine imported above
# (deliberate leaf import: FreeCAD + standard library
# only, so no cycle in either import order).
# ---------------------------------------------------------------------------

# --- parameters (S9b, headless-safe; one engine since R-16) -----------------
#
# The parameter engine itself lives in the leaf module
# ModernDisplayParameters -- the single implementation the sketch
# dimension tools, the guided feature panels and the assembly
# joint panel share (R-16, closing the three diverged copies).
# The names are re-exported here so existing callers and gates
# keep working; only the sketch-specific dimension wrappers
# (constraint type / driving check, datum read/write, typed-text
# parsing) live in this module.

PARAMETERS_OBJECT_NAME = _Parameters.PARAMETERS_OBJECT_NAME
PARAMETERS_GROUP = _Parameters.PARAMETERS_GROUP
PARAMETER_UNITS = _Parameters.PARAMETER_UNITS

expression_is_shaped = _Parameters.expression_is_shaped
get_parameters_object = _Parameters.get_parameters_object
list_parameters = _Parameters.list_parameters
is_valid_parameter_name = _Parameters.is_valid_parameter_name
normalize_expression = _Parameters.normalize_expression
display_expression = _Parameters.display_expression
add_parameter = _Parameters.add_parameter
set_parameter_value = _Parameters.set_parameter_value
set_parameter_expression = _Parameters.set_parameter_expression
rename_parameter = _Parameters.rename_parameter
find_parameter_references = _Parameters.find_parameter_references
delete_parameter = _Parameters.delete_parameter
_invalid_object_names = _Parameters.invalid_object_names


def resolve_dimension_text(text, sketch, unit):
    """Typed dimension-box text -> ("value", float) or
    ("expression", normalized, float).

    A plain number parses as a value (mm, or degrees for an angle
    datum). Expression-shaped text ("=width * 2", "width") is
    normalized and validated by the parameter engine — a missing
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
    normalized, value = _Parameters.validate_expression(
        sketch, txt, unit)
    return ("expression", normalized, value)


def dimension_expression(sketch, index):
    """The expression bound to a dimensional constraint, or None."""
    return _Parameters.bound_expression(
        sketch, "Constraints[%d]" % int(index))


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

    ``expression`` is user text ("=width * 2") or the engine form.
    The shared parameter engine validates before anything is
    written and, on a recompute that leaves something newly
    invalid, restores the old binding/value and raises ValueError
    naming the expression. A driven (reference) dimension refuses
    — expressions bind to driving dimensions only. Returns the
    evaluated value. The caller owns the transaction.
    """
    ctype = _dimensional_constraint_type(sketch, index)
    if ctype is None:
        raise ValueError(
            "constraint %d is not a dimensional constraint" % index)
    if not dimension_is_driving(sketch, index):
        raise ValueError(
            "constraint %d is a driven (reference) dimension — "
            "expressions bind to driving dimensions only" % index)
    unit = "deg" if ctype == "Angle" else "mm"
    return _Parameters.bind_to_expression(
        sketch, "Constraints[%d]" % int(index), expression, unit,
        read_value=lambda: dimension_current_value(sketch, index)[0],
        write_value=lambda value: edit_dimension(
            sketch, index, float(value)),
        subject="constraint %d" % int(index))


def unbind_dimension(sketch, index):
    """Clear a dimension's expression binding, keeping its value.

    The datum keeps its current value as a plain static value.
    Returns the value, or the current value when there was no
    binding. A clear that fails raises ValueError instead of
    leaving the caller believing the datum is unbound.
    The caller owns the transaction.
    """
    return _Parameters.unbind(
        sketch, "Constraints[%d]" % int(index),
        read_value=lambda: dimension_current_value(sketch, index)[0],
        write_value=lambda value: edit_dimension(
            sketch, index, float(value)),
        subject="constraint %d" % int(index))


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


# nearest_point_ref moved verbatim to
# ModernDisplaySketchCore in R-18 slice 15 (an S8 snap
# prerequisite) and is re-exported above.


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
# SK-H1 sketch-health cleanup cluster (headless-safe),
# moved verbatim from ModernDisplaySketch in R-18
# slice 25.  The palette / manager code in Sketch
# resolves these through the Sketch shim; nothing here
# touches Qt or the view.  The health-toggle parameter
# key reads the leaf ModernDisplayRegistry imported
# above (deliberate leaf import: the leaf imports
# nothing, so no cycle in either import order).
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Plane entries for the pick dialog (headless-safe), moved
# from ModernDisplaySketch in R-18 slice 28.  The rest of
# the status / plane / grid+snap cluster joined this module
# in slice 8; plane_entries stayed in Sketch then because
# it locally imported ModernDisplayGuided.  origin_planes /
# planar_faces live in ModernDisplayGuidedCore since slice
# 26, so the function now resolves them through this
# module's deliberate top-level GuidedCore import (the only
# change from the Sketch text: the local-import try/except
# is gone and the two call sites name _GuidedCore).
# GuidedCore imports only FreeCAD / Part / Sketcher / the
# Parameters leaf and never Sketch, SketchCore or Guided, so there is
# no cycle either import order.  The pick dialog in Sketch
# resolves plane_entries through the shim; the S14
# visibility helpers joined in slice 41 (below).
# ---------------------------------------------------------------------------

def plane_entries(doc, body):
    """[(label, support)] for the pick dialog's list fallback.

    Origin planes first, then the Tip's planar faces — the same
    sources the guided panels' plane combo uses (``origin_planes``
    + ``planar_faces``), wrapped as ``create_sketch`` supports.
    """
    entries = []
    try:
        for label, obj in _GuidedCore.origin_planes(body):
            entries.append((label, (obj, "")))
    except Exception:
        pass
    try:
        entries.extend(_GuidedCore.planar_faces(body))
    except Exception:
        pass
    return entries


# ---------------------------------------------------------------------------
# S14 per-category visibility helpers, moved verbatim
# from ModernDisplaySketch in R-18 slice 41 (the
# helpers-first subset: the four _VIS_* constants and
# the nine category / layer helpers).
# slice_active / set_slice stay in Sketch: they read
# the Gui global.  Import-home decision (deliberate):
# set_sketch_category_visible calls
# set_geometry_visual_layer, whose guarded inner
# ``import SketcherGui`` moved verbatim below -- a
# Gui-layer import inside this Gui workbench,
# attempted only when called; headless it fails and
# the function returns False, exactly as before, so
# this module's import-time and headless behaviour is
# unchanged and only its exact-import witness set
# gains the inner SketcherGui entry.
# category_constraint_indices resolves
# all_dimensional_constraint_indices in this module.
# The palette visibility rows in Sketch resolve the
# moved names through the shim.
# ---------------------------------------------------------------------------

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
