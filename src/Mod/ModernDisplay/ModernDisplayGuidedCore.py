# SPDX-License-Identifier: LGPL-2.1-or-later
"""Headless guided-feature helpers: F12 / F8 / F7 / revolve /
sketch / document-Body / close-gaps / Pocket core /
pattern / mirror core / offset-plane / split /
hole thread-table / Hole core / hole-preset /
profile-tool / Loft-Sweep core / tangent-chain
and closed-loop / Fillet-Chamfer-Shell face-base
and create / edit-snapshot helpers, the
midplane pair and the removed-volume trio.

Split out of ModernDisplayGuided.py in R-18 slices 4-5, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 42 and 44 (file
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
tool_shape / detect_operation_faces call both --
they joined this module in slice 37), and
hosting them here keeps either side from importing the
other: profile_faces, tool_interval and
tool_shape_from_faces.

Slice 5 added the Piece 2 revolve core (axis resolution /
candidates / refusal, revolve tool shape, operation
detection, profile-crosses-axis, create_guided_revolution)
plus two more shared helpers both sides call: _base_shape
and _detect_from_tool (the revolve detectors and the staying
extrude detectors / removed-volume helpers share the
three-way operation rule through them).

Slice 26 added the sketch helpers: sketch discovery
(find_sketches), closure checks, the open-gap record
helpers (true open ends, gap points / endpoints /
geometries, nearest gap distance), the mark-open-lines-
construction fix, and the origin-plane / planar-face
picks (origin_planes, _plane_base_feature, planar_faces).
The cluster references only segment-local names and
builtins -- no module global at all -- so GuidedCore's
exact-import set is unchanged and no new import is
needed.  Its two neighbours stayed in Guided on
purpose then: close_gaps_by_coincidence read the
Sketcher global (it joined this module in slice 29,
below) and create_sketch locally imports
ModernDisplaySketch, so create_sketch still does not
belong in this headless core.  Sketch's plane_entries resolved origin_planes /
planar_faces through the Guided shim until slice 28,
when it moved to ModernDisplaySketchCore, which now
imports this module directly (deliberate: this module
imports only FreeCAD / Part / Sketcher / the Parameters
leaf and never Sketch, SketchCore or Guided, so
SketchCore -> GuidedCore cannot cycle).

Slice 27 added the document/Body helpers:
ensure_document, doc_is_live, snapshot_live_doc,
get_bodies and feature_parent_body.  The cluster
references only the App global (already imported here),
segment-local names (doc_is_live, get_bodies) and
builtins -- so GuidedCore's exact-import set is
unchanged and no new import is needed.  Its neighbours
stayed in Guided on purpose: active_body / ensure_body /
active_body_explicit read the Gui global and
body_choice_ambiguous calls active_body_explicit;
none belongs in this headless core.  Staying readers
(panel code, Sketch's ensure_document call) keep
resolving through the Guided shim.

Slice 29 added close_gaps_by_coincidence: the
Validate-sketch way of closing an open gap, adding
coincident constraints on the open endpoints.  It reads
the Sketcher global and open_gap_endpoints (resident
here since slice 26) and nothing else unresolved, so
this module now imports Sketcher directly -- deliberate:
Sketcher is App-level (SketchCore already imports it at
the top), and the import is guarded exactly as Guided
guards it (Sketcher = None on failure, which the
function's None check already handles), so the failure
mode is unchanged.  This module still never imports
Guided, Sketch or SketchCore, so no cycle either import
order (gate-proven both orders).  Its neighbour
create_sketch stayed in Guided: it locally imports
ModernDisplaySketch, and a GuidedCore -> Sketch edge
would cycle through the shim now that SketchCore
imports GuidedCore (slice 28).  The staying panel
reader resolves close_gaps_by_coincidence through the
Guided shim.

Slice 30 added the guided Pocket core helpers:
pocket_params_for_interval, the F4 two-lengths refusal
(TWO_DIMENSIONS_UNAVAILABLE / two_lengths_refusal),
pocket_cut_interval, pocket_tool_shape_faces /
pocket_tool_shape, pocket_removed_volume /
pocket_removed_volume_faces and create_guided_pocket.
This is the bounded helpers-first subset of the Pocket
core (the Pocket panel stays in Guided's Gui-only
block).  The cluster references only the App global
(already imported here under the same alias),
GuidedCore-resident helpers (profile_faces,
tool_shape_from_faces, _base_shape), segment-local
names and builtins -- so GuidedCore's exact-import set
is unchanged and no new import is needed.  This module
still never imports Guided, Sketch or SketchCore, so
there is no cycle either import order (gate-proven both
orders).  Staying readers (the Extrude Cut path, the
Pocket panel, the SH-5 corpus case) resolve the names
through the Guided shim.

Slice 31 added the guided pattern / mirror core
helpers: pattern_delta_volume,
create_guided_linear_pattern,
create_guided_polar_pattern, mirror_delta_volume and
create_guided_mirror (the Pattern and Mirror panels
stay in Guided's Gui-only block).  The cluster
references only builtins (Exception / float / int /
bool) -- no module global at all -- so GuidedCore's
exact-import set is unchanged and no new import is
needed.  This module still never imports Guided,
Sketch or SketchCore, so there is no cycle either
import order (gate-proven both orders).  Staying
readers (the Pattern and Mirror panels' delta checks)
resolve the names through the Guided shim.

Slice 32 added the guided offset-plane helpers:
MM_PER_IN, offset_plane_offset_mm,
offset_plane_face_reason and
create_guided_offset_plane (the Offset Plane panel
stays in Guided's Gui-only block).  The cluster
references only the App global (already imported here
under the same alias), segment-local names and
builtins -- so GuidedCore's exact-import set is
unchanged and no new import is needed.  This module
still never imports Guided, Sketch or SketchCore, so
there is no cycle either import order (gate-proven
both orders).  Staying readers (the Offset Plane
panel's offset / face-reason checks and the staying
MM_PER_IN reader) resolve the names through the
Guided shim.

Slice 33 added the guided split cluster:
SPLIT_PROFILE_MARGIN, _same_obj, split_tool_reason,
split_tool_plane, split_tool_label, _plane_frame,
split_tool_shape, split_preview_pieces,
split_preview_volumes, _add_profile_rectangle,
create_split_profile, split_extend_reason,
split_misses_reason and create_guided_split (the
Split Body panel stays in Guided's Gui-only block),
with its mechanism comment.  Import-home decision
(deliberate): the cluster references only the App /
Part / Sketcher globals (already imported here --
Sketcher guarded exactly as in Guided, slice 29),
segment-local names and builtins, plus a lazy inner
``from BOPTools import SplitAPI`` inside
split_preview_pieces, which moved verbatim and
joins this module's exact-import witness list; the
cluster's local ``import Part`` / ``import
Sketcher`` re-imports were not moved, since both
names are already bound at the top of both modules.
This module still never imports Guided, Sketch or
SketchCore, so there is no cycle either import
order (gate-proven both orders).  Staying readers
(the Split Body panel's tool-reason / label /
preview / profile / extend / misses checks) resolve
the names through the Guided shim.

Slice 34 added the hole thread table:
_HOLE_THREAD_TABLE, _HOLE_THREAD_CLASS_G,
_hole_thread_class_clearance and
hole_thread_cut_diameter, with their F9 stock-table
comments (the Hole core helpers and panel stay in
Guided).  Import-home decision (deliberate): the
cluster references only segment-local names and
builtins -- no module global at all -- so no new
import was needed here and this module's exact-
import set is unchanged.  This module still never
imports Guided, Sketch or SketchCore, so there is
no cycle either import order (gate-proven both
orders).  Staying readers (the Hole panel's
cut-diameter checks) resolve
hole_thread_cut_diameter through the Guided shim.

Slice 35 added the guided Hole core helpers:
hole_points, _hole_span, _hole_cylinder,
_hole_cut_tool, _hole_drill_cone, hole_tool_shape,
hole_centre_volumes, hole_removed_volume and
create_guided_hole (the Hole panel stays in
Guided).  Import-home decision
(deliberate): the cluster references only the App /
Part globals (already imported here under the same
aliases), GuidedCore-resident helpers (_base_shape,
hole_thread_cut_diameter), segment-local names and
builtins, plus lazy inner ``import math as _math``
in _hole_cut_tool / _hole_drill_cone, which moved
verbatim and joins this module's exact-import
witness list; no new top-level import was needed.
This module still never imports Guided, Sketch or
SketchCore, so there is no cycle either import
order (gate-proven both orders).  Staying readers
(the Hole panel's points / removed-volume /
centre-volume checks and the shapes-corpus SH-10
case) resolve the names through the Guided shim.

Slice 36 added the hole presets + multi-thickness
visibility pair: _HOLE_PRESET_PARAM_PATH,
_HOLE_PRESET_PARAM_KEY, _hole_preset_param_group,
hole_presets_load, hole_presets_save_all,
hole_preset_get, _HOLE_PRESET_SHOW_KEY,
hole_presets_shown, set_hole_presets_shown,
_MULTI_THICKNESS_SHOW_KEY, multi_thickness_shown,
set_multi_thickness_shown and _HOLE_PRESET_BUILTINS
(the Hole and Shell panels stay in Guided; the
multi-thickness pair moved with the presets
deliberately, since both share
_hole_preset_param_group).  Import-home decision
(deliberate): the cluster references only the App
global (already imported here under the same
alias), segment-local names and builtins, plus lazy
inner ``import json as _json`` in hole_presets_load
/ hole_presets_save_all, which moved verbatim and
joins this module's exact-import witness list; no
new top-level import was needed.  This module still
never imports Guided, Sketch or SketchCore, so
there is no cycle either import order (gate-proven
both orders).  Staying readers (the Hole panel's
preset checks and the Shell panel's multi-thickness
checks) resolve the names through the Guided shim.

Slice 37 added the profile / tool core helpers:
create_guided_pad, pad_volume, face_normal,
sketch_regions, region_edges, create_shape_binder,
tool_shape, detect_operation and
detect_operation_faces (route_click_to_sketch_region
and create_sketch stay in Guided: the first reads
the Gui global, the second locally imports
ModernDisplaySketch).  Import-home decision
(deliberate): the cluster references only the App
global (already imported here under the same
alias), resident helpers (profile_faces,
tool_shape_from_faces, _detect_from_tool),
segment-local names and builtins; no new top-level
import was needed and this module's exact-import
set is unchanged.  This module still never imports
Guided, Sketch or SketchCore, so there is no cycle
either import order (gate-proven both orders).
Moving sketch_regions / region_edges first is what
unblocks the Loft / Sweep cores; the warn / scrub
pair was audited and deferred, since the scrub
helper delegates to ModernDisplayPanelBase, whose
guarded Gui / Qt imports do not belong in this
headless core.  Staying readers (the panels, the
binder / profile-link helpers; the Loft / Sweep
reason checks joined this module in slice 38)
resolve the names through the Guided shim.

Slice 38 added the Loft / Sweep core helpers:
loft_profile_reason, loft_delta_volume,
create_guided_loft, sweep_profile_reason,
sweep_path_reason,
sweep_spine_meets_profile_reason,
sweep_delta_volume and create_guided_sweep (the
Loft and Sweep panels stay in Guided's Gui-only
block; this is the cluster slice 37 unblocked by
moving sketch_regions / region_edges first).
Import-home decision (deliberate): the cluster
references only resident helpers (sketch_regions /
open_endpoints, resident since slices 37 / 26, and
profile_faces) and builtins -- no module global at
all -- so no new import was needed and this
module's exact-import set is unchanged.  This
module still never imports Guided, Sketch or
SketchCore, so there is no cycle either import
order (gate-proven both orders).  The warn / scrub
pair stays deferred, since the scrub helper
delegates to ModernDisplayPanelBase, whose guarded
Gui / Qt imports do not belong in this headless
core, so Fillet / Chamfer / Shell still need a
deliberate home for that pair first.  Staying
readers (the Loft / Sweep panels' reason and
delta checks) resolve the names through the
Guided shim.

Slice 39 added the Fillet / Chamfer / Shell
tangent-chain and closed-loop helpers: _unit,
_edge_tangent_at, _is_subtractive_feature,
closed_loop_distinct, closed_loop_coincides,
tangent_chain_edges, _face_normal_at and
tangent_chain_faces (the Fillet, Chamfer, Shell
and Pattern panels stay in Guided's Gui-only
block).  Import-home decision (deliberate): the
cluster references only segment-local names and
builtins -- no module global at all -- so no new
import was needed and this module's exact-import
set is unchanged.  This module still never
imports Guided, Sketch or SketchCore, so there
is no cycle either import order (gate-proven
both orders).  The removed-volume trio and the
warn / scrub pair stay in Guided, since the
scrub helper delegates to
ModernDisplayPanelBase, whose guarded Gui / Qt
imports do not belong in this headless core, so
that pair still needs a deliberate home decision.
Staying readers (the Fillet / Chamfer panels'
tangent edge chains, the Shell panel's tangent
face chain, the Pattern panel's closed-loop
checks) resolve the names through the Guided
shim.

Slice 40 added the Fillet / Chamfer / Shell
face / base helpers and create functions:
enclosed_hollow_volume, full_round_for_face,
face_edges, fillet_edge_to_base,
fillet_face_to_base, chamfer_edge_to_base,
chamfer_face_to_base, shell_face_to_base,
create_guided_fillet, create_guided_chamfer
and create_guided_shell (the Fillet, Chamfer
and Shell panels stay in Guided's Gui-only
block, as do the removed-volume trio and the
warn / scrub pair).  Import-home decision
(deliberate): the cluster references only the
Part global (already imported here under the
same name), segment-local names and builtins,
so no new import was needed and this module's
exact-import set is unchanged.  This module
still never imports Guided, Sketch or
SketchCore, so there is no cycle either import
order (gate-proven both orders).  The
removed-volume trio and the warn / scrub pair
stay in Guided, since the scrub helper
delegates to ModernDisplayPanelBase, whose
guarded Gui / Qt imports do not belong in this
headless core, so that pair still needs a
deliberate home decision.  Staying readers
(the Fillet / Chamfer / Shell panels' face,
base-mapping and hollow / full-round checks,
and the staying removed-volume trio) resolve
the names through the Guided shim.

Slice 42 added the edit-snapshot helpers-first
subset plus the feature_midplane /
write_side_type pair: _binder_profile_parts,
_profile_link_parts, _axis_snapshot_parts,
_hole_face_parts, stored_profile_link_broken,
sketch_consumers, flow_return_target,
_linksub_pair, _link_pair, _link_sub_count,
_whole_sketch_link, _split_body_tool and
_friendly_type_name (the edit-snapshot
remainder stays in Guided: _GUIDED_EDIT_KIND /
_GUIDED_EDIT_COMMAND derive from the Registry
at import time, _announce_guided_edit_fallback
and _edit_snapshot_dict read the Gui global,
LAST_GUIDED_EDIT_FALLBACK is rebound by gates,
and edit_snapshot_for_feature is monkeypatched
on the Guided module, so none of those move in
a verbatim slice).  Import-home decision
(deliberate): the cluster references only
GuidedCore-resident helpers (sketch_regions /
region_edges, slice 37; get_bodies, slice 27),
segment-local names and builtins -- no module
global at all -- so no new import was needed
and this module's exact-import set is
unchanged.  This module still never imports
Guided, Sketch or SketchCore, so there is no
cycle either import order (gate-proven both
orders).  Staying readers
(edit_snapshot_for_feature, the guided panels'
profile / consumer / link checks, the
timeline flow return) resolve the names
through the Guided shim.

Slice 44 added the removed-volume trio
(fillet_removed_volume / chamfer_removed_volume /
shell_removed_volume) plus the warn / scrub pair names
(_warn_dangerous_swallow / _scrub_rollback_or_warn) the
trio calls.  Import-home decision (deliberate, serial):
the trio moved verbatim; it references only the warn /
scrub pair and builtins, so the pair needed a headless
home first -- the new leaf ModernDisplayRollback
(imports FreeCAD (App) and the Events leaf only, never
Gui / Qt / a panel module) hosts the scrub
implementation verbatim out of ModernDisplayPanelBase
plus _warn_dangerous_swallow verbatim out of Guided.
This module imports _warn_dangerous_swallow from the
leaf and delegates _scrub_rollback_or_warn to it (call-
time lookup, so replacing the leaf function is honoured
by the trio); PanelBase delegates to the same leaf, so
panel, assembly, core and trio scrubs all run the one
fail-closed implementation (F11 / R-7: scrub first via
the events service, never delete on False, the rollback
set never holds a deleted object).  GuidedCore exact-
import set gains ModernDisplayRollback and nothing else;
it still never imports Guided, Sketch, SketchCore or
PanelBase, and the leaf imports neither GuidedCore nor
PanelBase, so no cycle either import order (gate-proven
both orders).  Functions only, no rebound state (writer
audit, slice 44).  Staying readers (the Fillet /
Chamfer / Shell panels removed-volume checks and every
staying warn / scrub caller) resolve the five names
through the Guided shim.  With this slice no headless
logic remains in the Guided top level.

No rebound state: the eight refusal strings are never
rebound, _invalid_object_names / _feature_path_value /
_feature_set_path_value are aliases of the Parameters leaf's
functions, MM_PER_IN and SPLIT_PROFILE_MARGIN are
never rebound, the hole thread tables are mutable
containers that nothing rebinds or mutates (writer
audit, slice 34), the hole-preset builtins table
is a mutable container that nothing rebinds or
mutates (writer audit, slice 36), and the
revolve, close-gaps, Pocket-core, pattern / mirror,
offset-plane, split, thread-table, Hole-core and
hole-preset, profile-tool, Loft-Sweep core,
tangent-chain / closed-loop and
Fillet-Chamfer-Shell face-base / create and
edit-snapshot / midplane and removed-volume /
warn-scrub clusters are otherwise functions only
(Sketcher is bound once by the guarded import and
never rebound), so the
re-exported objects are the same objects on both paths.  Headless by construction: the only top-level imports
are FreeCAD (App), Part, Sketcher (App-level, guarded),
the Parameters leaf and the Rollback leaf (App + Events
only, slice 44) (plus the lazy inner BOPTools
import inside split_preview_pieces, slice 33, and
the lazy inner math imports inside _hole_cut_tool /
_hole_drill_cone, slice 35, and the lazy inner json
imports inside hole_presets_load /
hole_presets_save_all, slice 36), so this
module
imports cleanly from FreeCADCmd and does not pull Guided in.
"""

import FreeCAD as App
import Part

import ModernDisplayParameters as _Parameters
import ModernDisplayRollback as _Rollback
from ModernDisplayRollback import _warn_dangerous_swallow

try:
    import Sketcher
except Exception:  # noqa: BLE001 - Sketcher is App-level; guard anyway
    Sketcher = None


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


def _base_shape(body, feature):
    """The Body's existing solid EXCLUDING the feature being edited.

    The feature under edit is itself the Body Tip on the create path,
    so comparing the tool against the Tip would compare it against
    its own solid (a fresh Pad always "intersects" itself).  The
    correct base is the feature's BaseFeature — the solid before this
    feature.

    Piece 8 fix: the old code used the Tip whenever the feature was
    NOT the Tip.  On the edit path the feature is mid-chain (the Tip
    is a later feature), so the Tip already contains this feature's
    own effect — a Pocket's tool then intersects the Tip by zero and
    the removed-volume check reads 0, disabling OK.  The BaseFeature
    is the solid before the feature on both paths, so it is used
    whenever the feature has one; the Tip is used only when there is
    no feature yet (feature is None).  Returns None when there is no
    prior solid.
    """
    try:
        tip = body.Tip
    except Exception:
        return None
    base = None
    if feature is not None:
        try:
            base = feature.BaseFeature
        except Exception:
            base = None
    else:
        base = tip
    if base is None:
        return None
    try:
        shape = base.Shape
    except Exception:
        return None
    if shape is None or shape.isNull():
        return None
    return shape


def _detect_from_tool(body, tool, feature):
    """Three-way rule (recording §4 C-4, QA SF-2) for an already-built
    tool solid: "NewBody" when it touches nothing, "Join" when it
    touches the Body's existing solid without overlapping, "Cut" when
    it volumetrically intersects.  Shared by the extrude and revolve
    detectors so the rule cannot drift between panels."""
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return "NewBody"
    # Distance first: it is the only test that separates "touching"
    # from "disjoint".  OCC's common() returns an EMPTY compound for
    # both a face/edge contact and for disjoint solids, so the common
    # alone cannot tell Join from New Body (measured Dec 5).
    try:
        dist = tool.distToShape(base_shape)[0]
    except Exception:
        dist = None
    if dist is not None and dist > 1e-6:
        return "NewBody"
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return "NewBody"
        if common.Volume > 1e-6:
            return "Cut"
        # Zero-volume common at zero distance: face/edge/vertex
        # contact — Join, not New Body.
        return "Join"
    except Exception:
        return "NewBody"



# ---------------------------------------------------------------------------
# Piece 2 core: revolve axis / tool shape / operation (GUI-optional)
# ---------------------------------------------------------------------------

def _norm_axis_ref(axis_ref):
    """Normalise an axis ref to (object, subname-string).

    Callers write the subname both ways — "V_Axis" (the
    ``resolve_axis`` convention) and ["V_Axis"] (the
    ``PropertyLinkSub`` assignment form) — so accept either; an
    empty list becomes "" (a whole-object axis, e.g. an
    ``App::Line``).
    """
    if axis_ref is None:
        return None
    try:
        obj, sub = axis_ref
    except Exception:
        return None
    if isinstance(sub, (list, tuple)):
        sub = sub[0] if sub else ""
    return (obj, sub if isinstance(sub, str) else "")


def resolve_axis(axis_ref):
    """(base Vector, direction Vector) of a revolve axis, or None.

    ``axis_ref`` is (object, subname): a sketch ("H_Axis" / "V_Axis" /
    "EdgeN"), a Body origin axis (``App::Line``, subname "") or any
    model edge ("EdgeN").  Only straight lines resolve — an arc or
    curve edge is not a valid axis and returns None.  All coordinates
    are global (document) coordinates.
    """
    axis_ref = _norm_axis_ref(axis_ref)
    if axis_ref is None:
        return None
    try:
        obj, sub = axis_ref
    except Exception:
        return None
    try:
        if obj.isDerivedFrom("Sketcher::SketchObject"):
            if sub == "H_Axis":
                return (obj.Placement.Base,
                        obj.Placement.Rotation.multVec(App.Vector(1, 0, 0)))
            if sub == "V_Axis":
                return (obj.Placement.Base,
                        obj.Placement.Rotation.multVec(App.Vector(0, 1, 0)))
        if obj.isDerivedFrom("App::Line"):
            try:
                direction = obj.Shape.Edges[0].Curve.Direction
            except Exception:
                return None
            vec = App.Vector(direction)
            vec.normalize()
            return (obj.Placement.Base, vec)
        if isinstance(sub, str) and sub.startswith("Edge"):
            try:
                edge = obj.getSubObject(sub)
            except Exception:
                return None
            if edge is None or not hasattr(edge, "Curve"):
                return None
            try:
                if edge.Curve.TypeId != "Part::GeomLine":
                    return None
                direction = edge.Curve.Direction
                base = edge.Vertexes[0].Point
            except Exception:
                return None
            vec = App.Vector(direction)
            vec.normalize()
            return (base, vec)
    except Exception:
        return None
    return None


def axis_candidates(doc, body, sketch, include_others=True):
    """(label, axis_ref) pairs the panel's axis list offers: the
    profile sketch's H/V axes (only once a profile sketch exists —
    they are not clickable in the canvas), the Body origin axes, and
    (F5) every other sketch's axes and drawn straight edges,
    labelled by sketch.  The normal axis (``N_Axis``) is never
    listed: it is perpendicular to its own sketch's plane, so it
    can never be a valid axis.  ``include_others`` is False for
    callers whose list must stay exactly as it was (the Pattern
    direction list).
    """
    cands = []
    if sketch is not None:
        cands.append(("Sketch H axis", (sketch, "H_Axis")))
        cands.append(("Sketch V axis", (sketch, "V_Axis")))
    if body is not None:
        try:
            origin = body.Origin
            feats = origin.OriginFeatures if origin else []
        except Exception:
            feats = []
        for role, label in (("X_Axis", "Body X axis"),
                            ("Y_Axis", "Body Y axis"),
                            ("Z_Axis", "Body Z axis")):
            for feat in feats:
                if getattr(feat, "Role", "") == role:
                    cands.append((label, (feat, "")))
    if include_others and doc is not None:
        try:
            others = [o for o in doc.Objects
                      if o.isDerivedFrom("Sketcher::SketchObject")
                      and o is not sketch]
        except Exception:
            others = []
        for other in others:
            label = other.Label
            cands.append(("%s H axis" % label, (other, "H_Axis")))
            cands.append(("%s V axis" % label, (other, "V_Axis")))
            try:
                shape = other.Shape
                edges = shape.Edges if shape is not None else []
            except Exception:
                edges = []
            for i, _edge in enumerate(edges):
                sub = "Edge%d" % (i + 1)
                if resolve_axis((other, sub)) is None:
                    continue  # an arc or curve edge is not an axis
                cands.append(("%s %s" % (label, sub), (other, sub)))
    return cands


