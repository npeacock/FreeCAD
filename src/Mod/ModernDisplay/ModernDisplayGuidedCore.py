# SPDX-License-Identifier: LGPL-2.1-or-later
"""Headless guided-feature helpers: F12 / F8 / F7 clusters.

Split out of ModernDisplayGuided.py in R-18 slice 4 (file
splits, sliced as touched).  ModernDisplayGuided re-exports
every name defined here, so existing ModernDisplayGuided.<name>
paths keep resolving to the same objects; new code may import
this module directly.  Shim direction is Guided -> GuidedCore
only: this module must never import ModernDisplayGuided.

The cluster is the F12 loft/sweep completion helpers, the F8
UpToFace/UpToFirst extent helpers, and the F7 feature-panel
parameter-binding wrappers over the ModernDisplayParameters
leaf.  Three shared helpers moved with it because both it and
staying Guided code call them (sweep_edge_meets_profile_reason
reads the profile through profile_faces; first_face_distance
extrudes its probe prism with tool_shape_from_faces; the
staying tool_shape / detect_operation_faces call both), and
hosting them here keeps either side from importing the
other: profile_faces, tool_interval and
tool_shape_from_faces.

No rebound state: the seven refusal strings are never
rebound, and _invalid_object_names / _feature_path_value /
_feature_set_path_value are aliases of the Parameters leaf's
functions, so the re-exported objects are the same objects
on both paths.  Headless by construction: the only imports
are FreeCAD (App), Part and the Parameters leaf, so this
module
imports cleanly from FreeCADCmd and does not pull Guided in.
"""

import FreeCAD as App
import Part

import ModernDisplayParameters as _Parameters


def profile_faces(sketch, subs=None):
    """Faces of the profile: the named ``InternalFaceN`` subelements,
    or one face per closed wire for a whole-sketch profile."""
    faces = []
    if subs:
        for sub in subs:
            try:
                face = sketch.getSubObject(sub)
            except Exception:
                face = None
            if face is not None and hasattr(face, "Area"):
                faces.append(face)
        return faces
    try:
        shape = sketch.Shape
        if shape.isNull():
            return faces
        for wire in shape.Wires:
            if not wire.isClosed():
                continue
            try:
                faces.append(Part.Face(wire))
            except Exception:
                pass
    except Exception:
        pass
    return faces


def tool_interval(length, length2, type_, reversed_, midplane):
    """(lo, hi) of the extruded tool along the sketch normal.

    Pad convention: Length extends +normal, Length2 extends -normal;
    Reversed flips both; Midplane splits Length either side.
    """
    length = float(length)
    length2 = float(length2)
    if midplane and type_ in ("Length", "TwoLengths"):
        return (-length / 2.0, length / 2.0)
    if type_ == "TwoLengths":
        if reversed_:
            return (-length, length2)
        return (-length2, length)
    if reversed_:
        return (-length, 0.0)
    return (0.0, length)


def tool_shape_from_faces(faces, normal, length, length2=0.0,
                          type_="Length", reversed_=False, midplane=False):
    """The extruded tool solid for given faces + normal, or None.

    The extrusion core of ``tool_shape`` — the faces may come from a
    sketch profile (``profile_faces``) or from a picked solid face
    (F2: a face profile has no sketch, so its normal is the face
    normal). Used for the operation auto-detection (and for nothing
    else — the feature itself is the real solid).
    """
    if not faces:
        return None
    lo, hi = tool_interval(length, length2, type_, reversed_, midplane)
    if hi - lo <= 0.0:
        return None
    solids = []
    for face in faces:
        try:
            solid = face.extrude(normal * (hi - lo))
        except Exception:
            continue
        if abs(lo) > 1e-9:
            try:
                solid.translate(normal * lo)
            except Exception:
                pass
        solids.append(solid)
    if not solids:
        return None
    tool = solids[0]
    for extra in solids[1:]:
        try:
            tool = tool.fuse(extra)
        except Exception:
            pass
    return tool


