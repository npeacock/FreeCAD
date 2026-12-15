# SPDX-License-Identifier: LGPL-2.1-or-later
"""Headless sketch helpers: S6 spline builders, HX-1 contrast.

Split out of ModernDisplaySketch.py in R-18 slices 6-7 (file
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
ensure.  No rebound state: the constants are never rebound
and the rest is functions only, so the re-exported objects are
the same objects on both paths.  Headless by construction: the
only imports are FreeCAD (App), Part and Sketcher, all
App-level, so this module imports cleanly from FreeCADCmd and
does not pull Sketch in.
"""

import FreeCAD as App
import Part
import Sketcher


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