def profile_plane(profile):
    """(base Vector, normal Vector) of a profile's plane, or None.

    ``profile`` is a sketch object, or a (feature, "FaceN") face ref
    (F2).  A non-planar face has no plane, and None has none — both
    return None, and callers let the feature decide instead of
    refusing on a guess.
    """
    if profile is None:
        return None
    try:
        if isinstance(profile, tuple):
            obj, sub = profile
            face = obj.getSubObject(sub)
            if face is None:
                return None
            surface = getattr(face, "Surface", None)
            if getattr(surface, "TypeId", "") != "Part::GeomPlane":
                return None
            normal = App.Vector(surface.Axis)
            normal.normalize()
            return (face.CenterOfMass, normal)
        if profile.isDerivedFrom("Sketcher::SketchObject"):
            normal = profile.Placement.Rotation.multVec(
                App.Vector(0, 0, 1))
            normal.normalize()
            return (profile.Placement.Base, normal)
    except Exception:
        return None
    return None


def axis_line(axis_ref):
    """(base Vector, direction Vector) of an axis ref, or None.

    ``resolve_axis`` plus the sketch normal axis (``N_Axis``): the
    normal is a straight line through the sketch origin, so it
    resolves here even though it can never be a valid revolve axis
    — the refusal check below needs its direction to name the
    reason.  ``resolve_axis`` itself is untouched (its None for
    ``N_Axis`` is load-bearing in the tool-shape builders).
    """
    axis = resolve_axis(axis_ref)
    if axis is not None:
        return axis
    try:
        obj, sub = _norm_axis_ref(axis_ref)
    except Exception:
        return None
    try:
        if (obj is not None and sub == "N_Axis"
                and obj.isDerivedFrom("Sketcher::SketchObject")):
            direction = obj.Placement.Rotation.multVec(
                App.Vector(0, 0, 1))
            direction.normalize()
            return (obj.Placement.Base, direction)
    except Exception:
        return None
    return None


def axis_refusal_reason(axis_ref, profile):
    """Reason string when ``axis_ref`` cannot revolve ``profile``,
    else None.

    The stock feature fails exactly when the axis is perpendicular
    to the profile plane ("Axis must not be perpendicular to the
    sketch plane").  An axis parallel to the plane but offset from
    it builds fine — measured: an XZ-sketch X-direction edge at
    z=5 revolves an XY profile valid (25.1327 mm^3), and a top-face
    profile revolves about the Body X axis at z=0 (F2 gate D) — so
    only perpendicularity is refused, never mere offset.  When the
    plane or the axis cannot be determined (no profile yet, a
    non-planar face, an arc edge) this returns None and the
    feature's own validity check is the backstop.
    """
    if axis_ref is None or profile is None:
        return None
    plane = profile_plane(profile)
    if plane is None:
        return None
    line = axis_line(axis_ref)
    if line is None:
        return None
    _base, normal = plane
    _axis_base, direction = line
    try:
        if abs(direction.dot(normal)) > 1.0 - 1e-6:
            return ("That axis is perpendicular to the profile's "
                    "plane, so the feature cannot build — pick an "
                    "axis that runs along the profile's plane (an "
                    "edge or axis in the same plane as the profile).")
    except Exception:
        return None
    return None


def axis_label(axis_ref, doc=None, body=None, sketch=None):
    """Display label for an axis ref: the candidate label when it is
    a standard axis, else "EdgeN of <object label>"."""
    if axis_ref is None:
        return "Select"
    for label, ref in axis_candidates(doc, body, sketch):
        if ref[0] == axis_ref[0] and ref[1] == axis_ref[1]:
            return label
    obj, sub = axis_ref
    try:
        name = obj.Label
    except Exception:
        name = "?"
    return "%s of %s" % (sub if sub else "axis", name)


def revolve_angle_intervals(angle, angle2=0.0, type_="Angle",
                            reversed_=False, midplane=False):
    """[(a0, a1), ...] swept-angle intervals, in degrees, of a
    Revolution with these parameters — the sign convention of the
    stock feature, verified against probe4 (Dec 5): unreversed
    "Angle" sweeps [0, +Angle]; Reversed sweeps [0, -Angle];
    Midplane sweeps [-Angle/2, +Angle/2]; "TwoAngles" sweeps
    [0, +Angle] and [-Angle2, 0], Reversed swaps the two sides.
    """
    angle = float(angle)
    angle2 = float(angle2)
    if type_ == "?TwoAngles":
        if reversed_:
            return [(0.0, -angle), (angle2, 0.0)]
        return [(0.0, angle), (-angle2, 0.0)]
    if midplane:
        return [(-angle / 2.0, angle / 2.0)]
    if reversed_:
        return [(0.0, -angle)]
    return [(0.0, angle)]


def revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2=0.0,
                                  type_="Angle", reversed_=False,
                                  midplane=False):
    """The revolved tool solid for given faces + axis, or None.

    The revolution core of ``revolve_tool_shape`` — the faces may come
    from a sketch profile or from a picked solid face (F2). Used for
    the operation auto-detection (and for nothing else — the feature
    itself is the real solid).
    """
    if not faces:
        return None
    axis = resolve_axis(axis_ref)
    if axis is None:
        return None
    base, direction = axis
    intervals = revolve_angle_intervals(angle, angle2, type_,
                                        reversed_, midplane)
    solids = []
    for a0, a1 in intervals:
        if abs(a1 - a0) < 1e-9:
            continue
        for face in faces:
            try:
                moved = face.copy()
                if abs(a0) > 1e-9:
                    moved.rotate(base, direction, a0)
                solid = moved.revolve(base, direction, a1 - a0)
            except Exception:
                continue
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


def revolve_tool_shape(sketch, subs, axis_ref, angle, angle2=0.0,
                       type_="Angle", reversed_=False, midplane=False):
    """The revolved tool solid for the profile, or None.

    Built from the profile faces revolved about the resolved axis
    over ``revolve_angle_intervals``.  Used for the operation
    auto-detection (and for nothing else — the feature itself is the
    real solid), mirroring ``tool_shape`` for extrude.
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    return revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2,
                                         type_, reversed_, midplane)


def detect_operation_revolve(body, sketch, subs, axis_ref, angle,
                             angle2=0.0, type_="Angle", reversed_=False,
                             midplane=False, feature=None):
    """Auto-detected operation for a revolve (same three-way rule as
    ``detect_operation`` — see ``_detect_from_tool``).  Returns
    "NewBody" when there is no solid yet, when the tool cannot be
    built, when no axis is picked, or when the extent type has no
    bounded tool.
    """
    if type_ not in ("Angle", "?TwoAngles"):
        return "NewBody"
    tool = revolve_tool_shape(sketch, subs, axis_ref, angle, angle2,
                              type_, reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def detect_operation_revolve_faces(body, faces, axis_ref, angle,
                                   angle2=0.0, type_="Angle",
                                   reversed_=False, midplane=False,
                                   feature=None):
    """Auto-detected operation for a revolve from a solid-face profile
    (F2): the same three-way rule as ``detect_operation_revolve``,
    with the tool revolved from the picked face instead of from a
    sketch profile.
    """
    if type_ not in ("Angle", "?TwoAngles"):
        return "NewBody"
    tool = revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2,
                                         type_, reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def profile_crosses_axis(sketch, subs, axis_ref):
    """True when the revolve axis passes through the profile face —
    the S11 failure (a profile crossing its axis fails recompute with
    no panel-level guidance).  Only decidable when the axis lies in
    the sketch plane (sketch H/V axes, sketch edges): the profile's
    closed wires are tested in sketch-local 2D for vertices strictly
    on both sides of the axis line.  Out-of-plane axes (Body axes,
    model edges) return False — the feature-validity check still
    greys OK for those, with the generic message.
    """
    axis = resolve_axis(axis_ref)
    if axis is None or sketch is None:
        return False
    base, direction = axis
    try:
        inv = sketch.Placement.inverse()
        base_l = inv.multVec(base)
        dir_l = inv.Rotation.multVec(direction)
        if abs(dir_l.z) > 1e-6:
            return False
        dx, dy = dir_l.x, dir_l.y
        faces = profile_faces(sketch, subs)
        for face in faces:
            try:
                wires = face.Wires
            except Exception:
                continue
            for wire in wires:
                ds = []
                for vertex in wire.Vertexes:
                    p = inv.multVec(vertex.Point)
                    ds.append((p.x - base_l.x) * dy
                              - (p.y - base_l.y) * dx)
                if ds and min(ds) < -1e-6 and max(ds) > 1e-6:
                    return True
    except Exception:
        return False
    return False


def create_guided_revolution(doc, body, sketch, axis_ref, angle=360.0):
    """Create a Revolution on ``sketch`` about ``axis_ref`` in ``body``
    and recompute — the same App calls the stock flow makes, and the
    helper the guided panel drives.  No transaction is opened here —
    the GUI panel owns the transaction; the headless corpus calls this
    directly.
    """
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body.addObject(rev)
    if sketch is not None:
        rev.Profile = sketch
    if axis_ref is not None:
        obj, sub = _norm_axis_ref(axis_ref)
        rev.ReferenceAxis = (obj, [sub])
    rev.Angle = float(angle)
    doc.recompute()
    return rev


# ---------------------------------------------------------------------------
# Sketch helpers (headless-safe), moved verbatim from
# ModernDisplayGuided in R-18 slice 26: sketch discovery,
# closure checks, open-gap records, the construction fix
# and the origin-plane / planar-face picks.  The guided
# panels resolve these through the Guided re-export shim
# (SketchCore's plane_entries imports this module
# directly since slice 28);
# nothing here touches Qt or the view, and the cluster
# references no module global, so no import joins this
# module.  close_gaps_by_coincidence (Sketcher global)
# joined this module in slice 29 (below); create_sketch
# (local ModernDisplaySketch import) stayed in Guided.
# ---------------------------------------------------------------------------

def find_sketches(doc, body=None):
    """Sketches usable as a profile, preferring the Body's own."""
    sketches = [o for o in doc.Objects
                if o.isDerivedFrom("Sketcher::SketchObject")]
    if body is not None:
        in_body = [s for s in sketches if body.hasObject(s)]
        if in_body:
            return in_body
    return sketches


def sketch_is_closed(sketch):
    """True if the sketch has at least one closed wire (whole-sketch Pad
    needs this; Dec 5 rule: only closure matters, fully constrained
    is NOT required)."""
    try:
        shape = sketch.Shape
    except Exception:
        return False
    if shape.isNull():
        return False
    wires = shape.Wires
    return any(w.isClosed() for w in wires)


def sketch_fully_closed(sketch):
    """True if the sketch has at least one wire and EVERY wire is closed.

    A whole-sketch Pad needs this: one open regular line anywhere
    breaks it ("Wire is not closed").  Construction geometry is not in
    the Shape, so it never counts here.  (Architect SF-2 / note 6:
    ``sketch_is_closed`` is true when ANY wire is closed, which lets a
    mixed sketch past validation and fail only at accept().)
    """
    try:
        shape = sketch.Shape
    except Exception:
        return False
    if shape.isNull():
        return False
    wires = shape.Wires
    return bool(wires) and all(w.isClosed() for w in wires)


def _open_end_records(sketch):
    """[(geoId, posId, local_point, global_point)] for the sketch's
    true open ends.

    Counts endpoint occurrences over the REGULAR (non-construction)
    geometry in sketch-local coordinates: an endpoint occurring
    exactly once is an open end.  Construction geometry is not in
    the Shape, so it never counts; external geometry is not in
    ``sketch.Geometry``, so it never counts either.  Coincident
    endpoints count once per geometry sharing them, so a closed
    rectangle corner (two lines) is not an open end, a line dangling
    from a corner is (its free end counts once), and a near-miss
    (endpoints a few 1e-5 mm apart) counts as two open ends — the
    case the Validate fix snaps shut.  Endpoints are keyed at 1e-6
    mm, so only sub-nanometre noise merges.  ``posId`` is the
    Sketcher convention: 1 = start, 2 = end.
    """
    records = []
    if sketch is None:
        return records
    try:
        geometry = sketch.Geometry
    except Exception:
        return records
    try:
        placement = sketch.Placement
    except Exception:
        placement = None
    ends = []  # (geoId, posId, local Vector)
    counts = {}
    for geo_id, geo in enumerate(geometry):
        try:
            if sketch.getConstruction(geo_id):
                continue
        except Exception:
            pass
        for pos_id, attr in ((1, "StartPoint"), (2, "EndPoint")):
            try:
                point = getattr(geo, attr)
            except Exception:
                continue
            if point is None:
                continue
            key = (round(point.x, 6), round(point.y, 6))
            counts[key] = counts.get(key, 0) + 1
            ends.append((geo_id, pos_id, point))
    for geo_id, pos_id, point in ends:
        key = (round(point.x, 6), round(point.y, 6))
        if counts.get(key, 0) != 1:
            continue
        if placement is not None:
            try:
                global_point = placement.multVec(point)
            except Exception:
                global_point = point
        else:
            global_point = point
        records.append((geo_id, pos_id, point, global_point))
    return records


def open_endpoints(sketch):
    """Open ends of the sketch, as (x, y) sketch-plane pairs.

    P4 semantics (corrected from P1): only TRUE open ends — an
    endpoint occurring exactly once over the regular geometry —
    in sketch-local coordinates.  P1 returned every vertex of
    every open wire, closed corners included, which named the gap
    wrong (a U-shape reported four points for a two-end gap).
    """
    return [(round(p.x, 3), round(p.y, 3))
            for _gid, _pos, p, _g in _open_end_records(sketch)]


def open_gap_points(sketch):
    """Global positions of the sketch's open ends, as [App.Vector].

    The 3D-view gap highlight (Piece 4) marks exactly these points.
    """
    return [g for _gid, _pos, _p, g in _open_end_records(sketch)]


def open_gap_endpoints(sketch):
    """(geoId, posId) of every open endpoint — the addresses the
    Validate fix constrains and the construction fix marks."""
    return [(gid, pos) for gid, pos, _p, _g in _open_end_records(sketch)]


def open_gap_geometries(sketch):
    """GeoIds of the regular geometries with an open endpoint — the
    "open lines" the construction fix marks.  A geometry whose
    endpoints all coincide with others (e.g. the bottom of a
    U-shape, or every side of a closed rectangle next to a stray
    line) is NOT open, so it survives the fix and the closed wire
    it belongs to stays a valid profile."""
    return sorted({gid for gid, _pos, _p, _g in _open_end_records(sketch)})


def nearest_gap_distance(sketch):
    """Distance in mm between the two closest open ends, or None
    when fewer than two open ends exist.  Names how wide the gap
    is — and whether the Validate fix can snap it (its tolerance
    is 1e-4 mm)."""
    points = open_gap_points(sketch)
    if len(points) < 2:
        return None
    best = None
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            try:
                d = points[i].distanceToPoint(points[j])
            except Exception:
                continue
            if best is None or d < best:
                best = d
    return best


def mark_open_geometry_construction(sketch):
    """Turn every regular geometry with an open endpoint into
    construction geometry, so the profile closes on the closed wire
    that is left (a stray line next to a closed rectangle leaves
    the rectangle; a U-shape's sides go construction and the
    bottom line is left open, honestly reported — there is no
    closed wire to fall back on).  Returns [geoId] marked, and
    recomputes when non-empty."""
    if sketch is None:
        return []
    marked = []
    try:
        for geo_id in open_gap_geometries(sketch):
            try:
                if sketch.getConstruction(geo_id):
                    continue
            except Exception:
                pass
            try:
                sketch.setConstruction(geo_id, True)
                marked.append(geo_id)
            except Exception:
                pass
        if marked:
            try:
                sketch.Document.recompute()
            except Exception:
                pass
    except Exception:
        return []
    return marked


def origin_planes(body):
    """(name, object) pairs for the Body origin planes, XY/XZ/YZ order."""
    planes = []
    try:
        origin = body.Origin
        feats = origin.OriginFeatures if origin else []
    except Exception:
        return planes
    wanted = {"XY_Plane": "XY plane", "XZ_Plane": "XZ plane",
              "YZ_Plane": "YZ plane"}
    by_role = {}
    for feat in feats:
        role = getattr(feat, "Role", "")
        if role in wanted:
            by_role[role] = feat
    for role in ("XY_Plane", "XZ_Plane", "YZ_Plane"):
        if role in by_role:
            planes.append((wanted[role], by_role[role]))
    return planes


def _plane_base_feature(body, feature):
    """The feature owning the solid before the feature under edit.

    On the create path the Body Tip is the new, still-empty feature,
    so the Tip is not the base solid; on the edit path the feature
    is mid-chain and the Tip already contains its effect. The base
    is ``feature.BaseFeature`` when the feature has one, else the
    Tip — the same rule as ``_base_shape``, but returning the
    feature (the sketch attach needs the owner, not just its shape).
    Returns None when there is no prior solid.
    """
    base = None
    if feature is not None:
        try:
            base = feature.BaseFeature
        except Exception:
            base = None
    if base is None:
        try:
            base = body.Tip
        except Exception:
            base = None
    return base


def planar_faces(body, feature=None):
    """(label, (feature, subname)) pairs for planar faces of the
    Body's base solid.

    Lets a new sketch attach to an existing planar face, not only to
    an origin plane. The faces belong to the base solid (see
    ``_plane_base_feature``): reading the Body Tip lists no faces at
    all on the create path, because the Tip is the new empty feature
    (F3 probe: the plane combo showed only origin planes with a
    1000 mm^3 block present). Empty until the Body has a solid.
    """
    faces = []
    try:
        base = _plane_base_feature(body, feature)
        if base is None:
            return faces
        shape = base.Shape
        if shape is None or shape.isNull():
            return faces
        for i, face in enumerate(shape.Faces):
            surf = face.Surface
            if surf.TypeId == "Part::GeomPlane":
                faces.append(("Face %d of %s" % (i + 1, base.Label),
                              (base, "Face%d" % (i + 1))))
    except Exception:
        pass
    return faces


# ---------------------------------------------------------------------------
# Document/Body helpers (headless-safe), moved verbatim
# from ModernDisplayGuided in R-18 slice 27:
# ensure_document, doc_is_live, snapshot_live_doc,
# get_bodies, feature_parent_body.  The guided panels
# (and Sketch, through the Guided shim) resolve these
# through the Guided re-export shim; nothing here
# touches Qt or the view, and the cluster references
# only App plus segment-local names, so no import joins
# this module.  active_body / ensure_body /
# active_body_explicit (Gui global) and
# body_choice_ambiguous stayed in Guided.
# ---------------------------------------------------------------------------

def ensure_document():
    """Return the active document, creating one if none is open.

    R-15 decision (was undocumented, C-S2): the document and the
    Body (ensure_body) are created OUTSIDE the panel transaction,
    deliberately. They are the user's container, not panel work:
    Cancel removes the panel's feature exactly and leaves the empty
    Body/document standing, ready for the next feature. Rolling
    them back on Cancel would also delete a Body the user may have
    started using (a sketch created mid-panel survives Cancel by
    the same rule)."""
    doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument("Modern")
    return doc


def doc_is_live(doc):
    """True when ``doc`` is still an open document — identity, not
    name (R-15: a closed-and-reopened document reuses the name but
    is a different document; watchers and snapshots must never act
    on it by name)."""
    if doc is None:
        return False
    try:
        return any(d is doc for d in App.listDocuments().values())
    except Exception:
        return False


def snapshot_live_doc(snapshot):
    """The live document a panel/watcher snapshot belongs to, or
    None when it is gone (R-15). Snapshots carry the live document
    wrapper (``_doc_obj``) beside its name; when present it is
    authoritative — if that document closed, the snapshot is stale
    even if a same-named document is now open, and the caller must
    disarm/refuse rather than act on the new document. A snapshot
    without the wrapper (built by hand, consumed immediately)
    falls back to the name lookup."""
    doc = snapshot.get("_doc_obj") if snapshot else None
    if doc is not None:
        return doc if doc_is_live(doc) else None
    try:
        return App.getDocument(snapshot["doc"])
    except Exception:
        return None


def get_bodies(doc):
    return [o for o in doc.Objects
            if o.isDerivedFrom("PartDesign::Body")]


def feature_parent_body(feature):
    """The PartDesign Body owning ``feature``, or None."""
    if feature is None:
        return None
    try:
        parent = feature.getParentGeoFeatureGroup()
        if parent is not None and parent.isDerivedFrom("PartDesign::Body"):
            return parent
    except Exception:
        pass
    try:
        doc = feature.Document
        for body in get_bodies(doc):
            if body.hasObject(feature):
                return body
    except Exception:
        pass
    return None



# ---------------------------------------------------------------------------
# Close-gaps helper (headless-safe), moved verbatim from
# ModernDisplayGuided in R-18 slice 29.  It stayed in
# Guided through slice 26 because it reads the Sketcher
# global; Sketcher is App-level (SketchCore already
# imports it at the top) and its only other global,
# open_gap_endpoints, has lived here since slice 26, so
# this module now imports Sketcher directly, guarded
# exactly as Guided guards it (Sketcher = None on
# failure, which the function's None check handles).
# This module still never imports Guided, Sketch or
# SketchCore, so there is no cycle either import order.
# The panel code in Guided resolves
# close_gaps_by_coincidence through the shim;
# create_sketch (local ModernDisplaySketch import)
# stayed in Guided.
# ---------------------------------------------------------------------------

def close_gaps_by_coincidence(sketch, tolerance=1e-4):
    """Close the gap the Validate-sketch way: add coincident
    constraints on the open endpoints.

    Stock detection (``detectMissingPointOnPointConstraints`` at the
    stock default tolerance 1e-4 mm — the Validate dialog's default
    list entry), scoped to pairs touching an open end, so the fix
    only ever constrains the gap and never the sketch's other
    unconstrained corners.  The solver snaps near-miss ends
    together on recompute (measured: a 5e-5 mm miss closes and the
    Pad proceeds at exactly 1000 mm^3); ends further apart than the
    tolerance are not found and nothing is added.  Returns
    (added, found): constraints added, and missing coincidences
    detected in the whole sketch.  Recomputes when anything was
    added.
    """
    if sketch is None or Sketcher is None:
        return (0, 0)
    try:
        open_ends = set(open_gap_endpoints(sketch))
        if not open_ends:
            return (0, 0)
        sketch.detectMissingPointOnPointConstraints(float(tolerance),
                                                  True)
        missing = list(sketch.MissingPointOnPointConstraints)
        added = 0
        for first, first_pos, second, second_pos, _type in missing:
            if ((first, first_pos) in open_ends
                    or (second, second_pos) in open_ends):
                try:
                    sketch.addConstraint(Sketcher.Constraint(
                        "Coincident", first, first_pos, second,
                        second_pos))
                    added += 1
                except Exception:
                    pass
        if added:
            try:
                sketch.Document.recompute()
            except Exception:
                pass
        return (added, len(missing))
    except Exception:
        return (0, 0)



# ---------------------------------------------------------------------------
# Guided Pocket core helpers (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18 slice 30.
# This is the bounded helpers-first subset of the Pocket
# core: the interval mapping, the F4 two-lengths refusal,
# the cut tool shape and removed volume, and the
# headless create mirror.  The cluster reads only the
# App global (already imported above under the same
# alias) and GuidedCore-resident helpers (profile_faces
# / tool_shape_from_faces / _base_shape), so no new
# import was needed; this module still never imports
# Guided, Sketch or SketchCore, so there is no cycle
# either import order.  The panel code in Guided (the
# Extrude Cut path and the Pocket panel, which stays in
# Guided's Gui-only block) resolves these names through
# the shim.
# ---------------------------------------------------------------------------

def pocket_params_for_interval(lo, hi):
    """Pocket (Type, Length, Length2, Reversed, Midplane) whose cut
    volume is exactly the tool interval [lo, hi] along the sketch
    normal.  Pocket cuts -normal by default (Dec 5 finding), so the
    mapping mirrors the Pad tool interval (see tool_interval)."""
    lo = float(lo)
    hi = float(hi)
    if lo < 0.0 and hi > 0.0 and abs(lo + hi) < 1e-9:
        return ("Length", hi - lo, 0.0, False, True)
    if lo == 0.0:
        return ("Length", hi, 0.0, True, False)
    if hi == 0.0:
        return ("Length", -lo, 0.0, False, False)
    return ("TwoLengths", -lo, hi, False, False)


# F4 (D6): the stock two-sided extent with different lengths cannot
# be built on this version — the feature comes out invalid — so the
# guided panels never write "TwoLengths" to a feature: the option is
# disabled-with-reason and the commit path refuses it loudly instead.
# The underlying repair is C-SH1. Defined at module level (outside
# the Gui-only block below) so the SH-5 corpus case can assert the
# refusal headlessly.
TWO_DIMENSIONS_UNAVAILABLE = (
    "\u201cTwo dimensions\u201d is not available yet: two-sided "
    "with different lengths cannot be built in this version. "
    "Use Direction \u201cTwo sides\u201d, or two one-sided "
    "features, instead.")


def two_lengths_refusal(type_):
    """The F4 (D6) refusal for a two-sided extent with different
    lengths: the user-facing reason, or None when the type is
    buildable. Shared by the panels' validation and commit paths so
    the reason cannot drift — and by the SH-5 corpus case, which
    asserts the refusal headlessly."""
    if type_ == "TwoLengths":
        return TWO_DIMENSIONS_UNAVAILABLE
    return None


# ---------------------------------------------------------------------------
# Piece 6a core: guided Pocket — cut interval / removed volume (GUI-optional)
# ---------------------------------------------------------------------------