# ---------------------------------------------------------------------------
# F12: Loft / Sweep / Offset Plane / Split completion — headless helpers
# ---------------------------------------------------------------------------
# The stock facts behind them (probed Dec 9, 2026 on the 26.3
# binary; probe files f12_probe1/2a/2a2/2b/2b2/2b3/2b4/2c/2h/2i):
# - AdditiveLoft has Profile / Sections / Ruled / Closed and
#   Operation ['Union'] only; SubtractiveLoft adds Operation
#   ['Subtraction', 'Common'] — so Cut and Intersect both come
#   from a SubtractiveLoft flip (the F8 flip pattern), and no App
#   change is needed for the panel's Intersect (C-SH5 re-scoped:
#   the Additive enum extension is not needed).
# - Ruled changes nothing on a 2-profile loft (identical volume,
#   areas and face degrees); with 3 profiles it is linear
#   interpolation (vol 10742.86, mid-areas 358.6) against smooth's
#   bulge (vol 11165.97, mid-areas 379.68) — the 3-profile
#   fixture is the Ruled gate.
# - No end-condition / Takeoff / guide-rail property exists on any
#   Loft (C-SH4 stands); no Taper / Twist / Path Distance / Full
#   Extents property exists on any Pipe (C-SH17 / C-SH18).
# - Out-of-order parallel profiles do NOT fail loudly — stock
#   folds them (1402.4 vs 25238.45 in-order), so the panel
#   detects the order itself (projection-monotonicity).
# - Sweep Orientation Perpendicular is stock Mode 'Frenet' (curved
#   path 6168.5, the quarter-torus tube) and Parallel is 'Fixed'
#   (3926.99, the straight-equivalent volume).
# - A multi-edge spine with Transition 'Transformed' builds 0.0
#   (fails at the corner, silently); 'Right corner' miters
#   (17920.0 for the L, 21120.0 closed loop), 'Round corner'
#   rounds it (17782.65).
# - A same-plane profile + path stays Valid with volume exactly
#   0.0 — the silent non-solve, refused by the panel (D6).
# - FrenetNB + MapPathParameter is the plane-along-path mode
#   (param 0/0.5/1 -> x=0/25/50 on a 50 mm path); a plane at an
#   angle is FlatFace + a rotated AttachmentOffset.
LOFT_CONDITION_UNAVAILABLE = (
    "End condition \u201c%s\u201d is not available yet \u2014 only "
    "\u201cConnected\u201d can be built in this version.")
LOFT_GUIDE_UNAVAILABLE = (
    "Guide rails and centrelines are not available yet "
    "\u2014 profiles are lofted in pick order in this version.")
SWEEP_TAPER_TWIST_UNAVAILABLE = (
    "Taper angle and twist angle are not available yet for a "
    "sweep in this version.")
SWEEP_PATH_DISTANCE_UNAVAILABLE = (
    "Path distance is not available yet for a sweep in this "
    "version.")
SWEEP_FULL_EXTENTS_UNAVAILABLE = (
    "Full extents is not available yet for a sweep in this "
    "version.")


def loft_condition_refusal(condition):
    """The F12 (D6) refusal for a non-Connected loft end
    condition: the user-facing reason, or None when the condition
    is buildable. Shared by the panel's validation and commit
    paths so the reason cannot drift — and by the SH-15 corpus
    case, which asserts the refusal headlessly."""
    if condition in (None, "", "Connected"):
        return None
    return LOFT_CONDITION_UNAVAILABLE % condition


def sketch_plane_normal(sketch):
    """Unit normal of a sketch's plane (its local +Z in global
    coordinates), or None when the sketch has no placement."""
    if sketch is None:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(
            App.Vector(0, 0, 1))
        normal.normalize()
        return normal
    except Exception:
        return None