def pocket_cut_interval(length, length2, type_, reversed_, midplane,
                        side=None):
    """(lo, hi) along the sketch normal that a Pocket with these
    params actually removes, or None for an unbounded / unbuildable
    type.

    Pocket cuts -normal by default (Dec 5 finding — the trap this
    piece surfaces): Length extends -normal, Reversed flips it to
    +normal; Midplane splits Length either side.  This is the inverse
    of ``pocket_params_for_interval`` (which maps a Pad interval to
    Pocket params); the two agree on every case the panel offers.
    "ThroughAll" is unbounded, so it returns None — use
    ``pocket_tool_shape`` with a base shape for that case.
    "?TwoLengths" returns None too: stock 26.3 cannot build such a
    Pocket at all ("Resulting fused extrusion is null", measured
    Dec 5 in every SideType combination), so there is no interval a
    panel could honestly show for it.
    """
    length = float(length)
    if type_ == "ThroughAll":
        return None
    if type_ != "Length":
        return None
    if side == "Two sides":
        # R-19 (probed): Length goes the Reversed way, Length2
        # the other way.
        if reversed_:
            return (-float(length2), length)
        return (-length, float(length2))
    if side == "Symmetric" or midplane:
        return (-length / 2.0, length / 2.0)
    if reversed_:
        return (0.0, length)
    return (-length, 0.0)


def pocket_tool_shape_faces(faces, normal, origin, length, length2=0.0,
                            type_="Length", reversed_=False, midplane=False,
                            base_shape=None, side=None):
    """The tool solid a Pocket with these params would remove, for
    given faces + normal + origin (F2: a solid-face profile has no
    sketch placement to take the normal and origin from — the face
    supplies both). "ThroughAll" extrudes the profile through the
    base solid's whole extent along the normal in the cut direction.
    Returns None when there is no tool (no profile faces, no base
    for ThroughAll, empty interval).
    """
    if type_ == "ThroughAll":
        if not faces or base_shape is None:
            return None
        try:
            bbox = base_shape.BoundBox
            corners = [
                App.Vector(x, y, z)
                for x in (bbox.XMin, bbox.XMax)
                for y in (bbox.YMin, bbox.YMax)
                for z in (bbox.ZMin, bbox.ZMax)
            ]
            dots = [(c - origin).dot(normal) for c in corners]
            lo = min(dots) - 1.0
            hi = max(dots) + 1.0
        except Exception:
            return None
        if side == "Symmetric" or midplane:
            span_lo, span_hi = lo, hi
        elif side == "Two sides":
            # R-19 (probed): through-all on the Reversed side,
            # Length2 on the other.
            if reversed_:
                span_lo, span_hi = -float(length2), hi
            else:
                span_lo, span_hi = lo, float(length2)
        elif reversed_:
            span_lo, span_hi = 0.0, hi
        else:
            span_lo, span_hi = lo, 0.0
        if span_hi - span_lo <= 0.0:
            return None
        solids = []
        for face in faces:
            try:
                solid = face.extrude(normal * (span_hi - span_lo))
            except Exception:
                continue
            if abs(span_lo) > 1e-9:
                try:
                    solid.translate(normal * span_lo)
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
    interval = pocket_cut_interval(length, length2, type_, reversed_,
                                   midplane, side=side)
    if interval is None:
        return None
    lo, hi = interval
    if hi - lo <= 0.0:
        return None
    tool = tool_shape_from_faces(faces, normal, hi - lo, 0.0, "Length",
                                 False, False)
    if tool is None:
        return None
    if abs(lo) > 1e-9:
        try:
            tool.translate(normal * lo)
        except Exception:
            pass
    return tool


def pocket_tool_shape(sketch, subs, length, length2=0.0, type_="Length",
                      reversed_=False, midplane=False, base_shape=None,
                      side=None):
    """The tool solid a Pocket with these params would remove.

    Bounded types use the cut interval (see pocket_cut_interval)
    via the shared ``tool_shape`` builder, translated to the
    interval.  "ThroughAll" extrudes the profile through the base
    solid's whole extent along the sketch normal in the cut
    direction (Reversed False cuts -normal, True +normal — measured
    Dec 5), so the removed volume is computable even though the
    extent is unbounded.  Returns None when there is no tool (no
    profile faces, no base for ThroughAll, empty interval).
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    except Exception:
        normal = App.Vector(0, 0, 1)
    try:
        origin = sketch.Placement.Base
    except Exception:
        origin = App.Vector(0, 0, 0)
    return pocket_tool_shape_faces(faces, normal, origin, length,
                                   length2, type_, reversed_, midplane,
                                   base_shape, side=side)


def pocket_removed_volume(body, sketch, subs, length, length2=0.0,
                          type_="Length", reversed_=False, midplane=False,
                          feature=None, side=None):
    """Volume in mm^3 the Pocket params would remove from the Body's
    existing solid, 0.0 when the tool misses it entirely, None when
    there is no solid to cut or no tool to cut with.

    This is the panel's headline check (Piece 6a): a Pocket whose
    tool misses the solid removes NOTHING yet stays valid in stock
    PartDesign (measured Dec 5: Length 5, Reversed False on the
    corpus solid leaves 1000 mm^3, feature valid) — the panel must
    say so instead of silently succeeding.  Computed geometrically
    (tool ∩ base), so it does not depend on the feature's recompute
    state or the live-preview flag.
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    tool = pocket_tool_shape(sketch, subs, length, length2, type_,
                             reversed_, midplane, base_shape, side=side)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def pocket_removed_volume_faces(body, faces, normal, origin, length,
                                length2=0.0, type_="Length",
                                reversed_=False, midplane=False,
                                feature=None, side=None):
    """Volume in mm^3 the Pocket params would remove, for a solid-face
    profile (F2): the same geometric (tool ∩ base) rule as
    ``pocket_removed_volume``, with the tool built from the picked
    face along its normal. ``origin`` is the face's centre of mass
    (the ThroughAll extent reference).
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    tool = pocket_tool_shape_faces(faces, normal, origin, length,
                                   length2, type_, reversed_, midplane,
                                   base_shape, side=side)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def create_guided_pocket(doc, body, sketch, depth=5.0, reversed_=True):
    """Create a Pocket on ``sketch`` in ``body`` and recompute.

    The headless mirror of what the guided Pocket panel commits:
    stock ``PartDesign::Pocket``, ``Profile = sketch``, Type Length,
    Length ``depth``, Reversed ``reversed_`` (default True — the
    panel default, cutting +normal into the corpus solid; stock
    Reversed False cuts -normal, away from it).  No transaction is
    opened here — the GUI panel owns the transaction; the headless
    corpus calls this directly.
    """
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    if sketch is not None:
        pocket.Profile = sketch
    pocket.Type = "Length"
    pocket.Length = float(depth)
    pocket.Reversed = bool(reversed_)
    doc.recompute()
    return pocket




# ---------------------------------------------------------------------------
# Guided pattern / mirror core helpers (headless-safe),
# moved verbatim from ModernDisplayGuided in R-18
# slice 31: the pattern and mirror delta-volume checks
# and the headless create mirrors for LinearPattern /
# PolarPattern / Mirrored.  The cluster references only
# builtins (Exception / float / int / bool) -- no
# module global at all -- so no new import was needed;
# this module still never imports Guided, Sketch or
# SketchCore, so there is no cycle either import order.
# The panel code in Guided (the Pattern and Mirror
# panels, which stay in Guided's Gui-only block)
# resolves these names through the shim.
# ---------------------------------------------------------------------------

def pattern_delta_volume(feature, base):
    """Signed volume change (pattern - base) in mm^3 for a
    LinearPattern / PolarPattern ``feature`` against ``base`` (the
    feature whose solid it patterns — normally the pattern's
    BaseFeature), or None when either shape is missing/invalid.

    The panel's headline geometric check: a pattern whose copies
    all miss the solid (or coincide with the original) leaves the
    volume exactly at the base volume, while the feature itself
    stays valid — so the panel reads the delta, never validity
    alone. (Probes p10b_probe2/7: Direction None is valid with
    the base shape; Originals [] is valid with a null shape when
    never set, or the stale last-computed shape when emptied
    after a compute — the panel never reads a delta without an
    original.) A pattern that builds has a non-zero delta (copies
    add or remove volume); copies UNION, they do not sum (probe10).
    """
    if feature is None or base is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        bshape = base.Shape
        if fshape is None or fshape.isNull():
            return None
        if bshape is None or bshape.isNull():
            return None
        return float(fshape.Volume) - float(bshape.Volume)
    except Exception:
        return None


def create_guided_linear_pattern(doc, body, original, direction,
                                 mode="Spacing", size=10.0,
                                 occurrences=3, reversed_=False):
    """Create a LinearPattern on ``original`` along ``direction``
    (an (object, subname) ref — sketch axis, origin axis, model
    edge, or model face) and recompute.

    The headless mirror of what the guided Pattern panel commits
    in Rectangular mode: stock ``PartDesign::LinearPattern``,
    ``Originals = [original]``, ``Direction = direction``,
    ``Mode`` 'Spacing' (``Offset = size``) or 'Extent'
    (``Length = size``), ``Occurrences``, ``Reversed``.
    ``body.addObject`` does NOT advance the Tip for a Transformed
    feature (probe5), so the Tip is set explicitly here — the
    panel does the same in ``accept()`` — and the recompute after
    it keeps BaseFeature on the original (probe7). No transaction
    is opened here — the GUI panel owns the transaction.
    """
    lp = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(lp)
    if original is not None:
        lp.Originals = [original]
    if direction is not None:
        lp.Direction = (direction[0], [direction[1]])
    lp.Mode = mode
    if mode == "Spacing":
        lp.Offset = float(size)
    else:
        lp.Length = float(size)
    lp.Occurrences = int(occurrences)
    lp.Reversed = bool(reversed_)
    body.Tip = lp
    doc.recompute()
    return lp


def create_guided_polar_pattern(doc, body, original, axis,
                                mode="Extent", size=360.0,
                                occurrences=3, reversed_=False):
    """Create a PolarPattern on ``original`` about ``axis`` (an
    (object, subname) ref — sketch N_Axis / H_Axis / V_Axis, an
    origin axis, or a model edge; NOT a model face — stock goes
    Invalid on a face axis, probe5) and recompute.

    The headless mirror of what the guided Pattern panel commits
    in Circular mode: stock ``PartDesign::PolarPattern``,
    ``Originals = [original]``, ``Axis = axis``, ``Mode`` 'Extent'
    (``Angle = size``) or 'Spacing' (``Offset = size``),
    ``Occurrences``, ``Reversed``. Tip handling is the LinearPattern
    mirror (see ``create_guided_linear_pattern``).
    """
    pp = doc.addObject("PartDesign::PolarPattern", "PolarPattern")
    body.addObject(pp)
    if original is not None:
        pp.Originals = [original]
    if axis is not None:
        pp.Axis = (axis[0], [axis[1]])
    pp.Mode = mode
    if mode == "Spacing":
        pp.Offset = float(size)
    else:
        pp.Angle = float(size)
    pp.Occurrences = int(occurrences)
    pp.Reversed = bool(reversed_)
    body.Tip = pp
    doc.recompute()
    return pp


def mirror_delta_volume(feature, base):
    """Signed volume change (mirror - base) in mm^3 for a
    ``PartDesign::Mirrored`` ``feature`` against ``base`` (the
    feature whose solid it mirrors — normally the mirror's
    BaseFeature), or None when either shape is missing/invalid.

    The panel's headline geometric check: a mirror whose copy
    falls outside the solid (or coincides with the original)
    leaves the volume exactly at the base volume, while the
    feature itself stays valid — so the panel reads the delta,
    never validity alone (probes p10c_probe §3/§8: XY-plane and
    top-face mirrors are valid at exactly the base volume).
    Mirrored-specific traps (probes p10c_probe §5): no plane +
    Originals is INVALID with a null shape (unlike a Pattern,
    which stays valid) — ``isValid()`` False reads as None here;
    Originals emptied after a compute is valid with the STALE
    shape — the panel never reads a delta without an original, so
    the stale read cannot happen there. A mirror that builds has
    a non-zero delta (the copy adds or removes volume).
    """
    if feature is None or base is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        bshape = base.Shape
        if fshape is None or fshape.isNull():
            return None
        if bshape is None or bshape.isNull():
            return None
        return float(fshape.Volume) - float(bshape.Volume)
    except Exception:
        return None


def create_guided_mirror(doc, body, original, plane):
    """Create a Mirrored on ``original`` across ``plane`` (an
    (object, subname) ref — an origin plane (``App::Plane``, sub
    ``""``), a datum plane (``PartDesign::Plane``, sub ``""``), or a
    planar face (``FaceN``)) and recompute.

    The headless mirror of what the guided Mirror panel commits:
    stock ``PartDesign::Mirrored``, ``Originals = [original]``,
    ``MirrorPlane = plane``, ``TransformMode`` 'Features'
    (whole-shape mirroring is a recorded follow-up, not v1).
    ``body.addObject`` does NOT advance the Tip for a Transformed
    feature (probe §1/§2), so the Tip is set explicitly here —
    the panel does the same in ``accept()`` — and the recompute
    after it keeps BaseFeature on the original (probe §2). No
    transaction is opened here — the GUI panel owns the
    transaction.
    """
    mir = doc.addObject("PartDesign::Mirrored", "Mirrored")
    body.addObject(mir)
    mir.TransformMode = "Features"
    if original is not None:
        mir.Originals = [original]
    if plane is not None:
        mir.MirrorPlane = (plane[0], [plane[1]])
    body.Tip = mir
    doc.recompute()
    return mir




# ---------------------------------------------------------------------------
# Guided offset-plane helpers (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18 slice 32:
# the inch-to-mm constant, the signed offset rule, the
# planar-face support refusal and the headless create
# mirror for PartDesign::Plane.  The cluster references
# only the App global (already imported above under the
# same alias), segment-local names and builtins, so no
# new import was needed; this module still never
# imports Guided, Sketch or SketchCore, so there is no
# cycle either import order.  The panel code in Guided
# (the Offset Plane panel, which stays in Guided's
# Gui-only block) resolves these names through the
# shim.
# ---------------------------------------------------------------------------

MM_PER_IN = 25.4


def offset_plane_offset_mm(distance_in, flip=False):
    """Signed local-Z AttachmentOffset in mm for a user distance in
    inches. The sign rule (scope §1.1, measured): FlatFace orients
    local +Z along the picked face's outward normal, so a Modern
    offset INTO the solid is a NEGATIVE local-Z offset — the panel
    takes the distance as a positive number and applies -distance;
    Flip reverses it (positive, out of the solid)."""
    try:
        d = float(distance_in) * MM_PER_IN
    except Exception:
        d = 0.0
    return d if flip else -d


def offset_plane_face_reason(body, obj, sub):
    """None when (obj, sub) is a usable offset-plane support — a
    planar face of a solid feature in ``body`` — else the inline
    refusal string the panel shows. The panel's own datum plane is
    refused (its infinite GeomPlane face would pass the planar test,
    but a plane cannot be offset from itself); sketches, edges,
    vertices, whole-object picks, cross-Body faces and non-planar
    faces are all refused with the reason, never a recompute error.
    """
    if obj is None:
        return "Select a planar face in the canvas."
    if getattr(obj, "TypeId", "") == "PartDesign::Plane":
        return "Pick a model face — not a datum plane."
    if obj.isDerivedFrom("Sketcher::SketchObject"):
        return "Pick a model face — not a sketch."
    if obj.isDerivedFrom("App::Plane") or obj.isDerivedFrom("App::Line"):
        return "Pick a model face on the solid — not an origin plane or axis."
    if not isinstance(sub, str) or not sub.startswith("Face"):
        return "Click on a flat face — not an edge, a vertex, or the whole object."
    try:
        shape = obj.Shape
    except Exception:
        return "That object has no shape to pick a face from."
    if shape is None or shape.isNull():
        return "That object has no shape to pick a face from."
    try:
        idx = int(sub[4:])
    except Exception:
        return "Click on a flat face — not an edge, a vertex, or the whole object."
    if idx < 1 or idx > len(shape.Faces):
        return "That face does not exist on %s." % obj.Label
    try:
        surf = shape.Faces[idx - 1].Surface
    except Exception:
        return "That face cannot be read — pick another flat face."
    if surf.TypeId != "Part::GeomPlane":
        return "That face is not flat — pick a planar face."
    # Body membership last: a face that is not flat is unusable in
    # any Body, so the planar reason outranks the cross-Body one.
    try:
        # Compare by Name: FreeCAD returns a fresh Python wrapper
        # per fetch, so ``is`` / ``==`` on wrappers is False for the
        # same document object (P8).
        in_body = any(o.Name == obj.Name for o in body.Group)
    except Exception:
        in_body = False
    if not in_body:
        return "That face belongs to another Body — pick a face in %s." % body.Label
    return None


def create_guided_offset_plane(doc, body, face_ref, distance_in=0.0,
                               flip=False):
    """Create a PartDesign::Plane in ``body`` offset from ``face_ref``
    — (object, subname-string) — and recompute.

    The headless mirror of what the guided Offset Plane panel
    commits: stock ``PartDesign::Plane`` (``PartDesign::DatumPlane``
    does NOT exist as a document object type — probe §1),
    ``AttachmentSupport`` = the picked face, ``MapMode`` =
    "FlatFace", ``AttachmentOffset.z`` = the signed offset
    (``offset_plane_offset_mm`` — negative into the solid). The Body
    Tip stays the solid feature: ``body.addObject`` does NOT advance
    the Tip for a datum plane (probe §2 — unlike AdditivePipe/Loft,
    whose addObject does). No transaction is opened here — the GUI
    panel owns the transaction.
    """
    obj, sub = face_ref
    if isinstance(sub, (list, tuple)):
        sub = sub[0] if sub else ""
    plane = doc.addObject("PartDesign::Plane", "Plane")
    body.addObject(plane)
    plane.AttachmentSupport = [(obj, [sub])]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(
        App.Vector(0, 0, offset_plane_offset_mm(distance_in, flip)),
        App.Rotation())
    doc.recompute()
    return plane




# ---------------------------------------------------------------------------
# Guided split cluster (headless-safe), moved verbatim
# from ModernDisplayGuided in R-18 slice 33: the split
# margin constant, tool reason / plane / label, plane
# frame, finite tool shape, slice preview pieces /
# volumes, profile-sketch builders, extend / misses
# reasons and the headless create mirror.  Import-home
# decision (deliberate): the cluster references only
# the App / Part / Sketcher globals (already imported
# above -- Sketcher guarded exactly as in Guided),
# segment-local names and builtins, plus a lazy inner
# ``from BOPTools import SplitAPI`` inside
# split_preview_pieces, which moved verbatim and
# joins this module's exact-import witness list; the
# cluster's local ``import Part`` / ``import
# Sketcher`` re-imports were not moved, since both
# names are already bound at the top of both modules.
# This module still never imports Guided, Sketch or
# SketchCore, so there is no cycle either import
# order.  The panel code in Guided (the Split Body
# panel, which stays in Guided's Gui-only block)
# resolves these names through the shim.
# ---------------------------------------------------------------------------

# The v1 App mechanism (scope §2.2, verified by execution on 26.3):
# there is NO PartDesign::Split feature. The net effect of Modern's
# Split Body — Body1 sliced flat at the plane, cap gone, other bodies
# untouched — is a stock PartDesign::Pocket, Type = "UpToFace",
# UpToFace = the splitting tool, with a profile covering the FULL
# cross-section of the target Body. The committed feature carries
# Label "Split Body" while its TypeId stays PartDesign::Pocket
# (architect condition 1; Neal's option-(a) decision, Dec 5).
#
# Q-P12b (profile choice): the face profile the scope first assumed
# is valid for block-like models only. On the P0 corpus model (Pad +
# revolved cylinder) it removes only 500 mm^3 and leaves the
# cylinder's wings above the plane (kept 2856.1945, zmax 10.0),
# while a sketch profile covering the full cross-section achieves
# the true flat split (kept 2549.1021, zmax 5.0 — cross-checked
# against independent Part::Slice verification 2549.1021 /
# 807.0924). The panel therefore ALWAYS builds a profile sketch
# covering the full cross-section (a rectangle over the Body's
# bounding box projected onto the tool plane, with margin), on a
# plane parallel to the tool plane beyond the Body's extreme extent
# on the cap side. The sketch is panel-internal scaffolding: it is
# created by the panel, rebuilt when the tool changes, removed on
# Cancel / Body change, and kept (as the Pocket's Profile) on OK.
#
# Cap side / keep side: the tool plane's normal points at the cap.
# For a FlatFace datum plane the normal is the support face's
# outward normal (the P11 sign rule); for a planar face it is the
# face's outward normal. The Pocket removes the material on the
# +normal side of the tool plane; the keep side is -normal.
#
# Preview (Q-P12a): transient BOPTools.SplitAPI.slice of the target
# Body's Tip shape against a finite plane face spanning the Body
# (built from the tool plane — the datum plane's own Shape is
# infinite and a finite face tool would not span the cross-section).
# Exactly two non-trivial solids = the plane cuts the Body; anything
# else (0 solids: the plane misses entirely; 1 solid: tangent or
# coincident with a boundary) means "the plane misses the body —
# nothing would be removed". The same slice gives the keep / split-
# off volumes for the status readout and the red-cap overlay.


SPLIT_PROFILE_MARGIN = 5.0


def _same_obj(a, b):
    """True when ``a`` and ``b`` are the same document object.
    FreeCAD returns a fresh Python wrapper per fetch, so ``is`` /
    ``==`` on the wrappers is False for the same object (P8) —
    compare by Name."""
    if a is None or b is None:
        return False
    try:
        return a.Name == b.Name
    except Exception:
        return False


def split_tool_reason(body, obj, sub):
    """None when (obj, sub) is a usable splitting tool for ``body``
    — a PartDesign::Plane in this Body, or a planar face of a solid
    feature in this Body — else the inline refusal string the panel
    shows. The tool is what the Pocket cuts UpToFace to, so it must
    resolve inside the target Body; anything else is refused with
    the reason, never a recompute error."""
    if obj is None:
        return "Select a splitting tool in the canvas."
    if getattr(obj, "TypeId", "") == "PartDesign::Plane":
        try:
            in_body = any(o.Name == obj.Name for o in body.Group)
        except Exception:
            in_body = False
        if not in_body:
            return ("That plane belongs to another Body — pick a "
                    "datum plane in %s." % body.Label)
        return None
    if obj.isDerivedFrom("Sketcher::SketchObject"):
        return "Pick a datum plane or a planar face — not a sketch."
    if obj.isDerivedFrom("App::Plane") or obj.isDerivedFrom("App::Line"):
        return ("Pick a datum plane or a planar face — not an origin "
                "plane or axis.")
    if not isinstance(sub, str) or not sub.startswith("Face"):
        return ("Click a datum plane or a flat face — not an edge, a "
                "vertex, or the whole object.")
    try:
        shape = obj.Shape
    except Exception:
        return "That object has no shape to pick a face from."
    if shape is None or shape.isNull():
        return "That object has no shape to pick a face from."
    try:
        idx = int(sub[4:])
    except Exception:
        return ("Click a datum plane or a flat face — not an edge, a "
                "vertex, or the whole object.")
    if idx < 1 or idx > len(shape.Faces):
        return "That face does not exist on %s." % obj.Label
    try:
        surf = shape.Faces[idx - 1].Surface
    except Exception:
        return "That face cannot be read — pick another flat face."
    if surf.TypeId != "Part::GeomPlane":
        return "That face is not flat — pick a planar face."
    # Body membership last: a face that is not flat is unusable in
    # any Body, so the planar reason outranks the cross-Body one
    # (the P11 reason-order fix).
    try:
        in_body = any(o.Name == obj.Name for o in body.Group)
    except Exception:
        in_body = False
    if not in_body:
        return ("That face belongs to another Body — pick a face in "
                "%s." % body.Label)
    return None


def split_tool_plane(tool):
    """(point, normal) of the splitting plane for a tool tuple —
    ("plane", obj) for a datum plane, ("face", (obj, sub)) for a
    planar face. The normal points at the cap side (the side the
    Pocket removes): the support face's outward normal for a
    FlatFace datum plane, the face's outward normal for a face."""
    kind, ref = tool
    if kind == "plane":
        pl = ref.Placement
        return (pl.Base, pl.Rotation.multVec(App.Vector(0, 0, 1)))
    obj, sub = ref
    idx = int(sub[4:])
    face = obj.Shape.Faces[idx - 1]
    surf = face.Surface
    return (surf.Position, surf.Axis)


def split_tool_label(tool):
    """Display string for a tool tuple, or "—" when None."""
    if tool is None:
        return "—"
    kind, ref = tool
    try:
        if kind == "plane":
            return "%s" % ref.Label
        obj, sub = ref
        return "%s %s" % (obj.Label, sub)
    except Exception:
        return "?"


def _plane_frame(point, normal):
    """(rotation, x-axis, y-axis, unit normal) for a plane through
    ``point`` with ``normal``. The rotation maps local +Z to the
    normal (shortest arc); local X/Y are then deterministic."""
    n = App.Vector(normal.x, normal.y, normal.z)
    n.normalize()
    rot = App.Rotation(App.Vector(0, 0, 1), n)
    return (rot, rot.multVec(App.Vector(1, 0, 0)),
            rot.multVec(App.Vector(0, 1, 0)), n)


def split_tool_shape(tool, base_shape):
    """A finite plane face spanning ``base_shape``, on the tool
    plane — the tool shape SplitAPI.slice cuts against. Centred on
    the Body's bounding-box centre projected onto the tool plane
    (the tool point itself can sit far from the Body along the
    plane, e.g. a plane attached to a distant face), sized to the
    projected bounding box plus margin, so the slice always spans
    the full cross-section. A datum plane's own Shape is infinite
    and a finite face tool would not span it — neither is usable
    directly as the slice tool."""
    point, normal = split_tool_plane(tool)
    rot, xax, yax, n = _plane_frame(point, normal)
    bb = base_shape.BoundBox
    centre = App.Vector((bb.XMin + bb.XMax) / 2.0,
                        (bb.YMin + bb.YMax) / 2.0,
                        (bb.ZMin + bb.ZMax) / 2.0)
    # NOTE: Vector.multiply() mutates IN PLACE (verified) — the
    # operators (+, -, *) return new vectors and are used here, so
    # ``n`` / ``xax`` / ``yax`` are never scaled by accident (a
    # scaled ``n`` flips makePlane's local axes and shifts the face
    # off the body — the first-version bug).
    centre_on_plane = centre - n * (centre - point).dot(n)
    corners = [App.Vector(x, y, z)
               for x in (bb.XMin, bb.XMax)
               for y in (bb.YMin, bb.YMax)
               for z in (bb.ZMin, bb.ZMax)]
    us = [(c - centre_on_plane).dot(xax) for c in corners]
    vs = [(c - centre_on_plane).dot(yax) for c in corners]
    half = max(max(us) - min(us), max(vs) - min(vs)) / 2.0 \
        + SPLIT_PROFILE_MARGIN
    origin = centre_on_plane - xax * half - yax * half
    return Part.makePlane(2.0 * half, 2.0 * half, origin, n)


def split_preview_pieces(base_shape, tool):
    """(keep_solid, off_solid) from a transient SplitAPI.slice of
    ``base_shape`` against the tool plane, or (None, None) when the
    plane does not cut the Body. The keep solid is the piece on the
    -normal side of the tool plane (centroid sign), the split-off
    piece the one on the +normal (cap) side. Exactly two solids are
    required: 0 solids = the plane misses the Body entirely, 1
    solid = tangent / coincident with a boundary — in both cases
    nothing would be removed. No document object is created."""
    if base_shape is None or base_shape.isNull():
        return (None, None)
    try:
        from BOPTools import SplitAPI
        tool_shape = split_tool_shape(tool, base_shape)
        res = SplitAPI.slice(base_shape, [tool_shape], "Split")
        solids = list(res.Solids)
    except Exception:
        return (None, None)
    if len(solids) != 2:
        return (None, None)
    point, normal = split_tool_plane(tool)
    n = App.Vector(normal.x, normal.y, normal.z)
    n.normalize()
    try:
        d0 = (solids[0].CenterOfMass - point).dot(n)
        d1 = (solids[1].CenterOfMass - point).dot(n)
    except Exception:
        return (None, None)
    # The slice splits along the plane, so one piece's centroid is
    # on the keep (-normal) side and the other's on the cap side.
    # The keep piece is the one with the smaller signed centroid
    # distance (more negative = further on the keep side).
    if d0 <= d1:
        return (solids[0], solids[1])
    return (solids[1], solids[0])


def split_preview_volumes(base_shape, tool):
    """(keep_mm3, off_mm3) for the preview, or (None, None) when the
    plane does not cut the Body (see ``split_preview_pieces``)."""
    keep, off = split_preview_pieces(base_shape, tool)
    if keep is None or off is None:
        return (None, None)
    try:
        return (float(keep.Volume), float(off.Volume))
    except Exception:
        return (None, None)


def _add_profile_rectangle(sk, x0, y0, x1, y1):
    """A closed rectangle in the sketch, with coincident corners
    (the corpus add_rectangle)."""
    i0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0),
                                         App.Vector(x1, y0, 0)), False)
    i1 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y0, 0),
                                         App.Vector(x1, y1, 0)), False)
    i2 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0),
                                         App.Vector(x0, y1, 0)), False)
    i3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y1, 0),
                                         App.Vector(x0, y0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 2, i1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i1, 2, i2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i2, 2, i3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i3, 2, i0, 1))


def create_split_profile(doc, body, tool, base_shape,
                         margin=SPLIT_PROFILE_MARGIN):
    """Create the panel-internal profile sketch for a split: a
    rectangle covering the Body's full cross-section (Q-P12b), on a
    plane parallel to the tool plane beyond the Body's extreme
    extent on the cap (+normal) side by ``margin``. The Pocket cuts
    from this sketch plane UpToFace to the tool plane, so every bit
    of material on the cap side is removed — the face profile
    (scope §2.2 first draft) is NOT used: on a non-block model it
    leaves the wings above the plane (corpus SF-5: 500 mm^3
    removed, kept 2856.1945, zmax 10.0). Returns (sketch, maxd)
    where maxd is the Body's max signed distance from the tool
    plane on the cap side (negative when the plane misses the
    Body). Unattached + explicit Placement (the corpus step 05
    pattern); the parametric drive is via the tool plane, not this
    sketch."""
    point, normal = split_tool_plane(tool)
    rot, xax, yax, n = _plane_frame(point, normal)
    bb = base_shape.BoundBox
    corners = [App.Vector(x, y, z)
               for x in (bb.XMin, bb.XMax)
               for y in (bb.YMin, bb.YMax)
               for z in (bb.ZMin, bb.ZMax)]
    ds = [(c - point).dot(n) for c in corners]
    maxd = max(ds)
    origin = point + n * (maxd + margin)
    us = [(c - origin).dot(xax) for c in corners]
    vs = [(c - origin).dot(yax) for c in corners]
    sk = doc.addObject("Sketcher::SketchObject", "SketchSplit")
    body.addObject(sk)
    sk.Placement = App.Placement(origin, rot)
    _add_profile_rectangle(sk, min(us) - margin, min(vs) - margin,
                           max(us) + margin, max(vs) + margin)
    doc.recompute()
    return sk, maxd


def split_extend_reason(tool):
    """Why the Extend Splitting Tool(s) checkbox is a no-op for a
    datum-plane tool (architect condition 2): the checkbox is shown
    for Modern parity but disabled, with this reason stated — never
    shown as a working control when it is a no-op. F12: for a FACE
    tool the checkbox is enabled — the split already uses the
    face's plane as-is (the stock Pocket UpToFace stops at the
    target face's PLANE, probe Q2), so checking Extend changes
    nothing; the reason says so. For a datum plane it stays
    disabled: a plane's shape is already infinite, so there is
    nothing to extend."""
    if tool is None:
        return ("Extend is a no-op for a datum plane — its shape is "
                "already infinite, so there is nothing to extend.")
    if tool[0] == "plane":
        return ("Extend is a no-op for this datum plane — its shape "
                "is already infinite, so there is nothing to "
                "extend.")
    return ("Extend is available for this face — the split already "
            "uses the face's plane, so checking it changes nothing.")


def split_misses_reason():
    """The inline warning when the tool plane does not intersect the
    target Body (same rule as the P6 Pocket direction warning): a
    Pocket that removes nothing must say so instead of silently
    succeeding."""
    return "The plane misses the body — nothing would be removed."


def create_guided_split(doc, body, tool, label="Split Body"):
    """Create the Split Body feature in ``body`` for ``tool`` — the
    headless mirror of what the guided Split Body panel commits:
    stock ``PartDesign::Pocket``, Type = "UpToFace", UpToFace = the
    tool, Profile = a sketch covering the full cross-section
    (``create_split_profile`` — Q-P12b), Label "Split Body" while
    TypeId stays PartDesign::Pocket. Returns (pocket, sketch).
    Raises ValueError when the tool plane does not cut the Body
    (the panel refuses with the misses warning instead). No
    transaction is opened here — the GUI panel owns the transaction.
    """
    base = None
    try:
        base = body.Tip.Shape
    except Exception:
        base = None
    if base is None or base.isNull():
        raise ValueError("The target Body has no solid to split.")
    keep, off = split_preview_volumes(base, tool)
    if keep is None or off is None:
        raise ValueError(split_misses_reason())
    poc = doc.addObject("PartDesign::Pocket", "SplitPocket")
    body.addObject(poc)
    sk, _maxd = create_split_profile(doc, body, tool, base)
    poc.Profile = sk
    poc.Type = "UpToFace"
    if tool[0] == "plane":
        poc.UpToFace = (tool[1], ["Face1"])
    else:
        poc.UpToFace = (tool[1][0], [tool[1][1]])
    poc.Label = label
    doc.recompute()
    return poc, sk




# ---------------------------------------------------------------------------
# Hole thread table (headless-safe), moved verbatim
# from ModernDisplayGuided in R-18 slice 34: the
# stock tap-drill table, the G-class clearance
# bands, the class-clearance helper and the
# effective cut-diameter helper.  Import-home
# decision (deliberate): the cluster references
# only segment-local names and builtins -- no
# module global at all -- so no new import was
# needed here and this module's exact-import set
# is unchanged.  This module still never imports
# Guided, Sketch or SketchCore, so there is no
# cycle either import order.  The staying Hole
# core helpers and panel in Guided resolve
# hole_thread_cut_diameter through the shim.
# ---------------------------------------------------------------------------

# F9: stock tap-drill table for PartDesign::Hole, extracted
# mechanically from FeatureHole.cpp (26.3) threadDescription
# (ISO 2306 / ASME / ISO 228 / BS 84).  Do NOT hand-edit:
# regenerate from the pinned source instead.  Per thread
# type, per designation: (thread diameter, pitch, tap-drill
# diameter) — tap-drill 0.0 means stock falls back to a
# family formula (see hole_thread_cut_diameter).
_HOLE_THREAD_TABLE = {
    "ISOMetricProfile": {
        "M1x0.25": (1.000, 0.250, 0.750), "M1.1x0.25": (1.100, 0.250, 0.850), "M1.2x0.25": (1.200, 0.250, 0.950),
        "M1.4x0.3": (1.400, 0.300, 1.100), "M1.6x0.35": (1.600, 0.350, 1.250), "M1.8x0.35": (1.800, 0.350, 1.450),
        "M2x0.4": (2.000, 0.400, 1.600), "M2.2x0.45": (2.200, 0.450, 1.750), "M2.5x0.45": (2.500, 0.450, 2.050),
        "M3x0.5": (3.000, 0.500, 2.500), "M3.5x0.6": (3.500, 0.600, 2.900), "M4x0.7": (4.000, 0.700, 3.300),
        "M4.5x0.75": (4.500, 0.750, 3.700), "M5x0.8": (5.000, 0.800, 4.200), "M6x1.0": (6.000, 1.000, 5.000),
        "M7x1.0": (7.000, 1.000, 6.000), "M8x1.25": (8.000, 1.250, 6.800), "M9x1.25": (9.000, 1.250, 7.800),
        "M10x1.5": (10.000, 1.500, 8.500), "M11x1.5": (11.000, 1.500, 9.500), "M12x1.75": (12.000, 1.750, 10.200),
        "M14x2.0": (14.000, 2.000, 12.000), "M16x2.0": (16.000, 2.000, 14.000), "M18x2.5": (18.000, 2.500, 15.500),
        "M20x2.5": (20.000, 2.500, 17.500), "M22x2.5": (22.000, 2.500, 19.500), "M24x3.0": (24.000, 3.000, 21.000),
        "M27x3.0": (27.000, 3.000, 24.000), "M30x3.5": (30.000, 3.500, 26.500), "M33x3.5": (33.000, 3.500, 29.500),
        "M36x4.0": (36.000, 4.000, 32.000), "M39x4.0": (39.000, 4.000, 35.000), "M42x4.5": (42.000, 4.500, 37.500),
        "M45x4.5": (45.000, 4.500, 40.500), "M48x5.0": (48.000, 5.000, 43.000), "M52x5.0": (52.000, 5.000, 47.000),
        "M56x5.5": (56.000, 5.500, 50.500), "M60x5.5": (60.000, 5.500, 54.500), "M64x6.0": (64.000, 6.000, 58.000),
        "M68x6.0": (68.000, 6.000, 62.000),
    },
    "ISOMetricFineProfile": {
        "M1x0.2": (1.000, 0.200, 0.800), "M1.1x0.2": (1.100, 0.200, 0.900), "M1.2x0.2": (1.200, 0.200, 1.000),
        "M1.4x0.2": (1.400, 0.200, 1.200), "M1.6x0.2": (1.600, 0.200, 1.400), "M1.8x0.2": (1.800, 0.200, 1.600),
        "M2x0.25": (2.000, 0.250, 1.750), "M2.2x0.25": (2.200, 0.250, 1.950), "M2.5x0.35": (2.500, 0.350, 2.150),
        "M3x0.35": (3.000, 0.350, 2.650), "M3.5x0.35": (3.500, 0.350, 3.150), "M4x0.5": (4.000, 0.500, 3.500),
        "M4.5x0.5": (4.500, 0.500, 4.000), "M5x0.5": (5.000, 0.500, 4.500), "M5.5x0.5": (5.500, 0.500, 5.000),
        "M6x0.75": (6.000, 0.750, 5.250), "M7x0.75": (7.000, 0.750, 6.250), "M8x0.75": (8.000, 0.750, 7.250),
        "M8x1.0": (8.000, 1.000, 7.000), "M9x0.75": (9.000, 0.750, 8.250), "M9x1.0": (9.000, 1.000, 8.000),
        "M10x0.75": (10.000, 0.750, 9.250), "M10x1.0": (10.000, 1.000, 9.000), "M10x1.25": (10.000, 1.250, 8.750),
        "M11x0.75": (11.000, 0.750, 10.250), "M11x1.0": (11.000, 1.000, 10.000), "M12x1.0": (12.000, 1.000, 11.000),
        "M12x1.25": (12.000, 1.250, 10.750), "M12x1.5": (12.000, 1.500, 10.500), "M14x1.0": (14.000, 1.000, 13.000),
        "M14x1.25": (14.000, 1.250, 12.750), "M14x1.5": (14.000, 1.500, 12.500), "M15x1.0": (15.000, 1.000, 14.000),
        "M15x1.5": (15.000, 1.500, 13.500), "M16x1.0": (16.000, 1.000, 15.000), "M16x1.5": (16.000, 1.500, 14.500),
        "M17x1.0": (17.000, 1.000, 16.000), "M17x1.5": (17.000, 1.500, 15.500), "M18x1.0": (18.000, 1.000, 17.000),
        "M18x1.5": (18.000, 1.500, 16.500), "M18x2.0": (18.000, 2.000, 16.000), "M20x1.0": (20.000, 1.000, 19.000),
        "M20x1.5": (20.000, 1.500, 18.500), "M20x2.0": (20.000, 2.000, 18.000), "M22x1.0": (22.000, 1.000, 21.000),
        "M22x1.5": (22.000, 1.500, 20.500), "M22x2.0": (22.000, 2.000, 20.000), "M24x1.0": (24.000, 1.000, 23.000),
        "M24x1.5": (24.000, 1.500, 22.500), "M24x2.0": (24.000, 2.000, 22.000), "M25x1.0": (25.000, 1.000, 24.000),
        "M25x1.5": (25.000, 1.500, 23.500), "M25x2.0": (25.000, 2.000, 23.000), "M26x1.5": (27.000, 1.000, 24.500),
        "M27x1.0": (27.000, 1.000, 26.000), "M27x1.5": (27.000, 1.500, 25.500), "M27x2.0": (27.000, 2.000, 25.000),
        "M28x1.0": (28.000, 1.000, 27.000), "M28x1.5": (28.000, 1.500, 26.500), "M28x2.0": (28.000, 2.000, 26.000),
        "M30x1.0": (30.000, 1.000, 29.000), "M30x1.5": (30.000, 1.500, 28.500), "M30x2.0": (30.000, 2.000, 28.000),
        "M30x3.0": (30.000, 3.000, 27.000), "M32x1.5": (32.000, 1.500, 30.500), "M32x2.0": (32.000, 2.000, 30.000),
        "M33x1.5": (33.000, 1.500, 31.500), "M33x2.0": (33.000, 2.000, 31.000), "M33x3.0": (33.000, 3.000, 30.000),
        "M35x1.5": (35.000, 1.500, 33.500), "M36x1.5": (36.000, 1.500, 34.500), "M36x2.0": (36.000, 2.000, 34.000),
        "M36x3.0": (36.000, 3.000, 33.000), "M38x1.5": (39.000, 1.500, 36.500), "M39x1.5": (39.000, 1.500, 37.500),
        "M39x2.0": (39.000, 2.000, 37.000), "M39x3.0": (39.000, 3.000, 36.000), "M40x1.5": (40.000, 1.500, 38.500),
        "M40x2.0": (40.000, 2.000, 38.000), "M40x3.0": (40.000, 3.000, 37.000), "M42x1.5": (42.000, 1.500, 40.500),
        "M42x2.0": (42.000, 2.000, 40.000), "M42x3.0": (42.000, 3.000, 39.000), "M42x4.0": (42.000, 4.000, 38.000),
        "M45x1.5": (45.000, 1.500, 43.500), "M45x2.0": (45.000, 2.000, 43.000), "M45x3.0": (45.000, 3.000, 42.000),
        "M45x4.0": (45.000, 4.000, 41.000), "M48x1.5": (48.000, 1.500, 46.500), "M48x2.0": (48.000, 2.000, 46.000),
        "M48x3.0": (48.000, 3.000, 45.000), "M48x4.0": (48.000, 4.000, 44.000), "M50x1.5": (50.000, 1.500, 48.500),
        "M50x2.0": (50.000, 2.000, 48.000), "M50x3.0": (50.000, 3.000, 47.000), "M52x1.5": (52.000, 1.500, 50.500),
        "M52x2.0": (52.000, 2.000, 50.000), "M52x3.0": (52.000, 3.000, 49.000), "M52x4.0": (52.000, 4.000, 48.000),
        "M55x1.5": (55.000, 1.500, 53.500), "M55x2.0": (55.000, 2.000, 53.000), "M55x3.0": (55.000, 3.000, 52.000),
        "M55x4.0": (55.000, 4.000, 51.000), "M56x1.5": (56.000, 1.500, 54.500), "M56x2.0": (56.000, 2.000, 54.000),
        "M56x3.0": (56.000, 3.000, 53.000), "M56x4.0": (56.000, 4.000, 52.000), "M58x1.5": (58.000, 1.500, 56.500),
        "M58x2.0": (58.000, 2.000, 56.000), "M58x3.0": (58.000, 3.000, 55.000), "M58x4.0": (58.000, 4.000, 54.000),
        "M60x1.5": (60.000, 1.500, 58.500), "M60x2.0": (60.000, 2.000, 58.000), "M60x3.0": (60.000, 3.000, 57.000),
        "M60x4.0": (60.000, 4.000, 56.000), "M62x1.5": (62.000, 1.500, 60.500), "M62x2.0": (62.000, 2.000, 60.000),
        "M62x3.0": (62.000, 3.000, 59.000), "M62x4.0": (62.000, 4.000, 58.000), "M64x1.5": (64.000, 1.500, 62.500),
        "M64x2.0": (64.000, 2.000, 62.000), "M64x3.0": (64.000, 3.000, 61.000), "M64x4.0": (64.000, 4.000, 60.000),
        "M65x1.5": (65.000, 1.500, 63.500), "M65x2.0": (65.000, 2.000, 63.000), "M65x3.0": (65.000, 3.000, 62.000),
        "M65x4.0": (65.000, 4.000, 61.000), "M68x1.5": (68.000, 1.500, 66.500), "M68x2.0": (68.000, 2.000, 66.000),
        "M68x3.0": (68.000, 3.000, 65.000), "M68x4.0": (68.000, 4.000, 64.000), "M70x1.5": (70.000, 1.500, 68.500),
        "M70x2.0": (70.000, 2.000, 68.000), "M70x3.0": (70.000, 3.000, 67.000), "M70x4.0": (70.000, 4.000, 66.000),
        "M70x6.0": (70.000, 6.000, 64.000), "M72x1.5": (72.000, 1.500, 70.500), "M72x2.0": (72.000, 2.000, 70.000),
        "M72x3.0": (72.000, 3.000, 69.000), "M72x4.0": (72.000, 4.000, 68.000), "M72x6.0": (72.000, 6.000, 66.000),
        "M75x1.5": (75.000, 1.500, 73.500), "M75x2.0": (75.000, 2.000, 73.000), "M75x3.0": (75.000, 3.000, 72.000),
        "M75x4.0": (75.000, 4.000, 71.000), "M75x6.0": (75.000, 6.000, 69.000), "M76x1.5": (76.000, 1.500, 74.500),
        "M76x2.0": (76.000, 2.000, 74.000), "M76x3.0": (76.000, 3.000, 73.000), "M76x4.0": (76.000, 4.000, 72.000),
        "M76x6.0": (76.000, 6.000, 70.000), "M80x1.5": (80.000, 1.500, 78.500), "M80x2.0": (80.000, 2.000, 78.000),
        "M80x3.0": (80.000, 3.000, 77.000), "M80x4.0": (80.000, 4.000, 76.000), "M80x6.0": (80.000, 6.000, 74.000),
        "M85x2.0": (85.000, 2.000, 83.000), "M85x3.0": (85.000, 3.000, 82.000), "M85x4.0": (85.000, 4.000, 81.000),
        "M85x6.0": (85.000, 6.000, 79.000), "M90x2.0": (90.000, 2.000, 88.000), "M90x3.0": (90.000, 3.000, 87.000),
        "M90x4.0": (90.000, 4.000, 86.000), "M90x6.0": (90.000, 6.000, 84.000), "M95x2.0": (95.000, 2.000, 93.000),
        "M95x3.0": (95.000, 3.000, 92.000), "M95x4.0": (95.000, 4.000, 91.000), "M95x6.0": (95.000, 6.000, 89.000),
        "M100x2.0": (100.000, 2.000, 98.000), "M100x3.0": (100.000, 3.000, 97.000), "M100x4.0": (100.000, 4.000, 96.000),
        "M100x6.0": (100.000, 6.000, 94.000),
    },
    "UNC": {
        "#1": (1.854, 0.397, 1.500), "#2": (2.184, 0.454, 1.850), "#3": (2.515, 0.529, 2.100),
        "#4": (2.845, 0.635, 2.350), "#5": (3.175, 0.635, 2.650), "#6": (3.505, 0.794, 2.850),
        "#8": (4.166, 0.794, 3.500), "#10": (4.826, 1.058, 3.900), "#12": (5.486, 1.058, 4.500),
        "1/4": (6.350, 1.270, 5.100), "5/16": (7.938, 1.411, 6.600), "3/8": (9.525, 1.588, 8.000),
        "7/16": (11.113, 1.814, 9.400), "1/2": (12.700, 1.954, 10.800), "9/16": (14.288, 2.117, 12.200),
        "5/8": (15.875, 2.309, 13.500), "3/4": (19.050, 2.540, 16.500), "7/8": (22.225, 2.822, 19.500),
        "1": (25.400, 3.175, 22.250), "1 1/8": (28.575, 3.628, 25.000), "1 1/4": (31.750, 3.628, 28.000),
        "1 3/8": (34.925, 4.233, 30.750), "1 1/2": (38.100, 4.233, 34.000), "1 3/4": (44.450, 5.080, 39.500),
        "2": (50.800, 5.644, 45.000), "2 1/4": (57.150, 5.644, 51.500), "2 1/2": (63.500, 6.350, 57.000),
        "2 3/4": (69.850, 6.350, 63.500), "3": (76.200, 6.350, 70.000), "3 1/4": (82.550, 6.350, 76.500),
        "3 1/2": (88.900, 6.350, 83.000), "3 3/4": (95.250, 6.350, 89.000), "4": (101.600, 6.350, 95.500),
    },
    "UNF": {
        "#0": (1.524, 0.317, 1.200), "#1": (1.854, 0.353, 1.550), "#2": (2.184, 0.397, 1.850),
        "#3": (2.515, 0.454, 2.100), "#4": (2.845, 0.529, 2.400), "#5": (3.175, 0.577, 2.700),
        "#6": (3.505, 0.635, 2.950), "#8": (4.166, 0.706, 3.500), "#10": (4.826, 0.794, 4.100),
        "#12": (5.486, 0.907, 4.700), "1/4": (6.350, 0.907, 5.500), "5/16": (7.938, 1.058, 6.900),
        "3/8": (9.525, 1.058, 8.500), "7/16": (11.113, 1.270, 9.900), "1/2": (12.700, 1.270, 11.500),
        "9/16": (14.288, 1.411, 12.900), "5/8": (15.875, 1.411, 14.500), "3/4": (19.050, 1.588, 17.500),
        "7/8": (22.225, 1.814, 20.400), "1": (25.400, 2.117, 23.250), "1 1/8": (28.575, 2.117, 26.500),
        "1 3/16": (30.163, 1.588, 28.580), "1 1/4": (31.750, 2.117, 29.500), "1 3/8": (34.925, 2.117, 32.750),
        "1 1/2": (38.100, 2.117, 36.000),
    },
    "UNEF": {
        "#12": (5.486, 0.794, 4.800), "1/4": (6.350, 0.794, 5.700), "5/16": (7.938, 0.794, 7.250),
        "3/8": (9.525, 0.794, 8.850), "7/16": (11.113, 0.907, 10.350), "1/2": (12.700, 0.907, 11.800),
        "9/16": (14.288, 1.058, 13.400), "5/8": (15.875, 1.058, 15.000), "11/16": (17.462, 1.058, 16.600),
        "3/4": (19.050, 1.270, 18.000), "13/16": (20.638, 1.270, 19.600), "7/8": (22.225, 1.270, 21.150),
        "15/16": (23.812, 1.270, 22.700), "1": (25.400, 1.270, 24.300), "1 1/16": (26.988, 1.411, 25.800),
        "1 1/8": (28.575, 1.411, 27.350), "1 1/4": (31.750, 1.411, 30.550), "1 5/16": (33.338, 1.411, 32.100),
        "1 3/8": (34.925, 1.411, 33.700), "1 7/16": (36.512, 1.411, 35.300), "1 1/2": (38.100, 1.411, 36.900),
        "1 9/16": (39.688, 1.411, 38.550), "1 5/8": (41.275, 1.411, 40.100), "1 11/16": (42.862, 1.411, 41.600),
    },
    "NPT": {
        "1/16": (7.938, 0.941, 0.000), "1/8": (10.287, 0.941, 0.000), "1/4": (13.716, 1.411, 0.000),
        "3/8": (17.145, 1.411, 0.000), "1/2": (21.336, 1.814, 0.000), "3/4": (26.670, 1.814, 0.000),
        "1": (33.401, 2.209, 0.000), "1 1/4": (42.164, 2.209, 0.000), "1 1/2": (48.260, 2.209, 0.000),
        "2": (60.325, 2.209, 0.000), "2 1/2": (73.025, 3.175, 0.000), "3": (88.900, 3.175, 0.000),
        "3 1/2": (101.600, 3.175, 0.000), "4": (114.300, 3.175, 0.000), "5": (141.300, 3.175, 0.000),
        "6": (168.275, 3.175, 0.000), "8": (219.075, 3.175, 0.000), "10": (273.050, 3.175, 0.000),
        "12": (323.850, 3.175, 0.000),
    },
    "BSP": {
        "1/16": (7.723, 0.907, 6.600), "1/8": (9.728, 0.907, 8.800), "1/4": (13.157, 1.337, 11.800),
        "3/8": (16.662, 1.337, 15.250), "1/2": (20.955, 1.814, 19.000), "5/8": (22.911, 1.814, 21.000),
        "3/4": (26.441, 1.814, 24.500), "7/8": (30.201, 1.814, 28.250), "1": (33.249, 2.309, 30.750),
        "1 1/8": (37.897, 2.309, 0.000), "1 1/4": (41.910, 2.309, 39.500), "1 1/2": (47.803, 2.309, 45.500),
        "1 3/4": (53.743, 2.309, 51.000), "2": (59.614, 2.309, 57.000), "2 1/4": (65.710, 2.309, 0.000),
        "2 1/2": (75.184, 2.309, 0.000), "2 3/4": (81.534, 2.309, 0.000), "3": (87.884, 2.309, 0.000),
        "3 1/2": (100.330, 2.309, 0.000), "4": (113.030, 2.309, 0.000), "4 1/2": (125.730, 2.309, 0.000),
        "5": (138.430, 2.309, 0.000), "5 1/2": (151.130, 2.309, 0.000), "6": (163.830, 2.309, 0.000),
    },
    "BSW": {
        "1/8": (3.175, 0.635, 2.550), "3/16": (4.762, 1.058, 3.700), "1/4": (6.350, 1.270, 5.100),
        "5/16": (7.938, 1.411, 6.500), "3/8": (9.525, 1.588, 7.900), "7/16": (11.113, 1.814, 9.300),
        "1/2": (12.700, 2.117, 10.500), "9/16": (14.290, 2.117, 12.100), "5/8": (15.876, 2.309, 13.500),
        "11/16": (17.463, 2.309, 15.000), "3/4": (19.051, 2.540, 16.250), "7/8": (22.226, 2.822, 19.250),
        "1": (25.400, 3.175, 22.000), "1 1/8": (28.576, 3.629, 24.750), "1 1/4": (31.751, 3.629, 28.000),
        "1 1/2": (38.100, 4.233, 33.500), "1 3/4": (44.452, 5.080, 39.000), "2": (50.802, 5.644, 44.500),
        "2 1/4": (57.152, 6.350, 0.000), "2 1/2": (63.502, 6.350, 0.000), "2 3/4": (69.853, 7.257, 0.000),
        "3": (76.203, 7.257, 0.000), "3 1/4": (82.553, 7.815, 0.000), "3 1/2": (88.903, 7.815, 0.000),
        "3 3/4": (95.254, 8.467, 0.000), "4": (101.604, 8.467, 0.000), "4 1/2": (114.304, 8.835, 0.000),
        "5": (127.005, 9.236, 0.000), "5 1/2": (139.705, 9.676, 0.000), "6": (152.406, 10.160, 0.000),
    },
    "BSF": {
        "3/16": (4.763, 0.794, 4.000), "7/32": (5.558, 0.907, 4.600), "1/4": (6.350, 0.977, 5.300),
        "9/32": (7.142, 0.977, 6.100), "5/16": (7.938, 1.154, 6.800), "3/8": (9.525, 1.270, 8.300),
        "7/16": (11.113, 1.411, 9.700), "1/2": (12.700, 1.588, 11.100), "9/16": (14.288, 1.588, 12.700),
        "5/8": (15.875, 1.814, 14.000), "11/16": (17.463, 1.814, 15.500), "3/4": (19.050, 2.116, 16.750),
        "7/8": (22.225, 2.309, 19.750), "1": (25.400, 2.540, 22.750), "1 1/8": (28.575, 2.822, 25.500),
        "1 1/4": (31.750, 2.822, 28.500), "1 3/8": (34.925, 3.175, 31.500), "1 1/2": (38.100, 3.175, 34.500),
        "1 5/8": (41.275, 3.175, 0.000), "1 3/4": (44.450, 3.629, 0.000), "2": (50.800, 3.629, 0.000),
        "2 1/4": (57.150, 4.233, 0.000), "2 1/2": (63.500, 4.233, 0.000), "2 3/4": (69.850, 4.233, 0.000),
        "3": (76.200, 5.080, 0.000), "3 1/4": (82.550, 5.080, 0.000), "3 1/2": (88.900, 5.644, 0.000),
        "3 3/4": (95.250, 5.644, 0.000), "4": (101.600, 5.644, 0.000), "4 1/4": (107.950, 6.350, 0.000),
    },
    "ISOTyre": {
        "5v1": (5.334, 0.705, 0.000), "5v2": (5.370, 1.058, 0.000), "6v1": (6.160, 0.800, 0.000),
        "8v1": (7.798, 0.794, 0.000), "9v1": (9.525, 0.794, 0.000), "10v2": (10.414, 0.907, 0.000),
        "12v1": (12.319, 0.977, 0.000), "13v1": (12.700, 1.270, 0.000), "8v2": (7.938, 1.058, 0.000),
        "10v1": (9.800, 1.000, 0.000), "11v1": (11.113, 1.270, 0.000), "13v2": (12.700, 0.794, 0.000),
        "15v1": (15.137, 1.000, 0.000), "16v1": (15.875, 0.941, 0.000), "17v1": (17.137, 1.000, 0.000),
        "17v2": (17.463, 1.058, 0.000), "17v3": (17.463, 1.588, 0.000), "19v1": (19.050, 1.588, 0.000),
        "20v1": (20.642, 1.000, 0.000),
    },
}