def loft_profiles_order_reason(profiles):
    """The F12 order refusal for parallel-plane loft profiles, or
    None when the order is fine (or cannot be judged).

    Stock folds out-of-order parallel profiles instead of failing
    (probe 2a2: [z0, z60, z30] builds Valid at 1402.4 against
    25238.45 in-order), so the panel checks the order itself: the
    profiles' plane offsets along the first profile's normal must
    be monotonic (all increasing or all decreasing, 1e-6
    tolerance). Non-parallel planes cannot be ordered this way —
    the check returns None and the geometric delta is the
    backstop."""
    if profiles is None or len(profiles) < 2:
        return None
    try:
        normals = [sketch_plane_normal(obj) for (obj, _s) in profiles]
    except Exception:
        return None
    if any(n is None for n in normals):
        return None
    try:
        axis = normals[0]
        for n in normals[1:]:
            if abs(axis.cross(n).Length) > 1e-6:
                return None
        offsets = []
        for (obj, _s), _n in zip(profiles, normals):
            offsets.append(float(
                obj.Placement.Base.dot(axis)))
    except Exception:
        return None
    tol = 1e-6
    increasing = all(
        offsets[i + 1] >= offsets[i] - tol
        for i in range(len(offsets) - 1))
    decreasing = all(
        offsets[i + 1] <= offsets[i] + tol
        for i in range(len(offsets) - 1))
    if increasing or decreasing:
        return None
    return ("The profiles are out of order — the loft would fold "
            "instead of blending (the profiles must run in one "
            "direction along their normal). Reorder them with the "
            "Up / Down buttons.")


def sweep_same_plane_reason(profile_sketch, path_sketch):
    """The F12 refusal when a sweep profile and a sketch path lie
    on parallel planes, or None otherwise. Stock stays Valid with
    volume exactly 0.0 for a same-plane sweep (probe 2b: vol 0.0,
    Valid True — the silent non-solve), so the panel refuses with
    the reason instead of letting OK commit a sweep that built
    nothing (D6)."""
    if profile_sketch is None or path_sketch is None:
        return None
    n1 = sketch_plane_normal(profile_sketch)
    n2 = sketch_plane_normal(path_sketch)
    if n1 is None or n2 is None:
        return None
    try:
        if abs(n1.cross(n2).Length) <= 1e-6:
            return ("The profile and the path lie on parallel "
                    "planes — the sweep would build nothing. Pick a "
                    "path on a plane perpendicular to the profile.")
    except Exception:
        return None
    return None


def chain_wire_for_edge(obj, sub):
    """(obj, [subnames]) for the whole wire containing edge ``sub``
    of solid ``obj``, or None when no wire can be found.

    Chain Selection (the video's default): clicking one edge of a
    solid selects the wire it belongs to — the outer wire of the
    largest-area face containing the edge, in wire order — so a
    click on one top edge of a block selects the whole 4-edge
    closed loop (probe 2f: the closed-loop sweep builds 21120.0).
    A single edge (Chain off) is the panel's prior behaviour."""
    if obj is None or not sub:
        return None
    try:
        shape = obj.Shape
    except Exception:
        return None
    if shape is None or shape.isNull():
        return None
    try:
        edge = shape.getElement(sub)
    except Exception:
        return None
    if edge is None:
        return None
    try:
        faces = [f for f in shape.Faces
                 if any(e.isSame(edge) for e in f.Edges)]
    except Exception:
        faces = []
    if not faces:
        return None
    try:
        best = max(faces, key=lambda f: float(f.Area))
        wire = best.OuterWire
    except Exception:
        return None
    try:
        subs = []
        for w_edge in wire.Edges:
            for i, s_edge in enumerate(shape.Edges):
                if s_edge.isSame(w_edge):
                    subs.append("Edge%d" % (i + 1))
                    break
        if not subs:
            return None
        return (obj, subs)
    except Exception:
        return None


def sweep_edge_meets_profile_reason(profile_sketch, spine_obj,
                                    spine_subs):
    """None when any listed spine edge touches the profile
    sketch's closed region, else the inline refusal reason — the
    edge-path version of ``sweep_spine_meets_profile_reason``
    (same rule: ``distToShape`` edge-to-profile-FACE, 1e-4 mm
    tolerance, never the plane). Returns None (do not block) when
    the geometry cannot be read — the volume-delta check is the
    backstop then."""
    if profile_sketch is None or spine_obj is None or not spine_subs:
        return None
    try:
        faces = profile_faces(profile_sketch)
    except Exception:
        faces = []
    if not faces:
        return None
    try:
        shape = spine_obj.Shape
    except Exception:
        return None
    if shape is None or shape.isNull():
        return None
    try:
        for sub in spine_subs:
            edge = shape.getElement(sub)
            if edge is None:
                continue
            dist = float(edge.distToShape(faces[0])[0])
            if dist <= 1e-4:
                return None
    except Exception:
        return None
    return ("The path does not meet the profile — the sweep would "
            "start at the profile, not on the path. Pick a path "
            "that touches the profile face.")