# F9: thread class clearance (G classes only), stock
# FeatureHole.cpp ThreadClass_ISOmetric_data — (pitch, clearance)
# in mm.  Stock returns the first band whose pitch is >= the
# thread pitch, else 0.0.
_HOLE_THREAD_CLASS_G = [
    (0.2, 0.017), (0.25, 0.018), (0.3, 0.018), (0.35, 0.019),
    (0.4, 0.019), (0.45, 0.020), (0.5, 0.020), (0.6, 0.021),
    (0.7, 0.022), (0.75, 0.022), (0.8, 0.024), (1.0, 0.026),
    (1.25, 0.028), (1.5, 0.032), (1.75, 0.034), (2.0, 0.038),
    (2.5, 0.042), (3.0, 0.048), (3.5, 0.053), (4.0, 0.060),
    (4.5, 0.063), (5.0, 0.071), (5.5, 0.075), (6.0, 0.080),
    (8.0, 0.100),
]


def _hole_thread_class_clearance(threadclass, pitch):
    """Class clearance (mm) stock adds for a MODELED thread —
    0.0 unless the class's second letter is 'G' (stock
    getThreadClassClearance)."""
    try:
        if len(threadclass) < 2 or threadclass[1] != "G":
            return 0.0
    except Exception:
        return 0.0
    for p, g in _HOLE_THREAD_CLASS_G:
        if pitch <= p:
            return g
    return 0.0


def hole_thread_cut_diameter(threadtype, threadsize, threadclass="",
                             modeled=False):
    """Effective cut diameter (mm) of a threaded Hole, or None when
    the designation is not in the stock table.

    Mirrors stock FeatureHole.cpp (26.3): a threaded hole is cut
    at the TAP-DRILL diameter, NOT the nominal Diameter — M6x1.0
    cuts Ø5.0 (probe: a cosmetic M6 thread on the 10 mm block
    leaves 803.65 mm³, a Ø5 through-hole, not the Ø6 hole's
    717.26).  TapDrill > 0 wins; otherwise a family formula
    (BSP/BSW/BSF: d − 2·0.640327·p·0.75; NPT: d − 2·0.8·p·0.75;
    anything else: d − p — the ISO metric fine rule).  The class
    clearance is added ONLY for a modeled thread; a cosmetic
    thread cuts at the bare tap drill (stock keeps clearance 0.0
    when ModelThread is off).  Unthreaded / type "None" / an
    unknown designation returns None — the caller keeps the
    nominal diameter (a size the panel offers always resolves:
    the size combos are populated from the same stock table).
    """
    if not threadtype or threadtype == "None" or not threadsize:
        return None
    row = _HOLE_THREAD_TABLE.get(threadtype, {}).get(threadsize)
    if row is None:
        return None
    diameter, pitch, tap = row
    if tap > 0.0:
        eff = tap
    elif threadtype in ("BSP", "BSW", "BSF"):
        eff = diameter - 2.0 * (0.640327 * pitch) * 0.75
    elif threadtype == "NPT":
        eff = diameter - 2.0 * (0.8 * pitch) * 0.75
    else:
        eff = diameter - pitch
    if modeled:
        eff += _hole_thread_class_clearance(threadclass, pitch)
    return eff




# ---------------------------------------------------------------------------
# Guided Hole core (headless-safe), moved verbatim
# from ModernDisplayGuided in R-18 slice 35: hole
# centres, tool span / cylinder / head-cut /
# drill-cone, tool shape, per-centre and total
# removed volumes, and create_guided_hole.
# Import-home decision (deliberate): the cluster
# references only the App / Part globals (already
# imported here under the same aliases),
# GuidedCore-resident helpers (_base_shape,
# hole_thread_cut_diameter), segment-local names
# and builtins, plus lazy inner ``import math as
# _math`` in _hole_cut_tool / _hole_drill_cone,
# which moved verbatim and joins this module's
# exact-import witness list; no new top-level
# import was needed.  This module still never
# imports Guided, Sketch or SketchCore, so there
# is no cycle either import order.  The staying
# Hole panel in Guided and the shapes-corpus
# SH-10 case resolve the names through the shim.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Piece 6b core: guided Hole — centres / tool shape / removed volume
# (GUI-optional)
# ---------------------------------------------------------------------------

def hole_points(sketch):
    """[(x, y)] sketch-plane coords of the sketch's hole centres.

    Only regular (non-construction) ``Part.Point`` geometry counts:
    stock Hole drills exactly those — construction points are
    ignored (probe2 H9: regular + construction -> only the regular
    one drilled; H12: construction-only -> invalid), and lines or
    other geometry in the same sketch are ignored too (H10).  An
    empty list means the sketch has no hole centres at all.
    """
    points = []
    if sketch is None:
        return points
    try:
        geometries = sketch.Geometry
    except Exception:
        return points
    for i, geo in enumerate(geometries):
        try:
            if not isinstance(geo, Part.Point):
                continue
        except Exception:
            continue
        try:
            if sketch.getConstruction(i):
                continue
        except Exception:
            pass
        try:
            points.append((float(geo.X), float(geo.Y)))
        except Exception:
            continue
    return points


def _hole_span(sketch, depth, type_, reversed_, base_shape):
    """(length, cut-vector, normal) for a Hole's tool, or None when
    the params describe no tool (unknown type, non-positive depth).

    A Hole cuts -normal from the sketch plane by default (Reversed
    False — probe H1/H8: a top-face sketch cuts down into the
    solid, a bottom-face sketch cuts into air; Reversed flips it
    to +normal).  "ThroughAll" spans from the sketch plane through
    the base solid's whole extent in the cut direction (the Pocket
    ThroughAll pattern, pocket_tool_shape), with a 1 mm floor so a
    base that does not extend in the cut direction still yields a
    tool — one that misses, so the removed volume reads 0.0 instead
    of None.
    """
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
        origin = sketch.Placement.Base
    except Exception:
        normal = App.Vector(0, 0, 1)
        origin = App.Vector(0, 0, 0)
    cut = normal if reversed_ else normal * -1.0
    if type_ == "ThroughAll":
        if base_shape is None:
            return None
        try:
            bbox = base_shape.BoundBox
            corners = [
                App.Vector(x, y, z)
                for x in (bbox.XMin, bbox.XMax)
                for y in (bbox.YMin, bbox.YMax)
                for z in (bbox.ZMin, bbox.ZMax)
            ]
            dots = [(c - origin).dot(normal) for c in corners]
            lo = min(dots) - 1.0
            hi = max(dots) + 1.0
        except Exception:
            return None
        length = hi if reversed_ else -lo
        if length <= 0.0:
            length = 1.0
        return (length, cut, normal)
    if type_ != "Dimension":
        return None
    if float(depth) <= 0.0:
        return None
    return (float(depth), cut, normal)


def _hole_cylinder(sketch, x, y, diameter, length, cut, normal):
    """One hole's cylinder: the circle at sketch-plane (x, y),
    extruded ``length`` along ``cut`` (which starts at the sketch
    plane, so a Dimension hole spans exactly the depth in the cut
    direction)."""
    radius = float(diameter) / 2.0
    centre = sketch.Placement.multVec(App.Vector(x, y, 0))
    circle = Part.makeCircle(radius, centre, normal)
    face = Part.Face(Part.Wire(circle))
    return face.extrude(cut * length)


def _hole_cut_tool(sketch, x, y, diameter, length, cut, normal,
                   cuttype="None", cutdiameter=0.0, cutdepth=0.0,
                   cutangle=90.0):
    """The head-cut solid for one hole centre, or None.

    Stock ``PartDesign::Hole`` builds the cut as part of the
    revolved hole profile (FeatureHole.cpp): a Counterbore is a
    cylinder of the cut diameter down to the cut depth with a flat
    annular bottom; a Countersink is a frustum from the cut
    diameter at the sketch plane to the hole diameter, at half the
    cut angle from the axis (the cut depth is forced to 0 — the
    frustum depth is derived from the angle); a Counterdrill is
    the counterbore cylinder plus the same frustum below it, from
    the cut diameter at the cut depth to the hole diameter.  The
    frustum depth is (cutradius - radius) / tan(angle/2).  Returns
    None when the cut type is "None", the cut diameter does not
    exceed the hole diameter, or the angle is not in (0, 180).
    """
    if cuttype not in ("Counterbore", "Countersink", "Counterdrill"):
        return None
    radius = float(diameter) / 2.0
    cut_radius = float(cutdiameter) / 2.0
    if cut_radius <= radius:
        return None
    try:
        import math as _math
        half = _math.radians(float(cutangle) / 2.0)
        if half <= 0.0 or half >= _math.pi / 2.0:
            return None
        centre = sketch.Placement.multVec(App.Vector(x, y, 0))
        solids = []
        if cuttype in ("Counterbore", "Counterdrill"):
            depth = float(cutdepth)
            if depth <= 0.0:
                return None
            circle = Part.makeCircle(cut_radius, centre, normal)
            face = Part.Face(Part.Wire(circle))
            solids.append(face.extrude(cut * depth))
            start = centre + cut * depth
            frustum_depth = (cut_radius - radius) / _math.tan(half)
            if cuttype == "Counterdrill":
                cone = Part.makeCone(cut_radius, radius, frustum_depth,
                                     start, cut)
                solids.append(cone)
        else:  # Countersink — the frustum starts at the plane.
            frustum_depth = (cut_radius - radius) / _math.tan(half)
            cone = Part.makeCone(cut_radius, radius, frustum_depth,
                                 centre, cut)
            solids.append(cone)
        tool = solids[0]
        for extra in solids[1:]:
            try:
                tool = tool.fuse(extra)
            except Exception:
                pass
        return tool
    except Exception:
        return None


def _hole_drill_cone(sketch, x, y, diameter, length, cut, normal,
                     drillpoint="Flat", drillangle=118.0):
    """The Angled drill-point cone past the hole depth, or None.

    Stock adds the cone past the depth (DrillForDepth False, the
    stock default): from the hole radius at the depth to a point
    radius * tan((180 - angle) / 2) further along the cut
    direction.  Flat adds nothing.  The cone only removes material
    when the depth is shorter than the solid in the cut direction
    (a 10 mm hole in a 10 mm block puts the cone in air — probe
    f9_beh6: the counterdrill tool bbox reaches z = -0.9 exactly
    by this cone).
    """
    if drillpoint != "Angled":
        return None
    try:
        import math as _math
        half = _math.radians((180.0 - float(drillangle)) / 2.0)
        if half <= 0.0 or half >= _math.pi / 2.0:
            return None
        radius = float(diameter) / 2.0
        tip = radius * _math.tan(half)
        if tip <= 0.0:
            return None
        centre = sketch.Placement.multVec(App.Vector(x, y, 0))
        start = centre + cut * float(length)
        return Part.makeCone(radius, 0.0, tip, start, cut)
    except Exception:
        return None


def hole_tool_shape(sketch, diameter, depth, type_="Dimension",
                    reversed_=False, base_shape=None,
                    cuttype="None", cutdiameter=0.0, cutdepth=0.0,
                    cutangle=90.0, drillpoint="Flat",
                    drillangle=118.0):
    """The fused tool solid a Hole with these params would remove.

    One cylinder per centre (see _hole_cylinder), fused — so the
    tool is exact when holes overlap or break out of the solid.
    Returns None when there are no centres, the diameter is not
    positive, or the params describe no tool (see _hole_span).
    """
    points = hole_points(sketch)
    if not points or float(diameter) <= 0.0:
        return None
    span = _hole_span(sketch, depth, type_, reversed_, base_shape)
    if span is None:
        return None
    length, cut, normal = span
    solids = []
    for (x, y) in points:
        try:
            solids.append(_hole_cylinder(sketch, x, y, diameter,
                                         length, cut, normal))
        except Exception:
            continue
        try:
            cut_tool = _hole_cut_tool(
                sketch, x, y, diameter, length, cut, normal,
                cuttype, cutdiameter, cutdepth, cutangle)
            if cut_tool is not None:
                solids.append(cut_tool)
        except Exception:
            pass
        try:
            cone = _hole_drill_cone(
                sketch, x, y, diameter, length, cut, normal,
                drillpoint, drillangle)
            if cone is not None:
                solids.append(cone)
        except Exception:
            pass
    if not solids:
        return None
    tool = solids[0]
    for extra in solids[1:]:
        try:
            tool = tool.fuse(extra)
        except Exception:
            pass
    return tool


def hole_centre_volumes(body, sketch, diameter, depth, type_="Dimension",
                        reversed_=False, feature=None,
                        cuttype="None", cutdiameter=0.0, cutdepth=0.0,
                        cutangle=90.0, drillpoint="Flat",
                        drillangle=118.0, threaded=False,
                        threadtype="None", threadsize="",
                        threadclass="", modeled=False):
    """[(x, y, removed)] per centre: the volume that centre's hole
    would remove from the Body's existing solid, 0.0 when that
    centre misses the solid entirely (off the solid, or the cut
    direction points away from it).  None when there is no solid
    to cut or no tool at all.  This is the panel's per-centre
    warning list — stock Hole silently ignores an off-solid centre
    (probe H5: two centres, one off-solid, valid at the one-hole
    volume), so the panel must name it instead.  F9: a threaded
    hole cuts at the tap-drill diameter (see
    hole_thread_cut_diameter), not the nominal ``diameter``.
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    points = hole_points(sketch)
    if not points or float(diameter) <= 0.0:
        return None
    if threaded and threadtype != "None":
        eff = hole_thread_cut_diameter(
            threadtype, threadsize, threadclass, modeled)
        if eff is not None:
            diameter = eff
    span = _hole_span(sketch, depth, type_, reversed_, base_shape)
    if span is None:
        return None
    length, cut, normal = span
    out = []
    for (x, y) in points:
        try:
            solids = [_hole_cylinder(sketch, x, y, diameter, length,
                                     cut, normal)]
            cut_tool = _hole_cut_tool(
                sketch, x, y, diameter, length, cut, normal,
                cuttype, cutdiameter, cutdepth, cutangle)
            if cut_tool is not None:
                solids.append(cut_tool)
            cone = _hole_drill_cone(
                sketch, x, y, diameter, length, cut, normal,
                drillpoint, drillangle)
            if cone is not None:
                solids.append(cone)
            tool = solids[0]
            for extra in solids[1:]:
                try:
                    tool = tool.fuse(extra)
                except Exception:
                    pass
            common = tool.common(base_shape)
            if common is None or common.isNull():
                vol = 0.0
            else:
                vol = float(common.Volume)
        except Exception:
            vol = 0.0
        out.append((x, y, vol))
    return out


def hole_removed_volume(body, sketch, diameter, depth, type_="Dimension",
                        reversed_=False, feature=None,
                        cuttype="None", cutdiameter=0.0, cutdepth=0.0,
                        cutangle=90.0, drillpoint="Flat",
                        drillangle=118.0, threaded=False,
                        threadtype="None", threadsize="",
                        threadclass="", modeled=False):
    """Total volume in mm^3 the Hole params would remove from the
    Body's existing solid, 0.0 when the tool misses it entirely,
    None when there is no solid to cut or no tool to cut with.

    The panel's headline check (Piece 6b, same rule as the P6a
    Pocket): a Hole whose tool misses the solid removes NOTHING
    yet stays valid in stock PartDesign (probe H8: a bottom-face
    sketch cuts into air, valid at 1000 mm^3) — the panel must say
    so instead of silently succeeding.  Computed geometrically
    (fused tool ∩ base), so it does not depend on the feature's
    recompute state or the live-preview flag, and it stays exact
    when holes overlap or break out (a per-centre sum would
    double-count both).  F9: a threaded hole cuts at the
    tap-drill diameter (see hole_thread_cut_diameter), not the
    nominal ``diameter``.
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    if threaded and threadtype != "None":
        eff = hole_thread_cut_diameter(
            threadtype, threadsize, threadclass, modeled)
        if eff is not None:
            diameter = eff
    tool = hole_tool_shape(sketch, diameter, depth, type_, reversed_,
                           base_shape, cuttype, cutdiameter, cutdepth,
                           cutangle, drillpoint, drillangle)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def create_guided_hole(doc, body, sketch, diameter=5.0, depth=5.0,
                       reversed_=False, cuttype="None", cutdiameter=0.0,
                       cutdepth=0.0, cutangle=90.0, threaded=False,
                       threadtype="None", threadsize="", threadclass="",
                       threadfit="Medium", modeled=False,
                       threaddepthtype="Hole Depth", threaddepth=0.0,
                       threaddirection="Right", drillpoint="Flat",
                       drillangle=118.0):
    """Create a Hole on ``sketch`` in ``body`` and recompute.

    The headless mirror of what the guided Hole panel commits:
    stock ``PartDesign::Hole``, ``Profile = sketch``, DepthType
    Dimension, Diameter ``diameter``, Depth ``depth``, Reversed
    ``reversed_`` (default False — the usual default, which cuts
    -normal into the solid on the canonical top-face geometry).
    DrillPoint is set Flat (the usual default is Angled, which
    adds a 118-degree cone past the depth — probe H1/H7: D5 d5
    removes 108.0 mm^3 Angled vs exactly 98.2 mm^3 Flat — so Flat
    is what makes the panel's geometric removed volume exact; the
    Angled drill point is a later refinement, not a silent
    default).  No transaction is opened here — the GUI panel owns
    the transaction; the headless corpus calls this directly.

    F9: cut / thread / drill-point kwargs mirror the panel's
    write order (cut type first — stock auto-fills the cut
    diameter/depth when they are 0 or too small — then the
    panel's values; ThreadType before ThreadSize, whose enum
    only populates after the type is set; ThreadDepth only for
    Dimension).  A threaded hole cuts at the tap-drill diameter
    (see hole_thread_cut_diameter), not ``diameter``.
    """
    hole = doc.addObject("PartDesign::Hole", "Hole")
    body.addObject(hole)
    if sketch is not None:
        hole.Profile = sketch
    hole.DepthType = "Dimension"
    hole.Diameter = float(diameter)
    hole.Depth = float(depth)
    hole.HoleCutType = cuttype
    if cuttype != "None":
        hole.HoleCutDiameter = float(cutdiameter)
        hole.HoleCutDepth = float(cutdepth)
        hole.HoleCutCountersinkAngle = float(cutangle)
    if threaded and threadtype != "None":
        hole.Threaded = True
        hole.ThreadType = threadtype
        try:
            hole.ThreadSize = threadsize
        except Exception:
            pass
        try:
            hole.ThreadClass = threadclass
        except Exception:
            pass
        # F9: the fit enum depends on the thread type (Medium for
        # ISO metric, Normal for UNC/UNF/UNEF/NPT) — a fit that is
        # not in the live enum raises ValueError, so resolve it
        # the way the panel does (requested fit if valid, else
        # the first valid entry).
        try:
            fits = hole.getEnumerationsOfProperty("ThreadFit") or []
        except Exception:
            fits = []
        if fits and threadfit not in fits:
            threadfit = fits[0]
        hole.ThreadFit = threadfit
        hole.ModelThread = bool(modeled)
        hole.ThreadDepthType = threaddepthtype
        if threaddepthtype == "Dimension":
            hole.ThreadDepth = float(threaddepth)
        hole.ThreadDirection = threaddirection
    else:
        hole.Threaded = False
        hole.ThreadType = "None"
    hole.DrillPoint = drillpoint
    hole.DrillPointAngle = float(drillangle)
    hole.Reversed = bool(reversed_)
    doc.recompute()
    return hole





# ---------------------------------------------------------------------------
# Hole presets + multi-thickness visibility pair
# (headless-safe), moved verbatim from
# ModernDisplayGuided in R-18 slice 36: the preset
# parameter group / load / save / get, the presets-
# row and per-face-table visibility toggles, and
# the builtins table.  The multi-thickness pair
# moved with the presets deliberately: both share
# _hole_preset_param_group.  Import-home decision
# (deliberate): the cluster references only the App
# global (already imported here under the same
# alias), segment-local names and builtins, plus
# lazy inner ``import json as _json`` in
# hole_presets_load / hole_presets_save_all, which
# moved verbatim and joins this module's exact-
# import witness list; no new top-level import was
# needed.  This module still never imports Guided,
# Sketch or SketchCore, so there is no cycle either
# import order.  The staying Hole and Shell panels
# in Guided resolve the names through the shim.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Piece F9: hole presets + shell hollow volume + full-round geometry
# (GUI-optional helpers)
# ---------------------------------------------------------------------------

_HOLE_PRESET_PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/ModernDisplay"
_HOLE_PRESET_PARAM_KEY = "HolePresetsJson"


def _hole_preset_param_group():
    """The user-parameter group that stores hole presets, or None."""
    try:
        return App.ParamGet(_HOLE_PRESET_PARAM_PATH)
    except Exception:
        return None


def hole_presets_load():
    """Saved hole presets as a dict name -> field dict.

    Stored as JSON in a user parameter (the same mechanism as the
    in-canvas numeric-input toggle and the assumption-log
    suppression settings): a preset keeps size/type only — never
    placement.  Built-ins are layered in below the saved ones, so
    a saved preset with a built-in name wins.  Returns {} when
    nothing is stored or the JSON is unreadable (a corrupt entry
    never blocks the panel).
    """
    presets = {}
    group = _hole_preset_param_group()
    if group is not None:
        try:
            raw = group.GetString(_HOLE_PRESET_PARAM_KEY, "")
        except Exception:
            raw = ""
        if raw:
            try:
                import json as _json
                data = _json.loads(raw)
                if isinstance(data, dict):
                    for name, fields in data.items():
                        if isinstance(name, str) and isinstance(fields, dict):
                            presets[name] = dict(fields)
            except Exception:
                pass
    for name, fields in _HOLE_PRESET_BUILTINS.items():
        presets.setdefault(name, dict(fields))
    return presets


def hole_presets_save_all(presets):
    """Persist the saved hole presets (built-ins are not stored).

    ``presets`` is a name -> field dict; entries matching a
    built-in name are dropped before saving so a deleted built-in
    cannot resurrect as a stored copy.  Returns True when the
    parameter was written.
    """
    try:
        import json as _json
        group = _hole_preset_param_group()
        if group is None:
            return False
        stored = {}
        for name, fields in presets.items():
            if name in _HOLE_PRESET_BUILTINS:
                continue
            if isinstance(fields, dict):
                stored[name] = dict(fields)
        group.SetString(_HOLE_PRESET_PARAM_KEY, _json.dumps(stored))
        try:
            App.saveParameter()
        except Exception:
            pass
        return True
    except Exception:
        return False


def hole_preset_get(name):
    """One hole preset's field dict by name, or None."""
    if not isinstance(name, str):
        return None
    return hole_presets_load().get(name)


_HOLE_PRESET_SHOW_KEY = "ShowHolePresets"


def hole_presets_shown():
    """Whether the Hole panel shows its presets row (D8 home).

    Default ON; off restores the pre-F9 panel exactly (the row is
    hidden and no preset is applied).
    """
    try:
        group = _hole_preset_param_group()
        if group is None:
            return True
        return bool(group.GetBool(_HOLE_PRESET_SHOW_KEY, True))
    except Exception:
        return True


def set_hole_presets_shown(on):
    """Set the presets-row visibility and persist it."""
    try:
        group = _hole_preset_param_group()
        if group is None:
            return bool(on)
        group.SetBool(_HOLE_PRESET_SHOW_KEY, bool(on))
        try:
            App.saveParameter()
        except Exception:
            pass
    except Exception:
        pass
    return bool(on)


_MULTI_THICKNESS_SHOW_KEY = "MultiThickness"


def multi_thickness_shown():
    """Whether the Shell panel shows its per-face thickness table
    (D8 home).

    Default ON; off hides the table and the panel writes no per-face
    values — a single-thickness shell exactly as before F17.
    """
    try:
        group = _hole_preset_param_group()
        if group is None:
            return True
        return bool(group.GetBool(_MULTI_THICKNESS_SHOW_KEY, True))
    except Exception:
        return True


def set_multi_thickness_shown(on):
    """Set the per-face-table visibility and persist it."""
    try:
        group = _hole_preset_param_group()
        if group is None:
            return bool(on)
        group.SetBool(_MULTI_THICKNESS_SHOW_KEY, bool(on))
        try:
            App.saveParameter()
        except Exception:
            pass
    except Exception:
        pass
    return bool(on)


_HOLE_PRESET_BUILTINS = {
    # Size/type only — never placement.  The cut and thread values
    # are the usual defaults for the thread designation (read from
    # the live enum at panel build time); the values here are the
    # fallback when a designation is missing.
    "M6 clearance / counterbore": {
        "diameter": 6.6, "depth": 10.0, "type": "Dimension",
        "cuttype": "Counterbore", "cutdiameter": 11.0,
        "cutdepth": 6.0, "cutangle": 90.0,
        "threaded": False, "threadtype": "None",
        "drillpoint": "Flat", "drillpointangle": 118.0,
    },
    "1/4-20 tapped": {
        "diameter": 5.1, "depth": 10.0, "type": "Dimension",
        "cuttype": "None", "cutdiameter": 0.0,
        "cutdepth": 0.0, "cutangle": 90.0,
        "threaded": True, "threadtype": "UNC",
        # F9: the stock UNC designation is "1/4" (the "-20" is
        # the series pitch, not part of the size name) — "1/4-20"
        # matches nothing in the live enum, so the preset would
        # silently keep the previous size.
        "threadsize": "1/4", "threadclass": "2B",
        # F9: UNC's fit enum is Normal/Close/Loose — "Medium" is
        # the ISO metric fit and is not in UNC's enum (the apply
        # would raise ValueError).
        "threadfit": "Normal", "modeled": False,
        "threaddepthtype": "Hole Depth", "threaddepth": 10.0,
        "threaddirection": "Right",
        "drillpoint": "Flat", "drillpointangle": 118.0,
    },
}





# ---------------------------------------------------------------------------
# Profile / tool core helpers (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18 slice 37:
# the guided Pad creator / volume, the planar-face
# normal, sketch closed regions and their edges, the
# ShapeBinder creator, the extruded tool shape and
# the three-way operation detectors.
# route_click_to_sketch_region and create_sketch stay
# in Guided (Gui global / local Sketch import).
# Import-home decision (deliberate): the cluster
# references only the App global (already imported
# here under the same alias), resident helpers
# (profile_faces / tool_shape_from_faces /
# _detect_from_tool), segment-local names and
# builtins; no new top-level import was needed and
# this module's exact-import set is unchanged.  This
# module still never imports Guided, Sketch or
# SketchCore, so there is no cycle either import
# order.  The staying panel code in Guided resolves
# the names through the shim.
# ---------------------------------------------------------------------------

def create_guided_pad(doc, body, sketch, length=10.0):
    """Create a Pad on ``sketch`` in ``body`` and recompute.

    The same App calls the stock flow makes (Command.cpp base_worker):
    new ``PartDesign::Pad``, ``body.addObject``, ``Profile = sketch``,
    ``Length``.  No transaction is opened here — the GUI panel owns
    the transaction; the headless corpus calls this directly.
    """
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    if sketch is not None:
        pad.Profile = sketch
    pad.Length = float(length)
    doc.recompute()
    return pad


def pad_volume(pad):
    """Volume in mm^3, or None if the Pad has no valid solid."""
    try:
        if pad is None or pad.Shape.isNull():
            return None
        if not pad.isValid():
            return None
        return pad.Shape.Volume
    except Exception:
        return None


def face_normal(face):
    """Outward normal of a planar face, at its parameter centre (F2).

    A solid-face profile has no sketch placement to take the normal
    from, so the tool builders take it from the face itself. Measured
    on the corpus block: top face (0, 0, 1), side face (0, -1, 0).
    Falls back to the plane's axis, then +Z, so a degenerate face
    still yields a direction instead of raising.
    """
    if face is None:
        return App.Vector(0, 0, 1)
    try:
        u0, u1, v0, v1 = face.ParameterRange
        return face.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    except Exception:
        pass
    try:
        return face.Surface.Axis
    except Exception:
        return App.Vector(0, 0, 1)


def sketch_regions(sketch):
    """Closed regions of a sketch: [(subname, area), ...].

    One entry per closed wire, named ``InternalFaceN`` in the order
    of ``InternalShape.Faces`` (verified headless, P3: a 10x10 +
    20x10 sketch reports areas [100, 200] both through
    ``InternalShape.Faces`` and through
    ``getSubObject("InternalFaceN")``). The name is resolved through
    ``getSubObject``, never assumed from the face order alone, so the
    returned names are exactly the ones a Pad/Revolution
    ``Profile = (sketch, [names])`` accepts. Open geometry yields no
    face and is ignored by construction; a regular line through a
    region splits it, a construction line does not (recording §4.9 —
    both verified headless, P3 core). Returns [] for a sketch with no
    closed wire (``InternalShape`` null) or no sketch at all.
    """
    regions = []
    if sketch is None:
        return regions
    try:
        shape = sketch.InternalShape
    except Exception:
        return regions
    if shape is None or shape.isNull():
        return regions
    try:
        count = len(shape.Faces)
    except Exception:
        return regions
    for i in range(1, count + 1):
        name = "InternalFace%d" % i
        try:
            face = sketch.getSubObject(name)
        except Exception:
            face = None
        if face is not None and hasattr(face, "Area"):
            try:
                regions.append((name, float(face.Area)))
            except Exception:
                pass
    return regions



def region_edges(sketch, subname):
    """Edge subnames of the closed wire behind ``InternalFaceN``.

    Piece 7 (ShapeBinder): a ``PartDesign::ShapeBinder`` resolves its
    ``Support`` subs against the sketch's public ``Shape`` (wires /
    edges only) — ``InternalFaceN`` is NOT a valid subname there
    (\"Invalid shape name InternalFace2\", measured Dec 5, probe1), so
    a region binder is built from the region's EDGES instead. The
    match is geometric: a sketch edge belongs to the region when it
    coincides with one of the face's edges (distance 0 and equal
    length). Verified headless (probe3): region 1 -> Edge1..4,
    region 2 -> Edge5..8 on a two-rectangle sketch. Returns [] for a
    sketch with no such face or no sketch at all.
    """
    edges = []
    if sketch is None:
        return edges
    try:
        face = sketch.getSubObject(subname)
    except Exception:
        return edges
    if face is None:
        return edges
    try:
        face_edges = face.Edges
        shape_edges = sketch.Shape.Edges
    except Exception:
        return edges
    for i, edge in enumerate(shape_edges):
        for fedge in face_edges:
            try:
                if (edge.distToShape(fedge)[0] <= 1e-7
                        and abs(edge.Length - fedge.Length) <= 1e-7):
                    edges.append("Edge%d" % (i + 1))
                    break
            except Exception:
                pass
    return edges


def create_shape_binder(doc, body, sketch, subs=None):
    """Create a ``PartDesign::ShapeBinder`` in ``body`` for ``sketch``.

    Piece 7 (ShapeBinder): the clean cross-Body profile route (the
    headless cross-Body Pad works with only an out-of-scope warning,
    plan §1(b) — the binder is the route the flow offers). With
    ``subs`` (region picks) the binder binds exactly those regions'
    edges (``region_edges`` — ``InternalFaceN`` is not a valid binder
    sub); without subs it binds the whole sketch. Verified headless
    (probe2): a whole-sketch binder drives a Pad of 2000 mm^3 (both
    regions), an edge-sub binder drives exactly 1000 mm^3, and a
    binder of a point sketch drives a Hole of 901.8252 mm^3 — the
    same volumes as the direct profiles. The binder follows sketch
    edits through its ``Support`` link.
    """
    binder = doc.addObject("PartDesign::ShapeBinder", "ShapeBinder")
    body.addObject(binder)
    if subs:
        edge_subs = []
        for sub in subs:
            for edge in region_edges(sketch, sub):
                if edge not in edge_subs:
                    edge_subs.append(edge)
        binder.Support = [(sketch, edge_subs)]
    else:
        binder.Support = sketch
    # Object-level recompute only: a whole-doc recompute here would
    # also recompute the panel's profile-less feature and log a
    # spurious "no profile" error (P1). The panel's normal sync
    # recomputes the document right after.
    try:
        binder.recompute()
    except Exception:
        pass
    return binder