# ---------------------------------------------------------------------------
# F8: UpToFace / UpToFirst extent helpers — headless
# ---------------------------------------------------------------------------
# The stock "up to face" extent stops at the target face's PLANE
# (probe Q2: a face offset sideways still stops the extrude at its
# plane — the prism never has to touch the face), and it goes to the
# face wherever it is, ignoring the Reversed checkbox (probes P8/Q1:
# a target below the profile builds downward with Reversed off AND
# on). "Up to first" stops at the first face of the base solid the
# advancing front meets, in the extrude direction (probe C1: on a
# stepped base it stops at the first EXIT face, z=10 — the z=5
# interface is not a face of the fused solid). Both are headless so
# the SH-9 corpus case can assert them, and the panels use them for
# the pick-time refusals and for the operation auto-detection (the
# detector only knows bounded Length tools, so the panel translates
# an up-to extent into an effective Length + Reversed pair).
UPTOFACE_PARALLEL = (
    "That face is parallel to the extrusion — pick a face the "
    "extrusion runs into.")
UPTOFACE_COPLANAR = (
    "That face is in the profile plane — pick a face offset from "
    "the profile.")


def _planar_face_plane(face):
    """(point, unit normal) of a planar face, or (None, None)."""
    if face is None:
        return None, None
    try:
        surf = face.Surface
    except Exception:
        return None, None
    if getattr(surf, "TypeId", "") != "Part::GeomPlane":
        return None, None
    try:
        n = surf.Axis
        normal = App.Vector(n.x, n.y, n.z)
        normal.normalize()
        return face.CenterOfMass, normal
    except Exception:
        return None, None


def uptoface_target_refusal(target_face, origin, direction):
    """Reason the target face cannot be an UpToFace extent or a
    Start reference, or None when it can. ``origin`` is a point on
    the profile plane, ``direction`` the (unit) extrusion direction.
    The stock refuses exactly these two cases, with its own errors
    (probes Q6/Q7): a face parallel to the extrusion ("Must not be
    parallel to extrusion direction!") and a face in the profile
    plane ("Must not intersect sketch!")."""
    point, _normal = _planar_face_plane(target_face)
    if point is None:
        return "That face is not flat — pick a flat face."
    try:
        _p, normal = _planar_face_plane(target_face)
        if abs(normal.dot(direction)) < 1e-6:
            return UPTOFACE_PARALLEL
        dist = (point - origin).dot(direction)
    except Exception:
        return "Could not read that face."
    if abs(dist) < 1e-6:
        return UPTOFACE_COPLANAR
    return None


def uptoface_distance(origin, direction, target_face):
    """Signed distance from the profile plane to the target face's
    plane along ``direction``, or None when the target cannot be
    used (see ``uptoface_target_refusal``)."""
    if uptoface_target_refusal(target_face, origin, direction) \
            is not None:
        return None
    try:
        point, _normal = _planar_face_plane(target_face)
        return (point - origin).dot(direction)
    except Exception:
        return None


def uptoface_effective_length(origin, normal, target_face):
    """(length, pad_reversed, pocket_reversed) for the UpToFace tool,
    or None when the target cannot be used. The stock goes to the
    face wherever it is, so the direction is toward the target, not
    the Reversed checkbox: a target above the profile extrudes
    +normal (Pad Reversed off, Pocket Reversed on), a target below
    extrudes -normal (the mirror). The detector and the Pocket
    removed-volume computation only know bounded Length tools, so
    they run on this effective pair."""
    dist = uptoface_distance(origin, normal, target_face)
    if dist is None or abs(dist) < 1e-6:
        return None
    if dist > 0:
        return (dist, False, True)
    return (-dist, True, False)