def tool_shape(sketch, subs, length, length2=0.0, type_="Length",
               reversed_=False, midplane=False):
    """The extruded tool solid for the profile, or None.

    Built from the profile faces extruded along the sketch normal over
    ``tool_interval``.  Used for the operation auto-detection (and for
    nothing else — the feature itself is the real solid).
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    except Exception:
        normal = App.Vector(0, 0, 1)
    return tool_shape_from_faces(faces, normal, length, length2, type_,
                                 reversed_, midplane)


def detect_operation(body, sketch, subs, length, length2=0.0,
                     type_="Length", reversed_=False, midplane=False,
                     feature=None):
    """Auto-detected operation (recording §4 C-4, three-way — QA SF-2):
    "NewBody" when the new volume touches nothing, "Join" when it
    touches the Body's existing solid without overlapping (zero-volume
    contact: a shared face, edge or vertex — the common case is a boss
    extruded from a sketch on an existing face), "Cut" when it
    volumetrically intersects.  Returns "NewBody" when there is no
    solid yet, when the tool cannot be built, or when the extent type
    has no bounded tool (UpToLast and friends).

    ``feature`` is the feature being edited (its own solid is excluded
    from the intersection test — see _base_shape); pass None only when
    no feature exists yet, in which case the Tip is used as-is.
    """
    if type_ not in ("Length", "TwoLengths"):
        # Unbounded extent (UpToLast and friends): no tool to test, so
        # no auto-Cut; the operation is New Body / Join by the override.
        return "NewBody"
    tool = tool_shape(sketch, subs, length, length2, type_,
                      reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def detect_operation_faces(body, faces, normal, length, length2=0.0,
                           type_="Length", reversed_=False, midplane=False,
                           feature=None):
    """Auto-detected operation for a solid-face profile (F2): the same
    three-way rule as ``detect_operation``, with the tool extruded
    from the picked face along its normal instead of from a sketch
    profile. Returns "NewBody" when there is no solid yet, when the
    tool cannot be built, or when the extent type has no bounded tool.
    """
    if type_ not in ("Length", "TwoLengths"):
        return "NewBody"
    tool = tool_shape_from_faces(faces, normal, length, length2, type_,
                                 reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)





# ---------------------------------------------------------------------------
# Loft / Sweep core helpers (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18 slice 38:
# the Loft / Sweep profile, path and spine-meets
# refusal reasons, the signed delta volumes and the
# guided AdditiveLoft / AdditivePipe creators.  The
# Loft and Sweep panels stay in Guided's Gui-only
# block.  Import-home decision (deliberate): the
# cluster references only resident helpers
# (sketch_regions / open_endpoints, resident since
# slices 37 / 26, and profile_faces) and builtins
# -- no module global at all -- so no new import
# was needed and this module's exact-import set is
# unchanged.  This module still never imports
# Guided, Sketch or SketchCore, so there is no
# cycle either import order.  The staying panel
# code in Guided resolves the names through the
# shim.
# ---------------------------------------------------------------------------

def loft_profile_reason(body, sketch):
    """None when ``sketch`` can be a Loft profile, else the inline
    refusal reason — the pick-time rule the guided Loft panel
    enforces (and the headless core gate pins).

    A Loft profiles the WHOLE sketch: region subs are not honored
    by stock (probe5 §2: ``(sk, ["InternalFace1"])`` on a 2-region
    sketch lofts 2 solids, 1151.5 mm³, not the 583.33 mm³ of the
    one region), and the wire-count check reads the whole sketch
    ('Sections need to have the same amount of wires or vertices
    as the base section' — probe3 §1–§5, probe4 §3), so a sketch
    with anything but exactly one closed region is refused, not
    narrowed. A stray open line breaks a profile even via
    ``InternalFace1`` (probe4 §3); construction geometry is ignored
    (probe5 §3/§4 — ``open_endpoints`` skips construction, P4).
    Cross-Body sketches are refused (no ShapeBinder offer in v1 —
    recorded follow-up, the P7 pattern unbuilt for Loft).
    """
    if sketch is None:
        return "Pick a sketch as a loft profile."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        regions = sketch_regions(sketch)
    except Exception:
        regions = []
    if len(regions) == 0:
        return ("That sketch has no closed region — a loft profile "
                "needs exactly one closed region.")
    if len(regions) != 1:
        return ("That sketch has %d closed regions — a loft profile "
                "needs exactly one (a region pick does not restrict "
                "a loft: the loft uses the whole sketch)."
                % len(regions))
    try:
        if open_endpoints(sketch):
            return ("That sketch has open geometry — close the wire "
                    "first (a stray open line breaks the loft).")
    except Exception:
        pass
    return None


def loft_delta_volume(feature, base):
    """Signed volume change (loft - base) in mm^3 for a
    ``PartDesign::AdditiveLoft`` ``feature`` against ``base`` (the
    feature whose solid it lofts onto — normally the loft's
    BaseFeature), or the loft's own volume when ``base`` is None
    (a first-feature loft in an empty body has no base to delta
    against), or None when the loft does not build.

    The panel's headline geometric check: a loft whose profiles
    are coplanar, or on perpendicular planes, stays VALID with
    volume exactly 0.0 (probes §4c/§6), while the feature itself
    stays valid — so the panel reads the volume, never validity
    alone (the P6a Pocket precedent). A loft that builds has a
    non-zero delta (or, with no base, a non-zero volume); a
    cleared loft recomputed goes Invalid with the STALE shape
    still attached (probe2 §7/§8), so ``isValid()`` False reads
    as None here and the panel never reads a delta without at
    least two profiles.
    """
    if feature is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        if fshape is None or fshape.isNull():
            return None
        fvol = float(fshape.Volume)
    except Exception:
        return None
    if base is None:
        return fvol
    try:
        bshape = base.Shape
        if bshape is None or bshape.isNull():
            return None
        return fvol - float(bshape.Volume)
    except Exception:
        return None


def create_guided_loft(doc, body, profiles):
    """Create an AdditiveLoft on ``profiles`` — a list of (object,
    subname-string) refs in pick order — and recompute.

    The headless mirror of what the guided Loft panel commits:
    stock ``PartDesign::AdditiveLoft``, ``Profile`` = the first
    profile, ``Sections`` = the rest, in order. ``Ruled`` /
    ``Closed`` stay at their stock defaults (False / False —
    probes show ``Ruled`` changes nothing on the measured cases).
    ``body.addObject`` DOES advance the Tip for an AdditiveLoft
    (probes §1/§6 — unlike a Transformed feature, whose Tip stays
    put), so ``BaseFeature`` is already the previous Tip at
    creation; the Tip is set explicitly here anyway, as the panel
    does in ``accept()``. No transaction is opened here — the GUI
    panel owns the transaction.

    ``profiles`` needs at least two entries for a buildable loft:
    with fewer, the links are still written and the recompute
    still runs, demonstrating the stock trap (a Loft with only a
    Profile goes Invalid with a null shape — probe §2).
    """
    loft = doc.addObject("PartDesign::AdditiveLoft", "Loft")
    body.addObject(loft)
    if profiles:
        obj, sub = profiles[0]
        loft.Profile = (obj, [sub])
        if len(profiles) > 1:
            loft.Sections = [(o, [s]) for (o, s) in profiles[1:]]
    body.Tip = loft
    doc.recompute()
    return loft


def sweep_profile_reason(body, sketch):
    """None when ``sketch`` can be a Sweep profile, else the inline
    refusal reason — the pick-time rule the guided Sweep panel
    enforces (and the headless core gate pins).

    A Sweep profiles the WHOLE sketch: region subs are not honored
    by stock (probe §4: ``(sk, ["InternalFace1"])`` on a 2-region
    sketch sweeps 2 solids, 502.65 mm³, not the 251.33 mm³ of the
    one region), so a sketch with anything but exactly one closed
    region is refused, not narrowed. A stray open line breaks a
    profile even via ``InternalFace1`` (probe §6 — an open profile
    goes Invalid, 'A fatal error occurred when making the pipe');
    construction geometry is ignored (``open_endpoints`` skips
    construction, P4). Cross-Body sketches are refused (no
    ShapeBinder offer in v1 — recorded follow-up, the P7 pattern
    unbuilt for Sweep). The rule is the Loft rule
    (``loft_profile_reason``) with sweep wording.
    """
    if sketch is None:
        return "Pick a sketch as a sweep profile."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        regions = sketch_regions(sketch)
    except Exception:
        regions = []
    if len(regions) == 0:
        return ("That sketch has no closed region — a sweep profile "
                "needs exactly one closed region.")
    if len(regions) != 1:
        return ("That sketch has %d closed regions — a sweep profile "
                "needs exactly one (a region pick does not restrict "
                "a sweep: the sweep uses the whole sketch)."
                % len(regions))
    try:
        if open_endpoints(sketch):
            return ("That sketch has open geometry — close the wire "
                    "first (a stray open line breaks the sweep).")
    except Exception:
        pass
    return None


def sweep_path_reason(body, sketch):
    """None when ``sketch`` can be a Sweep path, else the inline
    refusal reason — the pick-time rule the guided Sweep panel
    enforces (and the headless core gate pins).

    A Sweep path is ONE open edge: exactly one non-construction
    edge, and it must not be closed. A multi-edge sketch is refused
    (probe §11b: a 2-edge whole-sketch spine sweeps only the first
    leg, 125.66 mm³ of the 251.33 mm³ two-leg sweep, so the panel
    refuses rather than silently building half a sweep). A closed
    loop (a circle) is refused — closed-loop paths are not in v1.
    Cross-Body sketches are refused (no ShapeBinder offer in v1).
    Construction geometry is not in the sketch Shape, so
    ``Shape.Edges`` is already the non-construction edge list.
    """
    if sketch is None:
        return "Pick a sketch as a sweep path."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        shape = sketch.Shape
        edges = [] if shape is None or shape.isNull() else shape.Edges
    except Exception:
        edges = []
    if len(edges) == 0:
        return ("That sketch has no path geometry — a sweep path "
                "needs a single open line or curve.")
    if len(edges) != 1:
        return ("That sketch has %d edges — a sweep path needs "
                "exactly one open edge (only the first "
                "edge of a multi-edge path sketch would be "
                "swept, so the panel refuses it rather than "
                "building half a sweep)."
                % len(edges))
    try:
        if edges[0].isClosed():
            return ("That sketch is a closed loop — a sweep path "
                    "needs an open line or curve (closed-loop paths "
                    "are not in this panel yet).")
    except Exception:
        pass
    return None


def sweep_spine_meets_profile_reason(profile_sketch, spine_sketch):
    """None when the spine (path) sketch's single edge touches the
    profile sketch's closed region, else the inline refusal reason.

    The piece's central stock finding (probe2 §5): stock re-anchors
    the sweep to the profile and ignores where the spine actually
    is — a path starting at z=5 sweeps z=0..20, a path offset to
    x=10 still sweeps at x=0 — so a path that does not touch the
    profile face would silently build a tube somewhere the user did
    not ask for. The check is the spine-edge-to-profile-face
    distance (``distToShape``); a path that crosses the profile
    PLANE at x=10 while the profile sits at the origin crosses the
    plane but misses the face (probe2 §5c), so the check is
    deliberately against the FACE, not the plane. The tolerance
    (1e-4 mm) is float noise, not a design gap: a genuine miss is
    millimetres. Returns None (do not block) when the geometry
    cannot be read — the volume-delta check is the backstop then.
    """
    if profile_sketch is None or spine_sketch is None:
        return None
    try:
        faces = profile_faces(profile_sketch)
    except Exception:
        faces = []
    if not faces:
        return None
    try:
        shape = spine_sketch.Shape
        edges = [] if shape is None or shape.isNull() else shape.Edges
    except Exception:
        edges = []
    if len(edges) != 1:
        return None
    try:
        dist = float(edges[0].distToShape(faces[0])[0])
    except Exception:
        return None
    if dist <= 1e-4:
        return None
    return ("The path does not meet the profile — the sweep would "
            "start at the profile, not on the path. Pick a path "
            "that touches the profile face.")


def sweep_delta_volume(feature, base):
    """Signed volume change (sweep - base) in mm^3 for a
    ``PartDesign::AdditivePipe`` ``feature`` against ``base`` (the
    feature whose solid it sweeps onto — normally the pipe's
    BaseFeature), or the sweep's own volume when ``base`` is None
    (a first-feature sweep in an empty body has no base to delta
    against), or None when the sweep does not build.

    The panel's headline geometric check: a sweep along a path in
    the profile plane stays VALID with volume exactly 0.0 (probe2
    §5b), while the feature itself stays valid — so the panel reads
    the volume, never validity alone (the P6a Pocket precedent). A
    sweep that builds has a non-zero delta (or, with no base, a
    non-zero volume); a cleared pipe recomputed goes Invalid with
    the STALE shape still attached (probe §12), so ``isValid()``
    False reads as None here and the panel never reads a delta
    without both inputs picked.
    """
    if feature is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        if fshape is None or fshape.isNull():
            return None
        fvol = float(fshape.Volume)
    except Exception:
        return None
    if base is None:
        return fvol
    try:
        bshape = base.Shape
        if bshape is None or bshape.isNull():
            return None
        return fvol - float(bshape.Volume)
    except Exception:
        return None


def create_guided_sweep(doc, body, profile, spine):
    """Create an AdditivePipe on ``profile`` + ``spine`` — each a
    (object, subname-string) ref or a plain object — and recompute.

    The headless mirror of what the guided Sweep panel commits:
    stock ``PartDesign::AdditivePipe``, ``Profile`` = the profile
    sketch (whole sketch, sub ""), ``Spine`` = the path sketch
    (single open edge, sub "Edge1"), ``Mode`` / ``Transition`` at
    their stock defaults ('Standard' / 'Transformed' — probes show
    both build the same cylinder on the measured cases).
    ``body.addObject`` DOES advance the Tip for an AdditivePipe
    (probes §1/§2/§9 — unlike a Transformed feature, whose Tip
    stays put), so ``BaseFeature`` is already the previous Tip at
    creation; the Tip is set explicitly here anyway, as the panel
    does in ``accept()``. No transaction is opened here — the GUI
    panel owns the transaction.

    Both refs are needed for a buildable sweep: with only one set,
    the links are still written and the recompute still runs,
    demonstrating the stock traps (profile-only → Invalid, 'No
    spine linked', probe §2; spine-only → Invalid, 'A fatal error
    occurred when making the pipe', probe §3).
    """
    pipe = doc.addObject("PartDesign::AdditivePipe", "Pipe")
    body.addObject(pipe)
    if profile is not None:
        pipe.Profile = profile
    if spine is not None:
        pipe.Spine = spine
    body.Tip = pipe
    doc.recompute()
    return pipe





# ---------------------------------------------------------------------------
# Fillet / Chamfer / Shell tangent-chain and
# closed-loop helpers (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18
# slice 39: the unit-vector / edge-tangent /
# face-normal primitives, the subtractive-feature
# test, the circular-pattern closed-loop counts
# and the tangent edge / face chain expansions
# the Fillet, Chamfer and Shell panels write into
# the stock BaseFeature element lists.  The
# panels stay in Guided's Gui-only block.
# Import-home decision (deliberate): the cluster
# references only segment-local names and
# builtins -- no module global at all -- so no
# new import was needed and this module's
# exact-import set is unchanged.  This module
# still never imports Guided, Sketch or
# SketchCore, so there is no cycle either import
# order.  The removed-volume trio and the warn /
# scrub pair stay in Guided (the scrub helper
# delegates to ModernDisplayPanelBase, whose
# guarded Gui / Qt imports do not belong in this
# headless core).  The staying panel code in
# Guided resolves the names through the shim.
# ---------------------------------------------------------------------------

def _unit(vec):
    """Unit vector in ``vec``'s direction, or None when it has no
    direction (zero length or unmeasurable).

    Uses ``*`` (which returns a new vector) — ``multiply()``
    mutates in place.
    """
    try:
        n = vec.Length
    except Exception:
        return None
    if n is None or n <= 0.0:
        return None
    try:
        return vec * (1.0 / n)
    except Exception:
        return None


def _edge_tangent_at(edge, param):
    """Unit tangent of ``edge`` at ``param``, or None when the
    tangent cannot be read (degenerate edge)."""
    try:
        t = edge.tangentAt(param)
    except Exception:
        return None
    return _unit(t)


def _is_subtractive_feature(obj):
    """True when the feature removes material (Pocket / Groove /
    Hole / SubtractiveLoft / SubtractivePipe / Fillet / Chamfer).
    F11: a whole-shape pattern/mirror unions copies of the whole
    body, so a subtractive original's cut can be filled back in
    where copies overlap — the panel warns, it does not refuse."""
    try:
        return obj.TypeId in (
            "PartDesign::Pocket", "PartDesign::Groove",
            "PartDesign::Hole", "PartDesign::SubtractiveLoft",
            "PartDesign::SubtractivePipe", "PartDesign::Fillet",
            "PartDesign::Chamfer")
    except Exception:
        return False


def closed_loop_distinct(mode, size_mode, size, occurrences):
    """Number of distinct instance positions of a circular
    pattern, or None when the inputs do not describe one.
    Spacing copies sit at i*step; two coincide exactly when
    their angles differ by a whole number of turns, so the
    distinct count is the number of distinct residues of i*step
    mod 360. A step that divides 360 wraps forever: step 30
    shows at most 12 distinct holes, however high Quantity goes
    (measured: n=12, 13 and 14 all show 12, 12086.37). Extent
    never coincides (see closed_loop_coincides), so the count
    is n. Headless-importable (SH-14)."""
    try:
        n = int(occurrences)
    except Exception:
        return None
    if mode != "circ" or n < 1:
        return None
    if size_mode != "Spacing":
        return n
    try:
        step = float(size)
    except Exception:
        return None
    if abs(step) < 1e-9:
        return n
    seen = set()
    for i in range(n):
        seen.add(round((i * step) % 360.0, 6))
    return len(seen)


def closed_loop_coincides(mode, size_mode, size, occurrences):
    """True when any two instances of a circular pattern land on
    each other (the closed-loop duplicate-endpoint trap, F11).
    Stock (Part::PolarPatternExtension::calculateTransformations)
    puts Extent copies at i*Angle/n for a full 360 deg turn (the
    360 case is special-cased to /n) and i*Angle/(n-1) otherwise
    — so an Extent pattern NEVER coincides: 360x12 shows 12
    distinct holes (12086.37), 360x13 shows 13 (12046.37); the
    reference product's closed-loop count does NOT carry over to
    stock Extent mode. Spacing copies sit at i*Offset (Offset is
    the step; Angle is ignored in Spacing mode); two coincide
    exactly when their separation is a whole number of turns —
    step 30 wraps every 12 steps (n>12 coincides), step 120
    every 3 (n>3 coincides, the last copy landing on the second
    for n=5). The distinct count is closed_loop_distinct.
    Rectangular patterns never close a loop.
    Headless-importable (SH-14)."""
    try:
        n = int(occurrences)
    except Exception:
        return False
    if mode != "circ" or n < 2:
        return False
    if size_mode != "Spacing":
        return False
    distinct = closed_loop_distinct(mode, size_mode, size,
                                    occurrences)
    return distinct is not None and distinct < n


def tangent_chain_edges(shape, seed_sub, tol=1e-4, cos_tol=1e-4):
    """Ordered tangent chain of edge subnames through ``seed_sub``
    on ``shape`` — the F10 pick-time emulation (no stock property
    exists for a tangent chain on 26.3, so the panels expand the
    pick and write the full list to ``Base``; the real App
    properties are C-SH2).

    Two edges are tangent-connected when they meet at a vertex
    and their tangents there are parallel (|dot| > 1 - cos_tol —
    the sign does not matter, since one edge's parametrisation
    may run the other way).  The chain is the seed's connected
    component in that graph, ordered by walking from the seed in
    both directions, so the returned list STARTS at the picked
    edge: for a closed loop the pick point is start = end, the
    way the reference behaviour defines it.  A single closed edge
    (a cylinder rim) chains to itself — there is nothing to
    expand.  A vertex where two continuations are both tangent
    (a branch) is walked deterministically (lowest subname
    first); the un-walked branch members are appended in subname
    order, so nothing the component found is dropped.

    Returns [] when the shape has no edges or the seed names no
    edge.  Headless-importable: pure Part geometry, no GUI.
    """
    if shape is None:
        return []
    try:
        edges = list(shape.Edges)
    except Exception:
        return []
    if not edges:
        return []
    try:
        seed_idx = int(str(seed_sub)[4:]) - 1
    except Exception:
        return []
    if seed_idx < 0 or seed_idx >= len(edges):
        return []
    # Per-edge end points + unit tangents (None when unmeasurable
    # — a degenerate edge simply never matches).
    ends = []
    for edge in edges:
        try:
            first = edge.FirstParameter
            last = edge.LastParameter
            sp = edge.valueAt(first)
            ep = edge.valueAt(last)
            st = _edge_tangent_at(edge, first)
            et = _edge_tangent_at(edge, last)
        except Exception:
            sp = ep = st = et = None
        ends.append((sp, ep, st, et))

    def _meet_tangent(i, ei, j, ej):
        """True when edge i's end ei and edge j's end ej coincide
        and their tangents there are parallel."""
        pi = ends[i][ei]
        pj = ends[j][ej]
        if pi is None or pj is None:
            return False
        try:
            if (pi - pj).Length > tol:
                return False
        except Exception:
            return False
        ti = ends[i][2 + ei]
        tj = ends[j][2 + ej]
        if ti is None or tj is None:
            return False
        try:
            return abs(ti.dot(tj)) > 1.0 - cos_tol
        except Exception:
            return False

    adj = [set() for _ in edges]
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            if (_meet_tangent(i, 0, j, 0) or _meet_tangent(i, 0, j, 1)
                    or _meet_tangent(i, 1, j, 0)
                    or _meet_tangent(i, 1, j, 1)):
                adj[i].add(j)
                adj[j].add(i)
    comp = set()
    stack = [seed_idx]
    while stack:
        cur = stack.pop()
        if cur in comp:
            continue
        comp.add(cur)
        stack.extend(adj[cur] - comp)
    if len(comp) == 1:
        return ["Edge%d" % (seed_idx + 1)]
    visited = {seed_idx}

    def _walk_from(start, start_end):
        """Walk from ``start``'s ``start_end`` vertex (0 = start
        point, 1 = end point) along unvisited tangent neighbours;
        returns the walked edge indices in walk order."""
        out = []
        cur = start
        cur_end = start_end
        while True:
            nxt = None
            nxt_far = None
            for nb in sorted(adj[cur]):
                if nb in visited or nb not in comp:
                    continue
                for ej in (0, 1):
                    if _meet_tangent(cur, cur_end, nb, ej):
                        nxt = nb
                        nxt_far = 1 - ej
                        break
                if nxt is not None:
                    break
            if nxt is None:
                return out
            out.append(nxt)
            visited.add(nxt)
            cur = nxt
            cur_end = nxt_far

    fwd = _walk_from(seed_idx, 1)
    bwd = _walk_from(seed_idx, 0)
    chain = list(reversed(bwd)) + [seed_idx] + fwd
    rest = sorted(comp - set(chain))
    chain.extend(rest)
    return ["Edge%d" % (i + 1) for i in chain]


def _face_normal_at(face, point):
    """Unit outward normal of ``face`` at ``point`` (on the face),
    or None.

    ``Surface.parameter`` projects the point onto the surface and
    the normal is read at those parameters — so it is the normal
    AT the shared edge, not at the face centre (a cylinder's
    normal at its rim differs from its normal at its centre).
    """
    try:
        uv = face.Surface.parameter(point)
        n = face.normalAt(uv[0], uv[1])
    except Exception:
        return None
    return _unit(n)


def tangent_chain_faces(shape, seed_sub, tol=1e-4, cos_tol=1e-4):
    """Tangent-connected face subnames through ``seed_sub`` on
    ``shape`` — the Shell half of the F10 pick-time emulation.

    Two faces are tangent-connected when they share an edge and
    their normals at that edge's midpoint are parallel (G1 along
    the edge — a fillet cylinder is tangent to both the planes it
    joins, so a filleted block's top, fillets and sides are one
    component).  Returns the seed's connected component in BFS
    order starting at the seed.  Returns [] when the shape has no
    faces or the seed names no face.  Headless-importable: pure
    Part geometry, no GUI.
    """
    if shape is None:
        return []
    try:
        faces = list(shape.Faces)
        edges = list(shape.Edges)
    except Exception:
        return []
    if not faces:
        return []
    try:
        seed_idx = int(str(seed_sub)[4:]) - 1
    except Exception:
        return []
    if seed_idx < 0 or seed_idx >= len(faces):
        return []
    # Face -> edge indices, by shared TShape.
    face_edge_idx = []
    for face in faces:
        idxs = set()
        try:
            fedges = list(face.Edges)
        except Exception:
            fedges = []
        for fe in fedges:
            for k, se in enumerate(edges):
                try:
                    if fe.isSame(se):
                        idxs.add(k)
                        break
                except Exception:
                    continue
        face_edge_idx.append(idxs)
    # Shared edge -> faces, with the tangency test at the edge
    # midpoint.
    edge_faces = {}
    for fi, idxs in enumerate(face_edge_idx):
        for ei in idxs:
            edge_faces.setdefault(ei, []).append(fi)
    adj = [set() for _ in faces]
    for ei, flist in edge_faces.items():
        if len(flist) < 2:
            continue
        edge = edges[ei]
        try:
            first = edge.FirstParameter
            last = edge.LastParameter
            mid = edge.valueAt((first + last) / 2.0)
        except Exception:
            continue
        for a in range(len(flist)):
            for b in range(a + 1, len(flist)):
                na = _face_normal_at(faces[flist[a]], mid)
                nb = _face_normal_at(faces[flist[b]], mid)
                if na is None or nb is None:
                    continue
                try:
                    if abs(na.dot(nb)) > 1.0 - cos_tol:
                        adj[flist[a]].add(flist[b])
                        adj[flist[b]].add(flist[a])
                except Exception:
                    continue
    comp = [seed_idx]
    seen = {seed_idx}
    queue = [seed_idx]
    while queue:
        cur = queue.pop(0)
        for nb in sorted(adj[cur]):
            if nb not in seen:
                seen.add(nb)
                comp.append(nb)
                queue.append(nb)
    return ["Face%d" % (i + 1) for i in comp]





# ---------------------------------------------------------------------------
# Fillet / Chamfer / Shell face / base helpers
# and create functions (headless-safe), moved
# verbatim from ModernDisplayGuided in R-18
# slice 40: the shell hollow-volume and
# full-round geometry, the face-edge list, the
# Tip-pick edge / face mapping back to the base
# solid (with the Chamfer / Shell aliases), and
# the headless create functions for the three
# stock features.  The panels stay in Guided's
# Gui-only block, as do the removed-volume trio
# and the warn / scrub pair.  Import-home
# decision (deliberate): the cluster references
# only the Part global (already imported here
# under the same name), segment-local names and
# builtins, so no new import was needed and
# this module's exact-import set is unchanged.
# This module still never imports Guided, Sketch
# or SketchCore, so there is no cycle either
# import order.  The removed-volume trio and
# the warn / scrub pair stay in Guided (the
# scrub helper delegates to
# ModernDisplayPanelBase, whose guarded Gui / Qt
# imports do not belong in this headless core).
# The staying panel code in Guided resolves the
# names through the shim.
# ---------------------------------------------------------------------------

def enclosed_hollow_volume(base_shape, thickness):
    """The wall volume of the enclosed hollow a no-face shell
    would leave, or None.

    Stock ``PartDesign::Thickness`` with no faces in Base does
    nothing (FeatureThickness::execute returns a copy of the base
    when the sub list is empty) — the hollow it would make is
    still computable geometrically: offset the solid inward by the
    thickness and subtract.  Returns None when the offset fails
    or does not produce a smaller solid (a thin wall that the
    offset cannot build is not a hollow the panel can quote).
    """
    if base_shape is None:
        return None
    try:
        thickness = abs(float(thickness))
    except Exception:
        return None
    if thickness <= 0.0:
        return None
    try:
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    try:
        inner = base_shape.makeOffsetShape(-thickness, 1e-6)
    except Exception:
        return None
    try:
        if inner is None or inner.isNull():
            return None
        if inner.ShapeType == "Compound":
            inner_vol = 0.0
            for solid in inner.Solids:
                try:
                    inner_vol += float(solid.Volume)
                except Exception:
                    continue
        else:
            inner_vol = float(inner.Volume)
    except Exception:
        return None
    if inner_vol <= 0.0 or inner_vol >= base_vol:
        return None
    return base_vol - inner_vol

def full_round_for_face(face, base_shape):
    """The nearest buildable full-round fillet for ``face``.

    A true full round (radius = width/2, the picked face fully
    consumed) cannot be built by OCC edge fillets: on a thin plate
    the side faces are shorter than the radius, and on a thick
    plate the top face vanishes (the true degeneracy — probe
    f9_beh4).  The buildable stand-in is the face's two LONGEST
    parallel edges, filleted at min(width/2, each adjacent side
    face's extent perpendicular to its edge) − 0.1 mm, leaving a
    0.2 mm flat on the picked face.  The side-face cap matters: a
    fillet consumes R of EVERY face it touches, so on a 20×10×4
    plate the 4 mm side faces cap R at 3.9 (measured: R4.9 fails
    with "BRep_API: command not done", R3.9 builds).  Returns
    (edge_subs, radius, width, side_face_subs) or None when the
    face has no parallel edge pair (a triangular face, or a face
    whose longest edges are not parallel).
    """
    if face is None or base_shape is None:
        return None
    try:
        face_edges = face.Edges
    except Exception:
        return None
    if len(face_edges) < 2:
        return None
    try:
        base_edges = list(base_shape.Edges)
    except Exception:
        return None

    def _edge_sub(edge):
        for i, base_edge in enumerate(base_edges):
            try:
                if base_edge.isSame(edge):
                    return "Edge%d" % (i + 1)
            except Exception:
                continue
        return None

    def _edge_key(edge):
        try:
            return float(edge.Length)
        except Exception:
            return 0.0

    def _parallel(edge_a, edge_b, tol=1e-6):
        try:
            curve_a = edge_a.Curve
            curve_b = edge_b.Curve
            if curve_a is None or curve_b is None:
                return False
            if curve_a.TypeId != "Part::GeomLine" or \
                    curve_b.TypeId != "Part::GeomLine":
                return False
            dir_a = curve_a.Direction
            dir_b = curve_b.Direction
            cross = dir_a.cross(dir_b)
            return abs(float(cross.Length)) <= tol
        except Exception:
            return False

    def _edge_distance(edge_a, edge_b):
        try:
            dist = edge_a.distToShape(edge_b)
            if dist is None:
                return None
            return float(dist[0])
        except Exception:
            return None

    def _face_perp_extent(base_face, direction):
        """Extent of ``base_face`` perpendicular to ``direction``
        (mm), or None when it cannot be measured.  The vertices
        bound it; a curved face may bulge further, so this is a
        lower bound — the safe direction for a radius cap."""
        try:
            u0, u1, v0, v1 = base_face.ParameterRange
            normal = base_face.normalAt((u0 + u1) / 2.0,
                                        (v0 + v1) / 2.0)
        except Exception:
            return None
        try:
            perp = normal.cross(direction)
            if float(perp.Length) < 1e-9:
                return None
            perp = perp * (1.0 / float(perp.Length))
        except Exception:
            return None
        try:
            vals = [float(v.Point.dot(perp))
                    for v in base_face.Vertexes]
        except Exception:
            return None
        if len(vals) < 2:
            return None
        return max(vals) - min(vals)

    ordered = sorted(face_edges, key=_edge_key, reverse=True)
    for i, edge_a in enumerate(ordered):
        for edge_b in ordered[i + 1:]:
            if not _parallel(edge_a, edge_b):
                continue
            width = _edge_distance(edge_a, edge_b)
            if width is None or width <= 0.0:
                continue
            sub_a = _edge_sub(edge_a)
            sub_b = _edge_sub(edge_b)
            if sub_a is None or sub_b is None:
                continue
            # F9: the radius is capped by the OTHER adjacent face
            # of each edge, not just the picked face's width (see
            # the docstring) — and the side faces are collected
            # in the same pass.
            side_faces = []
            limit = width / 2.0
            for sub in (sub_a, sub_b):
                try:
                    edge = base_shape.getElement(sub)
                except Exception:
                    continue
                if edge is None:
                    continue
                try:
                    direction = edge.Curve.Direction
                except Exception:
                    continue
                for j, base_face in enumerate(base_shape.Faces):
                    try:
                        if base_face.isSame(face):
                            continue
                        if not any(fe.isSame(edge)
                                   for fe in base_face.Edges):
                            continue
                        name = "Face%d" % (j + 1)
                        if name not in side_faces:
                            side_faces.append(name)
                        ext = _face_perp_extent(base_face, direction)
                        if ext is not None:
                            limit = min(limit, ext)
                    except Exception:
                        continue
            radius = limit - 0.1
            if radius <= 0.0:
                continue
            return ([sub_a, sub_b], radius, width, side_faces)
    return None

def face_edges(base_shape, face_sub):
    """Edge subnames ("EdgeN") of one face of ``base_shape``.

    The face-based fillet mechanism (recording Fillet #2): picking
    a whole face means "fillet all edges of this face".  Stock
    PartDesign::Fillet accepts the face sub directly in Base
    (probe p6c_probe, Dec 5: Base=(tip, ["Face6"]) removes exactly
    what the expanded edge list removes, 18.5825 mm^3 on the corpus
    solid), so the panel stores the face sub — but the edge list is
    still needed for the panel readout ("Face6 — 4 edges"), for
    dropping individually picked edges when their face is picked,
    and for the core gate's cross-check.  Matching is by OCC
    identity (``isSame``), not by index arithmetic.
    """
    if base_shape is None or not isinstance(face_sub, str):
        return []
    if not face_sub.startswith("Face"):
        return []
    try:
        face = base_shape.getElement(face_sub)
    except Exception:
        return []
    if face is None:
        return []
    try:
        face_edge_list = face.Edges
    except Exception:
        return []
    names = []
    for i, edge in enumerate(base_shape.Edges):
        for fe in face_edge_list:
            try:
                if edge.isSame(fe):
                    names.append("Edge%d" % (i + 1))
                    break
            except Exception:
                continue
    return names

def fillet_edge_to_base(picked_edge, base_shape, tol=1e-4):
    """Base edge subnames a picked edge of the FILLETED shape maps to.

    After the first pick the Fillet is valid, so its Tip (the
    rounded solid) is what the canvas shows, and later edge clicks
    land on the Tip, not on the base solid (measured in P6b bug 10:
    once a feature is valid its own solid covers the pick point).
    The panel must therefore map a Tip edge back to the base edge
    it came from.  A base edge matches when the picked edge lies ON
    it: the picked edge's start, middle and end points are all
    within ``tol`` of the base edge.  A trimmed neighbour of a
    filleted edge is a sub-segment of its base edge, so endpoint
    equality would miss it; distance-to-segment does not.  (A plain
    edge-to-edge distance would false-match any two edges sharing
    a vertex, so the per-point test is load-bearing.)  A
    fillet-generated edge (a tangent boundary of the round) lies
    ~0.29*r off the base edges, so it matches nothing at this
    tolerance and the panel refuses it inline instead of guessing.
    Matches are sorted by length closeness, so a collinear split
    (two base edges on one line) resolves to the nearer-length one
    first.
    """
    if picked_edge is None or base_shape is None:
        return []
    try:
        first = picked_edge.FirstParameter
        last = picked_edge.LastParameter
        pts = [picked_edge.valueAt(first),
               picked_edge.valueAt((first + last) / 2.0),
               picked_edge.valueAt(last)]
    except Exception:
        return []
    try:
        picked_len = float(picked_edge.Length)
    except Exception:
        picked_len = 0.0
    matches = []
    for i, bedge in enumerate(base_shape.Edges):
        try:
            ok = True
            for p in pts:
                d = Part.Vertex(p).distToShape(bedge)[0]
                if d is None or d > tol:
                    ok = False
                    break
            if not ok:
                continue
            try:
                base_len = float(bedge.Length)
            except Exception:
                base_len = 0.0
            matches.append((abs(base_len - picked_len),
                            "Edge%d" % (i + 1)))
        except Exception:
            continue
    matches.sort()
    return [name for _d, name in matches]

def fillet_face_to_base(picked_face, base_shape, tol=1e-4):
    """Base face subname a picked face of the FILLETED shape maps to,
    or None.

    The face half of the Tip-pick mapping (see
    ``fillet_edge_to_base``): a trimmed original face maps back to
    its base face, a fillet (round) face maps to nothing.  The probe
    point is a point ON the picked face (its parameter centre —
    CenterOfMass is off-surface for curved faces), which must lie
    on the base face patch (distance ~0) and inside its bounds
    (``isInside``).  A fillet face's centre sits ~0.29*r off the
    adjacent base face planes, so it fails the distance test at
    this tolerance.
    """
    if picked_face is None or base_shape is None:
        return None
    try:
        u0, u1, v0, v1 = picked_face.ParameterRange
        probe = picked_face.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    except Exception:
        try:
            probe = picked_face.CenterOfMass
        except Exception:
            return None
    for i, bface in enumerate(base_shape.Faces):
        try:
            d = Part.Vertex(probe).distToShape(bface)[0]
        except Exception:
            continue
        if d is None or d > tol:
            continue
        try:
            if not bface.isInside(probe, tol, True):
                continue
        except Exception:
            pass
        return "Face%d" % (i + 1)
    return None

def chamfer_edge_to_base(picked_edge, base_shape, tol=1e-4):
    """Alias of ``fillet_edge_to_base`` for the Chamfer panel.

    The mapping is geometry-generic (a picked edge maps to the base
    edge it lies on; a chamfer-generated edge lies ~size off the base
    edges and maps to nothing) — it is not fillet-specific, so the
    Chamfer panel calls it by its own name.
    """
    return fillet_edge_to_base(picked_edge, base_shape, tol)

def chamfer_face_to_base(picked_face, base_shape, tol=1e-4):
    """Alias of ``fillet_face_to_base`` for the Chamfer panel.

    The mapping is geometry-generic (a trimmed original face maps
    back to its base face; a chamfer face's centre sits ~0.7*size off
    the adjacent base face planes and maps to nothing).
    """
    return fillet_face_to_base(picked_face, base_shape)

def shell_face_to_base(picked_face, base_shape, tol=1e-4):
    """Alias of ``fillet_face_to_base`` for the Shell panel.

    The mapping is geometry-generic (a picked face maps back to the
    base face its parameter centre lies on; a shell-generated face
    — an inner cavity face, offset ``thickness`` inward — lies off
    every base face plane and maps to nothing) — it is not
    fillet-specific, so the Shell panel calls it by its own name.
    """
    return fillet_face_to_base(picked_face, base_shape, tol)

def create_guided_fillet(doc, body, base, subs, radius=1.0):
    """Create a Fillet on ``base`` with ``subs`` (edge and/or face
    subnames) at ``radius`` and recompute.

    The headless mirror of what the guided Fillet panel commits:
    stock ``PartDesign::Fillet``, ``Base = (base, subs)``, ``Radius
    = radius``.  ``body.addObject`` sets the Fillet's BaseFeature
    to the Body's current Tip (verified in the core gate: it is
    ``base`` when ``base`` is the Tip).  No transaction is opened
    here — the GUI panel owns the transaction; the headless corpus
    calls this directly.  A face sub in ``subs`` fillets all its
    edges (probe p6c_probe: identical volume to the expanded edge
    list); an empty ``subs`` leaves Base unset and the Fillet
    uncomputed (no spurious error — a no-Base Fillet is "valid"
    with a null shape, so the panel never recomputes one).
    """
    fil = doc.addObject("PartDesign::Fillet", "Fillet")
    body.addObject(fil)
    if base is not None and subs:
        fil.Base = (base, list(subs))
    fil.Radius = float(radius)
    doc.recompute()
    return fil

def create_guided_chamfer(doc, body, base, subs, size=1.0,
                          chamfertype="Equal distance", size2=0.0,
                          angle=45.0, flip=False):
    """Create a Chamfer on ``base`` with ``subs`` (edge and/or face
    subnames) at ``size`` and recompute.

    The headless mirror of what the guided Chamfer panel commits:
    stock ``PartDesign::Chamfer``, ``Base = (base, subs)``, ``Size
    = size``.  F9: ``chamfertype`` ("Equal distance" / "Two
    distances" / "Distance and Angle") with ``size2`` / ``angle``
    / ``flip`` (FlipDirection) for the other two types.
    ``body.addObject`` sets the Chamfer's BaseFeature
    to the Body's current Tip (verified in the core gate: it is
    ``base`` when ``base`` is the Tip).  No transaction is opened
    here — the GUI panel owns the transaction; the headless corpus
    calls this directly.  A face sub in ``subs`` chamfers all its
    edges (probe p6d_probe: identical volume to the expanded edge
    list, 18.6667 mm^3 on the block); an empty ``subs`` leaves Base unset and the Chamfer
    uncomputed (no spurious error — a no-Base Chamfer is INVALID with a null shape (probe
    p6d_probe — unlike a Fillet, which is "valid" with a null
    shape), so the panel never recomputes one).
    """
    cham = doc.addObject("PartDesign::Chamfer", "Chamfer")
    body.addObject(cham)
    if base is not None and subs:
        cham.Base = (base, list(subs))
    cham.ChamferType = chamfertype
    cham.Size = float(size)
    cham.Size2 = float(size2)
    cham.Angle = float(angle)
    cham.FlipDirection = bool(flip)
    doc.recompute()
    return cham

def create_guided_shell(doc, body, base, subs, thickness=1.0,
                        direction="Inside", per_face=None):
    """Create a Thickness on ``base`` with ``subs`` (face subnames
    to remove) at ``thickness`` and recompute.

    The headless mirror of what the guided Shell panel commits:
    stock ``PartDesign::Thickness``, ``Base = (base, subs)``,
    ``Value = thickness``. ``body.addObject`` sets the Thickness's
    BaseFeature to the Body's current Tip (verified in the core
    gate: it is ``base`` when ``base`` is the Tip). ``Mode``,
    ``Join`` and ``Reversed`` follow ``direction`` ('Inside' =
    Skin / Arc / True — the v1 default, probes p10a_probe3/4:
    Reversed=False flips to a different 23-face geometry, so the
    panel never leaves them to chance; 'Outside' = Skin / Arc /
    False; 'Both' = RectoVerso / Arc / False — the single Value is
    split half each side by stock). ``per_face`` is a list of
    (subname, thickness) rows, written to ThicknessFaces /
    ThicknessValues (F17); faces not listed use ``thickness``. No
    transaction is opened here — the GUI panel owns the
    transaction; the headless corpus calls this directly. An empty
    ``subs`` leaves Base unset and the Thickness uncomputed (no
    spurious error — a no-Base Thickness is "valid" with the base
    shape (probe p10a_probe — the Fillet pattern), so the panel
    never recomputes one).
    """
    th = doc.addObject("PartDesign::Thickness", "Thickness")
    body.addObject(th)
    if base is not None and subs:
        th.Base = (base, list(subs))
    if per_face:
        th.ThicknessFaces = (base, [s for s, _v in per_face])
        th.ThicknessValues = [float(v) for _s, v in per_face]
    th.Value = float(thickness)
    if direction == "Both":
        th.Mode = "RectoVerso"
        th.Reversed = False
    elif direction == "Outside":
        th.Mode = "Skin"
        th.Reversed = False
    else:
        th.Mode = "Skin"
        th.Reversed = True
    th.Join = "Arc"
    doc.recompute()
    return th


# ---------------------------------------------------------------------------
# Edit-snapshot helpers-first subset plus the
# feature_midplane / write_side_type pair
# (headless-safe), moved verbatim from
# ModernDisplayGuided in R-18 slice 42: the
# binder / profile / axis / hole-face link
# readers, the Piece 9 stored-profile-link
# break signal and sketch consumers / flow
# return, the LinkSub pair helpers, the
# whole-sketch and split-body tool snapshot
# readers, the plain-words type name, and the
# SideType read/write pair.  The edit-snapshot
# remainder stays in Guided (Registry-derived
# maps, Gui-global announce / snapshot-dict
# helpers, gate-rebound
# LAST_GUIDED_EDIT_FALLBACK, monkeypatched
# edit_snapshot_for_feature).  Import-home
# decision (deliberate): the cluster references
# only GuidedCore-resident helpers
# (sketch_regions / region_edges, slice 37;
# get_bodies, slice 27), segment-local names
# and builtins -- no module global at all -- so
# no new import was needed and this module's
# exact-import set is unchanged.  This module
# still never imports Guided, Sketch or
# SketchCore, so there is no cycle either
# import order.  The staying panel / snapshot
# code in Guided resolves the names through
# the shim.
# ---------------------------------------------------------------------------

def feature_midplane(feature):
    """True when ``feature`` is symmetric about its profile plane.

    HX-1 (c): SideType is the live property; Midplane is the
    deprecated alias stock warns about when written (and does
    not update when SideType is written — measured: SideType
    "Symmetric" with Midplane still False).  Read SideType when
    the feature has it, Midplane only as the old-file fallback."""
    try:
        return str(feature.SideType) == "Symmetric"
    except Exception:
        pass
    try:
        return bool(feature.Midplane)
    except Exception:
        return False


def write_side_type(feature, side):
    """Write the direction/symmetry of an extrude/revolve feature
    through SideType only (HX-1 (c)).

    The old write order (Midplane first, SideType last — F8 probe
    Q3) made stock emit its Midplane deprecation warning on
    every sync that changed symmetry, because a Midplane write
    implying a different SideType is exactly what stock warns
    on.  SideType alone carries the full state (One side / Two
    sides / Symmetric — measured bbox-identical), so Midplane
    is never written; feature_midplane reads the truth back."""
    feature.SideType = side


def _binder_profile_parts(binder):
    """(sketch, region subs) behind a ShapeBinder's Support.

    Whole-sketch binders carry the sketch bare; region binders carry
    ``(sketch, [edge subs])`` — the regions are recovered by matching
    each closed region's edges (``region_edges``) against the bound
    edges.  Returns (None, []) when the Support names no sketch."""
    sketch = None
    edge_subs = []
    try:
        support = binder.Support
    except Exception:
        return None, []
    if support is None:
        return None, []
    if isinstance(support, tuple):
        support = list(support)
    if isinstance(support, list):
        if not support:
            return None, []
        first = support[0]
        if isinstance(first, tuple):
            sketch = first[0]
            edge_subs = list(first[1]) if len(first) > 1 else []
        else:
            sketch = first
    else:
        sketch = support
    if sketch is None:
        return None, []
    if not edge_subs:
        return sketch, []
    subs = []
    try:
        for subname, _area in sketch_regions(sketch):
            edges = region_edges(sketch, subname)
            if edges and all(e in edge_subs for e in edges):
                subs.append(subname)
    except Exception:
        pass
    return sketch, subs


def _profile_link_parts(feature):
    """(sketch, subs, binder) behind ``feature.Profile``.

    ``Profile`` reads back as a tuple ``(obj, [subs])`` on 26.3.
    When the link points at a ShapeBinder, the sketch is recovered
    from the binder's Support (whole-sketch, or the regions whose
    edges the binder binds) and the binder is returned so the panel
    keeps profiling through it."""
    sketch = None
    subs = []
    binder = None
    try:
        prof = feature.Profile
    except Exception:
        return None, [], None
    if prof is None:
        return None, [], None
    obj = prof[0] if isinstance(prof, tuple) else prof
    raw_subs = list(prof[1]) if isinstance(prof, tuple) and len(prof) > 1 else []
    if obj is None:
        return None, [], None
    try:
        if obj.isDerivedFrom("PartDesign::ShapeBinder"):
            binder = obj
            sketch, subs = _binder_profile_parts(binder)
            return sketch, subs, binder
    except Exception:
        pass
    try:
        if obj.isDerivedFrom("Sketcher::SketchObject"):
            sketch = obj
            subs = [s for s in raw_subs if isinstance(s, str)]
    except Exception:
        pass
    return sketch, subs, binder


def _axis_snapshot_parts(feature):
    """(object Name, subname) for ``feature.ReferenceAxis``, or None."""
    try:
        ref = feature.ReferenceAxis
    except Exception:
        return None
    if ref is None:
        return None
    try:
        obj = ref[0] if isinstance(ref, tuple) else ref
        subs = list(ref[1]) if isinstance(ref, tuple) and len(ref) > 1 else []
    except Exception:
        return None
    if obj is None:
        return None
    return (obj.Name, subs[0] if subs else "")


def _hole_face_parts(sketch):
    """(object Name, subname) for the face a Hole's profile sketch was
    attached to, or None (a manual point sketch).  The auto sketch is
    attached FlatFace to (feature, "FaceN")."""
    if sketch is None:
        return None
    try:
        support = sketch.AttachmentSupport
    except Exception:
        return None
    if not support:
        return None
    try:
        first = support[0]
        if isinstance(first, tuple):
            obj = first[0]
            subs = list(first[1]) if len(first) > 1 else []
        else:
            obj = first
            subs = []
    except Exception:
        return None
    if obj is None or not subs or not subs[0].startswith("Face"):
        return None
    try:
        if not obj.isDerivedFrom("Part::Feature"):
            return None
    except Exception:
        return None
    return (obj.Name, subs[0])


# Piece 9: sketch editing inside the flow — the profile-link break
# signal and the sketch's consumers.
#
# Measured (probe1/probe3, Dec 6): deleting the geometry of a profiled
# region breaks the feature's element-map link — the stored Profile sub
# becomes ``?InternalFaceN`` and the feature goes invalid.  But
# RE-WRITING the plain sub name (exactly what the panel's
# ``_set_feature_profile`` does on every sync) silently HEALS the link
# to the RENUMBERED region (probe3: CoM (5,5) -> (25,5), same area, same
# volume — nothing in the volume betrays it).  So the break must be
# detected from the STORED link BEFORE any rewrite, never from a
# re-resolved name: ``stored_profile_link_broken`` reads the feature's
# stored Profile subs for the ``?`` prefix.  A legitimate rework does
# NOT trip it: deleting an arc and redrawing it — identical or with a
# different radius — keeps the link intact and the feature follows
# (probe2, Q4b/Q4c: valid, no ``?``, volume follows).  The signal is
# therefore the element map's verdict, not a shape fingerprint (a
# fingerprint would false-positive on exactly that rework).
def stored_profile_link_broken(feature):
    """The broken sub name behind ``feature``'s stored Profile link,
    or None when the link resolves.

    Reads the STORED subs (``?``-prefixed when the element map could
    not resolve them after a sketch change) — never
    ``sketch.getSubObject``, which re-resolves the bare name to
    whatever region now holds it (probe3).  A ShapeBinder profile is
    checked through its Support the same way.  Headless-safe: pure
    App-level reads, used by the P9 core gate.
    """
    if feature is None:
        return None
    try:
        prof = feature.Profile
    except Exception:
        return None
    if prof is None:
        return None
    obj = prof[0] if isinstance(prof, tuple) else prof
    raw_subs = list(prof[1]) if isinstance(prof, tuple) and len(prof) > 1 else []
    if obj is None:
        return None
    try:
        if obj.isDerivedFrom("PartDesign::ShapeBinder"):
            try:
                support = obj.Support
            except Exception:
                return None
            if support is None:
                return None
            if isinstance(support, tuple):
                support = list(support)
            subs = []
            if isinstance(support, list):
                for entry in support:
                    if isinstance(entry, tuple) and len(entry) > 1:
                        subs.extend(list(entry[1]))
            for sub in subs:
                if isinstance(sub, str) and sub.startswith("?"):
                    return sub.lstrip("?")
            return None
    except Exception:
        pass
    for sub in raw_subs:
        if isinstance(sub, str) and sub.startswith("?"):
            return sub.lstrip("?")
    return None


def sketch_consumers(sketch):
    """PartDesign features consuming ``sketch`` as their profile, in
    Body Group order (all Bodies in the document — a cross-Body
    consumer via ShapeBinder counts too).  Headless-safe; used by the
    P9 core gate and the browser/timeline flow return.
    """
    consumers = []
    if sketch is None:
        return consumers
    try:
        doc = sketch.Document
    except Exception:
        return consumers
    if doc is None:
        return consumers
    for body in get_bodies(doc):
        try:
            group = list(body.Group)
        except Exception:
            group = []
        for obj in group:
            if obj is sketch:
                continue
            try:
                if not obj.isDerivedFrom("PartDesign::Feature"):
                    continue
            except Exception:
                continue
            try:
                s2, _subs2, _binder2 = _profile_link_parts(obj)
            except Exception:
                continue
            if s2 is not None and s2.Name == sketch.Name:
                consumers.append(obj)
    return consumers


def flow_return_target(sketch):
    """The feature the flow returns to after a sketch edit: the LAST
    consumer in Body order (the latest feature the sketch feeds), or
    the sketch itself when nothing consumes it.  Headless-safe.
    """
    consumers = sketch_consumers(sketch)
    if consumers:
        return consumers[-1]
    return sketch


def _linksub_pair(link):
    """[object name, subname] for a LinkSub value, or None when the
    link is empty (F8: the UpToFace / StartReference snapshot)."""
    try:
        obj, subs = link
        if obj is None or not subs:
            return None
        return [obj.Name, subs[0]]
    except Exception:
        return None


def _link_pair(link):
    """[object name, subname] for a LinkSub value, or None when
    the link is empty.  A link naming several subelements keeps
    only the first subname -- callers that cannot represent a
    multi-sub link check the raw value themselves (R-11)."""
    try:
        obj, subs = link
        if obj is None:
            return None
        subs = list(subs or [])
        return [obj.Name, subs[0] if subs else ""]
    except Exception:
        return None


def _link_sub_count(link):
    try:
        _obj, subs = link
        return len(list(subs or []))
    except Exception:
        return 0


def _whole_sketch_link(link):
    """[sketch name, ""] when ``link`` names a whole sketch (the
    only profile form the Loft / Sweep panels pick), else None:
    a face profile, a region sub, or a ShapeBinder profile is
    not offered by those panels, so editing one guided would
    rewrite it into a different profile (R-11)."""
    pair = _link_pair(link)
    if pair is None or pair[1] not in ("", None):
        return None
    try:
        obj = link[0]
        if not obj.isDerivedFrom("Sketcher::SketchObject"):
            return None
    except Exception:
        return None
    return [pair[0], ""]


def _split_body_tool(feature, body):
    """The Split Body tool snapshot value for ``feature``, or
    None when it is not a split the panel can re-open.

    A split is a Pocket (there is no split feature type) whose
    Label is "Split Body" -- the marker the panel has always
    written -- with Type UpToFace pointing at a datum plane in
    the Body (tool = that plane) or a planar face of a Body
    feature (tool = that face).  A renamed split is
    indistinguishable from an ordinary up-to-face Pocket and
    edits as one; that is the documented cost of the Label
    marker."""
    try:
        if feature.TypeId != "PartDesign::Pocket":
            return None
        if str(feature.Label) != "Split Body":
            return None
        if str(feature.Type) != "UpToFace":
            return None
        pair = _link_pair(feature.UpToFace)
        if pair is None or body is None:
            return None
        target = feature.Document.getObject(pair[0])
        if target is None or not body.hasObject(target):
            return None
        if target.TypeId == "PartDesign::Plane":
            return ["plane", target.Name]
        if pair[1].startswith("Face"):
            return ["face", [target.Name, pair[1]]]
    except Exception:
        return None
    return None


def _friendly_type_name(type_id):
    """Plain-words feature kind for fallback messages:
    "PartDesign::AdditiveBox" -> "additive box"."""
    name = str(type_id or "").split("::")[-1]
    words = []
    for ch in name:
        if ch.isupper() and words and not words[-1].endswith(" "):
            words.append(" ")
        words.append(ch.lower())
    return "".join(words).strip() or "feature"



# ---------------------------------------------------------------------------
# Piece 6c/6d/10a core: removed-volume trio + warn / scrub pair
# (R-18 slice 44; GUI-optional)
# ---------------------------------------------------------------------------

# The trio below moved verbatim from ModernDisplayGuided.
# _warn_dangerous_swallow is imported above from the
# headless leaf ModernDisplayRollback (its verbatim new
# home, with the scrub implementation); the scrub name
# the trio calls delegates to that leaf here, so the
# trio text needed no change at all.


def _scrub_rollback_or_warn(doc, obj):
    """Scrub ``obj`` from the rollback set before deleting it
    (F11 rule; R-7 fail-closed).  Returns True only when the
    object is provably out of the set -- the caller must NOT
    delete on False.  R-9: the scrub runs through the leaf
    events service, never a timeline import.  R-18 slice 44:
    delegates to the headless leaf ModernDisplayRollback
    (call-time lookup), the same implementation PanelBase
    delegates to."""
    return _Rollback.scrub_rollback_or_warn(doc, obj)


def fillet_removed_volume(body, base, subs, radius, feature=None):
    """Signed volume change (base - filleted) in mm^3 for a Fillet
    with ``subs`` (edge and/or face subnames) at ``radius`` on
    ``base`` (the feature whose edges/faces the subs name), or None
    when there is no base solid, no subs, or the fillet does not
    build.

    Positive = material removed (convex edge — the usual case);
    negative = material added (concave edge).  When ``feature`` is
    given it is the live Fillet (already synced by the panel) and
    its validity is read, never its stale shape: a too-large radius
    leaves the feature Invalid with the LAST GOOD shape still
    attached (probe p6c_probe: r=10 on the corpus solid keeps the
    r=1 volume 2376.8157), so a delta read off the stale shape
    would lie.  Without a feature a scratch Fillet is built,
    measured, and removed again (the Tip is restored by the
    recompute after removal).
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    fil = feature
    scratch = False
    if fil is None:
        try:
            doc = base.Document
            fil = doc.addObject("PartDesign::Fillet", "FilletScratch")
            body.addObject(fil)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            fil.Base = (base, list(subs))
            fil.Radius = float(radius)
            base.Document.recompute()
        if not fil.isValid():
            return None
        try:
            if fil.Shape is None or fil.Shape.isNull():
                return None
            return base_vol - float(fil.Shape.Volume)
        except Exception:
            return None
    finally:
        if scratch:
            try:
                doc = base.Document
                # R-7 fail-closed: scrub first; on failure the
                # scratch feature stays (loud) rather than risk
                # the rollback set.
                if _scrub_rollback_or_warn(doc, fil):
                    doc.removeObject(fil.Name)
                    doc.recompute()
            except Exception as _exc:  # noqa: BLE001 - warn (R-10)
                _warn_dangerous_swallow('removeObject', _exc)


def chamfer_removed_volume(body, base, subs, size, feature=None,
                           chamfertype="Equal distance", size2=0.0,
                           angle=45.0, flip=False):
    """Signed volume change (base - chamfered) in mm^3 for a Chamfer
    with ``subs`` (edge and/or face subnames) at ``size`` on
    ``base`` (the feature whose edges/faces the subs name), or None
    when there is no base solid, no subs, or the chamfer does not
    build.

    Positive = material removed (convex edge — the usual case);
    negative = material added (concave edge).  When ``feature`` is
    given it is the live Chamfer (already synced by the panel) and
    its validity is read, never its stale shape: a too-large size
    leaves the feature Invalid with the LAST GOOD shape still
    attached (probe p6d_probe: s=10 on the block keeps the s=6 volume
    820.0), so a delta read off the stale shape
    would lie.  Without a feature a scratch Chamfer is built,
    measured, and removed again (the Tip is restored by the
    recompute after removal).  F9: ``chamfertype`` / ``size2`` /
    ``angle`` / ``flip`` ride along (the scratch build sets them;
    the live feature already carries them from the panel).
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    cham = feature
    scratch = False
    if cham is None:
        try:
            doc = base.Document
            cham = doc.addObject("PartDesign::Chamfer", "ChamferScratch")
            body.addObject(cham)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            cham.Base = (base, list(subs))
            cham.ChamferType = chamfertype
            cham.Size = float(size)
            cham.Size2 = float(size2)
            cham.Angle = float(angle)
            cham.FlipDirection = bool(flip)
            base.Document.recompute()
        if not cham.isValid():
            return None
        try:
            if cham.Shape is None or cham.Shape.isNull():
                return None
            return base_vol - float(cham.Shape.Volume)
        except Exception:
            return None
    finally:
        if scratch:
            try:
                doc = base.Document
                # R-7 fail-closed: scrub first; on failure the
                # scratch feature stays (loud) rather than risk
                # the rollback set.
                if _scrub_rollback_or_warn(doc, cham):
                    doc.removeObject(cham.Name)
                    doc.recompute()
            except Exception as _exc:  # noqa: BLE001 - warn (R-10)
                _warn_dangerous_swallow('removeObject', _exc)


def shell_removed_volume(body, base, subs, thickness, feature=None,
                         direction="Inside", per_face=None):
    """Net material removed (base - shelled) in mm^3 for a Shell
    with ``subs`` (face subnames to remove) at ``thickness`` on
    ``base`` (the feature whose faces the subs name), or None when
    there is no base solid, no subs, or the shell does not build.

    THE BUILD TEST IS GEOMETRIC, not ``isValid()``: stock
    ``PartDesign::Thickness`` reports valid=True with the BASE
    solid still attached when the thickness is too large (probes
    p10a_probe / p10a_probe4, Dec 6: t=6 on the 10 mm block stays
    valid, State Up-to-date, vol 1000, 6 faces), so validity alone
    would let a failed shell pass as built.  A shell that builds
    CHANGES the volume; a failed shell keeps the base volume
    exactly (the shape is the base solid) — in EVERY direction:
    an outward shell (Skin, Reversed False) or a Both shell
    (RectoVerso) can build with a volume ABOVE the base
    (F9 probe: outward t=6 on the 10 mm block builds at
    5714.34), so the test is ``abs(vol - base) > eps``, not
    ``vol < base``.  The returned number stays base - shelled
    (net material removed; negative when the wall adds more than
    the cavity takes away — a large outward shell).  ``isValid()``
    is still read first — an invalid feature with a stale good
    shape would lie the other way.  When ``feature`` is given it
    is the live Thickness (already synced by the panel — its own
    Mode / Reversed are the truth, ``direction`` is ignored).
    Without a feature a scratch Thickness is built in the given
    ``direction``, measured, and removed again (the Tip is
    restored by the recompute after removal). ``per_face`` is a
    list of (subname, thickness) rows for the scratch build; with
    a live ``feature`` it is ignored — the feature already carries
    its own per-face table.
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    th = feature
    scratch = False
    if th is None:
        try:
            doc = base.Document
            th = doc.addObject("PartDesign::Thickness", "ThicknessScratch")
            body.addObject(th)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            th.Base = (base, list(subs))
            th.Value = float(thickness)
            # F9: the scratch build follows the direction (the
            # panel's live feature already carries it).
            if direction == "Both":
                th.Mode = "RectoVerso"
                th.Reversed = False
            elif direction == "Outside":
                th.Mode = "Skin"
                th.Reversed = False
            else:
                th.Mode = "Skin"
                th.Reversed = True
            th.Join = "Arc"
            if per_face:
                th.ThicknessFaces = (base, [s for s, _v in per_face])
                th.ThicknessValues = [float(v) for _s, v in per_face]
            base.Document.recompute()
        if not th.isValid():
            return None
        try:
            if th.Shape is None or th.Shape.isNull():
                return None
            vol = float(th.Shape.Volume)
        except Exception:
            return None
        # F9: the build test is "the volume CHANGED" — an outward
        # or Both shell can build above the base volume (see the
        # docstring), while a failed shell keeps it exactly.
        if abs(vol - base_vol) <= 1e-9 * max(1.0, base_vol):
            return None
        return base_vol - vol
    finally:
        if scratch:
            try:
                doc = base.Document
                # R-7 fail-closed: scrub first; on failure the
                # scratch feature stays (loud) rather than risk
                # the rollback set.
                if _scrub_rollback_or_warn(doc, th):
                    doc.removeObject(th.Name)
                    doc.recompute()
            except Exception as _exc:  # noqa: BLE001 - warn (R-10)
                _warn_dangerous_swallow('removeObject', _exc)