def first_face_distance(base_shape, profile_faces, origin, direction):
    """Distance along ``direction`` to the nearest planar face of
    ``base_shape`` hit by the extruded profile, or None when no
    face is hit. Only faces whose plane is not parallel to the
    direction count (a side face is run along, never hit frontally);
    faces in the profile plane (distance ~0) do not count. The long
    prism is the profile extruded past the base's whole extent, so
    the nearest face it meets frontally is the stock "first face"
    (probe C1)."""
    if base_shape is None or base_shape.isNull() or not profile_faces:
        return None
    try:
        diag = base_shape.BoundBox.DiagonalLength
    except Exception:
        return None
    if diag is None or diag <= 0:
        return None
    prism = tool_shape_from_faces(
        profile_faces, direction, float(diag) + 10.0, 0.0,
        "Length", False, False)
    if prism is None:
        return None
    best = None
    for face in base_shape.Faces:
        try:
            _point, normal = _planar_face_plane(face)
            if normal is None:
                continue
            if abs(normal.dot(direction)) < 1e-6:
                continue
            common = face.common(prism)
            if common is None or common.isNull():
                continue
            try:
                pts = [v.Point for v in common.Vertexes]
            except Exception:
                pts = []
            if not pts:
                try:
                    pts = [common.CenterOfMass]
                except Exception:
                    continue
            for p in pts:
                dist = (p - origin).dot(direction)
                if dist > 1e-6 and (best is None or dist < best):
                    best = dist
        except Exception:
            continue
    return best


def uptofirst_effective_length(base_shape, profile_faces, origin,
                               normal, reversed_):
    """(length, pad_reversed, pocket_reversed) for the UpToFirst
    tool, or None when no face is found in the extrude direction.
    Unlike UpToFace, the extrude direction follows the Reversed
    checkbox here (probes PK11/Q5: UpToFirst looks in the extrude
    direction and fails loud when nothing is there)."""
    direction = -normal if reversed_ else normal
    dist = first_face_distance(base_shape, profile_faces, origin,
                               direction)
    if dist is None:
        return None
    if reversed_:
        return (dist, True, False)
    return (dist, False, True)


# ---------------------------------------------------------------------------
# F7: feature-panel parameter binding — headless wrappers (R-16)
# ---------------------------------------------------------------------------
# The parameter engine is the leaf module ModernDisplayParameters:
# the single implementation the sketch dimensions, these feature
# panels and the assembly joint panel share. What stays here is
# only the feature-specific value access (a property path, dotted
# for the Offset Plane z) passed to the engine as read/write
# callables. Headless (FreeCADCmd); the guided panels call these
# through the binding fields below, the corpus and probes call
# them directly. No product names anywhere (naming rule D9).

_invalid_object_names = _Parameters.invalid_object_names


def feature_expression(feature, path):
    """The expression bound to a feature property path, or None.

    ``path`` is a property name ("Length") or a dotted sub-path
    ("AttachmentOffset.Base.z"); both stored spellings are
    checked by the shared engine.
    """
    return _Parameters.bound_expression(feature, path)


_feature_path_value = _Parameters.property_path_value
_feature_set_path_value = _Parameters.set_property_path_value


def bind_feature_to_expression(feature, path, expression, unit):
    """Bind a feature property to an expression.

    ``expression`` is user text ("=width * 2") or the engine form.
    The shared parameter engine validates before anything is
    written (a bad name or a unit mismatch raises ValueError
    naming the parameter, nothing written) and, on a recompute
    that leaves something newly invalid, restores the old
    binding/value and raises with the expression named. Returns
    the evaluated value. The caller owns the transaction.
    """
    if feature is None:
        raise ValueError("no feature to bind")
    return _Parameters.bind_to_expression(
        feature, path, expression, unit,
        read_value=lambda: _feature_path_value(feature, path),
        write_value=lambda value: _feature_set_path_value(
            feature, path, value),
        subject=path)


def unbind_feature(feature, path):
    """Clear a feature property's expression binding, keeping its value.

    The property keeps its current evaluated value as a plain
    static value. Returns the value, or the current value when
    there was no binding. A clear that fails raises ValueError
    instead of leaving the caller believing the value is
    unbound. The caller owns the transaction.
    """
    if feature is None:
        return None
    return _Parameters.unbind(
        feature, path,
        read_value=lambda: _feature_path_value(feature, path),
        write_value=lambda value: _feature_set_path_value(
            feature, path, value),
        subject=path)
